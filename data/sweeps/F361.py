# env: pyigraph
"""assortativity of python-igraph on every star of 2 to 5 arcs out of one node, the ends with whole values 0 to 4, not all equal."""
import math
from collections import Counter
from itertools import combinations_with_replacement

import igraph as ig

for name, starts in (("0.1 to 0.9", [k / 10 for k in range(1, 10)]), ("3", [3])):
    count = Counter()
    for k in range(2, 6):
        g = ig.Graph([(0, v) for v in range(1, k + 1)], directed=True)
        for start in starts:
            for ends in combinations_with_replacement(range(5), k):
                if len(set(ends)) > 1:
                    x = g.assortativity([start] + [0] * k, [0, *ends], directed=True)
                    count["nan" if math.isnan(x) else str(x) if math.isinf(x) or x == 0 else "another number"] += 1
    print(f"value {name} at the start of the arcs, {sum(count.values())} stars:", ", ".join(f"{k} on {v}" for k, v in sorted(count.items())))
