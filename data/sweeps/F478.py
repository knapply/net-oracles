# env: main
"""dispersion of NetworkX under another numbering of the nodes, and against its definition on undirected graphs."""
import random
from itertools import combinations

import networkx as nx


def definition(G, u, v):
    """The pairs of common neighbours that are not joined and share no neighbour but u and v (Backstrom and Kleinberg)."""
    return sum(not G.has_edge(s, t) and not set(G[s]) & set(G[t]) & set(G[u]) - {u, v} for s, t in combinations(set(G[u]) & set(G[v]), 2))


rng = random.Random(478)
changed = 0
for _ in range(1000):
    n = rng.randint(5, 10)
    G = nx.gnp_random_graph(n, 0.5, seed=rng.randrange(10 ** 6), directed=True)
    to = rng.sample(range(n), n)
    H = nx.relabel_nodes(G, dict(enumerate(to)))
    changed += any(nx.dispersion(G, a, b, normalized=False) != nx.dispersion(H, to[a], to[b], normalized=False) for a, b in G.edges())
print(f"1000 random directed graphs of 5 to 10 nodes: some value changed under one renaming on {changed}")
off = 0
for _ in range(1000):
    G = nx.gnp_random_graph(rng.randint(5, 10), 0.5, seed=rng.randrange(10 ** 6))
    off += any(nx.dispersion(G, a, b, normalized=False) != definition(G, a, b) for a, b in G.edges())
print(f"1000 random undirected graphs of 5 to 10 nodes without self-loops: some value other than the definition's on {off}")
