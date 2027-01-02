# O4 — external access trial (minimal task package, WO-035 domain material)

Status: **document self-test COMPLETE** (report.json all_pass=true).
External access trial attempt #1 (fresh isolated subagent, 2027-01-02) is in
`external-agent-trial/`: every step completed, 0 validation errors on its own
ledger, BUT the participant needed information beyond GETTING_STARTED.md five
times (F1/F3/F4/F5/F6) — so per task book §6.3 the trial is NOT yet graded
"external access trial complete". The documented blockers are fixed
(GETTING_STARTED.md revised; new semantics/check_vectors.py; check_cases.py
P22 cross-check bug fixed); a second fresh run after the revision decides the
grading.

- `GETTING_STARTED.md` — the eight-step path for a fresh participant
- `make_run_once_submission.py` + `submission_preflight.py` — merged #320 tools
- `trial-checkout/` (local, git-ignored) — main-ledger checkout used for the
  one-command submission + preflight + four-poison experiment
- `poison_results.json` / `poison3_result.json` — poison interception evidence
- `build_trial_ledger.py` + `minimal_ledger/ledger.json` — Oliver-owned trial
  ledger (kernel events, public key only, supersedes re-judgment, pinned
  cross-ledger depends_on)
- `run_trial.py --self-test` — idempotent 4-leg self-check
- `friction_log.md` — every snag, honestly recorded (F-001..F-007)
