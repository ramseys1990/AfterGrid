import hashlib
import io
import tarfile
from pathlib import Path
import pytest
import core_update as update

COMMIT="a"*40

def test_build_candidate_records_and_checks_source_metadata(tmp_path,monkeypatch):
    import json
    commands=[]
    configs=[]
    monkeypatch.setenv("DOCKER_CONFIG",str(tmp_path/"host-credentials"))
    def build(command,**kwargs):
        commands.append(command)
        config=Path(kwargs["env"]["DOCKER_CONFIG"])
        assert config.is_dir() and config.stat().st_mode&0o077==0
        assert config!=tmp_path/"host-credentials"
        assert kwargs["env"]["DOCKER_HOST"]=="unix:///var/run/docker.sock"
        (config/"buildx-metadata").write_text("temporary build state")
        configs.append(config)
    monkeypatch.setattr(update.subprocess,"run",build)
    def docker(*args):
        name=Path(commands[-1][-1]).name
        if args[3]=="{{.Id}}":return "sha256:"+("1" if name=="core" else "2")*64
        return json.dumps({"org.opencontainers.image.revision":COMMIT,
                           "org.opencontainers.image.source":"https://github.com/ramseys1990/AfterGrid",
                           "org.aftergrid.component":name})
    monkeypatch.setattr(update.assets,"docker",docker)
    rows=update.build_candidate(tmp_path,COMMIT,"123456789abc")
    assert set(rows)=={"core","worker"}
    assert rows["core"]["image"]=="sha256:"+"1"*64
    assert rows["worker"]["image"]=="sha256:"+"2"*64
    assert len(configs)==2 and configs[0]==configs[1]
    assert not configs[0].exists()
    for name,command in zip(("core","worker"),commands):
        assert "org.opencontainers.image.revision="+COMMIT in command
        assert "org.aftergrid.component="+name in command
        assert command[-1]==str(tmp_path/name)


def test_failed_build_removes_private_docker_client_state(tmp_path,monkeypatch):
    import subprocess
    configs=[]
    def fail(command,**kwargs):
        config=Path(kwargs["env"]["DOCKER_CONFIG"])
        (config/"partial-metadata").write_text("incomplete build")
        configs.append(config)
        raise subprocess.CalledProcessError(1,command)
    monkeypatch.setattr(update.subprocess,"run",fail)
    monkeypatch.setattr(update.assets,"docker",lambda *a:pytest.fail("Build failed before image inspection"))
    with pytest.raises(subprocess.CalledProcessError):
        update.build_candidate(tmp_path,COMMIT,"123456789abc")
    assert len(configs)==1 and not configs[0].exists()

@pytest.mark.parametrize("change", [None, {"org.opencontainers.image.revision":"b"*40},
    {"org.opencontainers.image.source":"https://example.test/other"}, {"org.aftergrid.component":"other"}])
def test_build_candidate_rejects_missing_or_mismatched_metadata(tmp_path,monkeypatch,change):
    import json
    expected={"org.opencontainers.image.revision":COMMIT,
              "org.opencontainers.image.source":"https://github.com/ramseys1990/AfterGrid",
              "org.aftergrid.component":"core"}
    labels=None if change is None else {**expected,**change}
    monkeypatch.setattr(update.subprocess,"run",lambda *a,**kw:None)
    monkeypatch.setattr(update.assets,"docker",lambda *a:"sha256:"+"1"*64 if a[3]=="{{.Id}}" else json.dumps(labels))
    with pytest.raises(ValueError,match="metadata mismatch"):
        update.build_candidate(tmp_path,COMMIT,"123456789abc")

@pytest.mark.parametrize("commit,suffix", [("main","123456789abc"),(COMMIT,"invalid")])
def test_build_candidate_refuses_unbound_identity_before_build(tmp_path,monkeypatch,commit,suffix):
    monkeypatch.setattr(update.subprocess,"run",lambda *a,**kw:pytest.fail("Must not build"))
    with pytest.raises(ValueError,match="Exact commit"):
        update.build_candidate(tmp_path,commit,suffix)

