"""How far a returned answer lies from the exact one, computed from the answer itself.

    python3 scripts/answer_bounds.py show  [entry ...]     # every bound, one line per fixture
    python3 scripts/answer_bounds.py check [entry ...]     # exit 1 where a row breaks its tolerance
    python3 scripts/answer_bounds.py plants [entry ...]    # only the planted values, all of which must fail

An iterative tool stops where its own rule says, and that rule is often undocumented, so nothing
about the method says how far its answer is from the limit. The answer itself does: put it into
the equation the exact value solves and what is left over (the score of a likelihood, the residual
of a linear system, the gradient of an objective) bounds the distance. The bounds here use the
network and one side's returned values only, never another tool's value, and each is a proven
inequality, not a first-order estimate:

likelihood (the relational event fits, the logistic regressions of the pseudo-likelihood). The log
    likelihood is concave. At the returned b let g be the score, H the information matrix, s =
    H^-1 g (the Newton step), l = sqrt(g' H^-1 g), and D the largest range of x' u over one risk
    set (for a dyad's logit: the largest |x' u|) among the directions u with u' H u = 1. The third
    derivative of a log-sum-exp in a direction u is at most its range times the second (a third
    central moment of a bounded variable), so along b + t d the information stays within exp(+-r)
    of H, r = D |d|_H (|d|_H = sqrt(d' H d)). With d the exact way to the maximum this gives
    |d|_H (1 - exp(-r)) / r <= l, hence where D l < 1 the maximum exists and |d|_H <= R =
    -log(1 - D l) / D; and |d_i - s_i| <= sqrt((H^-1)_ii) ((exp(D R) - 1) / (D R) - 1) R, the
    second-order term. Bound of coefficient i: |s_i| plus that term. Where D l >= 1 the answer is
    too far from any maximum for a bound: inf.
pagerank. The exact vector solves x = G(x) = d M x + (1 - d) p, M column-stochastic. A returned y
    leaves r = G(y) - y, and x - y = (I - d M)^-1 r, whose 1-norm is at most |r|_1 / (1 - d),
    which bounds every element too.
minres (the continuous core-periphery fit). The coreness c >= 0 minimizes f(c) = sum over the pairs
    of (a_ij - c_i c_j)^2, a quartic, so its Hessian changes by at most L |e| within a distance |e|
    of the point, L from its third and fourth derivatives. With g the gradient and m the smallest
    eigenvalue of the Hessian on the positive coordinates (a zero coordinate stays zero where its
    gradient is positive, or where it is an isolated node's), the Newton-Kantorovich theorem gives
    a minimizer within 2 |g| / m once h = L |g| / m^2 <= 1/2. That it is the best minimizer is the
    definition's search from 21 starts, held by core_periphery_minres. The entry's tolerance is
    derived from the objective: no wider than the error that leaves the objective equal to its
    minimum in double precision (objective_window), on every network with a residual left.

Each bound adds the rounding of its own evaluation: the score, residual and gradient are sums of
terms of which each is known within a few units in the last place, so n u times the sum of their
absolute values (Higham's gamma_n) is added to them first.

A bound never decides that an answer is right: a wrong answer gets a large bound. The check is
that every compared row's bound is within the tolerance its manifest entry allows that side, so the
tolerance is a statement about the distance from the exact value and not about the distance
between two tools; that a row declared as differing (differs_on) breaks it, since otherwise the
declaration is stale; and that the definition's value lies within the tool's own bound plus its
own. `check` first moves a value of each entry and side to just outside its tolerance and demands
that it fails.
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT, ROOT / "harness", ROOT / "harness" / "oracles"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
import common  # noqa: E402
import ergm_definition_oracle as ergm  # noqa: E402
import groups_definition_oracle as groups  # noqa: E402
import rem_definition_oracle as rem  # noqa: E402
from runner import declared  # noqa: E402
from tool_common import node_rule  # noqa: E402

U = 2.0 ** -53
# A side that maximizes another likelihood than the entry's, by its own convention (the entry
# declares it as differing everywhere): bounded on its own likelihood, except on the networks
# named, where it is outside its tolerance of that maximum too. remstimate gives the simultaneous
# events of a time point one normalizer (findings F093). With k events to one normalizer that is no
# probability, and it need not be bounded: it grows without end along a direction d where sum over
# the events of d'x exceeds sum over the time points of the largest d'x of the risk set. Each
# network carries the direction that shows this (own_slope), or EARLY where the maximum exists and
# the tool stops short of it (own_maximum; F250, held back until a program shows it).
EARLY = None
OWN = {("rem_fit_ties", "remstats"): {
    "complete5_dir": (0, 1, 1), "real_small_bea_use71": (0, 1, 1), "real_small_state_migration": (0, 1, 1),
    "complete6": EARLY, "gnp_dir_dense": EARLY}}
# entry -> (kind, the sides whose returned values are bounded). Every side is held to its own
# tolerance.
ROWS = {
    **{f"rem_fit_{k}": ("rem", ("remstats", "definition"))
       for k in ("basic", "closure", "activity", "recency", "decay", "window", "ties")},
    **{k: ("logit", ("ergm", "definition"))
       for k in ("ergm_mple_undirected", "ergm_mple_directed", "ergm_fit_mple",
                 "ergm_fit_mple_directed")},
    **{k: ("pagerank", ("rustworkx", "definition"))
       for k in ("pagerank", "pagerank_networkx", "pagerank_weighted", "pagerank_personalized",
                 "pagerank_personalized_networkx", "pagerank_uniform_dangling")},
    "core_periphery_minres_coreness": ("minres", ("definition",)),
}


def concave_bound(g, rounding, info, widest):
    """Per coefficient, how far the maximum may lie (see `likelihood` above). g: the score;
    rounding: what its evaluation may be off by; info: the information matrix; widest(inv):
    a bound on D for the inverse information `inv`."""
    try:
        inv = np.linalg.inv(info)
    except np.linalg.LinAlgError:
        return np.full(len(g), math.inf)
    if not np.all(np.diag(inv) > 0):
        return np.full(len(g), math.inf)
    step = np.abs(inv @ g) + np.abs(inv) @ rounding
    lam = math.sqrt(max(float(g @ inv @ g), 0.0)) + math.sqrt(float(rounding @ np.abs(inv) @ rounding))
    diam = widest(inv)
    if not diam * lam < 1:
        return np.full(len(g), math.inf)
    radius = -math.log1p(-diam * lam) / diam
    r = diam * radius
    second = math.expm1(r) / r - 1 if r > 1e-6 else r      # (e^r - 1) / r - 1 <= r for r <= 1
    return step + np.sqrt(np.diag(inv)) * second * radius


def closure(a, b):
    """sum_h min(a[s, h], b[h, r]) for every (s, r), h not s or r: rem.closure of the triad `min`,
    over the actors with a tie on both sides only (scripts/tests/test_answer_bounds.py holds the
    two equal). The matrices hold no negative weight and no self-event."""
    out = np.zeros_like(a)
    for h in np.flatnonzero((a != 0).any(axis=0) & (b != 0).any(axis=1)):
        s, r = np.flatnonzero(a[:, h]), np.flatnonzero(b[h])
        out[np.ix_(s, r)] += np.minimum.outer(a[s, h], b[h, r])
    return out


CLOSURES = {"transitive": lambda x: closure(x, x), "cyclic": lambda x: closure(x, x).T,
            "shared_out": lambda x: closure(x, x.T), "shared_in": lambda x: closure(x.T, x)}


def rem_statistic(name, x, cnt, last, t, triad):
    if name in CLOSURES and triad == "min" and x.min(initial=0) >= 0:
        return CLOSURES[name](x)
    return rem.statistic(name, x, cnt, last, t, triad)


def rem_events(fx, spec):
    """Per event, the design of its risk set, the row of the event seen, and whether it is the first
    of its time point."""
    ev = rem.event_stream(fx, ties=spec.get("ties", False))
    full = dict(spec, _n=fx.n, _arrays=(np.asarray(ev[0], dtype=int), np.asarray(ev[1], dtype=int),
                                        np.asarray(ev[2], dtype=float), np.asarray(ev[3], dtype=float),
                                        np.asarray(ev[4])))
    off = ~np.eye(fx.n, dtype=bool)
    seen, mats = None, None
    for k, t in enumerate(ev[2]):
        new = t != seen
        if new:                      # events of one time point share their history
            x, cnt, last = rem.history(ev, t, full)
            mats = np.stack([rem_statistic(s, x, cnt, last, t, spec.get("triad", "min"))
                             for s in spec["stats"]], axis=-1)
            seen = t
        yield mats[off], mats[ev[0][k], ev[1][k]], new


def distinct(X, key=None):
    """(distinct rows, their counts): the rows of a risk set repeat (most dyads have no history)."""
    if key is None:
        key = np.sqrt(np.arange(2.0, 2.0 + X.shape[1])) + np.pi
    _, first, count = np.unique(X @ key, return_index=True, return_counts=True)
    return X[first], count.astype(float)


def rem_bounds(fx, spec, points, sides):
    """The bounds of several returned coefficient vectors, the design built once. With simultaneous
    events (`ties`) remstimate's side is held to its own likelihood (OWN)."""
    once = [spec.get("ties", False) and s == "remstats" for s in sides]
    p = len(spec["stats"])
    acc = [[np.zeros(p), np.zeros(p), np.zeros((p, p)), []] for _ in points]
    m = 0
    for X, seen, new in rem_events(fx, spec):
        m += 1
        X, count = distinct(X)
        for b, a, one in zip(points, acc, once):
            if one and not new:        # an event of a time point whose normalizer is in already
                a[0] += seen
                a[1] += np.abs(seen)
                continue
            eta = X @ b
            w = count * np.exp(eta - eta.max())
            w /= w.sum()
            mean = w @ X
            d = X - mean
            a[0] += seen - mean
            # a weight is off by a few u |x|'|b| of itself, a sum of k terms by k u
            a[1] += np.abs(seen) + (len(X) + 2 * (p + 2) * (1 + float((np.abs(X) @ np.abs(b)).max()))) * (w @ np.abs(X))
            a[2] += (w[:, None] * d).T @ d
            a[3].append(d)
    out = []
    for g, size, info, devs in acc:
        def diameter(inv, devs=devs):
            # x'u - y'u <= 2 max |(x - mean)'u| <= 2 max |x - mean| in the norm of the inverse
            return 2 * math.sqrt(max(float(np.einsum("ij,jk,ik->i", d, inv, d).max()) for d in devs))
        out.append(concave_bound(g, U * (size + m * np.abs(g)), info, diameter))
    return out


