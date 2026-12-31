#!/usr/bin/env python3
"""Definition oracle for the ERGM and SAOM kernels:

- statistics by direct counting over node pairs and triples;
- change statistics as g(x with the tie) - g(x without it), each side
  counted from scratch (small fixtures);
- MPLE and dyad-independent MLE by logistic regression (Newton's method
  on the dense design of every dyad);
- simulated means as exact expectations: closed form per dyad for
  dyad-independent models, else a sum over every graph on the fixture's
  nodes (at most 20 dyads, vectorized over all 2^D graphs);
- `ergm_fit` (method mcmle) and `ergm_mcmle` of edges, mutual, nodematch
  and gwesp on larger graphs: Monte Carlo maximum likelihood from this
  script's own Metropolis sampler (Geyer-Thompson; see mc_mle);
- `ergm_fit`: MPLE as above; maximum likelihood exactly on subgraphs of
  six or seven undirected nodes (2^15, 2^21 graphs) or five directed ones
  (2^20), every graph enumerated once and tabulated by its sufficient
  statistics, then Newton's method on
  l(theta) = log sum_{x agreeing with the data} exp(theta . g(x))
           - log sum_x exp(theta . g(x)),
  where "agreeing" is every observed dyad (one graph when nothing is
  missing; the missing dyads are summed out otherwise, Handcock and Gile
  2010); and the exact log-likelihood of dyad-independent models
  (independent unordered pairs, a four-outcome logit each, for directed
  models with mutual);
- the directed, undirected and bipartite ergm term catalogs (`oracle_only`
  entries): each term counted from its published definition, and its change
  sums by toggling every dyad (directed and undirected: on fixtures of at
  most 20 nodes);
- SAOM with the outdegree and reciprocity effects: the means over 20000
  simulated periods (numpy's PCG64 with the entry's seed);
- SAOM with the outdegree effect only: each actor's ties form a Markov
  chain on (initial ties kept, new ties added), whose distribution at the
  end of the period is exp(Q) applied to the start (scipy expm).

The counting code works on Python integers (one graph) and on numpy
arrays (one entry per enumerated graph) alike.

    python3 oracles/ergm_definition_oracle.py
"""

from __future__ import annotations

import itertools
import json
import math
import re
import sys
from decimal import Decimal, localcontext
from fractions import Fraction
from functools import lru_cache
from itertools import combinations
from pathlib import Path

import numpy as np
from scipy.linalg import expm
from scipy.optimize import linprog

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import DEFINITION_VERSION, FIXTURES, applies, elsewhere  # noqa: E402
import unit  # noqa: E402

ORACLE = "definition"
AREA = "ergm"
MAX_ENUM_DYADS = 20


def rule(name, n):
    if name == "mod3":
        return [v % 3 for v in range(n)]
    if name == "num7":
        return [(7 * v) % 11 for v in range(n)]
    raise ValueError(name)


def simple_pairs(fx):
    out = set()
    for a, b in zip(fx.src, fx.tgt):
        if a != b:
            out.add((a, b) if fx.directed else (min(a, b), max(a, b)))
    return out


def adjacency_of(n, directed, pairs):
    a = [[0] * n for _ in range(n)]
    for i, j in pairs:
        a[i][j] = 1
        if not directed:
            a[j][i] = 1
    return a


def dyads(n, directed):
    return [(i, j) for i in range(n) for j in range(n) if i != j and (directed or i < j)]


def statistics(terms, n, directed, a, b=None):
    """g(x) for adjacency `a` (a[i][j] is 0/1 or an array of 0/1). With a
    second adjacency `b`, g(a) - g(b) taken unit by unit (each node, dyad or
    triple of a term's sum contributes its value in `a` minus its value in
    `b`), so the units a toggled tie leaves alone contribute exactly zero:
    differences of whole totals would lose the change of a geometrically
    weighted term to rounding of the totals (1e-10 relative on dense
    fixtures)."""
    zero = a[0][0] * 0 if n else 0
    dy = dyads(n, directed)

    class Graph:
        def __init__(self, x):
            self.a = x
            self.outdeg = [sum((x[i][j] for j in range(n) if j != i), zero) for i in range(n)]
            self.indeg = [sum((x[j][i] for j in range(n) if j != i), zero) for i in range(n)]
            self.cache = {}

        def sp(self, i, j):
            if (i, j) not in self.cache:
                x = self.a
                self.cache[(i, j)] = sum((x[i][k] * x[k][j] for k in range(n) if k != i and k != j),
                                         zero)
            return self.cache[(i, j)]

    graphs = [Graph(a)] if b is None else [Graph(a), Graph(b)]

    def total(units, f):
        if b is None:
            return sum((f(graphs[0], u) for u in units), zero)
        return sum((f(graphs[0], u) - f(graphs[1], u) for u in units), zero)

    def ordered_triples():
        return ((i, j, k) for i in range(n) for j in range(n) for k in range(n)
                if len({i, j, k}) == 3)

    def transitive(g, u):
        i, j, k = u
        return g.a[i][j] * g.a[j][k] * g.a[i][k]

    def cyclic(g, u):
        i, j, k = u
        return g.a[i][j] * g.a[j][k] * g.a[k][i]

    def gw_total(decay, units, s, on=lambda g, u: 1):
        # sum over units of on * e^a (1 - r^s), r = 1 - e^-a, as e^a (sum of
        # on) - e^a (sum of on * r^s): a difference of two graphs then
        # subtracts the small r^s, not two values near e^a.
        r = 1.0 - math.exp(-decay)
        return math.exp(decay) * (total(units, on) - total(units, lambda g, u: on(g, u) * r ** s(g, u)))

    def choose(d, k):
        # C(d, k) for integer arrays: product form.
        c = 1.0
        for t in range(k):
            c = c * (d - t) / (t + 1)
        return c * (d >= k)

    nodes = range(n)
    out = []
    for t in terms:
        p = t.split(":")
        name = p[0]
        if name == "edges":
            v = total(dy, lambda g, u: g.a[u[0]][u[1]])
        elif name == "mutual":
            v = total([(i, j) for i, j in dy if i < j], lambda g, u: g.a[u[0]][u[1]] * g.a[u[1]][u[0]])
        elif name == "isolates":
            v = total(nodes, lambda g, i: ((g.outdeg[i] + (g.indeg[i] if directed else 0)) == 0) * 1)
        elif name in ("kstar", "ostar"):
            v = total(nodes, lambda g, i: choose(g.outdeg[i], int(p[1])))
        elif name == "istar":
            v = total(nodes, lambda g, i: choose(g.indeg[i], int(p[1])))
        elif name == "ttriple":
            v = total(ordered_triples(), transitive)
        elif name == "ctriple":
            v = total(ordered_triples(), cyclic) / 3
        elif name == "triangle":
            v = (total(ordered_triples(), transitive) + total(ordered_triples(), cyclic) / 3
                 if directed else total(ordered_triples(), cyclic) / 6)
        elif name in ("gwdegree", "gwodegree"):
            v = gw_total(float(p[1]), nodes, lambda g, i: g.outdeg[i])
        elif name == "gwidegree":
            v = gw_total(float(p[1]), nodes, lambda g, i: g.indeg[i])
        elif name == "gwesp":
            v = gw_total(float(p[1]), dy, lambda g, u: g.sp(*u), lambda g, u: g.a[u[0]][u[1]])
        elif name == "gwdsp":
            v = gw_total(float(p[1]), dy, lambda g, u: g.sp(*u))
        elif name == "nodematch":
            x = rule(p[1], n)
            v = total([(i, j) for i, j in dy if x[i] == x[j]], lambda g, u: g.a[u[0]][u[1]])
        elif name == "nodefactor":
            x, lev = rule(p[1], n), int(float(p[2]))
            v = total(dy, lambda g, u: g.a[u[0]][u[1]] * ((x[u[0]] == lev) + (x[u[1]] == lev)))
        elif name == "nodecov":
            x = rule(p[1], n)
            v = total(dy, lambda g, u: g.a[u[0]][u[1]] * (x[u[0]] + x[u[1]]))
        else:
            raise ValueError(t)
        out.append(v)
    return out


def change_rows(terms, n, directed, pairs, chunk=1024):
    """(change statistics, tie indicator) of every dyad, by toggling: the
    graphs with and without each dyad's tie are counted from scratch by
    `statistics`, a chunk of dyads at a time (entry k of every array is the
    graph of the chunk's k-th dyad)."""
    rows = []
    dy = dyads(n, directed)
    base = adjacency_of(n, directed, pairs)
    for start in range(0, len(dy), chunk):
        part = dy[start:start + chunk]
        m = len(part)
        hi = [[np.full(m, float(base[i][j])) for j in range(n)] for i in range(n)]
        lo = [[np.full(m, float(base[i][j])) for j in range(n)] for i in range(n)]
        for k, (i, j) in enumerate(part):
            for s, t in ((i, j),) if directed else ((i, j), (j, i)):
                hi[s][t][k], lo[s][t][k] = 1.0, 0.0
        delta = [np.broadcast_to(v, (m,)) for v in statistics(terms, n, directed, hi, lo)]
        for k, (i, j) in enumerate(part):
            rows.append(([float(x[k]) for x in delta], float((i, j) in pairs)))
    return rows


DYAD_INDEPENDENT = {"edges", "nodematch", "nodefactor", "nodecov"}


def dyad_independent_rows(terms, n, directed, pairs):
    """Change statistics of dyad-independent terms depend on the dyad only."""
    s0 = statistics(terms, n, directed, adjacency_of(n, directed, set()))
    rows = []
    for i, j in dyads(n, directed):
        s1 = statistics(terms, n, directed, adjacency_of(n, directed, {(i, j)}))
        rows.append(([float(x - y) for x, y in zip(s1, s0)], float((i, j) in pairs)))
    return rows


