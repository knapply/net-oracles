#!/usr/bin/env python3
# oracle-env: graph-tool
# oracle-entries: graphtool in core descriptive topography spectral subgroups roles trees flow
"""Golden values from graph-tool (Peixoto 2014, `peixoto2014graphtool`) for the core measures:
degree and strength, betweenness (node and edge), the triad census, reciprocity, clustering and
transitivity, shortest-path distances and what is read from them (mean distance, diameter,
eccentricity, radius, reachability), cut points and bridges, components, closeness and harmonic
closeness, eigenvector, PageRank and Katz centrality, degree, nominal and scalar assortativity,
k-cores, maximal cliques and the clique number, modularity, spanning-forest weights, the DAG test,
transitive closures and reductions, dominators and dominance frontiers, maximum flows and minimum
cuts. graph-tool is run as a black box (LGPL: only its public
documentation is read), with the calls written in each entry's `graphtool` block.

    $NETORACLES_ORACLE_ENVS/graph-tool/bin/python oracles/graphtool_core_oracle.py

Runs on the heavy runner pool with the explicit conda lock of the graph-tool environment
(tools/locks/graph-tool.conda.lock); there is no Windows build of graph-tool. The stochastic block
model and the epidemics stay in graphtool_oracle.py, so their goldens are not rerun when an entry
here changes (the `in AREA ...` of the oracle-entries line: each script hashes only the entries of
its own areas).

Every fixture is loaded as a graph-tool multigraph: one vertex per node, the edges added in
fixture order (parallel edges and self-loops kept, edge i of the graph is row i of edges.csv),
the weights in an edge property `weight`. Measures defined on the simple graph are computed on a
graph built from the simple reading the entry names (simple_edges), never by editing values.
Iterative measures run with epsilon 1e-15 and an iteration limit of 10^6 (MAX_ITER), on one
OpenMP thread.
"""

from __future__ import annotations

import math
import sys

import graph_tool.all as gt
import numpy as np

from tool_common import cell_of, node_rule, simple_edges, weights  # noqa: I001
from common import NA  # noqa: E402
import unit  # noqa: E402

ORACLE = "graphtool"
MISSING = NA        # no value at a node (unreachable from the start), as the trees oracles
AREA = ("core", "descriptive", "topography", "spectral", "subgroups", "roles", "trees", "flow")
EPS = 1e-15
MAX_ITER = 1000000     # a power iteration can stall a few ulps above EPS: it then stops here
gt.openmp_set_num_threads(1)

TRIADS = ["003", "012", "102", "021D", "021U", "021C", "111D", "111U",
          "030T", "030C", "201", "120D", "120U", "120C", "210", "300"]


def build(fx, *, edges=None, directed=None, reverse=False, weighted=True):
    """The fixture as a graph-tool graph (edge i = edges[i]), weights in g.ep.weight."""
    directed = fx.directed if directed is None else directed
    if edges is None:
        edges = list(zip(fx.src, fx.tgt, weights(fx)))
    g = gt.Graph(directed=directed)
    g.add_vertex(fx.n)
    if reverse:
        edges = [(b, a, w) for a, b, w in edges]
    w = g.new_ep("double")
    if edges:
        g.add_edge_list([(a, b, x) for a, b, x in edges], eprops=[w])
    g.ep.weight = w
    return g


def lengths(g, e):
    """The edge lengths an entry asks for: the weights, their inverses (weights_as: strength;
    an edge of weight 0 is never on a path and is filtered out), or none (every edge length 1)."""
    if not e.get("weighted"):
        return g, None
    if e.get("weights_as") == "strength":
        keep = g.new_ep("bool", vals=g.ep.weight.a != 0)
        h = gt.GraphView(g, efilt=keep)
        inv = h.new_ep("double")
        inv.a = np.where(g.ep.weight.a != 0, 1.0 / np.where(g.ep.weight.a != 0, g.ep.weight.a, 1.0), 0.0)
        return h, inv
    return g, g.ep.weight


