#!/usr/bin/env python3
"""Golden values from NetworkX (Hagberg, Schult, and Swart 2008) for the
routines of manifest/nx_shims.yaml that reproduce its results and order
(encodings in a candidate's adapter, derived inputs in derived/nx_shims.py).

Graphs are built by adding nodes 0..n - 1 and then the edges in file order,
as a MultiGraph/MultiDiGraph where the function accepts one.

    python3 oracles/nx_shims_networkx_oracle.py
"""

from __future__ import annotations

import itertools
import math
import sys
from pathlib import Path

import networkx as nx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import NA  # noqa: E402
import unit  # noqa: E402
from runner import objects  # noqa: E402
from derived import nx_shims as D  # noqa: E402

ORACLE = "networkx"
AREA = "nx_shims"


def multigraph(fx):
    g = (nx.MultiDiGraph if fx.directed else nx.MultiGraph)()
    g.add_nodes_from(range(fx.n))
    g.add_edges_from(zip(fx.src, fx.tgt))
    return g


def simple(fx):
    g = (nx.DiGraph if fx.directed else nx.Graph)()
    g.add_nodes_from(range(fx.n))
    g.add_edges_from(zip(fx.src, fx.tgt))
    return g


def forest_flags(fx):
    g = multigraph(fx)
    if not fx.directed:
        return [nx.is_tree(g), nx.is_forest(g), NA, NA]
    return [nx.is_tree(g), nx.is_forest(g), nx.is_arborescence(g), nx.is_branching(g)]


def tree_centroid(fx):
    t = D.tree_fixture(fx)
    g = simple(t)
    centroid = getattr(nx, "centroid", None) or nx.barycenter
    return sorted(centroid(g))


def prufer(fx):
    t = D.tree_fixture(fx)
    try:
        return list(nx.to_prufer_sequence(simple(t)))
    except nx.NetworkXPointlessConcept:    # NetworkX's answer on a tree of fewer than two nodes
        return [NA]


def from_prufer(fx, ordered):
    k, _ = D.bfs_tree(fx)
    if k < 2:
        raise unit.Refused("a tree of one node has no sequence to hand to NetworkX")
    t = nx.from_prufer_sequence(D.prufer_sequence(k))
    if ordered:
        return [tuple(t.adj[v]) for v in range(k)]
    return sorted((min(e), max(e)) for e in t.edges())


def tree_lca(fx, ordered=True):
    t = D.tree_fixture(fx, directed=True)
    found = [(u, v, a) for (u, v), a in nx.tree_all_pairs_lowest_common_ancestor(simple(t), root=0)]
    if ordered:
        return found
    # The set: each unordered pair once as (smaller, larger, ancestor), sorted.
    return sorted({(min(u, v), max(u, v), a) for u, v, a in found})


def greedy_branching(fx, kind):
    s = D.simple_digraph(fx, min if kind == "min" else max)
    g = nx.DiGraph()
    g.add_nodes_from(range(s.n))
    for a, b, w in zip(s.src, s.tgt, s.weights):
        g.add_edge(a, b, weight=w)
    if not s.src:
        return []
    b = nx.algorithms.tree.branchings.greedy_branching(g, attr="weight", kind=kind)
    return sorted(b.edges())


def is_simple_path(fx):
    g = multigraph(fx)
    return [int(nx.is_simple_path(g, seq)) for seq in D.path_sequences(fx)]


def simple_nx(s):
    g = (nx.DiGraph if s.directed else nx.Graph)()
    g.add_nodes_from(range(s.n))
    g.add_edges_from(zip(s.src, s.tgt))
    return g


def recursive_cycles(fx, ordered=True):
    s = D.simple_graph(fx, loops=True)
    if not D.small(fx):
        raise unit.Refused("not enumerated above twelve nodes")
    if D.more_cycles([[b for a, b in zip(s.src, s.tgt) if a == v] for v in range(s.n)], D.MOST_CYCLES):
        raise unit.Declined("more than 100000 cycles")
    found = [tuple(c) for c in nx.recursive_simple_cycles(simple_nx(s))]
    if ordered:
        return found
    # The set: each cycle rotated to start at its smallest node, sorted.
    rotated = []
    for c in found:
        i = c.index(min(c))
        rotated.append(c[i:] + c[:i])
    return sorted(rotated)


