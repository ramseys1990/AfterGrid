"""Exclusive CI only: boot exact historical source, migrate, rollback, retry.

Exercise the released host transaction path with a fixture-only enabled gate
and synthetic publisher approval. Roll back an injected canonical failure,
then retry through real protected Kopia capture. No production activation.
"""
import hashlib
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
from unittest.mock import patch

sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts import legacy_bridge as bridge
import recover
import core_update as update
import recovery_assets as assets
from recovery_core_smoke import BASE,call,client
from recovery_guided_smoke import post_job,reader_fixture

VERSION="1.1.0"


def main(old_archive,target_archive,target_commit,fixture):
    if os.geteuid()!=0 or os.environ.get("AFTERGRID_DISPOSABLE_RECOVERY_TEST")!="1":
        raise RuntimeError("Exclusive disposable CI only")
    if assets.docker("ps","-aq"):raise RuntimeError("Expected empty Docker host")
    for kind in ("network","volume"):
        if any(x.startswith("aftergrid-") for x in assets.docker(kind,"ls","--format","{{.Name}}").splitlines()):
            raise RuntimeError("Existing AfterGrid resources")
    fixture=Path(fixture).resolve(strict=True)
    fixture_sha=assets.sha256_file(fixture)
    # CI has already built the normal current images. Restore those two
    # exact tags after this fixture; the later lifecycle smoke uses them.
    runner_images={name:assets.docker("image","inspect","--format","{{.Id}}","aftergrid-core-"+name)
                   for name in ("core","worker")}
    if not all(update.IMAGE.fullmatch(image) for image in runner_images.values()):
        raise RuntimeError("Expected current runner images")
    with tempfile.TemporaryDirectory(prefix="aftergrid-guided-ci-") as tmp:
        tmp=Path(tmp)
        historical,target,root=(tmp/name for name in ("historical","target","original"))
        for archive,dest,commit in ((old_archive,historical,bridge.HISTORICAL_COMMIT),
                                    (target_archive,target,target_commit)):
            update.extract_candidate(archive,dest,commit,assets.sha256_file(archive))
        # A synthetic version and identity are strictly fixture-local.
        (target/"core/VERSION").write_text(VERSION+"\n")
        staging=tmp/"staging";staging.mkdir(mode=0o700)
        from native_worker_dispatch_smoke import replace_once
        tool=target/"worker/core_update_tools.py"
        replace_once(tool,'ROOT=Path("/opt/aftergrid")',f"ROOT=Path({str(root)!r})")
        replace_once(tool,'STAGING=Path("/opt/aftergrid-updates")',f"STAGING=Path({str(staging)!r})")
        replace_once(tool,"PRODUCTION_EXECUTION_ENABLED=False","PRODUCTION_EXECUTION_ENABLED=True")
        commit=hashlib.sha1((target_commit+":legacy-native:"+VERSION).encode()).hexdigest()
        archive=tmp/"target-fixture.tar.gz"
        with tarfile.open(archive,"w:gz") as tar:
            for name in ("compose.yaml","core","worker","modules"):
                tar.add(target/name,arcname="AfterGrid-"+commit+"/"+name)
        shutil.copytree(historical,root)
        (root/".env").write_text("AFTERGRID_BIND=127.0.0.1\nAFTERGRID_PORT=8080\nAFTERGRID_ORIGIN="+BASE+"\nAFTERGRID_ROOT="+str(root)+"\n")
        for name in ("data/core","content/kiwix","content/maps","content/routing","content/media"):
            path=root/name
            path.mkdir(parents=True)
            path.chmod(0o700 if name=="data/core" else 0o755)
            os.chown(path,10001,10001)
        shutil.copyfile(root/"modules/kiwix/library.xml",root/"content/kiwix/library.xml")
        os.chown(root/"content/kiwix/library.xml",10001,10001)
        zim=root/"content/kiwix/fixture.zim"
        shutil.copyfile(fixture,zim);os.chown(zim,10001,10001)
        token=secrets.token_hex(24)
        setup=root/"data/core/setup-token"
        setup.write_text(token)
        setup.chmod(0o600)
        os.chown(setup,10001,10001)
        graph=root/"content/routing/retained-fixture.gph"
        graph.write_bytes(b"Retained graph fixture, not a native routing graph")
        graph_hash=assets.sha256_file(graph)
        creds={"username":"admin","password":secrets.token_hex(24)}
        cmd=["docker","compose","--project-name","aftergrid-core","--project-directory",str(root),
             "--file",str(root/"compose.yaml"),"--env-file",str(root/".env")]
        def run(*args,timeout=300):
            return subprocess.run([*cmd,*args],check=True,capture_output=True,timeout=timeout)
        marker=root/"data/core/recovery-maintenance.json"
        def identity(ident):
            cid=assets.docker("ps","-q","--no-trunc","--filter","label=com.docker.compose.project=aftergrid-"+ident)
            assert update.SHA.fullmatch(cid)
            return cid,assets.docker("container","inspect","--format","{{.State.StartedAt}}",cid)
        try:
            # Build the historical images from the exact immutable Git tree,
            # not the current checkout or a simulated old version.
            assert bridge.review_sources(root,historical,target)["source_compatible_for_reviewed_bridge"]
            run("build","core","worker",timeout=600)
            run("up","-d","--no-build","--pull","never","--wait","--wait-timeout","120")
            browser=client()
            call(browser,"/api/setup",{**creds,"token":token,"server_name":"Historical bridge fixture"},201)
            call(browser,"/api/admin/first-run",{"modules":[]},202)
            call(browser,"/api/admin/households",{"name":"Retained household"})
            run("exec","-T","-w","/content/kiwix","core","kiwix-manage","library.xml","add","fixture.zim")
            post_job(browser,"/api/admin/modules/kiwix/start")
            deadline=time.monotonic()+60
            while not reader_fixture():
                if time.monotonic()>deadline:raise RuntimeError("Reader did not index fixture")
                time.sleep(1)
            entries=sorted(entry.findtext("{http://www.w3.org/2005/Atom}id") for entry in reader_fixture())
            post_job(browser,"/api/admin/modules/kopia/start")
            call(browser,"/api/admin/kopia/credentials",{})
            post_job(browser,"/api/admin/kopia/initialize",{"confirmed":True})
            prior=update.live_core(root)
            apps={ident:identity(ident) for ident in ("kiwix","kopia")}
            assert call(browser,"/api/status")["version"]=="0.8.26-dev"
            def observe():
                assert {ident:identity(ident) for ident in apps}==apps
                assert sorted(entry.findtext("{http://www.w3.org/2005/Atom}id") for entry in reader_fixture())==entries
                assert assets.sha256_file(zim)==fixture_sha
                assert assets.sha256_file(graph)==graph_hash
            portal=recover.capture_client(BASE)
            portal("/api/login",creds)
            record={"version":VERSION,"commit":commit,"archive_sha256":assets.sha256_file(archive),
                    "source_sha256":update.candidate_source_digest(target),"asset_id":1,
                    "size":archive.stat().st_size,"approval_commit":"a"*40}
            real_probe=update.probe_reviewed_update
            for fail in (True,False):
                assert portal("/api/status")["version"]=="0.8.26-dev"
                def probe(path,candidate,images,override=None):
                    real_probe(path,candidate,images,override)
                    assert portal("/api/status")["version"]==VERSION
                    assert portal("/api/households")["households"][0]["name"]=="Retained household"
                    observe()
                    if fail and override is None:
                        raise RuntimeError("Intentional legacy bridge promotion failure")
                stopped=threading.Event()
                failures=[]
                def watch():
                    while not stopped.is_set():
                        try:observe()
                        except Exception as exc:
                            failures.append(exc)
                            return
                        stopped.wait(0.25)
                observer=threading.Thread(target=watch,daemon=True)
                observer.start()
                try:
                    with patch.multiple(update,ROOT=root,STAGING=staging,PRODUCTION_EXECUTION_ENABLED=True,
                                        probe_reviewed_update=probe),patch.object(update.release_approval,"resolve",return_value=record):
                        result=bridge.apply_reviewed(portal,old_archive,assets.sha256_file(old_archive),
                            archive,commit,record["archive_sha256"],backup_mode="skip" if fail else "backup",confirmed=True)
                    assert result["outcome"]==("rolled_back" if fail else "promoted")
                    assert not (staging/"browser-candidate.json").exists()
                    if fail:
                        assert all(update.live_core(root)[name]["image"]==prior[name]["image"] for name in prior)
                        assert update.candidate_source_digest(root)==update.candidate_source_digest(historical)
                    else:
                        assert update.candidate_source_digest(root)==update.candidate_source_digest(target)
                        assert update.source_version(root)==VERSION
                    assert portal("/api/admin/core-update/status")["phase"]=="idle"
                    assert portal("/api/households")["households"][0]["name"]=="Retained household"
                finally:
                    stopped.set()
                    observer.join(timeout=20)
                assert not observer.is_alive() and not failures,failures
                observe()
                print("Historical native host command "+("rollback and routing restoration (exclusive skip admission)" if fail else "promotion (real protected Kopia claim)")+" passed; Kiwix, Kopia and retained fixture bytes unchanged.",flush=True)
        finally:
            # Only the named fixture's projects in an initially empty daemon.
            try:
                for ident in ("kiwix","kopia"):
                    for cid in assets.docker("ps","-aq","--filter","label=com.docker.compose.project=aftergrid-"+ident).splitlines():
                        assets.docker("rm","-f",cid)
                run("down","-v",timeout=120)
            finally:
                for name,image in runner_images.items():
                    assets.docker("image","tag",image,"aftergrid-core-"+name)
                    update.image_ref_matches("aftergrid-core-"+name,image)


if __name__=="__main__":
    main(Path(sys.argv[1]).resolve(strict=True),Path(sys.argv[2]).resolve(strict=True),sys.argv[3],sys.argv[4])
