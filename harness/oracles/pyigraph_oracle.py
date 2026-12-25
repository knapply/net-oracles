#!/usr/bin/env python3
# oracle-env: pyigraph
# oracle-entries: pyigraph
"""Golden values from python-igraph (the `igraph` package on PyPI), the
Python binding of the same C core the R igraph oracle uses.

Its value is in separating binding conventions from the C core: each
variant repeats the R oracle's call (oracles/r_*.R) through the
Python binding, on the same graph built the same way, with undefined values written as
each area's markers, as the R oracle writes them. Where the
two disagree, the difference is in a binding's defaults or argument
handling, not in the core. Variants whose R call has no Python
counterpart are left out and noted at the end of the variant table below.

A second group of variants has no R call: python-igraph as a second source
for entries that NetworkX or the definition oracle alone computed
(answers/lanes.md): personalized PageRank (walks), the center and periphery
by eccentricity over the nodes each node reaches (distance_measures), the
edge betweenness of a source and target subset (centrality_extra), the end
nodes of random walks (random_walks),
betweenness over the lightest of parallel edges (topography), and the
complement with loops of the fixed graphs of derived/generators_ext.py
(written on the one fixture that carries them), the modularity matrix
(graph_matrices, spectral_matrices) and Newman's coefficient of the strengths
(assortativity, spectral).

    ~/oracle-envs/pyigraph/bin/python oracles/pyigraph_oracle.py
"""

from __future__ import annotations

import itertools
import sys
import math
import random

import igraph as ig
import numpy as np

from tool_common import cell_of, node_rule
import unit  # noqa: E402

ORACLE = "pyigraph"
SEED = 1
AREA = None


def build(fx, weighted=True):
    g = ig.Graph(n=fx.n, edges=list(zip(fx.src, fx.tgt)), directed=fx.directed)
    if fx.weighted and weighted:
        g.es["weight"] = list(fx.weights)
    return g


def simple_undirected(fx):
    g = build(fx, weighted=False)
    if g.is_directed():
        g.to_undirected(mode="collapse")
    g.simplify()
    return g


def flat(m):
    return [tuple(float(x) for x in row) for row in m]


def spectral_radius_noloops(fx):
    n = fx.n
    a = np.zeros((n, n))
    for u, v in zip(fx.src, fx.tgt):
        if u == v:
            continue
        a[u, v] += 1
        if not fx.directed:
            a[v, u] += 1
    return max(abs(np.linalg.eigvals(a))) if n else 0.0


def personalized_pagerank(fx, alpha, weighted):
    """igraph's PRPACK personalized PageRank with restart weights 2 on node 0
    and 1 on node n - 1 (one node: all on it); an undirected self-loop is two
    arc ends, parallel edges add up, as in the adjacency matrix the entries define."""
    if fx.n == 0:
        raise unit.Declined("no nodes")
    g = build(fx, weighted=weighted)
    reset = [0.0] * fx.n
    reset[0] += 2.0
    if fx.n > 1:
        reset[fx.n - 1] += 1.0
    return g.personalized_pagerank(damping=1.0 - alpha, reset=reset,
                                   weights="weight" if weighted and fx.weighted else None)


def eccentric_nodes(fx, pick):
    """Nodes whose eccentricity over the nodes they reach (igraph ignores
    unreachable nodes) is the least (center) or the largest (periphery)."""
    if fx.n == 0:
        return []
    ecc = build(fx, weighted=False).eccentricity(mode="out")
    best = pick(ecc)
    return [v for v in range(fx.n) if ecc[v] == best]


def eccentric_nodes_weighted(fx, pick):
    """As eccentric_nodes with the weights as lengths: the largest finite distance from each node in
    igraph's distances. Two eccentricities within 1e-12 of each other are one (sums of the same
    lengths added in another order)."""
    if fx.n == 0:
        return []
    d = build(fx, weighted=True).distances(mode="out", weights=list(fx.weights))
    ecc = [max(x for x in row if x != math.inf) for row in d]
    best = pick(ecc)
    return [v for v in range(fx.n) if math.isclose(ecc[v], best, rel_tol=1e-12, abs_tol=1e-12)]


def edge_betweenness_subset(fx):
    """Edge betweenness over sources v % 2 == 0 and targets v % 3 == 0
    (igraph's sources and targets), on the network with parallel edges
    collapsed and loops dropped; each input edge gets its pair's value split
    equally among the pair's parallel edges, a loop 0 (the entry's
    `parallel: collapse`)."""
    if fx.n == 0:
        return []
    def key(a, b):
        return (a, b) if fx.directed else (min(a, b), max(a, b))
    pairs = sorted({key(a, b) for a, b in zip(fx.src, fx.tgt) if a != b})
    g = ig.Graph(n=fx.n, edges=pairs, directed=fx.directed)
    src = [v for v in range(fx.n) if v % 2 == 0]
    tgt = [v for v in range(fx.n) if v % 3 == 0]
    value = dict(zip(pairs, g.edge_betweenness(directed=fx.directed, sources=src, targets=tgt)))
    mult: dict = {}
    for a, b in zip(fx.src, fx.tgt):
        mult[key(a, b)] = mult.get(key(a, b), 0) + 1
    return [0.0 if a == b else value[key(a, b)] / mult[key(a, b)] for a, b in zip(fx.src, fx.tgt)]


