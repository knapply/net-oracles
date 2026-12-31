"""Answers that are estimates from random draws: what a row that rests on them may say.

A walk's end, the edges of a random tree or the curve of an epidemic has an exact value, and a tool
that draws gives an estimate of it. Three things follow, and the first two were missing:

- where a side is exact (its `precision` in the manifest, or a network small enough for the definition
  to enumerate: `exact_nodes`, `exact_dyads`), the candidate is held to that side at its precision. A
  tool that draws says so, with the number of its draws, in entries.toml:

      [estimates]
      rw_end = {draws = 20000}

  Only an entry of runner/catalog/sampling.toml may be declared, with at least the draws the entry asks
  for (its params), or for a mean those of a tool that is a side of it (`fewest`);
- a declared estimate is held to what its own draws allow. For shares (`[[share]]`) every index has the
  Bernstein bound of a share p from N draws, a share of exactly 0 or 1 is met exactly, the sum is the
  one every estimate has where there is one (`[[total]]`), and all indices together pass the joint test
  below. For means (`[[mean]]`, one to four numbers that move together) the entry's tolerance, which is
  derived for the draws it asks for, shrinks with the square root of the draws; there is no joint test,
  because so few correlated numbers admit none that is tighter than the tolerance itself;
- no such row holds a value. It is counted as `within_sampling`, never as agreed, and says whose draws
  leave the room and whether any side of the cell is exact.

The joint test. X in [0, 1]^k is one draw, x the mean of N draws, p the truth, and at most `most` of the
entries of X are 1 at once (a walk ends at one node: 1; a curve has every node in one compartment at each
step: the number of steps). Cov(X) <= E[X X^t], and by Gershgorin's circles on D^-1/2 E[X X^t] D^-1/2,
D = diag(p), scaled by D^1/2, its largest eigenvalue is at most lam = max_i sum_j min(1, p_j / p_i), and
at most `most`. So Q = N sum_i (x_i - p_i)^2 / p_i is, in the normal limit, a sum of squares with weights
between 0 and lam whose sum is at most T = sum_i (1 - p_i), and the Chernoff bound of such a sum is
largest when the weights are 0 or lam: P(Q >= lam y) <= exp(-(y - v - v ln(y / v)) / 2), v = T / lam.
Indices with fewer than FEWEST expected draws are left to their own bound, for they are not normal.
False alarms: INDEX_ALARM and JOINT_ALARM per vector (a correct estimate is refused with at most that
probability; runner/tests/test_estimates.py measures the rate on simulated draws at a hundred to a
thousand times these levels, where it can be measured, and passes every committed estimate).

What no test can tell. An error below the sampling error of the draws named is not seen, here or by
anyone who has the estimate alone: that is why these rows are not among those that agree."""
import math
import os
import tomllib

CATALOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "catalog", "sampling.toml")
INDEX_ALARM = 1e-6       # of one vector, shared among its indices
JOINT_ALARM = 1e-6       # of the joint test of one vector
FEWEST = 10.0            # expected draws below which an index is left out of the joint test
SURE = 1e-12             # a share this close to 0 or 1 is that
EXACT = {"abs": 1e-9, "rel": 1e-9}      # what an enumerated or solved expectation is held to


class EstimateError(ValueError):
    """The candidate's [estimates] table cannot be read as it is."""


def load(path=CATALOG):
    """{entry: {"kind", "draws", "references", "most", "factor", "exact_nodes", "exact_dyads"}}"""
    with open(path, "rb") as f:
        t = tomllib.load(f)
    out = {}
    for kind in ("share", "mean", "search"):
        for b in t.get(kind, []):
            for e in b["entries"]:
                if e in out:
                    raise ValueError(f"{path}: {e} is listed twice")
                out[e] = {"kind": kind, "draws": int(b.get("draws", 0)), "references": dict(b.get("references", {})),
                          "most": b.get("most"), "factor": float(b.get("factor", 1.0)),
                          "exact_nodes": dict(b.get("exact_nodes", {})), "exact_dyads": dict(b.get("exact_dyads", {}))}
    return out


