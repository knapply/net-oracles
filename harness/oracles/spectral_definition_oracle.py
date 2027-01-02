#!/usr/bin/env python3
"""Golden values for PageRank, Katz centrality, Bonacich power centrality,
hubs and authorities, assortativity, mixing matrices, the E-I index, and
within-group tie shares, computed directly from their definitions.

Nothing here iterates (no power iteration, fixed-point series or Lanczos
method): every walk-based measure is the solution of its defining linear
system or eigenproblem on the dense adjacency matrix, found with numpy
(LU solves and symmetric eigendecomposition). Assortativity, mixing
matrices, the E-I index, and tie shares are counted pair by pair in exact
rational arithmetic.

Undefined values are written as nan. Node attributes come from the
rules manifest/spectral.yaml gives (restated here).

    python3 oracles/spectral_definition_oracle.py
"""

from __future__ import annotations

import math
import sys
from fractions import Fraction
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import DEFINITION_VERSION  # noqa: E402
import unit  # noqa: E402
from eigen_check import leading_pair  # noqa: E402
from spectral_radius import spectral_radius  # noqa: E402
from runner import hits_spectrum  # noqa: E402

ORACLE = "definition"
AREA = "spectral"
MAX_NODES = 80
# HITS takes a dense SVD of each block of A (runner/hits_spectrum.py): about a second at 1,000
# nodes, so the real small networks (up to 200 nodes) are answered too.
HITS_MAX_NODES = 1000
UNDEFINED = math.nan     # written nan (reference format 2, runner/cells.py)


def rule(name, n):
    return {
        "mod3": [v % 3 for v in range(n)],
        "id": list(range(n)),
        "mod3plus1": [v % 3 + 1 for v in range(n)],
        "num7": [7 * v % 11 for v in range(n)],
        "num3": [3 * v % 5 for v in range(n)],
    }[name]


def categories(values):
    """Codes by first appearance."""
    seen = {}
    return [seen.setdefault(v, len(seen)) for v in values], len(seen)


def defined(values):
    return [UNDEFINED if (isinstance(v, float) and math.isnan(v)) else v for v in values]


# ---- Adjacency matrices -------------------------------------------------------

def cancelled(fx, a, weighted, sym, loop=1):
    """Sets to 0 the cells of `a` whose weights cancel as the decimals they are written as (0.3 - 0.1 - 0.2 leaves 2.8e-17 in
    doubles), and returns the rows that add up to 0 so. `loop`: how often an undirected loop counts."""
    if not (weighted and fx.weighted) or min(fx.weights, default=0) >= 0:
        return np.flatnonzero(a.sum(axis=1) == 0)
    cells = {}
    for s, t, w in zip(fx.src, fx.tgt, fx.weights):
        w = Fraction(repr(float(w)))
        for i, j in ((s, t),) if s == t or not sym else ((s, t), (t, s)):
            cells[i, j] = cells.get((i, j), 0) + (loop * w if s == t else w)
    rows = [Fraction(0)] * fx.n
    for (i, j), w in cells.items():
        rows[i] += w
        if not w:
            a[i, j] = 0.0
    return np.array([i for i in range(fx.n) if not rows[i]], dtype=int)


def adjacency(fx, weighted=False, loops="twice", undirected=False, simple=False):
    """A[i, j] = total weight of arcs i -> j. Undirected edges (and, with
    `undirected`, directed arcs) count both ways; an undirected self-loop
    contributes 2, 1, or 0 to the diagonal; a directed loop 1 or 0.
    `simple`: the binary adjacency matrix without its diagonal."""
    n = fx.n
    a = np.zeros((n, n))
    sym = undirected or not fx.directed
    for i, (s, t) in enumerate(zip(fx.src, fx.tgt)):
        w = fx.weights[i] if (weighted and fx.weighted) else 1.0
        if s == t:
            if simple:
                continue
            factor = {"twice": 2.0 if sym else 1.0, "once": 1.0, "ignore": 0.0}[loops]
            a[s, s] += factor * w
        elif simple:
            a[s, t] = 1.0
            if sym:
                a[t, s] = 1.0
        else:
            a[s, t] += w
            if sym:
                a[t, s] += w
    if not simple:
        cancelled(fx, a, weighted, sym)
    return a


