#!/usr/bin/env python3
"""Definition oracle for the ERGM and SAOM kernels. Shares no code with the
candidate:

- statistics by direct counting over node pairs and triples;
- change statistics as g(x with the tie) - g(x without it), each side
  counted from scratch (small fixtures);
- MPLE and dyad-independent MLE by logistic regression (Newton's method
  on the dense design of every dyad);
- simulated means as exact expectations: closed form per dyad for
  dyad-independent models, else a sum over every graph on the fixture's
  nodes (at most 20 dyads, vectorized over all 2^D graphs);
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
- `ergm_mcmle` and `ergm_fit` (method mcmle) with dyad-dependent terms
  (edges, mutual, gwesp with a fixed decay, nodematch): Monte Carlo maximum
  likelihood of its own, a Metropolis chain on single-dyad toggles with
  incremental change statistics and Geyer-Thompson importance-sampling
  Newton steps from the MPLE (`mcmle`, MCMLE_SCHEDULE);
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

import json
import math
import re
import sys
from itertools import combinations
from pathlib import Path

import numpy as np
from scipy.linalg import expm

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import DEFINITION_VERSION, FIXTURES, applies  # noqa: E402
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


def logistic_mle(rows, iters=200):
    x = np.array([r for r, _ in rows], dtype=float)
    y = np.array([t for _, t in rows], dtype=float)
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
    summed out (Newton's method with step halving):
    l(b) = log Z_consistent(b) - log Z(b)."""
    s, ns = tally(terms, n, directed)
    sc, nc = consistent_tally(terms, n, directed, pairs, missing)
    # With missing dyads, start at the complete-data estimate; where the
    # Newton direction does not ascend (the observed-data information is
    # not positive definite there), step along the gradient.
    b = np.array(exact_mle_enumerated(terms, n, directed, pairs)) if missing else \
        np.zeros(s.shape[1])

    def loglik(b):
        return log_partition(sc, nc, b)[0] - log_partition(s, ns, b)[0]
    for _ in range(500):
        _, w = log_partition(s, ns, b)
        _, wc = log_partition(sc, nc, b)
        m, mc = w @ s, wc @ sc
        cov = (s - m).T @ ((s - m) * w[:, None])
        covc = (sc - mc).T @ ((sc - mc) * wc[:, None])
        grad = mc - m
        try:
            step = np.linalg.solve(cov - covc, grad)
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
    return [float(v) for v in b]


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
    log-likelihood."""
    units = []
    for i in range(n):
        for j in range(i + 1, n):
            stats, states = pair_states(terms, n, directed, pairs, i, j)
            seen = {(a, b) for a, b in ((i, j), (j, i)) if (a, b) in pairs}
            units.append((np.array(stats), states.index(seen)))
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
        if not e.get("loglik"):
            return b
        return b + [ll, -2 * units * math.log(2.0)]
    if names <= DYAD_INDEPENDENT:
        rows = dyad_independent_rows(terms, n, directed, pairs)
    elif e["method"] == "mple":
        rows = change_rows(terms, n, directed, pairs)
    elif e["method"] == "mcmle" and not e.get("loglik"):
        return mcmle(terms, n, directed, pairs, e["seed"])
    else:
        return None
    b = logistic_mle(rows)
    if not e.get("loglik"):
        return b
    nobs = len(rows)
    return b + [logistic_loglik(rows, b), -nobs * math.log(2.0)]


# ---- Monte Carlo maximum likelihood (edges, mutual, gwesp with a fixed decay, nodematch) ----------
#
# The MLE of a dyad-dependent model has no closed form and, beyond the small subgraphs above, no
# enumeration; it is found as ergm finds it in principle (Geyer and Thompson 1992; Hunter and
# Handcock 2006), with code of its own: a Metropolis chain that toggles one dyad drawn uniformly
# at a time, with each term's change statistic kept up to date incrementally (the shared-partner
# counts of every ordered pair), samples of the sufficient statistics g at theta_t, and the next
# theta maximizing the importance-sampled log-likelihood ratio
#     (theta - theta_t) . (g_obs - g_s) - log mean_s exp((theta - theta_t) . (g_s - g_obs))
# by Newton's method. MCMLE_SCHEDULE gives the samples of each round (one sample every D toggles,
# D the number of dyads, after a burn-in of 20 D from the observed graph); the last two rounds are
# long, so the estimate's Monte Carlo error (batch means) is about 0.002 on florentine and karate,
# a tenth of the entries' tolerances. numpy's PCG64 with the entry's seed: the run repeats.

MCMLE_SCHEDULE = (2000, 5000, 10000, 20000, 100000, 100000)
MCMLE_TERMS = {"edges", "mutual", "gwesp", "nodematch"}
_MCMLE_CACHE: dict = {}


def _mcmle_chain(n, directed, pairs, terms, theta, burnin, interval, samples, rng):
    """`samples` vectors of the sufficient statistics from the Metropolis chain at theta, started
    from the observed graph."""
    names = [t.split(":")[0] for t in terms]
    decay = next((float(t.split(":")[1]) for t in terms if t.startswith("gwesp:")), 0.0)
    match = next((rule(t.split(":")[1], n) for t in terms if t.startswith("nodematch:")), None)
    r = 1.0 - math.exp(-decay)
    ea = math.exp(decay)
    c1 = ea * (1.0 - r)
    rp = [r ** k for k in range(n + 1)]
    out_ = [set() for _ in range(n)]
    in_ = [set() for _ in range(n)]
    for i, j in pairs:
        out_[i].add(j)
        in_[j].add(i)
        if not directed:
            out_[j].add(i)
            in_[i].add(j)
    # sp[i][j]: shared partners of the pair, k with i -> k -> j (undirected: common neighbours)
    sp = [[len(out_[i] & in_[j]) if i != j else 0 for j in range(n)] for i in range(n)]
    arcs = [(i, j) for i in range(n) for j in out_[i] if directed or i < j]
    stat = {"edges": float(len(arcs)),
            "mutual": float(sum(1 for i, j in arcs if i < j and i in out_[j])),
            "gwesp": ea * sum(1.0 - rp[sp[i][j]] for i, j in arcs),
            "nodematch": float(sum(1 for i, j in arcs if match is not None and match[i] == match[j]))}
    g = [stat[nm] for nm in names]
    pos = {nm: names.index(nm) for nm in names}
    te = theta[pos["edges"]] if "edges" in pos else 0.0
    tm = theta[pos["mutual"]] if "mutual" in pos else 0.0
    tg = theta[pos["gwesp"]] if "gwesp" in pos else 0.0
    tn = theta[pos["nodematch"]] if "nodematch" in pos else 0.0
    e = stat["edges"]
    mu = stat["mutual"]
    gw = stat["gwesp"]
    nm_ = stat["nodematch"]
    res = np.empty((samples, len(names)))
    total = burnin + interval * samples
    done = 0
    k = 0
    exp = math.exp
    while done < total:
        m = min(1 << 16, total - done)
        ii = rng.integers(0, n, size=m).tolist()
        jj = rng.integers(0, n - 1, size=m).tolist()
        uu = rng.random(m).tolist()
        for i, j, u in zip(ii, jj, uu):
            if j >= i:
                j += 1
            oi, ij_ = out_[i], in_[j]
            spi = sp[i]
            present = j in oi
            if directed:
                # pairs whose shared partners the tie i -> j changes: i -> l with j -> l (l in
                # out(i) & out(j)) and l -> j with l -> i (l in in(i) & in(j))
                a1 = oi & out_[j]
                a2 = in_[i] & ij_
                if present:
                    d = ea * (1.0 - rp[spi[j]]) + c1 * (sum(rp[spi[l] - 1] for l in a1)
                                                       + sum(rp[sp[l][j] - 1] for l in a2))
                else:
                    d = ea * (1.0 - rp[spi[j]]) + c1 * (sum(rp[spi[l]] for l in a1)
                                                       + sum(rp[sp[l][j]] for l in a2))
                dm = 1.0 if i in out_[j] else 0.0
            else:
                common = oi & out_[j]
                spj = sp[j]
                if present:
                    d = ea * (1.0 - rp[spi[j]]) + c1 * sum(rp[spi[l] - 1] + rp[spj[l] - 1] for l in common)
                else:
                    d = ea * (1.0 - rp[spi[j]]) + c1 * sum(rp[spi[l]] + rp[spj[l]] for l in common)
                dm = 0.0
            dn = 1.0 if match is not None and match[i] == match[j] else 0.0
            sign = -1.0 if present else 1.0
            a = sign * (te + tm * dm + tg * d + tn * dn)
            if a >= 0.0 or u < exp(a):
                step = -1 if present else 1
                if directed:
                    if not present:
                        oi.add(j)
                        ij_.add(i)
                    else:
                        oi.discard(j)
                        ij_.discard(i)
                    for l in out_[j]:        # i -> j -> l
                        if l != i:
                            spi[l] += step
                    for l in in_[i]:         # l -> i -> j
                        if l != j:
                            sp[l][j] += step
                else:
                    oj = out_[j]
                    if not present:
                        oi.add(j)
                        oj.add(i)
                        in_[j].add(i)
                        in_[i].add(j)
                    else:
                        oi.discard(j)
                        oj.discard(i)
                        in_[j].discard(i)
                        in_[i].discard(j)
                    for l in oj:
                        if l != i:
                            spi[l] += step
                            sp[l][i] += step
                    for l in oi:
                        if l != j:
                            sp[j][l] += step
                            sp[l][j] += step
                e += sign
                mu += sign * dm
                gw += sign * d
                nm_ += sign * dn
            done += 1
            if done > burnin and (done - burnin) % interval == 0:
                cur = {"edges": e, "mutual": mu, "gwesp": gw, "nodematch": nm_}
                res[k] = [cur[x] for x in names]
                k += 1
    return np.array(g), res


def _is_newton(theta0, g, obs):
    th = np.array(theta0, float)
    for _ in range(200):
        x = (g - obs) @ (th - theta0)
        w = np.exp(x - x.max())
        w /= w.sum()
        mean = w @ g
        cov = (g - mean).T @ ((g - mean) * w[:, None])
        step = np.linalg.solve(cov, obs - mean)
        th = th + step
        if np.max(np.abs(step)) < 1e-12 * (1 + np.max(np.abs(th))):
            break
    return th


def mcmle(terms, n, directed, pairs, seed):
    """Monte Carlo MLE (above), started from the MPLE; written to 12 significant digits, as the
    ergm side writes its Monte Carlo fits."""
    if {t.split(":")[0] for t in terms} - MCMLE_TERMS:
        raise ValueError(f"mcmle: terms {terms}")
    key = (tuple(terms), n, directed, tuple(sorted(pairs)), seed)
    if key not in _MCMLE_CACHE:
        theta = np.array(logistic_mle(change_rows(terms, n, directed, pairs)))
        rng = np.random.default_rng(seed)
        nd = n * (n - 1) // (1 if directed else 2)
        for samples in MCMLE_SCHEDULE:
            obs, g = _mcmle_chain(n, directed, pairs, terms, theta, 20 * nd, nd, samples, rng)
            theta = _is_newton(theta, g, obs)
        _MCMLE_CACHE[key] = [float(f"{v:.12g}") for v in theta]
    return list(_MCMLE_CACHE[key])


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


def directed_term(term, a, cov, census=None):
    """The statistics of one ergm term (the manifest's spelling) on the 0/1
    matrix `a` of a directed graph without loops."""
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
        p = b @ b
        return float((p * b).sum()), float(np.trace(p @ b) / 3)   # transitive, cyclic

    def tri_census():
        c = {t: 0 for t in TRIAD_TYPES}
        for i in range(n):
            for j in range(i + 1, n):
                for k in range(j + 1, n):
                    c[triad_type(a, i, j, k)] += 1
        return c

    if term in ("edges", 'Label(~edges, "x")'):
        return [len(ei)]
    if name == "density":
        return [len(ei) / (n * (n - 1))]
    if name == "meandeg":
        return [len(ei) / n]                       # mean out-degree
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
        return [float((d.astype(float) ** 1.5).sum())]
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
        return [float(gw_weights(float(args.split(",")[0]), d).sum())]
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
        return [float(directed_cycles(a, k)) for k in term_numbers(args)]
    if name in ("triangle", "ttriple", "ctriple", "transitive"):
        tt, ct = triples(a * same if same is not None else a)
        return [{"triangle": tt + ct, "ttriple": tt, "ctriple": ct, "transitive": tt}[name]]
    if name == "intransitive":                     # two-paths i -> j -> k without i -> k
        return [float((ind * outd).sum() - 2 * n_mutual - triples(a)[0])]
    if name in ("simmelian", "nearsimmelian", "balance", "triadcensus"):
        c = census if census is not None else tri_census()
        if name == "triadcensus":
            return [c[TRIAD_TYPES[k]] for k in term_numbers(args)]
        sel = {"simmelian": ["300"], "nearsimmelian": ["210"], "balance": ["102", "300"]}[name]
        return [sum(c[t] for t in sel)]
    if name == "simmelianties":                    # ties (each direction) in a 300 triad
        return [int((mut * ((mut @ mut) > 0)).sum())]
    if name == "transitiveties":                   # i -> j with some i -> k -> j
        b = a * same if same is not None else a
        return [int((b * ((b @ b) > 0)).sum())]
    if name == "cyclicalties":                     # i -> j with some j -> k -> i
        return [int((a * ((a.T @ a.T) > 0)).sum())]
    if name == "localtriangle":
        tt, ct = triples(a * cov[args.strip()])
        return [tt + ct]
    if name in ("esp", "dsp", "nsp", "gwesp", "gwdsp", "gwnsp"):
        # Shared partners of the ordered pair (i, j): OTP i -> k -> j,
        # ITP j -> k -> i, ISP k -> i and k -> j.
        typ = "ITP" if "ITP" in args else ("ISP" if "ISP" in args else "OTP")
        s = {"OTP": a @ a, "ITP": (a @ a).T, "ISP": a.T @ a}[typ]
        off = ~np.eye(n, dtype=bool)
        sp, on = s[off], a[off] == 1
        base = name.removeprefix("gw")
        sel = on if base == "esp" else (~on if base == "nsp" else np.ones_like(on))
        if name.startswith("gw"):
            return [float(gw_weights(float(args.split(",")[0]), sp[sel]).sum())]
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
        # Per node: the range of the attribute over its in-neighbours plus
        # that over its out-neighbours (nodecovrange), or the number of
        # distinct levels among all its neighbours (nodefactordistinct).
        sides = {"i": (a.T,), "o": (a,), "c": (a.T, a), "f": (((a + a.T) > 0) * 1,)}[name[4]]
        total = 0.0
        for nb in sides:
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
        return [float(np.trace(u @ u @ u) / 6)]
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


def undirected_term(term, a, cov):
    """The statistics of one ergm term (the manifest's spelling) on the
    symmetric 0/1 matrix `a` of an undirected graph without loops."""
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
        return [m_edges / (n * (n - 1) / 2)]
    if name == "meandeg":
        return [2 * m_edges / n]
    if name == "isolates":
        return [int((d == 0).sum())]
    if name == "degree":
        ks = term_numbers(args.split("by")[0])
        if "by" in args:
            return [int(((d == k) & (attr == lv)).sum()) for k in ks for lv in levels(attr)]
        return [int((d == k).sum()) for k in ks]
    if name == "degree1.5":
        return [float((d.astype(float) ** 1.5).sum())]
    if name == "degrange":
        ks = term_numbers(args)
        lo, hi = ks[0], (ks[1] if len(ks) > 1 else math.inf)
        return [int(((d >= lo) & (d < hi)).sum())]
    if name == "degcor":
        x = np.concatenate([d[ei], d[ej]]).astype(float)
        y = np.concatenate([d[ej], d[ei]]).astype(float)
        if len(x) == 0:
            return [math.nan]
        sx, sy = x.std(), y.std()
        return [float(((x - x.mean()) * (y - y.mean())).mean() / (sx * sy)) if sx * sy else math.nan]
    if name == "degcrossprod":
        return [float((d[ei] * d[ej]).sum() / (2 * m_edges)) if m_edges else math.nan]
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
        return [float((lam ** 2 * ((1 - 1 / lam) ** d - 1 + d / lam)).sum())]
    if name == "gwdegree":
        return [float(gw_weights(float(args.split(",")[0]), d).sum())]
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
            return float(100 * t / (tp - 2 * t)) if tp else 0.0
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
            return [float(gw_weights(float(args.split(",")[0]), sp[sel]).sum())]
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


def bipartite_term(term, b, o1, o2):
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
        return [float(b.sum()) / (n1 * n2)]
    if name == "meandeg":
        return [2.0 * b.sum() / (n1 + n2)]
    if name == "isolates":
        return [int((d1 == 0).sum() + (d2 == 0).sum())]
    if name == "isolatededges":
        r, c = np.nonzero(b)
        return [int(((d1[r] == 1) & (d2[c] == 1)).sum())]
    if name == "coincidence":                 # shared partners of each pair of second-mode nodes
        s = b.T @ b
        return [int(s[x, y]) for x, y in combinations(range(n2), 2)]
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
        return [float(gw_weights(decay, d if rest == "degree" else sp).sum())]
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
        return None
    o1 = [v for v in range(fx.n) if types[v] == 0]
    o2 = [v for v in range(fx.n) if types[v] == 1]
    p1, p2 = {v: k for k, v in enumerate(o1)}, {v: k for k, v in enumerate(o2)}
    b = np.zeros((len(o1), len(o2)), dtype=int)
    for s, t in zip(fx.src, fx.tgt):
        if types[s] == 1:
            s, t = t, s
        b[p1[s], p2[t]] = 1
    if e.get("kind") != "change_sums":
        return [bipartite_term(t, b, o1, o2) for t in e["terms"]]
    out = []
    for t in e["terms"]:
        total = None
        for i in range(len(o1)):
            for j in range(len(o2)):
                hi, lo = b.copy(), b.copy()
                hi[i, j], lo[i, j] = 1, 0
                d = (np.array(bipartite_term(t, hi, o1, o2), float)
                     - np.array(bipartite_term(t, lo, o1, o2), float))
                total = d if total is None else total + d
        out.append(list(total))
    return out


def catalog_value(e, fx):
    """Every term of the list on the fixture: g(x) (kind stats), or the sum
    over ordered pairs of g(x with the tie) - g(x without it) (change_sums)."""
    if e.get("mode") == "bipartite":
        return bipartite_value(e, fx)
    n = fx.n
    if not fx.directed:
        return undirected_catalog(e, fx)
    if n < 3:
        return None
    a = np.array(adjacency_of(n, True, simple_pairs(fx)), dtype=int)
    cov = dyadic_covariates(n)
    if e.get("kind") != "change_sums":
        return [directed_term(t, a, cov) for t in e["terms"]]
    out = []
    for t in e["terms"]:
        total = None
        for i, j in dyads(n, True):
            hi, lo = a.copy(), a.copy()
            hi[i, j], lo[i, j] = 1, 0
            d = np.array(directed_term(t, hi, cov), float) - np.array(directed_term(t, lo, cov), float)
            total = d if total is None else total + d
        out.append(list(total))
    return out


def undirected_catalog(e, fx):
    n = fx.n
    a = np.array(adjacency_of(n, False, simple_pairs(fx)), dtype=int)
    cov = undirected_cov(n)
    if e.get("kind") != "change_sums":
        return [undirected_term(t, a, cov) for t in e["terms"]]
    out = []
    for t in e["terms"]:
        total = None
        for i, j in dyads(n, False):
            hi, lo = a.copy(), a.copy()
            hi[i, j] = hi[j, i] = 1
            lo[i, j] = lo[j, i] = 0
            d = (np.array(undirected_term(t, hi, cov), float)
                 - np.array(undirected_term(t, lo, cov), float))
            total = d if total is None else total + d
        out.append(list(total))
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
    if fn == "ergm_mcmle" and not {t.split(":")[0] for t in e["terms"]} <= DYAD_INDEPENDENT:
        return mcmle(e["terms"], n, directed, pairs, e["seed"])
    if fn in ("ergm_mple", "ergm_mcmle"):
        names = {t.split(":")[0] for t in e["terms"]}
        if names <= DYAD_INDEPENDENT:
            rows = dyad_independent_rows(e["terms"], n, directed, pairs)
        else:
            rows = change_rows(e["terms"], n, directed, pairs)
        return logistic_mle(rows)
    if fn == "ergm_fit":
        return fit_value(e, n, directed, pairs, fx.name)
    if fn == "ergm_sim_mean":
        names = {t.split(":")[0] for t in e["terms"]}
        if names <= DYAD_INDEPENDENT | {"mutual"}:
            return exact_means_dyad_independent(e["terms"], e["coef"], n, directed)
        if len(dyads(n, directed)) <= MAX_ENUM_DYADS:
            return exact_means_enumerated(e["terms"], e["coef"], n, directed)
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
    if "only_on" in ospec and name not in ospec["only_on"]:
        return None
    if name in ospec.get("undefined_on", []):
        return None
    return compute(v, ospec, fx)


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
