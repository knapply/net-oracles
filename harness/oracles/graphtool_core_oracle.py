#!/usr/bin/env python3
# oracle-env: graph-tool
# oracle-entries: graphtool in core descriptive topography spectral subgroups roles trees flow assortativity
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
from runner import objects  # noqa: E402
from spectral_radius import spectral_radius  # noqa: E402

ORACLE = "graphtool"
MISSING = NA        # no value at a node (unreachable from the start), as the trees oracles
AREA = ("core", "descriptive", "topography", "spectral", "subgroups", "roles", "trees", "flow",
        "assortativity")
EPS = 1e-15
MAX_ITER = 1000000     # a power iteration can stall a few ulps above EPS: it then stops here
gt.openmp_set_num_threads(1)

HITS_ITER = 200000     # as the limit networkx's hits is given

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


def pair_counts(g, at_source, at_target):
    """How many arcs go from a vertex with one integer property to a vertex with another: graph-tool's
    corr_hist with one bin per value (an undirected edge from each of its ends)."""
    bins = [np.arange(int(p.a.max()) + 2) for p in (at_source, at_target)]
    return np.asarray(gt.corr_hist(g, at_source, at_target, bins=bins, float_count=False)[0], dtype=float)


def mixing_table(fx, e):
    """mixing_matrix: the counts between the values of dim1 and dim2. With one attribute an
    undirected network's table is folded into its upper triangle, as the entry's layout is; the
    counts are graph-tool's."""
    n, direction = fx.n, e.get("direction", "all")
    same = "dim2" not in e

    def property_of(g, name):
        return g.new_vp("int", vals=[int(x) for x in node_rule(name, n)])
    g = build(fx, directed=False) if direction == "all" and not same else build(fx)
    d1 = property_of(g, e["dim1"])
    d2 = d1 if same else property_of(g, e["dim2"])
    if fx.directed and direction == "in" and not same:
        return pair_counts(g, d2, d1)               # the sender's group by the receiving node
    m = pair_counts(g, d1, d2)
    if same and not fx.directed:
        return np.triu(m) + np.tril(m, -1).T
    return m.T if same and direction == "in" else m


def ei_from_table(m, scope, groups):
    """(E - I) / (E + I) from a row of the mixing table, the entry's reading of it."""
    out = []
    for i, row in enumerate(m):
        inside = row[i if scope == "group" else groups[i]]
        outside = row[i + 1:].sum() if scope == "group" else row.sum() - inside
        out.append((outside - inside) / (outside + inside) if inside + outside else math.nan)
    return out


def leaving(fx, e):
    """The arcs an assortativity entry counts, an undirected edge as one arc each way (a loop
    once): `subset`, those that leave an even node; keep both_ends, those between two."""
    out = []
    for a, b in zip(fx.src, fx.tgt):
        out += [(a, b)] if fx.directed or a == b else [(a, b), (b, a)]
    both = e.get("keep") == "both_ends"
    return [(a, b) for a, b in out if not e.get("subset") or (a % 2 == 0 and (b % 2 == 0 or not both))]


def degree_mixing(fx, e):
    """The (degree, degree) pairs of those arcs: degrees from the whole network, counts by corr_hist."""
    g = build(fx)
    kinds = (e.get("x", "out"), e.get("y", "in")) if fx.directed else ("out", "out")
    h = build(fx, edges=[(a, b, 1.0) for a, b in leaving(fx, e)], directed=True)
    if h.num_edges() == 0:
        return []
    x, y = (h.new_vp("int", vals=g.degree_property_map(k).a[:fx.n]) for k in kinds)
    m = pair_counts(h, x, y)
    return [(i, j, m[i, j]) for i, j in zip(*np.nonzero(m))]


