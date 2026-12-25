#!/usr/bin/env python3
"""Golden values for `weighted_backbone` from the definitions, in exact
rational arithmetic (the weights read as exact binary fractions): the
disparity filter's (1 - w / s)^(k - 1), LANS's share of a node's edges with
weight above w (1 - F(w)), and the marginal likelihood filter's binomial upper probability
as 1 minus the lower sum. Encoding: see
manifest/backbone.yaml.

    python3 oracles/backbone_definition_oracle.py
"""

from __future__ import annotations

import math
import sys
from fractions import Fraction
from math import comb
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import DEFINITION_VERSION  # noqa: E402
import unit  # noqa: E402

ORACLE = "definition"
AREA = "backbone"


def edge_ends(fx, i):
    """(node, side) pairs at which edge i is tested."""
    a, b = fx.src[i], fx.tgt[i]
    return [(a, "out"), (b, "in")] if fx.directed else [(a, "all"), (b, "all")]


def incident(fx, ws):
    """(node, side) -> the weights of its non-loop edges."""
    out: dict = {}
    for i in range(len(fx.src)):
        if fx.src[i] == fx.tgt[i]:
            continue
        for end in edge_ends(fx, i):
            out.setdefault(end, []).append(ws[i])
    return out


def pvalues(fx, model: str):
    ws = [Fraction(w) for w in (fx.weights if fx.weights is not None else [1.0] * len(fx.src))]
    lists = incident(fx, ws)
    if model == "mlf" and any(w.denominator != 1 for w in ws):
        return None
    total = sum(ws[i] for i in range(len(ws)) if fx.src[i] != fx.tgt[i])
    if model == "mlf" and total <= 0 and any(a != b for a, b in zip(fx.src, fx.tgt)):
        return None                     # no draws: T counts them, and s_u s_v / T^2 is a share of them
    out = []
    for i in range(len(fx.src)):
        if fx.src[i] == fx.tgt[i]:
            out.append(None)
            continue
        w = ws[i]
        if model == "mlf":
            (u, su), (v, sv) = edge_ends(fx, i)
            s_u, s_v = sum(lists[(u, su)]), sum(lists[(v, sv)])
            p = s_u * s_v / (total * total) if fx.directed else s_u * s_v / (2 * total * total)
            p = min(p, Fraction(1))
            t = int(total)
            k = int(w)
            lower = sum(comb(t, j) * p ** j * (1 - p) ** (t - j) for j in range(k))
            out.append(1 - lower)
            continue
        best = Fraction(1)
        for end in edge_ends(fx, i):
            weights = lists[end]
            k = len(weights)
            if model == "disparity":
                s = sum(weights)
                if k <= 1 or s <= 0:
                    continue
                best = min(best, (1 - w / s) ** (k - 1))
            else:  # lans
                best = min(best, Fraction(sum(1 for x in weights if x > w), k))
        out.append(best)
    return out


def compute(fx, e):
    p = pvalues(fx, e.get("model", "disparity"))
    if p is None:
        raise unit.Refused("the marginal likelihood filter counts unit weights: a fractional weight is no count")
    if e.get("stat", "pvalues") == "kept":
        # the level as the decimal the entry writes (1/5 for 0.2), not the binary double nearest to
        # it, which lies above 1/5: a p-value of exactly 1/5 is not below 0.2 (Serrano, Boguna
        # and Vespignani 2009 keep an edge when p < alpha)
        alpha = Fraction(str(e.get("alpha", 0.05)))
        return [0.0 if x is None else float(x < alpha) for x in p]
    return [math.nan if x is None else float(x) for x in p]  # a self-loop has no p-value: nan


def _rows(values):
    return values


def version() -> str:
    return DEFINITION_VERSION


def cell(variant, v, fx):
    return compute(fx, v["params"])


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
