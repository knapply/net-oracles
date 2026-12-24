"""The reference that the betweenness of every subject is held to: what a run over the shared sources must
give, from the graph file and PATH.sources alone, with no tool in between. bench/rounds.py puts it in the
cell record (`reference`), bench/verdict.py compares the digest with it.

Betweenness from a set of sources S, each ordered pair once:

    B(v) = sum over s in S and t, both different from v, of the share of the shortest s-t paths through v.

Every shortest s-t path has d(s, t) - 1 inner nodes, so the shares of one pair add up to d(s, t) - 1 and

    pair_sum = sum over v of B(v) = sum over s in S and reachable t != s of (d(s, t) - 1),

a whole number that takes a breadth-first search and nothing else. It shows that all the searches were done,
from sources that give this sum. It does not see a value booked on the wrong node, so two more numbers go
with it, from Brandes' accumulation (written here on arrays, level by level):

    id_sum      the sum over v of v * B(v): moves when any amount moves from one node to another
    at_sources  B at the shared sources themselves, one value each, in the order of PATH.sources

Rounding. Every number is a sum of products and quotients of numbers that are never negative, so nothing
cancels and each rounding adds at most 2^-53 of relative error. The path counts of a node take at most one
addition per arc; in the product of quotients along a path the counts of the inner nodes cancel, computed as
they are, so only those at the two ends stay; the accumulation takes at most one addition per arc and three
operations per level (no more levels than nodes); the last sum takes one addition per node; and the sources,
the product with the id and the undone normalization take a few more. That is fewer than 4 (n + arcs + 16)
roundings on each side: `rtol` is 8 (n + arcs + 16) 2^-53, from 1e-12 on the smallest graphs to 7e-9 on
kron18. It holds for a tool that computes in double precision. One in single precision misses it, and is not
the same work.
"""
from __future__ import annotations

import numpy as np

def rounding(n, arcs):
    return 8 * (n + arcs + 16) * 2.0 ** -53


def digest(values, sources):
    """The three numbers of a betweenness vector, node v at values[v], each ordered pair counted once and
    not normalized: nothing is rounded here, the comparison knows the rounding of the sums."""
    x = np.asarray(values, dtype=np.float64)
    return {"pair_sum": float(x.sum()), "id_sum": float((x * np.arange(len(x))).sum()),
            "at_sources": [float(x[s]) for s in sources]}


def _arcs(n, directed, edges):
    """(first, head): the out-arcs of node u are head[first[u]:first[u + 1]]."""
    e = np.asarray(edges, dtype=np.int64)
    if not directed:
        e = np.concatenate([e, e[:, ::-1]])
    e = e[np.argsort(e[:, 0], kind="stable")]
    return np.concatenate([[0], np.cumsum(np.bincount(e[:, 0], minlength=n))]), e[:, 1]


def accumulate(n, first, head, sources):
    """(B, pairs): Brandes' accumulation from `sources`, and the whole number the distances alone give."""
    total, pairs = np.zeros(n), 0
    for s in sources:
        dist = np.full(n, -1, dtype=np.int64)
        paths = np.zeros(n)
        dist[s], paths[s] = 0, 1.0
        front, d, levels = np.array([s]), 0, []
        while len(front):
            size = first[front + 1] - first[front]
            tail = np.repeat(front, size)
            to = head[np.repeat(first[front] - np.concatenate([[0], np.cumsum(size)[:-1]]), size) + np.arange(len(tail))]
            new = to[dist[to] < 0]
            dist[new] = d + 1
            on = dist[to] == d + 1
            tail, to = tail[on], to[on]
            np.add.at(paths, to, paths[tail])
            levels.append((tail, to))
            front, d = np.unique(new), d + 1
            pairs += len(front) * (d - 1)
        dep = np.zeros(n)
        for tail, to in reversed(levels):
            np.add.at(dep, tail, paths[tail] / paths[to] * (1 + dep[to]))
        dep[s] = 0
        total += dep
    return total, int(pairs)


def betweenness(n, directed, edges, sources):
    """The reference of one graph: the three numbers and `rtol`, or None when there is none (path counts beyond double
    precision's range, or an accumulation that misses the whole number)."""
    first, head = _arcs(n, directed, edges)
    with np.errstate(all="ignore"):
        values, pairs = accumulate(n, first, head, sources)
    rtol = rounding(n, len(head))
    got = digest(values, sources)
    if not abs(got["pair_sum"] - pairs) <= rtol * pairs:  # also when not a number
        return None
    return got | {"pair_sum": pairs, "rtol": rtol}
