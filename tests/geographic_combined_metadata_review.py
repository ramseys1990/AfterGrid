"""Read-only hosted metadata review for issue #124; no PBF body or graph build."""
import json
from pathlib import Path
import re
import sys
import time
import urllib.error
import urllib.request
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core.geographic_index import fetch, marketplace_snapshot
from core.routing_downloads import catalog_region, metadata, url_for, LIMIT, HOST

NAMES = {"US Midwest", "US Northeast", "US Pacific", "US South", "US West"}

# Fixed previously observed provider records are diagnostic-only. Never
# publish them as a refreshed index or use them to admit a download.
REFERENCE_ROWS = [
    {"id": "us-" + suffix, "name": "US " + suffix.title(),
     "path": "/north-america/us-" + suffix + "/us-" + suffix + "-latest.osm.pbf"}
    for suffix in ("midwest", "northeast", "pacific", "south", "west")
]



def safe_location(value):
    # Only report bounded public provider paths. Do not log arbitrary headers,
    # query strings, credentials or unexpected external redirect destinations.
    if not isinstance(value, str) or len(value) > 512:
        return None
    if re.fullmatch(r"(?:https://download[.]geofabrik[.]de)?/?[a-zA-Z0-9_.\-/]+", value):
        return value
    return "other_or_invalid"


def trace_metadata(spec, trace):
    """Observe the real native requests; no redirect or admission changes."""
    original = urllib.request.OpenerDirector.open

    def traced(opener, target, *args, **kwargs):
        url = target.full_url if isinstance(target, urllib.request.Request) else target
        method = target.get_method() if isinstance(target, urllib.request.Request) else "GET"
        # The existing native estimator only issues HEAD and checksum GET.
        assert isinstance(url, str) and url.startswith(HOST + "/")
        assert method == "HEAD" or (method == "GET" and url.endswith(".md5"))
        entry = {"method": method, "url": safe_location(url)}
        trace.append(entry)
        try:
            response = original(opener, target, *args, **kwargs)
        except urllib.error.HTTPError as exc:
            entry.update(status=exc.code, location=safe_location(exc.headers.get("Location")))
            raise
        except (OSError, TimeoutError) as exc:
            entry["transport_error"] = type(exc).__name__
            raise
        entry["status"] = response.status
        size = response.headers.get("Content-Length", "")
        entry["content_length"] = int(size) if re.fullmatch(r"[0-9]{1,18}", size) else None
        return response

    with patch.object(urllib.request.OpenerDirector, "open", traced):
        return metadata(spec)


def main():
    # Only discovery metadata is needed; avoid fetching full geometry.
    # The existing validated Marketplace snapshot is a discovery fallback,
    # never a substitute for fresh native PBF size/checksum metadata.
    origin = "geofabrik"
    for attempt in range(3):
        try:
            rows, _, _ = fetch()
            break
        except (OSError, TimeoutError):
            if attempt == 2:
                try:
                    commit, retrieved, rows, _ = marketplace_snapshot()
                    origin = "marketplace:" + commit
                    print("Discovery snapshot:", retrieved.isoformat(), flush=True)
                except (OSError, ValueError, TimeoutError):
                    origin = "previously_observed_diagnostic_only"
                    rows = REFERENCE_ROWS
                    print("Discovery unavailable; probing previously observed URLs only", flush=True)
                break
            time.sleep(5 * (attempt + 1))
    rows = [row for row in rows if row["name"] in NAMES and row["path"]]
    assert len(rows) == 5 and {row["name"] for row in rows} == NAMES
    results = []
    # Small, already-supported state extract is the transport control.
    rows.append({"id":"sc","name":"South Carolina (control)", "path":url_for("sc").removeprefix(HOST)})
    for row in sorted(rows, key=lambda row: (row["id"] != "sc", row["name"])):
        spec = "sc" if row["id"] == "sc" else catalog_region(row)
        result = {**row, "discovery_origin": origin}
        result = {key: result[key] for key in ("id", "name", "path", "discovery_origin")}
        result["requests"] = []
        try:
            url, size, digest = trace_metadata(spec, result["requests"])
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
                reason = {"Unexpected upstream redirect": "redirect_refused",
                          "Dataset size unavailable; estimate again": "size_unavailable",
                          "Unexpected upstream checksum metadata": "checksum_refused"}.get(str(exc), "other_validation")
                result.update(state="metadata_unavailable", failure=reason)
        except urllib.error.HTTPError as exc:
            result.update(state="metadata_unavailable", failure="http_error", http_status=exc.code)
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            result.update(state="metadata_unavailable", failure=type(exc).__name__)
        results.append(result)
        print(json.dumps(result), flush=True)
    Path("combined-metadata-review.json").write_text(json.dumps(results, indent=2))
    assert all(row["state"] != "metadata_unavailable" for row in results), "Provider metadata incomplete"
    assert origin != "previously_observed_diagnostic_only", "Live or validated saved discovery still unavailable"


if __name__ == "__main__":
    main()
