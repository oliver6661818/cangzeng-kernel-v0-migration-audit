# audit/ — O2 adversarial audit of David's cleanroom Kernel v0

Status: **O2 EXECUTED** (2027-01-02) against
`david8881818/cangzeng-kernel-v0-cleanroom` tag `v0.1.1-cleanroom`
(commit `0b79ca4f...`), Go 1.22.5, sources read-only.

- Reproduced the basis: `go test ./...` ok; public vectors 28/28 (auditor's own
  re-run, conformance-out regenerated).
- Ran Oliver's frozen O1 pack (32 cases) through David's public CLI:
  **direction-agreement 31/32**; 6 neighbouring rejection-class observations
  (MINOR).
- The single direction mismatch OA-08 (payload-level unknown/non-ASCII keys)
  is recorded as **SPEC_AMBIGUITY** (SPEC bans unknown fields only at envelope
  top level; §4.2 forbids hard-judging an ambiguity) — minimal repro
  `E_PAYLOAD: unknown field "提交说明"`.
- **O3 six-event migration chain validates under David's verifier
  (valid=true)** — the §5.4 three-way comparison is complete.
- Conclusion (allowed phrasing): **未发现阻断问题** (no blocking issues found).

Files: `REPORT.md` (full report), `report.json` (machine-readable per-case
results), `runners/run_audit.py` (the runner; never modifies David's sources).

O4 status lives in `../external-trial/`. This audit does NOT prove ten-year
durability and does not close any row.
