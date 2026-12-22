"""Fixed-origin approval discovery; no downloads of executable code or activation."""
import json
import re
import time
import socket
from urllib.error import URLError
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
UPDATER_ARCHIVE_LIMIT=256*1024*1024
UPDATER_PROTOCOL=1
UPDATER_PLATFORMS={"linux/amd64","linux/arm64"}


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


def open_release(url, accept, redirect, timeout, deadline):
    """Retry one temporary resolver failure before consuming any response."""
    for attempt in range(2):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise ValueError("Release request timed out")
        # A signed asset redirect is single-use. Restart at the trusted origin.
        client = build_opener(ProxyHandler({}), redirect())
        request = Request(url, headers={"Accept": accept, "Accept-Encoding": "identity",
                                       "User-Agent": "AfterGrid-release-approval"})
        try:
            return client.open(request, timeout=min(timeout, remaining))
        except (URLError, socket.gaierror) as exc:
            reason = exc.reason if isinstance(exc, URLError) else exc
            if (attempt or not isinstance(reason, socket.gaierror)
                    or reason.errno != socket.EAI_AGAIN or deadline - time.monotonic() <= 0.25):
                raise
            time.sleep(0.25)


def fetch_json(url,limit):
    """Bounded, anonymous HTTPS; callers construct URLs from fixed origins."""
    deadline=time.monotonic()+10
    with open_release(url, "application/json", NoRedirect, 5, deadline) as response:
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


