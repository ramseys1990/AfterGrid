import copy
import hashlib
import json
import os
import shutil
import subprocess

import pytest
from worker import community_policy as policy


def raw(value):
    return json.dumps(value).encode()


def fixture():
    review={"id":"community-fixture","version":"1.0.0","architectures":["amd64","arm64"],
            "image":"ghcr.io/example/fixture@sha256:"+"a"*64,
            "port":8101,"container_port":8080,"user":"10001:10001","tmpfs":True,
            "manifest_sha256":"0"*64,"compose_sha256":"0"*64,
            "license":"MIT","source":"https://github.com/example/fixture"}
    manifest={"id":review["id"],"name":"Fixture","category":"Tools","description":"Disposable policy fixture",
              "upstream":review["source"],"port":8101,"dependencies":[],
              "readiness_url":"http://aftergrid-community-fixture:8080/",
              "loopback_only":True,"lan_shareable":True,"setup_note":"Review LAN access before sharing."}
    compose=policy.expected_source(review)
    review["manifest_sha256"]=hashlib.sha256(raw(manifest)).hexdigest()
    review["compose_sha256"]=hashlib.sha256(raw(compose)).hexdigest()
    return review,manifest,compose


def resolved(review,compose,bind="127.0.0.1"):
    value=copy.deepcopy(compose)
    value["name"]="aftergrid-"+review["id"]
    value["services"][review["id"]]["ports"]=[{"mode":"ingress","host_ip":bind,
        "target":8080,"published":"8101","protocol":"tcp"}]
    return value


def test_exact_reviewed_source_and_resolved_config():
    review,manifest,compose=fixture()
    assert policy.validate_source(review,raw(manifest),raw(compose),"amd64")==manifest
    for bind in ("127.0.0.1","192.168.4.22"):
        config=resolved(review,compose,bind)
        assert policy.validate_resolved(review,raw(config),bind)==config
    with pytest.raises(ValueError):policy.validate_source(review,raw(manifest),raw(compose),"386")
    with pytest.raises(ValueError):policy.validate_source(review,raw(manifest)+b" ",raw(compose),"amd64")
    with pytest.raises(ValueError):policy.validate_source(review,raw(manifest),raw(compose)+b" ","amd64")


@pytest.mark.parametrize("field,value",[
    ("privileged",True),("pid","host"),("ipc","host"),("network_mode","host"),
    ("volumes",["/var/run/docker.sock:/var/run/docker.sock"]),("volumes",["/opt/aftergrid/data/core:/data"]),
    ("devices",["/dev/sda:/dev/sda"]),("cap_add",["SYS_ADMIN"]),("build","."),
    ("command",["sh"]),("entrypoint",["sh"]),("env_file","/etc/passwd"),
    ("environment",{"TOKEN":"x"}),("extends",{"file":"../other.yaml","service":"app"}),
    ("profiles",["hidden"]),("depends_on",["other"]),("user","0:0"),("read_only",False),
    ("security_opt",[]),("image","example:latest"),("tmpfs",["/root"]),("cap_drop",[]),
    ("extra_hosts",["host:host-gateway"]),("ports",["0.0.0.0:8101:8080"])
])
def test_even_reviewed_hash_cannot_waive_source_or_effective_policy(field,value):
    review,manifest,compose=fixture()
    config=resolved(review,compose)
    compose["services"][review["id"]][field]=value
    review["compose_sha256"]=hashlib.sha256(raw(compose)).hexdigest()
    with pytest.raises(ValueError):policy.validate_source(review,raw(manifest),raw(compose),"amd64")
    config["services"][review["id"]][field]=value
    with pytest.raises(ValueError):policy.validate_resolved(review,raw(config),"127.0.0.1")


@pytest.mark.parametrize("field,value",[
    ("include",["/etc/passwd"]),("volumes",{"host":{"external":True}}),
    ("secrets",{"secret":{"file":"/etc/passwd"}}),("configs",{"config":{"file":"/etc/passwd"}}),
    ("networks",{"default":{"external":True,"name":"host"}})])
