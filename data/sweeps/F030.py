# env: main
"""How often group_betweenness_centrality is wrong when the labels of the nodes are not 0 to n - 1.

Every group of three of random graphs, against a count of the shortest paths."""
import random
from itertools import combinations

import networkx as nx


def definition(G, group):
    total = 0
    for s in G:
        for t in G:
            if s != t and not {s, t} & set(group) and nx.has_path(G, s, t):
                paths = list(nx.all_shortest_paths(G, s, t))
                total += sum(bool(set(p) & set(group)) for p in paths) / len(paths)
    return total if G.is_directed() else total / 2


for name, labels in (("whole numbers below 24", range(24)), ("0 to n - 1", None)):
    rng = random.Random(30)
    calls = wrong = 0
    for _ in range(1000):
        n = rng.randint(4, 6)
        nodes = rng.sample(labels, n) if labels else list(range(n))
        G = nx.DiGraph() if rng.random() < 0.5 else nx.Graph()
        G.add_nodes_from(nodes)
        G.add_edges_from((a, b) for a in nodes for b in nodes if a != b and rng.random() < 0.4)
        for group in combinations(nodes, 3):
            calls += 1
            wrong += abs(nx.group_betweenness_centrality(G, list(group), normalized=False) - definition(G, group)) > 1e-9
    print(f"nodes labelled by {name}: {calls} groups of three in 1,000 random graphs, {wrong} with a wrong value")
