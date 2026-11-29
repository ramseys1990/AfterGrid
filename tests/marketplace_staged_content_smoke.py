"""Exercise staged content catalog through real API and native queue.
Only the Git ref (review candidate, not yet published) and worker readiness
boundary are substituted. GitHub and Kiwix transfers, SQLite, native reader,
export and restore are real. No production Docker socket or appliance access.
"""
from contextlib import contextmanager
import http.cookiejar
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request

sys.path.insert(0,"/app")
from backup_export import export_database, clear_export
from downloads import Downloads
from marketplace_native_content_smoke import CANDIDATES, wait_complete, assert_archives, verify as verify_library

BASE="http://127.0.0.1:18767"
COMMIT="a86a39fabeabe7617b4792cf3f55f5926341cdde"
CREDS={"username":"admin","password":"disposable test password"}
PATH="/api/admin/marketplace/content"

class Client:
    def __init__(self):
        self.opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    def request(self,path,payload=None,status=200):
        body=None if payload is None else json.dumps(payload).encode()
        req=urllib.request.Request(BASE+path,data=body,
            headers={"Origin":BASE,"Content-Type":"application/json"} if body is not None else {})
        try:response=self.opener.open(req,timeout=90)
        except urllib.error.HTTPError as exc:response=exc
        with response:
            raw=response.read()
            assert response.code==status,(path,response.code,status,raw[:300])
        return json.loads(raw)

def serve():
    import app as app_module
    import marketplace
    import uvicorn
    # Only the explicitly reviewed draft ref changes. Native HTTPS paths and
    # validation remain untouched. No arbitrary URL or injected catalog bytes.
    if os.environ.get("AFTERGRID_TEST_MAP_PRESET")=="1":
        marketplace.resolve_commit=lambda:"4ef2ea66d66e6137c48c1d4bee1bc95a444a5f4e"
    elif os.environ.get("AFTERGRID_TEST_PUBLISHED_CONTENT")!="1":
        marketplace.resolve_commit=lambda:COMMIT
    def worker(path,payload=None,timeout=20):
        if path=="/modules" and payload is None:
            return 200,[{"id":"kiwix","status":"running","name":"Kiwix",
                "description":"Disposable reader boundary","category":"knowledge","port":8081}]
        raise app_module.WorkerUnavailable("No worker mutation in this test")
    app_module.call=worker
    uvicorn.run(app_module.create_app(),host="127.0.0.1",port=18767,log_level="warning")

@contextmanager
def core(root,offline=False):
    for name in ("state","library","maps","routing"):(root/name).mkdir(parents=True,exist_ok=True)
    env={**os.environ,"AFTERGRID_DATA":str(root/"state"),
         "AFTERGRID_KIWIX_CONTENT":str(root/"library"),"AFTERGRID_MAP_CONTENT":str(root/"maps"),
         "AFTERGRID_ROUTING_CONTENT":str(root/"routing"),"AFTERGRID_ORIGIN":BASE,
         "AFTERGRID_SECURE_COOKIE":"false","AFTERGRID_RECOVERY_CORE_ONLY":"0",
         "AFTERGRID_RECOVERY_OFFLINE":str(int(offline))}
    proc=subprocess.Popen([sys.executable,__file__,"serve"],env=env)
    try:
        for _ in range(100):
            if proc.poll() is not None:raise RuntimeError("Disposable core exited")
            try:
                with urllib.request.urlopen(BASE+"/health",timeout=1):break
            except OSError:time.sleep(.2)
        else:raise RuntimeError("Core startup timeout")
        yield Client()
    finally:
        proc.terminate()
        try:proc.wait(timeout=20)
        except subprocess.TimeoutExpired:proc.kill();proc.wait()

def prepare(root):
    state=root/"state"
    state.mkdir()
    (state/"setup-token").write_text("disposable-content-catalog")
    expected={key:(size,digest) for key,size,digest in CANDIDATES}
    with core(root) as client:
        client.request("/api/setup",{**CREDS,"token":"disposable-content-catalog","server_name":"Content test"},201)
        assert client.request(PATH)["status"]=="empty"
        cached=client.request(PATH+"/refresh",{})["cached"]
        published=os.environ.get("AFTERGRID_TEST_PUBLISHED_CONTENT")=="1"
        if not published:assert cached["commit"]==COMMIT
        catalog=cached["index"]["catalog"]
        assert catalog["revision"]>=2 if published else catalog["revision"]==2
        selections=[]
        for row in catalog["packages"]:
            m=row["manifest"]
            a=m["acquisition"]
            if a["kind"]!="kiwix-zim" or a["key"] not in expected:continue
            assert (a["size_bytes"],a["sha256"])==expected[a["key"]]
            selections.append({"id":m["id"],"version":m["version"],"sha256":row["manifest_sha256"],"confirmed":True})
        assert len(selections)==len(expected)
        for payload in selections:
            client.request(PATH+"/acquire",{**payload,"confirmed":False},400)
            client.request(PATH+"/acquire",{**payload,"sha256":"0"*64},409)
        assert client.request("/api/admin/content/downloads")==[]
        for payload in selections:
            client.request(PATH+"/acquire",payload,202)
        wait_complete(Downloads(state,root/"library"))
        assert_archives(root/"library")
        assert len(client.request("/api/admin/content/local")["files"])==2
        (root/"expected.json").write_text(json.dumps({"cached":client.request(PATH)["cached"],"selections":selections}))
    exported=export_database(state,1)
    target=root/"export"
    shutil.copytree(exported,target)
    clear_export(state,1)
    print("Actual "+("published main-ref" if published else "draft")+" GitHub index, native API admission, pinned downloads and recovery export passed.",flush=True)

def verify(root):
    # Existing independent no-network restore/removal/read test copies the
    # native archive bytes and export envelope into a distinct directory.
    verify_library(root)
    restored=root/"restored"
    shutil.copyfile(root/"export"/"core.sqlite3",restored/"state"/"core.sqlite3")
    expected=json.loads((root/"expected.json").read_text())
    with core(restored,offline=True) as client:
        client.request("/api/login",CREDS)
        status=client.request(PATH)
        assert status["cached"]==expected["cached"]
        assert status["refresh_allowed"] is False
        assert len(client.request("/api/admin/content/local")["files"])==2
        client.request(PATH+"/refresh",{},409)
        for payload in expected["selections"]:
            client.request(PATH+"/acquire",payload,409)
        assert_archives(restored/"library")
    print("Disconnected restored marketplace catalog, actual native library and recovery guards passed.",flush=True)

if __name__=="__main__":
    if sys.argv[1]=="serve":serve()
    elif sys.argv[1]=="prepare":prepare(Path(sys.argv[2]))
    elif sys.argv[1]=="verify":verify(Path(sys.argv[2]))
    else:raise SystemExit("Unknown test mode")
