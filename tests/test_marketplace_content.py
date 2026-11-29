"""Content catalog tests with no WAN; core uses identical publisher validator."""
import copy
import json
import pytest
from fastapi.testclient import TestClient
from core.app import create_app
from core import marketplace as m, content_index as c, marketplace_content as mc

COMMIT="a"*40
ORIGIN={"Origin":"http://testserver"}
CREDS={"username":"admin","password":"disposable test password"}
PATH="/api/admin/marketplace/content"

def index(revision=1, previous=None, listed=True):
    manifest={"schema_version":1,"id":"community.fixture.content","type":"content","version":"1.0.0",
        "name":"Fixture only","description":"Synthetic metadata","publisher":"Fixture","license":"CC-BY-SA-4.0",
        "source_url":"https://example.invalid/source","category":"knowledge","attribution":"Fixture attribution",
        "region":"Global","languages":["eng"],"compatibility":{"content_api":1,"core_min":"0.8.26","core_max_exclusive":"1.2.0"},
        "acquisition":{"kind":"kiwix-zim","mode":"exact","module":"kiwix","key":"/zim/wikipedia/fixture.zim",
                       "size_bytes":3,"sha256":"a"*64,"upstream_date":"2026-01-01"}}
    sha=c.digest(c.canonical(manifest))
    history=copy.deepcopy(previous["catalog"]["history"]) if previous else []
    if listed and not history:history.append({"id":manifest["id"],"version":manifest["version"],"manifest_sha256":sha})
    packages=[{"manifest":manifest,"manifest_sha256":sha,"source_commit":COMMIT}] if listed else []
    return c.envelope({"schema_version":1,"revision":revision,"generated_at":f"2026-01-{revision:02}T00:00:00Z",
                       "packages":packages,"history":history},[])

def test_content_cache_and_recovery(tmp_path,monkeypatch):
    (tmp_path/"setup-token").write_text("token")
    calls=[]
    active={"commit":COMMIT,"index":index(),"offline":False}
    def fetch(url,limit):
        calls.append(url)
        if active["offline"]:raise OSError("offline")
        if url==m.REF_URL:
            return json.dumps({"ref":"refs/heads/main","object":{"sha":active["commit"],"type":"commit"}}).encode()
        assert url==m.RAW_BASE+active["commit"]+"/content-catalog/index.json"
        return c.canonical(active["index"])
    monkeypatch.setattr(m,"fetch",fetch)
    with TestClient(create_app(tmp_path)) as client:
        assert client.get(PATH).status_code==401
        assert client.post(PATH+"/refresh",headers=ORIGIN).status_code==401
        assert client.post("/api/setup",json={**CREDS,"token":"token","server_name":"Test"},headers=ORIGIN).status_code==201
        assert client.get(PATH).json()["status"]=="empty"
        assert calls==[]
        assert client.post(PATH+"/refresh").status_code==403
        saved=client.post(PATH+"/refresh",headers=ORIGIN).json()["cached"]
        assert saved["index"]==active["index"]
        assert calls==[m.REF_URL,m.RAW_BASE+COMMIT+"/content-catalog/index.json"]
        assert client.post(PATH+"/refresh",headers=ORIGIN).status_code==200
        assert calls[-1]==m.REF_URL and len(calls)==3
        active["commit"]="b"*40
        active["index"]=index(2,previous=saved["index"],listed=False)
        saved=client.post(PATH+"/refresh",headers=ORIGIN).json()["cached"]
        assert saved["index"]["catalog"]["revision"]==2
        active["commit"]="c"*40
        active["index"]=index()
        assert client.post(PATH+"/refresh",headers=ORIGIN).status_code==502
        active["offline"]=True
        assert client.post(PATH+"/refresh",headers=ORIGIN).status_code==502
        assert client.get(PATH).json()["cached"]==saved
        assert client.get("/api/admin/marketplace").json()["status"]=="empty"
    monkeypatch.setenv("AFTERGRID_RECOVERY_OFFLINE","1")
    with TestClient(create_app(tmp_path)) as client:
        assert client.post("/api/login",json=CREDS,headers=ORIGIN).status_code==200
        before=len(calls)
        assert client.get(PATH).json()["cached"]==saved
        assert client.get(PATH).json()["refresh_allowed"] is False
        assert client.post(PATH+"/refresh",headers=ORIGIN).status_code==409
        assert len(calls)==before

