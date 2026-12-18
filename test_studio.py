from hashlib import sha256
from html.parser import HTMLParser
from base64 import b64encode
import unittest
from build_studio import bundle

class Markup(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags=[]
        self.mode=""
        self.pieces={"style":[],"script":[]}
    def handle_starttag(self,name,attrs):
        self.tags.append((name,dict(attrs)))
        if name in self.pieces:self.mode=name
    def handle_endtag(self,name):
        if name==self.mode:self.mode=""
    def handle_data(self,data):
        if self.mode:self.pieces[self.mode].append(data)

class StudioChecks(unittest.TestCase):
    def test_exact_script_and_style_allowed(self):
        p=Markup();p.feed(bundle())
        csp=next(a["content"] for n,a in p.tags if n=="meta" and a.get("http-equiv")=="Content-Security-Policy")
        for tag,parts in p.pieces.items():
            v=b64encode(sha256("".join(parts).encode()).digest()).decode()
            self.assertIn(f"{tag}-src 'sha256-{v}'",csp)
        self.assertIn("connect-src 'none'",csp)
        self.assertNotIn("unsafe-inline",csp)
    def test_no_remote_resource_references(self):
        p=Markup();p.feed(bundle())
        self.assertFalse(any(a.get("src") or a.get("href") for _,a in p.tags))
    def test_byte_reproducibility(self):
        self.assertEqual(bundle(),bundle())

if __name__=="__main__":unittest.main()