def test_top_level_escape_routes(field,value):
    review,manifest,compose=fixture()
    config=resolved(review,compose)
    compose[field]=value
    review["compose_sha256"]=hashlib.sha256(raw(compose)).hexdigest()
    with pytest.raises(ValueError):policy.validate_source(review,raw(manifest),raw(compose),"amd64")
    config[field]=value
    with pytest.raises(ValueError):policy.validate_resolved(review,raw(config),"127.0.0.1")


def test_identity_and_exposure_cannot_be_self_authorized():
    review,manifest,compose=fixture()
    manifest["id"]="core"
    review["manifest_sha256"]=hashlib.sha256(raw(manifest)).hexdigest()
    with pytest.raises(ValueError):policy.validate_source(review,raw(manifest),raw(compose),"amd64")
    for bind in ("0.0.0.0","8.8.8.8","::","::1"):
        with pytest.raises(ValueError):policy.validate_resolved(review,raw(resolved(review,compose,bind)),bind)
    with pytest.raises(ValueError):policy.parse(b'{"image":"one","image":"two"}')
    with pytest.raises(ValueError):policy.parse(b'{"value":NaN}')
    with pytest.raises(ValueError):policy.parse(b"x"*(policy.MAX_BYTES+1))


def test_only_observed_compose_noop_defaults_allowed():
    review,manifest,compose=fixture()
    config=resolved(review,compose)
    service=config["services"][review["id"]]
    service.update(command=None,entrypoint=None)
    config["networks"]["apps"]["ipam"]={}
    assert policy.validate_resolved(review,raw(config),"127.0.0.1")==config
    for field in ("command","entrypoint"):
        changed=copy.deepcopy(config)
        changed["services"][review["id"]][field]=[]
        with pytest.raises(ValueError):policy.validate_resolved(review,raw(changed),"127.0.0.1")
    config["networks"]["apps"]["ipam"]={"driver":"default"}
    with pytest.raises(ValueError):policy.validate_resolved(review,raw(config),"127.0.0.1")


def test_real_compose_resolution_without_running_containers(tmp_path):
    if not shutil.which("docker"):pytest.skip("Compose CLI unavailable")
    version=subprocess.run(["docker","compose","version"],capture_output=True)
    if version.returncode:pytest.skip("Compose CLI unavailable")
    review,manifest,compose=fixture()
    path=tmp_path/"compose.yaml";path.write_bytes(raw(compose))
    policy.validate_source(review,raw(manifest),path.read_bytes(),"amd64")
    for bind in ("127.0.0.1","192.168.4.22"):
        result=subprocess.run(["docker","compose","--project-name","aftergrid-"+review["id"],
            "--project-directory",str(tmp_path),"-f",str(path),"config","--format","json"],
            env={**os.environ,"AFTERGRID_MODULE_BIND":bind},capture_output=True,check=True,timeout=20)
        try:policy.validate_resolved(review,result.stdout,bind)
        except ValueError:
            pytest.fail("Native Compose normalized fixture differs from policy:\\n"+result.stdout.decode("utf-8"))


@pytest.fixture
def reviewed_worker(tmp_path,monkeypatch):
    from worker import worker
    review,manifest,compose=fixture()
    directory=tmp_path/"modules"/review["id"]
    directory.mkdir(parents=True)
    (directory/"module.yaml").write_bytes(raw(manifest))
    (directory/"compose.yaml").write_bytes(raw(compose))
    # An existing official app remains available even if community admission fails.
    official=tmp_path/"modules"/"official";official.mkdir()
    (official/"module.yaml").write_text('{"id":"official"}')
    (official/"compose.yaml").write_text("{}")
    monkeypatch.setattr(worker,"MODULES",directory.parent)
    monkeypatch.setattr(worker,"STATE",tmp_path/"state")
    monkeypatch.setattr(worker,"COMMUNITY_REVIEWS",{})
    monkeypatch.setattr(worker,"RECOVERY_OFFLINE",False)
    monkeypatch.setattr(worker,"RECOVERY_CORE_ONLY",False)
    monkeypatch.setattr(worker.platform,"machine",lambda:"x86_64")
    worker.init()
    return worker,review,manifest,compose,directory


