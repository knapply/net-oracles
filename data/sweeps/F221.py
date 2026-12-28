# env: main
"""trophic_levels on random weighted digraphs with some weights 0, and on the same without those arcs."""
import random

import networkx as nx

rng = random.Random(221)
graphs = raised = refused = other = 0
while graphs < 1000:
    n = rng.randint(3, 7)
    arcs = [(a, b, rng.choice((0, 1, 2, 3))) for a in range(n) for b in range(n) if a != b and rng.random() < 0.3]
    G, H = nx.DiGraph(), nx.DiGraph()
    for X, some in ((G, arcs), (H, [e for e in arcs if e[2]])):
        X.add_nodes_from(range(n))
        X.add_weighted_edges_from(some)
    try:
        right = nx.trophic_levels(H, weight="weight")
    except nx.NetworkXError:                       # the food web without those arcs has no levels
        continue
    if len(H.edges()) == len(arcs):
        continue
    graphs += 1
    try:
        got = nx.trophic_levels(G, weight="weight")
        other += any(abs(got[v] - right[v]) > 1e-6 for v in G)
    except IndexError:
        raised += 1
    except nx.NetworkXError:
        refused += 1
print(f"random digraphs of 3 to 7 nodes with an arc of weight 0, and with levels once those arcs are gone: {graphs}")
print(f"IndexError: {raised}")
print(f"NetworkXError, as if there were no node to start from or one were out of reach: {refused}")
print(f"levels other than those without the arcs of weight 0: {other}")
