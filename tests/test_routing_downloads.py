import hashlib
import pytest
from core import routing_downloads as m
from core.app import create_app
from fastapi.testclient import TestClient

def test_metadata_and_slots(tmp_path,monkeypatch):
    p=tmp_path/"routing";p.mkdir();manager=m.RoutingDownloads(tmp_path,p)
    assert m.url_for("sc")=="https://download.geofabrik.de/north-america/us/south-carolina/south-carolina-latest.osm.pbf"
    assert m.url_for("liechtenstein")=="https://download.geofabrik.de/europe/liechtenstein/liechtenstein-latest.osm.pbf"
    for region,slug in (("nc","north-carolina"),("ga","georgia"),("tn","tennessee"),("va","virginia"),("fl","florida")):
        assert m.url_for(region)=="https://download.geofabrik.de/north-america/us/"+slug+"/"+slug+"-latest.osm.pbf"
    assert m.NoRedirect().redirect_request(None,None,301,"Moved",{},"https://download.geofabrik.de/elsewhere") is None
    with pytest.raises(ValueError):m.url_for("https://other.test")
    digest=hashlib.md5(b"pbf",usedforsecurity=False).hexdigest()
    assert m.parse_md5((digest+"  south-carolina-latest.osm.pbf\n").encode(),"south-carolina-latest.osm.pbf")==digest
    with pytest.raises(ValueError):m.parse_md5((digest+"  wrong.pbf").encode(),"expected.pbf")
    monkeypatch.setattr(m,"metadata",lambda region:(m.url_for(region),3,digest))
    monkeypatch.setattr(manager,"check_space",lambda size:None)
    job={"region":"sc","source_url":m.url_for("sc"),"size_bytes":3,"digest":digest,"slot":"region.osm.pbf"}
    monkeypatch.setattr(manager,"transfer",lambda url,path,size,job:path.write_bytes(b"bad"))
    manager.execute(job,"downloading")
    assert manager.read()["state"]=="failed" and not (p/"region.osm.pbf").exists()
    monkeypatch.setattr(manager,"transfer",lambda url,path,size,job:path.write_bytes(b"pbf"))
    manager.execute(job,"downloading")
    assert manager.read()["state"]=="complete" and (p/"region.osm.pbf").read_bytes()==b"pbf"
    assert manager.status()["verified_dataset"]=={"region":"sc","name":"South Carolina","slot":"region.osm.pbf"}
    assert not manager.status()["graph_ready"]
    assert manager.slot()=="incoming.osm.pbf"
    (p/"tiles").mkdir();(p/"tiles/.aftergrid-ready").touch()
    manager.execute({**job,"slot":"incoming.osm.pbf"},"downloading")
    assert manager.status()["graph_ready"] and (p/"incoming.osm.pbf").read_bytes()==b"pbf"
    assert manager.status()["verified_dataset"]["slot"]=="incoming.osm.pbf"
    (p/"incoming.osm.pbf").write_bytes(b"changed")
    assert manager.status()["verified_dataset"] is None
    assert manager.status()["graph_ready"]
    with pytest.raises(ValueError):manager.slot()

def test_routing_data_api(tmp_path):
    (tmp_path/"setup-token").write_text("token")
    origin={"Origin":"http://testserver"}
    with TestClient(create_app(tmp_path)) as c:
        assert c.get("/api/admin/routing-data").status_code==401
        assert c.post("/api/setup",json={"token":"token","username":"admin","password":"long test password"},headers=origin).status_code==201
        assert c.get("/api/admin/routing-data").json()["state"]=="idle"
        assert c.post("/api/admin/routing-data/estimate",json={"region":"sc"}).status_code==403
        assert c.post("/api/admin/routing-data/estimate",json={"region":"invalid"},headers=origin).status_code==400
        assert c.post("/api/admin/routing-data/download",json={},headers=origin).status_code==409