def test_worker_admission_is_core_owned_and_rechecks_queued_job(reviewed_worker,monkeypatch):
    worker,review,manifest,compose,directory=reviewed_worker
    ident=review["id"]
    assert set(worker.catalog())=={"official"}
    with pytest.raises(ValueError):worker.enqueue(ident,"install")
    with pytest.raises(ValueError):worker.enqueue_batch("a"*48,[ident])
    worker.COMMUNITY_REVIEWS[ident]=review
    assert worker.catalog()[ident]==manifest
    for action in ("update","snapshot","verify-snapshot","exec","prepare-graph"):
        with pytest.raises(ValueError):worker.enqueue(ident,action,backup_confirmed=True)
    with pytest.raises(ValueError):worker.command(ident,"up")
    assert worker.command("official","down")[:4]==["docker","compose","--project-name","aftergrid-official"]
    job=worker.enqueue(ident,"install")
    # Mutating the mounted source after enqueue cannot authorize a new image.
    (directory/"compose.yaml").write_bytes(raw(compose)+b" ")
    assert set(worker.catalog())=={"official"}
    monkeypatch.setattr(worker,"run",lambda *a:pytest.fail("Unapproved queued job executed"))
    worker.execute(worker.jobs()[0])
    assert worker.jobs()[0]["id"]==job and worker.jobs()[0]["state"]=="failed"


def test_worker_resolves_exact_source_and_uses_same_effective_bytes(reviewed_worker,monkeypatch):
    worker,review,manifest,compose,directory=reviewed_worker
    ident=review["id"];worker.COMMUNITY_REVIEWS[ident]=review
    env=worker.compose_env(ident)
    expected=resolved(review,compose)
    observed=[]
    def resolve(argv,**kw):
        observed.append((argv,kw))
        assert kw["input"]==(directory/"compose.yaml").read_bytes()
        assert argv[-4:]==["-","config","--format","json"]
        assert "--env-file" in argv and kw["env"]==env
        return subprocess.CompletedProcess(argv,0,raw(expected))
    monkeypatch.setattr(worker.subprocess,"run",resolve)
    up=("up","-d","--wait","--wait-timeout","90","--pull","never")
    argv,effective=worker.community_effective_command(ident,env,up)
    assert argv[-1]=="--no-build" and json.loads(effective)==expected
    assert len(observed)==1
    with pytest.raises(ValueError):worker.community_effective_command(ident,env,("run","sh"))
    expected["services"][ident]["privileged"]=True
    with pytest.raises(ValueError):worker.community_effective_command(ident,env,up)


def test_worker_native_stdin_effective_config_roundtrip(reviewed_worker):
    worker,review,manifest,compose,directory=reviewed_worker
    if not shutil.which("docker"):pytest.skip("Compose CLI unavailable")
    if subprocess.run(["docker","compose","version"],capture_output=True).returncode:
        pytest.skip("Compose CLI unavailable")
    ident=review["id"];worker.COMMUNITY_REVIEWS[ident]=review
    env=worker.compose_env(ident)
    # Host CI runs without root; locate its installed Compose plugin using
    # the actual host HOME, not the production worker container HOME.
    env["HOME"]=os.environ["HOME"]
    argv,effective=worker.community_effective_command(ident,env,("config","-q"))
    assert subprocess.run(argv,input=effective,env=env,capture_output=True,timeout=20).returncode==0
    result=subprocess.run([*argv[:-2],"config","--format","json"],input=effective,
                          env=env,capture_output=True,check=True,timeout=20)
    policy.validate_resolved(review,result.stdout,"127.0.0.1")


def test_community_recovery_and_batch_gate(reviewed_worker,monkeypatch):
    worker,review,manifest,compose,directory=reviewed_worker
    ident=review["id"];worker.COMMUNITY_REVIEWS[ident]=review
    assert worker.enqueue_batch("b"*48,[ident])
    monkeypatch.setattr(worker,"RECOVERY_OFFLINE",True)
    assert ident in worker.catalog() # read-only discovery
    with pytest.raises(ValueError):worker.enqueue(ident,"start")
    with pytest.raises(ValueError):worker.enqueue(ident,"install")
    monkeypatch.setattr(worker,"RECOVERY_OFFLINE",False)
    monkeypatch.setattr(worker,"RECOVERY_CORE_ONLY",True)
    assert ident in worker.catalog()
    with pytest.raises(ValueError):worker.enqueue(ident,"install")


