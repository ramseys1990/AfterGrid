import hashlib
import pytest
from core import routing_downloads as m
from core.app import create_app
from fastapi.testclient import TestClient

def test_metadata_and_slots(tmp_path,monkeypatch):
    p=tmp_path/"routing";p.mkdir();manager=m.RoutingDownloads(tmp_path,p)
    assert m.url_for("sc").endswith("/us/south-carolina-latest.osm.pbf")
    with pytest.raises(ValueError):m.url_for("https://other.test")
    digest=hashlib.md5(b"pbf",usedforsecurity=False).hexdigest()
    assert m.parse_md5((digest+"  south-carolina-latest.osm.pbf\n").encode(),"south-carolina-latest.osm.pbf")==digest
    with pytest.raises(ValueError):m.parse_md5((digest+"  wrong.pbf").encode(),"expected.pbf")
    monkeypatch.setattr(m,"metadata",lambda region:(3,digest))
    monkeypatch.setattr(manager,"check_space",lambda size:None)
    job={"region":"sc","size_bytes":3,"digest":digest,"slot":"region.osm.pbf"}
    monkeypatch.setattr(manager,"transfer",lambda url,path,size,job:path.write_bytes(b"bad"))
    manager.execute(job,"downloading")
    assert manager.read()["state"]=="failed" and not (p/"region.osm.pbf").exists()
    monkeypatch.setattr(manager,"transfer",lambda url,path,size,job:path.write_bytes(b"pbf"))
    manager.execute(job,"downloading")
    assert manager.read()["state"]=="complete" and (p/"region.osm.pbf").read_bytes()==b"pbf"
    assert manager.status()["verified_dataset"]=={"region":"sc","name":"South Carolina","slot":"region.osm.pbf"}
    assert not manager.status()["graph_ready"]
    assert manager.slot()=="incoming.osm.pbf"
    (p/"tiles").mkdir();(p/"tiles/.aftergrid-ready").touch()
    manager.execute({**job,"slot":"incoming.osm.pbf"},"downloading")
    assert manager.status()["graph_ready"] and (p/"incoming.osm.pbf").read_bytes()==b"pbf"
    assert manager.status()["verified_dataset"]["slot"]=="incoming.osm.pbf"
    (p/"incoming.osm.pbf").write_bytes(b"changed")
    assert manager.status()["verified_dataset"] is None
    assert manager.status()["graph_ready"]
    with pytest.raises(ValueError):manager.slot()

def test_routing_data_api(tmp_path):
    (tmp_path/"setup-token").write_text("token")
    origin={"Origin":"http://testserver"}
    with TestClient(create_app(tmp_path)) as c:
        assert c.get("/api/admin/routing-data").status_code==401
        assert c.post("/api/setup",json={"token":"token","username":"admin","password":"long test password"},headers=origin).status_code==201
        assert c.get("/api/admin/routing-data").json()["state"]=="idle"
        assert c.post("/api/admin/routing-data/estimate",json={"region":"sc"}).status_code==403
        assert c.post("/api/admin/routing-data/estimate",json={"region":"invalid"},headers=origin).status_code==400
        assert c.post("/api/admin/routing-data/download",json={},headers=origin).status_code==409


def test_selected_graph_status(tmp_path):
    content=tmp_path/"routing";content.mkdir()
    manager=m.RoutingDownloads(tmp_path,content)
    for name in ("tiles","tiles-next"):
        (content/name).mkdir();(content/name/".aftergrid-ready").touch()
    assert manager.status()["selected_slot"]=="tiles"
    (content/"active-slot").write_text("tiles-next\n")
    r=manager.status()
    assert r["graph_ready"] and r["original_ready"] and r["candidate_ready"]
    assert r["selected_slot"]=="tiles-next"
    (content/"active-slot").write_text("../bad")
    assert not manager.status()["graph_ready"]


def test_alternating_source_slots(tmp_path):
    content=tmp_path/"routing";content.mkdir()
    manager=m.RoutingDownloads(tmp_path,content)
    (content/"active-slot").write_text("tiles-next\n")
    (content/"tiles-next").mkdir()
    (content/"tiles-next/.aftergrid-ready").touch()
    (content/"incoming.osm.pbf").write_bytes(b"active")
    assert manager.slot()=="region.osm.pbf"
    (content/"tiles").mkdir()
    with pytest.raises(ValueError,match="occupied"):manager.slot()
    (content/"tiles").rmdir()
    (content/"region.osm.pbf").write_bytes(b"new")
    with pytest.raises(ValueError,match="occupied"):manager.slot()
    assert manager.status()["selected_slot"]=="tiles-next"


def test_routing_failed_replacement_preserves_selected_graph_and_source(tmp_path,monkeypatch):
    from types import SimpleNamespace
    content=tmp_path/"routing";content.mkdir()
    manager=m.RoutingDownloads(tmp_path,content)
    (content/"tiles").mkdir()
    (content/"tiles"/".aftergrid-ready").write_bytes(b"ready")
    (content/"tiles"/"graph.fixture").write_bytes(b"old graph")
    (content/"region.osm.pbf").write_bytes(b"old source")
    digest=hashlib.md5(b"new",usedforsecurity=False).hexdigest()
    job={"region":"liechtenstein","size_bytes":3,"digest":digest,"slot":"incoming.osm.pbf"}
    manager.write({**job,"state":"estimated"})
    monkeypatch.setattr(m.shutil,"disk_usage",lambda path:SimpleNamespace(free=0))
    with pytest.raises(ValueError,match="Insufficient download space"):
        manager.download()
    assert manager.read()["state"]=="estimated"
    assert manager.status()["graph_ready"]
    monkeypatch.setattr(manager,"check_space",lambda size:None)
    monkeypatch.setattr(m,"metadata",lambda region:(3,"a"*32))
    manager.execute(job,"downloading")
    assert manager.read()["state"]=="failed"
    assert "changed" in manager.read()["detail"]
    monkeypatch.setattr(m,"metadata",lambda region:(3,digest))
    def interrupted(url,path,size,job):
        path.write_bytes(b"n")
        raise ValueError("Routing download interrupted")
    monkeypatch.setattr(manager,"transfer",interrupted)
    manager.execute(job,"downloading")
    assert manager.read()["state"]=="failed"
    assert not list(content.glob(".pbf-*"))
    assert not (content/"incoming.osm.pbf").exists()
    assert (content/"region.osm.pbf").read_bytes()==b"old source"
    assert (content/"tiles"/"graph.fixture").read_bytes()==b"old graph"
    assert manager.status()["selected_slot"]=="tiles"
    assert manager.status()["graph_ready"]
    assert manager.status()["verified_dataset"] is None
