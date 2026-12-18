"""Bounded offline proposal gate; never modifies baseline, starts deployments, or calls AI."""
import argparse
import json
from pathlib import Path
import stat

from aicode import MAX_SOURCE, Rejected
from build_fullstack import compile_service, parse_service
from quality_review import CHECKS, review

MAX_ATTEMPTS = 4
PROTECTED = ("title", "applicant", "reviewer")

def read_source(path):
    if path.suffix != ".aic" or not stat.S_ISREG(path.lstat().st_mode):
        raise ValueError
    with path.open("rb") as fp:
        data = fp.read(MAX_SOURCE + 1)
    if len(data) > MAX_SOURCE:
        raise ValueError
    return data.decode("utf-8")

def choose(baseline, proposals, target_field, *, require_policy=False):
    if not 1 <= len(proposals) <= MAX_ATTEMPTS:
        raise ValueError
    # Apply the same parser label rules to trusted operator requirements.
    parse_service('service "x" { field '+json.dumps(target_field, ensure_ascii=False)+'; applicant "x"; reviewer "x"; }')
    baseline_source = read_source(baseline)
    old = parse_service(baseline_source)
    trusted = compile_service(baseline_source)
    if not review(trusted, old.field):
        return None, {"status": "baseline_policy_failed", "attempts": []}
    score = int(old.field == target_field)
    baseline_score = score
    attempts, winner = [], None
    for index, path in enumerate(proposals, 1):
        log = {"attempt": index}
        attempts.append(log)
        try:
            source = read_source(path)
            model = parse_service(source)
        except (Rejected, OSError, ValueError):
            log["result"] = "invalid_proposal"
            continue
        if any(getattr(model, key) != getattr(old, key) for key in PROTECTED):
            log["result"] = "protected_labels_changed"
            continue
        measured = int(model.field == target_field)
        log["requirement_score"] = measured
        if measured <= score:
            log["result"] = "no_strict_improvement"
            continue
        try:
            built = compile_service(source, require_policy=require_policy)
        except Rejected:
            log["result"] = "compiler_policy_rejected"
            continue
        log["policy_checks"] = len(CHECKS)
        if not review(built, target_field):
            log["result"] = "policy_failed"
            continue
        log["result"] = "accepted_local"
        winner, score = built, measured
        break
    return winner, {"status": "selected" if winner else "retained_baseline",
                    "baseline_score": baseline_score, "selected_score": score,
                    "baseline_policy_checks": len(CHECKS), "attempts": attempts}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("baseline", type=Path)
    p.add_argument("proposals", nargs="+", type=Path)
    p.add_argument("--target-field", required=True)
    p.add_argument("--output", required=True, type=Path)
    a = p.parse_args()
    try:
        if a.output.suffix != ".py" or a.output.exists() or a.output.is_symlink():
            raise ValueError
        built, report = choose(a.baseline, a.proposals, a.target_field)
        if built is not None:
            # Exclusive create: don't promote over any previous known-good build.
            with a.output.open("x", encoding="utf-8") as fp:
                fp.write(built)
    except Exception:
        # Fail closed; stdout never echoes input paths, text, or exception traces.
        print(json.dumps({"status": "gate_error"}))
        return 2
    print(json.dumps(report))
    return 2 if report["status"] == "baseline_policy_failed" else 0

if __name__ == "__main__":
    raise SystemExit(main())
