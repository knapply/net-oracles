#!/usr/bin/env python3
# oracle-env: pyigraph
"""Golden values from python-igraph (Csardi and Nepusz 2006) for the
communities area: the exact maximum of modularity with a resolution
parameter, from igraph's integer program (Brandes et al. 2008, solved with
GLPK). igraph is run as a black box on the fixture's multigraph (nodes
0..n - 1, the edges in file order, self-loops and parallel edges kept,
unweighted), and the value written is igraph's own modularity of the
partition it returns at the same resolution.

Modularity without edges is undefined (igraph returns NaN); it is written
as -1, as the candidate and the other oracles of the area write it.

    ~/oracle-envs/pyigraph/bin/python oracles/communities_pyigraph_oracle.py
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

try:
    import igraph as ig
except ImportError:  # the tool is not installed here
    print("python-igraph is not installed")
    sys.exit(3)

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import applies  # noqa: E402
import unit  # noqa: E402

ORACLE = "pyigraph"
AREA = "communities"


def compute(e, fx):
    if e["fn"] != "optimal_modularity" or e.get("weighted"):
        return None
    res = float(e.get("resolution", 1.0))
    g = ig.Graph(n=fx.n, edges=list(zip(fx.src, fx.tgt)), directed=fx.directed)
    cl = g.community_optimal_modularity(resolution=res)
    q = g.modularity(cl.membership, resolution=res)
    return [-1.0 if math.isnan(q) else float(q)]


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