def automorphism_orbits(fx):
    """Orbits of the automorphism group from the generators bliss returns
    (Graph.automorphism_group), joined by union-find and numbered by first
    appearance. bliss takes simple graphs with vertex colours, so the
    multigraph is encoded: a node's colour is its number of self-loops, and
    a pair joined by k > 1 parallel edges (arcs, in a digraph) is replaced by
    a path through a new node coloured by k, above every node colour; the
    orbits of the original nodes are those of the multigraph."""
    loops = [0] * fx.n
    mult: dict = {}
    for a, b in zip(fx.src, fx.tgt):
        if a == b:
            loops[a] += 1
        else:
            key = (a, b) if fx.directed else (min(a, b), max(a, b))
            mult[key] = mult.get(key, 0) + 1
    base = max(loops, default=0) + 1
    colour = list(loops)
    edges = []
    for (a, b), k in sorted(mult.items()):
        if k == 1:
            edges.append((a, b))
        else:
            colour.append(base + k)
            m = len(colour) - 1
            edges += [(a, m), (m, b)]
    g = ig.Graph(n=len(colour), edges=edges, directed=fx.directed)
    parent = list(range(len(colour)))

    def find(v):
        while parent[v] != v:
            parent[v] = parent[parent[v]]
            v = parent[v]
        return v
    for perm in g.automorphism_group(color=colour) if fx.n else []:
        for v, w in enumerate(perm):
            a, b = find(v), find(w)
            if a != b:
                parent[max(a, b)] = min(a, b)
    label: dict = {}
    return [label.setdefault(find(v), len(label)) for v in range(fx.n)]


def n_cliques(fx, n, min_size, clans):
    """Maximal cliques (Graph.maximal_cliques) of the graph joining nodes at
    distance <= n in the undirected simple reading (Graph.neighborhood of
    order n), with at least min_size members; for n-clans, those whose
    induced subgraph is connected with diameter <= n."""
    g = ig.Graph(n=fx.n, edges=[(a, b) for a, b in zip(fx.src, fx.tgt) if a != b])
    g.simplify()
    reach = g.neighborhood(order=n)
    p = ig.Graph(n=fx.n, edges=[(v, u) for v in range(fx.n) for u in reach[v] if u > v])
    out = []
    for c in p.maximal_cliques(min=max(min_size, 0)):
        c = tuple(sorted(c))
        if clans and len(c) > 1:
            sub = g.induced_subgraph(c)
            if not sub.is_connected() or sub.diameter() > n:
                continue
        out.append(c)
    return out


_FLOW_TABLES: dict = {}


def flow_table(fx, use_weights):
    """Flow betweenness (Freeman, Borgatti and White 1991) from igraph's
    maximum flows (Graph.maxflow_value): every input edge an edge of
    capacity 1 (or its weight), parallel edges adding, loops dropped, an
    undirected edge usable both ways; removing node v sets the capacities of
    its edges to 0. Over ordered pairs in a digraph, unordered pairs in a
    graph."""
    key = (fx.name, use_weights)
    if key in _FLOW_TABLES:
        return _FLOW_TABLES[key]
    n = fx.n
    keep = [i for i, (a, b) in enumerate(zip(fx.src, fx.tgt)) if a != b]
    g = ig.Graph(n=n, edges=[(fx.src[i], fx.tgt[i]) for i in keep], directed=fx.directed)
    cap = [float(fx.weights[i]) if use_weights else 1.0 for i in keep]
    without = []
    for v in range(n):
        without.append([0.0 if v in (fx.src[i], fx.tgt[i]) else c for i, c in zip(keep, cap)])
    raw, frac, involved = [0.0] * n, [0.0] * n, [0.0] * n
    total = 0.0
    pairs = (itertools.permutations(range(n), 2) if fx.directed
             else itertools.combinations(range(n), 2))
    for i, j in pairs:
        f = g.maxflow_value(i, j, capacity=cap)
        total += f
        involved[i] += f
        involved[j] += f
        for v in range(n):
            if v in (i, j):
                continue
            lost = f - g.maxflow_value(i, j, capacity=without[v])
            raw[v] += lost
            if f > 0:
                frac[v] += lost / f
    norm = [raw[v] / (total - involved[v]) if total - involved[v] > 0 else math.nan
            for v in range(n)]
    largest = max(raw, default=0.0)
    table = {"raw": raw, "fractional": frac, "normalized": norm,
             "all_pairs": [x / total if total > 0 else math.nan for x in raw],
             "max": [x / largest if largest > 0 else math.nan for x in raw]}
    _FLOW_TABLES[key] = table
    return table


