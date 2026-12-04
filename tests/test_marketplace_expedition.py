"""Exercise exact staged Expedition bytes through the real core API.

Fixtures pinned to AfterGrid-Marketplace commit a625c3344789d775760357a93042b6baf3d99467.
Only outbound HTTP bytes are substituted; no public WAN or live LAN claim.
"""
import json
import importlib
import pytest
import shutil
import sqlite3

from fastapi.testclient import TestClient
from core.app import create_app
from core import marketplace as m, ui_themes
from core.backup_export import export_database, clear_export

PREVIOUS = "{\"advisory\":{\"catalog_sha256\":\"71b7dd8ddf1da286d90a8531a4729463339646ba0c9dc009c9a480fd6d0caa2f\",\"revision\":1,\"revoked\":[],\"schema_version\":1},\"catalog\":{\"generated_at\":\"2026-11-29T00:00:00Z\",\"history\":[],\"packages\":[],\"revision\":1,\"schema_version\":1}}\n".encode("utf-8")
INDEX = "{\"advisory\":{\"catalog_sha256\":\"cdc68a29bc3072c9eed014bdc0d3b6fa23cbc407bf5143cd19c39f4391cb8b20\",\"revision\":2,\"revoked\":[],\"schema_version\":1},\"catalog\":{\"generated_at\":\"2026-11-29T05:27:00Z\",\"history\":[{\"artifact_sha256\":\"d95c328c486eb83de34df2d8d0e636d51b0d25caa941a048fcbd712d30442092\",\"id\":\"community.aftergrid.expedition\",\"manifest_sha256\":\"4e595882b30696c08bb2a15e99ac54209208d60c78245c18078bffcf6462f207\",\"version\":\"1.0.0\"}],\"packages\":[{\"manifest\":{\"artifact\":{\"file\":\"theme.json\",\"sha256\":\"d95c328c486eb83de34df2d8d0e636d51b0d25caa941a048fcbd712d30442092\",\"size_bytes\":600},\"compatibility\":{\"core_max_exclusive\":\"1.2.0\",\"core_min\":\"0.8.26\",\"theme_api\":1},\"description\":\"Forest-inspired palettes with muted greens and high-contrast text.\",\"id\":\"community.aftergrid.expedition\",\"license\":\"MIT\",\"name\":\"Expedition\",\"publisher\":\"AfterGrid\",\"schema_version\":1,\"source_url\":\"https://github.com/ramseys1990/AfterGrid-Marketplace\",\"type\":\"theme\",\"version\":\"1.0.0\"},\"manifest_sha256\":\"4e595882b30696c08bb2a15e99ac54209208d60c78245c18078bffcf6462f207\",\"source_commit\":\"01f39ca829f5fc649111fa70cdee56cddfe27dd6\",\"target\":\"themes/d95c328c486eb83de34df2d8d0e636d51b0d25caa941a048fcbd712d30442092.json\"}],\"revision\":2,\"schema_version\":1}}\n".encode("utf-8")
THEME = "{\"schema_version\":1,\"theme_api\":1,\"version\":\"1.0.0\",\"author\":\"AfterGrid\",\"license\":\"MIT\",\"theme\":{\"id\":\"community.aftergrid.expedition\",\"name\":\"Expedition\",\"description\":\"Forest-inspired palettes with muted greens and high-contrast text.\",\"radius\":10,\"light\":{\"bg\":\"#E9EDE5\",\"panel\":\"#FAFCF7\",\"sidebar\":\"#DCE4D8\",\"text\":\"#203126\",\"muted\":\"#4C6250\",\"accent\":\"#365E38\",\"onAccent\":\"#FFFFFF\",\"border\":\"#859985\",\"hero\":\"#D1DFC8\"},\"dark\":{\"bg\":\"#101713\",\"panel\":\"#1C2820\",\"sidebar\":\"#151E18\",\"text\":\"#E3ECDD\",\"muted\":\"#A4B5A0\",\"accent\":\"#A1CE88\",\"onAccent\":\"#142014\",\"border\":\"#526752\",\"hero\":\"#233829\"}}}\n".encode("utf-8")
COMMIT = "a625c3344789d775760357a93042b6baf3d99467"
PREVIOUS_COMMIT = "01f39ca829f5fc649111fa70cdee56cddfe27dd6"
IDENT = "community.aftergrid.expedition"
ORIGIN = {"Origin": "http://testserver"}
CREDS = {"username": "admin", "password": "disposable test password"}

