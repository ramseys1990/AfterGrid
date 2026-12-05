"""Read-only hosted metadata review for issue #124; no PBF body or graph build."""
import json
from pathlib import Path
import re
import sys
import time
import urllib.error

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core.geographic_index import request_index, GEOMETRY_INDEX, GEOMETRY_MAX_BYTES, normalize
from core.routing_downloads import catalog_region, metadata, LIMIT

NAMES = {"US Midwest", "US Northeast", "US Pacific", "US South", "US West"}


def main():
    for attempt in range(3):
        try:
            data, _, _ = request_index(GEOMETRY_INDEX, GEOMETRY_MAX_BYTES)
            break
        except (urllib.error.URLError, TimeoutError):
            if attempt == 2:
                raise
            time.sleep(5 * (attempt + 1))
    rows = [row for row in normalize(data) if row["name"] in NAMES and row["path"]]
    assert len(rows) == 5 and {row["name"] for row in rows} == NAMES
    results = []
    for row in sorted(rows, key=lambda row: row["name"]):
        spec = catalog_region(row)
        result = {"id": spec.id, "name": spec.name, "path": spec.path}
        try:
            url, size, digest = metadata(spec)
            assert 0 < size <= LIMIT and re.fullmatch(r"[a-f0-9]{32}", digest)
            result.update(state="within_current_source_limit", source_url=url,
                          size_bytes=size, published_md5=digest)
        except ValueError as exc:
            # Reuse the current native oversized-source refusal. Its displayed
            # GiB value is rounded, not an exact byte count.
            match = re.fullmatch(r"Dataset is ([0-9]+\.[0-9]{2}) GiB(?:; snapshot (\d{4}-\d{2}-\d{2}))?; current routing limit is 2 GiB\. Choose a smaller region\.", str(exc))
            if match:
                result.update(state="above_current_source_limit",
                              displayed_gib=match[1], snapshot_date=match[2])
            else:
                result.update(state="metadata_unavailable")
        except (urllib.error.URLError, TimeoutError, OSError):
            result.update(state="metadata_unavailable")
        results.append(result)
        print(json.dumps(result), flush=True)
    Path("combined-metadata-review.json").write_text(json.dumps(results, indent=2))
    assert all(row["state"] != "metadata_unavailable" for row in results), "Provider metadata incomplete"


if __name__ == "__main__":
    main()