def test_selected_graph_status(tmp_path):
    content=tmp_path/"routing";content.mkdir()
    manager=m.RoutingDownloads(tmp_path,content)
    for name in ("tiles","tiles-next"):
        (content/name).mkdir();(content/name/".aftergrid-ready").touch()
    assert manager.status()["selected_slot"]=="tiles"
    (content/"active-slot").write_text("tiles-next\n")
    r=manager.status()
    assert r["graph_ready"] and r["original_ready"] and r["candidate_ready"]
    assert r["selected_slot"]=="tiles-next"
    (content/"active-slot").write_text("../bad")
    assert not manager.status()["graph_ready"]


def test_alternating_source_slots(tmp_path):
    content=tmp_path/"routing";content.mkdir()
    manager=m.RoutingDownloads(tmp_path,content)
    (content/"active-slot").write_text("tiles-next\n")
    (content/"tiles-next").mkdir()
    (content/"tiles-next/.aftergrid-ready").touch()
    (content/"incoming.osm.pbf").write_bytes(b"active")
    assert manager.slot()=="region.osm.pbf"
    (content/"tiles").mkdir()
    with pytest.raises(ValueError,match="occupied"):manager.slot()
    (content/"tiles").rmdir()
    (content/"region.osm.pbf").write_bytes(b"new")
    with pytest.raises(ValueError,match="occupied"):manager.slot()
    assert manager.status()["selected_slot"]=="tiles-next"


def test_routing_failed_replacement_preserves_selected_graph_and_source(tmp_path,monkeypatch):
    from types import SimpleNamespace
    content=tmp_path/"routing";content.mkdir()
    manager=m.RoutingDownloads(tmp_path,content)
    (content/"tiles").mkdir()
    (content/"tiles"/".aftergrid-ready").write_bytes(b"ready")
    (content/"tiles"/"graph.fixture").write_bytes(b"old graph")
    (content/"region.osm.pbf").write_bytes(b"old source")
    digest=hashlib.md5(b"new",usedforsecurity=False).hexdigest()
    job={"region":"liechtenstein","source_url":m.url_for("liechtenstein"),"size_bytes":3,"digest":digest,"slot":"incoming.osm.pbf"}
    manager.write({**job,"state":"estimated"})
    monkeypatch.setattr(m.shutil,"disk_usage",lambda path:SimpleNamespace(free=0))
    with pytest.raises(ValueError,match="Insufficient download space"):
        manager.download()
    assert manager.read()["state"]=="estimated"
    assert manager.status()["graph_ready"]
    monkeypatch.setattr(manager,"check_space",lambda size:None)
    monkeypatch.setattr(m,"metadata",lambda region:(m.url_for(region),3,"a"*32))
    manager.execute(job,"downloading")
    assert manager.read()["state"]=="failed"
    assert "changed" in manager.read()["detail"]
    monkeypatch.setattr(m,"metadata",lambda region:(m.url_for(region),3,digest))
    def interrupted(url,path,size,job):
        path.write_bytes(b"n")
        raise ValueError("Routing download interrupted")
    monkeypatch.setattr(manager,"transfer",interrupted)
    manager.execute(job,"downloading")
    assert manager.read()["state"]=="failed"
    assert not list(content.glob(".pbf-*"))
    assert not (content/"incoming.osm.pbf").exists()
    assert (content/"region.osm.pbf").read_bytes()==b"old source"
    assert (content/"tiles"/"graph.fixture").read_bytes()==b"old graph"
    assert manager.status()["selected_slot"]=="tiles"
    assert manager.status()["graph_ready"]
    assert manager.status()["verified_dataset"] is None


