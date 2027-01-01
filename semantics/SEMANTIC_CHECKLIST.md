# SEMANTIC_CHECKLIST — Oliver's independent Kernel v0 migration semantics (O1)

Status: **frozen expectation**, 2027-01-01. Written from `inputs/SPEC.md`
(commit `f2e488a2734bf5cd580d90875160d44af1bf1c24`, sha256
`cc775ef011c2f9450bde10693aa5bee69c8ab31b0b5e10df69751c1125091f7a`) and the
public `inputs/vectors.json` only. No cleanroom implementation was read before
this freeze (see `../CONTAMINATION.md`).

Pack: `semantics/expected_cases.json` — 32 cases (10 accept / 22 reject),
generated deterministically by `semantics/make_cases.py`, cross-checked by the
independent validator `semantics/check_cases.py` (self-check report:
`semantics/o1_selfcheck.json`, 0 mismatches). None of the cases copies a
public vector; overlaps in *semantic class* with P01–P22 are intentional and
attack the semantics from a different angle (stated per case below).

Ten semantic classes required by the task book map to cases as follows.

## Class 1 — event_hash over the canonical object without signature/event_hash

| case | direction | attack angle |
|---|---|---|
| OA-01 | accept | baseline: hash over U (no signature/event_hash), signature over the 32 raw bytes |
| OA-02 | reject `E_HASH` | hash taken over U **plus an empty `signature` key** — a verifier that hashes the transmitted object verbatim accepts it |
| OA-33 | reject `E_SCHEMA` | unknown top-level field `note` that hashes and signs consistently — extension smuggling via the envelope |

Spec basis: §3.1 (canonical JSON), §3.2 (envelope, no unknown fields), §3.3
(hash definition), §5 order 1/5.

## Class 2 — event_id ≡ "evt:" + event_hash

| case | direction | attack angle |
|---|---|---|
| OA-03 | reject `E_REF` | `submission_ref` where `event_id` names one event and `event_hash` names another — id-only OR hash-only matching must both fail |

Spec basis: §3.3 (derived id, never stored mutable), §4 shared payload rules
(`event_ref` shape), §6.

## Class 3 — Ed25519 signature over the 32 raw bytes, not 64 ASCII hex

| case | direction | attack angle |
|---|---|---|
| OA-01 | accept | control: signature over `bytes.fromhex(event_hash)` verifies |
| OA-04 | reject `E_SIGNATURE` | valid ed25519 signature over the 64 ASCII hex chars — a verifier feeding hex-string bytes instead of raw bytes accepts it |

Spec basis: §3.3 `signature = ed25519_sign(signer_key, raw_bytes(event_hash))`,
§5 order 6.

## Class 4 — canonical JSON: UTF-8 raw, key sort, no float/NaN/Infinity/dup keys

| case | direction | attack angle |
|---|---|---|
| OA-08 | accept | Chinese + ASCII payload keys, raw UTF-8 (ensure_ascii=False), code-point sort — insertion-order encoders recompute a different hash |
| OA-09 | reject `E_CANONICAL` | raw log JSON containing a `NaN` literal — permissive parsers (Python default) parse it, strict RFC 8259 must refuse |

Spec basis: §3.1 (all bullets), §5 order 1. (File-level BOM/CRLF/duplicate-key
poisons for *receipt artifacts* are exercised separately in O4 via
`tools/submission_preflight.py`, per the task-book supplement; they are not
kernel-log cases.)

## Class 5 — seq / prev_hash / append-only log consistency

| case | direction | attack angle |
|---|---|---|
| OA-10 | reject `E_SCHEMA` | `ledger_id` changes mid-log while hashes and chain links stay perfect |
| OA-11 | reject `E_CHAIN` | genesis `prev_hash` is 63 zeros + `a` |
| OA-12 | accept | timestamps descend (09→07→03→02→01) while seq stays 1..5 — order is defined by seq, never by timestamp |

Spec basis: §3.2 (seq starts at 1, +1 exactly; prev_hash rule; timestamps do
not define order), §5 orders 2–3.

## Class 6 — key rotation: signature authority follows key *state at event position*

| case | direction | attack angle |
|---|---|---|
| OA-06 | reject `E_SIGNATURE` | retired genesis key keeps signing pipeline events after a valid rotation (cryptographically valid, wrong key state) |
| OA-13 | accept | A→B rotation; post-rotation events verify only against B |
| OA-15 | reject `E_DUPLICATE` | rotation installs fresh key material under an **already-registered** key_id |
| OA-16 | reject `E_KEY` | second rotation's `previous_key_id` names retired A instead of active B |

Spec basis: §4.6 (genesis exception; `previous_key_id` = current active key;
new_key_proof signed by the new key), §5 order 6/7.