def own_events(fx, spec):
    """The sum of the seen rows, and per time point the distinct rows of its risk set with counts."""
    total, points = np.zeros(len(spec["stats"])), []
    for X, seen, new in rem_events(fx, spec):
        total += seen
        if new:
            points.append(distinct(X))
    return total, points


def own_slope(fx, spec, d):
    """How fast the one-normalizer likelihood grows far out along d: sum over the events of d'x minus
    sum over the time points of the largest d'x. Positive: it has no maximum. The statistics are
    counts and d is whole, so the value is exact."""
    total, points = own_events(fx, spec)
    d = np.array(d, dtype=float)
    if any(np.any(X != np.rint(X)) for X, _ in points):
        raise ValueError(f"{fx.name}: a statistic that is no count")
    return float(total @ d) - sum(float((X @ d).max()) for X, _ in points)


def own_maximum(fx, spec, start):
    """(coefficients, how far the maximum may lie from them) of the one-normalizer likelihood, by
    Newton steps, halved while it falls, from `start`; the second is inf where none is found."""
    total, points = own_events(fx, spec)

    def at(b):
        value, info = float(total @ b), np.zeros((len(b), len(b)))
        g = total.copy()
        for X, count in points:
            eta = X @ b
            w = count * np.exp(eta - eta.max())
            value -= float(eta.max()) + math.log(w.sum())
            w /= w.sum()
            mean = w @ X
            g -= mean
            info += (w[:, None] * (X - mean)).T @ (X - mean)
        return value, g, info

    b = np.array(start, dtype=float)
    value, g, info = at(b)
    for _ in range(50):
        try:
            step = np.linalg.solve(info, g)
        except np.linalg.LinAlgError:
            break
        t = 1.0
        while t > 1e-6 and not at(b + t * step)[0] >= value - 1e-12 * abs(value):
            t /= 2
        b = b + t * step
        value, g, info = at(b)
        if np.abs(t * step).max() < 1e-11 or np.abs(b).max() > 1e4:
            break
    return b, rem_bounds(fx, spec, [b], ["remstats"])[0]


