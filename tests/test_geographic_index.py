import copy
import json
from fastapi.testclient import TestClient
import pytest
from core import geographic_index as g
from core.app import create_app

PATH="/api/admin/geography"
ORIGIN={"Origin":"http://testserver"}
CREDS={"username":"admin","password":"disposable test password"}

def feature(ident,name,parent=None,url=None,codes=None):
    return {"type":"Feature","geometry":None,"properties":{"id":ident,"name":name,"parent":parent,
        "urls":{"pbf":url} if url else {},"iso3166-2":codes or []}}

def fixture():
    return {"type":"FeatureCollection","features":[
        feature("north-america","North America"),
        feature("us","United States","north-america"),
        feature("us/sc","South Carolina","us",g.HOST+"/north-america/us/south-carolina/south-carolina-latest.osm.pbf",["US-SC"]),
        feature("us/nc","North Carolina","us",g.HOST+"/north-america/us/north-carolina-latest.osm.pbf",["US-NC"]),
        feature("europe","Europe"),
        feature("example","Québec","missing-parent",g.HOST+"/north-america/canada/quebec-latest.osm.pbf"),
        feature("invalid","Unsupported","europe","https://evil.invalid/europe/file-latest.osm.pbf")]}

def test_index_search():
    rows=g.normalize(g.parse(json.dumps(fixture()).encode()))
    result=g.search(rows,"United States Carolina")
    assert result["total"]==2
    assert g.search(rows,"US-SC")["regions"][0]["id"]=="us/sc"
    assert g.search(rows,"quebec")["regions"][0]["name"]=="Québec"
    assert g.search(rows,"invalid")["regions"][0]["path"] is None
    assert g.search(rows,"North Carolina")["regions"][0]["path"]=="/north-america/us/north-carolina/north-carolina-latest.osm.pbf"
    assert g.search(rows,"",0,2)["total"]==7
    assert len(g.search(rows,"",2,2)["regions"])==2

@pytest.mark.parametrize("url",[
    "https://evil.invalid/europe/liechtenstein-latest.osm.pbf",
    "http://download.geofabrik.de/europe/liechtenstein-latest.osm.pbf",
    g.HOST+":443/europe/liechtenstein-latest.osm.pbf",
    g.HOST+"/europe/../liechtenstein-latest.osm.pbf",
    g.HOST+"/europe/%2e%2e/liechtenstein-latest.osm.pbf",
    g.HOST+"/europe/liechtenstein-latest.osm.pbf?x=1",
    g.HOST+"/europe/liechtenstein-latest.osh.pbf",
    g.HOST+"/europe/liechtenstein-260101.osm.pbf",
])
def test_reject_unapproved_provider_paths(url):
    with pytest.raises(ValueError):g.public_path(url)

def test_invalid_index():
    doc=fixture()
    bad=copy.deepcopy(doc);bad["features"].append(bad["features"][0])
    with pytest.raises(ValueError):g.normalize(bad)
    bad=copy.deepcopy(doc);bad["features"][0]["properties"]["parent"]="us/sc"
    with pytest.raises(ValueError):g.normalize(bad)
    with pytest.raises(ValueError):g.parse(b'{"features":[],"features":[]}')
    with pytest.raises(ValueError):g.parse(b"x"*(g.MAX_BYTES+1))
    with pytest.raises(ValueError):g.parse(b'['*3000+b']'*3000)
    with pytest.raises(ValueError):g.normalize({"type":"FeatureCollection","features":[]})

