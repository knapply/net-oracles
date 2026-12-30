#!/usr/bin/env python3
# oracle-env: pyigraph
"""Golden values from python-igraph (Csardi and Nepusz 2006) for the
communities area, run as a black box on the fixture's graph (nodes 0..n - 1,
the edges in file order, unweighted).

- Exact maximum of modularity with a resolution parameter: igraph's integer
  program (Brandes et al. 2008, solved with GLPK) on the multigraph
  (self-loops and parallel edges kept); the value written is igraph's own
  modularity of the partition it returns at the same resolution. Modularity
  without edges is undefined (igraph returns NaN): the cell is declined.
- Voronoi communities with a fixed radius (Deritei et al. 2014):
  igraph's community_voronoi with edge lengths 1 / ECC (its default) and the
  entry's mode. igraph leaves out of the generator search every node within
  distance <= r of a generator, the entry those within distance < r;
  igraph is therefore given the largest double below the entry's radius,
  for which the two tests agree on every double distance (and at the
  radius 1 no rounding is in the way: a length is 0 or (k - 1) / (c + 1),
  c <= k - 1, so 1/2, or 2/3 or more, and a distance of 1 is 1 or
  1/2 + 1/2, both exact in doubles). igraph breaks
  ties at random (Python's generator): the seed is fixed at 1. Without a
  radius in the entry, igraph chooses the radius of highest modularity
  itself (Brent's method, a local search), where the entry tries every
  distance; the manifest lists where the two choices part.
- Weighted Voronoi communities: igraph's community_voronoi with lengths
  1 / weight (igraph divides them by the ECC) and the weights for the
  generator search, at a radius halfway between each two consecutive
  distances between two nodes, and at an unbounded one: as the entry's
  radius r leaves out the nodes nearer than r, every radius from the
  distance before r up to r gives the same cells, and halfway no rounding
  of igraph's own distances puts a node on the wrong side (distances with lengths
  1 / (weight ECC), the ECC computed here). A distance is the sum of at most
  n - 1 lengths, each of three roundings, so two that are one number are
  within 2 (n + 2) units of 2^-53 of each other: such are one distance here
  (1/3 + 1/6 and 1/2). Of the partitions it keeps the
  one of highest weighted modularity (igraph's modularity; the
  smallest radius on a tie): the entry's exhaustive radius search run
  over igraph's partitions. Seed 1 before each call, as above.
- Leiden with the modularity or the CPM objective (Traag, Waltman and van
  Eck 2019):
  igraph's community_leiden run to convergence (n_iterations=-1) on the
  multigraph, with the edge weights when the entry is weighted, once for
  each of Python's seeds 0..199; the value written is igraph's modularity
  (for CPM, the quality igraph reports, (1/2m) sum_ij (A_ij - gamma) delta)
  of the outcome most seeds reach (the larger on a tie in counts, values
  within 1e-11 counted as one). A single seed's result is a draw from these
  outcomes; the most frequent one is igraph's stable answer, and the
  manifest declares the fixtures where the outcomes spread. A network
  without edges has no quality (0 / 0) and is declined.
- Spinglass communities (Reichardt and Bornholdt 2006): igraph's
  community_spinglass (25 spins, its default annealing) on the simple
  graph, once for each of Python's seeds 0..49; the value written is the
  Hamiltonian H = -sum_{i<j} (A_ij - p_ij) delta of the outcome most seeds
  reach (the lower on a tie in counts). With the configuration null model
  (gamma 1) H = -(m Q + sum_i k_i^2 / 4m), Q igraph's modularity of its
  partition; with the simple null model (update_rule "simple", p = 2m /
  (n (n - 1))) H = -(edges inside - gamma p pairs inside), counted on
  igraph's partition. igraph rejects a disconnected network, which is
  declined; one node has no pair, H = 0.

- Seed samples (the randomized lane, harness/randomized.md): for each of
  Python's seeds 0..N-1 (the entry's `seeds`), one line `quality groups` of
  igraph's partition on the fixture's graph (written only on simple graphs
  with positive weights, as the manifest declares): community_leiden run to
  convergence (n_iterations=-1) with the modularity or CPM objective,
  community_multilevel (Blondel et al. 2008, the Louvain method) at the
  entry's resolution, or the label propagation of the C core with the entry's
  variant (GraphBase.community_label_propagation(variant = 'dominance',
  'retention' or 'fast'): Raghavan et al. 2007, and the fast variant of Traag
  and Subelj 2023), or community_fluid_communities with the entry's k (Pares
  et al. 2017; one line, the modularity, only on connected graphs). The quality is igraph's own: g.modularity of the
  partition at the entry's resolution (with the weights when weighted), or
  for CPM the quality community_leiden reports, (1/2m) sum_ij (A_ij - gamma)
  delta; groups is the number of groups.

    ~/oracle-envs/pyigraph/bin/python oracles/communities_pyigraph_oracle.py
"""

