#!/usr/bin/env python3
"""Golden values from NetworkX (Hagberg, Schult, and Swart 2008) for
maximum flows, minimum cuts, minimum-cost flows, and Gomory-Hu trees.

NetworkX's flow functions refuse multigraphs, so the flow graph merges
parallel edges into one edge whose capacity is their sum and drops
self-loops (which carry no flow); minimum-cost flows use the multigraph,
which NetworkX's network simplex accepts. The flow problem of a fixture is
the one documented in the area's definition oracle. Results that do not
exist are refused (no flow problem) or NA (adjacent terminals of a node cut).

    python3 oracles/flow_networkx_oracle.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import networkx as nx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import NA  # noqa: E402
import unit  # noqa: E402
from derived.flow_check import is_flow  # noqa: E402

ORACLE = "networkx"
AREA = "flow"
MISSING = NA             # adjacent terminals: no node set separates them (written NA)


def problem(fx, multi=False):
    if multi:
        if fx.n < 4:
            return None
        s, t = [0, 1], [fx.n - 2, fx.n - 1]
    else:
        if fx.n < 2:
            return None
        s, t = [0], [fx.n - 1]
    m = len(fx.src)
    cap = list(fx.weights) if fx.weighted else [1.0] * m
    cost = [float((7 * e) % 11 - 3) for e in range(m)]
    return s, t, cap, cost


def flow_graph(fx, cap):
    g = nx.DiGraph() if fx.directed else nx.Graph()
    g.add_nodes_from(range(fx.n))
    for e, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        if a == b:
            continue
        if g.has_edge(a, b):
            g[a][b]["capacity"] += cap[e]
        else:
            g.add_edge(a, b, capacity=cap[e])
    return g


def with_terminals(g, s, t):
    """(graph, source, sink): super-terminals joined by arcs without a
    capacity attribute (infinite in NetworkX) when there are several."""
    if len(s) == 1:
        return g, s[0], t[0]
    h = nx.DiGraph(g)
    for v in s:
        h.add_edge("S", v)
    for v in t:
        h.add_edge(v, "T")
    return h, "S", "T"


def carried(g, flow, s, t, value):
    """Whether NetworkX's edge flows are a flow of that value on the network: `flow` holds one number
    per direction of an undirected edge; arcs to and from the super-terminals are left out, so the
    terminals are the ends."""
    between = [(a, b, d["capacity"]) for a, b, d in g.edges(data=True) if "capacity" in d]
    both = not g.is_directed()
    arcs = [(a, b, c, flow[a][b] - (flow[b][a] if both else 0), not both) for a, b, c in between]
    return is_flow(sum(isinstance(v, int) for v in g), arcs, s, t, value)


def simple_graph(fx):
    g = nx.DiGraph() if fx.directed else nx.Graph()
    g.add_nodes_from(range(fx.n))
    g.add_edges_from((a, b) for a, b in zip(fx.src, fx.tgt) if a != b)
    return g


def compute(spec, fx):
    e = spec["params"]
    fn = e["fn"]
    m = len(fx.src)
    if fn in ("gomory_hu", "gomory_hu_values"):
        cap = list(fx.weights) if fx.weighted else [1.0] * m
        g = flow_graph(fx, cap)
        if fn == "gomory_hu":
            t = nx.gomory_hu_tree(g, capacity="capacity")
            return [(min(u, v), max(u, v), w) for u, v, w in t.edges(data="weight")]
        return [nx.minimum_cut_value(g, u, v, capacity="capacity")
                for u in range(fx.n) for v in range(u + 1, fx.n)]
    if fn == "max_flow_min_cost":
        p = problem(fx)
        if p is None:
            raise unit.Refused("fewer nodes than terminals: a source would be a sink, no flow problem")
        s, t, cap, cost = p
        value = nx.maximum_flow_value(flow_graph(fx, cap), s[0], t[0], capacity="capacity")
        if all(float(x).is_integer() for x in [*cap, *cost, value]):
            # the network simplex is documented for whole numbers: given the same ones as doubles it did not end beside a
            # capacity of 1e16
            value, cap, cost = int(value), [int(x) for x in cap], [int(x) for x in cost]
        mg = nx.MultiDiGraph()
        mg.add_nodes_from(range(fx.n))
        for k, (a, b) in enumerate(zip(fx.src, fx.tgt)):
            mg.add_edge(a, b, capacity=cap[k], weight=cost[k])
        mg.nodes[s[0]]["demand"] = -value
        mg.nodes[t[0]]["demand"] = value
        return [float(value), float(nx.min_cost_flow_cost(mg))]
    if fn == "min_node_cut":
        if fx.n < 2:
            raise unit.Refused("fewer nodes than terminals: a source would be a sink, no flow problem")
        s, t = 0, fx.n - 1
        if not e.get("weighted"):
            g = simple_graph(fx)
            cut = nx.connectivity.minimum_st_node_cut(g, s, t)
            if not cut and g.has_edge(s, t):
                # the documented answer for adjacent terminals and for terminals no path joins alike
                raise unit.Refused("adjacent terminals: NetworkX answers the empty set, which is no cut")
            return [float(len(cut))]
        g = simple_graph(fx)
        h = nx.DiGraph()
        for v in range(fx.n):
            h.add_edge(f"{v}A", f"{v}B", capacity=float(v % 3 + 1))
        for a, b in g.edges():
            h.add_edge(f"{a}B", f"{b}A")
            if not fx.directed:
                h.add_edge(f"{b}B", f"{a}A")
        try:
            return [nx.minimum_cut_value(h, f"{s}B", f"{t}A", capacity="capacity")]
        except nx.NetworkXUnbounded:
            return [MISSING]     # NetworkX's own answer: "Infinite capacity path, flow unbounded above."
    p = problem(fx, e.get("multi", False))
    if p is None:
        raise unit.Refused("fewer nodes than terminals: a source would be a sink, no flow problem")
    s, t, cap, _ = p
    g, src, snk = with_terminals(flow_graph(fx, cap), s, t)
    if fn == "max_flow":
        return [nx.maximum_flow_value(g, src, snk, capacity="capacity")]
    if fn == "max_flow_check":
        value, flow = nx.maximum_flow(g, src, snk, capacity="capacity")
        return [value, 1.0 if carried(g, flow, s, t, value) else 0.0]
    if fn == "min_cut":
        if e["side"] == "largest":
            side = nx.minimum_cut(g, src, snk, capacity="capacity")[1][0]
        else:
            r = nx.flow.edmonds_karp(g, src, snk, capacity="capacity")
            side = {src}
            stack = [src]
            while stack:
                u = stack.pop()
                for v, attr in r[u].items():
                    if v not in side and attr["flow"] < attr["capacity"]:
                        side.add(v)
                        stack.append(v)
        return [1.0 if v in side else 0.0 for v in range(fx.n)]
    raise ValueError(fn)


def version() -> str:
    return f"networkx {nx.__version__}"


def cell(variant, spec, fx):
    if fx.name in spec["oracles"][ORACLE].get("undefined_on", []):
        return None
    return compute(spec, fx)


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
