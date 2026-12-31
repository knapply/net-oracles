#!/usr/bin/env python3
# oracle-env: graph-tool
# oracle-entries: graphtool in centrality_extra
"""Golden values from graph-tool (Peixoto 2014, `peixoto2014graphtool`) for the measures of electrical
currents and random walks (current-flow betweenness of nodes and edges, also for given sources and
targets, current-flow closeness, resistance distances and their sum, Kemeny's constant, second-order
centrality), for the communicability of the pairs and the betweenness made of it, for shortest-path betweenness
from sampled sources (its pivots), for percolation centrality, and for VoteRank: a second tool for entries that had NetworkX alone beside the definition. graph-tool is run as a black box
(LGPL: only its public documentation is read), with the calls written in each entry's `graphtool` block.

    $NETORACLES_ORACLE_ENVS/graph-tool/bin/python oracles/graphtool_centrality_oracle.py

The graph is the fixture's, undirected, its parallel edges and self-loops as they are; what graph-tool makes
of them is its answer. graph-tool counts an undirected self-loop twice, as documented, so on a network with
self-loops Kemeny's constant and the communicability are those of its reading, which the manifest names. The two
entries of the communicability read a network without its parallel edges and are asked on that. The second-order
centrality without weights is that of a walk the entry defines, which graph-tool has as weights: it gets the
walk's own probabilities (even_walk).

The current-flow betweenness is asked with solver = "full", the whole inverse of the Laplacian: the default,
a factorization, is 40 times less exact on senate_month (an edge that carries 64.5 is 1.1e-11 of it off, 2.9e-13 with
the inverse), above the entries' tolerance.

The values of an entry that names pairs of nodes are read from graph-tool's matrix, one row per node.
graph-tool takes the components of a network apart where the entries have no value: it is not asked there.
"""

from __future__ import annotations

import random
import sys

import graph_tool.all as gt

from tool_common import cell_of, simple_edges, weights  # noqa: I001  (puts the harness on the path)
import unit  # noqa: E402

ORACLE = "graphtool"
AREA = "centrality_extra"
CURRENTS = ("cx_current_flow", "cx_current_flow_subset", "cx_current_flow_closeness", "cx_resistance",
            "cx_effective_resistance", "cx_kemeny", "cx_second_order")
gt.openmp_set_num_threads(1)


def network(fx, edges, directed: bool = False):
    g = gt.Graph(directed=directed)
    g.add_vertex(fx.n)
    w = g.new_ep("double")
    if edges:
        g.add_edge_list(edges, eprops=[w])
    return g, w


def nodes(n: int, rule: str) -> list[int]:
    """The sources and targets the entries name."""
    return [v for v in range(n) if v % {"even": 2, "thirds": 3}[rule] == 0]


def one_component(g) -> bool:
    return len(gt.label_components(g, directed=False)[1]) <= 1


def even_walk(fx) -> list[tuple[int, int, float]]:
    """The walk of Kermarrec and others (2009) on the simple network: a step from i to its neighbour j with
    probability 1 / max(d_i, d_j), and a loop with what is left at each node, so that every strength is 1."""
    pairs = simple_edges(fx, undirected=True)
    d = [0] * fx.n
    for a, b, _w in pairs:
        d[a] += 1
        d[b] += 1
    edges = [(a, b, 1.0 / max(d[a], d[b])) for a, b, _w in pairs]
    left = [1.0] * fx.n
    for a, b, p in edges:
        left[a] -= p
        left[b] -= p
    return edges + [(v, v, left[v]) for v in range(fx.n) if left[v] > 0]


