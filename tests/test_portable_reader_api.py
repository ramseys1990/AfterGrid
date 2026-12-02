import io
from types import SimpleNamespace
from fastapi.testclient import TestClient
from core import app as appmodule
from core.downloads import Downloads

def test_reader_transfer_proxy_auth_and_fixed_actions(tmp_path,monkeypatch):
    data=tmp_path/"core";data.mkdir()
    (data/"setup-token").write_text("token")
    monkeypatch.setattr(Downloads,"loop",lambda self:None)
    monkeypatch.setattr(appmodule.shutil,"disk_usage",lambda _:SimpleNamespace(free=20*1024**3))
    seen=[]
    empty={"size_bytes":None,"interrupted":False}
    def worker(path,payload=None):
        seen.append((path,payload))
        if path=="/portable-reader":return 200,{"import":empty,"export":empty}
        if path=="/portable-reader/jobs":return 202,{"id":42}
        if path=="/portable-reader/clear/import":return 200,{"ok":True}
        raise AssertionError(path)
    def upload(stream,size):
        assert stream.read()==b"reader" and size==6
        return 200,{"size_bytes":size}
    class Connection:
        def close(self):pass
    monkeypatch.setattr(appmodule,"call",worker)
    monkeypatch.setattr(appmodule,"upload_reader",upload)
    monkeypatch.setattr(appmodule,"download_reader",lambda:(200,Connection(),io.BytesIO(b"reader"),6))
    base="/api/admin/portable-reader"
    origin={"Origin":"http://testserver"}
    with TestClient(appmodule.create_app(data)) as client:
        assert client.get(base).status_code==401
        assert client.get(base+"/download").status_code==401
        assert client.post("/api/setup",headers=origin,json={"username":"admin","password":"disposable test password","token":"token","server_name":"CI"}).status_code==201
        assert client.get(base).json()=={"import":empty,"export":empty}
        assert client.post(base+"/jobs",json={"action":"import","confirmed":True}).status_code==403
        assert client.post(base+"/jobs",headers=origin,json={"action":"exec","confirmed":True}).status_code==400
        assert client.post(base+"/jobs",headers=origin,json={"action":"import","confirmed":False}).status_code==400
        assert client.post(base+"/jobs",headers=origin,json={"action":"import","confirmed":True}).json()=={"id":42}
        assert client.post(base+"/upload",content=b"reader").status_code==403
        assert client.post(base+"/upload",headers=origin,content=b"reader").json()=={"size_bytes":6}
        assert client.post(base+"/upload",headers=origin,content=b"").status_code==400
        assert client.get(base+"/download").content==b"reader"
        assert client.post(base+"/clear/invalid",headers=origin,json={}).status_code==400
        assert client.post(base+"/clear/import",headers=origin,json={}).json()=={"ok":True}
        assert seen==[("/portable-reader",None),("/portable-reader/jobs",{"action":"import","confirmed":True}),("/portable-reader/clear/import",{})]
