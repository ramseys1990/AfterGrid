import pytest
import struct
from core import map_downloads as m
from core.app import create_app
from fastapi.testclient import TestClient

def archive_header(bbox=(-81,34,-80,35)):
    header=bytearray(127)
    header[:8]=b"PMTiles\x03"
    header[100]=0
    header[101]=12
    struct.pack_into("<iiii",header,102,*[round(v*10**7) for v in bbox])
    return bytes(header)

def test_bounds_and_estimate():
    m.validate("20260101",[-81,34,-80,35],12)
    for bbox in [[-180,-85,180,85],[0,0,-1,2],[0,float("nan"),1,2]]:
        with pytest.raises(ValueError):m.validate("20260101",bbox,12)
    assert m.estimate_bytes("Extract transferred 22 MB (overfetch 0.05) for an archive size of 20 MB")==20_000_000
    with pytest.raises(ValueError):m.estimate_bytes("unexpected")
    args=m.command({"build":"20260101","bbox":[-81,34,-80,35],"zoom":12},"/tmp/output",True)
    assert args[2]=="https://build.protomaps.com/20260101.pmtiles" and "--dry-run" in args

def test_publish_only_after_verify(tmp_path,monkeypatch):
    content=tmp_path/"maps";content.mkdir()
    manager=m.MapDownloads(tmp_path,content)
    job={"build":"20260101","bbox":[-81,34,-80,35],"zoom":12,"estimate_bytes":1}
    monkeypatch.setattr(manager,"check_space",lambda size:None)
    def fake(args,seconds):
        if args[1]=="extract":
            from pathlib import Path
            Path(args[3]).write_bytes(archive_header())
        else:
            raise ValueError("bad archive")
    monkeypatch.setattr(manager,"run",fake)
    manager.execute(job,"downloading")
    assert manager.read()["state"]=="failed" and not (content/"region.pmtiles").exists()
    def success(args,seconds):
        if args[1]=="extract":fake(args,seconds)
    monkeypatch.setattr(manager,"run",success)
    manager.execute(job,"downloading")
    assert manager.read()["state"]=="complete"
    assert manager.status()["coverage"]=={"state":"verified","bbox":[-81,34,-80,35],"min_zoom":0,"max_zoom":12}
    with pytest.raises(ValueError,match="occupied"):manager.storage()

def test_map_api_requires_admin(tmp_path):
    (tmp_path/"setup-token").write_text("token")
    with TestClient(create_app(tmp_path)) as c:
        assert c.get("/api/admin/maps").status_code==401
        origin={"Origin":"http://testserver"}
        assert c.post("/api/setup",json={"token":"token","username":"admin","password":"long test password"},headers=origin).status_code==201
        assert c.get("/api/admin/maps").json()["state"]=="idle"
        assert c.post("/api/admin/maps/download",json={}).status_code==403
        assert c.post("/api/admin/maps/download",json={},headers=origin).status_code==409


def test_imported_coverage_requires_native_verification_and_current_identity(tmp_path,monkeypatch):
    content=tmp_path/"maps";content.mkdir()
    manager=m.MapDownloads(tmp_path,content)
    path=content/"region.pmtiles"
    assert manager.status()["coverage"]=={"state":"missing"}
    path.write_bytes(archive_header())
    assert manager.status()["coverage"]["state"]=="declared"
    commands=[]
    monkeypatch.setattr(manager,"run",lambda args,seconds:commands.append(args))
    manager.execute({"operation":"verify-local"},"verifying")
    assert commands==[["pmtiles","verify",str(path)]]
    assert manager.status()["coverage"]["state"]=="verified"
    path.write_bytes(archive_header((-80,34,-79,35))+b"changed")
    assert manager.status()["coverage"]=={"state":"declared","bbox":[-80,34,-79,35],"min_zoom":0,"max_zoom":12}
    def bad(*args):raise ValueError("native verification failed")
    monkeypatch.setattr(manager,"run",bad)
    manager.execute({"operation":"verify-local"},"verifying")
    assert manager.read()["state"]=="failed"
    assert manager.status()["coverage"]["state"]=="declared"
    path.unlink()
    path.symlink_to(tmp_path/"missing")
    assert manager.status()["coverage"]["state"]=="unverified"

