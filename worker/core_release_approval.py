"""Fixed-origin approval discovery; no downloads of executable code or activation."""
import json
import re
import time
from urllib.request import build_opener, HTTPRedirectHandler, ProxyHandler, Request
from http.client import HTTPException as TransportError

REPOSITORY="ramseys1990/AfterGrid"
API="https://api.github.com/repos/"+REPOSITORY
RAW="https://raw.githubusercontent.com/"+REPOSITORY
VERSION=re.compile(r"(?:0|[1-9][0-9]{0,5})(?:\.(?:0|[1-9][0-9]{0,5})){2}")
COMMIT=re.compile(r"[a-f0-9]{40}")
SHA256=re.compile(r"[a-f0-9]{64}")
APPROVAL_LIMIT=4096
API_LIMIT=1024*1024
ARCHIVE_LIMIT=128*1024*1024


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        raise ValueError("Unexpected release redirect")


def unique(pairs):
    result={}
    for key,value in pairs:
        if key in result:raise ValueError("Duplicate release field")
        result[key]=value
    return result


def invalid_constant(value):
    raise ValueError("Invalid JSON constant")


def fetch_json(url,limit):
    """Bounded, anonymous HTTPS; callers construct URLs from fixed origins."""
    client=build_opener(ProxyHandler({}),NoRedirect())
    request=Request(url,headers={"Accept":"application/json","Accept-Encoding":"identity",
                                 "User-Agent":"AfterGrid-release-approval"})
    deadline=time.monotonic()+10
    with client.open(request,timeout=5) as response:
        if (response.status!=200 or response.geturl()!=url or
            response.headers.get("Content-Encoding","identity")!="identity"):
            raise ValueError("Unexpected release response")
        length=response.headers.get("Content-Length")
        if length is not None and (not length.isdecimal() or int(length)>limit):
            raise ValueError("Release response too large")
        data=bytearray()
        while True:
            if time.monotonic()>deadline:raise ValueError("Release request timed out")
            chunk=response.read1(min(65536,limit+1-len(data)))
            if not chunk:break
            data.extend(chunk)
            if len(data)>limit:raise ValueError("Release response too large")
        if time.monotonic()>deadline or (length is not None and len(data)!=int(length)):
            raise ValueError("Incomplete release response")
    return json.loads(data.decode("utf-8"),object_pairs_hook=unique,parse_constant=invalid_constant)


def matches(value,pattern):
    return isinstance(value,str) and bool(pattern.fullmatch(value))


def version_key(value,*,development=False):
    if not isinstance(value,str):raise ValueError("Unknown installed version")
    dev=development and value.endswith("-dev")
    raw=value[:-4] if dev else value
    if not matches(raw,VERSION):raise ValueError("Invalid stable release version")
    return (*map(int,raw.split(".")),0 if dev else 1)


def resolve_ref(row,expected):
    if not isinstance(row,dict) or row.get("ref")!=expected:
        raise ValueError("Unexpected GitHub ref")
    obj=row.get("object")
    # Initial release workflow creates lightweight tags. Annotated tags are
    # deliberately not guessed or followed through arbitrary object URLs.
    if not isinstance(obj,dict) or obj.get("type")!="commit" or not matches(obj.get("sha"),COMMIT):
        raise ValueError("Expected exact commit reference")
    return obj["sha"]


def approval_record(value):
    if not isinstance(value,dict) or set(value)!={"format","release"} or type(value["format"]) is not int or value["format"]!=1:
        raise ValueError("Invalid core update approval document")
    record=value["release"]
    if record is None:return None
    if (not isinstance(record,dict) or set(record)!={"version","commit","archive_sha256","source_sha256"} or
        not matches(record.get("version"),VERSION) or not matches(record.get("commit"),COMMIT) or
        not all(matches(record.get(key),SHA256) for key in ("archive_sha256","source_sha256"))):
        raise ValueError("Invalid approved release identity")
    return record


def approved_archive(row,record):
    tag="v"+record["version"]
    if (not isinstance(row,dict) or row.get("tag_name")!=tag or row.get("draft") is not False or
        row.get("prerelease") is not False or not isinstance(row.get("published_at"),str) or
        not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z",row["published_at"])):
        raise ValueError("Expected published stable approved release")
    rows=row.get("assets")
    if not isinstance(rows,list):raise ValueError("Missing release assets")
    found=[asset for asset in rows if isinstance(asset,dict) and asset.get("name")=="aftergrid-source.tar.gz"]
    if len(found)!=1:raise ValueError("Expected one reviewed source archive")
    asset=found[0]
    ident=asset.get("id")
    size=asset.get("size")
    if (type(ident) is not int or not 0<ident<2**63 or type(size) is not int or not 0<size<=ARCHIVE_LIMIT or
        asset.get("state")!="uploaded" or asset.get("digest")!="sha256:"+record["archive_sha256"]):
        raise ValueError("Published archive identity differs from approval")
    # Ignore all supplied URLs; a later download must construct its own fixed
    # API asset endpoint and independently verify the complete archive bytes.
    return {"asset_id":ident,"size":size}


def resolve(installed):
    """Return one strictly newer approved release, or None; unknown raises.

    Trust is the official repository's reviewed main branch and GitHub HTTPS
    release metadata, not GitHub tags alone. No execution gate is changed.
    """
    current=version_key(installed,development=True)
    try:
        main=resolve_ref(fetch_json(API+"/git/ref/heads/main",APPROVAL_LIMIT),"refs/heads/main")
        record=approval_record(fetch_json(RAW+"/"+main+"/releases/core-update.json",APPROVAL_LIMIT))
        if record is None or version_key(record["version"])<=current:return None
        tag="v"+record["version"]
        commit=resolve_ref(fetch_json(API+"/git/ref/tags/"+tag,APPROVAL_LIMIT),"refs/tags/"+tag)
        if commit!=record["commit"]:raise ValueError("Approved tag no longer matches commit")
        archive=approved_archive(fetch_json(API+"/releases/tags/"+tag,API_LIMIT),record)
        return {**record,**archive,"approval_commit":main}
    except (OSError,TransportError,UnicodeError,RecursionError,ValueError) as exc:
        raise ValueError("Core release approval unavailable: "+str(exc)) from exc
