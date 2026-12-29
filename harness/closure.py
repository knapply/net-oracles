"""The transitive closure of a network (Warshall 1962), shared by the definition oracles.

The rows of the boolean matrix are whole numbers, bit j of row i saying that a walk leads from i to j, so that "row i or
row k" of the recurrence is one operation on n bits. It is the recurrence on n x n cells and nothing else; on 3,000
nodes it takes two seconds, cell by cell the better part of an hour."""

from __future__ import annotations


def closure(n: int, arcs) -> list[int]:
    """Row i: the nodes that a walk along `arcs` [(a, b)] leads to from i, i itself among them, as the bits of a number."""
    reach = [1 << i for i in range(n)]
    for a, b in arcs:
        reach[a] |= 1 << b
    for k in range(n):
        bit, through = 1 << k, reach[k]
        for i in range(n):
            if reach[i] & bit:
                reach[i] |= through
    return reach


def mutual(n: int, arcs) -> list[int]:
    """Row i: the nodes that i reaches and that reach i, i itself among them."""
    arcs = list(arcs)
    return [out & into for out, into in zip(closure(n, arcs), closure(n, [(b, a) for a, b in arcs]))]
