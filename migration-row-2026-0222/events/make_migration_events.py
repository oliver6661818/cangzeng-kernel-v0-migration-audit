#!/usr/bin/env python3
"""make_migration_events.py — build the Kernel v0 event log for the O3 replay of
the second real legacy ledger (ROW-2026-0222 / AS-13, PR #45 -> #55).

Fixed source anchor: cangzeng/agent-math-ledger@47649e0cd18c11bf2d870bfc4a99b390f4fb61f7
Frozen read-only snapshot: ../legacy_snapshot/ (source_index.json)

Event-chain semantics (task book §5.3):
  - one genesis key_rotated signed by Oliver's migration key (public key only
    committed; seeds derived, non-secret, see make_cases.py conventions);
  - ONE task_defined (task ids are immutable; the slot AS-13/A1-artifact is one
    task), binding evaluator identity of the MERGED checker (#55 version);
  - PR#45 formal rejection maps to a bare submission_registered with NO
    receipt and NO verdict: a formal rejection is not a mathematical FAIL and
    not an UNDECIDED verdict — it means "no valid receipt was ever produced".
    The submission path terminates naturally. UNMAPPED legacy detail goes to
    mapping.json, never into invented events;
  - PR#55 (the merged replacement submission) maps to a NEW
    submission_registered (never overwriting #45), receipt_recorded with the
    reproduced stdout artifact, and verdict_issued PASS. NO supersedes: there
    was no verdict re-judgment on the same submission; the PR-layer word
    "supersedes" in #55's title refers to PR mechanics, not kernel events;
  - no withdrawal events: the legacy ledger had none (mapping.json: N/A);
  - all timestamps are REAL migration times (UTC, generation time), signed by
    the migration key; no historical actor is impersonated;
  - legacy->v0 provenance lives in mapping.json; migration_declared is NOT
    used (that event kind is for schema versions, not row migrations).

Output: events/ledger.json  {"ledger_id", "events": [ ... ]}
"""
import hashlib
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "semantics"))
import make_cases  # noqa: E402
from make_cases import Chain, canonical, hex64, keyobj, _sign  # noqa: E402

LEDGER_ID = "oliver-migration-0222"
LEGACY_ANCHOR = "47649e0cd18c11bf2d870bfc4a99b390f4fb61f7"

# Migration key: REAL random seed, stored ONLY locally (.migration_keys/, git-
# ignored). Task book §5.3: submit public key and control proof only; the
# private seed never enters the repo. Ledger verification needs only the
# public key; only the seed holder can extend the chain.
SEED_PATH = os.path.join(ROOT, ".migration_keys", "mig-0222.seed")
_orig_sk = make_cases.sk


def _sk(role, case_id):
    if case_id == "MIG-0222" and role == "migration":
        os.makedirs(os.path.dirname(SEED_PATH), exist_ok=True)
        if not os.path.exists(SEED_PATH):
            with open(SEED_PATH, "wb") as f:
                f.write(os.urandom(32))
        with open(SEED_PATH, "rb") as f:
            return f.read()
    return _orig_sk(role, case_id)


make_cases.sk = _sk


def artf(relpath):
    """artifact ref for a real file under the repo root, content-addressed."""
    p = os.path.join(ROOT, relpath)
    b = open(p, "rb").read()
    return {
        "sha256": hashlib.sha256(b).hexdigest(),
        "media_type": "text/plain" if relpath.endswith((".md", ".txt", ".py", ".json")) else "application/octet-stream",
        "locator": "oliver-migration://" + relpath.replace("\\", "/"),
    }


def text_art(name, text):
    """write a small text artifact under events/artifacts and return its ref."""
    dst = os.path.join(HERE, "artifacts", name)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    b = text.encode("utf-8")
    open(dst, "wb").write(b)
    return {
        "sha256": hashlib.sha256(b).hexdigest(),
        "media_type": "text/plain; charset=utf-8",
        "locator": "oliver-migration://migration-row-2026-0222/events/artifacts/" + name,
    }


