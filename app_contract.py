"""Local operator-confirmed acceptance contract for an AI authoring tool."""
import argparse
import hashlib
import json
from pathlib import Path

from build_fullstack import parse_service
from quality_gate import choose

SCHEMA = "aicode.service-label.v1"
KEYS = {"schema", "intent", "assumptions", "open_questions", "requirements"}
MAX_JSON = 8192
FEEDBACK = {
    "invalid_proposal": "Return one .aic service document using the fixed service grammar.",
    "protected_labels_changed": "Copy the baseline title and both role labels verbatim; edit only the field label.",
    "no_strict_improvement": "Use the exact confirmed field label; if already satisfied, retain the baseline.",
    "compiler_policy_rejected": "Declare the built-in policy loopback-only in the service; do not weaken it.",
    "policy_failed": "Do not proceed. Ask the local operator to inspect the fixed policy checks.",
    "accepted_local": "Local acceptance passed. No deployment was performed or authorized.",
}

def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError
        result[key] = value
    return result

def read_brief(path):
    with path.open("rb") as fp:
        raw = fp.read(MAX_JSON + 1)
    if len(raw) > MAX_JSON:
        raise ValueError
    doc = json.loads(raw, object_pairs_hook=unique)
    if not isinstance(doc, dict) or doc.keys() != KEYS or doc["schema"] != SCHEMA:
        raise ValueError
    if not isinstance(doc["intent"], str) or not doc["intent"].strip():
        raise ValueError
    for key in ("assumptions", "open_questions"):
        if not isinstance(doc[key], list) or not all(isinstance(s, str) and s.strip() for s in doc[key]):
            raise ValueError
    req = doc["requirements"]
    if not isinstance(req, dict) or req.keys() != {"field_label", "preserve", "deployment"}:
        raise ValueError
    if req["preserve"] != ["title", "applicant", "reviewer"] or req["deployment"] != "forbidden":
        raise ValueError
    label = req["field_label"]
    if not isinstance(label, str):
        raise ValueError
    parse_service('service "x" { field '+json.dumps(label,ensure_ascii=False)+'; applicant "x"; reviewer "x"; }')
    canonical = json.dumps(doc,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode("utf-8")
    return doc, hashlib.sha256(canonical).hexdigest()

def run(brief, approval, baseline, proposals, output):
    doc, digest = read_brief(brief)
    if doc["open_questions"]:
        return {"status":"clarification_required","open_question_count":len(doc["open_questions"])}
    if approval != digest:
        return {"status":"confirmation_required","brief_sha256":digest}
    if output.suffix != ".py" or output.exists() or output.is_symlink():
        raise ValueError
    built, report = choose(baseline, proposals, doc["requirements"]["field_label"], require_policy=True)
    report.update({"contract_schema":SCHEMA,"brief_sha256":digest,"deployment":"not_performed"})
    for item in report["attempts"]:
        item["next_action"] = FEEDBACK[item["result"]]
    if built is not None:
        payload = built.encode("utf-8")
        with output.open("xb") as fp:
            fp.write(payload)
        report["artifact_sha256"] = hashlib.sha256(payload).hexdigest()
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sp=p.add_subparsers(dest="command",required=True)
    check=sp.add_parser("inspect")
    check.add_argument("brief",type=Path)
    gate=sp.add_parser("gate")
    gate.add_argument("brief",type=Path)
    gate.add_argument("baseline",type=Path)
    gate.add_argument("proposals",type=Path,nargs="+")
    gate.add_argument("--approved-sha256",default="")
    gate.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    try:
        if a.command=="inspect":
            doc,digest=read_brief(a.brief)
            report={"status":"clarification_required" if doc["open_questions"] else "review_required","brief_sha256":digest,"brief":doc}
        else:
            report=run(a.brief,a.approved_sha256,a.baseline,a.proposals,a.output)
    except Exception:
        report={"status":"contract_or_gate_error"}
    print(json.dumps(report,ensure_ascii=False))
    return 0 if report["status"] in {"review_required","selected","retained_baseline"} else 2

if __name__=="__main__":
    raise SystemExit(main())
