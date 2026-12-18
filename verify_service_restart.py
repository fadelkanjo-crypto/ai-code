"""Real generated server processes with a private Chromium loopback session."""
from pathlib import Path
import os
import selectors
import shutil
import subprocess
import sys
import tempfile
import time
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parent
GENERATED=ROOT/"generated/service_demo.py"
def spawn(state,anchor=None):
    args=[sys.executable,"-I","-u",str(GENERATED),"--lab","--port","0","--state-dir",str(state)]
    if anchor: args+=["--expected-checkpoint",str(anchor)]
    child=subprocess.Popen(args,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,bufsize=1)
    try:
        with selectors.DefaultSelector() as s:
            s.register(child.stdout,selectors.EVENT_READ)
            if not s.select(5):raise AssertionError("server ready timeout")
        url=child.stdout.readline().strip().split("Local: ",1)[1]
        codes=dict(child.stdout.readline().strip().split(": ",1) for _ in range(4))
        assert url.startswith("http://127.0.0.1:") and len(codes)==4
        return child,url,codes
    except Exception:
        child.kill();child.communicate(timeout=3);raise

def stop(child):
    if child and child.poll() is None:
        child.kill()
    if child:child.communicate(timeout=3)

def login(ctx,url,code):
    page=ctx.new_page()
    page.goto(url)
    page.get_by_label("رمز التجربة لمرة واحدة").fill(code)
    page.get_by_role("button",name="دخول",exact=True).click()
    page.get_by_role("heading",name="الطلبات المتاحة إلك").wait_for()
    return page

with tempfile.TemporaryDirectory() as t,sync_playwright() as p:
    base=Path(t);state=base/"state";anchor=base/"checkpoint.json";restored=base/"restored"
    browser=p.chromium.launch(executable_path=os.environ["CHROMIUM_BIN"],args=["--no-sandbox"])
    c=browser.new_context(viewport={"width":390,"height":844});r=browser.new_context(viewport={"width":390,"height":844})
    t0=time.monotonic()
    child=None
    try:
        child,url,codes=spawn(state)
        owner=login(c,url,codes["citizen-a"]);review=login(r,url,codes["review-a"])
        owner.get_by_label("عنوان الطلب").fill("طلب استعادة تجريبي")
        owner.get_by_role("button",name="إرسال الطلب").click()
        owner.get_by_text("بانتظار المراجعة").wait_for()
        review.reload()
        review.get_by_role("button",name="اعتماد الطلب").click()
        review.get_by_text("مقبول",exact=True).wait_for()
        stop(child);child=None
        cmd=[sys.executable,"-I",str(GENERATED),"--lab","--state-dir",str(state),"--write-checkpoint",str(anchor)]
        assert subprocess.run(cmd,capture_output=True,timeout=5).returncode==0
        child,url,codes=spawn(state,anchor)
        owner.goto(url)
        owner.get_by_role("heading",name="الدخول التجريبي").wait_for()
        owner=login(c,url,codes["citizen-a"]);owner.get_by_text("مقبول",exact=True).wait_for()
        print("PASS: abrupt process stop; new process restores approved request and refuses the old session",flush=True)
        stop(child);child=None
        shutil.copytree(state,restored)
        check=[sys.executable,"-I",str(GENERATED),"--lab","--state-dir",str(restored),"--check-only","--expected-checkpoint",str(anchor)]
        assert subprocess.run(check,capture_output=True,timeout=5).returncode==0
        child,url,codes=spawn(restored,anchor)
        verify=login(r,url,codes["review-a"])
        verify.get_by_role("heading",name="طلب استعادة تجريبي").wait_for()
        verify.get_by_text("مقبول",exact=True).wait_for()
        print("PASS: cold copy restored; independent prior checkpoint verified; assigned reviewer sees approved record",flush=True)
        print("One local synthetic drill; duration seconds:",round(time.monotonic()-t0,2),flush=True)
    finally:
        stop(child);browser.close()