def test_local_verify_api_security(tmp_path,monkeypatch):
    (tmp_path/"setup-token").write_text("token")
    origin={"Origin":"http://testserver"}
    calls=[]
    monkeypatch.setattr(m.MapDownloads,"verify_local",lambda self:calls.append(True))
    with TestClient(create_app(tmp_path)) as c:
        assert c.post("/api/admin/maps/verify-local",headers=origin).status_code==401
        assert c.post("/api/setup",json={"token":"token","username":"admin","password":"long test password"},headers=origin).status_code==201
        assert c.post("/api/admin/maps/verify-local").status_code==403
        assert not calls
        assert c.post("/api/admin/maps/verify-local",headers=origin).status_code==202
        assert calls==[True]


def test_interrupted_map_extract_and_storage_refusal_preserve_local_content(tmp_path,monkeypatch):
    from types import SimpleNamespace
    content=tmp_path/"maps";content.mkdir()
    manager=m.MapDownloads(tmp_path,content)
    unrelated=content/"region.mbtiles"
    unrelated.write_bytes(b"existing local archive")
    job={"build":"20260101","bbox":[-81,34,-80,35],"zoom":12,"estimate_bytes":1024}
    manager.write({**job,"state":"estimated"})
    monkeypatch.setattr(m.shutil,"disk_usage",lambda path:SimpleNamespace(free=0))
    with pytest.raises(ValueError,match="Insufficient map storage"):
        manager.download()
    assert manager.read()["state"]=="estimated"
    assert unrelated.read_bytes()==b"existing local archive"
    assert not (content/"region.pmtiles").exists()
    monkeypatch.setattr(manager,"check_space",lambda size:None)
    def interrupted(args,seconds):
        from pathlib import Path
        assert args[1]=="extract"
        Path(args[3]).write_bytes(b"partial")
        raise ValueError("Map operation interrupted")
    monkeypatch.setattr(manager,"run",interrupted)
    manager.execute(job,"downloading")
    assert manager.read()["state"]=="failed"
    assert not (content/"region.pmtiles").exists()
    assert not list(content.glob(".extract-*"))
    assert unrelated.read_bytes()==b"existing local archive"
    # Restart must not pretend a previously interrupted job finished.
    manager.write({**job,"state":"downloading"})
    manager.start()
    assert manager.read()["state"]=="failed"
    assert unrelated.read_bytes()==b"existing local archive"


def test_named_acquisition_preserves_prior_verified_archive(tmp_path,monkeypatch):
    from pathlib import Path
    content=tmp_path/"maps";content.mkdir()
    manager=m.MapDownloads(tmp_path,content)
    monkeypatch.setattr(manager,"check_space",lambda size:None)
    def native(args,seconds):
        if args[1]=="extract":
            Path(args[3]).write_bytes(archive_header())
    monkeypatch.setattr(manager,"run",native)
    first={"build":"20260101","bbox":[-81,34,-80,35],"zoom":12,"estimate_bytes":1}
    manager.execute(first,"downloading")
    second={**first,"archive":"region-second.pmtiles"}
    manager.execute(second,"downloading")
    assert {x["name"]:x["coverage"]["state"] for x in manager.status()["archives"]}=={
        "region.pmtiles":"verified","region-second.pmtiles":"verified"}
    assert manager.status()["coverage"]["state"]=="verified"
    with pytest.raises(ValueError,match="occupied"):
        manager.storage("region-second.pmtiles")
    for invalid in ("../region.pmtiles","region/other.pmtiles","other.pmtiles"):
        with pytest.raises(ValueError):manager.storage(invalid)
    (content/"region-second.pmtiles").write_bytes(archive_header()+b"changed")
    reopened=m.MapDownloads(tmp_path,content)
    assert {x["name"]:x["coverage"]["state"] for x in reopened.status()["archives"]}=={
        "region.pmtiles":"verified","region-second.pmtiles":"declared"}
    before=(content/"region.pmtiles").read_bytes()
    def fail(*args):raise ValueError("interrupted")
    monkeypatch.setattr(manager,"run",fail)
    manager.execute({**first,"archive":"region-third.pmtiles"},"downloading")
    assert (content/"region.pmtiles").read_bytes()==before
    assert not (content/"region-third.pmtiles").exists()
    assert manager.status()["coverage"]["state"]=="verified"


