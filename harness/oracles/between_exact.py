"""Betweenness of every node, and of every arc (`along`), in exact numbers, by whole arrays where double precision holds each number exactly.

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

import math
from fractions import Fraction

import numpy as np

import unit

MOST_BETWEEN = 25_000_000       # (pair, node between them on a shortest path): 10 s, and four bytes for each until they are added up
MOST_ALONG = 25_000_000         # (pair, arc on a shortest path of it): 2 to 12 s, and 700 MB at most on networks of up to 1,000 nodes
KEPT = 3                        # results kept: the measure and its normalized form, or its centralization, ask for the same sums
_kept: list = []                # newest first: [(function, number of nodes, `least`, sums)]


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
    sums = kept(_sums, n, least(arcs))
    return None if sums is None else list(sums)


def kept(f, n: int, arcs: dict):
    """f(n, arcs), kept for the next questions about the same arcs."""
    for g, size, known, sums in _kept:
        if g is f and size == n and known == arcs:
            return sums
    sums = f(n, arcs)
    if sums is not None:
        _kept.insert(0, (f, n, arcs, sums))
        del _kept[KEPT:]
    return sums


def tight(d, s, a, b, length):
    """The places of the arcs a -> b that end a shortest path from s, in the order of the distance of their tails."""
    with np.errstate(invalid="ignore"):
        on = np.flatnonzero((d[s][a] + length == d[s][b]) & np.isfinite(d[s][a]))
    return on[np.argsort(d[s][a[on]], kind="stable")]


def ends(arcs: dict):
    a, b = np.array(list(arcs), dtype=int).reshape(-1, 2).T
    return a, b, np.array([x for x, _k in arcs.values()], dtype=float)


def numbers_of_paths(n: int, arcs: dict, d):
    """sigma, the matrix of the numbers of shortest paths, or None where a sum of them may pass 2^63."""
    a, b, length = ends(arcs)
    copies = [k for _x, k in arcs.values()]
    sigma = []
    for s in range(n):
        on = tight(d, s, a, b, length)
        count = [0] * n
        count[s] = 1
        for u, v, i in zip(a[on].tolist(), b[on].tolist(), on.tolist()):
            count[v] += count[u] * copies[i]
        sigma.append(count)
    if max(map(max, sigma), default=0) * n * n >= 2 ** 63:
        return None
    return np.array(sigma, dtype=np.int64).reshape(n, n)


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
    paths = numbers_of_paths(n, arcs, d)
    if paths is None:
        return None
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


def along(n: int, arcs):
    """{(a, b): the sum over the ordered pairs (s, t) of the share of their shortest paths that take one arc a -> b of the least length},
    a Fraction, for arcs (a, b, whole length); None where the numbers are too large (module docstring), of which the same holds here:
    sigma(s, a) sigma(b, t) paths of the sigma(s, t) take the arc. Declines beyond MOST_ALONG, before a path is counted. The sums for
    each sigma(s, t) are brought to the least common multiple of all of these, in Python's whole numbers."""
    sums = kept(_along, n, least(arcs))
    return None if sums is None else dict(sums)


def _along(n: int, arcs: dict):
    d = distances(n, arcs)
    if d is None:
        return None
    if not arcs:
        return {}
    a, b, length = ends(arcs)
    past, last, seen = [], [], 0            # by source s: v n + t for each node t and v on the way to it, t itself too; the arcs into each v
    for s in range(n):
        with np.errstate(invalid="ignore"):
            on = d[s][:, None] + d == d[s]
        on &= np.isfinite(d[s])
        on[s] = False
        past.append(np.flatnonzero(on).astype(np.int32))
        into = tight(d, s, a, b, length)
        last.append(into[np.argsort(b[into], kind="stable")].astype(np.int32))
        seen += int(on.sum(axis=1) @ np.bincount(b[into], minlength=n))
        if n > 200:
            unit.within(seen, MOST_ALONG, "arcs on the shortest paths of the pairs")
    paths = numbers_of_paths(n, arcs, d)
    if paths is None:
        return None
    known = np.unique(paths)
    known = known[known > 0]
    keys, sums, waiting = [np.zeros(0, dtype=np.int64)], [np.zeros(0, dtype=np.int64)], 0

    def added():
        key, x = np.concatenate(keys), np.concatenate(sums)
        order = np.argsort(key, kind="stable")
        key = key[order]
        first = np.flatnonzero(np.r_[len(key) > 0, key[1:] != key[:-1]])
        return [key[first]], [np.add.reduceat(x[order], first) if len(first) else x]

    for s in range(n):
        v, t = np.divmod(past[s], n)
        into = last[s]
        many = np.bincount(b[into], minlength=n)            # the arcs into v, in one run from start[v] of `into`
        start = np.cumsum(many) - many
        times = many[v]
        row = np.repeat(np.arange(len(v)), times)
        arc = into[start[v[row]] + np.arange(len(row)) - np.repeat(np.cumsum(times) - times, times)].astype(np.int64)
        keys.append(arc * len(known) + np.searchsorted(known, paths[s][t])[row])
        sums.append(paths[s][a[arc]] * paths[v, t][row])
        waiting += len(row)
        if waiting > 4_000_000:
            keys, sums = added()
            waiting = 0
    (key,), (x,) = added()
    whole = math.lcm(*known.tolist())
    parts = [whole // k for k in known.tolist()]
    out = [0] * len(arcs)
    for i, k, y in zip((key // len(known)).tolist(), (key % len(known)).tolist(), x.tolist()):
        out[i] += y * parts[k]
    return {pair: Fraction(y, whole) for pair, y in zip(arcs, out)}
