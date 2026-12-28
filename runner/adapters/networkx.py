"""NetworkX adapter (the adapter protocol).

    prepare(graph) -> handle            the NetworkX graph, nodes added 0..n-1
    load_report(handle) -> dict         loaded_n, loaded_m, degree_digest, edge_digest from the
                                        tool's own graph object
    measure(entry, settings, handle)    the native result of the call
    values(entry, native, handle)       the native result as a flat list of floats
                                        in node order (a scalar is one value;
                                        connected_components: sizes, descending)

`graph` is a mapping with `n` and `edges` or `path`, or `source`
"gen:<family>" and `params` (runner.known.graph_edges).

Conventions mapped here (settings of runner/known.py):
  betweenness {normalized}      nx.betweenness_centrality, unordered pairs
  closeness {normalized: true}  nx.closeness_centrality (wf_improved is the
                                identity on connected graphs)
  harmonic_centrality           nx.harmonic_centrality, raw sum (normalized
                                true is unsupported)
  local_clustering, transitivity, average_clustering
                                NetworkX returns 0 for the undefined case
                                (undefined: zero); "nan" is unsupported
  pagerank {damping, tol, max_iter}
                                nx.pagerank alpha=damping; its stopping rule
                                is N * tol on the L1 change
"""

from __future__ import annotations

import sys
from pathlib import Path

import networkx as nx

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from runner import graphio, known  # noqa: E402

TOOL = "networkx"


class Unsupported(Exception):
    """The adapter cannot compute this cell with these settings."""


def hello() -> dict:
    return {"tool": TOOL, "version": nx.__version__}


def prepare(graph: dict):
    n, edges = known.graph_edges(graph)
    g = nx.DiGraph() if graph.get("directed") else nx.Graph()
    g.add_nodes_from(range(n))
    g.add_edges_from(edges)
    return g


def load_report(g) -> dict:
    return {"loaded_n": g.number_of_nodes(), "loaded_m": g.number_of_edges(),
            "degree_digest": known.digest_degrees([g.degree(v) for v in g.nodes]),
            "edge_digest": graphio.edge_digest(g.edges(), g.is_directed())}


def _need(settings: dict, key: str, allowed) -> None:
    if key in settings and settings[key] not in allowed:
        raise Unsupported(f"{key}={settings[key]!r}")


def measure(entry: str, settings: dict, g):
    s = settings or {}
    if entry == "node_count":
        return g.number_of_nodes()
    if entry == "edge_count":
        return g.number_of_edges()
    if entry == "density":
        if s.get("loops", False):
            raise Unsupported("NetworkX has no loops option for density")
        return nx.density(g)
    if entry == "degree":
        return dict(g.degree())
    if entry == "connected_components":
        return sorted((len(c) for c in nx.connected_components(g)), reverse=True)
    if entry == "strong_components":
        return sorted((len(c) for c in nx.strongly_connected_components(g)), reverse=True)
    if entry == "eccentricity":
        return nx.eccentricity(g)
    if entry == "diameter":
        return nx.diameter(g)
    if entry == "radius":
        return nx.radius(g)
    if entry == "mean_distance":
        return nx.average_shortest_path_length(g)
    if entry == "closeness":
        _need(s, "normalized", (True,))
        return nx.closeness_centrality(g)
    if entry == "harmonic_centrality":
        _need(s, "normalized", (False,))
        return nx.harmonic_centrality(g)
    if entry == "betweenness":
        return nx.betweenness_centrality(g, normalized=bool(s.get("normalized", False)))
    if entry == "triangles":
        return nx.triangles(g)
    if entry == "local_clustering":
        _need(s, "undefined", ("zero",))
        return nx.clustering(g)
    if entry == "transitivity":
        _need(s, "undefined", ("zero",))
        return nx.transitivity(g)
    if entry == "average_clustering":
        _need(s, "undefined", ("zero",))
        return nx.average_clustering(g)
    if entry == "coreness":
        return nx.core_number(g)
    if entry == "pagerank":
        return nx.pagerank(g, alpha=s.get("damping", 0.85), tol=s.get("tol", 1e-6),
                           max_iter=s.get("max_iter", 100))
    if entry == "node_connectivity":
        return nx.node_connectivity(g)
    if entry == "edge_connectivity":
        return nx.edge_connectivity(g)
    if entry == "number_of_spanning_trees":
        return nx.number_of_spanning_trees(g)
    raise Unsupported(f"entry {entry!r}")


def values(entry: str, native, g=None) -> list[float]:
    if isinstance(native, dict):
        return [float(native[v]) for v in sorted(native)]
    if isinstance(native, list):
        return [float(x) for x in native]
    return [float(native)]
