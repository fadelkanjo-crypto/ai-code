"""Private two-view AI Code web profile. Concept: Fadel Alkanjo."""
from dataclasses import dataclass
from html import escape
import re

from aicode import Parser, Rejected, tokenize
from build_web import LOCALES, STYLE, read_label

UI = {
    "ar": ("اكتب ملاحظة", "الملاحظات المحفوظة", "رجوع للكتابة", "محفوظة بهالمتصفح فقط. لا تكتب كلمات مرور أو معلومات حسّاسة.", "لسه ما في ملاحظات.", "اكتب نصاً بين ١ و٢٤٠ محرفاً.", "انحفظت الملاحظة.", "التخزين مو متاح. ما انحفظت الملاحظة.", "القائمة مليانة: الحد ٤٠ ملاحظة."),
    "en": ("Write a note", "Saved notes", "Back to writing", "Stored in this browser only. Do not enter passwords or sensitive information.", "No notes yet.", "Enter between 1 and 240 characters.", "Note saved.", "Storage unavailable. The note was not saved.", "List full: 40 notes maximum."),
}
NOTES_STYLE = """
[hidden]{display:none!important}main h2{margin:16px 0 8px;overflow-wrap:anywhere}
label{display:block;font-weight:750;margin:12px 0 8px}textarea{width:100%;padding:12px;border:1px solid #8397b6;border-radius:12px;font:1rem/1.55 system-ui;color:#193454;resize:vertical;min-height:94px}
textarea:focus-visible{outline:3px solid #965b00;outline-offset:3px}
.notes-list{list-style:none;padding:0;display:grid;gap:8px}.notes-list li{overflow-wrap:anywhere;background:#edf4ff;padding:10px;border-radius:10px;white-space:pre-wrap}
.status{min-height:26px;color:#17467d;margin-block-start:12px}.status:empty{margin-block-start:0}
.notice{font-size:.88rem;color:#415170;line-height:1.5}
"""
SCRIPT = r"""
'use strict';
const id = name => document.getElementById(name);
const key = 'aicode:notes:v1:' + id('app').dataset.storage;
const status = id('status');
const form = id('editor');
const text = id('entry');
const rows = id('rows');
const empty = id('empty');
const normalize = value => typeof value === 'string' ? value.trim() : '';
const limit = 240;
const max = 40;
const blocked = /[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f-\u009f]/;
function read() {
    const raw = localStorage.getItem(key);
    if (raw === null) return [];
    if (raw.length > 70000) throw new Error('DATA_LIMIT');
    const v = JSON.parse(raw);
    if (!Array.isArray(v) || v.length > max || !v.every(item =>
        typeof item === 'string' && item.length >= 1 && item.length <= limit && !blocked.test(item))) {
        throw new Error('DATA_SHAPE');
    }
    return v;
}
function report(kind) { status.textContent = status.dataset[kind] || ''; }
function view(list) {
    id('write-view').hidden = list;
    id('list-view').hidden = !list;
    id(list ? 'list-title' : 'write-title').focus();
    if (list) refresh();
}
function refresh() {
    rows.textContent = '';
    try {
        const existing = read();
        for (const note of existing) {
            const li = document.createElement('li');
            li.textContent = note;
            rows.append(li);
        }
        empty.hidden = existing.length > 0;
        return true;
    } catch (_) { empty.hidden = true; report('unavailable'); return false; }
}
form.addEventListener('submit', event => {
    event.preventDefault();
    const value = normalize(text.value);
    if (!value || value.length > limit || blocked.test(value)) { report('invalid'); return; }
    try {
        const existing = read();
        if (existing.length >= max) { report('full'); return; }
        localStorage.setItem(key, JSON.stringify([value, ...existing]));
    } catch (_) { report('unavailable'); return; }
    text.value = '';
    report('saved');
    view(true);
});
id('open-list').addEventListener('click', () => { report(''); view(true); });
id('back').addEventListener('click', () => { report(''); view(false); });
"""
@dataclass(frozen=True)
class NotesSpec:
    title: str
    locale: str
    storage: str
    label: str
    save: str
    list_label: str

def parse_notes(source):
    p = Parser(tokenize(source))
    p.take("notes")
    title = read_label(p)
    p.take("{")
    fields = []
    for field in ("locale", "storage", "input", "save", "list"):
        p.take(field)
        fields.append(read_label(p))
        p.take(";")
    p.take("}")
    if p.peek().kind != "eof":
        raise Rejected("E_WEB_TRAILING", p.peek().line)
    locale, storage, *_ = fields
    if locale not in LOCALES:
        raise Rejected("E_WEB_LOCALE")
    if not re.fullmatch(r"[a-z][a-z0-9-]{2,39}", storage):
        raise Rejected("E_WEB_STORAGE_KEY")
    return NotesSpec(title, *fields)

def compile_notes(source):
    from base64 import b64encode
    from hashlib import sha256
    s = parse_notes(source)
    esc = escape
    direction, meta, _, offline = LOCALES[s.locale]
    write, listing, back, privacy, empty, invalid, saved, unavailable, full = UI[s.locale]
    style = STYLE + NOTES_STYLE
    hashcode = lambda a: b64encode(sha256(a.encode()).digest()).decode()
    csp = ("default-src 'none'; script-src 'sha256-" + hashcode(SCRIPT) + "'; style-src 'sha256-" + hashcode(style)
           + "'; connect-src 'none'; object-src 'none'; form-action 'none'; base-uri 'none'")
    return f"""<!doctype html>
<html lang="{s.locale}" dir="{direction}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="{esc(csp)}">
<title>{esc(s.title)}</title><style>{style}</style></head>
<body><main id="app" data-storage="{esc(s.storage)}">
<header><p class="meta">{meta}</p><span class="pill">{offline}</span></header>
<h1>{esc(s.title)}</h1>
<section id="write-view"><h2 id="write-title" tabindex="-1">{write}</h2>
<form id="editor" novalidate><label for="entry">{esc(s.label)}</label>
<textarea id="entry" maxlength="240" aria-describedby="privacy" rows="3"></textarea>
<p class="notice" id="privacy">{privacy}</p><div class="buttons">
<button class="add" type="submit">{esc(s.save)}</button>
<button class="reset" id="open-list" type="button">{esc(s.list_label)}</button></div></form></section>
<section id="list-view" hidden><h2 id="list-title" tabindex="-1">{listing}</h2>
<p id="empty">{empty}</p><ul id="rows" class="notes-list"></ul>
<div class="buttons"><button class="reset" id="back" type="button">{back}</button></div></section>
<p class="status" id="status" role="status" data-invalid="{esc(invalid)}" data-saved="{esc(saved)}" data-unavailable="{esc(unavailable)}" data-full="{esc(full)}"></p>
<footer><bdi>AI Code 0.3</bdi> · <bdi>فاضل كنجو</bdi></footer>
</main><script>{SCRIPT}</script></body></html>
"""
