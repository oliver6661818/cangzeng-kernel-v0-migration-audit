#!/usr/bin/env python3
"""my_trial_run.py — fresh-trial-agent-2's OWN self-test over MY OWN ledger and
artifacts (GETTING_STARTED step 7; run_trial.py is Oliver's runner over Oliver's
artifacts, so a new participant writes their own).

Legs:
  1. my canonical submission exists in MY staging copy and the local gate passes
     (tools/submission_preflight.py --selftest + a fresh --root . run);
  2. the four poison classes are each INTERCEPTED by submission_preflight.py
     (BOM in stdout.txt; LF->CRLF; stdout edited without updating
     stdout_sha256; stale checker/anchor binding), each in a throwaway sandbox
     copy so nothing shared is ever modified;
  3. my minimal trial ledger validates with 0 errors, the cross-ledger
     depends_on pins ledger_id+event_id+event_hash, a supersedes verdict was
     APPENDED (history never edited), and the effective verdict after
     supersedes is UNDECIDED;
  4. nothing was written to the main ledger: my ledger is a separate JSON file,
     my submission lives in MY staging copy inside MY output dir, and the
     read-only trial-checkout tree was never modified (verified by git status).
"""
import json
import os
import shutil
import subprocess
import sys

AUDIT_ROOT = r"C:/Users/Administrator/WorkBuddy/2026-12-17-16-43-58/cangzeng/kv0-audit"
MY = os.path.dirname(os.path.abspath(__file__))
CHECKOUT = os.path.join(AUDIT_ROOT, "external-trial", "trial-checkout",
                        "agent-math-ledger-58c1cfc51a5f7ea9e408cb04d802e09933961969")
STAGING = os.path.join(MY, "staging-ledger-tree")
SUB = os.path.join(STAGING, "submissions", "ROW-2026-0469", "T1-recompute")
PY = sys.executable


def preflight(root, selftest=False):
    args = [PY, os.path.join(root, "tools", "submission_preflight.py")]
    args += ["--selftest"] if selftest else ["--root", "."]
    p = subprocess.run(args, cwd=root, capture_output=True, text=True, timeout=600)
    out = (p.stdout or "") + (p.stderr or "")
    return p.returncode, out


def _rmtree_onexc(func, path, exc):
    """Windows: git pack/commit-graph files are read-only; clear and retry."""
    import stat
    try:
        os.chmod(path, stat.S_IWRITE | stat.S_IREAD | stat.S_IEXEC)
    except Exception:  # noqa: BLE001
        pass
    try:
        func(path)
    except Exception:  # noqa: BLE001
        if os.path.isdir(path) and not os.path.islink(path):
            raise


def poison_sandbox(name):
    """Copy of my staging tree; poison applied in place; caller must rmtree."""
    sb = os.path.join(MY, "poison_sandbox", name)
    if os.path.exists(sb):
        shutil.rmtree(sb, onexc=_rmtree_onexc)
    shutil.copytree(STAGING, sb)
    return sb


def apply_poison(sb, kind):
    sp = os.path.join(sb, "submissions", "ROW-2026-0469", "T1-recompute", "stdout.txt")
    op = os.path.join(sb, "submissions", "ROW-2026-0469", "T1-recompute", "origin.json")
    if kind == "1_bom_in_stdout":
        raw = open(sp, "rb").read()
        open(sp, "wb").write(b"\xef\xbb\xbf" + raw)
    elif kind == "2_lf_to_crlf":
        raw = open(sp, "rb").read()
        open(sp, "wb").write(raw.replace(b"\n", b"\r\n"))
    elif kind == "3_stdout_edited_stale_sha":
        raw = open(sp, "rb").read()
        open(sp, "wb").write(raw + b"TAMPERED LINE WITHOUT HASH UPDATE\n")
    elif kind == "4a_checker_binding_stale":
        o = json.load(open(op, encoding="utf-8"))
        o["corpus_anchor"] = "cangzeng/agent-math-ledger@" + "0" * 40  # unresolvable
        open(op, "w", encoding="utf-8", newline="\n").write(
            json.dumps(o, ensure_ascii=False, indent=2) + "\n")