COMPAT_INDEX = "{\"advisory\":{\"catalog_sha256\":\"6ba96e978f501592d4d7b12a80bab7d2ff480259990ee9efa28972738084d99b\",\"revision\":4,\"revoked\":[],\"schema_version\":1},\"catalog\":{\"generated_at\":\"2026-12-04T11:24:00Z\",\"history\":[{\"artifact_sha256\":\"d95c328c486eb83de34df2d8d0e636d51b0d25caa941a048fcbd712d30442092\",\"id\":\"community.aftergrid.expedition\",\"manifest_sha256\":\"4e595882b30696c08bb2a15e99ac54209208d60c78245c18078bffcf6462f207\",\"version\":\"1.0.0\"},{\"artifact_sha256\":\"cfbe4ed96885129718fe3cca0ac50fd7caf8f44586e9160b4a55db517218176d\",\"id\":\"community.aftergrid.expedition\",\"manifest_sha256\":\"a3999e453391179e98607821480699042f78ace94829b613baa402f5975e680c\",\"version\":\"1.0.1\"},{\"artifact_sha256\":\"33902895e495d051fca82e6722cb5123e35932eb997c4adcce74dcb297ccbcd5\",\"id\":\"community.aftergrid.harbor\",\"manifest_sha256\":\"5d4e377e8f361e58cf61b14501c9c28b735efa142a500567b4abdbe4243ac5d2\",\"version\":\"1.0.0\"},{\"artifact_sha256\":\"1dc9957d1e4cef9147c02ba6b7bbf13b4d6ec44784681f2baa9e930ba8e61706\",\"id\":\"community.aftergrid.harbor\",\"manifest_sha256\":\"03779d58b028433a231fcfa87add871aa75fc1909ed2844b4c88da64136e7fc6\",\"version\":\"1.0.1\"}],\"packages\":[{\"manifest\":{\"artifact\":{\"file\":\"theme.json\",\"sha256\":\"cfbe4ed96885129718fe3cca0ac50fd7caf8f44586e9160b4a55db517218176d\",\"size_bytes\":600},\"compatibility\":{\"core_max_exclusive\":\"1.3.0\",\"core_min\":\"0.8.26\",\"theme_api\":1},\"description\":\"Forest-inspired palettes with muted greens and high-contrast text.\",\"id\":\"community.aftergrid.expedition\",\"license\":\"MIT\",\"name\":\"Expedition\",\"publisher\":\"AfterGrid\",\"schema_version\":1,\"source_url\":\"https://github.com/ramseys1990/AfterGrid-Marketplace\",\"type\":\"theme\",\"version\":\"1.0.1\"},\"manifest_sha256\":\"a3999e453391179e98607821480699042f78ace94829b613baa402f5975e680c\",\"source_commit\":\"fd5aa7d484c909117cf4d32bddf97e42e36f440c\",\"target\":\"themes/cfbe4ed96885129718fe3cca0ac50fd7caf8f44586e9160b4a55db517218176d.json\"},{\"manifest\":{\"artifact\":{\"file\":\"theme.json\",\"sha256\":\"1dc9957d1e4cef9147c02ba6b7bbf13b4d6ec44784681f2baa9e930ba8e61706\",\"size_bytes\":805},\"compatibility\":{\"core_max_exclusive\":\"1.3.0\",\"core_min\":\"0.8.26\",\"theme_api\":1},\"description\":\"Calm maritime teal palettes with clear, high-contrast surfaces.\",\"id\":\"community.aftergrid.harbor\",\"license\":\"MIT\",\"name\":\"Harbor\",\"publisher\":\"AfterGrid\",\"schema_version\":1,\"source_url\":\"https://github.com/ramseys1990/AfterGrid-Marketplace\",\"type\":\"theme\",\"version\":\"1.0.1\"},\"manifest_sha256\":\"03779d58b028433a231fcfa87add871aa75fc1909ed2844b4c88da64136e7fc6\",\"source_commit\":\"fd5aa7d484c909117cf4d32bddf97e42e36f440c\",\"target\":\"themes/1dc9957d1e4cef9147c02ba6b7bbf13b4d6ec44784681f2baa9e930ba8e61706.json\"}],\"revision\":4,\"schema_version\":1}}\n".encode("utf-8")
COMPAT_THEME = "{\"schema_version\":1,\"theme_api\":1,\"version\":\"1.0.1\",\"author\":\"AfterGrid\",\"license\":\"MIT\",\"theme\":{\"id\":\"community.aftergrid.expedition\",\"name\":\"Expedition\",\"description\":\"Forest-inspired palettes with muted greens and high-contrast text.\",\"radius\":10,\"light\":{\"bg\":\"#E9EDE5\",\"panel\":\"#FAFCF7\",\"sidebar\":\"#DCE4D8\",\"text\":\"#203126\",\"muted\":\"#4C6250\",\"accent\":\"#365E38\",\"onAccent\":\"#FFFFFF\",\"border\":\"#859985\",\"hero\":\"#D1DFC8\"},\"dark\":{\"bg\":\"#101713\",\"panel\":\"#1C2820\",\"sidebar\":\"#151E18\",\"text\":\"#E3ECDD\",\"muted\":\"#A4B5A0\",\"accent\":\"#A1CE88\",\"onAccent\":\"#142014\",\"border\":\"#526752\",\"hero\":\"#233829\"}}}\n".encode("utf-8")
COMPAT_COMMIT = "2d89cadaf2f2aa54ab964b4fbdbaf04331e490f8"

