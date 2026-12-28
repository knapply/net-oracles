# env: main
"""Betweenness of nodes and of edges where lengths are 0, against NetworkX's search followed step by step."""
import random

import networkx as nx


def followed(G):
    """The search from each node with a list of predecessors; an equal distance adds one, also to a node settled already."""
    n = len(G)
    nodes, edges = dict.fromkeys(G, 0.0), {frozenset(e): 0.0 for e in G.edges()}
    for s in G:
        before, paths, dist, seen, order = {v: [] for v in G}, dict.fromkeys(G, 0.0), {}, {s: 0}, []
        paths[s], queue, count = 1.0, [(0, 0, s, s)], 1
        while queue:
            queue.sort()
            d, _, pred, v = queue.pop(0)
            if v in dist:
                continue
            paths[v] += paths[pred]
            order.append(v)
            dist[v] = d
            for w in G[v]:
                x = d + G[v][w]["weight"]
                if w not in dist and (w not in seen or x < seen[w]):
                    seen[w] = x
                    queue.append((x, count, v, w))
                    count += 1
                    paths[w], before[w] = 0.0, [v]
                elif x == seen[w]:
                    paths[w] += paths[v]
                    before[w].append(v)
        share = dict.fromkeys(G, 0.0)
        while order:
            w = order.pop()
            unit = (1 + share[w]) / paths[w]
            for v in before[w]:
                c = paths[v] * unit
                edges[frozenset((v, w))] += c
                share[v] += c
            if w != s:
                nodes[w] += share[w]
    half = lambda x, least: {k: v / 2 if n >= least else v for k, v in x.items()}
    return half(nodes, 3), half(edges, 2)


rng = random.Random(103)
calls = off = wrong = 0
for _ in range(3000):
    n = rng.randint(1, 4)
    G = nx.Graph()
    G.add_nodes_from(range(n))
    G.add_weighted_edges_from((a, b, rng.choice((0, 1, 3))) for a in range(n) for b in range(a, n) if rng.random() < 0.6)
    got = nx.betweenness_centrality(G, weight="weight", normalized=False)
    ge = {frozenset(e): x for e, x in nx.edge_betweenness_centrality(G, weight="weight", normalized=False).items()}
    a, b = followed(G)
    off += any(abs(got[v] - a[v]) > 1e-9 for v in got) or any(abs(ge[e] - b[e]) > 1e-9 for e in ge)
    wrong += n <= 2 and any(got.values())
print("random networks of 1 to 4 nodes with loops and the lengths 0, 1 and 3: 3000")
print(f"of at most two nodes with a betweenness above 0: {wrong}")
print(f"values of nodes or edges other than those of the search followed step by step: {off}")
