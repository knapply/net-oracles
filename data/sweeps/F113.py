# env: pyigraph
"""igraph's directed eigenvector centrality with arcs of weight 0 and without them: the weighted matrix is the same.

Every loopless directed graph of two and three nodes with weights 0, 1 and 2. A graph counts as closed by an arc of weight 0
where it has a cycle and has none without its arcs of weight 0. The start of igraph's iteration is drawn from Python's
random numbers and what it ends with depends on the start, so the calls are repeated and the lines say what held in all."""
import random
import warnings
from collections import Counter
from itertools import product

import igraph as ig

warnings.simplefilter("ignore")


def call(n, arcs, weights):
    g = ig.Graph(n=n, edges=arcs, directed=True)
    try:
        return g.eigenvector_centrality(directed=True, weights=weights if arcs else None)
    except ig.InternalError:
        return None


graphs, closed = 0, []
for n in (2, 3):
    pairs = [(a, b) for a in range(n) for b in range(n) if a != b]
    for w in product((None, 0.0, 1.0, 2.0), repeat=len(pairs)):
        graphs += any(x is not None for x in w)
        arcs = [(p, x) for p, x in zip(pairs, w) if x is not None]
        left = [(p, x) for p, x in arcs if x]
        dag = lambda some: ig.Graph(n=n, edges=[p for p, _ in some], directed=True).is_dag()
        if not dag(arcs) and dag(left):
            closed.append((n, arcs, left))
outcomes = [set() for _ in closed]
for seed in range(20):
    random.seed(seed)
    for out, (n, arcs, left) in zip(outcomes, closed):
        a, b = call(n, *map(list, zip(*arcs))), call(n, [p for p, _ in left], [x for _, x in left])
        out.add("no answer" if a is None else "wrong" if b is None else "differ" if max(abs(p - q) for p, q in zip(a, b)) > 1e-6 else "same")
tally = Counter("no answer" if "no answer" in o and len(o) == 1 else "same" if o == {"same"} else "differ" if o <= {"differ", "same"}
                else "other" for o in outcomes)
print(f"loopless directed graphs of two and three nodes with an arc: {graphs}")
print(f"with a cycle that only an arc of weight 0 closes: {len(closed)}; each asked with 20 seeds")
print(f"igraph raises InternalError with every seed: {tally['no answer']}")
print(f"the answer differs from that without the arcs of weight 0 with some seed: {tally['differ']}")
print(f"the two answers are the same with every seed: {tally['same']}, of them without an arc of positive weight:",
      sum(o == {"same"} and not left for o, (_, _, left) in zip(outcomes, closed)))
print(f"anything else: {tally['other']}")