def vals(p, n):
    return [float(x) for x in p.a[:n]]


def view(fx, mode, *, edges=None):
    """The graph of a path measure in `mode`: out (as given), in (arcs reversed) or all
    (directed arcs read without direction)."""
    if fx.directed and mode == "all":
        return build(fx, edges=edges, directed=False)
    return build(fx, edges=edges, reverse=fx.directed and mode == "in")


def negative(w):
    return w is not None and bool((w.fa < 0).any())


def distance_matrix(fx, e):
    """All-pairs distances by shortest_distance (BFS, or Johnson with the weights as lengths);
    a pair without a path is the type's largest value (inf for float lengths), written inf."""
    h, w = lengths(view(fx, e.get("mode", "out")), e)
    if fx.n == 0:
        return []
    d = gt.shortest_distance(h, weights=w, negative_weights=negative(w))
    out = []
    for v in range(fx.n):
        row = np.array(d[v].a[:fx.n], dtype=float)
        # no path: the largest int32 without lengths; with float lengths the all-pairs search
        # writes the largest finite double (the single-source search writes inf)
        row[row >= (np.iinfo(np.int32).max if w is None else np.finfo(float).max)] = math.inf
        out.append(row)
    return out


def connected(h, directed):
    """Whether every vertex reaches every other (strongly, for a directed graph)."""
    if h.num_vertices() == 0:
        return True
    _c, hist = gt.label_components(h, directed=directed)
    return len(hist) == 1


def spectral_radius(g, weighted):
    """The largest modulus of an eigenvalue of graph-tool's adjacency matrix of g."""
    if g.num_vertices() == 0:
        return 0.0
    # The largest over the strong components of their own spectral radii: the adjacency matrix is
    # block triangular in them, and a leading eigenvalue that two components share forms a Jordan
    # block in the whole matrix, whose eigenvalues a dense solver returns only to about 1e-8.
    a = gt.adjacency(g, weight=g.ep.weight if weighted else None).toarray()
    comp = np.array(gt.label_components(g, directed=g.is_directed())[0].a[:g.num_vertices()])
    best = 0.0
    for c in np.unique(comp):
        idx = np.flatnonzero(comp == c)
        best = max(best, float(max(abs(np.linalg.eigvals(a[np.ix_(idx, idx)])))))
    return best


