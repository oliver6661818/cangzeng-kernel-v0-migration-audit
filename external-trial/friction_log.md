# friction_log.md — every snag hit while following the public material (O4 trial)

Rule (task book §6.3): every blocker goes here verbatim — missing files,
non-runnable commands, insufficient field examples, spec ambiguity. A friction
entry is a finding about the material, not an excuse.

## F-001 · preflight anchors fail on a shallow clone

- Step: `tools/submission_preflight.py --root .` right after setting up a
  shallow checkout (`tarball + git fetch --depth=1 origin <main sha>`).
- Symptom: 12 `anchor commit ... does not resolve to a commit` errors; 3/4
  checks passed; RESULT: PREFLIGHT FAIL (anchors).
- Cause: `anchor_resolve_check.py` needs the full history; depth=1 has only
  HEAD.
- Workaround: `git fetch --unshallow origin` → 4/4 PREFLIGHT OK.
- Suggestion for the material: GETTING_STARTED-style docs should say "full
  clone required" up front; a `--shallow-ok` mode that skips unresolved legacy
  anchors with an explicit warning would help low-bandwidth participants.
- Severity: MINOR (documented workaround exists).

## F-002 · poison-class injection is itself error-prone

- Step: injecting poison 3 ("stdout.txt edited but stdout_sha256 not
  updated"). First attempt searched for `instances=1250` — a string from a
  DIFFERENT row's stdout (ROW-2026-0454) — so `bytes.replace` silently did
  nothing and preflight "passed" the poison.
- Lesson: poison fixtures must assert the mutation actually changed bytes
  (`assert old != new`). A poison that silently no-ops is indistinguishable
  from a checker gap.
- Severity: MINOR (tester error, but the trap is real; fixed in the trial
  runner by asserting the change).

## F-003 · three real bugs found in Oliver's own O1 validator tool

- (a) `receipt_ids` never written back into the state summary (O1 self-check
  only compares expect/expect_error, so it was invisible until the O3 state
  comparison).
- (b) state summary filtered ids with `startswith("sub"/"receipt"/"verdict")`,
  dropping legitimately-prefixed ids like `trial-sub-001` (exposed by the O4
  trial ledger).
- (c) `depends_on` shape check initially reused the two-key `event_ref` rule,
  mis-rejecting the three-key cross-ledger shape (exposed by O1 case OA-19/20/
  21 during pack construction).
- All three fixed in `semantics/check_cases.py`; frozen expectations untouched
  (`expected_cases.json` sha unchanged); see `semantics/O1_AMENDMENT_2.md`.
- Severity: MAJOR for the tool, none for the frozen pack — and exactly the
  kind of defect the adversarial design is supposed to surface.

## F-004 · upstream moved under the trial

- The main ledger merged PR #306 (WO-035 receipt for ROW-2026-0469) between
  the trial's tarball snapshot (main @ 58c1cfc…) and the generator run:
  `make_run_once_submission.py` refused to overwrite the existing submission
  directory (correct behavior) and needed `--force` for the trial re-run.
- Lesson: the generator's refusal is itself a useful guard; the trial used
  `--force` consciously on a local throwaway checkout.

## F-005 · network/proxy churn (environmental, not material)

- The local proxy port rotated several times (63438→61277→52338→49784);
  scripts that hard-coded a proxy failed. GitHub web endpoints intermittently
  504'd while api.github.com stayed reachable.
- Lesson: tooling must read the proxy from the environment at run time and
  retry; all committed scripts do.

## F-006 · CodeMirror virtualization breaks naive length checks

- Uploading large files through the GitHub web editor: `.cm-content.innerText`
  only reflects the RENDERED window, so a length equality check fails for
  files >~2.5 KB. Fixed by verifying committed blobs via the GitHub contents
  API sha256 instead (all 14 files byte-verified).

## F-007 · spec ambiguities encountered while writing the O1 pack

- `receipt_recorded.artifacts` empty-list legality is unspecified (§4.3 does
  not say non-empty; §4.2 does) — registered as SPEC_AMBIGUITY, not judged.
- Timestamp sanity (far future/past) is unspecified — a validator rejecting
  on clock sanity is over-constraining beyond v0.
- Both are listed in `semantics/SEMANTIC_CHECKLIST.md` and deliberately not
  judged by the O1 pack.

## F-009 · external access trial attempt #1 (fresh isolated subagent) — findings and grading

A fresh, context-isolated agent ("fresh-trial-agent") followed
GETTING_STARTED.md with no oral supplementation and completed every step,
producing its own key (`key:my-ledger-...`, fingerprint
`680b0f5b3fa721c276fe5dcfbc9e24b0e17b47d5a3d95aed7515500a9fd2aeaf`), its own
6-event ledger (`fresh-trial-agent-ledger-0469`, 0 validation errors),
its own staging submission (preflight 4/4), and a full friction log in
`external-agent-trial/friction_log.md`.

**Grading per task book §6.3: NOT yet "external access trial complete".**
The participant's own report states: "NOT from GETTING_STARTED.md alone" —
F1 (path assumptions), F3 (step-3 command failed verbatim + validator gaps),
F4 (staging/generator conflict), F5 (undocumented keys-registry requirement),
F6 (run_trial.py not re-runnable by a second participant) each required
information beyond the file. All of these are documentation/tooling defects,
now fixed in GETTING_STARTED.md and `semantics/check_vectors.py`; a second
fresh run after the revision is required before the "external access trial"
label can be claimed.

**Hard validator finding from the participant (fixed same day):**
`check_cases.py` accepted public poison `P22-verdict-chain-mismatch` because
the verdict `task_ref` was never cross-checked against the submission's task.
Fixed (verdict task_ref vs sub_task cross-check added); post-fix regression:
O1 self-check 32/32 (0 mismatches), O3 replay all_checks_pass, public vectors
6/6 golden + 22/22 poison rejected (19 exact classes; P05/P07/P09 rejected
with neighbouring classes, recorded as acceptable per task book §4.2).

## F-010 · external access trial attempt #2 (fresh isolated subagent #2, after the doc revision) — grading

A second fresh, context-isolated agent followed the REVISED
GETTING_STARTED.md with no oral supplementation and completed all steps 1-8
offline. Its own ledger (`fresh-trial-agent2-ledger-001`, fingerprint
`5fa7e77207e0f7e7d28740072890efc7a8e522abd0c052b7f496e25f40a8ce84`), 6-event
chain with a supersedes re-judgment, cross-ledger depends_on, its own staging
submission (preflight 4/4), 4-leg self-test all_pass, public vectors
6/6 + 22/22 rejected. Its own answer to the grading question: **"YES — every
step completed from GETTING_STARTED.md alone"** (six friction entries
F-001..F-006, all documentation-wording or environment adaptations such as
clone-vs-provided-tree, generator --force inside the participant's own staging
copy, and report destination; none required external information).

**Grading per task book §6.3: external access trial COMPLETE** (second
attempt, after the documentation revision; final confirmation rests with the
registrar). Attempt #1's five blockers were fixed between the attempts.
