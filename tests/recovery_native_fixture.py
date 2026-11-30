"""Disposable smoke helper; exact native read-only Kopia restore."""
import hashlib
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import recovery_data

if os.geteuid()!=0 or len(sys.argv) not in (2,3):
    raise SystemExit("Disposable CI root helper only")
module=sys.argv[2] if len(sys.argv)==3 else "kiwix"
if module not in ("kiwix","maps","routing"):
    raise SystemExit("Unknown disposable fixture")
password=sys.stdin.buffer.read(128).decode()
if len(password)!=64:
    raise SystemExit("Invalid disposable repository password")
live=Path("content")/module

def manifest(root):
    files={}
    for path in root.rglob("*"):
        if path.is_symlink():
            raise AssertionError("Unexpected symlink in disposable fixture")
        if path.is_file():
            with path.open("rb") as stream:
                files[str(path.relative_to(root))]=(path.stat().st_size,hashlib.file_digest(stream,"sha256").hexdigest())
    return files

with tempfile.TemporaryDirectory(prefix="aftergrid-native-restore-") as tmp:
    restored=recovery_data.native_restore("kopia/kopia:0.23.1",Path("backups").resolve(),Path(tmp),password,
                                          "/source/content/"+module,sys.argv[1])
    if module=="kiwix":
        assert (restored/"fixture.zim").read_bytes()==(live/"fixture.zim").read_bytes()
        assert (restored/"library.xml").read_bytes()==(live/"library.xml").read_bytes()
    elif module=="maps":
        assert {"region.pmtiles","region-ci-second.pmtiles"}<=set(manifest(restored))
        assert manifest(restored)==manifest(live)
    else:
        actual=manifest(restored)
        assert "region.osm.pbf" in actual
        assert "tiles/.aftergrid-ready" in actual
        assert any(name.endswith(".gph") for name in actual)
        assert actual==manifest(live)
    print("Exact native isolated "+module+" fixture restore passed.",flush=True)