SOLVED = 1e-12         # how far, relative to its size, a solution of the PageRank system may be from the exact one


# ---- Walk-based measures ----------------------------------------------------------

def pagerank(fx, e):
    n = fx.n
    a = adjacency(fx, e.get("weighted", False), e.get("loops", "twice"),
                  undirected=not e.get("directed", True))
    d = float(e.get("damping", 0.85))
    p = np.ones(n) if not e.get("personalization") else np.array(
        rule(e["personalization"], n), dtype=float)
    p = p / p.sum()
    out = a.sum(axis=1)
    sym = not (e.get("directed", True) and fx.directed)
    times = {"twice": 2 if sym else 1, "once": 1, "ignore": 0}[e.get("loops", "twice")]
    dangling = np.zeros(n, dtype=bool)          # a node whose weights cancel has no shares of them to hand on
    dangling[cancelled(fx, a, e.get("weighted", False), sym, times)] = True
    jump = p if e.get("dangling", "personalized") == "personalized" else np.ones(n) / n
    # Column-stochastic transition matrix M: M[i, j] = probability of
    # moving from j to i.
    m = np.zeros((n, n))
    for j in range(n):
        if dangling[j]:
            m[:, j] = jump
        else:
            m[:, j] = a[j, :] / out[j]
    x = np.linalg.solve(np.eye(n) - d * m, (1 - d) * p)
    # The columns of M add up to 1, so the solution of (I - d M) x = b is within |r| / (1 - d) of x in the sum of
    # absolute values, r = b - (I - d M) x: a check of the solver, on which bctpy's pagerank_centrality stands too.
    if not np.abs((1 - d) * p + d * (m @ x) - x).sum() <= SOLVED * (1 - d) * np.abs(x).sum():
        raise ArithmeticError("the PageRank system is not solved")
    return list(x / x.sum())


def relative(e, key, a):
    if key in e:
        return float(e[key])
    lam = spectral_radius(a)
    return float(e[key + "_fraction"]) / lam if lam > 0 else float(e[key + "_fraction"])


def katz(fx, e):
    n = fx.n
    mode = e.get("mode", "in")
    a = adjacency(fx, e.get("weighted", False), e.get("loops", "once"),
                  undirected=(mode == "all"))
    alpha = relative(e, "alpha", a)
    b = e.get("beta", 1.0)
    beta = np.array(rule(b, n), dtype=float) if isinstance(b, str) else np.full(n, float(b))
    m = a.T if mode == "in" else a
    x = np.linalg.solve(np.eye(n) - alpha * m, beta)
    if (m >= 0).all() and (beta >= 0).all() and (np.abs(beta + alpha * (m @ x) - x) > 1e-13 * np.abs(x)).any():
        x = walks_summed(alpha * m, beta)
    if (m < 0).any() or (beta < 0).any():       # terms of both signs cancel, and the residual alone does not bound the error
        system = np.eye(n) - alpha * m
        inverse = np.linalg.inv(system)
        if not float(np.abs(np.eye(n) - inverse @ system).sum(axis=1).max()) < 0.5:
            return unit.nothing("the system is singular in double precision")
        x = refined(m, alpha, inverse, x, beta)
    if e.get("normalized", True):
        x = x / np.linalg.norm(x)
    return list(x)


def walks_summed(m, beta):
    """x = beta + m beta + m^2 beta + ..., which solves (I - m) x = beta for m >= 0 of spectral radius below 1. Every term
    is non-negative, so nothing cancels and each element has its own digits, which elimination does not give a small
    element beside large ones: with weights up to 9e5 on a digraph without cycles (108 nodes, seed 20261225000,
    m008_power_law) one of 2.5e-7 beside 1 came out as 3.1e-7."""
    x, term = beta.copy(), beta
    for _ in range(100_000):
        term = m @ term
        if (term <= 2.0 ** -60 * x).all():
            return x
        x = x + term
    raise ArithmeticError("the sum over the walks has not converged")