def key_player(fx, e):
    """Borgatti's (2006) key-player measures from igraph's shortest-path
    lengths (Graph.distances, Dijkstra with weights), loops dropped:
    distance-weighted fragmentation of G - S from the distances of
    Graph.induced_subgraph, distance-weighted reach and m-reach from the
    distances of G; one value per node for single sets, the maximum over
    every set of k nodes for the optimum (NaN where undefined)."""
    n = fx.n
    keep = [i for i, (a, b) in enumerate(zip(fx.src, fx.tgt)) if a != b]
    g = ig.Graph(n=n, edges=[(fx.src[i], fx.tgt[i]) for i in keep], directed=fx.directed)
    weights = [float(fx.weights[i]) for i in keep] if e.get("weighted") else None
    mode = e.get("mode", "out")
    measure = e["measure"]
    full = g.distances(weights=weights, mode=mode) if n else []

    def value(members):
        if measure == "distance_fragmentation":
            rest = [v for v in range(n) if v not in members]
            if len(rest) < 2:
                return math.nan
            ws = None
            if weights is not None:
                kept = [i for i, x in enumerate(keep)
                        if fx.src[x] not in members and fx.tgt[x] not in members]
                sub = g.subgraph_edges(kept, delete_vertices=False)
                ws = [weights[i] for i in kept]
                sub.delete_vertices(sorted(members))
            else:
                sub = g.induced_subgraph(rest)
            d = sub.distances(weights=ws, mode=mode)
            total = sum(1 / x for i, row in enumerate(d) for j, x in enumerate(row)
                        if i != j and x != math.inf)
            return 1 - total / (len(rest) * (len(rest) - 1))
        near = [min((full[i][j] for i in members), default=math.inf)
                for j in range(n) if j not in members]
        if measure == "m_reach":
            return float(sum(1 for x in near if x <= e.get("m", 1)))
        return (len(members) + sum(1 / x for x in near if x != math.inf)) / n

    if e["fn"] == "kpp_single":
        return [value({v}) for v in range(n)]
    k = int(e["k"])
    vals = [value(set(c)) for c in itertools.combinations(range(n), k)]
    vals = [x for x in vals if not math.isnan(x)]
    return [max(vals) if vals else math.nan]


def random_walk_ends(fx, weighted, walks=20000, steps=4):
    """Share of the end nodes of `walks` walks of `steps` moves from node 0 by igraph's
    random_walk (stuck = "return": a walk ends at a node with no way out). igraph is given
    the arcs as a directed graph: an undirected edge is two arcs and an undirected loop one,
    as the measure counts them (undirected, igraph would take a loop twice); arcs of weight 0
    are left out, as igraph would still take them at a node whose arcs all weigh 0. None with a
    negative weight, which igraph refuses (no transition probability)."""
    arcs, w = [], []
    for i, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        x = fx.weights[i] if weighted else 1.0
        if x == 0:
            continue       # an arc of weight 0 is never taken; a node left without arcs is a sink
        arcs.append((a, b))
        w.append(x)
        if not fx.directed and a != b:
            arcs.append((b, a))
            w.append(x)
    if weighted and any(x < 0 for x in w):
        raise unit.Declined("a negative weight is no step probability")
    g = ig.Graph(n=fx.n, edges=arcs, directed=True)
    count = [0] * fx.n
    for _ in range(walks):
        count[g.random_walk(0, steps, mode="out", stuck="return",
                            weights=w if weighted else None)[-1]] += 1
    return [c / walks for c in count]


def betweenness_lightest(fx):
    """Weighted betweenness after merging parallel edges into the lightest
    (igraph's simplify(combine_edges = 'min')), loops dropped."""
    g = build(fx)
    g.simplify(multiple=True, loops=True, combine_edges="min")
    return g.betweenness(directed=fx.directed, weights="weight")


