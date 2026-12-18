"""Build the private self-contained AI Code visual editor."""
from base64 import b64encode
from hashlib import sha256
from html import escape
from pathlib import Path
import argparse

ROOT=Path(__file__).resolve().parent/"studio"
def bundle():
    style=(ROOT/"studio.css").read_text(encoding="utf-8")
    script=(ROOT/"studio.js").read_text(encoding="utf-8")
    h=lambda s:b64encode(sha256(s.encode()).digest()).decode()
    policy=f"default-src 'none'; script-src 'sha256-{h(script)}'; style-src 'sha256-{h(style)}'; connect-src 'none'; base-uri 'none'; form-action 'none'; object-src 'none'"
    return (ROOT/"studio.template.html").read_text(encoding="utf-8").replace("__CSP__",escape(policy,quote=True)).replace("__STYLE__",style).replace("__SCRIPT__",script)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("output",type=Path)
    a=p.parse_args()
    with a.output.open("x",encoding="utf-8",newline="\n") as fp:
        fp.write(bundle())
