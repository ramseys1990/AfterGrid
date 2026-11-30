import copy
import json
from pathlib import Path
import pytest
from core import collection_index as col, marketplace as m, content_index as c

def envelope(manifest,revision=1,stamp="2026-11-30T00:00:00Z"):
    sha=m.digest(m.canonical(manifest))
    catalog={"schema_version":1,"revision":revision,"generated_at":stamp,
             "packages":[{"manifest":manifest,"source_commit":"a"*40,"manifest_sha256":sha}],
             "history":[{"id":manifest["id"],"version":manifest["version"],"manifest_sha256":sha}]}
    return {"catalog":catalog,"advisory":{"schema_version":1,"revision":revision,
            "catalog_sha256":m.digest(m.canonical(catalog)),"revoked":[]}}

def reference(entry,required):
    manifest=entry["manifest"]
    return {"type":manifest["type"],"id":manifest["id"],"version":manifest["version"],
            "manifest_sha256":entry["manifest_sha256"],"required":required}

def data_manifest(name,key,size,sha):
    return {"schema_version":1,"id":"community.test."+name,"type":"content","version":"1.0.0",
            "name":name,"description":"Fixture content","publisher":"Test","license":"CC-BY-SA-4.0",
            "source_url":"https://example.invalid/source","compatibility":{"content_api":1,"core_min":"1.0.0","core_max_exclusive":"2.0.0"},
            "attribution":"Fixture","region":"Global","languages":["eng"],"category":"knowledge",
            "acquisition":{"kind":"kiwix-zim","mode":"exact","module":"kiwix","key":key,"size_bytes":size,"sha256":sha,"upstream_date":"2025-01-01"}}

def index_for(manifests,kind):
    entries=[];history=[]
    for manifest in manifests:
        sha=m.digest(m.canonical(manifest))
        row={"id":manifest["id"],"version":manifest["version"],"manifest_sha256":sha}
        e={"manifest":manifest,"source_commit":"a"*40,"manifest_sha256":sha}
        if kind=="theme":
            artifact=manifest["artifact"]["sha256"]
            row["artifact_sha256"]=artifact
            e["target"]="themes/"+artifact+".json"
        history.append(row);entries.append(e)
    catalog={"schema_version":1,"revision":1,"generated_at":"2026-11-30T00:00:00Z","packages":entries,"history":history}
    return {"catalog":catalog,"advisory":{"schema_version":1,"revision":1,"catalog_sha256":m.digest(m.canonical(catalog)),"revoked":[]}}

@pytest.fixture
def sample():
    theme={"schema_version":1,"id":"community.test.theme","type":"theme","version":"1.0.0","name":"Theme","description":"Fixture","publisher":"Test","license":"MIT","source_url":"https://example.invalid/theme","compatibility":{"theme_api":1,"core_min":"1.0.0","core_max_exclusive":"2.0.0"},"artifact":{"file":"theme.json","size_bytes":600,"sha256":"f"*64}}
    themes=index_for([theme],"theme")
    content=index_for([data_manifest("knots","/zim/wikipedia/knots.zim",14093352,"a"*64),data_manifest("climate","/zim/wikipedia/climate.zim",12143778,"b"*64)],"content")
    collection={"schema_version":1,"type":"collection","id":"community.test.starter","version":"1.0.0","name":"Starter","description":"Fixture","publisher":"Test","license":"MIT","compatibility":{"core_min":"1.0.0","core_max_exclusive":"2.0.0"},"items":[reference(e,True) for e in content["catalog"]["packages"]]+[reference(themes["catalog"]["packages"][0],False)]}
    return collection,themes,content

def test_exact_resolution_and_optional_dedup(sample):
    collection,themes,content=sample
    assert col.validate(envelope(collection))
    plan=col.resolve(collection,themes,content,"1.0.0-dev")
    assert plan["modules"]==["kiwix"] and plan["transfer_bytes"]==26237130
    assert len(plan["items"])==2
    plan=col.resolve(collection,themes,content,"1.0.0",["community.test.theme"])
    assert plan["transfer_bytes"]==26237730 and len(plan["items"])==3
    assert col.resolve(collection,themes,content,"1.0.0",["community.test.theme"])==plan

