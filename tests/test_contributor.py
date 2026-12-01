import copy
import json
import sqlite3
import pytest
from core import contributor as builder, marketplace as m, content_index as c, collection_index as col
from test_collection_index import sample, envelope

def metadata():
    return {"id":"community.fixture.new-collection","version":"1.0.0","name":"New collection",
            "description":"Contributor fixture","publisher":"Fixture","license":"MIT"}

def choices(manifest):
    return [{k:x[k] for k in ("type","id","version","required")} for x in manifest["items"]]

def test_content_canonical_roundtrip(sample):
    _,_,index=sample
    manifest=copy.deepcopy(index["catalog"]["packages"][0]["manifest"])
    manifest["id"]="community.fixture.new-content"
    result=builder.content_draft(manifest,index)
    raw=result["canonical_json"].encode("ascii")
    assert c.validate_manifest(m.parse(raw))==manifest
    assert raw==c.canonical(manifest) and c.digest(raw)==result["sha256"]
    assert result["path"]=="content/community.fixture.new-content/1.0.0/manifest.json"
    with pytest.raises(ValueError):builder.content_draft(index["catalog"]["packages"][0]["manifest"],index)

def test_collection_derives_exact_checksums_and_compatibility(sample):
    collection,themes,content=sample
    result=builder.collection_draft(metadata(),choices(collection),themes,content)
    draft=result["manifest"]
    assert draft["items"]==collection["items"]
    assert draft["compatibility"]==collection["compatibility"]
    assert col.validate_manifest(m.parse(result["canonical_json"].encode()))==draft
    assert col.resolve(draft,themes,content,"1.0.0",[])["modules"]==["kiwix"]
    assert m.digest(result["canonical_json"].encode())==result["sha256"]
    with pytest.raises(ValueError):builder.collection_draft(metadata(),choices(collection),themes,content,envelope(draft))

@pytest.mark.parametrize("kind",["duplicate","checksum","missing","all optional","script","nested","bad id"])
def test_collection_rejects_invalid_choices(sample,kind):
    collection,themes,content=sample
    data=choices(collection)
    if kind=="duplicate":data.append(copy.deepcopy(data[0]))
    if kind=="checksum":data[0]["manifest_sha256"]="a"*64
    if kind=="missing":data[0]["version"]="9.0.0"
    if kind=="all optional":
        for item in data:item["required"]=False
    if kind=="script":data[0]["command"]="echo unsafe"
    if kind=="nested":data[0]["type"]="collection"
    if kind=="bad id":data[0]["id"]="../escape"
    with pytest.raises(ValueError):builder.collection_draft(metadata(),data,themes,content)

def test_admin_export_is_local_and_read_only(tmp_path,monkeypatch,sample):
    from fastapi.testclient import TestClient
    from core.app import create_app
    from core import marketplace_content as mc,marketplace_collections as cc
    collection,themes,content=sample
    (tmp_path/"setup-token").write_text("token")
    def no_network(*args,**kwargs):pytest.fail("Draft export must never fetch a URL")
    monkeypatch.setattr(m,"fetch",no_network)
    path="/api/admin/marketplace/contributor/validate"
    origin={"Origin":"http://testserver"}
    payload={"type":"collection","metadata":metadata(),"choices":choices(collection)}
    with TestClient(create_app(tmp_path)) as client:
        assert client.post(path,json=payload,headers=origin).status_code==401
        assert client.post("/api/setup",headers=origin,json={"username":"admin","password":"disposable test password","token":"token","server_name":"Fixture"}).status_code==201
        assert client.post(path,json=payload).status_code==403
        assert client.post(path,content=b" "*16385,headers=origin).status_code==413
        assert client.post(path,json=payload,headers=origin).status_code==400
        with sqlite3.connect(tmp_path/"core.sqlite3") as con:
            m.store(con,"a"*40,themes);mc.store(con,"a"*40,content);cc.store(con,"a"*40,envelope(collection))
        result=client.post(path,json=payload,headers=origin)
        assert result.status_code==200,result.text
        assert result.json()==builder.collection_draft(metadata(),choices(collection),themes,content)
        assert client.get("/api/themes").json()["packages"]==[]
        with sqlite3.connect(tmp_path/"core.sqlite3") as con:
            assert cc.cached(con)["index"]==envelope(collection)
        assert client.get("/contribute").status_code==200
        assert client.get("/contributor.js").status_code==200
