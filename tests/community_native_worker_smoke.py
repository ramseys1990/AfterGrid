"""Disposable candidate lifecycle through the actual worker; no release approval."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import urllib.request

sys.path.insert(0,"/app")
import worker
import community_policy as policy

assert os.environ.get("AFTERGRID_DISPOSABLE_COMMUNITY_TEST")=="1"
assert worker.COMMUNITY_REVIEWS=={}
ident="community-ci-cyberchef"
image="ghcr.io/gchq/cyberchef@sha256:847b3a20804815014babe9cfa628a1fd1980d92f98240f48cfc6c8e2f5ff7a14"
review={"id":ident,"version":"11.6.0","architectures":["amd64"],"image":image,
        "port":8101,"container_port":8080,"user":"101:101","tmpfs":True,
        "manifest_sha256":"0"*64,"compose_sha256":"0"*64,"license":"Apache-2.0",
        "source":"https://github.com/gchq/CyberChef/tree/v11.6.0"}
manifest={"id":ident,"name":"CyberChef CI candidate","category":"Tools",
          "description":"Disposable candidate for native worker verification",
          "upstream":review["source"],"port":8101,"dependencies":[],
          "readiness_url":"http://aftergrid-"+ident+":8080/",
          "loopback_only":True,"lan_shareable":True,"setup_note":"Explicitly share only on a trusted LAN."}
def encode(v):return json.dumps(v,sort_keys=True).encode()
m,c=encode(manifest),encode(policy.expected_source(review))
review.update(manifest_sha256=hashlib.sha256(m).hexdigest(),
              compose_sha256=hashlib.sha256(c).hexdigest())
directory=worker.MODULES/ident
directory.mkdir(parents=True)
(directory/"module.yaml").write_bytes(m)
(directory/"compose.yaml").write_bytes(c)
worker.init()
assert ident not in worker.catalog()
# Test-only approval in memory, never written into the shipped worker.
worker.COMMUNITY_REVIEWS[ident]=review

def action(name,state):
    job=worker.enqueue(ident,name)
    worker.execute(next(j for j in worker.jobs() if j["id"]==job))
    row=next(j for j in worker.jobs() if j["id"]==job)
    assert row["state"]=="succeeded",row
    assert worker.state(ident)==state,(name,worker.state(ident))
    print("Native worker lifecycle passed:",name,flush=True)

def page():
    with urllib.request.urlopen(manifest["readiness_url"],timeout=5) as response:
        assert b"CyberChef" in response.read()

def docker(*args):
    return subprocess.check_output(["docker",*args],text=True).strip()

def container():
    ident_filter="label=com.docker.compose.project=aftergrid-"+ident
    return docker("ps","-q","--filter",ident_filter)

try:
    action("install","running")
    page()
    cid=container();assert cid
    info=json.loads(docker("inspect",cid))[0]
    host=info["HostConfig"]
    assert host["ReadonlyRootfs"] and not host["Privileged"]
    assert host["CapDrop"]==["ALL"] and not host["Binds"]
    assert set(host["Tmpfs"])=={"/tmp"}
    assert host["PortBindings"]["8080/tcp"]==[{"HostIp":"127.0.0.1","HostPort":"8101"}]
    assert info["Config"]["User"]=="101:101"
    assert not info["Mounts"] or all(x["Type"]=="tmpfs" for x in info["Mounts"])
    assert info["Config"]["Image"]==image
    action("restart","running");page()
    action("stop","stopped")
    action("start","running");page()
    action("uninstall","not installed")
    assert not container()
    assert (directory/"module.yaml").read_bytes()==m and (directory/"compose.yaml").read_bytes()==c
    print("Actual upstream image completed the existing worker lifecycle; no persistent application data mounted.",flush=True)
finally:
    # Test project only. Even a failed candidate leaves unrelated workloads alone.
    ids=docker("ps","-aq","--filter","label=com.docker.compose.project=aftergrid-"+ident).splitlines()
    if ids:subprocess.run(["docker","rm","-f",*ids],check=True)
