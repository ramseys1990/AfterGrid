"""Disposable native HTTP -> worker -> detached executor acceptance.

Only the copied CI source enables the release gate and substitutes publisher
transport. No real releases, live installation or production setting changes.
"""
import hashlib
import gzip
import fcntl
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.error
import urllib.request

sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import core_update as update
import updater_launcher as launcher
import recovery_assets as assets
from recovery_core_smoke import BASE,call,client
from recovery_guided_smoke import post_job,reader_fixture

API="/api/admin/core-update/"


def replace_once(path,old,new):
    text=path.read_text()
    if text.count(old)!=1:raise ValueError("Fixture source anchor changed: "+path.name)
    path.write_text(text.replace(old,new))


def fixture_source(root,staging,first,second):
    """Enable only the isolated source copies; no runtime production bypass."""
    tool=root/"worker/core_update_tools.py"
    replace_once(tool,'ROOT=Path("/opt/aftergrid")',f"ROOT=Path({str(root)!r})")
    replace_once(tool,'STAGING=Path("/opt/aftergrid-updates")',f"STAGING=Path({str(staging)!r})")
    assert "PRODUCTION_EXECUTION_ENABLED=True" in tool.read_text()
    # Inject failure only into the disposable updater image, after a real
    # successful canonical probe, never the isolated trial or production code.
    replace_once(tool,'    if live_core(root,override)!=actual:\n        raise ValueError("Candidate container identity changed")',
        '    if live_core(root,override)!=actual:\n        raise ValueError("Candidate container identity changed")\n'
        '    if override is None and (STAGING/"fixture-fail-canonical").is_file():\n'
        '        raise ValueError("Disposable canonical failure after promotion")')
    # The helper mounts its private staging directory. Supply fixed local
    # publisher responses there, retaining the real resolver/validation.
    approval=root/"worker/core_release_approval.py"
    with approval.open("a") as out:
        out.write("\n\n# Disposable acceptance transport only.\n")
        out.write("from pathlib import Path as _FixturePath\nimport shutil as _fixture_shutil\n")
        out.write(f"_FIXTURE_STAGING=_FixturePath({str(staging)!r})\n")
        out.write("""
def fetch_json(url,limit):
    rows=json.loads((_FIXTURE_STAGING/"fixture-publisher.json").read_text())
    value=rows[url]
    if len(json.dumps(value).encode())>limit:raise ValueError("Fixture response too large")
    return value

def download_archive(record,destination):
    validate_resolved(record)
    source=_FIXTURE_STAGING/"fixture-release.tar.gz"
    if source.stat().st_size!=record["size"]:raise ValueError("Fixture size changed")
    _fixture_shutil.copyfile(source,destination)
    return destination
""")
    with approval.open("a") as out:
        out.write("""
def download_updater_archive(record,destination):
    validate_resolved_updater(record)
    source=_FIXTURE_STAGING/"fixture-updater.tar.gz"
    if source.stat().st_size!=record["size"]:raise ValueError("Fixture updater size changed")
    _fixture_shutil.copyfile(source,destination)
    return destination
""")
    # Only advisory online metadata is substituted on the portal. The
    # actual HTTP handler still calls the installed worker discovery helper.
    with (root/"core/core_releases.py").open("a") as out:
        out.write(f"""
# Disposable acceptance transport only.
def discover(installed):
    current=version_key(installed)
    version={first!r} if current<version_key({first!r}) else {second!r}
    comparison="newer" if current<version_key(version) else "current"
    return {{"installed_version":installed,"latest_version":version,"comparison":comparison,
             "notes":"Disposable fixture release","notes_truncated":False,
             "published_at":"2026-01-01T00:00:00Z","changes":[],"history_status":"partial",
             "release_url":"https://github.com/ramseys1990/AfterGrid/releases/tag/v"+version}}
""")


