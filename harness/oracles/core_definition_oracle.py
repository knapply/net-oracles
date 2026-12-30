#!/usr/bin/env python3
"""Golden values computed directly from textbook definitions.

This oracle shares no code or algorithmic strategy with the other
oracles. It is deliberately slow and simple, so each kind of cell has the limit
that its own cost asks for (cell): degrees are one pass over the edges and have
none. For betweenness it evaluates Freeman's definition (Freeman 1977)
over all ordered pairs, counting shortest paths with exact rational
arithmetic. Parallel edges count as distinct paths, which arbitrates between
the igraph and NetworkX conventions on multigraphs. With an edge of length 0
or below the paths are listed one by one (listed_paths): a path visits no node twice.

    python3 oracles/core_definition_oracle.py
"""

from __future__ import annotations

import heapq
import math
import sys
from fractions import Fraction
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import DEFINITION_VERSION, closes_negative_cycle  # noqa: E402
import between_exact  # noqa: E402
import exact_lengths  # noqa: E402
import listed_paths  # noqa: E402
import unit  # noqa: E402

ORACLE = "definition"
MOST_BITS_IN_ALL = 2 ** 29      # of the whole numbers that hold the distances of all pairs: 64 MB
AREA = None
MAX_NODES = 200         # up to here every cell runs; beyond, betweenness and the triad census by their work, degrees always:
MAX_NODES_BETWEENNESS = 1000            # n matrices of n x n are compared: 3 s
MAX_SEARCHED = 4_000_000                # nodes times arcs, a search from every node: 5 s
MAX_BETWEEN = 4_000_000                 # (pair, node on a shortest path of it), each an exact fraction: 5 s
MAX_FRACTION_WORK = 6_000_000_000        # where the lengths have no common unit (fraction_work): 10 to 25 s
WORK_OF_A_SUM = 1000                    # a sum of two short fractions, in the same unit
MAX_TRIPLES = 4_000_000                 # tied pairs times nodes, as many as the densest network of 200 nodes has: 4 to 15 s


def arcs(fx, weighted: bool, strength: bool = False):
    """Adjacency list of (target, length) with parallel arcs kept."""
    adj = [[] for _ in range(fx.n)]
    for i, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        if a == b:
            continue
        w = Fraction(fx.weights[i]) if weighted else Fraction(1)
        if weighted and strength:
            if w == 0:
                continue  # length 1/0 = +infinity: no path uses the edge
            w = 1 / w
        adj[a].append((b, w))
        if not fx.directed:
            adj[b].append((a, w))
    return adj


def shortest(adj, s):
    """Exact distances and path counts from s (parallel arcs count)."""
    n = len(adj)
    dist = [None] * n
    dist[s] = 0
    heap = [(0, s)]
    done = [False] * n
    order = []
    while heap:
        d, v = heapq.heappop(heap)
        if done[v] or d != dist[v]:
            continue
        done[v] = True
        order.append(v)
        for w, length in adj[v]:
            alt = d + length
            if dist[w] is None or alt < dist[w]:
                dist[w] = alt
                heapq.heappush(heap, (alt, w))
    sigma = [0] * n
    sigma[s] = 1
    for v in order:
        for w, length in adj[v]:
            if dist[w] is not None and dist[v] + length == dist[w]:
                sigma[w] += sigma[v]
    return dist, sigma


def fraction_work(adj) -> int:
    """What the sums of betweenness cost where the lengths have no common unit (reciprocals of many weights, each of which
    brings a denominator of its own), told before any is made: a distance over h edges has up to h times the digits of a
    length, and is added and compared once an arc and once a node between. The h are those of a search in double precision.
    In products of two numbers of 64 bits, which the cost of a sum in fractions goes with."""
    bits = max((x.numerator.bit_length() + x.denominator.bit_length() for row in adj for _, x in row), default=0)
    near = [[(b, float(x)) for b, x in row] for row in adj]
    work = 0
    for s in range(len(adj)):
        far, heap, done = {s: 0.0}, [(0.0, 0, s)], set()
        while heap:
            d, h, v = heapq.heappop(heap)
            if v in done:
                continue
            done.add(v)
            work += (h + len(near[v])) * (WORK_OF_A_SUM + ((h * bits) ** 2 >> 12))
            for w, length in near[v]:
                if w not in far or d + length < far[w]:
                    far[w] = d + length
                    heapq.heappush(heap, (far[w], h + 1, w))
        if work > MAX_FRACTION_WORK:
            break
    return work


