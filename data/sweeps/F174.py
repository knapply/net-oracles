# env: networkit
"""NetworKit's modularity on graphs with self-loops, against the volumes of the finding."""
import random

import networkit as nk

nk.setNumberOfThreads(1)
rng = random.Random(174)
graphs = off = wrong = 0
while graphs < 1000:
    n = rng.randint(1, 7)
    edges = [(a, b, rng.randint(1, 4)) for a in range(n) for b in range(a) if rng.random() < 0.4]
    edges += [(v, v, rng.randint(1, 4)) for v in range(n) for _ in range(rng.choice((0, 0, 1, 2, 3)))]
    if not edges:
        continue
    graphs += 1
    g = nk.Graph(n, weighted=True)
    for e in edges:
        g.addEdge(*e)
    group = [rng.randrange(n) for _ in range(n)]
    p = nk.Partition(n)
    p.setUpperBound(n)
    for v in range(n):
        p[v] = group[v]
    m = sum(w for *_, w in edges)
    inside = sum(w for a, b, w in edges if group[a] == group[b])
    degree = [sum(w * ((a == v) + (b == v)) for a, b, w in edges) for v in range(n)]
    first = [next((w for a, b, w in edges if a == b == v), 0) for v in range(n)]
    volume = [sum(w for a, b, w in edges if v in (a, b)) + first[v] for v in range(n)]
    value = lambda vol: inside / m - sum(sum(vol[v] for v in range(n) if group[v] == c) ** 2 for c in range(n)) / (2 * m) ** 2
    got = nk.community.Modularity().getQuality(p, g)
    off += abs(got - value(volume)) > 1e-12
    wrong += abs(got - value(degree)) > 1e-12
print(f"random weighted graphs of 1 to 7 nodes, up to three loops at a node: {graphs}")
print(f"value other than Newman's modularity: {wrong}")
print(f"value other than the rule's: {off}")