def publish(root,staging,version,minimum_source,updater_offer,*,fail=False,changes=()):
    commit=hashlib.sha1(("native-worker-dispatch:"+version).encode()).hexdigest()
    approval_commit=hashlib.sha1(("fixture-publisher:"+version).encode()).hexdigest()
    with tempfile.TemporaryDirectory(prefix="source-",dir=staging) as tmp:
        source=Path(tmp)
        for name in ("core","worker","modules"):
            shutil.copytree(root/name,source/name)
        shutil.copy2(root/"compose.yaml",source/"compose.yaml")
        for name in changes:
            shutil.copy2(Path(__file__).resolve().parents[1]/name,source/name)
        # Exercise actual timing changes in both the isolated trial and
        # canonical Compose transition. The second transition fails after
        # canonical startup and must restore the first release's timing.
        replace_once(source/"compose.yaml",
            "      interval: "+("12s" if fail else "10s")+"\n",
            "      interval: "+("14s" if fail else "12s")+"\n")
        (source/"core/VERSION").write_text(version+"\n")
        # Add a reviewed optional definition without changing existing runtime
        # files. It must be visible only after promotion, never auto-started.
        ident="fixture-rollback" if fail else "fixture-optional"
        if not (source/"modules"/ident).exists():
            optional=source/"modules"/ident
            optional.mkdir()
            (optional/"module.yaml").write_text(json.dumps({"id":ident,
                "name":"Optional fixture","category":"Knowledge","description":"Disposable acceptance only",
                "port":None,"dependencies":[]}))
            (optional/"compose.yaml").write_text("services:\n  "+ident+":\n    image: aftergrid-core-worker\n")
        (source/"modules/maps/README.md").write_text("Disposable documentation "+version+"\n")
        archive=staging/"fixture-release.tar.gz"
        with tarfile.open(archive,"w:gz") as tar:
            for name in ("compose.yaml","core","worker","modules"):
                tar.add(source/name,arcname="AfterGrid-"+commit+"/"+name)
        record={"version":version,"commit":commit,"archive_sha256":assets.sha256_file(archive),
                "source_sha256":update.candidate_source_digest(source)}
    a=update.release_approval
    tag="v"+version
    rows={
        a.API+"/git/ref/heads/main":{"ref":"refs/heads/main","object":{"type":"commit","sha":approval_commit}},
        a.RAW+"/"+approval_commit+"/"+a.core_approval_path(minimum_source):{"format":1,"release":record},
        a.API+"/git/ref/tags/"+tag:{"ref":"refs/tags/"+tag,"object":{"type":"commit","sha":commit}},
        a.API+"/releases/tags/"+tag:{"tag_name":tag,"draft":False,"prerelease":False,
            "published_at":"2026-01-01T00:00:00Z","assets":[{"name":"aftergrid-source.tar.gz","id":1,
                "size":archive.stat().st_size,"state":"uploaded","digest":"sha256:"+record["archive_sha256"]}]}}
    replacement=updater_offer["release"]
    updater_tag="updater-v"+replacement["version"]
    rows.update({
        a.RAW+"/"+approval_commit+"/releases/core-compatibility.json":{"format":1,"release":{
            "target":record,"minimum_source":minimum_source,
            "minimum_updater":replacement["version"],"protocol":1}},
        a.RAW+"/"+approval_commit+"/releases/updater.json":updater_offer,
        a.API+"/git/ref/tags/"+updater_tag:{"ref":"refs/tags/"+updater_tag,
            "object":{"type":"commit","sha":replacement["commit"]}},
        a.API+"/releases/tags/"+updater_tag:{"tag_name":updater_tag,"draft":False,"prerelease":False,
            "published_at":"2026-01-01T00:00:00Z","assets":[
                {"name":"aftergrid-updater-"+platform.replace("/","-")+".tar.gz","id":2+i,
                 "size":(staging/"fixture-updater.tar.gz").stat().st_size,
                 "state":"uploaded","digest":"sha256:"+ident["archive_sha256"]}
                for i,(platform,ident) in enumerate(replacement["images"].items())]}})
    (staging/"fixture-publisher.json").write_text(json.dumps(rows))
    return record


