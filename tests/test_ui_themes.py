"""Pure validation, storage and stylesheet tests for declarative themes."""
import copy
import json
import sqlite3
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
