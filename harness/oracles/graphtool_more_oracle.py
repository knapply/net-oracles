#!/usr/bin/env python3
# oracle-env: graph-tool
# oracle-entries: graphtool in paths
"""Golden values from graph-tool (Peixoto 2014, `peixoto2014graphtool`) for the measures beyond
the core ones: shortest paths with every kind of edge length (single source, all pairs,
Bellman-Ford, Johnson, Floyd-Warshall, negative cycles, predecessor lists, counts and lists of
shortest paths, k shortest simple paths). graph-tool is run as a black box (LGPL: only its public
documentation is read), with the calls written in each entry's `graphtool` block.

    $NETORACLES_ORACLE_ENVS/graph-tool/bin/python oracles/graphtool_more_oracle.py

Runs on the heavy runner pool with the explicit conda lock of the graph-tool environment
(tools/locks/graph-tool.conda.lock), on one OpenMP thread. The core measures are in
graphtool_core_oracle.py, the stochastic block model and the epidemics in graphtool_oracle.py: the
`in AREA ...` of the oracle-entries line makes each script hash only the entries of its own areas.

Every fixture is loaded as a graph-tool multigraph: one vertex per node, the edges added in
fixture order (parallel edges and self-loops kept, edge i of the graph is row i of edges.csv), the
edge lengths the entry names in an edge property (paths: unit, the weights, the strengths 1 / w
with an edge of strength 0 left out, the potential w + (u mod 5) - (v mod 5), or the shift
w - 1.5 on every third edge, as the candidate's adapter defines them). A distance graph-tool
leaves at the largest value of its type (no path) is written inf; a negative cycle is NA.
"""

from __future__ import annotations

import math
import sys

import graph_tool.all as gt
import numpy as np

from tool_common import cell_of, weights  # noqa: I001  (puts the harness on the path)
from common import NA  # noqa: E402
import unit  # noqa: E402

ORACLE = "graphtool"
AREA = ("paths",)
gt.openmp_set_num_threads(1)
# Two path lengths are equal (a tie of shortest paths) when they differ by at most this share of
# the distance: the entries count exact ties, and sums of the fixtures' decimal weights that are
# equal in exact arithmetic can differ in the last bits of a double (graph-tool's default is 1e-8;
# 0 keeps no predecessor at all, the comparison being strict)
EPSILON = 1e-12


# ------------------------------------------------------------------ paths

def edge_lengths(fx, kind):
    """The entry's edge lengths, as the candidate's adapter defines them (None: no edge)."""
    m = len(fx.src)
    w = weights(fx)
    if kind == "unit":
        return [1.0] * m
    if kind == "weights":
        return list(w)
    if kind == "strength":
        return [1.0 / x if x != 0 else None for x in w]
    if kind == "potential":
        return [w[e] + fx.src[e] % 5 - fx.tgt[e] % 5 for e in range(m)]
    if kind == "shift":
        return [w[e] - (1.5 if e % 3 == 0 else 0.0) for e in range(m)]
    raise ValueError(kind)


def path_graph(fx, e, *, simple=False, loops=True):
    """The network of a path entry: arcs reversed for mode in, read without direction for mode
    all; lengths in g.ep.len (None when the entry is unweighted: graph-tool's breadth-first
    search). simple: the lightest of parallel edges, no self-loops (a simple path uses neither);
    loops False: no self-loops."""
    kind = e.get("lengths", "unit")
    lens = edge_lengths(fx, kind)
    mode = e.get("mode", "out")
    directed = fx.directed and mode != "all"
    arcs = [(b, a) if fx.directed and mode == "in" else (a, b)
            for a, b in zip(fx.src, fx.tgt)]
    edges = [(a, b, x) for (a, b), x in zip(arcs, lens) if x is not None and (loops or a != b)]
    if simple:
        best = {}
        for a, b, x in edges:
            if a == b:
                continue
            key = (a, b) if directed else (min(a, b), max(a, b))
            if key not in best or x < best[key][2]:
                best[key] = (a, b, x)
        edges = list(best.values())
    g = gt.Graph(directed=directed)
    g.add_vertex(fx.n)
    ln = g.new_ep("double")
    if edges:
        g.add_edge_list(edges, eprops=[ln])
    return g, (None if kind == "unit" else ln)


def negative(w):
    return w is not None and bool((w.a < 0).any())


def as_row(d, n, w):
    """A distance array with graph-tool's no-path value (the largest int32 of a breadth-first
    search, the largest finite double or inf of a weighted one) as inf."""
    row = np.array(d[:n], dtype=float)
    big = np.iinfo(np.int32).max if w is None else np.finfo(float).max
    row[row >= big] = math.inf
    return row


def sssp(g, w, s, n, cutoff=None):
    """Distances from s: shortest_distance (breadth-first search, Dijkstra, or Bellman-Ford when
    a length is negative; None for a negative cycle reachable from s)."""
    if negative(w):
        # find_negative_cycle first: bellman_ford_search reports an undirected graph with a
        # negative edge as minimized (finding F125), with distances that are not shortest
        if gt.find_negative_cycle(g, w, source=s) is not None:
            return None
        _ok, dist, _pred = gt.bellman_ford_search(g, g.vertex(s), w)
        return as_row(dist.a, n, w)
    d = gt.shortest_distance(g, g.vertex(s), weights=w, max_dist=cutoff)
    return as_row(d.a, n, w)


