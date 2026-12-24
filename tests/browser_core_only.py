"""Real FastAPI + Chromium smoke for core-only setup; no Docker or worker.

This deliberately exercises a disposable core with an unavailable worker.
It is not the native module lifecycle, routing, or live LAN acceptance suite.
"""
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright, expect

BASE="http://127.0.0.1:18765"
ROOT=Path(__file__).resolve().parents[1]

def expect_rail_width(page, minimum, maximum, timeout=5):
    """Poll measured geometry without evaluating strings inside the page."""
    rail=page.locator("#ag-navigation")
    deadline=time.monotonic()+timeout
    width=None
    while time.monotonic()<deadline:
        width=rail.evaluate("e => e.getBoundingClientRect().width")
        if minimum<=width<=maximum:
            return
        time.sleep(.05)
    raise AssertionError(f"Rail width {width}px outside {minimum}–{maximum}px; viewport={page.viewport_size}, theme={page.locator('html').get_attribute('data-ag-theme')}")

def main():
    screenshots=Path(os.environ.get("AFTERGRID_UI_SCREENSHOTS","ui-runtime-screenshots"))
    screenshots.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="aftergrid-ui-") as tmp:
        root=Path(tmp)
        data=root/"data"
        data.mkdir()
        (data/"setup-token").write_text("disposable-setup-token")
        for name in ("kiwix","maps","routing"):
            (root/name).mkdir()
        env={**os.environ,"AFTERGRID_DATA":str(data),"AFTERGRID_ORIGIN":BASE,
             "AFTERGRID_WORKER_SOCKET":str(root/"nonexistent.sock"),
             "AFTERGRID_KIWIX_CONTENT":str(root/"kiwix"),
             "AFTERGRID_MAP_CONTENT":str(root/"maps"),
             "AFTERGRID_ROUTING_CONTENT":str(root/"routing"),
             "AFTERGRID_RECOVERY_CORE_ONLY":"0","AFTERGRID_RECOVERY_OFFLINE":"0",
             "AFTERGRID_SECURE_COOKIE":"false"}
        server=subprocess.Popen([sys.executable,"-m","uvicorn","core.app:app","--host","127.0.0.1","--port","18765"],cwd=ROOT,env=env)
        try:
            for _ in range(100):
                if server.poll() is not None:raise RuntimeError("Core exited before startup")
                try:
                    with urllib.request.urlopen(BASE+"/health",timeout=1):break
                except OSError:time.sleep(.2)
            else:raise RuntimeError("Core startup timeout")
            with sync_playwright() as p:
                browser=p.chromium.launch(headless=True,args=["--disable-background-networking"])
                context=browser.new_context(viewport={"width":390,"height":844},service_workers="block")
                external=[];errors=[]
                def intercept(route):
                    url=urlsplit(route.request.url)
                    if url.scheme in ("http","https") and url.netloc!="127.0.0.1:18765":
                        external.append(route.request.url);route.abort()
                    else:route.continue_()
                context.route("**/*",intercept)
                # Source-only smoke has no Docker-generated map assets. The
                # native browser maps suite checks real geometry and assets.
                context.route(BASE+"/map-assets/land.geojson",
                              lambda route:route.fulfill(json={"type":"FeatureCollection","features":[]}))
                page=context.new_page()
                page.on("pageerror",lambda e:errors.append(str(e)))
                def open_section(section):
                    button=page.locator(f'[data-ag-section="{section}"]')
                    more=page.locator("#ag-more")
                    if more.is_visible() and not button.is_visible():
                        more.click()
                    button.click()
                    expect(button).to_have_attribute("aria-pressed","true")

                def shot(name):
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"),name
                    page.screenshot(path=str(screenshots/(name+".png")),full_page=True,animations="disabled")
                try:
                    page.goto(BASE)
                    expect(page.locator("#setup")).to_be_visible(timeout=20000)
                    shot("mobile-setup")
                    page.get_by_role("link",name="Setup help").click()
                    expect(page.locator("#setup-guide")).to_be_visible()
                    expect(page.locator("#help-version")).to_contain_text("Bundled with AfterGrid")
                    expect(page.locator("#help-guides article")).to_have_count(10)
                    page.locator("#help-search").fill("backup repository")
                    expect(page.locator("#backups-guide")).to_be_visible()
                    expect(page.locator("#setup-guide")).to_be_hidden()
                    shot("mobile-offline-help-search")
                    page.locator("#help-search").fill("first 24 hours")
                    expect(page.locator("#field-guide")).to_be_visible()
                    expect(page.locator("#setup-guide")).to_be_hidden()
                    expect(page.locator("#field-guide")).to_contain_text("Do not delay evacuation")
                    shot("mobile-household-field-guide")
                    page.locator("#help-search").fill("automatic updates weekly")
                    expect(page.locator("#updates-guide")).to_be_visible()
                    expect(page.locator("#setup-guide")).to_be_hidden()
                    expect(page.locator("#updates-guide")).to_contain_text("off by default")
                    page.locator("#help-search").fill("unfindable-123")
                    expect(page.locator("#help-empty")).to_be_visible()
                    page.locator("#help-search").fill("")
                    page.set_viewport_size({"width":1440,"height":900})
                    expect(page.locator("#maps-guide")).to_contain_text("Resources > Offline Maps")
                    expect(page.locator("#setup-guide")).to_contain_text("Continue without apps")
                    shot("desktop-offline-help")
                    page.set_viewport_size({"width":390,"height":844})
                    page.get_by_role("link",name="AfterGrid home").click()
                    expect(page.locator("#setup")).to_be_visible()
                    page.locator("#setup-form [name=token]").fill("disposable-setup-token")
                    page.locator("#setup-form [name=password]").fill("disposable test password")
                    page.locator("#setup-form button").click()
                    expect(page.locator("#wizard")).to_be_visible(timeout=20000)
                    expect(page.locator("#ag-wizard-count")).to_contain_text("Core only")
                    expect(page.locator("#wizard-options")).to_contain_text("App catalog unavailable")
                    expect(page.locator("#ag-wizard-refresh")).to_be_visible()
                    expect(page.locator("#essentials")).to_be_disabled()
                    expect(page.locator("#ag-wizard-clear")).to_be_disabled()
                    expect(page.locator('#wizard-form button[type="submit"]')).to_be_disabled()
                    page.locator("#ag-wizard-refresh").click()
                    expect(page.locator("#ag-wizard-refresh")).to_be_enabled()
                    expect(page.locator("#wizard-options")).to_contain_text("App catalog unavailable")
                    for selector in ("#essentials","#ag-wizard-clear","#ag-wizard-count",'#wizard-form button[type="submit"]'):
                        expect(page.locator(selector)).to_be_hidden()
                    expect(page.locator("#skip-wizard")).to_be_visible()
                    shot("mobile-core-only-selection")
                    page.locator("#skip-wizard").click()
                    expect(page.locator("#ag-wizard-review-list")).to_contain_text("Core only")
                    expect(page.locator(".ag-wizard-app-note").first).to_be_hidden()
                    expect(page.locator("#ag-wizard-submit")).to_be_enabled()
                    shot("mobile-core-only-review")
                    page.locator("#ag-wizard-submit").click()
                    expect(page.locator("#preparedness")).to_be_visible(timeout=20000)
                    assert not page.request.get(BASE+"/api/status").json()["selection_pending"]
                    expect(page.locator('[data-ag-section="setup"]')).to_have_count(0)
                    assert page.locator("#preparedness-grid article").count()==6
                    assert page.locator("#preparedness-grid").evaluate("e => getComputedStyle(e).gridTemplateColumns.split(' ').length")==2
                    assert page.locator("body > header").evaluate("e => getComputedStyle(e).flexWrap")=="nowrap"
                    assert page.locator("#preparedness-grid").evaluate("e => e.getBoundingClientRect().height") < 750
                    expect(page.locator(".ag-comms-short")).to_be_visible()
                    expect(page.locator(".ag-comms-long")).to_be_hidden()
                    assert page.locator("#ag-search-open").evaluate("e => e.getBoundingClientRect().width") == 44
                    expect(page.locator("#ag-navigation [data-ag-section=all]")).to_have_count(0)
                    expect(page.locator("#ag-all-sections")).to_be_visible()
                    expect(page.locator('#preparedness-grid article:visible')).to_have_count(4)
                    # Starting a new record must never submit the previous edit's hidden ID.
                    for kind in ("household","location"):
                        form=page.locator(f"#{kind}-form")
                        form.evaluate("f => f.elements.id.value='42'")
                        page.locator(f"#{kind}-reset").evaluate("button => button.click()")
                        assert form.evaluate("f => new FormData(f).get('id')")==""
                    shot("mobile-core-only-overview")
                    page.set_viewport_size({"width":320,"height":640})
                    assert page.locator("#preparedness-grid").evaluate("e => getComputedStyle(e).gridTemplateColumns.split(' ').length")==1
                    labels=page.locator("#ag-navigation .ag-nav-label:visible")
                    assert labels.evaluate_all("""nodes => nodes.length === 3 && nodes.every(node => {
                        const range = document.createRange();
                        range.selectNodeContents(node);
                        return range.getClientRects().length === 1;
                    })""")
                    shot("small-phone-home")
                    page.set_viewport_size({"width":390,"height":844})
                    more=page.locator("#ag-more")
                    expect(more).to_be_visible()
                    expect(page.locator("#ag-navigation button:visible")).to_have_count(4)
                    more.click()
                    expect(page.locator('[data-ag-section="system"]')).to_be_visible()
                    shot("mobile-more")
                    page.keyboard.press("Escape")
                    expect(more).to_be_focused()
                    expect(more).to_have_attribute("aria-expanded","false")
                    page.locator("#ag-search-open").click()
                    page.locator("#ag-search-query").fill("backup health")
                    expect(page.locator("#ag-search-results button")).to_have_count(1)
                    page.locator("#ag-search-query").fill("maps")
                    expect(page.locator("#ag-search-results button").first).to_contain_text("Maps and route planner")
                    page.keyboard.press("Escape")
                    # New installations use the existing region picker, including setup.
                    fresh=context.new_page()
                    fresh.on("pageerror",lambda exc:errors.append(str(exc)))
                    fixture_status={**page.request.get(BASE+"/api/status").json(),"selection_pending":True}
                    batches=[]
                    installs=[]
                    def submit_fixture(route):
                        batches.append(route.request.post_data_json)
                        fixture_status["selection_pending"]=False
                        route.fulfill(json={},status=202)
                    def install_fixture(route):
                        installs.append(route.request.url)
                        route.fulfill(json={},status=202)
                    fresh.route("**/api/status",lambda r:r.fulfill(json=fixture_status))
                    fresh.route("**/api/modules",lambda r:r.fulfill(json=[
                        {"id":key,"name":key,"category":"Navigation","description":key,"port":8002,
                         "installable":True,"status":"not installed"} for key in ("maps","routing")]))
                    fresh.route("**/api/admin/first-run",submit_fixture)
                    fresh.route("**/api/admin/modules/routing/install",install_fixture)
                    fresh.goto(BASE)
                    fresh.locator('#wizard-options input[value="maps"]').check()
                    fresh.locator('#wizard-options input[value="routing"]').check()
                    fresh.locator('#wizard-form button[type="submit"]').click()
                    fresh.locator("#ag-wizard-submit").click()
                    search=fresh.locator('#geography-search input[name="q"]')
                    expect(search).to_be_visible()
                    expect(fresh.locator("#geography-download-type")).to_have_value("routes")
                    assert batches==[{"modules":["maps"]}]
                    fresh.reload()
                    fresh.locator('[data-ag-section="apps"]').click()
                    fresh.locator('[data-ag-open-app="routing"]').click()
                    fresh.locator("#app-routing").get_by_role("button",name="install",exact=True).click()
                    expect(search).to_be_visible()
                    expect(fresh.locator("#geography-download-type")).to_have_value("routes")
                    assert not installs
                    fresh.locator('[data-ag-section="apps"]').click()
                    fresh.locator('[data-ag-open-app="maps"]').click()
                    maps_install="**/api/admin/modules/maps/install"
                    fresh.route(maps_install,install_fixture)
                    fresh.route(maps_install,lambda r:r.fulfill(status=409,json={"detail":"Install rejected"}),times=1)
                    install=fresh.locator("#app-maps").get_by_role("button",name="install",exact=True)
                    install.click()
                    expect(fresh.locator("#error")).to_contain_text("Install rejected")
                    expect(install).to_be_enabled()
                    fresh.route("**/api/admin/jobs",lambda r:r.abort())
                    install.click()
                    queued=fresh.locator("#app-maps").get_by_role("button",name="Install queued")
                    expect(queued).to_be_disabled()
                    expect(fresh.locator("#ag-poll-status")).to_contain_text("Could not refresh activity")
                    expect(queued).to_be_disabled()
                    assert len(installs)==1
                    fresh.unroute("**/api/admin/jobs")
                    fresh.route("**/api/admin/jobs",lambda r:r.fulfill(json=[
                        {"id":12,"module":"maps","action":"install","state":"failed","stage":"Failed","log":""}]))
                    expect(install).to_be_enabled()
                    fresh.close()
                    # Personal layout uses existing cards and only browser-local IDs.
                    customize=page.locator("#ag-dashboard-customize")
                    customize.locator("summary").click()
                    customize.get_by_role("button",name="Move Maps up").click()
                    expect(page.locator("#preparedness-grid article").first).to_have_attribute("data-ag-tile","navigation")
                    customize.get_by_role("checkbox",name="Knowledge",exact=True).uncheck()
                    expect(page.locator('[data-ag-tile="knowledge"]')).to_be_hidden()
                    shot("mobile-customize-overview")
                    customize.get_by_role("button",name="Done").click()
                    expect(customize.locator("summary")).to_be_focused()
                    page.reload()
                    expect(page.locator("#preparedness-grid article").first).to_have_attribute("data-ag-tile","navigation")
                    expect(page.locator('[data-ag-tile="knowledge"]')).to_be_hidden()
                    customize.locator("summary").click()
                    customize.get_by_role("button",name="Reset layout").click()
                    expect(page.locator("#preparedness-grid article").first).to_have_attribute("data-ag-tile","knowledge")
                    expect(page.locator('[data-ag-tile="knowledge"]')).to_be_visible()
                    customize.get_by_role("button",name="Done").click()
                    def check_tool_header(title):
                        header=page.locator("body > header.ag-tool-header")
                        expect(header.get_by_role("link",name="AfterGrid home")).to_have_attribute("href","/")
                        expect(header.locator(".ag-tool-title")).to_have_text(title)
                        expect(header.locator("#ag-appearance summary")).to_be_visible()
                        assert header.locator("#ag-appearance summary").evaluate("e => e.getBoundingClientRect().width") == 44
                        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), title
                    # Marketplace fixtures exercise UI without public WAN access.
                    market_calls = []
                    market_entry = {"manifest": {"id": "community.fixture.theme", "type": "theme",
                        "name": "Expedition fixture", "description": "Offline test theme",
                        "publisher": "Fixture publisher", "version": "1.0.0", "license": "MIT",
                        "artifact": {"size_bytes": 1024, "sha256": "b"*64},
                        "compatibility": {"core_min": "0.8.0", "core_max_exclusive": "2.2.0", "theme_api": 1}}}
                    market_state = {"status": "cached", "refresh_allowed": True,
                        "cached": {"commit": "a"*40, "refreshed_at": "2026-11-28T00:00:00Z",
                            "index": {"catalog": {"revision": 1, "packages": [market_entry]},
                                      "advisory": {"revoked": []}}}}
                    def marketplace_fixture(route):
                        market_calls.append(route.request.method)
                        if route.request.method == "POST":
                            route.fulfill(status=502,json={"detail":"Fixture offline"})
                        else:
                            route.fulfill(json=market_state)
                    content_entry = {"manifest":{"id":"community.fixture.zim","type":"content","category":"knowledge",
                        "name":"Knowledge fixture","description":"Synthetic native archive","publisher":"Fixture publisher",
                        "version":"1.0.0","license":"CC-BY-SA-4.0","attribution":"Fixture attribution",
                        "region":"Global","languages":["eng"],"compatibility":{"core_min":"0.8.0","core_max_exclusive":"2.2.0"},
                        "acquisition":{"kind":"kiwix-zim","mode":"exact","module":"kiwix","key":"/zim/wikipedia/fixture.zim",
                            "size_bytes":1024,"sha256":"a"*64,"upstream_date":"2026-01-01"}},
                        "manifest_sha256":"c"*64}
                    content_state={"status":"cached","refresh_allowed":True,
                        "cached":{"index":{"catalog":{"revision":1,"packages":[content_entry]},"advisory":{"revoked":[]}}}}
                    def content_fixture(route):
                        if route.request.method=="POST":route.fulfill(status=502,json={"detail":"Fixture offline"})
                        else:route.fulfill(json=content_state)
                    collection_entry={"manifest":{"id":"community.fixture.collection","type":"collection","name":"Reference starter fixture",
                        "description":"Shared offline resources","publisher":"Fixture publisher","version":"1.0.0","license":"MIT",
                        "compatibility":{"core_min":"0.8.0","core_max_exclusive":"2.2.0"},
                        "items":[{"type":"content","id":"community.fixture.zim","version":"1.0.0","manifest_sha256":"c"*64,"required":True},
                                 {"type":"theme","id":"community.fixture.theme","version":"1.0.0","manifest_sha256":"d"*64,"required":False}]},
                        "manifest_sha256":"e"*64}
                    market_entry["manifest_sha256"]="d"*64
                    collection_state={"status":"cached","refresh_allowed":True,
                        "cached":{"index":{"catalog":{"revision":1,"packages":[collection_entry]},"advisory":{"revoked":[]}}}}
                    def collection_fixture(route):
                        if route.request.method=="POST":route.fulfill(status=502,json={"detail":"Fixture offline"})
                        else:route.fulfill(json=collection_state)
                    review_calls=[]
                    def collection_review(route):
                        from urllib.parse import parse_qs
                        q=parse_qs(urlsplit(route.request.url).query,keep_blank_values=True)
                        assert route.request.method=="GET" and q["sha256"]==["e"*64]
                        review_calls.append(q["optional"][0])
                        items=[{"name":"Knowledge fixture"}]
                        if review_calls[-1]:items.append({"name":"Expedition fixture"})
                        route.fulfill(json={"items":items,"modules":["kiwix"],"transfer_bytes":2048 if review_calls[-1] else 1024,
                                            "fingerprint":"f"*64,"action":"install resources","prerequisite":"running","storage":{"new_transfer_bytes":1024,"required_free_bytes":536871936}})
                    page.route("**/api/admin/marketplace/collections",collection_fixture)
                    page.route("**/api/admin/marketplace/collections/refresh",collection_fixture)
                    page.route("**/api/admin/marketplace/collections/review?*",collection_review)
                    page.route("**/api/admin/marketplace/content",content_fixture)
                    page.route("**/api/admin/marketplace/content/refresh",content_fixture)
                    page.route("**/api/admin/marketplace", marketplace_fixture)
                    page.route("**/api/admin/marketplace/refresh", marketplace_fixture)
                    open_section("marketplace")
                    expect(page.locator("#marketplace-list")).to_contain_text("Expedition fixture")
                    expect(page.locator("#marketplace-status")).to_contain_text("Saved catalog")
                    expect(page.locator("#marketplace-list")).to_contain_text("Not installed")
                    assert market_calls == ["GET"]
                    expect(page.locator("#marketplace-list")).to_contain_text("Knowledge fixture")
                    page.locator("#marketplace-category").select_option("collection")
                    card=page.locator("#marketplace-list article")
                    expect(card).to_contain_text("Reference starter fixture")
                    expect(card).to_contain_text("Knowledge fixture · Required")
                    expect(card).to_contain_text("Expedition fixture · Optional")
                    card.get_by_role("button",name="Review collection").click()
                    expect(card).to_contain_text("Shared applications: kiwix")
                    assert review_calls==[""]
                    card.get_by_role("checkbox").check()
                    card.get_by_role("button",name="Review collection").click()
                    expect(card.get_by_role("status")).to_contain_text("Expedition fixture")
                    assert review_calls==["","community.fixture.theme"]
                    collection_installs=[]
                    def collection_install(route):
                        collection_installs.append(route.request.post_data_json)
                        route.fulfill(status=202,json={"phase":"resources","queued":["/zim/wikipedia/fixture.zim"],
                            "themes":["community.fixture.theme"],"message":"Selected resources queued or already present; follow Downloads"})
                    page.route("**/api/admin/marketplace/collections/install",collection_install)
                    install_collection=card.get_by_role("button",name="Install collection")
                    install_collection.click()
                    dialog=page.get_by_role("dialog",name="Install collection")
                    dialog.get_by_role("button",name="Cancel").click()
                    assert not collection_installs
                    install_collection.click()
                    dialog.get_by_role("button",name="Install collection").click()
                    expect(card).to_contain_text("Selected resources queued")
                    assert collection_installs==[{"id":"community.fixture.collection","version":"1.0.0","sha256":"e"*64,
                        "optional":["community.fixture.theme"],"fingerprint":"f"*64,"confirmed":True}]
                    shot("mobile-marketplace-collection-review")
                    page.locator("#marketplace-category").select_option("knowledge")
                    expect(page.locator("#marketplace-list")).not_to_contain_text("Expedition fixture")
                    content_requests=[]
                    def content_acquire(route):
                        content_requests.append(route.request.post_data_json)
                        route.fulfill(status=409,json={"detail":"Install and start Kiwix first"})
                    page.route("**/api/admin/marketplace/content/acquire",content_acquire)
                    download=page.locator("#marketplace-list").get_by_role("button",name="Download content")
                    download.click()
                    dialog=page.get_by_role("dialog",name="Download content")
                    dialog.get_by_role("button",name="Cancel").click()
                    assert not content_requests
                    download.click()
                    dialog.get_by_role("button",name="Download content").click()
                    expect(page.locator("#marketplace-status")).to_contain_text("Install and start Kiwix first")
                    assert content_requests==[{"id":"community.fixture.zim","version":"1.0.0","sha256":"c"*64,"confirmed":True}]
                    page.unroute("**/api/admin/marketplace/content/acquire")
                    page.locator("#marketplace-category").select_option("")

                    opt_in=page.locator("#marketplace-auto-refresh")
                    expect(opt_in).to_be_enabled()
                    expect(opt_in).not_to_be_checked()
                    with page.expect_response("**/api/admin/marketplace/refresh-policy") as enabled:
                        opt_in.check()
                    assert enabled.value.status==200 and enabled.value.json()["enabled"]
                    expect(opt_in).to_be_checked()
                    with page.expect_response("**/api/admin/marketplace/refresh-policy") as disabled:
                        opt_in.uncheck()
                    assert disabled.value.status==200 and not disabled.value.json()["enabled"]
                    expect(opt_in).not_to_be_checked()

                    page.locator("#marketplace-search").fill("missing")
                    expect(page.locator("#marketplace-list")).to_contain_text("No matching listings")
                    page.locator("#marketplace-category").select_option("theme")
                    page.locator("#marketplace-filter").select_option("installed")
                    clear_filters=page.locator("#marketplace-list").get_by_role("button",name="Clear filters")
                    clear_filters.click()
                    for field in ("search","category","filter"):
                        expect(page.locator("#marketplace-"+field)).to_have_value("")
                    expect(page.locator("#marketplace-search")).to_be_focused()
                    expect(clear_filters).to_have_count(0)
                    expect(page.locator("#marketplace-list")).to_contain_text("Expedition fixture")
                    page.locator("#marketplace-search").fill("Expedition")
                    page.get_by_text("Package details",exact=True).click()
                    expect(page.locator("#marketplace-list")).to_contain_text("Fixture publisher")
                    page.locator("#marketplace-refresh").click()
                    expect(page.locator("#marketplace-status")).to_contain_text("Refresh failed")
                    expect(page.locator("#marketplace-list")).to_contain_text("Expedition fixture")
                    assert market_calls == ["GET","POST"]
                    assert page.locator(".ag-market-heading-actions").evaluate("e => {const [a,b]=[...e.children].map(x=>x.getBoundingClientRect());return Math.abs(a.height-b.height)<=1 && a.height>=44 && Math.abs(a.width-b.width)<=1 && Math.abs(a.top-b.top)<=1}")
                    shot("mobile-marketplace")
                    page.set_viewport_size({"width":1440,"height":900})
                    expect(page.locator('[data-ag-section="marketplace"]')).to_have_attribute("aria-pressed","true")
                    expect(page.locator("#marketplace-list")).to_contain_text("Expedition fixture")
                    shot("desktop-marketplace")
                    install_requests = []
                    def install_fixture(route):
                        install_requests.append(route.request.post_data_json)
                        route.fulfill(status=502,json={"detail":"Fixture download failed"})
                    page.route("**/api/admin/marketplace/themes/install",install_fixture)
                    page.get_by_text("Package details",exact=True).click()
                    install_button=page.locator("#marketplace-list").get_by_role("button",name="Install theme")
                    install_button.click()
                    confirm=page.get_by_role("dialog",name="Install theme")
                    confirm.get_by_role("button",name="Cancel").click()
                    assert not install_requests
                    install_button.click()
                    confirm.get_by_role("button",name="Install theme").click()
                    expect(page.locator("#marketplace-status")).to_contain_text("Theme not installed")
                    assert install_requests==[{"id":"community.fixture.theme","version":"1.0.0","sha256":"b"*64}]
                    expect(page.locator("#marketplace-list")).to_contain_text("Expedition fixture")
                    page.unroute("**/api/admin/marketplace/themes/install")
                    # Discovery is read-only local core metadata, not a second installer.
                    reviewed={"id":"community-fixture","name":"Reviewed fixture app","category":"Tools",
                        "description":"Local utility","port":8101,"installable":True,"status":"not installed",
                        "loopback_only":True,"share_available":True,
                        "community_review":{"version":"1.0.0","license":"MIT","source":"https://github.com/example/fixture"}}
                    unreviewed={**reviewed,"id":"community-unreviewed","name":"Unreviewed fixture"}
                    unreviewed.pop("community_review")
                    planned_tailscale={"id":"tailscale","name":"Tailscale","category":"Communications",
                        "description":"Private remote access","port":None,"installable":False,
                        "status":"planned","admin_only":True}
                    page.route("**/api/modules",lambda route:route.fulfill(json=[reviewed,unreviewed,planned_tailscale]))
                    page.locator('[data-ag-section="apps"]').click()
                    open_section("marketplace")
                    page.locator("#marketplace-search").fill("")
                    page.locator("#marketplace-category").select_option("application")
                    expect(page.locator("#marketplace-list")).to_contain_text("Reviewed fixture app")
                    expect(page.locator("#marketplace-list")).not_to_contain_text("Unreviewed fixture")
                    expect(page.locator("#marketplace-list")).not_to_contain_text("Tailscale")
                    expect(page.locator("#marketplace-list")).to_contain_text("Not installed")
                    page.locator("#marketplace-list").get_by_role("button",name="View application").click()
                    expect(page.locator("#ag-app-detail-name")).to_contain_text("Reviewed fixture app")
                    expect(page.locator('[data-ag-section="apps"]')).to_have_attribute("aria-pressed","true")
                    expect(page.locator("#app-community-fixture").get_by_role("button",name="install",exact=True)).to_be_visible()
                    page.unroute("**/api/modules")
                    # Tailscale is an administrator control, not a launchable
                    # native web application. Never follow a fixture login URL.
                    tailscale={"id":"tailscale","name":"Tailscale","category":"Communications",
                        "description":"Private remote access","port":None,"installable":True,
                        "status":"running","admin_only":True}
                    connection={"state":"needs_login","login_url":"https://login.tailscale.com/a/test123"}
                    connection_calls=[]
                    def tailscale_connection(route):
                        assert route.request.method=="POST"
                        connection_calls.append(route.request.method)
                        route.fulfill(json=connection)
                    tailscale["status"]="not installed"
                    page.route("**/api/modules",lambda route:route.fulfill(json=[tailscale]))
                    page.route("**/api/admin/tailscale/status",tailscale_connection)
                    open_section("marketplace")
                    page.locator("#marketplace-category").select_option("application")
                    listing=page.locator("#marketplace-list")
                    expect(listing).to_contain_text("Tailscale")
                    listing.get_by_role("button",name="Set up Tailscale").click()
                    expect(page.locator("#ag-app-detail-name")).to_contain_text("Tailscale")
                    expect(page.locator("#app-tailscale").get_by_role("button",name="install",exact=True)).to_be_visible()
                    assert not connection_calls
                    tailscale["status"]="running"
                    open_section("marketplace")
                    listing.get_by_role("button",name="Manage Tailscale").click()
                    card=page.locator("#app-tailscale")
                    expect(card).to_be_visible()
                    expect(card.get_by_role("link",name="Open application",exact=True)).to_have_count(0)
                    expect(card.get_by_role("button",name="Favorite Tailscale")).to_have_count(0)
                    card.get_by_role("button",name="Connect / check status").click()
                    login=card.get_by_role("link",name="Sign in to Tailscale",exact=True)
                    expect(login).to_have_attribute("href",connection["login_url"])
                    expect(login).to_have_attribute("rel","noopener noreferrer")
                    card.get_by_role("button",name="Hide connection details").click()
                    expect(login).to_have_count(0)
                    connection["login_url"]="https://login.tailscale.com.evil.example/a/test123"
                    card.get_by_role("button",name="Connect / check status").click()
                    expect(card.get_by_role("button",name="Hide connection details")).to_be_visible()
                    expect(login).to_have_count(0)
                    card.get_by_role("button",name="Hide connection details").click()
                    connection.update(state="connected")
                    card.get_by_role("button",name="Connect / check status").click()
                    expect(card).to_contain_text("Signed in to Tailscale. Remote access is not configured.")
                    expect(login).to_have_count(0)
                    card.get_by_role("button",name="Hide connection details").click()
                    connection.update(state="needs_login",login_url="https://login.tailscale.com/a/test123")
                    card.get_by_role("button",name="Connect / check status").click()
                    expect(login).to_be_visible()
                    page.locator('[data-ag-app-tab="maintenance"]').click()
                    expect(login).to_have_count(0)
                    assert len(connection_calls)==4

                    # Exercise both route controls without contacting a tailnet.
                    route_calls=[]
                    def tailscale_route(route):
                        action=route.request.url.rsplit("/",1)[-1]
                        assert route.request.method=="POST"
                        assert action in {"enable","disable"}
                        route_calls.append((action,route.request.post_data_json))
                        connection["route"]="advertised" if action=="enable" else "disabled"
                        route.fulfill(status=202,json={"id":42})
                    page.route("**/api/admin/tailscale/route/*",tailscale_route)
                    # A queued route change must remain checkable even if activity fails.
                    page.route("**/api/admin/jobs",lambda route:route.fulfill(
                        status=503,json={"detail":"Test activity feed unavailable"}))
                    page.locator("#ag-app-back").click()
                    card.get_by_role("button",name="View details for Tailscale",exact=True).click()
                    connection.clear()
                    connection.update(state="connected",route="disabled")
                    card.get_by_role("button",name="Connect / check status").click()
                    expect(card).to_contain_text("Remote access is disabled.")
                    expect(card.get_by_role("button",name="Enable remote access")).to_have_count(0)
                    card.get_by_role("button",name="Hide connection details").click()
                    connection["appliance_route"]="192.168.25.7/32"
                    card.get_by_role("button",name="Connect / check status").click()
                    enable=card.get_by_role("button",name="Enable remote access")
                    enable.click()
                    dialog=page.get_by_role("dialog",name="Confirm action")
                    expect(dialog).to_contain_text("Approve it separately in Tailscale")
                    dialog.get_by_role("button",name="Cancel").click()
                    assert not route_calls
                    enable.click()
                    dialog.get_by_role("button",name="Continue").click()
                    expect(card.get_by_role("button",name="Connect / check status")).to_be_visible()
                    assert route_calls==[("enable",{"confirmed":True})]
                    expect(page.locator("#error")).to_contain_text("Test activity feed unavailable")
                    card.get_by_role("button",name="Connect / check status").click()
                    expect(card).to_contain_text("connectivity is not verified")
                    disable=card.get_by_role("button",name="Disable remote access")
                    disable.click()
                    expect(dialog).to_contain_text("disconnect your current remote session")
                    dialog.get_by_role("button",name="Cancel").click()
                    assert len(route_calls)==1
                    disable.click()
                    dialog.get_by_role("button",name="Continue").click()
                    expect(card.get_by_role("button",name="Connect / check status")).to_be_visible()
                    assert route_calls==[("enable",{"confirmed":True}),("disable",{"confirmed":True})]
                    card.get_by_role("button",name="Connect / check status").click()
                    expect(card).to_contain_text("Remote access is disabled.")
                    card.get_by_role("button",name="Hide connection details").click()
                    restart_path="**/api/admin/modules/tailscale/restart"
                    restarts=[]
                    def restart_app(route):
                        restarts.append(route.request.method)
                        route.fulfill(status=202,json={"id":43})
                    page.route(restart_path,restart_app)
                    page.route(restart_path,lambda r:r.fulfill(status=409,json={"detail":"Restart rejected"}),times=1)
                    restart=card.get_by_role("button",name="restart",exact=True)
                    stop=card.get_by_role("button",name="stop",exact=True)
                    restart.click()
                    expect(page.locator("#error")).to_contain_text("Restart rejected")
                    expect(stop).to_be_enabled()
                    restart.click()
                    expect(card.get_by_role("button",name="Restart queued")).to_be_disabled()
                    expect(stop).to_be_disabled()
                    assert restarts==["POST"]
                    page.unroute(restart_path)
                    page.unroute("**/api/admin/jobs")
                    page.unroute("**/api/admin/tailscale/route/*")
                    page.unroute("**/api/admin/tailscale/status")
                    page.unroute("**/api/modules")
                    open_section("marketplace")
                    page.locator("#marketplace-category").select_option("")


                    page.set_viewport_size({"width":390,"height":844})
                    page.unroute("**/api/admin/marketplace")
                    page.unroute("**/api/admin/marketplace/refresh")
                    page.unroute("**/api/admin/marketplace/content")
                    page.unroute("**/api/admin/marketplace/content/refresh")

                    # An interrupted page change keeps the current inventory and allows retry.
                    open_section("resources")
                    page.locator('[data-ag-resource-tab="inventory"]').click()
                    overview_url="**/api/admin/inventory/overview?**"
                    batch={"offset":0,"next_offset":8,"total_locations":9,"available_locations":8,
                           "unavailable_locations":0,"homebox_item_records":8,
                           "locations":[dict(label=f"Shelf {i}",module="homebox",state="available",
                                             item_records=1,native_label="Pantry") for i in range(1,9)]}
                    page.route(overview_url,lambda route:route.fulfill(json=batch))
                    pages=page.locator("#inventory-overview-pages")
                    expect(pages).to_be_hidden()
                    page.locator("#inventory-overview-form button").click()
                    forward=page.locator("#inventory-overview-next")
                    expect(forward).to_be_enabled()
                    page.route(overview_url,lambda route:route.abort(),times=1)
                    forward.click()
                    expect(page.locator("#inventory-overview-status")).to_contain_text("Showing previous results")
                    expect(page.locator("#inventory-overview-results")).to_contain_text("Shelf 8")
                    expect(forward).to_be_enabled()
                    batch.update(offset=8,next_offset=None,available_locations=1,homebox_item_records=1,
                                 locations=[dict(batch["locations"][0],label="Shelf 9")])
                    forward.click()
                    expect(page.locator("#inventory-overview-results")).to_contain_text("Shelf 9")
                    expect(page.locator("#inventory-overview-status")).to_be_hidden()
                    page.locator("#inventory-overview-basis").select_option("storage")
                    expect(pages).to_be_hidden()
                    page.unroute(overview_url)

                    # Geographic coverage stays independent of the current selection and graph readiness.
                    page.locator('[data-ag-section="resources"]').click()
                    page.locator('[data-ag-resource-tab="maps"]').click()
                    map_state={"state":"idle","detail":"","free_bytes":1024**3,"files":[],
                        "coverage":{"state":"declared","bbox":[9.45,47.04,9.63,47.28],"min_zoom":0,"max_zoom":12}}
                    routing_state={"state":"complete","detail":"","free_bytes":1024**3,"files":[],
                        "regions":[{"id":"liechtenstein","name":"Liechtenstein"}],
                        "verified_dataset":{"region":"liechtenstein","name":"Liechtenstein","slot":"region.osm.pbf"},
                        "selected_slot":"tiles","graph_ready":False,"original_ready":False,"candidate_ready":False}
                    page.route("**/api/admin/maps",lambda route:route.fulfill(json=map_state))
                    page.route("**/api/admin/routing-data",lambda route:route.fulfill(json=routing_state))
                    page.evaluate("async()=>{await refreshMaps();await refreshRoutingData();}")
                    expect(page.locator("#offline-map-advanced")).not_to_have_attribute("open","")
                    page.locator("#offline-map-advanced summary").click()
                    expect(page.locator("#region-coverage")).to_contain_text("verify before marking coverage")
                    expect(page.locator("#region-verify")).to_be_visible()
                    expect(page.locator("#region-routing")).to_contain_text("Selected graph not prepared")
                    page.locator("#region-preset").select_option("sc")
                    assert float(page.locator('#map-estimate [name="west"]').input_value())==-83.4
                    expect(page.locator("#region-coverage")).to_contain_text("9.450")
                    map_state["coverage"]["state"]="verified"
                    page.evaluate("async()=>{await refreshMaps();}")
                    expect(page.locator("#region-coverage")).to_contain_text("Verified local map extent")
                    expect(page.locator("#region-verify")).to_be_hidden()
                    map_state["archives"]=[
                        {"name":"region.pmtiles","coverage":dict(map_state["coverage"])},
                        {"name":"region-second.pmtiles","coverage":{"state":"verified","bbox":[-83,32,-79,35],"min_zoom":0,"max_zoom":12}},
                        {"name":"region-unverified.pmtiles","coverage":{"state":"declared","bbox":[-90,30,-87,35],"min_zoom":0,"max_zoom":12}}]
                    page.evaluate("async()=>{await refreshMaps();}")
                    expect(page.locator("#region-canvas")).to_have_attribute("data-verified-extents","2")
                    expect(page.locator("#region-coverage")).to_contain_text("2 verified local map extents")
                    expect(page.locator("#region-coverage")).to_contain_text("1 archive needs verification")
                    shot("mobile-multiple-local-coverage")
                    map_state["archives"].pop(1)
                    page.evaluate("async()=>{await refreshMaps();}")
                    expect(page.locator("#region-canvas")).to_have_attribute("data-verified-extents","1")
                    del map_state["archives"]
                    page.evaluate("async()=>{await refreshMaps();}")
                    page.locator("#region-view").select_option("world")
                    assert page.locator("#region-canvas").evaluate("e=>e.getBoundingClientRect().width<=innerWidth")
                    geographic={"id":"us/sc","name":"South Carolina","hierarchy":["North America","United States"],"path":"/north-america/us/south-carolina/south-carolina-latest.osm.pbf","pack_names":["Southeast"]}
                    group={"id":"southeast","name":"Southeast","members":[geographic],
                           "missing":["GA"],"ambiguous":[],"complete":False}
                    empty_pack={"id":"pnw","name":"Pacific Northwest","members":[],
                                "missing":["ID","OR","WA"],"ambiguous":[],"complete":False}
                    pack_calls=[]
                    def pack_lookup(route):
                        pack_calls.append(route.request.method)
                        route.fulfill(json={"region":geographic,"individual":geographic,"presets":[group],"broader_regions":[]})
                    page.route("**/api/admin/geography/packs?id=**",pack_lookup)
                    calls=[]
                    def geographic_search(route):
                        calls.append(route.request.method)
                        is_empty_pack="q=PNW&" in route.request.url
                        route.fulfill(json={"total":0 if is_empty_pack else 1,"offset":0,
                            "regions":[] if is_empty_pack else [geographic],
                            "matching_presets":[empty_pack] if is_empty_pack else [],
                            "source":"cached","checked_at":"2026-11-29T00:00:00Z","refresh_allowed":True})
                    page.route("**/api/admin/geography?q=**",geographic_search)
                    page.route("**/api/admin/geography/presets",
                               lambda route:route.fulfill(json={"presets":[group,empty_pack]}))
                    page.route("**/api/admin/geography/boundary?id=**",lambda route:route.fulfill(json={
                        "bbox":[-83,32,-79,35],"polygons":[[[[-83,32],[-79,32],[-79,35],[-83,35],[-83,32]]]]}))
                    page.locator("#offline-map-advanced summary").click()
                    page.locator("#offline-library-tab").click()
                    expect(page.locator("#offline-library-note")).to_contain_text("No downloaded maps")
                    expect(page.locator("#offline-download-panel")).to_be_hidden()
                    page.locator("#offline-find-maps").click()
                    expect(page.locator("#geography-search")).to_be_visible()
                    expect(page.locator("#offline-map-advanced")).not_to_have_attribute("open","")
                    query=page.locator('#geography-search [name="q"]')
                    query.fill("PNW")
                    query.press("Enter")
                    results=page.locator("#geography-results")
                    expect(results).to_contain_text("Pacific Northwest Pack")
                    expect(results).to_contain_text("No areas available in the saved catalog")
                    expect(results.get_by_role("button",name="Select Pacific Northwest Pack")).to_have_count(0)
                    page.locator("#geography-browse-groups summary").click()
                    expect(page.locator("#geography-group option[value=pnw]")).to_have_attribute("disabled","")
                    expect(page.locator("#geography-use-preset")).to_be_disabled()
                    page.locator("#geography-browse-groups summary").click()
                    query.fill("South Carolina")
                    query.press("Enter")
                    expect(results).to_contain_text("United States")
                    expect(page.locator("#geography-results")).to_contain_text("Included in: Southeast Pack")
                    geographic["local_map_state"]="verified"
                    page.locator('#geography-search button[type=submit]').click()
                    expect(page.locator("#geography-results")).to_contain_text("Map downloaded")
                    geographic["local_map_state"]="missing"
                    page.locator('#geography-search button[type=submit]').click()
                    expect(page.locator("#geography-results")).not_to_contain_text("Map downloaded")
                    expect(page.locator("#geography-results").get_by_role("button",name="Add South Carolina to selection")).to_be_hidden()
                    shot("mobile-geographic-search")
                    estimates=[]
                    pack_token="a"*32
                    def estimate_pack(route):
                        estimates.append(route.request.post_data_json)
                        map_state.update({"state":"pack-estimated","pack_token":pack_token,
                            "pack_items":[{"id":"us/sc","name":"South Carolina","archive":"region-sc.pmtiles","estimate_bytes":1000000}],
                            "pack_storage_estimate":{"archive_bytes":1000000,"peak_additional_bytes":2000000,
                                "required_free_bytes":3000000,"free_bytes":1024**3,"within_limit":True,"fits":True,"overlapping_bounds":[]}})
                        route.fulfill(status=202,json={"queued":True,"pack_token":pack_token})
                    page.route("**/api/admin/maps/pack-estimate",estimate_pack)
                    page.locator("#geography-results").get_by_role("button",name="South Carolina",exact=True).click()
                    expect(page.locator("#geography-review-title")).to_be_focused()
                    expect(page.locator("#geography-area-name")).to_have_text("South Carolina")
                    expect(page.locator("#geography-search")).to_be_hidden()
                    expect(page.locator("#geography-selected")).to_be_hidden()
                    expect(page.locator("#offline-map-confirm")).to_be_enabled()
                    expect(page.locator("#offline-map-confirm")).to_have_text("Download maps")
                    expect(page.locator("#offline-map-summary")).to_contain_text("Estimated storage")
                    assert estimates==[{"regions":["us/sc"],"build":None,"zoom":12}]
                    assert pack_calls==[]
                    page.locator("#geography-change").click()
                    expect(page.locator('#geography-search [name="q"]')).to_be_focused()
                    expect(page.locator("#offline-map-confirm")).to_be_hidden()
                    expect(page.locator("#geography-results").get_by_role("button",name="Add South Carolina to selection")).to_be_visible()
                    page.locator("#geography-review").click()
                    page.locator("#geography-area-details summary").click()
                    page.locator("#geography-clear").click()
                    expect(page.locator('#geography-search [name="q"]')).to_be_focused()
                    expect(page.locator("#geography-review")).to_be_hidden()
                    expect(page.locator("#offline-map-summary")).to_be_empty()
                    page.get_by_role("button",name="View packs for South Carolina").click()
                    expect(page.locator("#geography-packs-heading")).to_be_focused()
                    expect(page.locator("#geography-packs-list")).to_contain_text("Includes South Carolina")
                    expect(page.locator("#geography-packs-list")).to_contain_text("1 unresolved")
                    page.get_by_role("button",name="Select Southeast Pack",exact=True).click()
                    expect(page.locator("#geography-area-name")).to_have_text("Southeast Pack · 1 area")
                    expect(page.locator("#geography-selection-status")).to_contain_text("GA")
                    expect(page.locator("#geography-packs")).to_be_hidden()
                    expect(page.locator("#geography-selected")).to_be_hidden()
                    expect(page.locator("#offline-map-confirm")).to_be_enabled()
                    assert calls==["GET"]*4 and pack_calls==["GET"]
                    assert estimates==[{"regions":["us/sc"],"build":None,"zoom":12}]*2
                    assert page.locator("#map-pack-download").is_hidden()
                    nav_token="b"*32
                    nav_estimates=[]
                    def estimate_navigation(route):
                        nav_estimates.append(route.request.post_data_json)
                        routing_state.update({"state":"estimated","estimate_token":nav_token,"size_bytes":1000000,
                            "storage_estimate":{"archive_bytes":1000000,"required_free_bytes":2000000,
                                "within_limit":True,"fits":True,"graph_min_free_now_bytes":4000000,"graph_min_fits":True}})
                        route.fulfill(status=202,json={"queued":True,"estimate_token":nav_token})
                    page.route("**/api/admin/geography/routing-estimate",estimate_navigation)
                    page.locator("#geography-download-type").select_option("routes")
                    expect(page.locator("#offline-map-confirm")).to_have_text("Download routes")
                    expect(page.locator("#offline-map-confirm")).to_be_enabled()
                    assert len(estimates)==2
                    page.locator("#geography-download-type").select_option("both")
                    expect(page.locator("#offline-map-confirm")).to_have_text("Download maps and routes")
                    expect(page.locator("#offline-map-confirm")).to_be_enabled()
                    assert len(estimates)==3 and nav_estimates==[{"id":"us/sc"},{"id":"us/sc"}]
                    page.locator("#geography-change").click()
                    expect(page.locator("#offline-map-confirm")).to_be_hidden()
                    page.locator("#geography-review").click()
                    expect(page.locator("#offline-map-confirm")).to_be_enabled()
                    assert len(estimates)==3 and len(nav_estimates)==2
                    review_distance=page.locator("#offline-map-confirm").evaluate(
                        "button => button.getBoundingClientRect().bottom - document.querySelector('#geography-review-title').getBoundingClientRect().top")
                    assert 0 < review_distance < 450, review_distance
                    expect(page.locator("#offline-map-confirm")).to_be_in_viewport(ratio=1)
                    shot("mobile-geographic-presets")
                    page.set_viewport_size({"width":1440,"height":900})
                    shot("desktop-geographic-review")
                    page.set_viewport_size({"width":390,"height":844})
                    downloads=[]
                    def download_pack(route):
                        downloads.append(route.request.post_data_json)
                        map_state.update({"state":"downloading","completed":[],"offline_request":{"stage":"maps","detail":"Downloading maps"}})
                        map_state.pop("pack_storage_estimate",None)
                        route.fulfill(status=202,json={"queued":True})
                    page.route("**/api/admin/maps/offline-download",download_pack)
                    page.locator("#offline-map-confirm").click()
                    expect(page.locator("#offline-map-summary")).to_contain_text("Downloading maps")
                    assert downloads==[{"map_token":pack_token,"route_token":nav_token}]
                    expect(page.locator("#offline-map-confirm")).to_be_hidden()
                    map_state["offline_request"]={"stage":"prepare","detail":"Preparing offline directions"}
                    page.evaluate("async()=>{await refreshMaps();}")
                    expect(page.locator("#offline-map-summary")).to_contain_text("Preparing offline directions")
                    map_state["offline_request"]={"stage":"failed","detail":
                        "Not enough available memory. Close other workloads or choose a smaller area. Existing data retained."}
                    page.evaluate("async()=>{await refreshMaps();}")
                    expect(page.locator("#offline-map-summary")).to_contain_text("Download interrupted or failed")
                    expect(page.locator("#offline-map-summary")).to_contain_text("Not enough available memory.")
                    expect(page.locator("#offline-map-summary")).to_contain_text("Existing data retained.")
                    expect(page.locator("#offline-map-confirm")).to_be_hidden()
                    map_state["offline_request"]={"stage":"complete","detail":"Offline navigation prepared and started"}
                    page.evaluate("async()=>{await refreshMaps();}")
                    expect(page.locator("#offline-map-summary")).to_contain_text("Download complete")
                    page.unroute("**/api/admin/maps/offline-download")
                    page.unroute("**/api/admin/geography/routing-estimate")
                    routing_state.pop("estimate_token",None)
                    routing_state.pop("size_bytes",None)
                    routing_state.pop("storage_estimate",None)
                    routing_state["state"]="complete"
                    map_state.pop("offline_request",None)
                    page.unroute("**/api/admin/maps/pack-estimate")
                    map_state.pop("pack_token",None)
                    map_state.pop("pack_items",None)
                    map_state.pop("completed",None)
                    map_state["state"]="idle"
                    # Exercise the exact native smoke failure path without
                    # depending on a live catalog, download or long lifecycle.
                    # Keep real production UI event handling and responsiveness.
                    pnw_members=[
                        {"id":"us/"+code,"name":name,"hierarchy":["North America","United States"],
                         "path":"/north-america/us/"+name.lower()+"/"+name.lower()+"-latest.osm.pbf",
                         "local_map_state":"missing","pack_names":["Pacific Northwest"]}
                        for code,name in (("wa","Washington"),("or","Oregon"),("id","Idaho"))
                    ]
                    pnw={"id":"pnw","name":"Pacific Northwest","members":pnw_members,
                         "missing":[],"ambiguous":[],"complete":True}
                    def pnw_search(route):
                        assert "q=PNW&" in route.request.url
                        route.fulfill(json={"total":0,"offset":0,"regions":[],
                            "matching_presets":[pnw],"source":"cached","refresh_allowed":True})
                    page.unroute("**/api/admin/geography?q=**")
                    page.route("**/api/admin/geography?q=**",pnw_search)
                    # No WAN estimate; retain the production review flow.
                    page.route("**/api/admin/maps/pack-estimate",
                        lambda route:route.fulfill(status=409,json={"detail":"Disposable estimate unavailable"}))
                    page.route("**/api/admin/geography/routing-pack-estimate",
                        lambda route:route.fulfill(status=409,json={"detail":"Disposable estimate unavailable"}))
                    page.locator("#geography-change").click()
                    page.set_viewport_size({"width":1280,"height":900})
                    query.fill("PNW")
                    query.press("Enter")
                    pack=page.locator("#geography-results").get_by_role("button",name="Select Pacific Northwest Pack",exact=True)
                    expect(pack).to_be_visible()
                    page.set_viewport_size({"width":390,"height":844})
                    expect(pack).to_be_visible()
                    pack.click()
                    expect(page.locator("#geography-area-name")).to_have_text("Pacific Northwest Pack · 3 areas")
                    expect(page.locator("#geography-search")).to_be_hidden()
                    page.locator("#geography-download-type").select_option("maps")
                    page.locator("#geography-area-details summary").click()
                    expect(page.locator("#geography-selected button")).to_have_count(3)
                    page.locator("#geography-clear").click()
                    expect(query).to_be_focused()
                    expect(page.locator("#geography-review")).to_be_hidden()
                    page.unroute("**/api/admin/geography/routing-pack-estimate")
                    page.unroute("**/api/admin/maps/pack-estimate")
                    page.unroute("**/api/admin/geography/packs?id=**")
                    page.unroute("**/api/admin/geography/presets")
                    page.unroute("**/api/admin/geography?q=**")
                    page.unroute("**/api/admin/geography/boundary?id=**")
                    page.locator("#offline-map-advanced summary").click()
                    shot("mobile-world-coverage")
                    page.set_viewport_size({"width":1440,"height":900})
                    expect(page.locator("#region-view")).to_have_value("world")
                    shot("desktop-world-coverage")
                    map_state["coverage"]={"state":"missing"}
                    page.evaluate("async()=>{await refreshMaps();}")
                    expect(page.locator("#region-coverage")).to_contain_text("No local PMTiles archive")
                    expect(page.locator("#region-routing")).to_contain_text("Verified routing dataset")
                    page.unroute("**/api/admin/maps")
                    page.unroute("**/api/admin/routing-data")
                    page.set_viewport_size({"width":390,"height":844})

                    open_section("system")
                    page.locator('[data-ag-system-tab="health"]').click()
                    expect(page.locator("#backup-health-refresh")).to_be_visible()
                    shot("mobile-backup-health")
                    page.locator('[data-ag-system-tab="core"]').click()
                    release = "a" * 40
                    update_requests = []
                    def record_prepare(route):
                        update_requests.append(route.request.post_data_json)
                        route.fulfill(status=202, json={"accepted": True})
                    page.route("**/api/admin/core-update/prepare", record_prepare)
                    page.route("**/api/admin/core-update/status", lambda route: route.fulfill(json={
                        "activation_enabled": True, "releases": [release], "release_versions": {release:"1.1.0"}, "installed_version":"1.0.0", "phase": "idle"
                    }))
                    page.locator("#core-update-refresh").click()
                    expect(page.locator("#core-update-installed")).to_have_text("1.0.0")
                    expect(page.locator("#core-update-release option")).to_have_text("AfterGrid 1.1.0")
                    assert page.locator("#core-update-release").input_value()==release
                    page.route("**/api/admin/core-update/discover",lambda route:route.fulfill(json={
                        "installed_version":"1.0.0","latest_version":"1.2.0","comparison":"newer",
                        "notes":"<b>Plain text release notes</b>","notes_truncated":False,
                        "release_url":"https://github.com/ramseys1990/AfterGrid/releases/tag/v1.2.0"}))
                    page.locator("#core-update-discover").click()
                    expect(page.locator("#core-release-status")).to_contain_text("Not yet approved")
                    expect(page.locator("#core-release-status")).to_contain_text("1.2.0")
                    page.locator("#core-release-notes summary").click()
                    expect(page.locator("#core-release-notes-text")).to_have_text("<b>Plain text release notes</b>")
                    expect(page.locator("#core-release-notes-text b")).to_have_count(0)
                    expect(page.locator("#core-update-release option")).to_have_text("AfterGrid 1.1.0")
                    shot("mobile-versioned-core-update")
                    page.unroute("**/api/admin/core-update/discover")
                    update_modules=[
                        {"id":"kiwix","name":"Kiwix","category":"Knowledge","description":"Articles","port":8081,"status":"running","installable":True},
                        {"id":"homebox","name":"Homebox","category":"Inventory","description":"Inventory","port":8082,"status":"stopped","installable":True},
                        {"id":"grocy","name":"Grocy","category":"Inventory","description":"Supplies","port":8083,"status":"not installed","installable":True}]
                    page.route("**/api/modules",lambda route:route.fulfill(json=update_modules))
                    page.evaluate("async()=>{await renderModules();}")
                    expect(page.locator("#module-update-list article")).to_have_count(2)
                    policy_calls=[]
                    policies={}
                    def update_policy(route):
                        if route.request.method=="POST":
                            payload=route.request.post_data_json
                            policy_calls.append(payload)
                            row={"enabled":payload["enabled"],"backup":payload["backup"],"result":"not checked","job":None,"next_due":9999999999}
                            policies[payload["module"]]=row
                            route.fulfill(json=row)
                        else:route.fulfill(json={"applications":policies,"available":["kiwix","homebox"],"execution_enabled":True,"interval":"weekly"})
                    page.route("**/api/admin/application-update-policy",update_policy)
                    auto=page.locator('[data-auto-update="kiwix"]')
                    auto.locator("summary").click()
                    expect(auto.locator("select")).to_have_value("off")
                    expect(auto.locator("select")).to_be_enabled()
                    auto.locator("select").select_option("backup")
                    auto.get_by_role("button",name="Save").click()
                    expect(auto.locator('[role="status"]')).to_have_text("Enabled.")
                    auto.locator("select").select_option("off")
                    auto.get_by_role("button",name="Save").click()
                    expect(auto.locator('[role="status"]')).to_have_text("Off.")
                    assert policy_calls==[
                        {"module":"kiwix","enabled":True,"backup":True,"confirmed":True},
                        {"module":"kiwix","enabled":False,"backup":False,"confirmed":True}]
                    auto.locator("summary").click()
                    page.unroute("**/api/admin/application-update-policy")
                    module_checks=[]
                    def record_release_check(route):
                        ident=route.request.url.split("/")[-2]
                        module_checks.append(ident)
                        route.fulfill(json={"module":ident,"configured_version":"1.0.0","installed_matches_reference":True,
                            "latest_version":"1.1.0","comparison":"newer","notes":"<b>Module changelog</b>",
                            "notes_truncated":False,"release_url":"https://github.com/kiwix/kiwix-tools/releases/tag/1.1.0",
                            "image_review":{"status":"available" if ident=="kiwix" else "unavailable",
                                "update_available":ident=="kiwix","backup_supported":True}})
                    page.route("**/api/admin/modules/*/release-check",record_release_check)
                    page.locator("#module-update-check-all").click()
                    expect(page.locator("#module-update-message")).to_have_text("Release checks finished. Review each result.")
                    assert module_checks==["kiwix","homebox"]
                    expect(page.locator('[data-release-info="kiwix"]')).to_contain_text("Update available from the application publisher.")
                    expect(page.locator('[data-release-info="homebox"]')).to_contain_text("Image availability could not be confirmed.")
                    page.locator('[data-release-info="kiwix"] summary').click()
                    expect(page.locator('[data-release-info="kiwix"] .ag-release-notes')).to_have_text("<b>Module changelog</b>")
                    expect(page.locator('[data-release-info="kiwix"] .ag-release-notes b')).to_have_count(0)
                    page.locator('[data-release-info="kiwix"]').get_by_role("button",name="Install update").click()
                    expect(page.locator('[data-release-info="kiwix"]').get_by_role("button",name="Back up and update")).to_be_visible()
                    expect(page.locator('[data-release-info="kiwix"]').get_by_role("button",name="Update without backup")).to_be_visible()
                    page.locator('[data-release-info="kiwix"]').get_by_role("button",name="Cancel").click()
                    primary=page.locator("#core-update-discover")
                    secondary=page.locator("#core-update-refresh")
                    assert primary.evaluate("e => getComputedStyle(e).backgroundColor") != secondary.evaluate("e => getComputedStyle(e).backgroundColor")
                    assert secondary.evaluate("e => getComputedStyle(e).textTransform") == "none"
                    shot("mobile-central-updates")
                    open_section("activity")
                    page.locator('[data-ag-activity-tab="notifications"]').click()
                    page.locator("#ag-update-notices summary").click()
                    expect(page.locator("#ag-update-notice-release")).to_contain_text("Not yet approved")
                    expect(page.locator("#ag-update-notice-modules")).to_contain_text("Kiwix: Update available: 1.1.0")
                    expect(page.locator("#ag-update-notice-modules")).to_contain_text("Homebox: Newer release 1.1.0; update readiness not confirmed")
                    shot("mobile-notification-update-status")
                    page.locator("#ag-update-notice-open").click()
                    expect(page.locator('[data-ag-system-tab="core"]')).to_have_attribute("aria-pressed","true")
                    page.set_viewport_size({"width":1440,"height":900})
                    shot("desktop-central-updates")
                    page.set_viewport_size({"width":390,"height":844})
                    page.unroute("**/api/admin/modules/*/release-check")
                    page.unroute("**/api/modules")
                    page.evaluate("async()=>{await renderModules();}")
                    install = page.locator("#core-update-prepare")
                    choose = page.locator("#core-update-backup-choice")
                    install.click()
                    expect(choose).to_be_visible()
                    expect(page.locator("#core-update-choice-text")).to_contain_text("1.1.0")
                    page.locator("#core-update-cancel-choice").click()
                    expect(choose).to_be_hidden()
                    expect(install).to_be_focused()
                    assert not update_requests
                    # A fresh install prepares exactly once, then applies only after
                    # a matching candidate is confirmed. No Kopia calls on skip.
                    prepared_digest="b"*64
                    update_requests.clear()
                    skip_requests=[]
                    preparation={"finished":False,"phase":"idle"}
                    page.unroute("**/api/admin/core-update/prepare")
                    page.unroute("**/api/admin/core-update/status")
                    def guided_status(route):
                        result={"activation_enabled":True,"releases":[release],"release_versions":{release:"1.1.0"},
                                "installed_version":"1.0.0","phase":preparation["phase"],"maintenance_active":preparation["phase"]!="idle"}
                        if preparation["phase"]=="sealed":result["inventory_sha256"]="c"*64
                        if preparation["finished"]:
                            result.update(prepare_state="finished",candidate={"commit":release,"version":"1.1.0",
                                          "candidate_sha256":prepared_digest})
                        route.fulfill(json=result)
                    def guided_prepare(route):
                        update_requests.append(route.request.post_data_json)
                        preparation["finished"]=True
                        route.fulfill(status=202,json={"accepted":True})
                    def record_skip(route):
                        skip_requests.append(route.request.post_data_json)
                        route.fulfill(status=202,json={"accepted":True})
                    page.route("**/api/admin/core-update/status",guided_status)
                    page.route("**/api/admin/core-update/prepare",guided_prepare)
                    page.route("**/api/admin/core-update/apply",record_skip)
                    page.locator("#core-update-refresh").click()
                    install.click()
                    expect(page.locator("#core-update-backup")).to_be_enabled()
                    expect(page.locator("#core-update-skip-backup")).to_be_enabled()
                    shot("mobile-optional-core-backup")
                    page.locator("#core-update-skip-backup").click()
                    dialog=page.get_by_role("dialog",name="Skip backup and install")
                    expect(dialog.get_by_role("button",name="Cancel")).to_be_focused()
                    page.keyboard.press("Escape")
                    expect(dialog).to_be_hidden()
                    assert not update_requests and not skip_requests
                    page.locator("#core-update-skip-backup").click()
                    with page.expect_response("**/api/admin/core-update/apply"):
                        dialog.get_by_role("button",name="Skip backup and install").click()
                    assert update_requests==[{"commit":release,"confirmed":True}]
                    assert skip_requests==[{"candidate_sha256":prepared_digest,"skip_backup":True,"confirmed":True}]
                    expect(page.locator("#core-update-refresh")).to_be_enabled()
                    # The backup path is independent and must never silently
                    # fall back to skipping when a requested backup fails.
                    preparation["finished"]=False
                    update_requests.clear()
                    skip_requests.clear()
                    backup_requests=[]
                    def begin_backup(route):
                        backup_requests.append("begin")
                        route.fulfill(json={"active":True,"phase":"capturing"})
                    def fail_backup(route):
                        backup_requests.append("snapshot")
                        route.fulfill(status=409,json={"detail":"Backup unavailable"})
                    page.route("**/api/admin/recovery-maintenance/begin",begin_backup)
                    page.route("**/api/admin/backups/protected-snapshot",fail_backup)
                    page.locator("#core-update-refresh").click()
                    install.click()
                    page.locator("#core-update-backup").click()
                    backup_dialog=page.get_by_role("dialog",name="Back up first (recommended)")
                    backup_dialog.get_by_role("button",name="Back up first (recommended)").click()
                    expect(page.locator("#core-update-result")).to_contain_text("Backup unavailable")
                    assert update_requests==[{"commit":release,"confirmed":True}]
                    assert backup_requests==["begin","snapshot"] and not skip_requests
                    page.unroute("**/api/admin/recovery-maintenance/begin")
                    page.unroute("**/api/admin/backups/protected-snapshot")
                    # Independently exercise the successful backup choice using
                    # an explicit fresh fixture. The failed attempt is not retried.
                    preparation.update(finished=False,phase="idle")
                    update_requests.clear()
                    backup_requests.clear()
                    backup_jobs=[]
                    def successful_capture(route):
                        preparation["phase"]="capturing"
                        backup_requests.append("begin")
                        route.fulfill(json={"active":True,"phase":"capturing"})
                    def successful_backup_job(route):
                        endpoint=route.request.url.split("/api/admin/backups/")[-1]
                        backup_requests.append(endpoint)
                        job_id=100+len(backup_jobs)
                        backup_jobs.append({"id":job_id,"state":"succeeded","module":"core","action":"backup",
                                            "stage":"Completed","created":1796160000,"completed":1,"total":1,"log":""})
                        route.fulfill(status=202,json={"id":job_id})
                    def successful_seal(route):
                        preparation["phase"]="sealed"
                        backup_requests.append("seal")
                        route.fulfill(json={"active":True,"phase":"sealed","inventory_sha256":"c"*64})
                    page.route("**/api/admin/recovery-maintenance/begin",successful_capture)
                    page.route("**/api/admin/backups/protected-snapshot",successful_backup_job)
                    page.route("**/api/admin/backups/*/verify-snapshot",successful_backup_job)
                    page.route("**/api/admin/backups/recovery-manifest",successful_backup_job)
                    page.route("**/api/admin/recovery-maintenance/seal",successful_seal)
                    page.route("**/api/admin/jobs",lambda route:route.fulfill(json=backup_jobs))
                    page.locator("#core-update-refresh").click()
                    install.click()
                    page.locator("#core-update-backup").click()
                    with page.expect_response("**/api/admin/core-update/apply"):
                        backup_dialog.get_by_role("button",name="Back up first (recommended)").click()
                    assert update_requests==[{"commit":release,"confirmed":True}]
                    assert backup_requests==["begin","protected-snapshot","core/verify-snapshot",
                                            "protected-snapshot","worker/verify-snapshot","recovery-manifest","seal"]
                    assert skip_requests==[{"candidate_sha256":prepared_digest,"confirmed":True,"inventory_sha256":"c"*64}]
                    expect(page.locator("#core-update-refresh")).to_be_enabled()
                    for url in ("**/api/admin/recovery-maintenance/begin","**/api/admin/backups/protected-snapshot",
                                "**/api/admin/backups/*/verify-snapshot","**/api/admin/backups/recovery-manifest",
                                "**/api/admin/recovery-maintenance/seal","**/api/admin/jobs"):
                        page.unroute(url)
                    # A failed preparation appears without manual refresh, including in Activity.
                    page.unroute("**/api/admin/core-update/status")
                    auto_state={"prepare_state":"running","update_log":[{"time":1796160000,"step":"building_images"}]}
                    def automatic_status(route):
                        route.fulfill(json={"activation_enabled":True,"releases":[release],
                            "release_versions":{release:"1.1.0"},"installed_version":"1.0.0",
                            "phase":"idle","maintenance_active":False,**auto_state})
                    page.route("**/api/admin/core-update/status",automatic_status)
                    open_section("activity")
                    page.locator('[data-ag-activity-tab="notifications"]').click()
                    expect(page.locator("#ag-update-notice-core")).to_contain_text("Preparing reviewed update",timeout=15000)
                    failed_notice={"notification_id":"f"*64,"notification_time":1796160000,
                                   "outcome":"prepare_failed","reason":"storage_full","log":[{"time":1796160000,"step":"failed","reason":"storage_full"}]}
                    auto_state.update(prepare_state="failed",prepare_failure_reason="storage_full",
                                      notifications=[failed_notice],update_log=failed_notice["log"])
                    expect(page.locator("#ag-update-notice-core")).to_contain_text("ran out of storage space",timeout=20000)
                    expect(page.locator("#ag-update-notices")).to_have_attribute("open","")
                    expect(page.locator("#ag-update-notice-core")).to_contain_text("Update preparation failed")
                    update_row=page.locator('[data-notification-id="'+"f"*64+'"]')
                    expect(update_row).to_contain_text("AfterGrid update preparation failed")
                    expect(update_row).to_contain_text("ran out of storage space")
                    expect(update_row).to_have_attribute("data-unread","true")
                    update_row.get_by_role("button",name="Mark read").click()
                    expect(update_row).to_have_attribute("data-unread","false")
                    update_row.get_by_role("button",name="View log").click()
                    expect(page.locator("#core-update-log")).to_have_attribute("open","")
                    expect(page.locator("#core-update-log-text")).to_have_value(re.compile("Update failed.*ran out of storage space"))
                    expect(page.locator("#core-update-log-copy")).to_be_enabled()
                    page.locator("#core-update-log-current").click()
                    expect(page.locator("#core-update-log-text")).to_be_focused()
                    expect(page.locator("#core-update-result")).to_contain_text("Update preparation failed")
                    expect(page.locator("#core-update-help")).to_be_visible()
                    with page.expect_popup() as guide:
                        page.locator("#core-update-help").click()
                    expect(guide.value.locator("#update-troubleshooting")).to_be_visible()
                    guide.value.close()
                    shot("update-failure-help")
                    expect(install).to_be_hidden()
                    # A local read error is not an update failure. Reconnect without retrying a mutation.
                    page.unroute("**/api/admin/core-update/status")
                    page.route("**/api/admin/core-update/status",lambda route:route.abort())
                    expect(page.locator("#core-update-result")).to_contain_text("Reconnecting automatically",timeout=20000)
                    expect(page.locator("#ag-update-notice-core")).to_contain_text("ran out of storage space")
                    page.unroute("**/api/admin/core-update/status")
                    auto_state.update(status_available=False,prepare_state=None,prepare_failure_reason=None)
                    page.route("**/api/admin/core-update/status",automatic_status)
                    expect(page.locator("#core-update-result")).to_contain_text("Reconnecting automatically")
                    page.unroute("**/api/admin/core-update/status")
                    success_notice={"notification_id":"d"*64,"notification_time":1796160001,"outcome":"promoted","log":[{"time":1796160001,"step":"installed"}]}
                    auto_state.update(status_available=True,prepare_state="finished",apply_state="finished",outcome="promoted",installed_version="1.1.0",phase="sealed",maintenance_active=True,notifications=[success_notice])
                    page.route("**/api/admin/core-update/status",automatic_status)
                    expect(page.locator("#core-update-result")).to_contain_text("Reviewed update installed",timeout=20000)
                    expect(page.locator("#core-update-help")).to_be_hidden()
                    expect(page.locator("#version")).to_have_text("1.1.0")
                    # Retained receipts still populate the feed after cleanup.
                    auto_state.update(prepare_state=None,apply_state=None,outcome=None,phase="idle",maintenance_active=False,
                                      notifications=[success_notice,{"notification_id":"c"*64,"notification_time":1796160000,"outcome":"rolled_back"}])
                    open_section("activity")
                    page.locator('[data-ag-activity-tab="notifications"]').click()
                    expect(page.locator('[data-notification-id="'+"d"*64+'"]')).to_contain_text("AfterGrid update installed")
                    expect(page.locator('[data-notification-id="'+"c"*64+'"]')).to_contain_text("The update was not installed",timeout=20000)
                    page.locator('[data-notification-id="'+"d"*64+'"]').get_by_role("button",name="View log").click()
                    expect(page.locator("#core-update-log-text")).to_have_value(re.compile("Update installed"))
                    page.locator("#core-update-log-current").click()
                    page.unroute("**/api/admin/core-update/prepare")
                    page.unroute("**/api/admin/core-update/apply")
                    page.unroute("**/api/admin/core-update/status")
                    page.locator('[data-ag-system-tab="recovery"]').click()
                    expect(page.locator("#backup-manifest-generate")).to_be_visible()
                    shot("mobile-recovery")
                    page.set_viewport_size({"width":1440,"height":900})
                    expect(page.locator('[data-ag-section="system"]')).to_have_attribute("aria-pressed","true")
                    expect(page.locator('[data-ag-system-tab="recovery"]')).to_have_attribute("aria-pressed","true")
                    expect(page.locator("#backup-manifest-generate")).to_be_visible()
                    page.set_viewport_size({"width":390,"height":844})
                    expect(page.locator("#backup-manifest-generate")).to_be_visible()
                    # A failed activity refresh must not suggest resubmitting an accepted backup.
                    snapshots=[]
                    def accept_snapshot(route):
                        snapshots.append(route.request.post_data_json)
                        route.fulfill(status=202,json={"id":42})
                    page.route("**/api/admin/backups/core/snapshot",accept_snapshot)
                    page.route("**/api/admin/jobs",lambda route:route.abort())
                    page.locator("#backup-core-snapshot").click()
                    page.get_by_role("dialog",name="Confirm action").get_by_role("button",name="Continue").click()
                    expect(page.locator("#backup-core-snapshot")).to_be_enabled()
                    result=page.locator("#backup-core-result")
                    expect(result).to_contain_text("Core database snapshot queued.")
                    result.get_by_role("button",name="View recent jobs").click()
                    expect(page.locator('[data-ag-activity-tab="jobs"]')).to_have_attribute("aria-pressed","true")
                    assert snapshots==[{"confirmed":True}]
                    page.unroute("**/api/admin/jobs")
                    page.unroute("**/api/admin/backups/core/snapshot")
                    # Exercise account forms without creating or changing credentials.
                    for app in ("homebox","grocy","media","kolibri","notes"):
                        page.goto(BASE+"/native-setup/"+app)
                        check_tool_header("Account setup")
                        expect(page.locator("#back-to-app")).to_have_attribute("href","/#app-"+app)
                        expect(page.locator("#password-confirm")).to_be_visible()
                        expect(page.locator("#confirmed")).not_to_be_checked()
                        shot("mobile-account-"+app)
                        page.locator("#mode").select_option("verify")
                        expect(page.locator("#password-confirm")).to_be_hidden()
                        expect(page.locator("#guidance")).to_contain_text("Verification won’t change your password")
                        expect(page.locator("#submit")).to_have_text("Verify account")
                        if app=="media":
                            page.locator("#mode").select_option("finish-setup")
                            expect(page.locator("#submit")).to_have_text("Finish interrupted setup")
                        page.set_viewport_size({"width":1280,"height":900})
                        shot("desktop-account-"+app)
                        page.set_viewport_size({"width":390,"height":844})
                    # Custom appearance must survive unrelated preference changes.
                    import json
                    page.goto(BASE+"/contribute")
                    expect(page.locator("#contributor-admin")).to_be_visible()
                    check_tool_header("Marketplace")
                    page.set_viewport_size({"width":360,"height":800})
                    check_tool_header("Marketplace")
                    assert page.locator('#contributor-form [name="publisher"]').evaluate("e => e.getBoundingClientRect().width") >= 300
                    shot("small-mobile-contributor-header")
                    page.set_viewport_size({"width":390,"height":844})
                    form=page.locator("#contributor-form")
                    for name,value in {"id":"community.fixture.browser-draft","name":"Browser draft","description":"Local export only",
                        "publisher":"Fixture","license":"CC BY-SA 4.0","source_url":"https://example.invalid/fixture",
                        "attribution":"Fixture attribution","key":"/zim/wikipedia/browser.zim","size":"1024",
                        "date":"2026-01-01","sha256":"a"*64}.items():
                        form.locator('[name="'+name+'"]').fill(value)
                    # Wait for the actual local validation response before checking
                    # the export state; do not close an in-flight request on slow CI.
                    with page.expect_response(lambda response: response.url==BASE+"/api/admin/marketplace/contributor/validate"
                                              and response.request.method=="POST",timeout=20000) as validated:
                        form.locator('button[type="submit"]').click()
                    assert validated.value.ok, validated.value.text()
                    expect(page.locator("#contributor-export")).to_be_enabled()
                    expect(page.locator("#contributor-path")).to_have_text("content/community.fixture.browser-draft/1.0.0/manifest.json")
                    shot("mobile-contributor")
                    with page.expect_download() as exported:
                        page.locator("#contributor-export").click()
                    raw=Path(exported.value.path()).read_bytes()
                    from hashlib import sha256
                    assert json.loads(raw)["acquisition"]["key"]=="/zim/wikipedia/browser.zim"
                    expect(page.locator("#contributor-digest")).to_contain_text(sha256(raw).hexdigest())
                    form.locator('[name="sha256"]').fill("invalid")
                    expect(page.locator("#contributor-export")).to_be_disabled()
                    form.locator('button[type="submit"]').click()
                    expect(page.locator("#contributor-status")).to_contain_text("Invalid draft")
                    page.set_viewport_size({"width":1440,"height":900})
                    shot("desktop-contributor")
                    page.set_viewport_size({"width":390,"height":844})
                    page.goto(BASE+"/themes")
                    expect(page.locator("#theme-admin")).to_be_visible(timeout=20000)
                    check_tool_header("Appearance")
                    assert page.locator("#theme-list").evaluate("e => parseFloat(getComputedStyle(e).rowGap)") >= 8
                    # Studio is local-only, previews both modes, and refuses invalid contrast.
                    page.locator("#studio-template").select_option("overwatch")
                    page.locator("#studio-load").click()
                    expect(page.locator("#studio-form")).to_be_visible()
                    page.locator("#studio-name").fill("Studio roundtrip")
                    expect(page.locator("#studio-id")).to_have_value("local.studio-roundtrip")
                    expect(page.locator("#studio-preview svg")).to_have_count(2)
                    expect(page.locator("#studio-contrast")).to_contain_text("Accent focus contrast")
                    page.locator('#studio-colors input[data-token="text"]').evaluate("(e)=>{e.value='#101713';e.dispatchEvent(new Event('input',{bubbles:true}));}")
                    expect(page.locator("#studio-install")).to_be_disabled()
                    expect(page.locator("#studio-export")).to_be_disabled()
                    page.locator("#studio-reset").click()
                    page.get_by_role("dialog",name="Reset colors").get_by_role("button",name="Reset colors").click()
                    expect(page.locator("#studio-install")).to_be_enabled()
                    page.locator("#studio-mode").select_option("light")
                    expect(page.locator('#studio-colors input[data-token="bg"]')).to_have_value("#e9ede5")
                    page.locator("#studio-radius").fill("9")
                    expect(page.locator("#studio-radius-value")).to_have_text("9 px")
                    shot("mobile-theme-studio")
                    page.set_viewport_size({"width":1440,"height":900})
                    shot("desktop-theme-studio")
                    page.set_viewport_size({"width":390,"height":844})
                    with page.expect_download() as exported:
                        page.locator("#studio-export").click()
                    draft=json.loads(Path(exported.value.path()).read_text())
                    assert draft["theme"]["id"]=="local.studio-roundtrip" and draft["theme"]["radius"]==9
                    assert page.request.get(BASE+"/api/themes").json()["packages"]==[]
                    page.locator("#studio-install").click()
                    dialog=page.get_by_role("dialog",name="Save theme")
                    dialog.get_by_role("button",name="Cancel").click()
                    expect(page.locator("#studio-install")).to_be_focused()
                    assert page.request.get(BASE+"/api/themes").json()["packages"]==[]
                    page.locator("#studio-install").click()
                    dialog.get_by_role("button",name="Save theme").click()
                    expect(page.locator("#studio-status")).to_contain_text("Theme saved")
                    assert page.request.get(BASE+"/api/themes").json()=={"packages":[draft],"default":"overwatch"}
                    expect(page.locator("html")).to_have_attribute("data-ag-theme","overwatch")
                    page.locator("#theme-list article",has_text="Studio roundtrip").get_by_role("button",name="Remove theme").click()
                    page.get_by_role("dialog",name="Remove theme").get_by_role("button",name="Remove theme").click()
                    expect(page.locator("#theme-message")).to_have_text("Theme removed.")
                    # Reproduce the representative publisher submission from real Studio controls.
                    page.locator("#studio-template").select_option("essential")
                    page.locator("#studio-load").click()
                    page.get_by_role("dialog",name="Replace draft").get_by_role("button",name="Replace draft").click()
                    expect(page.locator("#studio-name")).to_have_value("Essential custom")
                    page.locator("#studio-name").fill("Harbor")
                    page.locator("#studio-author").fill("AfterGrid")
                    page.locator("#studio-description").fill("Calm maritime teal palettes with clear, high-contrast surfaces.")
                    page.locator("#studio-radius").fill("10")
                    page.locator("#studio-form").get_by_text("Package details",exact=True).click()
                    page.locator("#studio-id").fill("community.aftergrid.harbor")
                    colors={
                        "light":{"bg":"#EEF5F6","panel":"#FFFFFF","sidebar":"#DDEDEF","text":"#183438","muted":"#3E5D61","accent":"#17636B","onAccent":"#FFFFFF","border":"#78969B","hero":"#D5E9EB"},
                        "dark":{"bg":"#101C21","panel":"#1C2E35","sidebar":"#14262D","text":"#E5F2F3","muted":"#A9C2C5","accent":"#8FDAD5","onAccent":"#123237","border":"#536F75","hero":"#25444A"},
                    }
                    for mode,palette in colors.items():
                        page.locator("#studio-mode").select_option(mode)
                        for token,value in palette.items():
                            page.locator('#studio-colors input[data-token="'+token+'"]').evaluate(
                                "(e,v)=>{e.value=v;e.dispatchEvent(new Event('input',{bubbles:true}));}",value)
                    expect(page.locator("#studio-contrast")).to_contain_text("Text contrast 5.50:1")
                    with page.expect_download() as harbor:
                        page.locator("#studio-export").click()
                    raw=Path(harbor.value.path()).read_bytes()
                    assert len(raw)==806 and sha256(raw).hexdigest()=="33902895e495d051fca82e6722cb5123e35932eb997c4adcce74dcb297ccbcd5"
                    assert json.loads(raw)["theme"]["id"]=="community.aftergrid.harbor"
                    shot("mobile-harbor-theme-studio")
                    page.set_viewport_size({"width":1440,"height":900})
                    shot("desktop-harbor-theme-studio")
                    page.set_viewport_size({"width":390,"height":844})
                    page.locator("#studio-install").click()
                    page.get_by_role("dialog",name="Save theme").get_by_role("button",name="Save theme").click()
                    expect(page.locator("#studio-status")).to_contain_text("Theme saved")
                    assert page.request.get(BASE+"/api/themes").json()=={"packages":[json.loads(raw)],"default":"overwatch"}
                    # Real browser transfer, no worker or off-origin requests.
                    page.goto(BASE+"/portable")
                    expect(page.locator("#portable-available")).to_contain_text("Harbor")
                    check_tool_header("Portable resources")
                    assert page.locator("#portable-rights").evaluate("e => e.getBoundingClientRect().width") == 20
                    page.locator("#portable-available input").check()
                    expect(page.locator("#portable-prepare")).to_be_disabled()
                    page.locator("#portable-rights").check()
                    page.locator("#portable-prepare").click()
                    expect(page.locator("#portable-download")).to_be_visible(timeout=20000)
                    shot("mobile-portable-export")
                    with page.expect_download() as transfer:
                        page.locator("#portable-download").click()
                    portable_zip=root/"portable.zip"
                    transfer.value.save_as(str(portable_zip))
                    page.locator("#portable-clear-export").click()
                    clear_dialog=page.get_by_role("dialog",name="Clear ZIP")
                    expect(clear_dialog.get_by_role("button",name="Cancel")).to_be_focused()
                    shot("portable-clear-confirmation")
                    page.keyboard.press("Escape")
                    expect(page.locator("#portable-clear-export")).to_be_focused()
                    expect(page.locator("#portable-download")).to_be_visible()
                    page.locator("#portable-clear-export").click()
                    clear_dialog.get_by_role("button",name="Clear ZIP").click()
                    expect(page.locator("#portable-download")).to_be_hidden()
                    assert page.request.get(BASE+"/api/themes").json()["packages"]==[json.loads(raw)]
                    # Remove the disposable fixture, then import its actual exported ZIP.
                    page.goto(BASE+"/themes")
                    expect(page.locator("#theme-list article",has_text="Harbor")).to_be_visible()
                    page.locator("#theme-list article",has_text="Harbor").get_by_role("button",name="Remove theme").click()
                    page.get_by_role("dialog",name="Remove theme").get_by_role("button",name="Remove theme").click()
                    expect(page.locator("#theme-message")).to_have_text("Theme removed.")
                    page.goto(BASE+"/portable")
                    expect(page.locator("#portable-available")).to_contain_text("No resources to export")
                    page.locator("#portable-file").set_input_files(str(portable_zip))
                    page.locator("#portable-upload").click()
                    expect(page.locator("#portable-review")).to_be_enabled(timeout=20000)
                    page.locator("#portable-review").click()
                    expect(page.locator("#portable-items")).to_contain_text("Harbor · new")
                    expect(page.locator("#portable-confirm")).to_be_enabled()
                    shot("mobile-portable-review")
                    page.set_viewport_size({"width":1440,"height":900})
                    shot("desktop-portable-review")
                    page.route("**/api/admin/portable",lambda r:r.fulfill(status=503,json={"detail":"Offline"}),times=1)
                    page.locator("#portable-confirm").click()
                    page.get_by_role("dialog",name="Import resources").get_by_role("button",name="Import resources").click()
                    expect(page.locator("#portable-reload")).to_be_visible()
                    expect(page.locator("#portable-status")).to_contain_text("Import complete")
                    expect(page.locator("#portable-review")).to_be_disabled()
                    page.locator("#portable-reload").click()
                    expect(page.locator("#portable-reload")).to_be_hidden()
                    assert page.request.get(BASE+"/api/themes").json()["packages"]==[json.loads(raw)]
                    page.locator("#portable-review").click()
                    expect(page.locator("#portable-items")).to_contain_text("Harbor · present")
                    page.locator("#portable-clear-import").click()
                    page.get_by_role("dialog",name="Clear ZIP").get_by_role("button",name="Clear ZIP").click()
                    expect(page.locator("#portable-import-staged")).to_be_hidden()
                    assert page.request.get(BASE+"/api/themes").json()["packages"]==[json.loads(raw)]
                    # Rendered reader controls use a disposable worker response
                    # fixture; actual worker and native admission are tested separately.
                    reader_fixture={"export":{"size_bytes":None,"interrupted":False},"import":{"size_bytes":None,"interrupted":False}}
                    reader_jobs=[]
                    def reader_upload(route):
                        reader_fixture["import"]["size_bytes"]=3
                        route.fulfill(json={"size_bytes":3})
                    def reader_job(route):
                        assert route.request.post_data_json=={"action":"import","confirmed":True}
                        reader_jobs.append({"id":1,"module":"kiwix","action":"portable-reader-import","state":"succeeded","stage":"Complete"})
                        route.fulfill(status=202,json={"id":1})
                    page.route("**/api/admin/portable-reader",lambda route:route.fulfill(json=reader_fixture))
                    page.route("**/api/admin/portable-reader/upload",reader_upload)
                    page.route("**/api/admin/portable-reader/jobs",reader_job)
                    page.route("**/api/admin/jobs",lambda route:route.fulfill(json=reader_jobs))
                    page.locator("#portable-reader-section summary").click()
                    expect(page.locator("#reader-transfer-controls")).to_be_visible()
                    expect(page.locator("#reader-prepare")).to_be_disabled()
                    page.locator("#reader-rights").check()
                    expect(page.locator("#reader-prepare")).to_be_enabled()
                    page.locator("#reader-file").set_input_files({"name":"reader.zip","mimeType":"application/zip","buffer":b"zip"})
                    page.locator("#reader-upload").click()
                    expect(page.locator("#reader-install")).to_be_enabled()
                    page.locator("#reader-install").click()
                    page.get_by_role("dialog",name="Install Kiwix").get_by_role("button",name="Install Kiwix").click()
                    expect(page.locator("#reader-transfer-status")).to_contain_text("Kiwix is ready")
                    shot("desktop-portable-reader")
                    page.set_viewport_size({"width":390,"height":844})
                    shot("mobile-portable-reader")
                    for path in ("**/api/admin/portable-reader","**/api/admin/portable-reader/upload","**/api/admin/portable-reader/jobs","**/api/admin/jobs"):
                        page.unroute(path)
                    page.set_viewport_size({"width":390,"height":844})
                    page.goto(BASE+"/themes")
                    expect(page.locator("#theme-list article",has_text="Harbor")).to_be_visible()
                    page.locator("#theme-list article",has_text="Harbor").get_by_role("button",name="Remove theme").click()
                    page.get_by_role("dialog",name="Remove theme").get_by_role("button",name="Remove theme").click()
                    expect(page.locator("#theme-message")).to_have_text("Theme removed.")
                    page.get_by_text("Import an existing theme package",exact=True).click()
                    package=page.request.get(BASE+"/api/themes/template/overwatch").json()
                    package["theme"]["id"]="local.motion-regression"
                    package["theme"]["name"]="Motion regression"
                    page.locator("#theme-package").fill(json.dumps(package))
                    page.locator("#theme-import-form button").click()
                    expect(page.locator("#theme-message")).to_contain_text("Theme installed.")
                    page.locator("#ag-appearance summary").click()
                    page.locator("#ag-theme").select_option("local.motion-regression")
                    page.locator("#ag-motion").check()
                    expect(page.locator("html")).to_have_attribute("data-ag-theme","local.motion-regression")
                    expect(page.locator("html")).to_have_attribute("data-ag-motion","reduced")
                    page.keyboard.press("Escape")
                    page.reload()
                    expect(page.locator("html")).to_have_attribute("data-ag-theme","local.motion-regression")
                    expect(page.locator("html")).to_have_attribute("data-ag-motion","reduced")
                    page.locator("#ag-appearance summary").click()
                    page.locator("#ag-motion").uncheck()
                    expect(page.locator("html")).to_have_attribute("data-ag-theme","local.motion-regression")
                    expect(page.locator("html")).to_have_attribute("data-ag-motion","normal")
                    page.keyboard.press("Escape")
                    page.locator("#theme-list article",has_text="Motion regression").get_by_role("button",name="Remove theme").click()
                    confirmation = page.get_by_role("dialog", name="Remove theme")
                    expect(confirmation.get_by_role("button", name="Cancel")).to_be_focused()
                    confirmation.get_by_role("button", name="Remove theme").click()
                    expect(page.locator("#theme-message")).to_have_text("Theme removed.")
                    expect(page.locator("html")).to_have_attribute("data-ag-theme","overwatch")
                    page.goto(BASE)
                    expect(page.locator("#ag-navigation")).to_be_visible(timeout=20000)
                    open_section("system")
                    job = {"id": 1, "module": "kiwix", "action": "install", "state": "failed",
                           "stage": "Initial failure", "log": "Original log", "total": 2, "completed": 1,
                           "created": 1780000000, "notification_id": "e"*64}
                    page.route("**/api/admin/jobs", lambda route: route.fulfill(json=[job]))
                    open_section("activity")
                    page.locator('[data-ag-activity-tab="notifications"]').click()
                    feed=page.locator("#ag-notification-list")
                    expect(feed).to_contain_text("Initial failure")
                    expect(feed).not_to_contain_text("Original log")
                    expect(page.locator("#ag-notification-status")).to_contain_text("1 unread")
                    shot("mobile-notifications")
                    feed.get_by_role("button",name="Mark read",exact=True).click()
                    expect(page.locator("#ag-notification-status")).to_contain_text("0 unread")
                    assert "e"*64 in page.evaluate("JSON.parse(localStorage.getItem('aftergrid-notification-read-v1'))")
                    page.reload()
                    open_section("activity")
                    page.locator('[data-ag-activity-tab="notifications"]').click()
                    expect(feed).to_contain_text("Initial failure")
                    expect(page.locator("#ag-notification-status")).to_contain_text("0 unread")
                    page.locator('[data-ag-activity-tab="jobs"]').click()
                    retry = page.get_by_role("button", name="Retry this application")
                    output = page.locator("#jobs details")
                    output.locator("summary").click()
                    retry.focus()
                    job.update(stage="Failure detail updated", log="Updated log")
                    expect(output).to_contain_text("Updated log")
                    expect(output).to_have_attribute("open", "")
                    expect(retry).to_be_focused()
                    job.update(state="running", stage="Installing")
                    expect(retry).to_have_count(0)
                    expect(page.locator("#jobs")).to_be_focused()
                    job.update(state="failed",stage="Retry available")
                    expect(retry).to_be_visible()
                    installs=[]
                    def accept_retry(route):
                        installs.append(route.request.method)
                        route.fulfill(status=202,json={"id":2})
                    page.route("**/api/admin/modules/kiwix/install",accept_retry)
                    page.unroute("**/api/admin/jobs")
                    page.route("**/api/admin/jobs", lambda route: route.abort())
                    retry.click()
                    page.get_by_role("dialog",name="Retry",exact=True).get_by_role("button",name="Retry",exact=True).click()
                    queued=page.locator("#jobs").get_by_role("button",name="Retry queued")
                    expect(queued).to_be_disabled()
                    page.route("**/api/admin/content/downloads", lambda route: route.fulfill(json=[
                        {"key": "test", "name": "Independent download", "state": "running",
                         "detail": "Still refreshing", "bytes": 1, "size": 2}
                    ]))
                    poll_status = page.locator("#ag-poll-status")
                    expect(poll_status).to_contain_text("Could not refresh activity")
                    assert poll_status.evaluate("e => getComputedStyle(e).color") == page.locator("#error").evaluate("e => getComputedStyle(e).color")
                    assert poll_status.evaluate("e => getComputedStyle(e).borderTopStyle") == "solid"
                    expect(page.locator("#downloads")).to_contain_text("Independent download")
                    expect(queued).to_be_disabled()
                    assert installs==["POST"]
                    page.unroute("**/api/admin/modules/kiwix/install")
                    # Latest map/routing status joins the feed without another poller.
                    page.route("**/api/admin/maps", lambda route: route.fulfill(json={
                        "state":"failed","detail":"Map fixture failed","notification_id":"a"*64,
                        "notification_time":1780000001,"files":[],"free_bytes":1000}))
                    open_section("activity")
                    page.locator('[data-ag-activity-tab="notifications"]').click()
                    expect(page.locator("#ag-notification-list")).to_contain_text("Map fixture failed")
                    expect(page.locator("#ag-notification-status")).to_contain_text("job history")
                    page.locator("#ag-notification-list").get_by_role("button",name="View map downloads").click()
                    expect(page.locator('[data-ag-resource-tab="maps"]')).to_have_attribute("aria-pressed","true")
                    page.unroute("**/api/admin/maps")
                    page.unroute("**/api/admin/jobs")
                    page.route("**/api/admin/jobs", lambda route: route.fulfill(json=[]))
                    expect(poll_status).not_to_contain_text("activity")
                    page.unroute("**/api/admin/jobs")
                    page.unroute("**/api/admin/content/downloads")
                    page.locator("#auth").click()
                    expect(page.locator("#auth")).to_have_text("Administrator login")
                    expect(page.locator('[data-ag-section="system"]')).to_have_count(0)
                    expect(page.locator('[data-ag-section="marketplace"]')).to_have_count(0)
                    expect(page.locator("#ag-notification-list article")).to_have_count(0)
                    expect(page.locator("#ag-marketplace")).to_be_hidden()
                    page.locator("#ag-search-open").click()
                    page.locator("#ag-search-query").fill("networking")
                    page.locator("#ag-search-results").get_by_role("button",name="Offline help",exact=True).click()
                    expect(page.locator("#help-guides article")).to_have_count(10)
                    page.route("**/api/status",lambda route:route.abort())
                    page.reload()
                    expect(page.locator("#help-version")).to_contain_text("version unavailable")
                    page.locator("#help-search").fill("first 24 hours")
                    expect(page.locator("#field-guide")).to_be_visible()
                    expect(page.locator("#field-guide")).to_contain_text("Offline readiness exercise")
                    expect(page.locator("#field-guide a[href='https://stacks.cdc.gov/view/cdc/128149']")).to_be_visible()
                    page.locator("#help-search").fill("routing graph")
                    expect(page.locator("#maps-guide")).to_be_visible()
                    page.unroute("**/api/status")
                    page.get_by_role("link",name="AfterGrid home").click()
                    expect(page.locator("#auth")).to_have_text("Administrator login")
                    page.locator('#preparedness a[href="#ag-applications"]').click()
                    expect(page.locator("#ag-applications")).to_be_visible()
                    page.locator('[data-ag-section="home"]').click()
                    page.locator('#preparedness a[href="#ag-applications"]').click()
                    expect(page.locator("#ag-applications")).to_be_visible()
                    expect(page.locator("#catalog article")).to_have_count(0)
                    expect(page.locator("#ag-catalog-count")).to_have_text("No accessible apps yet.")
                    expect(page.locator("#ag-applications .ag-catalog-filters")).to_be_hidden()
                    expect(page.locator("#ag-catalog-refresh")).to_be_visible()
                    shot("household-empty-apps")
                    page.set_viewport_size({"width":1440,"height":900})
                    expect(page.locator('[data-ag-section="apps"]')).to_have_attribute("aria-pressed","true")
                    expect(page.locator("#ag-applications")).to_be_visible()
                    page.locator('[data-ag-section="home"]').click()
                    expect(page.locator('#preparedness-grid article:visible')).to_have_count(4)
                    assert page.locator("#preparedness-grid").evaluate("e => getComputedStyle(e).gridTemplateColumns.split(' ').length")==2
                    expect(page.locator(".ag-comms-long")).to_be_visible()
                    expect(page.locator(".ag-comms-short")).to_be_hidden()
                    modules = [
                        {"id": "kiwix", "name": "Offline library", "category": "Knowledge",
                         "description": "Local articles", "port": 8081, "installable": True,
                         "status": "running"},
                        {"id": "kopia", "name": "Kopia", "category": "System",
                         "description": "Backups", "port": 8090, "installable": True,
                         "status": "running", "admin_only": True},
                    ]
                    page.route("**/api/modules", lambda route: route.fulfill(json=modules))
                    page.reload()
                    page.locator('[data-ag-section="apps"]').click()
                    favorite = page.get_by_role("button", name="Favorite Offline library")
                    expect(favorite).to_have_attribute("aria-pressed", "false")
                    expect(page.get_by_role("button", name="Favorite Kopia")).to_have_count(0)
                    favorite.click()
                    expect(favorite).to_have_attribute("aria-pressed", "true")
                    page.locator('[data-ag-section="home"]').click()
                    expect(page.locator('[data-ag-tile="knowledge"]')).to_be_visible()
                    assert page.locator("#preparedness-grid").evaluate("e => getComputedStyle(e).gridTemplateColumns.split(' ').length")==3
                    shortcut = page.locator("#ag-favorites").get_by_role("link", name="Offline library")
                    expect(shortcut).to_have_attribute("href", "http://127.0.0.1:8081/")
                    page.reload()
                    expect(shortcut).to_be_visible()
                    # Guest can personalize without changing authorization or favorite state.
                    customize.locator("summary").click()
                    customize.get_by_role("button",name="Move Applications up").focus()
                    page.keyboard.press("Enter")
                    customize.get_by_role("checkbox",name="Applications",exact=True).uncheck()
                    expect(shortcut).to_be_hidden()
                    customize.get_by_role("checkbox",name="Applications",exact=True).check()
                    expect(shortcut).to_be_visible()
                    expect(page.locator('[data-ag-section="system"]')).to_have_count(0)
                    customize.get_by_role("button",name="Reset layout").click()
                    customize.get_by_role("button",name="Done").click()
                    modules[0]["status"] = "stopped"
                    page.locator("#preparedness-refresh").click()
                    expect(shortcut).to_have_count(0)
                    modules[0]["status"] = "running"
                    expect(page.locator("#preparedness-refresh")).to_be_enabled()
                    page.locator("#preparedness-refresh").click()
                    expect(shortcut).to_be_visible()
                    page.locator('[data-ag-section="apps"]').click()
                    favorite.click()
                    expect(favorite).to_have_attribute("aria-pressed", "false")
                    page.locator('[data-ag-section="home"]').click()
                    expect(shortcut).to_have_count(0)
                    page.unroute("**/api/modules")
                    # Fast real-core coverage of the compact rail before native smoke.
                    for width in (851,1024,1280,1440,1920):
                        page.set_viewport_size({"width":width,"height":900})
                        for theme in ("overwatch","essential","fortress","outpost"):
                            page.locator("#ag-appearance summary").click()
                            page.locator("#ag-theme").select_option(theme)
                            page.locator("#ag-density").select_option("compact")
                            page.locator("#ag-motion").check()
                            page.keyboard.press("Escape")
                            page.locator("#ag-sidebar-toggle").click()
                            expect(page.locator("html")).to_have_attribute("data-ag-rail","compact")
                            expect_rail_width(page,60,80)
                            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), (width,theme)
                            page.locator("#ag-sidebar-toggle").click()
                            expect(page.locator("html")).to_have_attribute("data-ag-rail","expanded")
                            expect_rail_width(page,180,220)
                            assert page.locator("#ag-search-open").evaluate("e => e.getBoundingClientRect().width") >= 220
                    page.set_viewport_size({"width":1440,"height":900})
                    page.locator("#ag-sidebar-toggle").click()
                    page.reload()
                    expect(page.locator("html")).to_have_attribute("data-ag-rail","compact")
                    expect(page.locator("#ag-navigation")).to_be_visible()
                    expect_rail_width(page,66,66)
                    page.locator("#ag-sidebar-toggle").click()
                    expect(page.locator("html")).to_have_attribute("data-ag-rail","expanded")
                    page.locator("#ag-appearance summary").click()
                    page.locator("#ag-appearance-reset").click()
                    page.keyboard.press("Escape")
                    open_section("all")
                    expect(page.locator("#ag-applications")).to_be_visible()
                    page.locator('[data-ag-section="home"]').click()
                    for width,height,label in ((390,844,"mobile"),(768,1024,"tablet"),(1440,900,"desktop")):
                        page.set_viewport_size({"width":width,"height":height})
                        page.locator('[data-ag-section="home"]').click()
                        page.locator("#ag-appearance summary").click()
                        for theme in ("overwatch","outpost","essential","fortress"):
                            page.locator("#ag-theme").select_option(theme)
                            for mode in ("light","dark"):
                                page.locator("#ag-mode").select_option(mode)
                                page.keyboard.press("Escape")
                                shot(label+"-"+theme+"-"+mode)
                                page.locator("#ag-appearance summary").click()
                        page.keyboard.press("Escape")
                    # Search should dim the page behind the modal in normal appearance.
                    page.locator("#ag-search-open").click()
                    expect(page.locator("#ag-search-query")).to_be_focused()
                    assert page.locator("#ag-search-dialog").evaluate("e => getComputedStyle(e, '::backdrop').backgroundColor") == "rgba(0, 0, 0, 0.64)"
                    shot("desktop-search-modal")
                    page.keyboard.press("Escape")
                    page.emulate_media(color_scheme="dark", forced_colors="active", reduced_motion="reduce")
                    page.locator("#ag-appearance summary").click()
                    page.locator("#ag-mode").select_option("system")
                    expect(page.locator("html")).to_have_attribute("data-ag-mode", "dark")
                    page.emulate_media(color_scheme="light")
                    expect(page.locator("html")).to_have_attribute("data-ag-mode", "light")
                    page.keyboard.press("Escape")
                    search = page.get_by_role("button", name="Search pages and apps")
                    search.focus()
                    page.keyboard.press("Enter")
                    expect(page.locator("#ag-search-query")).to_be_focused()
                    page.keyboard.press("Escape")
                    expect(search).to_be_focused()
                    shot("desktop-forced-colors")
                    assert not errors,errors
                    assert not external,external
                    print("Core-only browser acceptance passed; actual core, no worker, no off-origin browser requests.")
                finally:
                    context.close();browser.close()
        finally:
            server.terminate()
            try:server.wait(timeout=10)
            except subprocess.TimeoutExpired:server.kill();server.wait()

if __name__=="__main__":
    main()
