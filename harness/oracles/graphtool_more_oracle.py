#!/usr/bin/env python3
# oracle-env: graph-tool
# oracle-entries: graphtool in paths connectivity cores isomorphism walks matching distance_measures cycles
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
w - 1.5 on every third edge, as the area's definition oracle defines them). A distance graph-tool
leaves at the largest value of its type (no path) is written inf; a negative cycle is NA.
"""

from __future__ import annotations

import itertools
import math
import sys
from collections import Counter

import graph_tool.all as gt
import numpy as np

from tool_common import cell_of, weights  # noqa: I001  (puts the harness on the path)
from common import NA, load_manifest_by_area, sets_digest  # noqa: E402
from graphtool_search_oracle import colouring, component_labels  # noqa: E402
import unit  # noqa: E402
from runner import objects  # noqa: E402

ORACLE = "graphtool"
AREA = ("paths", "connectivity", "cores", "isomorphism", "walks", "matching", "distance_measures", "cycles")
gt.openmp_set_num_threads(1)
AREA_OF = {k: a for a, entries in load_manifest_by_area().items() for k in entries}
# Two path lengths are equal (a tie of shortest paths) when they differ by at most this share of
# the distance: the entries count exact ties, and sums of the fixtures' decimal weights that are
# equal in exact arithmetic can differ in the last bits of a double (graph-tool's default is 1e-8;
# 0 keeps no predecessor at all, the comparison being strict)
EPSILON = 1e-12


# ------------------------------------------------------------------ paths

def edge_lengths(fx, kind):
    """The entry's edge lengths, as the area's definition oracle defines them (None: no edge)."""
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
        # find_negative_cycle first: bellman_ford_search of graph-tool 4.1 reported an undirected graph with
        # a negative edge as minimized (finding F125, gone in 4.6), with distances that are not shortest
        if gt.find_negative_cycle(g, w, source=s) is not None:
            return None
        _ok, dist, _pred = gt.bellman_ford_search(g, g.vertex(s), w)
        return as_row(dist.a, n, w)
    d = gt.shortest_distance(g, g.vertex(s), weights=w, max_dist=cutoff)
    return as_row(d.a, n, w)


def other_searches(g, w, n):
    """(name, distance matrix) of graph-tool's other searches for the distance of every pair."""
    if n == 0:
        return
    d = gt.shortest_distance(g, weights=w)
    yield "shortest_distance(g), all pairs", [as_row(d[v].a, n, w) for v in range(n)]
    if w is None:
        yield "shortest_distance(g, s, target)", [
            as_row(gt.shortest_distance(g, g.vertex(s), target=list(range(n))), n, w) for s in range(n)]
    else:
        d = gt.shortest_distance(g, weights=w, dense=True)
        yield "shortest_distance(dense=True), Floyd-Warshall", [as_row(d[v].a, n, w) for v in range(n)]


def held(rows, others):
    """The searches answer one question: a matrix of another search that is not `rows` stops the cell
    (an infinity equals the same infinity only; numbers within 1e-12 of the longest distance)."""
    longest = max((abs(x) for r in rows for x in r if math.isfinite(x)), default=0.0)
    for name, other in others:
        for s, (mine, its) in enumerate(zip(rows, other, strict=True)):
            for t, (x, y) in enumerate(zip(mine, its, strict=True)):
                if x != y and not abs(x - y) <= 1e-12 * longest:
                    raise AssertionError(f"{name} gives {y} for the distance from {s} to {t}, the search from {s} {x}")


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
        if cutoff is None and e.get("mode", "out") == "out" and e.get("lengths", "unit") in ("unit", "weights"):
            held(rows, other_searches(g, w, n))
        return rows
    if fn == "paths_multi_source":
        if n == 0:
            return []
        rows = [sssp(g, w, s, n) for s in {0, n - 1}]
        if any(r is None for r in rows):
            raise ValueError("negative cycle: no shortest paths")
        return [float(x) for x in np.minimum.reduce(rows)]
    if fn in ("paths_johnson", "paths_floyd_warshall"):
        if has_negative_cycle(g, w):
            return [NA]
        if n == 0:
            return []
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
        targets = range(n) if fn == "paths_count" else [n - 1]
        if on_zero_cycle(allp, targets):
            raise ValueError("a cycle of length 0 on the shortest paths: gt.all_shortest_paths walks "
                             "it without end and crashes")
        reach = as_row(dist.a, n, w)

        def shortest(t):
            if t == 0:
                return [[0]]       # the one path of no edge, which graph-tool does not list
            if math.isinf(reach[t]):
                return []
            # counted by listing: count_shortest_paths counts each choice among parallel edges, and missed
            # paths on weighted graphs in graph-tool 4.1 (finding F126, gone in 4.6)
            return gt.all_shortest_paths(g, 0, t, dist_map=dist, pred_map=pred, all_preds_map=allp,
                                         epsilon=eps)
        # a path is its node sequence: graph-tool lists one per choice among parallel edges
        if fn == "paths_count":
            return [float(len({tuple(int(v) for v in p) for p in shortest(t)})) for t in range(n)]
        seqs = sorted({tuple(int(v) for v in p) for p in shortest(n - 1)})
        return [tuple(i * n + v for i, v in enumerate(p)) for p in seqs]
    return None


