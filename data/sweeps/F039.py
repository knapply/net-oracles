# env: pyigraph
"""What igraph's triad census counts on networks with parallel ties, against the rule of the finding.

A pair tied twice or more in one direction alone is mutual (in an undirected network: is no tie) in the triads whose third
node is joined to neither end; everything else is the census of the network without its parallel ties. Run through python-igraph."""
import random
import warnings
from collections import Counter
from itertools import combinations, permutations

import igraph

warnings.simplefilter("ignore")
SHAPES = {"003": [], "012": [(0, 1)], "102": [(0, 1), (1, 0)], "021D": [(1, 0), (1, 2)], "021U": [(0, 1), (2, 1)],
          "021C": [(0, 1), (1, 2)], "111D": [(0, 1), (1, 0), (2, 1)], "111U": [(0, 1), (1, 0), (1, 2)],
          "030T": [(0, 1), (2, 1), (0, 2)], "030C": [(1, 0), (2, 1), (0, 2)], "201": [(0, 1), (1, 0), (1, 2), (2, 1)],
          "120D": [(1, 0), (1, 2), (0, 2), (2, 0)], "120U": [(0, 1), (2, 1), (0, 2), (2, 0)],
          "120C": [(0, 1), (1, 2), (0, 2), (2, 0)], "210": [(0, 1), (1, 2), (2, 1), (0, 2), (2, 0)],
          "300": list(permutations(range(3), 2))}
KIND = {frozenset((p[a], p[b]) for a, b in arcs): name for name, arcs in SHAPES.items() for p in permutations(range(3))}
NAMES = "003 012 102 021D 021U 021C 111D 111U 030T 030C 201 120D 120U 120C 210 300".split()


def census(n, ties, directed, rule):
    times = Counter((a, b) if directed else (min(a, b), max(a, b)) for a, b in ties)
    out = Counter()
    for three in combinations(range(n), 3):
        arcs = set()
        for a, b in times:
            if a in three and b in three:
                arcs |= {(a, b)} if directed else {(a, b), (b, a)}
        pairs = {frozenset(x) for x in arcs}
        if rule and len(pairs) == 1:
            (a, b), = [tuple(sorted(p)) for p in pairs]
            if directed and (times[a, b] > 1) != (times[b, a] > 1) and not (times[a, b] and times[b, a]):
                arcs = {(a, b), (b, a)}
            elif not directed and times[a, b] > 1:
                arcs = set()
        out[KIND[frozenset((three.index(a), three.index(b)) for a, b in arcs)]] += 1
    return [out[k] for k in NAMES]


rng = random.Random(39)
off = moved = 0
for k in range(2000):
    n, directed = rng.randint(3, 9), k % 2 == 0
    ties = []
    for a, b in permutations(range(n), 2):
        if (directed or a < b) and rng.random() < 1.5 / n:
            ties += [(a, b)] * rng.choice((1, 1, 2, 3))
    got = [int(x) if x == x else 0 for x in igraph.Graph(n, ties, directed=directed).triad_census()]
    off += got != census(n, ties, directed, True)
    moved += got != census(n, ties, directed, False)
print("random networks of 3 to 9 nodes, half of them directed: 2000")
print(f"census other than that of the network without its parallel ties: {moved}")
print(f"census other than the rule's: {off}")
