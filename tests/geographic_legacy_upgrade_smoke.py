"""Disposable old-to-new core compatibility and trusted local import test.

Use the same pinned upstream files as the existing native lifecycle CI.
No provider refresh or network is allowed in either core container.
The local staging directory represents a USB/file copy, not physical USB hardware.
"""
import hashlib
import http.cookiejar
import json
import os
from pathlib import Path
import shutil
import socket
import sqlite3
import subprocess
import sys
import time
import urllib.error
import urllib.request

ROOT=Path("/fixture")
BASE="http://127.0.0.1:18768"
CREDS={"username":"admin","password":"disposable test password"}
MAP="/api/admin/maps"
GEO="/api/admin/geography"
ROUTING="/api/admin/routing-data"


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()


def main(mode):
    assert mode in ("old","new","restart")
    assert {name for _,name in socket.if_nameindex()}=={"lo"}
    env={**os.environ,"AFTERGRID_DATA":str(ROOT/"state"),
         "AFTERGRID_MAP_CONTENT":str(ROOT/"maps"),
         "AFTERGRID_ROUTING_CONTENT":str(ROOT/"routing"),
         "AFTERGRID_KIWIX_CONTENT":str(ROOT/"library"),
         "AFTERGRID_ORIGIN":BASE,"AFTERGRID_SECURE_COOKIE":"false",
         "AFTERGRID_RECOVERY_CORE_ONLY":"0","AFTERGRID_RECOVERY_OFFLINE":"0"}
    proc=subprocess.Popen([sys.executable,"-m","uvicorn","app:app","--host","127.0.0.1",
                           "--port","18768","--log-level","warning"],cwd="/app",env=env)
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),
        urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    def request(path,payload=None,status=200):
        req=urllib.request.Request(BASE+path,data=None if payload is None else json.dumps(payload).encode(),
             headers={"Origin":BASE,"Content-Type":"application/json"} if payload is not None else {})
        try:response=opener.open(req,timeout=10)
        except urllib.error.HTTPError as exc:response=exc
        with response:
            raw=response.read()
            assert response.code==status,(path,response.code,status,raw[:300])
        return json.loads(raw)
    def verified():
        for _ in range(240):
            result=request(MAP)
            if result["state"]=="complete":return result
            if result["state"]=="failed":raise RuntimeError(result)
            time.sleep(.25)
        raise RuntimeError("Native PMTiles verification timed out")
    legacy=ROOT/"maps/region.pmtiles"
    source=ROOT/"routing/region.osm.pbf"
    named=ROOT/"maps/region-usb.pmtiles"
    before={p.name:sha(p) for p in (legacy,source)}
    try:
        for _ in range(100):
            if proc.poll() is not None:raise RuntimeError("Core exited")
            try:
                request("/health");break
            except OSError:time.sleep(.2)
        else:raise RuntimeError("Core startup timed out")
        if mode=="old":
            request("/api/setup",{**CREDS,"token":"disposable-legacy-upgrade",
                    "server_name":"Legacy geographic appliance"},201)
            assert request(MAP)["coverage"]["state"]=="declared"
            request(MAP+"/verify-local",{},202)
            assert verified()["coverage"]["state"]=="verified"
            request(GEO,status=404)
            (ROOT/"legacy-hashes.json").write_text(json.dumps(before))
        else:
            request("/api/login",CREDS)
            assert before==json.loads((ROOT/"legacy-hashes.json").read_text())
            assert request(MAP)["coverage"]["state"]=="verified"
            result=request(GEO+"?q=SC")
            assert result["source"]=="built-in"
            assert any(row["name"]=="South Carolina" for row in result["regions"])
            if mode=="new":
                assert not named.exists()
                shutil.copyfile(ROOT/"import/region.pmtiles",named)
                archives={a["name"]:a for a in request("/api/maps/archives")["archives"]}
                assert archives[legacy.name]["coverage"]["state"]=="verified"
                assert archives[named.name]["coverage"]["state"]=="declared"
                request(MAP+"/verify-archive",{"archive":named.name},202)
                verified()
            archives={a["name"]:a for a in request("/api/maps/archives")["archives"]}
            assert set(archives)=={legacy.name,named.name}
            assert all(a["coverage"]["state"]=="verified" for a in archives.values())
            assert sha(named)==sha(ROOT/"import/region.pmtiles")
            for name in archives:
                req=urllib.request.Request(BASE+"/maps/archive.pmtiles?archive="+name,
                        headers={"Range":"bytes=0-6"})
                with opener.open(req,timeout=10) as response:
                    assert response.status==206 and response.read()==b"PMTiles"
            routing=request(ROUTING)
            assert any(f["name"]==source.name for f in routing["files"])
            assert routing["verified_dataset"] is None and not routing["graph_ready"]
            assert routing["selected_graph_source"] is None
        assert before=={p.name:sha(p) for p in (legacy,source)}
        print("Disconnected geographic compatibility phase passed:",mode,flush=True)
    finally:
        proc.terminate()
        try:proc.wait(timeout=20)
        except subprocess.TimeoutExpired:proc.kill();proc.wait()
    with sqlite3.connect(ROOT/"state/core.sqlite3") as db:
        assert db.execute("PRAGMA integrity_check").fetchone()==("ok",)
        assert db.execute("SELECT username,server_name FROM admin").fetchone()==(
            "admin","Legacy geographic appliance")


if __name__=="__main__":
    main(sys.argv[1])
