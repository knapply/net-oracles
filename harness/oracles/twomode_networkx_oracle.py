#!/usr/bin/env python3
"""Golden values from NetworkX (Hagberg, Schult, and Swart 2008) for ego
networks (`ego_graph`) and two-mode networks (the `bipartite` module).

Ego measures use the simple graph (parallel edges collapsed, self-loops
dropped), as the entry does. Undefined values are written as -1, as the
entry adapter does.

    python3 oracles/twomode_networkx_oracle.py
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import networkx as nx
import numpy as np
from networkx.algorithms import bipartite

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import FIXTURES, load_area  # noqa: E402
import unit  # noqa: E402

ORACLE = "networkx"
AREA = "twomode"
UNDEFINED = math.nan     # written nan (reference format 2, runner/cells.py)


def manifest() -> dict:
    return load_area("twomode")


def node_types(fx):
    return json.loads((FIXTURES / fx.name / "meta.json").read_text()).get("type")


def simple_graph(fx):
    g = nx.DiGraph() if fx.directed else nx.Graph()
    g.add_nodes_from(range(fx.n))
    g.add_edges_from((a, b) for a, b in zip(fx.src, fx.tgt) if a != b)
    return g


def weighted_graph(fx):
    g = nx.Graph()
    g.add_nodes_from(range(fx.n))
    for i, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        w = fx.weights[i] if fx.weighted else 1.0
        if g.has_edge(a, b):
            g[a][b]["weight"] += w  # NetworkX's bipartite functions take a simple graph: parallel edges add
        else:
            g.add_edge(a, b, weight=w)
    return g


def ego_nodes(g, v, order, mode, center):
    """Nodes of NetworkX's ego graph: successors for `out`, predecessors
    (on the reversed graph) for `in`, both directions for `all`."""
    if g.is_directed() and mode == "in":
        h = nx.ego_graph(g.reverse(copy=True), v, radius=order, center=center)
    else:
        h = nx.ego_graph(g, v, radius=order, center=center,
                         undirected=g.is_directed() and mode == "all")
    return set(h.nodes())


def ego_values(fx, e):
    g = simple_graph(fx)
    fn, order, mode = e["fn"], e.get("order", 1), e.get("mode", "all")
    out = []
    for v in range(fx.n):
        if fn == "ego_size":
            nodes = ego_nodes(g, v, order, mode, center=e.get("mindist", 0) == 0)
            out.append(float(len(nodes)))
            continue
        if fn == "ego_members":
            nodes = ego_nodes(g, v, order, mode, center=e.get("mindist", 0) == 0)
            out.append(tuple(float(u) for u in sorted(nodes)))
            continue
        measure = e["measure"]
        if measure == "betweenness":
            h = g.subgraph(ego_nodes(g, v, order, mode, center=True))
            out.append(nx.betweenness_centrality(h, normalized=False)[v])
            continue
        h = g.subgraph(ego_nodes(g, v, order, mode, center=False))
        if measure == "ties":
            out.append(float(h.number_of_edges()))
        elif measure == "density":
            out.append(nx.density(h) if h.number_of_nodes() > 1 else UNDEFINED)
        elif measure == "components":
            count = (nx.number_weakly_connected_components(h) if h.is_directed()
                     else nx.number_connected_components(h))
            out.append(float(count))
        else:
            return None
    return out


def projection_edges(p):
    out = []
    for a, b, w in p.edges(data="weight"):
        a, b = min(a, b), max(a, b)
        out.append((float(a), float(b), float(w)))
    return sorted(out)


def numpy_projection(g, first, second, onto_second, weight, loops=False):
    """Cosine, sample covariance (np.cov) and Pearson correlation
    (np.corrcoef) of the rows of the binary biadjacency matrix, for the
    projected pairs (at least one shared partner), u < v."""
    rows, cols = (second, first) if onto_second else (first, second)
    a = np.asarray(bipartite.biadjacency_matrix(g, row_order=rows, column_order=cols,
                                                weight=None).todense(), dtype=float)
    shared = a @ a.T
    with np.errstate(all="ignore"):
        if weight == "cosine":
            norm = np.sqrt(a.sum(axis=1))
            m = shared / np.outer(norm, norm)
        elif weight == "covariance":
            m = np.atleast_2d(np.cov(a))        # of one row numpy gives a number, not a matrix
        else:
            m = np.atleast_2d(np.corrcoef(a))
    out = []
    for i in range(len(rows)):
        for j in range(i if loops else i + 1, len(rows)):
            if shared[i, j] > 0:
                out.append((float(rows[i]), float(rows[j]), float(m[i, j])))
    return sorted(out)


def product_weight(g, u, v):
    return sum(g[u][e]["weight"] * g[v][e]["weight"] for e in set(g[u]) & set(g[v]))


def projection_loops(g, first, second, nodes, e, weight):
    """The projection with its diagonal: NetworkX's projected pairs, and
    for each node with a partner its pair with itself (the count of its
    partners, nx.degree; the sum of its squared weights by the same
    product_weight; np.cov's variance)."""
    if weight in ("cosine", "covariance", "correlation"):
        return numpy_projection(g, first, second, e["second"], weight, loops=True)
    if weight == "count":
        out = projection_edges(bipartite.weighted_projected_graph(g, nodes))
        diag = {u: float(g.degree(u)) for u in nodes}
    else:
        out = projection_edges(bipartite.generic_weighted_projected_graph(
            g, nodes, weight_function=lambda b, u, v: product_weight(b, u, v)))
        diag = {u: float(product_weight(g, u, u)) for u in nodes}
    return sorted(out + [(float(u), float(u), w) for u, w in diag.items() if g.degree(u) > 0])


def twomode_values(fx, types, e):
    g = weighted_graph(fx)
    first = [v for v in range(fx.n) if types[v] == 0]
    second = [v for v in range(fx.n) if types[v] == 1]
    if e["fn"] == "project":
        nodes = second if e["second"] else first
        weight = e.get("weight", "count")
        if e.get("loops"):
            return projection_loops(g, first, second, nodes, e, weight)
        if weight == "count":
            return projection_edges(bipartite.weighted_projected_graph(g, nodes))
        if weight == "newman":
            return projection_edges(bipartite.collaboration_weighted_projected_graph(g, nodes))
        if weight in ("jaccard", "overlap"):
            return projection_edges(bipartite.overlap_weighted_projected_graph(
                g, nodes, jaccard=weight == "jaccard"))
        if weight in ("cosine", "covariance", "correlation"):
            return numpy_projection(g, first, second, e["second"], weight)
        return projection_edges(bipartite.generic_weighted_projected_graph(
            g, nodes, weight_function=lambda b, u, v: product_weight(b, u, v)))
    measure = e["measure"]
    if measure == "density":
        return [bipartite.density(g, first)]
    if measure == "degree":
        d = bipartite.degree_centrality(g, first)
    elif measure == "closeness":
        if not e.get("normalized", True):
            return None
        d = bipartite.closeness_centrality(
            g, first, normalized=e.get("unreachable") == "wasserman_faust")
    elif measure == "betweenness":
        if e.get("normalized", True):
            try:
                d = bipartite.betweenness_centrality(g, first)
            except ZeroDivisionError:
                raise unit.Refused("the normalization divides by the largest betweenness a node of the mode "
                                   "can have, which is 0 when the other mode has one node or none") from None
        else:
            d = nx.betweenness_centrality(g, normalized=False)
    else:
        return None
    return [float(d[v]) for v in range(fx.n)]


def compute(fx, e):
    if e["fn"] in ("ego_size", "ego_members", "ego_summary"):
        return ego_values(fx, e)
    types = node_types(fx)
    if types is None:
        return None
    return twomode_values(fx, types, e)


def version() -> str:
    return f"networkx {nx.__version__}"


def cell(variant, spec, fx):
    return compute(fx, spec["params"])


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
