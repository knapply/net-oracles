#!/usr/bin/env python3
# oracle-env: pyigraph
"""Golden values from python-igraph (Csardi and Nepusz 2006) for the flow and
cut entries of the traversal_b area: the maximum flow value between 0 and
n - 1, the numbers of edge- and node-disjoint paths between them (Menger
1927, as maximum flows of unit capacity), and the global minimum cut weight
(Stoer and Wagner 1997), the width of a DAG (Dilworth 1950, through a maximum
bipartite matching), the 2-edge-connected subgraphs (the components
without the bridges), and the total length of a minimum cycle basis of
an unweighted graph. igraph is run as a black box.

The graphs are those the area's NetworkX oracle reads: parallel edges merged
with the weight of the last one, an undirected edge an arc each way. Disjoint
paths are counted on NetworkX's documented auxiliary digraphs (unit
capacities; for node-disjoint paths each node v split into vA -> vB and each
edge u -> v as uB -> vA), so an edge between 0 and n - 1 is one of the paths.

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


def arcs_of(fx):
    """Every edge as an arc of its own with its weight as the capacity, an undirected one an arc each
    way; loops dropped (they cross no cut)."""
    kept = [i for i, (a, b) in enumerate(zip(fx.src, fx.tgt)) if a != b]
    arcs = [(fx.src[i], fx.tgt[i]) for i in kept]
    caps = [fx.weights[i] if fx.weighted else 1.0 for i in kept]
    if not fx.directed:
        arcs, caps = arcs + [(b, a) for a, b in arcs], caps + caps
    return arcs, caps


def flow_value(nv, arcs, caps, s, t):
    g = ig.Graph(n=nv, edges=arcs, directed=True)
    return float(g.maxflow_value(s, t, capacity=caps)) if arcs else 0.0


def compute(e, fx):
    fn, n = e["fn"], fx.n
    if fn == "gb_maxflow":
        if n < 2:
            return NONE
        arcs, caps = arcs_of(fx)
        return [flow_value(n, arcs, caps, 0, n - 1)]
    if fn == "gb_disjoint_paths":
        if n < 2:
            return NONE
        arcs, _ = arcs_of(fx)
        if not e.get("nodes"):
            return [flow_value(n, arcs, [1.0] * len(arcs), 0, n - 1)]
        # Paths that differ in no node are one path (the definition): parallel edges from 0 to n - 1 count once, and
        # elsewhere the capacity 1 of a node leaves room for one of them.
        aux = [(2 * v, 2 * v + 1) for v in range(n)] + [(2 * a + 1, 2 * b) for a, b in sorted(set(arcs))]
        return [flow_value(2 * n, aux, [1.0] * len(aux), 1, 2 * (n - 1))]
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