@pytest.mark.skipif(__import__("os").name=="nt", reason="Linux build-context permissions")
def test_candidate_modes_support_unprivileged_image_under_private_umask(tmp_path):
    import os
    import stat
    path=tmp_path/"private-source.tar.gz"
    entries={"compose.yaml":(b"compose",0o600), "core/Dockerfile":(b"core",0o600),
             "worker/Dockerfile":(b"worker",0o600), "core/app.py":(b"print('readable')",0o600),
             "core/nested/start.sh":(b"#!/bin/sh\n",0o4777)}
    with tarfile.open(path,"w:gz") as tar:
        for name,(value,mode) in entries.items():
            info=tarfile.TarInfo("AfterGrid-"+COMMIT+"/"+name)
            info.size=len(value)
            info.mode=mode
            tar.addfile(info,io.BytesIO(value))
    digest=hashlib.sha256(path.read_bytes()).hexdigest()
    source=tmp_path/"source"
    previous=os.umask(0o077)
    try:update.extract_candidate(path,source,COMMIT,digest)
    finally:os.umask(previous)
    assert stat.S_IMODE(source.stat().st_mode)==0o700
    assert stat.S_IMODE((source/"core/app.py").stat().st_mode)==0o644
    assert stat.S_IMODE((source/"core/nested/start.sh").stat().st_mode)==0o755
    assert stat.S_IMODE((source/"core").stat().st_mode)==0o755
    assert stat.S_IMODE((source/"core/nested").stat().st_mode)==0o755

def archive(path, entries):
    with tarfile.open(path,"w:gz") as tar:
        for name,value in entries.items():
            info=tarfile.TarInfo("AfterGrid-"+COMMIT+"/"+name)
            info.size=len(value)
            info.mode=0o644
            tar.addfile(info,io.BytesIO(value))
    return hashlib.sha256(path.read_bytes()).hexdigest()

def fixture(tmp_path):
    entries={"compose.yaml":b"compose","core/Dockerfile":b"core","worker/Dockerfile":b"worker",
             "modules/test/compose.yaml":b"module","data/secret":b"not release data"}
    path=tmp_path/"candidate.tar.gz"
    digest=archive(path,entries)
    return path,digest,entries

def test_candidate_extract_scope(tmp_path):
    path,digest,entries=fixture(tmp_path)
    source=tmp_path/"source"
    update.extract_candidate(path,source,COMMIT,digest)
    assert not (source/"data").exists()
    (source/".env").write_text("local settings")
    assert update.check_scope(source,source)["env_sha256"]
    installed=tmp_path/"installed"
    import shutil
    shutil.copytree(source,installed)
    (source/"modules/test/compose.yaml").write_text("changed")
    with pytest.raises(ValueError,match="Module changes"):
        update.check_scope(installed,source)

def test_candidate_rejects_bad_archive(tmp_path):
    path,digest,entries=fixture(tmp_path)
    with pytest.raises(ValueError,match="checksum"):
        update.extract_candidate(path,tmp_path/"bad",COMMIT,"b"*64)
    entries["core/../../escape"]=b"bad"
    digest=archive(path,entries)
    with pytest.raises(ValueError,match="path"):
        update.extract_candidate(path,tmp_path/"traversal",COMMIT,digest)
    assert not (tmp_path/"escape").exists()

def test_prepare_does_not_activate(tmp_path,monkeypatch):
    path,digest,entries=fixture(tmp_path)
    root=tmp_path/"installed"
    update.extract_candidate(path,root,COMMIT,digest)
    (root/".env").write_text("preserved")
    before={"core":{"image":"sha256:"+"1"*64},"worker":{"image":"sha256:"+"2"*64}}
    monkeypatch.setattr(update.assets,"local_docker",lambda:"linux/amd64")
    monkeypatch.setattr(update,"live_core",lambda root:before)
    monkeypatch.setattr(update,"build_candidate",lambda *a:{"core":{"image":"sha256:"+"3"*64},"worker":{"image":"sha256:"+"4"*64}})
    import json
    result=update.prepare(root,tmp_path/"updates",path,COMMIT,digest)
    plan=json.loads((result/"candidate.json").read_text())
    assert plan["previous"]==before and plan["activated"] is False and plan["rollback_ready"] is False
    assert (root/".env").read_text()=="preserved"


