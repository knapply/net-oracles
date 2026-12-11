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
from common import (applies, fixture_names, load_area, load_fixture, write_values,  # noqa: E402
                    write_version)

ORACLE = "pyigraph"
AREA = "cycles"


def canonical(cycle, directed):
    c = list(cycle)
    i = c.index(min(c))
    c = c[i:] + c[:i]
    if not directed and len(c) > 2 and c[1] > c[-1]:
        c = [c[0]] + c[1:][::-1]
    return tuple(float(v) for v in c)


def compute(e, fx):
    fn = e["fn"]
    g = ig.Graph(n=fx.n, edges=list(zip(fx.src, fx.tgt)), directed=fx.directed)
    if fn == "simple_cycles":
        kw = {"output": "vpath"}
        if e.get("length_bound"):
            kw["max"] = e["length_bound"]
        return sorted({canonical(c, fx.directed) for c in g.simple_cycles(**kw)})
    if fn == "girth":
        gi = g.girth()
        return [-2.0 if gi == 0 or math.isinf(gi) else float(gi)]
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
