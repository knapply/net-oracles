"""Checks of a cut or of disjoint paths that a tool returned (the [size, valid] entries of
manifest/connectivity.yaml). A minimum cut or a set of disjoint paths is not unique, so two tools
are compared by its size and by whether it is one: these functions decide the second, on the arcs
of the simple graph alone (breadth-first search, no tool). The scripts for NetworkX and igraph
call them on what the tool gave; graph-tool's script has its own, written with graph-tool.
"""

from __future__ import annotations


def arcs_of(fx) -> set[tuple[int, int]]:
    """The distinct arcs between distinct nodes; an undirected edge is an arc each way."""
    arcs = {(a, b) for a, b in zip(fx.src, fx.tgt) if a != b}
    return arcs if fx.directed else arcs | {(b, a) for a, b in arcs}


def reached(arcs, s, removed=frozenset()) -> set[int]:
    out: dict[int, list[int]] = {}
    for a, b in arcs:
        out.setdefault(a, []).append(b)
    seen, stack = {s}, [s]
    while stack:
        for w in out.get(stack.pop(), ()):
            if w not in seen and w not in removed:
                seen.add(w)
                stack.append(w)
    return seen


def separates(arcs, s, t, nodes) -> bool:
    """Whether `nodes` holds neither s nor t and leaves no path from s to t."""
    nodes = set(nodes)
    return not nodes & {s, t} and t not in reached(arcs, s, nodes)


def disconnects(n, arcs, nodes=(), edges=(), directed=False) -> bool:
    """Whether the graph without these nodes or edges (each one of the graph) is not (strongly)
    connected, or has at most one node left: n - 1 nodes are the cut of a complete graph."""
    nodes, edges = set(nodes), set(edges)
    if not nodes <= set(range(n)) or not edges <= set(arcs):
        return False
    gone = edges if directed else edges | {(b, a) for a, b in edges}
    rest = {(a, b) for a, b in arcs if (a, b) not in gone}
    left = [v for v in range(n) if v not in nodes]
    if len(left) <= 1:
        return True
    ahead = reached(rest, left[0], nodes)
    back = reached({(b, a) for a, b in rest}, left[0], nodes)
    return any(v not in ahead or v not in back for v in left)


def disjoint(arcs, paths, s, t, kind, directed) -> bool:
    """Whether these are paths from s to t along arcs of the graph, no two with a common inner node
    (kind node) or a common edge (kind edge)."""
    used: set = set()
    for path in paths:
        if path[0] != s or path[-1] != t or any(a not in arcs for a in zip(path, path[1:])):
            return False
        steps = [a if directed else (min(a), max(a)) for a in zip(path, path[1:])]
        # two node-disjoint paths may not both be the edge s - t either
        items = [("node", v) for v in path[1:-1]] + [("edge", a) for a in steps if set(a) == {s, t}] \
            if kind == "node" else steps
        if len(set(items)) < len(items) or used & set(items):
            return False
        used |= set(items)
    return True


def flow_paths(arcs, flow, s, t) -> list[list[int]]:
    """The paths from s to t along the arcs that carry a unit of flow, one arc once: the flow a tool
    returned, read as paths. Two opposite arcs that both carry a unit cancel, and a round trip
    inside the flow is cut out of a path."""
    on = {a for a, f in zip(arcs, flow) if round(f) == 1}
    on -= {(b, a) for a, b in on} & on
    out: dict[int, list[int]] = {}
    for a, b in sorted(on):
        out.setdefault(a, []).append(b)
    paths = []
    while out.get(s):
        path = [s]
        while path[-1] != t and out.get(path[-1]):
            v = out[path[-1]].pop()
            path = path[:path.index(v) + 1] if v in path else path + [v]
        if path != [s]:                    # a round trip from s is no path
            paths.append(path)             # one that ends short of t is no flow: the check refuses it
    return paths
