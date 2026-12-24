# oracle-entries: definition
"""Golden values for the random spanning tree sampler
(manifest/trees_random.yaml): the exact distribution of a
random spanning tree, with probability proportional to the product of edge
weights (conductances; 1 for the unweighted reading).

  rst_valid        [1, 1] (checked in the binding)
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
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import DEFINITION_VERSION  # noqa: E402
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


def laplacian_pinv(fx, w):
    n = fx.n
    lap = np.zeros((n, n))
    for a, b, x in zip(fx.src, fx.tgt, w):
        if a != b:
            lap[a, a] += x
            lap[b, b] += x
            lap[a, b] -= x
            lap[b, a] -= x
    # The pseudo-inverse of the Laplacian of a connected network, as
    # (L + J/n)^-1 - J/n (J all ones): exact in exact arithmetic and well
    # conditioned. np.linalg.pinv(lap) with its default cutoff kept the zero
    # singular value of karate and les_miserables (computed near 1e-13) and
    # returned entries near 1e12, so effective resistances to about 12 bits
    # (0.193115... against the exact 0.1930645... = 134716385323/697779101291
    # on karate's first edge).
    j = np.full((n, n), 1.0 / n)
    return np.linalg.inv(lap + j) - j


def transfer_current(fx, w):
    """Y[e][f] = sqrt(w_e w_f) b_e' L+ b_f over the edges (zero rows for
    loops)."""
    lp = laplacian_pinv(fx, w)
    m = len(fx.src)
    b = np.zeros((m, fx.n))
    for e, (s, t) in enumerate(zip(fx.src, fx.tgt)):
        if s != t:
            b[e, s], b[e, t] = 1.0, -1.0
    sw = np.sqrt(np.array(w))
    return (b @ lp @ b.T) * np.outer(sw, sw)


def edge_probabilities(fx, weighted):
    return [float(x) for x in np.diag(transfer_current(fx, weights(fx, weighted)))]


def pair_probabilities(fx, weighted):
    y = transfer_current(fx, weights(fx, weighted))
    first = min(8, len(fx.src))
    return [float(y[i, i] * y[j, j] - y[i, j] ** 2)
            for i in range(first) for j in range(i + 1, first)]


def tree_count(fx):
    n = fx.n
    lap = np.zeros((n, n))
    for a, b in zip(fx.src, fx.tgt):
        if a != b:
            lap[a, a] += 1
            lap[b, b] += 1
            lap[a, b] -= 1
            lap[b, a] -= 1
    return round(np.linalg.det(lap[1:, 1:]))


def enumerable(fx):
    return usable(fx) and 2 <= tree_count(fx) <= MAX_TREES and len(fx.src) <= 22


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
    if not usable(fx):
        return []
    if fn == "rst_valid":
        return [1, 1]
    if weighted and fn in ("rst_edge_freq", "rst_pair_freq") and negative(fx):
        return None  # not a distribution over trees: a tree's weight can be negative
    if weighted and fn in ("rst_edge_freq", "rst_pair_freq") and cut_by_zeros(fx):
        return None
    if fn == "rst_edge_freq":
        return edge_probabilities(fx, weighted)
    if fn == "rst_pair_freq":
        return pair_probabilities(fx, weighted)
    if fn == "rst_chi_square":
        # The candidate's draws must pass Pearson's test at level 1e-4: its
        # p-value at least this (compare: ge).
        return [1e-4] if enumerable(fx) else []
    raise ValueError(fn)


def _rows(values):
    return values


def version() -> str:
    return DEFINITION_VERSION


def cell(variant, v, fx):
    return compute(fx, v["params"])


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
