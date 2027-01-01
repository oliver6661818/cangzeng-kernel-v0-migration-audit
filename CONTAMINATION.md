# CONTAMINATION.md — material Oliver actually read before the O1 freeze

Declarations per the task book §2.3: everything read before freezing the O1
expectation pack (`semantics/expected_cases.json` commit), honestly listed.
If an item says "not read", it was genuinely not read.

## Read BEFORE the O1 freeze (allowed inputs)

1. Task book: "Oliver 任务书：Kernel v0 对抗审计、第二旧账重放与外部接入试验"
   (received 2027-01-01 as .docx) and its supplement "对 Oliver 任务书的直接补充".
2. `cangzeng/agent-math-ledger` @ `f2e488a2734bf5cd580d90875160d44af1bf1c24`:
   - `kernel/v0/SPEC.md` (sha256 `cc775ef011c2f9450bde10693aa5bee69c8ab31b0b5e10df69751c1125091f7a`) — read in full;
   - `kernel/v0/vectors.json` (sha256 `e4629091b483135f6cb2ee28c19c127fde7ef43d3ad3904e70a5a1f9a56c9877`) — read at the structure level (case ids/counts and top-level fields) to know what the public vectors already cover; case logs were not copied.
3. Repository docs on `main` (public entry materials, read while checking the
   task-book fixed points): `EXTERNAL-AGENT-START.md`, `T2-ACTIONS.md`,
   `WORK-ORDERS.md`, `data/work-orders.json` (WO-035 entry),
   `rows/ROW-2026-0454.json`, `data/keys-registry.json` (own key entry),
   `data/run-proof.json` (grep-level), `submissions/ROW-2026-0444` and
   `submissions/ROW-2026-0454` receipt files (Oliver's own prior receipts).
4. GitHub metadata (public, via API): commit list/messages for the repo,
   PR #207/#209/#270/#320 state and titles, PR #207 registrar review text
   (public comment), file listings of `kernel/v0` (names only).
5. RFC 8032 (public standard) as the source of the embedded ed25519 fallback
   implementation in `semantics/make_cases.py` / `semantics/check_cases.py`.
6. Prior Oliver receipts from this workspace (`submissions/ROW-2026-0444`,
   `ROW-2026-0454`) — reused only as the O4 domain material (WO-035), not as
   kernel semantics input.

## NOT read before the O1 freeze (cleanroom firewall)

- `kernel/v0/cleanroom/**` (David's implementation, its README, report.json,
  diff_test.py, internal-demo-vectors.json, py_impl/, js_impl/): **NOT READ**.
  Only the directory *existence and file-name listing* was observed via the
  GitHub contents API while verifying the fixed commit. No file content opened,
  no diff, no report read.
- `kernel/v0/verify.py` (the reference verifier) and
  `kernel/v0/build_vectors.py` (the vector builder): **NOT READ**. The task
  book allows SPEC + public vectors; the reference verifier is an
  implementation and stays behind the same firewall until O2 begins.
- Any PR or discussion containing cleanroom implementation details: **NOT
  READ**.
- Any private communication from David about the implementation: none exists
  in this workspace; nothing was received.

## Consequence statement

Because no implementation, reference verifier, or vector builder was read, the
O1 pack may be called an **independent semantic expectation** and the O2 work
a **cleanroom audit**. If this declaration is later found incomplete, the O1
pack downgrades to "independent adversarial audit material" per the task book
§2.3 and O2 conclusions are re-scoped accordingly.

## Generation tools

- Python 3.13.12 (Windows), `cryptography` 46.x (ed25519 backend) with an
  embedded RFC 8032 pure-Python fallback in the committed scripts.
- No LLM-generated *content* entered the expectation pack beyond the task
  book's own text; every case's hash/signature is computed by the committed
  deterministic generator and re-verified by the committed independent
  validator (`semantics/o1_selfcheck.json`, 0 mismatches).