@pytest.mark.parametrize("location",[
    "https://evil.invalid/europe/liechtenstein/liechtenstein-261127.osm.pbf",
    "http://download.geofabrik.de/europe/liechtenstein/liechtenstein-261127.osm.pbf",
    "//download.geofabrik.de/europe/liechtenstein/liechtenstein-261127.osm.pbf",
    "https://download.geofabrik.de:443/europe/liechtenstein/liechtenstein-261127.osm.pbf",
    "https://download.geofabrik.de/europe/germany/liechtenstein-261127.osm.pbf",
    "../liechtenstein-261127.osm.pbf",
    "liechtenstein-261127.osm.pbf?other=1",
    "liechtenstein-261127.osm.pbf#other",
    "liechtenstein-261132.osm.pbf",
    "liechtenstein-latest.osm.pbf",
    "liechtenstein-%32%36%31%31%32%37.osm.pbf",
    None,
])
def test_reject_unsafe_dated_redirect(location):
    with pytest.raises(ValueError,match="Unexpected upstream redirect"):
        m.dated_url("liechtenstein",location)

@pytest.mark.parametrize("location_scheme",["https","http"])
def test_official_dated_snapshot_metadata(monkeypatch,location_scheme):
    import io
    import urllib.error
    from email.message import Message
    latest=m.url_for("liechtenstein")
    filename="liechtenstein-260101.osm.pbf"
    dated=latest.rsplit("/",1)[0]+"/"+filename
    digest=hashlib.md5(b"pbf",usedforsecurity=False).hexdigest()
    for location in (dated,dated.removeprefix(m.HOST),filename):
        assert m.dated_url("liechtenstein",location)==dated
    calls=[]
    class Response(io.BytesIO):
        def __init__(self,data=b""):
            super().__init__(data)
            self.headers={"Content-Length":"3"}
    class Opener:
        def open(self,request,timeout):
            url=request if isinstance(request,str) else request.full_url
            method="GET" if isinstance(request,str) else request.get_method()
            calls.append((method,url))
            if url==latest:
                headers=Message();headers["Location"]=location_scheme+"://"+dated.removeprefix("https://")
                raise urllib.error.HTTPError(url,302,"Found",headers,io.BytesIO())
            if url==dated:return Response()
            if url==dated+".md5":return Response((digest+"  "+filename+"\n").encode())
            raise AssertionError("Unexpected URL")
    monkeypatch.setattr(m.urllib.request,"build_opener",lambda *a:Opener())
    assert m.metadata("liechtenstein")== (dated,3,digest)
    assert calls==[("HEAD",latest),("HEAD",dated),("GET",dated+".md5")]

def test_snapshot_change_requires_new_estimate(tmp_path,monkeypatch):
    content=tmp_path/"routing";content.mkdir()
    manager=m.RoutingDownloads(tmp_path,content)
    digest=hashlib.md5(b"pbf",usedforsecurity=False).hexdigest()
    url=m.dated_url("liechtenstein","liechtenstein-260101.osm.pbf")
    other=m.dated_url("liechtenstein","liechtenstein-260102.osm.pbf")
    monkeypatch.setattr(m,"metadata",lambda region:(url,3,digest))
    manager.execute({"region":"liechtenstein"},"estimating")
    estimate=manager.read()
    assert estimate["source_url"]==url and estimate["state"]=="estimated"
    monkeypatch.setattr(m,"metadata",lambda region:(other,3,digest))
    monkeypatch.setattr(manager,"transfer",lambda *a:pytest.fail("Must not download a different snapshot"))
    manager.execute(estimate,"downloading")
    assert manager.read()["state"]=="failed"
    assert "changed" in manager.read()["detail"]
    assert not (content/"region.osm.pbf").exists()