def test_pack_estimates_include_overlap_and_sequential_peak():
    items=[{"id":"a","bbox":[0,0,2,2],"estimate_bytes":100*1024**2},
           {"id":"b","bbox":[1,1,3,3],"estimate_bytes":200*1024**2}]
    e=m.pack_storage_estimate(items,10*1024**3)
    assert e["archive_bytes"]==300*1024**2
    assert e["peak_additional_bytes"]==100*1024**2+m.storage_estimate(200*1024**2,None)["peak_additional_bytes"]
    assert e["overlapping_bounds"]==[["a","b"]]
    assert e["fits"] and not m.pack_storage_estimate(items,e["required_free_bytes"]-1)["fits"]
    assert not m.pack_storage_estimate([{**items[0],"estimate_bytes":m.LIMIT}],10*m.LIMIT)["within_limit"]


def test_pack_estimation_is_dry_run_and_never_revokes_previous_map(tmp_path,monkeypatch):
    content=tmp_path/"maps";content.mkdir()
    manager=m.MapDownloads(tmp_path,content)
    prior=content/"region.pmtiles";prior.write_bytes(archive_header())
    manager.write({"state":"complete","verified_archive":m.archive_identity(prior)})
    calls=[]
    def native(args,seconds):
        assert "--dry-run" in args
        calls.append(args)
        manager.log.write_text("for an archive size of 2 MB")
    monkeypatch.setattr(manager,"run",native)
    monkeypatch.setattr(manager,"launch",lambda job,phase:manager.execute(job,phase))
    regions=[{"id":"a","name":"A","bbox":[0,0,1,1]},{"id":"b","name":"B","bbox":[1,1,2,2]}]
    manager.estimate_pack("20260101",12,regions)
    assert len(calls)==2 and len(list(content.iterdir()))==1
    assert manager.status()["state"]=="pack-estimated"
    assert manager.status()["pack_storage_estimate"]["archive_bytes"]==4_000_000
    assert manager.status()["coverage"]["state"]=="verified"
    with pytest.raises(ValueError):manager.download()
    assert m.pack_archive_name("us/sc")!=m.pack_archive_name("us-sc")
    assert m.ARCHIVE_NAME.fullmatch(m.pack_archive_name("A/"*70))


def test_confirmed_pack_download_retains_completed_regions_after_failure(tmp_path,monkeypatch):
    from pathlib import Path
    from types import SimpleNamespace
    content=tmp_path/"maps";content.mkdir()
    manager=m.MapDownloads(tmp_path,content)
    monkeypatch.setattr(m.shutil,"disk_usage",lambda path:SimpleNamespace(free=10*m.LIMIT))
    regions=[{"id":"a","name":"A","bbox":[0,0,1,1]},{"id":"b","name":"B","bbox":[1,1,2,2]}]
    count=[]
    def native(args,seconds):
        if "--dry-run" in args:
            manager.log.write_text("for an archive size of 2 MB")
        elif args[1]=="extract":
            count.append(args)
            if len(count)==2:raise ValueError("interrupted")
            Path(args[3]).write_bytes(archive_header())
    monkeypatch.setattr(manager,"run",native)
    def sync(job,phase):
        manager.write({**job,"state":phase})
        manager.execute(job,phase)
    monkeypatch.setattr(manager,"launch",sync)
    manager.estimate_pack("20260101",12,regions)
    token=manager.read()["pack_token"]
    with pytest.raises(ValueError):manager.download_pack("0"*32)
    assert not count
    manager.download_pack(token)
    result=manager.status()
    assert result["state"]=="failed" and result["completed"]==["a"]
    assert result["archives"][0]["coverage"]["state"]=="verified"
    assert not (content/m.pack_archive_name("b")).exists()
    assert not list(content.glob(".extract-*"))
    with pytest.raises(ValueError):manager.download_pack(token)
    manager.estimate_pack("20260101",12,regions[1:])
    manager.download_pack(manager.read()["pack_token"])
    assert manager.status()["state"]=="pack-complete"
    assert len(manager.status()["archives"])==2
    assert all(x["coverage"]["state"]=="verified" for x in manager.status()["archives"])

