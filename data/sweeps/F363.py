# env: main
"""How often double_edge_swap loses edges on random graphs with self-loops."""
import random

import networkx as nx

rng = random.Random(363)
tried = lost = degrees = 0
while tried < 2000:
    n = rng.randint(4, 8)
    places = [(a, b) for a in range(n) for b in range(a + 1)]
    G = nx.empty_graph(n)
    G.add_edges_from(rng.sample(places, rng.randint(2, 10)))
    m, before = G.number_of_edges(), dict(G.degree())
    try:
        nx.double_edge_swap(G, nswap=10, max_tries=1000, seed=rng.randrange(10 ** 6))
    except nx.NetworkXException:             # too few edges, or no ten swaps
        continue
    tried += 1
    lost += G.number_of_edges() < m
    degrees += dict(G.degree()) != before
print(f"random graphs of 4 to 8 nodes with 2 to 10 edges, loops among them, after ten swaps: {tried}")
print(f"with fewer edges than before: {lost}, with other degrees: {degrees}")