def betweenness_of_pairs(fx, e):
    """Shortest-path betweenness over the pairs of a source set and a target set, or of the sampled
    sources and every node, with igraph's own sources and targets on the simple network (the
    lightest of parallel edges). igraph halves an undirected sum; the entry's divisor is applied
    to the whole sum, over ordered pairs: (n - 1)(n - 2) for a subset, and for k sampled sources
    k (n - 2), k - 1 in place of k at a node that is itself a source (it is never an end of its
    own paths), times (n - 1) (n - 2) when not normalized. endpoints: a path also counts at both its
    ends, added from igraph's distances, and the divisor is k (n - 1). Edges: k (n - 1), a pair's
    value in equal parts to its parallel edges."""
    n, weighted = fx.n, bool(e.get("weighted"))
    if n == 0:
        return []
    g = ig.Graph(n=n, edges=list(zip(fx.src, fx.tgt)), directed=fx.directed)
    g.es["weight"] = [float(x) for x in fx.weights] if weighted else [1.0] * len(fx.src)
    g.simplify(multiple=True, loops=True, combine_edges="min")
    w = "weight" if weighted else None
    if weighted and g.ecount() and min(g.es[w]) > 0:
        far = max((d for row in g.distances(weights=w) for d in row if d != math.inf), default=0.0)
        if min(g.es[w]) < 1e-9 * far:
            return None         # igraph takes two path lengths within 1e-10 of each other for equal
    twice = 1 if fx.directed else 2
    if "sample" in e:
        k = min(int(e["sample"]), n)
        src, tgt = random.Random(int(e["seed"])).sample(list(range(n)), k), list(range(n))
    else:
        k, src = n - 1, [v for v in range(n) if v % 2 == 0]
        tgt = [v for v in range(n) if v % 3 == 0]
    if e.get("output") == "edges":
        total = g.edge_betweenness(directed=fx.directed, weights=w, sources=src, targets=tgt)
        at = {}
        for edge, x in zip(g.get_edgelist(), total):
            at[edge if fx.directed else tuple(sorted(edge))] = twice * x / (k * (n - 1)) if n > 1 else x
        ends = [(a, b) if fx.directed else (min(a, b), max(a, b)) for a, b in zip(fx.src, fx.tgt)]
        return [at.get(p, 0.0) / ends.count(p) for p in ends]       # split among parallel edges
    total = [twice * x for x in g.betweenness(directed=fx.directed, weights=w, sources=src, targets=tgt)]
    big = n
    if e.get("endpoints"):
        for i, row in zip(src, g.distances(source=src, target=tgt, weights=w, mode="out")):
            for j, d in zip(tgt, row):
                if i != j and d != math.inf:
                    total[i] += 1
                    total[j] += 1
    else:
        big = n - 1
    if big < 2:
        return total
    out = []
    for v, x in enumerate(total):
        here = k - 1 if "sample" in e and not e.get("endpoints") and v in src else k
        if here < 1:
            return None
        out.append(x / (here * (big - 1)) if e.get("normalized") else x * big / (here * twice))
    return out


def values_assortativity(fx, e):
    """Newman's coefficient by igraph's assortativity(values, values_in) over the arcs a subset entry
    counts, an undirected edge one arc each way and a loop one: those that leave an even node, for
    keep both_ends those between two, for keep set_values those that end at a value some even node
    has. The degrees are igraph's, of the whole network."""
    g = build(fx, weighted=False)
    if e["coefficient"] == "degree":
        x, y = (g.degree(mode="out"), g.degree(mode="in")) if fx.directed else (g.degree(), g.degree())
    else:
        x = y = [(7 * v) % 5 for v in range(fx.n)]
    held = {y[v] for v in range(0, fx.n, 2)} if e.get("keep") == "set_values" else set(y)
    arcs = []
    for a, b in zip(fx.src, fx.tgt):
        arcs += [(a, b)] if fx.directed or a == b else [(a, b), (b, a)]
    arcs = [(a, b) for a, b in arcs if a % 2 == 0 and y[b] in held and (b % 2 == 0 or e.get("keep") != "both_ends")]
    if len({x[a] for a, _ in arcs}) < 2 or len({y[b] for _, b in arcs}) < 2:
        return [math.nan]                   # one value at an end: 0/0 whatever the rounding
    h = ig.Graph(n=fx.n, edges=arcs, directed=True)
    return [float(h.assortativity(x, y, directed=True))]


def complement_loops():
    from derived import generators_ext as D
    out = []
    for name, loops in D.COMPLEMENT:
        if not loops:
            continue
        n, edges, directed = D.graph(name)
        g = ig.Graph(n=n, edges=edges, directed=directed).complementer(loops=True)
        out += D.pack(n, D.normalize(g.get_edgelist(), directed))
    return out


def rich_club(g):
    """phi(k) = 2 E_k / (N_k (N_k - 1)) over the nodes of degree above k,
    for k = 0, 1, ... while at least two nodes remain (NetworkX's keys)."""
    deg = g.degree()
    out = []
    k = 0
    while sum(1 for x in deg if x > k) > 1:
        nk = sum(1 for x in deg if x > k)
        ek = sum(1 for e in g.es if deg[e.source] > k and deg[e.target] > k)
        out.append(2 * ek / (nk * (nk - 1)))
        k += 1
    return out


def rich_club_normalized(fx, e):
    """The rich-club coefficient over its mean on n_samples degree-preserving
    rewirings (Graph.rewire with q * m trials each, igraph's generator seeded
    by random.seed(7)); declined where a mean is 0."""
    import random
    g = simple_undirected(fx)
    rc = rich_club(g)
    random.seed(7)
    total = [0.0] * len(rc)
    for _ in range(int(e["n_samples"])):
        h = g.copy()
        h.rewire(n=int(e["q"]) * g.ecount(), allowed_edge_types="simple")
        for k, x in enumerate(rich_club(h)[:len(rc)]):
            total[k] += x
    mean = [t / int(e["n_samples"]) for t in total]
    if any(x == 0 for x in mean):
        raise unit.Refused("a mean of 0 over the rewired graphs: no ratio")
    return [a / b for a, b in zip(rc, mean)]


