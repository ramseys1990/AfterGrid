"""Bounded, offline-first public Geofabrik discovery index.
Discovery only: no package-supplied URL is ever fetched by this module.
"""
import json
import hashlib
import math
import re
import time
import unicodedata
import urllib.request
import urllib.error
from datetime import datetime,timezone,timedelta
from pathlib import Path

HOST="https://download.geofabrik.de"
INDEX=HOST+"/index-v1-nogeom.json"
MAX_BYTES=4*1024*1024
GEOMETRY_INDEX=HOST+"/index-v1.json"
GEOMETRY_MAX_BYTES=32*1024*1024
GEOMETRY_POINTS=2000000
OUTLINE_POINTS=250000
MAX_ROWS=2048
MARKETPLACE_PREFIX='aftergrid-marketplace:'
BUNDLED_PREFIX='aftergrid-bundled:'
BUNDLED_DIR=Path(__file__).resolve().parent/'geography'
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

def parse(raw,maximum=MAX_BYTES):
    if not isinstance(raw,bytes) or not 0<len(raw)<=maximum:raise ValueError("Geographic index exceeds limit")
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

def request_index(url,maximum,etag=None,modified=None):
    if url not in (INDEX,GEOMETRY_INDEX):raise ValueError("Unsupported geographic index")
    headers={"Accept":"application/json","User-Agent":"AfterGrid geographic discovery"}
    if header(etag):headers["If-None-Match"]=etag
    if header(modified):headers["If-Modified-Since"]=modified
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    try:
        response=opener.open(urllib.request.Request(url,headers=headers),timeout=8)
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
            chunk=response.read(min(65536,maximum+1-total))
            if not chunk:break
            total+=len(chunk)
            if total>maximum:raise ValueError("Geographic index exceeds limit")
            chunks.append(chunk)
        raw=b"".join(chunks)
        return parse(raw,maximum),header(response.headers.get("ETag")),header(response.headers.get("Last-Modified"))

def fetch(etag=None,modified=None):
    result=request_index(INDEX,MAX_BYTES,etag,modified)
    if result is None:return None
    data,etag,modified=result
    return normalize(data),etag,modified

def cached(con):
    row=con.execute("SELECT rows_json,etag,modified,checked_at FROM geographic_index WHERE id=1").fetchone()
    if row is None:return None
    return {"rows":json.loads(row[0]),"etag":row[1],"modified":row[2],"checked_at":row[3]}

def provider_headers(old):
    if old is None or str(old["etag"]).startswith((MARKETPLACE_PREFIX,BUNDLED_PREFIX)):
        return None,None
    return old["etag"],old["modified"]

def cache_origin(saved):
    if not saved:return "built-in"
    marker=str(saved["etag"])
    if marker.startswith(BUNDLED_PREFIX):return "bundled"
    return "marketplace" if marker.startswith(MARKETPLACE_PREFIX) else "geofabrik"

def marketplace_snapshot():
    try:
        from . import marketplace as m
    except ImportError:
        import marketplace as m
    commit=m.resolve_commit()
    m.match(commit,m.COMMIT)
    base=m.RAW_BASE+commit+"/geography/"
    meta=parse(m.fetch(base+"snapshot.json",4096),4096)
    size=validate_snapshot_manifest(meta)
    raw=m.fetch(base+"index.json",size)
    retrieved,rows,geometry=validate_snapshot(meta,raw)
    return commit,retrieved,rows,geometry


def validate_snapshot_manifest(meta):
    """Shared manifest contract for bundled and Marketplace source snapshots."""
    if not isinstance(meta,dict) or set(meta)!={"schema_version","source","license","retrieved_at","size_bytes","sha256"}:
        raise ValueError("Invalid geographic snapshot manifest")
    if type(meta["schema_version"]) is not int or meta["schema_version"]!=1 or meta["source"]!=GEOMETRY_INDEX or meta["license"]!="ODbL-1.0":
        raise ValueError("Unsupported geographic snapshot")
    size=meta["size_bytes"]
    if type(size) is not int or not 1<=size<=GEOMETRY_MAX_BYTES:
        raise ValueError("Invalid geographic snapshot size")
    if not isinstance(meta["sha256"],str) or not re.fullmatch(r"[a-f0-9]{64}",meta["sha256"]):
        raise ValueError("Invalid geographic snapshot digest")
    return size


