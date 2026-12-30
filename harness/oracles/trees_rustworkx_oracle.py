#!/usr/bin/env python3
# oracle-env: rustworkx
"""Golden values from rustworkx (Treinish et al. 2022) for the
topological order that takes the largest free node at every step and the length of a longest
path of a directed acyclic graph, the topological order by generations and the
longest path itself: an independent Rust implementation run as a black box.

The network is the one the area's other oracles read for topological
orders: the arcs a -> b with a < b of the fixture, each pair once. The
order taking the largest free node at every step is unique, so it is a
value; rustworkx takes the smallest string key first, here n - 1 less the node number,
padded to ten digits, which sorts as the numbers do. Longest paths run on the
multigraph of those arcs (parallel arcs kept) with the fixture's weights or
1 per arc.

The order by generations (dag_topological_sort) follows from the order in which each
node's arcs are met: rustworkx meets the arc added last first, so the arcs go in
from the last of the entry's order to the first, and nothing is sorted afterwards. A
longest path is written only where there is one: `unique_longest` counts them, and
where several tie the path is a choice of the tool (its length is
dag_longest_path_length).

    ~/oracle-envs/rustworkx/bin/python oracles/trees_rustworkx_oracle.py
"""

from __future__ import annotations

import sys
from fractions import Fraction
from pathlib import Path

try:
    import rustworkx as rx
except ImportError:  # the tool is not installed here
    print("rustworkx is not installed")
    sys.exit(3)

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import applies  # noqa: E402
import unit  # noqa: E402

ORACLE = "rustworkx"
AREA = "trees"


def dag(fx):
    g = rx.PyDiGraph(multigraph=False)
    g.add_nodes_from(list(range(fx.n)))
    seen = set()
    for a, b in zip(fx.src, fx.tgt):
        if a < b and (a, b) not in seen:
            seen.add((a, b))
            g.add_edge(a, b, None)
    return g


def multi_dag(fx, weighted):
    """Every arc a -> b with a < b, parallel arcs kept, weighted by the fixture's weight or 1."""
    g = rx.PyDiGraph(multigraph=True)
    g.add_nodes_from(list(range(fx.n)))
    for e, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        if a < b:
            g.add_edge(a, b, float(fx.weights[e]) if weighted and fx.weighted else 1.0)
    return g


def unique_longest(fx, weighted):
    """Whether one sequence of nodes alone has the greatest length: per node (the numbers are a
    topological order here) the greatest length of a path that ends there, and how many have it."""
    heaviest = {}
    for e, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        if a < b:
            w = Fraction(fx.weights[e]) if weighted and fx.weighted else Fraction(1)
            heaviest[a, b] = max(w, heaviest.get((a, b), w))
    parents = [[] for _ in range(fx.n)]
    for (a, b), w in heaviest.items():
        parents[b].append((a, w))
    best = []
    for v in range(fx.n):
        ends = [(Fraction(0), 1)] + [(best[u][0] + w, best[u][1]) for u, w in parents[v]]
        top = max(x for x, _ in ends)
        best.append((top, sum(k for x, k in ends if x == top)))
    top = max(x for x, _ in best)
    return sum(k for x, k in best if x == top) == 1


def compute(e, fx):
    if e["fn"] == "topological_sort":
        g = rx.PyDiGraph(multigraph=False)
        g.add_nodes_from(range(fx.n))
        arcs = dict.fromkeys((a, b) for a, b in zip(fx.src, fx.tgt) if a < b)
        g.add_edges_from([(a, b, None) for a, b in reversed(arcs)])
        return [float(v) for generation in rx.topological_generations(g) for v in generation]
    if e["fn"] == "longest_path":
        weighted = e.get("weighted", False)
        if fx.n == 0 or not unique_longest(fx, weighted):
            return unit.nothing("several longest paths: which is reported is a choice of the tool")
        return [float(v) for v in rx.dag_weighted_longest_path(multi_dag(fx, weighted), lambda _a, _b, w: w)]
    if e["fn"] == "longest_length":
        g = multi_dag(fx, e.get("weighted", False))
        return [float(rx.dag_weighted_longest_path_length(g, weight_fn=lambda _a, _b, w: w))]
    if e["fn"] == "lexicographic":
        g = dag(fx)
        return [float(g[i]) for i in rx.lexicographical_topological_sort(g, key=lambda v: f"{fx.n - 1 - v:010d}")]
    return None


def version() -> str:
    return f"rustworkx {rx.__version__}"


def cell(variant, v, fx):
    ospec = v["oracles"].get(ORACLE)
    tags = set(fx.tags) | {"directed" if fx.directed else "undirected"}
    if (ospec is None or not applies(v, fx) or fx.name in ospec.get("undefined_on", [])
            or tags & set(ospec.get("undefined_when", []))):
        return None
    return compute(v["params"], fx)


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
