# env: main
"""How often voterank elects a node that has no votes: each election taken again in whole fractions."""
import random
from fractions import Fraction

import networkx as nx


def voteless(G):
    """Whether some node of the list had no vote when it was elected. An arc u -> v is a vote of v for u, as NetworkX reads it."""
    k = Fraction(sum(d for _, d in (G.out_degree() if G.is_directed() else G.degree())), len(G))
    ability = dict.fromkeys(G, Fraction(1))
    for v in nx.voterank(G):
        if not sum(ability[u] for u in G[v]):
            return True
        ability[v] = Fraction(0)
        for u in G[v]:
            ability[u] = max(ability[u] - 1 / k, Fraction(0))
    return False


rng = random.Random(261)
for directed in (True, False):
    found = 0
    for _ in range(1000):
        n = rng.randint(4, 12) if directed else 2 * rng.randint(2, 6)
        found += voteless(nx.gnm_random_graph(n, 3 * n if directed else 3 * n // 2, seed=rng.randrange(10 ** 6), directed=directed))
    print(f"1000 random {'directed graphs of 4 to 12 nodes with mean out-degree 3' if directed else 'undirected graphs of 4 to 12 nodes with mean degree 3'}:",
          f"nodes elected without a vote on {found}")
