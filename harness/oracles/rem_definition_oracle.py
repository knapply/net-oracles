# oracle-entries: definition
"""Golden values for relational event models, computed directly from the
definitions.

Every fixture is read as the event stream of derived/rem.py. At
every event the oracle rebuilds the whole history from scratch: the count
matrix x (x_ij = weighted number of past events i -> j, with the window or
the decay weight w exp(-(t - t_e) ln 2 / T) ln 2 / T of Brandes, Lerner,
and Snijders 2009), the event counts, and the last event times, using only
events strictly before the event's time. Every statistic is then evaluated
for all ordered pairs at once with dense array formulas, e.g. transitive
closure sum_h min(x_sh, x_hr) as the minimum over an n x n x n array (no
counters updated incrementally as each event arrives).

The fit maximizes the Cox partial likelihood of the ordinal model (Butts
2008) by Newton's method with step halving on the dense design (events x
dyads x statistics), with the information matrix inverted by numpy. Where
the estimate does not exist every value is NA (no value: reference format 2,
runner/cells.py). Whether it exists is settled before the search, in fractions
(`rising`): where it does not, the search follows a likelihood that rises for
ever, and whether it stops at a flat place (a coefficient of -72 with a
standard error of 7e15) or runs away depends on the processor's last digits.

    python3 oracles/rem_definition_oracle.py
"""

from __future__ import annotations

import math
import sys
from fractions import Fraction
from pathlib import Path

import numpy as np
from scipy import sparse

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import DEFINITION_VERSION, NA  # noqa: E402
import unit  # noqa: E402
from derived.rem import event_stream  # noqa: E402

ORACLE = "definition"
AREA = "rem"
UNDEFINED = NA          # the estimate does not exist: no value


def history(ev, t, spec):
    """Count matrix, event-count matrix, and last-time matrix at time t, rebuilt from the events
    strictly before t (the stream is in time order, so they are a prefix of it)."""
    s, r, times, w, kind = ev
    n = spec["_n"]
    x = np.zeros((n, n))
    cnt = np.zeros((n, n))
    last = np.full((n, n), -np.inf)
    memory = spec.get("memory", "full")
    param = float(spec.get("param", 0))
    etype = spec.get("event_type")
    arr = spec.get("_arrays")
    if arr is None:
        return _history_loop(ev, t, spec)
    S, R, T, W, K = arr
    m = int(np.searchsorted(T, t, side="left"))
    keep = np.arange(m) if etype is None else np.flatnonzero(K[:m] == etype)
    # the last time of each dyad: the stream is in time order, so the largest
    np.maximum.at(last, (S[keep], R[keep]), T[keep])
    if memory == "window":
        keep = keep[T[keep] >= t - param]
    weight = W[keep] if spec.get("weighted") else np.ones(len(keep))
    if memory == "decay":
        lam = math.log(2) / param
        weight = np.array([wt * (math.exp(-(t - te) * lam) * lam) for wt, te in zip(weight, T[keep])],
                          dtype=float)
    # np.add.at adds in event order, as the loop does
    np.add.at(x, (S[keep], R[keep]), weight)
    np.add.at(cnt, (S[keep], R[keep]), 1.0)
    return x, cnt, last


def _history_loop(ev, t, spec):
    """history() event by event, for a stream that is not in time order."""
    s, r, times, w, kind = ev
    n = spec["_n"]
    x = np.zeros((n, n))
    cnt = np.zeros((n, n))
    last = np.full((n, n), -np.inf)
    memory = spec.get("memory", "full")
    param = float(spec.get("param", 0))
    etype = spec.get("event_type")
    for i, j, te, we, ke in zip(s, r, times, w, kind):
        if te >= t:
            break
        if etype is not None and ke != etype:
            continue
        last[i, j] = te
        weight = we if spec.get("weighted") else 1.0
        if memory == "window":
            if te < t - param:
                continue
        elif memory == "decay":
            lam = math.log(2) / param
            weight *= math.exp(-(t - te) * lam) * lam
        x[i, j] += weight
        cnt[i, j] += 1
    return x, cnt, last


