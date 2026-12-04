"""Marketplace data-only client and offline cache regression tests."""
import copy
import json
from marketplace_ref_fixture import advertisement, packet
import sqlite3
import shutil
from pathlib import Path

import pytest
from core import marketplace as m

# Exact initial public index, pinned as a local fixture; tests never need WAN.
INITIAL = json.loads("{\"advisory\":{\"catalog_sha256\":\"71b7dd8ddf1da286d90a8531a4729463339646ba0c9dc009c9a480fd6d0caa2f\",\"revision\":1,\"revoked\":[],\"schema_version\":1},\"catalog\":{\"generated_at\":\"2026-11-29T00:00:00Z\",\"history\":[],\"packages\":[],\"revision\":1,\"schema_version\":1}}\n")
COMMIT = "a" * 40
ORIGIN = {"Origin": "http://testserver"}

def revision(n=2):
    index = copy.deepcopy(INITIAL)
    c = index["catalog"]
    c.update(revision=n, generated_at=f"2026-12-{n:02}T00:00:00Z")
    index["advisory"].update(revision=n, catalog_sha256=m.digest(m.canonical(c)))
    return index

def listed():
    index = revision()
    manifest = {"schema_version": 1, "id": "community.example.test", "type": "theme",
                "version": "1.0.0", "name": "Test", "description": "Test",
                "publisher": "Test", "license": "MIT", "source_url": "https://example.invalid/",
                "compatibility": {"theme_api": 1, "core_min": "1.1.0", "core_max_exclusive": "1.2.0"},
                "artifact": {"file": "theme.json", "size_bytes": 1, "sha256": "b"*64}}
    index["catalog"]["packages"] = [{"manifest": manifest, "source_commit": COMMIT,
                                    "manifest_sha256": "c"*64, "target": "themes/"+"b"*64+".json"}]
    index["catalog"]["history"] = [{"id": manifest["id"], "version": manifest["version"],
                                   "manifest_sha256": "c"*64, "artifact_sha256": "b"*64}]
    index["advisory"]["catalog_sha256"] = m.digest(m.canonical(index["catalog"]))
    return index

def test_commit_pinned_retrieval(monkeypatch):
    calls = []
    def fetch(url, limit):
        calls.append((url,limit))
        if len(calls)==1:
            return advertisement(COMMIT)
        return m.canonical(INITIAL)
    monkeypatch.setattr(m,"fetch",fetch)
    assert m.retrieve() == (COMMIT, INITIAL)
    assert calls == [(m.REF_URL,m.MAX_BYTES),(m.RAW_BASE+COMMIT+"/catalog/index.json",m.MAX_BYTES)]

@pytest.mark.parametrize("bad", ["HEAD","a"*39,"../main","https://example.invalid"])
def test_bad_ref_never_fetches_index(monkeypatch,bad):
    calls=[]
    def fetch(url,limit):
        calls.append(url)
        return advertisement(bad)
    monkeypatch.setattr(m,"fetch",fetch)
    with pytest.raises(ValueError): m.retrieve()
    assert calls==[m.REF_URL]

def test_public_ref_accepts_only_exact_main():
    assert m.parse_branch_ref(advertisement("b"*40,"HEAD",(
        b"a"*40+b" refs/heads/main\n",
        b"c"*40+b" refs/heads/main-old\n",
        b"d"*40+b" refs/tags/v1.0.0^{}\n",
    )))==COMMIT

@pytest.mark.parametrize("raw",[
    b"",
    b"not a git advertisement",
    advertisement(COMMIT,"HEAD"),
    advertisement(COMMIT,"refs/heads/main-old"),
    advertisement("0"*40),
    advertisement(COMMIT,extra=(b"b"*40+b" refs/heads/main\n",)),
    advertisement(COMMIT)[:-1],
    advertisement(COMMIT)+b"garbage",
    advertisement(COMMIT).replace(b"git-upload-pack",b"git-receive-pack"),
    advertisement(COMMIT,extra=(b"malformed record\n",)),
    advertisement(COMMIT,extra=(b"b"*40+b" refs/tags/foo\0extra\n",)),
    b" "* (m.MAX_BYTES+1),
])
def test_malformed_ref_never_fetches_index(monkeypatch,raw):
    calls=[]
    def fetch(url,limit):
        calls.append(url)
        return raw
    monkeypatch.setattr(m,"fetch",fetch)
    with pytest.raises(ValueError):
        m.retrieve()
    assert calls==[m.REF_URL]

