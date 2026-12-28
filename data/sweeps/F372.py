# env: graph-tool
"""eccentricity of graph-tool with epsilon = 0 on random weighted networks, against the distances added up in whole numbers."""
import random

import graph_tool.all as gt

gt.openmp_set_num_threads(1)
rng = random.Random(372)
graphs = off = 0
while graphs < 1000:
    n = rng.randint(3, 10)
    edges = [(v, rng.randrange(v), rng.randint(1, 10 ** rng.randint(0, 9))) for v in range(1, n)]
    edges += [(a, b, rng.randint(1, 10 ** 9)) for a in range(n) for b in range(a) if rng.random() < 0.2]
    d = [[0 if a == b else float("inf") for b in range(n)] for a in range(n)]
    for a, b, w in edges:
        d[a][b] = d[b][a] = min(d[a][b], w)
    for k in range(n):
        for a in range(n):
            for b in range(n):
                d[a][b] = min(d[a][b], d[a][k] + d[k][b])
    g = gt.Graph(directed=False)
    g.add_vertex(n)
    w = g.new_ep("double")
    g.add_edge_list(edges, eprops=[w])
    graphs += 1
    off += [int(x) for x in gt.eccentricity(g, weights=w, epsilon=0).a] != [max(row) for row in d]
print(f"connected random networks of 3 to 10 nodes with whole lengths of up to 1e9: {graphs}")
print(f"eccentricities other than the exact ones with epsilon = 0: {off}")
