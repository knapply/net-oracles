"""Judge: outcomes from records. Pure functions of the plan
and the records; never runs anything and reads no clock or environment.

Lanes: verify and known (value comparison), accounting (missing, harness_hole,
cache_stale), bench (timing proof and verdict; the interleaved sampling and
panel logic belong to stage 3, the proofs and the bootstrap verdict are here).
"""
import dataclasses
import math
import random
import statistics

from runner import cells, schema
from runner.schema import Outcome, Status, blocked, no_verdict

DEFAULT_TOL = {"abs": 0.0, "rel": 1e-9}
# Failing outcomes of a waived cell (the verify lane's pins use the same names).
DRIFT = "drift"                # the value left the one it was declared or pinned with
STALE_WAIVER = "stale_waiver"  # a waived cell now matches, or a cell declared unsupported answers
UNPINNED = "unpinned"          # a waived cell with no value to hold it to


# The outcome of a canary that rides on a row whose own answer is wrong: it shows that answer, not the planted fault
# (known_run.undecided_canaries).
NOT_DECIDED = "not_decided"


@dataclasses.dataclass
class Row:
    id: str
    kind: str
    outcome: str
    detail: str = ""
    canary: bool = False
    expect: str | None = None
    allow_unsupported: bool = False
    headline: bool = True
    info: dict = dataclasses.field(default_factory=dict)

    @property
    def klass(self):
        """pass | FAIL | INFRA. A canary passes only at the outcome it names (`expect`); one that
        names none fails, since "flagged somehow" would let a crash or a missing tool count as
        the fault being seen."""
        if self.canary:
            return "pass" if self.expect and self.outcome == self.expect else "FAIL"
        return schema.classify(self.outcome, self.allow_unsupported)


@dataclasses.dataclass
class Verdict:
    rows: list
    required: int
    judged: int
    messages: list = dataclasses.field(default_factory=list)

    @property
    def passed(self):
        """Every planned row judged and passing; a run that planned no row passes nothing."""
        return self.required > 0 and self.required == self.judged and all(r.klass == "pass" for r in self.rows)

    def summary_lines(self):
        out = []
        for r in self.rows:
            if r.klass != "pass":
                out.append(f"{r.klass} {r.id}: {r.outcome}" + (f" ({r.detail})" if r.detail else ""))
        canaries = [r for r in self.rows if r.canary]
        if canaries:
            exact = sum(1 for r in canaries if r.klass == "pass" and r.outcome != NOT_DECIDED)
            nothing = sum(r.outcome == NOT_DECIDED for r in canaries)
            out.append(f"canaries at their planted outcome {exact} of {len(canaries)}"
                       + (f", {nothing} on a row whose own answer is wrong" if nothing else ""))
        out.append(f"required {self.required}, judged {self.judged}")
        out.append("gate passes" if self.passed else "gate fails: " + self.why())
        return out

    def why(self):
        """Why the verdict is no pass, in a few words."""
        failed = [r for r in self.rows if r.klass != "pass"]
        out = [f"{len(failed)} rows failed, the first: {failed[0].id} {failed[0].outcome}"] if failed else []
        if not self.required:
            out.append("no row was planned")
        elif self.required != self.judged:
            out.append(f"{self.required - self.judged} of {self.required} planned rows were not judged")
        return "; ".join(out)


# ------------------------------------------------------------- comparison

def _eq(a, b, tol):
    # a non-number (NaN, NA: runner/cells.py) never matches a number, and NaN only NaN, NA only NA;
    # whether NaN may be a reference's answer at all is the entry's declaration (`non_numbers`)
    if a != a or b != b:
        return a != a and b != b and cells.is_na(a) == cells.is_na(b)
    if a == b:                                  # also inf == inf and -0.0 == 0.0
        return True
    if math.isinf(a) or math.isinf(b):
        return False
    return abs(a - b) <= tol["abs"] + tol["rel"] * max(abs(a), abs(b)) + tol.get("unit_rel", 0.0) * max(1.0, abs(b))


def at(tol, i):
    """The tolerance of the number at place `i`: `more` is the room each number has beside it (runner/cancels.py)."""
    more = tol.get("more")
    return dict(tol, abs=tol["abs"] + more[i]) if more and i < len(more) and more[i] else tol