def own_problem(entry, side, fx, spec, v, tol):
    """What is wrong with the reason OWN gives for this network, or None."""
    d = OWN[entry, side][fx.name]
    if d is not EARLY:
        slope = own_slope(fx, spec, d)
        return None if slope > 0 else f"its own likelihood does not grow along {d} (slope {slope:.3g})"
    best, bound = own_maximum(fx, spec, v)
    if not bound.max() < 1e-8:
        return "no maximum of its own likelihood was found, so it is not shown to stop early"
    if np.isfinite(v).all() and np.all(np.abs(v - best) - bound <= tol[1] + tol[0] * np.abs(v)):
        return "it is within its tolerance of the maximum of its own likelihood"
    return None


def logit_bounds(fx, spec, points, sides):
    rows = ergm.change_rows(spec["terms"], fx.n, fx.directed, ergm.simple_pairs(fx))
    X = np.array([r for r, _ in rows], dtype=float)
    y = np.array([t for _, t in rows], dtype=float)
    out = []
    for b in points:
        q = 1.0 / (1.0 + np.exp(-(X @ b)))
        info = (X * (q * (1 - q))[:, None]).T @ X
        # a sum of k terms is off by k u of their sizes, a probability by q (1 - q) times its logit's error
        off = len(y) * np.abs(y - q) + (len(b) + 2) * q * (1 - q) * (1 + np.abs(X) @ np.abs(b))
        out.append(concave_bound(X.T @ (y - q), U * (np.abs(X).T @ off), info,
                                 lambda inv: math.sqrt(float(np.einsum("ij,jk,ik->i", X, inv, X).max()))))
    return out