def validate_snapshot(meta,raw):
    size=validate_snapshot_manifest(meta)
    try:
        value=meta["retrieved_at"]
        if not isinstance(value,str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z",value):raise ValueError("Invalid snapshot UTC timestamp")
        retrieved=datetime.strptime(value,"%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except (TypeError,ValueError):raise ValueError("Invalid geographic snapshot date") from None
    if retrieved>datetime.now(timezone.utc):
        raise ValueError("Geographic snapshot date is in the future")
    if len(raw)!=size or hashlib.sha256(raw).hexdigest()!=meta["sha256"]:
        raise ValueError("Geographic snapshot integrity check failed")
    data=parse(raw,GEOMETRY_MAX_BYTES)
    rows=normalize(data)
    geometry=boundaries(data)
    if len(rows)<=100 or len(geometry)<=100:
        raise ValueError("Incomplete geographic snapshot")
    return retrieved,rows,geometry


def seed_bundled(db,directory=BUNDLED_DIR):
    """Import a verified shipped snapshot atomically; never fetch at startup."""
    directory=Path(directory)
    try:
        with (directory/"snapshot.json").open("rb") as stream:meta=parse(stream.read(4097),4096)
        size=validate_snapshot_manifest(meta)
        with (directory/"index.json").open("rb") as stream:raw=stream.read(size+1)
        retrieved,rows,geometry=validate_snapshot(meta,raw)
    except (OSError,ValueError,TypeError,OverflowError):return False
    marker=BUNDLED_PREFIX+meta["sha256"]
    checked=retrieved.isoformat(timespec="seconds")
    with db() as con:
        con.execute("BEGIN IMMEDIATE")
        old_catalog,old_geometry=cached(con),cached_boundaries(con)
        # Fill missing components, and replace older seed/provider data only
        # when the paired snapshot is at least as recent as both. Never
        # overwrite a newer saved catalog or boundary with an older release.
        if any(old and datetime.fromisoformat(old["checked_at"])>retrieved for old in (old_catalog,old_geometry)):
            return False
        if all(old and datetime.fromisoformat(old["checked_at"])>=retrieved for old in (old_catalog,old_geometry)):
            return False
        for table,column,value in (("geographic_index","rows_json",rows),("geographic_boundaries","geometry_json",geometry)):
            con.execute(f"INSERT INTO {table} VALUES(1,?,?,?,?) ON CONFLICT(id) DO UPDATE SET {column}=excluded.{column},etag=excluded.etag,modified=excluded.modified,checked_at=excluded.checked_at",
                        (json.dumps(value,ensure_ascii=True,separators=(",",":")),marker,None,checked))
    return True


def refresh_marketplace(db):
    commit,retrieved,rows,geometry=marketplace_snapshot()
    marker=MARKETPLACE_PREFIX+commit
    checked=retrieved.isoformat(timespec="seconds")
    # Never overwrite a newer local catalog or geometry on provider outage.
    # Both tables are published together within one existing transaction.
    with db() as con:
        con.execute("BEGIN IMMEDIATE")
        for old in (cached(con),cached_boundaries(con)):
            if old and datetime.fromisoformat(old["checked_at"])>retrieved:
                raise ValueError("Newer saved geographic data retained")
        con.execute("INSERT INTO geographic_index VALUES(1,?,?,?,?) ON CONFLICT(id) DO UPDATE SET rows_json=excluded.rows_json,etag=excluded.etag,modified=excluded.modified,checked_at=excluded.checked_at",
                    (json.dumps(rows,ensure_ascii=True,separators=(",",":")),marker,None,checked))
        con.execute("INSERT INTO geographic_boundaries VALUES(1,?,?,?,?) ON CONFLICT(id) DO UPDATE SET geometry_json=excluded.geometry_json,etag=excluded.etag,modified=excluded.modified,checked_at=excluded.checked_at",
                    (json.dumps(geometry,ensure_ascii=True,separators=(",",":")),marker,None,checked))
    return len(rows),len(geometry)

def scheduled_refresh(db,now=None):
    """One weekly full-index refresh using the existing portal scheduler.

    Persist a daily retry before networking so an outage or restart cannot
    cause a tight loop. Only run after owner setup. Keep both saved tables
    unchanged on a failed provider fetch or validation.
    """
    now=now or datetime.now(timezone.utc)
    with db() as con:
        con.execute("BEGIN IMMEDIATE")
        if con.execute("SELECT 1 FROM admin WHERE id=1").fetchone() is None:return False
        row=con.execute("SELECT next_at FROM geographic_refresh WHERE id=1").fetchone()
        if row and datetime.fromisoformat(row[0])>now:return False
        if row is None:
            saved=cached(con)
            bounds=cached_boundaries(con)
            if saved and bounds:
                due=min(datetime.fromisoformat(saved["checked_at"]),datetime.fromisoformat(bounds["checked_at"]))+timedelta(days=7)
                if due>now:
                    con.execute("INSERT INTO geographic_refresh VALUES(1,?)",(due.isoformat(),))
                    return False
        con.execute("INSERT INTO geographic_refresh VALUES(1,?) ON CONFLICT(id) DO UPDATE SET next_at=excluded.next_at",((now+timedelta(days=1)).isoformat(),))
    try:
        fetched=request_index(GEOMETRY_INDEX,GEOMETRY_MAX_BYTES)
        if fetched is None:return False
        data,etag,modified=fetched
        rows=normalize(data)
        geometry=boundaries(data)
        if len(rows)<=100 or len(geometry)<=100:raise ValueError("Incomplete geographic index")
        checked=datetime.now(timezone.utc).isoformat(timespec="seconds")
        with db() as con:
            con.execute("BEGIN IMMEDIATE")
            if any(old and datetime.fromisoformat(old["checked_at"])>datetime.fromisoformat(checked) for old in (cached(con),cached_boundaries(con))):
                return False
            for table,column,value in (("geographic_index","rows_json",rows),("geographic_boundaries","geometry_json",geometry)):
                con.execute(f"INSERT INTO {table} VALUES(1,?,?,?,?) ON CONFLICT(id) DO UPDATE SET {column}=excluded.{column},etag=excluded.etag,modified=excluded.modified,checked_at=excluded.checked_at",
                            (json.dumps(value,ensure_ascii=True,separators=(",",":")),etag,modified,checked))
            con.execute("UPDATE geographic_refresh SET next_at=? WHERE id=1",((now+timedelta(days=7)).isoformat(),))
    except (OSError,ValueError,TypeError,OverflowError):
        return False
    return True


def refresh(db):
    with db() as con:old=cached(con)
    try:result=fetch(*provider_headers(old))
    except OSError:
        return refresh_marketplace(db)[0]
    checked=datetime.now(timezone.utc).isoformat(timespec="seconds")
    if result is None and old is None:raise ValueError("No saved geographic index")
    rows,etag,modified=result if result is not None else (old["rows"],old["etag"],old["modified"])
    with db() as con:
        con.execute("INSERT INTO geographic_index VALUES(1,?,?,?,?) ON CONFLICT(id) DO UPDATE SET rows_json=excluded.rows_json,etag=excluded.etag,modified=excluded.modified,checked_at=excluded.checked_at",
            (json.dumps(rows,ensure_ascii=True,separators=(",",":")),etag,modified,checked))
    return len(rows)

def fold(value):
    return "".join(c for c in unicodedata.normalize("NFKD",value.casefold()) if not unicodedata.combining(c))

VIEWPORTS={"world":(-180,-85,180,85),"us":(-130,20,-60,55),
           "southeast":(-91,24,-73,39),"europe":(-15,30,45,72)}

def viewport_rows(rows,geometry,viewport):
    """Filter cached bounds before pagination, not by approximate polygon membership."""
    w,s,e,n=VIEWPORTS[viewport]
    visible=[]
    unknown=0
    for row in rows:
        item=geometry.get(row["id"])
        if item is None:
            unknown+=1
            continue
        a,b,c,d=item["bbox"]
        if a<e and c>w and b<n and d>s:
            visible.append(row)
    return visible,unknown

def search(rows,q="",offset=0,limit=30):
    query=fold(q).strip()
    terms=query.split()
    ranked=[]
    for row in rows:
        label=fold(row["name"])
        codes=[fold(c) for c in row["codes"]]
        # Match a US state abbreviation exactly, alongside other exact
        # provider codes; never equate unrelated countries with a state.
        aliases=[c[3:] for c in codes if c.startswith("us-") and len(c)==5]
        exact=query in (label,fold(row["id"]),*codes,*aliases)
        hay=fold(" ".join([row["id"],row["name"],*row["hierarchy"],*row["codes"],*aliases]))
        if not exact and not all(t in hay for t in terms):continue
        rank=0 if exact else 1 if label.startswith(query) else 2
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


def boundaries(data):
    # Validate full provider geometry, retain exact bounds and a bounded visual
    # outline. The simplified outline is not a legal boundary or tile coverage.
    rows=normalize(data)
    known={r["id"] for r in rows}
    result={}
    total=output=0
    for feature in data["features"]:
        ident=feature["properties"]["id"]
        g=feature.get("geometry")
        if g is None:continue
        if not isinstance(g,dict) or g.get("type") not in ("Polygon","MultiPolygon"):
            raise ValueError("Unsupported geographic boundary")
        polygons=g.get("coordinates")
        if g["type"]=="Polygon":polygons=[polygons]
        if not isinstance(polygons,list) or not 1<=len(polygons)<=4096:raise ValueError("Invalid geographic polygons")
        west,south,east,north=180,90,-180,-90
        outline=[]
        for polygon in polygons:
            if not isinstance(polygon,list) or not 1<=len(polygon)<=4096:raise ValueError("Invalid geographic rings")
            rendered=[]
            for ring in polygon:
                if not isinstance(ring,list) or len(ring)<4:raise ValueError("Invalid geographic ring")
                total+=len(ring)
                if total>GEOMETRY_POINTS:raise ValueError("Geographic geometry exceeds point budget")
                if ring[0]!=ring[-1]:raise ValueError("Unclosed geographic ring")
                stride=max(1,math.ceil((len(ring)-1)/96))
                points=[]
                for i,p in enumerate(ring):
                    if not isinstance(p,list) or len(p)!=2 or any(type(v) not in (int,float) or not -180<=v<=180 or not math.isfinite(v) for v in p) or not -90<=p[1]<=90:
                        raise ValueError("Invalid geographic coordinates")
                    x,y=p
                    west=min(west,x);east=max(east,x);south=min(south,y);north=max(north,y)
                    if i%stride==0 and i<len(ring)-1:points.append([round(x,5),round(y,5)])
                if len(points)>=3:
                    points.append(points[0])
                    output+=len(points)
                    if output>OUTLINE_POINTS:raise ValueError("Geographic outline exceeds point budget")
                    rendered.append(points)
            if rendered:outline.append(rendered)
        if west<east and south<north and outline:
            result[ident]={"bbox":[west,south,east,north],"polygons":outline}
    if not result or not set(result)<=known:raise ValueError("No geographic boundaries")
    return result

def cached_boundaries(con):
    row=con.execute("SELECT geometry_json,etag,modified,checked_at FROM geographic_boundaries WHERE id=1").fetchone()
    if row is None:return None
    return {"geometry":json.loads(row[0]),"etag":row[1],"modified":row[2],"checked_at":row[3]}

def refresh_boundaries(db):
    with db() as con:old=cached_boundaries(con)
    try:fetched=request_index(GEOMETRY_INDEX,GEOMETRY_MAX_BYTES,*provider_headers(old))
    except OSError:
        return refresh_marketplace(db)[1]
    if fetched is None:
        if old is None:raise ValueError("No saved geographic boundaries")
        geometry,etag,modified=old["geometry"],old["etag"],old["modified"]
    else:
        data,etag,modified=fetched
        geometry=boundaries(data)
    checked=datetime.now(timezone.utc).isoformat(timespec="seconds")
    with db() as con:
        con.execute("INSERT INTO geographic_boundaries VALUES(1,?,?,?,?) ON CONFLICT(id) DO UPDATE SET geometry_json=excluded.geometry_json,etag=excluded.etag,modified=excluded.modified,checked_at=excluded.checked_at",
            (json.dumps(geometry,ensure_ascii=True,separators=(",",":")),etag,modified,checked))
    return len(geometry)
