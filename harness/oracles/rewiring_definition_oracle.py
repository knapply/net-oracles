#!/usr/bin/env python3
"""Definition oracle for edge swaps, reference graphs, and the rich-club
coefficient: the contract a rewired graph must satisfy (degrees kept,
no self-loop or parallel edge added, connected where required, as many edges), or NA where the
procedure cannot run (a disconnected input; too few nodes for the connected
swap; for the others, found by exhaustive search, no swap at all); and the rich-club
coefficient by direct counting.

    python3 oracles/rewiring_definition_oracle.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import DEFINITION_VERSION, NA  # noqa: E402
import unit  # noqa: E402

ORACLE = "definition"
AREA = "rewiring"


def pairs_of(fx):
    if fx.directed:
        return set(zip(fx.src, fx.tgt))
    return {(min(a, b), max(a, b)) for a, b in zip(fx.src, fx.tgt)}


def neighbours(fx, pairs):
    nb = {v: set() for v in range(fx.n)}
    for a, b in pairs:
        nb[a].add(b)
        if not fx.directed:
            nb[b].add(a)
    return nb


def connected(fx, pairs):
    nb = {v: set() for v in range(fx.n)}
    for a, b in pairs:
        nb[a].add(b)
        nb[b].add(a)
    seen, stack = {0}, [0]
    while stack:
        for w in nb[stack.pop()]:
            if w not in seen:
                seen.add(w)
                stack.append(w)
    return fx.n > 0 and len(seen) == fx.n


def any_double_swap(fx, pairs):
    # u - v and x - y become u - x and v - y; two loops would become one edge twice. A loop and an edge that do not
    # touch have a swap on three nodes: 0 - 0 and 1 - 2 become 0 - 1 and 0 - 2
    nb = neighbours(fx, pairs)
    ends = [(a, b) for a, b in pairs] + [(b, a) for a, b in pairs if a != b]
    for u, v in ends:
        for x, y in ends:
            if u != x and v != y and x not in nb[u] and y not in nb[v] and (u != v or x != y):
                return True
    return False


def any_directed_swap(fx, pairs):
    """Whether some path a -> b -> c -> d (b != c; a may equal d) can be rewired to
    a -> c -> b -> d without a loop or a repeated arc: a -> c, c -> b and b -> d are absent.
    Every in- and out-degree is kept."""
    nb = neighbours(fx, pairs)
    for a in range(fx.n):
        for b in nb[a]:
            for c in nb[b]:
                for d in nb[c]:
                    if a != b and b != c and c != d and c not in nb[a] and d not in nb[b] \
                            and b not in nb[c]:
                        return True
    return False


def rich_club(fx):
    if any(a == b for a, b in zip(fx.src, fx.tgt)):
        raise unit.Refused("a self-loop: the coefficient is defined on simple graphs")
    pairs = pairs_of(fx)
    deg = {v: 0 for v in range(fx.n)}
    for a, b in pairs:
        deg[a] += 1
        deg[b] += 1
    if not pairs:
        return []
    out = []
    k = 0
    while True:
        rich = {v for v in range(fx.n) if deg[v] > k}
        nk = len(rich)
        if nk <= 1:
            break
        ek = sum(1 for a, b in pairs if a in rich and b in rich)
        out.append(2 * ek / (nk * (nk - 1)))
        k += 1
    return out


def compute(fx, e):
    fn = e["fn"]
    if fn == "rich_club":
        return rich_club(fx)
    if fn != "swap_contract":
        return None
    p = e["procedure"]
    pairs = pairs_of(fx)
    m = len(pairs)
    if p == "double":
        # no swap exists: no result
        return [(1, 1, m)] if any_double_swap(fx, pairs) else [NA]
    if p == "directed":
        # the three-arc swap of Erdos, Miklos and Toroczkai (2010): a -> b -> c -> d becomes
        # a -> c -> b -> d. Whether one exists is found by trying every such path; the reversal
        # of a directed triangle (d = a) is one, on three nodes too.
        if not any_directed_swap(fx, pairs):
            return [NA]
        return [(1, 1, 1, m)]
    if fx.n < 4:
        return [NA]
    if p == "connected":
        if not connected(fx, pairs):
            return [NA]
        return [(1, 1, m)]
    if m < 2:
        return [NA]
    return [(1, 1, m)]


def _rows(values):
    return values


def version() -> str:
    return DEFINITION_VERSION


def cell(variant, v, fx):
    return compute(fx, v["params"])


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
