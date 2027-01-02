#!/usr/bin/env python3
"""check_cases.py — Oliver's independent v0 log validator (O1 tool).

Usage:
  python3 semantics/check_cases.py semantics/expected_cases.json [--out report.json]

This is an INDEPENDENT re-implementation of the SPEC v0 validation order
(kernel/v0/SPEC.md §5) written BEFORE reading any cleanroom implementation.
Purposes:
  1. shape/self-consistency gate over the O1 expectation pack (every case's
     stated expect/expect_error must match what this validator observes);
  2. reusable cross-check replay engine for O3 (legacy replay) and O4
     (minimal external trial).

Scope guard: this file is Oliver's own checker. It never substitutes for the
implementation under audit (O2) and never rewrites a frozen expectation.

Error classes follow SPEC §5 (reference classes); where several classes could
arguably apply, the one emitted is the FIRST matching rule in the §5 order.
"""
import hashlib
import json
import re
import sys

ENVELOPE_REQUIRED = ("schema", "ledger_id", "seq", "prev_hash", "namespace",
                     "kind", "actor_key_id", "timestamp", "payload",
                     "signature", "event_hash")
ENVELOPE_ALLOWED = set(ENVELOPE_REQUIRED) | {"depends_on"}
KIND_NS = {
    "task_defined": "verdict",
    "submission_registered": "verdict",
    "receipt_recorded": "verdict",
    "verdict_issued": "verdict",
    "revoked": "evidence",
    "key_rotated": "evidence",
    "migration_declared": "evidence",
}
PAYLOAD_REQUIRED = {
    "task_defined": ("task_id", "statement", "inputs", "predicate",
                     "evaluator_id", "evaluator_version", "resource_bounds"),
    "submission_registered": ("submission_id", "task_ref", "artifacts"),
    "receipt_recorded": ("receipt_id", "task_ref", "submission_ref", "artifacts",
                         "exit_code", "raw_output", "environment_digest",
                         "evaluator_id", "evaluator_version"),
    "verdict_issued": ("verdict_id", "task_ref", "submission_ref", "receipt_ref",
                       "result", "evidence_refs", "reason_code"),
    "revoked": ("target_ref", "reason_code"),
    "key_rotated": ("new_key", "previous_key_id", "reason_code", "new_key_proof"),
    "migration_declared": ("from_schema", "to_schema"),
}
ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:@-]{0,127}$")
KEY_ID_RE = re.compile(r"^key:[a-z0-9][a-z0-9._-]{1,63}$")
LEDGER_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{2,63}$")
HEX64_RE = re.compile(r"^[0-9a-f]{64}$")
SIG_RE = re.compile(r"^[0-9a-f]{128}$")
ENV_DIGEST_RE = re.compile(r"^sha256:[0-9a-f]{64}$")
TS_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
SCHEMA_RE = re.compile(r"^cangzeng\.kernel\.event/v[0-9]+$")
ZERO = "0" * 64

ED_BACKEND = None
try:
    from cryptography.hazmat.primitives.asymmetric.ed25519 import (
        Ed25519PublicKey as _PubK,
    )
    ED_BACKEND = "cryptography"

    def ed25519_verify(pub_raw, msg, sig):
        try:
            _PubK.from_public_bytes(pub_raw).verify(sig, msg)
            return True
        except Exception:
            return False
except Exception:  # noqa: BLE001
    ED_BACKEND = "embedded-rfc8032"
    # same embedded fallback as make_cases.py
    _q = 2 ** 255 - 19
    _l = 2 ** 252 + 27742317777372353535851937790883648493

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

    def _oncurve(P):
        x, y, z, t = P
        return (z % _q != 0 and x * y % _q == z * t % _q
                and (y * y - x * x - z * z - _d * t * t) % _q == 0)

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

    def ed25519_verify(pub_raw, msg, sig):
        A = _point_decompress(pub_raw)
        if not A or len(sig) != 64:
            return False
        Rs = sig[:32]
        R = _point_decompress(Rs)
        if not R:
            return False
        s = int.from_bytes(sig[32:], "little")
        if s >= _l:
            return False
        h = int.from_bytes(hashlib.sha512(Rs + pub_raw + msg).digest(), "little") % _l
        sB = _scalarmult(_B, s)
        hA = _scalarmult(A, h)
        return _point_equal(sB, _edwards(R, hA))


