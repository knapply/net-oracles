#!/usr/bin/env python3
# oracle-env: graph-tool
# oracle-entries: graphtool in centrality_extra
"""Golden values from graph-tool (Peixoto 2014, `peixoto2014graphtool`) for the measures of electrical
currents and random walks (current-flow betweenness of nodes and edges, also for given sources and
targets, current-flow closeness, resistance distances and their sum, Kemeny's constant, second-order
centrality), for the communicability of the pairs and the betweenness made of it, and for VoteRank: a
second tool for entries that had NetworkX alone beside the definition. graph-tool is run as a black box
(LGPL: only its public documentation is read), with the calls written in each entry's `graphtool` block.

    $NETORACLES_ORACLE_ENVS/graph-tool/bin/python oracles/graphtool_centrality_oracle.py

The graph is the fixture's, parallel edges and self-loops as they are, with these exceptions, all in the
input. graph-tool counts an undirected self-loop twice and the entries once, so Kemeny's constant gets a
loop with half its weight. The two entries of the communicability read a network without its parallel edges
and get it as its symmetric digraph, a loop one arc: graph-tool then takes the matrix exponential by scaling
and squaring, whose small entries keep their digits; for an undirected graph it takes it from the
eigenvectors, which leaves an error of the size of the largest entry's rounding in every entry (on
activsg200, 200 nodes, the betweenness of node 73 is then 0.0502 where it is 0.0538). The second-order centrality without
weights gets the walk's own probabilities as weights (even_walk).

The current-flow betweenness is asked with solver = "full", the whole inverse of the Laplacian: the default,
a factorization, is 40 times less exact on senate_month (an edge that carries 64.5 is 1.1e-11 of it off, 2.9e-13 with
the inverse), above the entries' tolerance.

The values of an entry that names pairs of nodes are read from graph-tool's matrix, one row per node.
graph-tool takes the components of a network apart where the entries have no value: it is not asked there.
"""

from __future__ import annotations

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
    if fn == "cx_kemeny":
        edges = [(a, b, w / 2 if a == b else w) for a, b, w in edges] if weighted else \
                [(a, b, 0.5 if a == b else 1.0) for a, b, _w in edges]
        weighted = True
    if fn == "cx_second_order" and not weighted:
        edges, weighted = even_walk(fx), True
    if weighted:
        edges = [(a, b, w) for a, b, w in edges if w != 0]            # a weight of 0 joins nothing
    g, w = network(fx, edges)
    w = w if weighted else None
    if fn == "cx_resistance":
        return [tuple(float(x) for x in row) for row in gt.effective_resistance(g, weight=w)]
    if fn == "cx_effective_resistance":
        return [float(gt.kirchhoff_index(g, weight=w))]
    if not one_component(g):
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
    edges = simple_edges(fx, loops=True)
    g, _w = network(fx, edges + [(b, a, w) for a, b, w in edges if a != b], directed=True)
    if fn == "cx_communicability":
        c = gt.communicability(g)
        return [tuple(float(x) for x in c[v]) for v in range(fx.n)]
    return [float(x) for x in gt.communicability_betweenness(g).a]


def compute(variant: str, spec: dict, fx):
    e = spec["params"]
    fn = e["fn"]
    if e.get("as_returned"):            # NetworkX's own constants
        return None
    if fn in CURRENTS:
        return currents(fn, e, fx)
    if fn in ("cx_communicability", "cx_communicability_betweenness"):
        return communicabilities(fn, fx)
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