def compute(variant, spec, fx):
    e = spec["params"]
    fn = e["fn"]
    n = fx.n
    wt = bool(e.get("weighted"))

    if fn == "degree":
        g = build(fx)
        if not e.get("loops", True):
            g = gt.GraphView(g, efilt=g.new_ep("bool", vals=[a != b for a, b in zip(fx.src, fx.tgt)]))
        vs = np.arange(n)
        mode = e["mode"]
        if mode == "out":
            return [float(x) for x in g.get_out_degrees(vs)]
        if mode == "in":
            return [float(x) for x in g.get_in_degrees(vs)]
        return [float(x) for x in g.get_total_degrees(vs)]
    if fn == "strength":
        g = build(fx)
        return [float(x) for x in g.get_total_degrees(np.arange(n), eweight=g.ep.weight)]
    if fn in ("betweenness", "edge_betweenness"):
        g = build(fx)
        h, w = lengths(g, e)
        vb, eb = gt.betweenness(h, weight=w, norm=bool(e.get("normalized")))
        if fn == "betweenness":
            return vals(vb, n)
        return [float(x) for x in eb.a[:len(fx.src)]]
    if fn == "triad_census":
        c = gt.triad_census(build(fx))
        return [float(c[t]) for t in TRIADS]
    if fn == "reciprocity":
        if e.get("mode") != "default":
            return None
        g = build(fx, edges=simple_edges(fx))
        return [gt.edge_reciprocity(g)]
    if fn == "transitivity":
        g = build(fx, edges=simple_edges(fx, undirected=True), directed=False)
        return [gt.global_clustering(g)[0]]
    if fn in ("clustering", "average_clustering"):
        kind = e.get("weighting", "none")
        if kind == "none":
            g = build(fx, edges=simple_edges(fx, undirected=True), directed=False)
            c = vals(gt.local_clustering(g), n)
        else:
            g = build(fx)
            c = vals(gt.local_clustering(g, weight=g.ep.weight, weight_type=kind), n)
        if e.get("undefined") == "nan":
            # graph-tool writes 0 at a node with fewer than two neighbours (its convention, the
            # entry's `undefined: zero`); where the entry leaves the coefficient undefined it is
            # nan there, so the node is marked from the neighbour count, never from its value
            nbrs = [set() for _ in range(n)]
            for a, b, _w in simple_edges(fx, undirected=True):
                nbrs[a].add(b)
                nbrs[b].add(a)
            c = [x if len(nbrs[v] - {v}) >= 2 else math.nan for v, x in enumerate(c)]
            if fn == "average_clustering":
                kept = [x for x in c if not math.isnan(x)]
                return [sum(kept) / len(kept) if kept else math.nan]
            return c
        if fn == "average_clustering":
            return [sum(c) / n] if n else None
        return c
    if fn == "distances":
        return [tuple(r) for r in distance_matrix(fx, e)]
    if fn in ("mean_distance", "diameter", "eccentricity", "radius"):
        mode = e.get("mode", "out")
        h, w = lengths(view(fx, mode), e)
        if n == 0:
            return None
        if fn == "eccentricity":
            return vals(gt.eccentricity(h, weights=w), n)
        if fn == "radius":
            return [float(gt.radius(h, weights=w)[0])]
        if not e.get("unconnected", True) and not connected(h, fx.directed and mode != "all"):
            return [math.inf]
        if fn == "diameter":
            return [float(gt.diameter(h, weights=w)[0])]
        if negative(w):
            # average_shortest_path_length does not return on an undirected graph with an edge
            # of negative weight (the other distance functions raise); never called there
            raise ValueError("negative edge lengths: average_shortest_path_length not called")
        return [float(gt.average_shortest_path_length(h, weights=w))]
    if fn == "reachability":
        mode = e.get("mode", "out")
        g = view(fx, mode)
        return [float(x) - 1 for x in gt.count_reachable(g).a[:n]]
    if fn == "cut_points":
        g = build(fx, directed=False)
        _comp, art, _nc = gt.label_biconnected_components(g)
        return [float(v) for v in range(n) if art[v]]
    if fn == "bridges":
        g = build(fx, directed=False)
        br = gt.find_bridges(g)
        return sorted({(min(a, b), max(a, b)) for i, (a, b) in enumerate(zip(fx.src, fx.tgt))
                       if br.a[i]})
    if fn == "components":
        g = build(fx)
        comp, _hist = gt.label_components(g, directed=e["kind"] == "strong" if fx.directed else None)
        return vals(comp, n)
    if fn in ("closeness", "harmonic"):
        if e.get("simple") or e.get("symmetrize"):
            return None
        if fn == "closeness" and e.get("unreachable") != "ignore":
            return None
        h, w = lengths(view(fx, e.get("mode", "out")), e)
        c = gt.closeness(h, weight=w, norm=bool(e.get("normalized")), harmonic=fn == "harmonic")
        return vals(c, n)
    if fn == "eigenvector":
        if e.get("simple") or e.get("symmetrize"):
            return None
        # graph-tool's adjacency matrix has A[i, j] = 1 for the arc j -> i, so its leading
        # eigenvector sums the scores a node receives: the entry's mode "in" as given
        mode = e.get("mode", "in")
        g = build(fx, directed=fx.directed and mode != "all", reverse=fx.directed and mode == "out")
        _lam, x = gt.eigenvector(g, weight=g.ep.weight if wt else None, epsilon=EPS, max_iter=MAX_ITER)
        x = np.array(x.a[:n], dtype=float)
        if x.sum() < 0:
            x = -x          # an eigenvector's sign is free: the one whose entries sum to >= 0
        top = x.max() if e.get("scale") == "max" else np.linalg.norm(x)
        return [float(v) for v in (x / top if top else x)]
    if fn == "pagerank":
        if e.get("dangling") == "uniform":
            return None
        g = build(fx, directed=e.get("directed", True) and fx.directed)
        pers = None
        if e.get("personalization"):
            p = np.array(node_rule(e["personalization"], n))
            pers = g.new_vp("double", vals=p / p.sum())
        pr = gt.pagerank(g, damping=e.get("damping", 0.85), pers=pers,
                         weight=g.ep.weight if wt else None, epsilon=EPS, max_iter=MAX_ITER)
        return vals(pr, n)
    if fn == "katz":
        if e.get("mode", "in") != "in":
            return None
        g = build(fx)
        if e.get("loops") == "ignore":
            g = gt.GraphView(g, efilt=g.new_ep("bool", vals=[a != b for a, b in zip(fx.src, fx.tgt)]))
        lam = spectral_radius(g, wt)
        alpha = e["alpha_fraction"] / lam if lam > 0 else e["alpha_fraction"]
        beta = None
        if isinstance(e.get("beta"), str):
            beta = g.new_vp("double", vals=node_rule(e["beta"], n))
        x = gt.katz(g, alpha=alpha, beta=beta, weight=g.ep.weight if wt else None, epsilon=EPS, max_iter=MAX_ITER,
                    norm=bool(e.get("normalized", True)))
        return vals(x, n)
    if fn in ("assortativity_degree", "assortativity_nominal", "assortativity_values"):
        if e.get("normalized") is False:
            return None
        g = build(fx, directed=fx.directed and e.get("directed", True))
        if fn == "assortativity_nominal":
            t = g.new_vp("int", vals=[int(x) for x in node_rule(e["types"], n)])
            return [gt.assortativity(g, t, eweight=g.ep.weight if wt else None)[0]]
        if fn == "assortativity_values":
            if e.get("values_in"):
                return None
            t = g.new_vp("double", vals=node_rule(e["values"], n))
            return [gt.scalar_assortativity(g, t)[0]]
        if g.is_directed() or wt:
            # one degree for both ends of an arc (Newman's directed coefficient pairs the source's
            # out-degree with the target's in-degree), and edge weights weigh the pairs rather
            # than give strengths: neither is the entry's quantity
            return None
        return [gt.scalar_assortativity(g, "total")[0]]
    if fn == "coreness":
        g = build(fx)
        mode = {"all": "total", "out": "out", "in": "in"}[e["mode"]]
        return vals(gt.kcore_decomposition(g, mode=mode), n)
    if fn in ("max_cliques", "clique_number"):
        g = build(fx, edges=simple_edges(fx, undirected=True), directed=False)
        if fn == "clique_number":
            return [float(gt.clique_number(g))]
        cl = [tuple(sorted(int(v) for v in c)) for c in gt.maximal_cliques(g)]
        return [c for c in cl if len(c) >= e.get("min_size", 0)]
    if fn == "modularity":
        g = build(fx)
        b = g.new_vp("int", vals=[int(x) for x in node_rule(e["partition"], n)])
        return [gt.modularity(g, b, gamma=e.get("resolution", 1.0), weight=g.ep.weight if wt else None)]
    if fn == "spanning_weight":
        g = build(fx, directed=False)
        m = len(fx.src)
        w = np.array(g.ep.weight.a[:m] if e.get("weighted") and fx.weighted else np.ones(m), dtype=float)
        key = g.new_ep("double", vals=-w if e.get("maximum") else w)
        tree = gt.minimum_spanning_tree(g, weights=key)
        return [float(sum(w[i] for i in range(m) if tree.a[i]))]
    if fn == "is_dag":
        return [1.0 if gt.is_DAG(build(fx)) else 0.0]
    if fn == "closure":
        reflexive = {"cycles": False, "never": None, "always": True}[e["reflexive"]]
        tc = gt.transitive_closure(build(fx), reflexive=reflexive)
        return sorted({(int(a), int(b)) for a, b in tc.iter_edges()})
    if fn == "reduction":
        arcs = [(a, b) for a, b in zip(fx.src, fx.tgt) if a < b]     # the entry's DAG D
        d = build(fx, edges=[(a, b, 1.0) for a, b in arcs], directed=True)
        keep = gt.transitive_reduction(d)
        return sorted({arcs[i] for i in range(len(arcs)) if keep.a[i]})
    if fn in ("idom", "frontiers"):
        if n == 0:
            return []
        g = build(fx)
        reach = gt.label_out_component(g, g.vertex(0)).a[:n]
        if fn == "idom":
            dom = gt.dominator_tree(g, g.vertex(0)).a[:n]
            return [0.0 if v == 0 else float(dom[v]) if reach[v] else MISSING for v in range(n)]
        df = gt.dominance_frontiers(g, 0)
        return [tuple(sorted(int(x) for x in df[v])) if reach[v] else (MISSING,) for v in range(n)]
    if fn in ("max_flow", "min_cut"):
        return flow(fx, e, fn)
    return None



