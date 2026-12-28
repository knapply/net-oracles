#!/usr/bin/env python3
# oracle-env: pyigraph
"""Golden values from python-igraph (Csardi and Nepusz 2006) for the flow and
cut entries of the traversal_b area: the maximum flow value between 0 and
n - 1, the numbers of edge- and node-disjoint paths between them (Menger
1927), and the global minimum cut weight
(Stoer and Wagner 1997), the width of a DAG (Dilworth 1950, through a maximum
bipartite matching), the 2-edge-connected subgraphs (the components
without the bridges), and the total length of a minimum cycle basis of
an unweighted graph. igraph is run as a black box.

igraph gets the network as it is: undirected or directed, with its loops and
parallel edges, each of its own weight. Its vertex_disjoint_paths leaves out the
edges that join the two nodes (neighbors = "ignore"), which are one path more:
paths that differ in no node are one, however many parallel edges there are.

    ~/oracle-envs/pyigraph/bin/python oracles/traversal_b_pyigraph_oracle.py
"""

from __future__ import annotations

import sys
from pathlib import Path

try:
    import igraph as ig
except ImportError:  # the tool is not installed here
    print("python-igraph is not installed")
    sys.exit(3)

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import NA, applies  # noqa: E402
import unit  # noqa: E402

ORACLE = "pyigraph"
AREA = "traversal_b"
NONE = [NA]             # no value (written NA): reference format 2, runner/cells.py


def graph(fx):
    return ig.Graph(n=fx.n, edges=list(zip(fx.src, fx.tgt)), directed=fx.directed)


def compute(e, fx):
    fn, n = e["fn"], fx.n
    last = n - 1
    if fn == "gb_maxflow":
        if n < 2:
            return NONE
        return [float(graph(fx).maxflow_value(0, last, capacity=fx.weights if fx.weighted else None))]
    if fn == "gb_disjoint_paths":
        if n < 2:
            return NONE
        g = graph(fx)
        if not e.get("nodes"):
            return [float(g.edge_disjoint_paths(0, last))]
        beside = g.vertex_disjoint_paths(0, last, neighbors="ignore")
        return [float(beside + 1 if g.are_adjacent(0, last) else beside)]
    if fn == "gb_stoer_wagner":
        g = ig.Graph(n=n, edges=list(zip(fx.src, fx.tgt)))
        if n < 2 or not g.is_connected():
            return NONE   # NetworkX's stoer_wagner refuses these
        return [float(g.mincut_value(capacity=fx.weights if fx.weighted else [1.0] * len(fx.src)))]
    if fn == "gb_antichain_width":
        # Dilworth: on a DAG the width is n minus a maximum matching of the
        # bipartite graph of reachability pairs (u reaches v, u != v).
        g = ig.Graph(n=n, edges=list(zip(fx.src, fx.tgt)), directed=True)
        if not g.is_dag():
            return NONE
        reach = [(u, v) for u in range(n) for v in g.subcomponent(u, mode="out") if v != u]
        b = ig.Graph.Bipartite([False] * n + [True] * n, [(u, n + v) for u, v in reach])
        return [float(n - len(b.maximum_bipartite_matching()))]
    if fn == "gb_k_edge_subgraphs" and e.get("k", 2) == 2:
        # For k = 2 the maximal 2-edge-connected induced subgraphs are the
        # components left when the bridges are removed.
        g = ig.Graph(n=n, edges=[(a, b) for a, b in zip(fx.src, fx.tgt) if a != b])
        g.delete_edges(sorted(g.bridges()))
        return [float(c) for c in g.connected_components().membership]
    if fn == "gb_mcb_weight":
        # Unweighted only (manifest): the total length of a minimum cycle basis.
        g = ig.Graph(n=n, edges=list(zip(fx.src, fx.tgt)))
        return [float(sum(len(c) for c in g.minimum_cycle_basis()))]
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
