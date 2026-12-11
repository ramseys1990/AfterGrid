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
        approval.RAW+"/"+MAIN+"/releases/core-update-independent.json":{"format":1,"release":None},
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
    assert calls==[url for url in data if not url.endswith("core-update-independent.json")]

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

def test_no_embedded_release_approval():
    from worker import core_update_tools
    assert core_update_tools.APPROVED_CORE_RELEASES=={}
    assert core_update_tools.approved_release("a"*40) is None

def test_download_exact_published_asset(tmp_path,monkeypatch):
    import hashlib
    import io
    content=b"approved archive bytes"
    record={**RECORD,"asset_id":1234,"size":len(content),"approval_commit":MAIN,
            "archive_sha256":hashlib.sha256(content).hexdigest()}
    class Response(io.BytesIO):
        status=200
        headers={"Content-Length":str(len(content))}
        def geturl(self):return "https://release-assets.githubusercontent.com/fixture?token=example"
    class Opener:
        def open(self,req,timeout):
            assert req.full_url==approval.asset_url(record)
            return Response(content)
    monkeypatch.setattr(approval,"build_opener",lambda *a:Opener())
    dest=tmp_path/"source.tar.gz"
    assert approval.download_archive(record,dest)==dest and dest.read_bytes()==content
    with pytest.raises(FileExistsError):approval.download_archive(record,dest)
    assert dest.read_bytes()==content
    dest.unlink()
    with pytest.raises(ValueError,match="integrity"):
        approval.download_archive({**record,"archive_sha256":"e"*64},dest)
    assert not dest.exists()


@pytest.mark.parametrize("url",["https://example.invalid/file",
    "http://release-assets.githubusercontent.com/file",
    "https://release-assets.githubusercontent.com.evil.invalid/file",
    "https://release-assets.githubusercontent.com@evil.invalid/file"])
def test_archive_redirect_rejects_non_cdn(url):
    from urllib.request import Request
    origin=approval.asset_url({**RECORD,"asset_id":1234,"size":123,"approval_commit":MAIN})
    handler=approval.AssetRedirect(origin)
    with pytest.raises(ValueError,match="redirect"):
        handler.redirect_request(Request(origin),None,302,"Found",{},url)


def test_archive_redirect_cannot_chain():
    from urllib.request import Request
    origin=approval.asset_url({**RECORD,"asset_id":1234,"size":123,"approval_commit":MAIN})
    handler=approval.AssetRedirect(origin)
    target="https://release-assets.githubusercontent.com/file?token=example"
    assert handler.redirect_request(Request(origin),None,302,"Found",{},target).full_url==target
    with pytest.raises(ValueError,match="redirect"):
        handler.redirect_request(Request(target),None,302,"Found",{},target)


@pytest.mark.parametrize("installed",["2.0.0","2.0.0-dev","2.5.0","3.0.0"])
def test_independent_baseline_never_reads_legacy_offer(responses,installed):
    _,calls=responses
    assert approval.resolve(installed) is None
    assert calls==[approval.API+"/git/ref/heads/main",
                   approval.RAW+"/"+MAIN+"/releases/core-update-independent.json"]


def test_legacy_clients_keep_existing_offer(responses):
    data,calls=responses
    data[approval.RAW+"/"+MAIN+"/releases/core-update-independent.json"]["release"]={**RECORD,"version":"2.1.0"}
    assert approval.resolve("1.2.1")["version"]==RECORD["version"]
    assert not any(url.endswith("core-update-independent.json") for url in calls)


@pytest.mark.parametrize("installed,path,offered",[
    ("1.3.0","core-update.json","2.0.0"),
    ("2.0.0","core-update-independent.json","1.3.0"),
])
def test_cross_boundary_offer_refused_before_tag_lookup(responses,installed,path,offered):
    data,calls=responses
    data[approval.RAW+"/"+MAIN+"/releases/"+path]["release"]={**RECORD,"version":offered}
    with pytest.raises(ValueError,match="crosses the independent"):
        approval.resolve(installed)
    assert len(calls)==2


@pytest.mark.parametrize("installed",["2.0.0","2.0.1","2.1.0"])
def test_direct_or_skipped_independent_release_offer(responses,installed):
    data,calls=responses
    record={**RECORD,"version":"2.2.0"}
    tag="v"+record["version"]
    data[approval.RAW+"/"+MAIN+"/releases/core-update-independent.json"]["release"]=record
    data[approval.API+"/git/ref/tags/"+tag]=ref("refs/tags/"+tag,COMMIT)
    data[approval.API+"/releases/tags/"+tag]={**release(),"tag_name":tag}
    assert approval.resolve(installed)=={**record,"asset_id":1234,"size":123456,"approval_commit":MAIN}
    assert not any(url.endswith("/core-update.json") for url in calls)


def test_repository_approval_records_respect_support_boundary():
    from pathlib import Path
    root=Path(__file__).resolve().parents[1]
    for path in ("releases/core-update.json","releases/core-update-independent.json"):
        value=approval.approval_record(json.loads((root/path).read_text()))
        if value is not None:
            assert approval.core_approval_path(value["version"])==path