def test_core_backup_gate_requires_exact_fresh_sealed_pins():
    import json
    now=2000
    plan={"prepared_at":1000}
    rows=[]
    for key in ("core","worker"):
        rows.append({"key":key,"snapshot_job":1 if key=="core" else 3,
                     "verification_job":2 if key=="core" else 4,"captured_at":1500,
                     "snapshot_id":"a"*64,"verification":"isolated","repository_status":"present",
                     "aftergrid_pinned":True,"content_metadata_included":True,"envelope_sha256":"b"*64})
    inventory={"format":1,"manifest_job":5,"created":1600,"records":rows}
    def seal():
        return {"format":1,"phase":"sealed","modules":[],"manifest_job":5,
                "inventory_sha256":hashlib.sha256(json.dumps(inventory,sort_keys=True,separators=(",",":")).encode()).hexdigest()}
    assert set(update.validate_backup_evidence(plan,seal(),inventory,now))=={"core","worker"}
    old=seal()
    rows[0]["aftergrid_pinned"]=False
    with pytest.raises(ValueError,match="changed"):
        update.validate_backup_evidence(plan,old,inventory,now)
    with pytest.raises(ValueError,match="protected"):
        update.validate_backup_evidence(plan,seal(),inventory,now)
    rows[0]["aftergrid_pinned"]=True
    with pytest.raises(ValueError,match="Fresh"):
        update.validate_backup_evidence(plan,seal(),inventory,4000)
    with pytest.raises(ValueError,match="Fresh"):
        update.validate_backup_evidence({"prepared_at":1700},seal(),inventory,now)
    rows[1]["envelope_sha256"]=None
    with pytest.raises(ValueError,match="digest"):
        update.validate_backup_evidence(plan,seal(),inventory,now)


def test_prior_image_archive_identity(tmp_path):
    import json
    payload=b'{"architecture":"amd64","os":"linux"}'
    digest=hashlib.sha256(payload).hexdigest()
    name="blobs/sha256/"+digest
    path=tmp_path/"images.tar"
    def make(config):
        with tarfile.open(path,"w") as tar:
            for filename,data in {"manifest.json":json.dumps([{"Config":name}]).encode(),name:config}.items():
                member=tarfile.TarInfo(filename)
                member.size=len(data)
                tar.addfile(member,io.BytesIO(data))
    make(payload)
    assert update.image_archive_identities(path)=={"sha256:"+digest}
    make(b"tampered")
    with pytest.raises(ValueError,match="identity mismatch"):
        update.image_archive_identities(path)


def test_activation_gate_rejects_unclaimed_or_wrong_candidate(tmp_path,monkeypatch):
    import json
    root=tmp_path/"root"
    root.mkdir()
    candidate=tmp_path/"candidate"
    candidate.mkdir()
    plan=candidate/"candidate.json"
    plan.write_text("{}")
    plan.chmod(0o600)
    monkeypatch.setattr(update,"verify_retention",lambda *a:{"candidate_sha256":"a"*64})
    monkeypatch.setattr(update,"check_backups",lambda *a:{"inventory_sha256":"b"*64})
    marker=root/"data/core/recovery-maintenance.json"
    marker.parent.mkdir(parents=True)
    def write(phase,digest):
        marker.write_text(json.dumps({"phase":phase,"candidate_sha256":digest,"inventory_sha256":"b"*64}))
        marker.chmod(0o600)
    write("sealed","a"*64)
    with pytest.raises(ValueError,match="claim"):
        update.check_activation(root,candidate)
    write("updating","c"*64)
    with pytest.raises(ValueError,match="claim"):
        update.check_activation(root,candidate)
    write("updating","a"*64)
    assert update.check_activation(root,candidate)["activation_enabled"] is False


