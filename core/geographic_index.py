"""Bounded, offline-first public Geofabrik discovery index.
Discovery only: no package-supplied URL is ever fetched by this module.
"""
import json
import re
import time
import unicodedata
import urllib.request
import urllib.error
from datetime import datetime,timezone

HOST="https://download.geofabrik.de"
INDEX=HOST+"/index-v1-nogeom.json"
MAX_BYTES=4*1024*1024
MAX_ROWS=2048
ID=re.compile(r"[a-zA-Z0-9_-]+(?:/[a-zA-Z0-9_-]+)*")
SEG=r"[a-z0-9][a-z0-9_-]{0,100}"

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def identifier(value):
    if not isinstance(value,str) or len(value)>160 or not ID.fullmatch(value):
        raise ValueError("Invalid geographic identifier")
    return value

def name(value):
    if not isinstance(value,str) or not value.strip() or len(value)>200 or any(unicodedata.category(c) in ("Cc","Cs","Cf") for c in value):
        raise ValueError("Invalid geographic name")
    return value

def public_path(url):
    # Accept legacy index links as metadata, normalize to the reviewed
    # current directory/filename layout. No arbitrary origin or path.
    if not isinstance(url,str) or len(url)>512 or not url.startswith(HOST+"/"):
        raise ValueError("Unsupported public extract URL")
    path=url[len(HOST)+1:]
    parts=path.split("/")
    if len(parts)>12 or len(parts)<2 or any(not re.fullmatch(SEG,p) for p in parts[:-1]):
        raise ValueError("Unsupported public extract path")
    match=re.fullmatch("("+SEG+")-latest\\.osm\\.pbf",parts[-1])
    if not match:raise ValueError("Unsupported public extract format")
    slug=match[1]
    if parts[-2]!=slug:parts.insert(-1,slug)
    return "/"+"/".join(parts)

def pairs(items):
    result={}
    for key,value in items:
        if key in result:raise ValueError("Duplicate geographic JSON field")
        result[key]=value
    return result

def parse(raw):
    if not isinstance(raw,bytes) or not 0<len(raw)<=MAX_BYTES:raise ValueError("Geographic index exceeds limit")
    # Explicit pre-parse nesting bound: the decoder recursion limit varies
    # by Python version. Ignore brackets inside JSON strings.
    depth=0
    quoted=escaped=False
    for char in raw:
        if quoted:
            if escaped:escaped=False
            elif char==92:escaped=True
            elif char==34:quoted=False
        elif char==34:quoted=True
        elif char in (91,123):
            depth+=1
            if depth>32:raise ValueError("Geographic index exceeds nesting limit")
        elif char in (93,125):depth-=1
    try:return json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda _: (_ for _ in ()).throw(ValueError("Invalid number")))
    except (UnicodeError,RecursionError) as exc:raise ValueError("Invalid geographic index") from exc

def codes(value):
    if value is None:return []
    if not isinstance(value,list) or len(value)>100:raise ValueError("Invalid region codes")
    if any(not isinstance(x,str) or not re.fullmatch(r"[A-Z]{2}(?:-[A-Z0-9]{1,6})?",x) for x in value):raise ValueError("Invalid region code")
    return sorted(set(value))

def normalize(data):
    if not isinstance(data,dict) or data.get("type")!="FeatureCollection" or not isinstance(data.get("features"),list):
        raise ValueError("Invalid geographic collection")
    features=data["features"]
    if not 1<=len(features)<=MAX_ROWS:raise ValueError("Invalid geographic record count")
    rows={}
    for feature in features:
        if not isinstance(feature,dict) or feature.get("type")!="Feature" or not isinstance(feature.get("properties"),dict):
            raise ValueError("Invalid geographic feature")
        p=feature["properties"]
        ident=identifier(p.get("id"))
        if ident in rows:raise ValueError("Duplicate geographic identifier")
        parent=p.get("parent")
        if parent is not None:parent=identifier(parent)
        urls=p.get("urls",{})
        if not isinstance(urls,dict):raise ValueError("Invalid geographic URLs")
        path=None
        # Non-downloadable records remain useful as hierarchy headings.
        if urls.get("pbf") is not None:
            try:path=public_path(urls["pbf"])
            except ValueError:pass
        rows[ident]={"id":ident,"name":name(p.get("name")),"parent":parent,
            "codes":sorted(set(codes(p.get("iso3166-1:alpha2"))+codes(p.get("iso3166-2")))),
            "path":path}
    for row in rows.values():
        seen={row["id"]}
        parent=row["parent"]
        hierarchy=[]
        while parent in rows:
            if parent in seen or len(seen)>16:raise ValueError("Invalid geographic hierarchy")
            seen.add(parent)
            hierarchy.append(rows[parent]["name"])
            parent=rows[parent]["parent"]
        row["hierarchy"]=list(reversed(hierarchy))
    if not any(r["path"] for r in rows.values()):raise ValueError("No supported public extracts")
    return sorted(rows.values(),key=lambda r:(r["name"].casefold(),r["id"]))

