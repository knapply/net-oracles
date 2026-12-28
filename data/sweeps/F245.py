# env: graphblas
"""On which directed graphs weighted clustering of graphblas-algorithms raises: those without an arc between two nodes."""
import random

import networkx as nx

rng = random.Random(245)
count = {True: [0, 0], False: [0, 0]}
for _ in range(1000):
    n = rng.randint(2, 7)
    G = nx.DiGraph()
    G.add_nodes_from(range(n))
    G.add_weighted_edges_from((a, b, float(rng.randint(1, 4))) for a in range(n) for b in range(n) if rng.random() < 0.8 / n)
    if not G.number_of_edges():
        continue
    row = count[all(a == b for a, b in G.edges())]
    row[0] += 1
    try:
        dict(nx.clustering(G, weight="weight", backend="graphblas"))
    except Exception as e:
        row[1] += type(e).__name__ == "EmptyObject"
for alone, (graphs, failed) in sorted(count.items(), reverse=True):
    print(f"random weighted digraphs of 2 to 7 nodes {'whose arcs are loops alone' if alone else 'with an arc between two nodes'}: {graphs}, EmptyObject on {failed}")
