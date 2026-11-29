"""Explicit Geofabrik PBF acquisition; never modify an existing graph."""
from datetime import datetime, timezone
from dataclasses import dataclass
import hashlib
import json
import os
import re
import shutil
import subprocess
import stat
import tempfile
import threading
import time
import urllib.request
import urllib.error
from pathlib import Path

HOST="https://download.geofabrik.de"
REGIONS={
    "sc":("South Carolina","north-america/us/south-carolina"),
    "nc":("North Carolina","north-america/us/north-carolina"),
    "ga":("Georgia","north-america/us/georgia"),
    "tn":("Tennessee","north-america/us/tennessee"),
    "va":("Virginia","north-america/us/virginia"),
    "fl":("Florida","north-america/us/florida"),
    "liechtenstein":("Liechtenstein (small test region)","europe/liechtenstein"),
}
LIMIT=2*1024**3
RESERVE=512*1024**2
ACTIVE={"estimating","downloading","verifying"}

@dataclass(frozen=True)
class CatalogRegion:
    id: str
    name: str
    path: str


def catalog_region(row):
    """Revalidate a server-selected catalog entry for native routing admission.

    No browser-supplied URL, generic downloader or alternate host.
    """
    try:
        from .geographic_index import identifier, name, public_path
    except ImportError:
        from geographic_index import identifier, name, public_path
    if not isinstance(row,dict):
        raise ValueError("Invalid catalog region")
    ident=identifier(row.get("id"))
    label=name(row.get("name"))
    path=row.get("path")
    if not isinstance(path,str) or public_path(HOST+path)!=path:
        raise ValueError("Unsupported catalog extract")
    # Native directory/file contract must agree; public_path may normalize
    # a legacy link but the stored path must already be canonical.
    parts=path.strip("/").split("/")
    if len(parts)<2 or len(parts)>12 or parts[-1]!=parts[-2]+"-latest.osm.pbf":
        raise ValueError("Unsupported catalog extract")
    return CatalogRegion(ident,label,path)


def job_region(job):
    if job.get("catalog") is not None:
        spec=catalog_region(job["catalog"])
        if spec.id!=job.get("region"):
            raise ValueError("Catalog region changed; estimate again")
        return spec
    ident=job.get("region")
    if not isinstance(ident,str) or ident not in REGIONS:
        raise ValueError("Choose a supported routing region")
    return ident


def region_label(spec):
    return spec.name if isinstance(spec,CatalogRegion) else REGIONS[spec][0]


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def storage_estimate(size, free):
    """Exact PBF metadata size; no graph or backup capacity claim."""
    return {"archive_bytes": size, "peak_additional_bytes": size,
            "reserve_bytes": RESERVE, "required_free_bytes": size + RESERVE,
            "free_bytes": free, "limit_bytes": LIMIT,
            "within_limit": 0 < size <= LIMIT,
            "fits": free is not None and 0 < size <= LIMIT and free >= size + RESERVE,
            "approximate": False, "graph_disk_bytes": None,
            "graph_ram_bytes": None, "backup_additional_bytes": None}


MAX_ROUTING_PACK_REGIONS=4


def pack_storage_estimate(items,free):
    # Admission plan only: reserve the full existing merged output cap.
    # Do not infer real compression, graph size, peak RAM or backup demand.
    total=sum(item["size_bytes"] for item in items)
    dates=[]
    for item in items:
        match=re.search(r"-(\d{6})\.osm\.pbf$",item["source_url"])
        dates.append(match[1] if match else None)
    same_date=bool(dates) and all(d and d==dates[0] for d in dates)
    within=2<=len(items)<=MAX_ROUTING_PACK_REGIONS and all(0<item["size_bytes"]<=LIMIT for item in items) and total<=LIMIT
    peak=total+LIMIT
    return {"transfer_bytes":total,"merge_output_limit_bytes":LIMIT,
            "peak_additional_bytes":peak,"required_free_bytes":peak+RESERVE,
            "reserve_bytes":RESERVE,"free_bytes":free,"within_limit":within,
            "fits":within and free is not None and free>=peak+RESERVE,
            "same_dated_snapshot_candidate":same_date,
            "snapshot_date":dates[0] if same_date else None,
            "merge_ready":False,"graph_disk_bytes":None,"graph_ram_bytes":None,
            "backup_additional_bytes":None}


def source_identity(path):
    info=path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_size<=0:
        raise ValueError("Invalid routing source")
    return [info.st_dev,info.st_ino,info.st_size,info.st_mtime_ns]

