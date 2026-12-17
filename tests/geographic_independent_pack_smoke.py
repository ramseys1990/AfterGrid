"""Real, bounded, independent provider packs. No provider or download mocks.

Map and routing checks are deliberately independent. A positive routing result
requires exact matching PBF header timestamps; a refusal is not acceptance.
The two small, nonadjacent countries exercise independent acquisitions, not
a route across their intervening geography (see cross-region native proof).
"""
import hashlib
import json
import os
from pathlib import Path
import socket
import sys
import time
from urllib.parse import urlparse, parse_qs

sys.path.insert(0,"/app")
from marketplace_staged_content_smoke import core, CREDS, BASE
from map_downloads import MapDownloads, archive_bounds
from routing_downloads import RoutingDownloads, PACK_PILOT_LIMIT

NAMES=("Liechtenstein","Monaco")
CAP=32*1024**2
BUILD="20261128"
MAP="/api/admin/maps"
ROUTING="/api/admin/routing-data"

def wait(client,endpoint,wanted,seconds=600):
    deadline=time.monotonic()+seconds
    while time.monotonic()<deadline:
        result=client.request(endpoint)
        if result["state"]=="failed":
            raise RuntimeError(endpoint+" refused or failed: "+str(result.get("detail")))
        if result["state"]==wanted:return result
        time.sleep(.5)
    raise RuntimeError(endpoint+" timed out waiting for "+wanted)

def refresh_catalog(client,path):
    # Retry only the documented transient provider response. Each attempt
    # uses the real production API; no alternate host or fixture substitution.
    for attempt in range(3):
        try:
            return client.request(path,{})
        except AssertionError as exc:
            details=exc.args[0] if exc.args else None
            if not isinstance(details,tuple) or len(details)<3 or details[1]!=502 or attempt==2:
                raise
            print("Provider refresh unavailable; bounded retry",attempt+1,path,flush=True)
            time.sleep(5*(attempt+1))


def setup(root,client,kind):
    client.request("/api/setup",{**CREDS,"token":"disposable-geographic-packs","server_name":"Geographic proof"},201)
    refresh_failed=False
    try:
        refresh_catalog(client,"/api/admin/geography/refresh")
    except AssertionError as exc:
        details=exc.args[0] if exc.args else None
        # Routing acquisition can use the validated catalog shipped with
        # AfterGrid or a previously validated cache. This does not waive
        # live provider estimate, checksum, header or PBF validation.
        if (kind!="routing" or not isinstance(details,tuple) or len(details)<4
                or details[1]!=502 or
                b"Geographic index unavailable; saved regions retained" not in details[3]):
            raise
        refresh_failed=True
    ids=[]
    origins=set()
    for name in NAMES:
        from urllib.parse import quote
        found=client.request("/api/admin/geography?q="+quote(name))
        if refresh_failed:
            assert found["source"]=="cached",found
            assert found["catalog_origin"] in ("bundled","marketplace","geofabrik"),found
            assert found["checked_at"],found
        origins.add(found["catalog_origin"])
        matches=[r for r in found["regions"] if r["name"].casefold()==name.casefold() and r["path"]]
        assert len(matches)==1,(name,matches)
        ids.append(matches[0]["id"])
    assert len(set(ids))==2 and len(origins)==1
    catalog={"origin":next(iter(origins)),"live_refresh_succeeded":not refresh_failed}
    print("Geographic catalog evidence:",json.dumps(catalog),flush=True)
    return ids,catalog

