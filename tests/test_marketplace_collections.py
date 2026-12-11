import copy
import sqlite3
from contextlib import contextmanager

import pytest
from core import marketplace_collections as mc, marketplace as m
from test_collection_index import sample, envelope

@pytest.fixture
def database(tmp_path):
    @contextmanager
    def db():
        con=sqlite3.connect(tmp_path/"core.sqlite3")
        try:
            with con:yield con
        finally:con.close()
    with db() as con:
        for name in ("marketplace_cache","marketplace_content_cache","marketplace_collection_cache"):
            con.execute("CREATE TABLE "+name+" (id INTEGER PRIMARY KEY, commit_sha TEXT, refreshed_at TEXT, index_json TEXT)")
    return db

def test_same_commit_refresh_and_disconnected_review(database,sample,monkeypatch):
    collection,themes,content=sample
    index=envelope(collection)
    commit="c"*40
    values={"catalog/index.json":themes,"content-catalog/index.json":content,"collection-catalog/index.json":index}
    calls=[]
    monkeypatch.setattr(m,"resolve_commit",lambda:commit)
    def fetch(url,limit):
        calls.append(url)
        prefix=m.RAW_BASE+commit+"/"
        if url.endswith("/manifest.json"):
            return m.canonical(themes["catalog"]["packages"][0]["manifest"])
        assert url.startswith(prefix)
        return m.canonical(values[url.removeprefix(prefix)])
    monkeypatch.setattr(m,"fetch",fetch)
    mc.fresh_indexes(database)
    assert len(calls)==4
    mc.fresh_indexes(database)
    assert len(calls)==4
    def offline(*args):pytest.fail("Cached review must not contact WAN")
    monkeypatch.setattr(m,"fetch",offline)
    with database() as con:
        plan=mc.review(con,collection["id"],collection["version"],m.digest(m.canonical(collection)),"1.0.0",[])
        assert plan["transfer_bytes"]==26237130
        assert len(plan["fingerprint"])==64

def test_failed_refresh_preserves_all_prior_caches(database,sample,monkeypatch):
    collection,themes,content=sample
    index=envelope(collection)
    commit="c"*40
    monkeypatch.setattr(m,"resolve_commit",lambda:commit)
    values={"catalog/index.json":themes,"content-catalog/index.json":content,"collection-catalog/index.json":index}
    monkeypatch.setattr(m,"fetch",lambda url,limit:m.canonical(themes["catalog"]["packages"][0]["manifest"] if url.endswith("/manifest.json") else values[url.split(commit+"/")[1]]))
    mc.fresh_indexes(database)
    with database() as con:previous=mc.cached(con)
    commit="d"*40
    values["content-catalog/index.json"]={"invalid":True}
    with pytest.raises(ValueError):mc.fresh_indexes(database)
    with database() as con:
        assert mc.cached(con)==previous
        assert m.cached(con)["commit"]=="c"*40
        assert mc.mc.cached(con)["commit"]=="c"*40


def test_original_formatted_theme_source_verified(database,sample,monkeypatch):
    collection,themes,content=sample
    entry=themes["catalog"]["packages"][0]
    import json
    source=(json.dumps(entry["manifest"],indent=2)+"\n").encode()
    checksum=m.digest(source)
    entry["manifest_sha256"]=checksum
    themes["catalog"]["history"][0]["manifest_sha256"]=checksum
    themes["advisory"]["catalog_sha256"]=m.digest(m.canonical(themes["catalog"]))
    collection["items"][-1]["manifest_sha256"]=checksum
    index=envelope(collection)
    commit="c"*40
    monkeypatch.setattr(m,"resolve_commit",lambda:commit)
    values={"catalog/index.json":themes,"content-catalog/index.json":content,"collection-catalog/index.json":index}
    def fetch(url,limit):
        return source if url.endswith("/manifest.json") else m.canonical(values[url.split(commit+"/")[1]])
    monkeypatch.setattr(m,"fetch",fetch)
    mc.fresh_indexes(database)
    with database() as con:
        assert mc.review(con,collection["id"],collection["version"],m.digest(m.canonical(collection)),"1.0.0",["community.test.theme"])["transfer_bytes"]==26237730
    commit="d"*40
    source=b"{}"
    with pytest.raises(ValueError,match="Theme source"):
        mc.fresh_indexes(database)
    with database() as con:assert mc.cached(con)["commit"]=="c"*40


