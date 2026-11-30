"""Test real upstream CyberChef in a completely disconnected browser namespace."""
import base64
import hashlib
from urllib.parse import quote
from playwright.sync_api import sync_playwright, expect

ORIGIN="http://127.0.0.1:8080/"
DATA="AfterGrid offline test"
with sync_playwright() as p:
    browser=p.chromium.launch(headless=True,args=["--no-sandbox"])
    context=browser.new_context(service_workers="block")
    page=context.new_page()
    unexpected=[]
    def request_seen(request):
        if request.url.startswith(("http://","https://")) and not request.url.startswith(ORIGIN):
            unexpected.append(request.url.split("?",1)[0])
    context.on("request",request_seen)
    # Upstream's documented deep-link format loads a recipe and synthetic
    # input directly. This verifies actual local computation, not search UI.
    def run_operation(name,recipe,expected):
        url=ORIGIN+"#recipe="+quote(recipe,safe="()'!,")+"&input="+quote(base64.b64encode(DATA.encode()).decode(),safe="")
        page.goto(url,wait_until="load",timeout=60000)
        expect(page.locator("#bake")).to_be_visible(timeout=30000)
        page.locator("#bake").click()
        output=page.locator("#output-text .cm-content")
        expect(output).to_have_text(expected,timeout=30000)
        print("Offline browser operation passed:",name,flush=True)
    run_operation("To Base64","To_Base64('A-Za-z0-9+/=')",base64.b64encode(DATA.encode()).decode())
    run_operation("SHA2","SHA2('512',64,160)",hashlib.sha512(DATA.encode()).hexdigest())
    assert not unexpected,unexpected
    browser.close()
print("Actual upstream browser assets and operations passed with no WAN or observed external requests.")
