#!/usr/bin/env python3
"""Golden values from NetworkX (Hagberg, Schult, and Swart 2008) for the
graph theory and combinatorics measures (inputs and encodings:
the area's definition oracle): threshold graphs, the weight of a maximum
matching as a bound on approximate ones, travelling salesman tours of the
metric closure, and distances to the nearest of several centers.

    python3 oracles/graph_theory_networkx_oracle.py
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import networkx as nx
from networkx.algorithms import threshold as nx_threshold

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import NA  # noqa: E402
import unit  # noqa: E402

ORACLE = "networkx"
AREA = "graph_theory"
MEASURES = {}


def measure(*names):
    def wrap(f):
        for name in names:
            MEASURES[name] = f
        return f
    return wrap


def simple_undirected(fx):
    g = nx.Graph()
    g.add_nodes_from(range(fx.n))
    g.add_edges_from((a, b) for a, b in zip(fx.src, fx.tgt) if a != b)
    return g


@measure("gt_threshold_is")
def _threshold_is(fx, e):
    return [int(nx_threshold.is_threshold_graph(simple_undirected(fx)))]


@measure("gt_threshold_types")
def _threshold_types(fx, e):
    cs = nx_threshold.creation_sequence(dict(simple_undirected(fx).degree()))
    return [NA] if cs is None else [1 if c == "d" else 0 for c in cs]


@measure("gt_threshold_valid")
def _threshold_valid(fx, e):
    g = simple_undirected(fx)
    cs = nx_threshold.creation_sequence(dict(g.degree()), with_labels=True)
    if cs is None:
        return [NA]
    h = nx_threshold.threshold_graph(cs)
    same = set(h.nodes) == set(g.nodes) and {frozenset(x) for x in h.edges} == {frozenset(x) for x in g.edges}
    return [1 if same else 0]


@measure("gt_match_half_bound", "gt_match_upper_bound")
def _match_bound(fx, e):
    first = {}
    for i, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        if a != b:
            w = fx.weights[i] if fx.weights else 1.0
            key = (min(a, b), max(a, b))
            first[key] = max(first.get(key, w), w)
    g = nx.Graph()
    g.add_nodes_from(range(fx.n))
    g.add_weighted_edges_from((a, b, w) for (a, b), w in first.items())
    opt = sum(g[a][b]["weight"] for a, b in nx.max_weight_matching(g))
    return [opt, opt]


def weighted_graph(fx):
    """The simple graph of the lightest edge between two nodes: its shortest-path distances are
    those of the network with its parallel edges."""
    lightest = {}
    for i, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        if a != b:
            key, w = (min(a, b), max(a, b)), fx.weights[i] if fx.weights else 1.0
            lightest[key] = min(lightest.get(key, w), w)
    g = nx.Graph()
    g.add_nodes_from(range(fx.n))
    g.add_weighted_edges_from((a, b, lightest[(a, b)]) for a, b in sorted(lightest))
    return g


def closure(fx):
    """The graph of shortest-path distances, built as traveling_salesman_problem builds it: an edge
    between every two nodes that a path joins, so the complete graph where the network is connected.
    Where it is not, NetworkX's tour functions are given the graph that lacks those edges and say so
    themselves ("G must be a complete graph.")."""
    if fx.n < 3:
        raise unit.Refused("fewer than three nodes: a tour is a cycle, and there is none to ask for")
    g = weighted_graph(fx)
    dist = {n: d for n, (d, _) in nx.all_pairs_dijkstra(g, weight="weight")}
    gg = nx.Graph()
    gg.add_nodes_from(g)
    for u in g.nodes:
        for v in g.nodes:
            if u != v and v in dist[u]:
                gg.add_edge(u, v, weight=dist[u][v])
    return gg


def rotate(tour, start=0):
    body = tour[:-1]
    at = body.index(start)
    body = body[at:] + body[:at]
    return body + [body[0]]


def length(gg, tour):
    return sum(gg[a][b]["weight"] for a, b in zip(tour, tour[1:]))


@measure("gt_tsp_nn_tour")
def _tsp_nn(fx, e):
    gg = closure(fx)
    try:
        tour = nx.approximation.greedy_tsp(gg, weight="weight", source=0)
    except nx.NetworkXError:
        return [NA]         # NetworkX's own answer: "G must be a complete graph."
    return [length(gg, tour)] + tour


@measure("gt_tsp_christofides_tour")
def _tsp_christofides(fx, e):
    gg = closure(fx)
    try:
        tour = rotate(nx.approximation.christofides(gg, weight="weight"))
    except nx.NetworkXError:
        return [NA]         # NetworkX's own answer: "G must be a complete graph."
    return [length(gg, tour)] + tour


@measure("gt_voronoi_distance")
def _voronoi_distance(fx, e):
    g = nx.MultiDiGraph() if fx.directed else nx.MultiGraph()
    g.add_nodes_from(range(fx.n))
    for i, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        g.add_edge(a, b, weight=fx.weights[i] if fx.weighted else 1.0)
    centers = [0, fx.n // 2] if fx.n >= 2 else [0]
    cells = nx.voronoi_cells(g, centers, weight="weight")
    out = [math.inf] * fx.n         # no centre reaches the node
    for center, members in cells.items():
        if center == "unreachable":
            continue
        d = nx.single_source_dijkstra_path_length(g, center, weight="weight")
        for v in members:
            out[v] = d[v]
    return out


@measure("gt_voronoi_cells")
def _voronoi_cells(fx, e):
    g = nx.MultiDiGraph() if fx.directed else nx.MultiGraph()
    g.add_nodes_from(range(fx.n))
    for i, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        g.add_edge(a, b, weight=fx.weights[i] if fx.weighted else 1.0)
    centers = [0, fx.n // 2] if fx.n >= 2 else [0]
    dist = [nx.single_source_dijkstra_path_length(g, c, weight="weight") for c in centers]
    cells = nx.voronoi_cells(g, centers, weight="weight")
    out = [NA] * fx.n               # no centre reaches the node
    for center, members in cells.items():
        for v in members:
            if center == "unreachable":
                continue
            best = min((d[v], i) for i, d in enumerate(dist) if v in d)
            # networkx's own cell must hold a nearest center; equally near
            # centers are then resolved by the stated (distance, index) rule
            if dist[centers.index(center)][v] != best[0]:
                raise ValueError(f"voronoi_cells put {v} in a farther cell")
            out[v] = best[1]
    return out


def version() -> str:
    return f"networkx {nx.__version__}"


def cell(variant, spec, fx):
    f = MEASURES.get(variant)
    return f(fx, spec["params"]) if f else None


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