def neighbour_degrees(fx, e):
    """The mean degree at the far end of the edges at each node (avg_nbr_deg) or at the nodes of
    each degree (avg_deg_conn), by avg_neighbor_corr with one bin per node or degree; every edge
    is weighed by its weight where the entry says so. An undirected graph is given as it is; a directed one as the
    arcs from the node to its neighbour: from its tail (source out), its head (in) or both. The entries of the edges
    that leave an even node need arcs of an undirected graph too, each edge from both ends: it has no edge that
    leaves one end only. A bin without
    edges is written as graph-tool gives it."""
    per_node = e["fn"] == "avg_nbr_deg"
    kinds = [e.get(k, "out" if per_node else "in+out") if fx.directed else "in+out" for k in ("source", "target")]
    whole = build(fx)
    name = {"out": "out", "in": "in", "in+out": "total" if fx.directed else "out"}
    near, far = (whole.degree_property_map(name[k]).a[:fx.n] for k in kinds)
    arcs = []
    for a, b, w in zip(fx.src, fx.tgt, weights(fx)):
        arcs += [(a, b, w)] if "out" in kinds[0] else []
        arcs += [(b, a, w)] if "in" in kinds[0] else []
    nodes = [v for v in range(fx.n) if v % 2 == 0 or not e.get("subset")]
    if fx.directed or e.get("subset"):
        g = build(fx, edges=[x for x in arcs if x[0] % 2 == 0 or not e.get("subset")], directed=True)
    else:
        g = whole
    at = g.new_vp("int", vals=range(fx.n) if per_node else near)
    to = g.new_vp("int", vals=far)
    here = nodes if per_node else sorted({int(near[v]) for v in nodes})
    if g.num_edges() == 0:
        raise unit.Declined("no edges: there is no neighbour to average over")
    mean = gt.avg_neighbor_corr(g, at, to, bins=np.arange(max(here) + 2),
                                weight=g.ep.weight if e.get("weighted") else None)[0]
    if len(mean) <= max(here):
        raise unit.Declined("graph-tool gives no number for the last bin")
    used = {int(at[v]) for v in nodes if g.vertex(v).out_degree()}
    if not all(math.isfinite(mean[k]) for k in used):
        raise unit.Declined("the weights at some degree add up to 0: a mean of nothing")
    return [float(mean[k]) if per_node else (k, float(mean[k])) for k in here]


def centralization(fx, e):
    """The sum of the differences from the largest score, of graph-tool's closeness or eigenvector
    centrality, over the divisor the entry states, the largest sum a network of n nodes has. The
    closeness is the entry's: no value, or 0, where a node does not reach every other."""
    n = fx.n
    if n < (2 if fx.directed and e.get("unreachable") == "zero" else 3):
        return math.nan                     # the divisor is 0
    if e["fn"] == "centralization_eigenvector":
        g = build(fx, directed=False)
        if not g.num_edges():       # graph-tool 4.6 gives an arbitrary vector there (finding F406)
            raise unit.Declined("no edges: no leading eigenvector")
        part, sizes = gt.label_components(g)
        lead = sorted((float(gt.eigenvector(gt.GraphView(g, vfilt=part.a == c), epsilon=EPS, max_iter=MAX_ITER)[0])
                       for c, size in enumerate(sizes) if size > 1), reverse=True)
        if len(lead) > 1 and lead[0] - lead[1] <= 1e-8 * lead[0]:
            raise unit.Declined("two components share the leading eigenvalue: no one vector")
        _lam, x = gt.eigenvector(g, epsilon=EPS, max_iter=MAX_ITER)
        c = np.array(x.a[:n], dtype=float)
        if c.sum() < 0:
            c = -c          # an eigenvector's sign is free: the one whose entries sum to >= 0
        return float((1 - c / c.max()).sum() / (n - 2))
    g = build(fx, edges=simple_edges(fx))
    c = vals(gt.closeness(g, norm=True), n)
    reached = gt.count_reachable(g).a[:n]
    zero = e.get("unreachable") == "zero"
    if not zero and min(reached) < n:
        return math.nan                     # some node does not reach every other
    c = [x if r == n else 0.0 for x, r in zip(c, reached)]
    if not fx.directed:
        top = (n - 1) * (n - 2) / (2 * n - 3)
    elif zero:
        top = n - 1
    else:
        top = math.fsum(1 - 2 * (n - 1) / ((i + 1) * (2 * n - 2 - i)) for i in range(1, n))
    return math.fsum(max(c) - x for x in c) / top


def topological(fx, fn):
    """Of the entry's acyclic network: graph-tool's topological generation of each node; the topological order that
    takes the largest free number first; or the order it gives unasked, on a network that has no other."""
    arcs = list(dict.fromkeys((a, b) for a, b in zip(fx.src, fx.tgt) if a < b))
    g = build(fx, edges=[(a, b, 1.0) for a, b in arcs], directed=True)
    if fn == "generations":
        return [int(k) for k in gt.topological_generations(g).a[:fx.n]]
    if fn == "lexicographic":               # the largest number first: the smallest, with the nodes numbered from the other end
        end = fx.n - 1
        g = build(fx, edges=[(end - a, end - b, 1.0) for a, b in arcs], directed=True)
        return [end - int(v) for v in gt.topological_sort(g, lexicographic=True)]
    order = [int(v) for v in gt.topological_sort(g, lexicographic=False)]
    if fn == "topological_sort" and not set(zip(order, order[1:])) <= set(arcs):
        raise unit.Declined("more than one topological order: which is given is a choice of the tool")
    return order


