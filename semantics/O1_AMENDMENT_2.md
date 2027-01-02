# O1 pack amendment 2 (2027-01-02) — validator tool fixes 2/3, expectations unchanged

Append-only amendment per FREEZE.md / task book §3.3. Supersedes nothing;
amendment 1 stands.

## Tool fixes found by the O3/O4 work (see external-trial/friction_log.md F-003)

- (amendment 1, already recorded) `receipt_ids` state bookkeeping.
- (this amendment) state id summary filtered ids with
  `startswith("sub"/"receipt"/"verdict")`, dropping legitimately-prefixed ids
  such as `trial-sub-001`; replaced by a typed registration table.
- (this amendment) `depends_on` shape check now uses the three-key cross-ledger
  rule of SPEC §6 (it initially reused the two-key `event_ref` rule during pack
  construction; caught by O1's own cases OA-19/20/21).

## What did NOT change

- `semantics/expected_cases.json` — sha256
  `5d38f08cb7cd900b89519dbc4056995a70e4ceac91d5fd8b1316195a2ab5f42e`,
  byte-identical to the freeze tree (`o1-freeze` tag). Zero frozen
  expectations were touched by any of the three tool fixes.

## Current tool hashes

| file | sha256 |
|---|---|
| semantics/check_cases.py | recorded in the repository (see the git blob; final version includes all three fixes) |
| semantics/expected_cases.json (unchanged) | `5d38f08cb7cd900b89519dbc4056995a70e4ceac91d5fd8b1316195a2ab5f42e` |

## Post-fix verification (all green)

- O1 pack self-check: 32/32 cases consistent, 0 mismatches.
- O3 migration replay: accepted, `all_checks_pass: true`.
- O4 trial ledger: 0 validation errors; supersedes effective;
  cross-ledger `depends_on` pinned.
