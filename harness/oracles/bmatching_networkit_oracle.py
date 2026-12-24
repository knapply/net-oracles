#!/usr/bin/env python3
# oracle-env: networkit
"""Golden values from NetworKit (Staudt, Sazonovs and Meyerhenke 2016) for the
greedy b-matching: BSuitorMatcher, a 1/2-approximate maximum-weight
b-matching by the b-Suitor algorithm (Khan et al. 2016), which matches the
greedy choice by decreasing weight when no two weights tie. The weight is
that of the matched edges, and the matching is checked with `isProper`.
Capacity b(v) = 1 + v % 3 (the area's definition oracle). NetworKit is run as a
black box.

    ~/oracle-envs/networkit/bin/python oracles/bmatching_networkit_oracle.py
"""

from __future__ import annotations

import sys
from pathlib import Path

try:
    import networkit as nk
except ImportError:  # the tool is not installed here
    print("networkit is not installed")
    sys.exit(3)

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import applies  # noqa: E402
import unit  # noqa: E402

ORACLE = "networkit"
AREA = "bmatching"


def b_suitor_weight(fx):
    g = nk.Graph(fx.n, weighted=True, directed=False)
    for i, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        g.addEdge(a, b, fx.weights[i] if fx.weights else 1.0)
    matcher = nk.matching.BSuitorMatcher(g, [1 + v % 3 for v in range(fx.n)])
    matcher.run()
    m = matcher.getBMatching()
    assert m.isProper()
    return float(sum(w for a, b, w in g.iterEdgesWeights() if m.areMatched(a, b)))


def version() -> str:
    return f"networkit {nk.__version__}"


def cell(variant, v, fx):
    name = fx.name
    ospec = v["oracles"].get(ORACLE)
    if ospec is None or not applies(v, fx) or name in ospec.get("undefined_on", []):
        return None
    if set(fx.tags) & set(ospec.get("undefined_when", [])):
        return None
    return [b_suitor_weight(fx)]


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
