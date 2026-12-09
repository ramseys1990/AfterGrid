"""Disposable hosted-runner acceptance of the real published starter collection.

No fixture substitution for upstream catalog, official archive metadata, ZIM
bytes, theme download, native queue or reader. Intentionally corrupt only a
new disposable partial to test the existing explicit retry path.
"""
import hashlib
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
import urllib.parse
import xml.etree.ElementTree as ET

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import recovery_assets as assets

BASE="http://127.0.0.1:8080"
PREFIX="/api/admin/marketplace/collections"
COLLECTION="community.aftergrid.offline-reference-starter"
THEME="community.aftergrid.expedition"
THEME_HASH="d95c328c486eb83de34df2d8d0e636d51b0d25caa941a048fcbd712d30442092"
PACKS={
    "wikipedia_en_knots_maxi_2026-10.zim":(14093352,"29a3ffa52a725d0ef9dd5359d27b864ec8454c61430c0bfb15fd1929f4b73390"),
    "wikipedia_en_climate-change_mini_2026-10.zim":(12143778,"dbcc313b4dd30cf7abbb1e6481c493d82937262158ea97624ca879a0bcf98b67"),
}
def docker(*args):
    return subprocess.check_output(["docker",*args],text=True,timeout=120).strip()
def checksum(path):
    with path.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def wait(fn,seconds=300):
    deadline=time.monotonic()+seconds
    while time.monotonic()<deadline:
        value=fn()
        if value:return value
        time.sleep(2)
    raise AssertionError("Native collection acceptance timed out")

