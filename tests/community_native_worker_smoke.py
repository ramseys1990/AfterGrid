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

sentinel="aftergrid-ci-community-port-owner"
gateway=worker.LAN_BIND
assert worker.lan_available() and gateway!="127.0.0.1"
try:
    # A disposable unrelated workload owns the desired host port.
    subprocess.run(["docker","run","-d","--name",sentinel,"--network","aftergrid-apps",
                    "-p","127.0.0.1:8101:8080","--user","101:101","--read-only","--tmpfs","/tmp",
                    "--cap-drop","ALL","--security-opt","no-new-privileges:true",image],check=True)
    before=docker("inspect",sentinel,"--format","{{.Id}} {{.State.Running}}")
    job=worker.enqueue(ident,"install")
    worker.execute(next(j for j in worker.jobs() if j["id"]==job))
    row=next(j for j in worker.jobs() if j["id"]==job)
    assert row["state"]=="failed" and "port" in (row["stage"]+" "+row["log"]).lower(),row
    assert "8101" in row["stage"]+" "+row["log"],row
    assert worker.state(ident)=="not installed"
    assert docker("inspect",sentinel,"--format","{{.Id}} {{.State.Running}}")==before
    subprocess.run(["docker","rm","-f",sentinel],check=True)
    print("Native published-port conflict rejected; unrelated disposable owner unchanged.",flush=True)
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
    # Explicit trusted private host binding; this is a disposable bridge
    # address, not a physical appliance LAN or a public exposure.
    action("share","running")
    shared=json.loads(docker("inspect",container()))[0]["HostConfig"]["PortBindings"]
    assert shared["8080/tcp"]==[{"HostIp":gateway,"HostPort":"8101"}]
    assert worker.public_module(ident,manifest)["shared"]
    with urllib.request.urlopen("http://"+gateway+":8101/",timeout=10) as response:
        assert b"CyberChef" in response.read()
    action("unshare","running")
    local=json.loads(docker("inspect",container()))[0]["HostConfig"]["PortBindings"]
    assert local["8080/tcp"]==[{"HostIp":"127.0.0.1","HostPort":"8101"}]
    assert not worker.public_module(ident,manifest)["shared"]
    print("Explicit private-network sharing and return to local-only passed.",flush=True)
    action("restart","running");page()
    action("stop","stopped")
    action("start","running");page()
    action("uninstall","not installed")
    assert not container()
    # Existing recovery image archive roundtrip, without pulling a replacement.
    import tempfile
    image_id=docker("image","inspect",image,"--format","{{.Id}}")
    tag="aftergrid-recovery/aftergrid-"+ident+"-"+ident+":"+image_id.removeprefix("sha256:")
    with tempfile.TemporaryDirectory() as folder:
        archive=Path(folder)/"images.tar"
        subprocess.run(["docker","image","save","--output",str(archive),image_id],check=True)
        subprocess.run(["docker","image","rm",image],check=True)
        subprocess.run(["docker","image","load","--input",str(archive)],check=True)
    subprocess.run(["docker","image","tag",image_id,tag],check=True)
    policy_dir=worker.STATE/"offline-images"
    policy_dir.mkdir()
    row={"image_id":image_id,"recovery_tag":tag}
    (policy_dir/"mapping.json").write_text(json.dumps({ident:row}))
    (policy_dir/(ident+".json")).write_text(json.dumps({"services":{ident:{"image":tag,"pull_policy":"never"}}}))
    worker.RECOVERY_OFFLINE=True
    try:
        worker.enqueue(ident,"install")
        raise AssertionError("Offline install unexpectedly allowed")
    except ValueError:
        pass
    action("start","running");page()
    assert json.loads(docker("inspect",container()))[0]["Image"]==image_id
    action("stop","stopped")
    action("start","running");page()
    action("uninstall","not installed")
    print("Exact saved/reloaded local image and restricted no-pull lifecycle passed.",flush=True)
    assert (directory/"module.yaml").read_bytes()==m and (directory/"compose.yaml").read_bytes()==c
    print("Actual upstream image completed the existing worker lifecycle; no persistent application data mounted.",flush=True)
finally:
    subprocess.run(["docker","rm","-f",sentinel],capture_output=True)
    # Test project only. Even a failed candidate leaves unrelated workloads alone.
    ids=docker("ps","-aq","--filter","label=com.docker.compose.project=aftergrid-"+ident).splitlines()
    if ids:subprocess.run(["docker","rm","-f",*ids],check=True)
