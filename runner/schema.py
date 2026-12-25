"""Records, statuses and outcomes (schema version 1, frozen).

The executor sets a status on each record; the judge derives an outcome per
row from records. Records never carry outcomes.
"""
import enum
import hashlib
import json
import re

from runner import cells

SCHEMA_VERSION = 1
PROTOCOL_VERSION = 1


class Status(enum.StrEnum):
    """Executor statuses. Order is the precedence: first match wins."""
    missing_tool = "missing_tool"
    input_unavailable = "input_unavailable"
    wrong_input = "wrong_input"
    garbage = "garbage"
    crash = "crash"
    oom = "oom"
    stalled = "stalled"
    timeout = "timeout"
    error = "error"
    unsupported = "unsupported"
    ok = "ok"


STATUSES = tuple(Status)
# Execution failures are never cached. `unsupported` is a
# declaration of the side, not a failure.
CACHEABLE = frozenset({Status.ok, Status.unsupported})
# Statuses that mean the suite or the runner broke rather than a disagreement.
INFRA_STATUSES = frozenset({Status.missing_tool, Status.input_unavailable})

LANES = ("known", "verify", "golden", "bench", "calib", "plant", "unit", "randomized")


class Outcome(enum.StrEnum):
    match = "match"
    documented = "documented"
    undefined = "undefined"
    declined = "declined"                # refused, as expect/declined.toml says (runner.declined)
    answered_where_declined = "answered_where_declined"
    not_judged = "not_judged"            # no value to hold the row to, outside a gate run (verify.first_look)
    valid_only = "valid_only"            # an object with the property asked for, which proves nothing of it (runner.standing)
    undecided = "undecided"              # the runner cannot decide the row: its own limit (runner.objects.NotDecided)
    check_failed = "check_failed"        # the runner's own check broke on the answer: an error of the runner (runner.guarded)
    mismatch_value = "mismatch.value"
    mismatch_shape = "mismatch.shape"
    mismatch_permuted = "mismatch.permuted"
    mismatch_swapped = "mismatch.swapped"
    missing = "missing"
    harness_hole = "harness_hole"
    cache_stale = "cache_stale"
    verdict_win = "win"
    verdict_loss = "loss"
    verdict_tie = "tie"


NO_VERDICT_REASONS = ("unequal_work", "clock", "threads", "implausible", "unresolved",
                      "noisy", "stale", "adapter_unproven")
PASSING = frozenset({Outcome.match, Outcome.documented, Outcome.undefined, Outcome.not_judged,
                     Outcome.declined, Outcome.valid_only, Outcome.undecided})


def blocked(status):
    return f"blocked:{status}"


def no_verdict(reason):
    if reason not in NO_VERDICT_REASONS:
        raise ValueError(f"unknown no_verdict reason {reason!r}")
    return f"no_verdict:{reason}"


def is_valid_outcome(s):
    if s in {o.value for o in Outcome}:
        return True
    if s.startswith("blocked:"):
        return s[8:] in {x.value for x in Status}
    if s.startswith("no_verdict:"):
        return s[11:] in NO_VERDICT_REASONS
    return False


def classify(outcome, allow_unsupported=False):
    """'pass', 'FAIL' (subject or reference disagrees) or 'INFRA' (suite broke)."""
    if outcome in PASSING:
        return "pass"
    if outcome in (Outcome.cache_stale, Outcome.check_failed):
        return "INFRA"
    if outcome.startswith("blocked:"):
        st = outcome[8:]
        if st == Status.unsupported and allow_unsupported:
            return "pass"
        return "INFRA" if st in INFRA_STATUSES else "FAIL"
    if outcome.startswith("no_verdict:") or outcome in (Outcome.verdict_win, Outcome.verdict_loss,
                                                           Outcome.verdict_tie):
        return "pass"          # the bench lane never fails a gate by itself
    return "FAIL"


# ---------------------------------------------------------------- records

_HEX64 = re.compile(r"^[0-9a-f]{64}$")


