# env: main
"""How often prominent_group misses the best group of a strongly connected digraph, against every group tried."""
import random
from itertools import combinations

import networkx as nx


def group_value(G, group, paths):
    return sum(sum(bool(set(p[1:-1]) & group) for p in ps) / len(ps) for (s, t), ps in paths.items() if not {s, t} & group)


rng = random.Random(115)
calls = {True: 0, False: 0}
wrong = {True: 0, False: 0}
while min(calls.values()) < 100:
    n, directed = rng.randint(5, 8), calls[True] < 100
    G = nx.gnp_random_graph(n, 0.4, seed=rng.randrange(10 ** 6), directed=directed)
    if not (nx.is_strongly_connected(G) if directed else nx.is_connected(G)):
        continue
    for a, b, d in G.edges(data=True):
        d["weight"] = rng.randint(1, 9)
    paths = {(s, t): list(nx.all_shortest_paths(G, s, t, weight="weight")) for s in G for t in G if s != t}
    calls[directed] += 1
    best = max(group_value(G, set(c), paths) for c in combinations(G, 3)) / (1 if directed else 2)
    value, group = nx.prominent_group(G, 3, weight="weight", normalized=False)
    wrong[directed] += abs(value - best) > 1e-9
for directed, name in ((True, "strongly connected digraphs"), (False, "connected undirected graphs")):
    print(f"random {name} of five to eight nodes: {calls[directed]}, a value other than the best group's: {wrong[directed]}")
