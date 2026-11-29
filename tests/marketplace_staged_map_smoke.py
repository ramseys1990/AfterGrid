"""Actual reviewed map preset: marketplace estimate, separate native confirmation,
verified local extent, and disconnected copied-import verification."""
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import time

sys.path.insert(0,"/app")
from map_downloads import MapDownloads, archive_bounds
from marketplace_staged_content_smoke import core, CREDS, PATH
from backup_export import export_database, clear_export

IDENT="community.aftergrid.liechtenstein-map"
SHA="191cf6416d3154f1f64a8bbccf30c31f0763cbe79e0a397404afdd86bafa951b"
COMMIT="4ef2ea66d66e6137c48c1d4bee1bc95a444a5f4e"
BBOX=[9.45,47.04,9.63,47.28]
MAP="/api/admin/maps"

def wait(client,state):
    deadline=time.monotonic()+360
    while time.monotonic()<deadline:
        job=client.request(MAP)
        if job["state"]=="failed":raise RuntimeError(str(job))
        if job["state"]==state:return job
        time.sleep(.5)
    raise RuntimeError("Map operation timeout")

def prepare(root):
    (root/"state").mkdir()
    (root/"state"/"setup-token").write_text("disposable-map-catalog")
    with core(root) as client:
        client.request("/api/setup",{**CREDS,"token":"disposable-map-catalog","server_name":"Map test"},201)
        cache=client.request(PATH+"/refresh",{})["cached"]
        if os.environ.get("AFTERGRID_TEST_PUBLISHED_MAP")=="1":
            assert cache["index"]["catalog"]["revision"]>=3
        else:
            assert cache["commit"]==COMMIT and cache["index"]["catalog"]["revision"]==3
        row=next(x for x in cache["index"]["catalog"]["packages"] if x["manifest"]["id"]==IDENT)
        assert row["manifest_sha256"]==SHA
        assert row["manifest"]["acquisition"]["bbox"]==BBOX
        selection={"id":IDENT,"version":"1.0.0","sha256":SHA,"confirmed":True}
        client.request(PATH+"/estimate",{**selection,"confirmed":False},400)
        client.request(PATH+"/estimate",{**selection,"sha256":"0"*64},409)
        client.request(PATH+"/acquire",selection,409)
        assert client.request(MAP)["state"]=="idle"
        assert client.request(PATH+"/estimate",selection,202)=={"queued":True,"destination":"maps"}
        estimate=wait(client,"estimated")
        assert estimate["bbox"]==BBOX and estimate["build"]=="20261128" and estimate["zoom"]==12
        assert 0<estimate["estimate_bytes"]<=32*1024**2
        assert not (root/"maps"/"region.pmtiles").exists(),"Estimate must not download"
        client.request(MAP+"/download",{},202)
        status=wait(client,"complete")
        assert status["coverage"]["state"]=="verified"
        assert status["coverage"]["bbox"]==BBOX
        assert (root/"maps"/"region.pmtiles").stat().st_size<=32*1024**2
        (root/"expected.json").write_text(json.dumps({"cached":client.request(PATH)["cached"],"selection":selection}))
    exported=export_database(root/"state",1)
    shutil.copytree(exported,root/"export")
    clear_export(root/"state",1)
    print("Real map listing, separate native estimate and download, verified local extent passed.",flush=True)

def verify(root):
    assert {name for _,name in socket.if_nameindex()}=={"lo"}
    restored=root/"restored"
    (restored/"state").mkdir(parents=True)
    (restored/"maps").mkdir()
    shutil.copyfile(root/"export"/"core.sqlite3",restored/"state"/"core.sqlite3")
    path=restored/"maps"/"region.pmtiles"
    shutil.copyfile(root/"maps"/"region.pmtiles",path)
    expected=json.loads((root/"expected.json").read_text())
    with core(restored,offline=True) as client:
        client.request("/api/login",CREDS)
        assert client.request(PATH)["cached"]==expected["cached"]
        assert client.request(PATH)["refresh_allowed"] is False
        assert client.request(MAP)["coverage"]["state"]=="declared"
        client.request(PATH+"/estimate",expected["selection"],409)
        client.request(MAP+"/download",{},409)
    # Explicit native local verification outside recovery write guards.
    manager=MapDownloads(restored/"state",restored/"maps")
    manager.start()
    try:
        manager.verify_local()
        deadline=time.monotonic()+180
        while time.monotonic()<deadline:
            state=manager.read()["state"]
            if state=="failed":raise RuntimeError(str(manager.read()))
            if state=="complete":break
            time.sleep(.5)
        else:raise RuntimeError("Local verification timeout")
        assert manager.status()["coverage"]["state"]=="verified"
        assert archive_bounds(path)["bbox"]==BBOX
    finally:manager.close()
    print("Disconnected copied map re-verification and restored cached preset passed.",flush=True)

if __name__=="__main__":
    if os.environ.get("AFTERGRID_TEST_PUBLISHED_MAP")=="1":
        os.environ["AFTERGRID_TEST_PUBLISHED_CONTENT"]="1"
    else:
        os.environ["AFTERGRID_TEST_MAP_PRESET"]="1"
    {"prepare":prepare,"verify":verify}[sys.argv[1]](Path(sys.argv[2]))
