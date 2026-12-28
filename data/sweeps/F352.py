# env: main
"""chordless_cycles on random multigraphs, against every set of nodes tried."""
import random
from itertools import combinations

import networkx as nx


def definition(G):
    """The node sets of the cycles whose induced graph has as many edges as the cycle: loops, single pairs of parallel edges, holes."""
    out = [(v,) for v in G if G.number_of_edges(v, v) == 1]
    out += [p for p in combinations(sorted(G), 2) if G.number_of_edges(*p) == 2 and G.subgraph(p).number_of_edges() == 2]
    for k in range(3, len(G) + 1):
        for c in combinations(sorted(G), k):
            H = G.subgraph(c)
            if H.number_of_edges() == k and all(d == 2 for _, d in H.degree()) and nx.is_connected(H) and nx.number_of_selfloops(H) == 0:
                out.append(c)
    return sorted(out)


rng = random.Random(352)
graphs = more = less = chord = 0
while graphs < 3000:
    n = rng.randint(4, 8)
    G = nx.MultiGraph()
    G.add_nodes_from(range(n))
    for a, b in combinations(range(n), 2):
        if rng.random() < 2.5 / n:
            G.add_edges_from([(a, b)] * rng.choice((1, 1, 1, 2)))
    graphs += 1
    got, right = sorted(tuple(sorted(c)) for c in nx.chordless_cycles(G)), definition(G)
    more += any(c not in right for c in got)
    less += any(c not in got for c in right)
    chord += any(len(c) < 4 for c in got if c not in right)
print(f"random multigraphs of 4 to 8 nodes: {graphs}")
print(f"with a cycle in the list that has a chord: {more}, of three nodes or fewer: {chord}")
print(f"with a chordless cycle left out: {less}")
