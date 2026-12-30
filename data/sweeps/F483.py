# env: leidenalg
"""Of 3,000 seeds, those whose groups gain by merging: leidenalg's CPM search until an iteration improves nothing, by default
and with ALL_NEIGH_COMMS, and igraph's community_leiden until nothing changes. The gain is counted in whole numbers."""
import random

import igraph as ig
import leidenalg as la

NETWORKS = {"two cliques": (8, [
    (5, 7), (0, 2), (0, 4), (0, 6), (1, 2), (1, 3), (1, 5), (1, 7), (2, 3), (2, 4), (2, 5), (2, 6), (2, 7), (3, 5),
    (3, 7), (4, 6)]), "a two-mode network": (21, [
    (4, 6), (0, 8), (8, 7), (2, 9), (9, 3), (9, 5), (6, 9), (12, 9), (10, 0), (1, 10), (10, 3), (10, 6), (11, 6), (11,
    12), (3, 13), (14, 0), (2, 14), (14, 6), (5, 16), (6, 16), (12, 16), (2, 17), (3, 17), (17, 6), (7, 17), (12, 17),
    (15, 17), (18, 0), (18, 2), (18, 6), (19, 1), (3, 19), (19, 5), (1, 20), (2, 20), (3, 20), (5, 20), (7, 20), (12,
    20)])}
SEEDS = 3000


def improvable(labels, edges):
    size, between = {}, {}
    for c in labels:
        size[c] = size.get(c, 0) + 1
    for a, b in edges:
        k = tuple(sorted((labels[a], labels[b])))
        between[k] = between.get(k, 0) + 1
    return any(a != b and 10 * m > size[a] * size[b] for (a, b), m in between.items())      # m > size size / 10


def default(g, seed, comms=None):
    o = la.Optimiser()
    o.set_rng_seed(seed)
    if comms is not None:
        o.refine_consider_comms = comms
    p = la.CPMVertexPartition(g, resolution_parameter=0.1)
    o.optimise_partition(p, n_iterations=-1)
    return p.membership


def igraphs(g, seed):
    random.seed(seed)
    return g.community_leiden(objective_function="CPM", resolution=0.1, n_iterations=-1).membership


for name, (n, edges) in NETWORKS.items():
    g = ig.Graph(n=n, edges=edges, directed=False)
    for what, run in (("leidenalg", default), ("with ALL_NEIGH_COMMS", lambda g, s: default(g, s, la.ALL_NEIGH_COMMS)), ("igraph", igraphs)):
        bad = [s for s in range(SEEDS) if improvable(run(g, s), edges)]
        print(f"{name}, {what}: {len(bad)} of {SEEDS} seeds {bad}")
