import copy
import json
import sqlite3
from pathlib import Path
import pytest
from core import portable_local as local, portable_packages as p, marketplace_content as mc, downloads as d
from test_portable_packages import resources, make
from test_collection_index import index_for, sample

@pytest.fixture
def target(tmp_path,monkeypatch):
    root=tmp_path/"target";root.mkdir()
    content=root/"content";content.mkdir()
    manager=d.Downloads(root,content)
    with manager.db() as con:
        con.execute("CREATE TABLE downloads(key TEXT PRIMARY KEY,name TEXT UNIQUE,state TEXT,size INTEGER,digest TEXT,detail TEXT DEFAULT '',updated INTEGER)")
    with sqlite3.connect(root/"core.sqlite3") as con:
        con.executescript("CREATE TABLE ui_themes(id TEXT PRIMARY KEY,package TEXT);CREATE TABLE marketplace_content_cache(id INTEGER PRIMARY KEY,commit_sha TEXT,refreshed_at TEXT,index_json TEXT);CREATE TABLE marketplace_theme_receipts(id TEXT PRIMARY KEY);")
    def native_index(directory,name):
        path=directory/"library.xml"
        from xml.etree import ElementTree as ET
        tree=ET.parse(path) if path.exists() else ET.ElementTree(ET.Element("library"))
        ET.SubElement(tree.getroot(),"book",id=name,path=name);tree.write(path)
    monkeypatch.setattr(d,"index_archive",native_index)
    return root,manager

def test_local_import_reuse_no_marketplace_authority(tmp_path,resources,target):
    path,index=make(tmp_path,resources)
    root,manager=target
    with p.verified_archive(path,"1.0.0") as pack,sqlite3.connect(root/"core.sqlite3") as con:
        plan=local.review(con,manager,pack,reader_ready=False)
        assert not plan["reader_ready"] and plan["new_bytes"]==3
        with pytest.raises(ValueError,match="reader"):
            local.import_local(con,manager,pack,reader_ready=False,fingerprint=pack.fingerprint,confirmed=True)
        assert not list(manager.content.iterdir())
        with pytest.raises(ValueError,match="exact"):
            local.import_local(con,manager,pack,reader_ready=True,fingerprint="a"*64,confirmed=True)
        result=local.import_local(con,manager,pack,reader_ready=True,fingerprint=pack.fingerprint,confirmed=True)
        assert all(x["state"]=="present" for x in result["items"])
        name=Path(index["items"][1]["manifest"]["acquisition"]["key"]).name
        archive=manager.content/name
        before=archive.stat()
        assert archive.read_bytes()==b"abc" and d.matching_books(manager.content,name)
        assert local.review(con,manager,pack,reader_ready=True)["new_bytes"]==0
        local.import_local(con,manager,pack,reader_ready=True,fingerprint=pack.fingerprint,confirmed=True)
        assert archive.stat().st_ino==before.st_ino and archive.stat().st_mtime_ns==before.st_mtime_ns
        assert con.execute("SELECT COUNT(*) FROM ui_themes").fetchone()[0]==1
        assert con.execute("SELECT COUNT(*) FROM marketplace_theme_receipts").fetchone()[0]==0
        assert mc.cached(con) is None and manager.list()==[]
        archive.write_bytes(b"xyz")
        with pytest.raises(ValueError,match="checksum"):
            local.import_local(con,manager,pack,reader_ready=True,fingerprint=pack.fingerprint,confirmed=True)
        assert archive.read_bytes()==b"xyz"

def test_source_selection_and_exact_export(tmp_path,resources,target):
    path,index=make(tmp_path,resources)
    root,manager=target
    with p.verified_archive(path,"1.0.0") as pack,sqlite3.connect(root/"core.sqlite3") as con:
        con.row_factory=sqlite3.Row
        local.import_local(con,manager,pack,reader_ready=True,fingerprint=pack.fingerprint,confirmed=True)
        assert len(local.available(con,manager))==1
        manifest=index["items"][1]["manifest"]
        mc.store(con,"a"*40,index_for([manifest],"content"))
        choices=[{k:i[k] for k in ("type","id","version")} for i in index["items"]]
        output=tmp_path/"reexport.zip"
        with output.open("xb") as out:assert local.export(con,manager,choices,out,"1.0.0",True)==index
        with p.verified_archive(output,"1.0.0") as other:assert other.index==index
        with pytest.raises(ValueError):
            local.sources(con,manager,[{"type":"content","id":"../../private","version":"1.0.0"}])


def test_raw_zim_import_preserves_existing_library(target):
    import io
    _,manager=target
    data=b"ZIM\x04"+"fixture".encode()
    old=manager.content/"old.zim"
    old.write_bytes(b"old")
    d.index_archive(manager.content,old.name)
    assert local.import_zim(manager,io.BytesIO(data),"new.zim",len(data))=={"name":"new.zim","size_bytes":len(data)}
    assert old.read_bytes()==b"old" and (manager.content/"new.zim").read_bytes()==data
    assert d.matching_books(manager.content,"old.zim") and d.matching_books(manager.content,"new.zim")
    assert manager.list()==[]
    with pytest.raises(ValueError,match="already exists"):
        local.import_zim(manager,io.BytesIO(data),"new.zim",len(data))
    assert not list(manager.content.glob(".local-zim-*.pending"))

@pytest.mark.parametrize("name,data,expected",[
    ("../bad.zim",b"ZIM\x04",4),
    ("bad.zim",b"nope",4),
    ("short.zim",b"ZIM\x04",5),
    ("empty.zim",b"",0),
])
def test_raw_zim_import_rejects_invalid_input(target,name,data,expected):
    import io
    _,manager=target
    with pytest.raises(ValueError):
        local.import_zim(manager,io.BytesIO(data),name,expected)
    assert not list(manager.content.iterdir())

def test_raw_zim_import_refuses_conflicts_and_index_failure(target,monkeypatch):
    import io
    _,manager=target
    data=b"ZIM\x04fixture"
    (manager.content/"partial.zim.part").write_bytes(b"partial")
    with pytest.raises(ValueError,match="already exists"):
        local.import_zim(manager,io.BytesIO(data),"partial.zim",len(data))
    with manager.db() as con:
        con.execute("INSERT INTO downloads(key,name,state) VALUES ('test','queued.zim','queued')")
    with pytest.raises(ValueError,match="active downloads"):
        local.import_zim(manager,io.BytesIO(data),"new.zim",len(data))
    with manager.db() as con:con.execute("DELETE FROM downloads")
    def fail(*args):raise ValueError("Native index refused")
    monkeypatch.setattr(d,"index_archive",fail)
    with pytest.raises(ValueError,match="Native index refused"):
        local.import_zim(manager,io.BytesIO(data),"new.zim",len(data))
    assert not (manager.content/"new.zim").exists()
    assert (manager.content/"partial.zim.part").read_bytes()==b"partial"
    assert not list(manager.content.glob(".local-zim-*.pending"))

def test_raw_zim_import_storage_guard(target,monkeypatch):
    import io
    from types import SimpleNamespace
    _,manager=target
    monkeypatch.setattr(local.shutil,"disk_usage",lambda path:SimpleNamespace(free=0))
    with pytest.raises(ValueError,match="Not enough Library storage"):
        local.import_zim(manager,io.BytesIO(b"ZIM\x04"),"new.zim",4)
    assert not list(manager.content.iterdir())
