import json
import pytest
from worker import core_release_approval as approval

MAIN="a"*40
COMMIT="b"*40
ARCHIVE="c"*64
SOURCE="d"*64
RECORD={"version":"1.10.0","commit":COMMIT,"archive_sha256":ARCHIVE,"source_sha256":SOURCE}
TAG="v"+RECORD["version"]

def ref(name,sha):return {"ref":name,"object":{"type":"commit","sha":sha}}
def release():
    return {"tag_name":TAG,"draft":False,"prerelease":False,"published_at":"2026-12-01T00:00:00Z",
            "assets":[{"id":1234,"name":"aftergrid-source.tar.gz","state":"uploaded",
                       "size":123456,"digest":"sha256:"+ARCHIVE,"browser_download_url":"https://example.invalid"}]}

@pytest.fixture
def responses(monkeypatch):
    data={
        approval.API+"/git/ref/heads/main":ref("refs/heads/main",MAIN),
        approval.RAW+"/"+MAIN+"/releases/core-update.json":{"format":1,"release":dict(RECORD)},
        approval.API+"/git/ref/tags/"+TAG:ref("refs/tags/"+TAG,COMMIT),
        approval.API+"/releases/tags/"+TAG:release(),
    }
    calls=[]
    def fetch(url,limit):
        calls.append(url)
        assert limit in {approval.APPROVAL_LIMIT,approval.API_LIMIT}
        return data[url]
    monkeypatch.setattr(approval,"fetch_json",fetch)
    return data,calls

def test_exact_newer_release_and_fixed_origin(responses):
    data,calls=responses
    result=approval.resolve("1.9.0")
    assert result=={**RECORD,"asset_id":1234,"size":123456,"approval_commit":MAIN}
    assert calls==list(data)

@pytest.mark.parametrize("installed",["1.10.0","1.11.0-dev","2.0.0"])
def test_no_downgrade_or_noop(responses,installed):
    _,calls=responses
    assert approval.resolve(installed) is None and len(calls)==2

def test_empty_approval_does_not_consult_releases(responses):
    data,calls=responses
    data[approval.RAW+"/"+MAIN+"/releases/core-update.json"]["release"]=None
    assert approval.resolve("1.0.0") is None and len(calls)==2

@pytest.mark.parametrize("change",["tag_moved","annotated","draft","prerelease","digest",
    "missing_digest","duplicate_asset","oversize","bad_record","bad_ref","unknown_field"])
def test_mismatched_release_never_admitted(responses,change):
    data,_=responses
    tag=data[approval.API+"/git/ref/tags/"+TAG]["object"]
    row=data[approval.API+"/releases/tags/"+TAG]
    record=data[approval.RAW+"/"+MAIN+"/releases/core-update.json"]["release"]
    if change=="tag_moved":tag["sha"]="e"*40
    elif change=="annotated":tag["type"]="tag"
    elif change in {"draft","prerelease"}:row[change]=True
    elif change=="digest":row["assets"][0]["digest"]="sha256:"+"e"*64
    elif change=="missing_digest":del row["assets"][0]["digest"]
    elif change=="duplicate_asset":row["assets"].append(dict(row["assets"][0]))
    elif change=="oversize":row["assets"][0]["size"]=approval.ARCHIVE_LIMIT+1
    elif change=="bad_record":record["version"]="1.10.0-rc1"
    elif change=="bad_ref":data[approval.API+"/git/ref/heads/main"]["ref"]="refs/heads/other"
    else:record["url"]="https://example.invalid"
    with pytest.raises(ValueError,match="approval unavailable"):approval.resolve("1.9.0")

def test_network_failure_is_unknown(monkeypatch):
    def fail(*a):raise OSError("offline")
    monkeypatch.setattr(approval,"fetch_json",fail)
    with pytest.raises(ValueError,match="approval unavailable"):approval.resolve("1.9.0")

def test_duplicate_fields_and_nonfinite_values():
    with pytest.raises(ValueError):json.loads('{"version":1,"version":2}',object_pairs_hook=approval.unique)
    with pytest.raises(ValueError):json.loads('{"version":NaN}',parse_constant=approval.invalid_constant)

def test_production_gate_stays_disabled():
    from worker import core_update_tools
    assert core_update_tools.PRODUCTION_EXECUTION_ENABLED is False
    assert core_update_tools.APPROVED_CORE_RELEASES=={}
