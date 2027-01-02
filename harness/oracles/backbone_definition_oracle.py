#!/usr/bin/env python3
"""Golden values for `weighted_backbone` from the definitions, in exact
rational arithmetic (the weights read as exact binary fractions): the
disparity filter's (1 - w / s)^(k - 1), LANS's share of a node's edges with
weight above w (1 - F(w)), and the marginal likelihood filter's binomial upper probability
as 1 minus the lower sum (above 1000 draws in 80 digits). Encoding: see
manifest/backbone.yaml.

    python3 oracles/backbone_definition_oracle.py
"""

from __future__ import annotations

import functools
import math
import sys
from decimal import Decimal, localcontext
from fractions import Fraction
from math import comb, factorial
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


EXACT = 1000            # up to so many draws the probability is an exact fraction
TERMS = 200_000         # as many terms of the tail are added up; near the mean of more than some 1e8 draws they are too few
PI = Decimal("3.14159265358979323846264338327950288419716939937510582097494459230781640628620899862803482534")


def ln_factorial(n: int) -> Decimal:
    """ln n! in the precision of the context (80 digits): Stirling's series from 100 on, whose 25 terms leave less than
    1e-70, and exactly below."""
    if n < 100:
        return Decimal(factorial(n)).ln()
    x, out = Decimal(n), Decimal(0)
    b = [Fraction(1)]                                       # Bernoulli's numbers
    for m in range(1, 51):
        b.append(-sum(comb(m + 1, j) * b[j] for j in range(m)) / (m + 1))
    for k in range(1, 26):
        out += Decimal(b[2 * k].numerator) / Decimal(b[2 * k].denominator) / (2 * k * (2 * k - 1)) / x ** (2 * k - 1)
    return out + (x + Decimal("0.5")) * x.ln() - x + (2 * PI).ln() / 2


@functools.lru_cache(maxsize=None)
def at_least(k: int, t: int, p: Fraction) -> Fraction:
    """The probability of k or more in t draws of probability p. Above EXACT draws in 80 digits: the first term of the tail on
    the side of k away from the mean, then each next by its ratio to the last, until what is left, which falls faster than a
    geometric series, is below 1e-40 of the sum."""
    if t <= EXACT:
        return 1 - sum(comb(t, j) * p ** j * (1 - p) ** (t - j) for j in range(k))
    if k <= 0 or p == 1:
        return Fraction(1)
    if p == 0:
        return Fraction(0)
    upper = k > t * p
    with localcontext() as c:
        c.prec, c.Emin = 80, -10 ** 17
        a, b = (Decimal(x.numerator) / Decimal(x.denominator) for x in (p, 1 - p))
        j = k if upper else k - 1
        term = (ln_factorial(t) - ln_factorial(j) - ln_factorial(t - j) + j * a.ln() + (t - j) * b.ln()).exp()
        odds, total = (a / b if upper else b / a), Decimal(0)
        for _ in range(TERMS):
            total += term
            if j == (t if upper else 0):
                break
            ratio = odds * (t - j) / (j + 1) if upper else odds * j / (t - j + 1)
            term, j = term * ratio, j + (1 if upper else -1)
            if ratio < 1 and term / (1 - ratio) < total * Decimal("1e-40"):
                break
        else:
            raise unit.Declined(f"more than {TERMS} terms of the binomial tail")
        if total < Decimal("1e-400"):
            return Fraction(0) if upper else Fraction(1)          # 0 as a double
        return Fraction(total) if upper else 1 - Fraction(total)


def pvalues(fx, model: str):
    # the decimals the weights are written as: whether those of a node cancel hangs on it, and a share of 2.8e-17 is a p-value of 1e32
    ws = [Fraction(repr(float(w))) for w in (fx.weights if fx.weights is not None else [1.0] * len(fx.src))]
    lists = incident(fx, ws)
    sums = {end: sum(x) for end, x in lists.items()}        # once a node and side, not once an edge
    if model == "mlf" and any(w.denominator != 1 for w in ws):
        return None
    if model == "mlf" and any(w < 0 for w in ws):
        raise unit.Declined("a negative weight is no count of draws")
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
            s_u, s_v = sums[u, su], sums[v, sv]
            p = s_u * s_v / (total * total) if fx.directed else s_u * s_v / (2 * total * total)
            p = min(p, Fraction(1))
            out.append(at_least(int(w), int(total), p))
            continue
        ends = []
        for end in edge_ends(fx, i):
            weights = lists[end]
            k = len(weights)
            if model == "disparity":
                s = sums[end]
                if k <= 1:
                    ends.append(Fraction(1))
                elif s:                 # else 0 / 0: ties of weight 0 alone are no shares, and that end tests nothing
                    ends.append((1 - w / s) ** (k - 1))
            else:  # lans
                ends.append(Fraction(sum(1 for x in weights if x > w), k))
        out.append(min(ends, default=None))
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
