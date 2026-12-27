#!/usr/bin/env python3
# oracle-env: graph-tool
# oracle-entries: graphtool in traversal motifs_directed4
"""Golden values from graph-tool's searches (Peixoto 2014, `peixoto2014graphtool`; the Boost Graph
Library's breadth-first and depth-first search): a second tool for entries whose sequence follows
from a stated neighbour order. Its strongly connected components and its greedy vertex colouring in
such an order (component_labels, colouring) are written here, beside the graphs they need, and
answered by graphtool_more_oracle.py, which has the areas connectivity and matching.
Its census of directed motifs of four nodes is here too: the counts are graph-tool's, and
graph-tool's isomorphism finds the class each belongs to among the entry's representatives.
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

import math
import sys
from itertools import islice

import graph_tool.all as gt

from tool_common import cell_of, weights  # noqa: I001  (puts the harness on the path)
from common import NA  # noqa: E402
from motifs_directed4_definition_oracle import CONNECTED, ISOCLASS4  # noqa: E402
import unit  # noqa: E402

ORACLE = "graphtool"
AREA = ("traversal", "motifs_directed4")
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


def lightest(fx):
    """Per node, its neighbours in the entry's order with the length of the lightest of parallel arcs."""
    w = weights(fx)
    return [[(v, min(w[i] for i in ids)) for v, ids in row] for row in neighbours(fx)]


class Settler(gt.DijkstraVisitor):
    """Dijkstra's search as graph-tool reports it: the vertices found, those settled, the arcs that
    shortened a distance and the arcs looked at, each in its order."""

    def __init__(self):
        self.found, self.settled, self.parent, self.looked = [], [], {}, []

    def discover_vertex(self, u):
        self.found.append(int(u))

    def examine_vertex(self, u):
        self.settled.append(int(u))

    def edge_relaxed(self, e):
        self.parent[int(e.target())] = int(e.source())

    def examine_edge(self, e):
        self.looked.append(e)


def dijkstra(fx, preds):
    """Dijkstra's search from node 0 with the weights as lengths. Equal lengths make it the breadth-first
    search. Otherwise graph-tool's own search, where no two nodes settle at the same distance: with a tie
    the heap of each tool settles one of them first, and the sequence is a choice of the tool (None)."""
    near = lightest(fx)
    lengths = {w for row in near for _, w in row}
    if len(lengths) <= 1 and all(w > 0 for w in lengths):
        step = max(lengths, default=1.0)
        rows = unit_dijkstra(breadth_first(graph_of(near)), preds)
        return rows if preds else [(v, d * step, u) for v, d, u in rows]
    g = graph_of(near)
    length = g.new_ep("double", vals=[w for row in near for _, w in row])
    r = Settler()
    dist, _ = gt.dijkstra_search(g, length, g.vertex(0), r)
    d = {v: float(dist.a[v]) for v in r.settled}
    if len(set(d.values())) < len(d):
        return unit.nothing("two nodes at the same distance: more than one order")
    if not preds:
        return [(v, d[v], r.parent.get(v, NA)) for v in r.settled]
    into = {v: [] for v in r.found}
    for e in r.looked:
        u, v = int(e.source()), int(e.target())
        if d[u] + length[e] == d[v]:              # a loop of length 0 makes its node its own predecessor
            into[v].append(u)
    return [tuple([v] + into[v]) for v in r.found]


def bellman_ford(fx):
    """The nodes in the order they are first reached, their distances and nearer neighbours. Written where
    every length is the same: the queue then serves the nodes in breadth-first order."""
    near = lightest(fx)
    lengths = {w for row in near for _, w in row}
    if len(lengths) > 1 or any(w <= 0 for w in lengths):
        return unit.nothing("the lengths are not one number above 0: the order is a choice of the tool")
    step, r = max(lengths, default=1.0), breadth_first(graph_of(near))
    d = depths(r)
    return [(v, d[v] * step, *into) for v, *into in unit_dijkstra(r, True)]


def one_path(fx, weighted):
    """The shortest path from node 0 to node n - 1 and its length: ([], None) without a path, None where
    more than one path has the least length (which one is reported is a choice of the tool)."""
    if fx.n < 2:
        return unit.nothing("fewer than two nodes")
    near = [[(v, w if weighted else 1.0) for v, w in row] for row in lightest(fx)]
    if any(w == 0 for row in near for _, w in row):
        return unit.nothing("an arc of length 0: paths of equal length")
    g = graph_of(near)
    length = g.new_ep("double", vals=[w for row in near for _, w in row]) if weighted and fx.weighted else None
    s, t = g.vertex(0), g.vertex(fx.n - 1)
    nodes, _ = gt.shortest_path(g, s, t, weights=length)
    if not nodes:
        return [], None
    # counted by listing two at most: count_shortest_paths of graph-tool 4.1 missed paths on weighted graphs (finding F126)
    if len(list(islice(gt.all_shortest_paths(g, s, t, weights=length, epsilon=1e-12), 2))) != 1:
        return unit.nothing("several shortest paths: which is reported is a choice of the tool")
    return [int(v) for v in nodes], float(gt.shortest_distance(g, s, t, weights=length))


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


def component_labels(fx, order, attracting):
    """The strongly connected component of every node, numbered as graph-tool completes them;
    attracting: NA for a node of a component that some arc leaves."""
    g = graph_of(neighbours(fx, loops=False, ordered=order == "sorted"))
    label, _size, closed = gt.label_components(g, attractors=True)
    return [NA if attracting and not closed[int(c)] else int(c) for c in label.a]


def motif_census(fx):
    """gt.motifs lists the connected subgraphs of four nodes by class with their counts; each class
    goes to the place of the representative it is isomorphic to (one, or the script stops)."""
    classes = []
    for i in CONNECTED:
        arcs = [tuple(map(int, a.split(">"))) for a in ISOCLASS4[i].split(",")]
        classes.append(digraph(4, arcs))
    out = [0.0] * len(classes)
    simple = digraph(fx.n, sorted({(a, b) for a, b in zip(fx.src, fx.tgt) if a != b}))
    if fx.n >= 4:
        for motif, count in zip(*gt.motifs(simple, 4)):
            (place,) = [i for i, c in enumerate(classes) if c.num_edges() == motif.num_edges()
                        and gt.isomorphism(c, motif)]
            out[place] += float(count)
    return out


def compute(variant: str, spec: dict, fx):
    e = spec["params"]
    fn, orientation = e["fn"], e.get("orientation", "none")
    if fn == "motif_census":
        return motif_census(fx)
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
    if fn == "ord_dijkstra":
        return dijkstra(fx, bool(e.get("preds")))
    if fn == "ord_bellman_ford":
        return bellman_ford(fx)
    if fn in ("ord_bidir_bfs", "ord_bidir_dijkstra", "ord_astar"):
        found = one_path(fx, fn != "ord_bidir_bfs")
        if found is None:
            return None
        path, length = found
        if not path:
            return [NA, math.inf] if fn == "ord_bidir_dijkstra" else [NA]       # no path
        return path + [length] if fn == "ord_bidir_dijkstra" else path
    if fn == "trav_dfs_events":
        return dfs_events(graph_of(neighbours(fx)))
    if fn == "trav_edge_dfs" and fx.directed and orientation != "ignore":
        return edge_dfs(fx, orientation)
    return None


def version() -> str:
    return f"graph-tool {gt.__version__}"


cell = cell_of(compute)


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