def main():
    if os.geteuid()!=0 or os.environ.get("AFTERGRID_DISPOSABLE_COLLECTION_TEST")!="1":
        raise RuntimeError("Disposable CI only")
    if docker("ps","-aq") or any(x.startswith("aftergrid-") for x in docker("network","ls","--format","{{.Name}}").splitlines()) or any(x.startswith("aftergrid-") for x in docker("volume","ls","--format","{{.Name}}").splitlines()):
        raise RuntimeError("Expected empty disposable Docker environment")
    source=Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory(prefix="aftergrid-collection-ci-") as temp:
        root=Path(temp)/"appliance";root.mkdir()
        for name in assets.SOURCE_DIRS:shutil.copytree(source/name,root/name)
        for name in assets.TOP_FILES:
            if (source/name).is_file():shutil.copy2(source/name,root/name)
        (root/".env").write_text("AFTERGRID_BIND=127.0.0.1\nAFTERGRID_PORT=8080\nAFTERGRID_ORIGIN="+BASE+"\nAFTERGRID_ROOT="+str(root)+"\n")
        for name in ("data/core","content/kiwix","content/maps","content/routing"):
            p=root/name;p.mkdir(parents=True);p.chmod(0o700 if name=="data/core" else 0o755);os.chown(p,10001,10001)
        content=root/"content/kiwix"
        shutil.copyfile(root/"modules/kiwix/library.xml",content/"library.xml")
        os.chown(content/"library.xml",10001,10001)
        token=secrets.token_hex(24);p=root/"data/core/setup-token";p.write_text(token);p.chmod(0o600);os.chown(p,10001,10001)
        cmd=["docker","compose","--project-name","aftergrid-core","--project-directory",str(root),"--file",str(root/"compose.yaml"),"--env-file",str(root/".env")]
        native=["docker","compose","--project-name","aftergrid-kiwix","--project-directory",str(root/"modules/kiwix"),"--file",str(root/"modules/kiwix/compose.yaml"),"--env-file",str(root/".env")]
        jar=http.cookiejar.CookieJar()
        client=urllib.request.build_opener(urllib.request.ProxyHandler({}),urllib.request.HTTPCookieProcessor(jar))
        def api(path,payload=None,expected=200):
            req=urllib.request.Request(BASE+path,data=None if payload is None else json.dumps(payload).encode(),
                headers={"Origin":BASE,"Content-Type":"application/json"})
            try:
                with client.open(req,timeout=180) as res:
                    assert res.status==expected,(path,res.status)
                    return json.load(res)
            except urllib.error.HTTPError as exc:
                assert exc.code==expected,(path,exc.code,exc.read(400))
                return json.load(exc)
        def run(*args):subprocess.run([*cmd,*args],check=True,timeout=180)
        try:
            run("up","-d","--no-build","--pull","never","--wait","--wait-timeout","120")
            api("/api/setup",{"username":"admin","password":secrets.token_hex(24),"token":token,"server_name":"Collection CI"},201)
            api("/api/admin/first-run",{"modules":[]},202)
            try:
                index=api(PREFIX+"/refresh",{})["cached"]["index"]
            except Exception:
                # Capture only the fixed, sanitized diagnostic, not arbitrary
                # container logs (which can contain private runtime data).
                result=subprocess.run([*cmd,"logs","--no-color","--tail","100","core"],
                    capture_output=True,text=True,timeout=20,check=False)
                import re
                for line in (result.stdout+"\n"+result.stderr).splitlines():
                    match=re.search(r"Collection refresh failure: stage=(?:cached indexes|branch reference|collection index|theme index|content index|theme manifest|cache transaction) kind=(?:http|timeout|sqlite|transport|io|validation) http_status=(?:0|[1-5][0-9]{2})$",line)
                    if match:print(match.group(0),flush=True)
                raise
            # Review the newest listed compatible revision; the exact ZIM
            # identities below remain pinned, regardless of manifest revisions.
            version=lambda v:tuple(map(int,v.split(".")))
            current=version(api("/api/status")["version"].removesuffix("-dev"))
            # Validate the whole published catalog for the candidate release, then
            # exercise one representative collection end to end as before.
            if current >= (1,3,0):
                themes=api("/api/admin/marketplace")["cached"]
                content_catalog=api("/api/admin/marketplace/content")["cached"]
                assert themes and content_catalog
                for catalog in (themes["index"],content_catalog["index"],index):
                    for row in catalog["catalog"]["packages"]:
                        compat=row["manifest"]["compatibility"]
                        assert version(compat["core_min"])<=current<version(compat["core_max_exclusive"]),row["manifest"]["id"]
                print("All published Marketplace entries compatible with target core.",flush=True)
            entries=[e for e in index["catalog"]["packages"] if e["manifest"]["id"]==COLLECTION
                and version(e["manifest"]["compatibility"]["core_min"])<=current<version(e["manifest"]["compatibility"]["core_max_exclusive"])]
            assert entries,"No compatible published starter collection"
            entry=max(entries,key=lambda e:version(e["manifest"]["version"]))
            selected={"id":COLLECTION,"version":entry["manifest"]["version"],"sha256":entry["manifest_sha256"]}
            query=urllib.parse.urlencode({**selected,"optional":THEME})
            def review():return api(PREFIX+"/review?"+query)
            def submit(plan,expected=202):return api(PREFIX+"/install",{**selected,"optional":[THEME],"fingerprint":plan["fingerprint"],"confirmed":True},expected)
            plan=review()
            assert plan["action"]=="install prerequisite" and plan["modules"]==["kiwix"] and plan["transfer_bytes"]==26237730,plan
            job=submit(plan)["job"]["id"]
            submit(plan,409)
            def ready():
                row=next(j for j in api("/api/admin/jobs") if j["id"]==job)
                if row["state"] in ("failed","interrupted"):raise AssertionError("Native Kiwix installation failed")
                return row["state"]=="succeeded"
            wait(ready)
            assert review()["action"]=="install resources"
            # Force a real checksum failure on just one archive. Do not alter
            # the other archive, source metadata or native download behavior.
            bad=content/"wikipedia_en_climate-change_mini_2026-10.zim.part"
            with bad.open("wb") as out:out.truncate(PACKS[bad.name.removesuffix(".part")][0])
            os.chown(bad,10001,10001)
            plan=review();result=submit(plan)
            assert len(result["queued"])==2 and result["themes"]==[THEME],result
            def rows():
                return {x["name"]:x for x in api("/api/admin/content/downloads")}
            def first_finished():
                current=rows()
                if set(PACKS)<=current.keys() and all(current[x]["state"] in ("failed","complete") for x in PACKS):return current
            first=wait(first_finished,480)
            good=content/"wikipedia_en_knots_maxi_2026-10.zim"
            assert first[good.name]["state"]=="complete" and first[bad.name.removesuffix(".part")]["state"]=="failed",first
            original=(good.stat().st_ino,good.stat().st_mtime_ns,checksum(good))
            assert original[2]==PACKS[good.name][1]
            assert bad.is_file() and not (content/bad.name.removesuffix(".part")).exists()
            # Existing native policy requires explicit removal of a bad partial.
            bad.unlink()
            plan=review();assert plan["storage"]["new_transfer_bytes"]==12143778,plan
            result=submit(plan)
            assert result["queued"]==["/zim/wikipedia/"+bad.name.removesuffix(".part")] and result["themes"]==[],result
            wait(lambda:all(rows().get(x,{}).get("state")=="complete" for x in PACKS),480)
            for name,(size,sha) in PACKS.items():
                assert (content/name).stat().st_size==size and checksum(content/name)==sha
            assert (good.stat().st_ino,good.stat().st_mtime_ns,checksum(good))==original
            assert len([j for j in api("/api/admin/jobs") if j["module"]=="kiwix" and j["action"]=="install"])==1
            assert submit(review())["queued"]==[]
            def native_catalog_ready():
                with urllib.request.urlopen('http://127.0.0.1:8081/catalog/v2/entries',timeout=10) as response:
                    return len(ET.fromstring(response.read()).findall('{http://www.w3.org/2005/Atom}entry'))==2
            wait(native_catalog_ready,90)
            # Keep the exact native containers; disconnect them from every WAN
            # network and attach to one internal bridge. Access via docker exec,
            # not host port forwarding, so this is genuine no-WAN operation.
            core=docker("ps","-q","--filter","label=com.docker.compose.project=aftergrid-core","--filter","label=com.docker.compose.service=core")
            kiwix=docker("ps","-q","--filter","label=com.docker.compose.project=aftergrid-kiwix")
            worker=docker("ps","-q","--filter","label=com.docker.compose.project=aftergrid-core","--filter","label=com.docker.compose.service=worker")
            offline="aftergrid-ci-collection-offline"
            docker("network","create","--internal",offline)
            for cid,alias in ((core,"core"),(worker,"worker"),(kiwix,"aftergrid-kiwix")):
                assert cid
                docker("network","connect","--alias",alias,offline,cid)
                attached=json.loads(docker("inspect",cid,"--format","{{json .NetworkSettings.Networks}}"))
                for network in attached:
                    if network!=offline:docker("network","disconnect",network,cid)
                assert set(json.loads(docker("inspect",cid,"--format","{{json .NetworkSettings.Networks}}")))=={offline}
            cookie="; ".join(c.name+"="+c.value for c in jar)
            # Cookie passed on stdin, not printed in command or test logs.
            script="""import json,sys,urllib.request,xml.etree.ElementTree as ET
cookie=sys.stdin.readline().strip()
query=sys.stdin.readline().strip()
def get(url):
    request=urllib.request.Request(url,headers={'Cookie':cookie} if url.startswith('http://127.0.0.1:8080/') else {})
    with urllib.request.urlopen(request,timeout=15) as r:return r.read()
plan=json.loads(get('http://127.0.0.1:8080/api/admin/marketplace/collections/review?'+query))
assert all(x.get('state') in ('installed','recorded complete') for x in plan['items']),plan
catalog=ET.fromstring(get('http://aftergrid-kiwix:8080/catalog/v2/entries'))
entries=catalog.findall('{http://www.w3.org/2005/Atom}entry')
assert len(entries)==2
for entry in entries:
    links=entry.findall('{http://www.w3.org/2005/Atom}link')
    # OPDS supplies the native reader entry link, never external URLs.
    href=next(x.get('href') for x in links if x.get('type')=='text/html' and (x.get('href') or '').startswith('/content/'))
    assert href.startswith('/') and not href.startswith('//'),href
    assert len(get('http://aftergrid-kiwix:8080'+href))>100
print('Cached collection review and both native reader entries work on internal-only network.')
"""
            proc=subprocess.run(["docker","exec","-i",core,"python","-c",script],input=cookie+"\n"+query+"\n",text=True,check=True,timeout=90)
            print("Published collection: actual native prerequisite, two exact ZIMs, optional theme, partial failure and explicit retry passed.",flush=True)
        finally:
            subprocess.run([*native,"down"],check=False,timeout=120)
            subprocess.run([*cmd,"down","-v"],check=False,timeout=120)
            subprocess.run(["docker","network","rm","aftergrid-ci-collection-offline"],capture_output=True,timeout=30)

if __name__=="__main__":main()
