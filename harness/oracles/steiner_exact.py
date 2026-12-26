"""The weight of a minimum Steiner tree, by two methods that must agree. Used by steiner_definition_oracle.py
for the limits of the approximate trees.

1. The dynamic programme of Dreyfus and Wagner (1971) over the subsets of the terminals and
   the nodes, on all-pairs shortest paths, in whole numbers: weights are floating-point numbers, so all of them are
   multiples of one power of two. The tree itself is followed back and weighed edge by edge: the weight belongs to
   a connected set of edges that holds every terminal, so no optimum lies above it.
2. An integer programme solved by HiGHS (scipy.optimize.milp): one unit of flow from the first terminal to every
   other one, over the edges that are taken, at the least weight of these. Weights are divided by the
   heaviest first, so the solver's own room (1e-6) is a share of that edge and not of a unit; the tree it takes is weighed
   again in whole numbers. It may not be lighter than the tree of (1), and not heavier by more than that room.
"""

from __future__ import annotations

from fractions import Fraction

ROOM = Fraction(1, 10**5)


def scaled(weights):
    """([whole numbers], unit): each weight is its whole number over the unit."""
    exact = [Fraction(w) for w in weights]
    unit = max((x.denominator for x in exact), default=1)       # powers of two: the largest is a multiple of all
    return [int(x * unit) for x in exact], unit


def joined(n, edges, taken, terms) -> bool:
    """Whether the edges taken join every terminal."""
    near = {}
    for e in taken:
        a, b, _ = edges[e]
        near.setdefault(a, []).append(b)
        near.setdefault(b, []).append(a)
    seen, todo = {terms[0]}, [terms[0]]
    while todo:
        for u in near.get(todo.pop(), ()):
            if u not in seen:
                seen.add(u)
                todo.append(u)
    return set(terms) <= seen


def dreyfus_wagner(n, edges, terms):
    """The edges of a minimum Steiner tree; `edges` is [(a, b, whole weight)] of a connected simple network."""
    far = 1 + sum(w for *_, w in edges)
    d = [[0 if i == j else far for j in range(n)] for i in range(n)]
    via = [[None] * n for _ in range(n)]            # the edge by which a shortest i-j path leaves i
    for e, (a, b, w) in enumerate(edges):
        if w < d[a][b]:
            d[a][b] = d[b][a] = w
            via[a][b] = via[b][a] = e
    for k in range(n):
        dk = d[k]
        for i in range(n):
            di, x = d[i], d[i][k]
            if x < far:
                for j in range(n):
                    if x + dk[j] < di[j]:
                        di[j] = x + dk[j]
                        via[i][j] = via[i][k]

    def path(i, j):
        while i != j:
            e = via[i][j]
            yield e
            i = edges[e][1] if edges[e][0] == i else edges[e][0]
    full = (1 << len(terms)) - 1
    cost, how = [None] * (full + 1), [None] * (full + 1)
    for mask in range(1, full + 1):
        if mask & (mask - 1) == 0:
            t = terms[mask.bit_length() - 1]
            cost[mask], how[mask] = d[t][:], [(t, 0)] * n
            continue
        meet, part = [far] * n, [0] * n
        sub = (mask - 1) & mask
        while sub:
            if sub < mask ^ sub:
                for v, (x, y) in enumerate(zip(cost[sub], cost[mask ^ sub])):
                    if x + y < meet[v]:
                        meet[v], part[v] = x + y, sub
            sub = (sub - 1) & mask
        cost[mask], how[mask] = [], []
        for v in range(n):
            u = min(range(n), key=lambda u: meet[u] + d[u][v])
            cost[mask].append(meet[u] + d[u][v])
            how[mask].append((u, part[u]))
    taken, todo = set(), [(full, terms[0])]
    while todo:
        mask, v = todo.pop()
        u, sub = how[mask][v]
        taken.update(path(v, u))
        if sub:
            todo += [(sub, u), (mask ^ sub, u)]
    if not joined(n, edges, taken, terms) or sum(edges[e][2] for e in taken) != cost[full][terms[0]]:
        raise RuntimeError("the tree followed back does not have the weight of the dynamic programme")
    return taken


def integer_programme(n, edges, terms):
    """The edges that HiGHS takes for the least weight at which the first terminal reaches every other one."""
    import numpy as np
    from scipy.optimize import Bounds, LinearConstraint, milp
    from scipy.sparse import coo_matrix
    m, sinks = len(edges), terms[1:]
    top = max(w for *_, w in edges)
    # columns: the m edges, then for every sink the 2 m arcs
    size = m + 2 * m * len(sinks)
    rows, cols, vals, low, high = [], [], [], [], []

    def row(terms_, lo, hi):
        for c, v in terms_:
            rows.append(len(low))
            cols.append(c)
            vals.append(v)
        low.append(lo)
        high.append(hi)
    for k, sink in enumerate(sinks):
        at = m + 2 * m * k
        out = [[] for _ in range(n)]
        for e, (a, b, _) in enumerate(edges):
            for arc, u, v in ((at + 2 * e, a, b), (at + 2 * e + 1, b, a)):
                out[u].append((arc, 1.0))
                out[v].append((arc, -1.0))
                row([(arc, 1.0), (e, -1.0)], -np.inf, 0.0)
        for v in range(n):
            want = 1.0 if v == terms[0] else -1.0 if v == sink else 0.0
            row(out[v], want, want)
    cost = np.zeros(size)
    cost[:m] = [float(Fraction(w, top)) for *_, w in edges]
    whole = np.zeros(size)
    whole[:m] = 1
    got = milp(cost, constraints=LinearConstraint(coo_matrix((vals, (rows, cols)), shape=(len(low), size)).tocsr(), low, high),
               integrality=whole, bounds=Bounds(0, 1), options={"mip_rel_gap": 0.0})
    if got.status != 0:
        raise RuntimeError(f"HiGHS: {got.message}")
    return {e for e in range(m) if got.x[e] > 0.5}


def optimum(n, edges, terms) -> Fraction:
    """The weight of a minimum Steiner tree of a connected simple network; `edges` is [(a, b, weight)]."""
    if len(terms) < 2 or not any(w for *_, w in edges):
        return Fraction(0)
    whole, unit = scaled([w for *_, w in edges])
    edges = [(a, b, w) for (a, b, _), w in zip(edges, whole)]
    least = sum(edges[e][2] for e in dreyfus_wagner(n, edges, terms))
    taken = integer_programme(n, edges, terms)
    other = sum(edges[e][2] for e in taken)
    if not joined(n, edges, taken, terms) or not 0 <= other - least <= ROOM * max(whole):
        raise RuntimeError(f"two methods, two least weights: {Fraction(least, unit)} and {Fraction(other, unit)}")
    return Fraction(least, unit)
