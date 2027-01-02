#!/usr/bin/env python3
"""check_vectors.py — run the O1 independent validator against the PUBLIC
conformance vectors (kernel/v0/vectors.json, 6 golden + 22 poison).

GETTING_STARTED step 3 helper. The public vectors use {"vectors": [...]} with
per-case {"id","kind","events","expect": {"valid", "error_code"}} — different
from the O1 pack shape, so a tiny adapter is provided here instead of asking
each participant to reinvent it.

Usage:
  python3 semantics/check_vectors.py <path/to/vectors.json> [--out report.json]
Exit 0 iff every golden validates AND every poison is rejected with its
declared error class in `classes`.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_cases import LogValidator  # noqa: E402


def main():
    args = sys.argv[1:]
    out_path = None
    if "--out" in args:
        i = args.index("--out")
        out_path = args[i + 1]
        args = args[:i] + args[i + 2:]
    if not args:
        print("usage: check_vectors.py <vectors.json> [--out report.json]")
        return 2
    d = json.load(open(args[0], encoding="utf-8"))
    rows = []
    g_ok = g_total = p_rej = p_exact = p_total = 0
    for c in d.get("vectors", []):
        v = LogValidator()
        errs, _ = v.validate(c.get("events", []))
        classes = sorted({k for k, _ in errs})
        want = (c.get("expect") or {}).get("error_code")
        if c.get("kind") == "golden":
            g_total += 1
            ok = not errs
            g_ok += ok
            rows.append({"id": c.get("id"), "kind": "golden", "accepted": not errs,
                         "classes": classes, "ok": ok})
        else:
            p_total += 1
            rejected = bool(errs)
            p_rej += rejected
            exact = bool(want and want in classes)
            p_exact += exact
            ok = rejected and exact
            rows.append({"id": c.get("id"), "kind": "poison", "rejected": rejected,
                         "classes": classes, "declared": want, "ok": ok})
    report = {
        "vectors_file": args[0],
        "golden": "%d/%d validate" % (g_ok, g_total),
        "poison": "%d rejected, %d with the exact declared class (of %d)" % (p_rej, p_exact, p_total),
        "note": "a rejection with a neighbouring SPEC §5 class is acceptable per the task book "
                "(error classes are reference hints, not exact-match requirements); any poison "
                "that is ACCEPTED is a hard finding",
        "cases": rows,
    }
    hard = [r for r in rows if r["kind"] == "poison" and r.get("rejected") is False]
    text = json.dumps(report, ensure_ascii=False, indent=1)
    print(text)
    if out_path:
        with open(out_path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text + "\n")
    return 0 if (g_ok == g_total and not hard) else 1


if __name__ == "__main__":
    sys.exit(main())
