# env: main
"""How often minimum_ and maximum_spanning_arborescence raise on a graph that has a spanning arborescence.

Random digraphs of three to five nodes with weights 1 to 3; whether one is there is settled by reach from a root."""
import random

import networkx as nx

rng = random.Random(114)
graphs, raised, wrong = 0, {"minimum": 0, "maximum": 0}, 0
while graphs < 20000:
    n = rng.randint(3, 5)
    G = nx.DiGraph()
    G.add_nodes_from(range(n))
    G.add_weighted_edges_from((a, b, rng.randint(1, 3)) for a in range(n) for b in range(n) if a != b and rng.random() < 1.3 / (n - 1))
    if not any(len(nx.descendants(G, v)) == n - 1 for v in G):
        continue
    graphs += 1
    for name in raised:
        try:
            wrong += not nx.is_arborescence(getattr(nx, name + "_spanning_arborescence")(G))
        except nx.NetworkXException:
            raised[name] += 1
print(f"random digraphs of three to five nodes with a spanning arborescence: {graphs}")
print(f"minimum_spanning_arborescence raises on {raised['minimum']}, maximum_spanning_arborescence on {raised['maximum']}")
print(f"results that are no arborescence: {wrong}")