def cycle_basis(fx):
    s = D.simple_graph(fx)
    return [tuple(c) for c in nx.cycle_basis(simple_nx(s))]


ORIENT = {"none": None, "original": "original", "reverse": "reverse", "ignore": "ignore"}


def find_cycle(fx, orientation, source):
    s = D.simple_graph(fx, loops=True)
    try:
        edges = nx.find_cycle(simple_nx(s), source=None if source < 0 else s.n // 2,
                              orientation=ORIENT[orientation])
    except nx.NetworkXNoCycle:
        return [NA]
    if s.directed and orientation in ("reverse", "ignore"):
        return [(e[0], e[1], int(e[2] == "reverse")) for e in edges]
    return [(e[0], e[1]) for e in edges]


def contracted(fx, self_loops, ordered=True):
    s = D.simple_graph(fx, loops=True)
    if s.n < 2:
        raise unit.Refused("one node: there is no second node to contract into it")
    g = nx.contracted_nodes(simple_nx(s), 0, s.n - 1, self_loops=self_loops)
    edges = [tuple(e) for e in g.edges()]
    if ordered:
        return edges
    return sorted((a, b) if s.directed else (min(a, b), max(a, b)) for a, b in edges)


def cd_index(fx, delta, weighted):
    s = D.simple_graph(fx)
    g = simple_nx(s)
    times, weights = D.node_times(s.n), D.node_weights(s.n)
    for v in range(s.n):
        g.nodes[v]["time"] = times[v]
        g.nodes[v]["w"] = weights[v]
    out = []
    for v in range(s.n):
        try:
            val = nx.cd_index(g, v, time_delta=delta, weight="w" if weighted else None)
        except nx.NetworkXError as exc:
            if "cannot be defined" not in str(exc):         # NetworkX's answer for a node that no one cites
                raise
            val = math.nan
        out.append(float(val))
    return out


def triangle_list(fx):
    s = D.simple_graph(fx)
    return [tuple(t) for t in nx.all_triangles(simple_nx(s))]


def graphical(fx, test):
    und, dirs = D.sequence_cases(fx)
    if test == 4:
        return [int(nx.is_digraphical(i, o)) for i, o in dirs]
    check = {0: lambda q: nx.is_graphical(q, method="eg"),
             1: lambda q: nx.is_graphical(q, method="hh"),
             2: nx.is_multigraphical, 3: nx.is_pseudographical}[test]
    return [int(check(q)) for q in und]


def weighted_digraph(s):
    g = nx.DiGraph()
    g.add_nodes_from(range(s.n))
    g.add_weighted_edges_from(zip(s.src, s.tgt, s.weights))
    return g


def fw_tree(fx, negative, part):
    s = D.fw_graph(fx, negative)
    pred, dist = nx.floyd_warshall_tree(weighted_digraph(s))
    if part == "dist":
        return sorted((u, v, d) for u, row in dist.items() for v, d in row.items()
                      if d != float("inf"))
    return sorted((u, v, p) for u, row in pred.items() for v, p in row.items())


def johnson_lengths(fx):
    s = D.weighted_dag(fx)
    g = weighted_digraph(s)
    h = g.copy()
    h.add_node(-1)
    h.add_weighted_edges_from((-1, v, 0) for v in range(s.n))
    pot = nx.single_source_bellman_ford_path_length(h, -1)
    return [g[u][v]["weight"] + pot[u] - pot[v] for u in g for v in g[u]]


def dag_reach(fx):
    s = D.dag(fx)
    g = simple_nx(s)
    return sorted((u, v) for u in g for v in nx.descendants(g, u))


