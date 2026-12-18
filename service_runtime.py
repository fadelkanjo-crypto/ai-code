"""Generated app template — loopback-only demo, no real identities or records."""
import argparse
import json
import sys
from hashlib import sha256
from html import escape
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
import re
import secrets
import sqlite3
import time
from urllib.parse import parse_qs

CONFIG = None
from service_store import AuditFailure, FIXTURES, Store
STYLE="body{font:16px/1.7 system-ui;background:#eef2fa;color:#172b44;margin:0}main{max-width:680px;margin:24px auto;padding:20px}section,article{background:white;border:1px solid #d2dfef;border-radius:12px;padding:14px;margin:10px 0}button{background:#164c84;color:white;border:0;border-radius:8px;padding:10px 16px;min-height:44px;font:inherit}input{display:block;min-height:40px;width:min(100%,420px);padding:5px;font:inherit;box-sizing:border-box}h1,h2{overflow-wrap:anywhere}button:focus-visible,input:focus-visible{outline:3px solid #815509}p{overflow-wrap:anywhere}.tag{color:#345478}form{margin-block:10px}"
HTML_CSP = "default-src 'none'; style-src 'self'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'"

def form_escape(v):
    return escape(str(v),quote=True)

def field(name,v):
    return f'<input type="hidden" name="{name}" value="{form_escape(v)}">'

def safe_layout(config,body):
    title=form_escape(config["title"])
    return (f'<!doctype html><html lang="ar" dir="rtl"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{title}</title><link rel="stylesheet" href="/style.css"><main><p class="tag">محاكاة محلية · لا تدخل بيانات حقيقية</p><h1>{title}</h1>{body}</main></html>')

def render(config,store,who,csrf):
    role,_=FIXTURES[who]
    stop=form_escape(config[role])
    guard=field("csrf",csrf)
    body=[f'<p>الدور: {stop}</p><form method="post" action="/logout">{guard}<button>خروج</button></form>']
    if role=="applicant":
        body.append(f'<section><h2>طلب جديد</h2><form method="post" action="/submit">{guard}{field("nonce",secrets.token_hex(16))}<label for="title">{form_escape(config["field"])}</label><input id="title" name="title" maxlength="120" required><button>إرسال الطلب</button></form></section>')
    body.append('<section><h2>الطلبات المتاحة إلك</h2>')
    records=store.visible(who)
    if not records: body.append("<p>ما في طلبات هون بعد.</p>")
    for row in records:
        label="مقبول" if row["state"]=="approved" else "بانتظار المراجعة"
        body.append(f'<article><h3>{form_escape(row["title"])}</h3><p>{label}</p>')
        if role=="reviewer" and row["state"]=="pending":
            body.append(f'<form method="post" action="/approve">{guard}{field("id",row["id"])}<button>اعتماد الطلب</button></form>')
        body.append("</article>")
    body.append("</section>")
    return safe_layout(config,"".join(body))

