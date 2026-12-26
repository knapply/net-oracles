"""The shortest two-level codelength of a network: the least value of the map equation (Rosvall and Bergstrom
2008, `rosvall2008maps`) over every partition of at most MAX_NODES nodes, each of them listed. Used by
partitions_exact.py; written apart from map_equation.py, which scores one given partition in floating point.

The flow is exact. Undirected: a link carries its share of twice the whole weight each way, a node its strength over
that total, no teleportation. Directed: the stationary flow of the walk that teleports to a node drawn evenly with
probability 3/20 at every step (always, from a node without outgoing weight), solved in fractions; a step to a
node of another module leaves the module, and so does a teleport there. In bits, with q the exit flow of a module and p its visits:

    L = f(sum q) - 2 sum f(q) - sum over the nodes f(p) + sum over the modules f(q + p),   f(x) = x log2 x

Every x is a fraction rounded once; each term is then off by less than 4e-16, and there are at most 41 of them: the
codelength written is within 1e-13 bits of the exact one, and so is the least of them.
"""

from __future__ import annotations

import math
from fractions import Fraction

MAX_NODES = 10
TELEPORT = Fraction(3, 20)


def flow(n, links, directed):
    """(visits, flow by link [a][b], teleport flow out of each node) in fractions, or None without a walk."""
    out = [sum((w for a, _, w in links if a == v), Fraction(0)) for v in range(n)]
    if not directed:
        into = [sum((w for _, b, w in links if b == v), Fraction(0)) for v in range(n)]
        total = sum(out) + sum(into)
        if total == 0:
            return None
        move = [[Fraction(0)] * n for _ in range(n)]
        for a, b, w in links:
            move[a][b] += w / total
            move[b][a] += w / total
        return [(x + y) / total for x, y in zip(out, into)], move, [Fraction(0)] * n
    jump = [TELEPORT if x else Fraction(1) for x in out]
    step = [[Fraction(0)] * n for _ in range(n)]
    for a, b, w in links:
        if out[a]:
            step[a][b] += (1 - TELEPORT) * w / out[a]
    # p (step + jump / n) = p, sum p = 1, by elimination
    rows = [[step[a][b] + jump[a] / n - (a == b) for a in range(n)] + [Fraction(0)] for b in range(n - 1)]
    rows.append([Fraction(1)] * (n + 1))
    for c in range(n):
        i = next(i for i in range(c, n) if rows[i][c])
        rows[c], rows[i] = rows[i], rows[c]
        rows[c] = [x / rows[c][c] for x in rows[c]]
        for i in range(n):
            if i != c and rows[i][c]:
                rows[i] = [x - rows[i][c] * y for x, y in zip(rows[i], rows[c])]
    p = [r[n] for r in rows]
    return p, [[p[a] * step[a][b] for b in range(n)] for a in range(n)], [p[a] * jump[a] for a in range(n)]


def shortest(n, links, directed):
    """(the least codelength in bits, how many partitions were listed), or None where there is no walk or more than
    MAX_NODES nodes. `links` is [(a, b, weight as a Fraction)], parallel links each their own."""
    if not 0 < n <= MAX_NODES or any(w < 0 for *_, w in links):
        return None
    walk = flow(n, links, directed)
    if walk is None:
        return None
    p, move, jump = walk
    unit = math.lcm(*(x.denominator for x in (*p, *jump, *(y for r in move for y in r)))) * n
    whole = lambda x: int(x * unit)  # noqa: E731
    p, jump, move = [whole(x) for x in p], [whole(x) for x in jump], [[whole(x) for x in r] for r in move]

    def f(k):
        x = k / unit            # two whole numbers: rounded once
        return x * math.log2(x) if k else 0.0
    # what a module adds hangs on its nodes alone: worked out once for each set of nodes
    leaves, adds = [0] * (1 << n), [0.0] * (1 << n)
    for m in range(1, 1 << n):
        inside = [v for v in range(n) if m >> v & 1]
        far = n - len(inside)
        q = sum(move[a][b] for a in inside for b in range(n) if not m >> b & 1) + sum(jump[a] for a in inside) * far // n
        leaves[m] = q
        adds[m] = math.fsum((f(q + sum(p[v] for v in inside)), -2 * f(q)))
    nodes = -math.fsum(f(k) for k in p)
    best, listed = math.inf, 0

    def place(v, modules):
        nonlocal best, listed
        if v == n:
            listed += 1
            best = min(best, math.fsum((f(sum(leaves[m] for m in modules)), nodes, *(adds[m] for m in modules))))
            return
        for i in range(len(modules)):
            modules[i] |= 1 << v
            place(v + 1, modules)
            modules[i] ^= 1 << v
        modules.append(1 << v)
        place(v + 1, modules)
        modules.pop()
    place(0, [])
    return best, listed