def connected_reference(g, niter):
    """A degree-preserving rewiring (Graph.rewire, 2 niter m trials) that is
    connected, redrawn up to 100 times."""
    for _ in range(100):
        h = g.copy()
        h.rewire(n=2 * niter * g.ecount(), allowed_edge_types="simple")
        if h.is_connected():
            return h
    raise RuntimeError("no connected rewiring in 100 draws")


def small_world_sigma(fx, e):
    """sigma = (C / C_r) / (L / L_r), C the transitivity and L the mean
    distance, C_r and L_r means over nrand connected rewirings; the mean of
    sigma over seeds 0 .. seeds - 1 (random.seed); declined for a disconnected
    network (no mean distance), NaN when C_r is 0."""
    import random
    g = simple_undirected(fx)
    if g.vcount() < 2 or not g.is_connected():
        raise unit.Refused("disconnected or one node: no mean distance")
    c, ell = g.transitivity_undirected(), g.average_path_length()
    vals = []
    for seed in range(int(e["seeds"])):
        random.seed(seed)
        refs = [connected_reference(g, int(e["niter"])) for _ in range(int(e["nrand"]))]
        cr = sum(h.transitivity_undirected() for h in refs) / len(refs)
        lr = sum(h.average_path_length() for h in refs) / len(refs)
        vals.append(math.nan if cr == 0 else (c / cr) / (ell / lr))
    r = sum(vals) / len(vals)
    return [r]                               # NaN written nan


def relational_compose(fx):
    """Graph.compose of the simple first graph with the second graph of
    derived/construct.py (an arc u -> w for u -> v in the first and v -> w
    in the second), distinct arcs sorted, after the node count."""
    from derived import construct as C
    g1 = ig.Graph(n=fx.n, edges=C.first(fx), directed=True)
    g2 = ig.Graph(n=fx.n, edges=C.second(fx), directed=True)
    return [(fx.n,)] + [tuple(e) for e in sorted(set(g1.compose(g2).get_edgelist()))]


def hypercube_q0():
    """Graph.Hypercube(0): the cube of dimension 0, packed as derived/implicit.py packs it."""
    from derived import implicit as D
    g = ig.Graph.Hypercube(0)
    return D.pack(g.vcount(), D.normalize(g.get_edgelist(), False))


def generator_cases(variant):
    """The fixed cases of derived/generators_ext.py through python-igraph:
    is_bigraphical (simple), Graph.Full_Citation, and
    Graph.Realize_Bipartite_Degree_Sequence(method = "largest") for the
    Gale-Ryser construction (rows longest first, joined to the columns of
    largest residual degree; columns numbered after the rows)."""
    from derived import generators_ext as D
    out = []
    if variant == "gen_bigraphical":
        return [(int(ig.is_bigraphical(r, c, multiple=False)),) for r, c in D.BIGRAPHICAL]
    if variant == "gen_full_citation":
        for n in (0, 1, 2, 5):
            for directed in (False, True):
                g = ig.Graph.Full_Citation(n, directed=directed)
                out += D.pack(n, D.normalize(g.get_edgelist(), directed))
        return out
    if variant == "gen_gale_ryser":
        for rows, columns in D.realization_cases("gale_ryser"):
            g = ig.Graph.Realize_Bipartite_Degree_Sequence(
                rows, columns, allowed_edge_types="simple", method="largest")
            out += D.pack(len(rows) + len(columns), D.normalize(g.get_edgelist(), False))
        return out
    raise ValueError(variant)


def symmetric_digraph(fx):
    """An undirected fixture as a digraph: two arcs for an edge, one for a self-loop."""
    ends = list(zip(fx.src, fx.tgt, fx.weights if fx.weighted else [1.0] * len(fx.src)))
    arcs = ends + [(b, a, w) for a, b, w in ends if a != b]
    g = ig.Graph(n=fx.n, edges=[(a, b) for a, b, _ in arcs], directed=True)
    g.es["weight"] = [float(w) for _, _, w in arcs]
    return g


def modularity_matrix(fx, weighted):
    """Graph.modularity_matrix of the fixture as it is. igraph enters an undirected self-loop twice
    in the matrix and in the degree (Newman's convention), the entries once: an undirected graph
    with loops is given as its symmetric digraph, two arcs for an edge and one for a loop, whose
    directed matrix A - k_out k_in' / m is the entries' A - k k' / 2m."""
    g, directed = build(fx), fx.directed
    if not directed and any(a == b for a, b in zip(fx.src, fx.tgt)):
        g, directed = symmetric_digraph(fx), True
    if weighted and fx.src and math.fsum(g.es["weight"]) == 0:
        return None  # k k' / 0: igraph writes infinities
    m = g.modularity_matrix(weights="weight" if weighted and fx.weighted else None, directed=directed)
    return [float(x) for row in m for x in row]


