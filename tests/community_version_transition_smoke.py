"""CI-only release transition using two real upstream image digests.

Older image is a disposable fixture, not approved for production. Explicit
remove/reinstall is the bounded stateless update policy, not a migration engine.
"""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0,"/app")
import worker
import community_policy as policy

assert os.environ.get("AFTERGRID_DISPOSABLE_COMMUNITY_TEST")=="1"
ident="community-cyberchef"
assert set(worker.COMMUNITY_REVIEWS)=={ident}
target=dict(worker.COMMUNITY_REVIEWS[ident])
prior={**target,"version":"11.5.0",
       "image":"ghcr.io/gchq/cyberchef@sha256:f04a39926344faf8e4cbbc8c92fb125d2b466f9be62db09aff23c7c406101a51",
       "source":"https://github.com/gchq/CyberChef/tree/v11.5.0"}
definition=worker.MODULES/ident
target_manifest=(definition/"module.yaml").read_bytes()
target_compose=(definition/"compose.yaml").read_bytes()
manifest=policy.validate_source(target,target_manifest,target_compose,"amd64")

def docker(*args):
    return subprocess.check_output(["docker",*args],text=True).strip()

def action(name,state):
    job=worker.enqueue(ident,name)
    worker.execute(next(j for j in worker.jobs() if j["id"]==job))
    row=next(j for j in worker.jobs() if j["id"]==job)
    assert row["state"]=="succeeded",row
    assert worker.state(ident)==state

def running():
    cid=docker("ps","-q","--filter","label=com.docker.compose.project=aftergrid-"+ident)
    return json.loads(docker("inspect",cid))[0]

def refuse(name):
    try:worker.enqueue(ident,name,backup_confirmed=True)
    except ValueError:return
    raise AssertionError("Unexpected allowed "+name)

sentinel="aftergrid-ci-version-sentinel"
with tempfile.TemporaryDirectory() as workspace:
    worker.MODULES=Path(workspace)/"modules"
    folder=worker.MODULES/ident
    shutil.copytree(definition,folder)
    worker.init()
    assert worker.state(ident)=="not installed"
    # Prepare exact earlier definitions in disposable memory and temp files.
    prior_manifest=json.dumps({**manifest,"upstream":prior["source"]},sort_keys=True).encode()
    prior_compose=json.dumps(policy.expected_source(prior),sort_keys=True).encode()
    prior.update(manifest_sha256=hashlib.sha256(prior_manifest).hexdigest(),
                 compose_sha256=hashlib.sha256(prior_compose).hexdigest())
    worker.COMMUNITY_REVIEWS[ident]=prior
    (folder/"module.yaml").write_bytes(prior_manifest)
    (folder/"compose.yaml").write_bytes(prior_compose)
    try:
        subprocess.run(["docker","run","-d","--name",sentinel,"--network","none",
                        "--user","101:101","--read-only","--tmpfs","/tmp","--cap-drop","ALL",
                        "--security-opt","no-new-privileges:true",target["image"]],check=True)
        before=docker("inspect",sentinel,"--format","{{.Id}} {{.State.StartedAt}}")
        action("install","running")
        old=running()
        assert old["Config"]["Image"]==prior["image"]
        # New files alone cannot authorize a new release.
        (folder/"module.yaml").write_bytes(target_manifest)
        (folder/"compose.yaml").write_bytes(target_compose)
        assert ident not in worker.catalog()
        refuse("start")
        # Model an explicit reviewed core replacement, not a remote listing.
        worker.COMMUNITY_REVIEWS[ident]=target
        assert worker.catalog()[ident]==manifest
        assert running()["Id"]==old["Id"]
        refuse("update")
        # No background upgrade: admin explicitly removes and installs again.
        action("uninstall","not installed")
        action("install","running")
        new=running()
        assert new["Config"]["Image"]==target["image"] and new["Image"]!=old["Image"]
        assert new["HostConfig"]["ReadonlyRootfs"] and not new["HostConfig"]["Binds"]
        assert all(x["Type"]=="tmpfs" for x in new["Mounts"])
        assert docker("inspect",sentinel,"--format","{{.Id}} {{.State.StartedAt}}")==before
        action("uninstall","not installed")
        print("Real pinned 11.5.0 to 11.6.0 explicit stateless replacement passed; unreviewed source refused, sibling unchanged.",flush=True)
    finally:
        subprocess.run(["docker","rm","-f",sentinel],capture_output=True)
        ids=docker("ps","-aq","--filter","label=com.docker.compose.project=aftergrid-"+ident).splitlines()
        if ids:subprocess.run(["docker","rm","-f",*ids],check=True)
