# env: pyigraph
"""How often feedback_arc_set(method="eades") removes more than half of the arcs that are no loops, which the method never does."""
import random

import igraph as ig

rng = random.Random(350)
count = {}
for _ in range(200000):
    n, m = rng.randint(2, 5), rng.randint(1, 8)
    arcs = [(rng.randrange(n), rng.randrange(n)) for _ in range(m)]
    others = [a for a in arcs if a[0] != a[1]]
    if not others:
        continue
    row = count.setdefault((len(others) < m, len(set(others)) < len(others)), [0, 0])
    row[0] += 1
    removed = ig.Graph(n, arcs, directed=True).feedback_arc_set(method="eades")
    row[1] += 2 * sum(arcs[e][0] != arcs[e][1] for e in removed) > len(others)
print("random directed graphs of 2 to 5 nodes and up to 8 arcs, more than half of the arcs that are no loops removed:")
for (loop, parallel), (graphs, over) in sorted(count.items()):
    print(f"{'with' if loop else 'without'} a loop, {'with' if parallel else 'without'} parallel arcs: {over} of {graphs}")
