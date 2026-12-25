#!/usr/bin/env python3
# oracle-env: pyigraph
"""Golden values from python-igraph (Csardi and Nepusz 2006) for maximum
flows: the value of a maximum flow from the candidate's flow problem
(source 0 and sink n - 1, or sources 0, 1 and sinks n - 2, n - 1 joined to
a super-source and a super-sink), a second source for the value the
candidate's flow must carry. igraph is run as a black box.

The flow network is built as the NetworkX oracle builds it: self-loops
dropped (they carry no flow), parallel edges kept (igraph adds their
capacities, as merging them does), capacities the fixture's weights or 1.
The arcs from the super-source and into the super-sink have the total
capacity of the network plus one, which no cut can reach, in place of an
infinite capacity.

    ~/oracle-envs/pyigraph/bin/python oracles/flow_pyigraph_oracle.py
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
from common import NA, applies  # noqa: E402
import unit  # noqa: E402
from derived.flow_check import is_exact_flow, is_flow, whole_capacities  # noqa: E402

ORACLE = "pyigraph"
AREA = "flow"
MISSING = NA             # adjacent terminals: no node set separates them (written NA)
NO_FLOW = "fewer nodes than terminals: a source would be a sink, no flow problem"


def answer(g, source, sink, caps, m, sources, sinks, n):
    """igraph's (value, whether its flows on the first m edges are a flow of that value)."""
    flow = g.maxflow(source, sink, capacity=caps)
    arcs = [(e.source, e.target, caps[e.index], flow.flow[e.index], g.is_directed()) for e in g.es[:m]]
    return flow.value, is_flow(n, arcs, sources, sinks, flow.value)


def max_flow(fx, multi):
    if fx.n < (4 if multi else 2):
        return None
    cap = list(fx.weights) if fx.weighted else [1.0] * len(fx.src)
    edges, caps = [], []
    for (a, b), c in zip(zip(fx.src, fx.tgt), cap):
        if a != b:
            edges.append((a, b))
            caps.append(float(c))
    if not multi:
        g = ig.Graph(n=fx.n, edges=edges, directed=fx.directed)
        return answer(g, 0, fx.n - 1, caps, len(edges), [0], [fx.n - 1], fx.n)
    # Super-terminals S = n, T = n + 1, joined by arcs of a capacity no cut reaches.
    big = sum(caps) + 1.0
    arcs = list(edges)
    arc_caps = list(caps)
    if not fx.directed:
        arcs += [(b, a) for a, b in edges]
        arc_caps += caps
    s, t = fx.n, fx.n + 1
    for v in (0, 1):
        arcs.append((s, v))
        arc_caps.append(big)
    for v in (fx.n - 2, fx.n - 1):
        arcs.append((v, t))
        arc_caps.append(big)
    g = ig.Graph(n=fx.n + 2, edges=arcs, directed=True)
    return answer(g, s, t, arc_caps, len(arcs) - 4, [0, 1], [fx.n - 2, fx.n - 1], fx.n)


def capacities(fx):
    """Edges without self-loops and their capacities (the fixture's weights or 1)."""
    cap = list(fx.weights) if fx.weighted else [1.0] * len(fx.src)
    keep = [(a, b, float(c)) for a, b, c in zip(fx.src, fx.tgt, cap) if a != b]
    return [(a, b) for a, b, _ in keep], [c for _, _, c in keep]


def gomory_hu_values(fx):
    """The least cut capacity of every pair u < v, read from igraph's Gomory-Hu tree as the
    lightest edge on the tree path between them (Gomory and Hu 1961)."""
    edges, caps = capacities(fx)
    g = ig.Graph(n=fx.n, edges=edges, directed=False)
    t = g.gomory_hu_tree(capacity=caps)
    flow = t.es["flow"]
    out = []
    for u in range(fx.n):
        for v in range(u + 1, fx.n):
            path = t.get_shortest_paths(u, to=v, output="epath")[0]
            out.append(min(flow[i] for i in path) if path else 0.0)
    return out


def simple_pairs(fx):
    seen, out = set(), []
    for a, b in zip(fx.src, fx.tgt):
        if a == b:
            continue
        key = (a, b) if fx.directed else (min(a, b), max(a, b))
        if key not in seen:
            seen.add(key)
            out.append(key)
    return out


