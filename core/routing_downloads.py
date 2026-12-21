"""Explicit Geofabrik PBF acquisition; never modify an existing graph."""
from datetime import datetime, timezone
from dataclasses import dataclass
import hashlib
import json
import os
import re
import secrets
import shutil
import subprocess
import stat
import tempfile
import threading
import time
import urllib.request
import urllib.error
from pathlib import Path

if __package__:
    from . import hosted_routes
else:
    import hosted_routes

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
    """Exact PBF metadata and native minimum graph disk guard, not a forecast."""
    # modules/routing/build.sh uses df -Pk and strict > comparison.
    # Additional minimum after the source is already staged.
    graph_floor=(3*size//1024+RESERVE//1024+1)*1024
    return {"archive_bytes": size, "peak_additional_bytes": size,
            "reserve_bytes": RESERVE, "required_free_bytes": size + RESERVE,
            "free_bytes": free, "limit_bytes": LIMIT,
            "within_limit": 0 < size <= LIMIT,
            "fits": free is not None and 0 < size <= LIMIT and free >= size + RESERVE,
            "approximate": False, "graph_min_free_after_download_bytes": graph_floor,
            "graph_min_free_now_bytes": size+graph_floor,
            "graph_min_fits": free is not None and 0<size<=LIMIT and free>=size+graph_floor,
            "graph_disk_bytes": None,
            "graph_ram_bytes": None, "backup_additional_bytes": None}


MAX_ROUTING_PACK_REGIONS=4
# Initial bounded native merge pilot; the ordinary single-source 2 GiB cap is unchanged.
PACK_PILOT_LIMIT=32*1024**2
PACK_MERGE_ADDRESS_LIMIT=512*1024**2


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
    peak=total+PACK_PILOT_LIMIT
    # The eventual merged source is not known at estimate time. Use the
    # existing output cap as its conservative maximum, not a graph forecast.
    graph_floor=(3*PACK_PILOT_LIMIT//1024+RESERVE//1024+1)*1024
    graph_now=max(peak+RESERVE,PACK_PILOT_LIMIT+graph_floor)
    return {"transfer_bytes":total,"merge_output_limit_bytes":PACK_PILOT_LIMIT,
            "peak_additional_bytes":peak,"required_free_bytes":peak+RESERVE,
            "reserve_bytes":RESERVE,"free_bytes":free,"within_limit":within,
            "fits":within and free is not None and free>=peak+RESERVE,
            "same_dated_snapshot_candidate":same_date,
            "snapshot_date":dates[0] if same_date else None,
            "pilot_input_limit_bytes":PACK_PILOT_LIMIT,
            "pilot_fits":within and total<=PACK_PILOT_LIMIT and free is not None and free>=peak+RESERVE,
            "merge_ready":False,
            "graph_min_free_after_download_bytes":graph_floor,
            "graph_min_free_now_bytes":graph_now,
            "graph_min_fits":within and total<=PACK_PILOT_LIMIT and free is not None and free>=graph_now,
            "graph_disk_bytes":None,"graph_ram_bytes":None,
            "backup_additional_bytes":None}


def pack_members(job):
    items=job.get("merged_members")
    if not isinstance(items,list) or not 2<=len(items)<=MAX_ROUTING_PACK_REGIONS:
        raise ValueError("Invalid merged routing membership")
    specs=[catalog_region(i) for i in items]
    if len({s.id for s in specs})!=len(specs) or len({s.path for s in specs})!=len(specs):
        raise ValueError("Invalid merged routing membership")
    stamp=job.get("snapshot_timestamp")
    if not isinstance(stamp,str):
        raise ValueError("Missing merged snapshot timestamp")
    datetime.strptime(stamp,"%Y-%m-%dT%H:%M:%SZ")
    if not re.fullmatch(r"[0-9a-f]{64}",job.get("merged_sha256") or ""):
        raise ValueError("Missing merged source digest")
    for item,spec in zip(items,specs):
        if not re.fullmatch(r"[0-9a-f]{32}",item.get("digest") or ""):
            raise ValueError("Invalid source checksum")
        if item.get("source_url")!=url_for(spec) and dated_url(spec,item.get("source_url"))!=item.get("source_url"):
            raise ValueError("Invalid source URL")
        if type(item.get("size_bytes")) is not int or not 0<item["size_bytes"]<=PACK_PILOT_LIMIT:
            raise ValueError("Invalid source size")
    if sum(item["size_bytes"] for item in items)>PACK_PILOT_LIMIT:
        raise ValueError("Invalid source size")
    return specs


def receipt_label(job):
    if job.get("merged_members") is not None:
        return "Merged routing pack ("+", ".join(s.name for s in pack_members(job))+")"
    return region_label(job_region(job))


RECEIPT_KEYS=("region","source_url","digest","size_bytes","verified_source","catalog",
              "merged_members","snapshot_timestamp","merged_sha256")


def source_identity(path):
    info=path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_size<=0:
        raise ValueError("Invalid routing source")
    return [info.st_dev,info.st_ino,info.st_size,info.st_mtime_ns]

def verified_source(content,job):
    if job.get("state")!="complete" or job.get("slot") not in ("region.osm.pbf","incoming.osm.pbf"):
        return None
    try:
        label=receipt_label(job)
        if source_identity(content/job["slot"])!=job.get("verified_source"):
            return None
    except (OSError,ValueError):
        return None
    return {"region":job["region"],"name":label,"slot":job["slot"]}

def retained_receipts(content, job):
    """Bounded two-slot receipt inventory. Identity changes revoke verification.

    A receipt certifies the downloaded source, not the graph made from it.
    Legacy last-job receipts are admitted only through the same identity check.
    """
    raw = job.get("source_receipts")
    records = dict(raw) if isinstance(raw, dict) else {}
    if verified_source(content, job):
        records[job["slot"]] = {k: job.get(k) for k in
            RECEIPT_KEYS}
    valid = {}
    for slot in ("region.osm.pbf", "incoming.osm.pbf"):
        receipt = records.get(slot)
        if not isinstance(receipt, dict):
            continue
        try:
            receipt_label(receipt)
            identity = source_identity(content / slot)
            if receipt.get("verified_source") != identity:
                continue
        except (OSError, ValueError):
            continue
        valid[slot] = {k: receipt.get(k) for k in
            RECEIPT_KEYS}
    return valid


def graph_source_proof(content,graph,receipts):
    """Link a prepared graph to a still-verified local source.

    Old graphs have no proof. A digest marker binds the build to source
    bytes, not tile completeness, active service health or route coverage.
    Never hash a multi-GB file during portal polling.
    """
    slot={"tiles":"region.osm.pbf","tiles-next":"incoming.osm.pbf"}.get(graph)
    if slot is None:return None
    folder=content/graph
    marker=folder/".aftergrid-source"
    ready=folder/".aftergrid-ready"
    try:
        if folder.is_symlink() or ready.is_symlink() or not ready.is_file() or marker.is_symlink():
            return None
        if not stat.S_ISREG(marker.lstat().st_mode):return None
        with marker.open("rb") as stream:
            raw=stream.read(160)
        match=re.fullmatch(rb"([1-9][0-9]{0,11}) ([a-f0-9]{64}) ([a-f0-9]{32})\n",raw)
        receipt=receipts.get(slot)
        if not match or not receipt:return None
        if int(match[1])!=source_identity(content/slot)[2] or int(match[1])!=receipt["size_bytes"]:
            return None
        if receipt.get("merged_members") is not None:
            if receipt.get("merged_sha256")!=match[2].decode("ascii"):return None
        elif receipt.get("digest")!=match[3].decode("ascii"):
            return None
        return {"slot":graph,"source_slot":slot,"region":receipt["region"],"name":receipt_label(receipt),
                "size_bytes":int(match[1])}
    except (OSError,ValueError,KeyError,TypeError):
        return None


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
            location=exc.headers.get("Location")
            # Geofabrik can advertise its snapshot with an HTTP Location.
            # Use it only as a same-host path hint and request HTTPS explicitly.
            http_host="http://"+HOST.removeprefix("https://")
            if isinstance(location,str) and location.startswith(http_host+"/"):
                location=HOST+location.removeprefix(http_host)
            url=dated_url(region,location)
        finally:exc.close()
        # No further redirects permitted, including the checksum response.
        with head(url) as r:
            size=int(r.headers.get("Content-Length","0"))
    if size<=0:raise ValueError("Dataset size unavailable; estimate again")
    if size>LIMIT:
        # Metadata-only review: report actual source size without fetching
        # checksum or body, or admitting an oversized dataset.
        snapshot=re.search(r"-([0-9]{6})[.]osm[.]pbf$",url)
        date_label="; snapshot "+datetime.strptime("20"+snapshot[1],"%Y%m%d").date().isoformat() if snapshot else ""
        raise ValueError(f"Dataset is {size/1024**3:.2f} GiB{date_label}; current routing limit is 2 GiB. Choose a smaller region.")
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
        # Persist only the latest result alongside the existing operation record.
        # A fresh terminal write is a distinct result; nonterminal states clear it.
        job.pop("notification_id", None)
        job.pop("notification_time", None)
        if job.get("state") in {"complete", "pack-complete", "failed"}:
            job["notification_id"] = secrets.token_hex(32)
            job["notification_time"] = int(time.time())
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

    def needs_region(self):
        """Only start a guided download for an empty initial slot."""
        with self.lock:
            if self.selected() != "tiles":
                return False
            return not any(p.exists() or p.is_symlink() for p in
                           (self.content/"region.osm.pbf", self.content/"tiles"))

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
                        archives.append({"name":folder.name,"complete":any(hosted_routes.proof(folder/g) or ((folder/g/".aftergrid-ready").is_file() and (folder/p).is_file()) for g,p in (("tiles","region.osm.pbf"),("tiles-next","incoming.osm.pbf")))})
            original=ready("tiles")
            candidate=ready("tiles-next")
            receipts=retained_receipts(self.content,job)
            graph_sources=[proof for graph in ("tiles","tiles-next")
                           if (proof:=hosted_routes.proof(self.content/graph) or graph_source_proof(self.content,graph,receipts)) is not None]
            verified_sources = [
                {"region": receipt["region"], "name": receipt_label(receipt),
                 "slot": slot, "size_bytes": receipt["size_bytes"]}
                for slot, receipt in receipts.items()
            ]
            return {**{k:v for k,v in job.items() if k not in ("verified_source","source_receipts")}, "verified_sources": verified_sources, "verified_graph_sources":graph_sources,
                    "selected_graph_source":next((p for p in graph_sources if p["slot"]==selected),None),
                    "verified_dataset":verified_source(self.content,job),"files":files,"free_bytes":free,"graph_ready":(original if selected=="tiles" else candidate if selected=="tiles-next" else False),
                    "storage_estimate":storage_estimate(job["size_bytes"],free) if job.get("state")=="estimated" else None,
                    "pack_storage_estimate":(hosted_routes.estimate(free) if job.get("prebuilt") else pack_storage_estimate(job["pack_items"],free)) if job.get("state")=="pack-estimated" else None,
                    "selected_slot":selected,"original_ready":original,"candidate_ready":candidate,
                    "candidate_occupied":(self.content/"tiles-next").exists() or (self.content/"tiles-next").is_symlink(),
                    "original_occupied":(self.content/"tiles").exists() or (self.content/"tiles").is_symlink(),
                    "archives":archives,
                    "regions":[{"id":i,"name":v[0]} for i,v in REGIONS.items()]}

    def launch(self,job,phase):
        self.write({**job,"state":phase,"detail":phase.capitalize(),"bytes":0})
        self.thread=threading.Thread(target=self.execute,args=(job,phase),daemon=True)
        self.thread.start()

    def estimate(self,region,catalog_id=None):
        url_for(region)
        with self.lock:
            if self.read()["state"] in ACTIVE:raise ValueError("Routing download already active")
            self.slot()
            token=secrets.token_hex(16)
            self.launch({"region":region,"estimate_token":token,**({"catalog_id":catalog_id} if catalog_id else {})},"estimating")
            return token

    def estimate_catalog(self,row):
        spec=catalog_region(row)
        # Keep existing seven-key jobs compatible when the provider path is
        # the same, regardless of catalog ID.
        legacy=next((ident for ident in REGIONS if url_for(ident)==url_for(spec)),None)
        if legacy is not None:
            return self.estimate(legacy,spec.id)
        with self.lock:
            if self.read()["state"] in ACTIVE:
                raise ValueError("Routing download already active")
            self.slot()
            token=secrets.token_hex(16)
            self.launch({"region":spec.id,"catalog":{"id":spec.id,"name":spec.name,"path":spec.path},"estimate_token":token},"estimating")
            return token

    def estimate_pack(self,rows):
        if not 2<=len(rows)<=MAX_ROUTING_PACK_REGIONS:
            raise ValueError("Choose 2–4 routing regions per review")
        specs=[catalog_region(row) for row in rows]
        if len({s.id for s in specs})!=len(specs) or len({s.path for s in specs})!=len(specs):
            raise ValueError("Duplicate routing source")
        with self.lock:
            if self.read()["state"] in ACTIVE:raise ValueError("Routing download already active")
            token=secrets.token_hex(16)
            self.launch({"operation":"estimate-pack","pack_token":token,"slot":self.slot(),"pack_items":[{"id":s.id,"name":s.name,"path":s.path} for s in specs]},"estimating")
            return token

    def download_pack(self,token):
        with self.lock:
            job=self.read()
            if job.get("state")!="pack-estimated" or token!=job.get("pack_token"):
                raise ValueError("Review the current routing pack estimate first")
            if self.slot()!=job.get("slot"):
                raise ValueError("Storage changed; estimate again")
            if job.get("prebuilt"):
                if not hosted_routes.matches(job["pack_items"]) or not hosted_routes.estimate(shutil.disk_usage(self.content).free)["fits"]:
                    raise ValueError("Review the prebuilt region and storage again")
                self.launch({**job,"operation":"download-prebuilt"},"downloading")
                return
            if not pack_storage_estimate(job["pack_items"],shutil.disk_usage(self.content).free)["pilot_fits"]:
                raise ValueError("Routing merge pilot requires at most 32 MiB total input and sufficient free space")
            self.launch({**job,"operation":"download-pack"},"downloading")

    def native(self,args,seconds=120,capture=False):
        # Native tooling stays bounded, offline and within the existing
        # core process; no shell, no unrestricted filenames, no new service.
        stage={"fileinfo":"snapshot metadata","merge":"merge","add-locations-to-ways":"node reference validation"}.get(args[1],"validation")
        with tempfile.TemporaryFile() as output, tempfile.TemporaryFile() as diagnostics:
            proc=subprocess.Popen(["prlimit","--as="+str(PACK_MERGE_ADDRESS_LIMIT),
                "--fsize="+str(PACK_PILOT_LIMIT),"--",*args],
                env={**os.environ,"OSMIUM_POOL_THREADS":"2"},
                stdout=output if capture else subprocess.DEVNULL,stderr=diagnostics)
            deadline=time.monotonic()+seconds
            try:
                while proc.poll() is None:
                    if self.stop.wait(.2) or time.monotonic()>deadline:
                        raise ValueError("Native routing merge interrupted or timed out")
                    if shutil.disk_usage(self.content).free<RESERVE//2:
                        raise ValueError("Routing merge storage reserve reached")
                if proc.returncode:
                    diagnostics.seek(0)
                    detail=diagnostics.read(2048).lower()
                    reason="memory limit or allocation" if any(s in detail for s in (b"memory",b"bad_alloc",b"allocat")) else "missing node reference" if b"not found" in detail or b"missing" in detail else "native command failed"
                    raise ValueError("Native routing "+stage+" failed ("+reason+")")
                if capture:
                    output.seek(0)
                    value=output.read(129)
                    if len(value)>128:raise ValueError("Invalid source snapshot metadata")
                    return value.decode("ascii").strip()
            finally:
                if proc.poll() is None:proc.kill();proc.wait()

    def validate_way_refs(self,path):
        self.native(["osmium","add-locations-to-ways","--index-type=sparse_mem_array",
                     "--output-format=pbf","--output=-",str(path)])

    def acquire_pack(self,job):
        items=job["pack_items"]
        if self.slot()!=job["slot"] or not pack_storage_estimate(items,shutil.disk_usage(self.content).free)["pilot_fits"]:
            raise ValueError("Routing pack no longer fits or storage changed")
        stamps=[]
        with tempfile.TemporaryDirectory(prefix=".pbf-pack-",dir=self.content) as tmp:
            inputs=[]
            for index,item in enumerate(items):
                if self.stop.is_set():raise ValueError("Routing pack interrupted")
                spec=catalog_region(item)
                if metadata(spec)!=(item["source_url"],item["size_bytes"],item["digest"]):
                    raise ValueError("Upstream dataset changed; estimate again")
                path=Path(tmp)/f"source-{index}.osm.pbf"
                self.transfer(item["source_url"],path,item["size_bytes"],{**job,"current_region":item["name"]})
                if source_identity(path)[2]!=item["size_bytes"]:
                    raise ValueError("Dataset size mismatch")
                with path.open("rb") as stream:
                    actual=hashlib.file_digest(stream,lambda:hashlib.md5(usedforsecurity=False)).hexdigest()
                if actual!=item["digest"]:raise ValueError("Publisher checksum mismatch")
                stamp=self.native(["osmium","fileinfo","-g","header.option.osmosis_replication_timestamp",str(path)],capture=True)
                try:datetime.strptime(stamp,"%Y-%m-%dT%H:%M:%SZ")
                except (ValueError,TypeError):raise ValueError("Missing exact source replication timestamp") from None
                stamps.append(stamp)
                if len(set(stamps))!=1:raise ValueError("Source replication timestamps differ; use one combined extract")
                inputs.append(str(path))
            with self.lock:self.write({**job,"state":"verifying","detail":"Merging verified sources from identical replication timestamp"})
            output=Path(tmp)/"merged.osm.pbf"
            self.native(["osmium","merge",*inputs,"-o",str(output)])
            # Native strict node-location lookup detects missing way-node
            # references with a sparse index instead of a highest-ID bitset.
            # Discard the validation-only output; retain original merged IDs
            # and bytes, and do not ignore missing nodes.
            self.validate_way_refs(output)
            size=source_identity(output)[2]
            if not 0<size<=PACK_PILOT_LIMIT or self.stop.is_set() or self.slot()!=job["slot"]:
                raise ValueError("Merged output exceeds pilot cap or storage changed")
            with output.open("rb") as stream:sha=hashlib.file_digest(stream,"sha256").hexdigest()
            receipt={**job,"region":"merged-pack","merged_members":items,"snapshot_timestamp":stamps[0],
                "merged_sha256":sha,"size_bytes":size}
            pack_members(receipt)
            os.chmod(output,0o644)
            os.link(output,self.content/job["slot"])
            with self.lock:self.write({**receipt,"state":"complete","verified_source":source_identity(self.content/job["slot"]),
                "detail":"Merged routing source verified and staged; prepare graph separately"})

    def download(self,token=None):
        with self.lock:
            job=self.read()
            if job["state"]!="estimated":raise ValueError("Estimate the selected dataset first")
            if token is not None and token!=job.get("estimate_token"):
                raise ValueError("Navigation estimate changed; check the selected area again")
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

    def acquire_prebuilt(self, job):
        def progress(done):
            if self.stop.is_set():
                raise ValueError("Interrupted")
            with self.lock:
                self.write({**job,"state":"downloading","bytes":done,
                            "detail":"Downloading prebuilt routes"})
        target = {"region.osm.pbf":"tiles","incoming.osm.pbf":"tiles-next"}[job["slot"]]
        with tempfile.TemporaryDirectory(prefix=".routes-",dir=self.content) as cache:
            package = hosted_routes.download(cache, hosted_routes.AREAS, progress)
            with self.lock:
                if self.slot()!=job["slot"]:
                    raise ValueError("Routing slot changed")
                self.write({**job,"state":"verifying","bytes":hosted_routes.TRANSFER,
                            "detail":"Checking prebuilt routes"})
            hosted_routes.stage(self.content, package, target, self.stop.is_set)
        with self.lock:
            self.write({**job,"state":"complete","bytes":hosted_routes.TRANSFER,
                        "hosted_slot":target,"detail":"Prebuilt routes verified"})

    def execute(self,job,phase):
        try:
            if job.get("operation")=="download-prebuilt":
                self.acquire_prebuilt(job)
                return
            if job.get("operation")=="download-pack":
                self.acquire_pack(job)
                return
            if job.get("operation")=="estimate-pack":
                if hosted_routes.matches(job["pack_items"]):
                    with self.lock:
                        self.write({**job,"state":"pack-estimated","prebuilt":True,
                                    "detail":"Prebuilt Carolinas and Georgia routes · December 20, 2026"})
                    return
                items=[]
                for row in job["pack_items"]:
                    if self.stop.is_set():raise ValueError("Routing pack estimate interrupted")
                    spec=catalog_region(row)
                    url,size,digest=metadata(spec)
                    items.append({**row,"source_url":url,"size_bytes":size,"digest":digest})
                    with self.lock:self.write({**job,"state":"estimating","detail":f"Estimated {len(items)} of {len(job['pack_items'])} routing regions"})
                with self.lock:self.write({**job,"pack_items":items,"state":"pack-estimated","detail":"Review routing pack; bounded merge requires exact matching source timestamps"})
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
            detail = "Prebuilt routes could not be verified or saved. Check storage and connection." if job.get("prebuilt") else str(exc)[:240]
            with self.lock:self.write({**job,"state":"failed","detail":detail})