# A vector with no variation says nothing about which node or step is which. Where the reference
# varies, such an answer can only pass because the tolerance is wider than the reference's whole
# range, and then the row tells a real answer from the reference's mean no better than from the
# answer itself. FLAT_FLOOR is the spread below which a reference counts as flat: the residue of an
# iterative solver on a value that is the same everywhere (across the committed reference values,
# every exactly constant vector of one source that passes another exact source's varying vector
# has a spread under 1e-9 and under 1e-6 of its scale).
FLAT_FLOOR = {"abs": 1e-9, "rel": 1e-6}
# A row's own tolerance may state a coarser solver. A reference that varies by less than NEARLY_FLAT of
# its level, all of it within the tolerance of one constant, is what such a solver gives for a constant.
NEARLY_FLAT = 1e-3


def flat_against_varied(ours, lo, hi, noise=0.0, tol=None):
    """Why a candidate vector of two or more finite values without variation cannot pass a reference whose
    finite values span lo .. hi, or "". Without variation: a spread of at most FLAT_FLOOR, so that a last-bit
    difference in one value decides nothing. The reference varies by more than FLAT_FLOOR, more than
    `noise`, the spread its own sampling error can produce (0 for an exact reference;
    runner/catalog/sampling.toml), and more than the residue that the row's tolerance `tol` states
    (NEARLY_FLAT)."""
    if len(ours) < 2 or lo is None or hi is None or not all(map(math.isfinite, ours)):
        return ""
    level = lambda a, b: FLAT_FLOOR["abs"] + FLAT_FLOOR["rel"] * max(abs(a), abs(b))
    a, z = min(ours), max(ours)
    if z - a > level(a, z):
        return ""
    floor = max(float(noise), level(lo, hi))
    if tol is not None:
        top = max(abs(lo), abs(hi))
        floor = max(floor, min(2 * (tol.get("abs", 0.0) + tol.get("rel", 0.0) * top), NEARLY_FLAT * top))
    if hi - lo > floor:
        return (f"the {len(ours)} values lie within {z - a:.3g} of {a!r}, and the reference varies from {lo!r} to {hi!r} "
                f"(more than {floor:.3g}): a vector with no variation does not pass a reference with variation")
    return ""


def cannot_tell(lo, hi, tol, n=2):
    """Why a row whose reference's `n` finite values span lo .. hi tells an answer from a constant no
    better than from the reference, or "".

    The reference varies (by more than FLAT_FLOOR), and one number c equals both extremes within
    the tolerance (_eq): the vector of c at every index matches, as does c with any jitter inside
    what is left of the tolerance, and the reference in any other order. Such a row checks the
    level of the answer and nothing about which index is which.

    Or the reference does not vary (one value, or the same value everywhere), is not zero (beyond
    FLAT_FLOOR's absolute part) and equals zero within the tolerance: an answer of nothing matches,
    so the row does not tell the value from none.

    A reference without variation that the tolerance separates from zero is not such a row: the
    constant is the answer there."""
    if lo is None or hi is None or not (math.isfinite(lo) and math.isfinite(hi)):
        return ""
    if hi - lo <= FLAT_FLOOR["abs"] + FLAT_FLOOR["rel"] * max(abs(lo), abs(hi)):
        if max(abs(lo), abs(hi)) > FLAT_FLOOR["abs"] and _eq(0.0, lo, tol) and _eq(0.0, hi, tol):
            return (f"cannot tell: the reference is {lo!r} and zero equals it within the row's tolerance, so the "
                    "row does not tell the value from none")
        return ""
    if n < 2:
        return ""
    reach = lambda x: tol.get("abs", 0.0) + tol.get("rel", 0.0) * abs(x)
    for c in ((lo + hi) / 2.0, lo + reach(lo), hi - reach(hi)):
        if _eq(c, lo, tol) and _eq(c, hi, tol):
            return (f"cannot tell: the reference varies from {lo!r} to {hi!r} and the constant {c!r} equals all of "
                    "it within the row's tolerance, so the row holds the level of the answer and not its order")
    return ""


def tolerance_at(b, tol):
    """The judge's tolerance for a value next to the reference value `b` (_eq), when the other
    value lies farther from zero than `b`: abs + rel * |x| + unit_rel * max(1, |b|)."""
    return tol.get("abs", 0.0), tol.get("rel", 0.0), tol.get("unit_rel", 0.0) * max(1.0, abs(b))


