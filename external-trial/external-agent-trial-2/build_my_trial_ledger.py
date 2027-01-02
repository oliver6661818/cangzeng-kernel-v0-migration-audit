#!/usr/bin/env python3
"""build_my_trial_ledger.py — fresh-trial-agent-2's own trial ledger
(GETTING_STARTED steps 4-6): task -> submission -> receipt -> verdict on the
domain material ROW-2026-0469/T1-recompute, plus (step 5) a cross-ledger
depends_on pinned by explicit id+hash and (step 6) a real re-judgment via an
appended supersedes verdict — never editing history.

Extends the same local seed produced by gen_my_ledger.py, so the genesis event
in minimal_ledger/ledger.json is the head of THIS log (rebuilt identically).
"""
import hashlib
import json
import os
import sys

AUDIT_ROOT = r"C:/Users/Administrator/WorkBuddy/2026-12-17-16-43-58/cangzeng/kv0-audit"
MY = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AUDIT_ROOT, "semantics"))
import make_cases  # noqa: E402
from make_cases import Chain  # noqa: E402

LEDGER_ID = "fresh-trial-agent2-ledger-001"
SEED = os.path.join(MY, ".migration_keys", "my-ledger.seed")
STAGING = os.path.join(MY, "staging-ledger-tree")
MIG_LEDGER = os.path.join(AUDIT_ROOT, "migration-row-2026-0222", "events", "ledger.json")

seed = open(SEED, "rb").read()
make_cases.sk = lambda role, case_id: seed  # single-key ledger: my seed only


def artf(abs_path, locator_base):
    b = open(abs_path, "rb").read()
    rel = os.path.relpath(abs_path, MY).replace("\\", "/")
    return {"sha256": hashlib.sha256(b).hexdigest(),
            "media_type": "text/plain",
            "locator": locator_base + "://" + rel}


def artb(name, data):
    dst = os.path.join(MY, "artifacts", name)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    open(dst, "wb").write(data)
    return {"sha256": hashlib.sha256(data).hexdigest(),
            "media_type": "text/plain; charset=utf-8",
            "locator": "fresh-trial-2://artifacts/" + name}


def ts(offset):
    import time
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() + offset))


def envref(evt):
    return {"event_id": "evt:" + evt["event_hash"], "event_hash": evt["event_hash"]}


SUB_DIR = os.path.join(STAGING, "submissions", "ROW-2026-0469", "T1-recompute")
EVAL = ("eval.proof-order-x-complete-automata", "v1")

ch = Chain("FRESH-TRIAL-2", LEDGER_ID)
ch.genesis(role="trial", ts=ts(0))
k = ch.keys["trial"]

statement = artb("trial_statement.md", (
    "Trial task for fresh-trial-agent-2: reproduce ROW-2026-0469/T1-recompute "
    "inside my OWN trial ledger, per GETTING_STARTED.md steps 1-8. The domain "
    "checker checker/proof_order_x_complete_automata.py stays OUTSIDE the core; "
    "the core stores content-addressed artifact refs and evaluator identity only. "
    "Receipt generated with tools/make_run_once_submission.py in my own staging "
    "copy of the main ledger tree (commit 58c1cfc), gated with "
    "tools/submission_preflight.py; four poison classes injected and intercepted "
    "in my own runner (see report.json).\n").encode())
predicate = artb("trial_predicate.md", (
    "Acceptance: submission artifacts hash-match the checker and stdout files "
    "used by my trial receipt; receipt exit_code is integer 0; receipt evaluator "
    "binding equals the task binding; a real re-judgment APPENDS a supersedes "
    "verdict on the SAME submission instead of editing history; cross-ledger "
    "dependency pins ledger_id+event_id+event_hash (no 'latest', no wildcards).\n").encode())

