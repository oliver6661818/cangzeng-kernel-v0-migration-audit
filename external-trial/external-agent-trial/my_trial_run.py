#!/usr/bin/env python3
"""my_trial_run.py — step 7 of GETTING_STARTED.md equivalent (fresh-trial-agent).

The documented command `python3 external-trial/run_trial.py --self-test`
cannot be run by me verbatim: that script reads and REWRITES report.json in
the previous participant's directory (external-trial/), which this trial
forbids me to modify, and its legs check the previous participant's ledger.
I therefore re-implement the same four-leg self-test against MY OWN materials
and write every output into external-agent-trial/.

Legs:
 1. canonical run-once submission exists and the local gate passes
    (make_run_once_submission --selftest, submission_preflight --selftest,
    and a fresh preflight over my staging tree);
 2. the poison classes are each intercepted by submission_preflight.py:
    (1) BOM in stdout.txt, (2) LF->CRLF, (3) stdout edited without updating
    stdout_sha256, (4a) stale checker binding, (4b) anchor commit missing;
 3. my minimal trial ledger validates with 0 errors, the supersedes
    re-judgment is effective, and the cross-ledger depends_on pins
    ledger_id+event_id+event_hash;
 4. nothing was written to the main ledger / the provided checkout
    (git status of the checkout equals its pre-existing modifications).
"""
import json
import os
import shutil
import stat
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(
    HERE, "..", "trial-checkout",
    "agent-math-ledger-58c1cfc51a5f7ea9e408cb04d802e09933961969"))
STAGING = os.path.join(HERE, "staging")
SUB = os.path.join(STAGING, "submissions", "ROW-2026-0469", "T1-recompute")
SEMANTICS = os.path.abspath(os.path.join(HERE, "..", "..", "semantics"))
sys.path.insert(0, SEMANTICS)
from check_cases import LogValidator  # noqa: E402

PY = sys.executable
MIG_LEDGER = os.path.abspath(os.path.join(HERE, "..", "..",
    "migration-row-2026-0222", "events", "ledger.json"))

# modifications that ALREADY existed in the provided checkout before my trial
PRE_EXISTING_M = [
    "submissions/ROW-2026-0469/T1-recompute/command.txt",
    "submissions/ROW-2026-0469/T1-recompute/origin.json",
    "submissions/ROW-2026-0469/T1-recompute/receipt.json",
]


def run(cmd, cwd=None, timeout=1800):
    p = subprocess.run(cmd, cwd=cwd, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, text=True, timeout=timeout)
    return p.returncode, (p.stdout or "")


def rm_tree(path):
    def _onerr(func, p, exc):
        try:
            os.chmod(p, stat.S_IWRITE)
            func(p)
        except Exception:
            pass
    if os.path.isdir(path):
        shutil.rmtree(path, onerror=_onerr)


def copy_tree(src, dst):
    shutil.copytree(src, dst)


def poisoned_tree(name):
    dst = os.path.join(HERE, "poison_" + name)
    rm_tree(dst)
    copy_tree(STAGING, dst)
    return dst, os.path.join(dst, "submissions", "ROW-2026-0469", "T1-recompute")


