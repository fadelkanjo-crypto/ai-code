"""Three real Linux browser engines. The preview server serves only compiled synthetic fixtures on loopback."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
import os
from playwright.sync_api import sync_playwright
from build_web import compile_web

ROOT=Path(__file__).resolve().parent
SRC=(ROOT/"examples/notes.aic").read_text(encoding="utf-8")
TEXT_AR=("ملاحظتك","احفظ الملاحظة","افتح القائمة","رجوع للكتابة","انحفظت الملاحظة.","مو متاح")
TEXT_EN=("Note","Save note","Open list","Back to writing","Note saved.","unavailable")
EN=SRC
for a,b in zip(('"ar"','دفتر أفكاري',*TEXT_AR[:3]),('"en"','My notes',*TEXT_EN[:3])):
    EN=EN.replace(a,b)
pages={"/ar":compile_web(SRC).encode(),"/en":compile_web(EN).encode(),
       "/isolated":compile_web(SRC.replace("notes-demo","notes-second")).encode()}
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        body=pages.get(self.path)
        if body is None:
            self.send_response(404)
            self.end_headers()
            return
        self.send_response(200)
        self.send_header("Content-Type","text/html; charset=utf-8")
        self.send_header("Content-Length",str(len(body)))
        self.send_header("Cache-Control","no-store")
        self.end_headers()
        self.wfile.write(body)
    def log_message(self,*_):
        pass

http=ThreadingHTTPServer(("127.0.0.1",0),Handler)
server=Thread(target=http.serve_forever,daemon=True); server.start()
origin=f"http://127.0.0.1:{http.server_port}"
sample='ملاحظة عادية <نص> & "اقتباس"'
try:
    with sync_playwright() as p:
        engines=os.getenv("AICODE_ENGINES","chromium,firefox,webkit").split(",")
        for name in engines:
            args={"executable_path":os.environ["CHROMIUM_BIN"],"args":["--no-sandbox"]} if name=="chromium" else {}
            if name == "firefox":
                args["firefox_user_prefs"] = {"gfx.webrender.all": False, "gfx.webrender.software": True, "layers.acceleration.disabled": True}
            browser=getattr(p,name).launch(timeout=12000, **args)
            for lang,w,h in [("ar",320,710),("ar",390,844),("en",1366,900)]:
                context=browser.new_context(viewport={"width":w,"height":h})
                page=context.new_page()
                page.set_default_timeout(3500)
                remote=[]; errors=[]; compliance=[]
                page.on("request",lambda e: remote.append(e.url) if not e.url.startswith(origin+"/") else None)
                page.on("pageerror",lambda e:errors.append(str(e)))
                page.on("console",lambda e:compliance.append(e.text) if e.type=="error" and "Content Security Policy" in e.text else None)
                page.route("**/*",lambda route: route.continue_() if route.request.url.startswith(origin+"/") else route.abort())
                label,save,listing,back,saved,unavailable=TEXT_AR if lang=="ar" else TEXT_EN
                page.goto(origin+"/"+lang)
                assert page.locator("html").get_attribute("dir")==("rtl" if lang=="ar" else "ltr")
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                context.set_offline(True)
                entry=page.get_by_label(label,exact=True)
                page.get_by_role("button",name=save,exact=True).click()
                assert page.locator("#status").inner_text() and page.locator("#write-view").is_visible()
                entry.fill(sample)
                page.get_by_role("button",name=save,exact=True).focus()
                page.keyboard.press("Enter")
                assert page.locator("#status").inner_text()==saved
                assert page.locator("#rows li").count()==1
                assert page.locator("#rows li").inner_text()==sample
                assert page.locator("#rows li *").count()==0
                assert page.evaluate("document.activeElement.id")=="list-title"
                if name=="chromium" and lang=="ar" and w==390:
                    page.screenshot(path=str(ROOT/"preview"/"notes-390.png"))
                context.set_offline(False)
                page.reload()
                page.get_by_role("button",name=listing,exact=True).click()
                assert page.locator("#rows li").inner_text()==sample
                page.get_by_role("button",name=back,exact=True).click()
                assert page.locator("#write-view").is_visible()
                page.evaluate("localStorage.setItem('aicode:notes:v1:notes-demo', JSON.stringify({version:9}))")
                entry.fill("new ordinary note")
                page.get_by_role("button",name=save,exact=True).click()
                assert unavailable in page.locator("#status").inner_text()
                assert entry.input_value()=="new ordinary note"
                assert page.evaluate("localStorage.getItem('aicode:notes:v1:notes-demo')")=='{"version":9}'
                if lang=="ar":
                    page.goto(origin+"/isolated")
                    page.get_by_role("button",name=listing,exact=True).click()
                    assert page.locator("#empty").is_visible() and page.locator("#rows li").count()==0
                assert not errors and not remote and not compliance,(errors,remote,compliance)
                print(f"PASS {name} {browser.version} {lang} {w}x{h}: validation, keyboard, offline save, literal text, reload, corrupt-store denial",flush=True)
                context.close()
            browser.close()
finally:
    http.shutdown()
    http.server_close()
