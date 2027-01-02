"""The sized tier in the judge: the mid-size and large fixtures of a sized asset, which rows of a
candidate run on them, and how a candidate's vector is compared with a packed golden value.

A sized asset (sized-TIER-TAG.tar.zst, built by scripts/refpack.py sized) holds, at one harness
commit, the fixtures of one tier and what judging them needs, at their harness/ paths:

    SIZED.json        schema, kind "sized", tier, version, harness commit, fixture names
    FILES.sha256      sha256 of every other file of the archive
    fixtures-sized/   <fixture>/edges.csv and meta.json, built by sizes/gen.py (seeded fixtures)
                      or sizes/fetch.py (real networks, which also hold source.raw)
    golden-sized/     <oracle>/<fixture>.json.gz, the packed goldens of those fixtures
    manifest/         the manifest the goldens were computed under
    sizes/limits.yaml the admission rule
    sizes/sources.lock.json, LICENCES.txt   (only with real networks) the pins and the notices

A fixture is admitted when it is generated (its meta.json `source` names the generator) or when
it is a real network tied to a pin (real_problems): its meta.json names a source of
sources.lock.json (`pinned_source`), the raw file it was built from (source.raw) has the pinned
sha256 and size, the fixture's own counts and direction are the pin's, its edges.csv is the graph
the pin records (graph_sha256: the digest of n, direction, weights and the edge rows as the reader
made them), and every golden pack of
the fixture records that same sha256 (`source_sha256`), so a value computed on a file the source
has since republished is refused. Nothing else is admitted: a downloaded network without that
tie, or with any difference from it, is refused (check_asset). A harness/ directory with
fixtures-sized/ built holds the same layout and may be read outside the gate.

Admission (admitted): an (entry, oracle) pair is compared on a sized fixture when the oracle is
enabled for the fixture's tier, the function the entry calls (`params.fn`, refined by
`variants`) has a cost class (linear n + m, paths n * m, dense n), the fixture fits the oracle's
budget for that class and its hard limits, and the entry's oracle block sets no tighter
`size_limit`. The same rule decided which values the harness computed (harness/sizes/sized.py
holds the generating copy; runner/tests/test_sized.py holds the two equal); a golden recorded for
a pair the rule does not admit is refused (lookup_problems).

Golden records (lookup): `full` (the vector, at most FULL_MAX values), `summary` (length,
counts of NaN and infinities, sum, extremes, order statistics, top values, a seeded sample, and
for whole-number vectors and groups the SHA-256 of the canonical text), or `skipped` (the oracle
timed out or rejected the input: the row is size_limited, not compared). summary_agree compares
a candidate's vector with a summary within the row's tolerance, and exactly (the hash) where
the tolerance is zero or the mode is partition or sets. A floating-point or whole-number vector longer than
FULL_MAX is also held element by element at the row's tolerance by `proj` (seeded block
projections: positions pinned in 64 blocks, so values at the wrong nodes, or one error at an unsampled
position that is large beside the tolerances of its block, fail) and `nonfin` (the positions of NaN and infinities). A vector of
groups (kind "tuple": a distance matrix by rows, cliques, link-prediction rows) is bound row by row
too: the sizes of all groups by `lens`, the counts of NaN and infinite members, and every member by
the hash where the comparison is exact (NaN and infinities are spelled out in the hashed text) and by
`proj` and `nonfin` over the members laid end to end where it has a tolerance. A summary written
before `proj` existed (for groups: before `lens`) has none and is judged by the statistics and the
sample alone; what the projections cannot show: they add up some n / 64 values each, so one unsampled value
that is off by little is lost in the tolerance of its sum. Of 200 values tried one at a time (n = 5,000), an
error of 10 times the tolerance passed 200 times, of 100 times 126 times, of 1,000 times 3 times and of
10,000 times never. `reach` computes this for each row, and the row says it (class match_summary). It is said of one wrong value.
The weights are public and a block has two sums, so that errors in three or four values of one block can be made to cancel in both and
in the sum of the vector: such an answer passes with errors of any size that the extremes, the deciles and the 16 largest leave.
Errors that know nothing of the weights cancel by chance alone. No run can ask more: the full vector is in no asset, and
the definitions do not run on networks of this size. A reference of whole
numbers is held at every index even where the row has a tolerance (`by_hash`). A one-sided row is not held to a summary at all (verify.UNREAD); `binds` tells the two apart, and runner/tests/test_sized.py holds every committed pack
to the binding form.

NA, no value, and NaN are two answers (runner/cells.py), on a sized network as on a small one. A summary counts both in `nan`
and places both by `nonfin`, and says with `na` and `nas` how many of them are NA and where; a `full` record lists the places
in `na`. A pack written before that spells both as null: a full record is then read as NaN, and beside a summary the entry's
declared tokens decide, or the row is not judged (na_apart).
"""
import gzip
import hashlib
import json
import math
import os
import random

from . import cells

SIZED_SCHEMA = 1
TIERS = ("mid", "large")
FULL_MAX = 1000
SAMPLE = 256
TOP = 16
ROW_CAP = 32
LIMITS = os.path.join("sizes", "limits.yaml")
FIXTURES = "fixtures-sized"
GOLDEN = "golden-sized"
GENERATED = "synthetic: "          # the start of `source` in a generated fixture's meta.json
SOURCES = os.path.join("sizes", "sources.lock.json")    # the pins of the real networks
RAW = "source.raw"                 # a real fixture's source file, in its directory
LICENCES = "LICENCES.txt"          # attribution and licence notices of the real networks


class SizedError(RuntimeError):
    pass


# ------------------------------------------------------------------ admission

def load_limits(d):
    import yaml
    p = os.path.join(d, LIMITS)
    try:
        with open(p) as f:
            return yaml.safe_load(f)
    except FileNotFoundError:
        raise SizedError(f"{d}: no {LIMITS}")


def cost_class(limits, params):
    """The cost class of an entry's call (its `params`), or None if it does not run at these
    sizes."""
    for v in limits.get("variants", []):
        if all(params.get(k) == val for k, val in v["match"].items()):
            return v["class"]
    return limits["fns"].get(params.get("fn"))


def measure(kind, n, m):
    return {"n_plus_m": n + m, "nm": n * m, "n": n}[kind]


def admission(limits, oracle, spec, ospec, n, m, tier):
    """None when the (entry, oracle) pair is compared on a fixture with n nodes and m edge rows in
    the tier, else why not."""
    cfg = limits["oracles"].get(oracle)
    if cfg is None or tier not in cfg["tiers"]:
        return f"{oracle} is not enabled for the {tier} tier"
    if n > cfg["max_nodes"] or m > cfg["max_edges"]:
        return f"n {n}, m {m} over {oracle}'s hard limits ({cfg['max_nodes']} nodes, {cfg['max_edges']} edges)"
    cls = cost_class(limits, spec.get("params") or {})
    if cls is None:
        return f"function {(spec.get('params') or {}).get('fn')!r} has no cost class"
    size = measure(limits["classes"][cls], n, m)
    if size > cfg["budget"][cls]:
        return f"{cls} size {size} over {oracle}'s budget {cfg['budget'][cls]}"
    sl = (ospec or {}).get("size_limit")
    if over_size_limit(sl, n, m):
        return f"over the entry's size_limit {sl}"
    return None


