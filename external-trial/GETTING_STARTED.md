# GETTING_STARTED — join the audit with your own Kernel v0 ledger

Written for a participant who has NEVER been part of O1–O3. Everything below
runs offline against public material; no oral briefing is needed. If a step
fails, record it in `friction_log.md` — a friction entry is a finding, not a
failure of yours.

## 0. What you need (and where you are)

**Path conventions (read first — this file lives in the audit repo, not in the main ledger):**
- "main ledger tree" below means YOUR OWN fresh checkout/clone of
  `cangzeng/agent-math-ledger` (any commit that contains `kernel/v0/` and
  `tools/`). This file ships in a DIFFERENT repository
  (`cangzeng-kernel-v0-migration-audit`); do not look for `semantics/` or
  `external-trial/` inside the main ledger — they are sibling directories of
  this file in the audit repo.
- Every `python3` below means any Python >= 3.8 (on Windows use your
  installed `python.exe`; there is no `python3` shim).
- All work happens OFFLINE; no network call is needed after step 1.

- git, Python ≥ 3.8 (stdlib only; the scripts embed an RFC 8032 ed25519
  fallback so no third-party package is required), `sha256sum` (or
  `python -c "import hashlib;..."`).
- A GitHub account, if you want to publish your ledger — not required to run
  the trial locally.

## 1. Fetch the fixed normative input and verify its hash

```bash
git clone https://github.com/cangzeng/agent-math-ledger
cd agent-math-ledger
git checkout f2e488a2734bf5cd580d90875160d44af1bf1c24
sha256sum kernel/v0/SPEC.md kernel/v0/vectors.json
# SPEC.md     cc775ef011c2f9450bde10693aa5bee69c8ab31b0b5e10df69751c1125091f7a
# vectors.json e4629091b483135f6cb2ee28c19c127fde7ef43d3ad3904e70a5a1f9a56c9877
```

If either hash differs, STOP and file an issue; never continue on a mismatched
spec.

## 2. Generate your local key; publish the public key only

```python
# gen_my_ledger.py — run from the audit repo root
import os, sys, json
sys.path.insert(0, "semantics")
import make_cases

LEDGER = "my-first-trial-ledger"          # your ledger_id
SEED = ".migration_keys/my-ledger.seed"   # LOCAL ONLY, git-ignored
os.makedirs(".migration_keys", exist_ok=True)
if not os.path.exists(SEED):
    open(SEED, "wb").write(os.urandom(32))
seed = open(SEED, "rb").read()

# single-key ledger: every signing call uses your local seed
make_cases.sk = lambda role, case_id: seed

from make_cases import Chain
ch = Chain("MYLEDGER", LEDGER)
g = ch.genesis(role="trial")
print("public_key:", ch.keys["trial"]["public_key"])   # publish this
print("fingerprint:", ch.keys["trial"]["fingerprint"]) # publish this
# ch.events[0] IS the genesis key_rotated event (signed by your new key)
json.dump({"ledger_id": LEDGER, "events": ch.events},
          open("minimal_ledger/ledger.json", "w"), indent=2)
```

Rule: whoever holds the seed can extend your ledger. Losing it means the
ledger can no longer be extended; leaking it means someone else can. There is
no recovery in v0.

## 3. Start an event log and run the public vectors

```bash
python3 <audit-repo>/semantics/check_vectors.py <main-ledger-tree>/kernel/v0/vectors.json --out vectors_report.json
# expect: golden 6/6 validate; poison 22/22 rejected (>=19 with the exact declared class;
#         a rejection with a neighbouring class is fine — an ACCEPTED poison is a hard finding)
```

Your own first log is one genesis `key_rotated` event. Worked examples you may
read (not copy blindly): `external-trial/build_trial_ledger.py` and
`external-trial/external-agent-trial/` (a previous participant's trial).

## 4. Define a task, register a submission, record a receipt, issue a verdict

Template: `external-trial/build_trial_ledger.py` (task → submission → receipt
→ verdict on the domain material ROW-2026-0469/T1-recompute). Key rules:

- one task per `task_id`; task definitions are immutable — changes mean a new
  `task_id`;
- `statement`/`predicate`/`inputs` are content-addressed artifact refs; the
  core never interprets them;
- `receipt_recorded` must echo the task's evaluator binding exactly;
- a receipt whose stdout cannot be recomputed from committed bytes is void —
  this is the exact failure that got PR #45 of ROW-2026-0222 rejected.

For a run-receipt domain task use the one-command generator (merged tooling).
Make your OWN staging copy of the main ledger tree first (a second participant
must not run inside a previous participant's dirty checkout — the generator
refuses to overwrite an existing submission directory, and `--force` would
destroy someone else's work):

```bash
# your own fresh tree (git clone, or cp -r of a clean checkout)
cd <your-own-main-ledger-tree>
python3 tools/make_run_once_submission.py \
    --task-id ROW-2026-0469/T1-recompute --agent <your-name>
python3 tools/submission_preflight.py --root .
# NOTE: preflight's anchor check needs full git history — on a shallow clone
# run `git fetch --unshallow origin` first, and it reads data/keys-registry.json
# from the tree (present in the main ledger).
```

## 5. Reference another ledger by explicit id + hash

```json
"depends_on": [{"ledger_id": "oliver-migration-0222",
                "event_id": "evt:<64 hex>",
                "event_hash": "<same 64 hex>"}]
```

Rules: `event_id` MUST equal `"evt:" + event_hash`; `"latest"`, wildcards and
missing hashes are forbidden; foreign-ledger references are shape-checked
only (the validator does not fetch remote state).

## 6. When a judgment really changes, append `supersedes` — never edit history

On the SAME submission: the first verdict omits `supersedes`; every later
verdict includes `supersedes` pointing at the latest previous verdict event.
Old verdicts stay in the log; the latest unrevoked one is effective.
A new submission is NOT a re-judgment and must not claim supersedes (this is
case OA-24 in `semantics/expected_cases.json`).

## 7. Self-check your trial

```bash
python3 <audit-repo>/external-trial/run_trial.py --self-test
# expect: all_pass = true (4 legs)
```

`run_trial.py` is OLIVER'S self-test over OLIVER'S trial artifacts. As a new
participant you write your own runner (or extend it) over your own ledger and
artifacts — see `external-agent-trial/` for how the first external participant
did exactly that (including the friction they hit: friction_log.md F-001..F-008).

Leg 2 injects the four poison classes the task book requires (BOM in
stdout.txt; LF→CRLF; stdout edited without updating stdout_sha256; stale
checker/anchor binding) and confirms `submission_preflight.py` intercepts
each one.

## 8. What this does NOT prove

Completing the trial proves v0 portability and documentation accessibility
for you, today. It does not prove ten-year durability, and it does not make
your ledger part of the main ledger. Report every friction point you hit —
the trial exists to find them.