def planted(b, tol, k):
    """The value at k times the judge's tolerance from the finite reference value `b`, moved away
    from zero: with x = b + s d and |x| = |b| + d, the tolerance of _eq(x, b) is
    T = abs + rel (|b| + d) + unit_rel max(1, |b|), and d = k T gives
    d = k (abs + rel |b| + unit_rel max(1, |b|)) / (1 - k rel). k = 2 must be a mismatch and
    k = 0.5 a match (selftest and the canaries); None when the tolerance is zero (nothing to plant)
    or too wide to plant (k rel >= 0.5)."""
    a, r, u = tolerance_at(b, tol)
    if not (math.isfinite(b) and a >= 0 and r >= 0 and u >= 0) or k * r >= 0.5:
        return None
    base = a + r * abs(b) + u
    if base <= 0:
        return None
    d = k * base / (1 - k * r)
    x = b + d if b >= 0 else b - d
    return x if x != b and math.isfinite(x) else None


def _same(a, b, tol):
    return len(a) == len(b) and all(_eq(x, y, at(tol, i)) for i, (x, y) in enumerate(zip(a, b)))


def _sort_key(v):
    return ((2, 0.0) if cells.is_na(v) else (1, 0.0)) if v != v else (0, v)


def compare(ours, ref, others, tol):
    """Outcome of one comparison and a detail string."""
    if _same(ours, ref, tol):
        return Outcome.match, ""
    for i, o in enumerate(others):
        if o is not None and _same(ours, o, tol):
            return Outcome.mismatch_swapped, f"equals the reference of another cell on the same graph (other {i})"
    if len(ours) != len(ref):
        return Outcome.mismatch_shape, f"length {len(ours)} against {len(ref)}"
    if _same(sorted(ours, key=_sort_key), sorted(ref, key=_sort_key), {k: v for k, v in tol.items() if k != "more"}):
        return Outcome.mismatch_permuted, "equal as multisets, different order"
    worst, wi = -1.0, 0
    for i, (x, y) in enumerate(zip(ours, ref)):
        if not _eq(x, y, at(tol, i)):
            d = float("inf") if (x != x or y != y or math.isinf(x) or math.isinf(y)) else abs(x - y)
            if d > worst:
                worst, wi = d, i
    return Outcome.mismatch_value, f"index {wi}: {_cell(ours[wi])} against {_cell(ref[wi])}"


def _cell(x):
    return "NA" if cells.is_na(x) else repr(x)


def _tol(j):
    t = dict(DEFAULT_TOL)
    t.update(j.tol or {})
    return t


def _values(rec, blobs):
    name = (rec.get("value") or {}).get("blob")
    vals = blobs(name) if name else None
    if vals is not None and len(vals) != rec["value"]["len"]:
        return None
    return vals


# ----------------------------------------------------------------- timing

def _per_call(rec):
    t = rec["timing"]
    loops = max(1, t["loops"])
    return [x / loops for x in t["inner_s"]]


OUTSIDE = "work outside the reported time"
IN_FETCH = "the fetch takes longer than its bytes allow"


def timing_failures(rec, cfg, threads=1):
    """The timing proofs that a record fails, in a fixed order: {(proof, what it saw): None}, the proof one of
    'clock', 'threads', 'unresolved', 'implausible'. Several alarms are a 'clock', so each says what it saw: a slow
    fetch on a busy machine must not stand in for work outside the reported time."""
    c = cfg["timing"]
    t = rec["timing"]
    out = {}
    for outer, cpu in zip(t["outer_s"], t["cpu_s"]):
        if outer >= c["threads_min_wall_s"] and cpu > outer * (threads + c["threads_margin"]):
            out["threads", "more CPU time than its threads give"] = None
    for inner, outer in zip(t["inner_s"], t["outer_s"]):
        if inner < 0 or outer <= 0:
            out["implausible", "a time below 0"] = None
        if inner > outer + c["inner_over_outer_s"]:
            out["clock", "a reported time above the time observed"] = None
        if outer - inner > max(c["clock_abs_s"], c["clock_rel"] * outer):
            out["clock", OUTSIDE] = None
    nbytes = 8 * (rec["value"] or {}).get("len", 0)
    if t["fetch_s"] is not None and t["fetch_s"] > c["fetch_base_s"] + c["fetch_per_byte_s"] * nbytes:
        out["clock", IN_FETCH] = None
    if any(x <= 0 for x in t["inner_s"]):
        out["implausible", "a time of 0"] = None
    if t.get("noop_s") is not None and min(_per_call(rec)) < c["unresolved_factor"] * t["noop_s"]:
        out["unresolved", "a call too short beside an empty one"] = None
    return out


