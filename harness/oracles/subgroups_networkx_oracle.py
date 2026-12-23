#!/usr/bin/env python3
"""Golden values for the subgroups entries (manifest/subgroups.yaml) from
NetworkX (Hagberg, Schult, and Swart 2008).

- Coreness: `nx.core_number` on the simple graph (Graph or DiGraph) with
  self-loops removed, since it rejects multigraphs and loops. The manifest
  records the resulting difference on fixtures with loops or parallel
  edges.
- Maximal cliques and the clique number: `nx.find_cliques` on the
  undirected simple projection.
- Modularity of the fixed partition blocks3 (node v of n in group
  floor(3 v / n)): `nx.community.modularity` on the multigraph, so parallel
  edges and loops count as in igraph.
- Louvain partition quality: the mean modularity of NetworkX's own
  `louvain_communities` partitions over seeds 1 to the entry's `seeds`.

The Louvain modularity of a seed-1 partition (louvain_modularity*) is
written by communities_networkx_oracle.py.

    python3 oracles/subgroups_networkx_oracle.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import networkx as nx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import unit  # noqa: E402

ORACLE = "networkx"
AREA = "subgroups"


def multigraph(fx):
    g = nx.MultiDiGraph() if fx.directed else nx.MultiGraph()
    g.add_nodes_from(range(fx.n))
    for i, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        g.add_edge(a, b, weight=fx.weights[i] if fx.weighted else 1.0)
    return g


def undirected_simple(fx):
    g = nx.Graph()
    g.add_nodes_from(range(fx.n))
    g.add_edges_from((a, b) for a, b in zip(fx.src, fx.tgt) if a != b)
    return g


def compute(e: dict, fx):
    fn = e["fn"]
    if fn == "coreness":
        if e.get("mode", "all") != "all":
            return None
        g = nx.DiGraph() if fx.directed else nx.Graph()
        g.add_nodes_from(range(fx.n))
        g.add_edges_from((a, b) for a, b in zip(fx.src, fx.tgt) if a != b)
        core = nx.core_number(g)
        return [core[v] for v in range(fx.n)]
    if fn in ("max_cliques", "clique_number"):
        cliques = [tuple(sorted(c)) for c in nx.find_cliques(undirected_simple(fx))]
        if fn == "clique_number":
            return [max((len(c) for c in cliques), default=0)]
        return [c for c in cliques if len(c) >= e.get("min_size", 0)]
    weight = "weight" if e.get("weighted", False) else None
    resolution = e.get("resolution", 1.0)
    if fn == "modularity":
        if e.get("partition", "blocks3") != "blocks3":
            return None
        blocks = [3 * v // fx.n for v in range(fx.n)]
        groups = [{v for v in range(fx.n) if blocks[v] == c} for c in sorted(set(blocks))]
        return [nx.community.modularity(multigraph(fx), groups, weight=weight,
                                        resolution=resolution)]
    if fn == "louvain_quality":
        g = multigraph(fx)
        qs = []
        for seed in range(1, e["seeds"] + 1):
            groups = nx.community.louvain_communities(g, weight=weight, resolution=resolution,
                                                      seed=seed)
            qs.append(nx.community.modularity(g, groups, weight=weight, resolution=resolution))
        return [sum(qs) / len(qs)]
    return None


def version() -> str:
    return f"networkx {nx.__version__}"


def cell(variant, spec, fx):
    return compute(spec["params"], fx)


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