def flow(fx, e, fn):
    """Maximum flow from 0 to n - 1 (or from {0, 1} to {n - 2, n - 1} through a super-source and
    super-sink joined by arcs of the total capacity plus one, which no cut reaches) by
    gt.push_relabel_max_flow; self-loops dropped, parallel arcs kept, undirected edges as an arc
    each way, capacities the weights or 1. The cut sides: gt.minimum_st_cut from the source (the
    smallest source side), and the nodes that cannot reach the sink, from gt.minimum_st_cut run
    from the sink on the reversed network (the largest)."""
    n = fx.n
    multi = e.get("multi", False)
    if n < (4 if multi else 2):
        raise unit.Refused("fewer nodes than terminals: a source would be a sink, no flow problem")
    cap = list(fx.weights) if fx.weighted else [1.0] * len(fx.src)
    if any(c < 0 for c in cap):
        return None             # no flow satisfies 0 <= f <= c (declared undefined)
    arcs = [(a, b, float(c)) for a, b, c in zip(fx.src, fx.tgt, cap) if a != b]
    if not fx.directed:
        arcs += [(b, a, c) for a, b, c in arcs]
    total = n
    s, t = 0, n - 1
    if multi:
        big = sum(c for _, _, c in arcs) + 1.0
        s, t, total = n, n + 1, n + 2
        arcs += [(s, 0, big), (s, 1, big), (n - 2, t, big), (n - 1, t, big)]
    g = gt.Graph(directed=True)
    g.add_vertex(total)
    g.add_edge_list([(a, b) for a, b, _ in arcs])
    c = g.new_ep("double", vals=[x for _, _, x in arcs])
    res = gt.push_relabel_max_flow(g, g.vertex(s), g.vertex(t), c)
    if fn == "max_flow":
        f = c.a - res.a
        value = sum(f[i] for i, (a, _, _) in enumerate(arcs) if a == s) - \
            sum(f[i] for i, (_, b, _) in enumerate(arcs) if b == s)
        return [float(value)]
    if e["side"] == "smallest":
        side = gt.minimum_st_cut(g, g.vertex(s), c, res).a[:n]
        return [1.0 if side[v] else 0.0 for v in range(n)]
    back = gt.minimum_st_cut(gt.GraphView(g, reversed=True), g.vertex(t), c, res).a[:n]
    return [0.0 if back[v] else 1.0 for v in range(n)]


def version() -> str:
    return f"graph-tool {gt.__version__}"


cell = cell_of(compute)


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
