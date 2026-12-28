#!/usr/bin/env python3
"""Definition oracle for mixing counts, assortativity over node subsets,
average neighbour degree, and average degree connectivity, written from
the definitions (Newman 2002, 2003; Barrat et al. 2004; Pastor-Satorras et
al. 2001) over the fixture's edge list: every edge is an arc (both
directions when undirected, a loop once), degrees count edge ends (a loop
twice when undirected), and pair sums are exact fractions before the
final square root.

A subset entry restricts the pairs in one way throughout: the pairs of the arcs
that leave a node of the set (every edge end of a set node when undirected),
whatever the other end; the degrees are those of the whole graph. Node-level
entries list the set's nodes. The parameter `keep` names NetworkX's readings of
the set, each an entry of its own that the tool's declared difference is held to:
`both_ends` keeps a pair only when both nodes are in the set, `set_values` only
when the value at the other end is one some node of the set has.

    python3 oracles/assortativity_definition_oracle.py
"""

from __future__ import annotations

import math
import sys
from collections import Counter
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import DEFINITION_VERSION  # noqa: E402
import unit  # noqa: E402

ORACLE = "definition"
AREA = "assortativity"
UNDEFINED = math.nan     # written nan (reference format 2, runner/cells.py)


def arcs(fx):
    out = []
    for i, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        w = Fraction(repr(fx.weights[i])) if fx.weighted else Fraction(1)
        out.append((a, b, w))
        if not fx.directed and a != b:
            out.append((b, a, w))
    return out


def degrees(fx, kind, weighted):
    d = [Fraction(0)] * fx.n
    for i, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        w = Fraction(repr(fx.weights[i])) if (weighted and fx.weighted) else Fraction(1)
        if not fx.directed or kind == "in+out":
            d[a] += w
            d[b] += w
        elif kind == "out":
            d[a] += w
        else:
            d[b] += w
    return d


def correlation(pairs):
    if not pairs:
        return math.nan
    m = len(pairs)
    mx = sum(p[0] for p in pairs) / m
    my = sum(p[1] for p in pairs) / m
    cxy = sum((x - mx) * (y - my) for x, y in pairs)
    cxx = sum((x - mx) ** 2 for x, _ in pairs)
    cyy = sum((y - my) ** 2 for _, y in pairs)
    if cxx == 0 or cyy == 0:
        return math.nan
    return float(cxy) / math.sqrt(float(cxx) * float(cyy))


def nominal(pairs):
    if not pairs:
        return math.nan     # no edge to take a share of: 0/0
    m = len(pairs)
    c = Counter(pairs)
    cats = {x for p in pairs for x in p}
    trace = sum(Fraction(c[(k, k)], m) for k in cats)
    ab = sum(Fraction(sum(c[(k, j)] for j in cats), m) * Fraction(sum(c[(j, k)] for j in cats), m)
             for k in cats)
    if ab == 1:
        return math.nan
    return float((trace - ab) / (1 - ab))


def compute(fx, e):
    n = fx.n
    inside = [v % 2 == 0 for v in range(n)] if e.get("subset") else [True] * n
    weighted = bool(e.get("weighted"))
    label = [v % 3 for v in range(n)]
    value = [(v * 7) % 5 for v in range(n)]
    fn = e["fn"]
    A = arcs(fx)
    if fn in ("mixing", "assort") and (e.get("kind") == "degree" or e.get("coefficient") == "degree"):
        dx = degrees(fx, e.get("x", "out"), weighted)
        dy = degrees(fx, e.get("y", "in"), weighted)
        both = e.get("keep") == "both_ends"
        pairs = [(dx[a], dy[b]) for a, b, _ in A if inside[a] and (inside[b] or not both)]
        if fn == "mixing":
            return sorted((float(x), float(y), c) for (x, y), c in Counter(pairs).items())
        r = correlation(pairs)
        return [UNDEFINED if math.isnan(r) else r]
    if fn == "mixing":
        pairs = [(label[a], label[b]) for a, b, _ in A if inside[a]]
        return sorted((x, y, c) for (x, y), c in Counter(pairs).items())
    if fn == "assort":
        if e["coefficient"] == "attribute":
            r = nominal([(label[a], label[b]) for a, b, _ in A if inside[a]])
        else:
            held = {x for x, i in zip(value, inside) if i or e.get("keep") != "set_values"}
            pairs = [(value[a], value[b]) for a, b, _ in A if inside[a] and value[b] in held]
            r = correlation(pairs)
        return [UNDEFINED if math.isnan(r) else r]
    if fn == "avg_nbr_deg":
        src = e.get("source", "out") if fx.directed else "in+out"
        tgt = e.get("target", "out") if fx.directed else "in+out"
        sdeg = degrees(fx, src, weighted)
        tdeg = degrees(fx, tgt, False)
        out = []
        for v in range(n):
            if not inside[v]:
                continue
            if sdeg[v] == 0:
                out.append(UNDEFINED)       # no neighbour to average over (or strengths that sum to 0)
                continue
            total = Fraction(0)
            for i, (a, b) in enumerate(zip(fx.src, fx.tgt)):
                w = Fraction(fx.weights[i]) if weighted else Fraction(1)
                if not fx.directed:
                    if a == v:
                        total += w * tdeg[b]
                    if b == v:          # a loop is met from both of its ends, as in the degree
                        total += w * tdeg[a]
                else:
                    if a == v and "out" in src:
                        total += w * tdeg[b]
                    if b == v and "in" in src:
                        total += w * tdeg[a]
            out.append(float(total / sdeg[v]))
        return out
    if fn == "avg_deg_conn":
        src = e.get("source", "in+out") if fx.directed else "in+out"
        tgt = e.get("target", "in+out") if fx.directed else "in+out"
        k = degrees(fx, src, False)
        kw = degrees(fx, src, weighted)
        tdeg = degrees(fx, tgt, False)
        # Barrat et al. (2004): the mean of k_nn,i (the sum over i's neighbours over i's degree or
        # strength) over the nodes i of degree k. `average: pooled` is another quantity, the sums of
        # those nodes added up over their strengths added up: a mean over their edges, which is what
        # graph-tool gives; the two agree without weights, where the nodes share one divisor.
        pooled = e.get("average") == "pooled"
        classes = {}
        for v in range(n):
            if not inside[v]:
                continue
            s = Fraction(0)
            for i, (a, b) in enumerate(zip(fx.src, fx.tgt)):
                w = Fraction(fx.weights[i]) if weighted else Fraction(1)
                if not fx.directed:
                    if a == v:
                        s += w * tdeg[b]
                    if b == v:          # a loop from both ends, as in the degree that divides
                        s += w * tdeg[a]
                else:
                    # the neighbours of the source kind: successors for "out", predecessors
                    # for "in", both for "in+out" (the degree that divides the sum counts both)
                    if a == v and "out" in src:
                        s += w * tdeg[b]
                    if b == v and "in" in src:
                        s += w * tdeg[a]
            classes.setdefault(k[v], []).append((s, kw[v]))
        if pooled:
            classes = {x: [(sum(s for s, _ in c), sum(d for _, d in c))] for x, c in classes.items()}
        # a node without neighbours, or whose strength is 0, has no mean, nor has its class
        return sorted((float(x), UNDEFINED if any(d == 0 for _, d in c) else float(sum(s / d for s, d in c) / len(c)))
                      for x, c in classes.items())
    return None


def _rows(values):
    return values


def version() -> str:
    return DEFINITION_VERSION


def cell(variant, v, fx):
    return compute(fx, v["params"])


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
