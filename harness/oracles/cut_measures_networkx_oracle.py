#!/usr/bin/env python3
"""Golden values from NetworkX (Hagberg, Schult, and Swart 2008) for cut
measures (see a candidate's adapter for the sets and encodings). Every value is what NetworkX's own
function returned; where one of them raises (a quotient by zero), the network has no NetworkX value.

    python3 oracles/cut_measures_networkx_oracle.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import networkx as nx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import unit  # noqa: E402

ORACLE = "networkx"
AREA = "cut_measures"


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
    g = build(fx)
    s = {v for v in range(fx.n) if v % 2 == 0}
    t = (set(range(fx.n)) - s) if e.get("t", "complement") == "complement" else \
        {v for v in range(fx.n) if v % 3 == 1}
    w = "weight" if e.get("weighted") else None
    if e.get("only") == "mixing_expansion":
        return [float(nx.mixing_expansion(g, s, t, weight=w))]
    vals = [nx.cut_size(g, s, t, weight=w), nx.volume(g, s, weight=w), nx.volume(g, t, weight=w),
            nx.normalized_cut_size(g, s, t, weight=w), nx.conductance(g, s, t, weight=w),
            nx.edge_expansion(g, s, t, weight=w)]
    if e.get("leave_out") != "mixing_expansion":
        vals.append(nx.mixing_expansion(g, s, t, weight=w))
    return [float(x) for x in vals + [nx.node_expansion(g, s), nx.boundary_expansion(g, s)]]


def version() -> str:
    return f"networkx {nx.__version__}"


def cell(variant, spec, fx):
    try:
        return compute(fx, spec["params"])
    except ZeroDivisionError as exc:
        raise unit.Refused(f"ZeroDivisionError: {exc}")


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
