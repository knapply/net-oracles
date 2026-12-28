#!/usr/bin/env python3
"""Definition oracle for the subgroups entries (manifest/subgroups.yaml):
core numbers, maximal cliques, the clique number and the modularity of a
fixed partition, written from the definitions.

Core numbers: the k-core is what remains after repeatedly deleting the
nodes of degree below k; a node's core number is the largest k whose core
holds it. Degrees count every parallel edge; a loop counts twice
undirected and once in and once out directed (mode all on a directed graph
is in plus out).

Maximal cliques, on the undirected simple graph without loops: the cliques
no node outside them is adjacent to all of, by Bron and Kerbosch's
backtracking with Tomita's pivot; an isolated node is a clique of one. The
clique number is the size of the largest. Their number can grow
exponentially with the network, so the search ends after CLIQUE_STEPS steps
without a value, and the entries after it have their turn. No committed
network takes more than 5,368 steps.

Modularity of the partition blocks3 (node v of n in group floor(3 v / n)),
as an exact rational: Q = (1 / 2m) sum_ij [A_ij - gamma k_i k_j / 2m]
delta(c_i, c_j) undirected, with A_ii twice the loops at i, and
Q = (1 / m) sum_ij [A_ij - gamma k_i^out k_j^in / m] delta(c_i, c_j)
directed (Leicht and Newman 2008); weights, when used, as exact rationals;
nan when m = 0.

The Louvain entries (the modularity of a partition found by a seeded
search) have no definition here: the script writes nothing for them.

    python3 oracles/subgroups_definition_oracle.py
"""

from __future__ import annotations

import math
import sys
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import DEFINITION_VERSION  # noqa: E402
import unit  # noqa: E402

ORACLE = "definition"
AREA = "subgroups"


def degrees(fx, mode, alive):
    d = {v: 0 for v in alive}
    for a, b in zip(fx.src, fx.tgt):
        if a not in alive or b not in alive:
            continue
        if not fx.directed or mode == "all":
            d[a] += 1
            d[b] += 1
        elif mode == "out":
            d[a] += 1
        else:
            d[b] += 1
    return d


def coreness(fx, mode):
    core = [0] * fx.n
    k = 0
    while True:
        alive = set(range(fx.n))
        while True:
            d = degrees(fx, mode, alive)
            drop = {v for v in alive if d[v] < k}
            if not drop:
                break
            alive -= drop
        if not alive:
            return core
        for v in alive:
            core[v] = k
        k += 1


def simple_neighbours(fx):
    nb = [set() for _ in range(fx.n)]
    for a, b in zip(fx.src, fx.tgt):
        if a != b:
            nb[a].add(b)
            nb[b].add(a)
    return nb


CLIQUE_STEPS = 2_000_000


def maximal_cliques(fx):
    """Bron and Kerbosch (1973): R the clique, P the nodes that extend it, X the
    nodes that extended it before; R is maximal when P and X are both empty.
    Only the nodes of P outside the neighbourhood of a pivot u (the node of P
    or X with most neighbours in P, the smallest on ties) start a branch: every
    maximal clique holds u or a node not adjacent to u (Tomita, Tanaka and
    Takahashi 2006)."""
    if fx.n == 0:
        return []          # the null graph has no clique (the empty set is not counted)
    nb = simple_neighbours(fx)
    out = []
    steps = 0

    def extend(r, p, x):
        nonlocal steps
        steps += 1
        if steps > CLIQUE_STEPS:
            raise unit.Declined("more than 2000000 steps of the search for the maximal cliques")
        if not p and not x:
            out.append(tuple(sorted(r)))
            return
        u = max(sorted(p | x), key=lambda w: len(p & nb[w]))
        for v in sorted(p - nb[u]):
            extend(r | {v}, p & nb[v], x & nb[v])
            p = p - {v}
            x = x | {v}

    extend(set(), set(range(fx.n)), set())
    return sorted(out)


def blocks3(n):
    return [3 * v // n for v in range(n)]


def modularity(fx, resolution, weighted):
    n = fx.n
    w = [Fraction(x) for x in fx.weights] if weighted and fx.weights is not None else [Fraction(1)] * len(fx.src)
    group = blocks3(n) if n else []
    gamma = Fraction(resolution)
    if fx.directed:
        m = sum(w, Fraction(0))
        if m == 0:
            return math.nan
        kout = [Fraction(0)] * n
        kin = [Fraction(0)] * n
        inside = Fraction(0)
        for (a, b), x in zip(zip(fx.src, fx.tgt), w):
            kout[a] += x
            kin[b] += x
            if group[a] == group[b]:
                inside += x
        expect = sum(kout[i] * kin[j] for i in range(n) for j in range(n) if group[i] == group[j])
        return (inside - gamma * expect / m) / m
    two_m = 2 * sum(w, Fraction(0))
    if two_m == 0:
        return math.nan
    k = [Fraction(0)] * n
    inside = Fraction(0)
    for (a, b), x in zip(zip(fx.src, fx.tgt), w):
        k[a] += x
        k[b] += x
        if group[a] == group[b]:
            inside += 2 * x
    expect = sum(k[i] * k[j] for i in range(n) for j in range(n) if group[i] == group[j])
    return (inside - gamma * expect / two_m) / two_m


def compute(fx, e):
    fn = e["fn"]
    if fn == "coreness":
        return coreness(fx, e["mode"])
    if fn == "max_cliques":
        return [c for c in maximal_cliques(fx) if len(c) >= e.get("min_size", 0)]
    if fn == "clique_number":
        return [max((len(c) for c in maximal_cliques(fx)), default=0)]
    if fn == "modularity":
        return [modularity(fx, e.get("resolution", 1.0), bool(e.get("weighted")))]
    return None


def version() -> str:
    return DEFINITION_VERSION


def cell(variant, spec, fx):
    return compute(fx, spec["params"])


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