def no_finite_maximum(r):
    """Whether the likelihood of an exponential family has no unique finite maximum, from the rows
    r_i = (statistics of what was observed) - (statistics of an alternative): there is none when
    some direction b gives r_i . b >= 0 for every row, with one of them above 0 (the likelihood
    rises for ever along b: the observed statistics lie on the boundary of the convex
    hull of all), or when a direction leaves every row at 0. A linear programme; the direction it returns
    is checked on the rows themselves."""
    r = np.unique(np.asarray(r, dtype=float), axis=0)
    if np.linalg.matrix_rank(r) < r.shape[1]:
        return True
    r = r / np.maximum(np.abs(r).max(axis=1, keepdims=True), 1e-300)
    res = linprog(-r.sum(axis=0), A_ub=-r, b_ub=np.zeros(len(r)), bounds=[(-1, 1)] * r.shape[1],
                  method="highs")
    if res.status != 0:
        raise RuntimeError(f"the linear programme of the separation test failed: {res.message}")
    v = r @ res.x
    return bool(v.max() > 1e-5 and v.min() > -1e-6)


def logistic_mle(rows, iters=200):
    """The maximum pseudo-likelihood (logistic) estimate, or None where it does not exist."""
    x = np.array([r for r, _ in rows], dtype=float)
    y = np.array([t for _, t in rows], dtype=float)
    if no_finite_maximum(x * (2 * y - 1)[:, None]):
        return None
    b = np.zeros(x.shape[1])
    for _ in range(iters):
        p = 1.0 / (1.0 + np.exp(-(x @ b)))
        grad = x.T @ (y - p)
        hess = (x * (p * (1 - p))[:, None]).T @ x
        step = np.linalg.solve(hess, grad)
        b = b + step
        if np.max(np.abs(step)) < 1e-13 * (1 + np.max(np.abs(b))):
            break
    return [float(v) for v in b]


def exact_means_enumerated(terms, coef, n, directed):
    dy = dyads(n, directed)
    masks = np.arange(1 << len(dy), dtype=np.int64)
    bit = {d: ((masks >> k) & 1).astype(np.int64) for k, d in enumerate(dy)}
    zero = np.zeros(len(masks), dtype=np.int64)
    a = [[zero] * n for _ in range(n)]
    for (i, j), v in bit.items():
        a[i][j] = v
        if not directed:
            a[j][i] = v
    s = [np.asarray(v, dtype=float) + np.zeros(len(masks)) for v in
         statistics(terms, n, directed, a)]
    eta = sum(c * v for c, v in zip(coef, s))
    w = np.exp(eta - eta.max())
    return [float((w * v).sum() / w.sum()) for v in s]


def exact_means_dyad_independent(terms, coef, n, directed):
    """Dyads are independent; with `mutual` the unit is the unordered pair."""
    means = [0.0] * len(terms)
    empty = statistics(terms, n, directed, adjacency_of(n, directed, set()))
    pairs = [(i, j) for i in range(n) for j in range(i + 1, n)]
    for i, j in pairs:
        states = [set(), {(i, j)}, {(j, i)}, {(i, j), (j, i)}] if directed else [set(), {(i, j)}]
        stats = [[float(x - y) for x, y in
                  zip(statistics(terms, n, directed, adjacency_of(n, directed, st)), empty)]
                 for st in states]
        w = [math.exp(sum(c * v for c, v in zip(coef, s))) for s in stats]
        z = sum(w)
        for k in range(len(terms)):
            means[k] += sum(wi * s[k] for wi, s in zip(w, stats)) / z
    return [m + e for m, e in zip(means, empty)]


ENUM_CHUNK = 1 << 16
_TALLIES = {}


def chunk_statistics(terms, n, directed, dy, masks):
    """The statistics of the graphs with the given bit masks (bit k = dyad
    k), one row per graph."""
    zero = np.zeros(len(masks), dtype=np.int64)
    a = [[zero] * n for _ in range(n)]
    for k, (i, j) in enumerate(dy):
        v = ((masks >> k) & 1).astype(np.int64)
        a[i][j] = v
        if not directed:
            a[j][i] = v
    return np.array([np.asarray(v, dtype=float) + np.zeros(len(masks))
                     for v in statistics(terms, n, directed, a)]).T


def tally(terms, n, directed):
    """Every graph on n nodes enumerated once (in chunks of 2^16), tabulated
    as the distinct sufficient-statistic vectors and how many graphs have
    each: the partition function of any coefficients is a sum over the
    tally. Cached per (terms, n, directed)."""
    key = (tuple(terms), n, directed)
    if key not in _TALLIES:
        dy = dyads(n, directed)
        counts = {}
        total = 1 << len(dy)
        for lo in range(0, total, ENUM_CHUNK):
            masks = np.arange(lo, min(total, lo + ENUM_CHUNK), dtype=np.int64)
            values, hits = np.unique(chunk_statistics(terms, n, directed, dy, masks),
                                     axis=0, return_counts=True)
            for row, hit in zip(map(tuple, values), hits):
                counts[row] = counts.get(row, 0) + int(hit)
        rows = sorted(counts)
        _TALLIES[key] = (np.array(rows, dtype=float),
                         np.array([counts[r] for r in rows], dtype=float))
    return _TALLIES[key]


def consistent_tally(terms, n, directed, pairs, missing):
    """The tally of the graphs that agree with the data on every observed
    dyad (the 2^M completions of the missing dyads)."""
    dy = dyads(n, directed)
    gone = [k for k, d in enumerate(dy) if d in set(missing)]
    base = sum(1 << k for k, d in enumerate(dy) if d in pairs and d not in set(missing))
    masks = np.array([base | sum(1 << gone[b] for b in range(len(gone)) if (c >> b) & 1)
                      for c in range(1 << len(gone))], dtype=np.int64)
    values, hits = np.unique(chunk_statistics(terms, n, directed, dy, masks), axis=0,
                             return_counts=True)
    return values.astype(float), hits.astype(float)


def log_partition(values, counts, b):
    """log sum_c N_c exp(c . b) over a tally, and the normalized weights."""
    e = values @ b + np.log(counts)
    top = e.max()
    w = np.exp(e - top)
    return top + math.log(w.sum()), w / w.sum()


def exact_mle_enumerated(terms, n, directed, pairs, missing=()):
    """The maximum likelihood estimate from the tallies, the missing dyads
    summed out: the maximizer of l(b) = log Z_consistent(b) - log Z(b), or
    None where the likelihood has no finite maximum.

    Complete data: l is concave, and has a finite maximum exactly when the observed statistics
    are inside the convex hull of the statistics of every graph (no_finite_maximum).
    With missing dyads l is a difference of convex functions and can have several stationary
    points: Newton's method starts at zero and at the complete-data iterate (which runs far out
    where that estimate is at infinity), the higher likelihood is kept, and the point is a maximum
    only with its score below 1e-8 and an information matrix that is positive definite there (on
    the flat part towards infinity both vanish)."""
    s, ns = tally(terms, n, directed)
    sc, nc = consistent_tally(terms, n, directed, pairs, missing)
    if not missing:
        if no_finite_maximum(sc[0] - s):
            return None
        return [float(v) for v in newton(s, ns, sc, nc, np.zeros(s.shape[1]))]
    complete = newton(s, ns, *consistent_tally(terms, n, directed, pairs, ()), np.zeros(s.shape[1]))
    best, high = None, -math.inf
    for start in (complete, np.zeros(s.shape[1])):
        b = newton(s, ns, sc, nc, start)
        ll = log_partition(sc, nc, b)[0] - log_partition(s, ns, b)[0]
        if ll > high + 1e-9:
            best, high = b, ll
    grad, info = score(s, ns, sc, nc, best)
    if np.max(np.abs(grad)) > 1e-8 or np.linalg.eigvalsh(info)[0] < 1e-6:
        return None
    return [float(v) for v in best]


def score(s, ns, sc, nc, b):
    """The gradient of l at b and the observed-data information (minus its Hessian)."""
    _, w = log_partition(s, ns, b)
    _, wc = log_partition(sc, nc, b)
    m, mc = w @ s, wc @ sc
    cov = (s - m).T @ ((s - m) * w[:, None])
    covc = (sc - mc).T @ ((sc - mc) * wc[:, None])
    return mc - m, cov - covc


def newton(s, ns, sc, nc, b):
    """Newton's method with step halving from b; where the Newton direction does not ascend (the
    information is not positive definite there), a step along the gradient."""
    def loglik(b):
        return log_partition(sc, nc, b)[0] - log_partition(s, ns, b)[0]
    for _ in range(500):
        grad, info = score(s, ns, sc, nc, b)
        try:
            step = np.linalg.solve(info, grad)
        except np.linalg.LinAlgError:
            step = grad
        if step @ grad <= 0:
            step = grad
        f0, scale = loglik(b), 1.0
        while True:
            nb = b + scale * step
            if loglik(nb) >= f0 - 1e-14 or scale < 1e-8:
                break
            scale /= 2
        b = nb
        if np.max(np.abs(grad)) < 1e-11 or (
                scale == 1.0 and np.max(np.abs(step)) < 1e-13 * (1 + np.max(np.abs(b)))):
            break
    return b


def pair_states(terms, n, directed, pairs, i, j):
    """Statistics of the four states of the pair (i, j) relative to the
    empty pair, the rest of the graph empty (pair-independent terms)."""
    empty = statistics(terms, n, directed, adjacency_of(n, directed, set()))
    states = [set(), {(i, j)}, {(j, i)}, {(i, j), (j, i)}]
    return [[float(x - y) for x, y in
             zip(statistics(terms, n, directed, adjacency_of(n, directed, st)), empty)]
            for st in states], states


