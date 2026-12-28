#!/usr/bin/env python3
"""Golden values from NetworkX (Hagberg, Schult, and Swart 2008) for
k-cores, k-shells, k-crusts, k-coronas, k-trusses, and onion layers (see
the area's definition oracle for the encodings).

    python3 oracles/cores_networkx_oracle.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import networkx as nx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import unit  # noqa: E402

ORACLE = "networkx"
AREA = "cores"


def simple(fx, directed):
    g = nx.DiGraph() if directed else nx.Graph()
    g.add_nodes_from(range(fx.n))
    g.add_edges_from((a, b) for a, b in zip(fx.src, fx.tgt) if a != b)
    return g


def truss_numbers(fx):
    g = simple(fx, False)
    number = {}
    k = 2
    while True:
        h = nx.k_truss(g, k)
        if h.number_of_edges() == 0:
            break
        for u, v in h.edges:
            number[frozenset((u, v))] = k
        k += 1
    return [0 if a == b else number.get(frozenset((a, b)), 2) for a, b in zip(fx.src, fx.tgt)]


def compute(fx, e):
    fn = e["fn"]
    if fn == "core_subset":
        g = simple(fx, fx.directed)
        k = e.get("k")
        f = {"core": nx.k_core, "shell": nx.k_shell, "crust": nx.k_crust,
             "corona": nx.k_corona}[e["which"]]
        if not fx.n:
            return []  # no node, no core: NetworkX takes the max() of no core number and fails
        h = f(g, k) if k is not None else f(g)
        return sorted(h.nodes)
    if fn == "truss":
        return truss_numbers(fx)
    if fn == "k_truss":
        h = nx.k_truss(simple(fx, False), int(e["k"]))
        if e["part"] == "nodes":
            return sorted(h.nodes)
        return [i for i, (a, b) in enumerate(zip(fx.src, fx.tgt))
                if a != b and h.has_edge(a, b)]
    if fn == "onion":
        layers = nx.onion_layers(simple(fx, False))
        return [layers[v] for v in range(fx.n)]
    return None


def version() -> str:
    return f"networkx {nx.__version__}"


def cell(variant, spec, fx):
    return compute(fx, spec["params"])


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
