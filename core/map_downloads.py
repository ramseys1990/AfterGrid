"""One regional extract at a time, using the upstream pmtiles CLI."""
import datetime
import hashlib
import secrets
import json
import math
import os
import re
import shutil
import subprocess
import stat
import struct
import threading
import time
from pathlib import Path
from urllib.request import Request, build_opener, HTTPRedirectHandler, ProxyHandler

RESERVE=512*1024**2
LIMIT=4*1024**3
ACTIVE={"estimating","downloading","verifying"}

def validate(build,bbox,zoom):
    if not re.fullmatch(r"[0-9]{8}",build):
        raise ValueError("Enter a build date as YYYYMMDD")
    try:
        date=datetime.datetime.strptime(build,"%Y%m%d").date()
    except ValueError:
        raise ValueError("Invalid build date") from None
    if date>datetime.date.today() or date.year<2024:
        raise ValueError("Invalid build date")
    if len(bbox)!=4 or not all(math.isfinite(v) for v in bbox):
        raise ValueError("Enter four finite coordinates")
    west,south,east,north=bbox
    if not -180<=west<east<=180 or not -85<=south<north<=85:
        raise ValueError("Bounds must be west, south, east, north; no antimeridian crossing")
    if east-west>25 or north-south>25 or (east-west)*(north-south)>200:
        raise ValueError("Select a smaller region (maximum 25 degrees per side and 200 square degrees)")
    if not 0<=zoom<=15:
        raise ValueError("Zoom must be 0–15")

BUILD_INDEX="https://build-metadata.protomaps.dev/builds.json"
BUILD_HOST="https://build.protomaps.com/"
BUILD_INDEX_LIMIT=1024**2
BUILD_USER_AGENT="AfterGrid map acquisition (https://github.com/ramseys1990/AfterGrid)"
# Reviewed patch-version builds listed by the official v4 builds page. Daily
# snapshots may expire; every candidate, including these, needs a live probe.
BUNDLED_BUILDS=("20260811",)


class NoBuildRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def build_request(url, limit, headers=None):
    # Fixed upstream origins only; refuse redirects and bound every read.
    opener=build_opener(ProxyHandler({}),NoBuildRedirect())
    request=Request(url,headers={"User-Agent":BUILD_USER_AGENT,**(headers or {})})
    with opener.open(request,timeout=4) as response:
        data=response.read(limit+1)
        if len(data)>limit:
            raise ValueError("Map provider response too large")
        return response.status,data


def compatible_builds(raw):
    rows=json.loads(raw)
    if not isinstance(rows,list):
        raise ValueError("Invalid map build catalog")
    result=set()
    for row in rows:
        if not isinstance(row,dict):
            continue
        key,version=row.get("key"),row.get("version")
        # Upstream basemap tileset v4 supports the bundled v5 style.
        if not isinstance(key,str) or not re.fullmatch(r"[0-9]{8}\.pmtiles",key):
            continue
        if not isinstance(version,str) or not re.fullmatch(r"4\.[0-9]+\.[0-9]+",version):
            continue
        try:
            validate(key[:8],[0,0,1,1],12)
        except ValueError:
            continue
        result.add(key[:8])
    return sorted(result,reverse=True)


def available_build(build):
    try:
        validate(build,[0,0,1,1],12)
        status,header=build_request(BUILD_HOST+build+".pmtiles",127,{"Range":"bytes=0-126"})
        return status==206 and len(header)==127 and header[:8]==b"PMTiles\x03" and header[99]==1
    except (OSError,ValueError):
        return False


def latest_build(state):
    """Select a published compatible date; recheck the cached fallback."""
    cache=state/"map-build-cache.json"
    candidates=[]
    try:
        _,raw=build_request(BUILD_INDEX,BUILD_INDEX_LIMIT)
        candidates=compatible_builds(raw)[:3]
    except (OSError,ValueError):
        pass
    try:
        with cache.open("rb") as stream:
            cached=json.loads(stream.read(256))
        if isinstance(cached,str) and re.fullmatch(r"[0-9]{8}",cached) and cached not in candidates:
            candidates.append(cached)
    except (OSError,ValueError):
        pass
    candidates.extend(build for build in BUNDLED_BUILDS if build not in candidates)
    for build in candidates:
        if available_build(build):
            try:
                tmp=cache.with_suffix(".tmp")
                tmp.write_text(json.dumps(build))
                os.replace(tmp,cache)
            except OSError:
                pass
            return build
    raise ValueError("Map data is temporarily unavailable. Check your internet connection and try again.")