def min_node_cut(fx, weighted):
    """Fewest nodes (or least total node capacity (v mod 3) + 1) separating 0 from n - 1 in the
    simple graph, as a maximum flow on the split graph: node v becomes vA -> vB with its capacity,
    each arc u -> v becomes uB -> vA with a capacity larger than all the nodes' together. A flow of
    that size passes through no node: NA, no set of nodes separates 0 from n - 1 (0 -> n - 1 is an
    arc)."""
    n = fx.n
    if n < 2:
        raise unit.Refused(NO_FLOW)
    pairs = simple_pairs(fx)
    node_cap = [float(v % 3 + 1) if weighted else 1.0 for v in range(n)]
    big = sum(node_cap) + 1.0
    arcs, caps = [], []
    for v in range(n):
        arcs.append((v, n + v))  # vA = v, vB = n + v
        caps.append(node_cap[v])
    for a, b in pairs:
        arcs.append((n + a, b))
        caps.append(big)
        if not fx.directed:
            arcs.append((n + b, a))
            caps.append(big)
    g = ig.Graph(n=2 * n, edges=arcs, directed=True)
    flow = float(g.maxflow_value(n + 0, n - 1, capacity=caps))
    return MISSING if flow >= big else flow


def min_cut_side(fx, multi, side):
    """1/0 flags of the smallest or the largest source side of a minimum cut, read from the
    residual network of igraph's maximum flow (Picard and Queyranne 1980: the nodes reachable
    from the source, and the nodes that cannot reach the sink, are the intersection and the union
    of the source sides of every minimum cut). Undirected edges become an arc each way. igraph gets the
    capacities as whole numbers (derived/flow_check.py), so that room and flow are not told from rounding by a slack; the
    side is written only where the flow proves it (is_exact_flow)."""
    if fx.n < (4 if multi else 2):
        raise unit.Refused(NO_FLOW)
    edges, caps = capacities(fx)
    arcs = [(a, b, c) for (a, b), c in zip(edges, caps)]
    if not fx.directed:
        arcs += [(b, a, c) for a, b, c in arcs]
    n = fx.n
    src, snk, total = (n, n + 1, n + 2) if multi else (0, n - 1, n)
    whole = whole_capacities(arcs, [0, 1] if multi else [0], [n - 2, n - 1] if multi else [n - 1])
    if whole is None:
        raise unit.Refused("the capacities, as whole numbers of one unit, need more than the 53 bits igraph computes with")
    whole, big = whole
    arcs = [(a, b, c) for (a, b, _c), c in zip(arcs, whole)]
    if multi:
        arcs += [(src, 0, big), (src, 1, big), (n - 2, snk, big), (n - 1, snk, big)]
    g = ig.Graph(n=total, edges=[(a, b) for a, b, _c in arcs], directed=True)
    flow = g.maxflow(src, snk, capacity=[float(c) for *_e, c in arcs]).flow
    fwd = [[] for _ in range(total)]
    back = [[] for _ in range(total)]
    for (a, b, c), f in zip(arcs, flow):
        if f < c:  # residual a -> b
            fwd[a].append(b)
            back[b].append(a)
        if f > 0:  # residual b -> a
            fwd[b].append(a)
            back[a].append(b)

    def reach(start, nbrs):
        seen, stack = {start}, [start]
        while stack:
            for w in nbrs[stack.pop()]:
                if w not in seen:
                    seen.add(w)
                    stack.append(w)
        return seen
    if side == "smallest":
        keep = reach(src, fwd)
    else:
        keep = set(range(total)) - reach(snk, back)
    if not is_exact_flow(arcs, flow, keep, src, snk):
        if big * (len(arcs) + 1) >= 2 ** 53:  # sums of capacities that a double need not hold
            raise unit.Refused("igraph's flow in doubles is not a maximum flow of the capacities as whole numbers")
        raise ValueError("igraph's flow does not fill the cut read from it")
    return [1.0 if v in keep else 0.0 for v in range(n)]


def compute(e, fx):
    fn = e["fn"]
    if fn == "min_cut":
        return min_cut_side(fx, e.get("multi", False), e["side"])
    if fn == "max_flow_check":
        found = max_flow(fx, e.get("multi", False))
        if found is None:
            raise unit.Refused(NO_FLOW)
        return [float(found[0]), 1.0 if found[1] else 0.0]
    if fn == "max_flow":
        found = max_flow(fx, e.get("multi", False))
        if found is None:
            raise unit.Refused(NO_FLOW)
        return [float(found[0])]
    if fn == "gomory_hu_values":
        return gomory_hu_values(fx)
    if fn == "gomory_hu":
        edges, caps = capacities(fx)
        t = ig.Graph(n=fx.n, edges=edges).gomory_hu_tree(capacity=caps)
        return sorted((float(min(e.tuple)), float(max(e.tuple)), float(f))
                      for e, f in zip(t.es, t.es["flow"]))
    if fn == "min_node_cut":
        return [min_node_cut(fx, e.get("weighted", False))]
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
