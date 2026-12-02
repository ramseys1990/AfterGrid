"""Exclusive CI only: boot exact historical source, migrate, rollback, retry.

No production release approval or public migration command. The historical
portal lacks skip admission; the rollback attempt uses a fixture-only skip
claim. The successful retry uses the actual historical protected Kopia and
claim endpoints, with the same native transaction.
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
import urllib.request

sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts import legacy_bridge as bridge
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
            def probe(candidate,plan,override=None):
                update.probe_reviewed_update(root,candidate,plan["candidate"],override)
                assert call(browser,"/api/status")["version"]==VERSION
                assert call(browser,"/api/households")["households"][0]["name"]=="Retained household"
                observe()
            for fail in (True,False):
                assert call(browser,"/api/status")["version"]=="0.8.26-dev"
                call(browser,"/api/admin/recovery-maintenance/begin",{"confirmed":True,"modules":[]})
                assert bridge._transition_routing_script(root,historical,target,forward=True)["routing_migrated"]
                candidate=update.prepare(root,tmp,archive,commit,assets.sha256_file(archive),expected_version=VERSION)
                update.retain_previous(root,candidate)
                plan=update.read_json_private(candidate/"candidate.json")
                assert all(plan["previous"][name]["image"]==prior[name]["image"] for name in prior)
                digest=assets.sha256_file(candidate/"candidate.json")
                capture=update.read_json_private(marker,8192)
                assert capture["phase"]=="capturing" and capture["modules"]==[]
                jobs=call(browser,"/api/admin/jobs")
                assert not any(row["state"] in {"queued","running"} for row in jobs)
                baseline=max((row["id"] for row in jobs),default=0)
                assert capture["baseline_job"]==baseline
                if fail:
                    # Historical portal cannot admit an explicit skip. This
                    # remains fixture-only until the operator bootstrap exists.
                    update.journal(marker,{"format":1,"phase":"updating","modules":[],"backup_mode":"skip",
                        "baseline_job":baseline,"candidate_sha256":digest,"claimed_at":int(time.time())})
                    os.chown(marker,10001,10001)
                else:
                    # Exercise the historical portal's supported protected
                    # backup path rather than synthesizing a sealed inventory.
                    # A failed capture aborts the attempt; never fall back to skip.
                    for key in ("core","worker"):
                        post_job(browser,"/api/admin/backups/protected-snapshot",{"key":key,"confirmed":True})
                        post_job(browser,"/api/admin/backups/"+key+"/verify-snapshot",{"confirmed":True})
                    post_job(browser,"/api/admin/backups/recovery-manifest",{"confirmed":True})
                    seal=call(browser,"/api/admin/recovery-maintenance/seal",{"confirmed":True})
                    proof=update.check_backups(root,candidate)
                    assert proof["inventory_sha256"]==seal["inventory_sha256"]
                    call(browser,"/api/admin/core-update/claim",{"confirmed":True,"candidate_sha256":digest,
                        "inventory_sha256":seal["inventory_sha256"]})
                    claim=update.read_json_private(marker,8192)
                    assert claim["phase"]=="updating" and claim["inventory_sha256"]==seal["inventory_sha256"]
                    baseline=claim["manifest_job"]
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
                    trial=update.candidate_trial(root,candidate,lambda:probe(candidate,plan,candidate/"trial-compose.json"))
                    assert trial["trial_verified"] and trial["phase"]=="returned_to_previous"
                    def canonical_probe():
                        probe(candidate,plan)
                        if fail:raise RuntimeError("Intentional legacy bridge promotion failure")
                    try:promotion=update.promote_disposable(root,candidate,canonical_probe)
                    except RuntimeError as exc:
                        if not fail or str(exc)!="Intentional legacy bridge promotion failure":raise
                        promotion=update.read_json_private(candidate/"promotion.json")
                    assert promotion["phase"]==("rolled_back" if fail else "promoted")
                    assert update.finish_disposable_promotion(root,candidate)["maintenance_phase"]=="sealed"
                    if fail:
                        assert all(update.live_core(root)[name]["image"]==prior[name]["image"] for name in prior)
                        assert not bridge._transition_routing_script(root,historical,target,forward=False)["routing_migrated"]
                        assert update.candidate_source_digest(root)==update.candidate_source_digest(historical)
                    else:
                        assert update.candidate_source_digest(root)==update.candidate_source_digest(target)
                        assert update.source_version(root)==VERSION
                    call(browser,"/api/admin/recovery-maintenance/release",{"confirmed":True})
                    assert call(browser,"/api/admin/core-update/status")["phase"]=="idle"
                    assert call(browser,"/api/households")["households"][0]["name"]=="Retained household"
                    assert max((row["id"] for row in call(browser,"/api/admin/jobs")),default=0)==baseline
                finally:
                    stopped.set()
                    observer.join(timeout=20)
                assert not observer.is_alive() and not failures,failures
                observe()
                print("Historical native bridge "+("rollback and routing restoration (fixture skip)" if fail else "promotion (real protected Kopia claim)")+" passed; Kiwix, Kopia and retained fixture bytes unchanged.",flush=True)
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