def exact_mle_pairs(terms, n, directed, pairs):
    """Maximum likelihood when unordered pairs are independent (directed
    models of edges, mutual and node covariates): a four-outcome
    multinomial logit per pair; returns the estimate and the exact
    log-likelihood (None and None where the estimate does not exist)."""
    units = []
    for i in range(n):
        for j in range(i + 1, n):
            stats, states = pair_states(terms, n, directed, pairs, i, j)
            seen = {(a, b) for a, b in ((i, j), (j, i)) if (a, b) in pairs}
            units.append((np.array(stats), states.index(seen)))
    if no_finite_maximum(np.concatenate([x[k] - x for x, k in units])):
        return None, None, len(units)
    b = np.zeros(len(terms))

    def loglik(b):
        return sum(float(x[k] @ b) - float(np.logaddexp.reduce(x @ b)) for x, k in units)
    for _ in range(500):
        grad = np.zeros(len(terms))
        hess = np.zeros((len(terms), len(terms)))
        for x, k in units:
            e = x @ b
            w = np.exp(e - e.max())
            w /= w.sum()
            m = w @ x
            grad += x[k] - m
            hess += (x - m).T @ ((x - m) * w[:, None])
        # Stop on the score itself (the step-size rule stopped short when the
        # log-likelihood, about -700 on the larger fixtures, could not
        # register the last improvements).
        if np.max(np.abs(grad)) < 1e-11:
            break
        step = np.linalg.solve(hess, grad)
        f0, scale = loglik(b), 1.0
        while True:
            nb = b + scale * step
            if loglik(nb) >= f0 - 1e-12 * abs(f0) or scale < 1e-8:
                break
            scale /= 2
        b = nb
    return [float(v) for v in b], loglik(b), len(units)


def logistic_loglik(rows, b):
    """sum over dyads of y eta - log(1 + e^eta)."""
    x = np.array([r for r, _ in rows], dtype=float)
    y = np.array([t for _, t in rows], dtype=float)
    eta = x @ np.array(b)
    return float((y * eta - np.logaddexp(0.0, eta)).sum())


def subgraph_nodes(spec, fixture):
    """The nodes of an `ergm_fit` subgraph, in order: the first `spec`
    nodes, or the fixture's list when `spec` maps fixtures to node lists."""
    if isinstance(spec, dict):
        return list(spec[fixture])
    return list(range(spec))


def fit_value(e, n, directed, pairs, fixture):
    """`ergm_fit`: the coefficients (then, with `loglik`, the exact
    log-likelihood and that of the null model)."""
    terms = e["terms"]
    names = {t.split(":")[0] for t in terms}
    if "nodes" in e:
        # The induced subgraph, every graph on its nodes enumerated (six or
        # seven undirected nodes, five directed).
        keep = subgraph_nodes(e["nodes"], fixture)
        index = {v: i for i, v in enumerate(keep)}
        sub = {(index[i], index[j]) for i, j in pairs if i in index and j in index}
        missing = [tuple(d) for d in e.get("missing", [])]
        return exact_mle_enumerated(terms, len(keep), directed, sub, missing)
    if directed and "mutual" in names and names <= DYAD_INDEPENDENT | {"mutual"} \
            and e["method"] != "mple":
        b, ll, units = exact_mle_pairs(terms, n, directed, pairs)
        if b is None or not e.get("loglik"):
            return b
        return b + [ll, -2 * units * math.log(2.0)]
    if names <= DYAD_INDEPENDENT:
        rows = dyad_independent_rows(terms, n, directed, pairs)
    elif e["method"] == "mple":
        rows = change_rows(terms, n, directed, pairs)
    elif names <= MC_TERMS:
        return mc_mle(terms, n, directed, pairs, e.get("seed", 1))
    else:
        return None
    b = logistic_mle(rows)
    if b is None or not e.get("loglik"):
        return b
    nobs = len(rows)
    return b + [logistic_loglik(rows, b), -nobs * math.log(2.0)]


# ------------------------------------------------- Monte Carlo maximum likelihood
#
# `ergm_fit` (method mcmle) and `ergm_mcmle` of dyad-dependent models on graphs
# too large to enumerate: the maximum likelihood estimate by Monte Carlo
# (Geyer and Thompson 1992; Hunter and Handcock 2006), from this script's own
# sampler. The chains are Metropolis chains on the graphs of the fixture's
# nodes: each step draws one dyad uniformly (a symmetric proposal) and toggles
# it with probability min(1, exp(theta . delta)), delta the change statistics
# of the toggle, kept incrementally with the matrix of two-path counts
# S[i, j] = sum_k x_ik x_kj. MC_CHAINS chains run side by side (numpy arrays
# over chains), each started at the observed graph and kept running from one
# iteration to the next. Each iteration samples the statistics every D steps
# (D the number of dyads) and moves theta to the maximum of the Geyer-Thompson
# approximation of the log-likelihood ratio,
#   l(theta) - l(theta0) ~ (theta - theta0) . g_obs - log mean_s exp((theta - theta0) . g_s),
# the step halved until the importance weights keep an effective sample of at
# least half; it stops when the observed statistics lie within the sample's
# spread (Hotelling's statistic of g_obs - mean below 4 per term), and a final
# sample of MC_FINAL draws per chain gives the estimate by the same maximum.
# The draws are numpy's PCG64 seeded with the entry's seed. Checked against
# the exact estimate of exact_mle_enumerated on random graphs of seven
# undirected and five directed nodes (scripts/tests/test_ergm_mcmle.py).
# Terms: edges, mutual, nodematch and gwesp (undirected: shared partners;
# directed: outgoing two-paths i -> k -> j, ergm's default OTP).

MC_CHAINS = 256
MC_STEP_SAMPLES = 20
MC_FINAL = 100
MC_MAX_ITER = 40
MC_TERMS = {"edges", "mutual", "nodematch", "gwesp"}
SIM_TERMS = MC_TERMS | {"triangle", "ctriple", "gwdsp", "gwdegree"}
SIM_BURN = 20
SIM_DRAWS = 50
_MC_CACHE = {}


class ToggleChains:
    """MC_CHAINS Metropolis chains on the graphs of n nodes, advanced together."""

    def __init__(self, terms, n, directed, pairs, chains, rng):
        self.terms, self.n, self.directed, self.rng, self.C = terms, n, directed, rng, chains
        a = np.zeros((n, n), dtype=np.int64)
        for i, j in pairs:
            a[i, j] = 1
            if not directed:
                a[j, i] = 1
        self.A = np.repeat(a[None], chains, axis=0)
        self.S = self.A @ self.A
        self.dy = np.array(dyads(n, directed), dtype=np.int64)
        self.g = np.repeat(np.array(statistics(terms, n, directed, a.tolist()), float)[None],
                           chains, axis=0)
        self.kinds = []
        for t in terms:
            p = t.split(":")
            if p[0] == "gwesp":
                decay = float(p[1])
                r = 1.0 - math.exp(-decay)
                # w[s] = e^a (1 - r^s): one edge's term with s shared partners
                self.kinds.append(("gwesp", math.exp(decay) * (1.0 - r ** np.arange(n + 2, dtype=float))))
            elif p[0] == "nodematch":
                x = np.array(rule(p[1], n))
                self.kinds.append(("nodematch", (x[:, None] == x[None, :]).astype(float)))
            elif p[0] in ("gwdsp", "gwdegree"):
                decay = float(p[1])
                r = 1.0 - math.exp(-decay)
                self.kinds.append((p[0], math.exp(decay) * (1.0 - r ** np.arange(n + 2, dtype=float))))
            elif p[0] in ("edges", "mutual", "triangle", "ctriple"):
                if p[0] == "triangle" and directed or p[0] == "ctriple" and not directed:
                    raise ValueError(t)
                self.kinds.append((p[0], None))
            else:
                raise ValueError(t)
            if p[0] == "gwdegree" and directed:
                raise ValueError(t)

    def changes(self, i, j, s):
        """The change statistics of toggling (i, j) in every chain (s = +1 adds, -1 removes)."""
        ar = np.arange(self.C)
        top = self.n + 1
        delta = np.empty((self.C, len(self.terms)))
        sc = s[:, None]
        for col, (kind, w) in enumerate(self.kinds):
            if kind == "edges":
                delta[:, col] = s
            elif kind == "mutual":
                delta[:, col] = s * self.A[ar, j, i]
            elif kind == "nodematch":
                delta[:, col] = s * w[i, j]
            elif kind == "triangle":
                # the common neighbours of i and j
                delta[:, col] = s * self.S[ar, i, j]
            elif kind == "ctriple":
                # cycles i -> j -> k -> i: the two-paths j -> k -> i
                delta[:, col] = s * self.S[ar, j, i]
            elif kind == "gwdegree":
                di, dj = self.A[ar, i].sum(axis=1), self.A[ar, j].sum(axis=1)
                delta[:, col] = w[di + s] - w[di] + w[dj + s] - w[dj]
            elif kind == "gwdsp":
                def dw(x):
                    return w[np.clip(x + sc, 0, top)] - w[np.clip(x, 0, top)]
                if not self.directed:
                    # pairs (j, k) with k adjacent to i, and (i, k) with k adjacent to j
                    near = dw(self.S[ar, j]) * self.A[ar, i] + dw(self.S[ar, i]) * self.A[ar, j]
                    near[ar, i] = near[ar, j] = 0.0
                    delta[:, col] = near.sum(axis=1)
                else:
                    # pairs (i, m) with j -> m, and (h, j) with h -> i; m = i and h = j are no pair
                    first = dw(self.S[ar, i]) * self.A[ar, j]
                    second = dw(self.S[ar, :, j]) * self.A[ar, :, i]
                    first[ar, i] = 0.0
                    second[ar, j] = 0.0
                    delta[:, col] = first.sum(axis=1) + second.sum(axis=1)
            else:
                # The toggled tie's own term, plus the terms of the ties whose two-path
                # count it changes. The diagonal of S is never read for a tie (x_ii = 0);
                # the indices are clipped only to keep its unused entries in range.
                def dw(x):
                    return w[np.clip(x + sc, 0, top)] - w[np.clip(x, 0, top)]
                own = s * w[self.S[ar, i, j]]
                if not self.directed:
                    # ties i-k and j-k with k adjacent to both: S[i, k] and S[j, k] move by s
                    both = self.A[ar, i] * self.A[ar, j]
                    near = (dw(self.S[ar, i]) + dw(self.S[ar, j])) * both
                    delta[:, col] = own + near.sum(axis=1)
                else:
                    # i -> j -> m changes S[i, m] (tie i -> m); h -> i -> j changes S[h, j] (tie h -> j)
                    first = dw(self.S[ar, i]) * (self.A[ar, j] * self.A[ar, i])
                    second = dw(self.S[ar, :, j]) * (self.A[ar, :, i] * self.A[ar, :, j])
                    delta[:, col] = own + first.sum(axis=1) + second.sum(axis=1)
        return delta

    def run(self, theta, steps, every=0):
        """Advance every chain `steps` steps; with `every`, return the statistics of every
        chain each `every` steps (draw-major: row k * C + c is chain c's k-th draw)."""
        theta = np.asarray(theta, float)
        ar = np.arange(self.C)
        out = []
        for t in range(steps):
            k = self.rng.integers(0, len(self.dy), size=self.C)
            i, j = self.dy[k, 0], self.dy[k, 1]
            s = 1 - 2 * self.A[ar, i, j]
            delta = self.changes(i, j, s)
            acc = np.log(self.rng.random(self.C)) < delta @ theta
            if acc.any():
                c, ii, jj, ss = ar[acc], i[acc], j[acc], s[acc][:, None]
                if not self.directed:
                    rowi, rowj = self.A[c, ii].copy(), self.A[c, jj].copy()
                    self.S[c, jj, :] += ss * rowi
                    self.S[c, :, jj] += ss * rowi
                    self.S[c, ii, :] += ss * rowj
                    self.S[c, :, ii] += ss * rowj
                    self.A[c, ii, jj] = 1 - self.A[c, ii, jj]
                    self.A[c, jj, ii] = self.A[c, ii, jj]
                else:
                    rowj, coli = self.A[c, jj].copy(), self.A[c, :, ii].copy()
                    self.S[c, ii, :] += ss * rowj
                    self.S[c, :, jj] += ss * coli
                    self.A[c, ii, jj] = 1 - self.A[c, ii, jj]
                self.g[c] += delta[acc]
            if every and (t + 1) % every == 0:
                out.append(self.g.copy())
        return np.concatenate(out) if out else None

    def recount(self):
        """Raise if a chain's running statistics or two-path counts have drifted from a
        recount of its graph from scratch."""
        for c in range(self.C):
            a = self.A[c]
            exact = statistics(self.terms, self.n, self.directed, a.tolist())
            if not np.allclose(exact, self.g[c], rtol=1e-9, atol=1e-9):
                raise AssertionError(f"chain {c}: statistics {self.g[c]} against {exact}")
            off = ~np.eye(self.n, dtype=bool)
            if not np.array_equal(self.S[c][off], (a @ a)[off]):
                raise AssertionError(f"chain {c}: two-path counts drifted")


