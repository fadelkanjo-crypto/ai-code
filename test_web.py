from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from aicode import Rejected
from build_web import compile_web, parse_screen

BASE = Path(__file__).resolve().parent
SOURCE = (BASE / "examples/focus.aic").read_text(encoding="utf-8")

class WebTests(unittest.TestCase):
    def deny(self, text, code):
        with self.assertRaises(Rejected) as e:
            compile_web(text)
        self.assertEqual(e.exception.code, code)
    def test_arabic_rtl(self):
        self.assertIn('lang="ar" dir="rtl"', compile_web(SOURCE))
    def test_english_ltr(self):
        self.assertIn('lang="en" dir="ltr"', compile_web(SOURCE.replace('"ar"', '"en"')))
    def test_deterministic_output(self):
        self.assertEqual(compile_web(SOURCE), compile_web(SOURCE))
    def test_allowed_actions(self):
        self.assertEqual((5,10), tuple(step for _,step in parse_screen(SOURCE).actions))
    def test_untrusted_label_escapes_as_text(self):
        p = compile_web(SOURCE.replace("دقائق التركيز", "<b>عنوان</b>"))
        self.assertIn("&lt;b&gt;عنوان&lt;/b&gt;", p)
        self.assertNotIn("<b>عنوان</b>", p)
    def test_no_network_authority_in_output(self):
        p = compile_web(SOURCE)
        self.assertIn("connect-src",p)
        self.assertNotIn("unsafe-inline",p)
    def test_secret_or_dynamic_label_rejected(self):
        self.deny(SOURCE.replace('"دقائق التركيز"', 'secret'),"E_WEB_PUBLIC_LITERAL")
    def test_locale_denial(self):
        self.deny(SOURCE.replace('"ar"', '"undefined"'),"E_WEB_LOCALE")
    def test_bad_initial(self):
        self.deny(SOURCE.replace("counter 0","counter 1000000"),"E_WEB_NUMBER")
    def test_bad_step(self):
        self.deny(SOURCE.replace("adds 5","adds 0"),"E_WEB_NUMBER")
    def test_duplicate_action(self):
        self.deny(SOURCE.replace("إعادة الضبط","أضف ٥ دقايق"),"E_WEB_BUTTON")
    def test_trailing_denial(self):
        self.deny(SOURCE + " extra","E_WEB_TRAILING")
    def test_no_overwrite_or_partial_artifact(self):
        with tempfile.TemporaryDirectory() as root:
            p=Path(root)/"out.html"
            cmd=[sys.executable,str(BASE/"build_web.py"),str(BASE/"examples/focus.aic"),str(p)]
            a=subprocess.run(cmd,capture_output=True,check=True)
            first=p.read_bytes()
            b=subprocess.run(cmd,capture_output=True)
            self.assertEqual(2,b.returncode)
            self.assertEqual(first,p.read_bytes())
            bad=Path(root)/"bad.aic"
            bad.write_text("screen",encoding="utf-8")
            cmd[-2:]=[str(bad), str(Path(root)/"bad.html")]
            c=subprocess.run(cmd,capture_output=True)
            self.assertEqual(2,c.returncode)
            self.assertFalse((Path(root)/"bad.html").exists())

if __name__=="__main__":
    unittest.main()