ARCHIVE_NAME=re.compile(r"region(?:-[a-z0-9][a-z0-9_-]{0,63})?\.pmtiles")
MAX_LISTED_ARCHIVES=64


def archive_target(name):
    if not isinstance(name,str) or not ARCHIVE_NAME.fullmatch(name):
        raise ValueError("Unsupported map archive name")
    return name


def map_archive_path(content,name):
    path=content/archive_target(name)
    if content.is_symlink() or path.is_symlink() or not path.is_file():
        raise ValueError("Map archive unavailable")
    return path


def local_archives(content,job):
    """List supported retained local archives; header bounds are not tile proof."""
    if not content.is_dir() or content.is_symlink():
        return []
    # Enumerate at most the bounded number of candidate filenames; ignore
    # unsupported names and never traverse other directories.
    names=[]
    for path in content.iterdir():
        if ARCHIVE_NAME.fullmatch(path.name) and path.name!="region.pmtiles":
            names.append(path.name)
            if len(names)>=MAX_LISTED_ARCHIVES-1:
                break
    rows=[]
    for name in ["region.pmtiles",*sorted(names)]:
        try:
            path=map_archive_path(content,name)
            coverage=local_coverage(path,job)
            rows.append({"name":name,"size_bytes":path.stat().st_size,
                         "coverage":coverage})
        except (OSError,ValueError):
            continue
    return rows


def archive_identity(path):
    """Local file identity, not a cryptographic trust claim."""
    info=path.lstat()
    if not stat.S_ISREG(info.st_mode) or not 127<=info.st_size:
        raise ValueError("Invalid local PMTiles archive")
    return [info.st_dev,info.st_ino,info.st_size,info.st_mtime_ns]

def archive_bounds(path):
    # PMTiles v3 fixed 127-byte header. Only declared bounding extent,
    # not an assertion that every tile within the rectangle is present.
    before=archive_identity(path)
    with path.open("rb") as stream:header=stream.read(127)
    if len(header)!=127 or header[:8]!=b"PMTiles\x03":
        raise ValueError("Unsupported local PMTiles header")
    west,south,east,north=[value/10**7 for value in struct.unpack_from("<iiii",header,102)]
    if not -180<=west<east<=180 or not -90<=south<north<=90 or header[100]>header[101] or header[101]>31:
        raise ValueError("Invalid local PMTiles bounds")
    if archive_identity(path)!=before:
        raise ValueError("Local archive changed")
    return {"bbox":[west,south,east,north],"min_zoom":header[100],"max_zoom":header[101],"identity":before}

def local_coverage(path,job):
    if not path.exists() and not path.is_symlink():
        return {"state":"missing"}
    try:
        bounds=archive_bounds(path)
    except (OSError,ValueError):
        return {"state":"unverified"}
    receipts=job.get("archive_receipts",{})
    identity=receipts.get(path.name) if isinstance(receipts,dict) else None
    legacy=(job.get("state")=="complete" and job.get("archive","region.pmtiles")==path.name
            and job.get("verified_archive")==bounds["identity"])
    verified=legacy or identity==bounds["identity"]
    return {"state":"verified" if verified else "declared",
            "bbox":bounds["bbox"],"min_zoom":bounds["min_zoom"],"max_zoom":bounds["max_zoom"]}

def storage_estimate(size, free):
    """Conservative incremental space; existing archives already use disk."""
    required = math.ceil(size * 1.2) + 64 * 1024**2
    return {"archive_bytes": size, "peak_additional_bytes": required,
            "reserve_bytes": RESERVE, "required_free_bytes": required + RESERVE,
            "free_bytes": free, "limit_bytes": LIMIT,
            "within_limit": 0 < size and required <= LIMIT,
            "fits": free is not None and 0 < size and required <= LIMIT and free >= required + RESERVE,
            "approximate": True, "backup_additional_bytes": None}


MAX_PACK_REGIONS=12


def pack_archive_name(ident):
    # Stable bounded name, independent of user text or upstream paths.
    slug=re.sub(r"[^a-z0-9_-]+","-",ident.lower()).strip("-")[:40] or "area"
    digest=hashlib.sha256(ident.encode("utf-8")).hexdigest()[:16]
    return "region-"+slug+"-"+digest+".pmtiles"


