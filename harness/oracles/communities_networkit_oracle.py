#!/usr/bin/env python3
# oracle-env: networkit
"""The Leiden method from NetworKit (Staudt, Sazonovs and Meyerhenke 2016; MIT): ParallelLeiden,
a third implementation whose every answer meets what a stable Leiden iteration guarantees
(harness/randomized.md, "Leiden: three sources, judged on the guarantees and the objective").

Every run is

    nk.setNumberOfThreads(1); nk.setSeed(s, False)
    alg = nk.community.ParallelLeiden(G, randomize = True, iterations = 100, gamma = 1); alg.run()

on the fixture's graph (nodes 0..n - 1, the edges in file order, with the edge weights when the
entry is weighted): one thread, so a seed gives one answer, and `iterations` is the largest number
of Leiden runs, which a stable partition ends early (no fixture needs more than 100: the
partitions hold the guarantees on every seed, runner/tests/test_layers.py). The quality is
NetworKit's own, nk.community.Modularity().getQuality(partition, G). ParallelLeiden optimizes
modularity only (no constant Potts model), and the script answers only on simple graphs with
positive weights and at least one edge: self-loops, parallel edges, zero and negative weights
are conventions of each tool's own.

- Seed samples for the randomized lane (leiden_seeds, leiden_seeds_weighted): for each seed
  0..N-1 (the entry's `seeds`, the reference sample; on the committed corpus followed by the
  screen blocks of unit.sample_params), one line `quality groups` of the partition.
- The seed-1 entries (leiden_modularity, leiden_modularity_weighted): the modularity of the
  outcome most of the seeds 0..199 reach (the larger on a tie in counts, values within 1e-11
  counted as one), as python-igraph's side of the same entries is written, on the fixtures the
  manifest lists (`only_on`: where that outcome is settled).

    ~/oracle-envs/networkit/bin/python oracles/communities_networkit_oracle.py
"""

from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

try:
    import networkit as nk
except ImportError:  # the tool is not installed here
    print("networkit is not installed")
    sys.exit(3)

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import applies  # noqa: E402
import unit  # noqa: E402

ORACLE = "networkit"
AREA = "communities"
MODE_SEEDS = 200
ITERATIONS = 100


def lane_graph(fx, weighted):
    """The fixture as a NetworKit graph, or None off the lane: a self-loop, a parallel edge, a
    weight that is not positive, or no edge."""
    if not fx.src or any(a == b for a, b in zip(fx.src, fx.tgt)):
        return None
    if len({(min(a, b), max(a, b)) for a, b in zip(fx.src, fx.tgt)}) != len(fx.src):
        return None
    w = [float(x) for x in fx.weights] if weighted else None
    if w is not None and min(w) <= 0:
        return None
    g = nk.Graph(fx.n, weighted=weighted)
    for i, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        if weighted:
            g.addEdge(a, b, w[i])
        else:
            g.addEdge(a, b)
    return g


def runs(g, seeds):
    """(modularity, groups) of ParallelLeiden's partition for each seed."""
    nk.setNumberOfThreads(1)
    out = []
    for s in seeds:
        nk.setSeed(s, False)
        alg = nk.community.ParallelLeiden(g, randomize=True, iterations=ITERATIONS, gamma=1.0)
        alg.run()
        p = alg.getPartition()
        out.append((float(nk.community.Modularity().getQuality(p, g)), float(p.numberOfSubsets())))
    return out


def most_frequent(qualities):
    """The quality most seeds reach (the larger on a tie in counts; values within 1e-11 are one)."""
    counts: Counter = Counter()
    first: dict = {}
    for q in qualities:
        key = round(q, 11)
        counts[key] += 1
        first.setdefault(key, q)
    top = max(counts.values())
    return float(first[max(k for k, c in counts.items() if c == top)])


def compute(v, fx):
    e = v["params"]
    if e.get("fn") != "leiden" or e.get("objective") != "modularity" or float(e.get("resolution", 1.0)) != 1.0:
        return None
    if e.get("output") not in (None, "seed_sample"):
        return None
    g = lane_graph(fx, bool(e.get("weighted")))
    if g is None:
        return None
    if e.get("output") == "seed_sample":
        return runs(g, range(int(unit.sample_params(v, fx)["seeds"])))
    return [most_frequent([q for q, _k in runs(g, range(MODE_SEEDS))])]


def version() -> str:
    return f"networkit {nk.__version__}"


def cell(variant, v, fx):
    ospec = v["oracles"].get(ORACLE)
    tags = set(fx.tags) | {"directed" if fx.directed else "undirected"}
    if (ospec is None or not applies(v, fx) or fx.name in ospec.get("undefined_on", [])
            or tags & set(ospec.get("undefined_when", []))
            or ("only_on" in ospec and fx.name not in ospec["only_on"])):
        return None
    if fx.directed:
        return None
    return compute(v, fx)


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
