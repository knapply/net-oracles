#!/usr/bin/env python3
# oracle-env: pyigraph
"""Golden values from python-igraph (Csardi and Nepusz 2006) for node and
edge connectivity: global and local (source 0, target n - 1) connectivity,
the sizes of minimum cuts and the numbers of disjoint paths (Menger 1927),
and the connectivity of every pair. igraph is run as a black box, on the
simple graph every function of the area reads (parallel edges once,
self-loops dropped, directions kept).

Where the source and target are adjacent, the edge between them is itself
one of the disjoint paths (the convention of the area's other oracles):
igraph is asked for the connectivity without that edge, and one is added.

    ~/oracle-envs/pyigraph/bin/python oracles/connectivity_pyigraph_oracle.py
"""

from __future__ import annotations

import itertools
import sys
from pathlib import Path

try:
    import igraph as ig
except ImportError:  # the tool is not installed here
    print("python-igraph is not installed")
    sys.exit(3)

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import (applies, fixture_names, load_area, load_fixture, write_values,  # noqa: E402
                    write_version)

ORACLE = "pyigraph"
AREA = "connectivity"
MISSING = -1.0


def simple(fx):
    pairs = set()
    edges = []
    for a, b in zip(fx.src, fx.tgt):
        if a == b:
            continue
        key = (a, b) if fx.directed else (min(a, b), max(a, b))
        if key not in pairs:
            pairs.add(key)
            edges.append(key)
    return ig.Graph(n=fx.n, edges=edges, directed=fx.directed), pairs


def local_node(g, pairs, directed, s, t):
    """Node-independent s-t paths, the arc s -> t (if any) counted as one."""
    key = (s, t) if directed else (min(s, t), max(s, t))
    if key in pairs:
        h = g.copy()
        h.delete_edges([h.get_eid(s, t, directed=directed)])
        return h.vertex_connectivity(source=s, target=t, neighbors="error") + 1
    return g.vertex_connectivity(source=s, target=t, neighbors="error")


def local_edge(g, s, t):
    return g.edge_connectivity(source=s, target=t)


def compute(e, fx):
    fn = e["fn"]
    n = fx.n
    g, pairs = simple(fx)
    if fn == "local_connectivity":
        if n < 2:
            return [MISSING]
        if e["kind"] == "node":
            return [local_node(g, pairs, fx.directed, 0, n - 1)]
        return [local_edge(g, 0, n - 1)]
    if fn == "connectivity":
        return [g.vertex_connectivity(checks=True) if e["kind"] == "node" else g.edge_connectivity(checks=True)]
    if fn == "st_node_cut_check":
        if n < 2 or (0, n - 1) in pairs:
            return [MISSING, MISSING]
        return [g.vertex_connectivity(source=0, target=n - 1, neighbors="error"), 1.0]
    if fn == "node_cut_check":
        return [g.vertex_connectivity(checks=True), 1.0]
    if fn == "edge_cut_check":
        return [g.edge_connectivity(checks=True), 1.0]
    if fn == "disjoint_paths_check":
        if n < 2:
            return [MISSING, MISSING]
        if e["kind"] == "node":
            return [local_node(g, pairs, fx.directed, 0, n - 1), 1.0]
        return [local_edge(g, 0, n - 1), 1.0]
    if fn == "all_pairs_node":
        return [0.0 if u == v else float(local_node(g, pairs, fx.directed, u, v))
                for u in range(n) for v in range(n)]
    if fn == "k_components":
        # Cohesive blocks (Moody and White): for each k, the blocks of cohesion
        # at least k with more than k nodes that lie in no larger such block.
        cb = g.cohesive_blocks()
        blocks = {(c, frozenset(b)) for b, c in zip(cb, cb.cohesions())}
        out = []
        for k in range(1, max((c for c, _ in blocks), default=0) + 1):
            cand = {b for c, b in blocks if c >= k and len(b) > k}
            for b in cand:
                if not any(b < o for o in cand):
                    out.append(tuple(float(k * 1000 + v) for v in sorted(b)))
        return out
    if fn == "average_node":
        it = itertools.permutations(range(n), 2) if fx.directed else itertools.combinations(range(n), 2)
        vals = [local_node(g, pairs, fx.directed, u, v) for u, v in it]
        return [sum(vals) / len(vals)] if vals else None
    return None


def main() -> None:
    spec = load_area(AREA)
    count = 0
    for name in fixture_names():
        fx = load_fixture(name)
        tags = set(fx.tags) | {"directed" if fx.directed else "undirected"}
        for variant, v in spec.items():
            ospec = v["oracles"].get(ORACLE)
            if (ospec is None or not applies(v, fx) or name in ospec.get("undefined_on", [])
                    or tags & set(ospec.get("undefined_when", []))):
                continue
            values = compute(v["params"], fx)
            if values is None:
                continue
            write_values(ORACLE, name, variant, values)
            count += 1
    print(f"python-igraph {ig.__version__} ({AREA}): wrote {count} golden files")
    write_version(ORACLE, f"python-igraph {ig.__version__}")


if __name__ == "__main__":
    main()