def on_zero_cycle(preds, targets):
    """Whether the arcs from a node to its shortest-path predecessors (preds[v], graph-tool's
    all_predecessors) close a cycle that can be reached from one of the targets: a cycle whose
    edges sum to 0, since each arc keeps the distance exact."""
    state = {}                        # 1 on the current walk, 2 finished
    for t in targets:
        if t in state:
            continue
        state[t] = 1
        stack = [(t, iter(set(map(int, preds[t]))))]
        while stack:
            v, it = stack[-1]
            u = next(it, None)
            if u is None:
                state[v] = 2
                stack.pop()
            elif state.get(u) == 1:
                return True
            elif u not in state:
                state[u] = 1
                stack.append((u, iter(set(map(int, preds[u])))))
    return False


# ------------------------------------------------------------------ shared builders

def graph_of(n, pairs, directed, w=None):
    """A graph-tool graph on n vertices with these edges in order (edge i = pairs[i]), the
    values w (if given) in g.ep.w."""
    g = gt.Graph(directed=directed)
    g.add_vertex(n)
    if w is None:
        if pairs:
            g.add_edge_list(pairs)
    else:
        g.ep.w = g.new_ep("double")
        if pairs:
            g.add_edge_list([(a, b, x) for (a, b), x in zip(pairs, w)], eprops=[g.ep.w])
    return g


def simple_pairs(fx, directed=None):
    """The simple graph's edges: parallel edges once (first occurrence), self-loops left out,
    directions kept for a directed fixture (unless directed is False)."""
    directed = fx.directed if directed is None else directed
    seen, out = set(), []
    for a, b in zip(fx.src, fx.tgt):
        if a == b:
            continue
        key = (a, b) if directed else (min(a, b), max(a, b))
        if key not in seen:
            seen.add(key)
            out.append(key)
    return out


# ------------------------------------------------------------------ connectivity

def removed_disconnects(g, n, nodes=(), edges=()):
    """Whether removing these nodes or edges leaves the graph disconnected (strongly, when
    directed), or at most one node: the validity of a cut."""
    keep_v = np.ones(n, dtype=bool)
    keep_v[list(nodes)] = False
    keep_e = np.ones(g.num_edges(), dtype=bool)
    keep_e[list(edges)] = False
    h = gt.GraphView(g, vfilt=g.new_vp("bool", vals=keep_v), efilt=g.new_ep("bool", vals=keep_e))
    if h.num_vertices() <= 1:
        return True
    _c, hist = gt.label_components(h, directed=g.is_directed())
    return len(hist) > 1


def paths_valid(g, paths, s, t, nodes):
    """Whether these are paths from s to t along edges of g, pairwise disjoint (internal nodes,
    or edges)."""
    used = set()
    for p in paths:
        p = [int(v) for v in p]
        if p[0] != s or p[-1] != t:
            return False
        steps = []
        for a, b in zip(p, p[1:]):
            if g.edge(a, b) is None:
                return False
            steps.append((a, b) if g.is_directed() else (min(a, b), max(a, b)))
        items = p[1:-1] if nodes else steps
        if used & set(items) or len(set(items)) < len(items):
            return False
        used |= set(items)
    return True


