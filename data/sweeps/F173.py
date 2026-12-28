# env: graphblas
"""On which networks PageRank of graphblas-algorithms does not converge: those with a node whose links out all weigh 0."""
import random

import networkx as nx

rng = random.Random(173)
count = {True: [0, 0], False: [0, 0]}
for _ in range(200):
    n, directed = rng.randint(2, 8), rng.random() < 0.5
    G = nx.DiGraph() if directed else nx.Graph()
    G.add_nodes_from(range(n))
    G.add_weighted_edges_from((a, b, float(rng.choice((0, 1, 2)))) for a in range(n) for b in range(n)
                              if (a != b if directed else a < b) and rng.random() < 2 / n)
    if not G.number_of_edges():
        continue
    row = count[any(G[v] and not any(d["weight"] for d in G[v].values()) for v in G)]
    row[0] += 1
    try:
        nx.pagerank(G, backend="graphblas", max_iter=300)
    except nx.PowerIterationFailedConvergence:
        row[1] += 1
for has, (graphs, failed) in sorted(count.items(), reverse=True):
    print(f"random networks of 2 to 8 nodes {'with' if has else 'without'} a node whose links out all weigh 0: {graphs}, PowerIterationFailedConvergence on {failed}")