def betweenness(fx, weighted: bool, normalized: bool, strength: bool = False) -> list[float] | None:
    if weighted and strength and any(w < 0 for w in fx.weights):
        return unit.nothing("a strength below 0: 1 / w is no length")
    if weighted and closes_negative_cycle(fx.n, list(zip(fx.src, fx.tgt)), fx.directed, fx.weights):
        return unit.nothing("a cycle of negative length: no shortest path")  # round a cycle of negative length every walk has a shorter one
    adj = arcs(fx, weighted, strength)
    n = fx.n
    # in whole numbers of one unit: the same comparisons, sooner
    unit_length = exact_lengths.scale_of((length for row in adj for _, length in row),
                                         most=max(exact_lengths.MOST_BITS if n <= MAX_NODES else 0, MOST_BITS_IN_ALL // max(n * n, 1)))
    if n > MAX_NODES and unit_length == 1 and any(length.denominator != 1 for row in adj for _, length in row):
        unit.within(fraction_work(adj), MAX_FRACTION_WORK, "steps to add the reciprocals of the weights as fractions")
    adj = [[(b, exact_lengths.whole(length, unit_length)) for b, length in row] for row in adj]
    listed = any(length <= 0 for row in adj for _, length in row)
    scale = Fraction(1) if fx.directed else Fraction(1, 2)
    if normalized:
        if n < 3:
            return [math.nan] * n       # 0 / 0: no pair of other nodes to lie between
        pairs = (n - 1) * (n - 2)
        scale *= Fraction(1, pairs) if fx.directed else Fraction(2, pairs)
    found = None if listed else between_exact.through(n, [(a, b, x) for a in range(n) for b, x in adj[a]])
    if found is not None:
        return [float(b * scale) for b in found]
    if n > MAX_NODES:       # the numbers are too large for double precision: a search from every node in fractions or long whole numbers
        unit.within(n * sum(map(len, adj)), MAX_SEARCHED, "steps along an arc from the nodes")
    # Dijkstra's search settles nodes by distance, which a length below 0 upsets: those by Floyd-Warshall
    table = ([(d, None) for d in exact_lengths.distances(n, [(a, b, w) for a in range(n) for b, w in adj[a]])]
             if listed else [shortest(adj, s) for s in range(n)])
    bc = [Fraction(0)] * n
    if listed:
        ones, budget = [[(b, w, 1) for b, w in row] for row in adj], [listed_paths.MAX_STEPS]
        try:
            for s in range(n):
                count, through = listed_paths.from_source(n, ones, table[s][0], s, budget)
                for t in range(n):
                    for v, k in through[t].items():
                        if isinstance(v, int):
                            bc[v] += Fraction(k, count[t])
        except listed_paths.TooMany:
            raise unit.Declined("more shortest paths over lengths of 0 or below than are listed one by one") from None
    paths: list = [{} for _ in range(n)]      # by node: {number of paths of a pair: those through the node}, summed
    # A node far from lying between a pair is told in double precision; those near it are compared exactly.
    near = np.array([[math.inf if d is None else float(d / unit_length) for d in row] for row, _ in table]).reshape(n, n)
    seen = 0
    for s in range(0 if listed else n):
        ds, ss = table[s]
        with np.errstate(invalid="ignore"):
            between = near[s][:, None] + near - near[s] <= 1e-9 * near[s]
        seen += int(between.sum())
        if n > MAX_NODES:
            unit.within(seen, MAX_BETWEEN, "nodes on the shortest paths of the pairs")
        for v, t in np.argwhere(between).tolist():
            if v == s or t in (s, v):
                continue
            dv, sv = table[v]
            if ds[v] + dv[t] == ds[t]:
                paths[v][ss[t]] = paths[v].get(ss[t], 0) + ss[v] * sv[t]
    for v in range(n):
        bc[v] += sum(Fraction(through, count) for count, through in paths[v].items())
    return [float(b * scale) for b in bc]


def degree(fx, mode: str, loops: bool) -> list[float]:
    out = [0] * fx.n
    for a, b in zip(fx.src, fx.tgt):
        if a == b and not loops:
            continue
        if not fx.directed or mode != "in":
            out[a] += 1
        if not fx.directed or mode != "out":
            out[b] += 1
    return [float(x) for x in out]


def triad_census(fx) -> list[float]:
    """Classifies every triple by its (mutual, asymmetric, null) dyad counts
    and, where those are ambiguous, by orientation (Holland and Leinhardt 1976). A triple without a tie is 003;
    the others are gone through from each of their tied pairs, and counted at the least of these."""
    arc = set()
    for a, b in zip(fx.src, fx.tgt):
        if a != b:
            arc.add((a, b))
            if not fx.directed:
                arc.add((b, a))
    names = ["003", "012", "102", "021D", "021U", "021C", "111D", "111U",
             "030T", "030C", "201", "120D", "120U", "120C", "210", "300"]
    counts = dict.fromkeys(names, 0)
    n = fx.n
    tied = {(min(p), max(p)) for p in arc}
    if n > MAX_NODES:
        unit.within(len(tied) * n, MAX_TRIPLES, "triples with a tied pair")
    for i, j in tied:
        for k in range(n):
            if k in (i, j) or any(p in tied and p < (i, j) for p in ((min(i, k), max(i, k)), (min(j, k), max(j, k)))):
                continue
            counts[classify((i, j, k), arc)] += 1
    counts["003"] = math.comb(n, 3) - sum(counts.values())
    return [float(counts[x]) for x in names]


def classify(nodes, arc) -> str:
    i, j, k = nodes
    pairs = [(i, j), (i, k), (j, k)]
    m = sum((a, b) in arc and (b, a) in arc for a, b in pairs)
    a_ = sum(((a, b) in arc) != ((b, a) in arc) for a, b in pairs)
    nul = 3 - m - a_
    base = f"{m}{a_}{nul}"
    outdeg = {v: sum((v, w) in arc for w in nodes if w != v) for v in nodes}
    indeg = {v: sum((w, v) in arc for w in nodes if w != v) for v in nodes}
    if base == "021":
        if any(outdeg[v] == 2 for v in nodes):
            return "021D"
        if any(indeg[v] == 2 for v in nodes):
            return "021U"
        return "021C"
    if base == "111":
        # 111D (A<->B<-C): the asymmetric arc points into the mutual dyad.
        # 111U (A<->B->C): it points out of the mutual dyad.
        mutual_nodes = {v for a, b in pairs for v in (a, b)
                        if (a, b) in arc and (b, a) in arc}
        for a, b in pairs:
            if ((a, b) in arc) != ((b, a) in arc):
                src, dst = (a, b) if (a, b) in arc else (b, a)
                return "111D" if dst in mutual_nodes else "111U"
    if base == "030":
        return "030C" if all(outdeg[v] == 1 for v in nodes) else "030T"
    if base == "120":
        mutual_nodes = {v for a, b in pairs for v in (a, b)
                        if (a, b) in arc and (b, a) in arc}
        third = next(v for v in nodes if v not in mutual_nodes)
        if outdeg[third] == 2:
            return "120D"
        if indeg[third] == 2:
            return "120U"
        return "120C"
    return base


def _rows(values):
    return values


def version() -> str:
    return DEFINITION_VERSION


def cell(variant, spec, fx):
    e = spec["params"]
    if e["fn"] == "betweenness":
        if fx.n > MAX_NODES:
            unit.within(fx.n, MAX_NODES_BETWEENNESS)
        values = betweenness(fx, e["weighted"], e["normalized"],
                             e.get("weights_as") == "strength")
        if values is None:
            raise unit.Declined("a negative weight: no shortest paths")
    elif e["fn"] == "degree":
        values = degree(fx, e["mode"], e["loops"])
    elif e["fn"] == "triad_census":
        values = triad_census(fx)
    else:
        return None
    return values


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