from __future__ import annotations

import math
import random
from collections import Counter
import sys
from pathlib import Path

try:
    import igraph as ig
except ImportError:  # the tool is not installed here
    print("python-igraph is not installed")
    sys.exit(3)

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import common  # noqa: E402
from common import applies  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from runner import objects  # noqa: E402
import unit  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cpu_limit  # noqa: E402

ORACLE = "pyigraph"
AREA = "communities"
# The integer program of the exact maximum takes up to a minute at this size and grows
# exponentially (about n^3 constraints, more than a gigabyte at 190 nodes); the definition oracle's own
# program stops at the same size (partitions_exact.py).
IP_MAX_NODES = 36


def canonical(membership):
    """Community labels renumbered in order of first appearance."""
    seen: dict = {}
    return [float(seen.setdefault(c, len(seen))) for c in membership]


def spinglass_energy(e, fx):
    """The Hamiltonian of the spinglass partition igraph reaches most often."""
    g = ig.Graph(n=fx.n, edges=list(zip(fx.src, fx.tgt)), directed=False).simplify()
    if fx.n == 1:
        return [0.0]  # no pair i < j: the sum is empty
    if not g.is_connected():
        raise unit.Refused("igraph's spinglass refuses a disconnected network")
    m = g.ecount()
    simple = e.get("null_model") == "simple"
    gamma = float(e.get("gamma", 1.0))
    p = 2.0 * m / (fx.n * (fx.n - 1))
    sq = sum(k * k for k in g.degree())
    counts: Counter = Counter()
    first: dict = {}
    for seed in range(50):
        random.seed(seed)
        if simple:
            memb = g.community_spinglass(update_rule="simple", gamma=gamma).membership
            inside = sum(1 for a, b in g.get_edgelist() if memb[a] == memb[b])
            pairs = sum(c * (c - 1) / 2 for c in Counter(memb).values())
            h = -(inside - gamma * p * pairs)
        else:
            memb = g.community_spinglass(gamma=gamma).membership
            h = -(m * g.modularity(memb) + sq / (4.0 * m))
        key = round(h, 9)
        counts[key] += 1
        first.setdefault(key, h)
    top = max(counts.values())
    return [float(first[min(k for k, c in counts.items() if c == top)])]


def edge_clustering(g):
    """The edge clustering coefficient (Radicchi et al. 2004) of each edge of the simple
    undirected graph g, (triangles through the edge + 1) / min(k_u - 1, k_v - 1), infinite
    where an end has degree 1. Used only to list the distances at which igraph's partition
    can change; the lengths igraph walks are its own."""
    adj = [set(g.neighbors(v)) for v in range(g.vcount())]
    out = []
    for u, v in g.get_edgelist():
        s = min(len(adj[u]), len(adj[v])) - 1
        out.append((len(adj[u] & adj[v]) + 1) / s if s > 0 else math.inf)
    return out


