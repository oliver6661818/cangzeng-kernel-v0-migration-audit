#!/usr/bin/env python3
"""replay.py — replay the O3 migration event log through Oliver's independent
validator (semantics/check_cases.py LogValidator), compare the resulting state
against the legacy ledger's final semantics, and write replay_report.json.

Usage:
  python3 migration-row-2026-0222/replay.py --check [--out replay_report.json]
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(ROOT, "semantics"))
from check_cases import LogValidator  # noqa: E402

LEDGER_PATH = os.path.join(HERE, "events", "ledger.json")
MAPPING_PATH = os.path.join(HERE, "mapping.json")

EXPECTED = {
    "ledger_id": "oliver-migration-0222",
    "events": 6,
    "active_key_id": "key:migration-mig-0222",
    "task_ids": ["row-2026-0222-as13-A1"],
    "submission_ids": ["sub-45-formal-rejected", "sub-55-merged"],
    "receipt_ids": ["receipt-55-reproduced"],
    "verdict_ids": ["verdict-55-pass"],
    "active_verdicts": {"sub-55-merged": {"verdict_id": "verdict-55-pass",
                                          "result": "PASS"}},
    "revoked_event_hashes": [],
    "migrations": [],
}


def main():
    if "--check" not in sys.argv:
        print("usage: replay.py --check [--out replay_report.json]")
        return 2
    out_path = None
    if "--out" in sys.argv:
        i = sys.argv.index("--out")
        out_path = sys.argv[i + 1]

    ledger = json.load(open(LEDGER_PATH, encoding="utf-8"))
    mapping = json.load(open(MAPPING_PATH, encoding="utf-8"))

    v = LogValidator(ledger["ledger_id"])
    errs, state = v.validate(ledger["events"])
    err_list = [{"class": k, "detail": m} for k, m in errs]

    state_matches = {}
    for k, want in EXPECTED.items():
        got = state.get(k)
        if k == "active_verdicts":
            got_norm = {sid: {"verdict_id": av.get("verdict_id"), "result": av.get("result")}
                        for sid, av in (got or {}).items()}
            state_matches[k] = got_norm == want
        elif isinstance(want, list):
            state_matches[k] = (got == want) or (sorted(got or []) == sorted(want))
        else:
            state_matches[k] = got == want

    legacy_checks = {
        "formal_rejection_not_translated_to_FAIL":
            "sub-45-formal-rejected" in (state.get("submission_ids") or [])
            and "verdict-45" not in (state.get("verdict_ids") or []),
        "replacement_submission_does_not_overwrite_first":
            state.get("submission_ids") == EXPECTED["submission_ids"],
        "no_supersedes_event_in_log": not any(
            e["kind"] == "verdict_issued" and "supersedes" in e["payload"]
            for e in ledger["events"]),
        "no_withdrawal_events_invented": not any(e["kind"] == "revoked"
                                                 for e in ledger["events"]),
        "final_state_matches_legacy_VERIFIED":
            state_matches["active_verdicts"]
            and (state.get("active_verdicts") or {}).get("sub-55-merged", {}).get("result") == "PASS",
        "stdout_sha256_reproduced_from_row_card":
            mapping["legacy_events"][1]["checker_replay"]["stdout_sha256_reproduced"]
            == mapping["legacy_events"][1]["stdout_sha256_row_card"],
        "pr45_verdict_reproduced_from_pr_tree":
            mapping["legacy_events"][0]["checker_replay"]["reproduced_registrar_verdict"],
    }

    report = {
        "replay_of": "ROW-2026-0222 / AS-13 migration (PR #45 -> #55)",
        "source_anchor": mapping["source"]["anchor_commit"],
        "validator": "semantics/check_cases.py LogValidator (independent O1 engine)",
        "validation_errors": err_list,
        "accepted": not err_list,
        "state": state,
        "expected_state_matches": state_matches,
        "legacy_semantic_checks": legacy_checks,
        "all_checks_pass": (not err_list) and all(state_matches.values())
                           and all(legacy_checks.values()),
        "migration_key_public_only": {
            "key_id": mapping["migration_actor"]["kernel_key_id"],
            "fingerprint": mapping["migration_actor"]["fingerprint"],
            "note": "seed is local-only (.migration_keys/, git-ignored)"
        },
        "unmapped_fields_count": len(mapping.get("unmapped_fields", [])),
    }
    text = json.dumps(report, ensure_ascii=False, indent=2)
    print(text)
    if out_path:
        with open(out_path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text + "\n")
    return 0 if report["all_checks_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
