"""Disposable exact published-pack Kopia snapshots and network-none restore.
The existing core export, native repository and read-only recovery helper are
used; this is not a full replacement Docker daemon or physical appliance test.
"""
import hashlib
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import recovery_data as recovery

IMAGE="kopia/kopia:0.23.1"

def tree(root):
    result={}
    for path in sorted(root.rglob("*")):
        if path.is_symlink():raise ValueError("Unexpected symlink in disposable fixture")
        if path.is_file():
            with path.open("rb") as f:result[str(path.relative_to(root))]=hashlib.file_digest(f,"sha256").hexdigest()
    return result

def main(root,owner):
    root=Path(root).resolve(strict=True)
    assert root.parent==Path(os.environ["RUNNER_TEMP"]).resolve() and root.name=="m2-published-kopia"
    repository=root/"repository";repository.mkdir()
    config=root/"config";config.mkdir()
    source=root/"source";source.mkdir()
    # Capture only the stable exported DBs, expected test state and real native
    # archives; not live DBs, sessions, credentials, partial files or jobs.
    for name,content in (("kiwix","library"),("maps","maps")):
        fixture=root/name
        dest=source/name;dest.mkdir()
        for dirname in (content,"export"):shutil.copytree(fixture/dirname,dest/dirname)
        shutil.copyfile(fixture/"expected.json",dest/"expected.json")
        # These fixture directories must be writable by the original disposable
        # uid when the restored core creates separate verification output.
        uid,gid=map(int,owner.split(":"))
        os.chown(dest,uid,gid)
        for path in dest.rglob("*"):
            if path.is_symlink():raise ValueError("Unexpected symlink in staged fixture")
            os.chown(path,uid,gid)
    password=secrets.token_hex(32)
    env={**os.environ,"KOPIA_PASSWORD":password}
    cmd=["docker","run","--rm","--network","none","--pull","never",
         "--user","0:0","--env","KOPIA_PASSWORD",
         "--env","KOPIA_CONFIG_PATH=/config/repository.config",
         "--env","KOPIA_CHECK_FOR_UPDATES=false",
         "--mount",f"type=bind,src={repository},dst=/repository",
         "--mount",f"type=bind,src={config},dst=/config",
         "--mount",f"type=bind,src={source},dst=/source,readonly",
         "--entrypoint","/bin/kopia",IMAGE]
    def native(*args):
        subprocess.run([*cmd,*args],env=env,check=True,stdout=subprocess.DEVNULL,timeout=180)
    native("repository","create","filesystem","--path=/repository")
    for name in ("kiwix","maps"):
        native("snapshot","create","/source/"+name)
    before=tree(repository)
    for name,script in (("kiwix","marketplace_staged_content_smoke.py"),("maps","marketplace_staged_map_smoke.py")):
        listing=root/("list-"+name);listing.mkdir()
        run=recovery.native_repository_command(IMAGE,repository,listing,password)
        rows=[row for row in recovery.native_manifest_rows(run) if row.get("source",{}).get("path")=="/source/"+name]
        assert len(rows)==1
        sid=rows[0]["id"]
        staging=root/("restore-"+name);staging.mkdir()
        restored=recovery.native_restore(IMAGE,repository,staging,password,"/source/"+name,sid)
        assert tree(restored)==tree(source/name),"Restored snapshot bytes differ"
        assert tree(repository)==before,"Read-only restore modified repository"
        # The existing acceptance scripts create their own further isolated
        # restored directories, check cached catalog/recovery guards and read
        # native archives using loopback-only networking.
        subprocess.run(["docker","run","--rm","--network","none","--pull","never","--user",owner,
            "--env","AFTERGRID_TEST_PUBLISHED_CONTENT=1","--env","AFTERGRID_TEST_PUBLISHED_MAP=1",
            "-v",str(restored)+":/fixture","-v",str(ROOT/"tests")+":/tests:ro",
            "aftergrid-m2-kopia:smoke","python","/tests/"+script,"verify","/fixture"],check=True,timeout=360)
        print("Native Kopia exact snapshot restore and offline use passed:",name,flush=True)
    assert tree(repository)==before
    print("Both published pack groups recovered from native read-only Kopia with repository unchanged.",flush=True)

if __name__=="__main__":
    if os.geteuid()!=0 or os.environ.get("AFTERGRID_DISPOSABLE_KOPIA_TEST")!="1":
        raise SystemExit("Disposable CI only")
    main(sys.argv[1],sys.argv[2])
