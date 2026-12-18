"""Private visual-to-source-to-server lab, no third-party or real data."""
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from tempfile import TemporaryDirectory
from playwright.sync_api import sync_playwright
import os
from build_studio import bundle
from build_fullstack import parse_service,compile_service

ROOT=Path(__file__).resolve().parent
payload=(ROOT/"preview"/"private-studio.html").read_bytes()
assert payload==bundle().encode()
class Server(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path!="/studio":
            self.send_response(404);self.end_headers();return
        self.send_response(200)
        self.send_header("Content-Type","text/html; charset=utf-8")
        self.send_header("Content-Length",str(len(payload)))
        self.send_header("Cache-Control","no-store")
        self.end_headers();self.wfile.write(payload)
    def log_message(self,*_):pass
http=ThreadingHTTPServer(("127.0.0.1",0),Server)
thread=Thread(target=lambda:http.serve_forever(poll_interval=.02),daemon=True);thread.start()
origin=f"http://127.0.0.1:{http.server_port}"
expected='طلب "تجريبي" <نص>'
try:
    with sync_playwright() as p, TemporaryDirectory() as temp:
        for engine,width,touch in (("chromium",1366,False),("chromium",390,True),("firefox",390,False),("webkit",390,True)):
            options={"executable_path":os.environ["CHROMIUM_BIN"],"args":["--no-sandbox"]} if engine=="chromium" else {}
            browser=getattr(p,engine).launch(timeout=15000,**options)
            context=browser.new_context(viewport={"width":width,"height":844 if width<600 else 930},has_touch=touch,accept_downloads=True)
            page=context.new_page();page.set_default_timeout(5000)
            errors=[];external=[];csp=[]
            page.on("pageerror",lambda e:errors.append(str(e)))
            page.on("request",lambda r:external.append(r.url) if not r.url.startswith(origin+"/") else None)
            page.on("console",lambda m:csp.append(m.text) if m.type=="error" and "Content Security Policy" in m.text else None)
            page.route("**/*",lambda r:r.continue_() if r.request.url.startswith(origin+"/") else r.abort())
            page.goto(origin+"/studio")
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            assert page.get_by_role("button",name="نزّل ملف اللغة").is_disabled()
            context.set_offline(True)
            b=page.get_by_role("button",name="أضف شاشة",exact=True)
            if engine=="chromium" and not touch:
                b.drag_to(page.locator("#drop"))
            elif touch:
                b.tap()
            else:
                b.focus();page.keyboard.press("Enter")
            assert page.locator("#cards article").count()==1
            assert b.is_disabled()
            page.get_by_label("تسمية شاشة").fill(expected)
            page.get_by_role("button",name="أضف مثالاً").click()
            assert page.locator("#cards article").count()==4
            assert page.get_by_label("تسمية شاشة").input_value()==expected
            assert page.locator("#preview-title").text_content()==expected
            page.get_by_label("تسمية حقل").fill("ا"*81)
            assert page.get_by_role("button",name="نزّل ملف اللغة").is_disabled()
            page.get_by_label("تسمية حقل").fill("معرّف تجريبي")
            assert page.get_by_role("button",name="نزّل ملف اللغة").is_enabled()
            context.set_offline(False)
            page.reload()
            assert page.get_by_label("تسمية شاشة").input_value()==expected
            assert page.get_by_label("تسمية حقل").input_value()=="معرّف تجريبي"
            if engine=="chromium":
                page.screenshot(path=str(ROOT/"preview"/f"studio-{width}.png"),full_page=True)
            with page.expect_download(timeout=6000) as handle:
                page.get_by_role("button",name="نزّل ملف اللغة").click()
            downloaded=handle.value
            assert downloaded.suggested_filename=="service.aic"
            f=Path(temp)/f"{engine}-{width}.aic";downloaded.save_as(str(f))
            exported=f.read_text(encoding="utf-8")
            spec=parse_service(exported)
            assert spec.title==expected and spec.field=="معرّف تجريبي"
            built=compile_service(exported)
            module={"__name__":"studio_generated"}
            exec(compile(built,"studio-demo.py","exec"),module)
            s,_,db=module["make_server"](module["CONFIG"])
            assert s.server_address[0]=="127.0.0.1"
            assert module["CONFIG"]["title"]==expected
            s.server_close();db.db.close()
            page.get_by_role("button",name="إزالة بطاقة المراجع",exact=True).click()
            assert page.get_by_role("button",name="نزّل ملف اللغة").is_disabled()
            page.reload()
            assert page.locator("#cards article").count()==3
            page.evaluate("localStorage.setItem('aicode:studio:v1','legacy corrupt draft')")
            page.reload()
            page.get_by_role("button",name="أضف مثالاً").click()
            assert page.evaluate("localStorage.getItem('aicode:studio:v1')")=="legacy corrupt draft"
            assert "غير متاح" in page.locator("#store").inner_text()
            assert not errors and not csp and not external,(errors,csp,external)
            print(f"PASS {engine} {browser.version} {width}px {'touch' if touch else 'desktop'} | add; autosave; limits; export; compile; bad store; no external requests",flush=True)
            context.close();browser.close()
finally:
    http.shutdown();thread.join(1);http.server_close()
