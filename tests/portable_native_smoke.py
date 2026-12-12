"""Real native portable resource smoke; disposable fixture metadata, no WAN."""
import hashlib
import json
from pathlib import Path
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.request
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET
import zipfile

sys.path.insert(0,"/app")
import downloads as d
import portable_local as local
import portable_packages as p
import marketplace_content as mc
import content_index as c

VERSION="1.0.0"
NAME="portable-fixture.zim"
KEY="/zim/wikipedia/"+NAME

def require_refused(fn):
    try:fn()
    except ValueError:return
    raise AssertionError("Unsafe operation accepted")

def appliance(root):
    root.mkdir()
    content=root/"library";content.mkdir()
    manager=d.Downloads(root,content)
    manager.start()
    manager.close()
    con=sqlite3.connect(root/"core.sqlite3")
    con.row_factory=sqlite3.Row
    con.executescript("""
    CREATE TABLE ui_themes(id TEXT PRIMARY KEY,package TEXT);
    CREATE TABLE marketplace_content_cache(id INTEGER PRIMARY KEY,commit_sha TEXT,refreshed_at TEXT,index_json TEXT);
    CREATE TABLE marketplace_theme_receipts(id TEXT PRIMARY KEY);
    CREATE TABLE private_fixture(secret TEXT);
    INSERT INTO private_fixture VALUES ('disposable-private-marker');
    """)
    return manager,con

def cache(con,fixture):
    manifest={"schema_version":1,"type":"content","id":"community.test.portable-fixture","version":"1.0.0",
        "name":"Native test archive","description":"Disposable OpenZIM test fixture, not a published pack",
        "publisher":"CI fixture","license":"Test fixture only","attribution":"OpenZIM testing suite",
        "source_url":"https://github.com/openzim/zim-testing-suite","region":"Global","languages":["bel"],
        "category":"knowledge","compatibility":{"content_api":1,"core_min":"1.0.0","core_max_exclusive":"2.1.0"},
        "acquisition":{"kind":"kiwix-zim","mode":"exact","module":"kiwix","key":KEY,
            "size_bytes":fixture.stat().st_size,"sha256":d.checksum(fixture),"upstream_date":"2017-02-01"}}
    row={"id":manifest["id"],"version":manifest["version"],"manifest_sha256":c.digest(c.canonical(manifest))}
    catalog={"schema_version":1,"revision":1,"generated_at":"2026-11-30T00:00:00Z",
        "packages":[{"manifest":manifest,"source_commit":"a"*40,"manifest_sha256":row["manifest_sha256"]}],
        "history":[row]}
    mc.store(con,"a"*40,c.envelope(catalog,[]))
    return manifest

def native_read(content):
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    proc=subprocess.Popen(["kiwix-serve","--port=18777","--library",str(content/"library.xml")],
                          cwd=content,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        def get(path):
            with opener.open("http://127.0.0.1:18777"+path,timeout=5) as r:
                assert r.status==200
                return r.read(2*1024*1024)
        for _ in range(80):
            assert proc.poll() is None,"Native reader exited"
            try:
                raw=get("/catalog/v2/entries")
                break
            except OSError:time.sleep(.25)
        else:raise AssertionError("Native reader startup timeout")
        ns="{http://www.w3.org/2005/Atom}"
        entries=ET.fromstring(raw).findall(ns+"entry")
        assert len(entries)==1
        book=d.matching_books(content,NAME)[0]
        assert entries[0].findtext(ns+"id","").removeprefix("urn:uuid:")==book.get("id")
        links=[x.get("href","") for x in entries[0].findall(ns+"link") if x.get("type")=="text/html"]
        assert len(links)==1
        u=urlsplit(links[0])
        assert not u.scheme and not u.netloc and u.path.startswith("/") and not u.path.startswith("//")
        article=get(links[0])
        assert len(article)>100 and b"<html" in article.lower()
    finally:
        proc.terminate()
        try:proc.wait(timeout=10)
        except subprocess.TimeoutExpired:proc.kill();proc.wait()

def main(fixture):
    assert {name for _,name in socket.if_nameindex()}=={"lo"},"Network isolation required"
    with tempfile.TemporaryDirectory(prefix="portable-native-") as tmp:
        root=Path(tmp)
        source,sdb=appliance(root/"source")
        target,tdb=appliance(root/"target")
        try:
            src=source.content/NAME
            shutil.copyfile(fixture,src)
            d.index_archive(source.content,NAME)
            manifest=cache(sdb,src)
            theme=json.loads(Path("/app/theme-templates.json").read_text())["overwatch"]
            sdb.execute("INSERT INTO ui_themes VALUES (?,?)",(theme["theme"]["id"],json.dumps(theme)))
            sdb.commit()
            original=(src.stat().st_ino,src.stat().st_mtime_ns,d.checksum(src),(source.content/"library.xml").read_bytes())
            choices=[{k:x[k] for k in ("type","id","version")} for x in local.available(sdb,source)]
            assert len(choices)==2
            output=root/"transfer.zip"
            with output.open("xb") as out:
                local.export(sdb,source,choices,out,VERSION,True)
            with zipfile.ZipFile(output) as archive:
                assert len(archive.namelist())==3
                assert b"disposable-private-marker" not in archive.read("manifest.json")
            with p.verified_archive(output,VERSION) as pack:
                assert not local.review(tdb,target,pack,reader_ready=False)["reader_ready"]
                require_refused(lambda:local.import_local(tdb,target,pack,reader_ready=False,fingerprint=pack.fingerprint,confirmed=True))
                dst=target.content/NAME
                assert not dst.exists()
                dst.write_bytes(b"collision")
                require_refused(lambda:local.review(tdb,target,pack,reader_ready=True))
                assert dst.read_bytes()==b"collision"
                dst.unlink()
                plan=local.review(tdb,target,pack,reader_ready=True)
                assert plan["new_bytes"]==src.stat().st_size and plan["fits"]
                local.import_local(tdb,target,pack,reader_ready=True,fingerprint=pack.fingerprint,confirmed=True)
                tdb.commit()
                assert d.checksum(dst)==manifest["acquisition"]["sha256"]
                before=(dst.stat().st_ino,dst.stat().st_mtime_ns)
                assert local.review(tdb,target,pack,reader_ready=True)["new_bytes"]==0
                local.import_local(tdb,target,pack,reader_ready=True,fingerprint=pack.fingerprint,confirmed=True)
                assert (dst.stat().st_ino,dst.stat().st_mtime_ns)==before
                assert json.loads(tdb.execute("SELECT package FROM ui_themes").fetchone()[0])==theme
                assert mc.cached(tdb) is None and target.list()==[]
                assert tdb.execute("SELECT COUNT(*) FROM marketplace_theme_receipts").fetchone()[0]==0
            native_read(target.content)
            assert (src.stat().st_ino,src.stat().st_mtime_ns,d.checksum(src),(source.content/"library.xml").read_bytes())==original
            print("Native offline portable transfer: independent stores, exact ZIM, real index and reader, theme, collision refusal, missing-reader refusal, reuse and source preservation passed.")
        finally:
            sdb.close();tdb.close()

if __name__=="__main__":main(Path(sys.argv[1]))
