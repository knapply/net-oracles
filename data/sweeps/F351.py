# env: main
"""How often maximum_flow with its default method raises on directed graphs whose capacities are tenths, and on the same in whole numbers."""
import random

import networkx as nx


def raises(n, arcs, unit):
    G = nx.DiGraph()
    G.add_nodes_from(range(n))
    G.add_weighted_edges_from([(a, b, c / unit if unit > 1 else c) for a, b, c in arcs], weight="capacity")
    try:
        nx.maximum_flow(G, 0, n - 1)
    except (ValueError, IndexError):
        return True
    return False


rng = random.Random(351)
tenths = whole = 0
for _ in range(60000):
    n = rng.randint(5, 9)
    pairs = [(a, b) for a in range(n) for b in range(n) if a != b]
    arcs = [(a, b, rng.randint(1, 9)) for a, b in rng.sample(pairs, rng.randint(n, 2 * n))]
    tenths += raises(n, arcs, 10)
    whole += raises(n, arcs, 1)
print("random directed graphs of 5 to 9 nodes: 60000")
print(f"ValueError or IndexError with capacities 0.1 to 0.9: {tenths}")
print(f"the same with the capacities ten times as large, whole numbers: {whole}")
