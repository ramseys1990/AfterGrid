"""Disposable lifecycle using the exact draft core-shipped reviewed module."""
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
ident="community-cyberchef"
assert set(worker.COMMUNITY_REVIEWS)=={ident}
review=worker.COMMUNITY_REVIEWS[ident]
image=review["image"]
directory=worker.MODULES/ident
m=(directory/"module.yaml").read_bytes()
c=(directory/"compose.yaml").read_bytes()
manifest=policy.validate_source(review,m,c,"amd64")
worker.init()
assert worker.catalog()[ident]==manifest
assert worker.public_module(ident,manifest)["community_review"]["version"]=="11.6.0"
assert worker.state(ident)=="not installed"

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