def refined(a, beta, inverse, y, b):
    """The solution y of (I - beta A) y = b, corrected by the residual in fractions until the correction no longer
    shrinks: right to the last digits of a double, where the solver alone loses what the condition of the matrix takes, by
    the processor's kernels (2.5 times the entry's tolerance on a drawn network of 98 nodes)."""
    n, beta = len(b), Fraction(float(beta))
    ties = [[(int(j), beta * Fraction(float(a[i, j]))) for j in np.flatnonzero(a[i])] for i in range(n)]
    last = math.inf
    for _ in range(20):
        z = [Fraction(float(x)) for x in y]
        left = np.array([float(Fraction(float(b[i])) - z[i] + sum((w * z[j] for j, w in ties[i]), Fraction(0))) for i in range(n)])
        step = inverse @ left
        size = float(np.abs(step).max())
        if not size < last:
            break
        y, last = y + step, size
    return y


def bonacich(fx, e):
    n = fx.n
    mode = e.get("mode", "out")
    a = adjacency(fx, e.get("weighted", False), e.get("loops", "ignore"),
                  undirected=(mode == "all"), simple=e.get("simple", False))
    if mode == "in":
        a = a.T
    beta = relative(e, "exponent", a)
    b = a @ np.ones(n)
    if not b.any():
        return [float("nan")] * n
    system = np.eye(n) - beta * a
    if np.linalg.cond(system) > 1e12:
        return unit.nothing("the system is singular in double precision")
    y = np.linalg.solve(system, b)
    # y is within |W r| / (1 - |I - W S|) of the solution of S y = b, W any matrix near the inverse of S and
    # r = b - S y (largest row sums and elements): a check of the solver, on which R's solve() stands too.
    inverse = np.linalg.inv(system)
    slack = 1.0 - float(np.abs(np.eye(n) - inverse @ system).sum(axis=1).max())
    if not (slack > 0.5 and np.abs(inverse @ (b - system @ y)).max() <= 1e-9 * slack * np.abs(y).max()):
        return unit.nothing("the system is singular in double precision")
    y = refined(a, beta, inverse, y, b)
    if e.get("rescale", False):
        return list(y / y.sum())
    return list(y * math.sqrt(n / float(y @ y)))


def hits(fx, e):
    """Hubs or authorities from the leading block of A (runner/hits_spectrum.py): the singular
    vectors of the one block that reaches sigma_1, zero elsewhere; no answer where sigma_1 is not
    simple (classify: not_unique or unresolved), NaN without edges."""
    n = fx.n
    w = fx.weights if e.get("weighted", False) else None
    sp = hits_spectrum.classify(hits_spectrum.hits_matrix(n, fx.directed, list(zip(fx.src, fx.tgt)),
                                                          e.get("loops", "twice"), w))
    if sp.cls == "no_edges":
        return [float("nan")] * n
    if sp.cls != "unique":
        return unit.nothing("the largest singular value is repeated: no one vector")
    x = leading_pair(fx, sp, e.get("loops", "twice"), w)
    if x is None:
        return unit.nothing("the leading singular vector is not determined in double precision")
    x = x[e["which"]]
    scale = e.get("scale", "max")
    x = x / (x.max() if scale == "max" else x.sum() if scale == "sum" else np.linalg.norm(x))
    return list(x)


# ---- Assortativity in exact arithmetic --------------------------------------------

def arcs(fx, directed, loops):
    """(source, target) for every arc: undirected edges (or, ignoring
    direction, directed arcs) both ways; an undirected loop 2, 1, or 0
    times; a directed loop once."""
    sym = not (fx.directed and directed)
    out = []
    for s, t in zip(fx.src, fx.tgt):
        if s == t:
            copies = {"twice": 2, "once": 1, "ignore": 0}[loops] if sym else 1
            out += [(s, s)] * copies
        elif sym:
            out += [(s, t), (t, s)]
        else:
            out.append((s, t))
    return out


