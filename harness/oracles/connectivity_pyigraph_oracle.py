#!/usr/bin/env python3
# oracle-env: pyigraph
"""Golden values from python-igraph (Csardi and Nepusz 2006) for node and
edge connectivity: global and local (source 0, target n - 1) connectivity,
the sizes of minimum cuts and the numbers of disjoint paths (Menger 1927),
and the connectivity of every pair. igraph is run as a black box, on the
simple graph every function of the area reads (parallel edges once,
self-loops dropped, directions kept).

Where the source and target are adjacent, the edge between them is itself
one of the disjoint paths (the convention of the area's other oracles):
igraph is asked for the connectivity without that edge, and one is added.

The [size, valid] entries: igraph gives the size (vertex_connectivity,
edge_connectivity) and a cut (mincut, on the network or on the network with
each node split in two) or a maximum flow that this script reads as paths,
and the second number is this script's check of them (cut_checks.py).

    ~/oracle-envs/pyigraph/bin/python oracles/connectivity_pyigraph_oracle.py
"""

from __future__ import annotations

import itertools
import sys
import time
from pathlib import Path

try:
    import igraph as ig
except ImportError:  # the tool is not installed here
    print("python-igraph is not installed")
    sys.exit(3)

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import common  # noqa: E402
from common import NA, applies  # noqa: E402
import unit  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cut_checks as check  # noqa: E402

ORACLE = "pyigraph"
AREA = "connectivity"
MISSING = NA             # a result that does not exist: no value (written NA)


def simple(fx):
    pairs = set()
    edges = []
    for a, b in zip(fx.src, fx.tgt):
        if a == b:
            continue
        key = (a, b) if fx.directed else (min(a, b), max(a, b))
        if key not in pairs:
            pairs.add(key)
            edges.append(key)
    return ig.Graph(n=fx.n, edges=edges, directed=fx.directed), pairs


def local_node(g, pairs, directed, s, t):
    """Node-independent s-t paths, the arc s -> t (if any) counted as one."""
    key = (s, t) if directed else (min(s, t), max(s, t))
    if key in pairs:
        h = g.copy()
        h.delete_edges([h.get_eid(s, t, directed=directed)])
        return h.vertex_connectivity(source=s, target=t, neighbors="error") + 1
    return g.vertex_connectivity(source=s, target=t, neighbors="error")


PAIRS_LIMIT = 45     # seconds of processor time for every pair of nodes of a generated graph


def in_time(g, pairs, directed):
    """local_node for one pair after another: a maximum flow each, which on a dense generated graph
    of 130 nodes takes minutes, so there it stops after PAIRS_LIMIT seconds."""
    start = time.process_time()

    def between(u, v):
        if common.FIXTURES != common.HERE / "fixtures" and time.process_time() - start > PAIRS_LIMIT:
            raise unit.Refused(f"over {PAIRS_LIMIT} s for a maximum flow between every two nodes")
        return local_node(g, pairs, directed, u, v)
    return between


def local_edge(g, s, t):
    return g.edge_connectivity(source=s, target=t)


def sink_side(nv, arcs, s, t):
    """Nodes that can reach t in the residual network of igraph's maximum
    s-t flow with unit capacities: the sink side of the minimum cut whose
    source side is largest (unique; it is the same for every maximum flow)."""
    g = ig.Graph(n=nv, edges=arcs, directed=True)
    flow = g.maxflow(s, t, capacity=[1.0] * len(arcs)).flow
    into = [[] for _ in range(nv)]          # residual arcs, by head
    for (u, v), f in zip(arcs, flow):
        if f < 1.0:
            into[v].append(u)
        if f > 0.0:
            into[u].append(v)
    seen, stack = {t}, [t]
    while stack:
        for u in into[stack.pop()]:
            if u not in seen:
                seen.add(u)
                stack.append(u)
    return seen