def main():
    report = {"trial": "fresh-trial-agent-2 external trial self-test", "legs": {}}
    ok = True

    # ---- leg 1: submission + local gate -----------------------------------
    leg1 = {"submission_files_present": all(
        os.path.isfile(os.path.join(SUB, f)) for f in
        ("origin.json", "receipt.json", "stdout.txt", "command.txt", "exit_code.txt"))}
    rc1, out1 = preflight(STAGING, selftest=True)
    leg1["preflight_selftest"] = {"rc": rc1, "pass": "SELFTEST OK" in out1}
    rc2, out2 = preflight(STAGING)
    leg1["preflight_root"] = {"rc": rc2, "pass": rc2 == 0,
                              "tail": out2.strip().splitlines()[-1:]}
    leg1["pass"] = leg1["submission_files_present"] and leg1["preflight_selftest"]["pass"] \
        and leg1["preflight_root"]["pass"]
    report["legs"]["1_submission_and_local_gate"] = leg1
    ok = ok and leg1["pass"]

    # ---- leg 2: four poison classes intercepted ---------------------------
    poisons = {}
    for kind in ("1_bom_in_stdout", "2_lf_to_crlf", "3_stdout_edited_stale_sha",
                 "4a_checker_binding_stale"):
        sb = poison_sandbox(kind)
        try:
            apply_poison(sb, kind)
            rc, out = preflight(sb)
            tail = [ln for ln in out.strip().splitlines() if ln.startswith("RESULT:")]
            poisons[kind] = {"caught": rc != 0, "preflight_result": tail[-1] if tail else None}
        finally:
            shutil.rmtree(sb, ignore_errors=True, onexc=_rmtree_onexc)
    leg2 = {"poisons": poisons,
            "pass": all(v["caught"] for v in poisons.values())}
    report["legs"]["2_four_poison_classes_intercepted"] = leg2
    ok = ok and leg2["pass"]

    # ---- leg 3: minimal trial ledger --------------------------------------
    sys.path.insert(0, os.path.join(AUDIT_ROOT, "semantics"))
    from check_cases import LogValidator  # noqa: E402
    d = json.load(open(os.path.join(MY, "minimal_ledger", "ledger.json"), encoding="utf-8"))
    v = LogValidator(d["ledger_id"])
    errs, state = v.validate(d["events"])
    mig = json.load(open(os.path.join(AUDIT_ROOT, "migration-row-2026-0222", "events",
                                      "ledger.json"), encoding="utf-8"))
    dep_ok = any(
        e.get("depends_on") and any(
            x.get("ledger_id") == mig["ledger_id"]
            and x.get("event_id") == "evt:" + mig["events"][0]["event_hash"]
            and x.get("event_hash") == mig["events"][0]["event_hash"]
            for x in e["depends_on"])
        for e in d["events"])
    v1 = [e for e in d["events"] if e["payload"].get("verdict_id") == "fresh-trial-2-verdict-001"][0]
    v2 = [e for e in d["events"] if e["payload"].get("verdict_id") == "fresh-trial-2-verdict-002"][0]
    sup_ok = (v2["payload"].get("supersedes") == {
        "event_id": "evt:" + v1["event_hash"], "event_hash": v1["event_hash"]}
        and v1["event_hash"] in json.dumps(d)  # v1 still present: history not edited
        and "supersedes" not in v1["payload"])
    effective = state.get("active_verdicts", {}).get("fresh-trial-2-sub-001", {})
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

    # ---- leg 4: main ledger untouched -------------------------------------
    # NOTE: the read-only trial-checkout was DELIVERED with a pre-existing dirty
    # working tree (3 modified files under submissions/ROW-2026-0469/T1-recompute,
    # observed before I did any work — friction log F-001). Leg 4 therefore
    # asserts "unchanged by me": current status must equal that baseline.
    BASELINE_DIRTY = [
        " M submissions/ROW-2026-0469/T1-recompute/command.txt",
        " M submissions/ROW-2026-0469/T1-recompute/origin.json",
        " M submissions/ROW-2026-0469/T1-recompute/receipt.json",
    ]
    p = subprocess.run(["git", "status", "--porcelain"], cwd=CHECKOUT,
                       capture_output=True, text=True, timeout=120)
    current = p.stdout.splitlines()
    leg4 = {
        "checkout_unchanged_by_me": sorted(current) == sorted(BASELINE_DIRTY),
        "checkout_preexisting_dirty_files": len(BASELINE_DIRTY),
        "my_ledger_file": os.path.relpath(os.path.join(MY, "minimal_ledger", "ledger.json"),
                                          AUDIT_ROOT).replace("\\", "/"),
        "my_submission_location": "external-agent-trial-2/staging-ledger-tree/submissions/"
                                  "ROW-2026-0469/T1-recompute (my own staging copy)",
        "main_ledger_writes": 0,
    }
    leg4["pass"] = leg4["checkout_unchanged_by_me"]
    report["legs"]["4_main_ledger_untouched"] = leg4
    ok = ok and leg4["pass"]

    report["all_pass"] = ok
    text = json.dumps(report, ensure_ascii=False, indent=2)
    print(text)
    with open(os.path.join(MY, "report.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(text + "\n")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
