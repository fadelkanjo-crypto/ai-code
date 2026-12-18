"""Run the generated local demo in isolated browser contexts; synthetic records only."""
import importlib.util
from pathlib import Path
from threading import Thread
import os

from playwright.sync_api import sync_playwright
from build_fullstack import compile_service

root=Path(__file__).resolve().parent
path=root/"generated"/"service_demo.py"
assert path.read_text(encoding="utf-8")==compile_service((root/"examples"/"service.aic").read_text(encoding="utf-8"))
spec=importlib.util.spec_from_file_location("service_demo",path)
module=importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
with sync_playwright() as pw:
    for name,viewport in [("chromium",{"width":390,"height":844}),("webkit",{"width":1366,"height":900})]:
        opts={"executable_path":os.environ["CHROMIUM_BIN"],"args":["--no-sandbox"]} if name=="chromium" else {}
        browser=getattr(pw,name).launch(**opts)
        http,codes,store=module.make_server(module.CONFIG)
        thread=Thread(target=lambda: http.serve_forever(poll_interval=.03),daemon=True)
        thread.start()
        origin=f"http://127.0.0.1:{http.server_port}"
        outside=[]
        def login(id):
            ctx=browser.new_context(viewport=viewport)
            page=ctx.new_page();page.set_default_timeout(3500)
            page.on("request",lambda r: outside.append(r.url) if not r.url.startswith(origin+"/") else None)
            page.route("**/*",lambda r: r.continue_() if r.request.url.startswith(origin+"/") else r.abort())
            page.goto(origin+"/")
            page.get_by_label("رمز التجربة لمرة واحدة").fill(codes[id])
            page.get_by_role("button",name="دخول",exact=True).click()
            page.get_by_role("heading",name="الطلبات المتاحة إلك").wait_for()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            return ctx,page
        try:
            a,owner=login("citizen-a")
            owner.get_by_label("عنوان الطلب").fill('طلب اصطناعي <نص>')
            owner.get_by_role("button",name="إرسال الطلب").click()
            owner.get_by_text("بانتظار المراجعة").wait_for()
            b,outsider=login("review-b")
            assert outsider.get_by_text('طلب اصطناعي <نص>',exact=True).count()==0
            c,reviewer=login("review-a")
            reviewer.get_by_role("heading",name='طلب اصطناعي <نص>',exact=True).wait_for()
            reviewer.get_by_role("button",name="اعتماد الطلب").click()
            reviewer.get_by_text("مقبول",exact=True).wait_for()
            owner.reload()
            owner.get_by_text("مقبول",exact=True).wait_for()
            assert not outside
            if name=="chromium":
                (root/"preview").mkdir(exist_ok=True)
                owner.screenshot(path=str(root/"preview"/"service-390.png"))
            a.close();b.close();c.close()
            print(f"PASS {name} {browser.version} {viewport}: applicant submits; wrong office cannot see; assigned reviewer approves; status refreshes",flush=True)
        finally:
            browser.close()
            http.shutdown();thread.join(1);http.server_close();store.db.close()
