#!/usr/bin/env python3
"""gen_my_ledger.py — fresh-trial-agent-2's own ledger (GETTING_STARTED step 2).

Local-only seed; publishes public key + fingerprint; writes minimal_ledger/ledger.json
(one genesis key_rotated event signed by the new key).
"""
import os
import sys
import json

AUDIT_ROOT = r"C:/Users/Administrator/WorkBuddy/2026-12-17-16-43-58/cangzeng/kv0-audit"
sys.path.insert(0, os.path.join(AUDIT_ROOT, "semantics"))
import make_cases

HERE = os.path.dirname(os.path.abspath(__file__))
LEDGER = "fresh-trial-agent2-ledger-001"          # my ledger_id
SEED = os.path.join(HERE, ".migration_keys", "my-ledger.seed")  # LOCAL ONLY
os.makedirs(os.path.dirname(SEED), exist_ok=True)
if not os.path.exists(SEED):
    open(SEED, "wb").write(os.urandom(32))
seed = open(SEED, "rb").read()

# single-key ledger: every signing call uses my local seed
make_cases.sk = lambda role, case_id: seed

from make_cases import Chain  # noqa: E402

ch = Chain("FRESH-TRIAL-2", LEDGER)
ch.genesis(role="trial")
print("public_key:", ch.keys["trial"]["public_key"])   # publish this
print("fingerprint:", ch.keys["trial"]["fingerprint"]) # publish this

out_dir = os.path.join(HERE, "minimal_ledger")
os.makedirs(out_dir, exist_ok=True)
out = os.path.join(out_dir, "ledger.json")
json.dump({"ledger_id": LEDGER, "events": ch.events}, open(out, "w"), indent=2)
print("wrote", out)

with open(os.path.join(HERE, "key_fingerprint.txt"), "w", encoding="utf-8") as f:
    f.write("ledger_id: %s\npublic_key: %s\nfingerprint: %s\n"
            % (LEDGER, ch.keys["trial"]["public_key"], ch.keys["trial"]["fingerprint"]))
