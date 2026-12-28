# env: pyigraph
"""What a self-loop and a parallel edge count for in igraph's walktrap: its merges against the least delta sigma, in whole fractions.

Four steps, each node with one loop that the method adds. Run through python-igraph."""
from fractions import Fraction as F
from itertools import product

import igraph


def least(n, edges, loop):
    """(whether every merge is one of least delta sigma, whether at the first that is not each better pair holds the newest group)."""
    a = [[int(i == j) for j in range(n)] for i in range(n)]
    for u, v in edges:
        a[u][v] += loop if u == v else 1
        a[v][u] += u != v
    d = [sum(r) for r in a]
    p = [[F(x, d[i]) for x in a[i]] for i in range(n)]
    for _ in range(2):
        p = [[sum(r[k] * p[k][j] for k in range(n)) for j in range(n)] for r in p]
    mean = lambda c, j: sum(p[i][j] for i in c) / len(c)
    delta = lambda c, e: F(len(c) * len(e), len(c) + len(e)) * sum((mean(c, j) - mean(e, j)) ** 2 / d[j] for j in range(n))
    groups, newest = {i: [i] for i in range(n)}, None
    for step, (x, y) in enumerate(igraph.Graph(n, edges).community_walktrap(steps=4).merges):
        here = {(i, j): delta(groups[i], groups[j]) for i in groups for j in groups
                if i < j and any(a[u][v] for u in groups[i] for v in groups[j])}
        better = [k for k, v in here.items() if v < here[min(x, y), max(x, y)]]
        if better:
            return False, all(newest in k for k in better)
        newest = n + step
        groups[newest] = groups.pop(x) + groups.pop(y)
    return True, True


def networks(times, loops):
    for n in range(2, 5):
        pairs = [(a, b) for a in range(n) for b in range(a)]
        for held in product(range(times + 1), repeat=len(pairs)):
            for own in product(range(loops + 1), repeat=n):
                edges = [p for p, k in zip(pairs, held) for _ in range(k)] + [(v, v) for v in range(n) for _ in range(own[v])]
                if any(held):
                    yield n, edges


some = [x for x in networks(1, 1) if any(a == b for a, b in x[1])]
print(f"networks of two to four nodes with an edge and a loop, at most one at a node: {len(some)}")
for loop in (2, 1):
    print(f"some merge not of least delta sigma where a loop counts as {loop}:", sum(not least(n, e, loop)[0] for n, e in some))
some = list(networks(3, 0))
bad = [least(n, e, 1)[1] for n, e in some if not least(n, e, 1)[0]]
print(f"networks of two to four nodes with up to three edges a pair and no loop: {len(some)}")
print(f"some merge not of least delta sigma where parallel edges add up: {len(bad)}, with the newest group in every better pair: {sum(bad)}")
