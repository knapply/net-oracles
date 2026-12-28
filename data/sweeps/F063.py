# env: networkit
"""NetworKit's Katz centrality against x = alpha A' x + beta + alpha s, s the in-strengths, up to scaling to length 1."""
import random

import networkit as nk
import numpy as np

nk.setNumberOfThreads(1)
rng = random.Random(63)
graphs = off = katz = 0
while graphs < 400:
    n, directed = rng.randint(2, 30), rng.random() < 0.5
    g, a = nk.Graph(n, weighted=True, directed=directed), np.zeros((n, n))
    for u in range(n):
        for v in range(n):
            if (u != v if directed else u < v) and rng.random() < 3 / n:
                w = rng.randint(1, 4)
                g.addEdge(u, v, w)
                a[u, v] = w
                if not directed:
                    a[v, u] = w
    if not a.any():
        continue
    graphs += 1
    alpha, beta = 0.5 / max(a.sum(0).max(), a.sum(1).max()), rng.choice((0.1, 1.0, 3.0))
    x = np.array(nk.centrality.KatzCentrality(g, alpha, beta, 1e-11).run().scores())
    solve = lambda b: np.linalg.solve(np.eye(n) - alpha * a.T, b)
    rule, right = solve(beta + alpha * a.sum(0)), solve(np.full(n, beta))
    unit = lambda y: y / np.linalg.norm(y)
    off += np.abs(unit(x) - unit(rule)).max() > 1e-9
    katz += np.abs(unit(x) - unit(right)).max() > 1e-6
print(f"random weighted graphs of 2 to 30 nodes: {graphs}")
print(f"scores that differ from Katz's by more than 1e-6: {katz}")
print(f"scores that differ from the rule's by more than 1e-9: {off}")
