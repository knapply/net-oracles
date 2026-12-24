#!/usr/bin/env python3
# oracle-env: graph-tool
# oracle-entries: graphtool in traversal connectivity matching
"""Golden values from graph-tool's searches (Peixoto 2014, `peixoto2014graphtool`; the Boost Graph
Library's breadth-first and depth-first search and strongly connected components) and its greedy
vertex colouring: a second tool for entries whose sequence follows from a stated neighbour order.
graph-tool is run as a black box (LGPL: only its public documentation is read), with the calls
written in each entry's `graphtool` block.

    $NETORACLES_ORACLE_ENVS/graph-tool/bin/python oracles/graphtool_search_oracle.py

A search on a graph with several shortest-path trees reports one of them, fixed by the order in
which each node's neighbours are met. The entries name that order (the order in which a node's
neighbours first occur in the edge list), and graph-tool's documentation leaves its own open but
keeps the out-edges of a node as they were added. So the arcs are added node by node in the
entry's order, an undirected edge as one arc each way, and the search is graph-tool's: what is
compared is the order in which a second implementation finds, finishes and numbers the nodes.
The events come from its visitor (bfs_search, dfs_search); nothing is sorted afterwards.

trav_edge_dfs follows an arc into a node already found and goes on with that node's remaining
arcs, which is a depth-first search of the graph whose nodes are the arcs (an arc leads to every
arc that starts where it ends). It is run as such for directed readings; an undirected edge may be
followed from either end but once only, which no fixed graph of arcs expresses, and the entries
that read edges so are not asked for.
"""

from __future__ import annotations

import sys

import graph_tool.all as gt

from tool_common import cell_of  # noqa: I001  (puts the harness on the path)
from common import NA  # noqa: E402
import unit  # noqa: E402

ORACLE = "graphtool"
AREA = ("traversal", "connectivity", "matching")
gt.openmp_set_num_threads(1)


def neighbours(fx, *, reverse=False, both=False, loops=True, ordered=False):
    """Per node, its neighbours in the order their first edge occurs (ordered: increasing) with
    the positions of the edges to each. reverse: arcs backwards; both: directions ignored."""
    out = [dict() for _ in range(fx.n)]
    for i, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        if a == b and not loops:
            continue
        if fx.directed and reverse:
            a, b = b, a
        out[a].setdefault(b, []).append(i)
        if a != b and (both or not fx.directed):
            out[b].setdefault(a, []).append(i)
    return [sorted(r.items()) if ordered else list(r.items()) for r in out]


def digraph(n, arcs):
    g = gt.Graph(directed=True)
    g.add_vertex(n)
    if arcs:
        g.add_edge_list(arcs)
    return g


def graph_of(near):
    return digraph(len(near), [(u, v) for u, row in enumerate(near) for v, _ in row])


class Recorder(gt.BFSVisitor, gt.DFSVisitor):
    """The search's events in the order graph-tool reports them."""

    def __init__(self):
        self.found, self.tree, self.events = [], [], []

    def discover_vertex(self, u):
        self.found.append(int(u))

    def examine_edge(self, e):
        self.events.append(["edge", int(e.source()), int(e.target()), False])

    def tree_edge(self, e):
        self.tree.append((int(e.source()), int(e.target())))
        self.events[-1][3] = True

    def finish_vertex(self, u):
        self.events.append(["finish", int(u)])


def breadth_first(g, s=0):
    r = Recorder()
    gt.bfs_search(g, g.vertex(s), r)
    return r


def depths(r, s=0):
    d = {s: 0}
    for u, v in r.tree:
        d[v] = d[u] + 1
    return d


def layers(r):
    d = depths(r)
    out = [[] for _ in range(max(d.values()) + 1)]
    for v in r.found:
        out[d[v]].append(v)
    return [tuple(x) for x in out]


def labelled(r, directed):
    """Every arc of the search with its kind: 0 to a new node, 1 within a layer, 2 to the next
    layer, 3 to an earlier one; an undirected edge once, when its first end is reached."""
    d, done, out = depths(r), set(), []
    for ev in r.events:
        if ev[0] == "finish":
            done.add(ev[1])
            continue
        _, u, v, tree = ev
        if tree:
            out.append((u, v, 0))
        elif d[v] == d[u]:
            if directed or v not in done:
                out.append((u, v, 1))
        elif d[v] > d[u]:
            out.append((u, v, 2))
        elif directed:
            out.append((u, v, 3))
    return out


def depth_first(g, roots):
    """Depth-first search from each root not yet found, in one colouring: a root is reached from an
    added node with an arc to every node in order, so the whole forest is one search."""
    n = g.num_vertices()
    h = digraph(n + 1, [(int(u), int(v)) for u, v in g.iter_edges()] + [(n, v) for v in roots])
    r = Recorder()
    gt.dfs_search(h, h.vertex(n), r)
    return r, n


