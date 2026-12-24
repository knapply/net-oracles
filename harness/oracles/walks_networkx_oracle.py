#!/usr/bin/env python3
"""Golden values from NetworkX (Hagberg, Schult, and Swart 2008) for
personalized PageRank (see the area's definition oracle). Fixtures with parallel
edges are read as multigraphs, whose parallel edges add their weights.

    python3 oracles/walks_networkx_oracle.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import networkx as nx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import unit  # noqa: E402

ORACLE = "networkx"
AREA = "walks"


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
    pers = {0: 2.0} if fx.n == 1 else {0: 2.0, fx.n - 1: 1.0}
    w = "weight" if e.get("weighted") else None
    r = nx.pagerank(G, alpha=1.0 - e.get("alpha", 0.15), personalization=pers, tol=1e-14,
                    max_iter=100000, weight=w)
    return [r[v] for v in range(fx.n)]


def version() -> str:
    return f"networkx {nx.__version__}"


def cell(variant, spec, fx):
    if fx.n == 0 or "loops" in fx.tags:
        return None
    return compute(fx, spec["params"])


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
