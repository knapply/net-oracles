# env: main
"""numeric_assortativity_coefficient on every star of 2 to 5 arcs out of one node, whole values 0 to 4, not all ends equal."""
import math
from collections import Counter
from itertools import product

import networkx as nx
import numpy as np

np.seterr(all="ignore")
count = Counter()
for k in range(2, 6):
    for start in range(5):
        for ends in product(range(5), repeat=k):
            if len(set(ends)) > 1:
                G = nx.DiGraph((0, v) for v in range(1, k + 1))
                nx.set_node_attributes(G, dict(enumerate((start, *ends))), "value")
                x = nx.numeric_assortativity_coefficient(G, "value")
                count["nan" if math.isnan(x) else str(x) if math.isinf(x) else "a number"] += 1
print("stars:", sum(count.values()))
print(", ".join(f"{k} on {v}" for k, v in sorted(count.items())))
