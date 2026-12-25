#!/usr/bin/env python3
# oracle-env: leidenalg
"""The Leiden method from leidenalg (Traag, Waltman and van Eck 2019, the
authors' own implementation; GPL-3.0, run as a black box through its public API, its source
never read).

- Seed samples for the randomized lane (harness/randomized.md): for each seed 0..N-1 (the entry's
`seeds`), one line `quality groups` of the partition

    leidenalg.find_partition(graph, ModularityVertexPartition or CPMVertexPartition,
                             weights, resolution_parameter, n_iterations = -1, seed = s)

on the fixture's graph (nodes 0..n - 1, the edges in file order, with the edge weights when the
entry is weighted), iterated until an iteration changes nothing (n_iterations = -1), as
python-igraph's community_leiden is in the same entries. Written only on simple graphs with
positive weights, as the manifest declares. The quality is leidenalg's own: quality() of the
partition, which is the modularity for ModularityVertexPartition and, for CPMVertexPartition,
sum_{i != j} (A_ij - gamma) delta(c_i, c_j) = 2 (W - gamma sum_c n_c (n_c - 1) / 2), the diagonal
left out (node sizes 1; karate at 0.1: 86.2 where python-igraph's sum with the diagonal is 82.8).
The two differ by the constant gamma n, so they rank partitions alike; the value written is
python-igraph's scale, (quality() - gamma n) / 2m = (1/2m) sum_ij (A_ij - gamma) delta, the
diagonal included. groups is the number of groups. leidenalg's modularity takes no resolution
parameter (RBConfigurationVertexPartition does): the entries ask for resolution 1.
- leiden_quality: the mean over seeds 1..20 of the modularity (quality()) of
  find_partition(ModularityVertexPartition, n_iterations = -1, seed = s) on the fixture's graph as
  it is (self-loops and parallel edges kept), the mean R igraph's side of the entry takes over
  set.seed(1..20). Not written without an edge (modularity is 0 / 0).
- The seed-1 entries (leiden_modularity, leiden_modularity_weighted, leiden_cpm): the quality, on
  the scale above, of the outcome most of the seeds 0..199 reach with n_iterations = -1 (the larger
  on a tie in counts, values within 1e-11 counted as one), as python-igraph's side of the same
  entries is written, on the fixtures the manifest lists (`only_on`: where that outcome is
  settled), simple graphs with positive weights only.
- leiden_cpm_quality: the same mean for find_partition(CPMVertexPartition, resolution_parameter), its
  value (1/2m) sum_ij (A_ij - gamma) delta taken from the membership, a self-loop counted as A_ii = 2; NaN
  without an edge (0 / 0), as in the entry's other sides.

    ~/oracle-envs/leidenalg/bin/python oracles/communities_leidenalg_oracle.py
"""

from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

try:
    import igraph as ig
    import leidenalg as la
except ImportError:  # the tool is not installed here
    print("leidenalg is not installed")
    sys.exit(3)

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import applies  # noqa: E402
import unit  # noqa: E402

ORACLE = "leidenalg"
AREA = "communities"
MODE_SEEDS = 200


def mean_quality(e, fx):
    """The mean over seeds 1..seeds of leidenalg's modularity, or of the CPM quality (n_iterations = -1) on the fixture's
    graph as it is (self-loops and parallel edges kept, as R igraph's cluster_leiden takes it)."""
    g = ig.Graph(n=fx.n, edges=list(zip(fx.src, fx.tgt)), directed=False)
    if e.get("objective") == "cpm":
        res, qs = float(e["resolution"]), []
        for s in range(1, int(e["seeds"]) + 1):
            lab = la.find_partition(g, la.CPMVertexPartition, resolution_parameter=res, n_iterations=-1,
                                    seed=s).membership
            inside = sum(lab[a] == lab[b] for a, b in zip(fx.src, fx.tgt))
            total = 2 * inside - res * sum(lab.count(c) ** 2 for c in set(lab))
            qs.append(total / (2 * g.ecount()) if g.ecount() else float("nan"))
        return [float(sum(qs) / len(qs))]
    qs = [la.find_partition(g, la.ModularityVertexPartition, n_iterations=-1, seed=s).quality()
          for s in range(1, int(e["seeds"]) + 1)]
    return [float(sum(qs) / len(qs))]


def simple_positive(fx, weighted):
    """Whether the fixture is a simple graph with an edge and, when weighted, positive weights."""
    if not fx.src or any(a == b for a, b in zip(fx.src, fx.tgt)):
        return False
    if len({(min(a, b), max(a, b)) for a, b in zip(fx.src, fx.tgt)}) != len(fx.src):
        return False
    return not weighted or min(float(x) for x in fx.weights) > 0


def partitions(e, fx, seeds):
    """[(quality, groups)] of leidenalg's partition for each seed (python-igraph's scale), or None
    for an objective leidenalg does not have."""
    g = ig.Graph(n=fx.n, edges=list(zip(fx.src, fx.tgt)), directed=False)
    w = [float(x) for x in fx.weights] if e.get("weighted") else None
    two_m = 2.0 * (sum(w) if w is not None else g.ecount())
    res = float(e.get("resolution", 1.0))
    out = []
    for seed in seeds:
        if e.get("objective") == "cpm":
            p = la.find_partition(g, la.CPMVertexPartition, weights=w, resolution_parameter=res,
                                  n_iterations=-1, seed=seed)
            q = (p.quality() - res * fx.n) / two_m
        elif e.get("objective") == "modularity" and res == 1.0:
            p = la.find_partition(g, la.ModularityVertexPartition, weights=w, n_iterations=-1, seed=seed)
            q = p.quality()
        else:
            return None
        out.append((float(q), float(len(set(p.membership)))))
    return out


def seed_sample(e, fx):
    """[(quality, groups)] of leidenalg's partition for each seed 0..seeds-1 (unit.sample_params: the
    reference sample, then the screen blocks)."""
    return partitions(e, fx, range(int(e["seeds"])))


def most_frequent(e, fx):
    """The quality of the outcome most of the seeds 0..MODE_SEEDS-1 reach (the larger on a tie in
    counts; values within 1e-11 are one)."""
    if not simple_positive(fx, bool(e.get("weighted"))):
        return None
    sample = partitions(e, fx, range(MODE_SEEDS))
    if sample is None:
        return None
    counts: Counter = Counter()
    first: dict = {}
    for q, _groups in sample:
        key = round(q, 11)
        counts[key] += 1
        first.setdefault(key, q)
    top = max(counts.values())
    return [float(first[max(k for k, c in counts.items() if c == top)])]


def version() -> str:
    return f"leidenalg {la.version}"


def cell(variant, v, fx):
    ospec = v["oracles"].get(ORACLE)
    tags = set(fx.tags) | {"directed" if fx.directed else "undirected"}
    if (ospec is None or not applies(v, fx) or fx.name in ospec.get("undefined_on", [])
            or tags & set(ospec.get("undefined_when", []))
            or ("only_on" in ospec and fx.name not in ospec["only_on"])):
        return None
    if fx.directed:
        return None
    e = v["params"]
    if e.get("fn") != "leiden":
        return None
    if e.get("output") == "mean_quality" and e.get("objective") in ("modularity", "cpm"):
        return mean_quality(e, fx)
    if e.get("output") == "seed_sample":
        return seed_sample(unit.sample_params(v, fx), fx)
    if "output" not in e:
        return most_frequent(e, fx)
    return None


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