def test_protomaps_identifies_aftergrid_for_metadata_and_range_requests(monkeypatch):
    calls=[]
    class Response:
        status=206
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def read(self,limit):
            assert limit==128
            header=bytearray(archive_header())
            header[99]=1
            return bytes(header)
    class Opener:
        def open(self,request,timeout):
            assert timeout==4
            calls.append(request)
            return Response()
    monkeypatch.setattr(m,"build_opener",lambda *handlers:Opener())
    m.build_request(m.BUILD_INDEX,127)
    assert m.available_build("20260101")
    assert [request.full_url for request in calls]==[m.BUILD_INDEX,m.BUILD_HOST+"20260101.pmtiles"]
    assert all(request.get_header("User-agent")==m.BUILD_USER_AGENT for request in calls)
    assert calls[0].get_header("Range") is None
    assert calls[1].get_header("Range")=="bytes=0-126"


def test_automatic_build_selection_and_cached_fallback(tmp_path,monkeypatch):
    import json
    rows=[{"key":"20260103.pmtiles","version":"5.0.0"},
          {"key":"20260102.pmtiles","version":"4.3.0"},
          {"key":"20260101.pmtiles","version":"4.2.0"},
          {"key":"https://example.com/20260104.pmtiles","version":"4.3.0"}]
    monkeypatch.setattr(m,"build_request",lambda *args:(200,json.dumps(rows).encode()))
    seen=[]
    def available(build):
        seen.append(build)
        return build=="20260101"
    monkeypatch.setattr(m,"available_build",available)
    assert m.latest_build(tmp_path)=="20260101"
    assert seen==["20260102","20260101"]
    def unavailable(*args):
        raise OSError("offline")
    monkeypatch.setattr(m,"build_request",unavailable)
    assert m.latest_build(tmp_path)=="20260101"
    monkeypatch.setattr(m,"available_build",lambda build:False)
    with pytest.raises(ValueError,match="temporarily unavailable"):
        m.latest_build(tmp_path)


def test_automatic_estimate_pins_resolved_build(tmp_path,monkeypatch):
    content=tmp_path/"maps";content.mkdir()
    manager=m.MapDownloads(tmp_path,content)
    monkeypatch.setattr(m,"latest_build",lambda state:"20260101")
    jobs=[]
    monkeypatch.setattr(manager,"launch",lambda job,phase:jobs.append((job,phase)))
    manager.estimate(None,[-81,34,-80,35],12)
    assert jobs[0][0]["build"]=="20260101"
    assert jobs[0][1]=="estimating"
    token=manager.estimate_pack(None,12,[{"id":"test","name":"Test","bbox":[-81,34,-80,35]}])
    assert jobs[1][0]["pack_items"][0]["build"]=="20260101"
    assert token==jobs[1][0]["pack_token"] and len(token)==32



def test_offline_request_confirms_exact_estimate_and_blocks_competing_requests(tmp_path,monkeypatch):
    import json
    from core import routing_downloads as routing
    (tmp_path/"setup-token").write_text("token")
    maps_dir=tmp_path/"maps";maps_dir.mkdir()
    routes_dir=tmp_path/"routing";routes_dir.mkdir()
    monkeypatch.setenv("AFTERGRID_MAP_CONTENT",str(maps_dir))
    monkeypatch.setenv("AFTERGRID_ROUTING_CONTENT",str(routes_dir))
    mt="a"*32
    rt="b"*32
    map_status={"state":"pack-estimated","pack_token":mt,"pack_items":[{"id":"us/sc"}],
                "free_bytes":10**9,"pack_storage_estimate":{"fits":True,"archive_bytes":10**6,"required_free_bytes":10**7}}
    route_status={"state":"estimated","estimate_token":rt,"catalog_id":"us/ga",
                  "free_bytes":10**9,"storage_estimate":{"fits":True,"graph_min_fits":True,"graph_min_free_now_bytes":10**7}}
    monkeypatch.setattr(m.MapDownloads,"status",lambda self:map_status)
    monkeypatch.setattr(routing.RoutingDownloads,"status",lambda self:route_status)
    started=[]
    monkeypatch.setattr(m.MapDownloads,"download_pack",lambda self,token:started.append(token))
    # The first request must reject mismatched scope and stale tokens
    # before any native work starts. Maps-only uses the existing job.
    endpoint="/api/admin/maps/offline-download"
    origin={"Origin":"http://testserver"}
    with TestClient(create_app(tmp_path)) as client:
        assert client.post(endpoint,json={"map_token":mt},headers=origin).status_code==401
        assert client.post("/api/setup",json={"token":"token","username":"admin","password":"long test password"},headers=origin).status_code==201
        assert client.post(endpoint,json={"map_token":mt}).status_code==403
        assert client.post(endpoint,json={"map_token":"0"*32},headers=origin).status_code==409
        assert client.post(endpoint,json={"map_token":mt,"route_token":rt},headers=origin).status_code==409
        assert not started
        assert client.post(endpoint,json={"map_token":mt},headers=origin).status_code==202
        assert started==[mt]
        assert client.get("/api/admin/maps").json()["offline_request"]["stage"]=="maps"
        assert client.post(endpoint,json={"map_token":mt},headers=origin).status_code==409
        assert json.loads((tmp_path/"offline-map-request.json").read_text())["map_token"]==mt


