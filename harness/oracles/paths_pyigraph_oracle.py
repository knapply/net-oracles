#!/usr/bin/env python3
# oracle-env: pyigraph
"""Golden values from python-igraph (Csardi and Nepusz 2006) for the k
shortest simple paths: the lengths of the k shortest simple paths from node
0 to node n - 1 (Yen's algorithm), a second source for the lengths the
candidate reports. igraph is run as a black box. The list of lengths is
unique even where paths of equal length tie.

The network is the simple graph that keeps the lightest of parallel edges
(the length NetworkX's weight function reads), self-loops dropped (no
simple path uses one), lengths the fixture's weights, or 1 per edge for
the unweighted entry. On a single node the one path, from 0 to itself, has
length 0.

    ~/oracle-envs/pyigraph/bin/python oracles/paths_pyigraph_oracle.py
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
from common import applies  # noqa: E402
import unit  # noqa: E402

ORACLE = "pyigraph"
AREA = "paths"


def k_shortest_lengths(fx, k, weighted=True):
    if fx.n < 2:
        return [0.0] if fx.n == 1 else []
    best = {}
    for a, b, w in zip(fx.src, fx.tgt, fx.weights if weighted else [1.0] * len(fx.src)):
        if a == b:
            continue
        key = (a, b) if fx.directed else (min(a, b), max(a, b))
        if key not in best or w < best[key]:
            best[key] = float(w)
    edges = list(best)
    g = ig.Graph(n=fx.n, edges=edges, directed=fx.directed)
    lens = [best[e] for e in edges]
    paths = g.get_k_shortest_paths(0, fx.n - 1, k=k, mode="out", weights=lens, output="epath")
    return [float(sum(lens[i] for i in p)) for p in paths]


def compute(e, fx):
    if e["fn"] == "paths_k_shortest":
        return k_shortest_lengths(fx, int(e.get("k", 10)), e.get("lengths") == "weights")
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
