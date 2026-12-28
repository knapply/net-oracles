# env: main
"""naive_greedy_modularity_communities as it is and with its modularity added up in whole fractions: merges that gain nothing."""
import random
from fractions import Fraction

import networkx as nx
from networkx.algorithms.community import modularity_max


def exact(G, communities, weight=None, resolution=1):
    m = G.number_of_edges()
    return sum(Fraction(G.subgraph(c).number_of_edges(), m) - Fraction(sum(d for _, d in G.degree(c)), 2 * m) ** 2 for c in communities)


rng = random.Random(391)
floats = modularity_max.modularity
graphs = fewer = lower = 0
while graphs < 1000:
    n = rng.randint(5, 9)
    G = nx.gnp_random_graph(n, 0.35, seed=rng.randrange(10 ** 6))
    if not G.number_of_edges():
        continue
    graphs += 1
    got = nx.community.naive_greedy_modularity_communities(G)
    modularity_max.modularity = exact
    right = nx.community.naive_greedy_modularity_communities(G)
    modularity_max.modularity = floats
    if len(got) < len(right):
        fewer += 1
        lower += exact(G, got) < exact(G, right)
print(f"random graphs of 5 to 9 nodes: {graphs}")
print(f"fewer communities than with the sums in whole fractions: {fewer}, of them with a lower modularity: {lower}")