def header(value):
    return value if isinstance(value,str) and len(value)<=256 and all(32<=ord(c)<127 for c in value) else None

def fetch(etag=None,modified=None):
    headers={"Accept":"application/json","User-Agent":"AfterGrid geographic discovery"}
    if header(etag):headers["If-None-Match"]=etag
    if header(modified):headers["If-Modified-Since"]=modified
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    try:
        response=opener.open(urllib.request.Request(INDEX,headers=headers),timeout=8)
    except urllib.error.HTTPError as exc:
        try:
            if exc.code==304:return None
            raise
        finally:exc.close()
    with response:
        limit=time.monotonic()+20
        chunks=[]
        total=0
        while True:
            if time.monotonic()>limit:raise ValueError("Geographic index timed out")
            chunk=response.read(min(65536,MAX_BYTES+1-total))
            if not chunk:break
            total+=len(chunk)
            if total>MAX_BYTES:raise ValueError("Geographic index exceeds limit")
            chunks.append(chunk)
        raw=b"".join(chunks)
        rows=normalize(parse(raw))
        return rows,header(response.headers.get("ETag")),header(response.headers.get("Last-Modified"))

def cached(con):
    row=con.execute("SELECT rows_json,etag,modified,checked_at FROM geographic_index WHERE id=1").fetchone()
    if row is None:return None
    return {"rows":json.loads(row[0]),"etag":row[1],"modified":row[2],"checked_at":row[3]}

def refresh(db):
    with db() as con:old=cached(con)
    result=fetch(old["etag"] if old else None,old["modified"] if old else None)
    checked=datetime.now(timezone.utc).isoformat(timespec="seconds")
    if result is None and old is None:raise ValueError("No saved geographic index")
    rows,etag,modified=result if result is not None else (old["rows"],old["etag"],old["modified"])
    with db() as con:
        con.execute("INSERT INTO geographic_index VALUES(1,?,?,?,?) ON CONFLICT(id) DO UPDATE SET rows_json=excluded.rows_json,etag=excluded.etag,modified=excluded.modified,checked_at=excluded.checked_at",
            (json.dumps(rows,ensure_ascii=True,separators=(",",":")),etag,modified,checked))
    return len(rows)

def fold(value):
    return "".join(c for c in unicodedata.normalize("NFKD",value.casefold()) if not unicodedata.combining(c))

def search(rows,q="",offset=0,limit=30):
    terms=fold(q).split()
    ranked=[]
    for row in rows:
        label=fold(row["name"])
        hay=fold(" ".join([row["id"],row["name"],*row["hierarchy"],*row["codes"]]))
        if not all(t in hay for t in terms):continue
        rank=0 if fold(q) in (label,fold(row["id"]),*(fold(c) for c in row["codes"])) else 1 if label.startswith(fold(q)) else 2
        ranked.append((rank,label,row["id"],row))
    ranked.sort(key=lambda x:x[:3])
    return {"total":len(ranked),"offset":offset,"regions":[x[3] for x in ranked[offset:offset+limit]]}


def fallback():
    try:
        from .routing_downloads import REGIONS,url_for
    except ImportError:
        from routing_downloads import REGIONS,url_for
    return sorted([{"id":ident,"name":label,"parent":None,
        "codes":[ident.upper()] if len(ident)==2 else ["LI"],
        "path":public_path(url_for(ident)),
        "hierarchy":["North America","United States"] if len(ident)==2 else ["Europe"]}
        for ident,(label,_) in REGIONS.items()],key=lambda row:row["name"].casefold())