def test_cache_and_admin_guards(tmp_path,monkeypatch):
    # These tests start without a bundled snapshot to exercise the fallback path.
    monkeypatch.setattr(g,"seed_bundled",lambda db:False)
    (tmp_path/"setup-token").write_text("token")
    calls=[]
    rows=g.normalize(fixture())
    active={"result":(rows,'"v1"',"Sat, 28 Nov 2026 12:00:00 GMT")}
    def fetch(etag=None,modified=None):
        calls.append((etag,modified))
        if active["result"]=="error":raise ValueError("bad upstream")
        return active["result"]
    monkeypatch.setattr(g,"fetch",fetch)
    with TestClient(create_app(tmp_path)) as client:
        assert client.get(PATH).status_code==401
        assert client.post(PATH+"/refresh",headers=ORIGIN).status_code==401
        assert client.post("/api/setup",json={**CREDS,"token":"token","server_name":"Test"},headers=ORIGIN).status_code==201
        fallback=client.get(PATH,params={"q":"South Carolina"}).json()
        assert fallback["source"]=="built-in" and fallback["regions"][0]["id"]=="sc"
        assert not calls
        assert client.post(PATH+"/refresh").status_code==403
        assert client.post(PATH+"/refresh",headers=ORIGIN).status_code==200
        saved=client.get(PATH,params={"q":"South Carolina"}).json()
        assert saved["source"]=="cached" and saved["regions"][0]["id"]=="us/sc"
        assert calls==[(None,None)]
        active["result"]=None
        assert client.post(PATH+"/refresh",headers=ORIGIN).status_code==200
        assert calls[-1][0]=='"v1"'
        active["result"]="error"
        assert client.post(PATH+"/refresh",headers=ORIGIN).status_code==502
        assert client.get(PATH,params={"q":"South Carolina"}).json()["regions"]==saved["regions"]
        assert client.get(PATH,params={"limit":1000}).status_code==400
    monkeypatch.setenv("AFTERGRID_RECOVERY_OFFLINE","1")
    with TestClient(create_app(tmp_path)) as client:
        assert client.post("/api/login",json=CREDS,headers=ORIGIN).status_code==200
        before=len(calls)
        result=client.get(PATH,params={"q":"South Carolina"}).json()
        assert result["regions"]==saved["regions"] and result["refresh_allowed"] is False
        assert client.post(PATH+"/refresh",headers=ORIGIN).status_code==409
        assert len(calls)==before


def geometry_fixture():
    doc=fixture()
    doc["features"][2]["geometry"]={"type":"MultiPolygon","coordinates":[[[[-83,32],[-79,32],[-79,35],[-83,35],[-83,32]]]]}
    return doc

def test_boundary_validation():
    doc=geometry_fixture()
    result=g.boundaries(doc)
    assert result["us/sc"]["bbox"]==[-83,32,-79,35]
    assert result["us/sc"]["polygons"][0][0][0]==result["us/sc"]["polygons"][0][0][-1]
    bad=copy.deepcopy(doc);bad["features"][2]["geometry"]["coordinates"][0][0][1]=[181,32]
    with pytest.raises(ValueError):g.boundaries(bad)
    bad=copy.deepcopy(doc);bad["features"][2]["geometry"]["coordinates"][0][0][-1]=[-82,32]
    with pytest.raises(ValueError):g.boundaries(bad)

def test_saved_boundary_api(tmp_path,monkeypatch):
    # These tests start without a bundled snapshot to exercise the fallback path.
    monkeypatch.setattr(g,"seed_bundled",lambda db:False)
    (tmp_path/"setup-token").write_text("token")
    rows=g.normalize(fixture())
    monkeypatch.setattr(g,"fetch",lambda *args:(rows,None,None))
    monkeypatch.setattr(g,"request_index",lambda *args:(geometry_fixture(),None,None))
    with TestClient(create_app(tmp_path)) as client:
        assert client.get(PATH+"/boundary",params={"id":"us/sc"}).status_code==401
        assert client.post("/api/setup",json={**CREDS,"token":"token","server_name":"Test"},headers=ORIGIN).status_code==201
        assert client.get(PATH+"/boundary",params={"id":"us/sc"}).status_code==404
        assert client.post(PATH+"/refresh",headers=ORIGIN).status_code==200
        assert client.post(PATH+"/boundaries/refresh").status_code==403
        assert client.post(PATH+"/boundaries/refresh",headers=ORIGIN).status_code==200
        assert client.get(PATH+"/boundary",params={"id":"us/sc"}).json()["bbox"]==[-83,32,-79,35]
        assert client.get(PATH+"/boundary",params={"id":"../bad"}).status_code==400
    monkeypatch.setenv("AFTERGRID_RECOVERY_OFFLINE","1")
    with TestClient(create_app(tmp_path)) as client:
        assert client.post("/api/login",json=CREDS,headers=ORIGIN).status_code==200
        assert client.get(PATH+"/boundary",params={"id":"us/sc"}).json()["bbox"]==[-83,32,-79,35]
        assert client.post(PATH+"/boundaries/refresh",headers=ORIGIN).status_code==409


