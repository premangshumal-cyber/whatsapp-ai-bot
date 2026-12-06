"""Optional Chromium UI integration. Run directly with Playwright installed."""
import os
from pathlib import Path
import shutil
import sys
import tempfile
import threading

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from playwright.sync_api import sync_playwright
from test_workspace import FakeModel
from http.server import ThreadingHTTPServer
import app
from desktop import Desktop


def run():
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as p:
        model=ThreadingHTTPServer(("127.0.0.1",0),FakeModel)
        model.guard=threading.Lock();model.calls=[];model.active=model.peak=0
        desktop=Desktop(tmp,model.server_port);server=app.server(desktop,0)
        for s in (server,model):threading.Thread(target=s.serve_forever,daemon=True).start()
        browser=p.chromium.launch(executable_path=os.environ.get("RILL_TEST_BROWSER") or shutil.which("chromium"),headless=True)
        page=browser.new_page(viewport={"width":1190,"height":820})
        errors=[]
        page.on("pageerror",lambda e:errors.append(str(e)))
        try:
            page.goto(f"http://127.0.0.1:{server.server_port}/#{desktop.token}")
            page.get_by_text("What would you like to explore?").wait_for()
            import psutil
            process=psutil.Process()
            msedge=[proc for proc in process.children(recursive=True) if "msedge" in proc.name().lower()]
            print(f"Idle test process RSS {process.memory_info().rss//1048576} MiB, headless Edge summed RSS {sum(proc.memory_info().rss for proc in msedge)//1048576} MiB, model simulated")
            page.locator("#prompt").fill("Explain discharge.")
            page.locator("#send").click()
            page.get_by_text("First answer",exact=True).wait_for()
            page.locator("#upload").set_input_files({"name":"river.txt","mimeType":"text/plain","buffer":b"Local catchment evidence."})
            page.locator("#evidence").get_by_text("river.txt",exact=False).wait_for()
            page.locator("#nav").get_by_text("Knowledge Base").click()
            page.get_by_role("heading",name="river.txt").wait_for()
            page.locator("#nav").get_by_role("button",name="Settings",exact=True).click()
            page.get_by_label("Performance profile").select_option("Fast")
            page.get_by_text("Save settings",exact=True).click()
            page.locator("#nav").get_by_text("WhatsApp Bot").click()
            page.get_by_label("Connection method").select_option("practice")
            page.get_by_role("button",name="Connect",exact=True).click()
            page.get_by_label("Allowed sender IDs").fill("user:1001")
            page.get_by_text("Save permissions").click()
            page.get_by_role("button",name="Enable replies").click()
            page.get_by_role("button",name="Simulate incoming message").click()
            page.get_by_text("1 simulated replies").wait_for()
            page.get_by_role("button",name="Emergency stop").click()
            page.get_by_text("Local practice · Replies off").wait_for()
            page.locator("#nav").get_by_text("System Performance").click()
            page.get_by_text("First model token").wait_for()
            page.locator("#new").click()
            page.get_by_text("What would you like to explore?").wait_for()
            assert page.evaluate("() => {const d=article('Formula: $x^2$');return !!d.querySelector('math')}"), "MathML rendering failed"
            assert page.evaluate("() => !article('<b onclick=alert(1)>unsafe</b>').querySelector('b')"), "Raw HTML should stay text"
            assert not errors,errors
            print("Browser integration passed: chat, upload, index, settings, personal-agent practice, privacy, diagnostics and MathML.")
        finally:
            browser.close()
            for s in (server,model):s.shutdown();s.server_close()
            desktop.close()


if __name__=="__main__":run()
