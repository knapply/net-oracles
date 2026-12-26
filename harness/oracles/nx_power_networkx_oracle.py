#!/usr/bin/env python3
"""Golden values from NetworkX (Hagberg, Schult, and Swart 2008) for its
power iterations and the Google matrix (see the area's definition oracle).
Fixtures with parallel edges are read as multigraphs; for eigenvector and Katz
centrality, not implemented for multigraphs, as one edge per pair whose weight
is the sum of the weights (1 each without weights). An
iteration that has not met its stopping rule within max_iter steps raises
PowerIterationFailedConvergence: that is NetworkX's answer there, written as its
refusal (the manifest declares where).

    python3 oracles/nx_power_networkx_oracle.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import networkx as nx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import NA  # noqa: E402  (no value: written NA)
import unit  # noqa: E402

ORACLE = "networkx"
AREA = "nx_power"


def summed(fx, weighted):
    """One edge per pair, its weight the sum of its parallel edges' (1 each without weights): the matrix of
    the network, for the functions that take no multigraph."""
    g = nx.DiGraph() if fx.directed else nx.Graph()
    g.add_nodes_from(range(fx.n))
    for i, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        w = fx.weights[i] if weighted and fx.weighted else 1.0
        if g.has_edge(a, b):
            g[a][b]["weight"] += w
        else:
            g.add_edge(a, b, weight=w)
    return g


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
    fn = e["fn"]
    w = "weight" if e.get("weighted") else None
    G = build(fx)
    if G.is_multigraph() and fn in ("nxp_eigenvector", "nxp_katz"):
        G, w = summed(fx, w is not None), "weight"
    order = list(range(fx.n))
    try:
        if fn == "nxp_eigenvector":
            r = nx.eigenvector_centrality(G, max_iter=e.get("max_iter", 100),
                                          tol=e.get("tol", 1e-6), weight=w)
            return [r[v] for v in order]
        if fn == "nxp_katz":
            r = nx.katz_centrality(G, alpha=e.get("alpha", 0.1), max_iter=e.get("max_iter", 1000),
                                   tol=e.get("tol", 1e-6), normalized=e.get("normalized", True),
                                   weight=w)
            return [r[v] for v in order]
        if fn == "nxp_pagerank":
            pers = {v: v % 3 for v in order} if e.get("personalization") == "mod3" else None
            r = nx.pagerank(G, alpha=e.get("alpha", 0.85), personalization=pers,
                            max_iter=e.get("max_iter", 100), tol=e.get("tol", 1e-6), weight=w)
            return [r[v] for v in order]
        if fn == "nxp_hits":
            H = G if e.get("weighted") else nx.relabel_nodes(G, {}, copy=True)
            if not e.get("weighted"):
                for *_, d in H.edges(data=True):
                    d.pop("weight", None)
            h, a = nx.hits(H, max_iter=e.get("max_iter", 100), tol=e.get("tol", 1e-8),
                           normalized=e.get("normalized", True))
            return [h[v] for v in order] + [a[v] for v in order]
        if fn == "nxp_google":
            return list(nx.google_matrix(G, alpha=e.get("alpha", 0.85), weight=w).ravel())
    except nx.PowerIterationFailedConvergence as exc:      # the iteration ran out of steps: NetworkX's answer
        raise unit.Refused(f"PowerIterationFailedConvergence: {exc.args[-1]}") from exc
    except ZeroDivisionError as exc:
        if fn != "nxp_pagerank" or any(v % 3 for v in order):
            raise unit.Refused(f"ZeroDivisionError: {exc}") from exc
        return [NA]     # every node's share of the restarts is 0: no distribution to restart from
    raise ValueError(fn)


def version() -> str:
    return f"networkx {nx.__version__}"


def cell(variant, spec, fx):
    if fx.n == 0:
        return None
    return compute(fx, spec["params"])


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
