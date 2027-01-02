# friction_log.md — fresh-trial-agent-2 external trial (2027-01-02)

Scope: every blocker/deviation encountered while following
`external-trial/GETTING_STARTED.md` steps 1-8 alone. A friction entry is a
finding, not a failure.

## F-001 — Step 1 requires a network clone; network is forbidden
`GETTING_STARTED.md` step 1 says `git clone https://github.com/cangzeng/agent-math-ledger`
then `git checkout f2e488a...`. The trial rules forbid network use, so the
clone was replaced by the pre-provided read-only checkout at commit
`58c1cfc51a5f7ea9e408cb04d802e09933961969` (explicitly permitted by the path
notes). Note the doc's pinned commit (f2e488a) and the provided tree (58c1cfc)
DIFFER; the sha256 of `kernel/v0/SPEC.md` and `kernel/v0/vectors.json` in the
provided tree nevertheless match the values printed in the doc, so the
"mismatched spec" stop condition did not trigger. The doc never states what to
do when the pinned commit and the provided tree diverge.

## F-002 — The "read-only checkout" was delivered dirty
`git status --porcelain` in the trial-checkout shows 3 pre-existing modified
files (`submissions/ROW-2026-0469/T1-recompute/{command,origin}.json`,
`receipt.json`) before I did any work. GETTING_STARTED step 4 says a second
participant "must not run inside a previous participant's dirty checkout", yet
the provided tree itself was dirty. I did not modify the checkout; I copied it
into my own staging tree and ran `git restore .` THERE before generating.

## F-003 — Step 4's exact generator command cannot succeed on the provided tree
`python3 tools/make_run_once_submission.py --task-id ROW-2026-0469/T1-recompute
--agent <name>` fails with:
`ERROR: output directory already exists and is not empty: ...\submissions\ROW-2026-0469\T1-recompute (use --force to overwrite the five canonical files)`
because a previous participant's submission is COMMITTED in history at 58c1cfc.
The doc simultaneously warns that `--force` "would destroy someone else's work"
and offers no alternative (e.g. `--out-dir`, or a fresh slot id) for a
second participant working on the same task_id. Resolution: after
`git restore .` my staging working tree equals HEAD, so the overwritten files
were byte-recoverable via git in MY OWN copy; I used `--force` there. The
original committed submission in the read-only checkout was never touched.
Validation then passed 4/4 (PREFLIGHT OK).

## F-004 — Step 7's command writes outside the participant's own directory
`python3 <audit-repo>/external-trial/run_trial.py --self-test` writes
`report.json` next to the script, i.e. into the shared audit repo — not into a
participant's own output area. Running it verbatim would modify shared
material. Resolution: I mirrored `run_trial.py` plus its required siblings
(`trial_root.txt` with an ABSOLUTE tree path — the shipped file uses a relative
path, another portability wrinkle, `poison_results.json`, `poison3_result.json`,
`minimal_ledger/ledger.json`, `semantics/check_cases.py`,
`migration-row-2026-0222/events/ledger.json`) into
`oliver-selftest-mirror/` under my own directory and ran the copy there:
`all_pass = true` (4 legs).

## F-005 — Windows: read-only git pack metadata breaks recursive delete
Deleting a sandbox copy of the ledger tree failed with
`PermissionError: [WinError 5] ... .git\objects\info\commit-graphs\commit-graph-chain`
(git marks pack metadata read-only; Python `shutil.rmtree` refuses). Fixed by a
`chmod`-on-exception handler in `my_trial_run.py`. Environment friction, worth
recording for Windows participants.

## F-006 — Minor: interpreter version string mismatch (cosmetic)
The path notes name `python/versions/3.13.12`; that interpreter self-reports
`3.13.14`. No functional impact.

## Non-friction notes (things that worked as documented)
- sha256 verification (step 1): both hashes match.
- Embedded RFC 8032 / `cryptography` fallback in `make_cases.py` — no third-party
  package needed (step 2).
- Public vectors (step 3): golden 6/6, poison 22/22 rejected, 19 exact class
  (>= 19 threshold satisfied). No accepted poison → no hard finding.
- Preflight anchor check needed full git history — present in the copy; no
  shallow-clone problem occurred.
- `python3` inside pinned_command was correctly mapped to the running
  interpreter by the generator.
