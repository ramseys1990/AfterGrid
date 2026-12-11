"""Real portal, worker and native reader on an independent disconnected daemon.

Only CI fixture images of the core/worker are pre-staged. The Kiwix image
arrives exclusively through the production reader package upload/import.
"""
import http.cookiejar
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
import urllib.error
import xml.etree.ElementTree as ET

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from worker import portable_image_admission as admission
from recovery_disconnected_smoke import assert_disconnected
from portable_image_kiwix_smoke import prepare as prepare_reader

BASE="http://127.0.0.1:8080"
NATIVE="http://127.0.0.1:8081"
THEME="overwatch"
NAME="fixture.zim"

def prepare(folder,fixture,ref):
    from core import portable_packages as p,downloads as d
    prepare_reader(folder,fixture,ref)
    repo=Path(__file__).resolve().parents[1]
    package=json.loads((repo/"core/theme-templates.json").read_text())[THEME]
    manifest={"schema_version":1,"type":"content","id":"community.test.portable-fixture","version":"1.0.0",
        "name":"Native test archive","description":"Disposable OpenZIM fixture, not a published pack",
        "publisher":"CI fixture","license":"Test fixture only","attribution":"OpenZIM testing suite",
        "source_url":"https://github.com/openzim/zim-testing-suite","region":"Global","languages":["bel"],
        "category":"knowledge","compatibility":{"content_api":1,"core_min":"0.8.0","core_max_exclusive":"2.1.0"},
        "acquisition":{"kind":"kiwix-zim","mode":"exact","module":"kiwix","key":"/zim/wikipedia/"+NAME,
            "size_bytes":fixture.stat().st_size,"sha256":d.checksum(fixture),"upstream_date":"2017-02-01"}}
    with (folder/"resources.zip").open("xb") as out:
        p.write_archive(out,[p.theme_item(package),(p.content_item(manifest),fixture)],
                        "0.8.26-dev",redistribution_confirmed=True)
    # Separate trusted test-only bootstrap, not a member of either transfer ZIP.
    refs=["aftergrid-core-core","aftergrid-core-worker"]
    ids={x:json.loads(admission.docker("image","inspect","--format","{{json .Id}}",x)) for x in refs}
    admission.docker("image","save","--output",str(folder/"test-core-images.tar"),*refs,timeout=300)
    (folder/"acceptance.json").write_text(json.dumps({"ids":ids,"theme":package,"zim_sha256":d.checksum(fixture)}))

def sha(path):
    import hashlib
    with path.open("rb") as stream:return hashlib.file_digest(stream,"sha256").hexdigest()

