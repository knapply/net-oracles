#!/usr/bin/env python3
# oracle-env: pyigraph
"""Golden values from python-igraph (Csardi and Nepusz 2006) for the cycles
area: simple cycles (all, and those of at most four nodes) and the girth.
igraph is run as a black box on the fixture's multigraph (nodes 0..n - 1,
the edges in file order).

Cycles are written as the area's other oracles write them: rotated to start
at their smallest node and, when undirected, read in the direction whose
second node is the smaller. igraph lists a cycle once for every choice of
parallel edges along it, so the comparison is of sets.

    ~/oracle-envs/pyigraph/bin/python oracles/cycles_pyigraph_oracle.py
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
import common  # noqa: E402
from common import applies  # noqa: E402
import unit  # noqa: E402

ORACLE = "pyigraph"
AREA = "cycles"


def canonical(cycle, directed):
    c = list(cycle)
    i = c.index(min(c))
    c = c[i:] + c[:i]
    if not directed and len(c) > 2 and c[1] > c[-1]:
        c = [c[0]] + c[1:][::-1]
    return tuple(float(v) for v in c)


MOST = 500_000     # simple cycles a generated graph may have, by the bounds of `at_most`


EDGES = 2_500      # edges of a generated graph for the cycles of at most 4 nodes: two opposite
                   # edges fix such a cycle, so their number grows as the square of the edges


def at_most(g):
    """A bound on the number of simple cycles of g, the least of three. Distinct cycles are distinct
    nonzero elements of the cycle space, whose dimension is m - n + c (edges, nodes, components):
    at most 2^(m - n + c) - 1. Without parallel edges a cycle is a cyclic order of its k nodes:
    at most n! / (n - k)! / k of each length. Followed in one direction a cycle leaves each of its nodes
    by one edge: at most the product of 1 + the edges to leave by, less 1 for no cycle at all."""
    n = g.vcount()
    bound = 2 ** (g.ecount() - n + len(g.connected_components(mode="weak"))) - 1
    bound = min(bound, math.prod(1 + d for d in g.outdegree()) - 1)
    if not g.has_multiple():
        bound = min(bound, sum(math.perm(n, k) // k for k in range(1, n + 1)))
    return bound


def every_cycle(g):
    """All simple cycles. igraph lists them in one call whatever their number, which grows
    exponentially (4 GB were not enough on graphs of 12 nodes), so a generated graph that may have
    more than MOST is not run. The committed fixtures with too many are in the entry's `skip`."""
    if common.FIXTURES != common.HERE / "fixtures" and at_most(g) > MOST:
        raise unit.Refused(f"may have more than {MOST} simple cycles")
    return g.simple_cycles(output="vpath")


def compute(e, fx):
    fn = e["fn"]
    g = ig.Graph(n=fx.n, edges=list(zip(fx.src, fx.tgt)), directed=fx.directed)
    if fn == "simple_cycles":
        bound = e.get("length_bound")
        if bound and common.FIXTURES != common.HERE / "fixtures" and g.ecount() > EDGES:
            raise unit.Refused(f"more than {EDGES} edges: too many cycles of at most {bound} nodes to list")
        found = g.simple_cycles(max=bound, output="vpath") if bound else every_cycle(g)
        return sorted({canonical(c, fx.directed) for c in found})
    if fn == "girth":
        gi = g.girth()
        return [-2.0 if gi == 0 or math.isinf(gi) else float(gi)]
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