def load_rounded(path=CATALOG):
    """{(entry, source): decimals}: the sides whose values the tool rounds."""
    with open(path, "rb") as f:
        return {(e, b["source"]): int(b["decimals"]) for b in tomllib.load(f).get("rounded", []) for e in b["entries"]}


def fewest(rec):
    """The least number of draws a candidate may declare: the entry's, or for a mean those of a tool that is itself
    a side of it, if fewer. A mean's tolerance is scaled to the draws named, so the call of that tool
    (ergm: 4,000 networks where the entry asks for 20,000) can be told as it is and is judged for what it is."""
    return min([rec["draws"], *(rec["references"].values() if rec["kind"] == "mean" else ())])


def declared(table, catalog, entries):
    """{entry: draws} of a candidate's [estimates] table, or EstimateError."""
    out = {}
    for e, v in (table or {}).items():
        n = v.get("draws") if isinstance(v, dict) and set(v) == {"draws"} else None
        if isinstance(n, bool) or not isinstance(n, int) or n < 1:
            raise EstimateError(f"entries.toml [estimates]: {e} needs draws, a positive whole number, and nothing else")
        if e not in catalog or catalog[e]["kind"] == "search":
            raise EstimateError(f"entries.toml [estimates]: {e} is no measure whose answer is estimated from draws against "
                                "an exact value or a longer run (runner/catalog/sampling.toml)")
        if n < fewest(catalog[e]):
            raise EstimateError(f"entries.toml [estimates]: {e} asks for {fewest(catalog[e])} draws, not {n}")
        if e not in entries:
            raise EstimateError(f"entries.toml [estimates]: {e} has no call in [verify]")
        out[e] = n
    return out


def draws_behind(rec, source, n, directed):
    """The draws behind a source's value on a network of n nodes, 0 where it is exact."""
    if n <= rec["exact_nodes"].get(source, -1) or n * (n - 1) // (1 if directed else 2) <= rec["exact_dyads"].get(source, -1):
        return 0
    return int(rec["references"].get(source, 0))


def solve(f, lo, hi):
    """The root of an increasing function between lo and hi."""
    for _ in range(80):
        mid = (lo + hi) / 2
        lo, hi = (lo, mid) if f(mid) > 0 else (mid, hi)
    return hi


def chi_most(v, alarm):
    """y > v with exp(-(y - v - v ln(y / v)) / 2) = alarm: a sum of squares of v degrees exceeds y with at
    most that probability (Chernoff; v need not be whole)."""
    need = 2 * math.log(1 / alarm)
    return solve(lambda y: y - v - v * math.log(y / v) - need, v, 2 * v + 4 * need + 1)


def one_draw(rec, draws, reference):
    """The variance of the difference in units of p (1 - p): 1 / N of the candidate and of the reference."""
    return rec["factor"] * ((1.0 / draws if draws else 0.0) + (1.0 / reference if reference else 0.0))


def truth(ours, ref, draws, reference):
    """The shares both sides estimate: the exact side's, or the mean of the two weighted by their draws."""
    if not reference or not draws:
        return list(ref if not reference else ours)
    return [(draws * a + reference * b) / (draws + reference) for a, b in zip(ours, ref)]


def index_most(p, k, var, alarm=INDEX_ALARM):
    """How far a share may lie from the other where the truth is p (Bernstein): k indices share the alarm."""
    if p <= SURE or p >= 1 - SURE:
        return SURE
    need = math.log(2 * k / alarm)
    third = need * var / 3
    return third + math.sqrt(third * third + 2 * need * var * p * (1 - p))


def widest(rec, draws, reference, flat):
    """The most that any share of two finite samples may differ by (index_most at a share of 1/2): the
    tolerance of a row between two tools that draw, where another side of the cell is exact and decides.
    Within it `unlike` holds each index to the bound of its own share, and all of them to the joint test."""
    return index_most(0.5, max(1, len(values_at(flat))), one_draw(rec, draws, reference))