def ts_now(offset):
    t = time.gmtime(time.time() + offset)
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", t)


STATEMENT = """ROW-2026-0222 / AS-13 (proof-order corpus, volume G §8.7 item eight / §8.6 clause four).

Slot: A1-artifact. Object: independent static check of the P1 finite-window claim.
Under rule R1 with finite object sets and explicit subobject relations, the
semistability decision by the phase inequality phi(F) <= phi(E) uses at most
n^2 comparisons; over the declared finite window n = 1..24 the two independent
routes (explicit subobject lists and adjacency matrix) must agree, the worst
case must satisfy comparisons <= n^2, n^2 must be accepted and n^2+1 rejected,
massless objects and isomorphic duplicates must be refused, and the P2 global
chamber conclusion stays explicitly NOT_RUN (untouched).

Source anchor (legacy ledger): cangzeng/agent-math-ledger@47649e0cd18c11bf2d870bfc4a99b390f4fb61f7
rows/ROW-2026-0222.json -> object_registration.source_quote
"R -V 5 ... " anchor preserved byte-for-byte in legacy_snapshot/source_index.json.
"""

PREDICATE = """Acceptance predicate for ROW-2026-0222/A1-artifact (AS-13):

1. Deterministic stdlib-only checker (checker/static_p1_0222.py) reruns on a
   clean clone; exit code 0; last line RESULT: P1_STATIC_O_N2_BOUND_RECOMPUTED.
2. Declared finite window n = 1..24 inclusive; exact Fraction arithmetic
   (no floating point); explicit subobject relations <= n per object.
3. Two independent routes (explicit lists vs adjacency matrix) agree for every
   window value; worst-case quadratic comparisons 70 at n=24 <= 24^2;
   n^2 accepted and n^2+1 refused; massless and duplicate objects refused;
   phase-violation control detected.
4. Clause 4 anti-leakage: the P2 global chamber conclusion remains NOT_RUN /
   NOT_COMPUTED; nothing in this artifact may settle it.
5. Reproducibility: the recorded stdout must recompute from the committed
   checker bytes on any conforming host (LF-normalised stdout sha256 match).

Evaluator identity (bound in the task event): the checker itself is the
evaluator program, kept OUTSIDE the kernel core; the core stores only
content-addressed artifact references and the evaluator_id/version strings.
"""


