# O4 — external access trial (minimal task package, WO-035 domain material)

Status: **document self-test COMPLETE** (report.json all_pass=true).
External access trial: attempt #1 (`external-agent-trial/`) completed but
needed information beyond the file five times — not graded complete. After the
documentation revision, **attempt #2 (`external-agent-trial-2/`, fresh
isolated subagent #2, 2027-01-02) completed all steps from the file alone
(its own answer: YES), zero validation errors, all 4 legs pass** — per task
book §6.3 this is graded **external access trial COMPLETE** (friction
F-001..F-006 are documentation-wording/environment items; final confirmation
rests with the registrar).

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
