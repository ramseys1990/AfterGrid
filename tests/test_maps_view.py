from fastapi.testclient import TestClient
from core.app import create_app

def test_map_range_and_csp(tmp_path,monkeypatch):
    content=tmp_path/"maps";content.mkdir()
    (content/"region.pmtiles").write_bytes(b"0123456789")
    monkeypatch.setenv("AFTERGRID_MAP_CONTENT",str(content))
    (tmp_path/"setup-token").write_text("token")
    with TestClient(create_app(tmp_path)) as c:
        assert c.get("/maps/archive.pmtiles").status_code==403
        assert c.post("/api/setup",json={"token":"token","username":"admin","password":"long test password"},headers={"Origin":"http://testserver"}).status_code==201
        c.cookies.clear()
        r=c.get("/maps/archive.pmtiles",headers={"Range":"bytes=2-5"})
        assert r.status_code==206 and r.content==b"2345"
        assert r.headers["content-range"]=="bytes 2-5/10"
        assert "worker-src blob:" in c.get("/maps").headers["content-security-policy"]
        assert "worker-src blob:" not in c.get("/").headers["content-security-policy"]
        assert c.get("/maps.js").status_code==200
        (content/"region.pmtiles").unlink()
        (content/"region.pmtiles").symlink_to(tmp_path/"core.sqlite3")
        assert c.get("/maps/archive.pmtiles").status_code==404


def test_multiple_named_local_archives_and_path_guards(tmp_path,monkeypatch):
    content=tmp_path/"maps";content.mkdir()
    (content/"region.pmtiles").write_bytes(b"original")
    (content/"region-second.pmtiles").write_bytes(b"second")
    (content/"unreviewed.pmtiles").write_bytes(b"ignored")
    (content/"region-linked.pmtiles").symlink_to(content/"region.pmtiles")
    monkeypatch.setenv("AFTERGRID_MAP_CONTENT",str(content))
    (tmp_path/"setup-token").write_text("token")
    with TestClient(create_app(tmp_path)) as c:
        assert c.get("/api/maps/archives").status_code==403
        assert c.post("/api/setup",json={"token":"token","username":"admin","password":"long test password"},headers={"Origin":"http://testserver"}).status_code==201
        c.cookies.clear()
        items=c.get("/api/maps/archives").json()["archives"]
        assert [x["name"] for x in items]==["region.pmtiles","region-second.pmtiles"]
        assert all(x["coverage"]["state"]=="unverified" for x in items)
        assert c.get("/maps/archive.pmtiles").content==b"original"
        response=c.get("/maps/archive.pmtiles",params={"archive":"region-second.pmtiles"},headers={"Range":"bytes=1-3"})
        assert response.status_code==206 and response.content==b"eco"
        for name in ("../core.sqlite3","region-linked.pmtiles","unreviewed.pmtiles","region/second.pmtiles","https://example.test/region.pmtiles"):
            assert c.get("/maps/archive.pmtiles",params={"archive":name}).status_code==404