def split_arcs(n, arcs):
    """The network with every node v split into the arc 2v -> 2v + 1: an arc u -> v becomes
    2u + 1 -> 2v, so a set of arcs that cuts it counts nodes."""
    return [(2 * v, 2 * v + 1) for v in range(n)] + [(2 * u + 1, 2 * v) for u, v in arcs]


def igraph_node_cut(n, arcs, s, t):
    """A smallest set of nodes between s and t (not adjacent) from igraph's mincut on the split
    network, whose arcs between nodes are too heavy to cut."""
    aux = split_arcs(n, arcs)
    g = ig.Graph(n=2 * n, edges=aux, directed=True)
    cut = g.mincut(2 * s + 1, 2 * t, capacity=[1.0] * n + [float(n)] * (len(aux) - n))
    return {aux[i][0] // 2 for i in cut.cut}


def igraph_global_node_cut(g, n, arcs, k):
    """A cut of k nodes, k igraph's vertex connectivity: one of the first k + 1 nodes is outside a
    smallest cut, and it is cut off from, or by, some node not adjacent to it. None in a complete
    network, where no such pair exists: igraph has no cut to give (minimum_size_separators is
    empty there too)."""
    have = set(arcs)
    for u in range(min(k + 1, n)):
        for v in range(n):
            for s, t in ((u, v), (v, u)):
                if u != v and (s, t) not in have and \
                        g.vertex_connectivity(source=s, target=t, neighbors="ignore") == k:
                    return igraph_node_cut(n, arcs, s, t)
    return set() if n < 2 else None


def igraph_paths(n, arcs, s, t, kind):
    """igraph's maximum flow of unit capacities from s to t, read as paths."""
    if kind == "edge":
        flow = ig.Graph(n=n, edges=arcs, directed=True).maxflow(s, t, capacity=[1.0] * len(arcs)).flow
        return check.flow_paths(arcs, flow, s, t)
    aux = split_arcs(n, arcs)
    flow = ig.Graph(n=2 * n, edges=aux, directed=True).maxflow(2 * s + 1, 2 * t,
                                                               capacity=[1.0] * len(aux)).flow
    return [[p[0] // 2] + [x // 2 for x in p if x % 2 == 0]
            for p in check.flow_paths(aux, flow, 2 * s + 1, 2 * t)]


def st_cut_networkx(fx, pairs, kind):
    """NetworkX's minimum_st_edge_cut / minimum_st_node_cut between 0 and
    n - 1 as defined by its documented construction: the arcs leaving the
    largest source side of a minimum cut of its unit-capacity auxiliary
    digraph (each edge both ways when undirected; for nodes, each node split
    into an A -> B arc and each edge u -> v as uB -> vA), read back as edges,
    or as the nodes they touch other than 0 and n - 1."""
    n = fx.n
    arcs = sorted(pairs)
    if not fx.directed:
        arcs += [(b, a) for a, b in sorted(pairs)]
    if kind == "edge":
        far = sink_side(n, arcs, 0, n - 1)
        return sorted((float(u), float(v)) for u, v in arcs if u not in far and v in far)
    if (0, n - 1) in pairs or (not fx.directed and (n - 1, 0) in pairs):
        return []
    aux = [(2 * v, 2 * v + 1) for v in range(n)] + [(2 * u + 1, 2 * v) for u, v in arcs]
    far = sink_side(2 * n, aux, 1, 2 * (n - 1))
    cut = {x // 2 for u, v in aux if u not in far and v in far for x in (u, v)}
    return sorted(float(v) for v in cut - {0, n - 1})


def compute(e, fx):
    fn = e["fn"]
    n = fx.n
    g, pairs = simple(fx)
    arcs = sorted(check.arcs_of(fx))
    if fn == "local_connectivity":
        if n < 2:
            return [MISSING]
        if e["kind"] == "node":
            return [local_node(g, pairs, fx.directed, 0, n - 1)]
        return [local_edge(g, 0, n - 1)]
    if fn == "connectivity":
        return [g.vertex_connectivity(checks=True) if e["kind"] == "node" else g.edge_connectivity(checks=True)]
    if fn == "st_node_cut_check":
        if n < 2 or (0, n - 1) in pairs:
            return [MISSING, MISSING]
        k, cut = g.vertex_connectivity(source=0, target=n - 1, neighbors="error"), \
            igraph_node_cut(n, arcs, 0, n - 1)
        return [k, float(len(cut) == k and check.separates(arcs, 0, n - 1, cut))]
    if fn == "node_cut_check":
        k = g.vertex_connectivity(checks=True)
        cut = igraph_global_node_cut(g, n, arcs, k)
        return [k, float(cut is not None and len(cut) == k
                         and check.disconnects(n, arcs, nodes=cut, directed=fx.directed))]
    if fn == "edge_cut_check":
        k = g.edge_connectivity(checks=True)
        cut = [g.es[i].tuple for i in g.mincut().cut] if n > 1 else []
        return [k, float(len(cut) == k and check.disconnects(n, arcs, edges=cut, directed=fx.directed))]
    if fn == "disjoint_paths_check":
        if n < 2:
            return [MISSING, MISSING]
        if e["kind"] == "node":
            k = local_node(g, pairs, fx.directed, 0, n - 1)
        else:
            k = local_edge(g, 0, n - 1)
        paths = igraph_paths(n, arcs, 0, n - 1, e["kind"])
        return [k, float(len(paths) == k
                         and check.disjoint(arcs, paths, 0, n - 1, e["kind"], fx.directed))]
    if fn == "all_pairs_node":
        between = in_time(g, pairs, fx.directed)
        return [0.0 if u == v else float(between(u, v)) for u in range(n) for v in range(n)]
    if fn == "st_edge_cut":
        return [] if n < 2 else st_cut_networkx(fx, pairs, "edge")
    if fn == "st_node_cut" and e.get("convention") == "networkx":
        return [MISSING] if n < 2 else st_cut_networkx(fx, pairs, "node")
    if fn == "k_edge_components":
        # Classes of the relation min(lambda(u, v), lambda(v, u)) >= k, an
        # equivalence (lambda(u, w) >= min(lambda(u, v), lambda(v, w))), with
        # lambda igraph's s-t edge connectivity; labels by first member.
        k = e["k"]
        label = [-1] * n
        nxt = 0
        for u in range(n):
            if label[u] >= 0:
                continue
            label[u] = nxt
            for v in range(u + 1, n):
                if label[v] < 0 and local_edge(g, u, v) >= k and (
                        not fx.directed or local_edge(g, v, u) >= k):
                    label[v] = nxt
            nxt += 1
        return label
    if fn == "k_components":
        # Cohesive blocks (Moody and White): for each k, the blocks of cohesion
        # at least k with more than k nodes that lie in no larger such block.
        cb = g.cohesive_blocks()
        blocks = {(c, frozenset(b)) for b, c in zip(cb, cb.cohesions())}
        out = []
        for k in range(1, max((c for c, _ in blocks), default=0) + 1):
            cand = {b for c, b in blocks if c >= k and len(b) > k}
            for b in cand:
                if not any(b < o for o in cand):
                    out.append(tuple(float(k * 1000 + v) for v in sorted(b)))
        return out
    if fn == "average_node":
        it = itertools.permutations(range(n), 2) if fx.directed else itertools.combinations(range(n), 2)
        between = in_time(g, pairs, fx.directed)
        vals = [between(u, v) for u, v in it]
        return [sum(vals) / len(vals)] if vals else unit.nothing("no pair of nodes: no average")
    return None


def version() -> str:
    return f"python-igraph {ig.__version__}"


def cell(variant, v, fx):
    ospec = v["oracles"].get(ORACLE)
    tags = set(fx.tags) | {"directed" if fx.directed else "undirected"}
    if (ospec is None or not applies(v, fx) or fx.name in ospec.get("undefined_on", [])
            or tags & set(ospec.get("undefined_when", []))):
        return None
    return compute(v["params"], fx)


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
