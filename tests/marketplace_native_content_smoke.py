"""Disposable real Kiwix acquisition and no-network reader smoke.
Uses exact official metalink evidence from run 46267651306. Does not publish a
catalog, install an appliance, or claim a full Kopia recovery.
"""
import base64
import json
import os
from pathlib import Path
import shutil
import socket
import sqlite3
import subprocess
import sys
import time
import urllib.request
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET

sys.path.insert(0,"/app")
from downloads import Downloads, metadata, checksum, indexed_books
from backup_export import export_content_metadata

CANDIDATES=[
    ("/zim/wikipedia/wikipedia_en_knots_maxi_2026-10.zim",14093352,
     "29a3ffa52a725d0ef9dd5359d27b864ec8454c61430c0bfb15fd1929f4b73390"),
    ("/zim/wikipedia/wikipedia_en_climate-change_mini_2026-10.zim",12143778,
     "dbcc313b4dd30cf7abbb1e6481c493d82937262158ea97624ca879a0bcf98b67"),
]

# Separate optional acceptance group; preserve original starter smoke.
EDUCATION=[
    ("/zim/wikipedia/wikipedia_en_mathematics_mini_2026-06.zim",58395788,
     "d77564b03e42f94541b0d11f6c85d32a4b265980bb3a9d371ed4ac290426d48d"),
    ("/zim/wikipedia/wikipedia_en_chemistry_mini_2026-10.zim",23322446,
     "560be082e8bb14cf3736489e680aa83b8f918b0ad00cc2a2adfe811844109259"),
    ("/zim/wikipedia/wikipedia_en_physics_mini_2026-10.zim",53103685,
     "b7c409786d17cbaee9fb8d8baa9d7f9210747240d482cd98ba4b518796ff710c"),
]
if os.environ.get("AFTERGRID_CONTENT_GROUP")=="education":
    CANDIDATES=EDUCATION

def wait_complete(manager):
    deadline=time.monotonic()+420
    while time.monotonic()<deadline:
        rows=manager.list()
        if any(row["state"]=="failed" for row in rows):
            raise RuntimeError("Native queue failed: "+repr(rows))
        if len(rows)==len(CANDIDATES) and all(row["state"]=="complete" for row in rows):
            return
        time.sleep(.5)
    raise RuntimeError("Native queue did not finish in bounded time")

def assert_archives(content):
    books=indexed_books(content)
    assert len(books)==len(CANDIDATES)
    for key,size,digest in CANDIDATES:
        name=Path(key).name
        path=content/name
        assert path.is_file() and not path.is_symlink()
        assert path.stat().st_size==size and checksum(path)==digest
        assert len([b for b in books if b.get("path") in (name,"./"+name)])==1
    return books

def prepare(root):
    state=root/"state"
    content=root/"library"
    state.mkdir()
    content.mkdir()
    manager=Downloads(state,content)
    manager.start()
    try:
        for key,size,digest in CANDIDATES:
            assert metadata(key)==(size,digest),"Upstream identity changed; review before publication"
            manager.enqueue(key,expected=(size,digest))
        wait_complete(manager)
        assert_archives(content)
    finally:
        manager.close()
    export=root/"export"
    export.mkdir()
    export_content_metadata(state,export)
    print("Real reviewed ZIM bytes downloaded, SHA-256 verified, native index created; stable queue metadata exported.")

def read_offline(content):
    books=assert_archives(content)
    assert {name for _,name in socket.if_nameindex()}=={"lo"}
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    proc=subprocess.Popen(["kiwix-serve","--port=18777","--library",str(content/"library.xml")],
                          cwd=content,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
    try:
        def fetch(path):
            with opener.open("http://127.0.0.1:18777"+path,timeout=5) as response:
                assert response.status==200
                return response.read(2*1024*1024)
        for _ in range(60):
            if proc.poll() is not None:
                raise RuntimeError("Offline Kiwix server exited: "+proc.stderr.read(2000).decode(errors="replace"))
            try:
                raw=fetch("/catalog/v2/entries")
                break
            except OSError:time.sleep(.25)
        else:raise RuntimeError("Offline reader startup timeout")
        entries=ET.fromstring(raw).findall(".//{http://www.w3.org/2005/Atom}entry")
        assert len(entries)==len(books),"Offline catalog is missing indexed archives"
        # Follow the reader's own OPDS HTML links rather than assuming the
        # ZIM metadata book name is the filename-derived server identifier.
        # See https://kiwix-tools.readthedocs.io/en/latest/kiwix-serve.html
        ns="{http://www.w3.org/2005/Atom}"
        expected_ids={book.get("id") for book in books}
        observed_ids=set()
        for entry in entries:
            ident=entry.findtext(ns+"id","").removeprefix("urn:uuid:")
            observed_ids.add(ident)
            links=[link.get("href","") for link in entry.findall(ns+"link") if link.get("type")=="text/html"]
            assert len(links)==1, "Missing unique local reader link"
            target=urlsplit(links[0])
            assert not target.scheme and not target.netloc and target.path.startswith("/") and not target.path.startswith("//")
            page=fetch(links[0])
            assert len(page)>500 and b"<html" in page.lower(),"No article HTML from local archive"
            print("Offline article HTML served:",entry.findtext(ns+"title",""))
        assert observed_ids==expected_ids,"Reader archive IDs differ from native library"
    finally:
        proc.terminate()
        try:proc.wait(timeout=10)
        except subprocess.TimeoutExpired:proc.kill();proc.wait()

def verify(root):
    assert {name for _,name in socket.if_nameindex()}=={"lo"}
    # Restore native metadata and actual library bytes to a distinct directory.
    # This exercises the existing export envelope, not a Kopia snapshot.
    restored=root/"restored"
    restored.mkdir()
    state=restored/"state"
    state.mkdir()
    content=restored/"library"
    shutil.copytree(root/"library",content)
    saved=json.loads((root/"export"/"content-metadata.json").read_text())
    (state/"downloads.sqlite3").write_bytes(base64.b64decode(saved["downloads_sqlite3"],validate=True))
    with sqlite3.connect(state/"downloads.sqlite3") as con:
        for key,size,digest in CANDIDATES:
            assert con.execute("SELECT state,size,digest FROM downloads WHERE key=?",(key,)).fetchone()==("complete",size,digest)
    manager=Downloads(state,content)
    name=Path(CANDIDATES[0][0]).name
    other=Path(CANDIDATES[1][0]).name
    manager.local_action(name,"remove")
    assert not (content/name).exists() and (content/".removed"/name).is_file()
    assert (content/other).is_file() and len(indexed_books(content))==len(CANDIDATES)-1
    for key,size,digest in CANDIDATES[1:]:
        remaining=content/Path(key).name
        assert remaining.stat().st_size==size and checksum(remaining)==digest
    manager.local_action(name,"restore")
    assert_archives(content)
    read_offline(content)
    print("Disconnected restored library: all exact archives readable, remove/restore preserved unrelated content.")

if __name__=="__main__":
    root=Path(sys.argv[2]).resolve()
    if sys.argv[1]=="prepare":prepare(root)
    elif sys.argv[1]=="verify":verify(root)
    else:raise SystemExit("prepare or verify required")
