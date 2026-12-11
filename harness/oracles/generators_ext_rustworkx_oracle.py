#!/usr/bin/env python3
# oracle-env: rustworkx
"""Golden values from rustworkx (Treinish et al. 2022) for the binomial tree and
the hexagonal lattice of manifest/generators_ext.yaml (encodings in the
candidate's adapter, cases in derived/generators_ext.py):
`rustworkx.generators.binomial_tree_graph` and `hexagonal_lattice_graph`
(simple, periodic as the case asks), run as a black box, nodes numbered as
the library numbers them.

    ~/oracle-envs/rustworkx/bin/python oracles/generators_ext_rustworkx_oracle.py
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
import unit  # noqa: E402
from derived import generators_ext as D  # noqa: E402

ORACLE = "rustworkx"
AREA = "generators_ext"


def compute(params):
    family = params.get("family")
    out = []
    if family == "binomial_tree":
        for order in D.BINOMIAL_TREE:
            g = rx.generators.binomial_tree_graph(order)
            edges = [(int(a), int(b)) for a, b in g.edge_list()]
            out += D.pack(g.num_nodes(), D.normalize(edges, False))
    elif family == "hexagonal":
        for m, n, periodic in D.HEXAGONAL:
            g = rx.generators.hexagonal_lattice_graph(m, n, multigraph=False, periodic=periodic)
            edges = [(int(a), int(b)) for a, b in g.edge_list()]
            out += D.pack(g.num_nodes(), D.normalize(edges, False))
    else:
        raise ValueError(family or params["fn"])
    return out


def version() -> str:
    return f"rustworkx {rx.__version__}"


def cell(variant, v, fx):
    name = fx.name
    if "only_on" in v["oracles"][ORACLE] and name not in v["oracles"][ORACLE]["only_on"]:
        return None
    return compute(v["params"])


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