def pagerank_step(fx, spec):
    """x -> d M x + (1 - d) p from the arcs of the network, in the entry's reading."""
    n = fx.n
    d = float(spec["damping"])
    wt = np.asarray(fx.weights if spec.get("weighted") and fx.weighted else np.ones(len(fx.src)), dtype=float)
    src, tgt = np.asarray(fx.src, dtype=int), np.asarray(fx.tgt, dtype=int)
    if not fx.directed:
        loop = src == tgt
        back = ~loop | (spec.get("loops", "twice") == "twice")     # a loop's second end
        src, tgt, wt = (np.concatenate([src, tgt[back]]), np.concatenate([tgt, src[back]]),
                        np.concatenate([wt, wt[back]]))
    out = np.bincount(src, weights=wt, minlength=n)
    p = np.ones(n) if not spec.get("personalization") else np.array(
        node_rule(spec["personalization"], n), dtype=float)
    p = p / p.sum()
    jump = np.ones(n) / n if spec.get("dangling") == "uniform" else p
    sinks = out == 0
    share = wt / np.where(sinks, 1.0, out)[src]

    def step(x):
        moved = np.bincount(tgt, weights=share * x[src], minlength=n)
        return d * (moved + x[sinks].sum() * jump) + (1 - d) * p
    return step, d


def pagerank_bounds(fx, spec, points, sides):
    step, d = pagerank_step(fx, spec)
    out = []
    for x in points:
        r = float(np.abs(step(x) - x).sum()) + 8 * U * float(np.abs(x).sum())
        out.append(np.full(fx.n, r / (1 - d)))
    return out


def minres_bounds(fx, spec, points, sides):
    a, mask = groups.value_matrix(fx, spec.get("weighted", False))
    a = np.where(mask, a, 0.0)
    sym, pairs = a + a.T, mask.astype(float) + mask.astype(float).T
    n, out = fx.n, []
    for v in points:
        # the returned vector has unit norm: the best scale of its direction puts it on the objective
        s = math.sqrt(float(v @ a @ v) / float((v * v) @ mask @ (v * v)))
        c = s * v
        sq = pairs @ (c * c)
        g = -2 * (sym @ c) + 2 * c * sq
        g_abs = np.abs(g) + 4 * n * U * (sym @ c + c * sq)
        hess = -2 * sym + 2 * np.diag(sq) + 4 * pairs * np.outer(c, c)
        free = c > 0
        if np.any(g[~free] < -4 * n * U):
            out.append(np.full(n, math.inf))
            continue
        low = float(np.linalg.eigvalsh(hess[np.ix_(free, free)])[0])
        gn = float(np.linalg.norm(g_abs[free]))
        # H(c + e) - H(c) = 2 diag(K (2 c e + e^2)) + 4 K o (c e' + e c' + e e'), K the pairs (1, or 2
        # directed), so its norm is at most 6 k (2 |c| |e| + |e|^2); |e| <= 1 is all that is used
        lips = 6 * float(pairs.max()) * (2 * float(np.linalg.norm(c)) + 1)
        if not low > 0 or lips * gn / low ** 2 > 0.5:
            out.append(np.full(n, math.inf))
            continue
        e = 2 * gn / low
        out.append(np.full(n, 2 * e / float(np.linalg.norm(c))))     # and of the unit vector
    return out