def pack_storage_estimate(items,free):
    """Sequential estimates, including all retained duplicate/overlap bytes.

    Each archive obeys the existing native cap. Reserve is shared; the
    previous archives remain on disk while each next extract is produced.
    No assertion of exact transfer size, geographic union or backup size.
    """
    pending=[item for item in items if not item.get("already_present")]
    if items and not pending:
        return {"archive_bytes":0,"peak_additional_bytes":0,"required_free_bytes":0,"reserve_bytes":0,
                "free_bytes":free,"within_limit":True,"fits":free is not None,"approximate":True,
                "overlapping_bounds":[],"backup_additional_bytes":None}
    retained=peak=0
    within=True
    for item in pending:
        size=item["estimate_bytes"]
        estimate=storage_estimate(size,free)
        peak=max(peak,retained+estimate["peak_additional_bytes"])
        retained+=size
        within=within and estimate["within_limit"]
    overlap=[]
    for i,item in enumerate(pending):
        a=item["bbox"]
        for other in pending[i+1:]:
            b=other["bbox"]
            if max(a[0],b[0])<min(a[2],b[2]) and max(a[1],b[1])<min(a[3],b[3]):
                overlap.append([item["id"],other["id"]])
    return {"archive_bytes":retained,"peak_additional_bytes":peak,
            "required_free_bytes":peak+RESERVE,"reserve_bytes":RESERVE,
            "free_bytes":free,"within_limit":bool(items) and within,
            "fits":bool(items) and within and free is not None and free>=peak+RESERVE,
            "approximate":True,"overlapping_bounds":overlap,"backup_additional_bytes":None}


def estimate_bytes(log):
    # Upstream humanize.Bytes uses decimal SI units; estimate is rounded and
    # excludes archive metadata. Storage checks include conservative headroom.
    m=re.search(r"for an archive size of ([0-9]+(?:\.[0-9]+)?) (B|kB|MB|GB|TB)\b",log)
    if not m: raise ValueError("Could not read upstream size estimate")
    return math.ceil(float(m[1])*{"B":1,"kB":1000,"MB":10**6,"GB":10**9,"TB":10**12}[m[2]])

def command(job,path,dry=False):
    validate(job["build"],job["bbox"],job["zoom"])
    args=["pmtiles","extract","https://build.protomaps.com/"+job["build"]+".pmtiles",
          str(path),"--bbox="+",".join(str(x) for x in job["bbox"]),
          "--maxzoom="+str(job["zoom"]),"--download-threads=2"]
    if dry: args.append("--dry-run")
    return args

