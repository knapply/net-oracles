#!/usr/bin/env python3
"""Definition oracle for cut measures: every formula evaluated over the
fixture's edge list in exact fractions, with IEEE results where a
denominator is zero.

    python3 oracles/cut_measures_definition_oracle.py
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
AREA = "cut_measures"


def div(a, b):
    if b == 0:
        return math.nan if a == 0 else math.inf
    return float(Fraction(a) / Fraction(b))


def encode(x):
    return float(x)          # NaN and the infinities as they are (written nan, inf, -inf)


def compute(fx, e):
    n = fx.n
    S = {v for v in range(n) if v % 2 == 0}
    T = (set(range(n)) - S) if e.get("t", "complement") == "complement" else \
        {v for v in range(n) if v % 3 == 1}
    weighted = bool(e.get("weighted"))
    cut = Fraction(0)
    vol = {"S": Fraction(0), "T": Fraction(0)}
    for i, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        w = Fraction(fx.weights[i]) if weighted else Fraction(1)
        # the cut: the edges with one end in S and the other in T (arcs from S to T and from T
        # to S when directed), each edge once, also where the two sets overlap
        if (a in S and b in T) or (b in S and a in T):
            cut += w
        for key, X in (("S", S), ("T", T)):
            if a in X:
                vol[key] += w
            if not fx.directed and b in X:
                vol[key] += w
    nb = set()
    for a, b in zip(fx.src, fx.tgt):
        if a in S:
            nb.add(b)
        if not fx.directed and b in S:
            nb.add(a)
    vs, vt = vol["S"], vol["T"]
    # mixing expansion: the cut over twice the edges of the graph, each edge with its weight in
    # both (an edge of weight 2 is two parallel edges: the cut and the total count them alike)
    total = sum((Fraction(x) for x in fx.weights), Fraction(0)) if weighted else len(fx.src)
    inv = lambda x: math.inf if x == 0 else 1 / Fraction(x)  # noqa: E731
    if vs == 0 or vt == 0:
        ncut = math.nan if cut == 0 else math.inf
    else:
        ncut = float(cut * (inv(vs) + inv(vt)))
    vals = [float(cut), float(vs), float(vt), ncut, div(cut, min(vs, vt)),
            div(cut, min(len(S), len(T)))]
    mixing = div(cut, 2 * total)
    if e.get("only") == "mixing_expansion":
        return [encode(mixing)]
    if e.get("leave_out") != "mixing_expansion":
        vals.append(mixing)
    vals += [div(len(nb), len(S)), div(len(nb - S), len(S))]
    return [encode(x) for x in vals]


def _rows(values):
    return values


def version() -> str:
    return DEFINITION_VERSION


def cell(variant, v, fx):
    return compute(fx, v["params"])


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