def has_negative_cycle(g, w):
    return negative(w) and gt.find_negative_cycle(g, w) is not None


def paths(e, fx):
    fn = e["fn"]
    n = fx.n
    if fn == "paths_k_shortest":
        if n < 2:
            return [0.0] if n == 1 else []
        g, w = path_graph(fx, e, simple=True)
        if negative(w):
            raise ValueError("k_shortest_paths takes non-negative lengths")
        ps = gt.k_shortest_paths(g, g.vertex(0), g.vertex(n - 1), int(e.get("k", 10)), weights=w, edges=True)
        return [float(w.a[np.asarray(p, dtype=np.int64)].sum()) if w is not None else float(len(p)) for p in ps]
    g, w = path_graph(fx, e)
    if fn == "paths_sssp":
        cutoff = e.get("cutoff")
        if cutoff is not None and negative(w):
            raise ValueError("max_dist has no effect with negative lengths (Bellman-Ford)")
        rows = []
        for s in range(n):
            r = sssp(g, w, s, n, cutoff)
            if r is None:
                raise ValueError("negative cycle: no shortest paths")
            rows.append(tuple(r))
        return rows
    if fn == "paths_multi_source":
        if n == 0:
            return []
        rows = [sssp(g, w, s, n) for s in {0, n - 1}]
        if any(r is None for r in rows):
            raise ValueError("negative cycle: no shortest paths")
        return [float(x) for x in np.minimum.reduce(rows)]
    if fn in ("paths_all_pairs", "paths_bidirectional", "paths_johnson", "paths_floyd_warshall"):
        if fn in ("paths_johnson", "paths_floyd_warshall") and has_negative_cycle(g, w):
            return [NA]
        if fn in ("paths_all_pairs", "paths_bidirectional") and has_negative_cycle(g, w):
            raise ValueError("negative cycle: no shortest paths")
        if n == 0:
            return []
        if fn == "paths_bidirectional":
            # the distance of every pair (s, t) from a search from s with the target list
            out = []
            for s in range(n):
                if negative(w):
                    out.append(tuple(sssp(g, w, s, n)))
                else:
                    d = gt.shortest_distance(g, g.vertex(s), target=list(range(n)), weights=w)
                    out.append(tuple(as_row(d, n, w)))
            return out
        d = gt.shortest_distance(g, weights=w, dense=fn == "paths_floyd_warshall")
        return [tuple(as_row(d[v].a, n, w)) for v in range(n)]
    if fn == "paths_negative":
        if n == 0:
            return []
        if negative(w):
            r = sssp(g, w, 0, n)
            if r is None:
                return [NA]
        else:
            r = as_row(gt.bellman_ford_search(g, g.vertex(0), w)[1].a, n, w)
        return [float(x) for x in r]
    if fn == "paths_negative_cycle":
        return [1.0 if has_negative_cycle(g, w) else 0.0]
    if fn in ("paths_predecessors", "paths_count", "paths_all_shortest"):
        if n == 0:
            return []
        if has_negative_cycle(g, w):
            raise ValueError("negative cycle: no shortest paths")
        if fn != "paths_predecessors":
            # a path never repeats a node: self-loops left out (graph-tool lists a node with a
            # loop of length 0 as its own predecessor, and its path search then never ends)
            g, w = path_graph(fx, e, loops=False)
        eps = EPSILON
        if negative(w):
            _ok, dist, pred = gt.bellman_ford_search(g, g.vertex(0), w)    # no negative cycle here
            dist = g.new_vp("double", vals=as_row(dist.a, n, w))
        else:
            dist, pred = gt.shortest_distance(g, g.vertex(0), weights=w, pred_map=True)
        allp = gt.all_predecessors(g, dist, pred, weights=w, epsilon=eps)
        if fn == "paths_predecessors":
            return [tuple(v * (n + 1) + int(u) for u in sorted(set(allp[v]))) or (v * (n + 1) + n,)
                    for v in range(n)]
        reach = as_row(dist.a, n, w)

        def shortest(t):
            if t == 0:
                return [[0]]       # the one path of no edge, which graph-tool does not list
            if math.isinf(reach[t]):
                return []
            # counted by listing: count_shortest_paths misses paths on weighted graphs (finding F126)
            return gt.all_shortest_paths(g, 0, t, dist_map=dist, pred_map=pred, all_preds_map=allp,
                                         epsilon=eps)
        # a path is its node sequence: graph-tool lists one per choice among parallel edges
        if fn == "paths_count":
            return [float(len({tuple(int(v) for v in p) for p in shortest(t)})) for t in range(n)]
        seqs = sorted({tuple(int(v) for v in p) for p in shortest(n - 1)})
        return [tuple(i * n + v for i, v in enumerate(p)) for p in seqs]
    return None


def compute(variant, spec, fx):
    e = spec["params"]
    fn = e["fn"]
    if fn.startswith("paths_"):
        return paths(e, fx)
    return None


def version() -> str:
    return f"graph-tool {gt.__version__}"


cell = cell_of(compute)


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