def timing_proof(rec, cfg, threads=1):
    """The first failed timing proof of a record, or None."""
    return next((proof for proof, _saw in timing_failures(rec, cfg, threads)), None)


def bootstrap_ratio(a, b, n, seed):
    """95% interval of median(a) / median(b) by seeded bootstrap."""
    rng = random.Random(seed)
    rs = []
    for _ in range(n):
        ma = statistics.median(rng.choices(a, k=len(a)))
        mb = statistics.median(rng.choices(b, k=len(b)))
        rs.append(ma / mb)
    rs.sort()
    return rs[int(0.025 * n)], rs[min(n - 1, int(0.975 * n))]


def judge_bench(subj, base, cfg, j):
    """(outcome, detail, headline). Reasons are checked in a fixed order."""
    c = cfg["timing"]
    if j.flags.get("adapter_unproven"):
        return no_verdict("adapter_unproven"), "adapter has not passed its known answers", False
    if j.flags.get("stale"):
        return no_verdict("stale"), "the row's subject record is older than the board's commit", False
    if j.flags.get("unequal_work"):
        return no_verdict("unequal_work"), str(j.flags["unequal_work"]), False
    for name, rec in (("subject", subj), ("baseline", base)):
        if rec is None:
            return no_verdict("adapter_unproven"), "no baseline record", False
        if rec["status"] != Status.ok:
            return blocked(rec["status"]), f"{name} is {rec['status']}", False
    if subj["graph"]["sha256"] != base["graph"]["sha256"] or subj["graph"]["loaded_proof"] != base["graph"]["loaded_proof"]:
        return no_verdict("unequal_work"), "the two sides did not load the same graph", False
    for name, rec in (("subject", subj), ("baseline", base)):
        failed = list(timing_failures(rec, cfg, j.threads))
        if failed:
            why = failed[0][0]
            return no_verdict(why), f"{name} fails the {why} proof: {'; '.join(saw for _p, saw in failed)}", False
    a, b = _per_call(subj), _per_call(base)
    if len(a) < c["min_samples"] or len(b) < c["min_samples"]:
        return no_verdict("noisy"), f"{len(a)} and {len(b)} samples, {c['min_samples']} needed", False
    band = max(c["band"], float(j.flags.get("aa_half_width", 0.0)))
    seed = subj["key"] + base["key"]
    lo, hi = bootstrap_ratio(a, b, int(c["bootstrap"]), seed)
    headline = not (statistics.median(a) < 1e-3 and statistics.median(b) < 1e-3)
    detail = f"ratio {statistics.median(a) / statistics.median(b):.3f}, interval [{lo:.3f}, {hi:.3f}], band {band:.2f}"
    if hi < 1 / (1 + band):
        return Outcome.verdict_win, detail, headline
    if lo > 1 + band:
        return Outcome.verdict_loss, detail, headline
    return Outcome.verdict_tie, detail, headline


# ------------------------------------------------------------------- judge

def judge(plan, records, blobs, cfg, audit_rows=()):
    """Judge a plan against the records of a run. `records` is a list or a
    {key: record} mapping; `blobs(name)` returns a value vector."""
    by_key = records if isinstance(records, dict) else {r["key"]: r for r in records}
    rows, judged = [], 0
    for j in plan.judgements:
        row = _judge_one(j, by_key, blobs, cfg)
        if row.outcome != Outcome.missing:
            judged += 1
        rows.append(row)
    for a in audit_rows:
        rows.append(Row(a["id"], "audit", Outcome.cache_stale, "differs in " + ", ".join(a["fields"])))
    # a canary that was not flagged, or was flagged otherwise than planted, is a hole in the harness
    for r in rows:
        if r.canary and r.expect:
            if r.outcome != r.expect:
                r.detail = f"canary expected {r.expect}, judged {r.outcome}" + (f" ({r.detail})" if r.detail else "")
                r.outcome = Outcome.harness_hole
        elif r.canary and r.outcome in PASSING_OUTCOMES:
            r.detail = f"canary was judged {r.outcome}"
            r.outcome = Outcome.harness_hole
    return Verdict(rows, plan.required, judged)