def build():
    ch = Chain("MIG-0222", LEDGER_ID)
    ch.add_key("migration")  # role 'migration' -> key:migration-mig-0222

    g = ch.genesis(role="migration", ts=ts_now(0))
    ts1 = ts_now(1)
    ts2 = ts_now(2)
    ts3 = ts_now(3)
    ts4 = ts_now(4)

    statement_ref = text_art("as13_statement.md", STATEMENT)
    predicate_ref = text_art("as13_predicate.md", PREDICATE)
    legacy_row_ref = artf("migration-row-2026-0222/legacy_snapshot/rows/ROW-2026-0222.json")

    t_ev = ch.event(2, g["event_hash"], "verdict", "task_defined",
                    ch.keys["migration"]["key_id"], ts1, {
                        "task_id": "row-2026-0222-as13-A1",
                        "statement": statement_ref,
                        "inputs": [legacy_row_ref],
                        "predicate": predicate_ref,
                        "evaluator_id": "eval.static-p1-0222",
                        "evaluator_version": "v1-2026-12-23",
                        "resource_bounds": {"window_n_max": 24, "checker_stdlib_only": 1},
                    }, sign_role="migration")

    # PR#45: formal rejection -> bare submission, no receipt, no verdict
    s45 = ch.event(3, t_ev["event_hash"], "verdict", "submission_registered",
                   ch.keys["migration"]["key_id"], ts2, {
                       "submission_id": "sub-45-formal-rejected",
                       "task_ref": {"event_id": "evt:" + t_ev["event_hash"],
                                    "event_hash": t_ev["event_hash"]},
                       "artifacts": [
                           artf("migration-row-2026-0222/events/artifacts/pr45_checker_static_p1_0222.py"),
                           artf("migration-row-2026-0222/events/artifacts/pr45_proof_doc.md"),
                           artf("migration-row-2026-0222/events/artifacts/pr45_replay_result.json"),
                           artf("migration-row-2026-0222/events/artifacts/pr45_registrar_verdict.json"),
                       ],
                   }, sign_role="migration")

    # PR#55: merged replacement submission -> receipt + PASS verdict
    s55 = ch.event(4, s45["event_hash"], "verdict", "submission_registered",
                   ch.keys["migration"]["key_id"], ts3, {
                       "submission_id": "sub-55-merged",
                       "task_ref": {"event_id": "evt:" + t_ev["event_hash"],
                                    "event_hash": t_ev["event_hash"]},
                       "artifacts": [
                           artf("migration-row-2026-0222/events/artifacts/pr55_checker_static_p1_0222.py"),
                           artf("migration-row-2026-0222/events/artifacts/pr55_proof_doc.md"),
                       ],
                   }, sign_role="migration")

    r55 = ch.event(5, s55["event_hash"], "verdict", "receipt_recorded",
                   ch.keys["migration"]["key_id"], ts3, {
                       "receipt_id": "receipt-55-reproduced",
                       "task_ref": {"event_id": "evt:" + t_ev["event_hash"],
                                    "event_hash": t_ev["event_hash"]},
                       "submission_ref": {"event_id": "evt:" + s55["event_hash"],
                                          "event_hash": s55["event_hash"]},
                       "artifacts": [artf("migration-row-2026-0222/events/artifacts/pr55_checker_replay.json")],
                       "exit_code": 0,
                       "raw_output": artf("migration-row-2026-0222/events/artifacts/pr55_replay_stdout_lf.txt"),
                       "environment_digest": "sha256:" + hashlib.sha256(
                           "python 3.13.12 windows stdlib-only host oliver-2027-01-02".encode()).hexdigest(),
                       "evaluator_id": "eval.static-p1-0222",
                       "evaluator_version": "v1-2026-12-23",
                   }, sign_role="migration")

    v55 = ch.event(6, r55["event_hash"], "verdict", "verdict_issued",
                   ch.keys["migration"]["key_id"], ts4, {
                       "verdict_id": "verdict-55-pass",
                       "task_ref": {"event_id": "evt:" + t_ev["event_hash"],
                                    "event_hash": t_ev["event_hash"]},
                       "submission_ref": {"event_id": "evt:" + s55["event_hash"],
                                          "event_hash": s55["event_hash"]},
                       "receipt_ref": {"event_id": "evt:" + r55["event_hash"],
                                       "event_hash": r55["event_hash"]},
                       "result": "PASS",
                       "evidence_refs": [
                           artf("migration-row-2026-0222/events/artifacts/pr55_replay_stdout_lf.txt"),
                           artf("migration-row-2026-0222/events/artifacts/pr55_checker_replay.json"),
                       ],
                       "reason_code": "legacy-state-transition-SUSPENDED-to-VERIFIED-reproduced",
                   }, sign_role="migration")

    ledger = {"ledger_id": LEDGER_ID, "events": ch.events}
    path = os.path.join(HERE, "ledger.json")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(ledger, f, ensure_ascii=False, indent=2)
        f.write("\n")
    pub = ch.keys["migration"]["public_key"]
    fp = ch.keys["migration"]["fingerprint"]
    print("events:", len(ch.events))
    print("migration key:", ch.keys["migration"]["key_id"])
    print("public_key:", pub)
    print("fingerprint:", fp)
    print("wrote", path)
    return ledger


if __name__ == "__main__":
    build()
