# env: pyigraph
"""Which cut-off power_law_fit chooses, against igraph's own distance at every cut-off, on random lists of degrees.

p_precision=0.5 asks for the shortest resampling: the p-value is not used."""
import random
from collections import Counter

import igraph as ig

rng = random.Random(108)
lists = best = rule = 0
while lists < 150:
    degrees = [rng.randint(1, 8) for _ in range(rng.randint(8, 40))]
    values = sorted(set(degrees))
    if len(values) < 5:
        continue
    lists += 1
    chosen = ig.power_law_fit(degrees, method="discrete", p_precision=0.5).xmin
    d = {x: ig.power_law_fit(degrees, xmin=x, method="discrete", p_precision=0.5).D for x in values[:-1]}
    tried = values[:-2] if Counter(degrees)[values[-3]] == 1 else values[:-1]
    best += d.get(chosen, 9) > min(d.values()) + 1e-9
    rule += abs(d.get(chosen, 9) - min(d[x] for x in tried)) > 1e-9
print(f"random lists of 8 to 40 degrees from 1 to 8, five or more of them different: {lists}")
print(f"a cut-off below the largest degree has a smaller distance than the one chosen: {best}")
print(f"the same among the cut-offs that the rule leaves: {rule}")