def test_checkpoint_archive_validates_database_and_rejects_special_files(tmp_path):
    import sqlite3
    db=tmp_path/"fixture.sqlite3"
    with sqlite3.connect(db) as con:
        con.execute("CREATE TABLE admin(id INTEGER)")
    path=tmp_path/"checkpoint.tar"
    with tarfile.open(path,"w") as tar:
        tar.add(db,arcname="./core.sqlite3")
    assert update.checkpoint_archive(path,"core.sqlite3",{"admin"})["database_integrity"]
    with tarfile.open(path,"a") as tar:
        link=tarfile.TarInfo("link")
        link.type=tarfile.SYMTYPE
        link.linkname="/etc/passwd"
        tar.addfile(link)
    with pytest.raises(ValueError,match="link or special"):
        update.checkpoint_archive(path,"core.sqlite3",{"admin"})


def test_unpack_checkpoint_rejects_changed_archive(tmp_path):
    import sqlite3
    db=tmp_path/"db.sqlite3"
    with sqlite3.connect(db) as con:con.execute("CREATE TABLE admin(id INTEGER)")
    path=tmp_path/"state.tar"
    with tarfile.open(path,"w") as tar:tar.add(db,arcname="./core.sqlite3")
    report=update.checkpoint_archive(path,"core.sqlite3",{"admin"})
    update.unpack_checkpoint(path,tmp_path/"valid",report,"core.sqlite3",{"admin"})
    assert (tmp_path/"valid/core.sqlite3").read_bytes()==db.read_bytes()
    with pytest.raises(ValueError,match="changed"):
        update.unpack_checkpoint(path,tmp_path/"invalid",{**report,"sha256":"0"*64},"core.sqlite3",{"admin"})


def test_candidate_trial_not_available_without_disposable_guard(tmp_path,monkeypatch):
    monkeypatch.delenv("AFTERGRID_DISPOSABLE_RECOVERY_TEST",raising=False)
    with pytest.raises(ValueError,match="Disposable"):
        update.candidate_trial(tmp_path,tmp_path,lambda:None)


def test_trial_returns_to_previous_on_probe_failure(tmp_path,monkeypatch):
    import json
    images={name:{"tag":name,"image":"sha256:"+"a"*64} for name in ("core","worker")}
    prior={"core":{"tag":"old-core"},"worker":{"tag":"old-worker"}}
    root=tmp_path/"root"
    root.mkdir()
    candidate=tmp_path/"candidate"
    candidate.mkdir()
    calls=[]
    def compose(root,*args,override=None):
        calls.append(args)
        if args[0]=="config":
            return json.dumps({"services":{name:{"image":images[name]["tag"],"pull_policy":"never",
              "volumes":[{"type":"bind","source":str(candidate/(name+"-trial")),
                         "target":"/data" if name=="core" else "/worker-state"}]} for name in images}})
        return ""
    monkeypatch.setattr(update,"scoped_compose",compose)
    monkeypatch.setattr(update,"capture_stopped_checkpoint",lambda *a:{"archives":{"core":{},"worker":{}}})
    monkeypatch.setattr(update,"unpack_checkpoint",lambda *a:None)
    def replace(root,refs,override=None):
        calls.append(("replace",refs))
        return refs
    monkeypatch.setattr(update,"replace_core",replace)
    def fail():raise RuntimeError("candidate probe failed")
    with pytest.raises(RuntimeError,match="probe failed"):
        update.trial_replacement(root,candidate,{"previous":prior,"candidate":images,
                                 "configuration":{"compose_sha256":"1"*64,"env_sha256":"2"*64,"modules_sha256":"3"*64}},
                                 {"previous":prior,"candidate_sha256":"b"*64},fail)
    report=json.loads((candidate/"activation.json").read_text())
    assert report["phase"]=="returned_to_previous" and not report["trial_verified"]
    assert calls[-1]==("replace",prior)
    assert all(c==("stop","core","worker") for c in calls if c[0]=="stop")


def test_candidate_source_digest_detects_core_changes(tmp_path):
    for name in ("core","worker","modules"):
        (tmp_path/name).mkdir()
        (tmp_path/name/"fixture").write_text(name)
    (tmp_path/"compose.yaml").write_text("services: {}")
    digest=update.candidate_source_digest(tmp_path)
    (tmp_path/"core/fixture").write_text("changed")
    assert update.candidate_source_digest(tmp_path)!=digest


