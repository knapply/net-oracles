# env: pyigraph
"""The modularity that igraph's walktrap goes by on networks with self-loops, run through python-igraph.

What is seen is the level it chooses. The number of the finding is worked out at every level of the merges in whole fractions."""
import random
from fractions import Fraction
from itertools import product

import igraph


def levels(n, edges, merges):
    """(modularity, the number of the finding) at each level of the merges."""
    m, group, out = len(edges), {v: [v] for v in range(n)}, []
    for step in range(len(merges) + 1):
        true = said = Fraction(0)
        for c in group.values():
            inside = sum(a in c and b in c for a, b in edges)
            plain = sum(a in c and b in c and a != b for a, b in edges)
            ends = sum((a in c) + (b in c) for a, b in edges)
            ends_plain = sum((a in c) + (b in c) for a, b in edges if a != b)
            true += Fraction(inside, m) - Fraction(ends, 2 * m) ** 2
            said += Fraction(2 * plain - Fraction(ends_plain ** 2, 2 * m), 2 * m)
        out.append((true, said))
        if step < len(merges):
            a, b = merges[step]
            group[n + step] = group.pop(a) + group.pop(b)
    return out


def look(n, edges):
    """(whether the level chosen is one of the largest number of the finding, how far its modularity is below the best level's)."""
    d = igraph.Graph(n, edges).community_walktrap()
    rows = levels(n, edges, d.merges)
    chosen = rows[n - d.optimal_count]
    return chosen[1] == max(s for _, s in rows), max(t for t, _ in rows) - chosen[0]


networks = rule = worse = 0
for n in range(2, 5):
    pairs = [(a, b) for a in range(n) for b in range(a)]
    for held in product((0, 1), repeat=len(pairs)):
        for loops in product((0, 1, 2), repeat=n):
            edges = [p for p, x in zip(pairs, held) if x] + [(v, v) for v in range(n) for _ in range(loops[v])]
            if any(held) and any(loops):
                networks += 1
                by_rule, below = look(n, edges)
                rule += not by_rule
                worse += below > 0
print(f"networks of two to four nodes with an edge, one or two loops at some nodes: {networks}")
print(f"the level chosen is not one with the largest number of the finding: {rule}")
print(f"another level of the same run has a higher modularity: {worse}")
rng = random.Random(471)
worse, most = 0, Fraction(0)
for _ in range(500):
    pairs = rng.sample([(a, b) for a in range(30) for b in range(a)], 60)
    below = look(30, pairs + [(v, v) for v in rng.sample(range(30), 6)])[1]
    worse, most = worse + (below > 0), max(most, below)
print(f"500 random networks of 30 nodes, 60 edges and 6 loops: another level has a higher modularity on {worse}, by up to {float(most):.3f}")