def topo_sorts(fx, limit, ordered=True):
    s = D.sort_graph(fx)
    if s is None:
        raise unit.Refused("not enumerated above twelve nodes")
    if ordered:
        return [tuple(o) for o in itertools.islice(nx.all_topological_sorts(simple_nx(s)), limit)]
    # The set: every order (one more is read to tell a complete list from a cut one), sorted.
    found = [tuple(o) for o in itertools.islice(nx.all_topological_sorts(simple_nx(s)), limit + 1)]
    if len(found) > limit:
        raise ValueError(f"more than {limit} orders")
    return sorted(found)


def colliders(fx, v_structures, ordered=True):
    s = D.simple_graph(fx)
    g = simple_nx(s)
    gen = nx.dag.v_structures(g) if v_structures else nx.dag.colliders(g)
    found = [tuple(t) for t in gen]
    if ordered:
        return found
    # The set: (smaller parent, child, larger parent), sorted.
    return sorted((min(a, b), c, max(a, b)) for a, c, b in found)


def forest_counts(fx):
    g = multigraph(fx)
    comps = (nx.number_weakly_connected_components(g) if fx.directed
             else nx.number_connected_components(g))
    indeg = max((d for _, d in g.in_degree()), default=0) if fx.directed else 0
    return [g.number_of_nodes(), g.number_of_edges(), comps, indeg]


def gf2_rank(vectors):
    """Rank over GF(2) of integer bit vectors (Gaussian elimination on the leading bit)."""
    basis = {}
    for v in vectors:
        while v:
            top = v.bit_length() - 1
            if top not in basis:
                basis[top] = v
                break
            v ^= basis[top]
    return len(basis)


def cycle_basis_check(fx):
    """[number of cycles, 1 if each is a simple cycle of the graph, GF(2) rank of their edge
    vectors] for NetworkX's cycle basis: the properties the definition states."""
    s = D.simple_graph(fx)
    g = simple_nx(s)
    index = {frozenset(e): i for i, e in enumerate(g.edges())}
    basis = nx.cycle_basis(g)
    simple_ok, vectors = True, []
    for c in basis:
        steps = [frozenset((c[i], c[(i + 1) % len(c)])) for i in range(len(c))]
        if len(c) < 3 or len(set(c)) != len(c) or any(st not in index for st in steps):
            simple_ok = False
            continue
        vectors.append(sum(1 << index[st] for st in steps))
    return [len(basis), int(simple_ok), gf2_rank(vectors)]


def find_cycle_check(fx, orientation, source):
    """[found, closed, distinct edges, follows the orientation] for the cycle nx.find_cycle
    returns: the checks the definition states, applied to NetworkX's own answer."""
    s = D.simple_graph(fx, loops=True)
    g = simple_nx(s)
    try:
        edges = nx.find_cycle(g, source=None if source < 0 else s.n // 2,
                              orientation=ORIENT[orientation])
    except nx.NetworkXNoCycle:
        return [0, 1, 1, 1]
    steps, keys, follows = [], [], True
    for e in edges:
        u, v = e[0], e[1]
        flag = e[2] if len(e) == 3 else "forward"
        if not g.has_edge(u, v):
            follows = False
        if s.directed:
            want = {"none": "forward", "original": "forward", "reverse": "reverse"}.get(orientation)
            if want is not None and flag != want:
                follows = False
        steps.append((v, u) if flag == "reverse" else (u, v))
        keys.append((u, v) if s.directed else frozenset((u, v)))
    closed = all(steps[i][1] == steps[(i + 1) % len(steps)][0] for i in range(len(steps)))
    return [1, int(closed), int(len(set(keys)) == len(keys)), int(follows)]


def fw_tree_valid(fx, negative):
    """One flag per reachable pair of distinct nodes: 1 when following NetworkX's
    predecessors from the target leads back to the source along arcs whose lengths sum to the
    distance NetworkX reports (within 1e-9 of the longest distance)."""
    s = D.fw_graph(fx, negative)
    g = weighted_digraph(s)
    pred, dist = nx.floyd_warshall_tree(g)
    out = []
    longest = max((abs(x) for r in dist.values() for x in r.values() if x != float("inf")), default=0.0)
    for u in range(s.n):
        for v in range(s.n):
            d = dist[u].get(v, float("inf"))
            if u == v or d == float("inf"):
                continue
            total, x, ok = 0.0, v, True
            for _ in range(s.n):
                if x == u:
                    break
                p = pred[u].get(x)
                if p is None or not g.has_edge(p, x):
                    ok = False
                    break
                total += g[p][x]["weight"]
                x = p
            ok = ok and x == u and abs(total - d) <= 1e-9 * longest
            out.append(int(ok))
    return out