def currents(fn: str, e: dict, fx):
    n, weighted = fx.n, bool(e.get("weighted"))
    if n == 0:
        raise unit.Declined("no nodes")
    if weighted and any(w < 0 for w in fx.weights):
        raise unit.Declined("a negative weight")
    edges = list(zip(fx.src, fx.tgt, weights(fx)))
    if fn in ("cx_resistance", "cx_effective_resistance") and weighted:
        if any(w == 0 for a, b, w in edges if a != b):
            raise unit.Declined("a resistance of 0")
        edges = [(a, b, 1.0 / w) for a, b, w in edges if a != b]      # the weights are resistances
    if fn == "cx_second_order" and not weighted:
        edges, weighted = even_walk(fx), True
    g, w = network(fx, edges)
    w = w if weighted else None
    if fn == "cx_resistance":
        return [tuple(float(x) for x in row) for row in gt.effective_resistance(g, weight=w)]
    if fn == "cx_effective_resistance":
        return [float(gt.kirchhoff_index(g, weight=w))]
    if not one_component(g if w is None else gt.GraphView(g, efilt=g.new_ep("bool", vals=w.a != 0))):
        raise unit.Declined("more than one component")
    if n == 1 and fn in ("cx_kemeny", "cx_second_order"):
        raise unit.Declined("one node: no step to take")
    if fn == "cx_kemeny":
        return [float(gt.kemeny_constant(g, weight=w))]
    if fn == "cx_second_order":
        return [float(x) for x in gt.second_order_centrality(g, weight=w).a]
    if fn == "cx_current_flow_closeness":
        return [float(x) for x in gt.current_flow_closeness(g, weight=w, norm=False).a]
    ends = {}
    if fn == "cx_current_flow_subset":
        ends = {"sources": nodes(n, e.get("sources", "even")), "targets": nodes(n, e.get("targets", "thirds"))}
    of_edges, normalized = e.get("output") == "edges", e.get("normalized", True)
    if normalized and n < 3:
        raise unit.Declined("no pair of other nodes")
    vb, eb = gt.current_flow_betweenness(g, weight=w, norm=normalized and not of_edges,
                                       solver="full", **ends)
    if not of_edges:
        return [float(x) for x in vb.a]
    scale = 1.0 / ((n - 1) * (n - 2)) if normalized else 0.5
    if fn == "cx_current_flow_subset" and not normalized:
        return None
    return [float(x) * scale for x in eb.a]


def communicabilities(fn: str, fx):
    if fx.n == 0:
        raise unit.Declined("no nodes")
    g, _w = network(fx, simple_edges(fx, loops=True))
    if fn == "cx_communicability":
        c = gt.communicability(g)
        return [tuple(float(x) for x in c[v]) for v in range(fx.n)]
    return [float(x) for x in gt.communicability_betweenness(g).a]


def sampled(e: dict, fx):
    """Betweenness from the entry's sampled sources, given to graph-tool as its pivots, on the network with parallel
    edges as one of the least length."""
    if not fx.n:
        return []
    weighted, of_edges = bool(e.get("weighted")), e.get("output") == "edges"
    if of_edges and (fx.n < 2 or not fx.src):
        raise unit.Declined("no edge, or no pair of nodes")
    if weighted and any(x <= 0 for x in fx.weights):
        raise unit.Declined("a length of 0 or below")
    g, w = network(fx, simple_edges(fx, keep="min" if weighted else None), fx.directed)
    pivots = random.Random(e["seed"]).sample(list(range(fx.n)), min(e["sample"], fx.n))
    vb, eb = gt.betweenness(g, pivots=pivots, weight=w if weighted else None, norm=bool(e.get("normalized")))
    if of_edges:
        ends = [(a, b) if fx.directed else (min(a, b), max(a, b)) for a, b in zip(fx.src, fx.tgt)]
        at = {(int(a), int(b)) if fx.directed else (min(int(a), int(b)), max(int(a), int(b))): float(eb[x])
              for x in g.edges() for a, b in [(x.source(), x.target())]}
        return [at.get(x, 0.0) / ends.count(x) for x in ends]        # split among parallel edges
    return [float(x) for x in vb.a[:fx.n]]


def compute(variant: str, spec: dict, fx):
    e = spec["params"]
    fn = e["fn"]
    if e.get("as_returned"):            # NetworkX's own constants
        return None
    if fn in CURRENTS:
        return currents(fn, e, fx)
    if fn in ("cx_communicability", "cx_communicability_betweenness"):
        return communicabilities(fn, fx)
    if fn == "cx_betweenness_subset" and "sample" in e and e.get("normalized") and not e.get("endpoints"):
        return sampled(e, fx)
    if fn == "cx_percolation" and not e.get("weighted"):
        if fx.n < 3:
            raise unit.Declined("fewer than three nodes: division by n - 2")
        g, _w = network(fx, simple_edges(fx), fx.directed)
        states = g.new_vp("double", vals=[(37 * v) % 11 / 10 for v in range(fx.n)])
        return [float(x) for x in gt.percolation_centrality(g, states=states).a[:fx.n]]
    if fn == "cx_voterank":
        if not fx.n:
            return []
        g, _w = network(fx, list(zip(fx.src, fx.tgt, weights(fx))), fx.directed)
        return [float(v) for v in gt.voterank(g)]
    return None


def version() -> str:
    return f"graph-tool {gt.__version__}"


cell = cell_of(compute)


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
