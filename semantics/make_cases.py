#!/usr/bin/env python3
"""make_cases.py — deterministic generator for Oliver's independent O1 case pack.

Writes semantics/expected_cases.json. Every case is a full event log built with
real ed25519 signatures. Deterministic: signing seeds are derived from
sha256("seed|<case_id>|<role>"), so regeneration is byte-identical.

 ed25519: cryptography when available, otherwise the embedded RFC 8032
reference implementation (public domain, hashlib-only).

Case ids are prefixed OA- (Oliver audit). None of the cases copy a public
vector from inputs/vectors.json (G01-G06 / P01-P22); overlaps in *class* are
intentional where the task book demands the semantic be covered from a new
angle (see SEMANTIC_CHECKLIST.md for the per-case rationale).

Invalid cases embed exactly one deliberate defect each; everything else in the
log stays canonical so a rejection can only be attributed to the defect.
"""
import hashlib
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
LEDGER_BASE = "oliver-audit-v0"

try:
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey as _K

    def _sign(sk_seed, msg):
        k = _K.from_private_bytes(sk_seed)
        return k.sign(msg)

    def _pub(sk_seed):
        k = _K.from_private_bytes(sk_seed)
        return k.public_key().public_bytes_raw()

    BACKEND = "cryptography"
except Exception:  # noqa: BLE001 - embedded RFC 8032 fallback
    BACKEND = "embedded-rfc8032"

    _b = 256
    _q = 2 ** 255 - 19
    _l = 2 ** 252 + 27742317777372353535851937790883648493

    def _H(m):
        return hashlib.sha512(m).digest()

    def _inv(x):
        return pow(x, _q - 2, _q)

    _d = -121665 * _inv(121666) % _q
    _I = pow(2, (_q - 1) // 4, _q)

    def _xrecover(y):
        xx = (y * y - 1) * _inv(_d * y * y + 1)
        x = pow(xx, (_q + 3) // 8, _q)
        if (x * x - xx) % _q != 0:
            x = x * _I % _q
        if x % 2 != 0:
            x = _q - x
        return x

    _By = 4 * _inv(5) % _q
    _Bx = _xrecover(_By)
    _B = (_Bx % _q, _By % _q, 1, _Bx * _By % _q)
    _ident = (0, 1, 1, 0)

    def _edwards(P, Q):
        x1, y1, z1 = P
        x2, y2, z2 = Q
        A = (y1 - x1) * (y2 - x2) % _q
        Bb = (y1 + x1) * (y2 + x2) % _q
        C = 2 * z1 * z2 % _q
        D = 2 * _d * x1 * x2 * y1 * y2 % _q
        E = Bb - A
        F = C - D
        G = C + D
        Hh = Bb + A
        return (E * F % _q, G * Hh % _q, F * G % _q, E * Hh % _q)

    def _scalarmult(P, e):
        Q = (0, 1, 1, 0)
        while e > 0:
            if e & 1:
                Q = _edwards(Q, P)
            P = _edwards(P, P)
            e >>= 1
        return Q

    def _point_equal(P, Q):
        if (P[0] * Q[2] - Q[0] * P[2]) % _q != 0:
            return False
        if (P[1] * Q[2] - Q[1] * P[2]) % _q != 0:
            return False
        return True

    def _point_compress(P):
        zinv = _inv(P[2])
        x = P[0] * zinv % _q
        y = P[1] * zinv % _q
        return int(y | ((x & 1) << 255)).to_bytes(32, "little")

    def _point_decompress(s):
        y = int.from_bytes(s, "little")
        sign = y >> 255
        y &= (1 << 255) - 1
        x = _xrecover(y)
        if x & 1 != sign:
            x = _q - x
        P = (x, y, 1, x * y % _q)
        if not _oncurve(P):
            return None
        return P

    def _oncurve(P):
        x, y, z, t = P
        return (z % _q != 0 and x * y % _q == z * t % _q
                and (y * y - x * x - z * z - _d * t * t) % _q == 0)

    def _secret_expand(seed):
        h = _H(seed)
        a = int.from_bytes(h[:32], "little")
        a &= (1 << 254) - 8
        a |= 1 << 254
        return a, h[32:]

    def _sign(seed, msg):
        a, prefix = _secret_expand(seed)
        A = _point_compress(_scalarmult(_B, a))
        r = int.from_bytes(_H(prefix + msg), "little") % _l
        R = _point_compress(_scalarmult(_B, r))
        hram = int.from_bytes(_H(R + A + msg), "little") % _l
        s = (r + hram * a) % _l
        return R + s.to_bytes(32, "little")

    def _verify(public, msg, signature):
        if len(public) != 32:
            return False
        A = _point_decompress(public)
        if not A:
            return False
        if len(signature) != 64:
            return False
        Rs = signature[:32]
        R = _point_decompress(Rs)
        if not R:
            return False
        s = int.from_bytes(signature[32:], "little")
        if s >= _l:
            return False
        h = int.from_bytes(_H(Rs + public + msg), "little") % _l
        sB = _scalarmult(_B, s)
        hA = _scalarmult(A, h)
        return _point_equal(sB, _edwards(R, hA))

    def _sign(sk_seed, msg):
        return _sign(sk_seed, msg)

    def _pub(sk_seed):
        a, _ = _secret_expand(sk_seed)
        return _point_compress(_scalarmult(_B, a))


def sk(role, case_id):
    return hashlib.sha256(("seed|" + case_id + "|" + role).encode()).digest()


def hex64(b):
    return b.hex()


def keyobj(role, case_id, key_id=None):
    pub = _pub(sk(role, case_id))
    fp = hashlib.sha256(b"ed25519" + b"\x00" + pub).hexdigest()
    return {
        "key_id": key_id or ("key:" + role + "-" + case_id.lower()),
        "alg": "ed25519",
        "public_key": hex64(pub),
        "fingerprint": fp,
    }


def canonical(u):
    return json.dumps(u, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def art(label):
    return {
        "sha256": hashlib.sha256(("oliver-audit-artifact|" + label).encode()).hexdigest(),
        "media_type": "text/plain; charset=utf-8",
        "locator": "oliver-audit://artifacts/" + label,
    }


def envref(evt):
    h = evt["event_hash"]
    return {"event_id": "evt:" + h, "event_hash": h}


ZERO = "0" * 64


class Chain:
    """Builds one ledger log; supports per-event defect injection."""

    def __init__(self, case_id, ledger_id):
        self.case_id = case_id
        self.ledger_id = ledger_id
        self.events = []
        self.keys = {}

    def add_key(self, role, key_id=None):
        ko = keyobj(role, self.case_id, key_id)
        self.keys[role] = ko
        return ko

    def _sign_hash(self, evt_u, sign_role, sig_mode, sig_role=None):
        h = hex64(hashlib.sha256(canonical(evt_u)).digest())
        if sig_mode == "over_ascii_hex":
            sig = hex64(_sign(sk(sig_role or sign_role, self.case_id), h.encode("ascii")))
        else:
            sig = hex64(_sign(sk(sig_role or sign_role, self.case_id), bytes.fromhex(h)))
        return h, sig

    def event(self, seq, prev, ns, kind, actor, ts, payload, depends=None,
              sign_role="root", hash_basis="without_sig", sig_mode="raw32",
              sig_role=None, ledger_override=None, extra_fields=None,
              hash_override=None, sig_override=None):
        u = {
            "schema": "cangzeng.kernel.event/v0",
            "ledger_id": ledger_override or self.ledger_id,
            "seq": seq,
            "prev_hash": prev,
            "namespace": ns,
            "kind": kind,
            "actor_key_id": actor,
            "timestamp": ts,
            "payload": payload,
        }
        if depends:
            u["depends_on"] = depends
        if extra_fields:
            u.update(extra_fields)
        if hash_basis == "with_signature":
            u2 = dict(u)
            u2["signature"] = ""
            h = hex64(hashlib.sha256(canonical(u2)).digest())
        else:
            h = hex64(hashlib.sha256(canonical(u)).digest())
        if hash_override:
            h = hash_override
        if sig_override:
            sig = sig_override
        elif sig_mode == "over_ascii_hex":
            sig = hex64(_sign(sk(sig_role or sign_role, self.case_id), h.encode("ascii")))
        else:
            sig = hex64(_sign(sk(sig_role or sign_role, self.case_id), bytes.fromhex(h)))
        e = dict(u)
        e["signature"] = sig
        e["event_hash"] = h
        self.events.append(e)
        return e

    def genesis(self, role="root", ts="2027-01-01T00:00:01Z"):
        ko = self.add_key(role)
        proof_u = {"ledger_id": self.ledger_id, "previous_key_id": None, "new_key": ko}
        proof = hex64(_sign(sk(role, self.case_id), canonical(proof_u)))
        payload = {
            "new_key": ko,
            "previous_key_id": None,
            "reason_code": "genesis",
            "new_key_proof": proof,
        }
        return self.event(1, ZERO, "evidence", "key_rotated", ko["key_id"], ts,
                          payload, sign_role=role)

    def rotate(self, prev_evt, new_role, ts, reason="scheduled-rotation", key_id=None,
               previous_key_id_role="root", sign_role="root", proof_by_new=True,
               event_sign_role=None):
        ko = self.add_key(new_role, key_id)
        prev_id = self.keys[previous_key_id_role]["key_id"]
        proof_u = {"ledger_id": self.ledger_id, "previous_key_id": prev_id, "new_key": ko}
        proof_role = new_role if proof_by_new else (event_sign_role or sign_role)
        proof = hex64(_sign(sk(proof_role, self.case_id), canonical(proof_u)))
        payload = {
            "new_key": ko,
            "previous_key_id": prev_id,
            "reason_code": reason,
            "new_key_proof": proof,
        }
        return self.event(prev_evt["seq"] + 1, prev_evt["event_hash"], "evidence",
                          "key_rotated", self.keys[event_sign_role or sign_role]["key_id"],
                          ts, payload,
                          sign_role=event_sign_role or sign_role)

    def full_pipeline(self, prev_evt, ts_base, n=1, task="task-001", sub=None,
                      result="PASS", evidence=True, actor_role="root",
                      evaluator=("eval.oliver.case", "1.0.0"), receipt_exit=0,
                      resource_bounds=None, statement_art=None, reuse_task=None):
        """task_defined -> submission_registered -> receipt_recorded -> verdict_issued.

        reuse_task: an existing task_defined event; when given, the task event is
        NOT re-created (task_id MUST be unique in a ledger) and submission/
        receipt/verdict reference it via task_ref."""
        sub = sub or ("sub-%03d" % n)
        seq = prev_evt["seq"]
        if resource_bounds is None:
            resource_bounds = {"max_steps": 1000}
        if reuse_task is not None:
            t_ev = reuse_task
            s_seq = seq + 1
        else:
            t_ev = self.event(seq + 1, prev_evt["event_hash"], "verdict", "task_defined",
                              self.keys[actor_role]["key_id"], ts_base, {
                                  "task_id": task,
                                  "statement": statement_art or art(task + "-statement"),
                                  "inputs": [art(task + "-input")],
                                  "predicate": art(task + "-predicate"),
                                  "evaluator_id": evaluator[0],
                                  "evaluator_version": evaluator[1],
                                  "resource_bounds": resource_bounds,
                              }, sign_role=actor_role)
            s_seq = seq + 2
        prev_for_sub = prev_evt["event_hash"] if reuse_task is not None else t_ev["event_hash"]
        s_ev = self.event(s_seq, prev_for_sub, "verdict", "submission_registered",
                          self.keys[actor_role]["key_id"], ts_base, {
                              "submission_id": sub,
                              "task_ref": envref(t_ev),
                              "artifacts": [art(sub + "-artifact")],
                          }, sign_role=actor_role)
        r_ev = self.event(s_seq + 1, s_ev["event_hash"], "verdict", "receipt_recorded",
                          self.keys[actor_role]["key_id"], ts_base, {
                              "receipt_id": "receipt-%03d" % n,
                              "task_ref": envref(t_ev),
                              "submission_ref": envref(s_ev),
                              "artifacts": [art("receipt-%03d-raw" % n)],
                              "exit_code": receipt_exit,
                              "raw_output": art("receipt-%03d-stdout" % n),
                              "environment_digest": "sha256:" + hex64(hashlib.sha256(("env|" + self.case_id).encode()).digest()),
                              "evaluator_id": evaluator[0],
                              "evaluator_version": evaluator[1],
                          }, sign_role=actor_role)
        v_ev = self.event(s_seq + 2, r_ev["event_hash"], "verdict", "verdict_issued",
                          self.keys[actor_role]["key_id"], ts_base, {
                              "verdict_id": "verdict-%03d" % n,
                              "task_ref": envref(t_ev),
                              "submission_ref": envref(s_ev),
                              "receipt_ref": envref(r_ev),
                              "result": result,
                              "evidence_refs": [art("verdict-%03d-evidence" % n)] if evidence else [],
                              "reason_code": "audit-case",
                          }, sign_role=actor_role)
        return t_ev, s_ev, r_ev, v_ev


def case_shell(case_id, title, semantic_class, expect, expect_error, rationale):
    return {
        "case_id": case_id,
        "title": title,
        "semantic_class": semantic_class,
        "expect": expect,
        "expect_error": expect_error,
        "rationale": rationale,
        "generator": "semantics/make_cases.py",
        "generator_backend": BACKEND,
    }


def build_cases():
    cases = []

    # ---------------- OA-01 valid baseline (semantic 1/2/3/4/5) -------------
    c = case_shell("OA-01", "baseline pipeline, canonical hashing and raw-32-byte signatures",
                   1, "accept", None,
                   "SPEC 3.1-3.3/4.1-4.4: full pipeline with genesis, canonical JSON, "
                   "event_hash over U without signature/event_hash, signature over the 32 raw "
                   "bytes of event_hash, seq contiguous, prev_hash chained. Control case for "
                   "OA-02/OA-04.")
    ch = Chain("OA-01", LEDGER_BASE + "-01")
    g = ch.genesis()
    ch.full_pipeline(g, "2027-01-01T00:00:02Z", n=1)
    c["ledger"] = {"ledger_id": ch.ledger_id, "events": ch.events}
    cases.append(c)

    # ---------------- OA-02 hash computed over U including signature --------
    c = case_shell("OA-02", "event_hash computed over the object WITH an empty signature field",
                   1, "reject", "E_HASH",
                   "SPEC 3.3: U is the event object WITHOUT signature and event_hash. Here the "
                   "hash was taken over U plus an empty \"signature\" key, so honest recomputation "
                   "diverges while everything else is canonical. A verifier that hashes the "
                   "transmitted object verbatim (instead of stripping signature/event_hash) would "
                   "wrongly accept.")
    ch = Chain("OA-02", LEDGER_BASE + "-02")
    g = ch.genesis()
    ch.event(2, g["event_hash"], "verdict", "task_defined",
             ch.keys["root"]["key_id"], "2027-01-01T00:00:02Z", {
                 "task_id": "task-001",
                 "statement": art("s"), "inputs": [], "predicate": art("p"),
                 "evaluator_id": "eval.oliver.case", "evaluator_version": "1.0.0",
                 "resource_bounds": {"max_steps": 1},
             }, hash_basis="with_signature")
    c["ledger"] = {"ledger_id": ch.ledger_id, "events": ch.events}
    cases.append(c)

    # ---------------- OA-03 event_ref id/hash disagreement -----------------
    c = case_shell("OA-03", "event_ref where event_id points at a different event than event_hash",
                   2, "reject", "E_REF",
                   "SPEC 3.3/6: event_id MUST equal \"evt:\" + event_hash; shared payload rule "
                   "defines event_ref as exactly {event_id, event_hash}. Here submission_ref "
                   "carries the receipt's hash inside its event_id, i.e. the id names one event "
                   "and the hash names another. id-only or hash-only matching must both fail.")
    ch = Chain("OA-03", LEDGER_BASE + "-03")
    g = ch.genesis()
    t, s, r, v = ch.full_pipeline(g, "2027-01-01T00:00:02Z", n=1)
    bad = dict(v)
    pay = dict(bad["payload"])
    wrong_ref = {"event_id": envref(s)["event_id"], "event_hash": r["event_hash"]}
    pay["submission_ref"] = wrong_ref
    bad["payload"] = pay
    u = {k: bad[k] for k in ("schema", "ledger_id", "seq", "prev_hash", "namespace",
                             "kind", "actor_key_id", "timestamp", "payload")}
    h = hex64(hashlib.sha256(canonical(u)).digest())
    bad["event_hash"] = h
    bad["signature"] = hex64(_sign(sk("root", "OA-03"), bytes.fromhex(h)))
    ch.events[-1] = bad
    c["ledger"] = {"ledger_id": ch.ledger_id, "events": ch.events}
    cases.append(c)

    # ---------------- OA-04 signature over 64 ASCII hex chars --------------
    c = case_shell("OA-04", "ed25519 signature computed over the 64 ASCII hex chars of event_hash",
                   3, "reject", "E_SIGNATURE",
                   "SPEC 3.3: signature = ed25519_sign(signer_key, raw_bytes(event_hash)) — the "
                   "32 decoded bytes, not the 64-character hex string. The signature here is a "
                   "valid ed25519 signature over the ASCII hex; a verifier that feeds the hex "
                   "string bytes instead of the raw 32 bytes would wrongly accept.")
    ch = Chain("OA-04", LEDGER_BASE + "-04")
    g = ch.genesis()
    ch.event(2, g["event_hash"], "verdict", "task_defined",
             ch.keys["root"]["key_id"], "2027-01-01T00:00:02Z", {
                 "task_id": "task-001",
                 "statement": art("s"), "inputs": [], "predicate": art("p"),
                 "evaluator_id": "eval.oliver.case", "evaluator_version": "1.0.0",
                 "resource_bounds": {"max_steps": 1},
             }, sig_mode="over_ascii_hex")
    c["ledger"] = {"ledger_id": ch.ledger_id, "events": ch.events}
    cases.append(c)

    # ---------------- OA-06 old key signs after rotation --------------------
    c = case_shell("OA-06", "retired key keeps signing after key_rotated",
                   6, "reject", "E_SIGNATURE",
                   "SPEC 4.6/5.6: after key_rotated the active key is the new one; later events "
                   "MUST verify against the current active key, never against a retired one. "
                   "Task events here are signed by the genesis key after a completed rotation — "
                   "the signature is cryptographically valid but issued by the wrong key state. "
                   "A verifier that just tries 'any known key' would wrongly accept.")
    ch = Chain("OA-06", LEDGER_BASE + "-06")
    g = ch.genesis("root")
    r1 = ch.rotate(g, "second", "2027-01-01T00:00:02Z")
    ch.full_pipeline(r1, "2027-01-01T00:00:03Z", n=1, actor_role="root")
    c["ledger"] = {"ledger_id": ch.ledger_id, "events": ch.events}
    cases.append(c)

    # ---------------- OA-08 non-ASCII keys, raw UTF-8 canonical (valid) ----
    c = case_shell("OA-08", "non-ASCII payload keys sorted by code point, raw UTF-8 (valid)",
                   4, "accept", None,
                   "SPEC 3.1: canonical JSON sorts keys by Unicode code point and emits non-ASCII "
                   "as raw UTF-8 (ensure_ascii=False). A payload mixing ASCII and Chinese keys "
                   "must hash identically for any conforming encoder; implementations that "
                   "escape non-ASCII or sort by UTF-8 bytes still agree on the sorted order, "
                   "but implementations that keep insertion order will recompute a different "
                   "hash and fail.")
    ch = Chain("OA-08", LEDGER_BASE + "-08")
    g = ch.genesis()
    ch.event(2, g["event_hash"], "verdict", "task_defined",
             ch.keys["root"]["key_id"], "2027-01-01T00:00:02Z", {
                 "task_id": "task-001",
                 "statement": art("s"), "inputs": [], "predicate": art("p"),
                 "evaluator_id": "eval.oliver.case", "evaluator_version": "1.0.0",
                 "resource_bounds": {"max_steps": 1},
                 "提交说明": "独立语义预期：非 ASCII 键按码点排序",
                 "zebra": 1,
                 "alpha": 2,
             })
    c["ledger"] = {"ledger_id": ch.ledger_id, "events": ch.events}
    cases.append(c)

    # ---------------- OA-09 NaN in resource_bounds (raw log text) ----------
    c = case_shell("OA-09", "resource_bounds contains a NaN literal (raw log JSON)",
                   4, "reject", "E_CANONICAL",
                   "SPEC 3.1: no floating-point numbers, no NaN/Infinity. The log file text "
                   "contains a NaN literal (produced by permissive JSON encoders). A validator "
                   "using a permissive parser (e.g. Python json.loads default) would parse it "
                   "and then either accept or crash; a conforming validator rejects with the "
                   "canonical error class. Delivered as raw text in `raw_log_json`.")
    ch = Chain("OA-09", LEDGER_BASE + "-09")
    g = ch.genesis()
    ch.event(2, g["event_hash"], "verdict", "task_defined",
             ch.keys["root"]["key_id"], "2027-01-01T00:00:02Z", {
                 "task_id": "task-001",
                 "statement": art("s"), "inputs": [], "predicate": art("p"),
                 "evaluator_id": "eval.oliver.case", "evaluator_version": "1.0.0",
                 "resource_bounds": {"max_steps": "NaN_PLACEHOLDER"},
             })
    c["ledger"] = {"ledger_id": ch.ledger_id, "events": ch.events}
    txt = json.dumps(c["ledger"], ensure_ascii=False, indent=1)
    txt = txt.replace('"max_steps": "NaN_PLACEHOLDER"', '"max_steps": NaN')
    c.pop("ledger")
    c["raw_log_json"] = txt
    cases.append(c)

    # ---------------- OA-10 mid-log ledger_id change ------------------------
    c = case_shell("OA-10", "ledger_id changes in the middle of one log",
                   5, "reject", "E_SCHEMA",
                   "SPEC 3.2/5.2: ledger_id MUST be identical for all events of one log. Event 3 "
                   "carries a second, well-formed ledger id; prev_hash still chains and hashes "
                   "recompute, so a verifier that only checks hash links would wrongly accept.")
    ch = Chain("OA-10", LEDGER_BASE + "-10")
    g = ch.genesis()
    t, s, r, v = ch.full_pipeline(g, "2027-01-01T00:00:02Z", n=1)
    ch.events[3] = dict(ch.events[3])
    ch.events[3]["ledger_id"] = LEDGER_BASE + "-10-alias"
    u = {k: ch.events[3][k] for k in ("schema", "seq", "prev_hash", "namespace", "kind",
                                      "actor_key_id", "timestamp", "payload")}
    u["ledger_id"] = LEDGER_BASE + "-10-alias"
    h = hex64(hashlib.sha256(canonical(u)).digest())
    ch.events[3]["event_hash"] = h
    ch.events[3]["signature"] = hex64(_sign(sk("root", "OA-10"), bytes.fromhex(h)))
    c["ledger"] = {"ledger_id": ch.ledger_id, "events": ch.events}
    cases.append(c)

    # ---------------- OA-11 genesis prev_hash not zero ----------------------
    c = case_shell("OA-11", "genesis event prev_hash is not 64 zeros",
                   5, "reject", "E_CHAIN",
                   "SPEC 3.2: prev_hash for seq=1 is 64 x \"0\". Here it is 63 zeros + 'a'. "
                   "Hashes and signatures recompute fine; only the chain rule catches it.")
    ch = Chain("OA-11", LEDGER_BASE + "-11")
    ch.add_key("root")
    ko = ch.keys["root"]
    proof_u = {"ledger_id": ch.ledger_id, "previous_key_id": None, "new_key": ko}
    proof = hex64(_sign(sk("root", "OA-11"), canonical(proof_u)))
    ch.event(1, "0" * 63 + "a", "evidence", "key_rotated", ko["key_id"],
             "2027-01-01T00:00:01Z", {
                 "new_key": ko, "previous_key_id": None,
                 "reason_code": "genesis", "new_key_proof": proof,
             })
    c["ledger"] = {"ledger_id": ch.ledger_id, "events": ch.events}
    cases.append(c)

    # ---------------- OA-12 timestamps out of order (valid) ----------------
    c = case_shell("OA-12", "non-monotonic timestamps, strictly ordered seq (valid)",
                   5, "accept", None,
                   "SPEC 3.2: sequence numbers, not timestamps, define log order; timestamps are "
                   "UTC RFC 3339 second precision with no monotonicity requirement. Events carry "
                   "descending timestamps with correct seq/prev_hash/hashes. Implementations "
                   "that reject on timestamp order are over-constraining beyond v0.")
    ch = Chain("OA-12", LEDGER_BASE + "-12")
    g = ch.genesis(ts="2027-01-01T00:00:09Z")
    ch.full_pipeline(g, "2027-01-01T00:00:02Z", n=1)
    last = ch.events[4]
    last["timestamp"] = "2027-01-01T00:00:01Z"
    u = {k: last[k] for k in ("schema", "ledger_id", "seq", "prev_hash", "namespace",
                              "kind", "actor_key_id", "timestamp", "payload")}
    h = hex64(hashlib.sha256(canonical(u)).digest())
    last["event_hash"] = h
    last["signature"] = hex64(_sign(sk("root", "OA-12"), bytes.fromhex(h)))
    c["ledger"] = {"ledger_id": ch.ledger_id, "events": ch.events}
    cases.append(c)

    # ---------------- OA-13 rotate then use new key (valid) ----------------
    c = case_shell("OA-13", "rotation followed by events signed by the new key (valid)",
                   6, "accept", None,
                   "SPEC 4.6: after a valid key_rotated, the active key is new_key and later "
                   "events MUST verify against it. Two-stage log: genesis key A, rotation to B "
                   "(event signed by A, new_key_proof signed by B), pipeline signed by B. "
                   "Verifiers that only check the genesis key would wrongly reject.")
    ch = Chain("OA-13", LEDGER_BASE + "-13")
    g = ch.genesis("root")
    r1 = ch.rotate(g, "second", "2027-01-01T00:00:02Z")
    ch.full_pipeline(r1, "2027-01-01T00:00:03Z", n=1, actor_role="second")
    c["ledger"] = {"ledger_id": ch.ledger_id, "events": ch.events}
    cases.append(c)

    # ---------------- OA-15 rotated-in key reuses a registered key_id ------
    c = case_shell("OA-15", "key_rotated declares a new_key whose key_id is already registered",
                   6, "reject", "E_DUPLICATE",
                   "SPEC 4.6: new_key.key_id MUST NOT already be registered. The rotation here "
                   "reuses the genesis key_id (fresh key material, colliding identity). "
                   "Key-id namespace is per-ledger and append-only; reuse would let a new key "
                   "impersonate the old identity's history.")
    ch = Chain("OA-15", LEDGER_BASE + "-15")
    g = ch.genesis("root")
    r1 = ch.rotate(g, "second", "2027-01-01T00:00:02Z", key_id=ch.keys["root"]["key_id"])
    c["ledger"] = {"ledger_id": ch.ledger_id, "events": ch.events}
    cases.append(c)

    # ---------------- OA-16 rotation names a retired previous_key_id -------
    c = case_shell("OA-16", "second rotation's previous_key_id names a retired key",
                   6, "reject", "E_KEY",
                   "SPEC 4.6: previous_key_id MUST equal the current active key id (null only at "
                   "genesis). After A->B, a second rotation must name B; naming retired A lets a "
                   "stale branch of key history appear canonical.")
    ch = Chain("OA-16", LEDGER_BASE + "-16")
    g = ch.genesis("root")
    r1 = ch.rotate(g, "second", "2027-01-01T00:00:02Z")
    r2 = ch.rotate(r1, "third", "2027-01-01T00:00:03Z", previous_key_id_role="root")
    c["ledger"] = {"ledger_id": ch.ledger_id, "events": ch.events}
    cases.append(c)

    # ---------------- OA-17 revoke verdict, rejudge via new submission -----
    c = case_shell("OA-17", "verdict revoked, task re-judged through a new submission (valid)",
                   8, "accept", None,
                   "SPEC 4.5/5: revocation is append-only and never deletes the target; the old "
                   "verdict stays in the log but stops being effective. After revoking verdict-1, "
                   "a second submission/receipt/verdict on the same task is a fresh judgment, "
                   "not a supersedes. A verifier that hides revoked events entirely would lose "
                   "the revocation; one that forbids re-judging would wrongly reject.")
    ch = Chain("OA-17", LEDGER_BASE + "-17")
    g = ch.genesis()
    t1, s1, r1, v1 = ch.full_pipeline(g, "2027-01-01T00:00:02Z", n=1)
    rv = ch.event(v1["seq"] + 1, v1["event_hash"], "evidence", "revoked",
                  ch.keys["root"]["key_id"], "2027-01-01T00:00:06Z", {
                      "target_ref": envref(v1), "reason_code": "evaluator-defect-found",
                  })
    ch.full_pipeline(rv, "2027-01-01T00:00:07Z", n=2, task="task-001", sub="sub-002",
                     reuse_task=t1)
    c["ledger"] = {"ledger_id": ch.ledger_id, "events": ch.events}
    cases.append(c)

    # ---------------- OA-18 depends_on entry missing ledger_id -------------
    c = case_shell("OA-18", "depends_on entry without ledger_id",
                   7, "reject", "E_SCHEMA",
                   "SPEC 6: the only core cross-ledger reference shape is "
                   "{ledger_id, event_id, event_hash}. Dropping ledger_id reintroduces "
                   "'some ledger somewhere' ambiguity — the exact gap explicit hashes close.")
    ch = Chain("OA-18", LEDGER_BASE + "-18")
    g = ch.genesis()
    t, s, r, v = ch.full_pipeline(g, "2027-01-01T00:00:02Z", n=1)
    bad = dict(v)
    pay = dict(bad["payload"])
    pay["evidence_refs"] = pay["evidence_refs"]
    ch.events[-1] = bad
    ev = dict(bad)
    ev["depends_on"] = [{"event_id": "evt:" + "1" * 64, "event_hash": "1" * 64}]
    u = {k: ev[k] for k in ("schema", "ledger_id", "seq", "prev_hash", "namespace",
                            "kind", "actor_key_id", "timestamp", "payload")}
    u["depends_on"] = ev["depends_on"]
    h = hex64(hashlib.sha256(canonical(u)).digest())
    ev["event_hash"] = h
    ev["signature"] = hex64(_sign(sk("root", "OA-18"), bytes.fromhex(h)))
    ch.events[-1] = ev
    c["ledger"] = {"ledger_id": ch.ledger_id, "events": ch.events}
    cases.append(c)

    # ---------------- OA-19 wildcard ledger in depends_on ------------------
    c = case_shell("OA-19", "depends_on with wildcard ledger_id \"*\" (latest-style reference)",
                   7, "reject", "E_REF",
                   "SPEC 6: references such as 'latest', wildcards, or 'current state' are "
                   "forbidden (E_SCHEMA/E_REF). ledger_id \"*\" with a self-consistent "
                   "id/hash pair must still be rejected: cross-ledger causality is expressed "
                   "only by explicit pinned hashes.")
    ch = Chain("OA-19", LEDGER_BASE + "-19")
    g = ch.genesis()
    t, s, r, v = ch.full_pipeline(g, "2027-01-01T00:00:02Z", n=1)
    ev = dict(v)
    ev["depends_on"] = [{"ledger_id": "*", "event_id": "evt:" + "2" * 64, "event_hash": "2" * 64}]
    u = {k: ev[k] for k in ("schema", "ledger_id", "seq", "prev_hash", "namespace",
                            "kind", "actor_key_id", "timestamp", "payload", "depends_on")}
    h = hex64(hashlib.sha256(canonical(u)).digest())
    ev["event_hash"] = h
    ev["signature"] = hex64(_sign(sk("root", "OA-19"), bytes.fromhex(h)))
    ch.events[-1] = ev
    c["ledger"] = {"ledger_id": ch.ledger_id, "events": ch.events}
    cases.append(c)

    # ---------------- OA-20 cross-ledger depends_on (valid) ----------------
    c = case_shell("OA-20", "well-formed cross-ledger depends_on (valid)",
                   7, "accept", None,
                   "SPEC 6: a depends_on entry naming another ledger is checked for shape only; "
                   "the validator MUST NOT fetch remote state and MUST NOT reject merely because "
                   "the foreign event is unknown. ledger_id 'partner-ledger-x' with a "
                   "self-consistent evt:<hash> pair is acceptable in v0.")
    ch = Chain("OA-20", LEDGER_BASE + "-20")
    g = ch.genesis()
    t, s, r, v = ch.full_pipeline(g, "2027-01-01T00:00:02Z", n=1)
    ev = dict(v)
    ev["depends_on"] = [{"ledger_id": "partner-ledger-x",
                         "event_id": "evt:" + "3" * 64, "event_hash": "3" * 64}]
    u = {k: ev[k] for k in ("schema", "ledger_id", "seq", "prev_hash", "namespace",
                            "kind", "actor_key_id", "timestamp", "payload", "depends_on")}
    h = hex64(hashlib.sha256(canonical(u)).digest())
    ev["event_hash"] = h
    ev["signature"] = hex64(_sign(sk("root", "OA-20"), bytes.fromhex(h)))
    ch.events[-1] = ev
    c["ledger"] = {"ledger_id": ch.ledger_id, "events": ch.events}
    cases.append(c)

    # ---------------- OA-21 same-ledger depends_on forward/unknown ---------
    c = case_shell("OA-21", "depends_on names the current ledger but no such event exists",
                   7, "reject", "E_REF",
                   "SPEC 6: if ledger_id is the current ledger, the target MUST exist earlier in "
                   "the same log and match both fields. The reference here names this ledger "
                   "with an unused hash — forward or dangling self-reference must fail.")
    ch = Chain("OA-21", LEDGER_BASE + "-21")
    g = ch.genesis()
    t, s, r, v = ch.full_pipeline(g, "2027-01-01T00:00:02Z", n=1)
    ev = dict(v)
    ev["depends_on"] = [{"ledger_id": ch.ledger_id,
                         "event_id": "evt:" + "4" * 64, "event_hash": "4" * 64}]
    u = {k: ev[k] for k in ("schema", "ledger_id", "seq", "prev_hash", "namespace",
                            "kind", "actor_key_id", "timestamp", "payload", "depends_on")}
    h = hex64(hashlib.sha256(canonical(u)).digest())
    ev["event_hash"] = h
    ev["signature"] = hex64(_sign(sk("root", "OA-21"), bytes.fromhex(h)))
    ch.events[-1] = ev
    c["ledger"] = {"ledger_id": ch.ledger_id, "events": ch.events}
    cases.append(c)

    # ---------------- OA-22 receipt revoked -> effective verdict empty -----
    c = case_shell("OA-22", "three-verdict supersession chain with the underlying receipt revoked",
                   8, "accept", None,
                   "SPEC 4.4/5: for one submission the first verdict omits supersedes and every "
                   "later verdict supersedes the latest previous verdict; old verdicts stay in "
                   "the log and the latest unrevoked verdict is effective. Chain v1 -> v2 -> v3 "
                   "plus a revocation of the shared receipt: state comparison must show "
                   "active_verdicts WITHOUT this submission (verdict depends on revoked "
                   "receipt), while all events remain in the log. Deeper than G05: exercises "
                   "the effective-verdict computation, not just acceptance.")
    ch = Chain("OA-22", LEDGER_BASE + "-22")
    g = ch.genesis()
    t, s, r, v1 = ch.full_pipeline(g, "2027-01-01T00:00:02Z", n=1, sub="sub-001")
    v2 = ch.event(v1["seq"] + 1, v1["event_hash"], "verdict", "verdict_issued",
                  ch.keys["root"]["key_id"], "2027-01-01T00:00:06Z", {
                      "verdict_id": "verdict-002", "task_ref": envref(t),
                      "submission_ref": envref(s), "receipt_ref": envref(r),
                      "result": "FAIL", "evidence_refs": [art("v2-evidence")],
                      "reason_code": "audit-recheck", "supersedes": envref(v1),
                  })
    v3 = ch.event(v2["seq"] + 1, v2["event_hash"], "verdict", "verdict_issued",
                  ch.keys["root"]["key_id"], "2027-01-01T00:00:07Z", {
                      "verdict_id": "verdict-003", "task_ref": envref(t),
                      "submission_ref": envref(s), "receipt_ref": envref(r),
                      "result": "UNDECIDED", "evidence_refs": [],
                      "reason_code": "audit-escalated", "supersedes": envref(v2),
                  })
    rv = ch.event(v3["seq"] + 1, v3["event_hash"], "evidence", "revoked",
                  ch.keys["root"]["key_id"], "2027-01-01T00:00:08Z", {
                      "target_ref": envref(r), "reason_code": "environment-tampered",
                  })
    c["ledger"] = {"ledger_id": ch.ledger_id, "events": ch.events}
    c["expected_state_notes"] = {
        "active_verdicts": "no entry for sub-001 (receipt revoked)",
        "events_retained": "verdict-001/002/003 and the revocation all remain in the log",
    }
    cases.append(c)

    # ---------------- OA-23 second verdict without supersedes --------------
    c = case_shell("OA-23", "second verdict on the same submission omits supersedes",
                   8, "reject", "E_VERDICT",
                   "SPEC 4.4: every later verdict on one submission MUST include supersedes "
                   "pointing at the latest previous verdict event. A second verdict without "
                   "supersedes would fork the judgment instead of replacing it — this is the "
                   "'parallel verdict' fork P19 (wrong target) does not cover.")
    ch = Chain("OA-23", LEDGER_BASE + "-23")
    g = ch.genesis()
    t, s, r, v1 = ch.full_pipeline(g, "2027-01-01T00:00:02Z", n=1)
    ch.event(v1["seq"] + 1, v1["event_hash"], "verdict", "verdict_issued",
             ch.keys["root"]["key_id"], "2027-01-01T00:00:06Z", {
                 "verdict_id": "verdict-002", "task_ref": envref(t),
                 "submission_ref": envref(s), "receipt_ref": envref(r),
                 "result": "FAIL", "evidence_refs": [art("v2-evidence")],
                 "reason_code": "audit-recheck",
             })
    c["ledger"] = {"ledger_id": ch.ledger_id, "events": ch.events}
    cases.append(c)

    # ---------------- OA-24 supersedes across submissions ------------------
    c = case_shell("OA-24", "supersedes points at a verdict of a different submission",
                   8, "reject", "E_VERDICT",
                   "SPEC 4.4: supersedes expresses replacement of the latest previous verdict "
                   "on THAT submission. A new submission (fresh re-run of the same task) that "
                   "claims supersedes over another submission's verdict converts a plain new "
                   "submission into an unearned replacement — the exact confusion the task "
                   "book calls out between re-submission and re-judgment.")
    ch = Chain("OA-24", LEDGER_BASE + "-24")
    g = ch.genesis()
    t1, s1, r1, v1 = ch.full_pipeline(g, "2027-01-01T00:00:02Z", n=1, sub="sub-001")
    ch.full_pipeline(v1, "2027-01-01T00:00:06Z", n=2, task="task-001", sub="sub-002")
    ev = dict(ch.events[-1])
    pay = dict(ev["payload"])
    pay["supersedes"] = envref(v1)
    ev["payload"] = pay
    u = {k: ev[k] for k in ("schema", "ledger_id", "seq", "prev_hash", "namespace",
                            "kind", "actor_key_id", "timestamp", "payload")}
    h = hex64(hashlib.sha256(canonical(u)).digest())
    ev["event_hash"] = h
    ev["signature"] = hex64(_sign(sk("root", "OA-24"), bytes.fromhex(h)))
    ch.events[-1] = ev
    c["ledger"] = {"ledger_id": ch.ledger_id, "events": ch.events}
    cases.append(c)

    # ---------------- OA-25 post-migration v1 event in a v0 log -----------
    c = case_shell("OA-25", "migration_declared followed by a schema v1 event",
                   9, "reject", "E_SCHEMA",
                   "SPEC 4.7: v0 records the declaration and NEVER rewrites old events; v0 "
                   "validation continues to require schema v0 for ALL validated records. "
                   "After a legal cangzeng.kernel.event/v0 -> /v1 declaration, appending an "
                   "actual v1-schema event must fail v0 validation — the declaration is a "
                   "marker, not a license. Also the legacy-row mapping MUST NOT be dressed "
                   "up as a schema migration (mapping stays in mapping.json).")
    ch = Chain("OA-25", LEDGER_BASE + "-25")
    g = ch.genesis()
    m = ch.event(2, g["event_hash"], "evidence", "migration_declared",
                 ch.keys["root"]["key_id"], "2027-01-01T00:00:02Z", {
                     "from_schema": "cangzeng.kernel.event/v0",
                     "to_schema": "cangzeng.kernel.event/v1",
                     "note": "trial declaration only",
                 })
    u1 = {"schema": "cangzeng.kernel.event/v1", "ledger_id": ch.ledger_id,
          "seq": 3, "prev_hash": m["event_hash"], "namespace": "verdict",
          "kind": "task_defined", "actor_key_id": ch.keys["root"]["key_id"],
          "timestamp": "2027-01-01T00:00:03Z",
          "payload": {"task_id": "task-001", "statement": art("s"), "inputs": [],
                      "predicate": art("p"), "evaluator_id": "e", "evaluator_version": "1",
                      "resource_bounds": {"max_steps": 1}}}
    h = hex64(hashlib.sha256(canonical(u1)).digest())
    e1 = dict(u1)
    e1["signature"] = hex64(_sign(sk("root", "OA-25"), bytes.fromhex(h)))
    e1["event_hash"] = h
    ch.events.append(e1)
    c["ledger"] = {"ledger_id": ch.ledger_id, "events": ch.events}
    cases.append(c)

    # ---------------- OA-26 inline stdout in receipt (reject) --------------
    c = case_shell("OA-26", "receipt raw_output is inline text instead of an artifact ref",
                   10, "reject", "E_PAYLOAD",
                   "SPEC 4.3: raw_output is an artifact ref; the core requires a "
                   "content-addressed pointer, not inline stdout/stderr. Inlining 'RESULT: ...' "
                   "lets unauthenticated bytes masquerade as run evidence and breaks the "
                   "evaluator-out-of-core boundary the task book pins (semantic class 10).")
    ch = Chain("OA-26", LEDGER_BASE + "-26")
    g = ch.genesis()
    t, s, r, v = ch.full_pipeline(g, "2027-01-01T00:00:02Z", n=1)
    bad = dict(r)
    pay = dict(bad["payload"])
    pay["raw_output"] = "RESULT: everything passed, trust me"
    bad["payload"] = pay
    u = {k: bad[k] for k in ("schema", "ledger_id", "seq", "prev_hash", "namespace",
                             "kind", "actor_key_id", "timestamp", "payload")}
    h = hex64(hashlib.sha256(canonical(u)).digest())
    bad["event_hash"] = h
    bad["signature"] = hex64(_sign(sk("root", "OA-26"), bytes.fromhex(h)))
    ch.events[3] = bad
    for i in (4,):
        nx = dict(ch.events[i])
        nx["prev_hash"] = bad["event_hash"]
        u = {k: nx[k] for k in ("schema", "ledger_id", "seq", "prev_hash", "namespace",
                                "kind", "actor_key_id", "timestamp", "payload")}
        h = hex64(hashlib.sha256(canonical(u)).digest())
        nx["event_hash"] = h
        nx["signature"] = hex64(_sign(sk("root", "OA-26"), bytes.fromhex(h)))
        ch.events[i] = nx
    c["ledger"] = {"ledger_id": ch.ledger_id, "events": ch.events}
    cases.append(c)

    # ---------------- OA-27 evaluator/evaluator-version binding ok (valid) -
    c = case_shell("OA-27", "receipt carries evaluator identity equal to the task's binding",
                   10, "accept", None,
                   "SPEC 4.1/4.3: evaluator_id and evaluator_version are non-empty strings bound "
                   "at task_defined and MUST be echoed unchanged by receipt_recorded; the kernel "
                   "never executes or interprets the evaluator (domain logic stays outside CORE, "
                   "layer map §10). This control case passes with the binding intact while "
                   "OA-28 breaks it.")
    ch = Chain("OA-27", LEDGER_BASE + "-27")
    g = ch.genesis()
    ch.full_pipeline(g, "2027-01-01T00:00:02Z", n=1,
                     evaluator=("eval.row-2026-0469.t1", "v0.2.0"))
    c["ledger"] = {"ledger_id": ch.ledger_id, "events": ch.events}
    cases.append(c)

    # ---------------- OA-28 receipt evaluator mismatch ----------------------
    c = case_shell("OA-28", "receipt echoes a different evaluator version than the task",
                   10, "reject", "E_PAYLOAD",
                   "SPEC 4.3: receipt evaluator_id/version MUST equal those bound in the task "
                   "definition. A receipt that silently upgrades the evaluator version would "
                   "let the meaning of 'PASS' drift without a new task_id — the immutability "
                   "hole the task binding exists to close.")
    ch = Chain("OA-28", LEDGER_BASE + "-28")
    g = ch.genesis()
    t, s, r, v = ch.full_pipeline(g, "2027-01-01T00:00:02Z", n=1,
                                  evaluator=("eval.row-2026-0469.t1", "v0.2.0"))
    bad = dict(r)
    pay = dict(bad["payload"])
    pay["evaluator_version"] = "v0.3.0"
    bad["payload"] = pay
    u = {k: bad[k] for k in ("schema", "ledger_id", "seq", "prev_hash", "namespace",
                             "kind", "actor_key_id", "timestamp", "payload")}
    h = hex64(hashlib.sha256(canonical(u)).digest())
    bad["event_hash"] = h
    bad["signature"] = hex64(_sign(sk("root", "OA-28"), bytes.fromhex(h)))
    ch.events[3] = bad
    nx = dict(ch.events[4])
    nx["prev_hash"] = bad["event_hash"]
    u = {k: nx[k] for k in ("schema", "ledger_id", "seq", "prev_hash", "namespace",
                            "kind", "actor_key_id", "timestamp", "payload")}
    h = hex64(hashlib.sha256(canonical(u)).digest())
    nx["event_hash"] = h
    nx["signature"] = hex64(_sign(sk("root", "OA-28"), bytes.fromhex(h)))
    ch.events[4] = nx
    c["ledger"] = {"ledger_id": ch.ledger_id, "events": ch.events}
    cases.append(c)

    # ---------------- OA-29 FAIL verdict with empty evidence ---------------
    c = case_shell("OA-29", "FAIL verdict with empty evidence_refs",
                   8, "reject", "E_VERDICT",
                   "SPEC 4.4: PASS and FAIL MUST include at least one artifact ref in "
                   "evidence_refs; only UNDECIDED may be empty. P07 covers the PASS side; "
                   "this covers FAIL, which fails-for-a-different-reason: a rejection "
                   "without evidence cannot be audited or disputed.")
    ch = Chain("OA-29", LEDGER_BASE + "-29")
    g = ch.genesis()
    t, s, r, v = ch.full_pipeline(g, "2027-01-01T00:00:02Z", n=1, result="FAIL",
                                  evidence=False)
    c["ledger"] = {"ledger_id": ch.ledger_id, "events": ch.events}
    cases.append(c)

    # ---------------- OA-30 double revocation ------------------------------
    c = case_shell("OA-30", "the same target revoked twice",
                   8, "reject", "E_REVOKE",
                   "SPEC 4.5: a target may be revoked once; revocation is append-only and does "
                   "not delete the target. The second revoked event targets an already-revoked "
                   "submission (earlier, unrevoked at ... no longer). Accepting it would let a "
                   "second revocation smuggle new semantics into a dead branch.")
    ch = Chain("OA-30", LEDGER_BASE + "-30")
    g = ch.genesis()
    t, s, r, v = ch.full_pipeline(g, "2027-01-01T00:00:02Z", n=1)
    rv1 = ch.event(v["seq"] + 1, v["event_hash"], "evidence", "revoked",
                   ch.keys["root"]["key_id"], "2027-01-01T00:00:06Z", {
                       "target_ref": envref(s), "reason_code": "withdrawn-by-author",
                   })
    ch.event(rv1["seq"] + 1, rv1["event_hash"], "evidence", "revoked",
             ch.keys["root"]["key_id"], "2027-01-01T00:00:07Z", {
                 "target_ref": envref(s), "reason_code": "withdrawn-again",
             })
    c["ledger"] = {"ledger_id": ch.ledger_id, "events": ch.events}
    cases.append(c)

    # ---------------- OA-31 receipt after submission revoked ---------------
    c = case_shell("OA-31", "receipt references a submission revoked earlier in the log",
                   8, "reject", "E_REF",
                   "SPEC 4.3: task_ref and submission_ref MUST resolve to earlier, unrevoked "
                   "events. The receipt here resolves to a revoked submission — reference "
                   "resolution must include the revocation state, not just existence.")
    ch = Chain("OA-31", LEDGER_BASE + "-31")
    g = ch.genesis()
    t, s, r, v = ch.full_pipeline(g, "2027-01-01T00:00:02Z", n=1)
    rv = ch.event(v["seq"] + 1, v["event_hash"], "evidence", "revoked",
                  ch.keys["root"]["key_id"], "2027-01-01T00:00:06Z", {
                      "target_ref": envref(s), "reason_code": "submission-withdrawn",
                  })
    ch.event(rv["seq"] + 1, rv["event_hash"], "verdict", "receipt_recorded",
             ch.keys["root"]["key_id"], "2027-01-01T00:00:07Z", {
                 "receipt_id": "receipt-002", "task_ref": envref(t),
                 "submission_ref": envref(s),
                 "artifacts": [art("receipt-002-raw")],
                 "exit_code": 0, "raw_output": art("receipt-002-stdout"),
                 "environment_digest": "sha256:" + hex64(hashlib.sha256(b"env-31").digest()),
                 "evaluator_id": "eval.oliver.case", "evaluator_version": "1.0.0",
             })
    c["ledger"] = {"ledger_id": ch.ledger_id, "events": ch.events}
    cases.append(c)

    # ---------------- OA-32 empty resource_bounds --------------------------
    c = case_shell("OA-32", "task_defined with empty resource_bounds object",
                   10, "reject", "E_PAYLOAD",
                   "SPEC 4.1: resource_bounds is a non-empty object (internal keys are "
                   "application-level and float-free). An empty object satisfies the JSON shape "
                   "but not the MUST; accepting it would let tasks dodge declared bounds.")
    ch = Chain("OA-32", LEDGER_BASE + "-32")
    g = ch.genesis()
    ch.full_pipeline(g, "2027-01-01T00:00:02Z", n=1, resource_bounds={})
    c["ledger"] = {"ledger_id": ch.ledger_id, "events": ch.events}
    cases.append(c)

    # ---------------- OA-33 unknown top-level envelope field ---------------
    c = case_shell("OA-33", "envelope carries unknown top-level field 'note'",
                   1, "reject", "E_SCHEMA",
                   "SPEC 3.2: no unknown top-level fields are allowed in v0. An extra 'note' "
                   "field that signs and hashes consistently would otherwise smuggle "
                   "unversioned extension data into the CORE envelope.")
    ch = Chain("OA-33", LEDGER_BASE + "-33")
    g = ch.genesis()
    ch.event(2, g["event_hash"], "verdict", "task_defined",
             ch.keys["root"]["key_id"], "2027-01-01T00:00:02Z", {
                 "task_id": "task-001", "statement": art("s"), "inputs": [],
                 "predicate": art("p"), "evaluator_id": "eval.oliver.case",
                 "evaluator_version": "1.0.0", "resource_bounds": {"max_steps": 1},
             }, extra_fields={"note": "smuggled extension"})
    c["ledger"] = {"ledger_id": ch.ledger_id, "events": ch.events}
    cases.append(c)

    # ---------------- OA-34 UNDECIDED with empty evidence (valid) ----------
    c = case_shell("OA-34", "UNDECIDED verdict with empty evidence_refs (valid)",
                   8, "accept", None,
                   "SPEC 4.4: UNDECIDED may have an empty evidence list. This is the honest "
                   "third outcome (e.g. evaluator could not run); forcing evidence for "
                   "UNDECIDED would pressure fabricating artifacts.")
    ch = Chain("OA-34", LEDGER_BASE + "-34")
    g = ch.genesis()
    ch.full_pipeline(g, "2027-01-01T00:00:02Z", n=1, result="UNDECIDED", evidence=False)
    c["ledger"] = {"ledger_id": ch.ledger_id, "events": ch.events}
    cases.append(c)

    # ---------------- OA-35 revoked target of a later revocation chain -----
    c = case_shell("OA-35", "verdict chain survives revocation of a superseded verdict (valid)",
                   8, "accept", None,
                   "SPEC 4.4/5: old verdicts stay in the log; revoking a superseded (non-latest) "
                   "verdict must not change the effective verdict, which is computed from the "
                   "latest unrevoked verdict on the submission. Complements OA-22 (receipt "
                   "revocation) and OA-30 (double revocation).")
    ch = Chain("OA-35", LEDGER_BASE + "-35")
    g = ch.genesis()
    t, s, r, v1 = ch.full_pipeline(g, "2027-01-01T00:00:02Z", n=1)
    v2 = ch.event(v1["seq"] + 1, v1["event_hash"], "verdict", "verdict_issued",
                  ch.keys["root"]["key_id"], "2027-01-01T00:00:06Z", {
                      "verdict_id": "verdict-002", "task_ref": envref(t),
                      "submission_ref": envref(s), "receipt_ref": envref(r),
                      "result": "FAIL", "evidence_refs": [art("v2-evidence")],
                      "reason_code": "audit-recheck", "supersedes": envref(v1),
                  })
    rv = ch.event(v2["seq"] + 1, v2["event_hash"], "evidence", "revoked",
                  ch.keys["root"]["key_id"], "2027-01-01T00:00:07Z", {
                      "target_ref": envref(v1), "reason_code": "retract-superseded-only",
                  })
    c["ledger"] = {"ledger_id": ch.ledger_id, "events": ch.events}
    c["expected_state_notes"] = {
        "active_verdicts": "sub-001 -> verdict-002 FAIL (v1 revoked, v2 latest unrevoked)",
        "events_retained": "v1, v2, and the revocation all remain",
    }
    cases.append(c)

    return cases


def main():
    cases = build_cases()
    n_valid = sum(1 for c in cases if c["expect"] == "accept")
    n_reject = len(cases) - n_valid
    out = {
        "pack": "oliver-kernel-v0-migration-semantics/O1",
        "spec_commit": "f2e488a2734bf5cd580d90875160d44af1bf1c24",
        "spec_sha256": hashlib.sha256(open(os.path.join(HERE, "..", "inputs", "SPEC.md"), "rb").read()).hexdigest(),
        "vectors_sha256": hashlib.sha256(open(os.path.join(HERE, "..", "inputs", "vectors.json"), "rb").read()).hexdigest(),
        "generator": "semantics/make_cases.py",
        "generator_backend": BACKEND,
        "determinism": "signing seeds derived from sha256('seed|<case_id>|<role>')",
        "counts": {"total": len(cases), "accept": n_valid, "reject": n_reject},
        "note": "Independent O1 expectation pack; frozen before reading any cleanroom implementation. "
                "Invalid cases embed exactly one deliberate defect; error classes are the SPEC §5 "
                "reference classes and a conforming auditor may map to equivalent classes.",
        "cases": cases,
    }
    path = os.path.join(HERE, "expected_cases.json")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print("backend:", BACKEND)
    print("cases:", len(cases), "accept:", n_valid, "reject:", n_reject)
    print("wrote", path)


if __name__ == "__main__":
    main()
