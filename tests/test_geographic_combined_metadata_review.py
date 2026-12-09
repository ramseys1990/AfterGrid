"""Diagnostic regressions run without a provider connection."""
import importlib.util
import json
from pathlib import Path
import urllib.error
import pytest

spec = importlib.util.spec_from_file_location("combined_review", Path(__file__).with_name("geographic_combined_metadata_review.py"))
review = importlib.util.module_from_spec(spec)
spec.loader.exec_module(review)


@pytest.mark.parametrize("discovery_available", [True, False])
def test_all_regions_probed_even_if_discovery_unavailable(tmp_path, monkeypatch, discovery_available):
    monkeypatch.chdir(tmp_path)
    def unavailable(*args):
        raise urllib.error.URLError("test offline")
    monkeypatch.setattr(review.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(review, "fetch", (lambda: (review.REFERENCE_ROWS, None, None)) if discovery_available else unavailable)
    monkeypatch.setattr(review, "marketplace_snapshot", unavailable)
    calls = []
    def trace(region, evidence):
        calls.append(region)
        evidence.append({"method": "HEAD", "url": review.url_for(region), "status": 200, "content_length": 32})
        return review.url_for(region), 32, "a" * 32
    monkeypatch.setattr(review, "trace_metadata", trace)
    if discovery_available:
        review.main()
    else:
        with pytest.raises(AssertionError, match="discovery still unavailable"):
            review.main()
    result = json.loads((tmp_path / "combined-metadata-review.json").read_text())
    assert len(calls) == len(result) == 6
    assert calls[0] == result[0]["id"] == "sc"
    assert {row["id"] for row in result[1:]} == {row["id"] for row in review.REFERENCE_ROWS}
    assert all(row["state"] == "within_current_source_limit" for row in result)
    assert all(row["discovery_origin"] == ("geofabrik" if discovery_available else "previously_observed_diagnostic_only") for row in result)
