#!/usr/bin/env python3
"""Golden values from NetworkX (Hagberg, Schult, and Swart 2008) for
shortest paths: distances from every source and of every pair, predecessor
lists, multi-source distances, Bellman-Ford, Goldberg-Radzik, negative cycles, Johnson, Floyd-Warshall, counts and
lists of shortest paths, and k shortest simple paths.

Networks are built as MultiGraph or MultiDiGraph with each edge's length
in the attribute "len" (NetworkX takes the lightest of parallel edges).
The distances of every pair come from one search per source; the all-pairs,
bidirectional, A* and Floyd-Warshall searches answer the same question, so
they are run beside it and must give the same matrix (`held`).
The edge lengths repeat a candidate's adapter: unit, the weights,
strengths 1/w, potential w + (u mod 5) - (v mod 5), and shift w - 1.5 on
every third edge. Non-numbers (reference format 2): an unreachable node is
inf, a negative cycle NA (no value).

    python3 oracles/paths_networkx_oracle.py
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import networkx as nx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import NA  # noqa: E402  (no value: written NA)
import unit  # noqa: E402

ORACLE = "networkx"
AREA = "paths"
INFINITE = math.inf      # unreachable: written inf (reference format 2)
NEGATIVE_CYCLE = NA      # a negative cycle: shortest paths do not exist, no value (written NA)


def edge_lengths(fx, kind):
    m = len(fx.src)
    w = fx.weights if fx.weights is not None else [1.0] * m
    if kind == "unit":
        return [1.0] * m
    if kind == "weights":
        return list(w)
    if kind == "strength":
        # a zero strength has length 1/0 = +infinity: no path uses the edge (None)
        return [1.0 / x if x != 0 else None for x in w]
    if kind == "potential":
        return [w[e] + fx.src[e] % 5 - fx.tgt[e] % 5 for e in range(m)]
    if kind == "shift":
        return [w[e] - (1.5 if e % 3 == 0 else 0.0) for e in range(m)]
    raise ValueError(kind)


def build(fx, e):
    kind = e.get("lengths", "unit")
    lens = edge_lengths(fx, kind)
    g = nx.MultiDiGraph() if fx.directed else nx.MultiGraph()
    g.add_nodes_from(range(fx.n))
    for i, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        if lens[i] is not None:
            g.add_edge(a, b, len=lens[i])
    mode = e.get("mode", "out")
    if fx.directed and mode == "in":
        g = g.reverse(copy=True)
    elif fx.directed and mode == "all":
        g = g.to_undirected()
    weight = None if kind == "unit" else "len"
    return g, weight


def simple(g):
    """The simple graph keeping the lightest of parallel edges, no loops."""
    h = nx.DiGraph() if g.is_directed() else nx.Graph()
    h.add_nodes_from(g)
    for a, b, d in g.edges(data=True):
        if a == b:
            continue
        if not h.has_edge(a, b) or d["len"] < h[a][b]["len"]:
            h.add_edge(a, b, len=d["len"])
    return h


def row(n, dist):
    return tuple(float(dist[v]) if v in dist else INFINITE for v in range(n))


def pair_length(fn):
    try:
        return float(fn())
    except nx.NetworkXNoPath:
        return INFINITE


def other_searches(g, n, w):
    """(name, distance matrix) of NetworkX's other searches for the distance of every pair."""
    if w is None:
        d = dict(nx.all_pairs_shortest_path_length(g))
        yield "all_pairs_shortest_path_length", [row(n, d[s]) for s in range(n)]
        yield "bidirectional_shortest_path", [tuple(
            pair_length(lambda: len(nx.bidirectional_shortest_path(g, s, t)) - 1) for t in range(n)) for s in range(n)]
    else:
        d = dict(nx.all_pairs_dijkstra_path_length(g, weight=w))
        yield "all_pairs_dijkstra_path_length", [row(n, d[s]) for s in range(n)]
        yield "bidirectional_dijkstra", [tuple(
            pair_length(lambda: nx.bidirectional_dijkstra(g, s, t, weight=w)[0]) for t in range(n)) for s in range(n)]
        d = nx.floyd_warshall(g, weight=w)
        yield "floyd_warshall", [row(n, d[s]) for s in range(n)]
    factor = 1.0 if w is None else 0.5
    rows = [[INFINITE] * n for _ in range(n)]
    rev = g.reverse(copy=False) if g.is_directed() else g
    for t in range(n):
        if w is None:
            to_t = nx.single_source_shortest_path_length(rev, t)
        else:
            to_t = nx.single_source_dijkstra_path_length(rev, t, weight=w)

        def h(u, _t, to_t=to_t):
            return factor * to_t.get(u, 0.0)

        for s in range(n):
            rows[s][t] = pair_length(
                lambda: nx.astar_path_length(g, s, t, heuristic=h, weight=w or (lambda *a: 1)))
    yield "astar_path_length", rows