def geyer_thompson(theta0, gs, gobs, scale=1.0):
    """The maximum of the Geyer-Thompson log-likelihood ratio from draws `gs` at theta0, by
    Newton's method (the ratio is concave), and the effective sample size of the importance
    weights at theta0 + scale (maximum - theta0)."""
    z = gs - gs.mean(axis=0)
    zo = gobs - gs.mean(axis=0)
    b = np.zeros(len(theta0))
    for _ in range(100):
        e = z @ b
        w = np.exp(e - e.max())
        w /= w.sum()
        mu = w @ z
        cov = (z - mu).T @ ((z - mu) * w[:, None])
        step = np.linalg.solve(cov, zo - mu)
        b = b + step
        if np.max(np.abs(step)) < 1e-12 * (1 + np.max(np.abs(b))):
            break
    e = z @ (scale * b)
    w = np.exp(e - e.max())
    w /= w.sum()
    return theta0 + b, 1.0 / float((w ** 2).sum())


def mc_mle(terms, n, directed, pairs, seed):
    """The Monte Carlo maximum likelihood estimate (see above), from the MPLE; None where the MPLE
    does not exist (the search has no start, and draws cannot show that an estimate exists)."""
    key = (tuple(terms), n, directed, tuple(sorted(pairs)), seed)
    if key in _MC_CACHE:
        return _MC_CACHE[key]
    start = logistic_mle(change_rows(terms, n, directed, pairs))
    if start is None:
        _MC_CACHE[key] = None
        return None
    theta = np.array(start)
    chains = ToggleChains(terms, n, directed, pairs, MC_CHAINS, np.random.Generator(np.random.PCG64(seed)))
    gobs = chains.g[0].copy()
    every = len(chains.dy)
    chains.run(theta, 4 * every)
    for it in range(MC_MAX_ITER):
        gs = chains.run(theta, MC_STEP_SAMPLES * every, every)
        new, _ = geyer_thompson(theta, gs, gobs)
        scale = 1.0
        while geyer_thompson(theta, gs, gobs, scale)[1] < 0.5 * len(gs) and scale > 1e-3:
            scale /= 2
        dev = gobs - gs.mean(axis=0)
        t2 = float(dev @ np.linalg.solve(np.cov(gs.T) / len(gs), dev))
        theta = theta + scale * (new - theta)
        if scale == 1.0 and it >= 2 and t2 < 4 * len(terms):
            break
    gs = chains.run(theta, MC_FINAL * every, every)
    est, _ = geyer_thompson(theta, gs, gobs)
    chains.recount()
    _MC_CACHE[key] = [float(v) for v in est]
    return _MC_CACHE[key]


def mc_means(terms, coef, n, directed, pairs, seed):
    """Simulated means of an ERGM at given coefficients, from the chains of mc_mle: MC_CHAINS
    chains started at the observed graph, SIM_BURN x D steps of burn-in each, then SIM_DRAWS
    draws per chain every D steps (D the number of dyads)."""
    chains = ToggleChains(terms, n, directed, pairs, MC_CHAINS, np.random.Generator(np.random.PCG64(seed)))
    every = len(chains.dy)
    chains.run(coef, SIM_BURN * every)
    gs = chains.run(coef, SIM_DRAWS * every, every)
    chains.recount()
    return [float(v) for v in gs.mean(axis=0)]


SAOM_RUNS = 20000


def saom_simulated(fx, beta, rate, seed):
    """Mean tie count, reciprocated ties (twice the mutual pairs) and changed ties at the end of
    a period of length 1 of the stochastic actor-oriented model with the outdegree and
    reciprocity effects (Snijders 2001), by simulation: SAOM_RUNS independent runs from the
    fixture's simple network, each with a Poisson(rate n) number of ministeps; at each ministep
    a uniformly chosen actor i keeps its ties (weight 1) or toggles its tie to one j (weight
    exp(f_i(x with the toggle) - f_i(x)), f_i(x) = b1 sum_j x_ij + b2 sum_j x_ij x_ji). The
    draws are numpy's PCG64 seeded with the entry's seed; the standard errors of the means are
    under 0.1 on every fixture."""
    n = fx.n
    rng = np.random.Generator(np.random.PCG64(seed))
    x0 = np.zeros((n, n), dtype=bool)
    for i, j in simple_pairs(fx):
        x0[i, j] = True
    x = np.repeat(x0[None], SAOM_RUNS, axis=0)
    steps = rng.poisson(rate * n, size=SAOM_RUNS)
    runs = np.arange(SAOM_RUNS)
    b_out, b_rec = beta
    for s in range(int(steps.max()) if n else 0):
        live = runs[steps > s]
        i = rng.integers(0, n, size=len(live))
        delta = b_out + b_rec * x[live, :, i]          # the change in f_i of adding i -> j
        w = np.where(x[live, i, :], np.exp(-delta), np.exp(delta))
        w[np.arange(len(live)), i] = 1.0                # j = i: no change
        cum = np.cumsum(w, 1)
        u = rng.random(len(live)) * cum[:, -1]
        j = (cum < u[:, None]).sum(1)
        move = j != i
        r, a, b = live[move], i[move], j[move]
        x[r, a, b] = ~x[r, a, b]
    ties = x.sum((1, 2))
    mutual = (x & x.transpose(0, 2, 1)).sum((1, 2))
    changed = (x != x0[None]).sum((1, 2))
    return [float(ties.mean()), float(mutual.mean()), float(changed.mean())]


def saom_density(fx, beta, rate):
    """Expected ties and changed ties at time 1 (outdegree effect only)."""
    n = fx.n
    out = {v: set() for v in range(n)}
    for i, j in simple_pairs(fx):
        out[i].add(j)
    ties = dist = 0.0
    for i in range(n):
        d0 = len(out[i])
        free = n - 1 - d0
        states = [(a, b) for a in range(d0 + 1) for b in range(free + 1)]
        index = {s: k for k, s in enumerate(states)}
        q = np.zeros((len(states), len(states)))
        for (a, b), k in index.items():
            present, absent = a + b, n - 1 - a - b
            z = 1.0 + present * math.exp(-beta) + absent * math.exp(beta)
            moves = {(a - 1, b): a * math.exp(-beta), (a, b - 1): b * math.exp(-beta),
                     (a + 1, b): (d0 - a) * math.exp(beta),
                     (a, b + 1): (free - b) * math.exp(beta)}
            for s, r in moves.items():
                if r > 0:
                    q[k, index[s]] += rate * r / z
                    q[k, k] -= rate * r / z
        p = expm(q)[index[(d0, 0)]]
        ties += sum(p[k] * (a + b) for (a, b), k in index.items())
        dist += sum(p[k] * (d0 - a + b) for (a, b), k in index.items())
    return [ties, dist]


# ---------------------------------------------------------------- term catalog
#
# The directed term catalog (entries with fn: oracle_only, kind stats or
# change_sums), counted from the published term definitions on the 0/1
# adjacency matrix of the simple directed graph. Node attributes and dyadic
# covariates are the ones r_ergm.R attaches: mod2 = v mod 2, mod3 = v mod 3,
# num7 = 7v mod 11 (v counted from 0), dmat[i, j] = (i + 2j) mod 5,
# dbin[i, j] = 1 when (i + 2j) mod 3 = 0 (zero diagonals), amatd[a, b] =
# (a + 2b) mod 5 over mod3 levels. Where the definition leaves a convention
# open, the one written here is the one ergm's statistics follow (the order
# of statistics, which first level is dropped); each is named in a comment.

TRIAD_TYPES = ["003", "012", "102", "021D", "021U", "021C", "111D", "111U",
               "030T", "030C", "201", "120D", "120U", "120C", "210", "300"]


def node_attr(name, n):
    v = np.arange(n)
    return {"mod2": v % 2, "mod3": v % 3, "num7": (7 * v) % 11}[name]


