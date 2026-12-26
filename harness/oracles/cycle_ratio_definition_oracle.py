#!/usr/bin/env python3
"""Definition oracle for cycle ratios (manifest/cycle_ratio.yaml;
which gives the synthetic costs and times).

The minimum cycle ratio is the least lambda for which no cycle has negative
total of c_e - lambda t_e (Lawler 1967: a negative cycle exists exactly when
lambda exceeds the optimum). The oracle works in whole numbers: from an
upper bound on, a negative cycle of Bellman and Ford gives the next lambda,
its own ratio, until there is none, which proves the last one the least,
whatever the size of the costs. The maximum is the negated minimum of the negated
costs. A network without a directed cycle (Kahn's test) has no value: NA.

    python3 oracles/cycle_ratio_definition_oracle.py
"""

from __future__ import annotations

import math
import sys
from collections import deque
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import NA  # noqa: E402  (no value: written NA)
from common import DEFINITION_VERSION  # noqa: E402
import unit  # noqa: E402

ORACLE = "definition"
AREA = "cycle_ratio"


def cost(e):
    return float(((7 * e + 3) % 11) - 3)


def time(e):
    return float(1 + e % 3)


def acyclic(fx):
    indeg = [0] * fx.n
    out = [[] for _ in range(fx.n)]
    for a, b in zip(fx.src, fx.tgt):
        out[a].append(b)
        indeg[b] += 1
    queue = deque(v for v in range(fx.n) if indeg[v] == 0)
    seen = 0
    while queue:
        v = queue.popleft()
        seen += 1
        for w in out[v]:
            indeg[w] -= 1
            if indeg[w] == 0:
                queue.append(w)
    return seen == fx.n


def negative_cycle(fx, length):
    """The arcs of a cycle of negative length (whole numbers), or None where there is none: Bellman and Ford, and after each round
    the arcs that last shortened a node's distance, which hold a cycle only if its length is negative. Distances that no arc
    shortens prove that there is none."""
    dist, by = [0] * fx.n, [None] * fx.n
    while True:
        changed = False
        for e, (a, b) in enumerate(zip(fx.src, fx.tgt)):
            if dist[a] + length[e] < dist[b]:
                dist[b], by[b], changed = dist[a] + length[e], e, True
        if not changed:
            return None
        state = [0] * fx.n                      # 0 not seen, 1 on this walk, 2 left behind
        for v in range(fx.n):
            walk = []
            while state[v] == 0:
                state[v] = 1
                walk.append(v)
                if by[v] is None:
                    break
                v = fx.src[by[v]]
            if state[v] == 1 and by[v] is not None:
                cycle, x = [], v
                while not cycle or x != v:
                    cycle.append(by[x])
                    x = fx.src[by[x]]
                return cycle
            for x in walk:
                state[x] = 2


def minimum_ratio(fx, c, t):
    """The least cost / time of a cycle, in fractions: from an upper bound on, a cycle that is cheaper than the ratio at hand
    gives the next one, until no cycle is (Lawler 1976, without his bisection)."""
    cost, time_ = [Fraction(x) for x in c], [Fraction(x) for x in t]
    ratio = max(map(abs, cost)) / min(time_) + 1
    while True:
        length = [x - ratio * y for x, y in zip(cost, time_)]
        unit_ = math.lcm(*(x.denominator for x in length))
        cycle = negative_cycle(fx, [int(x * unit_) for x in length])
        if cycle is None:
            return float(ratio)
        ratio = sum(cost[e] for e in cycle) / sum(time_[e] for e in cycle)


def compute(fx, spec):
    if not fx.directed:
        return []
    m = len(fx.src)
    if spec.get("stat", "ratio") == "valid":
        return [1]
    if acyclic(fx):
        return [NA]
    c = [cost(e) for e in range(m)] if spec.get("costs", "pattern") == "pattern" else list(fx.weights)
    t = [time(e) for e in range(m)] if spec.get("times", "none") == "pattern" else [1.0] * m
    if spec.get("extreme", "minimum") == "maximum":
        return [0.0 - minimum_ratio(fx, [-x for x in c], t)]
    return [minimum_ratio(fx, c, t)]


def _rows(values):
    return values


def version() -> str:
    return DEFINITION_VERSION


def cell(variant, v, fx):
    return compute(fx, v["params"])


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