def connectivity(e, fx):
    fn = e["fn"]
    n = fx.n
    if fn in ("condensation", "attracting"):
        return component_labels(fx, e.get("order"), fn == "attracting") if n else []
    g = graph_of(n, simple_pairs(fx), fx.directed)
    if fn == "local_connectivity":
        if n < 2:
            return [NA]
        if e["kind"] == "node":
            # the direct edge (if any) counts as one path, as the entry's definition
            return [float(gt.all_pairs_vertex_connectivity(g, vs=[0, n - 1])[0, 1])]
        return [float(gt.edge_connectivity(g, 0, n - 1))]
    if fn == "connectivity":
        if e["kind"] == "node":
            return [float(gt.vertex_connectivity(g))]
        return [float(gt.edge_connectivity(g))]
    if fn == "all_pairs_node":
        k = gt.all_pairs_vertex_connectivity(g)
        return [0.0 if u == v else float(k[u, v]) for u in range(n) for v in range(n)]
    if fn == "average_node":
        return [float(gt.average_vertex_connectivity(g))]
    if fn == "st_node_cut_check":
        if n < 2 or g.edge(0, n - 1) is not None or (not fx.directed and g.edge(n - 1, 0) is not None):
            return [NA, NA]
        k, cut = gt.vertex_connectivity(g, 0, n - 1, cut=True)
        nodes = [v for v in range(n) if cut[v]]
        sep = len(nodes) == k and not_reached(g, n, nodes, 0, n - 1)
        return [float(k), 1.0 if sep else 0.0]
    if fn == "node_cut_check":
        k, cut = gt.vertex_connectivity(g, cut=True)
        nodes = [v for v in range(n) if cut[v]]
        return [float(k), 1.0 if len(nodes) == k and removed_disconnects(g, n, nodes=nodes) else 0.0]
    if fn == "edge_cut_check":
        k, cut = gt.edge_connectivity(g, cut=True)
        edges = [i for i in range(g.num_edges()) if cut.a[i]]
        return [float(k), 1.0 if len(edges) == k and removed_disconnects(g, n, edges=edges) else 0.0]
    if fn == "disjoint_paths_check":
        if n < 2:
            return [NA, NA]
        node = e["kind"] == "node"
        ps = gt.disjoint_paths(g, 0, n - 1, vertex_disjoint=node)
        return [float(len(ps)), 1.0 if paths_valid(g, ps, 0, n - 1, node) else 0.0]
    if fn == "k_components":
        out = []
        for k, comps in sorted(gt.k_components(g).items()):
            for c in comps:
                out.append(tuple(float(k * 1000 + int(v)) for v in sorted(c)))
        return out
    if fn == "k_edge_components":
        return [float(x) for x in gt.label_k_edge_components(g, int(e["k"]))[0].a[:n]]
    if fn == "local_bridges":
        local, span = gt.local_bridges(g)
        idx = {}
        for i, (a, b) in enumerate(simple_pairs(fx)):
            idx[(a, b)] = idx[(b, a)] = i
        return [float(span.a[idx[(a, b)]]) if a != b and local.a[idx[(a, b)]] else NA
                for a, b in zip(fx.src, fx.tgt)]
    if fn == "strong_partition":
        return [float(x) for x in gt.label_components(g, directed=True)[0].a[:n]]
    if fn == "attracting_flags":
        h = graph_of(n, [(a, b) for a, b in dict.fromkeys(zip(fx.src, fx.tgt))], True)  # loops kept
        comp, _hist, attr = gt.label_components(h, directed=True, attractors=True)
        return [1.0 if attr[comp[v]] else 0.0 for v in range(n)]
    if fn == "semiconnected":
        return [1.0 if gt.is_semiconnected(g) else 0.0]
    return None


