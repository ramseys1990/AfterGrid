"""Marketplace download/install tests with fixture transport, no WAN."""
import copy
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from core.app import create_app
from core import marketplace as m

TEMPLATES = json.loads((Path(__file__).resolve().parents[1] / "core/theme-templates.json").read_text())
ORIGIN = {"Origin": "http://testserver"}
COMMIT = "a" * 40
IDENT = "community.example.expedition"

def package(release="1.0.0"):
    p = copy.deepcopy(TEMPLATES["outpost"])
    p["theme"]["id"] = IDENT
    p["version"] = release
    return p

def fixture(release="1.0.0", revision=1, previous=None):
    p = package(release)
    raw = json.dumps(p).encode()
    sha = m.digest(raw)
    manifest = {"schema_version": 1, "id": IDENT, "type": "theme", "version": release,
                "name": p["theme"]["name"], "description": "Fixture theme",
                "publisher": "Fixture", "license": p["license"], "source_url": "https://example.invalid/",
                "compatibility": {"theme_api": 1, "core_min": "0.8.0", "core_max_exclusive": "2.0.0"},
                "artifact": {"file": "theme.json", "size_bytes": len(raw), "sha256": sha}}
    manifest_hash = m.digest(m.canonical(manifest))
    history = copy.deepcopy(previous["catalog"]["history"]) if previous else []
    history.append({"id": IDENT, "version": release, "manifest_sha256": manifest_hash, "artifact_sha256": sha})
    catalog = {"schema_version": 1, "revision": revision, "generated_at": f"2026-11-{revision:02d}T00:00:00Z",
               "history": history, "packages": [{"manifest": manifest, "source_commit": COMMIT,
                  "manifest_sha256": manifest_hash, "target": "themes/"+sha+".json"}]}
    index = {"catalog": catalog, "advisory": {"schema_version": 1, "revision": revision,
             "catalog_sha256": m.digest(m.canonical(catalog)), "revoked": []}}
    return index, raw, {"id": IDENT, "version": release, "sha256": sha}

def transport(monkeypatch, index, raw):
    monkeypatch.setattr(m, "retrieve", lambda: (COMMIT, index))
    expected = RAW_URL(index)
    def fetch(url, limit):
        assert url == expected
        assert limit == len(raw)
        return raw
    monkeypatch.setattr(m, "fetch", fetch)

def RAW_URL(index):
    return m.RAW_BASE + COMMIT + "/catalog/" + index["catalog"]["packages"][0]["target"]

def login(client, tmp_path):
    assert client.post("/api/setup", json={"username":"admin","password":"disposable test password",
        "token":"token","server_name":"Test"},headers=ORIGIN).status_code == 201

def test_install_update_select_remove_and_preserve_local(tmp_path, monkeypatch):
    (tmp_path/"setup-token").write_text("token")
    first,raw,selection = fixture()
    transport(monkeypatch,first,raw)
    endpoint = "/api/admin/marketplace/themes/install"
    with TestClient(create_app(tmp_path)) as c:
        assert c.post(endpoint,json=selection,headers=ORIGIN).status_code == 401
        login(c,tmp_path)
        assert c.post(endpoint,json=selection).status_code == 403
        assert c.post(endpoint,json=selection,headers=ORIGIN).status_code == 201
        assert c.get("/api/themes").json()["packages"] == [package()]
        assert c.post(endpoint,json=selection,headers=ORIGIN).status_code == 409
        assert c.post("/api/admin/themes/default",json={"theme":IDENT},headers=ORIGIN).status_code == 200
        second,raw2,selection2 = fixture("1.1.0",2,first)
        transport(monkeypatch,second,raw2)
        response=c.post(endpoint,json=selection2,headers=ORIGIN)
        assert response.status_code == 201
        assert response.json()["updated"] is True
        assert c.get("/api/themes").json() == {"packages":[package("1.1.0")],"default":IDENT}
        assert c.post("/api/admin/themes/remove",json={"theme":IDENT},headers=ORIGIN).status_code == 200
        assert c.get("/api/themes").json()["default"] == "overwatch"
        assert c.post("/api/admin/themes/import",json=package(),headers=ORIGIN).status_code == 201
        assert c.post(endpoint,json=selection2,headers=ORIGIN).status_code == 409
        assert c.get("/api/themes").json()["packages"] == [package()]

def test_changed_selection_and_incompatible():
    index,raw,s = fixture()
    with pytest.raises(m.SelectionChanged):
        m.select_theme(index,IDENT,"1.0.0","b"*64,"0.8.26-dev")
    with pytest.raises(m.SelectionChanged):
        m.select_theme(index,IDENT,"1.0.0",s["sha256"],"2.0.0")
    with pytest.raises(m.SelectionChanged):
        m.select_theme(index,IDENT,"9.0.0",s["sha256"],"0.8.26-dev")

def test_bad_artifact_and_offline_preserve_installed(tmp_path,monkeypatch):
    (tmp_path/"setup-token").write_text("token")
    index,raw,selection=fixture()
    transport(monkeypatch,index,raw)
    endpoint="/api/admin/marketplace/themes/install"
    with TestClient(create_app(tmp_path)) as c:
        login(c,tmp_path)
        monkeypatch.setattr(m,"fetch",lambda *args: b"x"+raw[1:])
        assert c.post(endpoint,json=selection,headers=ORIGIN).status_code == 502
        assert c.get("/api/themes").json()["packages"] == []
        transport(monkeypatch,index,raw)
        assert c.post(endpoint,json=selection,headers=ORIGIN).status_code == 201
        def offline(): raise OSError("offline")
        monkeypatch.setattr(m,"retrieve",offline)
        assert c.post(endpoint,json=selection,headers=ORIGIN).status_code == 502
        assert c.get("/api/themes").json()["packages"] == [package()]


def test_preview_is_verified_and_read_only(tmp_path,monkeypatch):
    (tmp_path/"setup-token").write_text("token")
    index,raw,selection=fixture()
    transport(monkeypatch,index,raw)
    endpoint="/api/admin/marketplace/themes/preview"
    with TestClient(create_app(tmp_path)) as c:
        assert c.post(endpoint,json=selection,headers=ORIGIN).status_code == 401
        login(c,tmp_path)
        assert c.post(endpoint,json=selection).status_code == 403
        assert c.get("/api/admin/marketplace").json()["status"] == "empty"
        response=c.post(endpoint,json=selection,headers=ORIGIN)
        assert response.status_code == 200
        assert response.json() == {"theme":package()["theme"],"version":"1.0.0"}
        assert c.get("/api/themes").json() == {"packages":[],"default":"overwatch"}
        assert c.get("/api/admin/marketplace").json()["status"] == "empty"
        assert c.post(endpoint,json={**selection,"sha256":"b"*64},headers=ORIGIN).status_code == 409
        monkeypatch.setattr(m,"fetch",lambda *args: b"x"+raw[1:])
        assert c.post(endpoint,json=selection,headers=ORIGIN).status_code == 502
        assert c.get("/api/themes").json()["packages"] == []
    monkeypatch.setenv("AFTERGRID_RECOVERY_OFFLINE","1")
    with TestClient(create_app(tmp_path)) as c:
        assert c.post("/api/login",json={"username":"admin","password":"disposable test password"},headers=ORIGIN).status_code == 200
        assert c.post(endpoint,json=selection,headers=ORIGIN).status_code == 409