def voronoi_weighted(e, fx):
    """igraph's Voronoi partition (lengths 1 / weight, which igraph divides by the ECC; weights
    for the generator search and modularity) at every radius where the partition can change,
    and the one of highest weighted modularity (the smallest such radius on a tie)."""
    if common.FIXTURES != common.HERE / "fixtures":     # a generated graph: a partition for each distinct distance,
        unit.within(fx.n, 60)                           # up to n^2 of them, takes minutes
    g = ig.Graph(n=fx.n, edges=list(zip(fx.src, fx.tgt)), directed=False)
    w = list(fx.weights)
    if min(w, default=1.0) <= 0.0:
        raise unit.Refused("a weight of 0 or below has no finite positive length 1 / w")
    lengths = [1.0 / x for x in w]
    scaled = [a / c for a, c in zip(lengths, edge_clustering(g))]
    asked, before = [], 0.0
    for d in sorted({d for row in g.distances(weights=scaled) for d in row if 0.0 < d < math.inf}):
        if d - before > d * (fx.n + 2) * 2.0 ** -52:
            asked.append(before + (d - before) / 2)
        before = d
    # past the largest distance every node a generator reaches is its own: one community per component
    asked.append(math.nextafter(math.inf, 0.0))
    best = None
    for r in asked:
        random.seed(1)
        memb = g.community_voronoi(lengths=lengths, weights=w, mode="out",
                                   radius=r).membership
        q = g.modularity(memb, weights=w)
        if best is None or q > best[0]:
            best = (q, memb)
    return canonical(best[1]) if best else None


def seed_sample(e, fx):
    """[(quality, groups)] of igraph's partition for each of Python's seeds 0..seeds-1 (unit.sample_params:
    the reference sample, then the screen blocks)."""
    g = ig.Graph(n=fx.n, edges=list(zip(fx.src, fx.tgt)), directed=False)
    w = list(fx.weights) if e.get("weighted") else None
    res = float(e.get("resolution", 1.0))
    out = []
    for seed in range(int(e["seeds"])):
        random.seed(seed)
        if e["fn"] == "leiden" and e.get("objective") == "cpm":
            cl = g.community_leiden(objective_function="CPM", weights=w, n_iterations=-1, resolution=res)
            q = cl.quality
        elif e["fn"] == "leiden":
            cl = g.community_leiden(objective_function="modularity", weights=w, n_iterations=-1,
                                    resolution=res)
            q = g.modularity(cl.membership, weights=w, resolution=res)
        elif e["fn"] == "louvain_modularity":
            cl = g.community_multilevel(weights=w, resolution=res)
            q = g.modularity(cl.membership, weights=w, resolution=res)
        elif e["fn"] == "fluid_communities":
            if int(e["k"]) > fx.n:
                raise unit.Refused("fewer nodes than communities to start")
            memb = g.community_fluid_communities(int(e["k"])).membership
            out.append((float(g.modularity(memb)),))
            continue
        elif e["fn"] == "label_propagation" and e.get("variant") in ("dominance", "retention", "fast"):
            # the variant argument of the C core's label propagation, exposed on GraphBase only
            memb = ig.GraphBase.community_label_propagation(g, weights=w, variant=e["variant"])
            out.append((float(g.modularity(memb, weights=w)), float(len(set(memb)))))
            continue
        else:
            return None
        out.append((float(q), float(len(set(cl.membership)))))
    return out


