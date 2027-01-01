# cangzeng-kernel-v0-migration-audit

Oliver's independent audit workspace for **CANGZENG Kernel v0** — task book:
"Kernel v0 对抗审计、第二旧账重放与外部接入试验" (2027-01-01).

One-line division of labor: David builds the cleanroom Kernel v0; Oliver
proves it survives different authors, different legacy ledgers, and new
participants. This repo holds Oliver's side only.

## Status

- **O1 (independent migration semantics + adversarial cases): frozen.**
  `semantics/expected_cases.json` — 32 cases (10 accept / 22 reject), built
  and cross-checked WITHOUT reading any cleanroom implementation
  (see `CONTAMINATION.md` and `semantics/SEMANTIC_CHECKLIST.md`).
- O2 (adversarial audit of David's v0.1.0-cleanroom): **not started** —
  gated on David's frozen tag + public commit hash + run instructions.
- O3 (second legacy ledger replay, #45→#55 / ROW-2026-0222): **not started**;
  fixed source anchor `cangzeng/agent-math-ledger@47649e0cd18c11bf2d870bfc4a99b390f4fb61f7`.
- O4 (external access trial via the #320 tools): **not started**.

## Fixed inputs

`inputs/` holds byte-exact copies of the normative inputs; hashes are pinned
in `INPUT_MANIFEST.json` and re-verified below. Stop condition: any mismatch
aborts the audit.

```bash
sha256sum inputs/SPEC.md inputs/vectors.json
# inputs/SPEC.md     cc775ef011c2f9450bde10693aa5bee69c8ab31b0b5e10df69751c1125091f7a
# inputs/vectors.json e4629091b483135f6cb2ee28c19c127fde7ef43d3ad3904e70a5a1f9a56c9877
```

## O1 — independent semantic expectation pack

```bash
# regenerate deterministically (seeds: sha256("seed|<case_id>|<role>"))
python3 semantics/make_cases.py

# independent validation pass (Oliver's own SPEC §5 validator)
python3 semantics/check_cases.py semantics/expected_cases.json --out semantics/o1_selfcheck.json
# current result: 32/32 consistent, 0 mismatches (semantics/o1_selfcheck.json)
```

What is in the pack: 32 NEW cases (none copied from the 6 golden + 22 poison
public vectors) covering the ten semantic classes the task book requires —
canonical hashing basis, event_id derivation, raw-32-byte signatures, strict
canonical JSON, seq/prev_hash/append-only log, key-state signature authority,
pinned cross-ledger references, supersedes-vs-resubmission and append-only
revocation, legacy-migration honesty, evaluator-out-of-core binding. Each case
carries its spec basis and rationale in `semantics/SEMANTIC_CHECKLIST.md`.

`semantics/check_cases.py` is Oliver's own validator (SPEC §5 order; strict
RFC 8259 JSON; ed25519 via cryptography with an embedded RFC 8032 fallback).
It is the O1 self-consistency gate and the O3/O4 cross-check engine. It is
never a substitute for the implementation under audit.

## O1 freeze statement

**O1 预期冻结 (2027-01-01).** The pack in `semantics/expected_cases.json` and
the case rationales in `semantics/SEMANTIC_CHECKLIST.md` are frozen as of the
freeze commit recorded in the release notes. Any later change must be an
append-only amendment with explicit rationale; silently editing expectations
to fit an implementation is forbidden (task book §3.3).

## Layout

```
INPUT_MANIFEST.json       pinned normative inputs + expected hashes
CONTAMINATION.md          what Oliver read before the O1 freeze (honest list)
README.md                 this file
inputs/                   byte-exact SPEC.md + vectors.json copies
semantics/
  SEMANTIC_CHECKLIST.md   ten semantic classes -> case map + rationales
  make_cases.py           deterministic case generator (ed25519 self-contained)
  expected_cases.json     the frozen O1 pack (32 cases)
  check_cases.py          Oliver's independent SPEC §5 validator
  o1_selfcheck.json       last self-check report (0 mismatches at freeze)
audit/                    O2 (empty until David's frozen tag lands)
migration-row-2026-0222/  O3 (empty until the O3 kick-off snapshot)
external-trial/           O4 (empty until the trial starts)
```

## Boundary (what this repo does NOT claim)

- No claim that Kernel v0 is correct, durable, or adopted; O1 only freezes
  what *Oliver independently expects* the semantics to be.
- No write access to the main ledger is used or needed; nothing here touches
  rows, credit, five boards, or historical attribution.
- No private keys are committed; all signing seeds are derived, non-secret,
  and disclosed in `make_cases.py` by design.
