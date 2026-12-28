# env: networkit
"""NetworKit's modularity on directed graphs, against its documented formula with the out-degrees as volumes."""
import random

import networkit as nk

nk.setNumberOfThreads(1)
rng = random.Random(233)
graphs = off = newman = 0
while graphs < 1000:
    n = rng.randint(2, 8)
    arcs = [(a, b, rng.randint(1, 5)) for a in range(n) for b in range(n) if a != b and rng.random() < 0.4]
    if not arcs:
        continue
    graphs += 1
    g = nk.Graph(n, weighted=True, directed=True)
    for e in arcs:
        g.addEdge(*e)
    group = [rng.randrange(n) for _ in range(n)]
    p = nk.Partition(n)
    p.setUpperBound(n)
    for v in range(n):
        p[v] = group[v]
    m = sum(w for *_, w in arcs)
    inside = sum(w for a, b, w in arcs if group[a] == group[b]) / m
    out = [sum(w for a, _, w in arcs if group[a] == c) for c in range(n)]
    into = [sum(w for _, b, w in arcs if group[b] == c) for c in range(n)]
    got = nk.community.Modularity().getQuality(p, g)
    off += abs(got - (inside - sum(x * x for x in out) / (4 * m * m))) > 1e-12
    newman += abs(got - (inside - sum(x * y for x, y in zip(out, into)) / m ** 2)) > 1e-12
print(f"random weighted directed graphs of 2 to 8 nodes: {graphs}")
print(f"value other than the directed modularity: {newman}")
print(f"value other than the documented formula's with out-degrees: {off}")