@pytest.mark.parametrize("raw",[b'{"a":1,"a":2}',b" "*1048577,b"\xff",b"["*2000])
def test_bounded_json(raw):
    with pytest.raises(ValueError): m.parse(raw)

def test_redirect_refused():
    with pytest.raises(ValueError): m.NoRedirect().redirect_request(None,None,None,None,None)

@pytest.mark.parametrize("change",[
    lambda p:p["catalog"]["packages"][0]["manifest"].update(type="module"),
    lambda p:p["catalog"]["packages"][0].update(target="../theme.json"),
    lambda p:p["catalog"]["packages"][0]["manifest"]["artifact"].update(size_bytes=True),
    lambda p:p["catalog"]["packages"][0]["manifest"].update(name="<"+"x"*60),
    lambda p:p["catalog"]["history"].clear(),
    lambda p:p["catalog"]["packages"].append(p["catalog"]["packages"][0]),
])
def test_bad_package(change):
    p=listed()
    assert m.validate(p)==p
    change(p)
    p["advisory"]["catalog_sha256"]=m.digest(m.canonical(p["catalog"]))
    with pytest.raises(ValueError): m.validate(p)

def test_revision_and_history():
    one=INITIAL
    two=listed()
    m.transition(one,two)
    m.transition(two,two)
    with pytest.raises(ValueError): m.transition(two,one)
    changed=copy.deepcopy(two)
    changed["catalog"]["generated_at"]="2026-12-04T00:00:00Z"
    changed["advisory"]["catalog_sha256"]=m.digest(m.canonical(changed["catalog"]))
    with pytest.raises(ValueError):m.transition(two,changed)
    with pytest.raises(ValueError):m.transition(two,revision(3))
    three=copy.deepcopy(two)
    three["catalog"].update(revision=3,generated_at="2026-12-03T00:00:00Z",packages=[])
    three["advisory"].update(revision=3,catalog_sha256=m.digest(m.canonical(three["catalog"])),
        revoked=[{"id":"community.example.test","version":"1.0.0","artifact_sha256":"b"*64,"reason":"Fixture"}])
    m.transition(two,three)
    four=copy.deepcopy(three)
    four["catalog"].update(revision=4,generated_at="2026-12-04T00:00:00Z")
    four["advisory"].update(revision=4,catalog_sha256=m.digest(m.canonical(four["catalog"])),revoked=[])
    with pytest.raises(ValueError):m.transition(three,four)

def test_admin_refresh_cache_and_recovery(tmp_path,monkeypatch):
    from fastapi.testclient import TestClient
    from core.app import create_app
    from core.backup_export import export_database, clear_export
    creds={"username":"admin","password":"disposable test password"}
    (tmp_path/"setup-token").write_text("token")
    calls=[]
    def retrieve():
        calls.append(1)
        return COMMIT,listed()
    monkeypatch.setattr(m,"retrieve",retrieve)
    with TestClient(create_app(tmp_path)) as c:
        assert c.get("/api/admin/marketplace").status_code==401
        assert c.post("/api/admin/marketplace/refresh",headers=ORIGIN).status_code==401
        assert c.post("/api/setup",json={**creds,"token":"token","server_name":"Test"},headers=ORIGIN).status_code==201
        assert c.get("/api/admin/marketplace").json()["status"]=="empty"
        assert c.post("/api/admin/marketplace/refresh").status_code==403
        assert calls==[]
        good=c.post("/api/admin/marketplace/refresh",headers=ORIGIN)
        assert good.status_code==200
        cached=good.json()["cached"]
        assert cached["commit"]==COMMIT and cached["index"]==listed()
        def offline(): raise OSError("offline")
        monkeypatch.setattr(m,"retrieve",offline)
        assert c.post("/api/admin/marketplace/refresh",headers=ORIGIN).status_code==502
        assert c.get("/api/admin/marketplace").json()["cached"]==cached
        monkeypatch.setattr(m,"retrieve",lambda:(COMMIT,INITIAL))
        assert c.post("/api/admin/marketplace/refresh",headers=ORIGIN).status_code==502
        assert c.get("/api/admin/marketplace").json()["cached"]==cached
    exported=export_database(tmp_path,1)
    restored=tmp_path/"restored"
    restored.mkdir()
    shutil.copyfile(exported/"core.sqlite3",restored/"core.sqlite3")
    clear_export(tmp_path,1)
    monkeypatch.setenv("AFTERGRID_RECOVERY_OFFLINE","1")
    monkeypatch.setattr(m,"retrieve",offline)
    with TestClient(create_app(restored)) as c:
        assert c.post("/api/login",json=creds,headers=ORIGIN).status_code==200
        state=c.get("/api/admin/marketplace").json()
        assert state["cached"]==cached and state["refresh_allowed"] is False
        assert c.post("/api/admin/marketplace/refresh",headers=ORIGIN).status_code==409