def not_reached(g, n, nodes, s, t):
    """Whether t cannot be reached from s once these nodes are removed."""
    keep = np.ones(n, dtype=bool)
    keep[list(nodes)] = False
    h = gt.GraphView(g, vfilt=g.new_vp("bool", vals=keep))
    return not bool(gt.label_out_component(h, h.vertex(s))[t])


# ------------------------------------------------------------------ cores

def cores(e, fx):
    fn = e["fn"]
    n = fx.n
    if fn == "core_subset":
        # the multigraph (parallel edges and self-loops counted in the degrees, as the entry)
        g = graph_of(n, list(zip(fx.src, fx.tgt)), fx.directed)
        if n == 0:
            return []
        core = gt.kcore_decomposition(g)
        k = e.get("k")
        if k is None:
            # the entry's default: the largest core number (one less for the crust)
            k = int(core.a.max()) - (1 if e["which"] == "crust" else 0)
        h = gt.kcore_subgraph(g, k=k, kind=e["which"], core=core)
        return sorted(float(int(v)) for v in h.vertices())
    if fn in ("truss", "k_truss"):
        g = graph_of(n, simple_pairs(fx, directed=False), False)
        t = gt.truss_decomposition(g)
        num = {}
        for i, (a, b) in enumerate(simple_pairs(fx, directed=False)):
            num[(a, b)] = num[(b, a)] = int(t.a[i])
        if fn == "truss":
            return [0.0 if a == b else float(num[(a, b)]) for a, b in zip(fx.src, fx.tgt)]
        k = int(e["k"])
        if e["part"] == "nodes":
            return sorted({float(v) for (a, b), x in num.items() if x >= k for v in (a, b)})
        return [float(i) for i, (a, b) in enumerate(zip(fx.src, fx.tgt)) if a != b and num[(a, b)] >= k]
    if fn == "onion":
        g = graph_of(n, simple_pairs(fx, directed=False), False)
        _core, layer = gt.onion_decomposition(g)
        return [float(x) for x in layer.a[:n]]
    return None


# ------------------------------------------------------------------ isomorphism

CAP = 5000      # mappings counted up to this many, as the entry
PATTERNS = {
    "path3": (3, [(0, 1), (1, 2)]),
    "triangle": (3, [(0, 1), (1, 2), (2, 0)]),
    "star3": (4, [(0, 1), (0, 2), (0, 3)]),
    "cycle4": (4, [(0, 1), (1, 2), (2, 3), (3, 0)]),
    "feedforward": (3, [(0, 1), (1, 2), (0, 2)]),
}


# (system, entry, network) in which gt.subgraph_isomorphism did not return: seen where it searches (data/findings.json F487)
VF2_NO_RETURN = {("darwin", "vf2pp_iso", "les_miserables")}


def isomorphism(e, fx):
    if e["fn"] != "vf2pp":
        return None
    if e["problem"] == "iso" and not e.get("labels") and (sys.platform, "vf2pp_iso", fx.name) in VF2_NO_RETURN:
        raise unit.Declined("gt.subgraph_isomorphism does not return within 240 minutes in the macOS build of graph-tool 4.6 "
                            "(the search is still at work; on Linux it answers at once): not run on this system")
    n = fx.n
    g = graph_of(n, list(zip(fx.src, fx.tgt)), fx.directed)
    if e["problem"] == "iso":
        h = graph_of(n, [(n - 1 - a, n - 1 - b) for a, b in zip(fx.src, fx.tgt)][::-1], fx.directed)
        sub, induced, whole = h, False, False
    else:
        k, pairs = PATTERNS[e["pattern"]]
        sub, induced, whole = graph_of(k, pairs, fx.directed), e["problem"] == "induced", True
    kw = {}
    if e.get("labels"):
        kw["vertex_label"] = (sub.new_vp("int", vals=[v % 2 for v in range(sub.num_vertices())]),
                              g.new_vp("int", vals=[v % 2 for v in range(n)]))
    maps = gt.subgraph_isomorphism(sub, g, max_n=CAP, induced=induced, subgraph=whole, **kw)
    count = len({tuple(int(x) for x in m.a) for m in maps})
    return [(float(count), 1.0 if count else 0.0)]


# ------------------------------------------------------------------ walks

