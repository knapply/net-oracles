# env: leidenalg
"""The gain that diff_move of leidenalg announces for CPM, against the change of quality(), on random graphs with self-loops."""
import random

import igraph as ig
import leidenalg as la

rng = random.Random(459)
moves = wrong = many = off = 0
for _ in range(400):
    n = rng.randint(2, 7)
    edges = [(a, b) for a in range(n) for b in range(a) if rng.random() < 0.5]
    loops = [rng.randint(0, 3) for _ in range(n)]
    edges += [(v, v) for v in range(n) for _ in range(loops[v])]
    if not edges:
        continue
    groups = [rng.randrange(n) for _ in range(n)]
    groups = [sorted(set(groups)).index(c) for c in groups]
    make = lambda c: la.CPMVertexPartition(ig.Graph(n, edges), initial_membership=c, resolution_parameter=0.1)
    part = make(groups)
    for v in range(n):
        for c in range(len(part)):
            if c != groups[v]:
                gain = make(groups[:v] + [c] + groups[v + 1:]).quality() - part.quality()
                said = part.diff_move(v, c)
                moves += 1
                many += loops[v] > 1
                wrong += abs(said - gain) > 1e-9
                off += abs(said - (gain - 2 * max(loops[v] - 1, 0))) > 1e-9
print(f"moves of one node in 400 random graphs of 2 to 7 nodes: {moves}, of a node with two or more self-loops: {many}")
print(f"announced gain other than the change of quality(): {wrong}")
print(f"announced gain other than that change less 2 (k - 1) for a node of k > 1 self-loops: {off}")
