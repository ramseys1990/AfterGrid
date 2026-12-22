from pathlib import Path
import sys

import pytest

from core import hosted_routes as hosted
from core.routing_downloads import RoutingDownloads


ROWS = [{"name": area, "id": area, "path": f"/north-america/us/{area}/{area}-latest.osm.pbf"}
        for area in sorted(hosted.AREAS)]


def test_exact_coverage():
    assert hosted.matches(ROWS[::-1])
    assert not hosted.matches(ROWS[:2])
    assert not hosted.matches(ROWS + ROWS[:1])
    assert not hosted.matches([*ROWS[:2], dict(ROWS[2], path="/other")])
    minimum = hosted.TRANSFER + hosted.TILES + hosted.RESERVE
    assert hosted.estimate(minimum)["fits"]
    assert not hosted.estimate(minimum - 1)["fits"]


def review(root):
    manager = RoutingDownloads(root, root)
    token = manager.estimate_pack(ROWS)
    manager.thread.join(5)
    assert manager.status()["pack_storage_estimate"]["prebuilt"]
    with pytest.raises(ValueError):
        manager.download_pack("stale")
    return manager, token


def test_failed_download(tmp_path, monkeypatch):
    manager, token = review(tmp_path)

    def fail(*args):
        raise ValueError("private URL")

    monkeypatch.setattr(hosted, "download", fail)
    manager.download_pack(token)
    manager.thread.join(5)
    assert "private URL" not in manager.read()["detail"]
    assert not manager.status()["verified_graph_sources"]
    assert not (tmp_path / "tiles").exists()


if __name__ == "__main__":
    root = Path(sys.argv[1])
    manager, token = review(root)
    manager.download_pack(token)
    manager.thread.join(600)
    status = manager.status()
    assert status["state"] == "complete", status
    assert status["verified_dataset"] is None
    assert status["verified_graph_sources"][0]["prebuilt"]
    assert sum(p.stat().st_size for p in (root / "tiles").rglob("*.gph")) == hosted.TILES
    assert not list(root.glob("*.pbf"))