def test_two_slot_receipts_survive_next_job_and_restart(tmp_path,monkeypatch):
    content=tmp_path/"routing";content.mkdir()
    manager=m.RoutingDownloads(tmp_path,content)
    digest=hashlib.md5(b"pbf",usedforsecurity=False).hexdigest()
    monkeypatch.setattr(m,"metadata",lambda region:(m.url_for(region),3,digest))
    monkeypatch.setattr(manager,"check_space",lambda size:None)
    monkeypatch.setattr(manager,"transfer",lambda url,path,size,job:path.write_bytes(b"pbf"))
    first={"region":"sc","source_url":m.url_for("sc"),"size_bytes":3,"digest":digest,"slot":"region.osm.pbf"}
    manager.execute(first,"downloading")
    second={"region":"nc","source_url":m.url_for("nc"),"size_bytes":3,"digest":digest,"slot":"incoming.osm.pbf"}
    manager.write({**second,"state":"estimated"})
    assert [r["region"] for r in manager.status()["verified_sources"]]==["sc"]
    manager.execute(second,"downloading")
    reopened=m.RoutingDownloads(tmp_path,content)
    assert {r["region"] for r in reopened.status()["verified_sources"]}=={"sc","nc"}
    reopened.write({"state":"failed","detail":"Interrupted"})
    assert len(reopened.status()["verified_sources"])==2
    (content/"incoming.osm.pbf").unlink()
    (content/"incoming.osm.pbf").symlink_to(content/"region.osm.pbf")
    assert [r["region"] for r in reopened.status()["verified_sources"]]==["sc"]
    (content/"region.osm.pbf").write_bytes(b"changed")
    assert reopened.status()["verified_sources"]==[]


def test_catalog_routing_admission_keeps_existing_contract_and_checks(tmp_path,monkeypatch):
    content=tmp_path/"routing";content.mkdir()
    manager=m.RoutingDownloads(tmp_path,content)
    row={"id":"europe/example","name":"Example region","path":"/europe/example/example-latest.osm.pbf"}
    spec=m.catalog_region(row)
    assert m.url_for(spec)==m.HOST+row["path"]
    assert m.dated_url(spec,"example-261101.osm.pbf")==m.HOST+"/europe/example/example-261101.osm.pbf"
    for path in ("https://evil.invalid/x","/europe/../example-latest.osm.pbf",
                 "/europe/example/example-latest.osm.pbf?x=1",
                 "/europe/example-latest.osm.pbf","/europe/example/example-latest.osh.pbf"):
        with pytest.raises(ValueError):
            m.catalog_region({**row,"path":path})
    digest=hashlib.md5(b"pbf",usedforsecurity=False).hexdigest()
    monkeypatch.setattr(m,"metadata",lambda region:(m.url_for(region),3,digest))
    monkeypatch.setattr(manager,"check_space",lambda size:None)
    monkeypatch.setattr(manager,"launch",lambda job,phase:manager.execute(job,phase))
    monkeypatch.setattr(manager,"transfer",lambda url,path,size,job:path.write_bytes(b"pbf"))
    manager.estimate_catalog(row)
    assert manager.read()["state"]=="estimated"
    assert manager.read()["catalog"]==row
    assert not (content/"region.osm.pbf").exists()
    manager.download()
    assert manager.status()["verified_dataset"]["region"]==row["id"]
    assert manager.status()["verified_sources"][0]["name"]==row["name"]
    manager.estimate_catalog({"id":"us/sc","name":"South Carolina","path":m.url_for("sc").removeprefix(m.HOST)})
    assert manager.read()["region"]=="sc" and "catalog" not in manager.read()
    token=manager.read()["estimate_token"]
    assert len(token)==32
    with pytest.raises(ValueError,match="estimate changed"):
        manager.download("0"*32)


def test_catalog_routing_api_resolves_only_saved_ids(tmp_path,monkeypatch):
    from core import geographic_index as g
    from core.app import create_app
    from fastapi.testclient import TestClient
    origin={"Origin":"http://testserver"}
    row={"id":"europe/example","name":"Example region","path":"/europe/example/example-latest.osm.pbf"}
    monkeypatch.setattr(g,"seed_bundled",lambda db:False)
    monkeypatch.setattr(g,"fallback",lambda:[row])
    admitted=[]
    monkeypatch.setattr(m.RoutingDownloads,"estimate_catalog",lambda self,row:admitted.append(row))
    (tmp_path/"setup-token").write_text("token")
    endpoint="/api/admin/geography/routing-estimate"
    with TestClient(create_app(tmp_path)) as c:
        assert c.post(endpoint,json={"id":row["id"]},headers=origin).status_code==401
        assert c.post("/api/setup",json={"token":"token","username":"admin","password":"long test password"},headers=origin).status_code==201
        assert c.post(endpoint,json={"id":row["id"]}).status_code==403
        assert c.post(endpoint,json={"id":"https://evil.invalid"},headers=origin).status_code==400
        assert c.post(endpoint,json={"id":"unknown"},headers=origin).status_code==400
        assert c.post(endpoint,json={"id":row["id"],"url":"https://evil.invalid"},headers=origin).status_code==202
        assert admitted==[row]