def closure(a, b, triad, ca, cb):
    """sum_h f(a[s, h], b[h, r]) for every (s, r), over the third actors h (h != s, r)."""
    if triad == "min":
        m = np.minimum(a[:, :, None], b[None, :, :])        # [s, h, r]
        # h = s and h = r are no third actors: their terms min(a_ss, b_sr) and
        # min(a_sr, b_rr) vanish for non-negative weights (no self-events) but
        # not when a weight is negative
        idx = np.arange(a.shape[0])
        m[idx, idx, :] = 0
        m[:, idx, idx] = 0
        return m.sum(axis=1)
    if triad == "product":
        return a @ b
    # the number of h, a whole number: added up over the ties there are, not over all n x n x n places
    first, then = (sparse.csr_array((np.ones(len(at)), (at // len(c), at % len(c))), shape=c.shape)
                   for c in (ca, cb) for at in [np.flatnonzero(np.ascontiguousarray(c > 0))])
    return (first @ then).toarray()


def recency(last, t):
    return np.where(np.isfinite(last), 1.0 / (1.0 + t - np.where(np.isfinite(last), last, 0)),
                    0.0)


def statistic(name, x, cnt, last, t, triad):
    """n x n matrix of statistic `name` for every dyad (s, r)."""
    n = x.shape[0]
    ones = np.ones(n)
    out_x, in_x = x.sum(axis=1), x.sum(axis=0)
    if name == "inertia":
        return x.copy()
    if name == "reciprocity":
        return x.T.copy()
    if name == "sender_out":
        return np.outer(out_x, ones)
    if name == "sender_in":
        return np.outer(in_x, ones)
    if name == "receiver_out":
        return np.outer(ones, out_x)
    if name == "receiver_in":
        return np.outer(ones, in_x)
    if name == "transitive":
        return closure(x, x, triad, cnt, cnt)
    if name == "cyclic":
        return closure(x, x, triad, cnt, cnt).T
    if name == "shared_out":
        return closure(x, x.T, triad, cnt, cnt.T)
    if name == "shared_in":
        return closure(x.T, x, triad, cnt.T, cnt)
    rec = recency(last, t)
    last_out, last_in = last.max(axis=1), last.max(axis=0)
    if name == "recency_dyad":
        return rec
    if name == "recency_reciprocal":
        return rec.T.copy()
    if name == "recency_sender_out":
        return np.outer(recency(last_out, t), ones)
    if name == "recency_sender_in":
        return np.outer(recency(last_in, t), ones)
    if name == "recency_receiver_out":
        return np.outer(ones, recency(last_out, t))
    if name == "recency_receiver_in":
        return np.outer(ones, recency(last_in, t))
    raise ValueError(f"unknown statistic {name!r}")


def matrices(fx, spec, stats):
    """Per event: its sender, its receiver, and the n x n matrix of each statistic just before it."""
    ev = event_stream(fx, ties=spec.get("ties", False))
    spec = dict(spec, _n=fx.n)
    T = np.asarray(ev[2], dtype=float)
    if len(T) and np.all(np.diff(T) >= 0):
        spec["_arrays"] = (np.asarray(ev[0], dtype=int), np.asarray(ev[1], dtype=int), T,
                           np.asarray(ev[3], dtype=float), np.asarray(ev[4]))
    triad = spec.get("triad", "min")
    for k, t in enumerate(ev[2]):
        x, cnt, last = history(ev, t, spec)
        yield ev[0][k], ev[1][k], [statistic(name, x, cnt, last, t, triad) for name in stats]


def design(fx, spec, stats):
    """Per event: (observed dyad index, events x dyads x p design)."""
    n = fx.n
    off = ~np.eye(n, dtype=bool)
    idx = np.zeros((n, n), dtype=int)
    idx[off] = np.arange(n * (n - 1))
    obs, rows = [], []
    for s, r, mats in matrices(fx, spec, stats):
        obs.append(idx[s, r])
        rows.append(np.stack([m[off] for m in mats], axis=1))
    return obs, rows


def moments(fx, spec):
    """Per event: the statistic of the observed dyad, its sum and its sum of squares over all dyads. One event's matrix is held at a
    time: those of all events are events x dyads numbers, 8 GB for 2,800 events on 611 nodes."""
    off = ~np.eye(fx.n, dtype=bool)
    out = []
    for s, r, (m,) in matrices(fx, spec, [spec["stat"]]):
        x = m[off]
        out.append((m[s, r], x.sum(), (x ** 2).sum()))
    return out


TIED = 1e-12     # how small, beside its terms, a sum of recencies or decayed weights is no more than their rounding


def rising(obs, rows, p):
    """The directions b along which no event becomes less likely: r . b >= 0 for every row r = (statistics of the
    observed dyad) - (statistics of a dyad at risk). The partial likelihood has a finite and only maximum just where
    b = 0 is the only one: along any other it rises for ever, or stays the same: it is a sum of
    -log(1 + sum exp(-r . b)), concave in b, and falls in the end along every direction with an r . b below 0.
    Returns the generators of that cone, lines and rays; none is left where the
    estimate exists. The cone is cut by one row at a time (each keeps the generators on its side and joins the pairs across it), the row
    that the generators miss by most, in fractions: counts are whole, so that nothing is rounded; with recencies or
    decayed weights a sum within TIED of its terms counts as 0."""
    whole = all(np.array_equal(X, np.rint(X)) for X in rows)
    tied = 0 if whole else Fraction(TIED)
    size = np.maximum(np.max([np.abs(X).max(axis=0) for X in rows], axis=0), 1e-300)

    def against(r, g):
        terms = [Fraction(float(a)) * b for a, b in zip(r, g)]
        v = sum(terms, Fraction(0))
        return v if abs(v) > tied * sum(map(abs, terms)) else Fraction(0)

    def worst(lines, rays):
        """The row that a line is not at right angles to, or that lies furthest behind a ray."""
        g = [q for q, _ in rays] + lines + [[-x for x in q] for q in lines]
        G = np.array([[float(x) for x in q] for q in g]).T
        G = G / (np.abs(G) * size[:, None]).max(axis=0)
        found, close = (-1e-6, None), {}
        for o, X in zip(obs, rows):
            r = X[o] - X
            v = r @ G
            low = np.unravel_index(int(v.argmin()), v.shape)
            if v[low] < found[0]:
                found = (v[low], r[low[0]])
            elif found[1] is None:
                for i, k in zip(*np.nonzero(v < 0)):
                    close[tuple(r[i]), k] = None
        if found[1] is not None:
            return found[1]
        return next((np.array(r) for r, k in close if against(r, g[k]) < 0), None)

    lines = [[Fraction(int(i == j)) for i in range(p)] for j in range(p)]
    rays = []                                          # each with the rows (by number) it is at right angles to
    done = 0
    while lines or rays:
        r = worst(lines, rays)
        if r is None:
            break
        off = next((q for q in lines if against(r, q) != 0), None)
        if off is not None:
            a = against(r, off)
            lines = [[x - against(r, q) / a * y for x, y in zip(q, off)] for q in lines if q is not off]
            rays = [([x - against(r, q) / a * y for x, y in zip(q, off)], on | {done}) for q, on in rays]
            rays.append(([x / a for x in off], frozenset(range(done))))
        else:
            side = [(against(r, q), q, on) for q, on in rays]
            kept = [(q, on | {done} if v == 0 else on) for v, q, on in side if v >= 0]
            for u, q, on in side:
                for v, h, at in side:
                    if u > 0 > v and not any(on & at <= z for _, k, z in side if k is not q and k is not h):
                        new = [u * y - v * x for x, y in zip(q, h)]
                        top = max(map(abs, new))
                        kept.append(([x / top for x in new], (on & at) | {done}))
            rays = kept
        done += 1
    return lines + [q for q, _ in rays]


def newton(obs, rows, p):
    beta = np.zeros(p)

    def evaluate(b):
        ll, g, h = 0.0, np.zeros(p), np.zeros((p, p))
        for o, X in zip(obs, rows):
            eta = X @ b
            top = eta.max()
            w = np.exp(eta - top)
            z = w.sum()
            mean = (w[:, None] * X).sum(axis=0) / z
            ll += eta[o] - top - math.log(z)
            g += X[o] - mean
            d = X - mean
            h += (w[:, None] * d).T @ d / z
        return ll, g, h

    ll, g, h = evaluate(beta)
    for _ in range(200):
        step = np.linalg.solve(h, g)
        t = 1.0
        while True:
            nb = beta + t * step
            nll, ng, nh = evaluate(nb)
            if nll >= ll - 1e-12 * (1 + abs(ll)) or t < 1e-12:
                break
            t /= 2
        beta, ll, g, h = nb, nll, ng, nh
        if np.abs(t * step).max() < 1e-11 * (1 + np.abs(beta).max()):
            se = np.sqrt(np.diag(np.linalg.inv(h)))
            return list(beta) + list(se)
    raise RuntimeError("the search for a maximum that exists did not settle in 200 steps")


def compute(fx, spec):
    if spec["fn"] == "rem_statistic":
        return moments(fx, spec)
    stats = spec["stats"]
    obs, rows = design(fx, spec, stats)
    if not obs or rising(obs, rows, len(stats)):
        return [UNDEFINED] * (2 * len(stats))
    return newton(obs, rows, len(stats))


def _rows(values):
    return values


def version() -> str:
    return DEFINITION_VERSION


def cell(variant, v, fx):
    return compute(fx, v["params"])


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
