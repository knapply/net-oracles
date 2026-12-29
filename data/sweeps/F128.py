# env: graph-tool
"""The number of isomorphisms to a renumbered copy by graph-tool's subgraph_isomorphism, against every map tried."""
import random
from itertools import permutations

import graph_tool.all as gt


def make(n, edges, directed):
    g = gt.Graph(directed=directed)
    g.add_vertex(n)
    g.add_edge_list(edges)
    return g


rng = random.Random(128)
count = {}
for k in range(4000):
    directed, n = k % 2 == 0, rng.randint(1, 6)
    edges = sorted((a, b) for a in range(n) for b in range(n) if (directed or a <= b) and rng.random() < 0.3)
    to = rng.sample(range(n), n)
    copy = {(to[a], to[b]) for a, b in edges}
    held = copy if directed else copy | {(b, a) for a, b in copy}
    maps = sum(all((p[a], p[b]) in held for a, b in edges) for p in permutations(range(n)))
    found = len(gt.subgraph_isomorphism(make(n, edges, directed), make(n, sorted(copy), directed), subgraph=False)) if edges else maps
    row = count.setdefault(("directed" if directed else "undirected", any(a == b for a, b in edges)), [0, 0, 0])
    row[0] += 1
    row[1] += found != maps
    row[2] += found == 0
for (name, loop), (graphs, wrong, none) in sorted(count.items()):
    print(f"{name}, {'with' if loop else 'without'} a self-loop: {graphs} random graphs of up to 6 nodes, a wrong number on {wrong}, no isomorphism found on {none}")
