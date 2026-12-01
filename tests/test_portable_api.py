import io
import json
from pathlib import Path
import pytest
from core import portable_packages as p, portable_staging as s
from test_portable_packages import TEMPLATES

def test_browser_api_theme_roundtrip(tmp_path,monkeypatch):
    from fastapi.testclient import TestClient
    from core.app import create_app
    from core.downloads import Downloads
    monkeypatch.setattr(Downloads,"loop",lambda self:None)
    monkeypatch.setattr(s,"RESERVE",0)
    origin={"Origin":"http://testserver"}
    base="/api/admin/portable"
    pkg=TEMPLATES["overwatch"]
    ident=pkg["theme"]["id"]
    data=tmp_path/"source";data.mkdir()
    (data/"setup-token").write_text("token")
    with TestClient(create_app(data)) as client:
        assert client.get(base).status_code==401
        assert client.get(base+"/download").status_code==401
        assert client.post("/api/setup",headers=origin,json={"username":"admin","password":"disposable test password","token":"token","server_name":"Source"}).status_code==201
        assert client.post("/api/admin/themes/import",headers=origin,json=pkg).status_code==201
        assert len(client.get(base).json()["available"])==1
        selection={"choices":[{"type":"theme","id":ident,"version":pkg["version"]}],"confirmed":True}
        assert client.post(base+"/export",json=selection).status_code==403
        assert client.post(base+"/export",headers=origin,json={**selection,"confirmed":False}).status_code==400
        assert client.post(base+"/export",headers=origin,json=selection).status_code==200
        assert client.post(base+"/export",headers=origin,json=selection).status_code==409
        exported=client.get(base+"/download")
        assert exported.status_code==200 and exported.headers["content-type"]=="application/zip"
        raw=exported.content
        assert client.post(base+"/clear/export",headers=origin,json={}).status_code==200
        assert client.get(base+"/download").status_code==404
        assert client.get("/api/themes").json()["packages"]==[pkg]
    data=tmp_path/"target";data.mkdir()
    (data/"setup-token").write_text("token")
    with TestClient(create_app(data)) as client:
        assert client.post("/api/setup",headers=origin,json={"username":"admin","password":"disposable test password","token":"token","server_name":"Target"}).status_code==201
        assert client.post(base+"/upload",content=raw).status_code==403
        assert client.post(base+"/upload",content=raw,headers=origin).status_code==200
        assert client.post(base+"/upload",content=raw,headers=origin).status_code==400
        plan=client.get(base+"/review").json()
        assert plan["reader_ready"] and plan["fits"] and plan["items"][0]["state"]=="new"
        assert client.post(base+"/import",headers=origin,json={"fingerprint":"a"*64,"confirmed":True}).status_code==409
        assert client.post(base+"/import",headers=origin,json={"fingerprint":plan["fingerprint"],"confirmed":False}).status_code==409
        assert client.get("/api/themes").json()["packages"]==[]
        assert client.post(base+"/import",headers=origin,json={"fingerprint":plan["fingerprint"],"confirmed":True}).status_code==200
        assert client.get(base+"/review").json()["items"][0]["state"]=="present"
        assert client.get("/api/themes").json()=={"packages":[pkg],"default":"overwatch"}
        assert client.post(base+"/clear/import",headers=origin,json={}).status_code==200
        assert client.get(base+"/review").status_code==409
        assert client.get("/api/themes").json()["packages"]==[pkg]

def test_staging_interruption_and_storage(tmp_path,monkeypatch):
    monkeypatch.setattr(s,"RESERVE",0)
    with pytest.raises(RuntimeError):
        with s.stage(tmp_path,"import",4) as out:
            out.write(b"abc");raise RuntimeError("interrupted")
    assert s.status(tmp_path)["import"]=={"size_bytes":None,"interrupted":False}
    path=s.slot(tmp_path,"import").with_suffix(".pending");path.write_bytes(b"x")
    with pytest.raises(ValueError,match="Clear"): 
        with s.stage(tmp_path,"import",4):pass
    s.clear(tmp_path,"import")
    with s.stage(tmp_path,"import",4) as out:out.write(b"test")
    assert s.status(tmp_path)["import"]["size_bytes"]==4
    s.clear(tmp_path,"import")
    assert s.status(tmp_path)["import"]["size_bytes"] is None

def test_portable_export_privacy_and_private_recovery_boundary(tmp_path,monkeypatch):
    import copy
    import sqlite3
    import zipfile
    from fastapi.testclient import TestClient
    from core.app import create_app
    from core.downloads import Downloads
    from core.backup_export import export_database, clear_export
    monkeypatch.setattr(Downloads,"loop",lambda self:None)
    monkeypatch.setattr(s,"RESERVE",0)
    data=tmp_path/"source";data.mkdir()
    (data/"setup-token").write_text("token")
    origin={"Origin":"http://testserver"}
    base="/api/admin/portable"
    public=copy.deepcopy(TEMPLATES["overwatch"])
    private=copy.deepcopy(public)
    private["theme"]["id"]="local.private-fixture"
    private["theme"]["name"]="Private household fixture"
    private["license"]="Private"
    with TestClient(create_app(data)) as client:
        assert client.post("/api/setup",headers=origin,json={"username":"admin","password":"disposable secret password","token":"token","server_name":"Private household"}).status_code==201
        for pkg in (public,private):
            assert client.post("/api/admin/themes/import",headers=origin,json=pkg).status_code==201
        assert [x["id"] for x in client.get(base).json()["available"]]==[public["theme"]["id"]]
        def choice(pkg):
            return {"type":"theme","id":pkg["theme"]["id"],"version":pkg["version"]}
        assert client.post(base+"/export",headers=origin,json={"choices":[choice(private)],"confirmed":True}).status_code==409
        assert client.post(base+"/export",headers=origin,json={"choices":[choice(public)],"confirmed":True}).status_code==200
        raw=client.get(base+"/download").content
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            assert len(archive.namelist())==2
            assert set(archive.namelist())=={"manifest.json",p.entry_path(p.theme_item(public)[0])}
            assert all(b"Private household" not in archive.read(name) for name in archive.namelist())
        folder=export_database(data,1)
        try:
            assert set(x.name for x in folder.iterdir())=={"job-id","core.sqlite3","content-metadata.json"}
            with sqlite3.connect(folder/"core.sqlite3") as con:
                packages=[json.loads(r[0]) for r in con.execute("SELECT package FROM ui_themes ORDER BY id")]
                assert len(packages)==2 and public in packages and private in packages
                assert con.execute("SELECT COUNT(*) FROM sessions").fetchone()[0]==0
        finally:clear_export(data,1)
        assert s.slot(data,"export").read_bytes()==raw