def over_size_limit(sl, n, m):
    """Whether n nodes and m edge rows are over an oracle's `size_limit` (nodes, edges, nm = n * m,
    n_plus_m = n + m); harness/common.py over_size_limit, which the scripts apply on the real small
    networks too."""
    if not sl:
        return False
    inf = float("inf")
    return (n > sl.get("nodes", inf) or m > sl.get("edges", inf) or n * m > sl.get("nm", inf)
            or n + m > sl.get("n_plus_m", inf))


def admitted(limits, oracle, spec, ospec, n, m, tier):
    return admission(limits, oracle, spec, ospec, n, m, tier) is None


def candidate_admission(caps, limits, spec, n, m):
    """None when a candidate's own sized budget (entries.toml [sized]: {class: size} on the classes
    of limits.yaml) lets it run the entry on the fixture, else why not. No [sized] table: no
    limit of the candidate's own."""
    if caps is None:
        return None
    cls = cost_class(limits, spec.get("params") or {})
    if cls is None:
        return "no cost class"
    cap = caps.get(cls)
    if cap is None:
        return f"the candidate's [sized] budget names no {cls} size"
    size = measure(limits["classes"][cls], n, m)
    return None if size <= cap else f"{cls} size {size} over the candidate's [sized] {cls} = {cap}"


# ------------------------------------------------------------------ summaries

def sample_indices(n):
    if n <= SAMPLE:
        return list(range(n))
    return sorted(random.Random(n * 1000003 + 17).sample(range(n), SAMPLE))


def _tup(v):
    return tuple(float(x) for x in v) if isinstance(v, tuple) else (float(v),)


def _text(vals):
    out = []
    for v in vals:
        out.append(" ".join("nan" if x != x else
                            str(int(x)) if x.is_integer() and abs(x) < 1e15 else repr(x)
                            for x in _tup(v)))
    return "\n".join(out)


def na_places(vals):
    """(how many, the sha256 of the places) of the cells that are NA, no value (runner/cells.py), counted over the members
    laid end to end; the hash is None without any. A NaN and an NA are two answers: the formula has no number here, and the
    measure has no value here. Both are in `nan` and `nonfin`, which count and place every cell that is no number; `na` and
    `nas` say which of those are NA, so that one in the place of the other does not pass."""
    out = [str(i) for i, x in enumerate(x for v in vals for x in (v if isinstance(v, tuple) else (v,))) if cells.is_na(x)]
    return len(out), (hashlib.sha256("\n".join(out).encode()).hexdigest() if out else None)


def _with_na(s, vals):
    s["na"], nas = na_places(vals)
    if nas:
        s["nas"] = nas
    return s


def summarize(vals, proj=True):
    n = len(vals)
    if any(isinstance(v, tuple) for v in vals):
        tl = [_tup(v) for v in vals]
        members = [x for t in tl for x in t]
        flat = [x for x in members if x == x and not math.isinf(x)]
        idx = sample_indices(n)
        s = {"n": n, "kind": "tuple", "members": len(members),
             "nan": sum(1 for x in members if x != x),
             "pinf": sum(1 for x in members if x == math.inf),
             "ninf": sum(1 for x in members if x == -math.inf),
             "sum": math.fsum(flat), "sumabs": math.fsum(abs(x) for x in flat),
             "idx": idx, "len": [len(tl[i]) for i in idx],
             "val": [list(tl[i][:ROW_CAP]) for i in idx],
             "lens": hashlib.sha256(" ".join(str(len(t)) for t in tl).encode()).hexdigest()}
        # whole numbers, with NaN and infinities spelled out in the canonical text (an unreachable
        # pair in a distance matrix does not take the hash away from every other row)
        if all(x.is_integer() for x in flat):
            s["sha"] = hashlib.sha256(_text(tl).encode()).hexdigest()
        if proj and members:
            s["proj"] = {"b": min(PROJ_BLOCKS, len(members)), "k": PROJ_K, "dot": projections(members)}
            nf = nonfinite_sha(members)
            if nf:
                s["nonfin"] = nf
        return _with_na(s, vals)
    fin = [v for v in vals if v == v and not math.isinf(v)]
    s = {"n": n, "nan": sum(1 for v in vals if v != v),
         "pinf": sum(1 for v in vals if v == math.inf),
         "ninf": sum(1 for v in vals if v == -math.inf)}
    s["kind"] = "int" if all(float(v).is_integer() for v in fin) else "float"
    ordered = sorted(fin)
    s["sum"] = math.fsum(fin)
    s["sumabs"] = math.fsum(abs(v) for v in fin)
    s["min"] = ordered[0] if ordered else None
    s["max"] = ordered[-1] if ordered else None
    s["q"] = [ordered[round((len(ordered) - 1) * i / 10)] for i in range(11)] if ordered else []
    s["top"] = ordered[::-1][:TOP]
    idx = sample_indices(n)
    s["idx"] = idx
    s["val"] = [None if vals[i] != vals[i] else vals[i] for i in idx]
    if s["kind"] == "int":
        s["sha"] = hashlib.sha256(_text(vals).encode()).hexdigest()
    if proj and n:
        s["proj"] = {"b": min(PROJ_BLOCKS, n), "k": PROJ_K, "dot": projections(vals)}
        nf = nonfinite_sha(vals)
        if nf:
            s["nonfin"] = nf
    return _with_na(s, vals)

# A floating-point vector longer than FULL_MAX is also pinned element by element, at the row's tolerance
# scheme, by seeded random projections: for each of PROJ_BLOCKS contiguous blocks of positions and each
# of PROJ_K seeded weight vectors r (entries in [-1, 1) from a counter-based generator that depends only
# on the position and the projection), the dot product r . x over the finite values of the block. A
# vector that agrees elementwise within rel*max(|a|,|b|) + abs agrees in every dot product within
# abs*sum|r| + rel*sum|r|*max(|a|,|b|) (+ rounding), so an honest vector always passes; values that are
# right as a multiset but sit at other positions, or an error at an unsampled position that exceeds the
# tolerance by more than the block's size, change a dot product beyond that bound. Positions of NaN and
# infinities are pinned exactly (`nonfin`). Numbers are the same with or without NumPy up to rounding.
PROJ_BLOCKS = 64
PROJ_K = 2
PROJ_ROUND = 1e-13          # rounding allowance, relative to sum|r||x| of the block
_M64 = (1 << 64) - 1


