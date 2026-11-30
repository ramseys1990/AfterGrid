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