def test_inspect_trial_never_claims_production_activation(tmp_path):
    import json
    plan={"previous":{"core":{},"worker":{}}}
    path=tmp_path/"candidate.json"
    path.write_text(json.dumps(plan))
    path.chmod(0o600)
    assert update.inspect_trial(tmp_path)["phase"]=="not_started"
    state={"format":1,"trial_only":True,"candidate_sha256":hashlib.sha256(path.read_bytes()).hexdigest(),
           "previous":plan["previous"],"phase":"replacing"}
    update.write_private_json(tmp_path/"activation.json",state)
    report=update.inspect_trial(tmp_path)
    assert report["requires_inspection"] and not report["production_activation"]


def test_reconcile_trial_refuses_non_disposable_root(tmp_path,monkeypatch):
    monkeypatch.setenv("AFTERGRID_DISPOSABLE_RECOVERY_TEST","1")
    with pytest.raises(ValueError,match="Disposable|disposable"):
        update.reconcile_trial(tmp_path,tmp_path)


def test_trial_inventory_rejects_foreign_project_container(tmp_path,monkeypatch):
    import json
    plan={"candidate":{"core":{"image":"sha256:"+"a"*64}},"previous":{"core":{"image":"sha256:"+"b"*64}}}
    def docker(*args,**kwargs):
        if args[0]=="ps":return "c"*64
        return "|".join(json.dumps(x) for x in ({"com.docker.compose.project":"other",
            "com.docker.compose.service":"core","com.docker.compose.project.working_dir":str(tmp_path),
            "com.docker.compose.project.config_files":str(tmp_path/"compose.yaml")},
            "sha256:"+"b"*64,"running",[]))
    monkeypatch.setattr(update.assets,"docker",docker)
    with pytest.raises(ValueError,match="Unexpected container"):
        update.trial_container_inventory(tmp_path,tmp_path,plan)


def test_source_transition_resumes_and_restores(tmp_path):
    import json
    root=tmp_path/"root"
    root.mkdir()
    stage=root/".core-update-source-fixture"
    stage.mkdir()
    for part in ("new","old"):(stage/part).mkdir()
    records={}
    for name in ("core","worker"):
        (root/name).mkdir()
        (root/name/"file").write_text("old-"+name)
        (stage/"new"/name).mkdir()
        (stage/"new"/name/"file").write_text("new-"+name)
        records[name]={"previous":update.source_tree_digest(root/name),"candidate":update.source_tree_digest(stage/"new"/name)}
    update.write_private_json(stage/"source-transition.json",{"format":1,"root":str(root),"sources":records,"phase":"staged"})
    (root/"core").rename(stage/"old/core") # interrupted between renames
    assert update.source_transition(root,stage,True)["phase"]=="promoted"
    assert (root/"core/file").read_text()=="new-core"
    assert (root/"worker/file").read_text()=="new-worker"
    assert update.source_transition(root,stage,True)["phase"]=="promoted"
    assert update.source_transition(root,stage,False)["phase"]=="restored"
    assert (root/"core/file").read_text()=="old-core"
    assert (stage/"new/worker/file").read_text()=="new-worker"
    (stage/"new/core/file").write_text("tampered")
    with pytest.raises(ValueError,match="Unknown source arrangement"):
        update.source_transition(root,stage,True)