def held(rows, others):
    """The searches answer one question: a matrix of another search that is not `rows` stops the cell
    (an infinity equals the same infinity only; numbers within 1e-12 of the longest distance)."""
    longest = max((abs(x) for r in rows for x in r if math.isfinite(x)), default=0.0)
    for name, other in others:
        for s, (mine, its) in enumerate(zip(rows, other, strict=True)):
            for t, (x, y) in enumerate(zip(mine, its, strict=True)):
                if x != y and not abs(x - y) <= 1e-12 * longest:
                    raise AssertionError(f"{name} gives {y} for the distance from {s} to {t}, the search from {s} {x}")


def compute(spec, fx):
    e = spec["params"]
    fn = e["fn"]
    g, weight = build(fx, e)
    n = fx.n
    w = weight or None
    if fn == "paths_sssp":
        cutoff = e.get("cutoff")
        rows = []
        for s in range(n):
            if w is None:
                d = nx.single_source_shortest_path_length(g, s, cutoff=cutoff)
            else:
                d = nx.single_source_dijkstra_path_length(g, s, cutoff=cutoff, weight=w)
            rows.append(row(n, d))
        if cutoff is None and e.get("mode", "out") == "out" and e.get("lengths", "unit") in ("unit", "weights"):
            held(rows, other_searches(g, n, w))
        return rows
    if fn == "paths_multi_source":
        d = nx.multi_source_dijkstra_path_length(g, {0, n - 1}, weight=w)
        return list(row(n, d))
    if fn == "paths_predecessors":
        if w is None:
            pred = nx.predecessor(g, 0)
        else:
            pred = nx.dijkstra_predecessor_and_distance(g, 0, weight=w)[0]
        return [tuple(v * (n + 1) + u for u in pred.get(v, [])) or (v * (n + 1) + n,)
                for v in range(n)]
    if fn == "paths_negative":
        try:
            if e.get("method", "bellman_ford") == "bellman_ford":
                d = nx.single_source_bellman_ford_path_length(g, 0, weight="len")
            else:
                d = nx.goldberg_radzik(g, 0, weight="len")[1]
        except nx.NetworkXUnbounded:
            return [NEGATIVE_CYCLE]
        return list(row(n, d))
    if fn == "paths_negative_cycle":
        return [1.0 if nx.negative_edge_cycle(g, weight="len") else 0.0]
    if fn == "paths_johnson":
        try:
            paths = nx.johnson(g, weight="len")
        except nx.NetworkXUnbounded:
            return [NEGATIVE_CYCLE]
        h = simple_lengths(g)
        rows = []
        for s in range(n):
            p = paths.get(s, {s: [s]})
            rows.append(tuple(path_sum(h, p[v]) if v in p else INFINITE for v in range(n)))
        return rows
    if fn == "paths_floyd_warshall":
        try:
            d = nx.floyd_warshall(g, weight=w or "len")
        except nx.NetworkXUnbounded:
            return [NEGATIVE_CYCLE]
        return [tuple(INFINITE if math.isinf(d[s][v]) else float(d[s][v]) for v in range(n))
                for s in range(n)]
    if fn == "paths_count":
        out = []
        for t in range(n):
            try:
                out.append(float(sum(1 for _ in nx.all_shortest_paths(g, 0, t, weight=w))))
            except nx.NetworkXNoPath:
                out.append(0.0)
        return out
    if fn == "paths_all_shortest":
        try:
            paths = list(nx.all_shortest_paths(g, 0, n - 1, weight=w))
        except nx.NetworkXNoPath:
            paths = []
        return [tuple(i * n + v for i, v in enumerate(p)) for p in paths]
    if fn == "paths_k_shortest":
        k = int(e.get("k", 10))
        h = simple(g)
        out = []
        try:
            for p in nx.shortest_simple_paths(h, 0, n - 1, weight=w):
                out.append(float(nx.path_weight(h, p, "len")) if w else float(len(p) - 1))
                if len(out) == k:
                    break
        except nx.NetworkXNoPath:
            pass
        return out
    raise ValueError(f"no NetworkX oracle for {fn}")


def simple_lengths(g):
    """Lightest length of each ordered pair, as NetworkX's weight function
    reads a multigraph."""
    best = {}
    for a, b, d in g.edges(data=True):
        for p in ((a, b), (b, a)) if not g.is_directed() else ((a, b),):
            if p not in best or d["len"] < best[p]:
                best[p] = d["len"]
    return best


def path_sum(h, path):
    total = 0.0
    for a, b in zip(path, path[1:]):
        total += h[(a, b)]
    return total


def version() -> str:
    return f"networkx {nx.__version__}"


def cell(variant, spec, fx):
    if fx.name in spec["oracles"][ORACLE].get("undefined_on", []):
        return None
    return compute(spec, fx)


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