def main(fixture):
    if os.geteuid()!=0 or os.environ.get("AFTERGRID_DISPOSABLE_RECOVERY_TEST")!="1":
        raise RuntimeError("Exclusive disposable CI only")
    if assets.docker("ps","-aq"):raise RuntimeError("Expected empty Docker host")
    for kind in ("network","volume"):
        if any(x.startswith("aftergrid-") for x in assets.docker(kind,"ls","--format","{{.Name}}").splitlines()):
            raise RuntimeError("Existing AfterGrid resources")
    fixture=Path(fixture).resolve(strict=True)
    fixture_sha=assets.sha256_file(fixture)
    original=Path(__file__).resolve().parents[1]
    initial=update.installed_release_version(original)
    major,minor,patch=update.release_approval.version_key(initial,development=True)[:3]
    assert patch<=999997
    first,second=(f"{major}.{minor}.{patch+n}" for n in (1,2))
    runner_images={name:assets.docker("image","inspect","--format","{{.Id}}","aftergrid-core-"+name)
                   for name in ("core","worker")}
    with tempfile.TemporaryDirectory(prefix="aftergrid-dispatch-ci-") as tmp:
        tmp=Path(tmp)
        # Rehearsal branch only. Verify the published baseline before building it.
        checkout=original
        release=json.loads((checkout/"releases/core-update-independent.json").read_text())["release"]
        assert initial==release["version"]=="2.0.0"
        archive=tmp/"release.tar.gz"
        subprocess.run(["curl","--proto","=https","--retry","2","--max-time","150","-fsSL",
                        "https://github.com/ramseys1990/AfterGrid/releases/download/v2.0.0/aftergrid-source.tar.gz",
                        "-o",str(archive)],check=True)
        original=tmp/"published"
        update.extract_candidate(archive,original,release["commit"],release["archive_sha256"])
        assert update.candidate_source_digest(original)==release["source_sha256"]
        assert update.installed_release_version(original)==initial
        changes=["core/app.js","core/app.py","core/communications.html","core/communications.js","core/contribute.html","core/contributor.js","core/downloads.py","core/help.html","core/index.html","core/maps.html","core/maps.js","core/marketplace.js","core/native-setup.html","core/native-setup.js","core/portable.html","core/portable.js","core/region.js","core/routing_downloads.py","core/style.css","core/theme-manager.js","core/themes.html","worker/worker.py"]
        print("Verified v2.0.0 release archive and source digest",flush=True)
        root=tmp/"original";root.mkdir(mode=0o700)
        staging=tmp/"staging";staging.mkdir(mode=0o700)
        for name in ("core","worker","modules"):
            shutil.copytree(original/name,root/name,ignore=shutil.ignore_patterns("__pycache__","*.pyc",".pytest_cache"))
        shutil.copy2(original/"compose.yaml",root/"compose.yaml")
        fixture_source(root,staging,first,second)
        (root/".env").write_text("AFTERGRID_BIND=127.0.0.1\nAFTERGRID_PORT=8080\nAFTERGRID_ORIGIN="+BASE+"\nAFTERGRID_ROOT="+str(root)+"\n")
        for name in ("data/core","content/kiwix","content/maps","content/routing","content/media"):
            path=root/name;path.mkdir(parents=True)
            path.chmod(0o700 if name=="data/core" else 0o755)
            os.chown(path,10001,10001)
        shutil.copyfile(root/"modules/kiwix/library.xml",root/"content/kiwix/library.xml")
        os.chown(root/"content/kiwix/library.xml",10001,10001)
        zim=root/"content/kiwix/fixture.zim"
        shutil.copyfile(fixture,zim);os.chown(zim,10001,10001)
        token=secrets.token_hex(24)
        setup=root/"data/core/setup-token"
        setup.write_text(token);setup.chmod(0o600);os.chown(setup,10001,10001)
        creds={"username":"admin","password":secrets.token_hex(24)}
        cmd=["docker","compose","--project-name","aftergrid-core","--project-directory",str(root),
             "--file",str(root/"compose.yaml"),"--env-file",str(root/".env")]
        def run(*args,timeout=300):
            return subprocess.run([*cmd,*args],check=True,capture_output=True,timeout=timeout)
        def app_identity(ident):
            cid=assets.docker("ps","-q","--no-trunc","--filter","label=com.docker.compose.project=aftergrid-"+ident)
            assert update.SHA.fullmatch(cid)
            return cid,assets.docker("container","inspect","--format","{{.State.StartedAt}}",cid)
        def helper(operation):
            return assets.docker("ps","-aq","--no-trunc","--filter","name=^/aftergrid-reviewed-"+operation+"$")
        updater_tag="aftergrid-ci-independent-dispatch"
        try:
            assets.docker("build","--target","updater","-t",updater_tag,str(root/"worker"),timeout=600)
            updater_image=assets.docker("image","inspect","--format","{{.Id}}",updater_tag)
            updater_version=assets.docker("image","inspect","--format",'{{index .Config.Labels "org.aftergrid.updater.version"}}',updater_tag)
            update.write_private_json(staging/"updater-selection.json",{"format":1,"version":updater_version,"image_id":updater_image})
            original_updater=updater_image
            launcher.ROOT=root
            launcher.STAGING=staging
            assert assets.sha256_file(checkout/"updater_launcher.py")=="254a4821a8632c6e84e0ab17aa734c1222527bc514121dc002835e855b56b964"
            shutil.copyfile(checkout/"updater_launcher.py",staging/"updater_launcher.py")
            (staging/"updater_launcher.py").chmod(0o700)
            next_version=".".join(str(n+(i==2)) for i,n in enumerate(map(int,updater_version.split("."))))
            next_tag="aftergrid-ci-next-updater"
            assets.docker("build","--target","updater","--label","org.aftergrid.updater.version="+next_version,
                "-t",next_tag,str(root/"worker"),timeout=600)
            next_local=assets.docker("image","inspect","--format","{{.Id}}",next_tag)
            raw=staging/"fixture-updater.tar"
            assets.docker("image","save","--output",str(raw),next_tag,timeout=300)
            with tarfile.open(raw,"r:") as archive:
                row,=json.load(archive.extractfile("manifest.json"))
                config=archive.extractfile(row["Config"]).read()
            value=json.loads(config)
            platform=value["os"]+"/"+value["architecture"]
            assert platform==assets.local_docker()
            with raw.open("rb") as inp,gzip.open(staging/"fixture-updater.tar.gz","wb") as out:
                shutil.copyfileobj(inp,out)
            raw.unlink()
            proof={"archive_sha256":assets.sha256_file(staging/"fixture-updater.tar.gz"),
                   "image_id":"sha256:"+hashlib.sha256(config).hexdigest()}
            # The other architecture is a non-executable fixture entry; only
            # the runner's actual platform is selected or loaded.
            images={name:proof if name==platform else {"archive_sha256":"0"*64,"image_id":"sha256:"+"0"*64}
                    for name in ("linux/amd64","linux/arm64")}
            updater_offer={"format":1,"release":{"version":next_version,"commit":"f"*40,
                "protocol":1,"images":images}}
            assets.docker("image","rm",next_tag)
            if next_local in assets.docker("image","ls","-aq","--no-trunc").splitlines():
                assets.docker("image","rm",next_local)

            run("build","core","worker",timeout=600)
            run("up","-d","--no-build","--pull","never","--wait","--wait-timeout","120")
            browser=client()
            call(browser,"/api/setup",{**creds,"token":token,"server_name":"Native dispatch fixture"},201)
            call(browser,"/api/admin/first-run",{"modules":[]},202)
            call(browser,"/api/admin/households",{"name":"Retained dispatch household"})
            run("exec","-T","-w","/content/kiwix","core","kiwix-manage","library.xml","add","fixture.zim")
            for ident in ("kiwix","kopia"):post_job(browser,"/api/admin/modules/"+ident+"/start")
            deadline=time.monotonic()+60
            while not reader_fixture():
                if time.monotonic()>deadline:raise RuntimeError("Reader did not index fixture")
                time.sleep(1)
            entries=sorted(entry.findtext("{http://www.w3.org/2005/Atom}id") for entry in reader_fixture())
            call(browser,"/api/admin/kopia/credentials",{})
            post_job(browser,"/api/admin/kopia/initialize",{"confirmed":True})
            apps={ident:app_identity(ident) for ident in ("kiwix","kopia")}
            module_root_inode=(root/"modules/maps").stat().st_ino
            config_inode=(root/"modules/maps/config.json").stat().st_ino
            config_hash=assets.sha256_file(root/"modules/maps/config.json")
            def observe():
                assert (root/"modules/maps").stat().st_ino==module_root_inode
                assert (root/"modules/maps/config.json").stat().st_ino==config_inode
                assert assets.sha256_file(root/"modules/maps/config.json")==config_hash
                assert not assets.docker("ps","-aq","--filter","label=com.docker.compose.project=aftergrid-fixture-optional")
                assert apps=={ident:app_identity(ident) for ident in apps}
                assert sorted(entry.findtext("{http://www.w3.org/2005/Atom}id") for entry in reader_fixture())==entries
                assert assets.sha256_file(zim)==fixture_sha
            def wait_for(operation,predicate):
                end=time.monotonic()+420
                while time.monotonic()<end:
                    observe()
                    cid=helper(operation)
                    if cid:
                        state=json.loads(assets.docker("inspect","--format","{{json .State}}",cid))
                        if not state["Running"] and state["ExitCode"]!=0:
                            raise RuntimeError(operation+" executor failed: "+assets.docker("logs",cid)[-6000:])
                    try:status=call(browser,API+"status")
                    except (urllib.error.URLError,ConnectionError,TimeoutError):
                        time.sleep(1);continue
                    if predicate(status):return status
                    time.sleep(1)
                raise RuntimeError(operation+" did not finish")
            for version,skip in ((first,False),(second,True)):
                fail=skip
                before_modules=update.tree_hashes(root/"modules")
                before_compose=(root/"compose.yaml").read_bytes()
                installed_version=update.source_version(root)
                record=publish(root,staging,version,initial,updater_offer,fail=fail,changes=changes)
                if fail:(staging/"fixture-fail-canonical").touch()
                prior=update.live_core(root)
                discovered=call(browser,API+"discover",{})
                assert discovered["approved_version"]==version and discovered["approval_status"]=="checked"
                assert record["commit"] in call(browser,API+"status")["releases"]
                # Hold the host launcher lock and prove the real worker
                # cannot dispatch a preparation under a competing selection.
                lock=staging/"updater-selection.lock"
                fd=os.open(lock,os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW,0o600)
                try:
                    fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
                    if not skip:
                        call(browser,API+"prepare",{"confirmed":True,"commit":record["commit"]},409)
                        assert not helper("prepare") and not helper("handoff")
                        assert not (staging/"browser-candidate.json").exists()
                finally:
                    os.close(fd)
                assert not helper("handoff")
                start=time.monotonic()
                call(browser,API+"prepare",{"confirmed":True,"commit":record["commit"]},202)
                assert time.monotonic()-start<30
                assert helper("handoff")
                prepared=wait_for("prepare",lambda x:x.get("prepare_state")=="finished" and x.get("candidate"))
                # No manual launcher invocation: the same browser request
                # stages and switches the required updater before preparation.
                selected=launcher.read_selection()
                assert selected["version"]==next_version
                assert selected["previous"]["image_id"]==original_updater
                assert launcher.identity()==selected
                assert assets.docker("inspect","--format","{{.Image}}",helper("handoff"))==updater_image
                if skip:assert selected["image_id"]==updater_image
                updater_image=selected["image_id"]
                observe()
                assert assets.docker("inspect","--format","{{.Image}}",helper("prepare"))==updater_image
                assert updater_image!=prior["worker"]["image"]
                digest=prepared["candidate"]["candidate_sha256"]
                assert prepared["candidate"]["version"]==version
                assert (root/"compose.yaml").read_bytes()==before_compose
                # The host module tree is unchanged until activation.
                assert (root/"modules/fixture-optional").exists()==skip
                assert (root/"modules/maps/README.md").read_text()!="Disposable documentation "+version+"\n"
                if skip:
                    baseline=max((row["id"] for row in call(browser,"/api/admin/jobs")),default=0)
                    payload={"confirmed":True,"candidate_sha256":digest,"skip_backup":True}
                else:
                    call(browser,"/api/admin/recovery-maintenance/begin",{"confirmed":True,"modules":[]})
                    for key in ("core","worker"):
                        post_job(browser,"/api/admin/backups/protected-snapshot",{"key":key,"confirmed":True})
                        post_job(browser,"/api/admin/backups/"+key+"/verify-snapshot",{"confirmed":True})
                    post_job(browser,"/api/admin/backups/recovery-manifest",{"confirmed":True})
                    seal=call(browser,"/api/admin/recovery-maintenance/seal",{"confirmed":True})
                    payload={"confirmed":True,"candidate_sha256":digest,"inventory_sha256":seal["inventory_sha256"]}
                # No synthetic maintenance marker or executor stand-in:
                # the actual administrator endpoint claims and launches.
                call(browser,API+"apply",payload,202)
                finished=wait_for("apply",lambda x:x.get("apply_state")=="finished" and x.get("phase")=="sealed")
                assert finished["outcome"]==("rolled_back" if fail else "promoted")
                assert assets.docker("inspect","--format","{{.Image}}",helper("apply"))==updater_image
                assert call(browser,"/api/status")["version"]==(installed_version if fail else version)
                assert update.source_version(root)==(installed_version if fail else version)
                expected_interval=12*10**9
                health=json.loads(assets.docker("inspect","--format","{{json .Config.Healthcheck}}",
                    update.live_core(root)["core"]["container"]))
                assert health["Interval"]==expected_interval
                if fail:assert (root/"compose.yaml").read_bytes()==before_compose
                else:assert (root/"compose.yaml").read_bytes()==before_compose.replace(
                    b"      interval: 10s\n",b"      interval: 12s\n")
                assert (root/"modules/fixture-optional/module.yaml").is_file()
                if fail:
                    assert update.tree_hashes(root/"modules")==before_modules
                    assert not (root/"modules/fixture-rollback").exists()
                else:assert (root/"modules/maps/README.md").read_text()=="Disposable documentation "+version+"\n"
                assert not assets.docker("ps","-aq","--filter","label=com.docker.compose.project=aftergrid-fixture-optional")
                assert call(browser,"/api/households")["households"][0]["name"]=="Retained dispatch household"
                assert all((update.live_core(root)[name]["image"]==prior[name]["image"])==fail for name in prior)
                if skip:assert max((row["id"] for row in call(browser,"/api/admin/jobs")),default=0)==baseline
                call(browser,"/api/admin/recovery-maintenance/release",{"confirmed":True})
                assert not helper("handoff") and not helper("prepare") and not helper("apply")
                assert (staging/("browser-completed-"+digest+".json")).is_file()
                assert not (staging/"browser-candidate.json").exists()
                assert call(browser,API+"status")["phase"]=="idle"
                assert call(browser,API+"discover",{})["approved_version"]==(version if fail else None)
                observe()
                for name in changes:
                    assert assets.sha256_file(root/name)==assets.sha256_file(checkout/name),name
                print("Actual admin HTTP -> worker -> independent updater -> terminal cleanup: "+version+
                      (" with verified additive and structural rollback" if fail else " with verified Kopia backup")+" passed.",flush=True)
        finally:
            try:
                for operation in ("handoff","prepare","apply"):
                    cid=helper(operation)
                    if cid:assets.docker("rm","-f",cid)
                for ident in ("kiwix","kopia"):
                    for cid in assets.docker("ps","-aq","--filter","label=com.docker.compose.project=aftergrid-"+ident).splitlines():
                        assets.docker("rm","-f",cid)
                run("down","-v",timeout=120)
            finally:
                for ident in set([locals().get("original_updater"),locals().get("updater_image")]):
                    if ident:
                        retained="aftergrid-updater:retained-"+ident.split(":")[1]
                        if assets.docker("image","ls","-q",retained):assets.docker("image","rm",retained)
                if assets.docker("image","ls","-q","aftergrid-ci-next-updater"):
                    assets.docker("image","rm","aftergrid-ci-next-updater")
                if assets.docker("image","ls","-q",updater_tag):assets.docker("image","rm",updater_tag)
                for name,image in runner_images.items():
                    assets.docker("image","tag",image,"aftergrid-core-"+name)


if __name__=="__main__":main(sys.argv[1])
