#!/usr/bin/env python3
"""run_vectors.py — step 3 of GETTING_STARTED.md (fresh-trial-agent).

GETTING_STARTED documents `python3 semantics/check_cases.py <repo>/kernel/v0/
vectors.json --out vectors_report.json`, but check_cases.check_pack() expects an
expectation pack {"cases": [...]} while vectors.json is a conformance vector
file {"vectors": [{"id","kind","expect":{...},"events"}]}. Running the
documented command verbatim fails with KeyError: 'cases' (see friction_log).

This adapter performs the documented O1-style cross-check on the PUBLIC
vectors directly: every golden vector must validate, every poison vector must
fail with its declared error_code; golden state summaries are also compared.
"""
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SEMANTICS = os.path.abspath(os.path.join(HERE, "..", "..", "semantics"))
sys.path.insert(0, SEMANTICS)
from check_cases import LogValidator, ED_BACKEND  # noqa: E402

REPO = os.path.abspath(os.path.join(
    HERE, "..", "trial-checkout",
    "agent-math-ledger-58c1cfc51a5f7ea9e408cb04d802e09933961969"))
VECTORS = os.path.join(REPO, "kernel", "v0", "vectors.json")

WANT_SHA = "e4629091b483135f6cb2ee28c19c127fde7ef43d3ad3904e70a5a1f9a56c9877"


def subset(want, got):
    """Frozen summaries omit the validator's extra bookkeeping fields (e.g.
    verdict_event_hash inside active_verdicts entries), so compare recursively
    as a subset: every value frozen in the vector must appear unchanged."""
    if isinstance(want, dict) and isinstance(got, dict):
        return all(k in got and subset(w, got[k]) for k, w in want.items())
    return want == got

def main():
    raw = open(VECTORS, "rb").read()
    sha = hashlib.sha256(raw).hexdigest()
    assert sha == WANT_SHA, "vectors.json hash mismatch: %s" % sha
    doc = json.loads(raw.decode("utf-8"))
    results = []
    mismatches = 0
    for v in doc["vectors"]:
        exp = v.get("expect", {})
        want_valid = exp.get("valid")
        want_code = exp.get("error_code")
        led = v["events"][0].get("ledger_id") if v.get("events") else None
        val = LogValidator(led)
        errs, state = val.validate(v.get("events", []))
        classes = sorted({k for k, _ in errs})
        valid = not errs
        res = {"id": v["id"], "kind": v["kind"], "observed_valid": valid,
               "error_classes": classes,
               "first_errors": ["%s: %s" % (k, m) for k, m in errs[:3]]}
        if want_valid is True:
            res["ok"] = valid
            if "summary" in exp:
                diff = {}
                for k, want in exp["summary"].items():
                    if k not in state or not subset(want, state[k]):
                        diff[k] = {"want": want, "got": state.get(k)}
                res["summary_matches"] = not diff
                if diff:
                    res["summary_diff"] = diff
                    res["ok"] = False
            if not res["ok"]:
                mismatches += 1
        else:
            accepted = valid
            class_deviation = (not valid) and bool(want_code) and (want_code not in classes)
            res["accepted_poison"] = accepted
            res["declared_class_deviation"] = class_deviation
            # strict task-book criterion: rejected AND with the declared class
            res["ok_strict"] = not (accepted or class_deviation)
            # lenient criterion (make_cases note permits equivalent class mapping):
            # rejected with any SPEC §5 class
            res["ok_lenient"] = not accepted
            if accepted or class_deviation:
                mismatches += 1
        results.append(res)
    report = {
        "pack": doc.get("spec"),
        "vector_file": VECTORS,
        "vector_file_sha256": sha,
        "validator": "semantics/check_cases.py LogValidator (adapter run_vectors.py)",
        "ed25519_backend": ED_BACKEND,
        "counts": {"total": len(results),
                   "golden": sum(1 for r in results if r["kind"] == "golden"),
                   "poison": sum(1 for r in results if r["kind"] == "poison")},
        "mismatches": mismatches,
        "results": results,
    }
    text = json.dumps(report, ensure_ascii=False, indent=1)
    print(text)
    out = os.path.join(HERE, "vectors_report.json")
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write(text + "\n")
    print("wrote", out)
    return 0 if mismatches == 0 else 1

if __name__ == "__main__":
    sys.exit(main())