def test_optional_refresh_daily_commit_condition_and_retry(tmp_path,monkeypatch):
    from contextlib import contextmanager
    from datetime import datetime, timezone, timedelta
    @contextmanager
    def db():
        con=sqlite3.connect(tmp_path/"policy.sqlite")
        try:
            with con: yield con
        finally: con.close()
    now=datetime(2026,11,29,tzinfo=timezone.utc)
    with db() as con:
        con.execute("CREATE TABLE marketplace_refresh_policy(id INTEGER PRIMARY KEY,enabled INTEGER,next_at TEXT)")
        con.execute("CREATE TABLE marketplace_cache(id INTEGER PRIMARY KEY,commit_sha TEXT,refreshed_at TEXT,index_json TEXT)")
        m.store(con,COMMIT,INITIAL)
        assert m.refresh_policy(con)=={"enabled":False,"next_at":None}
    calls=[]
    active={"sha":COMMIT,"fail":False}
    def fetch(url,limit):
        calls.append(url)
        if active["fail"]:raise OSError("offline")
        if url==m.REF_URL:
            return advertisement(active["sha"])
        assert url==m.RAW_BASE+active["sha"]+"/catalog/index.json"
        return m.canonical(listed())
    monkeypatch.setattr(m,"fetch",fetch)
    assert not m.scheduled_refresh(db,now)
    assert calls==[]
    with db() as con:
        assert m.configure_refresh(con,True,now)["next_at"]=="2026-11-30T00:00:00Z"
    assert not m.scheduled_refresh(db,now)
    assert calls==[]
    due=now+timedelta(days=1)
    assert m.scheduled_refresh(db,due)
    assert calls==[m.REF_URL]
    active["sha"]="b"*40
    due+=timedelta(days=1)
    assert m.scheduled_refresh(db,due)
    assert calls[-2:]==[m.REF_URL,m.RAW_BASE+"b"*40+"/catalog/index.json"]
    with db() as con:
        saved=m.cached(con)
        assert saved["index"]==listed()
    active["fail"]=True
    due+=timedelta(days=1)
    assert not m.scheduled_refresh(db,due)
    count=len(calls)
    assert not m.scheduled_refresh(db,due+timedelta(minutes=59))
    assert len(calls)==count
    with db() as con:
        assert m.cached(con)==saved
        assert m.refresh_policy(con)["next_at"]==m.utc_text(due+timedelta(hours=1))
        m.configure_refresh(con,False,due)
    assert not m.scheduled_refresh(db,due+timedelta(days=5))
    assert len(calls)==count

def test_refresh_policy_admin_and_recovery(tmp_path,monkeypatch):
    from fastapi.testclient import TestClient
    from core.app import create_app
    creds={"username":"admin","password":"disposable test password"}
    (tmp_path/"setup-token").write_text("token")
    path="/api/admin/marketplace/refresh-policy"
    with TestClient(create_app(tmp_path)) as c:
        assert c.get(path).status_code==401
        assert c.post(path,json={"enabled":True},headers=ORIGIN).status_code==401
        assert c.post("/api/setup",json={**creds,"token":"token","server_name":"Test"},headers=ORIGIN).status_code==201
        assert c.get(path).json()=={"enabled":False,"next_at":None}
        assert c.post(path,json={"enabled":True}).status_code==403
        assert c.post(path,json={"enabled":"true"},headers=ORIGIN).status_code==422
        assert c.post(path,json={"enabled":True},headers=ORIGIN).json()["enabled"] is True
    monkeypatch.setenv("AFTERGRID_RECOVERY_OFFLINE","1")
    with TestClient(create_app(tmp_path)) as c:
        assert c.post("/api/login",json=creds,headers=ORIGIN).status_code==200
        assert c.get(path).json()["enabled"] is True
        assert c.post(path,json={"enabled":False},headers=ORIGIN).status_code==409
    monkeypatch.setenv("AFTERGRID_RECOVERY_OFFLINE","0")
    with TestClient(create_app(tmp_path)) as c:
        assert c.post("/api/login",json=creds,headers=ORIGIN).status_code==200
        assert c.post(path,json={"enabled":False},headers=ORIGIN).json()=={"enabled":False,"next_at":None}
