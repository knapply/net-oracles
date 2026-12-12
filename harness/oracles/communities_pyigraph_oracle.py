#!/usr/bin/env python3
# oracle-env: pyigraph
"""Golden values from python-igraph (Csardi and Nepusz 2006) for the
communities area, run as a black box on the fixture's graph (nodes 0..n - 1,
the edges in file order, unweighted).

- Exact maximum of modularity with a resolution parameter: igraph's integer
  program (Brandes et al. 2008, solved with GLPK) on the multigraph
  (self-loops and parallel edges kept); the value written is igraph's own
  modularity of the partition it returns at the same resolution. Modularity
  without edges is undefined (igraph returns NaN); it is written as -1, as
  the candidate and the other oracles of the area write it.
- Voronoi communities with a fixed radius (Deritei et al. 2014):
  igraph's community_voronoi with edge lengths 1 / ECC (its default) and the
  entry's mode. igraph leaves out of the generator search every node within
  distance <= r of a generator, the candidate those within distance < r;
  igraph is therefore given the largest double below the entry's radius,
  for which the two tests agree on every double distance. igraph breaks
  ties at random (Python's generator): the seed is fixed at 1.

    ~/oracle-envs/pyigraph/bin/python oracles/communities_pyigraph_oracle.py
"""

from __future__ import annotations

import math
import random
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


def canonical(membership):
    """Community labels renumbered in order of first appearance."""
    seen: dict = {}
    return [float(seen.setdefault(c, len(seen))) for c in membership]


def compute(e, fx):
    if e["fn"] == "voronoi" and "radius" in e and not e.get("weighted"):
        g = ig.Graph(n=fx.n, edges=list(zip(fx.src, fx.tgt)), directed=fx.directed)
        random.seed(1)
        cl = g.community_voronoi(mode=e.get("mode", "out"),
                                 radius=math.nextafter(float(e["radius"]), 0.0))
        return canonical(cl.membership)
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
