"""Opt-in real GitHub marketplace smoke, disposable loopback core, no worker.

Requires internet to the fixed public GitHub origin. Recovery restart exercises
the appliance's offline guard, not physical network disconnection.
"""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import urllib.request

BASE = "http://127.0.0.1:18766"
ROOT = Path(__file__).resolve().parents[1]
IDENT = "community.aftergrid.expedition"
SHA = "d95c328c486eb83de34df2d8d0e636d51b0d25caa941a048fcbd712d30442092"

def start(env):
    server = subprocess.Popen([sys.executable,"-m","uvicorn","core.app:app","--host","127.0.0.1","--port","18766"],cwd=ROOT,env=env)
    try:
        for _ in range(100):
            if server.poll() is not None:
                raise RuntimeError("Disposable core exited")
            try:
                with urllib.request.urlopen(BASE+"/health",timeout=1):
                    return server
            except OSError:
                time.sleep(.2)
        raise RuntimeError("Disposable core startup timeout")
    except BaseException:
        stop(server)
        raise

def stop(server):
    server.terminate()
    try:
        server.wait(timeout=20)
    except subprocess.TimeoutExpired:
        server.kill()
        server.wait()

def main():
    from playwright.sync_api import sync_playwright, expect
    screenshots = Path(os.environ.get("AFTERGRID_UI_SCREENSHOTS","marketplace-live-screenshots"))
    screenshots.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="aftergrid-market-live-") as tmp:
        root = Path(tmp)
        for name in ("data","kiwix","maps","routing"):
            (root/name).mkdir()
        (root/"data"/"setup-token").write_text("disposable-marketplace-token")
        env = {**os.environ,"AFTERGRID_DATA":str(root/"data"),"AFTERGRID_ORIGIN":BASE,
               "AFTERGRID_WORKER_SOCKET":str(root/"missing.sock"),
               "AFTERGRID_KIWIX_CONTENT":str(root/"kiwix"),
               "AFTERGRID_MAP_CONTENT":str(root/"maps"),
               "AFTERGRID_ROUTING_CONTENT":str(root/"routing"),
               "AFTERGRID_RECOVERY_CORE_ONLY":"0","AFTERGRID_RECOVERY_OFFLINE":"0",
               "AFTERGRID_SECURE_COOKIE":"false"}
        server = start(env)
        try:
            with sync_playwright() as p:
                browser=p.chromium.launch(headless=True,args=["--disable-background-networking"])
                context=browser.new_context(viewport={"width":390,"height":844},service_workers="block")
                page=context.new_page()
                errors=[]
                page.on("pageerror",lambda e:errors.append(str(e)))
                def shot(name):
                    page.evaluate("window.scrollTo(0,0)")
                    expect(page.locator("body > header")).to_be_visible()
                    assert page.evaluate("Math.abs(document.querySelector('body > header').getBoundingClientRect().top) <= 2"),name
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"),name
                    page.screenshot(path=str(screenshots/(name+".png")),full_page=True,animations="disabled")
                page.goto(BASE)
                expect(page.locator("#setup")).to_be_visible(timeout=20000)
                page.locator("#setup-form [name=token]").fill("disposable-marketplace-token")
                page.locator("#setup-form [name=password]").fill("disposable test password")
                page.locator("#setup-form button").click()
                expect(page.locator("#wizard")).to_be_visible(timeout=20000)
                page.locator("#skip-wizard").click()
                page.locator("#ag-wizard-submit").click()
                expect(page.locator("#preparedness")).to_be_visible(timeout=20000)
                page.locator('[data-ag-section="marketplace"]').click()
                expect(page.locator("#marketplace-refresh")).to_be_enabled()
                auto=page.locator("#marketplace-auto-refresh")
                expect(auto).to_be_enabled()
                expect(auto).not_to_be_checked()
                with page.expect_response("**/api/admin/marketplace/refresh-policy") as enabled:
                    auto.check()
                assert enabled.value.status==200 and enabled.value.json()["enabled"]
                expect(auto).to_be_checked()
                with page.expect_response("**/api/admin/marketplace/refresh-policy") as disabled:
                    auto.uncheck()
                assert disabled.value.status==200 and not disabled.value.json()["enabled"]
                expect(auto).not_to_be_checked()

                with page.expect_response("**/api/admin/marketplace/refresh",timeout=60000) as response:
                    page.locator("#marketplace-refresh").click()
                assert response.value.status==200, response.value.text()
                index=response.value.json()["cached"]["index"]
                entry=next(e for e in index["catalog"]["packages"] if e["manifest"]["id"]==IDENT and e["manifest"]["version"]=="1.0.0")
                assert entry["manifest"]["artifact"]["sha256"]==SHA
                card=page.locator("#marketplace-list article").filter(has=page.get_by_role("heading",name="Expedition",exact=True))
                expect(card).to_be_visible(timeout=20000)
                card.get_by_text("Package details",exact=True).click()
                shot("mobile-expedition-listing")
                with page.expect_response("**/api/admin/marketplace/themes/preview",timeout=90000) as previewed:
                    card.get_by_role("button",name="Preview theme").click()
                assert previewed.value.status==200, previewed.value.text()
                expect(card.locator(".ag-market-preview svg")).to_have_count(2)
                assert page.request.get(BASE+"/api/themes").json()["packages"]==[]
                shot("mobile-expedition-preview")
                page.evaluate("window.scrollTo(0,document.body.scrollHeight)")
                assert page.evaluate("Math.abs(document.querySelector('body > header').getBoundingClientRect().top) <= 2")
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
                page.screenshot(path=str(screenshots/"mobile-expedition-scrolled-viewport.png"),animations="disabled")

                page.set_viewport_size({"width":1440,"height":900})
                shot("desktop-expedition-preview")
                page.set_viewport_size({"width":390,"height":844})
                card.get_by_role("button",name="Install theme").click()
                dialog=page.get_by_role("dialog",name="Install theme")
                with page.expect_response("**/api/admin/marketplace/themes/install",timeout=90000) as installed:
                    dialog.get_by_role("button",name="Install theme").click()
                assert installed.value.status==201, installed.value.text()
                expect(page.locator("#marketplace-status")).to_contain_text("Theme installed",timeout=20000)
                expect(card).to_contain_text("Matching theme ID installed")
                page.locator("#ag-appearance summary").click()
                page.locator("#ag-theme").select_option(IDENT)
                page.locator("#ag-mode").select_option("dark")
                expect(page.locator("html")).to_have_attribute("data-ag-theme",IDENT)
                expect(page.locator("html")).to_have_attribute("data-ag-mode","dark")
                page.keyboard.press("Escape")
                shot("mobile-expedition-installed")
                page.set_viewport_size({"width":1440,"height":900})
                shot("desktop-expedition-installed")
                page.locator("#ag-appearance summary").click()
                page.locator("#ag-mode").select_option("light")
                page.keyboard.press("Escape")
                shot("desktop-expedition-light")
                # Reopen the same persistent database under the offline recovery guard.
                stop(server)
                server=None
                server=start({**env,"AFTERGRID_RECOVERY_OFFLINE":"1"})
                page.reload()
                expect(page.locator("html")).to_have_attribute("data-ag-theme",IDENT,timeout=20000)
                assert page.request.get(BASE+"/api/themes").json()["packages"][0]["theme"]["id"]==IDENT
                page.locator('[data-ag-section="marketplace"]').click()
                expect(page.locator("#marketplace-list")).to_contain_text("Expedition",timeout=20000)
                expect(page.locator("#marketplace-refresh")).to_be_disabled()
                expect(page.locator("#marketplace-auto-refresh")).to_be_disabled()
                assert not errors,errors
                shot("desktop-expedition-recovery-mode")
                browser.close()
        finally:
            if server is not None:
                stop(server)

if __name__=="__main__":
    main()
