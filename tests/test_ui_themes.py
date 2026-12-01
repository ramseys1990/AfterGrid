"""Pure validation, storage and stylesheet tests for declarative themes."""
import copy
import json
import sqlite3
import shutil
from pathlib import Path

import pytest
from core import ui_themes as t

TEMPLATES=json.loads((Path(__file__).resolve().parents[1]/"core/theme-templates.json").read_text())

def test_templates_and_safe_css():
    for name,p in TEMPLATES.items():
        assert t.parse(json.dumps(p).encode()) == p
        css=t.stylesheet([p])
        assert css.count("color-scheme:")==2
        assert "url(" not in css and "@import" not in css
        assert p["theme"]["id"]=="local."+name+"-copy"

@pytest.mark.parametrize("change",[
    lambda p:p.update(schema_version=True),
    lambda p:p.update(theme_api=2),
    lambda p:p.update(extra="anything"),
    lambda p:p["theme"].update(id="overwatch"),
    lambda p:p["theme"].update(id="local.x;{}"),
    lambda p:p["theme"].update(radius=True),
    lambda p:p["theme"].update(radius=17),
    lambda p:p["theme"]["dark"].update(bg="url(https://invalid)"),
    lambda p:p["theme"]["light"].update(text=p["theme"]["light"]["bg"]),
    lambda p:p["theme"]["dark"].update(unknown="#000000"),
    lambda p:p["theme"].update(name="bad\x00name"),
])
def test_reject_invalid(change):
    p=copy.deepcopy(TEMPLATES["overwatch"])
    change(p)
    with pytest.raises(ValueError): t.parse(json.dumps(p).encode())

def test_bounded_input():
    for raw in (b" "*16385,b'{"a":1,"a":2}',b"\xff",b"["*2000):
        with pytest.raises(ValueError):t.parse(raw)

def test_corrupt_storage_and_default_fallback(tmp_path):
    path=tmp_path/"core.sqlite3"
    with sqlite3.connect(path) as con:
        con.row_factory=sqlite3.Row
        con.executescript("CREATE TABLE ui_themes(id TEXT PRIMARY KEY,package TEXT);CREATE TABLE ui_appearance(id INTEGER PRIMARY KEY,theme TEXT);")
        p=TEMPLATES["overwatch"]
        ident=p["theme"]["id"]
        con.execute("INSERT INTO ui_themes VALUES (?,?)",(ident,json.dumps(p)))
        con.execute("INSERT INTO ui_themes VALUES (?,?)",("local.bad","{}"))
        con.execute("INSERT INTO ui_appearance VALUES (1,?)",(ident,))
        assert t.packages(con)==[p]
        assert t.default_theme(con,t.packages(con))==ident
        con.execute("DELETE FROM ui_themes WHERE id=?",(ident,))
        assert t.default_theme(con,t.packages(con))=="overwatch"


def test_admin_theme_lifecycle_and_core_export(tmp_path):
    from fastapi.testclient import TestClient
    from core.app import create_app
    from core.backup_export import export_database, clear_export
    origin={"Origin":"http://testserver"}
    creds={"username":"admin","password":"disposable test password"}
    (tmp_path/"setup-token").write_text("test-token")
    pkg=copy.deepcopy(TEMPLATES["outpost"])
    ident=pkg["theme"]["id"]
    with TestClient(create_app(tmp_path)) as client:
        assert client.get("/api/themes").json()=={"packages":[],"default":"overwatch"}
        assert client.post("/api/admin/themes/import",json=pkg,headers=origin).status_code==401
        assert client.post("/api/setup",json={**creds,"token":"test-token","server_name":"Test"},headers=origin).status_code==201
        assert client.post("/api/admin/themes/import",json=pkg).status_code==403
        assert client.post("/api/admin/themes/import",content=b" "*16385,headers=origin).status_code==413
        assert client.post("/api/admin/themes/import",json=pkg,headers=origin).status_code==201
        assert client.post("/api/admin/themes/import",json=pkg,headers=origin).status_code==409
        assert client.post("/api/admin/themes/default",json={"theme":ident},headers=origin).status_code==200
        assert client.get("/api/themes").json()=={"packages":[pkg],"default":ident}
        css=client.get("/custom-themes.css")
        assert css.status_code==200 and css.headers["content-type"].startswith("text/css")
        assert css.text==t.stylesheet([pkg])
        assert client.post("/api/admin/themes/remove",json={"theme":"overwatch"},headers=origin).status_code==400
        assert client.post("/api/logout",json={},headers=origin).status_code==200
        assert client.get("/api/themes").json()["default"]==ident
    exported=export_database(tmp_path,1)
    with sqlite3.connect(exported/"core.sqlite3") as con:
        con.row_factory=sqlite3.Row
        assert t.packages(con)==[pkg]
        assert t.default_theme(con,[pkg])==ident
        assert con.execute("SELECT COUNT(*) FROM sessions").fetchone()[0]==0
    restored=tmp_path/"restored"
    restored.mkdir()
    shutil.copyfile(exported/"core.sqlite3",restored/"core.sqlite3")
    with TestClient(create_app(restored)) as client:
        assert client.get("/api/themes").json()=={"packages":[pkg],"default":ident}
        assert client.get("/custom-themes.css").text==t.stylesheet([pkg])
        assert client.post("/api/login",json=creds,headers=origin).status_code==200
    clear_export(tmp_path,1)
    with TestClient(create_app(tmp_path)) as client:
        assert client.get("/api/themes").json()=={"packages":[pkg],"default":ident}
        assert client.post("/api/login",json=creds,headers=origin).status_code==200
        assert client.post("/api/admin/themes/remove",json={"theme":ident},headers=origin).status_code==200
        assert client.get("/api/themes").json()=={"packages":[],"default":"overwatch"}


def test_studio_validation_has_no_side_effects(tmp_path):
    from fastapi.testclient import TestClient
    from core.app import create_app
    origin={"Origin":"http://testserver"}
    (tmp_path/"setup-token").write_text("token")
    package=copy.deepcopy(TEMPLATES["overwatch"])
    package["theme"]["id"]="local.studio-test"
    path="/api/admin/themes/validate"
    with TestClient(create_app(tmp_path)) as client:
        assert client.post(path,json=package,headers=origin).status_code==401
        assert client.post("/api/setup",json={"username":"admin","password":"disposable test password","token":"token","server_name":"Test"},headers=origin).status_code==201
        assert client.post(path,json=package).status_code==403
        assert client.post(path,content=b" "*16385,headers=origin).status_code==413
        bad=copy.deepcopy(package)
        bad["theme"]["dark"]["text"]=bad["theme"]["dark"]["bg"]
        assert client.post(path,json=bad,headers=origin).status_code==400
        assert client.post(path,json=package,headers=origin).json()=={"valid":True,"id":"local.studio-test"}
        assert client.get("/api/themes").json()=={"packages":[],"default":"overwatch"}
        assert client.post("/api/admin/themes/import",json=package,headers=origin).status_code==201
        assert client.get("/api/themes").json()=={"packages":[package],"default":"overwatch"}