def test_geographic_cache_survives_private_core_export_and_offline_restore(tmp_path, monkeypatch):
    import shutil
    import sqlite3
    from core.backup_export import export_database
    original = tmp_path / "original"
    original.mkdir()
    (original / "setup-token").write_text("token")
    rows = g.normalize(fixture())
    monkeypatch.setattr(g, "fetch", lambda *args: (rows, '"fixture"', None))
    with TestClient(create_app(original)) as client:
        assert client.post("/api/setup", json={**CREDS, "token":"token",
            "server_name":"Original"}, headers=ORIGIN).status_code == 201
        assert client.post(PATH+"/refresh", headers=ORIGIN).status_code == 200
        expected = client.get(PATH, params={"q":"Carolina"}).json()
        assert expected["total"] == 2
    exported = export_database(original, 1)
    with sqlite3.connect(exported / "core.sqlite3") as db:
        assert db.execute("SELECT count(*) FROM sessions").fetchone()[0] == 0
        assert db.execute("SELECT count(*) FROM geographic_index").fetchone()[0] == 1
    restored = tmp_path / "restored"
    restored.mkdir()
    shutil.copyfile(exported / "core.sqlite3", restored / "core.sqlite3")
    monkeypatch.setenv("AFTERGRID_RECOVERY_OFFLINE", "1")
    monkeypatch.setattr(g, "fetch", lambda *args: pytest.fail("No upstream request during offline recovery"))
    with TestClient(create_app(restored)) as client:
        assert client.get(PATH).status_code == 401
        assert client.post("/api/login", json=CREDS, headers=ORIGIN).status_code == 200
        result = client.get(PATH, params={"q":"Carolina"}).json()
        for key in ("regions", "total", "source", "checked_at"):
            assert result[key] == expected[key]
        assert result["refresh_allowed"] is False
        assert client.post(PATH+"/refresh", headers=ORIGIN).status_code == 409
    with sqlite3.connect(original / "core.sqlite3") as db:
        assert db.execute("SELECT count(*) FROM geographic_index").fetchone()[0] == 1


def test_short_state_code_matches_exact_subdivision_alias():
    rows=g.normalize(fixture())
    result=g.search(rows,"  SC  ")
    assert result["regions"][0]["id"]=="us/sc"
    assert g.search(rows,"NC")["regions"][0]["id"]=="us/nc"
    assert g.search(rows,"US-SC")["regions"][0]["id"]=="us/sc"


