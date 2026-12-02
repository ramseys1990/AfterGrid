"""Exclusive disposable CI: reviewed Grocy version transition, not activation.

Test a real publisher image against a cold copy of a populated configuration.
The previous data and image remain untouched; never run a downgraded image on
a migrated database. This tests compatibility, not the guided updater itself.
"""
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3
import subprocess
import sys
import tempfile
import time

sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core import native_setup

OLD="lscr.io/linuxserver/grocy:v4.7.1-ls352"
NEW="lscr.io/linuxserver/grocy:v4.7.1-ls353"
REPO="lscr.io/linuxserver/grocy"
DIGEST=r"sha256:[a-f0-9]{64}"
NAME="aftergrid-grocy-compatibility"
URL="http://127.0.0.1:8083"


def docker(*args,timeout=180,env=None):
    return subprocess.run(["docker",*args],check=True,capture_output=True,text=True,
                          timeout=timeout,env=env).stdout.strip()


def pull_exact(ref):
    # Retries are limited to read-only registry download before any data change.
    for attempt in range(3):
        try:
            docker("pull",ref,timeout=240)
            break
        except subprocess.CalledProcessError:
            if attempt==2:raise
            time.sleep(10*(attempt+1))
    row=json.loads(docker("image","inspect",ref))[0]
    candidates={value for value in row["RepoDigests"] if re.fullmatch(re.escape(REPO)+r"@"+DIGEST,value)}
    if len(candidates)!=1 or not re.fullmatch(DIGEST,row["Id"]):
        raise ValueError("Exact publisher image identity unavailable")
    pinned=candidates.pop()
    assert docker("image","inspect","--format","{{.Id}}",pinned)==row["Id"]
    print(ref+" -> "+pinned+" ("+row["Id"]+")",flush=True)
    return pinned,row["Id"]


def main():
    if os.geteuid()!=0 or os.environ.get("AFTERGRID_DISPOSABLE_RECOVERY_TEST")!="1":
        raise RuntimeError("Exclusive disposable CI only")
    if docker("ps","-aq") or any(name.startswith("aftergrid-") for kind in ("network","volume")
        for name in docker(kind,"ls","--format","{{.Name}}").splitlines()):
        raise RuntimeError("Expected empty disposable Docker daemon")
    module=Path(__file__).resolve().parents[1]/"modules/grocy"
    assert "image: "+OLD in (module/"compose.yaml").read_text()
    old,new=pull_exact(OLD),pull_exact(NEW)
    assert old[1]!=new[1],"Expected distinct native build identities"
    native_setup.BASE["grocy"]=URL
    password=secrets.token_hex(24)
    label="AfterGrid disposable pantry"
    with tempfile.TemporaryDirectory(prefix="aftergrid-grocy-compatibility-") as tmp:
        root=Path(tmp)
        override=root/"reviewed.json"
        for slot in ("original","trial"):
            (root/slot/"data").mkdir(parents=True)
        original=root/"original/data/grocy"
        trial=root/"trial/data/grocy"
        original.mkdir()
        os.chown(original,10001,10001)
        def compose(slot,*args):
            env={**os.environ,"AFTERGRID_ROOT":str(root/slot),"AFTERGRID_MODULE_BIND":"127.0.0.1"}
            return docker("compose","--project-name",NAME,"--project-directory",str(module),
                          "--file",str(module/"compose.yaml"),"--file",str(override),*args,env=env)
        def start(slot,image):
            override.write_text(json.dumps({"services":{"grocy":{"image":image[0],"pull_policy":"never"}}}))
            compose(slot,"up","-d","--no-build","--pull","never","--wait","--wait-timeout","120")
            cid=docker("ps","-q","--no-trunc","--filter","label=com.docker.compose.project="+NAME,"--filter","label=com.docker.compose.service=grocy")
            assert re.fullmatch(r"[a-f0-9]{64}",cid)
            assert docker("inspect","--format","{{.Image}}",cid)==image[1]
            deadline=time.monotonic()+120
            while time.monotonic()<deadline:
                try:
                    import urllib.request
                    with urllib.request.urlopen(URL+"/login",timeout=5) as response:
                        if response.status==200:return
                except OSError:pass
                time.sleep(2)
            raise RuntimeError("Native Grocy did not become ready")
        def stop(slot):
            compose(slot,"stop","grocy")
            cid=docker("ps","-aq","--no-trunc","--filter","label=com.docker.compose.project="+NAME,"--filter","label=com.docker.compose.service=grocy")
            assert docker("inspect","--format","{{.State.Status}}",cid)=="exited"
            assert docker("inspect","--format","{{.State.ExitCode}}",cid)=="0"
            compose(slot,"down")
        def database(folder):
            path=folder/"data/grocy.db"
            assert path.is_file() and not path.is_symlink(), "Expected Grocy database in native /config/data"
            assert not Path(str(path)+"-wal").exists() and not Path(str(path)+"-journal").exists()
            with sqlite3.connect(path.as_uri()+"?mode=ro&immutable=1",uri=True) as con:
                assert con.execute("PRAGMA quick_check").fetchall()==[("ok",)]
                return con.execute("SELECT id,name,description FROM locations WHERE name=?",(label,)).fetchall()
        def verify():
            client=native_setup.NativeClient("grocy")
            try:
                user=native_setup.grocy_login(client,password)
                rows=client.request("/api/objects/locations")
                matches=[(str(row["id"]),row["name"],row["description"]) for row in rows if row.get("name")==label]
                assert len(matches)==1 and matches[0][2]=="Native compatibility fixture"
                return str(user["id"]),matches
            finally:client.close()
        docker("network","create","aftergrid-apps")
        slot="original"
        try:
            start(slot,old)
            assert native_setup.prepare("grocy",{"mode":"secure-default","username":"admin",
                "password":password,"confirmed":True})["ok"]
            client=native_setup.NativeClient("grocy")
            try:
                native_setup.grocy_login(client,password)
                created=client.request("/api/objects/locations",{"name":label,"description":"Native compatibility fixture"})
                assert str(created.get("created_object_id","")).isdigit()
            finally:client.close()
            expected=verify()
            stop(slot)
            before=database(original)
            assert len(before)==1
            # Preserve native ownership/mode/timestamps; candidate uses a copy.
            subprocess.run(["cp","-a",str(original),str(trial)],check=True)
            assert database(trial)==before
            slot="trial"
            start(slot,new)
            assert verify()==expected
            stop(slot)
            assert database(trial)==before and database(original)==before
            print("Candidate preserved authenticated account, location fixture and SQLite integrity.",flush=True)
            # Recovery uses the untouched old config, never the migrated copy.
            slot="original"
            start(slot,old)
            assert verify()==expected
            stop(slot)
            assert database(original)==before
            print("Exact previous image and untouched original data restarted successfully.",flush=True)
        finally:
            if override.exists():
                compose(slot,"down")
            docker("network","rm","aftergrid-apps")


if __name__=="__main__":main()
