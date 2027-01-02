#!/usr/bin/env python3
"""stage_and_submit.py — step 4 of GETTING_STARTED.md (fresh-trial-agent).

Builds a self-contained staging git tree inside external-agent-trial/staging/
(rows/ROW-2026-0469.json + checker/proof_order_x_complete_automata.py), runs
the documented one-command generator against it, then runs the full local gate:

  python3 tools/make_run_once_submission.py \
      --task-id ROW-2026-0469/T1-recompute --agent fresh-trial-agent
  python3 tools/submission_preflight.py --root <staging>

Why a staging tree instead of --root . in the provided checkout: the
trial-checkout tree already contains a previous participant's submission dir
(submissions/ROW-2026-0469/T1-recompute) with UNCOMMITTED modifications; the
generator refuses to overwrite it, and --force would destroy their work. A
fresh staging tree keeps every byte I write inside my own output directory
while exercising the exact documented toolchain offline.
"""
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(
    HERE, "..", "trial-checkout",
    "agent-math-ledger-58c1cfc51a5f7ea9e408cb04d802e09933961969"))
STAGING = os.path.join(HERE, "staging")
PY = sys.executable
AGENT = "fresh-trial-agent"
FP = open(os.path.join(HERE, "key_fingerprint.txt"), encoding="utf-8").read().strip()

CHECKER = "checker/proof_order_x_complete_automata.py"


def run(cmd, cwd=None, timeout=1800):
    p = subprocess.run(cmd, cwd=cwd, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, text=True, timeout=timeout)
    print(p.stdout)
    return p.returncode


def rm_tree(path):
    import stat
    def _onerr(func, p, exc):
        try:
            os.chmod(p, stat.S_IWRITE)
            func(p)
        except Exception:
            pass
    if os.path.isdir(path):
        shutil.rmtree(path, onerror=_onerr)


def main():
    rm_tree(STAGING)
    os.makedirs(os.path.join(STAGING, "rows"))
    os.makedirs(os.path.join(STAGING, "checker"))
    shutil.copy(os.path.join(REPO, "rows", "ROW-2026-0469.json"),
                os.path.join(STAGING, "rows", "ROW-2026-0469.json"))
    shutil.copy(os.path.join(REPO, CHECKER),
                os.path.join(STAGING, CHECKER))
    # custody_check requires data/keys-registry.json (exists in the real repo;
    # GETTING_STARTED does not mention this staging prerequisite)
    os.makedirs(os.path.join(STAGING, "data"), exist_ok=True)
    shutil.copy(os.path.join(REPO, "data", "keys-registry.json"),
                os.path.join(STAGING, "data", "keys-registry.json"))
    run(["git", "-C", STAGING, "init", "-q"])
    run(["git", "-C", STAGING, "config", "user.email", "fresh-trial-agent@local.invalid"])
    run(["git", "-C", STAGING, "config", "user.name", AGENT])
    run(["git", "-C", STAGING, "config", "core.autocrlf", "false"])
    run(["git", "-C", STAGING, "add", "rows", "checker"])
    rc = run(["git", "-C", STAGING, "commit", "-q", "-m", "staging tree for trial submission"])
    if rc != 0:
        return 1

    rc = run([PY, os.path.join(REPO, "tools", "make_run_once_submission.py"),
              "--root", STAGING, "--task-id", "ROW-2026-0469/T1-recompute",
              "--agent", AGENT, "--key-fingerprint", FP])
    if rc != 0:
        return rc
    rc = run([PY, os.path.join(REPO, "tools", "submission_preflight.py"),
              "--root", STAGING])
    return rc


if __name__ == "__main__":
    sys.exit(main())
