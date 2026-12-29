# env: main
"""How often vf2pp_all_isomorphisms misses isomorphisms of a directed graph to a renumbered copy, against every map tried."""
import random
from itertools import permutations

import networkx as nx


def make(kind, n, edges):
    G = kind()
    G.add_nodes_from(range(n))
    G.add_edges_from(edges)
    return G


rng = random.Random(119)
count = {}
for k in range(6000):
    directed, n = k % 2 == 0, rng.randint(2, 6)
    edges = {(a, b) for a in range(n) for b in range(n) if (directed or a <= b) and rng.random() < 0.3}
    to = rng.sample(range(n), n)
    copy = {(to[a], to[b]) for a, b in edges}
    held = copy if directed else copy | {(b, a) for a, b in copy}
    maps = sum(all((p[a], p[b]) in held for a, b in edges) for p in permutations(range(n)))
    kind = nx.DiGraph if directed else nx.Graph
    found = len(list(nx.vf2pp_all_isomorphisms(make(kind, n, sorted(edges)), make(kind, n, sorted(copy)))))
    key = ("directed" if directed else "undirected", any(a == b for a, b in edges))
    row = count.setdefault(key, [0, 0, 0])
    row[0] += 1
    row[1] += found < maps
    row[2] += found > maps
for (name, loop), (graphs, less, more) in sorted(count.items()):
    print(f"{name}, {'with' if loop else 'without'} a self-loop: {graphs} random graphs of 2 to 6 nodes, isomorphisms missed on {less}, too many on {more}")
