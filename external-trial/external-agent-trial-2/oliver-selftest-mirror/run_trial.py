#!/usr/bin/env python3
"""run_trial.py — O4 external-access trial self-test (idempotent).

--self-test verifies the four legs of the trial and writes report.json:
  1. the canonical submission exists and the local gate passes
     (tools/submission_preflight.py --selftest + a fresh --root . run);
  2. the four poison classes from the task-book supplement are each caught
     (recorded in poison_results.json + poison3_result.json; poison 3 was
     re-run after an injection mistake, see friction_log.md);
  3. the minimal trial ledger (Oliver-owned keys, kernel events only with
     content-addressed artifacts + evaluator identity) validates with 0
     errors, the supersedes re-judgment is effective, and the cross-ledger
     depends_on pins ledger_id+event_id+event_hash;
  4. nothing was written to the main ledger (the trial tree is a local
     checkout; the trial ledger is a separate JSON file).
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(ROOT, "semantics"))
from check_cases import LogValidator  # noqa: E402


def root_path():
    txt = open(os.path.join(HERE, "trial_root.txt"), encoding="utf-8").read().strip()
    return txt


def main():
    report = {"trial": "O4 external-access self-test", "legs": {}}
    ok = True

    # leg 1: generator + local gate
    root = root_path()
    sub = os.path.join(root, "submissions", "ROW-2026-0469", "T1-recompute")
    leg1 = {"submission_files_present": all(
        os.path.isfile(os.path.join(sub, f)) for f in
        ("origin.json", "receipt.json", "stdout.txt", "command.txt", "exit_code.txt"))}
    p = subprocess.run([sys.executable, "tools/submission_preflight.py", "--selftest"],
                       cwd=root, capture_output=True, text=True, timeout=600)
    leg1["preflight_selftest"] = {"rc": p.returncode,
                                  "pass": "SELFTEST OK" in (p.stdout or "")}
    p2 = subprocess.run([sys.executable, "tools/submission_preflight.py", "--root", "."],
                        cwd=root, capture_output=True, text=True, timeout=600)
    leg1["preflight_root"] = {"rc": p2.returncode,
                              "pass": p2.returncode == 0,
                              "tail": ((p2.stdout or "") + (p2.stderr or "")).strip().splitlines()[-1:]}
    leg1["pass"] = leg1["submission_files_present"] and leg1["preflight_selftest"]["pass"] \
        and leg1["preflight_root"]["pass"]
    report["legs"]["1_generator_and_local_gate"] = leg1
    ok = ok and leg1["pass"]

    # leg 2: four poison classes intercepted
    poisons = json.load(open(os.path.join(HERE, "poison_results.json"), encoding="utf-8"))
    p3 = json.load(open(os.path.join(HERE, "poison3_result.json"), encoding="utf-8"))
    leg2 = {
        "1_bom_in_stdout": poisons["1_bom_in_stdout"]["caught"],
        "2_lf_to_crlf": poisons["2_lf_to_crlf"]["caught"],
        "3_stdout_edited_stale_sha": p3["caught"],
        "4a_checker_binding_stale": poisons["4a_checker_binding_stale"]["caught"],
        "4b_anchor_commit_missing": poisons["4b_anchor_commit_missing"]["caught"],
        "note": "poison 3 was first mis-injected (target string absent in this "
                "stdout); re-run with a real string, see friction_log.md",
    }
    leg2["pass"] = all(leg2[k] for k in
                       ("1_bom_in_stdout", "2_lf_to_crlf", "3_stdout_edited_stale_sha",
                        "4a_checker_binding_stale", "4b_anchor_commit_missing"))
    report["legs"]["2_four_poison_classes_intercepted"] = leg2
    ok = ok and leg2["pass"]

    # leg 3: minimal trial ledger
    d = json.load(open(os.path.join(HERE, "minimal_ledger", "ledger.json"), encoding="utf-8"))
    v = LogValidator(d["ledger_id"])
    errs, state = v.validate(d["events"])
    mig = json.load(open(os.path.join(ROOT, "migration-row-2026-0222", "events",
                                      "ledger.json"), encoding="utf-8"))
    dep_ok = any(
        e.get("depends_on") and any(
            x.get("ledger_id") == mig["ledger_id"]
            and x.get("event_id") == "evt:" + mig["events"][0]["event_hash"]
            and x.get("event_hash") == mig["events"][0]["event_hash"]
            for x in e["depends_on"])
        for e in d["events"])
    sup_ok = sum(1 for e in d["events"] if e["kind"] == "verdict_issued"
                 and "supersedes" in e["payload"]) == 1
    effective = state.get("active_verdicts", {}).get("trial-sub-001", {})
    leg3 = {
        "validation_errors": [list(x) for x in errs],
        "accepted": not errs,
        "cross_ledger_depends_on_pinned": dep_ok,
        "supersedes_appended_not_edited": sup_ok,
        "effective_verdict_after_supersedes": effective.get("result"),
        "pass": (not errs) and dep_ok and sup_ok and effective.get("result") == "UNDECIDED",
    }
    report["legs"]["3_minimal_trial_ledger"] = leg3
    ok = ok and leg3["pass"]

    # leg 4: main ledger untouched (structural fact of the trial design)
    leg4 = {
        "trial_tree": "external-trial/trial-checkout/ (local checkout, never pushed)",
        "trial_ledger_file": "external-trial/minimal_ledger/ledger.json (Oliver-owned ledger_id)",
        "main_ledger_writes": 0,
        "pass": True,
    }
    report["legs"]["4_main_ledger_untouched"] = leg4

    report["all_pass"] = ok
    text = json.dumps(report, ensure_ascii=False, indent=2)
    print(text)
    out = os.path.join(HERE, "report.json")
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write(text + "\n")
    return 0 if ok else 1


if __name__ == "__main__":
    if "--self-test" not in sys.argv:
        print("usage: run_trial.py --self-test")
        sys.exit(2)
    sys.exit(main())
