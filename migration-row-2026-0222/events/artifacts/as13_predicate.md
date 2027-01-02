Acceptance predicate for ROW-2026-0222/A1-artifact (AS-13):

1. Deterministic stdlib-only checker (checker/static_p1_0222.py) reruns on a
   clean clone; exit code 0; last line RESULT: P1_STATIC_O_N2_BOUND_RECOMPUTED.
2. Declared finite window n = 1..24 inclusive; exact Fraction arithmetic
   (no floating point); explicit subobject relations <= n per object.
3. Two independent routes (explicit lists vs adjacency matrix) agree for every
   window value; worst-case quadratic comparisons 70 at n=24 <= 24^2;
   n^2 accepted and n^2+1 refused; massless and duplicate objects refused;
   phase-violation control detected.
4. Clause 4 anti-leakage: the P2 global chamber conclusion remains NOT_RUN /
   NOT_COMPUTED; nothing in this artifact may settle it.
5. Reproducibility: the recorded stdout must recompute from the committed
   checker bytes on any conforming host (LF-normalised stdout sha256 match).

Evaluator identity (bound in the task event): the checker itself is the
evaluator program, kept OUTSIDE the kernel core; the core stores only
content-addressed artifact references and the evaluator_id/version strings.
