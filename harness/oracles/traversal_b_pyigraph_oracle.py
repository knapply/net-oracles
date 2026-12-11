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
from common import (applies, fixture_names, load_area, load_fixture, write_values,  # noqa: E402
                    write_version)

ORACLE = "pyigraph"
AREA = "traversal_b"
NONE = [-1.0]


def merged(fx):
    """{(a, b): weight} of the simple graph, loops dropped, each pair keeping
    the weight of its last edge; undirected pairs as (min, max)."""
    out = {}
    for i, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        if a == b:
            continue
        key = (a, b) if fx.directed else (min(a, b), max(a, b))
        out[key] = fx.weights[i] if fx.weighted else 1.0
    return out


def arcs_of(fx, pairs):
    arcs = sorted(pairs)
    caps = [pairs[p] for p in arcs]
    if not fx.directed:
        arcs, caps = arcs + [(b, a) for a, b in arcs], caps + caps
    return arcs, caps


def flow_value(nv, arcs, caps, s, t):
    g = ig.Graph(n=nv, edges=arcs, directed=True)
    return float(g.maxflow_value(s, t, capacity=caps)) if arcs else 0.0


def compute(e, fx):
    fn, n = e["fn"], fx.n
    pairs = merged(fx)
    if fn == "gb_maxflow":
        if n < 2:
            return NONE
        arcs, caps = arcs_of(fx, pairs)
        return [flow_value(n, arcs, caps, 0, n - 1)]
    if fn == "gb_disjoint_paths":
        if n < 2:
            return NONE
        arcs, _ = arcs_of(fx, pairs)
        if not e.get("nodes"):
            return [flow_value(n, arcs, [1.0] * len(arcs), 0, n - 1)]
        aux = [(2 * v, 2 * v + 1) for v in range(n)] + [(2 * a + 1, 2 * b) for a, b in arcs]
        return [flow_value(2 * n, aux, [1.0] * len(aux), 1, 2 * (n - 1))]
    if fn == "gb_stoer_wagner":
        edges = sorted(pairs)
        g = ig.Graph(n=n, edges=edges)
        if n < 2 or not g.is_connected():
            return NONE   # NetworkX's stoer_wagner refuses these
        return [float(g.mincut_value(capacity=[pairs[p] for p in edges]))]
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


def main() -> None:
    spec = load_area(AREA)
    count = 0
    for name in fixture_names():
        fx = load_fixture(name)
        tags = set(fx.tags) | {"directed" if fx.directed else "undirected"}
        for variant, v in spec.items():
            ospec = v["oracles"].get(ORACLE)
            if (ospec is None or not applies(v, fx) or name in ospec.get("undefined_on", [])
                    or tags & set(ospec.get("undefined_when", []))):
                continue
            values = compute(v["params"], fx)
            if values is None:
                continue
            write_values(ORACLE, name, variant, values)
            count += 1
    print(f"python-igraph {ig.__version__} ({AREA}): wrote {count} golden files")
    write_version(ORACLE, f"python-igraph {ig.__version__}")


if __name__ == "__main__":
    main()
