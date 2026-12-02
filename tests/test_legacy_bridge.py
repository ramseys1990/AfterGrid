import hashlib
from pathlib import Path
import shutil
import tarfile

import pytest
from scripts import legacy_bridge as bridge

TARGET_COMMIT="a"*40


@pytest.fixture
def sources(tmp_path,monkeypatch):
    historical=tmp_path/"historical"
    target=tmp_path/"target"
    for name in ("core","worker","modules/routing"):
        (historical/name).mkdir(parents=True)
    for name in ("core/Dockerfile","worker/Dockerfile","compose.yaml"):
        (historical/name).write_text("fixture\n")
    # The fixed historical/target Git identities are exercised by the
    # one-time branch workflow. Unit tests use synthetic bytes so unrelated
    # future routing changes do not break the general regression suite.
    old=historical/"modules/routing/build.sh"
    old.write_bytes(b"#!/bin/sh\n# historical fixture\n")
    shutil.copytree(historical,target)
    new=target/"modules/routing/build.sh"
    new.write_bytes(b"#!/bin/sh\n# reviewed target fixture\n")
    monkeypatch.setattr(bridge,"HISTORICAL_SOURCE_SHA256",bridge.update.candidate_source_digest(historical))
    monkeypatch.setattr(bridge,"OLD_BLOB",bridge.git_blob(old))
    monkeypatch.setattr(bridge,"NEW_BLOB",bridge.git_blob(new))
    (target/"core/VERSION").write_text("1.1.0\n")
    installed=tmp_path/"installed"
    shutil.copytree(historical,installed)
    (installed/".env").write_text("LOCAL_SECRET=fixture\n")
    (installed/"content/routing").mkdir(parents=True)
    (installed/"content/routing/retained.gph").write_bytes(b"graph")
    return installed,historical,target


def test_exact_legacy_script_and_read_only_review(sources):
    installed,historical,target=sources
    assert bridge.git_blob(historical/"modules/routing/build.sh")==bridge.OLD_BLOB
    assert bridge.git_blob(target/"modules/routing/build.sh")==bridge.NEW_BLOB
    before=bridge.update.candidate_source_digest(installed)
    result=bridge.review_sources(installed,historical,target)
    assert result["source_compatible_for_reviewed_bridge"]
    assert result["activation_authorized"] is False
    assert result["target_version"]=="1.1.0"
    assert bridge.update.candidate_source_digest(installed)==before
    assert (installed/"content/routing/retained.gph").read_bytes()==b"graph"
    assert "LOCAL_SECRET" not in str(result)
    with pytest.raises(ValueError,match="Module changes"):
        bridge.update.check_scope(installed,target)


@pytest.mark.parametrize("change",["installed-core","installed-module","installed-version",
    "target-compose","target-other-module","target-script","target-mode","symlink"])
def test_bridge_refuses_unreviewed_differences(sources,change):
    installed,historical,target=sources
    if change=="installed-core":(installed/"core/Dockerfile").write_text("changed")
    if change=="installed-module":(installed/"modules/extra").write_text("extra")
    if change=="installed-version":(installed/"core/VERSION").write_text("1.0.0")
    if change=="target-compose":(target/"compose.yaml").write_text("changed")
    if change=="target-other-module":(target/"modules/extra").write_text("extra")
    if change=="target-script":(target/"modules/routing/build.sh").write_text("changed")
    if change=="target-mode":(target/"modules/routing/build.sh").chmod(0o755)
    if change=="symlink":
        path=installed/"modules/routing/build.sh"
        path.unlink();path.symlink_to(historical/"modules/routing/build.sh")
    with pytest.raises(ValueError):bridge.review_sources(installed,historical,target)


def archive(path,root,commit):
    with tarfile.open(path,"w:gz") as out:
        out.add(root,arcname="AfterGrid-"+commit)
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_archive_preflight_exact_checksums(sources,tmp_path):
    installed,historical,target=sources
    old=tmp_path/"old.tar.gz";new=tmp_path/"new.tar.gz"
    old_sha=archive(old,historical,bridge.HISTORICAL_COMMIT)
    new_sha=archive(new,target,TARGET_COMMIT)
    assert bridge.preflight(installed,old,old_sha,new,TARGET_COMMIT,new_sha)["target_commit"]==TARGET_COMMIT
    with pytest.raises(ValueError,match="checksum"):
        bridge.preflight(installed,old,"0"*64,new,TARGET_COMMIT,new_sha)
    with pytest.raises(ValueError,match="checksum"):
        bridge.preflight(installed,old,old_sha,new,TARGET_COMMIT,"0"*64)


