"""Compile one AI Code source file into a standalone private lab server."""
import argparse
from dataclasses import asdict, dataclass
from pathlib import Path
import sys
from aicode import MAX_SOURCE, Parser, Rejected, tokenize
from build_web import read_label

@dataclass(frozen=True)
class Service:
    title: str
    field: str
    applicant: str
    reviewer: str

LOCAL_POLICY = "loopback-only"

def _parse_service(source, *, require_policy=False):
    p=Parser(tokenize(source)); p.take("service")
    title=read_label(p); p.take("{")
    out=[]
    for word in ("field","applicant","reviewer"):
        p.take(word); out.append(read_label(p)); p.take(";")
    mode = None
    if p.peek().value == "policy":
        p.take("policy")
        mode = read_label(p)
        if mode != LOCAL_POLICY:
            raise Rejected("E_SERVICE_POLICY_UNSUPPORTED",p.peek().line)
        p.take(";")
    if require_policy and mode is None:
        raise Rejected("E_SERVICE_POLICY_REQUIRED",p.peek().line)
    p.take("}")
    if p.peek().kind!="eof": raise Rejected("E_SERVICE_TRAILING",p.peek().line)
    return Service(title,*out)

def parse_service(source):
    return _parse_service(source)

def compile_service(source, *, require_policy=False):
    config=asdict(_parse_service(source,require_policy=require_policy))
    runtime=Path(__file__).with_name("service_runtime.py").read_text(encoding="utf-8")
    assert runtime.count("CONFIG = None")==1
    store=Path(__file__).with_name("service_store.py").read_text(encoding="utf-8")
    marker="from service_store import AuditFailure, FIXTURES, Store"
    assert runtime.count(marker)==1
    runtime=runtime.replace(marker,store,1)
    return runtime.replace("CONFIG = None", "CONFIG = "+repr(config), 1)

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("source",type=Path)
    ap.add_argument("output",type=Path)
    ap.add_argument("--require-policy",action="store_true",help="Require explicit built-in loopback-only policy before generating a build")
    a=ap.parse_args()
    try:
        if a.output.suffix!=".py": raise Rejected("E_SERVICE_OUTPUT_SUFFIX")
        with a.source.open("rb") as fp: raw=fp.read(MAX_SOURCE+1)
        if len(raw)>MAX_SOURCE: raise Rejected("E_SOURCE_LIMIT")
        script=compile_service(raw.decode("utf-8"),require_policy=a.require_policy)
        with a.output.open("x",encoding="utf-8",newline="\n") as fp: fp.write(script)
        print("OK: generated interface, routes, server and policy")
    except Rejected as e:
        print(e,file=sys.stderr); return 2
    except (UnicodeError,OSError):
        print("E_SERVICE_IO",file=sys.stderr); return 2
    return 0

if __name__=="__main__":
    sys.exit(main())
