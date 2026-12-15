#!/usr/bin/env python3
"""Definition oracle for cycle ratios (manifest/cycle_ratio.yaml;
synthetic costs and times as in the candidate's adapter).

The minimum cycle ratio is the least lambda for which no cycle has negative
total of c_e - lambda t_e (Lawler 1967: a negative cycle exists exactly when
lambda exceeds the optimum). The oracle bisects lambda to 1e-13 and tests
for a negative cycle by Bellman-Ford with a slack of 1e-12: an algorithm
independent of Karp's table and of Dinkelbach's iteration, with a result
good to about 1e-9. The maximum is the negated minimum of the negated
costs. A network without a directed cycle (Kahn's test) has no value: NA.

    python3 oracles/cycle_ratio_definition_oracle.py
"""

from __future__ import annotations

import sys
from collections import deque
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import NA  # noqa: E402  (no value: written NA)
from common import DEFINITION_VERSION  # noqa: E402
import unit  # noqa: E402

ORACLE = "definition"
AREA = "cycle_ratio"
SLACK = 1e-12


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


def negative_cycle(fx, c, t, lam):
    dist = [0.0] * fx.n
    for _ in range(fx.n):
        changed = False
        for e, (a, b) in enumerate(zip(fx.src, fx.tgt)):
            cand = dist[a] + c[e] - lam * t[e]
            if cand < dist[b] - SLACK:
                dist[b] = cand
                changed = True
        if not changed:
            return False
    return True


def minimum_ratio(fx, c, t):
    hi = max(abs(x) for x in c) / min(t) + 1.0
    lo = -hi
    for _ in range(200):
        mid = (lo + hi) / 2
        if negative_cycle(fx, c, t, mid):
            hi = mid
        else:
            lo = mid
        if hi - lo < 1e-13:
            break
    return (lo + hi) / 2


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
        return [-minimum_ratio(fx, [-x for x in c], t)]
    return [minimum_ratio(fx, c, t)]


def _rows(values):
    return values


def version() -> str:
    return DEFINITION_VERSION


def cell(variant, v, fx):
    return compute(fx, v["params"])


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
