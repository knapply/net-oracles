# env: main
"""On which directed graphs prominent_group raises KeyError."""
import random

import networkx as nx


def answers(G, greedy):
    try:
        nx.prominent_group(G, 2, greedy=greedy)
        return True
    except KeyError:
        return False


rng = random.Random(290)
count = {True: [0, 0, 0], False: [0, 0, 0]}
for _ in range(1000):
    n = rng.randint(4, 8)
    G = nx.gnp_random_graph(n, rng.choice((0.15, 0.3, 0.5)), seed=rng.randrange(10 ** 6), directed=True)
    row = count[nx.number_strongly_connected_components(G) == nx.number_weakly_connected_components(G)]
    row[0] += 1
    row[1] += answers(G, False)
    row[2] += answers(G, True)
print("1000 random digraphs of four to eight nodes, k = 2")
for strong, (graphs, one, two) in sorted(count.items(), reverse=True):
    print(f"every weakly connected component {'' if strong else 'not '}strongly connected: {graphs} graphs,",
          f"an answer on {one} with the exact search and on {two} with the greedy one, KeyError on the others")