def joint(ours, ref, p, var, most=None, alarm=JOINT_ALARM):
    """(Q, the most it may be) of the joint test, or None where no index has enough draws."""
    keep = [(a, b, q) for a, b, q in zip(ours, ref, p) if q / var >= FEWEST and q < 1 - SURE]
    if not keep:
        return None
    total = sum(1 - q for _a, _b, q in keep)
    ps = sorted(q for _a, _b, q in keep)
    lam, below = 1.0, 0.0
    for i, q in enumerate(ps):          # sum_j min(1, p_j / p_i): those below in proportion, the rest whole
        lam = max(lam, below / q + len(ps) - i)
        below += q
    lam = min(lam, float(most)) if most else lam
    return (sum((a - b) ** 2 / q for a, b, q in keep) / var, lam * chi_most(max(total / lam, 1e-9), alarm))


def values_at(flat):
    """The indices of the values of a flat vector: a table's own marks (-inf, the number of its rows, the
    length of each; runner/references.py flatten) are no shares."""
    if not flat or flat[0] != -math.inf or len(flat) < 2:
        return range(len(flat))
    out, i = [], 2
    try:
        for _ in range(int(flat[1])):
            k = int(flat[i])
            out.extend(range(i + 1, i + 1 + k))
            i += 1 + k
    except (IndexError, ValueError, OverflowError):
        return range(len(flat))
    return out if i == len(flat) else range(len(flat))


def unlike(ours, ref, est, alarm=None):
    """Why two vectors of shares cannot be estimates of one truth from the draws named, or "". The
    vectors have one shape (the comparison before this refused any other)."""
    pairs = [(ours[i], ref[i]) for i in values_at(ref) if math.isfinite(ours[i]) and math.isfinite(ref[i])]
    if not pairs or not (est["draws"] or est["reference"]):
        return ""
    a, b = [x for x, _y in pairs], [y for _x, y in pairs]
    var = one_draw(est, est["draws"], est["reference"])
    p = truth(a, b, est["draws"], est["reference"])
    k = len(p)
    for i, (x, y, q) in enumerate(zip(a, b, p)):
        most = index_most(q, k, var, alarm or INDEX_ALARM)
        if not 0 <= x <= 1 + SURE or abs(x - y) > most + 1e-12:
            return (f"value {i}: {x!r} beside {y!r}, more than the {most:.3g} that {said(est)} allow at a share of {q:.3g}")
    got = joint(a, b, p, var, est.get("most"), alarm or JOINT_ALARM)
    if got and got[0] > got[1]:
        return (f"all {k} values together: the sum of squares is {got[0]:.4g}, and {said(est)} allow {got[1]:.4g} "
                f"(false alarm {alarm or JOINT_ALARM:g})")
    return ""


def reach(ref, est, tol):
    """The most by which one value of a row that passes may be off, whichever it is: the row's tolerance and, for shares, the
    bound of the index at the share nearest to one half (the joint test, which sees all values, can only allow less)."""
    vals = [ref[i] for i in values_at(ref) if math.isfinite(ref[i])]
    rel = float(tol.get("rel", 0))                 # of the larger of the two values (judge._eq), so of the wrong one too
    most = (float(tol.get("abs", 0)) + rel * max(map(abs, vals), default=0.0)) / (1 - rel) if rel < 1 else math.inf
    if est["kind"] != "share" or not vals or not (est["draws"] or est["reference"]):
        return most
    var = one_draw(est, est["draws"], est["reference"])
    return min(most, max(index_most(min(max(q, 0.0), 1.0), len(vals), var) for q in vals))


def said(est):
    n, m = est["draws"], est["reference"]
    return " and ".join([f"{n} draws of the candidate"] * bool(n) + [f"{m} draws of the reference"] * bool(m))


def scale(rec, draws, reference):
    """The factor on a mean's tolerance, which is derived for the draws the entry asks for: 1 at those."""
    if not draws:
        return 1.0
    return math.sqrt(one_draw(rec, draws, reference) / one_draw(rec, rec["draws"], reference))
