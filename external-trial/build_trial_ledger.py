#!/usr/bin/env python3
"""build_trial_ledger.py — Oliver's OWN minimal trial ledger for O4 (external
access trial), domain material = WO-035 / ROW-2026-0469/T1-recompute.

Discipline (task book §6.1):
  - ledger_id, keys and events belong to Oliver; NOTHING is written to the
    main ledger; no row/credit/board/history is touched;
  - the domain checker stays OUTSIDE the core: events carry only
    content-addressed artifact refs plus evaluator_id/version;
  - a real re-judgment is expressed by APPENDING a supersedes verdict, never
    by editing an old event (task book §6.2 last step);
  - cross-ledger dependency is an explicit pinned reference to another real
    Oliver ledger (oliver-migration-0222), shape-checked only.

Trial key: REAL random seed, local-only (.migration_keys/trial-0469.seed,
git-ignored); the log is verifiable with the public key alone.

Output: minimal_ledger/ledger.json
"""
import hashlib
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(ROOT, "semantics"))
import make_cases  # noqa: E402
from make_cases import Chain, hex64  # noqa: E402

LEDGER_ID = "oliver-external-trial-0469"
MIG_LEDGER = os.path.join(ROOT, "migration-row-2026-0222", "events", "ledger.json")
TRIAL_SEED = os.path.join(ROOT, ".migration_keys", "trial-0469.seed")

_orig_sk = make_cases.sk


def _sk(role, case_id):
    if case_id == "TRIAL-0469" and role == "trial":
        os.makedirs(os.path.dirname(TRIAL_SEED), exist_ok=True)
        if not os.path.exists(TRIAL_SEED):
            with open(TRIAL_SEED, "wb") as f:
                f.write(os.urandom(32))
        with open(TRIAL_SEED, "rb") as f:
            return f.read()
    return _orig_sk(role, case_id)


make_cases.sk = _sk


def artf(relpath):
    p = os.path.join(ROOT, relpath)
    b = open(p, "rb").read()
    return {"sha256": hashlib.sha256(b).hexdigest(),
            "media_type": "text/plain",
            "locator": "oliver-trial://" + relpath.replace("\\", "/")}


def artb(name, data):
    dst = os.path.join(HERE, "artifacts", name)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    open(dst, "wb").write(data)
    return {"sha256": hashlib.sha256(data).hexdigest(),
            "media_type": "text/plain; charset=utf-8",
            "locator": "oliver-trial://external-trial/artifacts/" + name}


def ts(offset):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() + offset))


