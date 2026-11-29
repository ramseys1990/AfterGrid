"""Bounded real map and routing source acceptance, disposable test storage only.
Map coverage is the verified PMTiles header extent, not guaranteed tile coverage.
The routing source is checked separately; no routing graph is built or activated.
"""
import hashlib
import json
import socket
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0,"/app")
from map_downloads import MapDownloads, archive_bounds
from routing_downloads import RoutingDownloads

BUILD="20261128"
BBOX=[9.45,47.04,9.63,47.28]
ZOOM=12
REGION="liechtenstein"
CAP=32*1024**2

def managers(root):
    state=root/"state"
    maps=root/"maps"
    routing=root/"routing"
    return MapDownloads(state,maps),RoutingDownloads(state,routing)

def wait(manager,wanted,seconds=360):
    deadline=time.monotonic()+seconds
    while time.monotonic()<deadline:
        job=manager.read()
        if job["state"]=="failed":raise RuntimeError(str(job))
        if job["state"]==wanted:return job
        time.sleep(.5)
    raise RuntimeError("Regional operation did not complete: "+str(manager.read()))

def prepare(root):
    for name in ("state","maps","routing"):(root/name).mkdir()
    maps,routing=managers(root)
    maps.start()
    routing.start()
    try:
        maps.estimate(BUILD,BBOX,ZOOM)
        estimate=wait(maps,"estimated")
        assert 0<estimate["estimate_bytes"]<=CAP,estimate
        maps.download()
        wait(maps,"complete")
        assert maps.status()["coverage"]["state"]=="verified"
        assert (root/"maps"/"region.pmtiles").stat().st_size<=CAP
        routing.estimate(REGION)
        estimate=wait(routing,"estimated")
        assert 0<estimate["size_bytes"]<=CAP,estimate
        routing.download()
        wait(routing,"complete")
        assert routing.status()["verified_dataset"]["region"]==REGION
        assert not routing.status()["graph_ready"]
        print("Real map archive and routing PBF acquired. No graph activated.")
    finally:
        maps.close()
        routing.close()

def verify(root):
    assert {name for _,name in socket.if_nameindex()}=={"lo"}
    maps,routing=managers(root)
    map_path=root/"maps"/"region.pmtiles"
    source=root/"routing"/"region.osm.pbf"
    subprocess.run(["pmtiles","verify",str(map_path)],check=True,timeout=180)
    subprocess.run(["osmium","fileinfo","-e",str(source)],check=True,timeout=180)
    bounds=archive_bounds(map_path)
    w,s,e,n=bounds["bbox"]
    # A small extract must not be misrepresented as whole-world coverage.
    assert w<BBOX[2] and e>BBOX[0] and s<BBOX[3] and n>BBOX[1]
    assert e-w<2 and n-s<2,bounds
    assert maps.status()["coverage"]["state"]=="verified"
    job=routing.read()
    with source.open("rb") as stream:
        assert hashlib.file_digest(stream,lambda:hashlib.md5(usedforsecurity=False)).hexdigest()==job["digest"]
    assert routing.status()["verified_dataset"]["region"]==REGION
    assert not routing.status()["graph_ready"]
    print(json.dumps({"map_build":BUILD,"requested_bounds":BBOX,"archive_bounds":bounds["bbox"],
        "map_bytes":map_path.stat().st_size,"max_zoom":bounds["max_zoom"],
        "routing_region":REGION,"routing_bytes":source.stat().st_size,"routing_graph_ready":False}))
    # A copied import has a different local identity and must be explicitly checked.
    import shutil
    imported=root/"import"
    imported.mkdir()
    state=root/"import-state"
    state.mkdir()
    shutil.copyfile(map_path,imported/"region.pmtiles")
    restored=MapDownloads(state,imported)
    assert restored.status()["coverage"]["state"]=="declared"
    restored.start()
    try:
        restored.verify_local()
        wait(restored,"complete")
        assert restored.status()["coverage"]["state"]=="verified"
    finally:restored.close()
    print("Offline native map verification, imported archive transition, and routing source validation passed.")

if __name__=="__main__":
    root=Path(sys.argv[2]).resolve()
    if sys.argv[1]=="prepare":prepare(root)
    elif sys.argv[1]=="verify":verify(root)
    else:raise SystemExit("prepare or verify required")
