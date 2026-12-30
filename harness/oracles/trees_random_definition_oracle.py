# oracle-entries: definition
"""Golden values for the random spanning tree sampler
(manifest/trees_random.yaml): the exact distribution of a
random spanning tree, with probability proportional to the product of edge
weights (conductances; 1 for the unweighted reading).

  rst_valid        [1, 1]: the runner checks the answered trees and holds them to
                   the law (runner/objects.py spanning_trees_valid, runner/tree_law.py)
  rst_edge_freq    P(e in T) = w_e b_e' L+ b_e, with L the weighted Laplacian
                   and L+ its pseudo-inverse (Kirchhoff: the effective
                   resistance of the edge times its conductance); parallel
                   edges add to L and are separate edges, loops never occur
  rst_pair_freq    P(e, f in T) = Y_ee Y_ff - Y_ef^2 for the transfer
                   current Y_ef = sqrt(w_e w_f) b_e' L+ b_f (Burton and
                   Pemantle 1993: the spanning tree is a determinantal
                   process)
  rst_chi_square   [1e-4]: the p-value of Pearson's goodness-of-fit test of
                   the drawn trees against the enumerated distribution
                   (computed in the binding with the enumeration below)
                   must be at least 1e-4, on networks with at most 3000
                   trees

    python3 oracles/trees_random_definition_oracle.py
"""

from __future__ import annotations

import copy
import itertools
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import DEFINITION_VERSION, NA  # noqa: E402
import laplacian  # noqa: E402
import unit  # noqa: E402

ORACLE = "definition"
AREA = "trees_random"
MAX_TREES = 3000


def weights(fx, weighted):
    return list(fx.weights) if weighted and fx.weights is not None else [1.0] * len(fx.src)


def connected(fx):
    parent = list(range(fx.n))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for a, b in zip(fx.src, fx.tgt):
        parent[find(a)] = find(b)
    return len({find(v) for v in range(fx.n)}) == 1


def usable(fx):
    return fx.n >= 2 and not fx.directed and connected(fx)


def transfer_current(fx, w, first=None):
    """Y[e][f] = sqrt(w_e w_f) b_e' L+ b_f over the edges, or over the `first` ones (zero rows for loops), and its
    diagonal, w_e times the resistance distance of e's ends, over all of them."""
    c = np.zeros((fx.n, fx.n))
    for a, b, x in zip(fx.src, fx.tgt, w):
        if a != b:
            c[a, b] += x
            c[b, a] += x
    lp = laplacian.pinv(c)
    ends = list(zip(fx.src, fx.tgt))
    with laplacian.precision(c):
        rows = [lp[s] - lp[t] for s, t in ends]
        diag = [float(rows[e][s] - rows[e][t]) * w[e] for e, (s, t) in enumerate(ends)]
        k = len(ends) if first is None else min(first, len(ends))
        y = np.array([[float(rows[e][s] - rows[e][t]) * math.sqrt(w[e] * w[f]) for f, (s, t) in enumerate(ends[:k])]
                      for e in range(k)], dtype=float).reshape(k, k)
    return y, diag


def edge_probabilities(fx, weighted):
    return transfer_current(fx, weights(fx, weighted), 0)[1]


def pair_probabilities(fx, weighted):
    y, _ = transfer_current(fx, weights(fx, weighted), 8)
    first = len(y)
    return [float(y[i, i] * y[j, j] - y[i, j] ** 2)
            for i in range(first) for j in range(i + 1, first)]


def tree_count(fx):
    """Kirchhoff's determinant in whole numbers (Bareiss 1968: every division leaves no rest)."""
    n = fx.n
    lap = [[0] * n for _ in range(n)]
    for a, b in zip(fx.src, fx.tgt):
        if a != b:
            lap[a][a] += 1
            lap[b][b] += 1
            lap[a][b] -= 1
            lap[b][a] -= 1
    m, last = [row[1:] for row in lap[1:]], 1          # its leading minors are positive in a connected network: no pivot is 0
    for k in range(len(m) - 1):
        for i in range(k + 1, len(m)):
            for j in range(k + 1, len(m)):
                m[i][j] = (m[i][j] * m[k][k] - m[i][k] * m[k][j]) // last
        last = m[k][k]
    return m[-1][-1]


def enumerable(fx):
    return usable(fx) and len(fx.src) <= 22 and 2 <= tree_count(fx) <= MAX_TREES


def tree_probabilities(fx, weighted=False):
    """Every spanning tree (a sorted tuple of edge positions) with its
    probability, by testing each subset of n - 1 edges."""
    w = weights(fx, weighted)
    out = {}
    for subset in itertools.combinations(range(len(fx.src)), fx.n - 1):
        parent = list(range(fx.n))

        def find(x):
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x
        ok = True
        for e in subset:
            a, b = find(fx.src[e]), find(fx.tgt[e])
            if a == b:
                ok = False
                break
            parent[a] = b
        if ok:
            out[subset] = float(np.prod([w[e] for e in subset]))
    total = sum(out.values())
    return {t: p / total for t, p in out.items()}


def cut_by_zeros(fx):
    """The edges of weight 0 are needed to join the network: every spanning tree has weight 0, and
    the weights define no distribution over the trees (0 / 0)."""
    kept = copy.copy(fx)
    ends = [(a, b) for a, b, w in zip(fx.src, fx.tgt, fx.weights) if w != 0]
    kept.src, kept.tgt = [a for a, _ in ends], [b for _, b in ends]
    return not connected(kept)


def negative(fx):
    """Some edge between two nodes has a negative weight."""
    return any(w < 0 for a, b, w in zip(fx.src, fx.tgt, fx.weights) if a != b)


def compute(fx, spec):
    fn, weighted = "rst_" + spec["stat"], spec.get("weighted", False)
    if fx.n == 0:
        return []
    if not connected(fx):
        if fn == "rst_valid":
            return [NA, NA]
        raise unit.Refused("a disconnected network has no spanning tree")
    if fn == "rst_valid":
        return [1, 1]
    if weighted and fn in ("rst_edge_freq", "rst_pair_freq") and negative(fx):
        raise unit.Declined("a negative weight: no distribution over the trees")
    if weighted and fn in ("rst_edge_freq", "rst_pair_freq") and cut_by_zeros(fx):
        raise unit.Declined("every spanning tree has weight 0")
    if fn == "rst_edge_freq":
        return edge_probabilities(fx, weighted)
    if fn == "rst_pair_freq":
        return pair_probabilities(fx, weighted)
    if fn == "rst_chi_square":
        # A sampler's draws must pass Pearson's test at level 1e-4: its
        # p-value at least this (compare: ge).
        if fx.n < 2 or not enumerable(fx):
            raise unit.Refused("one spanning tree, or more than 3000: no test over the enumerated trees")
        return [1e-4]
    raise ValueError(fn)


def _rows(values):
    return values


def version() -> str:
    return DEFINITION_VERSION


def cell(variant, v, fx):
    return compute(fx, v["params"])


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
