# O3 — replay of the second real legacy ledger (#45->#55 / ROW-2026-0222)

Status: **COMPLETE** — see REPORT.md (all checks pass) and replay_report.json.

- Fixed source anchor: cangzeng/agent-math-ledger@47649e0cd18c11bf2d870bfc4a99b390f4fb61f7
- `legacy_snapshot/` — read-only snapshot + source_index.json (per-file sha256)
- `mapping.json` — full legacy->v0 mapping, semantic decisions, UNMAPPED list
- `events/` — Oliver's migration event chain (6 events, public key only)
- `replay.py --check` — independent replay; replay_report.json (all pass)
- Semantics: #45 formal rejection = no receipt/verdict (not FAIL);
  #55 = new submission (no kernel supersedes); no withdrawal existed.
