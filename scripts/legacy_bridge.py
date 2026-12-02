"""One-time historical v1.0.0 bridge; preflight is read-only by default.

Application requires the normal release gate, published approval, exact
archives and authenticated maintenance. Reuse the existing core transaction.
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


def _skip_claim_value(capture,plan,digest,baseline,now,*,confirmed,backup_mode):
    """Do not convert a failed or already sealed backup into a skip."""
    if confirmed is not True or backup_mode!="skip":
        raise ValueError("Explicit skip-backup choice required")
    if (not isinstance(capture,dict) or set(capture)!={"format","phase","owner","modules","baseline_job"}
        or type(capture["format"]) is not int or capture["format"]!=1
        or capture["phase"]!="capturing" or capture["modules"]!=[]
        or not isinstance(capture["owner"],str) or not update.SHA.fullmatch(capture["owner"])
        or type(baseline) is not int or baseline<0 or type(capture["baseline_job"]) is not int
        or capture["baseline_job"]!=baseline):
        raise ValueError("Unchanged idle historical core-only capture required")
    if not isinstance(digest,str) or not update.SHA.fullmatch(digest) or type(now) is not int or not plan["prepared_at"]<=now:
        raise ValueError("Exact prepared candidate and claim time required")
    return {"format":1,"phase":"updating","modules":[],"backup_mode":"skip",
            "baseline_job":baseline,"candidate_sha256":digest,"claimed_at":now}


def _claim_legacy_skip(root,historical,candidate,*,confirmed,backup_mode,production=False):
    """Replace the old capturing marker under exact transaction scope.

    The old portal has no skip endpoint and capturing permits release or
    backup requests. Stop only the known core container before the marker
    compare-and-replace; the worker and independent apps stay running.
    Never use this to convert a requested backup failure into a skip.
    """
    import time
    root,candidate=update.transaction_scope(root,candidate,production)
    if confirmed is not True or backup_mode!="skip":
        raise ValueError("Explicit skip-backup choice required")
    review_sources(root,historical,candidate/"source",routing_migrated=True)
    plan=update.read_json_private(candidate/"candidate.json")
    retained=update.verify_retention(candidate,plan)
    prior=update.live_core(root)
    if prior!=plan["previous"] or update.check_scope(root,candidate/"source")!=plan["configuration"] or update.assets.local_docker()!=plan["platform"]:
        raise ValueError("Prepared historical appliance identity changed")
    digest=retained["candidate_sha256"]
    marker=root/"data/core/recovery-maintenance.json"
    capture=update.read_json_private(marker,8192)
    def idle():
        raw=update.assets.docker("exec",prior["worker"]["container"],"python3","-c",update.SKIP_IDLE,timeout=15)
        if not raw.isdecimal():raise ValueError("Worker idle baseline unavailable")
        return int(raw)
    baseline=idle()
    _skip_claim_value(capture,plan,digest,baseline,int(time.time()),confirmed=confirmed,backup_mode=backup_mode)
    core=prior["core"]["container"]
    def core_state():
        raw=update.assets.docker("container","inspect","--format",
            "{{json .Config.Labels}}|{{json .Image}}|{{json .State.Status}}",core)
        labels,image,status=map(json.loads,raw.split("|"))
        if (image!=prior["core"]["image"] or labels.get("com.docker.compose.project")!="aftergrid-core"
            or labels.get("com.docker.compose.service")!="core"
            or labels.get("com.docker.compose.project.working_dir")!=str(root)
            or labels.get("com.docker.compose.project.config_files")!=str(root/"compose.yaml")):
            raise ValueError("Historical core container identity changed")
        return status
    stopped=False
    try:
        if update.live_core(root)!=prior:raise ValueError("Historical core changed before admission")
        update.scoped_compose(root,"stop","core")
        stopped=True
        if core_state()!="exited" or update.read_json_private(marker,8192)!=capture:
            raise ValueError("Historical maintenance changed during admission")
        # Do not permit another process to hold a writable bind to core data.
        data=update.assets.real_directory(root/"data/core")
        for cid in update.assets.docker("ps","-q","--no-trunc").splitlines():
            if not update.SHA.fullmatch(cid):raise ValueError("Unexpected container identity")
            for mount in json.loads(update.assets.docker("container","inspect","--format","{{json .Mounts}}",cid)):
                if mount.get("Type")=="bind" and mount.get("RW"):
                    source=Path(mount["Source"])
                    if source==data or source in data.parents or data in source.parents:
                        raise ValueError("Another container holds writable core data")
        value=_skip_claim_value(capture,plan,digest,idle(),int(time.time()),
                                confirmed=confirmed,backup_mode=backup_mode)
        info=marker.lstat()
        fd,tmp=tempfile.mkstemp(prefix=".legacy-skip-",dir=marker.parent)
        try:
            with os.fdopen(fd,"w") as out:
                os.fchown(out.fileno(),info.st_uid,info.st_gid)
                os.fchmod(out.fileno(),0o600)
                json.dump(value,out)
                out.flush()
                os.fsync(out.fileno())
            if (core_state()!="exited" or idle()!=baseline
                or update.read_json_private(marker,8192)!=capture
                or update.assets.sha256_file(candidate/"candidate.json")!=digest):
                raise ValueError("Historical claim changed before replacement")
            os.replace(tmp,marker)
            update.sync_directory(marker.parent)
        finally:Path(tmp).unlink(missing_ok=True)
    finally:
        # Restart the identical historical core, never recreate or pull.
        # A durable updating marker survives failures for inspection.
        if stopped:
            if core_state()!="exited":raise ValueError("Historical core state ambiguous")
            update.assets.docker("start",core,timeout=30)
            deadline=time.monotonic()+120
            while True:
                try:
                    if update.live_core(root)==prior:break
                except (ValueError,OSError):pass
                if time.monotonic()>=deadline:raise RuntimeError("Historical core restart not confirmed")
                time.sleep(1)
    return update.check_activation(root,candidate)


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



def apply_reviewed(call,old_archive,old_sha256,target_archive,target_commit,target_sha256,*,backup_mode,confirmed):
    """One host-owned migration; exclude other administrators and external writers.

    Ambiguous failures retain maintenance and journals for inspection. Do not
    retry automatically or convert a failed backup into a skip.
    """
    import recover
    if confirmed is not True or backup_mode not in {"backup","skip"}:
        raise ValueError("Explicit migration and backup choice required")
    if update.PRODUCTION_EXECUTION_ENABLED is not True:
        raise ValueError("Production core updates are not released")
    if os.geteuid()!=0 or Path("/etc/pve").exists() or update.shutil.which("pveversion"):
        raise ValueError("Use the installed Linux guest, not the hypervisor")
    root=update.assets.real_directory(update.ROOT)
    # The historical v1.0.0 tag predates the VERSION file. Its exact
    # source digest and authenticated runtime version are checked below.
    if (root/"core/VERSION").exists() or (root/"core/VERSION").is_symlink():
        raise ValueError("Expected the historical installation without VERSION")
    if (root/".install-pending").exists() or (root/"recovery-install-plan.json").exists():
        raise ValueError("Complete installation or recovery first")
    staging=update.browser_staging()
    if root==staging or root in staging.parents or staging in root.parents:
        raise ValueError("Private external staging required")
    receipt=staging/"browser-candidate.json"
    if receipt.exists() or receipt.is_symlink():
        raise ValueError("Existing candidate requires inspection")
    record=update.release_approval.resolve("0.8.26-dev")
    if record is None or record["commit"]!=target_commit or record["archive_sha256"]!=target_sha256:
        raise ValueError("Target is not the published approved release")
    update.release_approval.validate_resolved(record)
    status=call("/api/status")
    if (not status.get("admin") or status.get("version")!="0.8.26-dev" or status.get("selection_pending")
        or status.get("recovery_core_only") or status.get("recovery_offline") or status.get("recovery_maintenance")):
        raise ValueError("Normal authenticated idle historical appliance required")
    if backup_mode=="backup" and call("/api/admin/kopia/status").get("connection")!="connected":
        raise ValueError("Connect Kopia before choosing backup")
    with tempfile.TemporaryDirectory(prefix="legacy-review-",dir=staging) as temp:
        historical,target=(Path(temp)/name for name in ("historical","target"))
        update.extract_candidate(Path(old_archive),historical,HISTORICAL_COMMIT,old_sha256)
        update.extract_candidate(Path(target_archive),target,target_commit,target_sha256)
        review=review_sources(root,historical,target)
        if review["target_source_sha256"]!=record["source_sha256"] or review["target_version"]!=record["version"]:
            raise ValueError("Target source differs from approved release")
        prior=update.live_core(root)
        if update.release_approval.resolve("0.8.26-dev")!=record:
            raise ValueError("Release approval changed")
        retained=staging/("legacy-historical-"+HISTORICAL_COMMIT)
        if retained.exists() or retained.is_symlink():
            if update.candidate_source_digest(retained)!=HISTORICAL_SOURCE_SHA256:
                raise ValueError("Retained historical source differs")
        else:
            update.shutil.copytree(historical,retained)
            update.sync_directory(staging)
        call("/api/admin/recovery-maintenance/begin",{"confirmed":True,"modules":[]})
        marker=root/"data/core/recovery-maintenance.json"
        capture=update.read_json_private(marker,8192)
        baseline=update.assets.docker("exec",prior["worker"]["container"],"python3","-c",update.SKIP_IDLE,timeout=15)
        if (update.live_core(root)!=prior or capture.get("phase")!="capturing" or capture.get("modules")!=[]
            or not baseline.isdecimal() or type(capture.get("baseline_job")) is not int
            or capture["baseline_job"]!=int(baseline)):
            raise ValueError("Local historical maintenance or worker identity changed")
        _transition_routing_script(root,historical,target,forward=True)
        candidate=update.prepare(root,staging,Path(target_archive),target_commit,target_sha256,
                                 expected_version=record["version"],future_approval=record)
        update.production_scope(root,candidate)
        if update.read_json_private(marker,8192)!=capture:
            raise ValueError("Historical maintenance changed during preparation")
        update.retain_previous(root,candidate)
        digest=update.assets.sha256_file(candidate/"candidate.json")
        update.write_private_json(receipt,{"candidate":candidate.name,"candidate_sha256":digest})
        update.sync_directory(staging)
        if backup_mode=="backup":
            # Reuse the existing exact-job capture; use protected snapshots.
            def protected_call(path,payload=None):
                for key in ("core","worker"):
                    if path=="/api/admin/backups/"+key+"/snapshot" and payload is not None:
                        return call("/api/admin/backups/protected-snapshot",{"key":key,"confirmed":True})
                return call(path,payload)
            inventory=recover.capture_inventory(protected_call,[])
            seal=call("/api/admin/recovery-maintenance/seal",{"confirmed":True})
            if seal.get("inventory_sha256")!=recover.canonical_inventory_digest(inventory):
                raise ValueError("Sealed capture differs from verified inventory")
            update.check_backups(root,candidate)
            call("/api/admin/core-update/claim",{"confirmed":True,"candidate_sha256":digest,
                 "inventory_sha256":seal["inventory_sha256"]})
        else:
            _claim_legacy_skip(root,historical,candidate,confirmed=True,backup_mode="skip",production=True)
        if update.release_approval.resolve("0.8.26-dev")!=record:
            raise ValueError("Release approval changed; keep maintenance held")
        result=update.execute_reviewed_update(root,candidate,digest)
        update.browser_cleanup(digest)
        if result["outcome"]=="rolled_back":
            _transition_routing_script(root,historical,target,forward=False)
        elif result["outcome"]!="promoted":
            raise ValueError("Unexpected bridge outcome")
        call("/api/admin/recovery-maintenance/release",{"confirmed":True})
        return result


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--historical-archive",type=Path,required=True)
    parser.add_argument("--historical-sha256",required=True)
    parser.add_argument("--target-archive",type=Path,required=True)
    parser.add_argument("--target-commit",required=True)
    parser.add_argument("--target-sha256",required=True)
    parser.add_argument("--apply-reviewed",action="store_true",help="One-time release-gated migration")
    parser.add_argument("--backup-mode",choices=("backup","skip"))
    parser.add_argument("--portal-url",default="http://127.0.0.1:8080")
    parser.add_argument("--origin")
    parser.add_argument("--username",default="admin")
    args=parser.parse_args()
    if not args.apply_reviewed:
        print(json.dumps(preflight(args.root,args.historical_archive,args.historical_sha256,
                                   args.target_archive,args.target_commit,args.target_sha256),sort_keys=True))
    else:
        if args.root!=update.ROOT or not args.backup_mode:
            parser.error("Use the normal installation root and choose backup or skip explicitly")
        if update.PRODUCTION_EXECUTION_ENABLED is not True:
            parser.error("Production core updates are not released")
        if os.geteuid()!=0 or Path("/etc/pve").exists() or update.shutil.which("pveversion"):
            parser.error("Run as root on the installed Linux guest")
        if input("Migrate the historical AfterGrid installation ("+args.backup_mode+" backup choice)? Type UPDATE: ")!="UPDATE":
            parser.exit(1,"No changes made.\n")
        import getpass
        import recover
        call=recover.capture_client(args.portal_url,args.origin)
        call("/api/login",{"username":args.username,"password":getpass.getpass("AfterGrid administrator password: ")})
        try:
            result=apply_reviewed(call,args.historical_archive,args.historical_sha256,args.target_archive,
                                  args.target_commit,args.target_sha256,backup_mode=args.backup_mode,confirmed=True)
        except Exception:
            parser.exit(1,"Migration not confirmed. Inspect maintenance and retained update evidence before any retry.\n")
        print(json.dumps(result,sort_keys=True))
        if result["outcome"]!="promoted":raise SystemExit(1)
