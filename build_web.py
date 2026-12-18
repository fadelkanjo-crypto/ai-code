"""AI Code 0.2.0 — private web compiler. Concept: Fadel Alkanjo."""
import argparse
import base64
from dataclasses import dataclass
from hashlib import sha256
from html import escape
from pathlib import Path
import sys

from aicode import MAX_SOURCE, Parser, Rejected, tokenize

LOCALES = {"ar": ("rtl", "مساحة العمل", "القيمة الحالية", "بلا اتصال"), "en": ("ltr", "Workspace", "Current value", "Offline")}
MAX_COUNT = 999_999
SCRIPT = """
'use strict';
const value = document.getElementById('value');
const initial = Number(value.dataset.initial);
let current = initial;
const set = n => { current = Math.max(0, Math.min(999999, n)); value.textContent = String(current); };
document.querySelectorAll('button[data-step]').forEach(button => {
    button.addEventListener('click', () => set(current + Number(button.dataset.step)));
});
document.getElementById('reset').addEventListener('click', () => set(initial));
"""
STYLE = """
:root{color-scheme:light;font-family:system-ui,sans-serif;background:#eef2fa;color:#14243b}
*{box-sizing:border-box}body{margin:0;min-height:100vh;min-height:100svh;display:grid;place-items:center;padding:20px}
main{width:100%;max-width:540px;width:min(100%,540px);background:#fff;border:1px solid #dce4f2;border-radius:24px;padding:clamp(20px,6vw,42px);box-shadow:0 16px 36px #16345418}
header{display:flex;align-items:flex-start;gap:12px;justify-content:space-between;flex-wrap:wrap}
.meta{margin:0;color:#33496b;font-size:.9rem;font-weight:700}.pill{background:#e5f3ea;color:#1e5633;border-radius:999px;padding:5px 12px;font-size:.8rem}
h1{font-size:clamp(2rem,7vw,3rem);margin:10px 0 18px;line-height:1.16;overflow-wrap:anywhere}
.counter{border-radius:16px;background:#edf4ff;padding:20px;text-align:center;margin-block:16px}.counter p{margin:0;color:#344c6d}
output{display:block;font:800 clamp(3rem,15vw,5.25rem)/1.12 system-ui,sans-serif;color:#154487;font-variant-numeric:tabular-nums}
.buttons{display:flex;gap:10px;flex-wrap:wrap;margin-block-start:18px}button{flex:1 1 140px;min-height:48px;padding:10px 14px;border-radius:12px;font:700 1rem system-ui;cursor:pointer;overflow-wrap:anywhere}
.add{background:#124889;color:#fff;border:1px solid #124889}.reset{background:#fff;border:1px solid #8ba1c2;color:#1e3d63}
button:focus-visible{outline:3px solid #965b00;outline-offset:3px}button:active{filter:brightness(.92)}
footer{margin:19px 0 0;color:#465a77;font-size:.82rem;overflow-wrap:anywhere}
"""

@dataclass(frozen=True)
class Screen:
    title: str
    locale: str
    initial: int
    actions: tuple
    reset: str

def read_label(p):
    t = p.take()
    if t.kind != "text":
        raise Rejected("E_WEB_PUBLIC_LITERAL", t.line)
    import json
    v = json.loads(t.value)
    if not v.strip() or len(v) > 80 or any(ord(c)<32 or 127<=ord(c)<160 or 0xD800<=ord(c)<=0xDFFF for c in v):
        raise Rejected("E_WEB_LABEL", t.line)
    return v

def number(p, low, high):
    t = p.take()
    if t.kind != "int" or len(t.value)>6 or not low<=int(t.value)<=high:
        raise Rejected("E_WEB_NUMBER", t.line)
    return int(t.value)

def parse_screen(source):
    p = Parser(tokenize(source))
    p.take("screen")
    title = read_label(p)
    p.take("{")
    p.take("locale")
    locale = read_label(p)
    if locale not in LOCALES:
        raise Rejected("E_WEB_LOCALE", p.peek().line)
    p.take(";")
    p.take("counter")
    initial = number(p, 0, MAX_COUNT)
    p.take(";")
    buttons = []
    while p.match("button"):
        label = read_label(p)
        p.take("adds")
        step = number(p, 1, 999)
        p.take(";")
        if len(buttons) >= 4 or any(label==k for k,_ in buttons):
            raise Rejected("E_WEB_BUTTON", p.peek().line)
        buttons.append((label, step))
    if not buttons:
        raise Rejected("E_WEB_BUTTON", p.peek().line)
    p.take("reset")
    reset = read_label(p)
    if any(reset == k for k,_ in buttons):
        raise Rejected("E_WEB_BUTTON", p.peek().line)
    p.take(";")
    p.take("}")
    if p.peek().kind != "eof":
        raise Rejected("E_WEB_TRAILING", p.peek().line)
    return Screen(title,locale,initial,tuple(buttons),reset)

def compile_web(source):
    if tokenize(source)[0].value == "notes":
        from web_notes import compile_notes
        return compile_notes(source)
    s = parse_screen(source)
    direction, meta, current, offline = LOCALES[s.locale]
    title = escape(s.title)
    actions = "".join(f'<button class="add" type="button" data-step="{step}">{escape(label)}</button>' for label, step in s.actions)
    get_hash = lambda x: base64.b64encode(sha256(x.encode("utf-8")).digest()).decode("ascii")
    policy = (f"default-src 'none'; script-src 'sha256-{get_hash(SCRIPT)}'; style-src 'sha256-{get_hash(STYLE)}'; "
              "connect-src 'none'; object-src 'none'; form-action 'none'; base-uri 'none'")
    return f"""<!doctype html>
<html lang="{s.locale}" dir="{direction}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="{escape(policy, quote=True)}">
<title>{title}</title><style>{STYLE}</style></head><body>
<main><header><p class="meta">{meta}</p><span class="pill">{offline}</span></header>
<h1>{title}</h1><div class="counter"><p id="caption">{current}</p>
<output id="value" aria-labelledby="caption" aria-live="polite" dir="ltr" data-initial="{s.initial}">{s.initial}</output></div>
<div class="buttons">{actions}<button class="reset" type="button" id="reset">{escape(s.reset)}</button></div>
<footer><bdi>AI Code 0.2</bdi> · <bdi>فاضل كنجو</bdi></footer>
</main><script>{SCRIPT}</script></body></html>
"""

def main():
    ap=argparse.ArgumentParser(description="Compile an AI Code screen to one offline HTML file.")
    ap.add_argument("source", type=Path)
    ap.add_argument("output", type=Path)
    a=ap.parse_args()
    try:
        if a.output.suffix.lower()!=".html":
            raise Rejected("E_WEB_OUTPUT_SUFFIX")
        with a.source.open("rb") as fp:
            raw=fp.read(MAX_SOURCE+1)
        if len(raw)>MAX_SOURCE:
            raise Rejected("E_SOURCE_LIMIT")
        page=compile_web(raw.decode("utf-8"))
        with a.output.open("x",encoding="utf-8",newline="\n") as fp:
            fp.write(page)
        print("OK: standalone HTML generated")
    except Rejected as e:
        print(e,file=sys.stderr)
        return 2
    except (OSError, UnicodeError):
        print("E_WEB_IO: check paths; existing output is not overwritten",file=sys.stderr)
        return 2
    return 0

if __name__=="__main__":
    sys.exit(main())