## Class 7 — cross-ledger depends_on: pin ledger_id + event_id + event_hash

| case | direction | attack angle |
|---|---|---|
| OA-18 | reject `E_SCHEMA` | reference entry drops `ledger_id` ("some ledger somewhere") |
| OA-19 | reject `E_REF` | `ledger_id: "*"` wildcard with a self-consistent id/hash pair — "latest"-style references are forbidden |
| OA-20 | accept | well-formed foreign-ledger reference; validator checks shape only, MUST NOT fetch remote state |
| OA-21 | reject `E_REF` | reference names the *current* ledger but the target hash does not exist earlier (forward/dangling self-reference) |

Spec basis: §6 (single reference shape; no global order; explicit hashes only),
§5 order 8. P09/P10 test "latest" and hash mismatch; OA-18/19/21 attack the
remaining holes (missing pin, wildcard ledger, dangling self-reference).

## Class 8 — supersedes = real re-judgment only; revocation is append-only

| case | direction | attack angle |
|---|---|---|
| OA-17 | accept | verdict revoked → fresh submission/receipt/verdict on the SAME task (re-judgment via new submission; supersedes deliberately absent; task_id NOT re-registered) |
| OA-22 | accept | three-verdict chain v1→v2→v3 with the shared receipt revoked — state must show no active verdict for the submission while ALL events remain in the log |
| OA-23 | reject `E_VERDICT` | second verdict on the same submission **without** supersedes (parallel-verdict fork; P19 covers the wrong-target variant, not this one) |
| OA-24 | reject `E_VERDICT` | new submission's verdict claims `supersedes` over another submission's verdict — a plain re-submission masquerading as re-judgment |
| OA-29 | reject `E_VERDICT` | FAIL verdict with empty `evidence_refs` (P07 covers PASS only) |
| OA-30 | reject `E_REVOKE` | the same target revoked twice |
| OA-31 | reject `E_REF` | receipt referencing a submission revoked earlier in the log |
| OA-34 | accept | UNDECIDED verdict with empty evidence — the honest third outcome |
| OA-35 | accept | revoking a superseded (non-latest) verdict leaves the effective verdict unchanged |

Spec basis: §4.4 (first verdict omits supersedes; later ones supersede the
latest; PASS/FAIL need evidence; effective verdict rules), §4.5 (revoke once;
append-only), §5 order 7.

## Class 9 — legacy migration must not masquerade as `migration_declared`

| case | direction | attack angle |
|---|---|---|
| OA-25 | reject `E_SCHEMA` | legal v0→v1 `migration_declared` followed by an actual schema-v1 event — the declaration is a marker; v0 validation still requires v0 for every validated record |

Spec basis: §4.7 (from/to schema shapes; MUST differ; v0 never rewrites and
never upgrades), §8 (versioning). The legacy-row→v0 mapping belongs in
`migration-row-2026-0222/mapping.json`, not in a migration event.

## Class 10 — acceptance predicate stays outside the core; evaluator identity binding

| case | direction | attack angle |
|---|---|---|
| OA-26 | reject `E_PAYLOAD` | receipt `raw_output` is inline text instead of a content-addressed artifact ref |
| OA-27 | accept | receipt echoes the task's `evaluator_id`/`evaluator_version` verbatim; kernel never executes the evaluator |
| OA-28 | reject `E_PAYLOAD` | receipt silently upgrades `evaluator_version` vs. the task binding |
| OA-32 | reject `E_PAYLOAD` | `resource_bounds` = `{}` (must be non-empty) |

Spec basis: §4.1/§4.3 (binding; artifact-ref raw_output; non-empty
resource_bounds), §10 layer map (evaluator programs are referenced, never
interpreted).

## Deliberately not judged here (SPEC_AMBIGUITY register)

- Empty `artifacts` list on `receipt_recorded` — §4.3 requires the field but
  does not say non-empty (unlike §4.2). Any auditor verdict on this is
  SPEC_AMBIGUITY, not an implementation defect.
- Timestamps in the far future / far past — v0 defines no bounds; rejecting on
  clock sanity is an over-constraint beyond spec.
- `depends_on` to a foreign ledger whose `event_id`/`event_hash` pair is
  well-formed but unknown — v0 says shape-only; a validator that resolves
  remote state is out of scope (positive form covered by OA-20).

## Reproduce

```bash
python3 semantics/make_cases.py                 # regenerate (deterministic)
python3 semantics/check_cases.py semantics/expected_cases.json --out semantics/o1_selfcheck.json
```

`check_cases.py` is Oliver's own validator (embedded RFC 8032 ed25519 fallback
+ optional cryptography). It is the O1 self-consistency gate and the O3/O4
cross-check replay engine; it never substitutes for the implementation under
audit in O2.
