"""Test real upstream CyberChef in a completely disconnected browser namespace."""
import base64
import hashlib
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
    page.goto(ORIGIN,wait_until="load",timeout=60000)
    expect(page.locator("#search")).to_be_visible(timeout=30000)
    input_editor=page.locator("#input-text .cm-content")
    output_editor=page.locator("#output-text .cm-content")
    expect(input_editor).to_be_visible(timeout=30000)
    input_editor.fill(DATA)
    def run_operation(name,expected):
        page.locator("#search").fill(name)
        match=page.locator("#search-results").get_by_text(name,exact=True)
        expect(match).to_be_visible(timeout=15000)
        match.dblclick()
        page.locator("#bake").click()
        expect(output_editor).to_have_text(expected,timeout=30000)
        print("Offline browser operation passed:",name,flush=True)
        page.locator("#clr-recipe").click()
    run_operation("To Base64",base64.b64encode(DATA.encode()).decode())
    run_operation("SHA2",hashlib.sha256(DATA.encode()).hexdigest())
    assert not unexpected,unexpected
    browser.close()
print("Actual upstream browser assets and operations passed with no WAN or observed external requests.")