KINDS = {"rem": rem_bounds, "logit": logit_bounds, "pagerank": pagerank_bounds, "minres": minres_bounds}


def returned(kind, spec, side, fixture, entry, n):
    """The side's values that the bound is about, or None (no golden, no value)."""
    try:
        v = common.read_values(side, fixture, entry)
    except (OSError, ValueError):
        return None
    if not v:
        return None
    want = len(spec["stats"]) if kind == "rem" else len(spec["terms"]) if kind == "logit" else n
    if len(v) < want:
        return None
    v = [x[0] if isinstance(x, tuple) else x for x in v[:want]]
    if any(isinstance(x, str) or x is None for x in v):
        return None
    v = np.array(v, dtype=float)
    return v if np.all(np.isfinite(v)) else None


def objective_window(fx, spec, v):
    """The largest elementwise error of a unit coreness that leaves the objective equal to its
    minimum f in double precision: an error e of every element moves c by at most |c| sqrt(n) e, and
    f by at most half the largest eigenvalue of its Hessian times the square of that, which is
    within u f for e <= sqrt(2 u f / (n top)) / |c|. No limit (inf) where the fit is exact, every
    residual a rounding (at most n u): the minimum is 0 and has no last digit to stay within, and the
    bound of minres_bounds and the exact answers (answers/families) hold the vector there."""
    a, mask = groups.value_matrix(fx, spec.get("weighted", False))
    a = np.where(mask, a, 0.0)
    c = v * math.sqrt(float(v @ a @ v) / float((v * v) @ mask @ (v * v)))
    sym, pairs = a + a.T, mask.astype(float) + mask.astype(float).T
    least = float(((a - mask * np.outer(c, c)) ** 2).sum())
    if least <= mask.sum() * (fx.n * U) ** 2:
        return math.inf
    top = float(np.linalg.eigvalsh(-2 * sym + 2 * np.diag(pairs @ (c * c)) + 4 * pairs * np.outer(c, c))[-1])
    return math.sqrt(2 * U * least / (fx.n * top)) / float(np.linalg.norm(c))


def tolerance(spec, side):
    t = (spec["oracles"][side] or {}).get("tolerance") or spec["tolerance"]
    return float(t.get("rel", 0)), float(t.get("abs", 0))


def judged(entry, spec, side, fx):
    """compared | differs | skipped: what the manifest says of this side on this fixture; own | own far
    for a side held to its own likelihood (OWN)."""
    o = spec["oracles"][side] or {}
    if common.declared_undefined(spec, side, fx) or ("only_on" in o and fx.name not in o["only_on"]):
        return "skipped"
    if (entry, side) in OWN:
        return "own far" if fx.name in OWN[entry, side] else "own"
    if fx.name in (o.get("differs_on") or []) or declared.difference_tags(o, fx.name) & (
            set(fx.tags) | {"directed" if fx.directed else "undirected"}):
        return "differs"
    return "compared"


def rows(entries=None):
    """(entry, side, fixture, state, ratio, largest bound, values, bounds, tolerance) of every row;
    ratio: the largest bound over the tolerance of its element."""
    man = common.load_manifest()
    for entry in entries or ROWS:
        kind, sides = ROWS[entry]
        spec = man[entry]
        for fixture in common.fixture_names():
            fx = common.load_fixture(fixture)
            if fx.n < 2 or not common.applies(spec, fx):
                continue
            got = {}
            for side in sides:
                if judged(entry, spec, side, fx) == "skipped":
                    continue
                v = returned(kind, spec["params"], side, fixture, entry, fx.n)
                if v is not None:
                    got[side] = v
            if not got or (kind == "rem" and sides[0] not in got):   # the long streams have no fit by the tool
                continue
            for (side, v), b in zip(got.items(), KINDS[kind](fx, spec["params"], list(got.values()), list(got))):
                rel, abs_ = tolerance(spec, side)
                ratio = float(np.max(b / (abs_ + rel * np.abs(v))))
                yield entry, side, fixture, judged(entry, spec, side, fx), ratio, v, b