def degrees(fx, weighted):
    """Out-, in-, and total degree (or strength); an undirected loop adds 2."""
    n = fx.n
    out, inc = [Fraction(0)] * n, [Fraction(0)] * n
    for i, (s, t) in enumerate(zip(fx.src, fx.tgt)):
        w = Fraction(repr(fx.weights[i])) if weighted else Fraction(1)
        out[s] += w
        inc[t] += w
        if not fx.directed:
            out[t] += w
            inc[s] += w
    total = [o + i for o, i in zip(out, inc)] if fx.directed else out
    return out, inc, total


def pearson(pairs, normalized=True):
    m = len(pairs)
    if m == 0:
        return float("nan")
    mx = sum(x for x, _ in pairs) / m
    my = sum(y for _, y in pairs) / m
    cxy = sum((x - mx) * (y - my) for x, y in pairs)
    if not normalized:
        return float(cxy / m)
    cxx = sum((x - mx) ** 2 for x, _ in pairs)
    cyy = sum((y - my) ** 2 for _, y in pairs)
    if cxx == 0 or cyy == 0:
        return float("nan")
    return float(cxy) / math.sqrt(float(cxx) * float(cyy))


def assortativity(fx, e):
    fn = e["fn"]
    directed, loops = e.get("directed", True), e.get("loops", "twice")
    normalized = e.get("normalized", True)
    a = arcs(fx, directed, loops)
    if fn == "assortativity_nominal":
        types = rule(e["types"], fx.n)
        m = len(a)
        if m == 0:
            return float("nan")
        cats = sorted(set(types))
        trace = Fraction(sum(1 for s, t in a if types[s] == types[t]), m)
        ab = sum(Fraction(sum(1 for s, _ in a if types[s] == c), m)
                 * Fraction(sum(1 for _, t in a if types[t] == c), m) for c in cats)
        if not normalized:
            return float(trace - ab)
        return float((trace - ab) / (1 - ab)) if ab != 1 else float("nan")
    if fn == "assortativity_values":
        x = [Fraction(v) for v in rule(e["values"], fx.n)]
        y = [Fraction(v) for v in rule(e["values_in"], fx.n)] if e.get("values_in") else x
        return pearson([(x[s], y[t]) for s, t in a], normalized)
    out, inc, total = degrees(fx, e.get("weighted", False))
    if fx.directed and directed:
        return pearson([(out[s], inc[t]) for s, t in a], normalized)
    return pearson([(total[s], total[t]) for s, t in a], normalized)


# ---- Mixing matrices, E-I, shares -------------------------------------------------

def mixing(fx, e):
    """Counted the way homophily documents its mixing matrices."""
    d1, k1 = categories(rule(e["dim1"], fx.n))
    same = "dim2" not in e
    d2, k2 = (d1, k1) if same else categories(rule(e["dim2"], fx.n))
    direction = e.get("direction", "all")
    m = [[0] * k2 for _ in range(k1)]
    pairs = []
    for s, t in zip(fx.src, fx.tgt):
        if not fx.directed:
            pairs += [(s, t), (t, s)]
        elif not same and direction == "all":
            pairs += [(s, t), (t, s)]
        elif not same and direction == "in":
            pairs.append((t, s))
        else:
            pairs.append((s, t))
    for a, b in pairs:
        m[d1[a]][d2[b]] += 1
    if not fx.directed and same:
        m = [[(m[i][j] + m[j][i]) if j > i else (m[i][i] if i == j else 0)
              for j in range(k1)] for i in range(k1)]
    if fx.directed and direction == "in":
        m = [list(col) for col in zip(*m)] if m else []
    return [tuple(float(x) for x in row) for row in m]