def dfs_events(g):
    r, top = depth_first(g, range(g.num_vertices()))
    parent = {v: u for u, v in r.tree}
    out = []
    for ev in r.events:
        if ev[0] == "finish":
            v = ev[1]
            if v != top:
                u = parent[v]
                out.append((v if u == top else u, v, 2))
            continue
        _, u, v, tree = ev
        if u == top:
            if tree:
                out.append((v, v, 0))
        else:
            out.append((u, v, 0 if tree else 1))
    return out


def edge_offers(fx, orientation):
    """Per node, the arcs it offers as (source, target, position, followed backwards)."""
    fwd = neighbours(fx)
    back = neighbours(fx, reverse=True) if fx.directed else None
    out = []
    for v in range(fx.n):
        row = []
        if not (fx.directed and orientation == "reverse"):
            row += [(v, w, i, 0) for w, es in fwd[v] for i in es]
        if fx.directed and orientation in ("reverse", "ignore"):
            row += [(w, v, i, 1) for w, es in back[v] for i in es]
        out.append(row)
    return out


def edge_dfs(fx, orientation):
    offers = edge_offers(fx, orientation)
    arcs = [a for row in offers for a in row]
    first, k = [], 0
    for row in offers:
        first.append(range(k, k + len(row)))
        k += len(row)
    g = digraph(len(arcs), [(i, j) for i, (s, t, _, back) in enumerate(arcs)
                            for j in first[s if back else t]])
    r, top = depth_first(g, range(len(arcs)))
    return [arcs[v] for v in r.found if v != top]


def unit_dijkstra(r, preds):
    """With every length 1 the settling order is the order of discovery; the parent is the tree's.
    preds: each node with every neighbour one step nearer, in the order they are settled."""
    d = depths(r)
    if not preds:
        parent = {v: u for u, v in r.tree}
        return [(v, d[v], parent.get(v, NA)) for v in r.found]
    into = {v: [] for v in r.found}
    for ev in r.events:
        if ev[0] == "edge" and d[ev[2]] == d[ev[1]] + 1:
            into[ev[2]].append(ev[1])
    return [tuple([v] + into[v]) for v in r.found]


def colouring(fx, strategy):
    """sequential_vertex_coloring in the strategy's order: by decreasing degree (of the
    network as given, ties in node order), or
    as graph-tool's own search finds the nodes with neighbours in increasing order."""
    g = graph_of(neighbours(fx, loops=False, ordered=True))
    if strategy == "largest_first":
        whole = gt.Graph(directed=False)
        whole.add_vertex(fx.n)
        whole.add_edge_list(list(zip(fx.src, fx.tgt)))
        degree = whole.degree_property_map("out").a
        order = sorted(range(fx.n), key=lambda v: -int(degree[v]))
    else:
        order, seen = [], set()
        for s in range(fx.n):
            if s not in seen:
                r = breadth_first(g, s) if strategy.endswith("bfs") else Recorder()
                if strategy.endswith("dfs"):
                    gt.dfs_search(g, g.vertex(s), r)
                order += r.found
                seen.update(r.found)
    place = g.new_vp("int")              # the place of each vertex in the order, not the vertex at each place
    for i, v in enumerate(order):
        place[g.vertex(v)] = i
    return [int(c) for c in gt.sequential_vertex_coloring(g, order=place).a]


def compute(variant: str, spec: dict, fx):
    e = spec["params"]
    fn, orientation = e["fn"], e.get("orientation", "none")
    if fx.n == 0:
        return []
    if fn in ("trav_bfs_edges", "trav_bfs_layers", "trav_bfs_labeled") or (
            fn == "ord_dijkstra" and not e.get("weighted")):
        r = breadth_first(graph_of(neighbours(fx)))
        if fn == "trav_bfs_edges":
            return r.tree
        if fn == "trav_bfs_layers":
            return layers(r)
        if fn == "trav_bfs_labeled":
            return labelled(r, fx.directed)
        return unit_dijkstra(r, bool(e.get("preds")))
    if fn == "trav_dfs_events":
        return dfs_events(graph_of(neighbours(fx)))
    if fn == "trav_edge_dfs" and fx.directed and orientation != "ignore":
        return edge_dfs(fx, orientation)
    if fn in ("condensation", "attracting"):
        g = graph_of(neighbours(fx, loops=False, ordered=e.get("order") == "sorted"))
        label, _size, closed = gt.label_components(g, attractors=True)
        return [int(c) if fn == "condensation" or closed[int(c)] else NA for c in label.a]
    if fn == "greedy_color" and not fx.directed and e["strategy"] in ("largest_first", "connected_sequential_bfs",
                                                   "connected_sequential_dfs"):
        return colouring(fx, e["strategy"])
    return None


def version() -> str:
    return f"graph-tool {gt.__version__}"


cell = cell_of(compute)


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
