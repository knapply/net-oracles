# env: main
"""For how many seeds leiden_communities returns two communities whose merge gains, on the graph of the finding and at random."""
import random
from itertools import combinations

import networkx as nx


def joinable(G, parts, gamma):
    return any(nx.cut_size(G, a, b) - gamma * len(a) * len(b) > 1e-9 for a, b in combinations(parts, 2))


G = nx.empty_graph(5)
G.add_edges_from([(0, 4), (1, 4), (2, 3), (2, 4), (3, 4)])
calls = [nx.community.leiden_communities(G, metric="cpm", resolution=0.25, seed=s) for s in range(200)]
print(f"the five-node graph, seeds 0 to 199, resolution 0.25: {sum(joinable(G, p, 0.25) for p in calls)} of 200 seeds leave two that should be one")
rng = random.Random(251)
graphs = some = 0
while graphs < 300:
    n = rng.randint(4, 10)
    G = nx.gnp_random_graph(n, 0.4, seed=rng.randrange(10 ** 6))
    if not nx.is_connected(G):
        continue
    graphs += 1
    some += any(joinable(G, nx.community.leiden_communities(G, metric="cpm", resolution=0.25, seed=s), 0.25) for s in range(10))
print(f"connected random graphs of 4 to 10 nodes: {graphs}, of them with such a result for a seed from 0 to 9: {some}")