def walks(e, fx):
    n = fx.n
    if n == 0:
        raise unit.Declined("no nodes")
    g = graph_of(n, list(zip(fx.src, fx.tgt)), fx.directed, w=weights(fx))
    p = np.zeros(n)
    p[0] += 2.0
    p[n - 1] += 1.0
    pers = g.new_vp("double", vals=p / p.sum())
    r = gt.pagerank(g, damping=1.0 - e.get("alpha", 0.15), pers=pers,
                    weight=g.ep.w if e.get("weighted") else None, epsilon=1e-15, max_iter=1000000)
    return [float(x) for x in r.a[:n]]


# ------------------------------------------------------------------ matching

def independent_set(fx):
    """A maximal independent set that holds the first node without a loop, as the entry asks: that node, and
    graph-tool's set of the graph without it and its neighbours (graph-tool takes no node to start from)."""
    pairs = simple_pairs(fx, directed=False)
    looped = {a for a, b in zip(fx.src, fx.tgt) if a == b}
    start = [v for v in range(fx.n) if v not in looped][:1]
    out = set(start) | {b for p in pairs for a, b in (p, p[::-1]) if a in start}
    rest = [v for v in range(fx.n) if v not in out]
    if not rest:
        return start
    at = {v: i for i, v in enumerate(rest)}
    g = graph_of(len(rest), [(at[a], at[b]) for a, b in pairs if a in at and b in at], False)
    gt.seed_rng(11)
    chosen = gt.maximal_independent_vertex_set(g)
    return sorted(start + [v for v, i in at.items() if chosen.a[i]])


def matching(e, fx):
    fn = e["fn"]
    if fn == "mis_check":
        return independent_set(fx)
    if fn == "greedy_color" and not fx.directed and e["strategy"] in (
            "largest_first", "connected_sequential_bfs", "connected_sequential_dfs"):
        return colouring(fx, e["strategy"]) if fx.n else []
    if fn not in ("max_weight_matching", "min_weight_matching"):
        return None
    n = fx.n
    weighted = bool(e.get("weighted"))
    # the simple graph without self-loops, a parallel pair keeping its largest weight (smallest
    # for the minimum)
    best = {}
    for a, b, x in zip(fx.src, fx.tgt, weights(fx)):
        if a == b:
            continue
        key = (min(a, b), max(a, b))
        x = float(x) if weighted else 1.0
        if key not in best or (x > best[key] if fn == "max_weight_matching" else x < best[key]):
            best[key] = x
    pairs = list(best)
    g = graph_of(n, pairs, False, w=[best[p] for p in pairs])
    if not pairs:
        return [(0.0, 0.0, 1.0)] if fn != "max_weight_matching" or not weighted or e.get("max_cardinality") \
            else [(-1.0, 0.0, 1.0)]
    if not weighted:
        m = gt.maximum_cardinality_matching(g, edges=True)
    elif fn == "min_weight_matching":
        m = gt.maximum_weight_matching(g, g.ep.w, minimize=True, edges=True)
    elif e.get("max_cardinality"):
        # the heaviest among the matchings of maximum cardinality: weights w + C with C larger
        # than the total weight make cardinality come first
        big = 2.0 * float(np.abs(g.ep.w.a).sum()) + 1.0
        shifted = g.new_ep("double", vals=g.ep.w.a + big)
        m = gt.maximum_weight_matching(g, shifted, edges=True)
    else:
        m = gt.maximum_weight_matching(g, g.ep.w, edges=True)
    chosen = [i for i in range(len(pairs)) if m.a[i]]
    ends = [v for i in chosen for v in pairs[i]]
    valid = 1.0 if len(ends) == len(set(ends)) else 0.0
    total = float(sum(best[pairs[i]] for i in chosen))
    size = float(len(chosen))
    if fn == "max_weight_matching" and weighted and not e.get("max_cardinality"):
        size = -1.0
    return [(size, total, valid)]


# ------------------------------------------------------------------ distance measures