def test_restore_core_bind_retains_failed_state(tmp_path):
    import json,sqlite3
    root=tmp_path/"root"
    live=root/"data/core"
    live.mkdir(parents=True)
    (live/"failed-marker").write_text("failed candidate")
    source=tmp_path/"source"
    source.mkdir()
    with sqlite3.connect(source/"core.sqlite3") as con:
        for name in ("admin","sessions","first_run"):con.execute("CREATE TABLE "+name+"(id INTEGER)")
    digest="a"*64
    update.write_private_json(source/"recovery-maintenance.json",{"phase":"updating","candidate_sha256":digest})
    checkpoint=tmp_path/"checkpoint"
    checkpoint.mkdir()
    archive=checkpoint/"core.tar"
    with tarfile.open(archive,"w") as tar:tar.add(source,arcname=".")
    report=update.checkpoint_archive(archive,"core.sqlite3",{"admin","sessions","first_run"})
    failed=update.restore_core_bind(root,checkpoint,report,digest[:20],digest)
    assert (failed/"failed-marker").read_text()=="failed candidate"
    assert (live/"core.sqlite3").is_file() and not (live/"failed-marker").exists()


def test_finish_promotion_requires_disposable_scope(tmp_path,monkeypatch):
    monkeypatch.delenv("AFTERGRID_DISPOSABLE_RECOVERY_TEST",raising=False)
    with pytest.raises(ValueError,match="Disposable"):
        update.finish_disposable_promotion(tmp_path,tmp_path)


def test_restore_core_bind_resumes_after_first_rename(tmp_path):
    import sqlite3
    root=tmp_path/"root"
    live=root/"data/core"
    live.mkdir(parents=True)
    (live/"failed-marker").write_text("keep")
    source=tmp_path/"source"
    source.mkdir()
    with sqlite3.connect(source/"core.sqlite3") as con:
        for name in ("admin","sessions","first_run"):con.execute("CREATE TABLE "+name+"(id INTEGER)")
    digest="a"*64
    update.write_private_json(source/"recovery-maintenance.json",{"phase":"updating","candidate_sha256":digest})
    checkpoint=tmp_path/"checkpoint"
    checkpoint.mkdir()
    archive=checkpoint/"core.tar"
    with tarfile.open(archive,"w") as tar:tar.add(source,arcname=".")
    report=update.checkpoint_archive(archive,"core.sqlite3",{"admin","sessions","first_run"})
    staged=live.parent/(".core-restore-"+digest[:20])
    update.unpack_checkpoint(archive,staged,report,"core.sqlite3",{"admin","sessions","first_run"})
    failed=live.parent/(".core-failed-"+digest[:20])
    live.rename(failed)
    assert update.restore_core_bind(root,checkpoint,report,digest[:20],digest)==failed
    assert update.restore_core_bind(root,checkpoint,report,digest[:20],digest)==failed
    assert (failed/"failed-marker").read_text()=="keep"
    assert (live/"core.sqlite3").is_file()


def test_resume_canonical_rollback_requires_disposable_scope(tmp_path,monkeypatch):
    monkeypatch.delenv("AFTERGRID_DISPOSABLE_RECOVERY_TEST",raising=False)
    with pytest.raises(ValueError,match="Disposable"):
        update.resume_disposable_rollback(tmp_path,tmp_path)



@pytest.mark.parametrize('tamper', [False, True])
def test_oci_archive_root_identity_is_bound_to_configuration(tmp_path,tamper):
    import json
    blobs={}
    def blob(value,kind):
        data=json.dumps(value).encode()
        digest=hashlib.sha256(data).hexdigest()
        blobs['blobs/sha256/'+digest]=data
        return {'digest':'sha256:'+digest,'size':len(data),'mediaType':kind}
    config=blob({'architecture':'amd64','os':'linux'},'application/vnd.oci.image.config.v1+json')
    manifest=blob({'config':config,'layers':[]},'application/vnd.oci.image.manifest.v1+json')
    root=blob({'manifests':[manifest]},'application/vnd.oci.image.index.v1+json')
    expected={root['digest']}
    blobs['index.json']=json.dumps({'manifests':[root]}).encode()
    blobs['manifest.json']=json.dumps([{'Config':'blobs/sha256/'+config['digest'][7:]}]).encode()
    if tamper:blobs['blobs/sha256/'+manifest['digest'][7:]]=b'X'*manifest['size']
    path=tmp_path/'images.tar'
    with tarfile.open(path,'w') as tar:
        for name,data in blobs.items():
            member=tarfile.TarInfo(name);member.size=len(data)
            tar.addfile(member,io.BytesIO(data))
    if tamper:
        with pytest.raises(ValueError,match='identity mismatch'):update.image_archive_identities(path,expected)
    else:
        assert update.image_archive_identities(path,expected)==expected
        assert update.image_archive_identities(path,{'sha256:'+'f'*64})!=expected
        assert update.image_archive_identities(path)=={config['digest']}

