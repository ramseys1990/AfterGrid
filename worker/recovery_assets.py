#!/usr/bin/env python3
"""Capture private offline installation assets from an existing AfterGrid host.

No pulls, builds, tag changes, service restarts, or live data backup.
Run in an exclusive administration window on the local Linux Docker host.
"""
import argparse
from contextlib import contextmanager
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import tempfile
import time
from pathlib import Path

IMAGE_ID=re.compile(r"sha256:[a-f0-9]{64}")
MODULES={"grocy","homebox","kiwix","kolibri","kopia","maps","media","meshmonitor","notes","routing","tak","tailscale"}
# Explicitly reviewed stateless app; never enumerate arbitrary Docker projects.
STATELESS_IMAGES={} # No production community image approved; populated only by reviewed release.
MODULES.update(STATELESS_IMAGES)

TOP_FILES={"compose.yaml","install.sh","README.md","CHANGELOG.md","LICENSE","AGENTS.md","recovery_prepare.py","recovery_assets.py","recovery_install.py","recovery_data.py","recover.py","core_update.py","updater_launcher.py"}
SOURCE_DIRS={"core","worker","modules","docs"}
SOURCE_SUFFIXES={".py",".js",".css",".html",".txt",".md",".yaml",".json",".sh",".xml"}
FILE_LIMIT=16*1024*1024
SOURCE_LIMIT=128*1024*1024

def docker(*args,timeout=15):
    return subprocess.run(["docker",*args],check=True,capture_output=True,text=True,timeout=timeout).stdout.strip()

def local_docker():
    if os.environ.get("DOCKER_HOST") or os.environ.get("DOCKER_CONTEXT") or docker("context","show")!="default":
        raise ValueError("Local default Docker context required")
    endpoint=json.loads(docker("context","inspect","default","--format","{{json .Endpoints.docker.Host}}"))
    if endpoint!="unix:///var/run/docker.sock":
        raise ValueError("Local Docker socket required")
    platform=docker("version","--format","{{.Server.Os}}/{{.Server.Arch}}")
    if platform not in {"linux/amd64","linux/arm64"}:
        raise ValueError("Unsupported recovery platform")
    return platform

def image_inventory():
    """Only exact Compose project/service labels; never include unrelated images."""
    projects={"aftergrid-core":{"core","worker"},**{"aftergrid-"+m:{m} for m in MODULES}}
    result=[]
    for project,services in sorted(projects.items()):
        rows=docker("ps","--all","--no-trunc","--filter","label=com.docker.compose.project="+project,
                    "--format",'{{json .ID}}').splitlines()
        seen=set()
        for row in rows:
            cid=json.loads(row)
            if not re.fullmatch(r"[a-f0-9]{64}",cid):raise ValueError("Invalid container identifier")
            raw=docker("container","inspect","--format",
                       '{{json .Config.Labels}} {{json .Image}} {{json .Config.Image}} {{json .State.Status}}',cid)
            decoder=json.JSONDecoder()
            values=[]
            for _ in range(4):
                value,end=decoder.raw_decode(raw.lstrip())
                values.append(value)
                raw=raw.lstrip()[end:]
            labels,ident,ref,status=values
            service=labels.get("com.docker.compose.service")
            if labels.get("com.docker.compose.project")!=project:raise ValueError("Unexpected project")
            if str(labels.get("com.docker.compose.oneoff","false")).lower()=="true":continue
            if service not in services or service in seen or not IMAGE_ID.fullmatch(ident) or status not in {"running","exited","created"}:
                raise ValueError("Ambiguous or unsupported AfterGrid container state")
            if not isinstance(ref,str) or not ref or len(ref)>512:raise ValueError("Invalid configured image")
            seen.add(service)
            info=json.loads(docker("image","inspect","--format","{{json .Id}}",ident))
            if info!=ident:raise ValueError("Local image missing")
            if service in STATELESS_IMAGES:
                # Capture the exact upstream digest actually installed, not a
                # locally retagged or stale image of the same project name.
                expected=STATELESS_IMAGES[service]
                if ref!=expected or json.loads(docker("image","inspect","--format","{{json .Id}}",expected))!=ident:
                    raise ValueError("Reviewed stateless module image differs from release")
                mounts=json.loads(docker("container","inspect","--format","{{json .Mounts}}",cid))
                if any(m.get("Type")!="tmpfs" for m in mounts):
                    raise ValueError("Unexpected persistent stateless module mount")

            result.append({"project":project,"service":service,"image_id":ident,"original_reference":ref,"state":status})
        if project=="aftergrid-core" and seen!=services:
            raise ValueError("Both core containers must exist")
    return sorted(result,key=lambda x:(x["project"],x["service"]))

