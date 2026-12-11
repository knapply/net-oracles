#!/usr/bin/env python3
"""Golden values from NetworkX (Hagberg, Schult, and Swart 2008) for the random layout entries of
manifest/layout.yaml (derived/layout_random.py): `nx.random_layout`, run as a black box.
The tool draws from its own random stream, so the coordinates are not compared;
the same statements the candidate must satisfy (inside the box, repeatable,
independent of the edges, seed-dependent, and uniform) are evaluated on its
output, mapped to the box [-1, 1).

    python3 oracles/layout_random_networkx_oracle.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import networkx as nx
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import unit  # noqa: E402
from derived import layout_random as L  # noqa: E402

ORACLE = "networkx"
AREA = "layout"
LOW, HIGH = L.BOX


def layout_of(fx):
    def layout(n, edgeless, seed):
        g = nx.empty_graph(n) if edgeless or n != fx.n else nx.Graph()
        if not edgeless and n == fx.n:
            g.add_nodes_from(range(n))
            g.add_edges_from(zip(fx.src, fx.tgt))
        pos = nx.random_layout(g, seed=seed)
        return LOW + (HIGH - LOW) * np.array([pos[v] for v in range(n)]).reshape(n, 2)
    return layout


def compute(fx, params):
    if params["mode"] == "distribution":
        return [L.distribution_flags(layout_of(fx), LOW, HIGH)]
    return [L.property_flags(layout_of(fx), fx.n, LOW, HIGH)]


def version() -> str:
    return f"networkx {nx.__version__}"


def cell(variant, spec, fx):
    if spec["params"]["fn"] != "layout_random":
        return None
    o = spec["oracles"][ORACLE]
    if "only_on" in o and fx.name not in o["only_on"]:
        return None
    return compute(fx, spec["params"])


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