def test_reversible_fixed_routing_transition(sources):
    installed,historical,target=sources
    path=installed/"modules/routing/build.sh"
    before=bridge.update.candidate_source_digest(installed)
    path.chmod(0o644)
    mode=path.stat().st_mode
    owner=(path.stat().st_uid,path.stat().st_gid)
    result=bridge._transition_routing_script(installed,historical,target,forward=True)
    assert result["routing_migrated"] and not result["activation_authorized"]
    assert bridge.git_blob(path)==bridge.NEW_BLOB
    assert path.stat().st_mode==mode
    assert (path.stat().st_uid,path.stat().st_gid)==owner
    assert bridge.update.check_scope(installed,target)["modules_sha256"]
    with pytest.raises(ValueError):
        bridge._transition_routing_script(installed,historical,target,forward=True)
    result=bridge._transition_routing_script(installed,historical,target,forward=False)
    assert not result["routing_migrated"]
    assert bridge.update.candidate_source_digest(installed)==before
    assert (installed/"content/routing/retained.gph").read_bytes()==b"graph"
    assert not list(path.parent.glob(".aftergrid-routing-*"))


def test_transition_refuses_restore_after_unreviewed_source_change(sources):
    installed,historical,target=sources
    bridge._transition_routing_script(installed,historical,target,forward=True)
    (installed/"core/Dockerfile").write_text("unexpected source")
    with pytest.raises(ValueError,match="reviewed bridge state"):
        bridge._transition_routing_script(installed,historical,target,forward=False)
    assert bridge.git_blob(installed/"modules/routing/build.sh")==bridge.NEW_BLOB


def test_transition_failed_replace_keeps_original(sources,monkeypatch):
    installed,historical,target=sources
    def fail(*args):raise OSError("injected replace failure")
    before=bridge.update.candidate_source_digest(installed)
    monkeypatch.setattr(bridge.os,"replace",fail)
    with pytest.raises(OSError,match="injected replace failure"):
        bridge._transition_routing_script(installed,historical,target,forward=True)
    assert bridge.update.candidate_source_digest(installed)==before
    assert not list((installed/"modules/routing").glob(".aftergrid-routing-*"))


def test_forged_historical_tree_refused_even_if_installed_matches(sources):
    installed,historical,target=sources
    for root in (historical,installed):
        (root/"core/Dockerfile").write_text("unreviewed but matching old tree")
    with pytest.raises(ValueError,match="Historical archive does not match"):
        bridge.review_sources(installed,historical,target)
    with pytest.raises(ValueError,match="Historical archive does not match"):
        bridge._transition_routing_script(installed,historical,target,forward=True)
    assert bridge.git_blob(installed/"modules/routing/build.sh")==bridge.OLD_BLOB


def test_skip_claim_requires_exact_idle_historical_capture():
    capture={"format":1,"phase":"capturing","owner":"a"*64,"modules":[],"baseline_job":7}
    plan={"prepared_at":100}
    assert bridge._skip_claim_value(capture,plan,"b"*64,7,110,confirmed=True,backup_mode="skip")=={
        "format":1,"phase":"updating","modules":[],"backup_mode":"skip","baseline_job":7,
        "candidate_sha256":"b"*64,"claimed_at":110}
    assert capture["phase"]=="capturing"


@pytest.mark.parametrize("change",[
    {"phase":"sealed"},{"phase":"updating"},{"modules":["kiwix"]},{"baseline_job":8},
    {"baseline_job":True},{"owner":"bad"},{"format":True},{"inventory_sha256":"a"*64},
])
def test_skip_claim_refuses_other_maintenance_or_worker_activity(change):
    capture={"format":1,"phase":"capturing","owner":"a"*64,"modules":[],"baseline_job":7,**change}
    with pytest.raises(ValueError):bridge._skip_claim_value(capture,{"prepared_at":100},"b"*64,7,110,
                                                           confirmed=True,backup_mode="skip")


@pytest.mark.parametrize("confirmed,mode,digest,now",[
    (False,"skip","b"*64,110),(1,"skip","b"*64,110),(True,"backup","b"*64,110),
    (True,None,"b"*64,110),(True,"skip","bad",110),(True,"skip","b"*64,99),
])
def test_skip_claim_requires_explicit_choice_and_prepared_identity(confirmed,mode,digest,now):
    capture={"format":1,"phase":"capturing","owner":"a"*64,"modules":[],"baseline_job":7}
    with pytest.raises(ValueError):bridge._skip_claim_value(capture,{"prepared_at":100},digest,7,now,
                                                           confirmed=confirmed,backup_mode=mode)


