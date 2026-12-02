"""Read-only admission report for the one-time historical v1.0.0 bridge.

The public CLI performs no Docker commands, installed-file writes, release
approval, or activation. The private fixed-file transition is for acceptance
and requires an exclusive maintenance caller. Independently review both
immutable archive checksums.
"""
import argparse
import hashlib
import json
import os
import stat
from pathlib import Path
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import core_update as update

HISTORICAL_COMMIT="35c1c48508a93fe0a3c9f34d0e40239dd028ae8e"
# Exact build-context digest from native CI run 46940330439.
HISTORICAL_SOURCE_SHA256="56ff43a3cb26d16f4cf7faef2542a4974a5348e426ee26af007cd492d3a71954"
ROUTING_SCRIPT="routing/build.sh"
OLD_BLOB="79f17a2b60647cf2a14c549d8e3890c306f3c6b9"
NEW_BLOB="4465f3c4655ae5624e03e17a5f5c32bb18216aed"


def git_blob(path):
    raw=path.read_bytes()
    return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()


def regular(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError("Expected regular source or configuration file")


def review_sources(installed,historical,target,*,routing_migrated=False):
    """Compare verified archive trees; refuse every unreviewed difference."""
    installed,historical,target=map(update.assets.real_directory,(installed,historical,target))
    for root in (installed,historical,target):
        regular(root/"compose.yaml")
    regular(installed/".env")
    old_digest=update.candidate_source_digest(historical)
    if old_digest!=HISTORICAL_SOURCE_SHA256:
        raise ValueError("Historical archive does not match the reviewed release source")
    if routing_migrated:
        # After the one-file transition (or core rollback), the old core
        # and worker must still match exactly and only modules match target.
        for name,reference in (("core",historical),("worker",historical),("modules",target)):
            if update.tree_hashes(installed/name)!=update.tree_hashes(reference/name):
                raise ValueError("Installed source differs from the reviewed bridge state")
        if (installed/"compose.yaml").read_bytes()!=(historical/"compose.yaml").read_bytes():
            raise ValueError("Historical Compose identity changed")
    elif update.candidate_source_digest(installed)!=old_digest:
        raise ValueError("Installed source differs from the reviewed historical release")
    if (installed/"core/VERSION").exists() or (installed/"core/VERSION").is_symlink():
        raise ValueError("Expected historical release without a version file")
    if (installed/"compose.yaml").read_bytes()!=(target/"compose.yaml").read_bytes():
        raise ValueError("Compose changes require separate review")
    old=update.tree_hashes(historical/"modules")
    new=update.tree_hashes(target/"modules")
    changed=sorted(key for key in old.keys()|new.keys() if old.get(key)!=new.get(key))
    if changed!=[ROUTING_SCRIPT] or ROUTING_SCRIPT not in old or ROUTING_SCRIPT not in new:
        raise ValueError("Expected only the reviewed routing script difference")
    if (old[ROUTING_SCRIPT]["executable"]!=new[ROUTING_SCRIPT]["executable"] or
        git_blob(historical/"modules"/ROUTING_SCRIPT)!=OLD_BLOB or
        git_blob(target/"modules"/ROUTING_SCRIPT)!=NEW_BLOB):
        raise ValueError("Routing script identity differs from reviewed migration")
    version=update.installed_release_version(target)
    return {"historical_commit":HISTORICAL_COMMIT,"historical_source_sha256":old_digest,
            "target_version":version,"target_source_sha256":update.candidate_source_digest(target),
            "routing_script":{"path":"modules/"+ROUTING_SCRIPT,
                "previous_sha256":old[ROUTING_SCRIPT]["sha256"],"target_sha256":new[ROUTING_SCRIPT]["sha256"]},
            "source_compatible_for_reviewed_bridge":True,"activation_authorized":False}



def _transition_routing_script(installed,historical,target,*,forward):
    """Internal fixed-file primitive, not a standalone installation action.

    Caller must hold exclusive maintenance with no running graph build and
    retain both reviewed archives outside the installation. Restoration is
    allowed only after the old core/worker source is confirmed. The public
    CLI remains read-only until the complete native bridge is accepted.
    """
    if type(forward) is not bool:raise ValueError("Explicit transition direction required")
    installed,historical,target=map(update.assets.real_directory,(installed,historical,target))
    review_sources(installed,historical,target,routing_migrated=not forward)
    path=installed/"modules"/ROUTING_SCRIPT
    reference=(target if forward else historical)/"modules"/ROUTING_SCRIPT
    parent=update.assets.real_directory(path.parent)
    info=path.lstat()
    if not stat.S_ISREG(info.st_mode):raise ValueError("Expected regular routing script")
    expected=NEW_BLOB if forward else OLD_BLOB
    raw=reference.read_bytes()
    if hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()!=expected:
        raise ValueError("Reviewed routing bytes changed")
    fd,tmp=tempfile.mkstemp(prefix=".aftergrid-routing-",dir=parent)
    try:
        with os.fdopen(fd,"wb") as out:
            current=os.fstat(out.fileno())
            if (current.st_uid,current.st_gid)!=(info.st_uid,info.st_gid):
                os.fchown(out.fileno(),info.st_uid,info.st_gid)
            os.fchmod(out.fileno(),stat.S_IMODE(info.st_mode))
            out.write(raw)
            out.flush()
            os.fsync(out.fileno())
        # The temporary file sits inside modules and would change the full
        # tree digest. Compare the exact old file again before replacement;
        # the caller's exclusive maintenance protects the remaining tree.
        # Reads can update atime; bind identity, metadata and exact bytes,
        # not an incidental access timestamp.
        def identity(value):
            return (value.st_dev,value.st_ino,value.st_mode,value.st_uid,value.st_gid,
                    value.st_size,value.st_mtime_ns,value.st_ctime_ns)
        if (identity(path.lstat())!=identity(info) or git_blob(path)!=(OLD_BLOB if forward else NEW_BLOB)
            or identity(path.lstat())!=identity(info)):
            raise ValueError("Installed routing script changed during transition")
        os.replace(tmp,path)
        update.sync_directory(parent)
    finally:
        Path(tmp).unlink(missing_ok=True)
    result=review_sources(installed,historical,target,routing_migrated=forward)
    return {**result,"routing_migrated":forward}

def preflight(installed,old_archive,old_sha256,target_archive,target_commit,target_sha256):
    """Extract only reviewed build contexts privately; leave installation untouched."""
    with tempfile.TemporaryDirectory(prefix="aftergrid-legacy-review-") as tmp:
        historical=Path(tmp)/"historical"
        target=Path(tmp)/"target"
        update.extract_candidate(Path(old_archive),historical,HISTORICAL_COMMIT,old_sha256)
        update.extract_candidate(Path(target_archive),target,target_commit,target_sha256)
        result=review_sources(installed,historical,target)
        return {**result,"target_commit":target_commit,"historical_archive_sha256":old_sha256,
                "target_archive_sha256":target_sha256}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--historical-archive",type=Path,required=True)
    parser.add_argument("--historical-sha256",required=True)
    parser.add_argument("--target-archive",type=Path,required=True)
    parser.add_argument("--target-commit",required=True)
    parser.add_argument("--target-sha256",required=True)
    args=parser.parse_args()
    print(json.dumps(preflight(args.root,args.historical_archive,args.historical_sha256,
                               args.target_archive,args.target_commit,args.target_sha256),sort_keys=True))
