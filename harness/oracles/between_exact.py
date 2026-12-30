"""Betweenness of every node in exact numbers, by whole arrays where double precision holds each number exactly.

For every ordered pair (s, t) the share of its shortest paths that go through each other node is added up. Lengths are whole numbers
above 0 (of one unit, exact_lengths), parallel arcs are paths of their own. Exact, because no step rounds:

* a distance is a sum of at most n - 1 lengths, below 2^53 where (n - 1) times the largest length is, and doubles add and compare whole
  numbers below 2^53 exactly: SciPy's search of Dijkstra's kind then gives the distances themselves, and the tests
  d(s, u) + l(u, v) = d(s, v) and d(s, v) + d(v, t) = d(s, t) are those of the whole numbers;
* the numbers of paths are counted in Python's whole numbers along the arcs that pass the first test, in the order of the distance;
* a node v between s and t holds p = sigma(s, v) sigma(v, t) of the sigma(s, t) paths, so p is no more than sigma(s, t), and
  the sum of p over all pairs no more than n^2 times the largest sigma: where that is below 2^63 they are added in 64-bit whole numbers;
* the p of one node are added up apart for each sigma(s, t), and only those sums are divided and added, as fractions.

Where a length or a number of paths is too large for this, `through` says so by None, and the caller goes the long way."""
from __future__ import annotations

from fractions import Fraction

import numpy as np

import unit

MOST_BETWEEN = 25_000_000       # (pair, node between them on a shortest path): 10 s, and four bytes for each until they are added up
KEPT = 3                        # results kept: the measure and its normalized form, or its centralization, ask for the same sums
_kept: list = []                # newest first: [(number of nodes, `least`, sums)]


def distances(n: int, arcs: dict):
    """The matrix of distances for {(a, b): (length, copies)}, a != b, as doubles that hold whole numbers; infinite without a path. None
    where a sum of lengths may pass 2^53."""
    from scipy.sparse import csr_matrix
    from scipy.sparse.csgraph import dijkstra
    lengths = [x for x, _k in arcs.values()]
    if any(not isinstance(x, int) or x <= 0 for x in lengths) or max(lengths, default=0) * n >= 2 ** 53:
        return None
    if not arcs:
        return np.where(np.eye(n, dtype=bool), 0.0, np.inf)
    a, b = np.array(list(arcs)).T
    return dijkstra(csr_matrix((np.array(lengths, dtype=float), (a, b)), shape=(n, n)))


def least(arcs) -> dict:
    """{(a, b): (the least length from a to b, how many arcs have it)} for arcs (a, b, length); a loop is on no shortest path."""
    out: dict = {}
    for a, b, length in arcs:
        if a != b:
            old = out.get((a, b))
            if old is None or length < old[0]:
                out[a, b] = length, 1
            elif length == old[0]:
                out[a, b] = length, old[1] + 1
    return out


def through(n: int, arcs):
    """[the sum over the ordered pairs of other nodes of the share of their shortest paths through v, a Fraction] for arcs (a, b, whole
    length); None where the numbers are too large (module docstring). Declines beyond MOST_BETWEEN, before a path is counted."""
    arcs = least(arcs)
    for size, known, sums in _kept:
        if size == n and known == arcs:
            return list(sums)
    sums = _sums(n, arcs)
    if sums is not None:
        _kept.insert(0, (n, arcs, tuple(sums)))
        del _kept[KEPT:]
    return sums


def _sums(n: int, arcs: dict):
    d = distances(n, arcs)
    if d is None:
        return None
    reached = np.isfinite(d)

    between, seen = [], 0           # by source s: v n + t for each node t and v between s and t
    for s in range(n):
        with np.errstate(invalid="ignore"):
            on = d[s][:, None] + d == d[s]
        on &= reached[s]
        on[s] = False
        np.fill_diagonal(on, False)
        between.append(np.flatnonzero(on).astype(np.int32))
        seen += len(between[-1])
        if n > 200:
            unit.within(seen, MOST_BETWEEN, "nodes between the pairs on their shortest paths")
    a, b = np.array(list(arcs), dtype=int).reshape(-1, 2).T
    length = np.array([x for x, _k in arcs.values()], dtype=float)
    copies = [k for _x, k in arcs.values()]
    sigma = []
    for s in range(n):
        with np.errstate(invalid="ignore"):
            tight = np.flatnonzero((d[s][a] + length == d[s][b]) & reached[s][a])
        tight = tight[np.argsort(d[s][a[tight]], kind="stable")]
        count = [0] * n
        count[s] = 1
        for u, v, i in zip(a[tight].tolist(), b[tight].tolist(), tight.tolist()):
            count[v] += count[u] * copies[i]
        sigma.append(count)
    if max(map(max, sigma), default=0) * n * n >= 2 ** 63:
        return None
    paths = np.array(sigma, dtype=np.int64).reshape(n, n)
    sums: list = [{} for _ in range(n)]              # by node: {sigma(s, t): the paths through the node of the pairs with so many}
    for s in range(n):
        v, t = np.divmod(between[s], n)
        if not len(v):
            continue
        known, which = np.unique(paths[s][t], return_inverse=True)
        key = v.astype(np.int64) * len(known) + which
        order = np.argsort(key, kind="stable")
        key = key[order]
        first = np.flatnonzero(np.r_[True, key[1:] != key[:-1]])
        total = np.add.reduceat((paths[s][v] * paths[v, t])[order], first)
        for k, x in zip(key[first].tolist(), total.tolist()):
            here, count = sums[k // len(known)], int(known[k % len(known)])
            here[count] = here.get(count, 0) + x
    return [sum((Fraction(x, count) for count, x in here.items()), Fraction(0)) for here in sums]
