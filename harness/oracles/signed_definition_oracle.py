#!/usr/bin/env python3
"""Golden values for the signed area computed directly from the definitions.

PN centrality (Everett and Borgatti 2014): PN = (I - A / (2n - 2))^-1 1
with A = P - 2N, P and N the 0/1 matrices of positive and negative ties,
solved by Gauss-Jordan elimination in exact rational arithmetic. Balanced
triads (ergm's `balance` term): every node triple is classified by brute
force on the simple graph.

This oracle is deliberately slow and simple (exact arithmetic, brute force), so it runs
only on fixtures of at most MAX_NODES nodes (PN centrality, one linear solve,
runs on every network). Each fit has a hard time limit
of 300 seconds (cell_limit.py, on every platform).

    python3 oracles/signed_definition_oracle.py
"""

from __future__ import annotations

import itertools
import sys
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import DEFINITION_VERSION  # noqa: E402
import unit  # noqa: E402
import cell_limit  # noqa: E402

ORACLE = "definition"
AREA = "signed"
MAX_NODES = 80
# one linear solve, and a count over node triples (O(n^3); 1.4 s at most on the real small
# networks above 80 nodes, measured): no size cap
UNCAPPED = {"pn_centrality", "balanced_triads"}
CELL_TIME_LIMIT = 300


def edge_sign(u: int, v: int, w: float, signs: str) -> float:
    if signs == "rule":
        return -1.0 if (u + v) % 3 == 0 else 1.0
    return w


def sign_matrix(fx, signs: str) -> list[list[int]]:
    """Tie of each ordered pair: the sign of the summed weights of its
    parallel edges (both directions of an undirected edge); loops dropped. The sum is that of the weights as the
    decimals they are written as: 0.1 + 0.2 + 0.3 - 0.1 - 0.2 - 0.3 is no tie, and 1.1e-16, a positive one, in doubles."""
    n = fx.n
    total = [[Fraction(0)] * n for _ in range(n)]
    weights = fx.weights or [1.0] * len(fx.src)
    for u, v, w in zip(fx.src, fx.tgt, weights):
        if u == v:
            continue
        s = Fraction(repr(float(edge_sign(u, v, w, signs))))
        total[u][v] += s
        if not fx.directed:
            total[v][u] += s
    return [[(x > 0) - (x < 0) for x in row] for row in total]


def _solve(m):
    """Gauss-Jordan elimination of the augmented matrix m (exact fractions): the solution, or
    None when the matrix is singular."""
    n = len(m)
    for col in range(n):
        piv = next((r for r in range(col, n) if m[r][col] != 0), None)
        if piv is None:
            return unit.nothing("the system of the index is singular")
        m[col], m[piv] = m[piv], m[col]
        p = m[col][col]
        m[col] = [x / p for x in m[col]]
        for r in range(n):
            if r != col and m[r][col] != 0:
                f = m[r][col]
                m[r] = [x - f * y for x, y in zip(m[r], m[col])]
    return [m[i][n] for i in range(n)]


def pn_centrality(fx, e):
    n = fx.n
    if n < 2:
        return unit.nothing("fewer than two nodes: the index divides by n - 1")
    s = sign_matrix(fx, e.get("signs", "weights"))
    if e.get("mode", "out") == "in":
        s = [[s[j][i] for j in range(n)] for i in range(n)]
    a = [[Fraction(1 if x > 0 else (-2 if x < 0 else 0)) for x in row] for row in s]
    c = Fraction(1, 2 * n - 2)
    one = [Fraction(1)] * n
    if e.get("system") == "coupled":
        # out = 1 + c A in, in = 1 + c A' out: (I - c^2 A A') out = (I + c A) 1
        aat = [[sum(a[i][k] * a[j][k] for k in range(n)) for j in range(n)] for i in range(n)]
        m = [[(Fraction(1) if i == j else Fraction(0)) - c * c * aat[i][j] for j in range(n)]
             + [one[i] + c * sum(a[i])] for i in range(n)]
    else:
        # Augmented matrix [I - c A | 1].
        m = [[(Fraction(1) if i == j else Fraction(0)) - c * a[i][j] for j in range(n)] + [one[i]]
             for i in range(n)]
    x = _solve(m)
    if x is None:
        return [float("nan")] * n
    return [float(v) for v in x]


def balanced_triads(fx, e):
    n = fx.n
    tie = set()
    for u, v in zip(fx.src, fx.tgt):
        if u == v:
            continue
        tie.add((u, v))
        if not fx.directed:
            tie.add((v, u))
    count = 0
    for i, j, k in itertools.combinations(range(n), 3):
        pairs = [(i, j), (i, k), (j, k)]
        if fx.directed:
            mutual = sum(1 for a, b in pairs if (a, b) in tie and (b, a) in tie)
            asym = sum(1 for a, b in pairs if ((a, b) in tie) != ((b, a) in tie))
            # MAN 102 (one mutual, two null) or 300 (three mutual).
            if (mutual, asym) in ((1, 0), (3, 0)):
                count += 1
        else:
            ties = sum(1 for a, b in pairs if (a, b) in tie)
            if ties in (1, 3):
                count += 1
    return [count]


def compute(fx, params: dict):
    fn = params.get("kind") if params["fn"] == "oracle_only" else params["fn"]
    if fn == "pn_centrality":
        return pn_centrality(fx, params)
    if fn == "balanced_triads":
        return balanced_triads(fx, params)
    return None


def _rows(values):
    return values


def version() -> str:
    return DEFINITION_VERSION


def cell(variant, v, fx):
    fixture = fx.name
    if v["params"].get("kind", v["params"]["fn"]) not in UNCAPPED:
        unit.within(fx.n, MAX_NODES)
    try:
        with cell_limit.limit(CELL_TIME_LIMIT):
            values = compute(fx, v["params"])
        if values is None and fx.n < 2:
            raise unit.Declined("fewer than two nodes")
    except cell_limit.TimeLimit:
        print(f"  {variant} on {fixture}: over {CELL_TIME_LIMIT} s, skipped", file=sys.stderr)
        values = None
    return values


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