def test_verified_region_reused_without_provider_contact(tmp_path,monkeypatch):
    content=tmp_path/"maps";content.mkdir()
    manager=m.MapDownloads(tmp_path,content)
    region={"id":"us/sc","name":"South Carolina","bbox":[-81,34,-80,35]}
    path=content/m.pack_archive_name(region["id"])
    path.write_bytes(archive_header(region["bbox"]))
    manager.write({"operation":"estimate-pack","state":"complete","published_receipts":{path.name:m.archive_identity(path)}})
    monkeypatch.setattr(m,"latest_build",lambda state:pytest.fail("Retained map must not contact provider"))
    monkeypatch.setattr(manager,"launch",lambda *args:pytest.fail("No transfer is needed"))
    token=manager.estimate_pack(None,12,[region])
    r=manager.status()
    assert r["pack_storage_estimate"]["archive_bytes"]==0
    assert r["pack_storage_estimate"]["fits"]
    assert r["pack_items"][0]["already_present"]
    manager.download_pack(token)
    assert manager.status()["state"]=="pack-complete"
    token=manager.estimate_pack(None,12,[region])
    path.write_bytes(archive_header(region["bbox"])+b"changed")
    with pytest.raises(ValueError,match="retained map changed"):
        manager.download_pack(token)


@pytest.mark.parametrize("scenario",["hosted-first","hosted-replacement","hosted-proof-failure","first-graph","replacement","map-failure","build-failure","memory-failure","untrusted-failure"])
def test_offline_request_advances_without_browser(tmp_path,monkeypatch,scenario):
    import json
    import time
    from core import app as portal
    from core import routing_downloads as routing
    (tmp_path/"setup-token").write_text("token")
    maps_dir=tmp_path/"maps";maps_dir.mkdir()
    routes_dir=tmp_path/"routing";routes_dir.mkdir()
    monkeypatch.setenv("AFTERGRID_MAP_CONTENT",str(maps_dir))
    monkeypatch.setenv("AFTERGRID_ROUTING_CONTENT",str(routes_dir))
    monkeypatch.setattr(portal,"SCHEDULE_INTERVAL",0.02)
    monkeypatch.setattr(portal.BackupSchedules,"tick",lambda *a:None)
    monkeypatch.setattr(portal.auto_updates,"tick",lambda *a:None)
    monkeypatch.setattr(portal.marketplace,"scheduled_refresh",lambda *a,**k:None)
    mt,rt="a"*32,"b"*32
    hosted=scenario.startswith("hosted-")
    replacement=scenario in ("hosted-replacement","replacement","build-failure","memory-failure","untrusted-failure")
    slot="incoming.osm.pbf" if replacement else "region.osm.pbf"
    target="tiles-next" if replacement else "tiles"
    maps={"state":"pack-estimated","pack_token":mt,"pack_items":[{"id":"us/sc"}],"free_bytes":10**9,
          "pack_storage_estimate":{"fits":True,"archive_bytes":10**6,"required_free_bytes":10**7}}
    routes={"state":"estimated","estimate_token":rt,"catalog_id":"us/sc","slot":slot,
            "selected_slot":"tiles","graph_ready":replacement,"free_bytes":10**9,
            "storage_estimate":{"fits":True,"graph_min_fits":True,"graph_min_free_now_bytes":10**7}}
    if hosted:
        items = [{"id": area} for area in sorted(routing.hosted_routes.AREAS)]
        maps.update(pack_items=items, free_bytes=10**10)
        routes = dict(state="pack-estimated", pack_token=rt, pack_items=items, prebuilt=True,
                      slot=slot, selected_slot="tiles", graph_ready=replacement, free_bytes=10**10,
                      pack_storage_estimate=routing.hosted_routes.estimate(10**10))
    monkeypatch.setattr(m.MapDownloads,"status",lambda self:dict(maps))
    monkeypatch.setattr(routing.RoutingDownloads,"status",lambda self:dict(routes))
    operations=[]
    jobs=[]
    def map_download(self,token):
        assert token==mt
        operations.append("maps")
        maps["state"]="failed" if scenario=="map-failure" else "pack-complete"
    def route_download(self,token):
        assert token==rt and maps["state"]=="pack-complete"
        operations.append("routes")
        if hosted:
            proofs = [] if scenario=="hosted-proof-failure" else [{"slot":target,"prebuilt":True}]
            routes.update(state="complete", verified_dataset=None, hosted_slot=target, verified_graph_sources=proofs)
        else:
            routes.update(state="complete",verified_dataset={"slot":slot,"region":"sc"})
    def call(path,payload=None,**kwargs):
        if path!="/jobs":return 200,[]
        if payload is None:return 200,list(jobs)
        assert payload["module"]=="routing"
        action=payload["action"];operations.append(action)
        ident=len(jobs)+1
        success=scenario not in ("build-failure","memory-failure","untrusted-failure")
        if success:
            if not hosted and action in ("install","prepare-graph"):
                routes["verified_graph_sources"]=[{"slot":target,"source_slot":slot,"region":"sc"}]
            if action in ("install","activate-graph"):
                routes.update(selected_slot=target,graph_ready=True)
        jobs.insert(0,{"id":ident,"module":"routing","state":"succeeded" if success else "failed",
                       "stage":{"memory-failure":"Not enough available memory. Close other workloads or choose a smaller area.",
                                "untrusted-failure":"Unreviewed native output"}.get(scenario,"Complete" if success else "Failed; see output")})
        return 202,{"id":ident}
    monkeypatch.setattr(m.MapDownloads,"download_pack",map_download)
    monkeypatch.setattr(routing.RoutingDownloads,"download_pack" if hosted else "download",route_download)
    monkeypatch.setattr(portal,"call",call)
    origin={"Origin":"http://testserver"}
    with TestClient(create_app(tmp_path)) as client:
        assert client.post("/api/setup",json={"token":"token","username":"admin","password":"long test password"},headers=origin).status_code==201
        assert client.post("/api/admin/maps/offline-download",json={"map_token":mt,"route_token":rt},headers=origin).status_code==202
        # Deliberately do not poll the API or issue more browser requests.
        path=tmp_path/"offline-map-request.json"
        deadline=time.monotonic()+5
        result={}
        while time.monotonic()<deadline:
            result=json.loads(path.read_text())
            if result["stage"] in ("complete","failed"):break
            time.sleep(.02)
        expected={"hosted-first":["maps","routes","install"],
                  "hosted-replacement":["maps","routes","activate-graph"],
                  "hosted-proof-failure":["maps","routes"],
                  "first-graph":["maps","routes","install"],
                  "replacement":["maps","routes","prepare-graph","activate-graph"],
                  "map-failure":["maps"],"build-failure":["maps","routes","prepare-graph"],
                  "memory-failure":["maps","routes","prepare-graph"],
                  "untrusted-failure":["maps","routes","prepare-graph"]}[scenario]
        assert operations==expected
        assert result["stage"]==("failed" if scenario.endswith("failure") else "complete")
        if scenario in ("build-failure","memory-failure","untrusted-failure"):
            assert routes["selected_slot"]=="tiles" and routes["graph_ready"]
            expected_detail=("Not enough available memory. Close other workloads or choose a smaller area. Existing data retained."
                             if scenario=="memory-failure" else "Navigation preparation did not finish; existing data retained")
            assert result["detail"]==expected_detail
            assert client.get("/api/admin/maps").json()["offline_request"]["detail"]==expected_detail


