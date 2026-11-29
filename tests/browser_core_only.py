"""Real FastAPI + Chromium smoke for core-only setup; no Docker or worker.

This deliberately exercises a disposable core with an unavailable worker.
It is not the native module lifecycle, routing, or live LAN acceptance suite.
"""
import os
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
                page=context.new_page()
                page.on("pageerror",lambda e:errors.append(str(e)))
                def shot(name):
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"),name
                    page.screenshot(path=str(screenshots/(name+".png")),full_page=True,animations="disabled")
                try:
                    page.goto(BASE)
                    expect(page.locator("#setup")).to_be_visible(timeout=20000)
                    shot("mobile-setup")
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
                    shot("mobile-core-only-overview")
                    page.locator('[data-ag-section="system"]').click()
                    expect(page.locator("#backup-health-refresh")).to_be_visible()
                    shot("mobile-backup-health")
                    with page.expect_response("**/api/admin/backups/schedules"):
                        page.locator('[data-ag-system-tab="schedules"]').click()
                    expect(page.locator("#backup-schedule-source")).to_be_enabled()
                    expect(page.locator("#backup-schedule-disable")).to_be_disabled()
                    shot("mobile-schedule-setup")
                    page.locator('[data-ag-section="resources"]').click()
                    page.locator('[data-ag-resource-tab="library"]').click()
                    archive = page.locator('#library-import input[type="file"]')
                    archive.set_input_files({"name":"invalid.zim","mimeType":"application/octet-stream","buffer":bytes(100)})
                    page.locator("#library-import button").click()
                    expect(page.locator("#library-import-status")).to_have_text("The file is not a ZIM archive")
                    expect(page.locator("#library-import button")).to_be_enabled()
                    shot("mobile-library-import")
                    page.locator('[data-ag-resource-tab="maps"]').click()
                    page.locator("#region-preset").select_option("sc")

                    page.route("**/api/admin/maps/estimate", lambda route: route.fulfill(status=202,json={}))
                    with page.expect_request("**/api/admin/maps/estimate") as estimate:
                        page.locator("#map-estimate button").click()
                    assert estimate.value.post_data_json["build"] is None
                    assert estimate.value.post_data_json["bbox"] == [-83.4,31.9,-78.4,35.3]
                    page.unroute("**/api/admin/maps/estimate")
                    page.locator('[data-ag-resource-tab="directory"]').click()
                    page.locator("#location-connections").click()
                    expect(page.locator("#inventory-connect select")).to_be_focused()
                    page.locator('[data-ag-section="system"]').click()
                    page.locator('[data-ag-system-tab="core"]').click()
                    release = "a" * 40
                    update_requests = []
                    def record_prepare(route):
                        update_requests.append(route.request.post_data_json)
                        route.fulfill(status=202, json={"accepted": True})
                    page.route("**/api/admin/core-update/prepare", record_prepare)
                    page.route("**/api/admin/core-update/status", lambda route: route.fulfill(json={
                        "activation_enabled": True, "releases": [release], "phase": "idle"
                    }))
                    page.locator("#core-update-refresh").click()
                    prepare = page.locator("#core-update-prepare")
                    dialog = page.get_by_role("dialog", name="Prepare reviewed update")
                    cancel = dialog.get_by_role("button", name="Cancel")
                    prepare.click()
                    expect(cancel).to_be_focused()
                    page.keyboard.press("Escape")
                    expect(dialog).to_be_hidden()
                    expect(prepare).to_be_focused()
                    prepare.click()
                    cancel.click()
                    expect(dialog).to_be_hidden()
                    expect(prepare).to_be_focused()
                    assert not update_requests
                    prepare.click()
                    with page.expect_response("**/api/admin/core-update/prepare"):
                        dialog.get_by_role("button", name="Prepare reviewed update").click()
                    expect(dialog).to_be_hidden()
                    assert update_requests == [{"commit": release, "confirmed": True}]
                    page.unroute("**/api/admin/core-update/prepare")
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
                    # Custom appearance must survive unrelated preference changes.
                    import json
                    page.goto(BASE+"/themes")
                    expect(page.locator("#theme-admin")).to_be_visible(timeout=20000)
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
                    confirmation = page.get_by_role("dialog", name="Confirm action")
                    expect(confirmation.get_by_role("button", name="Cancel")).to_be_focused()
                    confirmation.get_by_role("button", name="Continue").click()
                    expect(page.locator("#theme-message")).to_have_text("Theme removed.")
                    expect(page.locator("html")).to_have_attribute("data-ag-theme","overwatch")
                    page.goto(BASE)
                    expect(page.locator('[data-ag-section="system"]')).to_be_visible(timeout=20000)
                    job = {"id": 1, "module": "kiwix", "action": "install", "state": "failed",
                           "stage": "Initial failure", "log": "Original log", "total": 2, "completed": 1}
                    page.route("**/api/admin/jobs", lambda route: route.fulfill(json=[job]))
                    page.locator('[data-ag-section="activity"]').click()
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
                    page.unroute("**/api/admin/jobs")
                    page.route("**/api/admin/jobs", lambda route: route.abort())
                    page.route("**/api/admin/content/downloads", lambda route: route.fulfill(json=[
                        {"key": "test", "name": "Independent download", "state": "running",
                         "detail": "Still refreshing", "bytes": 1, "size": 2}
                    ]))
                    poll_status = page.locator("#ag-poll-status")
                    expect(poll_status).to_contain_text("Could not refresh activity")
                    expect(page.locator("#downloads")).to_contain_text("Independent download")
                    page.unroute("**/api/admin/jobs")
                    page.route("**/api/admin/jobs", lambda route: route.fulfill(json=[]))
                    expect(poll_status).not_to_contain_text("activity")
                    page.unroute("**/api/admin/jobs")
                    page.unroute("**/api/admin/content/downloads")
                    page.locator("#auth").click()
                    expect(page.locator("#auth")).to_have_text("Administrator login")
                    expect(page.locator('[data-ag-section="system"]')).to_have_count(0)
                    page.locator('#preparedness a[href="#ag-applications"]').click()
                    expect(page.locator("#ag-applications")).to_be_visible()
                    page.locator('[data-ag-section="home"]').click()
                    page.locator('#preparedness a[href="#ag-applications"]').click()
                    expect(page.locator("#ag-applications")).to_be_visible()
                    expect(page.locator("#catalog article")).to_have_count(0)
                    expect(page.locator("#ag-catalog-count")).to_have_text("No accessible apps yet.")
                    page.set_viewport_size({"width":1440,"height":900})
                    expect(page.locator('[data-ag-section="apps"]')).to_have_attribute("aria-pressed","true")
                    expect(page.locator("#ag-applications")).to_be_visible()
                    page.locator('[data-ag-section="home"]').click()
                    assert page.locator("#preparedness-grid").evaluate("e => getComputedStyle(e).gridTemplateColumns.split(' ').length")==3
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
                    page.set_viewport_size({"width":390,"height":844})
                    page.locator('[data-ag-section="apps"]').click()
                    launch = page.locator("#app-kiwix .ag-app-card-actions a")
                    expect(launch).to_have_attribute("href", "http://127.0.0.1:8081/")
                    expect(page.locator(".ag-catalog-filters")).to_be_hidden()
                    assert 44 <= launch.evaluate("e => e.getBoundingClientRect().height") <= 48
                    shot("mobile-household-apps")
                    page.locator("#app-kiwix [data-ag-open-app]").click()
                    expect(page).to_have_url(BASE+"/#app-kiwix")
                    page.reload()
                    expect(page.locator("#ag-app-detail-name")).to_have_text("Offline library")
                    page.locator("#ag-app-back").click()
                    favorite = page.get_by_role("button", name="Favorite Offline library")
                    expect(favorite).to_have_attribute("aria-pressed", "false")
                    expect(page.get_by_role("button", name="Favorite Kopia")).to_have_count(0)
                    favorite.click()
                    expect(favorite).to_have_attribute("aria-pressed", "true")
                    page.locator('[data-ag-section="home"]').click()
                    shortcut = page.locator("#ag-favorites").get_by_role("link", name="Offline library")
                    expect(shortcut).to_have_attribute("href", "http://127.0.0.1:8081/")
                    page.reload()
                    expect(shortcut).to_be_visible()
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
                    page.locator('[data-ag-section="all"]').click()
                    expect(page.locator("#ag-section-index")).to_be_visible()
                    expect(page.locator('[data-ag-index-section="apps"]')).to_be_visible()
                    expect(page.locator("#ag-applications")).to_be_hidden()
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
                    page.emulate_media(color_scheme="dark", forced_colors="active", reduced_motion="reduce")
                    page.locator("#ag-appearance summary").click()
                    page.locator("#ag-mode").select_option("system")
                    expect(page.locator("html")).to_have_attribute("data-ag-mode", "dark")
                    page.emulate_media(color_scheme="light")
                    expect(page.locator("html")).to_have_attribute("data-ag-mode", "light")
                    page.keyboard.press("Escape")
                    search = page.get_by_role("button", name="Search apps and pages")
                    search.focus()
                    page.keyboard.press("Enter")
                    expect(page.locator("#ag-search-query")).to_be_focused()
                    page.keyboard.press("Escape")
                    expect(search).to_be_focused()
                    shot("desktop-forced-colors")
                    page.emulate_media(color_scheme="dark", forced_colors="none")
                    if not (ROOT / "core/map-assets/land.geojson").is_file():
                        # The source-only runner lacks the land asset bundled by the image.
                        page.route("**/map-assets/land.geojson", lambda route: route.fulfill(json={
                            "type": "FeatureCollection", "features": [{"geometry": {
                                "type": "Polygon", "coordinates": [[[-125, 30], [-70, 30], [-70, 50], [-125, 30]]]
                            }}]
                        }))
                    for width,height,label in ((390,844,"mobile"),(1440,900,"desktop")):
                        page.set_viewport_size({"width":width,"height":height})
                        page.goto(BASE+"/communications")
                        expect(page.get_by_role("link",name="AfterGrid home")).to_be_visible()
                        expect(page.locator("#plans")).to_contain_text("No shared PACE plans.")
                        shot(label+"-communications")
                        page.goto(BASE+"/maps")
                        expect(page.get_by_role("heading",name="No offline map installed")).to_be_visible()
                        expect(page.locator("#map-overview")).to_be_visible()
                        expect(page.locator("#map-overview figcaption")).to_contain_text("No downloaded detail available")
                        expect(page.locator("#map-download-link")).to_have_attribute("href","/#map-manager")
                        page.locator('[data-ag-map-tab="route"]').click()
                        expect(page.locator("#route-start")).to_be_disabled()
                        expect(page.locator("#route-end")).to_be_disabled()
                        shot(label+"-maps-empty")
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
