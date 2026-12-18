from pathlib import Path
from hashlib import sha256
import base64
from html.parser import HTMLParser
import unittest
from aicode import Rejected
from build_web import compile_web
from web_notes import parse_notes

SRC=Path(__file__).resolve().parent.joinpath("examples/notes.aic").read_text(encoding="utf-8")

class ScriptCollector(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags=[]
        self.scripts=[]
        self.inside=False
    def handle_starttag(self, name, attrs):
        self.tags.append((name,dict(attrs)))
        if name=="script":
            self.inside=True
    def handle_endtag(self,name):
        if name=="script":
            self.inside=False
    def handle_data(self,data):
        if self.inside:
            self.scripts.append(data)

class NotesTests(unittest.TestCase):
    def check_error(self,src,code):
        with self.assertRaises(Rejected) as err:
            compile_web(src)
        self.assertEqual(code,err.exception.code)
    def test_profile(self):
        spec=parse_notes(SRC)
        self.assertEqual(("ar","notes-demo"),(spec.locale,spec.storage))
    def test_deterministic(self):
        self.assertEqual(compile_web(SRC),compile_web(SRC))
    def test_arabic_views(self):
        p=compile_web(SRC)
        self.assertIn('lang="ar" dir="rtl"',p)
        self.assertIn('id="list-view" hidden',p)
        self.assertIn('aria-describedby="privacy"',p)
    def test_en(self):
        self.assertIn('lang="en" dir="ltr"',compile_web(SRC.replace('"ar"','"en"')))
    def test_private_key_registry_format(self):
        for k in ("a","not/demo","_notes","n otes", "n"*41):
            self.check_error(SRC.replace("notes-demo",k),"E_WEB_STORAGE_KEY")
    def test_storage_explicit(self):
        self.check_error(SRC.replace('storage "notes-demo";',''),"E_SYNTAX")
    def test_unknown_capability_rejected(self):
        self.check_error(SRC.replace('storage "notes-demo";','network "demo";'),"E_SYNTAX")
    def test_dynamic_secret_rejected(self):
        self.check_error(SRC.replace('"ملاحظتك"','secret'),"E_WEB_PUBLIC_LITERAL")
    def test_title_escaped_plain_text(self):
        result=compile_web(SRC.replace("دفتر أفكاري","<عنوان>&"))
        self.assertIn("&lt;عنوان&gt;&amp;",result)
        self.assertNotIn("<عنوان>",result)
    def test_fixed_script_hash_and_no_external_resources(self):
        one=ScriptCollector(); one.feed(compile_web(SRC))
        two=ScriptCollector(); two.feed(compile_web(SRC.replace("دفتر أفكاري","عنوان مختلف")))
        self.assertEqual(one.scripts,two.scripts)
        self.assertEqual(1,len(one.scripts))
        policy=next(attrs["content"] for name,attrs in one.tags if name=="meta" and "http-equiv" in attrs)
        digest=base64.b64encode(sha256(one.scripts[0].encode()).digest()).decode()
        self.assertIn("script-src 'sha256-"+digest+"'",policy)
        self.assertIn("connect-src 'none'",policy)
        self.assertNotIn("unsafe-inline",policy)
        self.assertFalse(any("src" in a or "onload" in a for _,a in one.tags))
    def test_trailing_declarations_rejected(self):
        self.check_error(SRC+" extra","E_WEB_TRAILING")

if __name__=="__main__":
    unittest.main()