@pytest.mark.parametrize("scenario",["success","other-writer","worker-changed","marker-changed"])
def test_exclusive_skip_claim_restarts_only_original_core(tmp_path,monkeypatch,scenario):
    import json
    u=bridge.update
    root=tmp_path/"original"
    candidate=tmp_path/"candidate"
    candidate.mkdir()
    (root/"data/core").mkdir(parents=True)
    marker=root/"data/core/recovery-maintenance.json"
    capture={"format":1,"phase":"capturing","owner":"a"*64,"modules":[],"baseline_job":7}
    marker.write_text(json.dumps(capture));marker.chmod(0o600)
    core,worker="c"*64,"d"*64
    prior={"core":{"container":core,"image":"sha256:"+"e"*64},
           "worker":{"container":worker,"image":"sha256:"+"f"*64}}
    plan={"previous":prior,"platform":"linux/amd64","configuration":{},"prepared_at":100}
    plan_path=candidate/"candidate.json"
    plan_path.write_text(json.dumps(plan));plan_path.chmod(0o600)
    digest=u.assets.sha256_file(plan_path)
    running=True
    commands=[]
    monkeypatch.setattr(u,"disposable_trial_scope",lambda *args:(root,candidate))
    monkeypatch.setattr(bridge,"review_sources",lambda *args,**kw:None)
    monkeypatch.setattr(u,"verify_retention",lambda *args:{"candidate_sha256":digest})
    monkeypatch.setattr(u,"check_scope",lambda *args:{})
    monkeypatch.setattr(u.assets,"local_docker",lambda:"linux/amd64")
    def live(*args):
        assert running
        return prior
    monkeypatch.setattr(u,"live_core",live)
    def compose(path,*args):
        nonlocal running
        assert path==root and args==("stop","core")
        commands.append("stop-core")
        running=False
        if scenario=="marker-changed":
            marker.write_text(json.dumps({**capture,"owner":"9"*64}))
    monkeypatch.setattr(u,"scoped_compose",compose)
    def docker(*args,**kwargs):
        nonlocal running
        if args[:2]==("exec",worker):
            assert args[2:]==("python3","-c",u.SKIP_IDLE)
            return "8" if scenario=="worker-changed" and not running else "7"
        if args[:2]==("container","inspect") and args[-1]==core:
            labels={"com.docker.compose.project":"aftergrid-core","com.docker.compose.service":"core",
                    "com.docker.compose.project.working_dir":str(root),
                    "com.docker.compose.project.config_files":str(root/"compose.yaml")}
            return "|".join(map(json.dumps,(labels,prior["core"]["image"],"running" if running else "exited")))
        if args==("ps","-q","--no-trunc"):
            assert not running
            return worker
        if args[:2]==("container","inspect") and args[-1]==worker:
            return json.dumps([{"Type":"bind","RW":True,"Source":str(root/"data/core")}]
                              if scenario=="other-writer" else [])
        if args==("start",core):
            assert not running
            commands.append("start-same-core")
            running=True
            return core
        pytest.fail("Unexpected Docker command "+str(args))
    monkeypatch.setattr(u.assets,"docker",docker)
    def activated(path,prepared):
        assert running and path==root and prepared==candidate
        value=json.loads(marker.read_text())
        assert value["phase"]=="updating" and value["candidate_sha256"]==digest
        return {"backup_evidence":{"backup_mode":"skip"}}
    monkeypatch.setattr(u,"check_activation",activated)
    owner=(marker.stat().st_uid,marker.stat().st_gid)
    if scenario=="success":
        assert bridge._claim_legacy_skip(root,tmp_path/"historical",candidate,confirmed=True,backup_mode="skip")=={
            "backup_evidence":{"backup_mode":"skip"}}
        assert (marker.stat().st_uid,marker.stat().st_gid)==owner
        assert marker.stat().st_mode & 0o777==0o600
    else:
        with pytest.raises(ValueError):
            bridge._claim_legacy_skip(root,tmp_path/"historical",candidate,confirmed=True,backup_mode="skip")
        assert json.loads(marker.read_text())==({**capture,"owner":"9"*64} if scenario=="marker-changed" else capture)
    assert running and commands==["stop-core","start-same-core"]
    assert not list(marker.parent.glob(".legacy-skip-*"))


def test_public_bridge_requires_release_gate(monkeypatch):
    monkeypatch.setattr(bridge.update,"PRODUCTION_EXECUTION_ENABLED",False)
    def no_call(*args,**kwargs):
        pytest.fail("Unexpected portal request before release")
    with pytest.raises(ValueError,match="not released"):
        bridge.apply_reviewed(no_call,None,None,None,None,None,backup_mode="skip",confirmed=True)
    for mode,confirmed in (("backup",False),(None,True),("skip",1)):
        with pytest.raises(ValueError,match="Explicit migration"):
            bridge.apply_reviewed(no_call,None,None,None,None,None,backup_mode=mode,confirmed=confirmed)