def ei(fx, e):
    groups = rule(e["groups"], fx.n)
    scope = e.get("scope", "global")
    direction = e.get("direction", "all")
    counting = e.get("counting", "standard")
    directed = fx.directed
    sent = not directed or direction != "in"
    received = not directed or direction != "out"
    edges = list(zip(fx.src, fx.tgt))

    def idx(i, ex):
        return float("nan") if i + ex == 0 else (ex - i) / (ex + i)

    if scope == "global":
        i = sum(1 for s, t in edges if groups[s] == groups[t])
        return [idx(i, len(edges) - i)]
    labels = sorted(set(groups))
    if scope == "group" and counting == "homophily":
        rows = mixing(fx, {"dim1": e["groups"], "direction": direction})
        return [idx(rows[c][c], sum(rows[c][c + 1:])) for c in range(len(rows))]
    if scope == "group":
        out = []
        for c in labels:
            i = sum(1 for s, t in edges if groups[s] == c and groups[t] == c)
            ex = sum(1 for s, t in edges if groups[s] != groups[t]
                     and ((sent and groups[s] == c) or (received and groups[t] == c)))
            out.append(idx(i, ex))
        return out
    out = []
    for v in range(fx.n):
        i = ex = 0
        for s, t in edges:
            if s == t == v:
                same_side = sent and received and counting == "homophily"
                i += 2 if same_side else 1
                continue
            if (sent and s == v) or (received and t == v):
                other = t if s == v else s
                if groups[other] == groups[v]:
                    i += 1
                else:
                    ex += 1
        out.append(idx(i, ex))
    return out


def shares(fx, e):
    groups = rule(e["groups"], fx.n)
    direction = e.get("direction", "all")
    sent = not fx.directed or direction != "in"
    received = not fx.directed or direction != "out"
    out = []
    for c in sorted(set(groups)):
        size = sum(1 for g in groups if g == c)
        internal = external = 0
        for s, t in zip(fx.src, fx.tgt):
            if s == t:
                continue
            for member, other, counts in ((s, t, sent), (t, s, received)):
                if counts and groups[member] == c:
                    if groups[other] == c:
                        internal += 1
                    else:
                        external += 1
        total = internal + external
        observed = internal / total if total else math.nan
        expected = (size - 1) / (fx.n - 1) if fx.n >= 2 else math.nan
        out.append((float(size), float(internal), float(external), observed, expected))
    return out


def compute(fx, e):
    fn = e["fn"]
    if fn == "pagerank":
        return pagerank(fx, e)
    if fn == "katz":
        return katz(fx, e)
    if fn == "bonacich":
        return bonacich(fx, e)
    if fn == "hits":
        return hits(fx, e)
    if fn.startswith("assortativity"):
        return [assortativity(fx, e)]
    if fn == "mixing_matrix":
        return mixing(fx, e)
    if fn == "ei_index":
        return ei(fx, e)
    if fn == "group_shares":
        return shares(fx, e)
    return None


def _rows(values):
    return values


def version() -> str:
    return DEFINITION_VERSION


# Counting measures (one pass over the edges per group), and the assortativity coefficients and
# the dense solves of Bonacich power, Katz and PageRank (polynomial in n): no size cap.
UNCAPPED = {"mixing_matrix", "ei_index", "group_shares", "assortativity_values",
            "assortativity_degree", "assortativity_nominal", "bonacich", "katz", "pagerank"}


def cell(variant, v, fx):
    cap = HITS_MAX_NODES if v["params"]["fn"] == "hits" else MAX_NODES
    if fx.n == 0:
        raise unit.Declined("no nodes")
    if v["params"]["fn"] not in UNCAPPED:
        unit.within(fx.n, cap)
    values = compute(fx, v["params"])
    if values is None:
        raise unit.Declined({"bonacich": "the system I - beta A is singular within rounding",
                             "hits": "the largest singular value is repeated: hubs and authorities are not unique",
                             }.get(v["params"]["fn"], "no unique value"))
    return defined(values)


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
