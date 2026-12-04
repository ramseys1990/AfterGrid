"""Private, bounded SQLite recovery export. Invoked only by the reviewed worker."""
import os
import base64
import json
import tempfile
import re
import sqlite3
import stat
import sys
import time
from pathlib import Path

try:
    from .content_backup_guard import content_admission
except ImportError:
    from content_backup_guard import content_admission

MAX_DB=64*1024*1024
METADATA_DB_LIMIT=8*1024*1024
METADATA_LIMIT=12*1024*1024
REGIONAL_RECORDS=("map-job.json","routing-download.json")

def export_content_metadata(data,target):
    """Capture only stable download metadata while admission is held."""
    source=data/"downloads.sqlite3"
    if not stat.S_ISREG(source.lstat().st_mode):raise RuntimeError("Download state unavailable")
    deadline=time.monotonic()+15
    with content_admission(data):
        src=sqlite3.connect(source.absolute().as_uri()+"?mode=ro",uri=True,timeout=2)
        try:
            page=src.execute("PRAGMA page_size").fetchone()[0]
            if src.execute("PRAGMA page_count").fetchone()[0]*page>METADATA_DB_LIMIT:
                raise RuntimeError("Download database exceeds export limit")
            if src.execute("SELECT 1 FROM downloads WHERE state IN ('queued','downloading','verifying','indexing') LIMIT 1").fetchone():
                raise RuntimeError("Finish active downloads before core recovery capture")
            with tempfile.TemporaryDirectory(prefix="aftergrid-download-export-") as tmp:
                path=Path(tmp)/"downloads.sqlite3"
                dst=sqlite3.connect(path,timeout=2)
                try:
                    def progress(status,remaining,total):
                        if time.monotonic()>deadline or total*page>METADATA_DB_LIMIT:
                            raise RuntimeError("Download export limit exceeded")
                    src.backup(dst,pages=128,progress=progress,sleep=0.05)
                    dst.execute("PRAGMA journal_mode=DELETE")
                    dst.set_progress_handler(lambda: int(time.monotonic()>deadline),10000)
                    if dst.execute("PRAGMA integrity_check").fetchmany(2)!=[("ok",)]:
                        raise RuntimeError("Download export integrity failed")
                    if dst.execute("SELECT 1 FROM downloads WHERE state IN ('queued','downloading','verifying','indexing') LIMIT 1").fetchone():
                        raise RuntimeError("Active download in recovery export")
                finally:dst.close()
                if path.stat().st_size>METADATA_DB_LIMIT:raise RuntimeError("Download export exceeds limit")
                payload=base64.b64encode(path.read_bytes()).decode("ascii")
        finally:src.close()
        records={}
        for name in REGIONAL_RECORDS:
            path=data/name
            if not path.exists() and not path.is_symlink():continue
            info=path.lstat()
            if not stat.S_ISREG(info.st_mode) or not 0<info.st_size<=65536:
                raise RuntimeError("Invalid regional metadata")
            value=json.loads(path.read_text())
            stable={"idle","complete","failed","estimated","pack-estimated"}
            if name=="map-job.json":stable|={"pack-complete","pack-estimated"}
            if not isinstance(value,dict) or value.get("state") not in stable:
                raise RuntimeError("Finish active regional operations before core recovery capture")
            if value["state"] in ("estimated","pack-estimated"):
                value={**value,"state":"failed","detail":"Recovered estimate; estimate again before downloading"}
            # Keep format-1 compatibility with the existing worker restore
            # validator. File identity receipts must be checked on the new
            # machine; exported completion alone cannot establish coverage.
            if value["state"]=="pack-complete":
                value={**value,"state":"complete","detail":"Recovered map pack metadata; verify restored archives"}
            value.pop("pack_token",None)
            value.pop("published_receipts",None)
            records[name]=value
        envelope=json.dumps({"format":1,"downloads_sqlite3":payload,"regional_records":records},separators=(",",":")).encode("utf-8")
        if len(envelope)>METADATA_LIMIT:raise RuntimeError("Content metadata export exceeds limit")
        fd=os.open(target/"content-metadata.json",os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,"wb") as out:
            out.write(envelope)
            out.flush()
            os.fsync(out.fileno())
