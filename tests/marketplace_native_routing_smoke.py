"""Actual Geofabrik routing-only retry; no substituted provider or checksum."""
import hashlib
import json
import os
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

CORE=Path("/app") if Path(__file__).resolve()==Path("/smoke.py") else Path(__file__).resolve().parents[1]/"core"
sys.path.insert(0,str(CORE))
from routing_downloads import RoutingDownloads, url_for

REGION=os.environ.get("AFTERGRID_ROUTING_REGION","liechtenstein")
assert REGION in {"liechtenstein","us-pacific","us-northeast"}
CAP={"liechtenstein":32*1024**2,"us-pacific":512*1024**2,"us-northeast":2*1024**3}[REGION]

def estimate_region(routing):
    if REGION=="liechtenstein":
        return routing.estimate(REGION)
    # Use native validated discovery, never substitute a PNW pack or a raw URL.
    from geographic_index import fetch, marketplace_snapshot, validate_snapshot, parse, validate_snapshot_manifest
    try:
        rows,_,_=fetch()
        origin="live"
    except (OSError,TimeoutError):
        try:
            commit,_,rows,_=marketplace_snapshot()
            origin="saved:"+commit
        except (OSError,ValueError,TimeoutError):
            # The released core ships the validated snapshot. Discovery only:
            # live provider size/checksum admission still occurs in the native queue.
            directory=CORE/"geography"
            meta=parse((directory/"snapshot.json").read_bytes(),4096)
            size=validate_snapshot_manifest(meta)
            with (directory/"index.json").open("rb") as stream:
                retrieved,rows,_=validate_snapshot(meta,stream.read(size+1))
            origin="bundled:"+retrieved.isoformat()
    label={"us-pacific":"US Pacific","us-northeast":"US Northeast"}[REGION]
    matches=[r for r in rows if r["id"]==REGION and r["name"]==label and r["path"]]
    assert len(matches)==1,"Official combined region unavailable"
    print("Combined discovery origin:",origin,flush=True)
    return routing.estimate_catalog(matches[0])

def managers(root):
    return None,RoutingDownloads(root/"state",root/"routing")

def wait(manager,wanted,seconds=360):
    deadline=time.monotonic()+seconds
    while time.monotonic()<deadline:
        job=manager.read()
        if job["state"]=="failed":raise RuntimeError(str(job))
        if job["state"]==wanted:return job
        time.sleep(.5)
    raise RuntimeError("Regional operation did not complete: "+str(manager.read()))

def prepare_routing(root):
    (root/"state").mkdir()
    (root/"routing").mkdir()
    _,routing=managers(root)
    routing.start()
    try:
        for attempt in range(3):
            estimate_region(routing)
            try:
                estimate=wait(routing,"estimated")
                break
            except RuntimeError:
                detail=routing.read().get("detail","").lower()
                if attempt==2 or not any(x in detail for x in ("network is unreachable","timed out","temporary failure","connection reset")):
                    raise
                if routing.thread:routing.thread.join(timeout=5)
                time.sleep(5*(attempt+1))
        assert 0<estimate["size_bytes"]<=CAP,estimate
        free=shutil.disk_usage(root/"routing").free
        if REGION!="liechtenstein":
            assert free>=4*estimate["size_bytes"]+512*1024**2+1024, "Native graph free-space floor not met"
        started=time.monotonic()
        routing.download()
        wait(routing,"complete",seconds={"liechtenstein":360,"us-pacific":1200,"us-northeast":3660}[REGION])
        print(json.dumps({"region":REGION,"source_url":estimate["source_url"],
            "source_bytes":estimate["size_bytes"],"published_md5":estimate["digest"],
            "download_seconds":round(time.monotonic()-started,1),"free_before_bytes":free}),flush=True)
        assert routing.status()["verified_dataset"]["region"]==REGION
        assert not routing.status()["graph_ready"]
        print("Real routing PBF acquired and verified; no graph activated.",flush=True)
    finally:routing.close()

def verify_routing(root):
    assert {name for _,name in socket.if_nameindex()}=={"lo"}
    _,routing=managers(root)
    source=root/"routing"/"region.osm.pbf"
    subprocess.run(["osmium","fileinfo","-e",str(source)],check=True,timeout=600 if REGION=="us-northeast" else 180)
    job=routing.read()
    with source.open("rb") as stream:
        assert hashlib.file_digest(stream,lambda:hashlib.md5(usedforsecurity=False)).hexdigest()==job["digest"]
    assert routing.status()["verified_dataset"]["region"]==REGION
    assert not routing.status()["graph_ready"]
    print(json.dumps({"routing_region":REGION,"routing_bytes":source.stat().st_size,"routing_graph_ready":False}),flush=True)

if __name__=="__main__":
    root=Path(sys.argv[2]).resolve()
    {"prepare":prepare_routing,"verify":verify_routing}[sys.argv[1]](root)
