#!/usr/bin/env python3
"""Definition oracle for layouts: the stress sum of a fixed probe layout by
Floyd-Warshall distances in exact rational arithmetic (weights as given
decimals), and the statement of the properties every layout must have.

    python3 oracles/layout_definition_oracle.py
"""

from __future__ import annotations

import math
import sys
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import DEFINITION_VERSION  # noqa: E402
import unit  # noqa: E402

ORACLE = "definition"
AREA = "layout"


def stress_value(fx, weighted):
    """The stress sum of the probe layout, or nan when the distances it divides by are not
    defined: a cycle of negative length (on the undirected skeleton any negative edge is one,
    walked along and back, and so is a negative loop) leaves shortest distances undefined,
    Floyd-Warshall's numbers then depending on its order of updates. None (no value) when two
    distinct nodes are at distance 0 (zero weights), where the stress term divides by 0."""
    n = fx.n
    if weighted and any(s == t and w < 0 for s, t, w in zip(fx.src, fx.tgt, fx.weights)):
        return math.nan
    d = [[None] * n for _ in range(n)]
    for i in range(n):
        d[i][i] = Fraction(0)
    for e, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        if a == b:
            continue
        w = Fraction(repr(fx.weights[e])) if weighted else Fraction(1)
        if d[a][b] is None or w < d[a][b]:
            d[a][b] = d[b][a] = w
    for k in range(n):
        for i in range(n):
            if d[i][k] is None:
                continue
            for j in range(n):
                if d[k][j] is None:
                    continue
                s = d[i][k] + d[k][j]
                if d[i][j] is None or s < d[i][j]:
                    d[i][j] = s
    if any(d[v][v] < 0 for v in range(n)):
        return math.nan
    if any(d[i][j] == 0 for i in range(n) for j in range(n) if i != j and d[i][j] is not None):
        return unit.nothing("two nodes at distance 0: the stress divides by it")
    xs = [Fraction((7 * i) % 13, 4) for i in range(n)]
    ys = [Fraction((5 * i * i + 3 * i) % 11, 3) for i in range(n)]
    total = 0.0
    for i in range(n):
        for j in range(i + 1, n):
            if d[i][j] is None:
                continue
            dist = float(d[i][j])
            e = float((xs[i] - xs[j]) ** 2 + (ys[i] - ys[j]) ** 2) ** 0.5
            total += ((e - dist) / dist) ** 2
    return total


def compute(fx, e):
    fn = e["fn"]
    if fn == "layout_stress_value":
        value = stress_value(fx, bool(e.get("weighted")))
        return None if value is None else [value]
    if fn == "layout_properties":
        return [(1, 1, 1, 1)]
    if fn == "layout_random":
        return [(1, 1, 1, 1, 1)] if e["mode"] == "distribution" else [(1, 1, 1, 1)]
    return None


def _rows(values):
    return values


def version() -> str:
    return DEFINITION_VERSION


def cell(variant, v, fx):
    name = fx.name
    only = v["oracles"][ORACLE].get("only_on")
    if only and name not in only:
        return None
    return compute(fx, v["params"])


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
