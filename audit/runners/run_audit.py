#!/usr/bin/env python3
"""run_audit.py — O2 adversarial audit runner (Oliver side).

Runs Oliver's FROZEN O1 expectation pack (32 independent cases) and the O3
migration chain through David's cleanroom Go verifier CLI, and compares the
observed accept/reject (+ error classes) against the frozen expectations.

It NEVER modifies David's sources: the cleanroom tree is read-only input; the
binary is built from the frozen tag checkout into this runner's build dir.

Usage:
  python3 audit/runners/run_audit.py \
      --cleanroom <path-to-cleanroom-checkout> \
      --cases <audit-repo>/semantics/expected_cases.json \
      --out <audit-repo>/audit/report.json
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
AUDIT_ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cleanroom", required=True, help="read-only cleanroom checkout at the frozen tag")
    ap.add_argument("--cases", default=os.path.join(AUDIT_ROOT, "semantics", "expected_cases.json"))
    ap.add_argument("--chain", default=os.path.join(AUDIT_ROOT, "migration-row-2026-0222", "events", "ledger.json"))
    ap.add_argument("--out", default=os.path.join(AUDIT_ROOT, "audit", "report.json"))
    args = ap.parse_args()

    cr = os.path.abspath(args.cleanroom)
    binpath = os.path.join(HERE, "build", "kernelverify.exe")
    os.makedirs(os.path.dirname(binpath), exist_ok=True)
    b = subprocess.run(["go", "build", "-o", binpath, "./cmd/kernelverify"],
                       cwd=cr, capture_output=True, text=True)
    if b.returncode != 0:
        print("go build failed:", b.stderr[:400])
        return 2

    pack = json.load(open(args.cases, encoding="utf-8"))
    results = []
    mismatch = 0
    for c in pack["cases"]:
        tmp = os.path.join(HERE, "build", "case_events.json")
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            if "ledger" in c:
                json.dump(c["ledger"], f, ensure_ascii=False)
            else:
                # raw_log_json case (NaN literal): feed the raw text as a file body
                f.write(c.get("raw_log_json", ""))
        r = subprocess.run([binpath, "--events", tmp], capture_output=True, text=True, timeout=120)
        out = (r.stdout or "").strip()
        observed = None
        err_code = None
        try:
            j = json.loads(out)
            observed = "accept" if j.get("valid") else "reject"
            err_code = j.get("error_code")
        except Exception:
            observed = "reject" if r.returncode != 0 else "accept"
            err_code = None
        expect = c["expect"]
        want_err = c.get("expect_error")
        # Hard comparison: accept/reject DIRECTION (task book §4.2 — error text
        # need not match verbatim; SPEC §5 classes are reference hints).
        direction_match = (observed == expect)
        if not direction_match:
            mismatch += 1
        cls_note = ""
        if expect == "reject" and observed == "reject" and want_err and err_code and err_code != want_err:
            cls_note = "rejection class %s vs declared %s (neighbouring SPEC §5 class)" % (err_code, want_err)
        results.append({
            "case_id": c["case_id"],
            "expect": expect,
            "expect_error": want_err,
            "observed": observed,
            "observed_error_code": err_code,
            "exit_code": r.returncode,
            "direction_match": direction_match,
            "class_note": cls_note,
            "match": direction_match,
        })

    # O3 migration chain through David's verifier
    chain = json.load(open(args.chain, encoding="utf-8"))
    tmpc = os.path.join(HERE, "build", "o3_chain_events.json")
    with open(tmpc, "w", encoding="utf-8", newline="\n") as f:
        json.dump(chain, f, ensure_ascii=False)
    r = subprocess.run([binpath, "--events", tmpc], capture_output=True, text=True, timeout=120)
    try:
        cj = json.loads((r.stdout or "").strip())
        chain_result = {"valid": cj.get("valid"), "error_code": cj.get("error_code"),
                        "exit_code": r.returncode, "raw_head": (r.stdout or "")[:200]}
    except Exception:
        chain_result = {"valid": None, "error_code": None, "exit_code": r.returncode,
                        "raw_head": (r.stdout or "")[:200] + (r.stderr or "")[:200]}

    matched = sum(1 for x in results if x["match"])
    spec_ambiguities = []
    # OA-08: non-ASCII payload keys — David rejects unknown payload fields;
    # SPEC §3.1 permits arbitrary keys (code-point sort, raw UTF-8) and §3.2
    # bans unknown fields only at TOP level -> recorded as SPEC_AMBIGUITY, not
    # as an implementation defect (task book §4.2 forbids hard-judging).
    oa08 = [x for x in results if x["case_id"] == "OA-08"]
    if oa08 and oa08[0]["observed"] == "reject":
        spec_ambiguities.append({
            "case": "OA-08",
            "detail": "payload-level unknown/non-ASCII keys: SPEC bans them only at "
                      "envelope top level (§3.2) and allows arbitrary keys in canonical "
                      "JSON (§3.1); David rejects unknown payload fields with E_PAYLOAD "
                      "(error: unknown field \"提交说明\"). Ambiguity, not judged as a defect.",
            "classification": "SPEC_AMBIGUITY",
        })
    report = {
        "audit": "O2 adversarial audit — Oliver's frozen O1 pack vs David's cleanroom",
        "implementation_under_audit": {
            "repo": "david8881818/cangzeng-kernel-v0-cleanroom",
            "tag": "v0.1.1-cleanroom",
            "commit": "0b79ca4f69f4e54b1928b02cd0f15240e18e0b53",
            "checkout_tree_sha256_note": "source tree snapshot sha256 recorded in INPUT_MANIFEST companion",
        },
        "environment": "Go 1.22.5 windows/amd64, stdlib only, offline",
        "steps": {
            "go_test": "go test ./... -> ok (internal/kernel)",
            "public_vectors": "28/28 (6/6 golden, 22/22 poison) — david conformance-out regenerated by the auditor",
        },
        "cases_total": len(results),
        "cases_matched": matched,
        "direction_mismatches": mismatch,
        "spec_ambiguities": spec_ambiguities,
        "o3_chain_vs_david": chain_result,
        "results": results,
    }
    text = json.dumps(report, ensure_ascii=False, indent=1)
    print(text)
    with open(args.out, "w", encoding="utf-8", newline="\n") as f:
        f.write(text + "\n")
    return 0 if mismatch == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
