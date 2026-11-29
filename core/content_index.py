"""Content-only index validation shared with the core (standard library only).
A separate fixed path preserves the strict M1 theme index and old clients.
No network, filesystem operations, generic download destinations or execution.
"""
from datetime import date, datetime, timezone
import hashlib
import json
import math
import re
from urllib.parse import urlsplit

MAX_BYTES=1024*1024
IDENT=r"community\.[a-z0-9]+(?:[.-][a-z0-9]+)*"
VERSION=r"(?:0|[1-9][0-9]{0,5})(?:\.(?:0|[1-9][0-9]{0,5})){2}"
SHA=r"[a-f0-9]{64}"
COMMIT=r"[a-f0-9]{40}"
REGIONS={"sc","nc","ga","tn","va","fl","liechtenstein"}

def require(ok, message="Invalid content catalog"):
    if not ok:raise ValueError(message)

def fields(x,names):
    require(isinstance(x,dict) and set(x)==set(names.split()))

def match(x,pattern,limit=128):
    require(isinstance(x,str) and len(x)<=limit and re.fullmatch(pattern,x) is not None)

def integer(x,low,high):
    require(type(x) is int and low<=x<=high)

def text(x,limit):
    require(isinstance(x,str) and x.strip() and len(x)<=limit and not any(
        ord(c)<32 or 127<=ord(c)<=159 or 0xd800<=ord(c)<=0xdfff for c in x))

def version(x):
    match(x,VERSION)
    return tuple(map(int,x.split(".")))

def key(x):
    match(x["id"],IDENT,64)
    version(x["version"])
    return x["id"],x["version"]

