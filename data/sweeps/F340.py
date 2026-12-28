# env: main
"""cut_size on directed graphs with sets that overlap, against the count of the arcs and against the rule of the finding."""
import random

import networkx as nx

rng = random.Random(340)
wrong = off = apart = 0
for _ in range(2000):
    n = rng.randint(2, 9)
    G = nx.gnp_random_graph(n, 0.4, seed=rng.randrange(10 ** 6), directed=True)
    S, T = ({v for v in G if rng.random() < 0.5} for _ in "st")
    arcs = [(a, b) for a, b in G.edges() if a in S and b in T or a in T and b in S]
    twice = sum(a in S & T for a, b in arcs)
    got = nx.cut_size(G, S, T)
    wrong += got != len(arcs)
    off += got != len(arcs) + twice
    apart += got != len(arcs) and not S & T
print("random digraphs of 2 to 9 nodes with two random sets: 2000")
print(f"value other than the number of arcs between the sets: {wrong}, with sets that share no node: {apart}")
print(f"value other than that number with every arc out of a node of both sets counted twice: {off}")