def spanning_edges(fx, e):
    """The edges of graph-tool's minimum spanning forest as (u, v, weight). Where the entry fixes the choice among equal
    weights by an order of the edges (nx_order), an edge weighs its place in that order, so no two weigh the same."""
    w = [float(x) for x in (fx.weights if e.get("weighted") and fx.weighted else [1.0] * len(fx.src))]
    key = w
    if e.get("nx_order"):
        near = [{} for _ in range(fx.n)]
        for i, (a, b) in enumerate(zip(fx.src, fx.tgt)):
            near[a].setdefault(b, []).append(i)
            if a != b:
                near[b].setdefault(a, []).append(i)
        order = [i for a, row in enumerate(near) for b, ids in row.items() if b >= a for i in ids]
        order.sort(key=lambda i: -w[i] if e.get("maximum") else w[i])
        key = [0.0] * len(w)
        for place, i in enumerate(order):
            key[i] = float(place + 1)
    g = build(fx, directed=False)
    tree = gt.minimum_spanning_tree(g, weights=g.new_ep("double", vals=key))
    return [(min(a, b), max(a, b), w[i]) for i, (a, b) in enumerate(zip(fx.src, fx.tgt)) if tree.a[i]]


def hits(fx, e):
    """graph-tool's authority or hub scores, in the entry's scale. It counts an undirected loop twice; for the entries
    that count it once an undirected network is given as arcs, each edge as two and a loop as one."""
    arcs = None
    if not fx.directed and e["loops"] == "once":
        arcs = [(a, b, 1.0) for u, v in zip(fx.src, fx.tgt) for a, b in dict.fromkeys(((u, v), (v, u)))]
    g = build(fx, edges=arcs, directed=fx.directed or arcs is not None)
    if not g.num_edges():
        raise unit.Declined("no edges: 0 / 0")
    _value, authority, hub = gt.hits(g, epsilon=EPS, max_iter=HITS_ITER)
    x = np.array((hub if e["which"] == "hubs" else authority).a[:fx.n], dtype=float)
    x = -x if x.sum() < 0 else x
    if x.min() < -1e-9 * x.max():       # graph-tool starts from random numbers of both signs, and keeps what several leading vectors leave of them
        raise unit.Declined("scores below 0: the largest singular value is repeated, and graph-tool's start decides the vector")
    return [float(v) for v in x / (x.max() if e["scale"] == "max" else x.sum())]


def compute(variant, spec, fx):
    values = answer(spec, fx)
    return objects.of_fixture(spec, fx, values) if spec.get("object") and values is not None else values