def target(folder,ref):
    if os.geteuid()!=0 or not Path("/.dockerenv").is_file() or os.environ.get("AFTERGRID_DISPOSABLE_PORTABLE_TEST")!="1":
        raise RuntimeError("Disposable isolated CI target only")
    assert_disconnected()
    assert not admission.image_ids() and not admission.docker("ps","-aq")
    fixture=json.loads((folder/"acceptance.json").read_text())
    before={name:sha(folder/name) for name in ("reader.zip","resources.zip")}
    admission.docker("image","load","--input",str(folder/"test-core-images.tar"),timeout=300)
    assert admission.image_ids()==set(fixture["ids"].values())
    for tag,ident in fixture["ids"].items():
        assert json.loads(admission.docker("image","inspect","--format","{{json .Id}}",tag))==ident
    repo=Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory(prefix="portable-portal-target-") as tmp:
        root=Path(tmp)
        for name in ("core","worker","modules"):shutil.copytree(repo/name,root/name)
        shutil.copyfile(repo/"compose.yaml",root/"compose.yaml")
        for name in ("data/core","content/kiwix","content/maps","content/routing"):
            p=root/name;p.mkdir(parents=True)
            os.chown(p,10001,10001)
            p.chmod(0o700 if name=="data/core" else 0o755)
        library=root/"content/kiwix/library.xml"
        shutil.copyfile(root/"modules/kiwix/library.xml",library)
        os.chown(library,10001,10001)
        token=secrets.token_hex(24);marker=root/"data/core/setup-token"
        marker.write_text(token);marker.chmod(0o600);os.chown(marker,10001,10001)
        (root/".env").write_text("AFTERGRID_ROOT="+str(root)+"\nAFTERGRID_BIND=127.0.0.1\nAFTERGRID_PORT=8080\nAFTERGRID_ORIGIN="+BASE+"\n")
        cmd=["docker","compose","--project-name","aftergrid-core","--project-directory",str(root),
             "--file",str(root/"compose.yaml"),"--env-file",str(root/".env")]
        jar=http.cookiejar.CookieJar()
        client=urllib.request.build_opener(urllib.request.ProxyHandler({}),urllib.request.HTTPCookieProcessor(jar))
        def api(path,payload=None,expected=200,file=None):
            headers={"Origin":BASE,"Content-Type":"application/json"}
            def call(body):
                request=urllib.request.Request(BASE+path,data=body,headers=headers)
                try:
                    with client.open(request,timeout=300) as response:
                        assert response.status==expected,(path,response.status)
                        return json.load(response)
                except urllib.error.HTTPError as exc:
                    assert exc.code==expected,(path,exc.code,exc.read(300))
                    return json.load(exc)
            if file is not None:
                headers["Content-Type"]="application/zip"
                headers["Content-Length"]=str(file.stat().st_size)
                with file.open("rb") as stream:return call(stream)
            return call(None if payload is None else json.dumps(payload).encode())
        def wait_job(job,limit=600):
            deadline=time.monotonic()+limit
            while time.monotonic()<deadline:
                row=next(j for j in api("/api/admin/jobs") if j["id"]==job)
                if row["state"]=="succeeded":
                    assert row["completed"]==row["total"]
                    return row
                if row["state"] in ("failed","interrupted"):
                    raise AssertionError("Disposable job failed: "+repr(row))
                time.sleep(1)
            raise AssertionError("Disposable job timeout")
        def get_reader(path):
            with client.open(NATIVE+path,timeout=20) as response:return response.read(2*1024*1024)
        def read_native():
            ns="{http://www.w3.org/2005/Atom}"
            entries=ET.fromstring(get_reader("/catalog/v2/entries")).findall(ns+"entry")
            assert len(entries)==1
            href=next(x.get("href") for x in entries[0].findall(ns+"link") if x.get("type")=="text/html")
            assert href.startswith("/") and not href.startswith("//")
            assert b"<html" in get_reader(href).lower()
        try:
            subprocess.run([*cmd,"up","-d","--no-build","--pull","never","--wait","--wait-timeout","120"],check=True,timeout=180)
            api("/api/setup",{"username":"admin","password":secrets.token_hex(24),"token":token,"server_name":"Disconnected CI"},201)
            api("/api/admin/first-run",{"modules":[]},202)
            base="/api/admin/portable-reader"
            data="/api/admin/portable"
            assert api(base)["import"]["size_bytes"] is None
            api(data+"/upload",file=folder/"resources.zip")
            assert api(data+"/review")["reader_ready"] is False
            assert api(base+"/upload",file=folder/"reader.zip")["size_bytes"]==(folder/"reader.zip").stat().st_size
            job=api(base+"/jobs",{"action":"import","confirmed":True},202)["id"]
            result=wait_job(job)
            assert "Download images" not in result["log"]
            assert len(admission.image_ids()-set(fixture["ids"].values()))==1
            reader=next(x for x in api("/api/modules") if x["id"]=="kiwix")
            assert reader["status"]=="running"
            plan=api(data+"/review")
            assert plan["reader_ready"] and plan["fits"] and len(plan["items"])==2
            api(data+"/import",{"fingerprint":plan["fingerprint"],"confirmed":True})
            assert sha(root/"content/kiwix"/NAME)==fixture["zim_sha256"]
            assert api("/api/themes")["packages"]==[fixture["theme"]]
            # Native reader monitor can take a moment to re-read the library.
            for _ in range(60):
                try:read_native();break
                except (OSError,AssertionError,StopIteration):time.sleep(1)
            else:raise AssertionError("Imported archive not readable")
            for action in ("stop","start"):
                wait_job(api("/api/admin/modules/kiwix/"+action,{},202)["id"])
            read_native()
            api(base+"/clear/import",{})
            api(data+"/clear/import",{})
            assert api(base)["import"]["size_bytes"] is None
            assert sha(root/"content/kiwix"/NAME)==fixture["zim_sha256"]
            assert before=={name:sha(folder/name) for name in before}
            assert_disconnected()
            print("Actual disconnected portal acceptance: reader upload, verified native install, resource import, theme, reader HTML, stop/start, cleanup and unchanged source ZIPs passed.")
        finally:
            # Only disposable nested daemon; no host workloads are touched.
            subprocess.run(["docker","compose","--project-name","aftergrid-kiwix","--project-directory",str(root/"modules/kiwix"),
                            "--file",str(root/"modules/kiwix/compose.yaml"),"--env-file",str(root/".env"),"down"],check=False,timeout=120)
            subprocess.run([*cmd,"down","-v"],check=False,timeout=120)

if __name__=="__main__":
    if sys.argv[1]=="prepare":prepare(Path(sys.argv[2]),Path(sys.argv[3]),sys.argv[4])
    elif sys.argv[1]=="target":target(Path(sys.argv[2]),sys.argv[3])
    else:raise SystemExit("prepare or target required")
