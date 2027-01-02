# O1 pack amendment 1 (2027-01-02) — validator tool bug fix, expectations unchanged

Append-only amendment per FREEZE.md / task book §3.3.

## What changed

- `semantics/check_cases.py` was fixed: the receipt branch of `LogValidator`
  never wrote `state["receipt_ids"]` back into the state summary (the O1
  self-check compares expect/expect_error only, so the bug did not surface
  there; the O3 replay's state comparison exposed it).

## What did NOT change

- `semantics/expected_cases.json` — sha256 `5d38f08cb7cd900b89519dbc4056995a70e4ceac91d5fd8b1316195a2ab5f42e`,
  byte-identical to the freeze tree (`o1-freeze` tag). No frozen expectation
  was touched.
- `semantics/o1_selfcheck.json` — regenerated, content unchanged (same 32/32,
  0 mismatches), sha256 identical to the freeze tree.
- `semantics/make_cases.py`, `semantics/SEMANTIC_CHECKLIST.md` — unchanged.

## New tool hashes

| file | sha256 |
|---|---|
| semantics/check_cases.py | `802640fd14916329c50e50ad77b8ab73a0de8cdd81883cedaa1c67206e0edc2f` |
| semantics/expected_cases.json (unchanged) | `5d38f08cb7cd900b89519dbc4056995a70e4ceac91d5fd8b1316195a2ab5f42e` |

## Why this is a tool fix, not an expectation change

The bug affected only the state-summary bookkeeping (`receipt_ids`), which is
used by the O3 replay's state comparison. Both the O1 self-check (32/32,
0 mismatches) and the O3 replay pass after the fix; neither required touching
a frozen expectation.
