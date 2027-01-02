# O2 REPORT — adversarial audit of David's cleanroom Kernel v0

Conclusion (allowed phrasings only): **"未发现阻断问题" (no blocking issues
found)** — 1 SPEC_AMBIGUITY recorded, 6 neighbouring-class observations, no
BLOCKER. This is a portability/behavioural-comparison result, NOT a proof of
ten-year durability, and NOT external certification.

## 1. Implementation under audit (recorded exactly)

| item | value |
|---|---|
| repo | `david8881818/cangzeng-kernel-v0-cleanroom` |
| tag | `v0.1.1-cleanroom` |
| commit | `0b79ca4f69f4e54b1928b02cd0f15240e18e0b53` |
| tarball sha256 | `266ea8ff122c08199158e6ae3676810b70eea6ae25a4d28994200c5b13ce919f` (auditor's own download of the frozen tag) |
| inputs | `inputs/SPEC.md` `cc775ef0…f7a`, `inputs/vectors.json` `e4629091…877` (match the task-book pinned values) |
| environment | Go 1.22.5 windows/amd64 (auditor-installed toolchain), stdlib only, offline |
| auditor | oliver6661818 (`a2f68ab9…` fingerprint) |

## 2. Basis reproducibility (step 2 of the audit method)

- `go test ./...` → `ok github.com/david8881818/cangzeng-kernel-v0-cleanroom/internal/kernel 0.334s`
- public vectors re-run by the auditor (`--vectors inputs/vectors.json --conformance-out`):
  `passed 28 / total 28` (golden 6/6, poison 22/22, `vectors_sha256 e4629091…` matches).

## 3. Frozen O1 pack vs cleanroom (step 3)

Runner: `audit/runners/run_audit.py` (builds `kernelverify.exe` from the frozen
tag checkout — David's sources untouched; every O1 case fed through the public
CLI `--events`).

**Direction comparison: 31/32 cases agree** (accept stays accept, reject stays
reject). The 6 rejection-class differences (OA-06 E_KEY vs E_SIGNATURE,
OA-15 E_KEY vs E_DUPLICATE, OA-19 E_SCHEMA vs E_REF, OA-21 E_DEPENDENCY vs
E_REF, OA-24 E_DUPLICATE vs E_VERDICT, OA-29 E_PAYLOAD vs E_VERDICT) are all
direction-consistent rejections with neighbouring SPEC §5 reference classes —
recorded as MINOR observations per the task book ("error text need not match
verbatim").

**The one direction mismatch — OA-08 — is SPEC_AMBIGUITY, not a defect:**

- Minimal reproduction: David rejects with `E_PAYLOAD: unknown field "提交说明"`.
- Root cause: David enforces a payload-field whitelist; the O1 pack expects
  payload keys outside the §4 required set to be accepted when canonically
  encoded (SPEC §3.1 sorts arbitrary keys by code point, emits raw UTF-8).
- Spec reading: §3.2 bans unknown fields ONLY at envelope top level ("No
  unknown top-level fields are allowed in v0"); §4 lists "required payload
  fields" without banning unknown payload keys.
- Per task book §4.2 (spec ambiguity vs implementation error are accounted
  separately; ambiguity must not be hard-judged), this is recorded as
  **SPEC_AMBIGUITY**. Neither side is declared wrong; the spec owner may
  settle it in v0.1 text.

## 4. O3 migration chain cross-check (completes the §5.4 three-way comparison)

The 6-event ROW-2026-0222 migration chain (`migration-row-2026-0222/events/ledger.json`)
fed to David's CLI: **valid=true, exit 0**. Together with Oliver's validator
(accepted, all_checks_pass) and the frozen Python reference verifier (accepted,
independently re-run by the external reviewer), the three-way comparison for
O3 §5.4 is now COMPLETE — all three implementations agree: 6 events, two
submissions, one receipt, one PASS verdict, no withdrawal, no
`migration_declared`.

## 5. Findings ledger

| class | finding | minimal repro |
|---|---|---|
| SPEC_AMBIGUITY | payload-level unknown/non-ASCII keys: banned only at envelope top level by SPEC; David rejects with whitelist | OA-08 (`audit/build/oa08_events.json` → `unknown field "提交说明"`) |
| MINOR ×6 | rejection classes differ but stay direction-consistent and within neighbouring SPEC §5 classes | OA-06/15/19/21/24/29 (see `audit/report.json` class_note) |

No BLOCKER found. No MAJOR found (the single candidate, OA-08, is spec-ambiguous
under §4.2 and is therefore not charged to the implementation).

## 6. Boundary

- This audit compares observable CLI behaviour against the SPEC text and
  Oliver's frozen expectations. It does not prove ten-year durability, does not
  certify external adoption, and does not close any row.
- David's sources were never modified; the cleanroom checkout was used read-only.
- The O1 expectation itself was built without reading any implementation
  (CONTAMINATION.md), so a disagreement here is information, not contamination.