def test_collection_confirm_prerequisite_retry_and_offline(tmp_path,monkeypatch):
    import importlib
    from fastapi.testclient import TestClient
    from core.downloads import Downloads
    from core import downloads
    from collections import namedtuple
    # This checks offline review consistency, not fluctuations in runner disk usage.
    usage = namedtuple("Usage", "total used free")(64*1024**3, 16*1024**3, 48*1024**3)
    monkeypatch.setattr(downloads.shutil, "disk_usage", lambda path: usage)
    from test_collection_index import index_for, data_manifest, reference
    app=importlib.import_module("core.app")
    content_dir=tmp_path/"content";content_dir.mkdir()
    monkeypatch.setenv("AFTERGRID_KIWIX_CONTENT",str(content_dir))
    monkeypatch.setattr(Downloads,"loop",lambda self:None)
    (tmp_path/"setup-token").write_text("token")
    themes=index_for([],"theme")
    manifests=[data_manifest("knots","/zim/wikipedia/knots.zim",3,m.digest(b"abc")),
               data_manifest("climate","/zim/wikipedia/climate.zim",4,m.digest(b"defg"))]
    for item in manifests:item["compatibility"]["core_min"]="0.8.26"
    content=index_for(manifests,"content")
    collection={"schema_version":1,"type":"collection","id":"community.test.starter","version":"1.0.0","name":"Starter","description":"Fixture","publisher":"Test","license":"MIT",
                "compatibility":{"core_min":"0.8.26","core_max_exclusive":"2.1.0"},
                "items":[reference(e,True) for e in content["catalog"]["packages"]]}
    index=envelope(collection)
    commit="c"*40
    values={"catalog/index.json":themes,"content-catalog/index.json":content,"collection-catalog/index.json":index}
    online=True
    def resolve():
        if not online:raise OSError("offline")
        return commit
    monkeypatch.setattr(m,"resolve_commit",resolve)
    monkeypatch.setattr(m,"fetch",lambda url,limit:m.canonical(values[url.split(commit+"/")[1]]))
    status="not installed"
    jobs=[]
    def call(path,payload=None):
        if path=="/modules":return 200,[{"id":"kiwix","status":status,"dependencies":[]}]
        if path=="/jobs" and payload is None:return 200,jobs
        if path=="/jobs":
            jobs.append({"id":1,**payload,"state":"queued"});return 202,{"id":1}
        raise AssertionError(path)
    monkeypatch.setattr(app,"call",call)
    expected={x["acquisition"]["key"]:(x["acquisition"]["size_bytes"],x["acquisition"]["sha256"]) for x in manifests}
    monkeypatch.setattr(app,"zim_metadata",lambda key:expected[key])
    base="/api/admin/marketplace/collections"
    selection={"id":collection["id"],"version":"1.0.0","sha256":m.digest(m.canonical(collection))}
    headers={"Origin":"http://testserver"}
    def review(client):return client.get(base+"/review",params=selection).json()
    def submit(client,plan,**overrides):
        return client.post(base+"/install",headers=headers,json={**selection,"optional":[],"fingerprint":plan["fingerprint"],"confirmed":True,**overrides})
    with TestClient(app.create_app(tmp_path)) as client:
        assert client.get(base).status_code==401
        assert client.get(base+"/review",params=selection).status_code==401
        assert submit(client,{"fingerprint":"f"*64}).status_code==401
        assert client.post("/api/setup",headers=headers,json={"username":"admin","password":"disposable test password","token":"token","server_name":"Fixture"}).status_code==201
        assert client.post(base+"/refresh",headers=headers).status_code==200
        plan=review(client)
        assert plan["action"]=="install prerequisite" and plan["storage"]["new_transfer_bytes"]==7
        assert submit(client,plan,confirmed=False).status_code==400
        assert not jobs
        assert submit(client,plan).json()["phase"]=="prerequisite"
        assert len(jobs)==1
        assert submit(client,plan).status_code==409
        assert review(client)["action"] is None
        status="running";jobs[0]["state"]="succeeded"
        plan=review(client)
        assert plan["action"]=="install resources"
        assert submit(client,plan).json()["queued"]==list(expected)
        assert submit(client,plan).status_code==409
        manager=Downloads(tmp_path,content_dir)
        (content_dir/"knots.zim").write_bytes(b"abc")
        (content_dir/"library.xml").write_text('<library><book id="fixture" path="knots.zim"/></library>')
        manager.update(manifests[0]["acquisition"]["key"],"complete")
        manager.update(manifests[1]["acquisition"]["key"],"failed")
        (content_dir/"climate.zim.part").write_bytes(b"de")
        plan=review(client)
        assert plan["storage"]["new_transfer_bytes"]==2
        online=False
        assert review(client)==plan
        assert submit(client,plan).status_code==409
        online=True
        assert submit(client,plan).json()["queued"]==[manifests[1]["acquisition"]["key"]]
        assert (content_dir/"knots.zim").read_bytes()==b"abc"
        assert (content_dir/"climate.zim.part").read_bytes()==b"de"
        assert len(jobs)==1 and len(manager.list())==2


@pytest.mark.parametrize("error,kind,status",[
    (ValueError("private-response-body"),"validation",0),
    (OSError("private-local-path"),"io",0),
    (TimeoutError("private-host"),"timeout",0),
    (sqlite3.OperationalError("private-db-path"),"sqlite",0),
])
def test_refresh_diagnostic_is_bounded(database,monkeypatch,caplog,error,kind,status):
    def fail():
        raise error
    monkeypatch.setattr(m,"resolve_commit",fail)
    with pytest.raises(type(error)):
        mc.fresh_indexes(database)
    assert f"stage=branch reference kind={kind} http_status={status}" in caplog.text
    assert "private-" not in caplog.text
    with database() as con:
        assert mc.cached(con) is None


def test_refresh_http_diagnostic_does_not_log_url(database,monkeypatch,caplog):
    from urllib.error import HTTPError
    def fail():
        raise HTTPError("https://private-url.invalid/token",502,"private-body",{},None)
    monkeypatch.setattr(m,"resolve_commit",fail)
    with pytest.raises(HTTPError):
        mc.fresh_indexes(database)
    assert "stage=branch reference kind=http http_status=502" in caplog.text
    assert "private-" not in caplog.text