def build():
    ch = Chain("TRIAL-0469", LEDGER_ID)
    g = ch.genesis(role="trial", ts=ts(0))

    statement = artb("trial_statement.md",
        ("Trial task: reproduce WO-035 / ROW-2026-0469/T1-recompute inside "
         "Oliver's own trial ledger. Domain checker "
         "checker/proof_order_x_complete_automata.py stays outside the core; "
         "the core stores content-addressed artifacts and evaluator identity "
         "only. Source: cangzeng/agent-math-ledger main; the receipt was "
         "generated with tools/make_run_once_submission.py (#320) and gated "
         "with tools/submission_preflight.py; four poison classes were "
         "injected and intercepted.\n").encode())
    predicate = artb("trial_predicate.md",
        ("Acceptance: submission artifacts hash-match the checker and stdout "
         "files used by the trial receipt; receipt exit_code is an integer 0; "
         "receipt evaluator binding equals the task binding; a real "
         "re-judgment appends a supersedes verdict on the SAME submission "
         "instead of editing history; cross-ledger dependency pins "
         "ledger_id+event_id+event_hash.\n").encode())

    checker_ref = artf("external-trial/trial-checkout/agent-math-ledger-58c1cfc51a5f7ea9e408cb04d802e09933961969/checker/proof_order_x_complete_automata.py")
    row_ref = artf("external-trial/trial-checkout/agent-math-ledger-58c1cfc51a5f7ea9e408cb04d802e09933961969/rows/ROW-2026-0469.json")
    stdout_ref = artf("external-trial/trial-checkout/agent-math-ledger-58c1cfc51a5f7ea9e408cb04d802e09933961969/submissions/ROW-2026-0469/T1-recompute/stdout.txt")
    receipt_ref = artf("external-trial/trial-checkout/agent-math-ledger-58c1cfc51a5f7ea9e408cb04d802e09933961969/submissions/ROW-2026-0469/T1-recompute/receipt.json")
    poison_ref = artf("external-trial/poison_results.json")

    # cross-ledger dependency: explicit pinned reference to the migration ledger's genesis event
    mig = json.load(open(MIG_LEDGER, encoding="utf-8"))
    mig_g = mig["events"][0]
    dep = [{"ledger_id": mig["ledger_id"],
            "event_id": "evt:" + mig_g["event_hash"],
            "event_hash": mig_g["event_hash"]}]

    t_ev = ch.event(2, g["event_hash"], "verdict", "task_defined",
                    ch.keys["trial"]["key_id"], ts(1), {
                        "task_id": "wo035-row-2026-0469-trial",
                        "statement": statement,
                        "inputs": [row_ref],
                        "predicate": predicate,
                        "evaluator_id": "eval.proof-order-x-complete-automata",
                        "evaluator_version": "v1",
                        "resource_bounds": {"dfas_checked_total": 1054472},
                    }, sign_role="trial")
    s_ev = ch.event(3, t_ev["event_hash"], "verdict", "submission_registered",
                    ch.keys["trial"]["key_id"], ts(2), {
                        "submission_id": "trial-sub-001",
                        "task_ref": {"event_id": "evt:" + t_ev["event_hash"],
                                     "event_hash": t_ev["event_hash"]},
                        "artifacts": [checker_ref, poison_ref],
                    }, sign_role="trial")
    r_ev = ch.event(4, s_ev["event_hash"], "verdict", "receipt_recorded",
                    ch.keys["trial"]["key_id"], ts(3), {
                        "receipt_id": "trial-receipt-001",
                        "task_ref": {"event_id": "evt:" + t_ev["event_hash"],
                                     "event_hash": t_ev["event_hash"]},
                        "submission_ref": {"event_id": "evt:" + s_ev["event_hash"],
                                           "event_hash": s_ev["event_hash"]},
                        "artifacts": [receipt_ref],
                        "exit_code": 0,
                        "raw_output": stdout_ref,
                        "environment_digest": "sha256:" + hashlib.sha256(
                            b"python 3.13.12 windows stdlib-only oliver trial host").hexdigest(),
                        "evaluator_id": "eval.proof-order-x-complete-automata",
                        "evaluator_version": "v1",
                    }, sign_role="trial")
    v1 = ch.event(5, r_ev["event_hash"], "verdict", "verdict_issued",
                  ch.keys["trial"]["key_id"], ts(4), {
                      "verdict_id": "trial-verdict-001",
                      "task_ref": {"event_id": "evt:" + t_ev["event_hash"],
                                   "event_hash": t_ev["event_hash"]},
                      "submission_ref": {"event_id": "evt:" + s_ev["event_hash"],
                                         "event_hash": s_ev["event_hash"]},
                      "receipt_ref": {"event_id": "evt:" + r_ev["event_hash"],
                                      "event_hash": r_ev["event_hash"]},
                      "result": "PASS",
                      "evidence_refs": [stdout_ref, receipt_ref],
                      "reason_code": "trial-run-reproduced",
                  }, sign_role="trial", depends=dep)
    # REAL re-judgment on the SAME submission: append supersedes, never edit
    v2 = ch.event(6, v1["event_hash"], "verdict", "verdict_issued",
                  ch.keys["trial"]["key_id"], ts(5), {
                      "verdict_id": "trial-verdict-002",
                      "task_ref": {"event_id": "evt:" + t_ev["event_hash"],
                                   "event_hash": t_ev["event_hash"]},
                      "submission_ref": {"event_id": "evt:" + s_ev["event_hash"],
                                         "event_hash": s_ev["event_hash"]},
                      "receipt_ref": {"event_id": "evt:" + r_ev["event_hash"],
                                      "event_hash": r_ev["event_hash"]},
                      "result": "UNDECIDED",
                      "evidence_refs": [],
                      "reason_code": "evaluator-revision-pending-recheck",
                      "supersedes": {"event_id": "evt:" + v1["event_hash"],
                                     "event_hash": v1["event_hash"]},
                  }, sign_role="trial")

    ledger = {"ledger_id": LEDGER_ID, "events": ch.events}
    path = os.path.join(HERE, "minimal_ledger", "ledger.json")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(ledger, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print("events:", len(ch.events))
    print("trial key:", ch.keys["trial"]["key_id"])
    print("fingerprint:", ch.keys["trial"]["fingerprint"])
    print("wrote", path)


if __name__ == "__main__":
    build()