REQUIRED={"admin","sessions","first_run","households","inventory_locations",
          "inventory_connections","map_waypoints","map_routes","comm_devices","comm_plans"}

def export_database(data,job):
    data=Path(data)
    if not re.fullmatch(r"[1-9][0-9]{0,18}",str(job)):
        raise ValueError("Invalid recovery job")
    source=data/"core.sqlite3"
    if not stat.S_ISREG(source.lstat().st_mode):
        raise RuntimeError("Core database unavailable")
    target=data/"recovery-export"
    # Never reuse an interrupted export or overwrite an unknown directory.
    target.mkdir(mode=0o700)
    dbpath=target/"core.sqlite3"
    marker=target/"job-id"
    try:
        marker.write_text(str(job),encoding="ascii")
        marker.chmod(0o600)
        fd=os.open(dbpath,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
        os.close(fd)
        deadline=time.monotonic()+30
        src=sqlite3.connect(source.absolute().as_uri()+"?mode=ro",uri=True,timeout=2)
        try:
            if src.execute("PRAGMA page_count").fetchone()[0]*src.execute("PRAGMA page_size").fetchone()[0]>MAX_DB:
                raise RuntimeError("Core database exceeds export limit")
            dst=sqlite3.connect(dbpath,timeout=2)
            try:
                def progress(status,remaining,total):
                    if time.monotonic()>deadline or total*src_page_size>MAX_DB:
                        raise RuntimeError("Core database export limit exceeded")
                src_page_size=src.execute("PRAGMA page_size").fetchone()[0]
                src.backup(dst,pages=128,progress=progress,sleep=0.05)
                dst.execute("PRAGMA journal_mode=DELETE")
                dst.execute("PRAGMA secure_delete=ON")
                dst.execute("DELETE FROM sessions")
                # A recovered appliance must not inherit unattended update
                # authorization or job IDs from the original machine.
                if dst.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='module_auto_updates'").fetchone():
                    dst.execute("UPDATE module_auto_updates SET enabled=0,job=NULL,result='not checked'")
                dst.commit()
                dst.set_progress_handler(lambda: int(time.monotonic()>deadline),10000)
                if dst.execute("PRAGMA integrity_check").fetchmany(2)!=[("ok",)]:
                    raise RuntimeError("Core export integrity check failed")
                tables={r[0] for r in dst.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                if not REQUIRED<=tables or dst.execute("SELECT COUNT(*) FROM admin").fetchone()[0]!=1:
                    raise RuntimeError("Core export schema or administrator missing")
            finally:dst.close()
        finally:src.close()
        if dbpath.stat().st_size>MAX_DB:
            raise RuntimeError("Core database exceeds export limit")
        export_content_metadata(data,target)
        return target
    except Exception:
        # Remove only files belonging to this newly created directory.
        for name in ("core.sqlite3","core.sqlite3-journal","core.sqlite3-wal","core.sqlite3-shm","job-id","content-metadata.json"):
            (target/name).unlink(missing_ok=True)
        target.rmdir()
        raise

def clear_export(data,job):
    target=Path(data)/"recovery-export"
    if not stat.S_ISDIR(target.lstat().st_mode):
        raise RuntimeError("Unexpected export directory")
    marker=target/"job-id"
    if not stat.S_ISREG(marker.lstat().st_mode) or marker.read_text(encoding="ascii")!=str(job):
        raise RuntimeError("Export ownership not confirmed")
    if {p.name for p in target.iterdir()}!={"job-id","core.sqlite3","content-metadata.json"}:
        raise RuntimeError("Unexpected export contents; inspect manually")
    (target/"core.sqlite3").unlink()
    (target/"content-metadata.json").unlink()
    marker.unlink()
    target.rmdir()

if __name__=="__main__":
    try:
        if len(sys.argv)!=3 or not re.fullmatch(r"[1-9][0-9]{0,18}",sys.argv[2]):
            raise ValueError("Invalid action")
        if sys.argv[1]=="create":export_database("/data",sys.argv[2])
        elif sys.argv[1]=="clear":clear_export("/data",sys.argv[2])
        else:raise ValueError("Invalid action")
    except Exception:
        # Never emit paths, SQL data, credentials, or traceback.
        print("Private core recovery export operation failed",file=sys.stderr)
        sys.exit(1)