def approved_asset(row,tag,name,digest,limit):
    if (not isinstance(row,dict) or row.get("tag_name")!=tag or row.get("draft") is not False or
        row.get("prerelease") is not False or not isinstance(row.get("published_at"),str) or
        not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z",row["published_at"])):
        raise ValueError("Expected published stable approved release")
    rows=row.get("assets")
    if not isinstance(rows,list):raise ValueError("Missing release assets")
    found=[asset for asset in rows if isinstance(asset,dict) and asset.get("name")==name]
    if len(found)!=1:raise ValueError("Expected one reviewed source archive")
    asset=found[0]
    ident=asset.get("id")
    size=asset.get("size")
    if (type(ident) is not int or not 0<ident<2**63 or type(size) is not int or not 0<size<=limit or
        asset.get("state")!="uploaded" or asset.get("digest")!="sha256:"+digest):
        raise ValueError("Published archive identity differs from approval")
    # Ignore all supplied URLs; a later download must construct its own fixed
    # API asset endpoint and independently verify the complete archive bytes.
    return {"asset_id":ident,"size":size}


def approved_archive(row,record):
    return approved_asset(row,"v"+record["version"],"aftergrid-source.tar.gz",
                          record["archive_sha256"],ARCHIVE_LIMIT)


def updater_record(value):
    """A separate approval document leaves existing core clients compatible."""
    if (not isinstance(value,dict) or set(value)!={"format","release"} or
        type(value["format"]) is not int or value["format"]!=1):
        raise ValueError("Invalid updater approval document")
    row=value["release"]
    if row is None:return None
    if (not isinstance(row,dict) or set(row)!={"version","commit","protocol","images"} or
        not matches(row.get("version"),VERSION) or not matches(row.get("commit"),COMMIT) or
        type(row.get("protocol")) is not int or row["protocol"]!=UPDATER_PROTOCOL or
        not isinstance(row.get("images"),dict) or set(row["images"])!=UPDATER_PLATFORMS):
        raise ValueError("Invalid approved updater identity")
    for image in row["images"].values():
        if (not isinstance(image,dict) or set(image)!={"archive_sha256","image_id"} or
            not matches(image["archive_sha256"],SHA256) or
            not matches(image["image_id"],re.compile(r"sha256:[a-f0-9]{64}"))):
            raise ValueError("Invalid approved updater image")
    return row


def resolve_updater(installed,platform):
    """Discover a newer approved updater, without downloading or activating it."""
    current=version_key(installed)
    if not isinstance(platform,str) or platform not in UPDATER_PLATFORMS:
        raise ValueError("Unsupported updater platform")
    try:
        main=resolve_ref(fetch_json(API+"/git/ref/heads/main",APPROVAL_LIMIT),"refs/heads/main")
        record=updater_record(fetch_json(RAW+"/"+main+"/releases/updater.json",APPROVAL_LIMIT))
        if record is None or version_key(record["version"])<=current:return None
        tag="updater-v"+record["version"]
        commit=resolve_ref(fetch_json(API+"/git/ref/tags/"+tag,APPROVAL_LIMIT),"refs/tags/"+tag)
        if commit!=record["commit"]:raise ValueError("Approved updater tag no longer matches commit")
        image=record["images"][platform]
        name="aftergrid-updater-"+platform.replace("/","-")+".tar.gz"
        asset=approved_asset(fetch_json(API+"/releases/tags/"+tag,API_LIMIT),
                             tag,name,image["archive_sha256"],UPDATER_ARCHIVE_LIMIT)
        return {"version":record["version"],"commit":commit,"protocol":record["protocol"],
                "platform":platform,**image,**asset,"approval_commit":main}
    except (OSError,TransportError,UnicodeError,RecursionError,ValueError) as exc:
        raise ValueError("Updater release approval unavailable: "+str(exc)) from exc


# Keep the original publisher record readable by immutable v1.x clients.
# The fresh independent baseline and all later supported releases use a
# separate fixed record, not a user-selectable channel or migration graph.
INDEPENDENT_BASELINE = "2.0.0"


def core_approval_path(installed):
    current=version_key(installed,development=True)
    if current[:3]>=version_key(INDEPENDENT_BASELINE)[:3]:
        return "releases/core-update-independent.json"
    return "releases/core-update.json"


def resolve(installed):
    """Return one strictly newer approved release, or None; unknown raises.

    Trust is the official repository's reviewed main branch and GitHub HTTPS
    release metadata, not GitHub tags alone. No execution gate is changed.
    """
    current=version_key(installed,development=True)
    try:
        main=resolve_ref(fetch_json(API+"/git/ref/heads/main",APPROVAL_LIMIT),"refs/heads/main")
        path=core_approval_path(installed)
        record=approval_record(fetch_json(RAW+"/"+main+"/"+path,APPROVAL_LIMIT))
        if record is None:return None
        if core_approval_path(record["version"])!=path:
            raise ValueError("Approved release crosses the independent installation boundary")
        if version_key(record["version"])<=current:return None
        tag="v"+record["version"]
        commit=resolve_ref(fetch_json(API+"/git/ref/tags/"+tag,APPROVAL_LIMIT),"refs/tags/"+tag)
        if commit!=record["commit"]:raise ValueError("Approved tag no longer matches commit")
        archive=approved_archive(fetch_json(API+"/releases/tags/"+tag,API_LIMIT),record)
        return {**record,**archive,"approval_commit":main}
    except (OSError,TransportError,UnicodeError,RecursionError,ValueError) as exc:
        raise ValueError("Core release approval unavailable: "+str(exc)) from exc

def compatibility_record(value,core):
    """One direct upgrade contract, bound to the exact approved core artifact."""
    validate_resolved(core)
    fields={"version","commit","archive_sha256","source_sha256"}
    if (not isinstance(value,dict) or set(value)!={"format","release"}
        or type(value["format"]) is not int or value["format"]!=1):
        raise ValueError("Invalid core compatibility document")
    row=value["release"]
    if row is None:raise ValueError("No supported upgrade path published")
    if (not isinstance(row,dict) or set(row)!={"target","minimum_source","minimum_updater","protocol"}
        or row["target"]!={key:core[key] for key in fields}
        or not matches(row["minimum_source"],VERSION)
        or not matches(row["minimum_updater"],VERSION)
        or type(row["protocol"]) is not int or row["protocol"]!=UPDATER_PROTOCOL
        or version_key(row["minimum_source"])>=version_key(core["version"])):
        raise ValueError("Compatibility does not match approved core release")
    return row


def compatible_update(core,installed,updater_version,platform):
    """Determine the required first step without changing any local state.

    The compatibility record comes from the same immutable approval commit as
    the core offer. A newer updater is only needed when the minimum requires it.
    No arbitrary migration graph, downgrade or alternate publisher is allowed.
    """
    validate_resolved(core)
    if not isinstance(platform,str) or platform not in UPDATER_PLATFORMS:
        raise ValueError("Unsupported updater platform")
    current=version_key(installed)
    selected=version_key(updater_version)
    contract=compatibility_record(fetch_json(
        RAW+"/"+core["approval_commit"]+"/releases/core-compatibility.json",APPROVAL_LIMIT),core)
    if not version_key(contract["minimum_source"])<=current<version_key(core["version"]):
        raise ValueError("Installed release is outside the supported upgrade path")
    replacement=None
    if selected<version_key(contract["minimum_updater"]):
        replacement=resolve_updater(updater_version,platform)
        if (replacement is None or replacement["approval_commit"]!=core["approval_commit"]
            or version_key(replacement["version"])<version_key(contract["minimum_updater"])):
            raise ValueError("Required compatible updater is not approved")
        validate_resolved_updater(replacement)
    return {"core":core,"minimum_source":contract["minimum_source"],
            "minimum_updater":contract["minimum_updater"],"updater":replacement}


def validate_resolved(record):
    if not isinstance(record,dict) or set(record)!={"version","commit","archive_sha256","source_sha256",
                                                     "asset_id","size","approval_commit"}:
        raise ValueError("Invalid resolved release identity")
    approval_record({"format":1,"release":{k:record[k] for k in
        ("version","commit","archive_sha256","source_sha256")}})
    if (not matches(record["approval_commit"],COMMIT) or
        type(record["asset_id"]) is not int or not 0<record["asset_id"]<2**63 or
        type(record["size"]) is not int or not 0<record["size"]<=ARCHIVE_LIMIT):
        raise ValueError("Invalid resolved archive identity")
    return record


def validate_resolved_updater(record):
    if (not isinstance(record,dict) or set(record)!={"version","commit","protocol","platform",
        "archive_sha256","image_id","asset_id","size","approval_commit"} or
        not matches(record.get("version"),VERSION) or not matches(record.get("commit"),COMMIT) or
        type(record.get("protocol")) is not int or record["protocol"]!=UPDATER_PROTOCOL or
        not isinstance(record.get("platform"),str) or record["platform"] not in UPDATER_PLATFORMS or
        not matches(record.get("archive_sha256"),SHA256) or
        not matches(record.get("image_id"),re.compile(r"sha256:[a-f0-9]{64}")) or
        not matches(record.get("approval_commit"),COMMIT) or
        type(record.get("asset_id")) is not int or not 0<record["asset_id"]<2**63 or
        type(record.get("size")) is not int or not 0<record["size"]<=UPDATER_ARCHIVE_LIMIT):
        raise ValueError("Invalid resolved updater identity")
    return record


def updater_asset_url(record):
    validate_resolved_updater(record)
    return ("https://github.com/"+REPOSITORY+"/releases/download/updater-v"+
            record["version"]+"/aftergrid-updater-"+record["platform"].replace("/","-")+".tar.gz")


def asset_url(record):
    validate_resolved(record)
    return "https://github.com/"+REPOSITORY+"/releases/download/v"+record["version"]+"/aftergrid-source.tar.gz"


def is_asset_host(url):
    from urllib.parse import urlsplit
    try:
        value=urlsplit(url)
        return (value.scheme=="https" and value.netloc=="release-assets.githubusercontent.com"
                and value.path.startswith("/") and not value.fragment)
    except ValueError:return False


class AssetRedirect(HTTPRedirectHandler):
    """Allow GitHub's one signed release asset CDN redirect only."""
    def __init__(self,origin):
        self.origin=origin
        self.used=False

    def redirect_request(self,req,fp,code,msg,headers,newurl):
        if self.used or req.full_url!=self.origin or not is_asset_host(newurl):
            raise ValueError("Unexpected release archive redirect")
        self.used=True
        return super().redirect_request(req,fp,code,msg,headers,newurl)


def download_archive(record,destination):
    """Stream the actual published core asset and reject any byte mismatch."""
    return _download_verified_asset(record,destination,asset_url(record))


def download_updater_archive(record,destination):
    """Download only an exact resolved updater artifact; never load or execute it."""
    return _download_verified_asset(record,destination,updater_asset_url(record))


def normalize_updater_download(record,source,output,*,temporary_dir=None):
    """Recheck approved gzip bytes and rebuild a tag-free Docker archive.

    source/output are seekable binary streams owned by private staging.
    Never load the original download. Discard partial output on failure.
    """
    import gzip
    import hashlib
    import tempfile
    try:from . import portable_image_archive
    except ImportError:import portable_image_archive
    validate_resolved_updater(record)
    source.seek(0,2)
    if source.tell()!=record["size"]:raise ValueError("Updater archive size differs from approval")
    source.seek(0)
    digest=hashlib.sha256()
    while chunk:=source.read(1024*1024):digest.update(chunk)
    if digest.hexdigest()!=record["archive_sha256"]:raise ValueError("Updater archive checksum differs from approval")
    source.seek(0)
    # The exact downloaded bytes are verified before expanding. Bound both
    # gzip expansion and reconstructed layer bytes in private staging.
    with tempfile.TemporaryFile(dir=temporary_dir) as raw:
        size=0
        try:
            with gzip.GzipFile(fileobj=source) as decoded:
                while chunk:=decoded.read(1024*1024):
                    size+=len(chunk)
                    if size>1024**3:raise ValueError("Expanded updater archive exceeds limit")
                    raw.write(chunk)
        except (OSError,EOFError) as exc:
            raise ValueError("Invalid updater gzip archive") from exc
        raw.seek(0)
        return portable_image_archive.normalize_updater(raw,output,
            image_id=record["image_id"],platform=record["platform"],
            version=record["version"],protocol=record["protocol"],temporary_dir=temporary_dir)


def _download_verified_asset(record,destination,origin):
    import hashlib
    from pathlib import Path
    destination=Path(destination)
    deadline=time.monotonic()+120
    created=False
    try:
        with open_release(origin, "application/octet-stream", lambda: AssetRedirect(origin),
                          10, deadline) as response:
            if (response.status!=200 or not (response.geturl()==origin or is_asset_host(response.geturl()))
                or response.headers.get("Content-Encoding","identity")!="identity"):
                raise ValueError("Unexpected archive response")
            length=response.headers.get("Content-Length")
            if length is not None and (not length.isdecimal() or int(length)!=record["size"]):
                raise ValueError("Published archive size differs from approval")
            digest=hashlib.sha256()
            size=0
            with destination.open("xb") as out:
                created=True
                destination.chmod(0o600)
                while True:
                    if time.monotonic()>deadline:raise ValueError("Release archive download timed out")
                    chunk=response.read1(min(1024*1024,record["size"]+1-size))
                    if not chunk:break
                    size+=len(chunk)
                    if size>record["size"]:raise ValueError("Release archive exceeds approved size")
                    digest.update(chunk)
                    out.write(chunk)
                if time.monotonic()>deadline or size!=record["size"] or digest.hexdigest()!=record["archive_sha256"]:
                    raise ValueError("Release archive integrity mismatch")
        return destination
    except (OSError,TransportError,ValueError):
        if created:destination.unlink(missing_ok=True)
        raise