def test_interrupted_offline_request_is_not_relaunched_on_start(tmp_path):
    import json
    record=tmp_path/"offline-map-request.json"
    record.write_text(json.dumps({"stage":"prepare","map_token":"a"*32,"route_token":"b"*32,"worker_id":7}))
    with TestClient(create_app(tmp_path)):
        r=json.loads(record.read_text())
        assert r["stage"]=="failed" and "restart" in r["detail"]
        assert r["worker_id"]==7


def test_fresh_install_uses_reviewed_build_when_index_unavailable(tmp_path,monkeypatch):
    def unavailable(*args):
        raise OSError("Metadata unavailable")
    monkeypatch.setattr(m,"build_request",unavailable)
    seen=[]
    def probe(build):
        seen.append(build)
        return build==m.BUNDLED_BUILDS[-1]
    monkeypatch.setattr(m,"available_build",probe)
    assert m.latest_build(tmp_path)==m.BUNDLED_BUILDS[-1]
    assert seen==list(m.BUNDLED_BUILDS)
    assert (tmp_path/"map-build-cache.json").is_file()
    monkeypatch.setattr(m,"available_build",lambda build:False)
    with pytest.raises(ValueError,match="temporarily unavailable"):
        m.latest_build(tmp_path)


def test_routing_first_install_requires_a_region_before_queueing(tmp_path, monkeypatch):
    from core import app as portal

    (tmp_path/"setup-token").write_text("token")
    routes=tmp_path/"routing"
    routes.mkdir()
    monkeypatch.setenv("AFTERGRID_ROUTING_CONTENT",str(routes))
    queued=[]
    def call(path,payload=None,**kwargs):
        if path=="/jobs" and payload:
            queued.append(payload)
            return 202,{"id":len(queued)}
        return 200,[]
    monkeypatch.setattr(portal,"call",call)
    origin={"Origin":"http://testserver"}
    endpoint="/api/admin/modules/routing/install"
    with TestClient(create_app(tmp_path)) as client:
        assert client.post("/api/setup",json={"token":"token","username":"admin","password":"long test password"},headers=origin).status_code==201
        assert client.get("/api/admin/routing-data").json()["needs_region"]
        result=client.post(endpoint,json={},headers=origin)
        assert result.status_code==409 and "Choose a region" in result.json()["detail"]
        assert queued==[]
        source=routes/"region.osm.pbf"
        source.write_bytes(b"existing source")
        assert not client.get("/api/admin/routing-data").json()["needs_region"]
        assert client.post(endpoint,json={},headers=origin).status_code==202
        source.unlink()
        (routes/"tiles").mkdir()
        (routes/"tiles"/".aftergrid-ready").touch()
        assert client.post(endpoint,json={},headers=origin).status_code==202
        assert queued==[{"module":"routing","action":"install"}]*2