def test_worker_refuses_symlinked_reviewed_sources(reviewed_worker,tmp_path):
    worker,review,manifest,compose,directory=reviewed_worker
    ident=review["id"]
    worker.COMMUNITY_REVIEWS[ident]=review
    assert ident in worker.catalog()
    original=directory/"compose.yaml"
    copied=tmp_path/"copied.json"
    copied.write_bytes(original.read_bytes())
    original.unlink()
    original.symlink_to(copied)
    assert ident not in worker.catalog()
    with pytest.raises(OSError):worker.community_admission(ident,"install")
    original.unlink()
    original.write_bytes(copied.read_bytes())
    assert ident in worker.catalog()
    moved=tmp_path/"moved"
    directory.rename(moved)
    directory.symlink_to(moved,target_is_directory=True)
    assert ident not in worker.catalog()
    with pytest.raises(ValueError):worker.community_admission(ident,"install")


def test_community_read_only_commands_use_validated_stdin(reviewed_worker,monkeypatch):
    worker,review,manifest,compose,directory=reviewed_worker
    ident=review["id"]
    worker.COMMUNITY_REVIEWS[ident]=review
    effective=resolved(review,compose)
    calls=[]
    def native(argv,**kw):
        calls.append((argv,kw))
        assert argv[argv.index("--file")+1]=="-"
        if argv[-3:]==["config","--format","json"]:
            assert kw["input"]==(directory/"compose.yaml").read_bytes()
            return subprocess.CompletedProcess(argv,0,raw(effective))
        assert argv[-4:]==["ps","--all","--format","json"]
        assert json.loads(kw["input"])==effective
        return subprocess.CompletedProcess(argv,0,b"[]")
    monkeypatch.setattr(worker.subprocess,"run",native)
    assert json.loads(worker.compose_read(ident,"config","--format","json"))==effective
    assert len(calls)==1
    assert worker.state(ident)=="not installed" and len(calls)==3
    for args in (("config","--format","json"),("ps","--all","--format","json")):
        with pytest.raises(ValueError):worker.command(ident,*args)
    with pytest.raises(ValueError):worker.compose_read(ident,"up")
    effective["services"][ident]["privileged"]=True
    assert worker.state(ident)=="unavailable"
    assert len(calls)==4


def test_recovered_community_uses_only_exact_local_image(reviewed_worker,monkeypatch):
    worker,review,manifest,compose,directory=reviewed_worker
    ident=review["id"]
    worker.COMMUNITY_REVIEWS[ident]=review
    image_id="sha256:"+"b"*64
    tag="aftergrid-recovery/aftergrid-"+ident+"-"+ident+":"+"b"*64
    row={"image_id":image_id,"recovery_tag":tag}
    expected=resolved(review,compose)
    monkeypatch.setattr(worker.subprocess,"run",lambda *a,**k:subprocess.CompletedProcess(a,0,raw(expected)))
    observed=[]
    monkeypatch.setattr(worker,"exact_local_image",lambda ref,i:observed.append((ref,i)))
    up=("up","-d","--wait","--wait-timeout","90","--pull","never")
    argv,effective=worker.community_effective_command(ident,worker.compose_env(ident),up,recovery_row=row)
    service=json.loads(effective)["services"][ident]
    assert service=={**expected["services"][ident],"image":image_id,"pull_policy":"never"}
    assert observed==[(tag,image_id)] and argv[-1]=="--no-build"
    with pytest.raises(ValueError):
        worker.community_effective_command(ident,worker.compose_env(ident),("pull",),recovery_row=row)
    with pytest.raises(ValueError):
        worker.community_effective_command(ident,worker.compose_env(ident),up,recovery_row={**row,"recovery_tag":"unreviewed:latest"})
    expected["services"][ident]["privileged"]=True
    with pytest.raises(ValueError):
        worker.community_effective_command(ident,worker.compose_env(ident),up,recovery_row=row)