PASSING_OUTCOMES = frozenset(str(o) for o in schema.PASSING)


def _judge_one(j, by_key, blobs, cfg):
    mk = lambda outcome, detail="", **kw: Row(j.id, j.kind, outcome, detail, canary=j.canary, expect=j.expect,
                                                allow_unsupported=j.allow_unsupported, **kw)
    subj = by_key.get(j.subject)
    if subj is None:
        return mk(Outcome.missing, "no record for the planned cell")
    if j.kind == "none":
        # a records-only row compares nothing, so it can never pass a gate
        return mk(Outcome.missing if subj["status"] == Status.ok else blocked(subj["status"]),
                  "the row declares no comparison (judge none)")
    if j.kind == "bench":
        base = by_key.get(j.baseline) if j.baseline else None
        if j.baseline and base is None:
            return mk(Outcome.missing, "no record for the baseline cell")
        outcome, detail, headline = judge_bench(subj, base, cfg, j)
        return mk(outcome, detail, headline=headline)
    if j.kind == "randomized":
        # the layered checks need every cell of the row at once: runner.randomized judges them
        return mk(Outcome.missing, "a randomized-lane row is judged by runner.randomized")
    # verify and known
    if subj["status"] != Status.ok:
        return mk(blocked(subj["status"]), subj["detail"])
    if j.kind == "known" and j.allow_unsupported and not j.canary:
        return mk(STALE_WAIVER, "declared unsupported, but the tool answers: drop the declaration")
    ref_vals, others = None, []
    if j.ref is None:
        return mk(Outcome.missing, "no reference declared")
    if "value" in j.ref:
        ref_vals = j.ref["value"]
    else:
        rrec = by_key.get(j.ref["cell"])
        if rrec is None:
            return mk(Outcome.missing, "no record for the reference cell")
        if rrec["status"] != Status.ok:
            return mk(blocked(rrec["status"]), "reference: " + rrec["detail"])
        ref_vals = _values(rrec, blobs)
    for o in j.others:
        if "value" in o:
            others.append(o["value"])
        else:
            orec = by_key.get(o["cell"])
            others.append(_values(orec, blobs) if orec is not None and orec["status"] == Status.ok else None)
    ours = _values(subj, blobs)
    if ours is None or ref_vals is None:
        return mk(blocked(Status.garbage), "value blob missing or corrupt"
                  + (" (reference)" if ref_vals is None else ""))
    # NaN of the reference's length; a reference with no vector at all (a verify row declared
    # undefined with no golden: an empty vector) leaves the row to verify's pins
    if j.undefined and ours and all(v != v for v in ours) and (len(ours) == len(ref_vals) or not ref_vals):
        return mk(Outcome.undefined, "the reference gives no answer here and the tool agrees (NaN or NA)")
    outcome, detail = compare(ours, ref_vals, others, _tol(j))
    if j.kind == "known" and j.documented and not j.canary:
        return _held(j, mk, ours, outcome, detail)
    if outcome != Outcome.match and j.documented:
        return mk(Outcome.documented, j.documented)
    return mk(outcome, detail)


def _held(j, mk, ours, outcome, detail):
    """A documented known-lane cell is held to the value it was declared with
    (`documented_value`): that value passes as documented, any other fails as drift, and a value
    that now matches the known answer fails as stale_waiver, so a waiver never lets a changed
    value through."""
    if outcome == Outcome.match:
        return mk(STALE_WAIVER, "declared documented, but the value matches the known answer: drop the declaration")
    if j.documented_value is None:
        return mk(UNPINNED, "a documented cell needs the value it is held to (`value` in its declaration); "
                            f"now {_preview(ours)} ({outcome} {detail})")
    held, _ = compare(ours, [float(x) for x in j.documented_value], [], _tol(j))
    if held != Outcome.match:
        return mk(DRIFT, f"declared value {_preview(j.documented_value)}, now {_preview(ours)} ({outcome} {detail})")
    return mk(Outcome.documented, j.documented)


def _preview(vals, n=6):
    vals = list(vals)
    s = ", ".join("NA" if cells.is_na(float(v)) else repr(float(v)) for v in vals[:n])
    return "[" + s + (f", ... {len(vals)} values" if len(vals) > n else "") + "]"