def prepare(root,kind):
    (root/"state").mkdir()
    (root/"state"/"setup-token").write_text("disposable-geographic-packs")
    with core(root) as client:
        ids,catalog=setup(root,client,kind)
        if kind=="maps":
            refresh_catalog(client,"/api/admin/geography/boundaries/refresh")
            accepted=client.request(MAP+"/pack-estimate",{"regions":ids,"zoom":12},202)
            assert len(accepted["pack_token"])==32
            estimate=wait(client,MAP,"pack-estimated")
            assert estimate["pack_storage_estimate"]["fits"]
            assert 0<estimate["pack_storage_estimate"]["archive_bytes"]<=CAP
            assert not list((root/"maps").glob("*.pmtiles"))
            assert accepted["pack_token"]==estimate["pack_token"]
            builds={item["build"] for item in estimate["pack_items"]}
            assert len(builds)==1 and all(len(b)==8 and b.isdigit() for b in builds)
            client.request(MAP+"/offline-download",{"map_token":estimate["pack_token"]},202)
            result=wait(client,MAP,"pack-complete")
            deadline=time.monotonic()+90
            while time.monotonic()<deadline:
                result=client.request(MAP)
                if result["offline_request"]["stage"] in ("complete","failed"):break
                time.sleep(1)
            assert result["offline_request"]["stage"]=="complete",result["offline_request"]
            assert set(result["completed"])==set(ids)
            archives=result["archives"]
            assert len(archives)==2 and all(a["coverage"]["state"]=="verified" for a in archives)
            assert sum(a["size_bytes"] for a in archives)<=CAP
            a,b=[x["coverage"]["bbox"] for x in archives]
            assert a[2]<b[0] or b[2]<a[0] or a[3]<b[1] or b[3]<a[1],(a,b)
            report={"kind":kind,"regions":ids,"archives":archives,"automatic_build":next(iter(builds)),"offline_request":result["offline_request"]["stage"]}
        else:
            for attempt in range(3):
                client.request("/api/admin/geography/routing-pack-estimate",{"regions":ids},202)
                estimate=wait(client,ROUTING,"pack-estimated")
                assert estimate["pack_storage_estimate"]["pilot_fits"],estimate["pack_storage_estimate"]
                assert 0<estimate["pack_storage_estimate"]["transfer_bytes"]<=PACK_PILOT_LIMIT
                assert not list((root/"routing").glob("*.pbf"))
                client.request(ROUTING+"/pack-download",{"token":estimate["pack_token"]},202)
                try:
                    result=wait(client,ROUTING,"complete")
                    break
                except RuntimeError as exc:
                    if attempt==2 or "Upstream dataset changed; estimate again" not in str(exc):raise
                    assert not list((root/"routing").glob("*.pbf"))
                    print("Publisher changed after estimate; fresh native estimate, no bypass",flush=True)
                    time.sleep(5*(attempt+1))
            assert result["verified_dataset"]["region"]=="merged-pack"
            assert len(result["merged_members"])==2
            assert {r["id"] for r in result["merged_members"]}==set(ids)
            assert not result["graph_ready"]
            report={"kind":kind,"regions":ids,"snapshot":result["snapshot_timestamp"],
                    "bytes":result["size_bytes"],"sha256":result["merged_sha256"],
                    "members":result["merged_members"]}
        report["catalog"]=catalog
        (root/"report.json").write_text(json.dumps(report,indent=2))
        print(json.dumps(report),flush=True)

