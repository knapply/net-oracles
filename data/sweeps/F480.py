# env: pyigraph
"""How often community_fastgreedy makes a merger that is not the one of the largest gain, in whole numbers."""
import random

import igraph


def wrong(n, edges):
    """The mergers that are not of the largest gain. The gain times (2 m)^2 / 2 is 2 m e - k k', e the edges between the two."""
    m, e, k = len(edges), {}, {v: 0 for v in range(n)}
    for a, b in edges:
        e[frozenset((a, b))] = 1
        k[a] += 1
        k[b] += 1
    bad = 0
    for step, (x, y) in enumerate(igraph.Graph(n, edges).community_fastgreedy().merges):
        gain = {p: 2 * m * c - k[min(p)] * k[max(p)] for p, c in e.items()}
        if frozenset((x, y)) in gain:            # else no edge is left between two groups
            bad += gain[frozenset((x, y))] < max(gain.values())
        new = n + step
        k[new] = k.pop(x) + k.pop(y)
        for p in [p for p in e if p & {x, y}]:
            c = e.pop(p)
            if p != {x, y}:
                q = frozenset(p - {x, y} | {new})
                e[q] = e.get(q, 0) + c
    return bad


for n, m, graphs in ((10, 14, 20000), (70, 150, 300)):
    rng = random.Random(480)
    pairs = [(a, b) for a in range(n) for b in range(a)]
    found = [wrong(n, rng.sample(pairs, m)) for _ in range(graphs)]
    print(f"{graphs} random graphs of {n} nodes and {m} edges: such a merger on {sum(x > 0 for x in found)}, {sum(found)} in all")