def test_marketplace_snapshot_pinned_hash_and_native_validation(monkeypatch):
    from core import marketplace as m
    import hashlib
    from datetime import datetime,timezone
    doc=geometry_fixture()
    # Full snapshot threshold: distinct valid regions, all with real
    # fixture geometry. No network or arbitrary destinations.
    for i in range(110):
        row=feature("fixture-"+str(i),"Fixture "+str(i),url=g.HOST+"/europe/fixture-"+str(i)+"-latest.osm.pbf")
        row["geometry"]=copy.deepcopy(doc["features"][2]["geometry"])
        doc["features"].append(row)
    raw=json.dumps(doc).encode()
    commit="a"*40
    meta={"schema_version":1,"source":g.GEOMETRY_INDEX,"license":"ODbL-1.0",
          "retrieved_at":datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
          "size_bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
    monkeypatch.setattr(m,"resolve_commit",lambda:commit)
    requests=[]
    def fetch(url,limit):
        requests.append(url)
        assert url.startswith(m.RAW_BASE+commit+"/geography/")
        return json.dumps(meta).encode() if url.endswith("/snapshot.json") else raw
    monkeypatch.setattr(m,"fetch",fetch)
    assert g.marketplace_snapshot()[0]==commit
    assert len(requests)==2
    meta["sha256"]="0"*64
    with pytest.raises(ValueError,match="integrity"):g.marketplace_snapshot()


def test_provider_outage_uses_marketplace_and_retains_newer_cache(tmp_path,monkeypatch):
    # These tests start without a bundled snapshot to exercise the fallback path.
    monkeypatch.setattr(g,"seed_bundled",lambda db:False)
    from datetime import datetime,timezone,timedelta
    rows=g.normalize(fixture())
    geometry=g.boundaries(geometry_fixture())
    retrieved=datetime.now(timezone.utc)-timedelta(days=2)
    monkeypatch.setattr(g,"marketplace_snapshot",lambda:("a"*40,retrieved,rows,geometry))
    def unavailable(*args):raise OSError("network unavailable")
    monkeypatch.setattr(g,"fetch",unavailable)
    (tmp_path/"setup-token").write_text("token")
    with TestClient(create_app(tmp_path)) as client:
        assert client.post("/api/setup",json={**CREDS,"token":"token","server_name":"Test"},headers=ORIGIN).status_code==201
        assert client.post(PATH+"/refresh",headers=ORIGIN).status_code==200
        cached=client.get(PATH,params={"q":"South Carolina"}).json()
        assert cached["catalog_origin"]=="marketplace" and cached["regions"][0]["id"]=="us/sc"
        assert client.get(PATH+"/boundary",params={"id":"us/sc"}).status_code==200
        calls=[]
        def direct(etag,modified):
            calls.append((etag,modified))
            return rows,'"direct"',None
        monkeypatch.setattr(g,"fetch",direct)
        assert client.post(PATH+"/refresh",headers=ORIGIN).status_code==200
        assert calls==[(None,None)]
        newer=client.get(PATH,params={"q":"South Carolina"}).json()
        assert newer["catalog_origin"]=="geofabrik"
        monkeypatch.setattr(g,"fetch",unavailable)
        assert client.post(PATH+"/refresh",headers=ORIGIN).status_code==502
        assert client.get(PATH,params={"q":"South Carolina"}).json()==newer


def test_viewport_search_filters_before_pagination(tmp_path,monkeypatch):
    (tmp_path/"setup-token").write_text("token")
    doc=geometry_fixture()
    doc["features"][3]["geometry"]={"type":"Polygon","coordinates":[[[-84,35],[-75,35],[-75,37],[-84,37],[-84,35]]]}
    doc["features"][5]["geometry"]={"type":"Polygon","coordinates":[[[-79,45],[-66,45],[-66,51],[-79,51],[-79,45]]]}
    rows=g.normalize(doc)
    monkeypatch.setattr(g,"fetch",lambda *args:(rows,None,None))
    monkeypatch.setattr(g,"request_index",lambda *args:(doc,None,None))
    with TestClient(create_app(tmp_path)) as client:
        assert client.post("/api/setup",json={**CREDS,"token":"token","server_name":"Test"},headers=ORIGIN).status_code==201
        assert client.post(PATH+"/refresh",headers=ORIGIN).status_code==200
        assert client.post(PATH+"/boundaries/refresh",headers=ORIGIN).status_code==200
        p=client.get(PATH,params={"viewport":"southeast","limit":1}).json()
        assert p["total"]==2 and p["regions"][0]["id"]=="us/nc"
        assert p["unknown_bounds"]==len(rows)-3
        p=client.get(PATH,params={"viewport":"southeast","limit":1,"offset":1}).json()
        assert p["regions"][0]["id"]=="us/sc"
        assert client.get(PATH,params={"viewport":"europe"}).json()["total"]==0
        assert client.get(PATH,params={"viewport":"bad"}).status_code==400
        assert client.get(PATH,params={"q":"Quebec"}).json()["total"]==1


def test_bundled_seed_offline_startup_and_newer_cache(tmp_path,monkeypatch):
    from datetime import datetime,timezone,timedelta
    import hashlib
    import sqlite3
    directory=tmp_path/"seed"
    directory.mkdir()
    doc=geometry_fixture()
    for i in range(110):
        item=feature("seed-"+str(i),"Seed "+str(i),url=g.HOST+"/europe/seed-"+str(i)+"-latest.osm.pbf")
        item["geometry"]=copy.deepcopy(doc["features"][2]["geometry"])
        doc["features"].append(item)
    raw=json.dumps(doc).encode()
    retrieved=datetime.now(timezone.utc)-timedelta(days=3)
    meta={"schema_version":1,"source":g.GEOMETRY_INDEX,"license":"ODbL-1.0",
          "retrieved_at":retrieved.strftime("%Y-%m-%dT%H:%M:%SZ"),
          "size_bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
    (directory/"index.json").write_bytes(raw)
    (directory/"snapshot.json").write_text(json.dumps(meta))
    actual_seed=g.seed_bundled
    monkeypatch.setattr(g,"seed_bundled",lambda db:actual_seed(db,directory))
    def offline(*args,**kwargs):
        raise AssertionError("No network required for seed or search")
    monkeypatch.setattr(g,"request_index",offline)
    monkeypatch.setattr(g,"marketplace_snapshot",offline)
    state=tmp_path/"state"
    state.mkdir()
    (state/"setup-token").write_text("token")
    with TestClient(create_app(state)) as client:
        assert client.post("/api/setup",json={**CREDS,"token":"token","server_name":"Test"},headers=ORIGIN).status_code==201
        result=client.get(PATH,params={"q":"South Carolina"}).json()
        assert result["catalog_origin"]=="bundled"
        assert datetime.fromisoformat(result["checked_at"])==datetime.fromisoformat(meta["retrieved_at"])
        assert result["regions"][0]["id"]=="us/sc"
        assert client.get(PATH+"/boundary",params={"id":"us/sc"}).status_code==200
    with sqlite3.connect(state/"core.sqlite3") as con:
        assert g.provider_headers(g.cached(con))==(None,None)
        newer=datetime.now(timezone.utc).isoformat(timespec="seconds")
        con.execute("UPDATE geographic_index SET etag=?,checked_at=?",('"newer"',newer))
    with TestClient(create_app(state)):
        with sqlite3.connect(state/"core.sqlite3") as con:
            assert g.cached(con)["etag"]=='"newer"'
            assert g.cached(con)["checked_at"]==newer
    (directory/"index.json").write_bytes(b"invalid")
    with TestClient(create_app(state)):
        with sqlite3.connect(state/"core.sqlite3") as con:
            assert g.cached(con)["etag"]=='"newer"'
            assert g.cached_boundaries(con)["etag"].startswith(g.BUNDLED_PREFIX)


def test_weekly_geographic_refresh_keeps_cache_on_outage(tmp_path,monkeypatch):
    import sqlite3
    from contextlib import contextmanager
    from datetime import datetime,timezone,timedelta
    @contextmanager
    def db():
        with sqlite3.connect(tmp_path/"geo.db") as con:
            yield con
    with db() as con:
        con.executescript("""
        CREATE TABLE admin(id INTEGER PRIMARY KEY);
        CREATE TABLE geographic_index(id INTEGER PRIMARY KEY,rows_json,etag,modified,checked_at);
        CREATE TABLE geographic_boundaries(id INTEGER PRIMARY KEY,geometry_json,etag,modified,checked_at);
        CREATE TABLE geographic_refresh(id INTEGER PRIMARY KEY,next_at);
        """)
    doc=geometry_fixture()
    for i in range(110):
        item=feature("weekly-"+str(i),"Weekly "+str(i),url=g.HOST+"/europe/weekly-"+str(i)+"-latest.osm.pbf")
        item["geometry"]=copy.deepcopy(doc["features"][2]["geometry"])
        doc["features"].append(item)
    now=datetime.now(timezone.utc)
    calls=[]
    def fetch(*args):
        calls.append(args)
        return doc,'"provider"',None
    monkeypatch.setattr(g,"request_index",fetch)
    assert not g.scheduled_refresh(db,now)
    assert not calls
    with db() as con:con.execute("INSERT INTO admin VALUES(1)")
    assert g.scheduled_refresh(db,now)
    assert len(calls)==1
    with db() as con:
        original=(g.cached(con),g.cached_boundaries(con))
        assert datetime.fromisoformat(con.execute("SELECT next_at FROM geographic_refresh").fetchone()[0])==now+timedelta(days=7)
    assert not g.scheduled_refresh(db,now+timedelta(days=6))
    assert len(calls)==1
    def outage(*args):
        calls.append(args)
        raise OSError("offline")
    monkeypatch.setattr(g,"request_index",outage)
    assert not g.scheduled_refresh(db,now+timedelta(days=7))
    assert not g.scheduled_refresh(db,now+timedelta(days=7,hours=1))
    assert len(calls)==2
    with db() as con:
        assert (g.cached(con),g.cached_boundaries(con))==original
        assert datetime.fromisoformat(con.execute("SELECT next_at FROM geographic_refresh").fetchone()[0])==now+timedelta(days=8)



@pytest.mark.parametrize("slug",["us-midwest","us-northeast","us-pacific","us-south","us-west"])
def test_official_combined_us_pbf_links(slug):
    # Official US overview links to the PBF outside the /us/ page hierarchy.
    path=f"/north-america/{slug}/{slug}-latest.osm.pbf"
    assert g.public_path(g.HOST+path)==path
    assert g.public_path(g.HOST+f"/north-america/{slug}-latest.osm.pbf")==path
    from core.routing_downloads import catalog_region, url_for
    assert url_for(catalog_region({"id":slug,"name":slug,"path":path}))==g.HOST+path



def test_map_pack_estimate_initializes_missing_boundaries(tmp_path,monkeypatch):
    from core.map_downloads import MapDownloads
    (tmp_path/"setup-token").write_text("token")
    monkeypatch.setattr(g,"fetch",lambda *args:(g.normalize(fixture()),None,None))
    calls=[]
    def request(*args):
        calls.append(args)
        return geometry_fixture(),None,None
    monkeypatch.setattr(g,"request_index",request)
    estimates=[]
    monkeypatch.setattr(MapDownloads,"estimate_pack",lambda self,build,zoom,regions:estimates.append((build,zoom,regions)) or "a"*32)
    with TestClient(create_app(tmp_path)) as client:
        assert client.post("/api/setup",json={**CREDS,"token":"token","server_name":"Test"},headers=ORIGIN).status_code==201
        assert client.post(PATH+"/refresh",headers=ORIGIN).status_code==200
        endpoint="/api/admin/maps/pack-estimate"
        assert client.post(endpoint,json={"regions":["unknown"],"zoom":12},headers=ORIGIN).status_code==400
        assert not calls
        response=client.post(endpoint,json={"regions":["us/sc"],"zoom":12},headers=ORIGIN)
        assert response.status_code==202,response.text
        assert estimates==[(None,12,[{"id":"us/sc","name":"South Carolina","bbox":[-83,32,-79,35]}])]
        assert len(calls)==1
        assert client.post(endpoint,json={"regions":["us/sc"],"zoom":12},headers=ORIGIN).status_code==202
        assert len(calls)==1


def test_shipped_geographic_snapshot_is_valid():
    meta=g.parse((g.BUNDLED_DIR/"snapshot.json").read_bytes(),4096)
    raw=(g.BUNDLED_DIR/"index.json").read_bytes()
    _,rows,bounds=g.validate_snapshot(meta,raw)
    assert len(rows)>100 and len(bounds)>100
    assert any(row["name"]=="South Carolina" and row["path"] for row in rows)


def test_shipped_index_is_searchable_without_provider(tmp_path,monkeypatch):
    def offline(*args,**kwargs):
        raise OSError("Provider unavailable")
    monkeypatch.setattr(g,"request_index",offline)
    monkeypatch.setattr(g,"marketplace_snapshot",offline)
    (tmp_path/"setup-token").write_text("token")
    with TestClient(create_app(tmp_path)) as client:
        assert client.post("/api/setup",json={**CREDS,"token":"token","server_name":"Test"},headers=ORIGIN).status_code==201
        saved=client.get(PATH,params={"q":"South Carolina"}).json()
        assert saved["catalog_origin"]=="bundled"
        region=next(row for row in saved["regions"] if row["name"]=="South Carolina")
        assert region["path"]
        assert client.get(PATH+"/boundary",params={"id":region["id"]}).status_code==200
        assert client.post(PATH+"/refresh",headers=ORIGIN).status_code==502
        assert client.get(PATH,params={"q":"South Carolina"}).json()==saved