def prepare_known_scope(root):
    """Separate render proof using the two exact public map bounds measured
    in successful live acquisition run 46331492933. Fresh catalog acceptance
    stays in the independent maps job; this is not a substitute for it.
    """
    (root/"state").mkdir()
    (root/"state"/"setup-token").write_text("disposable-geographic-packs")
    with core(root) as client:
        client.request("/api/setup",{**CREDS,"token":"disposable-geographic-packs","server_name":"Known scope render test"},201)
    regions=[
        {"id":"liechtenstein","name":"Liechtenstein","bbox":[9.471078,47.04774,9.636217,47.27128]},
        {"id":"monaco","name":"Monaco","bbox":[7.408583,43.48382,7.595671,43.75293]},
    ]
    manager=MapDownloads(root/"state",root/"maps")
    def native_wait(wanted):
        deadline=time.monotonic()+600
        while time.monotonic()<deadline:
            job=manager.read()
            if job["state"]==wanted:return manager.status()
            if job["state"]=="failed":raise RuntimeError(job.get("detail"))
            time.sleep(.5)
        raise RuntimeError("Native map pack timed out")
    manager.start()
    try:
        manager.estimate_pack(None,12,regions)
        estimate=native_wait("pack-estimated")
        builds={item["build"] for item in estimate["pack_items"]}
        assert len(builds)==1 and all(len(b)==8 and b.isdigit() for b in builds)
        resolved_build=next(iter(builds))
        assert estimate["pack_storage_estimate"]["fits"]
        assert 0<estimate["pack_storage_estimate"]["archive_bytes"]<=CAP
        assert not list((root/"maps").glob("*.pmtiles"))
        # Deliberately interrupt the second native extract, after the first
        # region has actually been downloaded, verified and published. The
        # native CLI and integrity checks are unchanged; only stop timing is
        # controlled. Restart and explicitly estimate the remaining region.
        original_run=manager.run
        real_extracts=0
        def interrupt_second(args,seconds):
            nonlocal real_extracts
            if args[:2]==["pmtiles","extract"] and "--dry-run" not in args:
                real_extracts+=1
                if real_extracts==2:manager.stop.set()
            return original_run(args,seconds)
        manager.run=interrupt_second
        manager.download_pack(estimate["pack_token"])
        interrupted=native_wait("failed")
        assert real_extracts==2 and interrupted["completed"]==[regions[0]["id"]],interrupted
        assert len(interrupted["archives"])==1
        first=interrupted["archives"][0]
        assert first["coverage"]["state"]=="verified"
        first_path=root/"maps"/first["name"]
        with first_path.open("rb") as stream:first_sha=hashlib.file_digest(stream,"sha256").hexdigest()
        assert not list((root/"maps").glob(".extract-*"))
        manager.close()
        manager=MapDownloads(root/"state",root/"maps")
        manager.start()
        assert manager.status()["archives"]==[first]
        manager.estimate_pack(resolved_build,12,regions[1:])
        retry=native_wait("pack-estimated")
        assert retry["pack_token"]!=estimate["pack_token"]
        assert len(retry["pack_items"])==1 and retry["pack_items"][0]["id"]==regions[1]["id"]
        manager.download_pack(retry["pack_token"])
        result=native_wait("pack-complete")
        with first_path.open("rb") as stream:assert hashlib.file_digest(stream,"sha256").hexdigest()==first_sha
        assert first in result["archives"]
        print("Actual first provider archive retained through controlled interruption, restart and explicit remaining-region retry.",flush=True)
        archives=result["archives"]
        assert len(archives)==2 and all(a["coverage"]["state"]=="verified" for a in archives)
        assert sum(a["size_bytes"] for a in archives)<=CAP
        report={"kind":"maps","regions":[r["id"] for r in regions],"archives":archives,
                "automatic_build":resolved_build,
                "scope_source":"Recorded real provider bounds, live run 46331492933; not fresh index acceptance"}
        (root/"report.json").write_text(json.dumps(report,indent=2))
        print(json.dumps(report),flush=True)
    finally:manager.close()