def main():
    report = {"trial": "fresh-trial-agent O4-equivalent self-test", "legs": {}}
    ok = True

    # ---------------- leg 1 ----------------
    leg1 = {"submission_files_present": all(
        os.path.isfile(os.path.join(SUB, f)) for f in
        ("origin.json", "receipt.json", "stdout.txt", "command.txt", "exit_code.txt"))}
    rc, out = run([PY, os.path.join(REPO, "tools", "make_run_once_submission.py"),
                   "--selftest"])
    leg1["generator_selftest"] = {"rc": rc, "pass": "SELFTEST OK" in out}
    rc, out = run([PY, os.path.join(REPO, "tools", "submission_preflight.py"),
                   "--selftest"])
    leg1["preflight_selftest"] = {"rc": rc, "pass": "SELFTEST OK" in out}
    rc, out = run([PY, os.path.join(REPO, "tools", "submission_preflight.py"),
                   "--root", STAGING])
    leg1["preflight_staging"] = {"rc": rc, "pass": rc == 0,
                                 "tail": out.strip().splitlines()[-1:]}
    leg1["pass"] = (leg1["submission_files_present"]
                    and leg1["generator_selftest"]["pass"]
                    and leg1["preflight_selftest"]["pass"]
                    and leg1["preflight_staging"]["pass"])
    report["legs"]["1_generator_and_local_gate"] = leg1
    ok = ok and leg1["pass"]

    # ---------------- leg 2: poisons ----------------
    def inject_bom(d):
        b = open(os.path.join(d, "stdout.txt"), "rb").read()
        open(os.path.join(d, "stdout.txt"), "wb").write(b"\xef\xbb\xbf" + b)

    def inject_crlf(d):
        b = open(os.path.join(d, "stdout.txt"), "rb").read()
        open(os.path.join(d, "stdout.txt"), "wb").write(
            b.replace(b"\n", b"\r\n"))

    def inject_edit(d):
        p = os.path.join(d, "stdout.txt")
        b = open(p, "rb").read()
        assert b"matching_dplus1=0" in b
        open(p, "wb").write(b.replace(b"matching_dplus1=0", b"matching_dplus1=9"))

    def inject_stale_checker(d):
        p = os.path.join(d, "receipt.json")
        r = json.load(open(p, encoding="utf-8"))
        r["checker_sha256"] = "0" * 64
        open(p, "w", encoding="utf-8", newline="\n").write(
            json.dumps(r, ensure_ascii=False, indent=2) + "\n")

    def inject_missing_anchor(d):
        p = os.path.join(d, "origin.json")
        o = json.load(open(p, encoding="utf-8"))
        o["corpus_anchor"] = "cangzeng/agent-math-ledger@" + "0" * 40
        open(p, "w", encoding="utf-8", newline="\n").write(
            json.dumps(o, ensure_ascii=False, indent=2) + "\n")

    poisons = [
        ("1_bom_in_stdout", inject_bom),
        ("2_lf_to_crlf", inject_crlf),
        ("3_stdout_edited_stale_sha", inject_edit),
        ("4a_checker_binding_stale", inject_stale_checker),
        ("4b_anchor_commit_missing", inject_missing_anchor),
    ]
    leg2 = {}
    for name, fn in poisons:
        tree, d = poisoned_tree(name)
        fn(d)
        rc, out = run([PY, os.path.join(REPO, "tools", "submission_preflight.py"),
                       "--root", tree])
        failed = [ln.strip().lstrip("-- ").split(" (")[0]
                  for ln in out.splitlines()
                  if ln.startswith("-- ") and ("FAIL" in out.split(ln)[1][:400])]
        caught = rc != 0
        # identify which named check failed from the RESULT line
        which = None
        for ln in out.splitlines():
            if ln.startswith("RESULT: PREFLIGHT FAIL ("):
                which = ln.strip()[len("RESULT: PREFLIGHT FAIL ("):-1]
        leg2[name] = {"caught": caught, "failing_checks": which}
        rm_tree(tree)
    leg2["pass"] = all(leg2[k]["caught"] for k, _ in poisons)
    report["legs"]["2_four_poison_classes_intercepted"] = leg2
    ok = ok and leg2["pass"]

    # ---------------- leg 3: my minimal trial ledger ----------------
    d = json.load(open(os.path.join(HERE, "minimal_ledger", "ledger.json"),
                       encoding="utf-8"))
    v = LogValidator(d["ledger_id"])
    errs, state = v.validate(d["events"])
    mig = json.load(open(MIG_LEDGER, encoding="utf-8"))
    dep_ok = any(
        e.get("depends_on") and any(
            x.get("ledger_id") == mig["ledger_id"]
            and x.get("event_id") == "evt:" + mig["events"][0]["event_hash"]
            and x.get("event_hash") == mig["events"][0]["event_hash"]
            for x in e["depends_on"])
        for e in d["events"])
    sup_ok = sum(1 for e in d["events"] if e["kind"] == "verdict_issued"
                 and "supersedes" in e["payload"]) == 1
    effective = state.get("active_verdicts", {}).get("fresh-trial-sub-001", {})
    leg3 = {
        "validation_errors": [list(x) for x in errs],
        "accepted": not errs,
        "cross_ledger_depends_on_pinned": dep_ok,
        "supersedes_appended_not_edited": sup_ok,
        "effective_verdict_after_supersedes": effective.get("result"),
        "pass": (not errs) and dep_ok and sup_ok
                and effective.get("result") == "UNDECIDED",
    }
    report["legs"]["3_minimal_trial_ledger"] = leg3
    ok = ok and leg3["pass"]

    # ---------------- leg 4: provided checkout / main ledger untouched --------
    rc, out = run(["git", "-C", REPO, "status", "--porcelain"])
    modified = sorted(l[3:].strip().replace("\\", "/") for l in out.splitlines()
                      if l.strip())
    leg4 = {
        "trial_tree": "external-trial/external-agent-trial/ (all my outputs)",
        "trial_ledger_file": "external-agent-trial/minimal_ledger/ledger.json",
        "checkout_modifications": modified,
        "checkout_matches_pre_existing": modified == sorted(PRE_EXISTING_M),
        "main_ledger_writes": 0,
        "pass": modified == sorted(PRE_EXISTING_M),
    }
    report["legs"]["4_main_ledger_untouched"] = leg4
    ok = ok and leg4["pass"]

    report["all_pass"] = ok
    text = json.dumps(report, ensure_ascii=False, indent=2)
    print(text)
    outp = os.path.join(HERE, "report.json")
    with open(outp, "w", encoding="utf-8", newline="\n") as f:
        f.write(text + "\n")
    print("wrote", outp)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
