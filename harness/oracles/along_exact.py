"""Betweenness of every arc in exact numbers, by the whole arrays of between_exact.py, whose argument for exactness it shares."""
from __future__ import annotations

import math
from fractions import Fraction

import numpy as np

import unit
from between_exact import distances, ends, kept, least, numbers_of_paths, tight

MOST_ALONG = 25_000_000         # (pair, arc on a shortest path of it): 2 to 12 s, and 700 MB at most on networks of up to 1,000 nodes


def along(n: int, arcs):
    """{(a, b): the sum over the ordered pairs (s, t) of the share of their shortest paths that take one arc a -> b of the least length},
    a Fraction, for arcs (a, b, whole length); None where the numbers are too large (between_exact.py), whose argument holds here:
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
