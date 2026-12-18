import http.client
from html import unescape
import re
from pathlib import Path
from threading import Thread
import unittest
from urllib.parse import urlencode

from aicode import Rejected
from build_fullstack import compile_service
from service_runtime import make_server

ROOT=Path(__file__).resolve().parent
SOURCE=(ROOT/"examples"/"service.aic").read_text(encoding="utf-8")
def compiled_module():
    content=compile_service(SOURCE)
    env={"__name__":"private_generated_service"}
    exec(compile(content,"generated_service.py","exec"),env)
    return env
def value(html,key):
    return unescape(re.search(fr'name="{key}" value="([^"]+)"',html).group(1))

class GeneratedServiceTests(unittest.TestCase):
    def setUp(self):
        self._setup_module(compiled_module())
    def _setup_module(self,module):
        self.module=module
        self.http,self.codes,self.store=self.module["make_server"](self.module["CONFIG"])
        self.origin=f"http://127.0.0.1:{self.http.server_port}"
        self.thread=Thread(target=lambda: self.http.serve_forever(poll_interval=.01),daemon=True)
        self.thread.start()
    def tearDown(self):
        self.http.shutdown();self.thread.join(1);self.http.server_close();self.store.db.close()
    def call(self,method,path,fields=None,cookie="",origin=True,override_headers=None):
        c=http.client.HTTPConnection("127.0.0.1",self.http.server_port,timeout=2)
        raw=None
        headers={}
        if cookie: headers["Cookie"]=cookie
        if method=="POST":
            raw=urlencode(fields or {}).encode()
            headers["Content-Type"]="application/x-www-form-urlencoded"
            if origin: headers["Origin"]=self.origin
        headers.update(override_headers or {})
        try:
            c.request(method,path,body=raw,headers=headers)
            r=c.getresponse()
            return r.status,dict(r.getheaders()),r.read().decode("utf-8")
        finally: c.close()
    def login(self,who):
        s,h,_=self.call("POST","/session",{"code":self.codes[who]})
        self.assertEqual(303,s)
        self.assertIn("HttpOnly",h["Set-Cookie"])
        self.assertIn("SameSite=Strict",h["Set-Cookie"])
        return h["Set-Cookie"].split(";")[0]
    def get(self,cookie=""):
        return self.call("GET","/",cookie=cookie)[2]
    def submit(self,cookie, title="طلب تجربة"):
        page=self.get(cookie)
        vals={"csrf":value(page,"csrf"),"nonce":value(page,"nonce"),"title":title}
        self.assertEqual(self.call("POST","/submit",vals,cookie)[0],303)
        return vals

    def test_single_source_determinism(self):
        self.assertEqual(compile_service(SOURCE),compile_service(SOURCE))
        self.assertEqual(self.module["CONFIG"]["title"],"طلبات تجريبية")
        self.assertIn("طلبات تجريبية",self.get())
    def test_no_js_and_csp(self):
        code,head,page=self.call("GET","/")
        self.assertEqual(code,200);self.assertNotIn("<script",page)
        self.assertIn("default-src 'none'",head["Content-Security-Policy"])
        self.assertEqual("no-store",head["Cache-Control"])
    def test_invalid_source_blocked(self):
        with self.assertRaises(Rejected):
            compile_service(SOURCE.replace('applicant','network'))
    def test_submit_approve_and_owner_observes(self):
        citizen=self.login("citizen-a"); reviewer=self.login("review-a")
        self.submit(citizen)
        review=self.get(reviewer)
        self.assertIn("طلب تجربة",review)
        pl={"csrf":value(review,"csrf"),"id":value(review,"id")}
        self.assertEqual(303,self.call("POST","/approve",pl,reviewer)[0])
        self.assertIn("مقبول",self.get(citizen))
        self.assertEqual(303,self.call("POST","/approve",pl,reviewer)[0])
        self.assertEqual(2,self.store.db.execute("select count(*) from audit where action != 'viewed'").fetchone()[0])
    def test_other_tenant_and_same_tenant_peer_cannot_read(self):
        a=self.login("citizen-a")
        payload="طلب خاص تجريبي"
        self.submit(a,payload)
        for who in ("review-b","peer-a"):
            cookie=self.login(who)
            self.assertNotIn(payload,self.get(cookie))
    def test_other_tenant_review_denied(self):
        a=self.login("citizen-a"); same=self.login("review-a"); b=self.login("review-b")
        self.submit(a)
        rid=value(self.get(same),"id")
        self.assertEqual(404,self.call("POST","/approve",{"csrf":value(self.get(b),"csrf"),"id":rid},b)[0])
        self.assertIn("بانتظار المراجعة",self.get(a))
    def test_applicant_cannot_approve(self):
        a=self.login("citizen-a"); r=self.login("review-a")
        self.submit(a)
        self.assertEqual(403,self.call("POST","/approve",{"csrf":value(self.get(a),"csrf"),"id":value(self.get(r),"id")},a)[0])
    def test_reviewer_cannot_submit(self):
        r=self.login("review-a")
        form={"csrf":value(self.get(r),"csrf"),"nonce":"a"*32,"title":"اختبار"}
        self.assertEqual(403,self.call("POST","/submit",form,r)[0])
    def test_retry_no_duplicate_and_conflict_rejected(self):
        a=self.login("citizen-a"); vals=self.submit(a)
        self.assertEqual(303,self.call("POST","/submit",vals,a)[0])
        self.assertEqual(409,self.call("POST","/submit",vals|{"title":"عنوان مختلف"},a)[0])
        self.assertEqual(1,self.store.db.execute("select count(*) from requests").fetchone()[0])
        self.assertEqual(1,self.store.db.execute("select count(*) from audit where action != 'viewed'").fetchone()[0])
    def test_input_renders_literal(self):
        a=self.login("citizen-a")
        self.submit(a,'<عنوان> & "اقتباس"')
        page=self.get(a)
        self.assertIn("&lt;عنوان&gt; &amp; &quot;اقتباس&quot;",page)
        self.assertNotIn("<عنوان>",page)
    def test_missing_identity_or_form_protection(self):
        a=self.login("citizen-a")
        vals={"csrf":value(self.get(a),"csrf"),"nonce":"b"*32,"title":"عنوان عادي"}
        self.assertEqual(401,self.call("POST","/submit",vals)[0])
        self.assertEqual(403,self.call("POST","/submit",vals,a,origin=False)[0])
        self.assertEqual(403,self.call("POST","/submit",vals|{"csrf":"0"*32},a)[0])
        self.assertEqual(0,self.store.db.execute("select count(*) from requests").fetchone()[0])
    def test_one_time_and_logout(self):
        a=self.login("citizen-a")
        self.assertEqual(403,self.call("POST","/session",{"code":self.codes["citizen-a"]})[0])
        csrf=value(self.get(a),"csrf")
        self.assertEqual(303,self.call("POST","/logout",{"csrf":csrf},a)[0])
        self.assertEqual(401,self.call("POST","/submit",{"csrf":csrf,"nonce":"a"*32,"title":"عنوان"},a)[0])
    def test_session_scope_not_a_form_field(self):
        a=self.login("citizen-a")
        vals={"csrf":value(self.get(a),"csrf"),"nonce":"c"*32,"title":"عنوان","role":"reviewer"}
        self.assertEqual(400,self.call("POST","/submit",vals,a)[0])
        self.assertEqual(0,self.store.db.execute("select count(*) from requests").fetchone()[0])

if __name__=="__main__":
    unittest.main()