def test_future_approval_source_mismatch_refused_before_build(tmp_path,monkeypatch):
    import json
    path,_,entries=fixture(tmp_path)
    entries["core/VERSION"]=b"1.10.0\n"
    digest=archive(path,entries)
    root=tmp_path/"installed"
    update.extract_candidate(path,root,COMMIT,digest)
    (root/".env").write_text("local")
    record={"version":"1.10.0","commit":COMMIT,"archive_sha256":digest,
            "source_sha256":"a"*64,"asset_id":123,"size":path.stat().st_size,"approval_commit":"e"*40}
    prior={"core":{"image":"sha256:"+"1"*64},"worker":{"image":"sha256:"+"2"*64}}
    monkeypatch.setattr(update.assets,"local_docker",lambda:"linux/amd64")
    monkeypatch.setattr(update,"live_core",lambda root:prior)
    monkeypatch.setattr(update,"build_candidate",lambda *a:pytest.fail("Build before source digest verification"))
    with pytest.raises(ValueError,match="source digest differs"):
        update.prepare(root,tmp_path/"updates",path,COMMIT,digest,expected_version="1.10.0",future_approval=record)
    assert list((tmp_path/"updates").iterdir())==[]
    record["source_sha256"]=update.candidate_source_digest(root)
    monkeypatch.setattr(update,"build_candidate",lambda *a:{"core":{"image":"sha256:"+"3"*64},"worker":{"image":"sha256:"+"4"*64}})
    candidate=update.prepare(root,tmp_path/"updates",path,COMMIT,digest,
                             expected_version="1.10.0",future_approval=record)
    plan=json.loads((candidate/"candidate.json").read_text())
    assert plan["future_approval"]==record and plan["activated"] is False


@pytest.mark.parametrize("listed,state,second,allowed,recheck",[
    ("",None,None,True,False),
    ("known","exited","",True,True),
    ("short","exited","",True,True),
    ("known","exited","known",False,True),
    ("known","exited","unknown",False,True),
    ("known","running",None,False,False),
    ("known","restarting",None,False,False),
    ("unknown",None,None,False,False),
    ("multiple",None,None,False,False),
])
def test_rollback_volume_guard_only_rechecks_known_exited_worker(monkeypatch,listed,state,second,allowed,recheck):
    worker="a"*64
    values={"known":worker,"short":worker[:12],"unknown":"b"*12,
            "multiple":worker[:12]+"\n"+"b"*12,"":""}
    calls=[]
    reads=iter([listed,second])
    sleeps=[]
    def docker(*args):
        calls.append(args)
        if args==("ps","-q","--filter","volume=aftergrid-core_worker_state"):
            return values[next(reads)]
        assert args==("container","inspect","--format","{{.State.Status}}",worker)
        assert state is not None
        return state
    monkeypatch.setattr(update.assets,"docker",docker)
    monkeypatch.setattr(update.time,"sleep",sleeps.append)
    if allowed:
        update.require_idle_rollback_volume({"worker":{"container":worker}})
    else:
        with pytest.raises(ValueError,match="Worker state still in use"):
            update.require_idle_rollback_volume({"worker":{"container":worker}})
    assert sleeps==([0.25] if recheck else [])
    assert sum(c[0]=="ps" for c in calls)==(2 if recheck else 1)


def test_rollback_volume_guard_does_not_recheck_unknown_worker(monkeypatch):
    monkeypatch.setattr(update.assets,"docker",lambda *args:"a"*12 if args[0]=="ps" else pytest.fail("Unexpected inspection"))
    monkeypatch.setattr(update.time,"sleep",lambda *_:pytest.fail("Unexpected recheck"))
    with pytest.raises(ValueError,match="Worker state still in use"):
        update.require_idle_rollback_volume({})