def strength_assortativity(fx):
    """Graph.assortativity with igraph's own strengths as the node values: Newman's (2003)
    coefficient of a scalar property, every edge counted once whatever its weight; the
    out-strength at the tail and the in-strength at the head of an arc when directed. An undirected
    graph is given as its symmetric digraph: igraph's undirected coefficient counts a self-loop in
    both orientations, the entries once. A self-loop counts twice in the strength of its node."""
    g = build(fx)
    if fx.directed:
        out, into, arcs = g.strength(mode="out", weights="weight"), g.strength(mode="in", weights="weight"), g
    else:
        out = into = g.strength(weights="weight")
        arcs = symmetric_digraph(fx)
    ends = [[out[a] for a, _ in arcs.get_edgelist()], [into[b] for _, b in arcs.get_edgelist()]]
    if any(not x or max(x) - min(x) <= 1e-12 * max(map(abs, x)) for x in ends):
        # no variance at one end: 0/0. Equal up to rounding only: igraph divides the rounding errors
        return [math.nan] if any(not x or max(x) == min(x) for x in ends) else None
    return [float(arcs.assortativity(out, into, directed=True))]


def compute(variant: str, spec: dict, fx):
    # python-igraph draws from Python's random module (the start vector of its eigenvector and
    # hub/authority solver): a fixed seed per cell makes a rerun write the same bytes
    random.seed(SEED)
    if variant in ("gen_bigraphical", "gen_full_citation", "gen_gale_ryser"):
        only = spec["oracles"][ORACLE].get("only_on", [])
        return generator_cases(variant) if fx.name in only else None
    if variant == "implicit_hypercube_q0":
        only = spec["oracles"][ORACLE].get("only_on", [])
        return hypercube_q0() if fx.name in only else None
    if variant == "op_complement_loops":
        only = spec["oracles"][ORACLE].get("only_on", [])
        return complement_loops() if fx.name in only else None
    e = spec["params"]
    if e["fn"] == "gm_modularity" or (e["fn"] == "matrix_operators" and e.get("kind") == "modularity"):
        return modularity_matrix(fx, bool(e.get("weighted")))
    if variant in ("assort_degree_weighted", "assortativity_degree_weighted"):
        return strength_assortativity(fx)
    n = fx.n
    d = fx.directed
    g = build(fx)
    gu = build(fx, weighted=False)
    w = "weight" if fx.weighted else None
    strong, lengths = g, None
    if e.get("weights_as") == "strength":
        # Lengths are 1 / weight: a tie of strength 0 is infinitely long, so no shortest path takes it.
        # igraph counts a path of infinite length as one, so the tie is left out.
        strong = g.copy()
        strong.delete_edges([k for k, x in enumerate(g.es["weight"]) if x == 0])
        lengths = [1 / x for x in strong.es["weight"]]
    su = simple_undirected(fx)
    simple = build(fx, weighted=False).simplify()
    everything = max(n, 1)
    blocks = [int(x) for x in node_rule("blocks3", n)]
    v0 = list(range(n))
    table = {
        # core (r_core.R)
        "degree_all": lambda: g.degree(mode="all", loops=True),
        "degree_all_noloops": lambda: g.degree(mode="all", loops=False),
        "degree_out": lambda: g.degree(mode="out", loops=True),
        "degree_in": lambda: g.degree(mode="in", loops=True),
        "strength_all": lambda: g.strength(mode="all", loops=True, weights=w),
        "betweenness": lambda: gu.betweenness(directed=d),
        "betweenness_weighted": lambda: g.betweenness(directed=d, weights=w),
        "betweenness_weighted_strength": lambda: strong.betweenness(
            directed=d, weights=lengths),
        "triad_census": lambda: list(g.triad_census()),
        # descriptive (r_descriptive.R)
        "reciprocity": lambda: [simple.reciprocity(mode="default")] if simple.ecount() else None,
        "reciprocity_ratio": lambda: [simple.reciprocity(mode="ratio")] if simple.ecount() else None,
        "transitivity": lambda: (None if sum(k * (k - 1) for k in su.degree()) == 0
                                 else [su.transitivity_undirected(mode="nan")]),
        "clustering": lambda: su.transitivity_local_undirected(mode="nan"),
        "clustering_zero": lambda: su.transitivity_local_undirected(mode="zero"),
        "average_clustering": lambda: [su.transitivity_avglocal_undirected(mode="nan")],
        "average_clustering_zero": lambda: [su.transitivity_avglocal_undirected(mode="zero")],
        "clustering_barrat": lambda: g.transitivity_local_undirected(mode="nan", weights=w),
        "distances": lambda: flat(gu.distances(mode="out")),
        "distances_in": lambda: flat(gu.distances(mode="in")),
        "distances_all": lambda: flat(gu.distances(mode="all")),
        "distances_weighted": lambda: flat(g.distances(mode="out", weights=w)),
        "distances_weighted_strength": lambda: flat(strong.distances(
            mode="out", weights=lengths)),
        "mean_distance": lambda: [gu.average_path_length(directed=True, unconn=True)],
        "mean_distance_all": lambda: [gu.average_path_length(directed=False, unconn=True)],
        "mean_distance_connected": lambda: [gu.average_path_length(directed=True, unconn=False)],
        "mean_distance_weighted": lambda: [g.average_path_length(directed=True, unconn=True,
                                                                 weights=w)],
        "diameter": lambda: [gu.diameter(directed=True, unconn=True)],
        "diameter_connected": lambda: [gu.diameter(directed=True, unconn=False)],
        "diameter_all": lambda: [gu.diameter(directed=False, unconn=True)],
        "diameter_weighted": lambda: [g.diameter(directed=True, unconn=True, weights=w)],
        "eccentricity": lambda: gu.eccentricity(mode="all"),
        "eccentricity_out": lambda: gu.eccentricity(mode="out"),
        "radius": lambda: [gu.radius(mode="all")],
        "reachability": lambda: [x - 1 for x in gu.neighborhood_size(order=everything, mode="out")],
        "reachability_in": lambda: [x - 1 for x in gu.neighborhood_size(order=everything,
                                                                         mode="in")],
        "reachability_all": lambda: [x - 1 for x in gu.neighborhood_size(order=everything,
                                                                          mode="all")],
        "cut_points": lambda: sorted(float(v) for v in su.articulation_points()),
        # topography (r_topography.R)
        "density": lambda: [g.density(loops=False)],
        "density_loops": lambda: [g.density(loops=True)],
        "components_weak": lambda: g.connected_components(mode="weak").membership,
        "components_strong": lambda: g.connected_components(mode="strong").membership,
        "closeness": lambda: g.closeness(mode="out", weights=None, normalized=False),
        "closeness_normalized": lambda: g.closeness(mode="out", weights=None, normalized=True),
        "closeness_in": lambda: g.closeness(mode="in", weights=None, normalized=True),
        "closeness_all": lambda: g.closeness(mode="all", weights=None, normalized=True),
        "closeness_weighted": lambda: g.closeness(mode="out", weights=w, normalized=True),
        "closeness_weighted_strength": lambda: strong.closeness(
            mode="out", weights=lengths, normalized=True),
        "harmonic": lambda: g.harmonic_centrality(mode="out", weights=None, normalized=False),
        "harmonic_normalized": lambda: g.harmonic_centrality(mode="out", weights=None,
                                                             normalized=True),
        "harmonic_in": lambda: g.harmonic_centrality(mode="in", weights=None, normalized=False),
        "harmonic_weighted": lambda: g.harmonic_centrality(mode="out", weights=w,
                                                           normalized=False),
        "eigenvector": lambda: g.eigenvector_centrality(directed=True, weights=None),
        "eigenvector_weighted": lambda: g.eigenvector_centrality(directed=True, weights=w),
        # spectral (r_spectral.R)
        "pagerank": lambda: g.pagerank(damping=0.85, weights=None),
        "pagerank_weighted": lambda: g.pagerank(damping=0.85, weights=w),
        "pagerank_personalized": lambda: g.personalized_pagerank(
            damping=0.85, weights=None, reset=node_rule("mod3plus1", n)),
        "pagerank_undirected": lambda: g.pagerank(damping=0.85, directed=False, weights=None),
        # two calls: python-igraph has none that returns both vectors, and where the leading singular
        # value is repeated the two need not belong together (the manifest's `pair: separate`)
        "hits_authorities": lambda: gu.authority_score(scale=True),
        "hits_hubs": lambda: gu.hub_score(scale=True),
        "assortativity_degree": lambda: [g.assortativity_degree(directed=True)],
        "assortativity_degree_undirected": lambda: [g.assortativity_degree(directed=False)],
        "assortativity_nominal": lambda: [g.assortativity_nominal(
            [v % 3 for v in v0], directed=True)],
        "assortativity_nominal_undirected": lambda: [g.assortativity_nominal(
            [v % 3 for v in v0], directed=False)],
        "assortativity_values": lambda: [g.assortativity([(7 * v) % 11 for v in v0],
                                                         directed=True)],
        "assortativity_values_in": lambda: [g.assortativity(
            [(7 * v) % 11 for v in v0], [(3 * v) % 5 for v in v0], directed=True)],
        "assortativity_covariance": lambda: [g.assortativity(
            [(7 * v) % 11 for v in v0], directed=True, normalized=False)],
        # subgroups (r_subgroups.R)
        "coreness_all": lambda: g.coreness(mode="all"),
        "coreness_out": lambda: g.coreness(mode="out"),
        "coreness_in": lambda: g.coreness(mode="in"),
        "max_cliques": lambda: [tuple(sorted(c)) for c in g.maximal_cliques(min=0)],
        "max_cliques_min3": lambda: [tuple(sorted(c)) for c in g.maximal_cliques(min=3)],
        "clique_number": lambda: [g.clique_number()],
        "modularity": lambda: [g.modularity(blocks, weights=None, resolution=1.0,
                                            directed=True)],
        "modularity_resolution": lambda: [g.modularity(blocks, weights=None, resolution=0.5,
                                                       directed=True)],
        "modularity_weighted": lambda: [g.modularity(blocks, weights=w, resolution=1.0,
                                                     directed=True)],
        # positions (r_positions.R)
        "constraint": lambda: gu.constraint(),
        "constraint_weighted": lambda: g.constraint(weights=w),
        # second sources with no R call (see the docstring)
        "walks_ppr_exact": lambda: personalized_pagerank(fx, 0.15, False),
        "rw_end": lambda: random_walk_ends(fx, False) if n else None,
        "rw_end_weighted": lambda: random_walk_ends(fx, True) if n else None,
        "walks_ppr_push": lambda: personalized_pagerank(fx, 0.15, False),
        "walks_ppr_push_weighted": lambda: personalized_pagerank(fx, 0.3, True),
        "dm_center_reachable": lambda: eccentric_nodes(fx, min),
        "dm_periphery_reachable": lambda: eccentric_nodes(fx, max),
        "dm_center_reachable_weighted": lambda: eccentric_nodes_weighted(fx, min),
        "dm_periphery_reachable_weighted": lambda: eccentric_nodes_weighted(fx, max),
        **{name: (lambda: betweenness_of_pairs(fx, e)) for name in (
            "cx_bc_subset_nx", "cx_bc_subset_nx_normalized", "cx_bc_subset_nx_weighted", "cx_bc_sampled",
            "cx_bc_sampled_raw", "cx_bc_sampled_endpoints", "cx_bc_sampled_weighted", "cx_ebc_sampled")},
        **{name: (lambda: values_assortativity(fx, e)) for name in (
            "assort_degree_subset", "assort_degree_subset_both_ends", "assort_numeric_subset",
            "assort_numeric_subset_set_values")},
        "cx_ebc_subset_proportional": lambda: edge_betweenness_subset(fx),
        "automorphic_equivalence": lambda: automorphism_orbits(fx),
        **{name: (lambda: key_player(fx, e)) for name in (
            "kpp_distance_fragmentation_single", "kpp_distance_fragmentation_single_weighted",
            "kpp_distance_fragmentation_optimum_k2", "kpp_distance_reach_single",
            "kpp_distance_reach_single_in", "kpp_distance_reach_single_weighted",
            "kpp_distance_reach_optimum_k2", "kpp_m_reach_optimum_k3")},
        **{name: (lambda scale=scale, w=w: flow_table(fx, w)[scale]) for name, scale, w in (
            ("flow_betweenness", "raw", False),
            ("flow_betweenness_normalized", "normalized", False),
            ("flow_betweenness_fractional", "fractional", False),
            ("flow_betweenness_all_pairs", "all_pairs", False),
            ("flow_betweenness_max", "max", False),
            ("flow_betweenness_capacity", "raw", True))},
        "n_cliques_2": lambda: n_cliques(fx, 2, 0, False),
        "n_cliques_3_min4": lambda: n_cliques(fx, 3, 4, False),
        "n_clans_2": lambda: n_cliques(fx, 2, 0, True),
        "betweenness_networkx_weighted": lambda: betweenness_lightest(fx),
        "rich_club_normalized": lambda: rich_club_normalized(fx, e),
        "small_world_sigma": lambda: small_world_sigma(fx, e),
        "bcapprox_all": lambda: gu.betweenness(directed=d),
        "bcapprox_all_weighted": lambda: g.betweenness(directed=d, weights=w),
        "construct_compose": lambda: relational_compose(fx),
    }
    # Left out, with the R call they would repeat: alpha_centrality and
    # power_centrality (R binding only), assortativity_nominal(normalized =
    # False) (python-igraph 1.0.0 raises SystemError on the argument), and
    # eigenvector_centrality(directed = False) on a directed graph (raises
    # InternalError "Invalid mode").
    if variant not in table:
        return None
    f = table[variant]
    if variant.startswith("hits_") and not hasattr(gu, "authority_score"):
        return None
    out = f()
    if out is None:
        return None
    return [float(x) if not isinstance(x, tuple) else x for x in out]


def version() -> str:
    return f"python-igraph {ig.__version__}"


cell = cell_of(compute)


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