def test_routing_pack_storage_review_is_bounded_and_not_downloadable(tmp_path,monkeypatch):
    from types import SimpleNamespace
    content=tmp_path/"routing";content.mkdir()
    manager=m.RoutingDownloads(tmp_path,content)
    monkeypatch.setattr(m.shutil,"disk_usage",lambda path:SimpleNamespace(free=5*m.LIMIT))
    regions=[{"id":"a","name":"A","path":"/europe/a/a-latest.osm.pbf"},
             {"id":"b","name":"B","path":"/europe/b/b-latest.osm.pbf"}]
    calls=[]
    def metadata(spec):
        calls.append(spec.id)
        return m.url_for(spec).replace("-latest","-261101"),1024,"a"*32
    monkeypatch.setattr(m,"metadata",metadata)
    def sync(job,phase):
        manager.write({**job,"state":phase})
        manager.execute(job,phase)
    monkeypatch.setattr(manager,"launch",sync)
    manager.estimate_pack(regions)
    assert calls==["a","b"]
    status=manager.status()
    assert status["state"]=="pack-estimated"
    estimate=status["pack_storage_estimate"]
    assert estimate["transfer_bytes"]==2048 and estimate["same_dated_snapshot_candidate"]
    assert estimate["fits"] and not estimate["merge_ready"]
    assert estimate["required_free_bytes"]==2048+m.PACK_PILOT_LIMIT+m.RESERVE
    assert not list(content.iterdir())
    with pytest.raises(ValueError):manager.download()
    with pytest.raises(ValueError):manager.estimate_pack([regions[0],regions[0]])
    changed=[dict(i) for i in status["pack_items"]]
    changed[1]["source_url"]=changed[1]["source_url"].replace("-261101","-latest")
    assert not m.pack_storage_estimate(changed,5*m.LIMIT)["same_dated_snapshot_candidate"]
    changed[0]["size_bytes"]=m.LIMIT
    assert not m.pack_storage_estimate(changed,5*m.LIMIT)["within_limit"]


def test_small_routing_pack_stages_only_after_checksum_timestamp_and_merge(tmp_path,monkeypatch):
    from pathlib import Path
    from types import SimpleNamespace
    content=tmp_path/"routing";content.mkdir()
    manager=m.RoutingDownloads(tmp_path,content)
    old=content/"region.osm.pbf";old.write_bytes(b"existing")
    (content/"tiles").mkdir()
    (content/"tiles"/".aftergrid-ready").touch()
    monkeypatch.setattr(m.shutil,"disk_usage",lambda path:SimpleNamespace(free=5*m.LIMIT))
    rows=[{"id":"a","name":"A","path":"/europe/a/a-latest.osm.pbf"},
          {"id":"b","name":"B","path":"/europe/b/b-latest.osm.pbf"}]
    digest=hashlib.md5(b"pbf",usedforsecurity=False).hexdigest()
    monkeypatch.setattr(m,"metadata",lambda spec:(m.url_for(spec),3,digest))
    monkeypatch.setattr(manager,"transfer",lambda url,path,size,job:path.write_bytes(b"pbf"))
    stamps=["2026-11-01T00:00:00Z","2026-11-02T00:00:00Z"]
    def native(args,seconds=120,capture=False):
        if capture:return stamps.pop(0)
        if args[1]=="merge":Path(args[-1]).write_bytes(b"merged")
    monkeypatch.setattr(manager,"native",native)
    def sync(job,phase):
        manager.write({**job,"state":phase});manager.execute(job,phase)
    monkeypatch.setattr(manager,"launch",sync)
    manager.estimate_pack(rows)
    with pytest.raises(ValueError):manager.download_pack("wrong")
    manager.download_pack(manager.read()["pack_token"])
    assert manager.status()["state"]=="failed"
    assert not (content/"incoming.osm.pbf").exists()
    assert old.read_bytes()==b"existing"
    stamps[:]=["2026-11-01T00:00:00Z"]*2
    manager.estimate_pack(rows)
    manager.download_pack(manager.read()["pack_token"])
    status=manager.status()
    assert status["state"]=="complete" and status["selected_slot"]=="tiles"
    assert status["verified_dataset"]["name"]=="Merged routing pack (A, B)"
    assert status["verified_sources"][0]["slot"]=="incoming.osm.pbf"
    assert (content/"incoming.osm.pbf").read_bytes()==b"merged"
    assert old.read_bytes()==b"existing" and status["graph_ready"]


