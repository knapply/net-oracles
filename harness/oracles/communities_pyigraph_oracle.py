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
  ties at random (Python's generator): the seed is fixed at 1. Without a
  radius in the entry, igraph chooses the radius of highest modularity
  itself (Brent's method, a local search), where the candidate tries every
  distance; the manifest lists where the two choices part.
- Leiden with the modularity or the CPM objective (Traag, Waltman and van
  Eck 2019):
  igraph's community_leiden run to convergence (n_iterations=-1) on the
  multigraph, with the edge weights when the entry is weighted, once for
  each of Python's seeds 0..199; the value written is igraph's modularity
  (for CPM, the quality igraph reports, (1/2m) sum_ij (A_ij - gamma) delta)
  of the outcome most seeds reach (the larger on a tie in counts, values
  within 1e-11 counted as one). A single seed's result is a draw from these
  outcomes; the most frequent one is igraph's stable answer, and the
  manifest declares the fixtures where the outcomes spread. A network
  without edges is written as -1.

    ~/oracle-envs/pyigraph/bin/python oracles/communities_pyigraph_oracle.py
"""

from __future__ import annotations

import math
import random
from collections import Counter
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
    if e["fn"] == "voronoi" and e.get("output") == "membership" and not e.get("weighted"):
        g = ig.Graph(n=fx.n, edges=list(zip(fx.src, fx.tgt)), directed=fx.directed)
        random.seed(1)
        return canonical(g.community_voronoi(mode=e.get("mode", "out")).membership)
    if e["fn"] == "leiden" and e.get("objective") in ("modularity", "cpm") and "output" not in e:
        if fx.directed:
            return None
        if not fx.src:
            return [-1.0]
        g = ig.Graph(n=fx.n, edges=list(zip(fx.src, fx.tgt)), directed=False)
        w = list(fx.weights) if e.get("weighted") else None
        counts: Counter = Counter()
        first: dict = {}
        for seed in range(200):
            random.seed(seed)
            if e["objective"] == "cpm":
                cl = g.community_leiden(objective_function="CPM", weights=w, n_iterations=-1,
                                        resolution=float(e["resolution"]))
                q = cl.quality
            else:
                cl = g.community_leiden(objective_function="modularity", weights=w, n_iterations=-1)
                q = g.modularity(cl.membership, weights=w)
            key = round(q, 11)
            counts[key] += 1
            first.setdefault(key, q)
        top = max(counts.values())
        return [float(first[max(k for k, c in counts.items() if c == top)])]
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