@pytest.mark.parametrize("change",["nested","duplicate","script","version","required","self","all_optional","sha"])
def test_invalid_manifest(sample,change):
    collection,_,_=sample
    item=collection["items"][0]
    if change=="nested":item["type"]="collection"
    if change=="duplicate":collection["items"].append(copy.deepcopy(item))
    if change=="script":item["script"]="echo unsafe"
    if change=="version":item["version"]="latest"
    if change=="required":item["required"]=1
    if change=="self":item["id"]=collection["id"]
    if change=="all_optional":
        for x in collection["items"]:x["required"]=False
    if change=="sha":item["manifest_sha256"]="x"*64
    with pytest.raises(ValueError):col.validate_manifest(collection)

def test_missing_changed_incompatible_or_unknown_selection(sample):
    collection,themes,content=sample
    with pytest.raises(ValueError):col.resolve(collection,themes,content,"2.0.0")
    with pytest.raises(ValueError):col.resolve(collection,themes,content,"1.0.0",["unknown"])
    collection["items"][-1]["manifest_sha256"]="0"*64
    with pytest.raises(ValueError):col.resolve(collection,themes,content,"1.0.0")

def test_deduplicate_archive_and_reject_conflicting_identity(sample):
    collection,themes,content=sample
    first=content["catalog"]["packages"][0]["manifest"]
    second=copy.deepcopy(first)
    second["id"]="community.test.alias"
    content=index_for([first,second],"content")
    collection["items"]=[reference(e,True) for e in content["catalog"]["packages"]]
    assert col.resolve(collection,themes,content,"1.0.0")["transfer_bytes"]==14093352
    second["acquisition"]["sha256"]="c"*64
    content=index_for([first,second],"content")
    collection["items"]=[reference(e,True) for e in content["catalog"]["packages"]]
    with pytest.raises(ValueError):col.resolve(collection,themes,content,"1.0.0")

def test_unknown_preset_size_is_not_zero(sample):
    collection,themes,content=sample
    preset=copy.deepcopy(content["catalog"]["packages"][0]["manifest"])
    preset.update(category="maps",id="community.test.map",acquisition={"kind":"protomaps-extract","mode":"preset","module":"maps","build":"20251128","bbox":[9.45,47.04,9.63,47.28],"zoom":12})
    content=index_for([preset],"content")
    collection["items"]=[reference(content["catalog"]["packages"][0],True)]
    plan=col.resolve(collection,themes,content,"1.0.0")
    assert plan["transfer_bytes"] is None and plan["known_transfer_bytes"]==0

def test_index_identity_and_transition(sample):
    collection,_,_=sample
    old=envelope(collection)
    col.transition(None,old)
    col.transition(old,old)
    changed=copy.deepcopy(collection)
    changed["description"]="Changed"
    with pytest.raises(ValueError):col.transition(old,envelope(changed))
    with pytest.raises(ValueError):col.transition(old,envelope(changed,2,"2026-12-01T00:00:00Z"))
    corrupt=copy.deepcopy(old);corrupt["catalog"]["packages"][0]["manifest"]["name"]="Corrupt"
    with pytest.raises(ValueError):col.validate(corrupt)


def test_native_filename_collision(sample):
    collection,themes,content=sample
    first=content["catalog"]["packages"][0]["manifest"]
    other=copy.deepcopy(first)
    other["id"]="community.test.other"
    other["acquisition"]["key"]="/zim/other/knots.zim"
    content=index_for([first,other],"content")
    collection["items"]=[reference(e,True) for e in content["catalog"]["packages"]]
    with pytest.raises(ValueError,match="destination"):
        col.resolve(collection,themes,content,"1.0.0")
