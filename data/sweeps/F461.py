# env: main
"""How often connected_double_edge_swap loses edges, or stops with an error, on connected graphs with self-loops."""
import random

import networkx as nx

rng = random.Random(461)
for name in ("random connected graphs of 4 to 12 nodes, a loop at half of the nodes", "random trees of 4 to 13 nodes, a loop at most nodes"):
    tree = "tree" in name
    graphs = lost = stopped = 0
    while graphs < 3000:
        n = rng.randint(4, 13 if tree else 12)
        G = nx.empty_graph(n)
        G.add_edges_from((v, rng.randrange(v)) for v in range(1, n))
        if not tree:
            G.add_edges_from((a, b) for a in range(n) for b in range(a) if rng.random() < 1 / n)
        G.add_edges_from((v, v) for v in range(n) if rng.random() < (0.8 if tree else 0.5))
        graphs += 1
        m = G.number_of_edges()
        try:
            nx.connected_double_edge_swap(G, nswap=20, seed=rng.randrange(10 ** 6))
            lost += G.number_of_edges() < m
        except nx.NetworkXError as e:
            stopped += "not in the graph" in str(e)
    print(f"{name}: {graphs}; an edge or more lost in 20 swaps: {lost}; stopped, an edge is not in the graph: {stopped}")
