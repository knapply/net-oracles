# env: pyigraph
"""python-igraph's leading eigenvector communities against Newman's method, and against it with pairs left whole."""
import random
import warnings

import igraph
import numpy as np

warnings.simplefilter("ignore")


def newman(n, edges, pairs_whole):
    """Groups by repeated division; None where a sign or the leading eigenvector is not settled, so that any answer is right."""
    a = np.zeros((n, n))
    for u, v in edges:
        a[u, v] = a[v, u] = 1
    k = a.sum(1)
    B = a - np.outer(k, k) / k.sum()
    todo, done = [list(range(n))], []
    while todo:
        c = todo.pop()
        if len(c) == 1 or pairs_whole and len(c) == 2 and n > 2:
            done.append(c)
            continue
        b = B[np.ix_(c, c)]
        b -= np.diag(b.sum(1))
        value, vector = np.linalg.eigh(b)
        if abs(value[-1]) < 1e-9 or value[-1] < 0:
            done.append(c)
            continue
        x = vector[:, -1]
        if value[-1] - value[-2] < 1e-6 or np.abs(x).min() < 1e-6:
            return None
        side = np.sign(x)
        if side @ b @ side < 1e-9:              # the division would not raise the modularity
            done.append(c)
            continue
        todo += [[v for v, y in zip(c, x) if y > 0], [v for v, y in zip(c, x) if y < 0]]
    label = [0] * n
    for i, c in enumerate(done):
        for v in c:
            label[v] = i
    return label


def answer(g):
    """igraph's groups. Its solver starts at random and gives up in about one call of a hundred, on another graph in every run: it is asked again
    then, so that every run counts the same graphs."""
    for _ in range(100):
        try:
            return g.community_leading_eigenvector().membership
        except igraph.InternalError:
            pass
    raise RuntimeError("igraph gave up 100 times on one graph")


rng = random.Random(110)
graphs = method = rule = 0
while graphs < 3000:
    n = rng.randint(12, 20)
    edges = {(v, rng.randrange(v)) for v in range(1, n)}      # a tree and three more edges
    while len(edges) < n + 2:
        edges.add(tuple(sorted(rng.sample(range(n), 2), reverse=True)))
    edges = sorted(edges)
    g = igraph.Graph(n, edges)
    one, two = newman(n, edges, False), newman(n, edges, True)
    if one is None or two is None:
        continue
    got = g.modularity(answer(g))
    graphs += 1
    method += abs(got - g.modularity(one)) > 1e-9
    rule += abs(got - g.modularity(two)) > 1e-9
print(f"random trees of 12 to 20 nodes with three more edges, on which the method has one answer and igraph is asked until it gives one: {graphs}")
print(f"modularity other than the method's: {method}")
print(f"modularity other than the method's with every community of two nodes left whole: {rule}")
