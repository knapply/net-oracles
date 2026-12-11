#!/usr/bin/env python3
"""Golden values from NetworkX (Hagberg, Schult, and Swart 2008) for the
maximum b-matching, through the classical reduction of b-matching to
matching (Tutte 1954): node v becomes b(v) copies, and
edge e = (u, v) two new nodes x_e, y_e joined to each other and to every
copy of u (x_e) and of v (y_e). A matching of the gadget can always match
x_e with y_e, and uses e in the b-matching exactly when it matches x_e and
y_e to copies instead, which gains one edge. So the maximum matching of the
gadget is |E| plus the largest b-matching; for weights, every edge of the
gadget of e carries w_e (matching one side only gains nothing over x_e y_e),
so the maximum-weight matching of the gadget is the total weight plus the
largest b-matching weight. `nx.max_weight_matching`
(Edmonds' blossom algorithm) computes the matching. Capacity b(v) = 1 + v %
3, direction ignored, parallel edges separate, self-loops (and, weighted,
edges of weight zero or less) left out, as in manifest/bmatching.yaml.

    python3 oracles/bmatching_networkx_oracle.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import networkx as nx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import unit  # noqa: E402

ORACLE = "networkx"
AREA = "bmatching"


def gadget(fx, weighted):
    g = nx.Graph()
    edges = []
    for i, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        w = fx.weights[i] if weighted else 1.0
        if a != b and (not weighted or w > 0):
            edges.append((a, b, w))
    for e, (a, b, w) in enumerate(edges):
        x, y = ("x", e), ("y", e)
        g.add_edge(x, y, weight=w)
        for k in range(1 + a % 3):
            g.add_edge(("v", a, k), x, weight=w)
        for k in range(1 + b % 3):
            g.add_edge(("v", b, k), y, weight=w)
    return g, edges


def cell(variant, spec, fx):
    fn = spec["params"]["fn"]
    if fn == "bmatching_cardinality":
        g, edges = gadget(fx, False)
        return [len(nx.max_weight_matching(g, maxcardinality=True)) - len(edges)]
    # The greedy bounds compare the candidate with the optimum weight.
    if fn in ("bmatching_weight", "bmatching_greedy_double", "bmatching_greedy_weight"):
        g, edges = gadget(fx, True)
        matching = nx.max_weight_matching(g)
        return [sum(g[a][b]["weight"] for a, b in matching) - sum(w for _, _, w in edges)]
    return None


def version() -> str:
    return f"networkx {nx.__version__}"


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