def dyadic_covariates(n):
    i, j = np.meshgrid(np.arange(n), np.arange(n), indexing="ij")
    out = {}
    for key, m in (("dmat", (i + 2 * j) % 5), ("dbin", ((i + 2 * j) % 3 == 0) * 1)):
        m = m.astype(float)
        np.fill_diagonal(m, 0)
        out[key] = m
    a, b = np.meshgrid(np.arange(3), np.arange(3), indexing="ij")
    out["amatd"] = ((a + 2 * b) % 5).astype(float)
    return out


def gw_weights(decay, ks):
    """exp(a) (1 - (1 - exp(-a))^k), the geometric weights of gw* terms."""
    r = 1.0 - math.exp(-decay)
    return math.exp(decay) * (1.0 - r ** np.asarray(ks, dtype=float))


# A change sum subtracts two statistics that can be nearly equal: on 15 complete nodes a tie moves gwdegree(0.5) by
# 2 (1 - e^-a)^13 beside a total of 25, and two totals in double precision left ten digits of it. So the terms count
# there with `exact`: whole numbers and fractions as they are, what is irrational to DIGITS digits, rounded once at the end.
DIGITS = 60


@lru_cache(maxsize=None)
def gw_weight(decay, k):
    with localcontext() as c:
        c.prec = DIGITS
        a = Decimal(decay)
        return a.exp() * (1 - (1 - (-a).exp()) ** k) if k else Decimal(0)


@lru_cache(maxsize=None)
def power_1_5(k):
    with localcontext() as c:
        c.prec = DIGITS
        return k * Decimal(k).sqrt()


def total_of(weight, ks):
    """The sum of weight(k) over whole numbers, to DIGITS digits."""
    values, counts = np.unique(np.asarray(ks, dtype=int), return_counts=True)
    with localcontext() as c:
        c.prec = DIGITS
        return sum((int(m) * weight(int(k)) for k, m in zip(values, counts)), Decimal(0))


def gw_sum(decay, ks, exact):
    return total_of(lambda k: gw_weight(decay, k), ks) if exact else float(gw_weights(decay, ks).sum())


def sum_power_1_5(d, exact):
    return total_of(power_1_5, d) if exact else float((d.astype(float) ** 1.5).sum())


def ratio(p, q, exact):
    return Fraction(int(p), int(q)) if exact else float(p / q)


def change_sum(count, networks):
    """The statistics that `count` gives, on the first of each pair of networks less on the second, summed over the pairs."""
    total = None
    with localcontext() as c:
        c.prec = DIGITS
        for hi, lo in networks:
            d = [math.nan if x != x or y != y else (x if isinstance(x, (Decimal, Fraction)) else Fraction(float(x)))
                 - (y if isinstance(y, (Decimal, Fraction)) else Fraction(float(y)))
                 for x, y in zip(count(hi), count(lo), strict=True)]
            total = d if total is None else [math.nan if x != x or y != y else x + y for x, y in zip(total, d, strict=True)]
    return None if total is None else [float(x) for x in total]


def toggled(a, dyads_):
    """The 0/1 matrix with the cells of each dyad at 1 and at 0."""
    for cells in dyads_:
        hi, lo = a.copy(), a.copy()
        for i, j in cells:
            hi[i, j], lo[i, j] = 1, 0
        yield hi, lo


def choose_arr(d, k):
    d = np.asarray(d, dtype=float)
    c = np.ones_like(d)
    for t in range(k):
        c = c * (d - t) / (t + 1)
    return np.where(d >= k, c, 0.0)


def levels(x):
    return sorted({int(v) for v in x})


def term_numbers(s):
    out = []
    for part in re.findall(r"(\d+(?::\d+)?)", s):
        if ":" in part:
            a, b = map(int, part.split(":"))
            out += list(range(a, b + 1))
        else:
            out.append(int(part))
    return out


def triad_type(a, i, j, k):
    """Holland-Leinhardt MAN type of the triad {i, j, k}, from its ties."""
    m = asym = 0
    ind = {i: 0, j: 0, k: 0}
    outd = {i: 0, j: 0, k: 0}
    for x, y in ((i, j), (i, k), (j, k)):
        if a[x, y] and a[y, x]:
            m += 1
        elif a[x, y] or a[y, x]:
            asym += 1
        for s, t in ((x, y), (y, x)):
            if a[s, t]:
                outd[s] += 1
                ind[t] += 1
    code = f"{m}{asym}{3 - m - asym}"
    if code == "021":
        return "021D" if max(outd.values()) == 2 else ("021U" if max(ind.values()) == 2 else "021C")
    if code == "030":
        cyc = (a[i, j] and a[j, k] and a[k, i]) or (a[j, i] and a[k, j] and a[i, k])
        return "030C" if cyc else "030T"
    if code in ("111", "120"):
        for x, y, z in ((i, j, k), (i, k, j), (j, k, i)):
            if a[x, y] and a[y, x]:
                into = a[z, x] + a[z, y]      # ties from the third node into the pair
                out = a[x, z] + a[y, z]       # ties from the pair to the third node
                if code == "111":
                    return "111U" if out else "111D"
                return "120D" if into == 2 else ("120U" if out == 2 else "120C")
    return code


def directed_cycles(a, k):
    """Directed simple cycles of length k, each once (from its least node)."""
    n = a.shape[0]
    count = 0

    def walk(start, v, depth, seen):
        nonlocal count
        for w in np.nonzero(a[v])[0]:
            if w == start and depth == k:
                count += 1
            elif w > start and w not in seen and depth < k:
                walk(start, w, depth + 1, seen | {w})
    for s in range(n):
        walk(s, s, 1, {s})
    return count


def product(p, q):
    """p @ q. Whole numbers go through doubles, whose product is compiled for speed, where no sum of terms can pass 2^53: every
    number on the way is then whole and exact."""
    if p.dtype.kind != "i" or q.dtype.kind != "i" or not p.size \
            or p.shape[1] * int(np.abs(p).max()) * int(np.abs(q).max()) >= 1 << 53:
        return p @ q
    return (p.astype(float) @ q.astype(float)).astype(p.dtype)