def make_server(config,port=0,state=None,anchor=None):
    store=Store(state,anchor)
    codes={secrets.token_urlsafe(20): who for who in FIXTURES}
    sessions={}
    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            self.request.settimeout(4)
            super().setup()
        def log_message(self,*_): pass
        def send(self,status,body="",kind="text/html; charset=utf-8",**headers):
            raw=body.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type",kind)
            self.send_header("Content-Length",str(len(raw)))
            self.send_header("Content-Security-Policy",HTML_CSP)
            self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("Referrer-Policy","same-origin")
            self.send_header("Cache-Control","no-store")
            for name,value in headers.items(): self.send_header(name.replace("_","-"),value)
            self.end_headers()
            self.wfile.write(raw)
        def error_page(self,status):
            self.send(status,safe_layout(config,"<p>ما تم تنفيذ الإجراء.</p><p><a href='/'>رجوع</a></p>"))
        def valid_host(self):
            return self.headers.get_all("Host")==[f"127.0.0.1:{self.server.server_port}"]
        def session(self):
            jar=SimpleCookie()
            try: jar.load(self.headers.get("Cookie",""))
            except Exception: return None
            sid=jar["demo_sid"].value if "demo_sid" in jar else ""
            info=sessions.get(sid)
            if info and info[2]<=time.monotonic():
                sessions.pop(sid,None); return None
            return (sid,*info[:2]) if info else None
        def do_GET(self):
            if not self.valid_host(): return self.error_page(400)
            if self.path=="/style.css": return self.send(200,STYLE,"text/css; charset=utf-8")
            if self.path!="/": return self.error_page(404)
            s=self.session()
            if s:
                try: return self.send(200,render(config,store,s[1],s[2]))
                except (AuditFailure,sqlite3.DatabaseError): return self.error_page(503)
            return self.send(200,safe_layout(config,'<section><h2>الدخول التجريبي</h2><form method="post" action="/session"><label for="code">رمز التجربة لمرة واحدة</label><input id="code" name="code" type="password" required maxlength="80"><button>دخول</button></form></section>'))
        def do_POST(self):
            if not self.valid_host(): return self.error_page(400)
            if self.headers.get_all("Origin")!=[f"http://127.0.0.1:{self.server.server_port}"]: return self.error_page(403)
            size=self.headers.get_all("Content-Length") or []
            if len(size)!=1 or not re.fullmatch(r"[0-9]{1,4}",size[0]) or not 0<int(size[0])<=2048 or self.headers.get("Transfer-Encoding"):
                return self.error_page(400)
            if self.headers.get_content_type()!="application/x-www-form-urlencoded": return self.error_page(415)
            try:
                raw=self.rfile.read(int(size[0]))
                if len(raw)!=int(size[0]): return self.error_page(400)
                data=parse_qs(raw.decode("ascii"), keep_blank_values=True, strict_parsing=True, max_num_fields=4, encoding="utf-8", errors="strict")
                if any(len(v)!=1 for v in data.values()): return self.error_page(400)
                v={k:t[0] for k,t in data.items()}
            except (ValueError,UnicodeError,TimeoutError): return self.error_page(400)
            if self.path=="/session":
                if set(v)!={"code"}: return self.error_page(400)
                who=codes.pop(v["code"],None)
                if who is None: return self.error_page(403)
                prior=self.session()
                if prior: sessions.pop(prior[0],None)
                token=secrets.token_urlsafe(24)
                sessions[token]=(who,secrets.token_hex(16),time.monotonic()+1800)
                return self.send(303,Location="/",Set_Cookie=f"demo_sid={token}; Path=/; HttpOnly; SameSite=Strict; Max-Age=1800")
            s=self.session()
            if not s: return self.error_page(401)
            csrf=v.get("csrf","")
            if not re.fullmatch(r"[0-9a-f]{32}",csrf) or not secrets.compare_digest(s[2],csrf): return self.error_page(403)
            if self.path=="/logout" and set(v)=={"csrf"}:
                sessions.pop(s[0],None)
                return self.send(303,Location="/",Set_Cookie="demo_sid=; Path=/; HttpOnly; SameSite=Strict; Max-Age=0")
            try:
                if self.path=="/submit" and set(v)=={"csrf","title","nonce"}: status=store.submit(s[1],v["title"].strip(),v["nonce"])
                elif self.path=="/approve" and set(v)=={"csrf","id"}: status=store.approve(s[1],v["id"])
                else: return self.error_page(400)
            except (AuditFailure,sqlite3.DatabaseError): return self.error_page(503)
            if status==303: return self.send(303,Location="/")
            return self.error_page(status)
    http=HTTPServer(("127.0.0.1",port),Handler)
    return http,{who:code for code,who in codes.items()},store

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--port",type=int,default=8788)
    p.add_argument("--lab",action="store_true")
    p.add_argument("--state-dir",type=Path)
    p.add_argument("--expected-checkpoint",type=Path)
    p.add_argument("--write-checkpoint",type=Path)
    p.add_argument("--check-only",action="store_true")
    a=p.parse_args()
    if not a.lab or CONFIG is None:
        p.error("generated local demo only: pass --lab")
    if (a.expected_checkpoint or a.write_checkpoint or a.check_only) and not a.state_dir:
        p.error("checkpoints require a lab state directory")
    try:
        anchor=None
        if a.expected_checkpoint:
            with a.expected_checkpoint.open("rb") as f: raw=f.read(1025)
            if len(raw)>1024: raise AuditFailure("AUDIT_CHECKPOINT")
            anchor=json.loads(raw)
            if not isinstance(anchor,dict): raise AuditFailure("AUDIT_CHECKPOINT")
        if a.check_only or a.write_checkpoint:
            state=Store(a.state_dir,anchor)
            try:
                checkpoint=state.checkpoint()
                if a.write_checkpoint:
                    with a.write_checkpoint.open("x",encoding="utf-8") as f: json.dump(checkpoint,f,sort_keys=True)
                print("OK: local audit chain checked")
                return 0
            finally: state.db.close()
        http,codes,store=make_server(CONFIG,a.port,a.state_dir,anchor)
    except (AuditFailure,sqlite3.DatabaseError,OSError,ValueError):
        print("REFUSED: lab state or audit verification failed",file=sys.stderr)
        return 2
    print(f"Local: http://127.0.0.1:{http.server_port}/",flush=True)
    for role,code in codes.items(): print(f"{role}: {code}",flush=True)
    try: http.serve_forever()
    except KeyboardInterrupt: pass
    finally: http.server_close(); store.db.close()

if __name__=="__main__":
    sys.exit(main())