def offline(root,kind):
    assert {name for _,name in socket.if_nameindex()}=={"lo"}
    report=json.loads((root/"report.json").read_text())
    assert report["kind"]==kind
    if kind=="maps":
        manager=MapDownloads(root/"state",root/"maps")
        assert manager.status()["state"]=="pack-complete"
        assert manager.status()["archives"]==report["archives"]
        for archive in report["archives"]:
            assert archive_bounds(root/"maps"/archive["name"])["bbox"]==archive["coverage"]["bbox"]
        # No external network in the entire container, including Chromium.
        from playwright.sync_api import sync_playwright, expect
        with core(root,offline=True) as client:
            client.request("/api/login",CREDS)
            assert client.request("/api/maps/archives")["archives"]==report["archives"]
            with sync_playwright() as p:
                # Runner numeric UID need not have a home directory in core image.
                home=root/"browser-home";home.mkdir(exist_ok=True)
                env={**os.environ,"HOME":str(home),"XDG_CONFIG_HOME":str(home/"config"),"XDG_CACHE_HOME":str(home/"cache")}
                browser=p.chromium.launch(executable_path="/usr/bin/chromium",headless=True,env=env,args=["--no-sandbox","--disable-dev-shm-usage","--disable-crash-reporter","--enable-unsafe-swiftshader"])
                page=browser.new_page(viewport={"width":1280,"height":800})
                requests=set()
                external=[]
                errors=[]
                def requested(req):
                    parsed=urlparse(req.url)
                    if parsed.scheme in ("http","https") and parsed.netloc!=urlparse(BASE).netloc:
                        external.append(req.url)
                    if parsed.path=="/maps/archive.pmtiles":
                        requests.add(parse_qs(parsed.query).get("archive",["region.pmtiles"])[0])
                page.on("request",requested)
                page.on("pageerror",lambda e:errors.append(str(e)))
                page.goto(BASE+"/maps?archive=all")
                expect(page.locator("body")).to_have_attribute("data-map-ready","true",timeout=60000)
                expect(page.locator("body")).to_have_attribute("data-map-archive-count","2")
                expect(page.locator("#map canvas")).to_be_visible()
                page.screenshot(path=str(root/"world.png"))
                for index,archive in enumerate(report["archives"]):
                    w,s,e,n=archive["coverage"]["bbox"]
                    page.goto(BASE+"/maps?archive=all#12/"+str((s+n)/2)+"/"+str((w+e)/2))
                    expect(page.locator("body")).to_have_attribute("data-map-ready","true",timeout=60000)
                    expect(page.locator("body")).to_have_attribute("data-map-archive-count","2")
                    expect(page.locator("#map canvas")).to_be_visible()
                    page.screenshot(path=str(root/f"region-{index}.png"))
                    page.goto(BASE+"/maps?archive="+archive["name"])
                    expect(page.locator("body")).to_have_attribute("data-map-ready","true",timeout=60000)
                    expect(page.locator("body")).to_have_attribute("data-map-archive-count","1")
                    page.wait_for_function("""bounds => {
                        const [zoom,lat,lon]=location.hash.slice(1).split("/").map(Number);
                        const [w,s,e,n]=bounds;
                        return zoom>=8 && s<=lat && lat<=n && w<=lon && lon<=e;
                    }""",arg=[w,s,e,n])
                assert {x["name"] for x in report["archives"]}<=requests
                assert not external,external
                assert not errors,errors
                browser.close()
        print("Two real nonoverlapping provider map archives displayed together offline.",flush=True)
    else:
        import subprocess
        manager=RoutingDownloads(root/"state",root/"routing")
        state=manager.status()
        assert state["verified_dataset"]["region"]=="merged-pack" and not state["graph_ready"]
        source=root/"routing"/"region.osm.pbf"
        with source.open("rb") as stream:
            assert hashlib.file_digest(stream,"sha256").hexdigest()==report["sha256"]
        manager.validate_way_refs(source)
        print("Two independent official PBF sources merged and revalidated offline.",flush=True)

def validate_sparse_native(root):
    """High OSM IDs and a missing-node negative case under production bounds."""
    root.mkdir(exist_ok=True)
    (root/"state").mkdir()
    (root/"routing").mkdir()
    manager=RoutingDownloads(root/"state",root/"routing")
    import subprocess
    for missing in (False,True):
        path=root/("missing.osm" if missing else "valid.osm")
        path.write_text('<?xml version="1.0"?><osm version="0.6" generator="AfterGrid CI"><node id="9000000001" version="1" lat="47.1" lon="9.5"/><node id="9000000002" version="1" lat="47.2" lon="9.6"/><way id="9000000003" version="1"><nd ref="9000000001"/><nd ref="'+("9000000004" if missing else "9000000002")+'"/><tag k="highway" v="residential"/></way></osm>')
        pbf=path.with_suffix(".osm.pbf")
        subprocess.run(["osmium","cat",str(path),"-o",str(pbf)],check=True,timeout=30)
        try:manager.validate_way_refs(pbf)
        except ValueError:
            if not missing:raise
        else:
            assert not missing,"Missing way-node reference was accepted"
    print("Sparse native high-ID validation accepted complete ways and rejected missing nodes under 512 MiB address-space cap.",flush=True)


if __name__=="__main__":
    if sys.argv[1]=="validate-sparse":
        validate_sparse_native(Path(sys.argv[2]))
        sys.exit(0)
    action,kind,folder=sys.argv[1:]
    assert kind in ("maps","routing","maps-known-scope")
    if kind=="maps-known-scope":
        if action=="prepare":prepare_known_scope(Path(folder))
        else:offline(Path(folder),"maps")
    else:{"prepare":prepare,"offline":offline}[action](Path(folder),kind)