row_ref = artf(os.path.join(STAGING, "rows", "ROW-2026-0469.json"), "fresh-trial-2")
checker_ref = artf(os.path.join(STAGING, "checker", "proof_order_x_complete_automata.py"), "fresh-trial-2")
stdout_ref = artf(os.path.join(SUB_DIR, "stdout.txt"), "fresh-trial-2")
receipt_ref = artf(os.path.join(SUB_DIR, "receipt.json"), "fresh-trial-2")
origin_ref = artf(os.path.join(SUB_DIR, "origin.json"), "fresh-trial-2")

# step 5: cross-ledger dependency — explicit pinned ref to a real foreign ledger
mig = json.load(open(MIG_LEDGER, encoding="utf-8"))
mig_g = mig["events"][0]
dep = [{"ledger_id": mig["ledger_id"],
        "event_id": "evt:" + mig_g["event_hash"],
        "event_hash": mig_g["event_hash"]}]

t_ev = ch.event(2, ch.events[0]["event_hash"], "verdict", "task_defined",
                k["key_id"], ts(1), {
                    "task_id": "fresh-trial-2-row-2026-0469-t1",
                    "statement": statement,
                    "inputs": [row_ref],
                    "predicate": predicate,
                    "evaluator_id": EVAL[0],
                    "evaluator_version": EVAL[1],
                    "resource_bounds": {"checked_total": 1054472},
                }, sign_role="trial")
s_ev = ch.event(3, t_ev["event_hash"], "verdict", "submission_registered",
                k["key_id"], ts(2), {
                    "submission_id": "fresh-trial-2-sub-001",
                    "task_ref": envref(t_ev),
                    "artifacts": [checker_ref, origin_ref],
                }, sign_role="trial")
r_ev = ch.event(4, s_ev["event_hash"], "verdict", "receipt_recorded",
                k["key_id"], ts(3), {
                    "receipt_id": "fresh-trial-2-receipt-001",
                    "task_ref": envref(t_ev),
                    "submission_ref": envref(s_ev),
                    "artifacts": [receipt_ref],
                    "exit_code": 0,
                    "raw_output": stdout_ref,
                    "environment_digest": "sha256:" + hashlib.sha256(
                        b"python 3.13 windows stdlib-only fresh-trial-agent-2 host").hexdigest(),
                    "evaluator_id": EVAL[0],   # must echo the task binding EXACTLY
                    "evaluator_version": EVAL[1],
                }, sign_role="trial")
v1 = ch.event(5, r_ev["event_hash"], "verdict", "verdict_issued",
              k["key_id"], ts(4), {
                  "verdict_id": "fresh-trial-2-verdict-001",
                  "task_ref": envref(t_ev),
                  "submission_ref": envref(s_ev),
                  "receipt_ref": envref(r_ev),
                  "result": "PASS",
                  "evidence_refs": [stdout_ref, receipt_ref],
                  "reason_code": "trial-run-reproduced",
                  # first verdict: NO supersedes
              }, sign_role="trial", depends=dep)
# step 6: real re-judgment on the SAME submission — append, never edit
v2 = ch.event(6, v1["event_hash"], "verdict", "verdict_issued",
              k["key_id"], ts(5), {
                  "verdict_id": "fresh-trial-2-verdict-002",
                  "task_ref": envref(t_ev),
                  "submission_ref": envref(s_ev),
                  "receipt_ref": envref(r_ev),
                  "result": "UNDECIDED",
                  "evidence_refs": [],
                  "reason_code": "evaluator-revision-pending-recheck",
                  "supersedes": envref(v1),
              }, sign_role="trial")

out_dir = os.path.join(MY, "minimal_ledger")
os.makedirs(out_dir, exist_ok=True)
out = os.path.join(out_dir, "ledger.json")
with open(out, "w", encoding="utf-8", newline="\n") as f:
    json.dump({"ledger_id": LEDGER_ID, "events": ch.events}, f, ensure_ascii=False, indent=2)
    f.write("\n")
print("events:", len(ch.events))
print("trial key:", k["key_id"])
print("fingerprint:", k["fingerprint"])
print("cross_ledger_dep:", dep[0]["ledger_id"], dep[0]["event_hash"][:16] + "...")
print("wrote", out)
