#!/usr/bin/env python3
"""gen_my_ledger.py — step 2 of GETTING_STARTED.md, run by fresh-trial-agent.

Adapted from the GETTING_STARTED template so that ALL outputs stay inside
external-agent-trial/ (the seed and the ledger JSON are written here, not into
the repo). Everything else follows the documented recipe: a local random seed,
a single-key ledger, genesis = one signed key_rotated event.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.join(os.path.dirname(os.path.dirname(HERE)),
                    "external-trial", "trial-checkout")  # unused; semantics lives in kv0-audit
SEMANTICS = os.path.abspath(os.path.join(
    HERE, "..", "..", "semantics"))
sys.path.insert(0, SEMANTICS)
import make_cases  # noqa: E402

LEDGER = "fresh-trial-agent-ledger-0469"
SEED = os.path.join(HERE, ".migration_keys", "my-ledger.seed")
os.makedirs(os.path.dirname(SEED), exist_ok=True)
if not os.path.exists(SEED):
    open(SEED, "wb").write(os.urandom(32))
seed = open(SEED, "rb").read()

# single-key ledger: every signing call uses the local seed
make_cases.sk = lambda role, case_id: seed

from make_cases import Chain  # noqa: E402

ch = Chain("MYLEDGER", LEDGER)
g = ch.genesis(role="trial")
print("ledger_id:", LEDGER)
print("public_key:", ch.keys["trial"]["public_key"])
print("fingerprint:", ch.keys["trial"]["fingerprint"])
out = {"ledger_id": LEDGER, "events": ch.events}
path = os.path.join(HERE, "minimal_ledger", "ledger.json")
os.makedirs(os.path.dirname(path), exist_ok=True)
with open(path, "w", encoding="utf-8", newline="\n") as f:
    json.dump(out, f, ensure_ascii=False, indent=2)
    f.write("\n")
print("events:", len(ch.events), "wrote", path)
