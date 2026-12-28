# env: main
"""average_neighbor_degree with weight on multigraphs, against the rule of the finding: every weight read as 1 above, not below."""
import random

import networkx as nx

rng = random.Random(131)
graphs = off = wrong = 0
while graphs < 1000:
    n = rng.randint(2, 8)
    G = nx.MultiGraph()
    G.add_nodes_from(range(n))
    G.add_weighted_edges_from((a, b, rng.randint(1, 5)) for a in range(n) for b in range(a) for _ in range(rng.choice((0, 0, 1, 1, 2, 3))))
    if G.number_of_edges() == 0:
        continue
    graphs += 1
    got = nx.average_neighbor_degree(G, weight="weight")
    strength = dict(G.degree(weight="weight"))
    rule = {v: sum(G.degree(u) for u in G[v]) / strength[v] if strength[v] else 0 for v in G}
    right = {v: sum(d["weight"] * G.degree(u) for u in G[v] for d in G[v][u].values()) / strength[v] if strength[v] else 0 for v in G}
    off += any(abs(got[v] - rule[v]) > 1e-9 for v in G)
    wrong += any(abs(got[v] - right[v]) > 1e-9 for v in G)
print(f"random multigraphs of 2 to 8 nodes with weights 1 to 5: {graphs}")
print(f"some value other than the definition's: {wrong}")
print(f"some value other than the rule's: {off}")