def _mix_py(i, j):
    z = (i * 0x9E3779B97F4A7C15 + (j + 1) * 0xD1B54A32D192ED03) & _M64
    z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & _M64
    z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & _M64
    z ^= z >> 31
    return (z >> 11) * 2.0 ** -52 - 1.0


def _weights_np(np, lo, hi, j):
    i = np.arange(lo, hi, dtype=np.uint64)
    z = i * np.uint64(0x9E3779B97F4A7C15) + np.uint64(((j + 1) * 0xD1B54A32D192ED03) & _M64)
    z = (z ^ (z >> np.uint64(30))) * np.uint64(0xBF58476D1CE4E5B9)
    z = (z ^ (z >> np.uint64(27))) * np.uint64(0x94D049BB133111EB)
    z ^= z >> np.uint64(31)
    return (z >> np.uint64(11)).astype(np.float64) * 2.0 ** -52 - 1.0


def _blocks(n):
    """(first, past the last) position of each block of a vector of length n."""
    b = min(PROJ_BLOCKS, n)
    size = -(-n // b) if n else 1
    return [(blk * size, max(blk * size, min(n, (blk + 1) * size))) for blk in range(b)]


def _numpy():
    try:
        import numpy as np
    except ImportError:
        return None
    return np


def projections(vals, bounds=False):
    """Block-by-block seeded projections of the finite values of a vector of numbers (non-finite
    ones count as 0): (dots, sums, wsums) as flat lists in block-major order, `sums` the
    sum |r||x| and `wsums` the sum |r| of each (block, projection); the last two only with `bounds`."""
    dots, sums, wsums = [], [], []
    np = _numpy()
    if np is not None:
        x = np.asarray(vals, dtype=np.float64)
        x = np.where(np.isfinite(x), x, 0.0)
    for lo, hi in _blocks(len(vals)):
        for j in range(PROJ_K):
            if np is not None:
                d = s = w = 0.0
                for a in range(lo, hi, 1 << 20):
                    e = min(hi, a + (1 << 20))
                    r = _weights_np(np, a, e, j)
                    d += float(np.dot(r, x[a:e]))
                    if bounds:
                        ar = np.abs(r)
                        s += float(np.dot(ar, np.abs(x[a:e])))
                        w += float(ar.sum())
            else:
                rs = [_mix_py(i, j) for i in range(lo, hi)]
                xs = [v if v == v and not math.isinf(v) else 0.0 for v in vals[lo:hi]]
                d = math.fsum(r * v for r, v in zip(rs, xs))
                s = math.fsum(abs(r) * abs(v) for r, v in zip(rs, xs)) if bounds else 0.0
                w = math.fsum(abs(r) for r in rs) if bounds else 0.0
            dots.append(d)
            sums.append(s)
            wsums.append(w)
    return (dots, sums, wsums) if bounds else dots


# What a projection may be apart where every value lies within its tolerance t_i. Always: sum |r_i| t_i. And with
# a stated chance of a false alarm: SURE * sqrt(sum t_i^2). Proof: let e_i be the differences of an honest pair, |e_i| <= t_i,
# whatever they are (all of one sign, say). Nobody's arithmetic reads the weights, so the r_i are for these e_i what they were
# drawn as: independent and even on [-1, 1). The mean of exp(u r) is sinh(u) / u = sum u^2k / (2k + 1)!, at most sum u^2k / (6^k k!) =
# exp(u^2 / 6) term by term, so P(|sum r_i e_i| > s) <= 2 exp(-3 s^2 / (2 sum e_i^2)). At s = 4 sqrt(sum t_i^2) that is 2 exp(-24) =
# 7.6e-11 for one projection, 1e-8 for a vector of 128 and 1e-4 for a run of 10,000 rows held so. The smaller bound of the two counts.
# It grows with the root of a block's length and not with the length: it is the smaller one from about 64 values in a block.
SURE = 4.0
SURE_CHANCE = 2.0 * math.exp(-1.5 * SURE ** 2)


def allowance(tol_sum, tol_root, size):
    """What a projection may be apart: `tol_sum` sum |r| t, `tol_root` the root of sum t^2 (math.hypot, which squares nothing past the
    range of a number), `size` sum |r||x| for the rounding."""
    return min(tol_sum, SURE * tol_root) + PROJ_ROUND * size


def _room(rel, abs_, sumabs):
    """What the rounding of two sums adds to the distance they may have: nothing where the comparison is exact, since math.fsum
    gives equal vectors equal sums."""
    return PROJ_ROUND * sumabs if rel or abs_ else 0.0


def nonfinite_sha(vals):
    """sha256 of the positions and kinds of the NaN and infinite values, or None without any."""
    out = [f"{i} {'nan' if v != v else 'inf' if v > 0 else '-inf'}" for i, v in enumerate(vals)
           if v != v or math.isinf(v)]
    return hashlib.sha256("\n".join(out).encode()).hexdigest() if out else None


def _tolerances(x, rel, abs_):
    """What a value within the tolerance of x can be away from it: abs + rel max(|x|, |y|), solved for the distance."""
    return (abs_ + rel * abs(x)) / (1 - rel)


def proj_agree(ours, theirs, rel, abs_, what="positions"):
    """(ok, detail): the projections of the vector `ours` against the summary's, within the row's
    tolerance (see above)."""
    if not 0 <= rel < 1:
        return True, ""       # a tolerance of 100 % or more bounds nothing
    p = theirs["proj"]
    blocks = _blocks(len(ours))
    if len(blocks) * PROJ_K != len(p["dot"]):
        return False, f"projections {len(blocks) * PROJ_K} against {len(p['dot'])} (summary)"
    dots, sums, wsums = projections(ours, bounds=True)
    roots = [math.hypot(*(_tolerances(v if math.isfinite(v) else 0.0, rel, abs_) for v in ours[lo:hi])) for lo, hi in blocks]
    for k, (d, s, w, t) in enumerate(zip(dots, sums, wsums, p["dot"])):
        blk = k // PROJ_K
        allow = allowance((abs_ * w + rel * s) / (1 - rel), roots[blk], s)
        if abs(d - t) > allow:
            lo, hi = blocks[blk]
            return False, (f"{what} {lo} to {hi - 1}: projection "
                           f"{k % PROJ_K} is {d!r} against {t!r}, further than the tolerance allows "
                           f"({allow:.3g}) (summary, element by element)")
    return True, ""


def reach(ours, theirs, rel, abs_):
    """How large an error of one value the projections let pass in a vector that is right everywhere else (of several errors that
    cancel in the sums it says nothing): {"n", "sampled",
    "half", "most" (in tolerances of the value itself: at half of the positions, and at 99 of 100, no larger error passes),
    "most_abs" (the same as a number)}. None where the summary has no projections or the tolerance bounds nothing: there the
    statistics and the sample are all. A value that is sampled is held to its tolerance, and is not counted here."""
    if "proj" not in theirs or not 0 <= rel < 1:
        return None
    flat = [x for v in ours for x in _tup(v)] if theirs["kind"] == "tuple" else [float(v) for v in ours]
    taken = set(theirs["idx"]) if theirs["kind"] != "tuple" else set()
    sums, wsums = projections(flat, bounds=True)[1:]
    np, many, plain = _numpy(), [], []
    for blk, (lo, hi) in enumerate(_blocks(len(flat))):
        ts = [_tolerances(v if math.isfinite(v) else 0.0, rel, abs_) for v in flat[lo:hi]]
        root = math.hypot(*ts)
        allow = [allowance((abs_ * wsums[k] + rel * sums[k]) / (1 - rel), root, sums[k]) for k in range(blk * PROJ_K, (blk + 1) * PROJ_K)]
        rs = [(_weights_np(np, lo, hi, j).tolist() if np is not None else [_mix_py(i, j) for i in range(lo, hi)]) for j in range(PROJ_K)]
        for i, t in enumerate(ts):
            if lo + i in taken:
                continue
            e = min(a / abs(r[i]) if r[i] else math.inf for a, r in zip(allow, rs))
            plain.append(e)
            many.append(e / t if t else (math.inf if e else 0.0))
    if not many:
        return None
    many.sort()
    plain.sort()
    at = lambda xs, q: xs[min(len(xs) - 1, math.ceil(q * len(xs)) - 1)]
    return {"n": len(flat), "sampled": len(taken), "half": at(many, 0.5), "most": at(many, 0.99), "most_abs": at(plain, 0.99)}


def _whole(vals):
    """The vector with every finite number replaced by the nearest whole one."""
    near_ = lambda x: float(round(x)) if math.isfinite(x) else x
    return [tuple(near_(x) for x in v) if isinstance(v, tuple) else near_(v) for v in vals]


def by_hash(ours, theirs, rel, abs_, exact):
    """What the sha256 of a reference of whole numbers says of a vector: True, it is within the tolerance at every index;
    False, it is not; None, the hash cannot tell. Where the tolerance is zero the texts are compared. Where it is less than one
    half at every value, a vector within it rounds to the reference, whose hash it then has: so the hash of the rounded vector
    either names the reference, against which every value is compared, or shows that some value is out of tolerance."""
    if "sha" not in theirs:
        return None
    if exact:
        return hashlib.sha256(_text(ours).encode()).hexdigest() == theirs["sha"]
    if not 0 <= rel < 1:
        return None
    ref = _whole(ours)
    if hashlib.sha256(_text(ref).encode()).hexdigest() == theirs["sha"]:
        return all((x != x and y != y) or _close(x, y, rel, abs_) for v, w in zip(ours, ref) for x, y in zip(_tup(v), _tup(w)))
    if all(_tolerances(x, rel, abs_) < 0.5 for v in ours for x in _tup(v) if math.isfinite(x)):
        return False
    return None


def _close(a, b, rel, abs_):
    if a is None or b is None:
        return a is None and b is None
    if a == b:
        return True
    if math.isinf(a) or math.isinf(b):  # an infinity matches only itself
        return False
    return abs(a - b) <= abs_ + rel * max(abs(a), abs(b))


NA_UNTOLD = ("NA (no value) in places where the reference has no number: its summary was written before NA was told from NaN, "
             "and what the entry declares (non_numbers) does not settle which of them the reference holds there")


def na_apart(ours, theirs, declared=None):
    """What the places of NA (no value) say against a vector beside a summary: None, nothing; (False, why), they differ; (None,
    why), it cannot be told. A summary with `na` counts and places the NA among its cells that are no number (na_places). One
    written before that counts them with the NaN, and what they are is read from the tokens the manifest entry declares
    (`declared`, its `non_numbers`; scripts/golden_audit.py holds the packs to them): NaN where it declares no NA, NA where
    it declares no nan. Where it declares both, or the caller knows no declaration, a vector with an NA is not judged: it is
    neither passed, as it was before, nor called wrong. A vector without one is held to the other checks as NaN."""
    k, places = na_places(ours)
    if "na" in theirs:
        if k != theirs["na"]:
            return False, f"NA (no value) at {k} places against {theirs['na']} (summary)"
        if places != theirs.get("nas"):
            return False, "the places of NA (no value) differ (summary)"
        return None
    nulls = theirs.get("nan", 0)
    if not nulls:
        return None                     # an NA of ours is then one NaN too many, which the count says
    if declared is not None and "NA" not in declared:
        return (False, f"NA (no value) at {k} places, and the reference has NaN: the entry declares no NA (summary)") if k else None
    if declared is not None and "nan" not in declared:
        mine = sum(1 for v in ours for x in (v if isinstance(v, tuple) else (v,)) if x != x)
        return (False, f"NA (no value) at {k} places against {nulls} (summary)") if k != mine else None
    return (None, NA_UNTOLD) if k else None


def summary_agree(ours, theirs, rel, abs_, mode="values", exact=False, declared=None):
    """(ok, detail, shape): whether a vector `ours` (canonical for the entry's mode, groups as
    tuples) matches an oracle's summary; `shape` is True when the lengths differ. `ok` is None where the
    summary cannot tell (na_apart), with the reason in `detail`; `declared`: the entry's `non_numbers`."""
    if len(ours) != theirs["n"]:
        return False, f"length {len(ours)} against {theirs['n']} (summary)", True
    mine = summarize(ours, proj=False)
    if theirs["kind"] == "tuple" or mine["kind"] == "tuple":
        if theirs["kind"] != mine["kind"]:
            return False, "one side is a vector of groups, the other of numbers", True
        if mine["members"] != theirs["members"]:
            return False, f"group members {mine['members']} against {theirs['members']}", True
        for k in ("nan", "pinf", "ninf"):
            if k in theirs and mine[k] != theirs[k]:
                return False, f"{k} count {mine[k]} against {theirs[k]} (summary)", False
        na = na_apart(ours, theirs, declared)
        if na:
            return (*na, False)
        sample = list(zip(theirs["idx"], mine["val"], theirs["val"], mine["len"], theirs["len"]))
        if "lens" in theirs and mine["lens"] != theirs["lens"]:
            for i, a, b, la, lb in sample:
                if la != lb:
                    return False, f"index {i}: {a!r} against {b!r} (summary sample)", False
            return False, "group sizes differ (sha256 of the sizes)", False
        if exact and "sha" in mine and "sha" in theirs:
            if mine["sha"] == theirs["sha"]:
                return True, "", False
            for i, a, b, la, lb in sample:
                if a != b or la != lb:
                    return False, f"index {i}: {a!r} against {b!r} (summary sample)", False
            return False, "groups differ (sha256 of the canonical text)", False
        # (a summary written before `lens` has no hash when its groups hold an infinity)
        if exact and "lens" in theirs and ("sha" in mine) != ("sha" in theirs):
            return False, "groups of whole numbers on one side only (exact)", False
        told = None if exact else by_hash(ours, theirs, rel, abs_, exact)
        nm = mine["members"]
        size = max(mine["sumabs"], theirs["sumabs"])
        if abs(mine["sum"] - theirs["sum"]) > abs_ * nm + rel * size + _room(rel, abs_, size):
            return False, f"sum {mine['sum']!r} against {theirs['sum']!r} (summary)", False
        for i, a, b, la, lb in sample:
            if la != lb or len(a) != len(b) or not all(
                    (x != x and y != y) or _close(x, y, rel, abs_) for x, y in zip(a, b)):
                return False, f"index {i}: {a!r} against {b!r} (summary sample)", False
        if "proj" in theirs:
            flat = [x for t in ours for x in _tup(t)]
            if nonfinite_sha(flat) != theirs.get("nonfin"):
                return False, "the positions of NaN or infinite group members differ (summary)", False
            ok, why = proj_agree(flat, theirs, rel, abs_, "group members")
            if not ok:
                return False, why, False
        return (True, "", False) if told is not False else (False, OFF_WHOLE, False)
    for k in ("nan", "pinf", "ninf"):
        if mine[k] != theirs[k]:
            return False, f"{k} count {mine[k]} against {theirs[k]} (summary)", False
    na = na_apart(ours, theirs, declared)
    if na:
        return (*na, False)
    if mode in ("ge", "le"):
        for i, b in zip(theirs["idx"], theirs["val"]):
            a = ours[i]
            if a != a or b is None:
                continue
            slack = abs_ if math.isinf(a) or math.isinf(b) else abs_ + rel * max(abs(a), abs(b))
            if (mode == "ge" and a < b - slack) or (mode == "le" and a > b + slack):
                return False, f"index {i}: {a!r} is not {mode} {b!r} (summary sample)", False
        return True, "", False
    if exact and mine["kind"] == "int" and theirs["kind"] == "int" and mine["sha"] != theirs["sha"]:
        for i, a, b in zip(theirs["idx"], mine["val"], theirs["val"]):
            if a != b:
                return False, f"index {i}: {a!r} against {b!r} (summary sample)", False
        return False, "integer vectors differ (sha256 of the canonical text)", False
    if exact and mine["kind"] != theirs["kind"]:
        return False, f"a {mine['kind']} vector against a {theirs['kind']} one (exact)", False
    nfin = mine["n"] - mine["nan"] - mine["pinf"] - mine["ninf"]
    size = max(mine["sumabs"], theirs["sumabs"])
    if abs(mine["sum"] - theirs["sum"]) > abs_ * nfin + rel * size + _room(rel, abs_, size):
        return False, f"sum {mine['sum']!r} against {theirs['sum']!r} (summary)", False
    for name in ("min", "max"):
        if not _close(mine[name], theirs[name], rel, abs_):
            return False, f"{name} {mine[name]!r} against {theirs[name]!r} (summary)", False
    for name in ("q", "top"):
        for i, (a, b) in enumerate(zip(mine[name], theirs[name])):
            if not _close(a, b, rel, abs_):
                return False, f"{name}[{i}] {a!r} against {b!r} (summary)", False
    for i, a, b in zip(theirs["idx"], mine["val"], theirs["val"]):
        if not _close(a, b, rel, abs_):
            return False, f"index {i}: {a!r} against {b!r} (summary sample)", False
    if "proj" in theirs and mine["kind"] in ("float", "int"):
        if nonfinite_sha(ours) != theirs.get("nonfin"):
            return False, "the positions of NaN or infinite values differ (summary)", False
        ok, why = proj_agree(ours, theirs, rel, abs_)
        if not ok:
            return False, why, False
    if not exact and by_hash(ours, theirs, rel, abs_, exact) is False:
        return False, OFF_WHOLE, False
    return True, "", False


OFF_WHOLE = ("some value is out of tolerance: the reference is of whole numbers, and the vector rounded to them has another "
             "sha256 (summary)")


def held(ours, theirs, rel, abs_, exact=False):
    """(whether a vector that agrees with a summary is within the tolerance at every index, what the summary can miss otherwise).
    Every index is held by the sample where it is the whole vector, and by the hash of a reference of whole numbers (by_hash)."""
    if whole(theirs) and theirs["kind"] != "tuple" or by_hash(ours, theirs, rel, abs_, exact):
        return True, None
    return False, reach(ours, theirs, rel, abs_)


def reach_text(r):
    """`reach` in words."""
    if r is None:
        return "held by statistics and a sample of the reference alone: an error of any size at a position not sampled can pass"
    num = lambda x: "any number of" if math.isinf(x) else f"{x:,.0f}" if x >= 10 else f"{x:.1f}"
    return (f"equal in the summary of the reference ({r['sampled']} of its {r['n']:,} values, {PROJ_BLOCKS * PROJ_K} weighted sums), not at "
            f"every index: one wrong value can pass if off by up to {num(r['half'])} tolerances at half of the places not sampled, "
            f"{num(r['most'])} at 99 of 100 (up to {r['most_abs']:.2g}); several made to cancel in the sums, if off by far more")


def binds(summary, exact=False):
    """Whether a summary holds every element of the vector, not only its statistics and the seeded
    sample: by the projections, or, where the row is compared exactly, by the hash."""
    return summary.get("n") == 0 or "proj" in summary or (exact and "sha" in summary) \
        or (summary.get("kind") == "tuple" and summary.get("members") == 0 and "lens" in summary)


def whole(summary):
    """Whether the sample of a summary is the whole vector."""
    return len(summary.get("idx", ())) == summary.get("n")


def is_exact(mode, tol):
    """Where a summary is compared by its hash: zero tolerance, or a partition or set mode."""
    return mode in ("partition", "sets", "edges", "cycles") or (float(tol.get("rel", 0)) == 0 and float(tol.get("abs", 0)) == 0)


_WEIGHTS: dict = {}


def block_weights(n: int) -> list[float]:
    """The sum of |r| of each (block, projection) of a vector of length n (projections)."""
    if n not in _WEIGHTS:
        _WEIGHTS[n] = projections([0.0] * n, bounds=True)[2]
    return _WEIGHTS[n]


def near(a, b, tol) -> bool:
    if a is None or b is None or a != a or b != b:
        return (a is None or a != a) and (b is None or b != b)
    return _close(a, b, tol["rel"], tol["abs"])


def summaries_agree(a: dict, b: dict, tol: dict, mode: str = "values") -> tuple[bool, str]:
    """(agree, the first difference) of two packed summaries, `tol` {abs, rel} what the two may be
    apart (scripts/sized_agreement.py says what an agreement here can miss)."""
    exact = is_exact(mode, tol)
    if a["n"] != b["n"]:
        return False, f"length {a['n']} against {b['n']}"
    if (a["kind"] == "tuple") != (b["kind"] == "tuple"):
        return False, "one side is a vector of groups, the other of numbers"

    def sample():
        for i, (x, y) in enumerate(zip(a["val"], b["val"])):
            xs, ys = (x, y) if isinstance(x, list) else ([x], [y])
            same = len(xs) == len(ys) and ("len" not in a or a["len"][i] == b["len"][i])
            if not same or not all(near(p, q, {"rel": 0, "abs": 0} if exact else tol) for p, q in zip(xs, ys)):
                return f"index {a['idx'][i]}: {x!r} against {y!r} (sample)"
        return ""
    if a["kind"] == "tuple" and a["members"] != b["members"]:
        return False, f"group members {a['members']} against {b['members']}"
    if a["kind"] == "tuple" and "lens" in a and "lens" in b and a["lens"] != b["lens"]:
        return False, "group sizes differ (sha256 of the sizes)"
    for k in ("nan", "pinf", "ninf"):
        if k in a and k in b and a[k] != b[k]:
            return False, f"{k} count {a[k]} against {b[k]}"
    if ("proj" in a and "proj" in b) and a.get("nonfin") != b.get("nonfin"):
        return False, "the positions of NaN or infinite values differ"
    if "na" in a and "na" in b and (a["na"], a.get("nas")) != (b["na"], b.get("nas")):
        return False, "the places of NA (no value) differ"
    why = sample()
    if why:
        return False, why
    if exact:
        if "sha" in a and "sha" in b:
            return (True, "") if a["sha"] == b["sha"] else (False, "sha256 of the canonical text differs")
        if a["kind"] != b["kind"] or ("sha" in a) != ("sha" in b):
            return False, f"a {a['kind']} vector against a {b['kind']} one (exact)"
    count = a["members"] if a["kind"] == "tuple" else a["n"] - a["nan"] - a["pinf"] - a["ninf"]
    if abs(a["sum"] - b["sum"]) > tol["abs"] * count + (tol["rel"] + PROJ_ROUND) * max(a["sumabs"], b["sumabs"]):
        return False, f"sum {a['sum']!r} against {b['sum']!r}"
    if a["kind"] != "tuple":
        for name in ("min", "max"):
            if not near(a[name], b[name], tol):
                return False, f"{name} {a[name]!r} against {b[name]!r}"
        for name in ("q", "top"):
            for i, (x, y) in enumerate(zip(a[name], b[name])):
                if not near(x, y, tol):
                    return False, f"{name}[{i}] {x!r} against {y!r}"
    why = projections_apart(a, b, tol)
    return not why, why


def projections_apart(a: dict, b: dict, tol: dict) -> str:
    """The first projection in which two summaries of vectors that agree within `tol` could not differ so, "" where none is."""
    if not ("proj" in a and "proj" in b and 0 <= tol["rel"] < 1):
        return ""
    # a summary of groups keeps no extremes of its members: the sum of the magnitudes alone bounds them
    big = math.inf if a["kind"] == "tuple" else max((abs(v) for s in (a, b) for v in (s["min"], s["max"]) if v is not None), default=0.0)
    total = max(a["sumabs"], b["sumabs"])
    if len(a["proj"]["dot"]) != len(b["proj"]["dot"]):
        return f"projections {len(a['proj']['dot'])} against {len(b['proj']['dot'])}"
    for k, (w, x, y) in enumerate(zip(block_weights(a["members"] if a["kind"] == "tuple" else a["n"]), a["proj"]["dot"], b["proj"]["dot"])):
        size = min(w * big, total) if w else 0.0
        allow = tol["abs"] * w + tol["rel"] * (size + tol["abs"] * w) / (1 - tol["rel"]) + 2 * PROJ_ROUND * size
        if abs(x - y) > allow:
            return (f"block {k // PROJ_K}, projection {k % PROJ_K}: {x!r} against {y!r}, further than "
                    f"the tolerance allows ({allow:.3g})")
    return ""


def filled_apart(a: dict, b: dict, tol: dict, c: float) -> str:
    """What two summaries of numbers show against `b` being `a` with the constant `c` in places where `a` has no value, "" where
    nothing: the length, the counts of NaN and infinities, the numbers drawn, the sum, the extremes, the largest values and, where c
    is 0 or infinite (which a projection counts as 0), the projections. The deciles move with the constant and are not asked,
    nor are the projections with another c: the places are not in a summary. So where `b` has no value somewhere too, nothing here says that
    `a` has none there: the caller calls that open (scripts/sized_agreement.py as_the_forms_say)."""
    if a["kind"] == "tuple" or b["kind"] == "tuple":
        return "groups, and no vector of numbers"
    if a["n"] != b["n"]:
        return f"length {a['n']} against {b['n']}"
    k = a["nan"] - b["nan"]
    if k < 0:
        return f"no value at {b['nan']} places against {a['nan']}"
    for name, v in (("pinf", math.inf), ("ninf", -math.inf)):
        if b[name] != a[name] + (k if c == v else 0):
            return f"{name} count {b[name]} against {a[name]}" + (f" and {k} places filled" if c == v else "")
    for i, x, y in zip(a["idx"], a["val"], b["val"]):
        if not (near(x, y, tol) or x is None and y is not None and near(c, y, tol)):
            return f"index {i}: {x!r} against {y!r} (sample)"
    put = [c] * k if math.isfinite(c) else []
    m = a["n"] - a["nan"] - a["pinf"] - a["ninf"] + len(put)
    if not abs(a["sum"] + math.fsum(put) - b["sum"]) <= tol["abs"] * m + (tol["rel"] + PROJ_ROUND) * max(
            a["sumabs"] + abs(math.fsum(put)), b["sumabs"]) < math.inf:
        return f"sum {b['sum']!r} against {a['sum']!r}" + (f" and {k} times {c!r}" if put else "")
    top = sorted(a["top"] + put[:TOP], reverse=True)[:TOP]
    for i, (x, y) in enumerate(zip(top, b["top"])):
        if not near(x, y, tol):
            return f"the largest values: {y!r} against {x!r}"
    low = min([v for v in (a["min"], *put[:1]) if v is not None], default=None)
    if len(top) != len(b["top"]) or not near(low, b["min"], tol):
        return f"min {b['min']!r} against {low!r}"
    return projections_apart(a, b, tol) if c == 0 or not put else ""


def unflatten(flat, mode):
    """A flat vector of the verify lane (references.flatten) back as the canonical vector
    summarize reads: groups as tuples (in `sets` mode every element is a group, as the harness
    writes it)."""
    flat = list(flat)
    if len(flat) >= 2 and flat[0] == -math.inf and float(flat[1]).is_integer() and flat[1] >= 0:
        k, i, out = int(flat[1]), 2, []
        try:
            for _ in range(k):
                ln = int(flat[i])
                out.append(tuple(flat[i + 1:i + 1 + ln]))
                i += 1 + ln
            if i == len(flat):
                return out
        except (IndexError, ValueError, OverflowError):
            pass
    if mode in ("sets", "edges", "cycles"):
        return [(v,) for v in flat]
    return flat


# ---------------------------------------------------------------------- packs

def _dec(v):
    if isinstance(v, list):
        return tuple(float("nan") if x is None else float(x) for x in v)
    return float("nan") if v is None else float(v)


def _full(rec):
    """The values of a `full` record. JSON spells every cell that is no number as null; `na` lists those of them that are NA, no
    value, by their place among the members laid end to end (a record without it holds none, or was written before)."""
    vals, na, i = [], set(rec.get("na") or ()), 0
    for v in rec["full"]:
        if isinstance(v, list):
            vals.append(tuple(cells.NA if i + j in na else _dec(x) for j, x in enumerate(v)))
            i += len(v)
        else:
            vals.append(cells.NA if i in na else _dec(v))
            i += 1
    return vals


def pack_path(d, oracle, fixture):
    return os.path.join(d, GOLDEN, oracle, fixture + ".json.gz")


def read_pack(d, oracle, fixture):
    p = pack_path(d, oracle, fixture)
    if not os.path.exists(p):
        return None
    with gzip.open(p, "rb") as fh:
        pack = json.loads(fh.read().decode())
    if pack.get("oracle") != oracle or pack.get("fixture") != fixture:
        raise SizedError(f"{os.path.relpath(p, d)}: names {pack.get('oracle')}/{pack.get('fixture')}")
    return pack


def lookup(pack, entry):
    """("full", values) | ("summary", dict) | ("skipped", reason) | None."""
    if pack is None:
        return None
    rec = pack["entries"].get(entry)
    if rec is not None:
        if "full" in rec:
            return "full", _full(rec)
        return "summary", rec["summary"]
    if entry in pack.get("skipped", {}):
        return "skipped", pack["skipped"][entry]
    return None


def inadmissible_goldens(d, limits, manifest):
    """Every golden of the directory's packs (values and skip records) that the admission rule does
    not admit on its fixture, whichever candidate is judged: ["oracle/fixture/entry: why"]. A pack
    entry the manifest does not name is listed too. `manifest`: references.load_manifest(d)."""
    specs = {key: spec for _a, key, spec in manifest}
    out = []
    gdir = os.path.join(d, GOLDEN)
    for oracle in sorted(os.listdir(gdir)) if os.path.isdir(gdir) else []:
        for name in sorted(os.listdir(os.path.join(gdir, oracle))):
            if not name.endswith(".json.gz"):
                continue
            fixture = name[:-len(".json.gz")]
            mp = os.path.join(d, FIXTURES, fixture, "meta.json")
            if not os.path.exists(mp):
                continue
            with open(mp) as f:
                meta = json.load(f)
            pack = read_pack(d, oracle, fixture)
            for key in sorted(set(pack["entries"]) | set(pack.get("skipped", {}))):
                spec = specs.get(key)
                if spec is None or oracle not in (spec.get("oracles") or {}):
                    out.append(f"{oracle}/{fixture}/{key}: no such (entry, oracle) in the manifest")
                    continue
                why = admission(limits, oracle, spec, spec["oracles"][oracle] or {}, meta["n"], meta["m"],
                                meta.get("size"))
                if why is not None:
                    out.append(f"{oracle}/{fixture}/{key}: {why}")
    return out


# ---------------------------------------------------------------------- assets

def _sha_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def asset_meta(d):
    p = os.path.join(d, "SIZED.json")
    if not os.path.exists(p):
        return None
    with open(p) as f:
        return json.load(f)


def graph_digest(n, directed, weighted, edges_csv):
    """sha256 of the graph a fixture holds: its node count, direction and weights, and the bytes of
    its edges.csv (the edge rows in the order the reader made them). A source file read by another
    reader (node numbering, edge order, weights, a mis-parse that keeps the counts) is another graph
    with another digest. Equal to the harness's (sizes/sized.py)."""
    h = hashlib.sha256(f"sized graph 1\n{int(n)} {int(bool(directed))} {int(bool(weighted))}\n".encode())
    h.update(edges_csv)
    return h.hexdigest()


def _data_rows(path):
    with open(path, "rb") as f:
        return max(0, sum(1 for _ in f) - 1)


def real_problems(d, name, fm, lock):
    """Why a fixture that is not a generated one is not admitted ([] when it is): a real network
    built from a pinned source file. `lock`: the asset's sizes/sources.lock.json."""
    out = []
    pin = lock.get(fm.get("pinned_source")) if isinstance(lock, dict) else None
    if not isinstance(pin, dict) or not pin.get("sha256"):
        return [f"{name}: not a generated fixture and its source {fm.get('pinned_source')!r} is not pinned "
                f"in {SOURCES}"]
    if fm.get("pinned_source") != name:
        out.append(f"{name}: built from the pinned source {fm.get('pinned_source')!r}, not its own")
    want = pin["sha256"]
    raw = os.path.join(d, FIXTURES, name, RAW)
    if not os.path.isfile(raw):
        out.append(f"{name}: no {RAW} to check against the pin")
    else:
        if _sha_file(raw) != want:
            out.append(f"{name}: {RAW} sha256 is not the pinned {want}")
        if os.path.getsize(raw) != pin.get("bytes"):
            out.append(f"{name}: {RAW} is {os.path.getsize(raw)} bytes, the pin has {pin.get('bytes')}")
    if fm.get("source_sha256") != want:
        out.append(f"{name}: meta.json source_sha256 {fm.get('source_sha256')!r} is not the pinned {want}")
    if not str(fm.get("spec", "")).endswith(":" + want):
        out.append(f"{name}: meta.json spec {fm.get('spec')!r} does not name the pinned sha256")
    for k_meta, k_pin in (("n", "n"), ("m", "m"), ("directed", "directed"), ("weighted", "weighted"),
                          ("url", "url"), ("licence", "licence")):
        if fm.get(k_meta) != pin.get(k_pin):
            out.append(f"{name}: meta.json {k_meta} {fm.get(k_meta)!r} is not the pin's {pin.get(k_pin)!r}")
    edges = os.path.join(d, FIXTURES, name, "edges.csv")
    if os.path.isfile(edges) and _data_rows(edges) != pin.get("m"):
        out.append(f"{name}: edges.csv has {_data_rows(edges)} edge rows, the pin has {pin.get('m')}")
    # The graph the reader made of the pinned file, not only the file: a pin that records it
    # (graph_sha256; assets cut before it was recorded carry none) must be met by edges.csv, and
    # meta.json must name it.
    if pin.get("graph_sha256"):
        if fm.get("graph_sha256") != pin["graph_sha256"]:
            out.append(f"{name}: meta.json graph_sha256 {fm.get('graph_sha256')!r} is not the pin's "
                       f"{pin['graph_sha256']}")
        if os.path.isfile(edges):
            with open(edges, "rb") as fh:
                body = fh.read()
            have = graph_digest(pin.get("n"), pin.get("directed"), pin.get("weighted"), body)
            if have != pin["graph_sha256"]:
                # the digest is of the bytes the harness writes (LF line ends on every platform): a
                # copy rewritten as text on Windows (CRLF) is another file, named as such
                why = ("its lines end in CRLF: a copy rewritten as text, not the file the harness wrote"
                       if b"\r\n" in body else "another reading of the same source file")
                out.append(f"{name}: edges.csv makes the graph {have}, not the pin's graph_sha256 "
                           f"{pin['graph_sha256']} ({why})")
    gdir = os.path.join(d, GOLDEN)
    for oracle in sorted(os.listdir(gdir)):
        pack = os.path.join(gdir, oracle, name + ".json.gz")
        if os.path.isfile(pack):
            with gzip.open(pack, "rb") as fh:
                have = json.loads(fh.read().decode()).get("source_sha256")
            if have != want:
                out.append(f"{GOLDEN}/{oracle}/{name}.json.gz: computed on {have!r}, not the pinned {want}")
    return out


def check_asset(d):
    """Problems of an extracted sized asset: SIZED.json, every file against FILES.sha256, the
    parts judging needs, and only admitted fixtures of the asset's tier: generated ones (meta.json
    `source`), or real networks tied to their pin (real_problems)."""
    out = []
    meta = asset_meta(d)
    listing = os.path.join(d, "FILES.sha256")
    if meta is None or not os.path.exists(listing):
        return [f"{d}: no SIZED.json and FILES.sha256 (not a sized asset)"]
    if meta.get("schema") != SIZED_SCHEMA:
        out.append(f"SIZED.json: schema {meta.get('schema')!r}, this runner reads {SIZED_SCHEMA}")
    if meta.get("kind") != "sized":
        out.append(f"SIZED.json: kind {meta.get('kind')!r}, not a sized asset")
    if meta.get("tier") not in TIERS:
        out.append(f"SIZED.json: tier {meta.get('tier')!r}")
    listed = {}
    with open(listing) as f:
        for line in f:
            dg, p = line.rstrip("\n").split("  ", 1)
            listed[p] = dg
    have = set()
    for root, _dirs, files in os.walk(d):
        for name in files:
            rel = os.path.relpath(os.path.join(root, name), d).replace(os.sep, "/")
            if rel != "FILES.sha256":
                have.add(rel)
    for p in sorted(have ^ set(listed)):
        out.append(f"{p}: " + ("not in FILES.sha256" if p in have else "in FILES.sha256, missing"))
    for p in sorted(have & set(listed)):
        if _sha_file(os.path.join(d, p)) != listed[p]:
            out.append(f"{p}: sha256 differs from FILES.sha256")
    for part in (LIMITS, "manifest", FIXTURES, GOLDEN):
        if not os.path.exists(os.path.join(d, part)):
            out.append(f"no {part}")
    if out:
        return out
    names = sorted(x for x in os.listdir(os.path.join(d, FIXTURES))
                   if os.path.isfile(os.path.join(d, FIXTURES, x, "meta.json")))
    if names != sorted(meta.get("fixtures") or []):
        out.append(f"SIZED.json lists fixtures {meta.get('fixtures')}, the asset holds {names}")
    lock = None
    for name in names:
        with open(os.path.join(d, FIXTURES, name, "meta.json")) as f:
            fm = json.load(f)
        if not str(fm.get("source", "")).startswith(GENERATED):
            if lock is None:
                try:
                    with open(os.path.join(d, SOURCES)) as f:
                        lock = json.load(f)
                except (OSError, ValueError):
                    lock = {}
            out += real_problems(d, name, fm, lock)
            lp = os.path.join(d, LICENCES)
            notice = ""
            if os.path.isfile(lp):
                with open(lp, encoding="utf-8") as f:
                    notice = f.read()
            if name not in notice:
                out.append(f"{name}: {LICENCES} does not carry its attribution and licence notice")
        if fm.get("size") != meta.get("tier"):
            out.append(f"{name}: tier {fm.get('size')!r}, the asset's is {meta.get('tier')!r}")
    return out


def open_asset(path, sha256, dest):
    """Check the archive's sha256, extract it into `dest` and check every file (check_asset).
    Returns (dest, SIZED.json)."""
    import tarfile
    have = _sha_file(path)
    if have != sha256:
        raise SizedError(f"{os.path.basename(path)}: sha256 {have} is not the pinned {sha256}")
    import zstandard
    os.makedirs(dest, exist_ok=True)
    with open(path, "rb") as f, zstandard.ZstdDecompressor().stream_reader(f) as z, \
            tarfile.open(fileobj=z, mode="r|") as t:
        for m in t:
            if not m.isfile() or m.name.startswith("/") or ".." in m.name.split("/"):
                raise SizedError(f"{os.path.basename(path)}: unexpected member {m.name!r}")
            t.extract(m, dest, filter="data") if hasattr(tarfile, "data_filter") else t.extract(m, dest)
    bad = check_asset(dest)
    if bad:
        raise SizedError("sized asset: " + "; ".join(bad[:5]))
    return dest, asset_meta(dest)


def pin_problems(meta, pin, sha256):
    """Differences between an opened sized asset and the candidate's pin.toml [sized.<tier>]
    ({tag, commit, sha256})."""
    out = [f"pin.toml [sized.{meta.get('tier')}]: no {k}" for k in ("tag", "commit", "sha256") if not pin.get(k)]
    if out:
        return out
    if sha256 != pin["sha256"]:
        out.append(f"sized asset sha256 {sha256} is not the pinned {pin['sha256']}")
    if meta.get("version") != pin["tag"]:
        out.append(f"SIZED.json version {meta.get('version')!r} is not the pinned tag {pin['tag']!r}")
    if meta.get("harness_commit") != pin["commit"]:
        out.append(f"SIZED.json harness commit {meta.get('harness_commit')!r} is not the pinned {pin['commit']!r}")
    return out


def label(d):
    meta = asset_meta(d)
    if meta:
        return f"sized-{meta['tier']}-{meta['version']}@{meta['harness_commit']}"
    return "dir:" + os.path.abspath(d)


def fixture_names(d):
    base = os.path.join(d, FIXTURES)
    if not os.path.isdir(base):
        raise SizedError(f"{d}: no {FIXTURES}/ (build it with sizes/gen.py, or give a sized asset)")
    return sorted(x for x in os.listdir(base) if os.path.isfile(os.path.join(base, x, "meta.json")))
