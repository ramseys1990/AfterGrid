#!/usr/bin/env python3
"""Capture a release-owned geographic seed; no network use during appliance startup."""
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core import geographic_index as geo


def main():
    # Reuse the native fixed-host, bounded index fetch and validation.
    fetched = geo.request_index(geo.GEOMETRY_INDEX, geo.GEOMETRY_MAX_BYTES)
    if fetched is None:
        raise ValueError("Expected full index response")
    data, _, _ = fetched
    raw = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    meta = {"schema_version":1, "source":geo.GEOMETRY_INDEX, "license":"ODbL-1.0",
            "retrieved_at":datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "size_bytes":len(raw), "sha256":hashlib.sha256(raw).hexdigest()}
    _, rows, geometry = geo.validate_snapshot(meta,raw)
    directory = ROOT / "core/geography"
    directory.mkdir(exist_ok=True)
    # Validate both files before replacing either. Interrupted publication
    # cannot load a mismatched pair due to the checked manifest digest.
    for name, payload in (("index.json",raw),("snapshot.json",json.dumps(meta,indent=2).encode()+b"\n")):
        pending=directory/(name+".pending")
        pending.write_bytes(payload)
    (directory/"index.json.pending").replace(directory/"index.json")
    (directory/"snapshot.json.pending").replace(directory/"snapshot.json")
    print(f"Captured {len(rows)} regions and {len(geometry)} boundaries; review and commit both files.")


if __name__ == "__main__":
    main()
