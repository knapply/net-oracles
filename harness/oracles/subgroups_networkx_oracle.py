#!/usr/bin/env python3
"""Golden values for cohesive subgroups and partition quality from NetworkX (Hagberg, Schult,
and Swart 2008).

- Coreness: `nx.core_number`, which refuses self-loops and multigraphs, on the simple graph
  without loops (a directed network keeps its arcs: the degree is in- plus out-degree).
- Maximal cliques and the clique number: `nx.find_cliques` on the simple undirected graph.
- Modularity of the fixed partition `blocks3`: `nx.community.modularity` on the multigraph.
- Louvain quality: the mean, over seeds 1 to `seeds`, of the modularity of NetworkX's own
  Louvain partition (`louvain_communities(seed = s)`) on the multigraph.

NetworkX's `modularity` without edges is 0 by its own rule. The entries louvain_modularity and
louvain_modularity_resolution of this area are written by communities_networkx_oracle.py.

    python3 oracles/subgroups_networkx_oracle.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import networkx as nx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import unit  # noqa: E402
from tool_common import node_rule  # noqa: E402

ORACLE = "networkx"
AREA = "subgroups"


def multigraph(fx):
    g = nx.MultiDiGraph() if fx.directed else nx.MultiGraph()
    g.add_nodes_from(range(fx.n))
    for i, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        g.add_edge(a, b, weight=fx.weights[i] if fx.weighted else 1.0)
    return g


def simple(fx, directed: bool):
    g = nx.DiGraph() if directed else nx.Graph()
    g.add_nodes_from(range(fx.n))
    g.add_edges_from((a, b) for a, b in zip(fx.src, fx.tgt) if a != b)
    return g


def groups_of(labels) -> list[set[int]]:
    out: dict = {}
    for v, c in enumerate(labels):
        out.setdefault(c, set()).add(v)
    return list(out.values())


def cell(variant: str, spec: dict, fx):
    e = spec["params"]
    fn = e["fn"]
    weight = "weight" if e.get("weighted") else None
    if fn == "coreness" and e["mode"] == "all":
        core = nx.core_number(simple(fx, fx.directed))
        return [core[v] for v in range(fx.n)]
    if fn == "max_cliques":
        return [tuple(sorted(c)) for c in nx.find_cliques(simple(fx, False))
                if len(c) >= e.get("min_size", 0)]
    if fn == "clique_number":
        return [max((len(c) for c in nx.find_cliques(simple(fx, False))), default=0)]
    if fn == "modularity":
        groups = groups_of(node_rule(e["partition"], fx.n))
        return [nx.community.modularity(multigraph(fx), groups, weight=weight,
                                        resolution=e.get("resolution", 1.0))]
    if fn == "louvain_quality":
        g = multigraph(fx)
        res = e.get("resolution", 1.0)
        qs = [nx.community.modularity(
            g, nx.community.louvain_communities(g, weight=weight, resolution=res, seed=s),
            weight=weight, resolution=res) for s in range(1, e["seeds"] + 1)]
        return [sum(qs) / len(qs)]
    return None


def version() -> str:
    return f"networkx {nx.__version__}"


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