def verified_source(content,job):
    if job.get("state")!="complete" or job.get("slot") not in ("region.osm.pbf","incoming.osm.pbf"):
        return None
    try:
        spec=job_region(job)
        if source_identity(content/job["slot"])!=job.get("verified_source"):
            return None
    except (OSError,ValueError):
        return None
    return {"region":job["region"],"name":region_label(spec),"slot":job["slot"]}

def retained_receipts(content, job):
    """Bounded two-slot receipt inventory. Identity changes revoke verification.

    A receipt certifies the downloaded source, not the graph made from it.
    Legacy last-job receipts are admitted only through the same identity check.
    """
    raw = job.get("source_receipts")
    records = dict(raw) if isinstance(raw, dict) else {}
    if verified_source(content, job):
        records[job["slot"]] = {k: job.get(k) for k in
            ("region", "source_url", "digest", "size_bytes", "verified_source", "catalog")}
    valid = {}
    for slot in ("region.osm.pbf", "incoming.osm.pbf"):
        receipt = records.get(slot)
        if not isinstance(receipt, dict):
            continue
        try:
            job_region(receipt)
            identity = source_identity(content / slot)
            if receipt.get("verified_source") != identity:
                continue
        except (OSError, ValueError):
            continue
        valid[slot] = {k: receipt.get(k) for k in
            ("region", "source_url", "digest", "size_bytes", "verified_source", "catalog")}
    return valid


def url_for(region):
    if isinstance(region,CatalogRegion):
        spec=catalog_region({"id":region.id,"name":region.name,"path":region.path})
        return HOST+spec.path
    if region not in REGIONS:raise ValueError("Choose a supported routing region")
    directory=REGIONS[region][1]
    return HOST+"/"+directory+"/"+directory.rsplit("/",1)[-1]+"-latest.osm.pbf"

def parse_md5(raw,filename):
    match=re.fullmatch(r"([a-fA-F0-9]{32})[ \t]+\*?([^\r\n]+)\r?\n?",raw.decode("ascii"))
    if not match or match[2]!=filename:raise ValueError("Unexpected upstream checksum metadata")
    return match[1].lower()

def dated_url(region,location):
    """Accept only one official same-region latest -> dated PBF redirect."""
    latest=url_for(region)
    directory,filename=latest.rsplit("/",1)
    prefix=filename.removesuffix("-latest.osm.pbf")
    # Support exact absolute, origin-relative, or same-directory filename.
    # No general URL joining, traversal, query, encoded path or alternate host.
    if not isinstance(location,str) or len(location)>512:
        raise ValueError("Unexpected upstream redirect")
    base_path=directory.removeprefix(HOST)
    for base in (directory+"/",base_path+"/",""):
        if not location.startswith(base):continue
        match=re.fullmatch(re.escape(prefix)+r"-([0-9]{6})\.osm\.pbf",location[len(base):])
        if match:
            try:day=datetime.strptime("20"+match[1],"%Y%m%d").date()
            except ValueError:break
            if day>datetime.now(timezone.utc).date():break
            return directory+"/"+location[len(base):]
    raise ValueError("Unexpected upstream redirect")

def metadata(region):
    url=url_for(region)
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    def head(target):
        return opener.open(urllib.request.Request(target,method="HEAD"),timeout=20)
    try:
        with head(url) as r:
            size=int(r.headers.get("Content-Length","0"))
    except urllib.error.HTTPError as exc:
        try:
            if exc.code not in (301,302,303,307,308):raise
            url=dated_url(region,exc.headers.get("Location"))
        finally:exc.close()
        # No further redirects permitted, including the checksum response.
        with head(url) as r:
            size=int(r.headers.get("Content-Length","0"))
    if not 0<size<=LIMIT:raise ValueError("Unsupported dataset size (2 GiB development cap)")
    with opener.open(url+".md5",timeout=20) as r:
        digest=parse_md5(r.read(1025),url.rsplit("/",1)[-1])
    return url,size,digest

