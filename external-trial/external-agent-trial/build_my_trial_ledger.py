#!/usr/bin/env python3
"""build_my_trial_ledger.py — steps 4/5/6 of GETTING_STARTED.md (fresh-trial-agent).

Builds MY OWN trial ledger for the domain material ROW-2026-0469/T1-recompute:
task_defined -> submission_registered -> receipt_recorded -> verdict_issued
(PASS) -> verdict_issued (UNDECIDED, supersedes) — a re-judgment expressed by
APPENDING a supersedes verdict on the SAME submission, never by editing
history. The verdict carries a cross-ledger depends_on pinned to the genesis
event of the real foreign ledger oliver-migration-0222 (ledger_id + event_id +
event_hash, shape-checked only). All artifact refs are content-addressed to MY
staging submission bytes; the domain checker stays outside the core.
"""
import hashlib
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
AUDIT_ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
STAGING = os.path.join(HERE, "staging")
SEMANTICS = os.path.join(AUDIT_ROOT, "semantics")
sys.path.insert(0, SEMANTICS)
import make_cases  # noqa: E402
from make_cases import Chain  # noqa: E402

LEDGER_ID = "fresh-trial-agent-ledger-0469"
SEED = os.path.join(HERE, ".migration_keys", "my-ledger.seed")
EVALUATOR = ("eval.fresh-trial.row-2026-0469.t1", "v1")
CHECKER = "checker/proof_order_x_complete_automata.py"

make_cases.sk = lambda role, case_id: open(SEED, "rb").read()


def artf(relpath, root=None, scheme=None):
    base = root or STAGING
    b = open(os.path.join(base, relpath), "rb").read()
    return {"sha256": hashlib.sha256(b).hexdigest(),
            "media_type": "text/plain; charset=utf-8",
            "locator": (scheme or "fresh-trial://") + relpath.replace("\\", "/")}


def artb(name, data):
    dst = os.path.join(HERE, "artifacts", name)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if not os.path.exists(dst):
        open(dst, "wb").write(data)
    return {"sha256": hashlib.sha256(data).hexdigest(),
            "media_type": "text/plain; charset=utf-8",
            "locator": "fresh-trial://external-agent-trial/artifacts/" + name}


def ts(offset):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() + offset))


def main():
    ch = Chain("TRIAL-FRESH", LEDGER_ID)
    g = ch.genesis(role="trial", ts=ts(0))

    statement = artb("trial_statement.md",
        ("Trial task (fresh-trial-agent): register WO-035 / ROW-2026-0469/"
         "T1-recompute in my own trial ledger. Domain checker "
         "checker/proof_order_x_complete_automata.py stays outside the core; "
         "the core stores content-addressed artifacts and evaluator identity "
         "only. The submission was generated with tools/"
         "make_run_once_submission.py and gated with tools/"
         "submission_preflight.py (4/4 checks) inside my own staging git "
         "tree; poison injections were verified to be intercepted.\n").encode())
    predicate = artb("trial_predicate.md",
        ("Acceptance: submission artifacts hash-match the checker and stdout "
         "files used by the receipt; receipt exit_code is integer 0; receipt "
         "evaluator binding equals the task binding; a real re-judgment "
         "appends a supersedes verdict on the SAME submission; cross-ledger "
         "dependency pins ledger_id+event_id+event_hash.\n").encode())

    checker_ref = artf(CHECKER)
    row_ref = artf("rows/ROW-2026-0469.json")
    stdout_ref = artf("submissions/ROW-2026-0469/T1-recompute/stdout.txt")
    receipt_ref = artf("submissions/ROW-2026-0469/T1-recompute/receipt.json")

    mig = json.load(open(os.path.join(AUDIT_ROOT, "migration-row-2026-0222",
                                      "events", "ledger.json"), encoding="utf-8"))
    mig_g = mig["events"][0]
    dep = [{"ledger_id": mig["ledger_id"],
            "event_id": "evt:" + mig_g["event_hash"],
            "event_hash": mig_g["event_hash"]}]

    def ref(ev):
        return {"event_id": "evt:" + ev["event_hash"], "event_hash": ev["event_hash"]}

    t_ev = ch.event(2, g["event_hash"], "verdict", "task_defined",
                    ch.keys["trial"]["key_id"], ts(1), {
                        "task_id": "wo035-row-2026-0469-trial",
                        "statement": statement,
                        "inputs": [row_ref],
                        "predicate": predicate,
                        "evaluator_id": EVALUATOR[0],
                        "evaluator_version": EVALUATOR[1],
                        "resource_bounds": {"dfas_checked_total": 1054472},
                    }, sign_role="trial")
    s_ev = ch.event(3, t_ev["event_hash"], "verdict", "submission_registered",
                    ch.keys["trial"]["key_id"], ts(2), {
                        "submission_id": "fresh-trial-sub-001",
                        "task_ref": ref(t_ev),
                        "artifacts": [checker_ref],
                    }, sign_role="trial")
    r_ev = ch.event(4, s_ev["event_hash"], "verdict", "receipt_recorded",
                    ch.keys["trial"]["key_id"], ts(3), {
                        "receipt_id": "fresh-trial-receipt-001",
                        "task_ref": ref(t_ev),
                        "submission_ref": ref(s_ev),
                        "artifacts": [receipt_ref],
                        "exit_code": 0,
                        "raw_output": stdout_ref,
                        "environment_digest": "sha256:" + hashlib.sha256(
                            b"python 3.13.12 windows stdlib-only fresh-trial-agent host"
                        ).hexdigest(),
                        "evaluator_id": EVALUATOR[0],
                        "evaluator_version": EVALUATOR[1],
                    }, sign_role="trial")
    v1 = ch.event(5, r_ev["event_hash"], "verdict", "verdict_issued",
                  ch.keys["trial"]["key_id"], ts(4), {
                      "verdict_id": "fresh-trial-verdict-001",
                      "task_ref": ref(t_ev),
                      "submission_ref": ref(s_ev),
                      "receipt_ref": ref(r_ev),
                      "result": "PASS",
                      "evidence_refs": [stdout_ref, receipt_ref],
                      "reason_code": "trial-run-reproduced",
                  }, sign_role="trial", depends=dep)
    # real re-judgment on the SAME submission: append supersedes, never edit
    ch.event(6, v1["event_hash"], "verdict", "verdict_issued",
             ch.keys["trial"]["key_id"], ts(5), {
                 "verdict_id": "fresh-trial-verdict-002",
                 "task_ref": ref(t_ev),
                 "submission_ref": ref(s_ev),
                 "receipt_ref": ref(r_ev),
                 "result": "UNDECIDED",
                 "evidence_refs": [],
                 "reason_code": "evaluator-revision-pending-recheck",
                 "supersedes": ref(v1),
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
    return 0


if __name__ == "__main__":
    sys.exit(main())
