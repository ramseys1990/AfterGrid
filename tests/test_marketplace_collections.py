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
