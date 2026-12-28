#!/usr/bin/env python3
"""Golden values from NetworkX (Hagberg, Schult, and Swart 2008) for center,
periphery, barycenter, the Wiener, Schultz, Gutman, and hyper-Wiener
indices, harmonic diameter, global and local efficiency, and closeness
vitality.

Networks are MultiGraph or MultiDiGraph objects with the fixture weights in
"weight". Where NetworkX raises (center, periphery and barycenter on a
network that is not strongly connected, the indices on a graph without nodes)
it has no answer: the refusal is reported with NetworkX's message and nothing
is written, never an empty set or a nan that NetworkX did not return.
Infinity is inf and minus infinity -inf (reference format 2).

    python3 oracles/distance_measures_networkx_oracle.py
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import networkx as nx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import unit  # noqa: E402

ORACLE = "networkx"
AREA = "distance_measures"
UNDEFINED = math.nan     # written nan (reference format 2, runner/cells.py)
INFINITE = math.inf      # written inf
NEG_INFINITE = -math.inf  # written -inf


def mark(x):
    x = float(x)
    if math.isnan(x):
        return UNDEFINED
    if math.isinf(x):
        return INFINITE if x > 0 else NEG_INFINITE
    return x


def graph(fx):
    g = nx.MultiDiGraph() if fx.directed else nx.MultiGraph()
    g.add_nodes_from(range(fx.n))
    for i, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        if fx.weighted:
            g.add_edge(a, b, weight=fx.weights[i])
        else:
            g.add_edge(a, b)
    return g


def simple(fx):
    g = nx.DiGraph() if fx.directed else nx.Graph()
    g.add_nodes_from(range(fx.n))
    for i, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        if fx.weighted:
            g.add_edge(a, b, weight=fx.weights[i])
        else:
            g.add_edge(a, b)
    return g


def asked(fn):
    """What NetworkX returns; an exception of its own is its refusal, with its message."""
    try:
        return fn()
    except (nx.NetworkXException, ZeroDivisionError) as exc:
        raise unit.Refused(f"{type(exc).__name__}: {exc}") from exc


def node_set(fn):
    return sorted(float(v) for v in asked(fn))


def number(fn):
    return mark(asked(fn))


def compute(spec, fx):
    e = spec["params"]
    fn = e["fn"]
    g = graph(fx)
    w = "weight" if e.get("weighted") else None
    if e.get("weights_as") == "strength":
        # weights are strengths of ties: path lengths are their reciprocals
        # a zero strength has length 1/0 = +infinity: no path uses the edge
        # (by key: without one NetworkX takes away the parallel edge that was added last, whatever its weight)
        g.remove_edges_from([(u, v, k) for u, v, k, d in list(g.edges(keys=True, data=True)) if d["weight"] == 0])
        for _, _, d in g.edges(data=True):
            d["weight"] = 1.0 / d["weight"]
    if fn == "dm_center":
        return node_set(lambda: nx.center(g, weight=w))
    if fn == "dm_periphery":
        return node_set(lambda: nx.periphery(g, weight=w))
    if fn == "dm_barycenter":
        return node_set(lambda: nx.barycenter(g, weight=w))
    if fn == "dm_index":
        index = e["index"]
        if index == "wiener":
            return [number(lambda: nx.wiener_index(g, weight=w))]
        if index == "schultz":
            return [number(lambda: nx.schultz_index(simple(fx), weight=w))]
        if index == "gutman":
            return [number(lambda: nx.gutman_index(simple(fx), weight=w))]
        if index == "hyper_wiener":
            # NetworkX returns twice the published index (F023; its own number is
            # dm_hyper_wiener_networkx); the halving is ours
            return [number(lambda: 0.5 * nx.hyper_wiener_index(simple(fx), weight=w))]
        if index == "hyper_wiener_networkx":
            return [number(lambda: nx.hyper_wiener_index(simple(fx), weight=w))]
        if index == "harmonic_diameter":
            return [number(lambda: nx.harmonic_diameter(g, weight=w))]
        if index == "global_efficiency":
            return [number(lambda: nx.global_efficiency(g))]
    if fn == "dm_local_efficiency":
        return [number(lambda: nx.local_efficiency(g))]
    if fn == "dm_closeness_vitality":
        r = asked(lambda: nx.closeness_vitality(g, weight=w))
        return [mark(r[v]) for v in range(fx.n)]
    raise ValueError(f"no NetworkX oracle for {fn} {e}")


def version() -> str:
    return f"networkx {nx.__version__}"


# Tags the manifest declares because NetworkX raises there: it is still asked, so the refusal is its own.
RAISES = {"disconnected", "not_strongly_connected", "null_graph", "one_node"}


def cell(variant, spec, fx):
    ospec = spec["oracles"][ORACLE]
    tags = set(fx.tags) | {"directed" if fx.directed else "undirected"}
    if fx.name in ospec.get("undefined_on", []) or tags & (set(ospec.get("undefined_when", [])) - RAISES):
        return None
    return compute(spec, fx)


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