def stamp(x):
    match(x,r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z")
    return datetime.strptime(x,"%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)

def canonical(x):
    return (json.dumps(x,sort_keys=True,ensure_ascii=True,separators=(",",":"),allow_nan=False)+"\n").encode("ascii")

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def validate_manifest(m,today=None):
    today=today or datetime.now(timezone.utc).date()
    fields(m,"schema_version id type version name description publisher license source_url compatibility attribution region languages category acquisition")
    integer(m["schema_version"],1,1)
    require(m["type"]=="content")
    key(m)
    for name,limit in (("name",48),("description",160),("publisher",100),("license",100),("attribution",512),("region",100)):
        text(m[name],limit)
    match(m["source_url"],r"https://[^\s]+",512)
    text(m["source_url"],512)
    u=urlsplit(m["source_url"])
    require(u.hostname and u.username is None and u.password is None)
    c=m["compatibility"]
    fields(c,"content_api core_min core_max_exclusive")
    integer(c["content_api"],1,1)
    require(version(c["core_min"])<version(c["core_max_exclusive"]))
    langs=m["languages"]
    require(isinstance(langs,list) and 1<=len(langs)<=16)
    for lang in langs:match(lang,r"[a-z]{3}",3)
    require(len(set(langs))==len(langs))
    a=m["acquisition"]
    require(isinstance(a,dict))
    kind=a.get("kind")
    if kind=="kiwix-zim":
        fields(a,"kind mode module key size_bytes sha256 upstream_date")
        require(a["mode"]=="exact" and a["module"]=="kiwix" and m["category"] in ("knowledge","education"))
        match(a["key"],r"/zim/[A-Za-z0-9_.-]+/[A-Za-z0-9][A-Za-z0-9_.-]{0,239}\.zim",400)
        require(not any(p in (".","..") for p in a["key"].split("/")))
        integer(a["size_bytes"],1,512*1024**3)
        match(a["sha256"],SHA)
        match(a["upstream_date"],r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
        require(date.fromisoformat(a["upstream_date"])<=today)
    elif kind=="protomaps-extract":
        fields(a,"kind mode module build bbox zoom")
        require(a["mode"]=="preset" and a["module"]=="maps" and m["category"]=="maps")
        match(a["build"],r"[0-9]{8}")
        d=datetime.strptime(a["build"],"%Y%m%d").date()
        require(d.year>=2024 and d<=today)
        integer(a["zoom"],0,15)
        bbox=a["bbox"]
        require(isinstance(bbox,list) and len(bbox)==4)
        require(all(type(v) in (int,float) and -180<=v<=180 and math.isfinite(v) for v in bbox))
        w,s,e,n=bbox
        require(-180<=w<e<=180 and -85<=s<n<=85 and e-w<=25 and n-s<=25 and (e-w)*(n-s)<=200)
    elif kind=="geofabrik-routing":
        fields(a,"kind mode module region")
        require(a["mode"]=="preset" and a["module"]=="routing" and m["category"]=="routing")
        require(isinstance(a["region"],str) and a["region"] in REGIONS)
    else:
        raise ValueError("Unsupported content importer")
    return m

def validate(index):
    fields(index,"catalog advisory")
    c,a=index["catalog"],index["advisory"]
    fields(c,"schema_version revision generated_at packages history")
    integer(c["schema_version"],1,1)
    integer(c["revision"],1,2147483647)
    stamp(c["generated_at"])
    for name,limit in (("packages",256),("history",4096)):
        require(isinstance(c[name],list) and len(c[name])<=limit)
    history={}
    for row in c["history"]:
        fields(row,"id version manifest_sha256")
        k=key(row)
        match(row["manifest_sha256"],SHA)
        require(k not in history)
        history[k]=row["manifest_sha256"]
    listed=set()
    for entry in c["packages"]:
        fields(entry,"manifest source_commit manifest_sha256")
        match(entry["source_commit"],COMMIT)
        match(entry["manifest_sha256"],SHA)
        m=validate_manifest(entry["manifest"])
        k=key(m)
        require(k not in listed and history.get(k)==entry["manifest_sha256"])
        # The approved source manifest must be canonical, so its byte identity is
        # independently checked by every client without a second metadata fetch.
        require(digest(canonical(m))==entry["manifest_sha256"],"Content manifest digest mismatch")
        listed.add(k)
    fields(a,"schema_version revision catalog_sha256 revoked")
    integer(a["schema_version"],1,1)
    integer(a["revision"],c["revision"],c["revision"])
    require(a["catalog_sha256"]==digest(canonical(c)))
    require(isinstance(a["revoked"],list) and len(a["revoked"])<=4096)
    revoked=set()
    for row in a["revoked"]:
        fields(row,"id version manifest_sha256 reason")
        k=key(row)
        text(row["reason"],240)
        match(row["manifest_sha256"],SHA)
        require(k not in listed and k not in revoked and history.get(k)==row["manifest_sha256"])
        revoked.add(k)
    require(len(canonical(index))<=MAX_BYTES)
    return index

def transition(old,new,*,publisher=False):
    validate(new)
    if old is None:
        if publisher:require(new["catalog"]["revision"]==1)
        return
    validate(old)
    a,b=old["catalog"],new["catalog"]
    if a["revision"]==b["revision"]:
        require(canonical(old)==canonical(new),"Content revision changed without advancing")
        return
    require(b["revision"]>a["revision"] and stamp(b["generated_at"])>stamp(a["generated_at"]),"Older content catalog refused")
    if publisher:require(b["revision"]==a["revision"]+1)
    prior={key(x):x["manifest_sha256"] for x in a["history"]}
    current={key(x):x["manifest_sha256"] for x in b["history"]}
    require(all(current.get(k)==v for k,v in prior.items()),"Content history changed")
    require({key(x) for x in old["advisory"]["revoked"]}<={key(x) for x in new["advisory"]["revoked"]},"Content revocation history changed")

def envelope(catalog,revoked):
    return validate({"catalog":catalog,"advisory":{"schema_version":1,"revision":catalog["revision"],
        "catalog_sha256":digest(canonical(catalog)),"revoked":revoked}})