class StrictJSON:
    """RFC 8259 strict: no NaN/Infinity, no duplicate keys."""

    @staticmethod
    def loads(text):
        def _no_dupes(pairs):
            d = {}
            for k, v in pairs:
                if k in d:
                    raise ValueError("E_CANONICAL: duplicate object key %r" % k)
                d[k] = v
            return d

        def _const(c):
            raise ValueError("E_CANONICAL: %s literal is not valid JSON" % c)

        return json.loads(text, object_pairs_hook=_no_dupes,
                          parse_constant=_const)


def canonical_bytes(u):
    return json.dumps(u, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False).encode("utf-8")


def _has_float(v, path="payload"):
    if isinstance(v, float):
        return path
    if isinstance(v, dict):
        for k, x in v.items():
            r = _has_float(x, path + "." + str(k))
            if r:
                return r
    if isinstance(v, list):
        for i, x in enumerate(v):
            r = _has_float(x, path + "[%d]" % i)
            if r:
                return r
    return None


def sha256_hex(b):
    return hashlib.sha256(b).hexdigest()


def fingerprint(pub_raw):
    return hashlib.sha256(b"ed25519" + b"\x00" + pub_raw).hexdigest()


class LogValidator:
    """Validates one ledger log (list of event objects) per SPEC §5."""

    def __init__(self, ledger_id=None):
        self.expect_ledger_id = ledger_id
        self.state = {
            "ledger_id": None,
            "events": 0,
            "active_key_id": None,
            "task_ids": [],
            "submission_ids": [],
            "receipt_ids": [],
            "verdict_ids": [],
            "active_verdicts": {},
            "revoked_event_hashes": [],
            "migrations": [],
        }
        self.keys = {}          # key_id -> public_key raw bytes
        self.events_by_hash = {}  # hash -> event
        self.registry = {}      # task/submission/receipt/verdict id -> event hash
        self.ids = {"task": [], "submission": [], "receipt": [], "verdict": []}
        self.task_binding = {}  # task_id -> (evaluator_id, evaluator_version)
        self.sub_task = {}      # submission_id -> task_id
        self.sub_of_receipt = {}  # receipt_id -> submission_id
        self.verdict_subs = {}  # submission_id -> list of verdict hashes
        self.revoked = set()
        self.migrations_seen = False

    # -- low level helpers -------------------------------------------------
    @staticmethod
    def _hex_field(v, name, errs):
        if not isinstance(v, str) or not HEX64_RE.match(v):
            errs.append(("E_SCHEMA", "%s must be 64 lowercase hex" % name))
            return None
        return v

    @staticmethod
    def _art_ref(v, name, errs):
        ok = (isinstance(v, dict) and set(v) <= {"sha256", "media_type", "locator"}
              and HEX64_RE.match(str(v.get("sha256", "")))
              and isinstance(v.get("media_type"), str) and v.get("media_type")
              and (v.get("locator") is None or
                   (isinstance(v.get("locator"), str) and v.get("locator"))))
        if not ok:
            errs.append(("E_PAYLOAD", "%s must be an artifact ref object" % name))
            return False
        return True

    @staticmethod
    def _event_ref(v, name, errs):
        if not (isinstance(v, dict) and set(v) == {"event_id", "event_hash"}):
            errs.append(("E_SCHEMA", "%s must be exactly {event_id, event_hash}" % name))
            return None
        h = v["event_hash"]
        if not (isinstance(h, str) and HEX64_RE.match(h)):
            errs.append(("E_SCHEMA", "%s.event_hash must be 64 hex" % name))
            return None
        if v["event_id"] != "evt:" + h:
            errs.append(("E_REF", "%s.event_id must equal 'evt:'+event_hash" % name))
            return None
        return h

    # -- main loop ---------------------------------------------------------
    def validate(self, events, raw_text=None):
        errs = []
        if raw_text is not None:
            try:
                StrictJSON.loads(raw_text)
            except ValueError as e:
                errs.append(("E_CANONICAL", str(e)))
                return errs, self.state
        prev = None
        for idx, e in enumerate(events, start=1):
            eerrs = self._one(idx, e)
            errs.extend(eerrs)
            if any(k in ("E_SCHEMA", "E_SEQUENCE") for k, _ in eerrs):
                # structural framing broken; continuing only chains checks
                pass
            prev = e
        if not errs:
            for idx, e in enumerate(events, start=1):
                if e["seq"] != idx:
                    errs.append(("E_SEQUENCE", "event %d has seq %r" % (idx, e.get("seq"))))
                want = ZERO if idx == 1 else events[idx - 2]["event_hash"]
                if e["prev_hash"] != want:
                    errs.append(("E_CHAIN", "event %d prev_hash mismatch" % idx))
        return errs, self.state

    def _one(self, idx, e):
        errs = []
        if not isinstance(e, dict):
            return [("E_SCHEMA", "event %d is not an object" % idx)]
        unknown = set(e) - ENVELOPE_ALLOWED
        if unknown:
            errs.append(("E_SCHEMA", "event %d unknown top-level fields: %s"
                         % (idx, sorted(unknown))))
        missing = [k for k in ENVELOPE_REQUIRED if k not in e]
        if missing:
            errs.append(("E_SCHEMA", "event %d missing fields: %s" % (idx, missing)))
            return errs
        # floats anywhere in the envelope
        for k in e:
            r = _has_float(e[k], k)
            if r:
                errs.append(("E_CANONICAL", "event %d float at %s" % (idx, r)))
        if e["schema"] != "cangzeng.kernel.event/v0":
            errs.append(("E_SCHEMA", "event %d schema %r" % (idx, e["schema"])))
        lid = e["ledger_id"]
        if not (isinstance(lid, str) and LEDGER_RE.match(lid)):
            errs.append(("E_SCHEMA", "event %d ledger_id format" % idx))
        if self.state["ledger_id"] is None:
            self.state["ledger_id"] = lid
        elif lid != self.state["ledger_id"]:
            errs.append(("E_SCHEMA", "event %d ledger_id %r != %r"
                         % (idx, lid, self.state["ledger_id"])))
        if self.expect_ledger_id and lid != self.expect_ledger_id:
            errs.append(("E_SCHEMA", "event %d ledger_id %r != pack ledger %r"
                         % (idx, lid, self.expect_ledger_id)))
        if not (isinstance(e["seq"], int) and not isinstance(e["seq"], bool)):
            errs.append(("E_SCHEMA", "event %d seq not an integer" % idx))
        if not (isinstance(e["prev_hash"], str) and HEX64_RE.match(e["prev_hash"])):
            errs.append(("E_SCHEMA", "event %d prev_hash format" % idx))
        kind = e["kind"]
        if kind not in KIND_NS:
            errs.append(("E_SCHEMA", "event %d unknown kind %r" % (idx, kind)))
        elif e["namespace"] != KIND_NS[kind]:
            errs.append(("E_SCHEMA", "event %d namespace %r wrong for kind %s"
                         % (idx, e["namespace"], kind)))
        if not (isinstance(e["timestamp"], str) and TS_RE.match(e["timestamp"])):
            errs.append(("E_SCHEMA", "event %d timestamp format" % idx))
        if not (isinstance(e["actor_key_id"], str) and KEY_ID_RE.match(e["actor_key_id"])):
            errs.append(("E_SCHEMA", "event %d actor_key_id format" % idx))
        sig = e["signature"]
        if not (isinstance(sig, str) and SIG_RE.match(sig)):
            errs.append(("E_SIGNATURE", "event %d signature format" % idx))
        h = self._hex_field(e["event_hash"], "event %d event_hash" % idx, errs)
        if kind in KIND_NS:
            p = e["payload"]
            if not isinstance(p, dict):
                errs.append(("E_PAYLOAD", "event %d payload not an object" % idx))
            else:
                for k in p:
                    if _has_float(p[k], k):
                        errs.append(("E_CANONICAL", "event %d float in payload key %r" % (idx, k)))
                for req in PAYLOAD_REQUIRED[kind]:
                    if req not in p:
                        errs.append(("E_PAYLOAD", "event %d payload missing %r" % (idx, req)))
        # hash recomputation (canonical U without signature/event_hash)
        if isinstance(e.get("payload"), dict) and not isinstance(e.get("payload"), bool):
            u = {k: e[k] for k in e if k not in ("signature", "event_hash")}
            recomputed = sha256_hex(canonical_bytes(u))
            if h is not None and recomputed != e["event_hash"]:
                errs.append(("E_HASH", "event %d event_hash mismatch (computed %s)"
                             % (idx, recomputed)))
        # signature verification against the active key (or genesis new key)
        verifier_pub = None
        if idx == 1:
            nk = e.get("payload", {}).get("new_key") if isinstance(e.get("payload"), dict) else None
            if isinstance(nk, dict) and isinstance(nk.get("public_key"), str):
                try:
                    verifier_pub = bytes.fromhex(nk["public_key"])
                except ValueError:
                    verifier_pub = None
        elif self.state["active_key_id"]:
            verifier_pub = self.keys.get(self.state["active_key_id"])
        if sig and isinstance(sig, str) and SIG_RE.match(sig) and verifier_pub:
            ok = ed25519_verify(verifier_pub, bytes.fromhex(e["event_hash"]),
                                bytes.fromhex(sig))
            if not ok:
                errs.append(("E_SIGNATURE", "event %d signature does not verify against "
                             "active key %s" % (idx, self.state["active_key_id"])))
        # payload semantics
        if isinstance(e.get("payload"), dict):
            self._payload(idx, e, errs)
        self.state["events"] = idx
        return errs

    # -- payload semantics (§4) --------------------------------------------
    def _payload(self, idx, e, errs):
        kind = e["kind"]
        p = e["payload"]
        h = e["event_hash"]

        def reg_ref(field, kindname, errs=errs):
            ref_h = self._event_ref(p.get(field), "%s.%s" % (kind, field), errs)
            return ref_h

        if kind == "task_defined":
            tid = p.get("task_id")
            if not (isinstance(tid, str) and ID_RE.match(tid)):
                errs.append(("E_PAYLOAD", "event %d task_id format" % idx))
            elif tid in self.registry:
                errs.append(("E_DUPLICATE", "event %d duplicate task_id %r" % (idx, tid)))
            else:
                self.registry[tid] = h
                self.ids["task"].append(tid)
            if p.get("task_id") and not self._art_ref(p.get("statement"), "statement", errs):
                pass
            self._art_ref(p.get("predicate"), "predicate", errs)
            if not (isinstance(p.get("inputs"), list)):
                errs.append(("E_PAYLOAD", "event %d inputs must be a list" % idx))
            else:
                for i, a in enumerate(p["inputs"]):
                    self._art_ref(a, "inputs[%d]" % i, errs)
            for f in ("evaluator_id", "evaluator_version"):
                if not (isinstance(p.get(f), str) and p.get(f)):
                    errs.append(("E_PAYLOAD", "event %d %s must be a non-empty string" % (idx, f)))
            rb = p.get("resource_bounds")
            if not (isinstance(rb, dict) and len(rb) > 0):
                errs.append(("E_PAYLOAD", "event %d resource_bounds must be a non-empty object" % idx))
            elif tid and isinstance(tid, str):
                self.task_binding[tid] = (p.get("evaluator_id"), p.get("evaluator_version"))
            self.state["task_ids"] = list(self.ids["task"])

        elif kind == "submission_registered":
            sid = p.get("submission_id")
            if not (isinstance(sid, str) and ID_RE.match(sid)):
                errs.append(("E_PAYLOAD", "event %d submission_id format" % idx))
            elif sid in self.registry:
                errs.append(("E_DUPLICATE", "event %d duplicate submission_id %r" % (idx, sid)))
            else:
                self.registry[sid] = h
                self.ids["submission"].append(sid)
            ref_h = reg_ref("task_ref", kind)
            task_id = self._task_of(ref_h, errs, idx)
            if not isinstance(p.get("artifacts"), list) or not p["artifacts"]:
                errs.append(("E_PAYLOAD", "event %d artifacts must be a non-empty list" % idx))
            else:
                for i, a in enumerate(p["artifacts"]):
                    self._art_ref(a, "artifacts[%d]" % i, errs)
            if task_id:
                self.sub_task[sid] = task_id
            self.state["submission_ids"] = list(self.ids["submission"])

        elif kind == "receipt_recorded":
            rid = p.get("receipt_id")
            if not (isinstance(rid, str) and ID_RE.match(rid)):
                errs.append(("E_PAYLOAD", "event %d receipt_id format" % idx))
            elif rid in self.registry:
                errs.append(("E_DUPLICATE", "event %d duplicate receipt_id %r" % (idx, rid)))
            else:
                self.registry[rid] = h
                self.ids["receipt"].append(rid)
            t_ref = reg_ref("task_ref", kind)
            s_ref = reg_ref("submission_ref", kind)
            if not isinstance(p.get("exit_code"), int) or isinstance(p.get("exit_code"), bool):
                errs.append(("E_PAYLOAD", "event %d exit_code must be an integer" % idx))
            if not isinstance(p.get("raw_output"), dict):
                errs.append(("E_PAYLOAD", "event %d raw_output must be an artifact ref" % idx))
            else:
                self._art_ref(p.get("raw_output"), "raw_output", errs)
            if not (isinstance(p.get("artifacts"), list)):
                errs.append(("E_PAYLOAD", "event %d artifacts must be a list" % idx))
            ed = p.get("environment_digest")
            if not (isinstance(ed, str) and ENV_DIGEST_RE.match(ed)):
                errs.append(("E_PAYLOAD", "event %d environment_digest format" % idx))
            sub_id = self._sub_of(s_ref, errs, idx)
            task_id = self._task_of(t_ref, errs, idx)
            if s_ref is not None and s_ref in self.revoked_set():
                errs.append(("E_REF", "event %d submission_ref resolves to a revoked event" % idx))
            if sub_id and task_id and self.sub_task.get(sub_id) != task_id:
                errs.append(("E_REF", "event %d submission's task != task_ref" % idx))
            binding = self.task_binding.get(task_id)
            if binding and (p.get("evaluator_id"), p.get("evaluator_version")) != binding:
                errs.append(("E_PAYLOAD", "event %d receipt evaluator binding != task "
                             "definition" % idx))
            self.sub_of_receipt[rid] = sub_id
            self.state["receipt_ids"] = list(self.ids["receipt"])

        elif kind == "verdict_issued":
            vid = p.get("verdict_id")
            if not (isinstance(vid, str) and ID_RE.match(vid)):
                errs.append(("E_PAYLOAD", "event %d verdict_id format" % idx))
            elif vid in self.registry:
                errs.append(("E_DUPLICATE", "event %d duplicate verdict_id %r" % (idx, vid)))
            else:
                self.registry[vid] = h
                self.ids["verdict"].append(vid)
            t_ref = reg_ref("task_ref", kind)
            s_ref = reg_ref("submission_ref", kind)
            r_ref = reg_ref("receipt_ref", kind)
            result = p.get("result")
            if result not in ("PASS", "FAIL", "UNDECIDED"):
                errs.append(("E_PAYLOAD", "event %d result must be PASS|FAIL|UNDECIDED" % idx))
            ev = p.get("evidence_refs")
            if not isinstance(ev, list):
                errs.append(("E_PAYLOAD", "event %d evidence_refs must be a list" % idx))
            elif result in ("PASS", "FAIL") and not ev:
                errs.append(("E_VERDICT", "event %d %s verdict needs >=1 evidence ref" % (idx, result)))
            elif result == "UNDECIDED" and ev:
                for i, a in enumerate(ev):
                    self._art_ref(a, "evidence_refs[%d]" % i, errs)
            if not (isinstance(p.get("reason_code"), str) and p.get("reason_code")):
                errs.append(("E_PAYLOAD", "event %d reason_code must be non-empty" % idx))
            sub_id = self._sub_of(s_ref, errs, idx)
            receipt_sub = self._receipt_sub(r_ref, errs, idx)
            if sub_id and receipt_sub and sub_id != receipt_sub:
                errs.append(("E_VERDICT", "event %d verdict chain mismatch: receipt belongs to "
                             "another submission" % idx))
            verdict_task = self._task_of(t_ref, errs, idx)
            if sub_id and verdict_task and self.sub_task.get(sub_id) != verdict_task:
                errs.append(("E_VERDICT", "event %d verdict chain mismatch: task_ref != the "
                             "submission's task" % idx))
            sup = p.get("supersedes")
            chain = self.verdict_subs.setdefault(sub_id, []) if sub_id else []
            if sup is not None:
                sup_h = self._event_ref(sup, "supersedes", errs)
                if sup_h is not None:
                    if sup_h not in chain:
                        errs.append(("E_VERDICT", "event %d supersedes must point at the latest "
                                     "previous verdict of the same submission" % idx))
                    elif not chain or chain[-1] != sup_h:
                        errs.append(("E_VERDICT", "event %d supersedes does not target the latest "
                                     "verdict" % idx))
            elif chain:
                errs.append(("E_VERDICT", "event %d later verdict on %r must include supersedes"
                             % (idx, sub_id)))
            if sub_id is not None:
                chain.append(h)
                self.state["active_verdicts"][sub_id] = {
                    "verdict_id": vid, "result": result,
                    "verdict_event_hash": h,
                }
            self.state["verdict_ids"] = list(self.ids["verdict"])

        elif kind == "revoked":
            ref_h = self._event_ref(p.get("target_ref"), "revoked.target_ref", errs)
            if ref_h is not None:
                if ref_h not in self.events_by_hash:
                    errs.append(("E_REF", "event %d target_ref does not resolve" % idx))
                else:
                    tgt = self.events_by_hash[ref_h]
                    if tgt["kind"] in ("key_rotated", "revoked", "migration_declared"):
                        errs.append(("E_REVOKE", "event %d must not revoke kind %s"
                                     % (idx, tgt["kind"])))
                    elif ref_h in self.revoked:
                        errs.append(("E_REVOKE", "event %d target already revoked" % idx))
                self.revoked.add(ref_h)
            if not (isinstance(p.get("reason_code"), str) and p.get("reason_code")):
                errs.append(("E_PAYLOAD", "event %d reason_code must be non-empty" % idx))

        elif kind == "key_rotated":
            nk = p.get("new_key")
            prev_id = p.get("previous_key_id")
            if idx == 1:
                if prev_id is not None:
                    errs.append(("E_KEY", "genesis previous_key_id must be null"))
                if e.get("actor_key_id") != (nk or {}).get("key_id"):
                    errs.append(("E_KEY", "genesis actor_key_id must equal new_key.key_id"))
            else:
                if prev_id != self.state["active_key_id"]:
                    errs.append(("E_KEY", "event %d previous_key_id %r != active %r"
                                 % (idx, prev_id, self.state["active_key_id"])))
            if not (isinstance(nk, dict) and KEY_ID_RE.match(str(nk.get("key_id")))):
                errs.append(("E_PAYLOAD", "event %d new_key format" % idx))
            else:
                if nk["key_id"] in self.keys or (
                        idx == 1 and self.state["active_key_id"] == nk["key_id"]):
                    errs.append(("E_DUPLICATE", "event %d new_key.key_id already registered" % idx))
                pub = nk.get("public_key")
                fp = nk.get("fingerprint")
                if isinstance(pub, str) and HEX64_RE.match(pub):
                    raw = bytes.fromhex(pub)
                    if fp != fingerprint(raw):
                        errs.append(("E_KEY", "event %d fingerprint mismatch" % idx))
                    self.keys[nk["key_id"]] = raw
                else:
                    errs.append(("E_PAYLOAD", "event %d new_key.public_key format" % idx))
                proof = p.get("new_key_proof")
                proof_u = {"ledger_id": e["ledger_id"],
                           "previous_key_id": prev_id, "new_key": nk}
                if isinstance(proof, str) and len(proof) == 128:
                    try:
                        ok = ed25519_verify(bytes.fromhex(pub), canonical_bytes(proof_u),
                                            bytes.fromhex(proof))
                    except ValueError:
                        ok = False
                    if not ok:
                        errs.append(("E_SIGNATURE", "event %d new_key_proof does not verify "
                                     "with the new key" % idx))
                else:
                    errs.append(("E_SIGNATURE", "event %d new_key_proof format" % idx))
                self.state["active_key_id"] = nk["key_id"]

        elif kind == "migration_declared":
            fs, ts_ = p.get("from_schema"), p.get("to_schema")
            for f, v in (("from_schema", fs), ("to_schema", ts_)):
                if not (isinstance(v, str) and SCHEMA_RE.match(v)):
                    errs.append(("E_PAYLOAD", "event %d %s format" % (idx, f)))
            if fs == ts_:
                errs.append(("E_PAYLOAD", "event %d from_schema == to_schema" % idx))
            self.migrations_seen = True
            self.state["migrations"].append({"event_hash": h, "to_schema": ts_})
            if "note" in p and not (isinstance(p.get("note"), str) and p["note"]):
                errs.append(("E_PAYLOAD", "event %d note must be non-empty when present" % idx))

        # depends_on (§6) - after payload so state exists
        deps = e.get("depends_on")
        if deps is not None:
            if not isinstance(deps, list):
                errs.append(("E_SCHEMA", "event %d depends_on must be a list" % idx))
            else:
                for i, d in enumerate(deps):
                    if not (isinstance(d, dict)
                            and set(d) == {"ledger_id", "event_id", "event_hash"}):
                        errs.append(("E_SCHEMA", "event %d depends_on[%d] must be exactly "
                                     "{ledger_id, event_id, event_hash}" % (idx, i)))
                        continue
                    dh = d["event_hash"]
                    if not (isinstance(dh, str) and HEX64_RE.match(dh)):
                        errs.append(("E_SCHEMA", "event %d depends_on[%d].event_hash must be "
                                     "64 hex" % (idx, i)))
                        continue
                    if d["event_id"] != "evt:" + dh:
                        errs.append(("E_REF", "event %d depends_on[%d].event_id must equal "
                                     "'evt:'+event_hash" % (idx, i)))
                        continue
                    lid = d["ledger_id"]
                    if lid in ("*", "latest", "") or not (isinstance(lid, str) and LEDGER_RE.match(lid)):
                        errs.append(("E_REF", "event %d depends_on[%d] forbidden/wildcard ledger_id"
                                     % (idx, i)))
                    elif lid == self.state["ledger_id"]:
                        if dh not in self.events_by_hash:
                            errs.append(("E_REF", "event %d depends_on[%d] same-ledger target "
                                         "missing or forward" % (idx, i)))

        # register into lookup/state
        self.events_by_hash[h] = {"kind": kind, "payload": p}
        if kind == "revoked" and isinstance(p.get("target_ref"), dict):
            th = p["target_ref"].get("event_hash")
            if isinstance(th, str):
                self.revoked.add(th)
                self.state["revoked_event_hashes"] = sorted(self.revoked)
        # effective verdict pruning: verdict whose receipt/submission/task revoked
        if kind == "revoked":
            for sub, av in list(self.state["active_verdicts"].items()):
                vh = av.get("verdict_event_hash")
                if vh and vh in self.revoked:
                    self.state["active_verdicts"].pop(sub, None)

    # -- resolution helpers -------------------------------------------------
    def revoked_set(self):
        return self.revoked

    def _task_of(self, ref_h, errs, idx):
        if ref_h is None:
            return None
        ev = self.events_by_hash.get(ref_h)
        if ev is None:
            errs.append(("E_REF", "event %d task_ref does not resolve" % idx))
            return None
        if ev["kind"] != "task_defined":
            errs.append(("E_REF", "event %d task_ref does not resolve to task_defined" % idx))
            return None
        if ref_h in self.revoked:
            errs.append(("E_REF", "event %d task_ref resolves to a revoked event" % idx))
            return None
        return ev["payload"].get("task_id")

    def _sub_of(self, ref_h, errs, idx):
        if ref_h is None:
            return None
        ev = self.events_by_hash.get(ref_h)
        if ev is None:
            errs.append(("E_REF", "event %d submission_ref does not resolve" % idx))
            return None
        if ev["kind"] != "submission_registered":
            errs.append(("E_REF", "event %d submission_ref does not resolve to "
                         "submission_registered" % idx))
            return None
        return ev["payload"].get("submission_id")

    def _receipt_sub(self, ref_h, errs, idx):
        if ref_h is None:
            return None
        ev = self.events_by_hash.get(ref_h)
        if ev is None:
            errs.append(("E_REF", "event %d receipt_ref does not resolve" % idx))
            return None
        if ev["kind"] != "receipt_recorded":
            errs.append(("E_REF", "event %d receipt_ref does not resolve to receipt_recorded"
                         % idx))
            return None
        if ref_h in self.revoked:
            errs.append(("E_REF", "event %d receipt_ref resolves to a revoked event" % idx))
        return ev["payload"].get("submission_id")


