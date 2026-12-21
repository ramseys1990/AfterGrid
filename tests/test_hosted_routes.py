import hashlib
import io
import json
from unittest.mock import patch
import urllib.request

import pytest
from core import hosted_routes as routes


class Response(io.BytesIO):
    status = 200
    headers = {}


def fixture(monkeypatch):
    parts = {f"graph.zst.{i:02d}": bytes([i]) for i in range(10)}
    data = dict(format="aftergrid-graph-test-1", region=routes.REGION, areas=sorted(routes.AREAS),
                license="ODbL-1.0", attribution="OpenStreetMap contributors", image=routes.IMAGE,
                count=726, size=routes.TILES, parts=[
                    dict(name=k, size=len(v), sha256=hashlib.sha256(v).hexdigest())
                    for k, v in parts.items()])
    monkeypatch.setattr(routes, "TRANSFER", 10)
    monkeypatch.setattr(routes, "TILES", 726)
    data["size"] = 726
    raw = json.dumps(data).encode()
    monkeypatch.setattr(routes, "MANIFEST", hashlib.sha256(raw).hexdigest())
    return {"manifest.json": raw, **parts}


@pytest.mark.parametrize("bad", ["manifest", "corrupt", "truncated", "oversized", "interrupted", None])
def test_download(tmp_path, monkeypatch, bad):
    files = fixture(monkeypatch)
    if bad == "manifest":
        files["manifest.json"] += b" "
    if bad in ("corrupt", "truncated", "oversized"):
        files["graph.zst.08"] = {"corrupt": b"x", "truncated": b"", "oversized": b"xx"}[bad]

    def fetch(url, timeout):
        assert url.startswith(routes.BASE) and timeout == 45
        if bad == "interrupted" and url.endswith(".05"):
            raise TimeoutError
        return Response(files[url.removeprefix(routes.BASE)])

    with patch("urllib.request.build_opener") as builder:
        builder.return_value.open.side_effect = fetch
        if bad:
            with pytest.raises((ValueError, TimeoutError)):
                routes.download(tmp_path, routes.AREAS)
            assert not list(tmp_path.iterdir())
        else:
            dest = routes.download(tmp_path, sorted(routes.AREAS, reverse=True))
            with pytest.raises(FileExistsError):
                routes.download(tmp_path, routes.AREAS)
            assert {p.name:p.read_bytes() for p in dest.iterdir()} == files


def test_preflight(tmp_path):
    with patch("urllib.request.build_opener") as builder:
        for areas in (["georgia"], ["georgia"]*3, [*routes.AREAS, "florida"]):
            with pytest.raises(ValueError):
                routes.download(tmp_path, areas)
        with patch("shutil.disk_usage") as disk:
            disk.return_value.free = routes.TRANSFER + routes.TILES + routes.RESERVE - 1
            with pytest.raises(ValueError):
                routes.download(tmp_path, routes.AREAS)
        builder.assert_not_called()


def test_redirects():
    req = urllib.request.Request(routes.BASE + "manifest.json")
    handler = routes.AssetRedirect()
    good = "https://release-assets.githubusercontent.com/github-production-release-asset/123/file"
    assert handler.redirect_request(req, None, 302, "", {}, good).full_url == good
    for url in (good.replace("https:", "http:"), good.replace(".com/", ".com.invalid/"),
                "https://github.com/other", "https://localhost/"):
        with pytest.raises(ValueError):
            handler.redirect_request(req, None, 302, "", {}, url)