def test_graph_source_marker_binds_only_current_verified_receipt(tmp_path):
    p=tmp_path/"routing";p.mkdir()
    manager=m.RoutingDownloads(tmp_path,p)
    source=p/"region.osm.pbf";source.write_bytes(b"pbf")
    digest=hashlib.md5(b"pbf",usedforsecurity=False).hexdigest()
    manager.write({"state":"complete","region":"sc","slot":"region.osm.pbf",
        "size_bytes":3,"digest":digest,"source_url":m.url_for("sc"),
        "verified_source":m.source_identity(source)})
    graph=p/"tiles";graph.mkdir()
    (graph/".aftergrid-ready").touch()
    assert manager.status()["selected_graph_source"] is None
    marker=graph/".aftergrid-source"
    marker.write_text("3 "+hashlib.sha256(b"pbf").hexdigest()+" "+digest+"\n")
    assert manager.status()["selected_graph_source"]["region"]=="sc"
    assert manager.status()["verified_graph_sources"][0]["slot"]=="tiles"
    marker.write_text("3 "+"a"*64+" "+"b"*32+"\n")
    assert manager.status()["selected_graph_source"] is None
    marker.write_text("3 "+hashlib.sha256(b"pbf").hexdigest()+" "+digest+"\n")
    source.write_bytes(b"changed")
    assert manager.status()["selected_graph_source"] is None
    assert manager.status()["graph_ready"] is True


@pytest.mark.parametrize("dated",[True,False])
def test_oversized_region_reports_size_without_checksum_or_download(tmp_path,monkeypatch,dated):
    import io
    import urllib.error
    from email.message import Message
    region={"id":"us/south","name":"US South","path":"/north-america/us/us-south/us-south-latest.osm.pbf"}
    latest=m.url_for(m.catalog_region(region))
    snapshot=latest.replace("-latest","-261101")
    calls=[]
    class Response(io.BytesIO):
        headers={"Content-Length":str(3*1024**3)}
    class Opener:
        def open(self,request,timeout):
            assert request.get_method()=="HEAD"
            url=request.full_url
            calls.append(url)
            if dated and url==latest:
                headers=Message();headers["Location"]=snapshot
                raise urllib.error.HTTPError(url,302,"Found",headers,io.BytesIO())
            assert url==(snapshot if dated else latest)
            return Response()
    monkeypatch.setattr(m.urllib.request,"build_opener",lambda *args:Opener())
    content=tmp_path/"routing";content.mkdir()
    manager=m.RoutingDownloads(tmp_path,content)
    monkeypatch.setattr(manager,"launch",lambda job,phase:manager.execute(job,phase))
    monkeypatch.setattr(manager,"transfer",lambda *args:pytest.fail("Oversized transfer must not start"))
    manager.estimate_catalog(region)
    result=manager.status()
    assert result["state"]=="failed"
    assert "3.00 GiB" in result["detail"] and "2 GiB" in result["detail"]
    assert ("2026-11-01" in result["detail"])==dated
    assert calls==([latest,snapshot] if dated else [latest])
    with pytest.raises(ValueError):manager.download()
    assert not list(content.iterdir())
