"""Marketplace data-only client and offline cache regression tests."""
import copy
import json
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
            return json.dumps({"ref":"refs/heads/main","object":{"type":"commit","sha":COMMIT}}).encode()
        return m.canonical(INITIAL)
    monkeypatch.setattr(m,"fetch",fetch)
    assert m.retrieve() == (COMMIT, INITIAL)
    assert calls == [(m.REF_URL,16384),(m.RAW_BASE+COMMIT+"/catalog/index.json",m.MAX_BYTES)]

@pytest.mark.parametrize("bad", ["HEAD","a"*39,"../main","https://example.invalid"])
def test_bad_ref_never_fetches_index(monkeypatch,bad):
    calls=[]
    def fetch(url,limit):
        calls.append(url)
        return json.dumps({"ref":"refs/heads/main","object":{"type":"commit","sha":bad}}).encode()
    monkeypatch.setattr(m,"fetch",fetch)
    with pytest.raises(ValueError): m.retrieve()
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