def directed_term(term, a, cov, census=None, written=None, exact=False):
    """The statistics of one ergm term (the manifest's spelling) on the 0/1
    matrix `a` of a directed graph without loops. `written: ergm`: as ergm writes them, no statistic for a
    cycle longer than there are nodes. `exact`: whole numbers, fractions and DIGITS digits,
    for change_sum."""
    n = a.shape[0]
    ind, outd = a.sum(0), a.sum(1)
    ei, ej = np.nonzero(a)
    mut = a * a.T
    n_mutual = int(np.triu(mut, 1).sum())
    m = re.fullmatch(r"(\w[\w.]*)(?:\((.*)\))?", term)
    name, args = m.group(1), (m.group(2) or "")
    q = re.search(r'"(\w+)"', args)
    attr = node_attr(q.group(1), n) if q and q.group(1) in ("mod2", "mod3", "num7") else None
    same = (attr[:, None] == attr[None, :]) if attr is not None else None

    def triples(b):
        p = product(b, b)
        return float((p * b).sum()), float((p * b.T).sum() / 3)   # transitive, cyclic

    def tri_census():
        # Two tied pairs or three: at each node with two neighbours (at the least of a triangle). One: with every node that
        # neither end is tied to. None: the rest.
        c = {t: 0 for t in TRIAD_TYPES}
        near = [set(np.nonzero(a[v] + a[:, v])[0].tolist()) for v in range(n)]
        for i in range(n):
            for j, k in itertools.combinations(sorted(near[i]), 2):
                if i < j or k not in near[j]:
                    c[triad_type(a, i, j, k)] += 1
            for j in near[i]:
                if i < j:
                    c["102" if mut[i, j] else "012"] += n - len(near[i] | near[j])
        c["003"] = math.comb(n, 3) - sum(c.values())
        return c

    if term in ("edges", 'Label(~edges, "x")'):
        return [len(ei)]
    if name == "density":
        return [ratio(len(ei), n * (n - 1), exact)]
    if name == "meandeg":
        return [ratio(len(ei), n, exact)]                       # mean out-degree
    if name == "isolates":
        return [int(((ind + outd) == 0).sum())]
    if name == "mutual":
        mu = np.triu(mut, 1)
        if "by" in args:                           # mutual ties at nodes of each level
            per = mut.sum(1)
            return [int(per[attr == lv].sum()) for lv in levels(attr)]
        if "diff" in args:
            return [int((mu * same * (attr[:, None] == lv)).sum()) for lv in levels(attr)]
        return [int((mu * same).sum() if same is not None else mu.sum())]
    if name == "asymmetric":
        asy = np.triu((a + a.T) == 1, 1)
        return [int((asy * same).sum() if same is not None else asy.sum())]
    if name in ("idegree", "odegree"):
        d = ind if name[0] == "i" else outd
        ks = term_numbers(args.split("by")[0])
        if "by" in args:
            return [int(((d == k) & (attr == lv)).sum()) for k in ks for lv in levels(attr)]
        return [int((d == k).sum()) for k in ks]
    if name in ("idegree1.5", "odegree1.5"):
        d = ind if name[0] == "i" else outd
        return [sum_power_1_5(d, exact)]
    if name in ("idegrange", "odegrange"):
        d = ind if name[0] == "i" else outd
        ks = term_numbers(args)
        lo, hi = ks[0], (ks[1] if len(ks) > 1 else math.inf)
        return [int(((d >= lo) & (d < hi)).sum())]
    if name in ("m2star", "twopath"):              # i -> j -> k with k != i
        return [float((ind * outd).sum() - 2 * n_mutual)]
    if name in ("istar", "ostar"):                 # with attr: leaves of the centre's level
        b = a * same if same is not None else a
        d = b.sum(0) if name[0] == "i" else b.sum(1)
        return [float(choose_arr(d, k).sum()) for k in term_numbers(args.split("attr")[0])]
    if name in ("gwidegree", "gwodegree"):
        d = ind if name[2] == "i" else outd
        return [gw_sum(float(args.split(",")[0]), d, exact)]
    if name == "threetrail":
        # Trails of three distinct ties around a middle tie j -> k, in ergm's
        # order of the four orientations: i->j->k->l, i->j->k<-l,
        # i<-j->k->l, i<-j->k<-l (i != j, l != k; i = k or l = j allowed).
        out = {"RRR": 0, "RRL": 0, "LRR": 0, "LRL": 0}
        for j, k in zip(ei, ej):
            for typ, first, last in (("RRR", a[:, j], a[k, :]), ("RRL", a[:, j], a[:, k]),
                                     ("LRR", a[j, :], a[k, :]), ("LRL", a[j, :], a[:, k])):
                for i in np.nonzero(first)[0]:
                    for l in np.nonzero(last)[0]:
                        e1 = (i, j) if typ[0] == "R" else (j, i)
                        e3 = (k, l) if typ[2] == "R" else (l, k)
                        out[typ] += len({e1, (j, k), e3}) == 3
        return [float(out[t]) for t in ("RRR", "RRL", "LRR", "LRL")]
    if name == "cycle":
        return [float(directed_cycles(a, k)) for k in term_numbers(args) if not (written == "ergm" and k > n)]
    if name in ("triangle", "ttriple", "ctriple"):
        tt, ct = triples(a * same if same is not None else a)
        return [{"triangle": tt + ct, "ttriple": tt, "ctriple": ct}[name]]
    if name in ("simmelian", "nearsimmelian", "balance", "triadcensus", "transitive", "intransitive"):
        c = census if census is not None else tri_census()
        if name == "triadcensus":
            return [c[TRIAD_TYPES[k]] for k in term_numbers(args)]
        # transitive and intransitive: the triads of these types of Davis and Leinhardt (1972), as
        # the terms' help pages say; ergm's statistics count something else (the manifest entry
        # ergm_terms_stats_directed_contested)
        sel = {"simmelian": ["300"], "nearsimmelian": ["210"], "balance": ["102", "300"],
               "transitive": ["120D", "030T", "120U", "300"],
               "intransitive": ["111D", "201", "111U", "021C", "030C"]}[name]
        return [sum(c[t] for t in sel)]
    if name == "simmelianties":                    # ties (each direction) in a 300 triad
        return [int((mut * (product(mut, mut) > 0)).sum())]
    if name == "transitiveties":                   # i -> j with some i -> k -> j
        b = a * same if same is not None else a
        return [int((b * (product(b, b) > 0)).sum())]
    if name == "cyclicalties":                     # i -> j with some j -> k -> i
        return [int((a * (product(a.T, a.T) > 0)).sum())]
    if name == "localtriangle":
        tt, ct = triples(a * cov[args.strip()])
        return [tt + ct]
    if name in ("esp", "dsp", "nsp", "gwesp", "gwdsp", "gwnsp"):
        # Shared partners of the ordered pair (i, j): OTP i -> k -> j,
        # ITP j -> k -> i, ISP k -> i and k -> j.
        typ = "ITP" if "ITP" in args else ("ISP" if "ISP" in args else "OTP")
        s = product(a.T, a) if typ == "ISP" else product(a, a)
        s = s.T if typ == "ITP" else s
        off = ~np.eye(n, dtype=bool)
        sp, on = s[off], a[off] == 1
        base = name.removeprefix("gw")
        sel = on if base == "esp" else (~on if base == "nsp" else np.ones_like(on))
        if name.startswith("gw"):
            return [gw_sum(float(args.split(",")[0]), sp[sel], exact)]
        return [int(((sp == k) & sel).sum()) for k in term_numbers(args.split("type")[0])]
    if name in ("sender", "receiver"):             # default: every node but the first
        d = outd if name == "sender" else ind
        nodes = [x - 1 for x in term_numbers(args)] if "nodes" in args else range(1, n)
        return [int(d[v]) for v in nodes]
    if name in ("nodecov", "nodeicov", "nodeocov"):
        s = {"nodecov": attr[ei] + attr[ej], "nodeicov": attr[ej], "nodeocov": attr[ei]}[name]
        return [float(s.sum())]
    if name in ("nodecovrange", "nodeicovrange", "nodeocovrange",
                "nodefactordistinct", "nodeifactordistinct", "nodeofactordistinct"):
        # Per node: the range of the attribute over its neighbours, or the number of distinct
        # levels among them; the neighbours are those by an arc of either direction, or the
        # in-neighbours (nodei...) or out-neighbours (nodeo...).
        nb = a.T if name.startswith("nodei") else (a if name.startswith("nodeo") else ((a + a.T) > 0) * 1)
        total = 0.0
        for v in range(n):
            x = attr[nb[v] == 1]
            if len(x):
                total += float(x.max() - x.min()) if "range" in name else len(set(x.tolist()))
        return [total]
    if name in ("nodefactor", "nodeifactor", "nodeofactor"):
        lv = levels(attr)[1:]                       # first level dropped
        if name == "nodefactor":
            return [int(((attr[ei] == x).astype(int) + (attr[ej] == x)).sum()) for x in lv]
        side = attr[ej] if name == "nodeifactor" else attr[ei]
        return [int((side == x).sum()) for x in lv]
    if name == "nodematch":
        s = attr[ei] == attr[ej]
        if "diff" in args:
            return [int((s & (attr[ei] == x)).sum()) for x in levels(attr)]
        return [int(s.sum())]
    if name in ("nodemix", "mm"):                   # (tail, head) levels, head-major, first cell dropped
        lv = levels(attr)
        return [int(((attr[ei] == x) & (attr[ej] == y)).sum()) for y in lv for x in lv][1:]
    if name == "absdiff":
        return [float(np.abs(attr[ei] - attr[ej]).sum())]
    if name == "absdiffcat":
        vals = sorted({abs(int(x) - int(y)) for x in set(attr) for y in set(attr)} - {0})
        d = np.abs(attr[ei] - attr[ej])
        return [int((d == v).sum()) for v in vals]
    if name == "diff":                              # tail minus head
        p = 2 if "pow = 2" in args else 1
        return [float(((attr[ei] - attr[ej]).astype(float) ** p).sum())]
    if name == "smalldiff":
        return [int((np.abs(attr[ei] - attr[ej]) <= term_numbers(args)[-1]).sum())]
    if name == "edgecov":
        return [float(cov[args.strip()][ei, ej].sum())]
    if name == "dyadcov":
        # Per unordered pair i < j weighted by x[i, j]: mutual ties, then the
        # asymmetric tie j -> i, then the asymmetric tie i -> j (ergm's order).
        x = cov[args.strip()]
        iu = np.triu_indices(n, 1)
        f, b, w = a[iu], a.T[iu], x[iu]
        return [float((w * (f & b)).sum()), float((w * (b & (1 - f))).sum()),
                float((w * (f & (1 - b))).sum())]
    if name == "attrcov":
        return [float(cov[args.split(",")[1].strip()][attr[ei], attr[ej]].sum())]
    if name == "hamming":
        off = ~np.eye(n, dtype=bool)
        return [int((a[off] != cov[args.strip()][off]).sum())]
    if name == "Symmetrize":                        # rule weak: i - j when either tie
        u = ((a + a.T) > 0).astype(int)
        return [float((product(u, u) * u).sum() / 6)]
    raise ValueError(term)


# The undirected term catalog, counted the same way on the symmetric 0/1
# matrix of the simple undirected graph. Covariates as r_ergm.R attaches them
# to undirected networks: smat[i, j] = (i + j) mod 4, sbin[i, j] = 1 when
# (i + j) mod 3 = 0 (zero diagonals), amats[a, b] = (a + b) mod 4 over mod3
# levels; num3 = 3v mod 5. Conventions the published definitions leave open,
# as ergm's statistics follow them: degcrossprod is the sum over edges of
# d_i d_j divided by twice the number of edges (half the mean cross-product);
# tripercent is 100 T / (T + O), T the triangles and O the open triads (two
# ties, the third absent) of the subgraph of ties within one level;
# threetrail counts a triangle once for each of its three middle edges.


def undirected_cov(n):
    i, j = np.meshgrid(np.arange(n), np.arange(n), indexing="ij")
    out = {}
    for key, m in (("smat", (i + j) % 4), ("sbin", ((i + j) % 3 == 0) * 1)):
        m = m.astype(float)
        np.fill_diagonal(m, 0)
        out[key] = m
    a, b = np.meshgrid(np.arange(3), np.arange(3), indexing="ij")
    out["amats"] = ((a + b) % 4).astype(float)
    return out