def canon(obj):
    """Canonical JSON text: sorted keys, no spaces, no NaN."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)


def sha256_text(text):
    return hashlib.sha256(text.encode()).hexdigest()


def digest_of(obj):
    return sha256_text(canon(obj))


VALUES_CHUNK = 1 << 16       # values written out per piece of the canonical text


def values_pieces(values):
    """The canonical text of a flat value vector in pieces: json.dumps of the list of its floats
    (NaN and infinities spelt out, NA as null: runner/cells.py), written VALUES_CHUNK values at a time so a vector of tens of
    millions of values never exists as one string. The pieces join to exactly that text."""
    n = len(values)
    if n == 0:
        yield "[]"
        return
    for i in range(0, n, VALUES_CHUNK):
        part = json.dumps([cells.to_json(float(v)) for v in values[i:i + VALUES_CHUNK]], separators=(",", ":"),
                          allow_nan=True)
        yield ("[" if i == 0 else ",") + part[1:-1] + ("]" if i + VALUES_CHUNK >= n else "")


def values_text(values):
    """Canonical text of a flat value vector (all floats, NaN and inf spelt out, NA as null)."""
    return "".join(values_pieces(values))


def values_from_text(raw):
    """A flat value vector from its canonical text (values_text): `null` is NA (runner/cells.py)."""
    values = json.loads(raw)
    if not isinstance(values, list):
        raise ValueError("a value vector is a JSON list")
    return [cells.from_json(x) for x in values]


def values_digest(values):
    h = hashlib.sha256()
    for piece in values_pieces(values):
        h.update(piece.encode())
    return h.hexdigest()


def _num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _isint(x):
    return isinstance(x, int) and not isinstance(x, bool)


def _isstr_or_none(x):
    return x is None or isinstance(x, str)


def _need(d, errs, where, fields):
    """fields: name -> predicate."""
    if not isinstance(d, dict):
        errs.append(f"{where}: not an object")
        return False
    for name, pred in fields.items():
        if name not in d:
            errs.append(f"{where}.{name}: missing")
        elif not pred(d[name]):
            errs.append(f"{where}.{name}: bad value {str(d[name])[:40]!r}")
    return True


def _numlist(x):
    return isinstance(x, list) and all(_num(i) for i in x)


def validate_record(rec):
    """Return a list of problems; empty means the record is valid."""
    errs = []
    if not isinstance(rec, dict):
        return ["record: not an object"]
    allowed = {"v", "key", "lane", "status", "detail", "subject", "graph", "measure", "value", "ref",
               "timing", "memory", "host", "run", "log_tail"}
    for k in rec:
        if k not in allowed:
            errs.append(f"{k}: unknown field")
    for k in allowed - {"log_tail"}:
        if k not in rec:
            errs.append(f"{k}: missing")
    if errs:
        return errs
    if rec["v"] != SCHEMA_VERSION:
        errs.append(f"v: {rec['v']!r} is not {SCHEMA_VERSION}")
    if not (isinstance(rec["key"], str) and _HEX64.match(rec["key"])):
        errs.append("key: not a sha256 hex string")
    if rec["lane"] not in LANES:
        errs.append(f"lane: {rec['lane']!r} unknown")
    if rec["status"] not in STATUSES:
        errs.append(f"status: {rec['status']!r} unknown")
    if not isinstance(rec["detail"], str) or len(rec["detail"]) > 300:
        errs.append("detail: not a string of at most 300 characters")
    _need(rec["subject"], errs, "subject", {"tool": lambda x: isinstance(x, str),
                                              "version": _isstr_or_none, "adapter_rev": _isstr_or_none})
    _need(rec["graph"], errs, "graph", {
        "id": lambda x: isinstance(x, str), "sha256": lambda x: isinstance(x, str),
        "n": _isint, "m": _isint,
        "loaded_n": lambda x: x is None or _isint(x), "loaded_m": lambda x: x is None or _isint(x),
        "loaded_proof": _isstr_or_none})
    if _need(rec["measure"], errs, "measure", {
            "entry": lambda x: isinstance(x, str), "fn": _isstr_or_none,
            "settings": lambda x: isinstance(x, dict), "work": lambda x: isinstance(x, dict)}):
        pass
    if rec["value"] is not None:
        _need(rec["value"], errs, "value", {
            "len": _isint, "digest": lambda x: isinstance(x, str),
            "summary": lambda x: isinstance(x, dict), "blob": _isstr_or_none})
    if rec["ref"] is not None:
        _need(rec["ref"], errs, "ref", {"kind": lambda x: isinstance(x, str), "id": _isstr_or_none,
                                         "independence": _isstr_or_none, "digest": _isstr_or_none})
    if rec["timing"] is not None:
        _need(rec["timing"], errs, "timing", {
            "inner_s": _numlist, "outer_s": _numlist, "cpu_s": _numlist,
            "fetch_s": lambda x: x is None or _num(x), "loops": _isint,
            "noop_s": lambda x: x is None or _num(x)})
    if rec["memory"] is not None:
        _need(rec["memory"], errs, "memory", {
            "base_kb": lambda x: x is None or _isint(x), "peak_kb": lambda x: x is None or _isint(x),
            "method": lambda x: isinstance(x, str)})
    _need(rec["host"], errs, "host", {"machine": _isstr_or_none, "pool": _isstr_or_none,
                                       "cpus": lambda x: x is None or _isint(x),
                                       "calib": lambda x: x is None or isinstance(x, dict)})
    _need(rec["run"], errs, "run", {
        "id": lambda x: isinstance(x, str), "commit": _isstr_or_none, "started": lambda x: isinstance(x, str),
        "cache": lambda x: x in ("hit", "miss"), "origin_run": _isstr_or_none})
    if "log_tail" in rec:
        lt = rec["log_tail"]
        if rec["status"] == Status.ok:
            errs.append("log_tail: present although status is ok")
        if not (isinstance(lt, list) and len(lt) <= 40 and all(isinstance(x, str) for x in lt)):
            errs.append("log_tail: not a list of at most 40 strings")
    if rec["status"] == Status.ok and not errs:
        if rec["value"] is None or rec["timing"] is None:
            errs.append("status ok needs value and timing")
    return errs


def record_line(rec):
    """One canonical JSON line (no trailing newline); raises on an invalid record."""
    errs = validate_record(rec)
    if errs:
        raise ValueError("invalid record: " + "; ".join(errs[:5]))
    return canon(rec)


def parse_line(line):
    """(record, problems). A bad line is reported by the caller, never fatal."""
    try:
        rec = json.loads(line)
    except ValueError as e:
        return None, [f"not JSON: {e}"]
    errs = validate_record(rec)
    return (None if errs else rec), errs


def read_records(path):
    """Read a records file. Returns (records, problems); problems name the line."""
    recs, problems = [], []
    with open(path) as f:
        for i, line in enumerate(f, 1):
            if not line.strip():
                continue
            rec, errs = parse_line(line)
            if errs:
                problems.append((i, errs[0]))
            else:
                recs.append(rec)
    return recs, problems
