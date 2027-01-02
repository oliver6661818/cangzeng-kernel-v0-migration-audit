# friction_log.md — fresh-trial-agent onboarding trial (2027-01-02)

Normative inputs verified: `kernel/v0/SPEC.md` = cc775ef011c2f9450bde10693aa5bee69c8ab31b0b5e10df69751c1125091f7a,
`kernel/v0/vectors.json` = e4629091b483135f6cb2ee28c19c127fde7ef43d3ad3904e70a5a1f9a56c9877
(checked at pinned commit f2e488a via `git show f2e488a:... | sha256sum`; the working
tree at 58c1cfc carries byte-identical files). A friction entry is a finding, not a failure.

## F1 — GETTING_STARTED paths do not resolve from the repo root
Step 1 ends with `cd agent-math-ledger`, but every later relative path
(`semantics/make_cases.py`, `semantics/check_cases.py`, `semantics/expected_cases.json`,
`external-trial/build_trial_ledger.py`, `external-trial/run_trial.py`) does NOT exist
inside the repository at any commit (verified with `git log --all` / `git ls-tree`).
They live one level above the clone, in the audit workspace (`kv0-audit/semantics/`,
`kv0-audit/external-trial/`). The documented commands only work from the audit
workspace root, never from the checkout root the document puts you in.

## F2 — step 1 checkout hash mismatch by construction
The provided trial-checkout is at 58c1cfc..., not the documented f2e488a.... I verified
the pinned blobs via `git show` instead of checking out, avoiding any working-tree
mutation. No content divergence found.

## F3 — step 3 command fails verbatim; real validator gaps found
`python3 semantics/check_cases.py <repo>/kernel/v0/vectors.json` raises
`KeyError: 'cases'`: check_cases.check_pack() expects an expectation pack
`{"cases":[...]}` while vectors.json is a conformance file `{"vectors":[...]}`.
I wrote an adapter (`run_vectors.py`) performing the documented cross-check.
Findings against the public vectors (28 total: 6 golden / 22 poison):
- **P22-verdict-chain-mismatch is ACCEPTED** by the O1 validator although the vector
  declares `E_VERDICT`. Gap: a verdict's `task_ref` is never cross-checked against the
  task of the submission/receipt it references (only receipt-level and receipt↔submission
  consistency are checked).
- **P05-wrong-actor-key** rejected as `E_SIGNATURE` but declared `E_KEY`;
  **P07-pass-without-evidence** rejected as `E_VERDICT` but declared `E_PAYLOAD`;
  **P09-cross-ref-latest** rejected as `E_REF` but declared `E_SCHEMA`.
  Rejections are correct; class mapping differs from the frozen vector declarations.
- **G06-migration-declared** validates, but its frozen state summary cannot be
  reproduced from check_cases state: `state["migrations"]` records only
  `{event_hash, to_schema}` and drops `from_schema`.

## F4 — step 4 generator refuses to run in the provided checkout
`submissions/ROW-2026-0469/T1-recompute` already exists in the trial-checkout with
UNCOMMITTED modifications from a previous participant; the generator correctly refuses
to overwrite, and `--force` would destroy their work. Additionally `--root .` preflight
would gate the previous participant's files, not mine. Workaround: built a fresh
staging git tree under my own output directory (`staging/`) containing only
rows/ROW-2026-0469.json + checker/proof_order_x_complete_automata.py + data/keys-registry.json,
and ran the documented generator + preflight against it. Everything reproduced:
exit 0, `reproduced=true`, checker_sha256 bound, PREFLIGHT 4/4 OK.

## F5 — undocumented gate prerequisite: data/keys-registry.json
`submission_preflight.py` runs custody_check, which hard-requires
`data/keys-registry.json` under the root; without it the gate is 3/4 FAIL
("cannot read data/keys-registry.json"). GETTING_STARTED does not mention it.
A participant staging a minimal tree (as the selftest fixtures do) hits this.

## F6 — step 7 cannot be run verbatim by a second participant
`python3 external-trial/run_trial.py --self-test` reads and REWRITES
`report.json`/`poison_results.json` in the previous participant's directory
(`kv0-audit/external-trial/`), which this trial forbids me to modify, and its legs 2–3
check the previous participant's ledger and artifacts. I re-implemented the identical
four-leg self-test against my own materials (`my_trial_run.py`): all_pass = true.

## F7 — Windows/sandbox: rmtree of git trees needs a chmod handler
`shutil.rmtree(staging)` failed with PermissionError on read-only `.git/objects` files;
required an `onerror` handler that clears the write bit. Not documented anywhere.

## F8 — `python3` does not exist on the Windows host
All documented `python3` invocations were run with the provided interpreter
(`C:/Users/Administrator/.workbuddy/binaries/python/versions/3.13.12/python.exe`).
The tools themselves handle this (they map python3→sys.executable for pinned commands).

## Completeness answer
Every STEP was completed, but not from GETTING_STARTED.md alone: F1, F3, F4, F5, F6
required information beyond the file (location of semantics/, an adapter for the
vectors format, the uncommitted state of the provided checkout, the keys-registry
prerequisite, and a re-implementation of the self-test runner).