@pytest.mark.parametrize("version,core_version,index_bytes,theme_bytes,commit",[
    ("1.0.0","1.1.0",INDEX,THEME,COMMIT),
    ("1.0.1","1.2.0",COMPAT_INDEX,COMPAT_THEME,COMPAT_COMMIT),
])
def test_exact_expedition_release_and_disconnected_restore(tmp_path, monkeypatch,version,core_version,index_bytes,theme_bytes,commit):
    # Historical published bytes remain immutable and are tested at their supported core version.
    monkeypatch.setattr(importlib.import_module("core.app"),"APP_VERSION",core_version)
    index = m.validate(m.parse(index_bytes))
    entry = next(e for e in index["catalog"]["packages"] if e["manifest"]["id"]==IDENT)
    manifest = entry["manifest"]
    expected = ui_themes.parse(theme_bytes)
    assert manifest["id"] == IDENT
    assert len(theme_bytes) == manifest["artifact"]["size_bytes"]
    assert m.digest(theme_bytes) == manifest["artifact"]["sha256"]
    selection = {"id": IDENT, "version": manifest["version"], "sha256": m.digest(theme_bytes)}
    active = {"commit": PREVIOUS_COMMIT, "online": True}
    calls = []
    def transport(url, limit):
        calls.append(url)
        if not active["online"]:
            raise OSError("simulated WAN isolation")
        if url == m.REF_URL:
            data = json.dumps({"ref":"refs/heads/main","object":{"type":"commit","sha":active["commit"]}}).encode()
        elif url == m.RAW_BASE + PREVIOUS_COMMIT + "/catalog/index.json":
            data = PREVIOUS
        elif url == m.RAW_BASE + commit + "/catalog/index.json":
            data = index_bytes
        elif url == m.RAW_BASE + commit + "/catalog/" + entry["target"]:
            data = theme_bytes
        else:
            raise AssertionError("Unexpected outbound marketplace request: " + url)
        assert len(data) <= limit
        return data

    monkeypatch.setattr(m, "fetch", transport)
    (tmp_path / "setup-token").write_text("token")
    endpoint = "/api/admin/marketplace/themes/install"
    with TestClient(create_app(tmp_path)) as c:
        assert c.post("/api/setup", json={**CREDS,"token":"token","server_name":"Test"},headers=ORIGIN).status_code == 201
        assert c.get("/api/admin/marketplace").json()["status"] == "empty"
        assert calls == []
        first = c.post("/api/admin/marketplace/refresh",headers=ORIGIN)
        assert first.status_code == 200
        assert first.json()["cached"]["index"]["catalog"]["revision"] == 1
        assert first.json()["cached"]["index"]["catalog"]["packages"] == []
        active["commit"] = commit
        second = c.post("/api/admin/marketplace/refresh",headers=ORIGIN)
        assert second.status_code == 200
        assert second.json()["cached"]["index"] == index
        assert c.post(endpoint,json=selection,headers=ORIGIN).status_code == 201
        assert c.get("/api/themes").json()["packages"] == [expected]
        assert c.post("/api/admin/themes/default",json={"theme":IDENT},headers=ORIGIN).status_code == 200
        css = c.get("/custom-themes.css").text
        assert css == ui_themes.stylesheet([expected])
        assert "#A1CE88" in css and "#365E38" in css
        assert calls == [m.REF_URL, m.RAW_BASE + PREVIOUS_COMMIT + "/catalog/index.json",
                         m.REF_URL, m.RAW_BASE + commit + "/catalog/index.json",
                         m.REF_URL, m.RAW_BASE + commit + "/catalog/index.json",
                         m.RAW_BASE + commit + "/catalog/" + entry["target"]]
        active["online"] = False
        assert c.post("/api/admin/marketplace/refresh",headers=ORIGIN).status_code == 502
        assert c.post(endpoint,json=selection,headers=ORIGIN).status_code == 502
        assert c.get("/api/themes").json()["default"] == IDENT
        assert c.get("/api/admin/marketplace").json()["cached"]["index"] == index
    exported = export_database(tmp_path, 1)
    restored = tmp_path / "restored"
    restored.mkdir()
    shutil.copyfile(exported/"core.sqlite3",restored/"core.sqlite3")
    clear_export(tmp_path, 1)
    with sqlite3.connect(restored/"core.sqlite3") as con:
        receipt = con.execute("SELECT version,artifact_sha256,package_sha256,commit_sha FROM marketplace_theme_receipts WHERE id=?",(IDENT,)).fetchone()
        assert receipt == (version,m.digest(theme_bytes),m.digest(m.canonical(expected)),commit)
    before = list(calls)
    monkeypatch.setenv("AFTERGRID_RECOVERY_OFFLINE","1")
    with TestClient(create_app(restored)) as c:
        assert c.post("/api/login",json=CREDS,headers=ORIGIN).status_code == 200
        assert c.get("/api/themes").json() == {"packages":[expected],"default":IDENT}
        assert c.get("/custom-themes.css").text == css
        assert c.get("/api/admin/marketplace").json()["cached"]["index"] == index
        assert c.post("/api/admin/marketplace/refresh",headers=ORIGIN).status_code == 409
        assert c.post(endpoint,json=selection,headers=ORIGIN).status_code == 409
        assert calls == before
    monkeypatch.setenv("AFTERGRID_RECOVERY_OFFLINE","0")
    with TestClient(create_app(restored)) as c:
        assert c.post("/api/login",json=CREDS,headers=ORIGIN).status_code == 200
        assert c.post("/api/admin/themes/remove",json={"theme":IDENT},headers=ORIGIN).status_code == 200
        assert c.get("/api/themes").json() == {"packages":[],"default":"overwatch"}
        assert c.get("/custom-themes.css").text == ""
        assert calls == before
    with sqlite3.connect(restored/"core.sqlite3") as con:
        assert con.execute("SELECT COUNT(*) FROM marketplace_theme_receipts").fetchone()[0] == 0