def euler_valid(fx):
    """nx.eulerian_circuit from node 0 on the multigraph of the edges (nodes without edges left out,
    since NetworkX asks for a connected graph); the entry's checks are made on it."""
    e = D.eulerian(fx)
    g = (nx.MultiDiGraph if e.directed else nx.MultiGraph)()
    g.add_node(0)
    for k, (a, b) in enumerate(zip(e.src, e.tgt)):
        g.add_edge(a, b, key=k)
    return [tuple(t) for t in nx.eulerian_circuit(g, source=0, keys=True)]


def euler_circuit(fx):
    e = D.eulerian(fx)
    g = multigraph(e)
    return [tuple(t) for t in nx.eulerian_circuit(g, source=0, keys=True)]


def compute(spec, fx):
    fn = spec["fn"]
    if fn == "nxs_forest_flags":
        return [x if isinstance(x, float) else int(x) for x in forest_flags(fx)]
    if fn == "nxs_tree_centroid":
        return tree_centroid(fx)
    if fn == "nxs_prufer":
        return prufer(fx)
    if fn == "nxs_from_prufer":
        return from_prufer(fx, spec.get("ordered", True))
    if fn == "nxs_tree_lca":
        return tree_lca(fx, spec.get("ordered", True))
    if fn == "nxs_greedy_branching":
        return greedy_branching(fx, spec["kind"])
    if fn == "nxs_is_simple_path":
        return is_simple_path(fx)
    if fn == "nxs_recursive_cycles":
        return recursive_cycles(fx, spec.get("ordered", True))
    if fn == "nxs_cycle_basis":
        return cycle_basis(fx)
    if fn == "nxs_find_cycle":
        return find_cycle(fx, spec.get("orientation_name", "none"), spec.get("source", -1))
    if fn == "nxs_contracted_nodes":
        return contracted(fx, spec["self_loops"], spec.get("ordered", True))
    if fn == "nxs_cd_index":
        return cd_index(fx, spec["delta"], spec.get("weighted", False))
    if fn == "nxs_triangle_list":
        return triangle_list(fx)
    if fn == "nxs_degree_sequence_test":
        return graphical(fx, spec["test"])
    if fn == "nxs_fw_tree":
        return fw_tree(fx, spec.get("negative", False), spec["part"])
    if fn == "nxs_johnson_lengths":
        return johnson_lengths(fx)
    if fn == "nxs_dag_reachability":
        return dag_reach(fx)
    if fn == "nxs_topological_sorts":
        return topo_sorts(fx, spec.get("limit", 2000), spec.get("ordered", True))
    if fn == "nxs_colliders":
        return colliders(fx, spec.get("v_structures", False), spec.get("ordered", True))
    if fn == "nxs_euler_circuit":
        return euler_circuit(fx)
    if fn == "nxs_forest_counts":
        return forest_counts(fx)
    if fn == "nxs_cycle_basis_check":
        return cycle_basis_check(fx)
    if fn == "nxs_find_cycle_check":
        return find_cycle_check(fx, spec.get("orientation_name", "none"), spec.get("source", -1))
    if fn == "nxs_fw_tree_valid":
        return fw_tree_valid(fx, spec.get("negative", False))
    if fn == "nxs_euler_valid":
        return euler_valid(fx)
    raise ValueError(fn)


def version() -> str:
    return f"networkx {nx.__version__}"


def cell(variant, spec, fx):
    try:
        values = compute(spec["params"], fx)
        return objects.of_fixture(spec, fx, values) if spec.get("object") else values
    except (unit.Declined, unit.Refused):
        raise
    except Exception as exc:  # NetworkX rejects this input
        raise unit.Refused(f"{type(exc).__name__}: {str(exc)[:120]}")


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
