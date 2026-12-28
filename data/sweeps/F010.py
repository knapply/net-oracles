# env: pyigraph
"""How often the walktrap of igraph makes a merge that is not the one of least delta sigma.

The merges of the first level on are replayed with the definition (four steps, each node
with a loop) in whole fractions; ties of exact values are no fault. Run through python-igraph."""
import random
from fractions import Fraction as F

import igraph


def walk(n, edges):
    a = [[int(i == j) for j in range(n)] for i in range(n)]
    for u, v in edges:
        a[u][v] = a[v][u] = 1
    d = [sum(r) for r in a]
    p = [[F(x, d[i]) for x in a[i]] for i in range(n)]
    for _ in range(2):
        p = [[sum(r[k] * p[k][j] for k in range(n) if r[k]) for j in range(n)] for r in p]
    return a, d, p


def delta(d, p, one, two):
    n = len(d)
    mean = lambda c, j: sum(p[i][j] for i in c) / len(c)
    return F(len(one) * len(two), len(one) + len(two)) / n * sum((mean(one, j) - mean(two, j)) ** 2 / d[j] for j in range(n))


def first_wrong(n, edges):
    """(whether some merge is not a least one, whether each pair passed over at the first such merge holds the newest group)."""
    a, d, p = walk(n, edges)
    groups, newest, known = {i: [i] for i in range(n)}, None, {}
    for step, (x, y) in enumerate(igraph.Graph(n, edges).community_walktrap(steps=4).merges):
        for i in groups:
            for j in groups:
                if i < j and (i, j) not in known and any(a[u][v] for u in groups[i] for v in groups[j]):
                    known[i, j] = delta(d, p, groups[i], groups[j])
        here = {k: v for k, v in known.items() if k[0] in groups and k[1] in groups}
        taken = here[min(x, y), max(x, y)]
        better = [k for k, v in here.items() if v < taken]
        if better:
            return True, all(newest in k for k in better)
        newest = n + step
        groups[newest] = groups.pop(x) + groups.pop(y)
    return False, True


rng = random.Random(10)
graphs = wrong = newest = 0
while graphs < 1000:
    n = rng.randint(6, 12)
    edges = [(u, v) for u in range(n) for v in range(u) if rng.random() < 3 / n]
    if not igraph.Graph(n, edges).is_connected():
        continue
    graphs += 1
    bad, new = first_wrong(n, edges)
    wrong += bad
    newest += bad and new
print(f"connected random graphs of 6 to 12 nodes: {graphs}")
print(f"with a merge that is not of least delta sigma: {wrong}")
print(f"where every better pair holds the group made just before: {newest}")