def compute(e, fx):
    if e.get("output") == "seed_sample":
        return seed_sample(e, fx)
    if e["fn"] == "voronoi" and "radius" in e and not e.get("weighted"):
        g = ig.Graph(n=fx.n, edges=list(zip(fx.src, fx.tgt)), directed=fx.directed)
        random.seed(1)
        cl = g.community_voronoi(mode=e.get("mode", "out"),
                                 radius=math.nextafter(float(e["radius"]), 0.0))
        return canonical(cl.membership)
    if e["fn"] == "voronoi" and e.get("output") == "membership" and e.get("weighted"):
        return voronoi_weighted(e, fx)
    if e["fn"] == "voronoi" and e.get("output") == "membership" and not e.get("weighted"):
        g = ig.Graph(n=fx.n, edges=list(zip(fx.src, fx.tgt)), directed=fx.directed)
        random.seed(1)
        return canonical(g.community_voronoi(mode=e.get("mode", "out")).membership)
    if e["fn"] == "leiden" and e.get("objective") in ("modularity", "cpm") and "output" not in e:
        if fx.directed:
            return None
        if not fx.src:
            raise unit.Refused("no edges: the quality is 0 / 0")
        g = ig.Graph(n=fx.n, edges=list(zip(fx.src, fx.tgt)), directed=False)
        w = list(fx.weights) if e.get("weighted") else None
        counts: Counter = Counter()
        first: dict = {}
        for seed in range(200):
            random.seed(seed)
            if e["objective"] == "cpm":
                cl = g.community_leiden(objective_function="CPM", weights=w, n_iterations=-1,
                                        resolution=float(e["resolution"]))
                q = cl.quality
            else:
                cl = g.community_leiden(objective_function="modularity", weights=w, n_iterations=-1)
                q = g.modularity(cl.membership, weights=w)
            key = round(q, 11)
            counts[key] += 1
            first.setdefault(key, q)
        top = max(counts.values())
        return [float(first[max(k for k, c in counts.items() if c == top)])]
    if e["fn"] == "spinglass" and e.get("output") == "value_and_labels":
        g = ig.Graph(n=fx.n, edges=list(zip(fx.src, fx.tgt)), directed=False).simplify()
        m = g.ecount()
        if not m or not g.is_connected():
            return unit.nothing("igraph's search is for connected networks with an edge")
        random.seed(e["seed"])
        memb = g.community_spinglass().membership
        return [-(m * g.modularity(memb) + sum(k * k for k in g.degree()) / (4.0 * m)), *memb]
    if e["fn"] == "spinglass" and "output" not in e:
        if common.FIXTURES != common.HERE / "fixtures":
            return unit.nothing("50 annealing runs, not made on a generated network: no other tool answers there")
        return spinglass_energy(e, fx)
    if e["fn"] != "optimal_modularity" or e.get("weighted"):
        return None
    if fx.n > IP_MAX_NODES:
        raise unit.Refused(f"integer program not run above {IP_MAX_NODES} nodes")
    res = float(e.get("resolution", 1.0))
    g = ig.Graph(n=fx.n, edges=list(zip(fx.src, fx.tgt)), directed=fx.directed)
    memb = cpu_limit.held(lambda: g.community_optimal_modularity(resolution=res).membership,
                          "community_optimal_modularity's integer program", fx.name)
    return [float(g.modularity(memb, resolution=res))]      # nan without edges (0 / 0), as igraph gives it


def version() -> str:
    return f"python-igraph {ig.__version__}"


def cell(variant, v, fx):
    ospec = v["oracles"].get(ORACLE)
    tags = set(fx.tags) | {"directed" if fx.directed else "undirected"}
    if (ospec is None or not applies(v, fx) or fx.name in ospec.get("undefined_on", [])
            or tags & set(ospec.get("undefined_when", []))):
        return None
    try:
        out = seed_sample(unit.sample_params(v, fx), fx) if v["params"].get("output") == "seed_sample" \
            else compute(v["params"], fx)
    except (ig.InternalError, ValueError) as x:     # igraph turns the network down; the other entries go on
        raise unit.Refused(f"igraph: {' '.join(str(x).split())[:200]}")
    if v.get("object") and out is not None:
        return objects.of_fixture(v, fx, out)       # the entry's checks of igraph's own answer
    return out


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
