"""Optional integration lab. Requires Playwright and CHROMIUM_BIN."""
import os
import tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
from build_web import compile_web

ROOT = Path(__file__).resolve().parent
SOURCE = (ROOT / "examples/focus.aic").read_text(encoding="utf-8")
with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
    root = Path(tmp)
    browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_BIN"), args=["--no-sandbox"])
    for w,h in [(390,844),(1366,900)]:
        for lang in ("ar","en"):
            path = root / f"demo-{w}-{lang}.html"
            test_source = SOURCE
            labels = ("أضف ٥ دقايق", "أضف ١٠ دقايق", "إعادة الضبط")
            if lang == "en":
                english = ("Add 5 minutes", "Add 10 minutes", "Reset")
                for orig, new in zip(("دقائق التركيز", '"ar"', *labels), ("Focus minutes", '"en"', *english)):
                    test_source = test_source.replace(orig, new)
                labels = english
            path.write_text(compile_web(test_source), encoding="utf-8")
            ctx = browser.new_context(viewport={"width":w,"height":h}, offline=True)
            p = ctx.new_page()
            external, errors, csp_errors = [], [], []
            p.on("request",lambda r: external.append(r.url) if r.url.startswith(("http:","https:")) else None)
            p.on("pageerror",lambda e: errors.append(str(e)))
            p.on("console",lambda m: csp_errors.append(m.text) if m.type == "error" and "Content Security Policy" in m.text else None)
            p.goto(path.as_uri())
            v=p.locator("output")
            assert p.locator("html").get_attribute("dir")==("rtl" if lang=="ar" else "ltr")
            assert p.evaluate("document.documentElement.scrollWidth <= innerWidth")
            assert v.get_attribute("aria-live")=="polite"
            assert v.inner_text()=="0"
            plus=p.get_by_role("button",name=labels[0])
            plus.focus()
            p.keyboard.press("Enter")
            assert v.inner_text()=="5"
            p.get_by_role("button",name=labels[1]).click()
            assert v.inner_text()=="15"
            if lang=="ar":
                p.screenshot(path=str(ROOT/"preview"/f"focus-{w}.png"))
            p.get_by_role("button",name=labels[2]).click()
            assert v.inner_text()=="0"
            plus.click()
            p.reload()
            assert v.inner_text()=="0"
            assert not external and not errors and not csp_errors,(external,errors,csp_errors)
            ctx.close()
            print(f"PASS {lang}, {w}x{h}: render, keyboard, increment, reset, reload, offline, no runtime/CSP errors")
    target=root/"bounded.html"
    target.write_text(compile_web(SOURCE.replace("counter 0","counter 999998")),encoding="utf-8")
    p=browser.new_page(offline=True)
    p.goto(target.as_uri())
    p.get_by_role("button",name="أضف ١٠ دقايق").click()
    assert p.locator("output").inner_text()=="999999"
    p.get_by_role("button",name="إعادة الضبط").click()
    assert p.locator("output").inner_text()=="999998"
    print("PASS upper bound and reset to configured value")
    print("Chromium:", browser.version)
    browser.close()