def problems(entries=None):
    out, tool, man = [], {}, common.load_manifest()
    for entry, side, fixture, state, ratio, v, b in rows(entries):
        at = f"{entry}: {side}: {fixture}"
        if state in ("compared", "own") and not ratio <= 1:
            out.append(f"{at}: the returned values are only known to lie within {float(b.max()):.3g} of the exact "
                       f"ones, {ratio:.3g} times the tolerance")
        if ratio <= 1 and (state == "own far" or state == "differs" and side != "definition" and fixture in (
                man[entry]["oracles"][side].get("differs_on") or [])):
            out.append(f"{at}: declared as differing, but within the tolerance of the exact values")
        if state == "own far":
            why = own_problem(entry, side, common.load_fixture(fixture), man[entry]["params"], v,
                              tolerance(man[entry], side))
            if why:
                out.append(f"{at}: {why}")
        if ROWS[entry][0] == "minres" and state == "compared":
            window = objective_window(common.load_fixture(fixture), man[entry]["params"], v)
            if tolerance(man[entry], side)[1] > window:
                out.append(f"{at}: the tolerance is wider than {window:.3g}, within which the objective is at its "
                           "minimum in double precision")
        tool.setdefault((entry, fixture), {})[side] = (v, b, state)
    for (entry, fixture), got in tool.items():
        if len(got) == 2 and all(s == "compared" for _, _, s in got.values()):
            (sa, (a, ba, _)), (sb, (c, bc, _)) = got.items()
            if not np.all((a == c) | (np.abs(a - c) <= ba + bc)):
                out.append(f"{entry}: {fixture}: {sa} and {sb} are farther apart than their two bounds allow")
    return out


def outside(v, b, tol):
    """The vector with its largest value moved until it is 1.05 times its tolerance from the exact
    one, wherever within its bound that is (the plant)."""
    v = v.copy()
    i = int(np.argmax(np.abs(v)))
    v[i] += (1.05 * (tol[1] + tol[0] * abs(v[i])) + b[i]) * (-1 if v[i] < 0 else 1) / (1 - 1.05 * tol[0])
    return v


def plant_problems(entries=None):
    """The checks that a value just outside its tolerance passes: for each entry and side, on the
    smallest network that compares it, the moved vector must break its tolerance."""
    man, out = common.load_manifest(), []
    for entry in entries or ROWS:
        kind, sides = ROWS[entry]
        spec = man[entry]
        nets = sorted((common.load_fixture(f) for f in common.fixture_names()), key=lambda f: f.n * len(f.src))
        for side in sides:
            for fx in nets:
                if fx.n < 3 or not common.applies(spec, fx) or judged(entry, spec, side, fx) not in ("compared", "own"):
                    continue
                v = returned(kind, spec["params"], side, fx.name, entry, fx.n)
                if v is None:
                    continue
                tol = tolerance(spec, side)
                bound = KINDS[kind](fx, spec["params"], [v], [side])[0]
                if kind == "minres":       # a unit vector is only a direction: turn it, keep its norm
                    moved = v.copy()
                    moved[int(np.argmax(v))] += 4 * tol[1]
                    moved /= np.linalg.norm(moved)
                else:
                    moved = outside(v, bound, tol)
                b = KINDS[kind](fx, spec["params"], [moved], [side])[0]
                if np.max(b / (tol[1] + tol[0] * np.abs(moved))) <= 1:
                    out.append(f"{entry}: {side}: {fx.name}: a value moved outside its tolerance passes")
                break
            else:
                out.append(f"{entry}: {side}: no network compares it, so nothing bounds it")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("command", choices=["show", "check", "plants"])
    ap.add_argument("entries", nargs="*")
    a = ap.parse_args(argv)
    names = a.entries or list(ROWS)
    if set(names) - set(ROWS):
        ap.error(f"no answer bound for {sorted(set(names) - set(ROWS))}")
    if a.command == "show":
        for entry, side, fixture, state, ratio, v, b in rows(names):
            print(f"{entry}\t{side}\t{fixture}\t{state}\tabs {float(b.max()):.3g}\t"
                  f"rel {float(np.max(b / np.maximum(np.abs(v), 1e-300))):.3g}\t{ratio:.3g} of tolerance", flush=True)
        return 0
    bad = plant_problems(names) + (problems(names) if a.command == "check" else [])
    for line in bad:
        print(line)
    print(f"{len(names)} entries: {len(bad)} problem(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
