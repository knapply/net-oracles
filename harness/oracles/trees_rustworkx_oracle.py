#!/usr/bin/env python3
# oracle-env: rustworkx
"""Golden values from rustworkx (Treinish et al. 2022) for the
lexicographically smallest topological order and the length of a longest
path of a directed acyclic graph: an independent Rust implementation run as
a black box.

The network is the one the area's other oracles read for topological
orders: the arcs a -> b with a < b of the fixture, each pair once. The
order taking the smallest free node at every step is unique, so it is a
value; rustworkx orders nodes by a string key, here the node number padded
to ten digits, which sorts as the numbers do. Longest paths run on the
multigraph of those arcs (parallel arcs kept) with the fixture's weights or
1 per arc.

    ~/oracle-envs/rustworkx/bin/python oracles/trees_rustworkx_oracle.py
"""

from __future__ import annotations

import sys
from pathlib import Path

try:
    import rustworkx as rx
except ImportError:  # the tool is not installed here
    print("rustworkx is not installed")
    sys.exit(3)

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import (applies, fixture_names, load_area, load_fixture, write_values,  # noqa: E402
                    write_version)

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


def compute(e, fx):
    if e["fn"] == "longest_length":
        g = multi_dag(fx, e.get("weighted", False))
        return [float(rx.dag_weighted_longest_path_length(g, weight_fn=lambda _a, _b, w: w))]
    if e["fn"] == "lexicographic":
        g = dag(fx)
        return [float(g[i]) for i in rx.lexicographical_topological_sort(g, key=lambda v: f"{v:010d}")]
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
    print(f"rustworkx {rx.__version__} ({AREA}): wrote {count} golden files")
    write_version(ORACLE, f"rustworkx {rx.__version__}")


if __name__ == "__main__":
    main()