def answer(spec, fx):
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
        if fn == "average_clustering" and e.get("undefined") == "nan":
            # graph-tool writes 0 at a node with fewer than two neighbours: the mean over the others
            nbrs = [set() for _ in range(n)]
            for a, b, _w in simple_edges(fx, undirected=True):
                nbrs[a].add(b)
                nbrs[b].add(a)
            kept = [x for v, x in enumerate(c) if len(nbrs[v] - {v}) >= 2]
            if not kept:
                raise unit.Declined("no node with two neighbours: a mean of nothing")
            return [sum(kept) / len(kept)]
        if fn == "average_clustering":
            if n == 0:
                raise unit.Declined("no nodes")
            return [sum(c) / n]
        return c
    if fn == "distances":
        return [tuple(r) for r in distance_matrix(fx, e)]
    if fn in ("mean_distance", "diameter", "eccentricity", "radius"):
        mode = e.get("mode", "out")
        h, w = lengths(view(fx, mode), e)
        if n == 0:
            raise unit.Declined("no nodes")
        # epsilon, 1e-8 unless given, is the relative error graph-tool may leave (documented); 0 asks for the distance itself
        if fn == "eccentricity":
            return vals(gt.eccentricity(h, weights=w, epsilon=0), n)
        if fn == "radius":
            return [float(gt.radius(h, weights=w, epsilon=0)[0])]
        if not e.get("unconnected", True) and not connected(h, fx.directed and mode != "all"):
            return [math.inf]
        if fn == "diameter":
            return [float(gt.diameter(h, weights=w, epsilon=0)[0])]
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
        c = vals(gt.closeness(h, weight=w, norm=bool(e.get("normalized")), harmonic=fn == "harmonic"), n)
        # A node that reaches others only at distance 0 (ties of length 0) has a sum of 0 and no
        # reciprocal; graph-tool gives Infinity there, NetworKit and NetworkX 0, and the definition no value.
        # (With norm = True a node that reaches no other is 0/0, nan, not Infinity.)
        zero_sum = fn == "closeness" and wt and e.get("normalized") and any(np.isinf(c))
        return None if zero_sum else c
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
        lam = spectral_radius(gt.adjacency(g, weight=g.ep.weight if wt else None).toarray())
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
    if fn == "mixing_matrix":
        return [tuple(r) for r in mixing_table(fx, e)] if n else []
    if fn == "ei_index" and e.get("counting") == "homophily":
        if n == 0:
            return []
        scope, same = e["scope"], {"dim1": e["groups"]}
        table = mixing_table(fx, same if scope == "group" else {"dim1": "id", "dim2": e["groups"]})
        return ei_from_table(table, scope, [int(x) for x in node_rule(e["groups"], n)])
    if fn == "mixing" and e.get("kind") == "degree" and not wt:
        return degree_mixing(fx, e)
    if fn in ("avg_deg_conn", "avg_nbr_deg"):
        return neighbour_degrees(fx, e) if n else []
    if fn == "centralization_eigenvector" or (
            fn == "centralization" and e["measure"] == "closeness" and e.get("mode") == "out"):
        c = centralization(fx, e)
        return None if c is None else [c]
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
    if fn in ("topological_sort", "lexicographic", "generations"):
        return topological(fx, fn)
    if fn in ("spanning_tree", "spanning_forest"):
        return spanning_edges(fx, e)
    if fn == "hits":
        return hits(fx, e)
    if fn == "centralization" and e["measure"] == "betweenness":
        g = build(fx)
        return [float(gt.central_point_dominance(g, gt.betweenness(g, norm=True)[0]))]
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



def flow_value(arcs, res, *sides):
    """The flow over the arcs that leave a set with the source and without the sink, less that over those that enter it: the
    same for every such set. An arc's flow is its capacity less its residual, which has lost the digits below the last
    place of the capacity unless the arc is empty or full, so of `sides` the set that has lost the least is read: 45312.6 out
    of the source in one arc give 0.0034563460431 for the flow 0.00345634604 (fuzz seed 20261226000, s019_isolates). Two sets
    that differ by more than the roundings of their arcs, one for each push over an arc, are no flow, and the first is read."""
    read = []
    for some in sides:
        over = [(1 if a in some else -1, x, r) for (a, b, x), r in zip(arcs, res) if (a in some) != (b in some)]
        read.append((math.fsum(sign * (x - r) for sign, x, r in over), math.fsum(math.ulp(x) for _s, x, r in over if 0 < r < x)))
    room = len(arcs) * math.fsum(lost for _v, lost in read) + len(arcs) * math.ulp(max(abs(v) for v, _l in read))
    if max(v for v, _l in read) - min(v for v, _l in read) > room:
        return float(read[0][0])
    return float(min(read, key=lambda x: x[1])[0])


def flow(fx, e, fn):
    """Maximum flow from 0 to n - 1 (or from {0, 1} to {n - 2, n - 1} through a super-source and
    super-sink joined by arcs of twice the capacity at the terminal, or 1, which no cut reaches: one of the total
    capacity would leave the flow the rounding of that total) by
    gt.push_relabel_max_flow; self-loops dropped, parallel arcs kept, undirected edges as an arc
    each way (the function raises on an undirected graph), capacities the weights or 1. The cut sides: gt.minimum_st_cut from the source (the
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
        s, t, total = n, n + 1, n + 2
        arcs += [(s, v, 2 * sum(c for a, _, c in arcs if a == v) or 1.0) for v in (0, 1)] + [
            (v, t, 2 * sum(c for _, b, c in arcs if b == v) or 1.0) for v in (n - 2, n - 1)]
    g = gt.Graph(directed=True)
    g.add_vertex(total)
    g.add_edge_list([(a, b) for a, b, _ in arcs])
    c = g.new_ep("double", vals=[x for _, _, x in arcs])
    res = gt.push_relabel_max_flow(g, g.vertex(s), g.vertex(t), c)
    if fn == "max_flow":
        ends = ({0, 1, s}, set(range(total)) - {n - 2, n - 1, t}) if multi else ({s}, set(range(total)) - {t})
        side = gt.minimum_st_cut(g, g.vertex(s), c, res).a
        return [flow_value(arcs, res.a, *ends, {v for v in range(total) if side[v]})]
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