def check_pack(path):
    with open(path, "r", encoding="utf-8") as f:
        pack = json.load(f)
    cases = pack["cases"]
    results = []
    mismatches = 0
    for c in cases:
        res = {"case_id": c["case_id"], "expect": c["expect"],
               "expect_error": c["expect_error"]}
        v = LogValidator(c["ledger"]["ledger_id"] if "ledger" in c else None)
        if "ledger" in c:
            errs, state = v.validate(c["ledger"]["events"])
        else:
            errs, state = v.validate([], raw_text=c.get("raw_log_json", ""))
        classes = sorted({k for k, _ in errs})
        res["observed"] = "reject" if errs else "accept"
        res["error_classes"] = classes
        res["first_errors"] = ["%s: %s" % (k, m) for k, m in errs[:3]]
        if c["expect"] == "accept":
            res["ok"] = not errs
            if errs:
                mismatches += 1
        else:
            want = c.get("expect_error")
            hit = (not errs) or (want and want not in classes)
            res["ok"] = not hit
            if hit:
                mismatches += 1
        results.append(res)
    report = {
        "pack": pack.get("pack"),
        "validator": "semantics/check_cases.py",
        "ed25519_backend": ED_BACKEND,
        "counts": pack.get("counts"),
        "mismatches": mismatches,
        "results": results,
    }
    return report


def main():
    args = sys.argv[1:]
    out_path = None
    if "--out" in args:
        i = args.index("--out")
        out_path = args[i + 1]
        args = args[:i] + args[i + 2:]
    if not args:
        print("usage: check_cases.py <expected_cases.json> [--out report.json]")
        return 2
    report = check_pack(args[0])
    text = json.dumps(report, ensure_ascii=False, indent=1)
    print(text)
    if out_path:
        with open(out_path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text + "\n")
    return 0 if report["mismatches"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