def undirected_term(term, a, cov, written=None, exact=False):
    """The statistics of one ergm term (the manifest's spelling) on the
    symmetric 0/1 matrix `a` of an undirected graph without loops. `written: ergm` gives three terms
    as ergm writes them, seen in its output: tripercent's ratio rounded to a 32-bit float, 0 without a
    two-path; degcrossprod 0 without an edge; no statistic for a cycle longer than there are nodes."""
    n = a.shape[0]
    d = a.sum(1)
    iu = np.triu_indices(n, 1)
    on = a[iu] == 1
    ei, ej = iu[0][on], iu[1][on]                  # each edge once, i < j
    m_edges = len(ei)
    m = re.fullmatch(r"(\w[\w.]*)(?:\((.*)\))?", term)
    name, args = m.group(1), (m.group(2) or "")
    q = re.search(r'"(\w+)"', args)
    attr = ({"num3": (3 * np.arange(n)) % 5}.get(q.group(1)) if q and q.group(1) == "num3"
            else node_attr(q.group(1), n) if q and q.group(1) in ("mod2", "mod3", "num7") else None)
    same = (attr[:, None] == attr[None, :]) if attr is not None else None
    p2 = a @ a                                      # shared partners of each pair
    tri = float(np.trace(p2 @ a) / 6)
    twopaths = float(choose_arr(d, 2).sum())
    if term in ("edges", 'Label(~edges, "x")'):
        return [m_edges]
    if name == "density":
        return [ratio(m_edges, n * (n - 1) // 2, exact)]
    if name == "meandeg":
        return [ratio(2 * m_edges, n, exact)]
    if name == "isolates":
        return [int((d == 0).sum())]
    if name == "degree":
        ks = term_numbers(args.split("by")[0])
        if "by" in args:
            return [int(((d == k) & (attr == lv)).sum()) for k in ks for lv in levels(attr)]
        return [int((d == k).sum()) for k in ks]
    if name == "degree1.5":
        return [sum_power_1_5(d, exact)]
    if name == "degrange":
        ks = term_numbers(args)
        lo, hi = ks[0], (ks[1] if len(ks) > 1 else math.inf)
        return [int(((d >= lo) & (d < hi)).sum())]
    if name == "degcor":
        if exact:                                  # N sum xy - (sum x)^2 over N sum x^2 - (sum x)^2, N = 2 m
            s1, s2, s11 = int((d[ei] + d[ej]).sum()), int((d[ei] ** 2 + d[ej] ** 2).sum()), 2 * int((d[ei] * d[ej]).sum())
            spread = 2 * m_edges * s2 - s1 ** 2
            return [Fraction(2 * m_edges * s11 - s1 ** 2, spread) if spread else math.nan]
        x = np.concatenate([d[ei], d[ej]]).astype(float)
        y = np.concatenate([d[ej], d[ei]]).astype(float)
        if len(x) == 0:
            return [math.nan]
        sx, sy = x.std(), y.std()
        return [float(((x - x.mean()) * (y - y.mean())).mean() / (sx * sy)) if sx * sy else math.nan]
    if name == "degcrossprod":
        return [ratio((d[ei] * d[ej]).sum(), 2 * m_edges, exact) if m_edges else 0.0 if written == "ergm" else math.nan]
    if name == "concurrent":
        if "by" in args:
            return [int(((d >= 2) & (attr == lv)).sum()) for lv in levels(attr)]
        return [int((d >= 2).sum())]
    if name == "concurrentties":
        c = np.maximum(d - 1, 0)
        if "by" in args:
            return [int(c[attr == lv].sum()) for lv in levels(attr)]
        return [int(c.sum())]
    if name in ("kstar", "twopath"):
        b = a * same if same is not None else a
        ks = [2] if name == "twopath" else term_numbers(args.split("attr")[0])
        return [float(choose_arr(b.sum(1), k).sum()) for k in ks]
    if name == "altkstar":
        lam = float(args.split(",")[0])
        if exact:
            q = Fraction(lam)
            return [sum((q ** 2 * ((1 - 1 / q) ** int(k) - 1 + int(k) / q) for k in d), Fraction(0))]
        return [float((lam ** 2 * ((1 - 1 / lam) ** d - 1 + d / lam)).sum())]
    if name == "gwdegree":
        return [gw_sum(float(args.split(",")[0]), d, exact)]
    if name == "sociality":
        nodes = [x - 1 for x in term_numbers(args)] if "nodes" in args else range(1, n)
        return [int(d[v]) for v in nodes]
    if name == "threetrail":
        # Trails of three distinct edges i - j - k - l around a middle edge j - k
        # (i = l closes a triangle).
        return [float(sum((d[j] - 1) * (d[k] - 1) for j, k in zip(ei, ej)))]
    if name == "cycle":
        out = []
        for k in term_numbers(args):
            if written == "ergm" and k > n:
                continue
            if k == 3:
                out.append(tri)
            elif k == 4:                           # closed 4-walks less the degenerate ones
                out.append(float((np.trace(np.linalg.matrix_power(a, 4)) - 2 * (d * d).sum() + d.sum()) / 8))
            else:
                raise ValueError(term)
        return out
    if name == "triangle":
        if same is None:
            return [tri]
        b = a * same
        if "diff" in args:
            return [float(np.trace(np.linalg.matrix_power(b * (attr[:, None] == lv), 3)) / 6) for lv in levels(attr)]
        return [float(np.trace(b @ b @ b) / 6)]
    if name == "opentriad":
        return [twopaths - 3 * tri]
    if name == "tripercent":
        b = a * same
        def pct(bb):
            t, tp = np.trace(bb @ bb @ bb) / 6, choose_arr(bb.sum(1), 2).sum()
            if written == "ergm":
                return 100 * float(np.float32(t / (tp - 2 * t))) if tp else 0.0
            return ratio(round(100 * t), round(tp - 2 * t), exact) if tp else math.nan       # no two-path: 0/0
        if "diff" in args:
            return [pct(b * (attr[:, None] == lv)) for lv in levels(attr)]
        return [pct(b)]
    if name == "localtriangle":
        b = a * cov[args.strip()]
        return [float(np.trace(b @ b @ b) / 6)]
    if name in ("transitiveties", "cyclicalties"):
        b = a * same if same is not None else a
        return [int(np.triu(b * ((b @ b) > 0), 1).sum())]
    if name in ("balance", "triadcensus"):
        t2 = twopaths - 3 * tri
        t1 = m_edges * (n - 2) - 2 * t2 - 3 * tri
        t0 = n * (n - 1) * (n - 2) / 6 - t1 - t2 - tri
        c = [t0, t1, t2, tri]
        if name == "balance":
            return [c[1] + c[3]]
        return [c[k] for k in term_numbers(args)]
    if name in ("esp", "dsp", "nsp", "gwesp", "gwdsp", "gwnsp"):
        sp, onp = p2[iu], on
        base = name.removeprefix("gw")
        sel = onp if base == "esp" else (~onp if base == "nsp" else np.ones_like(onp))
        if name.startswith("gw"):
            return [gw_sum(float(args.split(",")[0]), sp[sel], exact)]
        return [int(((sp == k) & sel).sum()) for k in term_numbers(args)]
    if name == "nodecov":
        return [float((attr[ei] + attr[ej]).sum())]
    if name in ("nodecovrange", "nodefactordistinct"):
        total = 0.0
        for v in range(n):
            x = attr[a[v] == 1]
            if len(x):
                total += float(x.max() - x.min()) if "range" in name else len(set(x.tolist()))
        return [total]
    if name == "nodefactor":
        lv = levels(attr) if "levels = TRUE" in args else levels(attr)[1:]
        return [int(((attr[ei] == x).astype(int) + (attr[ej] == x)).sum()) for x in lv]
    if name == "nodematch":
        s = attr[ei] == attr[ej]
        if "diff" in args:
            return [int((s & (attr[ei] == x)).sum()) for x in levels(attr)]
        return [int(s.sum())]
    if name in ("nodemix", "mm"):
        lv = levels(attr)
        lo, hi = np.minimum(attr[ei], attr[ej]), np.maximum(attr[ei], attr[ej])
        return [int(((lo == x) & (hi == y)).sum()) for y in lv for x in lv if x <= y][1:]
    if name == "absdiff":
        p = 2 if "pow = 2" in args else 1
        return [float((np.abs(attr[ei] - attr[ej]).astype(float) ** p).sum())]
    if name == "absdiffcat":
        vals = sorted({abs(int(x) - int(y)) for x in set(attr) for y in set(attr)} - {0})
        dd = np.abs(attr[ei] - attr[ej])
        return [int((dd == v).sum()) for v in vals]
    if name == "diff":                              # sign.action = "abs"
        return [float(np.abs(attr[ei] - attr[ej]).sum())]
    if name == "smalldiff":
        return [int((np.abs(attr[ei] - attr[ej]) <= term_numbers(args)[-1]).sum())]
    if name in ("edgecov", "dyadcov"):              # one statistic on undirected networks
        return [float(cov[args.strip()][ei, ej].sum())]
    if name == "attrcov":
        return [float(cov[args.split(",")[1].strip()][attr[ei], attr[ej]].sum())]
    if name == "hamming":
        return [int((a[iu] != cov[args.strip()][iu]).sum())]
    raise ValueError(term)


def bipartite_term(term, b, o1, o2, written=None, exact=False):
    """The statistics of one bipartite ergm term on the biadjacency matrix
    `b` (first-mode nodes by second-mode nodes, each mode in fixture order,
    as r_ergm.R numbers them); o1, o2 are the fixture ids of each mode's
    nodes, whose attributes follow them (mod2, mod3, num7 and num3 = 3v mod 5
    of the fixture id v). bmat[i, j] = (i + 2j) mod 5 over mode positions.
    Where several statistics come out, the first-mode level varies fastest."""
    n1, n2 = b.shape
    d1, d2 = b.sum(1), b.sum(0)
    m = re.fullmatch(r"(\w[\w.]*)(?:\((.*)\))?", term)
    name, args = m.group(1), (m.group(2) or "")
    names = re.findall(r'"(\w+)"', args)

    def attr(nm, ids):
        v = np.asarray(ids)
        return {"mod2": v % 2, "mod3": v % 3, "num7": (7 * v) % 11, "num3": (3 * v) % 5}[nm]

    if name in ("edges", "edgecov", "dyadcov"):
        i, j = np.meshgrid(np.arange(n1), np.arange(n2), indexing="ij")
        w = ((i + 2 * j) % 5).astype(float) if name != "edges" else np.ones((n1, n2))
        return [float((b * w).sum())]
    if name == "density":
        return [ratio(b.sum(), n1 * n2, exact) if n1 * n2 else math.nan]       # 0/0: no pair could be tied
    if name == "meandeg":
        return [ratio(2 * b.sum(), n1 + n2, exact)]
    if name == "isolates":
        return [int((d1 == 0).sum() + (d2 == 0).sum())]
    if name == "isolatededges":
        r, c = np.nonzero(b)
        return [int(((d1[r] == 1) & (d2[c] == 1)).sum())]
    if name == "coincidence":                 # shared partners of each pair of second-mode nodes
        s = b.T @ b
        pairs = [int(s[x, y]) for x, y in combinations(range(n2), 2)]
        return pairs or ([0] if written == "ergm" else [])       # ergm writes one 0 where no pair exists
    if name == "nodemix":                     # (first-mode level, second-mode level), first cell dropped
        a1, a2 = attr(names[0], o1), attr(names[0], o2)
        r, c = np.nonzero(b)
        return [int(((a1[r] == x) & (a2[c] == y)).sum()) for y in levels(a2) for x in levels(a1)][1:]
    mm = re.fullmatch(r"(gw)?b([12])(\w+)", name)
    if not mm:
        raise ValueError(term)
    gw, mode, rest = mm.groups()
    # x: the mode the term is about (its nodes are the rows), y: the other mode
    x, d, ox, oy = (b, d1, o1, o2) if mode == "1" else (b.T, d2, o2, o1)
    iu = np.triu_indices(x.shape[0], 1)
    sp = (x @ x.T)[iu]                        # shared partners of each pair of the mode
    if gw:
        decay = float(args.split(",")[0])
        return [gw_sum(decay, d if rest == "degree" else sp, exact)]
    if rest == "degree":
        ks = term_numbers(args.split("by")[0])
        if "by" in args:
            a = attr(names[0], ox)
            return [int(((d == k) & (a == lv)).sum()) for k in ks for lv in levels(a)]
        return [int((d == k).sum()) for k in ks]
    if rest == "concurrent":
        return [int((d >= 2).sum())]
    if rest == "mindegree":
        return [int((d >= term_numbers(args)[0]).sum())]
    if rest == "degrange":
        ks = term_numbers(args)
        lo, hi = ks[0], (ks[1] if len(ks) > 1 else math.inf)
        return [int(((d >= lo) & (d < hi)).sum())]
    if rest == "star":                        # with attr: leaves of the centre's level
        ks = term_numbers(args.split("attr")[0])
        if names:
            a, c = attr(names[0], ox), attr(names[0], oy)
            d = (x * (a[:, None] == c[None, :])).sum(1)
        return [float(choose_arr(d, k).sum()) for k in ks]
    if rest == "cov":
        return [float((d * attr(names[0], ox)).sum())]
    if rest in ("covrange", "factordistinct"):
        c = attr(names[0], oy)
        total = 0
        for v in range(x.shape[0]):
            nb = c[x[v] == 1]
            if len(nb):
                total += (nb.max() - nb.min()) if rest == "covrange" else len(set(nb.tolist()))
        return [float(total)]
    if rest == "factor":
        a = attr(names[0], ox)
        return [int(d[a == lv].sum()) for lv in levels(a)[1:]]
    if rest == "nodematch":                   # two-paths between same-level nodes of the mode
        a = attr(names[0], ox)
        same = (a[:, None] == a[None, :])[iu]
        if "diff" in args:
            return [int((sp * same * (a[iu[0]] == lv)).sum()) for lv in levels(a)]
        return [int((sp * same).sum())]
    if rest == "sociality":                   # every node of the mode but the first
        return [int(v) for v in d[1:]]
    if rest == "dsp":
        return [int((sp == k).sum()) for k in term_numbers(args)]
    if rest == "twostar":
        # b1twostar(b1attr, b2attr), b2twostar(b1attr, b2attr): centre level,
        # then leaf level pairs l1 <= l2 (l2 slower)
        ca, la = (names[0], names[1]) if mode == "1" else (names[1], names[0])
        a, c = attr(ca, ox), attr(la, oy)
        out = []
        for l2 in levels(c):
            for l1 in [v for v in levels(c) if v <= l2]:
                for lv in levels(a):
                    k1 = (x[a == lv] * (c == l1)).sum(1)
                    k2 = (x[a == lv] * (c == l2)).sum(1)
                    out.append(int((k1 * (k1 - 1) // 2).sum() if l1 == l2 else (k1 * k2).sum()))
        return out
    if rest == "starmix":                     # k-stars by (centre level, leaf level)
        k = term_numbers(args)[0]
        a, c = attr(names[0], ox), attr(names[0], oy)
        cells = ([(lv, lw) for lw in levels(c) for lv in levels(a)] if mode == "1"
                 else [(lv, lw) for lv in levels(a) for lw in levels(c)])
        return [float(choose_arr((x[a == lv] * (c == lw)).sum(1), k).sum()) for lv, lw in cells]
    raise ValueError(term)


def bipartite_value(e, fx):
    types = json.loads((FIXTURES / fx.name / "meta.json").read_text()).get("type")
    if types is None:
        return unit.nothing("no side given for the nodes")
    o1 = [v for v in range(fx.n) if types[v] == 0]
    o2 = [v for v in range(fx.n) if types[v] == 1]
    p1, p2 = {v: k for k, v in enumerate(o1)}, {v: k for k, v in enumerate(o2)}
    b = np.zeros((len(o1), len(o2)), dtype=int)
    for s, t in zip(fx.src, fx.tgt):
        if types[s] == 1:
            s, t = t, s
        b[p1[s], p2[t]] = 1
    if e.get("kind") != "change_sums":
        return [bipartite_term(t, b, o1, o2, e.get("written")) for t in e["terms"]]
    out = []
    for t in e["terms"]:
        def count(m, exact=True):
            return bipartite_term(t, m, o1, o2, e.get("written"), exact)    # noqa: B023
        cells = [((i, j),) for i in range(len(o1)) for j in range(len(o2))]
        out.append(change_sum(count, toggled(b, cells)) or [0.0] * len(count(b, False)))       # 0: a sum over no pair
    return out


def weak_triangle_changes_without_mutual(a):
    """The change sum of Symmetrize(~triangle, rule = "weak") as ergm gives it, seen in its output: over the
    ordered pairs without the reverse tie, the shared partners of the pair in the weakly symmetrized network
    less the pairs tied both ways. The definition counts the partners in the whole of it, and so does ergm's own
    statistic: its difference at each pair is the definition's change."""
    one_way = ((a + a.T) == 1).astype(int)
    shared = one_way @ one_way
    np.fill_diagonal(shared, 0)
    return float((shared * (a.T == 0)).sum())


def catalog_value(e, fx):
    """Every term of the list on the fixture: g(x) (kind stats), or the sum
    over ordered pairs of g(x with the tie) - g(x without it) (change_sums)."""
    if e.get("mode") == "bipartite":
        return bipartite_value(e, fx)
    n = fx.n
    if not fx.directed:
        return undirected_catalog(e, fx)
    if n < 3 and any(t.startswith(("sender(", "receiver(", "cycle(")) for t in e["terms"]):
        return unit.nothing("fewer than three nodes: the terms name or need a third")  # these terms name or need a third node
    a = np.array(adjacency_of(n, True, simple_pairs(fx)), dtype=int)
    cov = dyadic_covariates(n)
    if e.get("kind") != "change_sums":
        return [directed_term(t, a, cov, written=e.get("written")) for t in e["terms"]]
    out = []
    for t in e["terms"]:
        if e.get("written") == "ergm" and t.startswith("Symmetrize("):
            out.append([weak_triangle_changes_without_mutual(a)])
            continue
        def count(m, exact=True):
            return directed_term(t, m, cov, written=e.get("written"), exact=exact)      # noqa: B023
        cells = [((i, j),) for i, j in dyads(n, True)]
        out.append(change_sum(count, toggled(a, cells)) or [0.0] * len(count(a, False)))       # 0: a sum over no pair
    return out


def undirected_catalog(e, fx):
    n = fx.n
    if n < 3 and any(t.startswith(("sociality(", "cycle(")) for t in e["terms"]):
        return unit.nothing("fewer than three nodes: the terms name or need a third")  # these terms name or need a third node
    a = np.array(adjacency_of(n, False, simple_pairs(fx)), dtype=int)
    cov = undirected_cov(n)
    if e.get("kind") != "change_sums":
        return [undirected_term(t, a, cov, e.get("written")) for t in e["terms"]]
    out = []
    for t in e["terms"]:
        def count(m, exact=True):
            return undirected_term(t, m, cov, e.get("written"), exact)      # noqa: B023
        cells = [((i, j), (j, i)) for i, j in dyads(n, False)]
        out.append(change_sum(count, toggled(a, cells)) or [0.0] * len(count(a, False)))       # 0: a sum over no pair
    return out


def compute(spec, ospec, fx):
    e = spec["params"]
    fn = e["fn"]
    n, directed = fx.n, fx.directed
    pairs = simple_pairs(fx)
    if fn == "ergm_statistics":
        return statistics(e["terms"], n, directed, adjacency_of(n, directed, pairs))
    if fn == "ergm_change_sums":
        rows = change_rows(e["terms"], n, directed, pairs)
        return [sum(r[k] for r, _ in rows) for k in range(len(e["terms"]))]
    if fn in ("ergm_mple", "ergm_mcmle"):
        names = {t.split(":")[0] for t in e["terms"]}
        if names <= DYAD_INDEPENDENT:
            return logistic_mle(dyad_independent_rows(e["terms"], n, directed, pairs))
        if fn == "ergm_mcmle" and names <= MC_TERMS:
            return mc_mle(e["terms"], n, directed, pairs, e.get("seed", 1))
        if fn == "ergm_mcmle":
            return None
        return logistic_mle(change_rows(e["terms"], n, directed, pairs))
    if fn == "ergm_fit":
        return fit_value(e, n, directed, pairs, fx.name)
    if fn == "ergm_sim_mean":
        names = {t.split(":")[0] for t in e["terms"]}
        if names <= DYAD_INDEPENDENT | {"mutual"}:
            return exact_means_dyad_independent(e["terms"], e["coef"], n, directed)
        if len(dyads(n, directed)) <= MAX_ENUM_DYADS:
            return exact_means_enumerated(e["terms"], e["coef"], n, directed)
        if names <= SIM_TERMS:
            return mc_means(e["terms"], e["coef"], n, directed, pairs, e.get("seed", 1))
        return None
    if fn == "oracle_only":
        return catalog_value(e, fx)
    if fn == "saom_sim_mean":
        if e["effects"] == ["outdegree", "reciprocity"]:
            return saom_simulated(fx, e["beta"], e["rate"], e["seed"])
        if e["effects"] != ["outdegree"]:
            return None
        return saom_density(fx, e["beta"][0], e["rate"])
    return None


def _rows(values):
    return values


def version() -> str:
    return DEFINITION_VERSION


def cell(variant, v, fx):
    name = fx.name
    ospec = v["oracles"].get(ORACLE)
    if ospec is None or not applies(v, fx):
        return None
    if elsewhere(ospec, fx):
        return None
    if name in ospec.get("undefined_on", []):
        return None
    return compute(v, ospec, fx)


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