def sha256_file(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()

def real_directory(path):
    path=Path(path).absolute()
    for parent in (path,*path.parents):
        if not stat.S_ISDIR(parent.lstat().st_mode):raise ValueError("Expected real directory")
    return path

def copy_file(src,dst,limit=FILE_LIMIT):
    info=src.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_size>limit:raise ValueError("Unsafe or oversized release file")
    dst.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    fd=os.open(src,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):raise ValueError("Unsafe release file")
        data=stream.read(limit+1)
    if len(data)>limit:raise ValueError("Oversized release file")
    with dst.open("xb") as out:out.write(data)
    dst.chmod(0o700 if info.st_mode&0o111 else 0o600)
    return len(data)

def copy_release(root,target):
    """Copy installed source/configuration, not the mutable data or Git history."""
    total=0
    for name in sorted(TOP_FILES):
        path=root/name
        if path.exists() or path.is_symlink():total+=copy_file(path,target/name)
    for name in sorted(SOURCE_DIRS):
        base=real_directory(root/name)
        for directory,dirs,files in os.walk(base,followlinks=False):
            current=Path(directory)
            dirs[:]=[d for d in dirs if d not in {"__pycache__",".pytest_cache",".venv","node_modules"} and not d.startswith(".")]
            if any((current/d).is_symlink() for d in dirs):raise ValueError("Symlink in release source")
            for filename in sorted(files):
                path=current/filename
                if filename.startswith("."):continue
                if filename!="Dockerfile" and path.suffix not in SOURCE_SUFFIXES:continue
                total+=copy_file(path,target/path.relative_to(root))
                if total>SOURCE_LIMIT:raise ValueError("Release exceeds source limit")
    for name in ("compose.yaml","install.sh","core/Dockerfile","worker/Dockerfile","recovery_prepare.py"):
        if not (target/name).is_file():raise ValueError("Incomplete installed release")
    for ident in MODULES:
        for name in ("compose.yaml","module.yaml"):
            if not (target/"modules"/ident/name).is_file():raise ValueError("Incomplete module release")
    # Copy raw environment separately; do not evaluate, expand or expose values.
    copy_file(root/".env",target/".env",65536)

def save_images(rows,path):
    ids=sorted({r["image_id"] for r in rows})
    if not ids or any(not IMAGE_ID.fullmatch(i) for i in ids):raise ValueError("Invalid image selection")
    subprocess.run(["docker","image","save","--output",str(path),*ids],check=True,
                   stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,timeout=6*60*60)
    if not stat.S_ISREG(path.lstat().st_mode) or not path.stat().st_size:raise ValueError("Empty image archive")
    path.chmod(0o600)

def validate_updater_selection(row,*,previous_allowed=True):
    fields={"format","version","image_id"}
    version=r"(?:0|[1-9][0-9]{0,5})(?:\.(?:0|[1-9][0-9]{0,5})){2}"
    if (not isinstance(row,dict) or set(row) not in (fields,fields|{"previous"})
        or type(row["format"]) is not int or row["format"]!=1
        or not isinstance(row["version"],str) or not re.fullmatch(version,row["version"])
        or not isinstance(row["image_id"],str) or not IMAGE_ID.fullmatch(row["image_id"])):
        raise ValueError("Invalid recovery updater selection")
    if "previous" in row:
        if not previous_allowed:raise ValueError("Nested recovery updater selection")
        prior=validate_updater_selection(row["previous"],previous_allowed=False)
        if prior["image_id"]==row["image_id"] or prior["version"]==row["version"]:
            raise ValueError("Invalid previous recovery updater")
    return row


def updater_image_rows(selection):
    if selection is None:return []
    validate_updater_selection(selection)
    return [{"image_id":row["image_id"],"version":row["version"]}
            for row in (selection,selection.get("previous")) if row is not None]


def verify_updater_image(row):
    actual,labels=json.loads(docker("image","inspect","--format",
                                    "[{{json .Id}},{{json .Config.Labels}}]",row["image_id"]))
    if (actual!=row["image_id"] or not isinstance(labels,dict)
        or labels.get("org.aftergrid.component")!="updater"
        or labels.get("org.aftergrid.updater.protocol")!="1"
        or labels.get("org.aftergrid.updater.version")!=row["version"]):
        raise ValueError("Recovery updater image identity mismatch")


def check_updater_capture_idle(root,staging):
    # Recovery packaging may already hold a verified sealed maintenance
    # marker. Read-only capture is allowed under that hold, but never during
    # an update or with retained ambiguous executor/candidate evidence.
    if os.path.lexists(root/".install-pending") or os.path.lexists(staging/"browser-candidate.json"):
        raise ValueError("Finish the pending operation before capturing updater assets")
    for name in ("handoff","prepare","apply"):
        if docker("ps","-a","-q","--filter","name=^/aftergrid-reviewed-"+name+"$"):
            raise ValueError("Existing update executor requires inspection")
    marker=root/"data/core/recovery-maintenance.json"
    if os.path.lexists(marker):
        info=marker.lstat()
        if not stat.S_ISREG(info.st_mode) or not 0<info.st_size<=8192 or info.st_mode&0o077:
            raise ValueError("Invalid recovery maintenance marker")
        state=json.loads(marker.read_text())
        if not isinstance(state,dict) or state.get("format")!=1 or state.get("phase")!="sealed":
            raise ValueError("Updater capture requires idle or sealed recovery maintenance")


@contextmanager
def capture_updater(root,stage,*,updater_staging=None):
    """Retain the local launcher and exact selected image(s), not a live job.

    The default independent installation uses a fixed external directory.
    Other roots are legacy/recovered fixtures unless an internal caller
    explicitly supplies isolated staging. No unrelated host paths are scanned.
    """
    if updater_staging is None and root!=Path("/opt/aftergrid"):
        yield None
        return
    staging=Path(updater_staging) if updater_staging is not None else Path("/opt/aftergrid-updates")
    selection_path=staging/"updater-selection.json"
    launcher_path=staging/"updater_launcher.py"
    if not os.path.lexists(selection_path) and not os.path.lexists(launcher_path):
        if os.path.lexists(root/"updater_launcher.py") and not (root/"recovery-install-plan.json").is_file():
            raise ValueError("Independent updater assets missing")
        yield None
        return
    import updater_launcher as launcher
    # Use the fixed installed path in normal operation, with an explicitly
    # isolated override only for native acceptance. Never execute copied code.
    old_root,old_staging=launcher.ROOT,launcher.STAGING
    launcher.ROOT,launcher.STAGING=root,staging
    try:
        with launcher.selection_lock():
            check_updater_capture_idle(root,staging)
            selected=validate_updater_selection(launcher.read_selection())
            info=launcher_path.lstat()
            if not stat.S_ISREG(info.st_mode) or info.st_uid!=0 or stat.S_IMODE(info.st_mode)!=0o700:
                raise ValueError("Invalid recovery launcher")
            for row in updater_image_rows(selected):verify_updater_image(row)
            folder=stage/"updater"
            folder.mkdir(mode=0o700)
            copy_file(launcher_path,folder/"updater_launcher.py",65536)
            copy_file(selection_path,folder/"updater-selection.json",4096)
            yield selected
            check_updater_capture_idle(root,staging)
            if launcher.read_selection()!=selected:
                raise ValueError("Updater selection changed during capture")
            for name,path in (("updater_launcher.py",launcher_path),("updater-selection.json",selection_path)):
                if sha256_file(folder/name)!=sha256_file(path):
                    raise ValueError("Updater assets changed during capture")
            for row in updater_image_rows(selected):verify_updater_image(row)
    finally:
        launcher.ROOT,launcher.STAGING=old_root,old_staging


def capture(root,destination,*,updater_staging=None):
    root=real_directory(root)
    destination=Path(destination).absolute()
    parent=real_directory(destination.parent)
    if destination==root or root in destination.parents or destination.exists() or destination.is_symlink():
        raise ValueError("Choose a new destination outside the installed root")
    platform=local_docker()
    before=image_inventory()
    # A private staging directory on the destination filesystem, never the live root.
    stage=Path(tempfile.mkdtemp(prefix=".aftergrid-assets-",dir=parent))
    try:
        release=stage/"release"
        release.mkdir(mode=0o700)
        copy_release(root,release)
        with capture_updater(root,stage,updater_staging=updater_staging) as updater:
            save_images(before+updater_image_rows(updater),stage/"images.tar")
            if image_inventory()!=before or local_docker()!=platform:
                raise ValueError("Container state changed during capture; retry during maintenance")
        files={}
        for path in sorted(stage.rglob("*")):
            if path.is_file():
                files[path.relative_to(stage).as_posix()]={"sha256":sha256_file(path),"bytes":path.stat().st_size}
        metadata={"format":1,"captured_at":int(time.time()),"platform":platform,"images":before,"files":files,
                  "scope":"installation assets only; no application data or repository",
                  "complete_recovery":False}
        if updater is not None:metadata["updater"]=updater
        with (stage/"assets-manifest.json").open("x") as out:json.dump(metadata,out,indent=2)
        (stage/"assets-manifest.json").chmod(0o600)
        # Publish only into a destination created exclusively by this call.
        destination.mkdir(mode=0o700)
        try:
            for path in stage.iterdir():path.rename(destination/path.name)
        except Exception:
            shutil.rmtree(destination)
            raise
        return metadata
    finally:shutil.rmtree(stage)

def verify(directory):
    directory=real_directory(directory)
    manifest=directory/"assets-manifest.json"
    if not stat.S_ISREG(manifest.lstat().st_mode) or not 0<manifest.stat().st_size<=1024*1024:
        raise ValueError("Invalid asset manifest")
    value=json.loads(manifest.read_text())
    if value.get("format")!=1 or value.get("platform") not in {"linux/amd64","linux/arm64"} or value.get("complete_recovery") is not False:
        raise ValueError("Unsupported asset manifest")
    expected=value["files"]
    if not isinstance(expected,dict) or "images.tar" not in expected or "release/.env" not in expected or "release/compose.yaml" not in expected:
        raise ValueError("Required assets missing")
    actual=set()
    for directory_path,dirs,files in os.walk(directory,followlinks=False):
        current=Path(directory_path)
        if any((current/d).is_symlink() for d in dirs):raise ValueError("Symlink in assets")
        for name in files:
            path=current/name
            info=path.lstat()
            if not stat.S_ISREG(info.st_mode):raise ValueError("Unexpected asset type")
            relative=path.relative_to(directory).as_posix()
            if relative=="assets-manifest.json":continue
            actual.add(relative)
            entry=expected.get(relative)
            if not isinstance(entry,dict) or info.st_size!=entry.get("bytes") or sha256_file(path)!=entry.get("sha256"):
                raise ValueError("Asset checksum or size mismatch")
    if actual!=set(expected):raise ValueError("Asset file set mismatch")
    images=value["images"]
    if not isinstance(images,list) or not images or any(not isinstance(x,dict) or not isinstance(x.get("image_id"),str) or not IMAGE_ID.fullmatch(x["image_id"]) for x in images):
        raise ValueError("Invalid image inventory")
    updater_paths={"updater/updater_launcher.py","updater/updater-selection.json"}
    if "updater" in value:
        selected=validate_updater_selection(value["updater"])
        if not updater_paths<=actual:
            raise ValueError("Recovery updater assets missing")
        receipt=directory/"updater/updater-selection.json"
        if not 0<receipt.stat().st_size<=4096 or validate_updater_selection(json.loads(receipt.read_text()))!=selected:
            raise ValueError("Recovery updater selection differs from manifest")
    elif updater_paths&actual:
        raise ValueError("Unexpected recovery updater assets")
    return value

def recovery_image_rows(value):
    projects={"aftergrid-core":{"core","worker"},**{"aftergrid-"+m:{m} for m in MODULES}}
    rows=value["images"]
    seen=set()
    result=[]
    for row in rows:
        project,service,ident=row["project"],row["service"],row["image_id"]
        key=(project,service)
        if project not in projects or service not in projects[project] or key in seen or not IMAGE_ID.fullmatch(ident):
            raise ValueError("Invalid recovery service image mapping")
        if service in STATELESS_IMAGES and (value.get("platform")!="linux/amd64" or row.get("original_reference")!=STATELESS_IMAGES[service]):
            raise ValueError("Unsupported stateless recovery image or architecture")
        seen.add(key)
        result.append({"project":project,"service":service,"image_id":ident,
                       "recovery_tag":"aftergrid-recovery/"+project+"-"+service+":"+ident.removeprefix("sha256:")})
    if not {("aftergrid-core","core"),("aftergrid-core","worker")}<=seen:
        raise ValueError("Missing core images")
    return result

def import_images(directory,confirmed=False):
    """Explicitly import on an empty replacement daemon; no services are started."""
    if confirmed is not True:raise ValueError("Confirm empty replacement daemon")
    directory=real_directory(directory)
    value=verify(directory)
    rows=recovery_image_rows(value)
    if local_docker()!=value["platform"]:raise ValueError("Recovery architecture mismatch")
    # docker load can restore archive tags. Refuse any preexisting images or
    # containers rather than risk changing another application's image tag.
    if docker("ps","--all","--quiet") or docker("image","ls","--all","--quiet"):
        raise ValueError("Replacement Docker daemon must be empty")
    subprocess.run(["docker","image","load","--input",str(directory/"images.tar")],check=True,
                   stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,timeout=6*60*60)
    updaters=updater_image_rows(value.get("updater"))
    expected={r["image_id"] for r in rows+updaters}
    actual=set(docker("image","ls","--all","--no-trunc","--quiet").splitlines())
    if actual!=expected:raise ValueError("Imported image set differs from inventory")
    for row in rows:
        ident=row["image_id"]
        if json.loads(docker("image","inspect","--format","{{json .Id}}",ident))!=ident:
            raise ValueError("Imported image ID mismatch")
        docker("image","tag",ident,row["recovery_tag"])
        if json.loads(docker("image","inspect","--format","{{json .Id}}",row["recovery_tag"]))!=ident:
            raise ValueError("Recovery image tag mismatch")
    for row in updaters:
        verify_updater_image(row)
        ident=row["image_id"]
        tag="aftergrid-updater:retained-"+ident.removeprefix("sha256:")
        docker("image","tag",ident,tag)
        if json.loads(docker("image","inspect","--format","{{json .Id}}",tag))!=ident:
            raise ValueError("Recovery updater tag mismatch")
    return rows

def restore_updater_assets(directory,value,root,*,updater_staging=None):
    """Install verified local updater assets without pulling or starting services.

    The normal launcher uses the fixed canonical root and external staging.
    Alternate recovery roots retain the package without touching /opt.
    """
    selected=value.get("updater")
    if selected is None:return False
    validate_updater_selection(selected)
    root=real_directory(root)
    if updater_staging is None and root!=Path("/opt/aftergrid"):return False
    if os.geteuid()!=0:raise ValueError("Root required for updater recovery")
    directory=real_directory(directory)
    staging=Path(updater_staging) if updater_staging is not None else Path("/opt/aftergrid-updates")
    if staging==root or staging in root.parents or root in staging.parents:
        raise ValueError("Updater recovery staging must be external")
    real_directory(staging.parent)
    if os.path.lexists(staging):raise ValueError("Existing updater staging requires inspection")
    if local_docker()!=value["platform"]:raise ValueError("Recovery updater platform mismatch")
    for name,limit in (("updater_launcher.py",65536),("updater-selection.json",4096)):
        relative="updater/"+name
        path=directory/relative
        info=path.lstat()
        entry=value["files"].get(relative)
        if (not stat.S_ISREG(info.st_mode) or not 0<info.st_size<=limit or not isinstance(entry,dict)
            or entry.get("bytes")!=info.st_size or entry.get("sha256")!=sha256_file(path)):
            raise ValueError("Recovery updater asset changed")
    if validate_updater_selection(json.loads((directory/"updater/updater-selection.json").read_text()))!=selected:
        raise ValueError("Recovery updater selection changed")
    for row in updater_image_rows(selected):
        verify_updater_image(row)
        docker("run","--rm","--pull","never","--network","none","--read-only","--cap-drop","ALL",
               "--security-opt","no-new-privileges",row["image_id"],"--help",timeout=30)
        tag="aftergrid-updater:retained-"+row["image_id"].removeprefix("sha256:")
        if json.loads(docker("image","inspect","--format","{{json .Id}}",tag))!=row["image_id"]:
            raise ValueError("Recovery updater retention missing")
    # Reserve an empty destination exclusively. On interrupted writes leave
    # evidence for inspection; never overwrite an existing selection.
    staging.mkdir(mode=0o700)
    for name,limit,mode in (("updater_launcher.py",65536,0o700),("updater-selection.json",4096,0o600)):
        source=directory/"updater"/name
        target=staging/name
        copy_file(source,target,limit)
        target.chmod(mode)
        if sha256_file(target)!=value["files"]["updater/"+name]["sha256"]:
            raise ValueError("Copied updater asset differs from package")
        with target.open("rb") as stream:os.fsync(stream.fileno())
    for folder in (staging,staging.parent):
        fd=os.open(folder,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(fd)
        finally:os.close(fd)
    return True


def write_overrides(value,destination):
    """Generate Compose overrides, not a runnable installation."""
    rows=recovery_image_rows(value)
    destination=Path(destination).absolute()
    real_directory(destination.parent)
    destination.mkdir(mode=0o700)
    try:
        for project in sorted({r["project"] for r in rows}):
            services={r["service"]:{"image":r["recovery_tag"],"pull_policy":"never"} for r in rows if r["project"]==project}
            path=destination/(project+".json")
            with path.open("x") as stream:json.dump({"services":services},stream,indent=2)
            path.chmod(0o600)
    except Exception:
        shutil.rmtree(destination)
        raise
    return rows

def main():
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="action",required=True)
    create=sub.add_parser("capture")
    create.add_argument("--root",type=Path,default=Path("/opt/aftergrid"))
    create.add_argument("--destination",type=Path,required=True)
    check=sub.add_parser("verify")
    check.add_argument("directory",type=Path)
    load=sub.add_parser("import-images")
    load.add_argument("directory",type=Path)
    load.add_argument("--confirm-empty-daemon",action="store_true")
    overrides=sub.add_parser("prepare-overrides")
    overrides.add_argument("directory",type=Path)
    overrides.add_argument("--destination",type=Path,required=True)
    args=parser.parse_args()
    try:
        if args.action=="import-images":
            rows=import_images(args.directory,args.confirm_empty_daemon)
            print("Imported and checked "+str(len(rows))+" service image mappings. No services started.")
            return
        if args.action=="prepare-overrides":
            rows=write_overrides(verify(args.directory),args.destination)
            print("Prepared no-pull Compose overrides for "+str(len(rows))+" services. No services started.")
            return
        value=capture(args.root,args.destination) if args.action=="capture" else verify(args.directory)
    except Exception:
        parser.exit(1,"Offline asset operation refused or failed. Check local Docker, maintenance window, release files, destination, storage and checksums. No services were started; a failed image import may leave images in the replacement daemon.\n")
    print("Offline installation assets "+("captured" if args.action=="capture" else "verified")+": "+str(len(value["images"]))+" service images. Not a complete recovery package.")

if __name__=="__main__":
    main()