def distance_measures(e, fx):
    fn = e["fn"]
    n = fx.n
    wt = bool(e.get("weighted"))
    pairs = list(zip(fx.src, fx.tgt))
    w = list(weights(fx))
    if e.get("weights_as") == "strength":
        keep = [i for i, x in enumerate(w) if x != 0]
        pairs, w = [pairs[i] for i in keep], [1.0 / w[i] for i in keep]
    if wt and any(x < 0 for x in w):
        # never called with a negative length: wiener_index then exhausts memory (std::bad_alloc
        # ends the process, finding F127) where the other distance functions raise
        raise ValueError("negative edge lengths: graph-tool's distance measures not called")
    g = graph_of(n, pairs, fx.directed, w=w)
    lw = g.ep.w if wt else None
    if fn in ("dm_center", "dm_periphery", "dm_barycenter"):
        f = {"dm_center": gt.center, "dm_periphery": gt.periphery, "dm_barycenter": gt.barycenter}[fn]
        return sorted(float(int(v)) for v in f(g, weights=lw))
    if fn == "dm_index":
        index = e["index"]
        f = {"wiener": gt.wiener_index, "schultz": gt.schultz_index, "gutman": gt.gutman_index,
             "hyper_wiener": gt.hyper_wiener_index,
             "harmonic_diameter": gt.harmonic_diameter}.get(index)
        if index == "global_efficiency":
            return [float(gt.global_efficiency(g, weight=lw))]
        return [float(f(g, weights=lw))]
    if fn == "dm_local_efficiency":
        # the mean over the nodes of graph-tool's local efficiency of every node
        if n == 0:
            raise unit.Declined("no nodes")
        return [float(np.mean(gt.local_efficiency(g, weight=lw).a[:n]))]
    if fn == "dm_closeness_vitality":
        return [float(x) for x in gt.closeness_vitality(g, weight=lw).a[:n]]
    return None


# ------------------------------------------------------------------ cycles

def canonical(cycle, directed):
    """From its lowest node, an undirected one towards the lower of that node's two neighbours."""
    i = cycle.index(min(cycle))
    c = cycle[i:] + cycle[:i]
    return tuple(c if directed or len(c) < 3 or c[1] < c[-1] else c[:1] + c[:0:-1])


def circuits(fx, longest=0):
    """graph-tool's circuits (of at most `longest` nodes, 0: of any length), each once as its nodes. graph-tool gives a
    circuit for each choice among parallel edges, so it is asked for the graph with every edge once, loops kept, and
    then for the undirected pairs that parallel edges join, two edges each, which are the cycles of two nodes."""
    ties = [(a, b) if fx.directed else (min(a, b), max(a, b)) for a, b in zip(fx.src, fx.tgt)]
    times = Counter(ties)
    once = list(times)
    twice = [] if fx.directed else [p for p in once if p[0] != p[1] and times[p] > 1]
    found = [c for pairs, most in ((once, longest), (twice * 2, 2)) if pairs
             for c in gt.all_circuits(graph_of(fx.n, pairs, fx.directed), max_length=most)]
    return sorted({canonical([int(v) for v in c], fx.directed) for c in found})


def cycles(e, fx):
    fn = e["fn"]
    if fn == "simple_cycles":
        if fx.name in e.get("skip", ()):
            raise unit.Declined("too many cycles to list")
        found = circuits(fx, e.get("length_bound", 0))
        return sets_digest(found) if e.get("form") == "sets_digest" else found
    if fn == "girth":
        # the multigraph: a self-loop is a cycle of length 1, parallel edges one of length 2
        g = graph_of(fx.n, list(zip(fx.src, fx.tgt)), fx.directed)
        gi = gt.girth(g)
        return [-2.0 if math.isinf(gi) else float(gi)]
    return None


AREA_FN = {"connectivity": connectivity, "cores": cores, "isomorphism": isomorphism, "walks": walks,
           "matching": matching, "distance_measures": distance_measures, "cycles": cycles}


def compute(variant, spec, fx):
    e = spec["params"]
    if e["fn"].startswith("paths_"):
        return paths(e, fx)
    values = AREA_FN[AREA_OF[variant]](e, fx)
    return objects.of_fixture(spec, fx, values) if spec.get("object") and values is not None else values


def version() -> str:
    return f"graph-tool {gt.__version__}"


cell = cell_of(compute)


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
