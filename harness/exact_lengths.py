"""Exact shortest distances, shared by the definition oracles.

Lengths are taken as whole numbers of one unit, their common denominator: sums and comparisons of paths come out as
they do in fractions, and take a small part of the time. The last results are kept, since a dozen entries and
readings ask for the distances of one network, under other names and with other loops and parallel edges."""

from __future__ import annotations

import math
from fractions import Fraction

MOST_BITS = 4096      # a common denominator longer than this (reciprocals of many weights) would cost more than it saves
KEPT = 6              # results kept
_kept: list = []      # newest first: [(number of nodes, {(a, b): least length}, scale, whole distances, distances)]


def scale_of(lengths, most: int = MOST_BITS) -> int:
    """The least number that makes every length whole, or 1 where it is longer than `most` bits."""
    scale = 1
    for d in {Fraction(x).denominator for x in lengths}:
        scale = math.lcm(scale, d)
        if scale.bit_length() > most:
            return 1
    return scale


def whole(length, scale: int):
    """The length times the scale: an int where it is whole, else a Fraction."""
    x = length * scale
    return int(x) if x.denominator == 1 else x


def _solved(n, arcs):
    least: dict = {}
    for a, b, length in arcs:
        if a != b and ((a, b) not in least or length < least[a, b]):
            least[a, b] = length
    for kept in _kept:
        if kept[0] == n and kept[1] == least:       # the answer depends on nothing else
            return kept
    scale = scale_of(least.values())
    d: list = [[None] * n for _ in range(n)]
    for v in range(n):
        d[v][v] = 0
    for (a, b), length in least.items():
        d[a][b] = whole(length, scale)
    for k in range(n):
        dk = d[k]
        ends = [j for j in range(n) if dk[j] is not None]
        for i in range(n):
            di = d[i]
            dik = di[k]
            if dik is None:
                continue
            for j in ends:
                alt = dik + dk[j]
                if di[j] is None or alt < di[j]:
                    di[j] = alt
    known: dict = {}
    fractions = [tuple(None if x is None else known.setdefault(x, Fraction(x) / scale) for x in row) for row in d]
    _kept.insert(0, (n, least, scale, [tuple(row) for row in d], fractions))
    del _kept[KEPT:]
    return _kept[0]


def distances(n, arcs):
    """The least length of a walk from each node to each other one along `arcs` [(a, b, length)], None where there is
    none (Floyd-Warshall). A node on a cycle of negative length comes out at a negative distance from itself. The rows
    are tuples: a result is shared by those who ask for it."""
    return _solved(n, arcs)[4]


def whole_distances(n, arcs):
    """(scale, `distances` times the scale). A length of `arcs` to compare with them is whole(length, scale)."""
    return _solved(n, arcs)[2:4]
