#!/usr/bin/env python3
"""Golden values from NetworkX (Hagberg, Schult, and Swart 2008) for group
C's NetworkX-ordered results (see the area's definition oracle). Each fixture is
built by adding nodes 0..n and then its edges in order (a multigraph when
it has parallel edges), so NetworkX's adjacency order is the edge order.

    python3 oracles/nx_order_networkx_oracle.py
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import networkx as nx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import common  # noqa: E402
from common import NA  # noqa: E402  (no value: written NA)
import unit  # noqa: E402
from runner import objects  # noqa: E402

ORACLE = "networkx"
AREA = "nx_order"

try:
    import pandas  # noqa: F401  (NetworkX's prominent_group needs it)

    HAVE_PANDAS = True
except ImportError:
    HAVE_PANDAS = False


def spreading_ties(H, labelled, method, alpha, max_iter, rel=1e-9):
    """Nodes whose best class score is tied (within `rel` of it) with
    another class's, from the published iteration F <- P F + B evaluated in
    floating point. NetworkX's argmax decides those by platform rounding
    (fused multiply-add, vendor BLAS), so they are not comparable."""
    import numpy as np

    X = nx.to_scipy_sparse_array(H).toarray()
    n = X.shape[0]
    classes = sorted(set(labelled.values()))
    deg = X.sum(axis=0)
    deg[deg == 0] = 1
    B = np.zeros((n, len(classes)))
    if method == "consistency":
        P = alpha * (X / np.sqrt(deg)[:, None] / np.sqrt(deg)[None, :])
        for v, c in labelled.items():
            B[v, classes.index(c)] = 1 - alpha
    else:
        P = X / deg[:, None]
        for v, c in labelled.items():
            P[v] = 0
            B[v, classes.index(c)] = 1
    F = np.zeros((n, len(classes)))
    for _ in range(max_iter):
        F = P @ F + B
    top = F.max(axis=1)
    return [bool(top[v] > 0 and np.sum(np.abs(F[v] - top[v]) <= rel * top[v]) > 1)
            for v in range(n)]


def build(fx):
    pairs = list(zip(fx.src, fx.tgt))
    keys = {p if fx.directed else frozenset(p) for p in pairs}
    multi = len(keys) < len(pairs)
    cls = {(True, True): nx.MultiDiGraph, (True, False): nx.DiGraph,
           (False, True): nx.MultiGraph, (False, False): nx.Graph}[(fx.directed, multi)]
    g = cls()
    g.add_nodes_from(range(fx.n))
    for i, (a, b) in enumerate(pairs):
        g.add_edge(a, b, weight=fx.weights[i] if fx.weighted else 1.0)
    return g


def compute(fx, e):
    G = build(fx)
    if e["fn"] == "oracle_only":   # an entry held for the oracles alone: its kind names the call
        e = dict(e, fn=e["kind"])
    fn = e["fn"]
    if fn == "nxo_triangles":
        t = nx.triangles(nx.Graph(G))
        return [t[v] for v in range(fx.n)]
    if fn == "nxo_kosaraju":
        return [tuple(sorted(c)) for c in nx.kosaraju_strongly_connected_components(G)]
    if fn == "nxo_biconnected":
        return [tuple(sorted(u * fx.n + v for u, v in c))
                for c in nx.biconnected_component_edges(G)]
    if fn == "nxo_flow_hierarchy":
        if G.number_of_edges() == 0:
            return [math.nan]       # NetworkX refuses a network without an arc
        return [nx.flow_hierarchy(G, weight="weight" if e.get("weighted") else None)]
    if fn == "nxo_directed_clustering":
        D = nx.DiGraph()             # nx.clustering takes no multigraph: the arcs of a pair as one, weights summed
        D.add_nodes_from(G)
        for a, b, w in G.edges(data="weight"):
            D.add_edge(a, b, weight=w + (D[a][b]["weight"] if D.has_edge(a, b) else 0.0))
        c = nx.clustering(D, weight="weight" if e.get("weighted") else None)
        return [float(c[v]) for v in range(fx.n)]
    if fn == "nxo_successor_transitivity":
        return [float(nx.transitivity(nx.DiGraph(G)))]
    if fn == "nxo_node_reciprocity":
        r = nx.reciprocity(nx.DiGraph(G), nodes=list(range(fx.n)))
        return [math.nan if r[v] is None else float(r[v]) for v in range(fx.n)]
    if fn == "nxo_prominent":
        k = e.get("k", 2)
        H = G
        if not e.get("weighted"):
            H = G.copy()
            for *_, d in H.edges(data=True):
                d.pop("weight", None)
        try:
            value, group = nx.prominent_group(H, k, weight="weight" if e.get("weighted") else None,
                                              endpoints=e.get("endpoints", False),
                                              normalized=e.get("normalized", True),
                                              greedy=e.get("greedy", False))
        except (KeyError, ZeroDivisionError, IndexError) as exc:
            # not strongly connected (F290); (n - k)(n - k - 1) = 0; fewer than k nodes
            raise unit.Refused(f"NetworkX raises {type(exc).__name__}: {exc}") from exc
        if e.get("value_only"):
            return [value]
        if e.get("members") == "sorted":
            return [value, tuple(sorted(group))]   # the group as a set
        return [value, tuple(group)]
    if fn == "nxo_label_spreading":
        H = G.copy()
        if not e.get("weighted"):
            for *_, d in H.edges(data=True):
                d.pop("weight", None)
        labelled = {v: (v // 4) % 3 for v in range(0, fx.n, 4)}
        for v, c in labelled.items():
            H.nodes[v]["label"] = c
        method, alpha, max_iter = e.get("method"), e.get("alpha", 0.99), e.get("steps", e.get("max_iter", 30))
        if method == "consistency":
            out = nx.node_classification.local_and_global_consistency(
                H, alpha=alpha, max_iter=max_iter)
        else:
            out = nx.node_classification.harmonic_function(H, max_iter=max_iter)
        # -1 where the best score is tied: NetworkX's argmax then depends on
        # the platform's rounding, and the entry reports the same -1.
        tied = spreading_ties(H, labelled, method, alpha, max_iter)
        return [-1.0 if t else float(x) for x, t in zip(out, tied)]
    raise ValueError(fn)


def version() -> str:
    return f"networkx {nx.__version__}"


def cell(variant, spec, fx):
    e = spec["params"]
    if fx.n == 0:
        raise unit.Declined("no nodes")
    if e["fn"] == "oracle_only":
        # the group as a set: where several groups tie (declared undefined in the manifest) the one
        # NetworkX's search stops at is not written
        if common.declared_undefined(spec, ORACLE, fx):
            return None
        e = dict(e, fn=e["kind"])
    if e["fn"] == "nxo_prominent" and not HAVE_PANDAS:
        return None  # NetworkX's prominent_group needs pandas; keep the golden files
    if "multi_edges" in fx.tags and e["fn"] in ("nxo_kosaraju", "nxo_biconnected"):
        return None
    values = compute(fx, e)
    return objects.of_fixture(spec, fx, values) if spec.get("object") else values


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