class RoutingDownloads:
    def __init__(self,state,content):
        self.record=Path(state)/"routing-download.json"
        self.content=Path(content)
        self.lock=threading.RLock()
        self.stop=threading.Event()
        self.thread=None

    def read(self):
        return json.loads(self.record.read_text()) if self.record.exists() else {"state":"idle"}

    def write(self,job):
        # Keep the prior working source receipt when another job starts or fails.
        previous = retained_receipts(self.content, self.read())
        current = retained_receipts(self.content, job)
        receipts = {**previous, **current}
        job = {**job, "source_receipts": receipts}
        temp=self.record.with_suffix(".tmp")
        temp.write_text(json.dumps(job))
        os.replace(temp,self.record)

    def start(self):
        with self.lock:
            job=self.read()
            if job["state"] in ACTIVE:self.write({**job,"state":"failed","detail":"Interrupted; estimate again"})
        self.stop.clear()

    def close(self):
        self.stop.set()
        if self.thread:self.thread.join(timeout=5)

    def slot(self):
        if not self.content.is_dir() or not os.access(self.content,os.W_OK):raise ValueError("Routing data directory is not writable")
        selected=self.selected()
        if selected=="invalid":raise ValueError("Invalid routing selector")
        def occupied(name):
            p=self.content/name
            return p.exists() or p.is_symlink()
        if selected=="tiles-next":
            target,name="tiles","region.osm.pbf"
        elif occupied("region.osm.pbf") or occupied("tiles"):
            target,name="tiles-next","incoming.osm.pbf"
        else:
            target,name="tiles","region.osm.pbf"
        if occupied(name) or occupied(target):raise ValueError("Inactive graph or source slot occupied; archive it before downloading another")
        return name

    def selected(self):
        selector=self.content/"active-slot"
        try:
            value="invalid" if selector.is_symlink() else selector.read_text().strip() if selector.exists() else "tiles"
        except OSError:
            value="invalid"
        return value if value in ("tiles","tiles-next") else "invalid"

    def check_space(self,size):
        # This is only the PBF requirement. Native graph preparation has its own much larger needs.
        if not storage_estimate(size,shutil.disk_usage(self.content).free)["fits"]:
            raise ValueError("Insufficient download space or dataset exceeds 2 GiB")

    def status(self):
        with self.lock:
            job=self.read()
            files=[]
            free=None
            if self.content.is_dir():
                free=shutil.disk_usage(self.content).free
                for name in ("region.osm.pbf","incoming.osm.pbf"):
                    p=self.content/name
                    if p.is_file() and not p.is_symlink():files.append({"name":name,"size_bytes":p.stat().st_size})
            def ready(name):
                path=self.content/name
                marker=path/".aftergrid-ready"
                return path.is_dir() and not path.is_symlink() and marker.is_file() and not marker.is_symlink()
            selected=self.selected()
            archive_dir=self.content/"archives"
            archives=[]
            if archive_dir.is_dir() and not archive_dir.is_symlink():
                for folder in sorted(archive_dir.iterdir(),reverse=True)[:100]:
                    if folder.is_dir() and not folder.is_symlink():
                        archives.append({"name":folder.name,"complete":any((folder/g/".aftergrid-ready").is_file() and (folder/p).is_file() for g,p in (("tiles","region.osm.pbf"),("tiles-next","incoming.osm.pbf")))})
            original=ready("tiles")
            candidate=ready("tiles-next")
            verified_sources = [
                {"region": receipt["region"], "name": region_label(job_region(receipt)),
                 "slot": slot, "size_bytes": receipt["size_bytes"]}
                for slot, receipt in retained_receipts(self.content, job).items()
            ]
            return {**{k:v for k,v in job.items() if k not in ("verified_source","source_receipts")}, "verified_sources": verified_sources, "verified_dataset":verified_source(self.content,job),"files":files,"free_bytes":free,"graph_ready":(original if selected=="tiles" else candidate if selected=="tiles-next" else False),
                    "storage_estimate":storage_estimate(job["size_bytes"],free) if job.get("state")=="estimated" else None,
                    "pack_storage_estimate":pack_storage_estimate(job["pack_items"],free) if job.get("state")=="pack-estimated" else None,
                    "selected_slot":selected,"original_ready":original,"candidate_ready":candidate,
                    "candidate_occupied":(self.content/"tiles-next").exists() or (self.content/"tiles-next").is_symlink(),
                    "original_occupied":(self.content/"tiles").exists() or (self.content/"tiles").is_symlink(),
                    "archives":archives,
                    "regions":[{"id":i,"name":v[0]} for i,v in REGIONS.items()]}

    def launch(self,job,phase):
        self.write({**job,"state":phase,"detail":phase.capitalize(),"bytes":0})
        self.thread=threading.Thread(target=self.execute,args=(job,phase),daemon=True)
        self.thread.start()

    def estimate(self,region):
        url_for(region)
        with self.lock:
            if self.read()["state"] in ACTIVE:raise ValueError("Routing download already active")
            self.slot()
            self.launch({"region":region},"estimating")

    def estimate_catalog(self,row):
        spec=catalog_region(row)
        # Keep existing seven-key jobs compatible when the provider path is
        # the same, regardless of catalog ID.
        legacy=next((ident for ident in REGIONS if url_for(ident)==url_for(spec)),None)
        if legacy is not None:
            return self.estimate(legacy)
        with self.lock:
            if self.read()["state"] in ACTIVE:
                raise ValueError("Routing download already active")
            self.slot()
            self.launch({"region":spec.id,"catalog":{"id":spec.id,"name":spec.name,"path":spec.path}},"estimating")

    def estimate_pack(self,rows):
        if not 2<=len(rows)<=MAX_ROUTING_PACK_REGIONS:
            raise ValueError("Choose 2–4 routing regions per review")
        specs=[catalog_region(row) for row in rows]
        if len({s.id for s in specs})!=len(specs) or len({s.path for s in specs})!=len(specs):
            raise ValueError("Duplicate routing source")
        with self.lock:
            if self.read()["state"] in ACTIVE:raise ValueError("Routing download already active")
            self.launch({"operation":"estimate-pack","pack_items":[{"id":s.id,"name":s.name,"path":s.path} for s in specs]},"estimating")

    def download(self):
        with self.lock:
            job=self.read()
            if job["state"]!="estimated":raise ValueError("Estimate the selected dataset first")
            if self.slot()!=job["slot"]:raise ValueError("Storage changed; estimate again")
            if not job.get("source_url"):raise ValueError("Estimate the selected dataset again")
            self.check_space(job["size_bytes"])
            self.launch(job,"downloading")

    def transfer(self,url,path,size,job):
        args=["curl","--disable","--fail","--silent","--show-error","--proto","=https","--noproxy","*",
              "--connect-timeout","20","--speed-time","60","--speed-limit","1024","--max-filesize",str(size),
              "--output",str(path),url]
        proc=subprocess.Popen(args,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        deadline=time.monotonic()+3600
        try:
            while proc.poll() is None:
                if self.stop.wait(1) or time.monotonic()>deadline:raise ValueError("Routing download interrupted or timed out")
                if shutil.disk_usage(self.content).free<RESERVE//2:raise ValueError("Storage reserve reached")
                with self.lock:self.write({**job,"state":"downloading","detail":"Downloading regional PBF","bytes":path.stat().st_size if path.exists() else 0})
            if proc.returncode:raise ValueError("Native download failed; estimate and retry")
        finally:
            if proc.poll() is None:proc.kill();proc.wait()

    def execute(self,job,phase):
        try:
            if job.get("operation")=="estimate-pack":
                items=[]
                for row in job["pack_items"]:
                    if self.stop.is_set():raise ValueError("Routing pack estimate interrupted")
                    spec=catalog_region(row)
                    url,size,digest=metadata(spec)
                    items.append({**row,"source_url":url,"size_bytes":size,"digest":digest})
                    with self.lock:self.write({**job,"state":"estimating","detail":f"Estimated {len(items)} of {len(job['pack_items'])} routing regions"})
                with self.lock:self.write({**job,"pack_items":items,"state":"pack-estimated","detail":"Routing pack review only; multi-source acquisition not enabled"})
                return
            region=job_region(job)
            url,size,digest=metadata(region)
            if phase=="estimating":
                with self.lock:self.write({**job,"state":"estimated","source_url":url,"size_bytes":size,"digest":digest,"slot":self.slot(),"detail":"Confirm regional PBF download; graph construction needs additional space and RAM"})
                return
            if (url,size,digest)!=(job.get("source_url"),job["size_bytes"],job["digest"]):raise ValueError("Upstream dataset changed; estimate again")
            self.check_space(size)
            with tempfile.TemporaryDirectory(prefix=".pbf-",dir=self.content) as tmp:
                path=Path(tmp)/"data.pbf"
                self.transfer(url,path,size,job)
                with self.lock:self.write({**job,"state":"verifying","bytes":size,"detail":"Checking publisher MD5"})
                if path.stat().st_size!=size:raise ValueError("Dataset size mismatch")
                with path.open("rb") as stream:
                    actual=hashlib.file_digest(stream,lambda:hashlib.md5(usedforsecurity=False)).hexdigest()
                if actual!=digest:raise ValueError("Publisher checksum mismatch; retry after estimating")
                if self.slot()!=job["slot"]:raise ValueError("Storage changed during transfer")
                os.chmod(path,0o644)
                os.link(path,self.content/job["slot"])
            with self.lock:self.write({**job,"state":"complete","bytes":size,"verified_source":source_identity(self.content/job["slot"]),"detail":"Verified PBF staged; install routing for a first graph, or prepare replacement separately"})
        except Exception as exc:
            with self.lock:self.write({**job,"state":"failed","detail":str(exc)[:240]})