def test_first_run_routing_requires_region_and_preserves_saved_retry(tmp_path, monkeypatch):
    from core import app as portal

    (tmp_path/"setup-token").write_text("token")
    routes=tmp_path/"routing"
    routes.mkdir()
    monkeypatch.setenv("AFTERGRID_ROUTING_CONTENT",str(routes))
    batches=[]
    def call(path,payload=None,**kwargs):
        if path=="/jobs/batch":
            batches.append(payload)
            if len(batches)==1:
                raise portal.WorkerUnavailable("lost response")
            return 202,{"ids":[1,2]}
        return 200,[]
    monkeypatch.setattr(portal,"call",call)
    origin={"Origin":"http://testserver"}
    endpoint="/api/admin/first-run"
    selection={"modules":["routing","kiwix"]}
    creds={"username":"admin","password":"long test password"}
    with TestClient(create_app(tmp_path)) as client:
        assert client.post("/api/setup",json={**creds,"token":"token"},headers=origin).status_code==201
        result=client.post(endpoint,json=selection,headers=origin)
        assert result.status_code==409 and "Choose a region" in result.json()["detail"]
        status=client.get("/api/status").json()
        assert status["selection_pending"] and status["submitted_selection"] is None
        assert batches==[]
        source=routes/"region.osm.pbf"
        source.write_bytes(b"existing source")
        assert client.post(endpoint,json=selection,headers=origin).status_code==503
        assert client.get("/api/status").json()["submitted_selection"]==["kiwix","routing"]
        source.unlink()
    with TestClient(create_app(tmp_path)) as client:
        assert client.post("/api/login",json=creds,headers=origin).status_code==200
        assert client.post(endpoint,json={"modules":["kiwix"]},headers=origin).status_code==409
        assert client.post(endpoint,json=selection,headers=origin).json()=={"ids":[1,2]}
        assert batches[0]==batches[1]
        assert client.post(endpoint,json=selection,headers=origin).json()=={"ids":[1,2]}
        assert len(batches)==2
        assert not client.get("/api/status").json()["selection_pending"]