class MapDownloads:
    def __init__(self,state,content):
        self.state=Path(state)
        self.content=Path(content)
        self.record=self.state/"map-job.json"
        self.log=self.state/"map-job.log"
        self.lock=threading.RLock()
        self.stop=threading.Event()
        self.thread=None

    def read(self):
        return json.loads(self.record.read_text()) if self.record.exists() else {"state":"idle"}

    def write(self,job):
        old=self.read()
        raw=old.get("archive_receipts",{})
        receipts=dict(raw) if isinstance(raw,dict) else {}
        if old.get("state")=="complete" and old.get("verified_archive"):
            receipts[old.get("archive","region.pmtiles")]=old["verified_archive"]
        # Never preserve a receipt for an archive currently being verified or
        # published, or one whose local file identity has changed.
        if job.get("operation") in ("estimate-pack","download-pack"):
            # Only internally published archive identities are added; validate below.
            for name,identity in job.get("published_receipts",{}).items():
                receipts[name]=identity
        else:
            target=archive_target(job.get("archive","region.pmtiles"))
            receipts.pop(target,None)
            if job.get("state")=="complete" and job.get("verified_archive"):
                receipts[target]=job["verified_archive"]
        valid={}
        for name,identity in receipts.items():
            try:
                if archive_identity(map_archive_path(self.content,name))==identity:
                    valid[name]=identity
            except (OSError,ValueError):
                continue
            if len(valid)>=MAX_LISTED_ARCHIVES:break
        job={**job,"archive_receipts":valid}
        # Persist only the latest result alongside the existing operation record.
        # A fresh terminal write is a distinct result; nonterminal states clear it.
        job.pop("notification_id", None)
        job.pop("notification_time", None)
        if job.get("state") in {"complete", "pack-complete", "failed"}:
            job["notification_id"] = secrets.token_hex(32)
            job["notification_time"] = int(time.time())
        tmp=self.record.with_suffix(".tmp")
        tmp.write_text(json.dumps(job))
        os.replace(tmp,self.record)

    def start(self):
        with self.lock:
            job=self.read()
            if job["state"] in ACTIVE:
                self.write({**job,"state":"failed","detail":"Interrupted by restart; estimate again"})
        self.stop.clear()

    def close(self):
        self.stop.set()
        if self.thread: self.thread.join(timeout=5)

    def status(self):
        with self.lock:
            job=self.read()
            output=""
            if self.log.exists():
                with self.log.open("rb") as stream:
                    stream.seek(max(0,self.log.stat().st_size-6000))
                    output=stream.read(6000).decode(errors="replace")
            files=[]
            free=None
            if self.content.is_dir():
                free=shutil.disk_usage(self.content).free
                for name in ("region.pmtiles","region.mbtiles"):
                    p=self.content/name
                    if p.is_file() and not p.is_symlink():
                        files.append({"name":name,"size_bytes":p.stat().st_size})
            return {**{k:v for k,v in job.items() if k not in ("verified_archive","archive_receipts","published_receipts")},"output":output,"files":files,"free_bytes":free,
                    "archives":local_archives(self.content,job),
                    "storage_estimate":storage_estimate(job["estimate_bytes"],free) if job.get("state")=="estimated" else None,
                    "pack_storage_estimate":pack_storage_estimate(job["pack_items"],free) if job.get("state")=="pack-estimated" else None,
                    "coverage":local_coverage(self.content/"region.pmtiles",job)}

    def storage(self,archive="region.pmtiles"):
        if not self.content.is_dir() or self.content.is_symlink() or not os.access(self.content,os.W_OK):
            raise ValueError("Map storage is not writable; see upgrade guide")
        dest=self.content/archive_target(archive)
        if dest.exists() or dest.is_symlink():
            raise ValueError("PMTiles slot already occupied; choose a different archive name")
        if len(local_archives(self.content,self.read()))>=MAX_LISTED_ARCHIVES:
            raise ValueError("Local map archive limit reached; archive unused maps first")

    def launch(self,job,phase):
        self.log.write_text("")
        self.write({**job,"state":phase,"detail":phase.capitalize()})
        self.thread=threading.Thread(target=self.execute,args=(job,phase),daemon=True)
        self.thread.start()

    def estimate(self,build,bbox,zoom,archive="region.pmtiles"):
        with self.lock:
            if self.read()["state"] in ACTIVE:
                raise ValueError("A map operation is running")
            self.storage(archive)
            build=latest_build(self.state) if build is None else build
            validate(build,bbox,zoom)
            self.launch({"build":build,"bbox":bbox,"zoom":zoom,"archive":archive},"estimating")

    def retained_map_matches(self,item,job):
        path=self.content/archive_target(item["archive"])
        coverage=local_coverage(path,job)
        if coverage["state"]!="verified":return False
        # A known archive identity and matching declared extent/zoom are
        # required; a filename or bounding rectangle alone is not enough.
        a,b=coverage["bbox"],item["bbox"]
        return coverage["min_zoom"]==0 and coverage["max_zoom"]>=item["zoom"] and a[0]<=b[0]+1e-6 and a[1]<=b[1]+1e-6 and a[2]>=b[2]-1e-6 and a[3]>=b[3]-1e-6

    def estimate_pack(self,build,zoom,regions):
        if not 1<=len(regions)<=MAX_PACK_REGIONS:
            raise ValueError("Select 1–12 map regions per estimate")
        with self.lock:
            old=self.read()
            if old["state"] in ACTIVE:
                raise ValueError("A map operation is running")
            items=[]
            names=set()
            for region in regions:
                bbox=region["bbox"]
                # Validate the extent and zoom even when no upstream data is needed.
                validate(build or "20240101",bbox,zoom)
                name=pack_archive_name(region["id"])
                if name in names:
                    raise ValueError("Duplicate map region")
                names.add(name)
                item={"id":region["id"],"name":region["name"],"bbox":bbox,"archive":name,"build":build,"zoom":zoom}
                if self.retained_map_matches(item,old):
                    item.update(already_present=True,estimate_bytes=0)
                else:
                    self.storage(name)
                items.append(item)
            pending=[item for item in items if not item.get("already_present")]
            if len(local_archives(self.content,old))+len(pending)>MAX_LISTED_ARCHIVES:
                raise ValueError("Local map archive limit reached")
            if pending:
                build=latest_build(self.state) if build is None else build
                for item in pending:item["build"]=build
            token=secrets.token_hex(16)
            job={"operation":"estimate-pack","pack_items":items,"pack_token":token}
            if pending:self.launch(job,"estimating")
            else:self.write({**job,"state":"pack-estimated","detail":"Selected maps already verified and retained"})
            return token

    def verify_local(self,archive="region.pmtiles"):
        with self.lock:
            if self.read()["state"] in ACTIVE:
                raise ValueError("A map operation is running")
            path=map_archive_path(self.content,archive)
            archive_bounds(path)
            self.launch({"operation":"verify-local","archive":archive},"verifying")

    def download(self):
        with self.lock:
            job=self.read()
            if job["state"]!="estimated":
                raise ValueError("Complete a size estimate first")
            self.storage(job.get("archive","region.pmtiles"))
            self.check_space(job["estimate_bytes"])
            self.launch(job,"downloading")

    def download_pack(self,token):
        with self.lock:
            job=self.read()
            if job.get("state")!="pack-estimated" or not isinstance(token,str) or token!=job.get("pack_token"):
                raise ValueError("Review the current pack estimate first")
            items=job["pack_items"]
            if not 1<=len(items)<=MAX_PACK_REGIONS:
                raise ValueError("Invalid pack estimate")
            for item in items:
                if item.get("already_present"):
                    if not self.retained_map_matches(item,job):raise ValueError("A retained map changed; review the area again")
                else:
                    self.storage(item["archive"])
                    validate(item["build"],item["bbox"],item["zoom"])
            if len(local_archives(self.content,job))+sum(not item.get("already_present") for item in items)>MAX_LISTED_ARCHIVES:
                raise ValueError("Local map archive limit reached")
            if not pack_storage_estimate(items,shutil.disk_usage(self.content).free)["fits"]:
                raise ValueError("Pack exceeds available storage or native archive limit")
            if all(item.get("already_present") for item in items):
                self.write({**job,"state":"pack-complete","completed":[item["id"] for item in items],"detail":"Selected maps already verified and retained"})
            else:self.launch({**job,"operation":"download-pack","completed":[],"published_receipts":{}},"downloading")

    def acquire_pack(self,job):
        import tempfile
        completed=[]
        receipts={}
        items=job["pack_items"]
        for index,item in enumerate(items):
            if self.stop.is_set():
                raise ValueError("Map pack interrupted; review remaining regions")
            if item.get("already_present"):
                if not self.retained_map_matches(item,self.read()):raise ValueError("A retained map changed; review the area again")
                completed.append(item["id"])
                continue
            self.storage(item["archive"])
            # Recheck all remaining estimates against actual current free space.
            if not pack_storage_estimate(items[index:],shutil.disk_usage(self.content).free)["fits"]:
                raise ValueError("Insufficient storage for remaining pack regions")
            self.log.write_text("")
            with self.lock:
                self.write({**job,"state":"downloading","completed":completed,
                            "published_receipts":receipts,"current_region":item["name"],
                            "detail":f"Downloading {index+1} of {len(items)} map regions"})
            with tempfile.TemporaryDirectory(prefix=".extract-",dir=self.content) as tmp:
                path=Path(tmp)/"archive.pmtiles"
                self.run(command(item,path,True),60)
                current=estimate_bytes(self.log.read_text(errors="replace"))
                if current>item["estimate_bytes"]:
                    raise ValueError("Provider estimate increased; review remaining regions again")
                self.check_space(current)
                self.log.write_text("")
                self.run(command(item,path),3600)
                with self.lock:
                    self.write({**job,"state":"verifying","completed":completed,
                                "published_receipts":receipts,"current_region":item["name"],
                                "detail":f"Verifying {index+1} of {len(items)} map regions"})
                if not path.is_file() or path.is_symlink() or not 0<path.stat().st_size<=LIMIT:
                    raise ValueError("Invalid archive output")
                self.run(["pmtiles","verify",str(path)],300)
                archive_bounds(path)
                if self.stop.is_set():
                    raise ValueError("Map pack interrupted")
                os.chmod(path,0o644)
                dest=self.content/archive_target(item["archive"])
                os.link(path,dest)
                receipts[item["archive"]]=archive_identity(dest)
                completed.append(item["id"])
                with self.lock:
                    self.write({**job,"state":"downloading","completed":completed,
                                "published_receipts":receipts,
                                "detail":f"Verified {len(completed)} of {len(items)} map regions"})
        with self.lock:
            self.write({**job,"state":"pack-complete","completed":completed,
                        "published_receipts":receipts,"detail":"All selected map archives verified and retained"})

    def check_space(self,size):
        estimate=storage_estimate(size,shutil.disk_usage(self.content).free)
        if not estimate["within_limit"]:
            raise ValueError("Extract exceeds the development 4 GiB limit; reduce region or zoom")
        if not estimate["fits"]:
            raise ValueError("Insufficient map storage including 512 MiB reserve")

    def run(self,args,seconds):
        # Limit file size even when the CLI preallocates the archive.
        with self.log.open("ab") as output:
            proc=subprocess.Popen(["prlimit","--fsize="+str(LIMIT),"--",*args],
                                  stdout=output,stderr=subprocess.STDOUT,
                                  env={**os.environ,"HTTP_PROXY":"","HTTPS_PROXY":"","ALL_PROXY":"","http_proxy":"","https_proxy":"","all_proxy":""})
            deadline=time.monotonic()+seconds
            try:
                while proc.poll() is None:
                    if self.stop.wait(.5) or time.monotonic()>deadline:
                        raise ValueError("Map operation interrupted or timed out")
                    if self.log.stat().st_size>4*1024**2:
                        raise ValueError("Map operation output exceeded limit")
                    if shutil.disk_usage(self.content).free<RESERVE//2:
                        raise ValueError("Map storage reserve reached")
                if proc.returncode:
                    raise ValueError("PMTiles command failed; inspect output")
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait()

    def execute(self,job,phase):
        import tempfile
        try:
            if job.get("operation")=="download-pack":
                self.acquire_pack(job)
                return
            if job.get("operation")=="estimate-pack":
                estimates=[]
                with tempfile.TemporaryDirectory(prefix=".extract-",dir=self.content) as tmp:
                    for item in job["pack_items"]:
                        if self.stop.is_set():
                            raise ValueError("Map pack estimate interrupted")
                        if item.get("already_present"):
                            estimates.append(item)
                            continue
                        self.log.write_text("")
                        self.run(command(item,Path(tmp)/"estimate.pmtiles",True),60)
                        size=estimate_bytes(self.log.read_text(errors="replace"))
                        estimates.append({**item,"estimate_bytes":size})
                        with self.lock:
                            self.write({**job,"state":"estimating","detail":f"Estimated {len(estimates)} of {len(job['pack_items'])} map regions"})
                with self.lock:
                    self.write({**job,"pack_items":estimates,"state":"pack-estimated",
                                "detail":"Review estimated pack size before confirming download"})
                return
            if job.get("operation")=="verify-local":
                path=map_archive_path(self.content,job.get("archive","region.pmtiles"))
                before=archive_bounds(path)
                self.run(["pmtiles","verify",str(path)],300)
                if archive_bounds(path)!=before:
                    raise ValueError("Local archive changed during verification")
                with self.lock:
                    self.write({**job,"state":"complete","verified_archive":before["identity"],"detail":"Local PMTiles structure verified"})
                return
            with tempfile.TemporaryDirectory(prefix=".extract-",dir=self.content) as tmp:
                path=Path(tmp)/"archive.pmtiles"
                if phase=="estimating":
                    self.run(command(job,path,True),300)
                    size=estimate_bytes(self.log.read_text(errors="replace"))
                    with self.lock:
                        self.write({**job,"state":"estimated","estimate_bytes":size,"detail":"Approximate archive size; confirm to download"})
                    return
                self.storage(job.get("archive","region.pmtiles"))
                self.check_space(job["estimate_bytes"])
                self.run(command(job,path),3600)
                with self.lock:
                    self.write({**job,"state":"verifying","detail":"Checking native PMTiles structure"})
                if not path.is_file() or path.is_symlink() or not 0<path.stat().st_size<=LIMIT:
                    raise ValueError("Invalid archive output")
                self.run(["pmtiles","verify",str(path)],300)
                archive_bounds(path)
                os.chmod(path,0o644)
                dest=self.content/archive_target(job.get("archive","region.pmtiles"))
                os.link(path,dest)
                identity=archive_identity(dest)
                with self.lock:
                    self.write({**job,"state":"complete","verified_archive":identity,"detail":"Verified archive published; open Offline Maps to view it"})
        except Exception as exc:
            with self.lock:
                current=self.read() if job.get("operation")=="download-pack" else job
                self.write({**current,"state":"failed","detail":str(exc)[:240]})
