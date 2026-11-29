"""Install the live first-party package on a reviewed earlier core, then upgrade
and restore inside an isolated Linux network namespace. Test-only data.
"""
import argparse
from contextlib import contextmanager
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

ROOT=Path(__file__).resolve().parents[1]
BASE="http://127.0.0.1:18767"
IDENT="community.aftergrid.expedition"
SHA="d95c328c486eb83de34df2d8d0e636d51b0d25caa941a048fcbd712d30442092"
CREDS={"username":"admin","password":"disposable test password"}
SELECTION={"id":IDENT,"version":"1.0.0","sha256":SHA}

class Client:
    def __init__(self):
        self.opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    def request(self,path,payload=None,status=200,raw=False):
        body=None if payload is None else json.dumps(payload).encode()
        req=urllib.request.Request(BASE+path,data=body,
            headers={"Origin":BASE,"Content-Type":"application/json"} if body is not None else {})
        try:
            response=self.opener.open(req,timeout=60)
        except urllib.error.HTTPError as exc:
            response=exc
        with response:
            data=response.read()
            assert response.code==status,(path,response.code,status,data[:180])
        return data.decode() if raw else json.loads(data)

@contextmanager
def core(source,root,offline=False):
    for name in ("data","kiwix","maps","routing"):
        (root/name).mkdir(parents=True,exist_ok=True)
    env={**os.environ,"AFTERGRID_DATA":str(root/"data"),"AFTERGRID_ORIGIN":BASE,
         "AFTERGRID_WORKER_SOCKET":str(root/"missing.sock"),
         "AFTERGRID_KIWIX_CONTENT":str(root/"kiwix"),
         "AFTERGRID_MAP_CONTENT":str(root/"maps"),
         "AFTERGRID_ROUTING_CONTENT":str(root/"routing"),
         "AFTERGRID_RECOVERY_CORE_ONLY":"0","AFTERGRID_RECOVERY_OFFLINE":str(int(offline)),
         "AFTERGRID_SECURE_COOKIE":"false"}
    proc=subprocess.Popen([sys.executable,"-m","uvicorn","core.app:app","--host","127.0.0.1","--port","18767"],
                          cwd=source,env=env)
    try:
        for _ in range(100):
            if proc.poll() is not None:raise RuntimeError("Disposable core exited")
            try:
                with urllib.request.urlopen(BASE+"/health",timeout=1):break
            except OSError:time.sleep(.2)
        else:raise RuntimeError("Disposable core startup timed out")
        yield Client()
    finally:
        proc.terminate()
        try:proc.wait(timeout=20)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()

def prepare(root,prior):
    (root/"data").mkdir(parents=True,exist_ok=False)
    (root/"data"/"setup-token").write_text("disposable-marketplace-upgrade-token")
    with core(prior,root) as client:
        client.request("/api/setup",{**CREDS,"token":"disposable-marketplace-upgrade-token","server_name":"Upgrade test"},201)
        catalog=client.request("/api/admin/marketplace/refresh",{})["cached"]
        entry=next(e for e in catalog["index"]["catalog"]["packages"] if
                   e["manifest"]["id"]==IDENT and e["manifest"]["version"]=="1.0.0")
        assert entry["manifest"]["artifact"]["sha256"]==SHA
        client.request("/api/admin/marketplace/themes/install",SELECTION,201)
        client.request("/api/admin/themes/default",{"theme":IDENT})
        state={"catalog":client.request("/api/admin/marketplace")["cached"],
               "themes":client.request("/api/themes"),
               "css":client.request("/custom-themes.css",raw=True)}
        assert state["themes"]["default"]==IDENT
        assert len(state["themes"]["packages"])==1
        assert "#A1CE88" in state["css"] and "#365E38" in state["css"]
        (root/"expected.json").write_text(json.dumps(state))
    print("Previous reviewed core installed real Expedition; upgrade fixture saved.")

def assert_disconnected():
    assert {name for _,name in socket.if_nameindex()}=={"lo"},"Expected loopback-only network namespace"
    try:
        with socket.create_connection(("192.0.2.1",443),timeout=2):
            raise AssertionError("External connection succeeded")
    except OSError:
        pass

def check(client,state):
    client.request("/api/login",CREDS)
    assert client.request("/api/themes")==state["themes"]
    assert client.request("/custom-themes.css",raw=True)==state["css"]
    assert client.request("/api/admin/marketplace")["cached"]==state["catalog"]
    assert client.request("/api/admin/marketplace/refresh-policy")=={"enabled":False,"next_at":None}

def verify(root):
    assert_disconnected()
    state=json.loads((root/"expected.json").read_text())
    with core(ROOT,root) as client:
        check(client,state)
        client.request("/api/admin/marketplace/refresh",{},502)
        client.request("/api/admin/marketplace/themes/install",SELECTION,502)
        assert client.request("/api/admin/marketplace")["cached"]==state["catalog"]
        assert client.request("/api/themes")==state["themes"]
    # Export through the existing bounded core backup path after stopping the server.
    sys.path.insert(0,str(ROOT))
    from core.backup_export import export_database, clear_export
    exported=export_database(root/"data",1)
    restored=root/"restored"
    (restored/"data").mkdir(parents=True,exist_ok=False)
    shutil.copyfile(exported/"core.sqlite3",restored/"data"/"core.sqlite3")
    clear_export(root/"data",1)
    with sqlite3.connect(restored/"data"/"core.sqlite3") as con:
        receipt=con.execute("SELECT version,artifact_sha256 FROM marketplace_theme_receipts WHERE id=?",(IDENT,)).fetchone()
        assert receipt==("1.0.0",SHA)
    with core(ROOT,restored,offline=True) as client:
        check(client,state)
        client.request("/api/admin/marketplace/refresh",{},409)
        client.request("/api/admin/marketplace/themes/install",SELECTION,409)
        client.request("/api/admin/marketplace/refresh-policy",{"enabled":True},409)
        assert client.request("/api/admin/marketplace")["refresh_allowed"] is False
    print("Disconnected updated core and restored core preserved catalog, theme, CSS and receipt; no external interface.")

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode",choices=["prepare","verify"])
    parser.add_argument("directory",type=Path)
    parser.add_argument("--prior",type=Path)
    args=parser.parse_args()
    if args.mode=="prepare":
        if not args.prior:parser.error("--prior required for prepare")
        prepare(args.directory.resolve(),args.prior.resolve())
    else:
        verify(args.directory.resolve())