def test_exact_selection_and_compatibility():
    data=index()
    row=data["catalog"]["packages"][0]
    manifest=row["manifest"]
    args=manifest["id"],manifest["version"],row["manifest_sha256"]
    assert mc.select(data,*args,"0.8.26-dev")==row
    with pytest.raises(m.SelectionChanged):mc.select(data,*args,"2.0.0")
    with pytest.raises(m.SelectionChanged):mc.select(data,*args[:2],"b"*64,"0.8.26-dev")
    with pytest.raises(m.SelectionChanged):mc.select(index(2,previous=data,listed=False),*args,"0.8.26-dev")


def test_acquire_requires_current_listing_module_and_official_identity(tmp_path,monkeypatch):
    import importlib
    app_module=importlib.import_module("core.app")
    from core.downloads import Downloads
    (tmp_path/"setup-token").write_text("token")
    first=index()
    row=first["catalog"]["packages"][0]
    manifest=row["manifest"]
    acquisition=manifest["acquisition"]
    expected=(acquisition["size_bytes"],acquisition["sha256"])
    payload={"id":manifest["id"],"version":manifest["version"],"sha256":row["manifest_sha256"],"confirmed":True}
    active={"commit":COMMIT,"index":first,"running":False,"metadata":expected}
    calls=[]
    def retrieve(previous=None,commit=None):return active["commit"],active["index"]
    monkeypatch.setattr(mc,"retrieve",retrieve)
    monkeypatch.setattr(app_module,"call",lambda path:(200,[{"id":"kiwix","status":"running" if active["running"] else "not installed"}]) if path=="/modules" else (200,[]))
    monkeypatch.setattr(app_module,"zim_metadata",lambda key:active["metadata"])
    monkeypatch.setattr(Downloads,"enqueue",lambda self,key,*,expected=None:calls.append((key,expected)))
    with TestClient(create_app(tmp_path)) as client:
        assert client.post(PATH+"/acquire",json=payload,headers=ORIGIN).status_code==401
        assert client.post("/api/setup",json={**CREDS,"token":"token","server_name":"Test"},headers=ORIGIN).status_code==201
        assert client.post(PATH+"/acquire",json=payload).status_code==403
        assert client.post(PATH+"/acquire",json={**payload,"confirmed":False},headers=ORIGIN).status_code==400
        assert client.post(PATH+"/acquire",json=payload,headers=ORIGIN).status_code==409
        active["running"]=True
        assert client.post(PATH+"/acquire",json={**payload,"sha256":"b"*64},headers=ORIGIN).status_code==409
        active["metadata"]=(4,expected[1])
        assert client.post(PATH+"/acquire",json=payload,headers=ORIGIN).status_code==409
        active["metadata"]=(3,"b"*64)
        assert client.post(PATH+"/acquire",json=payload,headers=ORIGIN).status_code==409
        assert calls==[]
        active["metadata"]=expected
        response=client.post(PATH+"/acquire",json=payload,headers=ORIGIN)
        assert response.status_code==202,response.text
        assert calls==[(acquisition["key"],expected)]
        active["commit"]="b"*40
        active["index"]=index(2,previous=first,listed=False)
        assert client.post(PATH+"/acquire",json=payload,headers=ORIGIN).status_code==409
        assert len(calls)==1
    monkeypatch.setenv("AFTERGRID_RECOVERY_OFFLINE","1")
    with TestClient(create_app(tmp_path)) as client:
        assert client.post("/api/login",json=CREDS,headers=ORIGIN).status_code==200
        assert client.post(PATH+"/acquire",json=payload,headers=ORIGIN).status_code==409
        assert len(calls)==1
