#!/usr/bin/env python3
"""The outcome most seeds reach, tool by tool: the evidence behind the `only_on` lists of the
seed-1 Leiden entries (leiden_modularity, leiden_modularity_weighted, leiden_cpm in
harness/manifest/communities.yaml).

    python3 harness/tools/leiden_modes.py [ENTRY ...]

For each entry and each undirected fixture with an edge it runs python-igraph's community_leiden,
leidenalg's find_partition and NetworKit's ParallelLeiden (modularity only) for seeds 0..199, as the
oracle scripts do (communities_pyigraph_oracle.py, communities_leidenalg_oracle.py,
communities_networkit_oracle.py; leidenalg and NetworKit on simple graphs with positive weights
only), and prints per tool the quality most seeds reach, its count, the count of the next outcome
and the one-sided binomial probability of a lead at least that large if the two were equally
likely (the larger count among the two, given their sum). An outcome is settled when that
probability is below 0.05; `=` marks a tool whose most frequent outcome is python-igraph's.

Not run by any job: a research tool whose output the manifest cites. Needs python-igraph,
leidenalg (GPL, run as a black box) and NetworKit.
"""
import math
import os
import random
import sys
from collections import Counter

HARNESS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HARNESS)
import common  # noqa: E402

import igraph as ig  # noqa: E402
import leidenalg as la  # noqa: E402
import networkit as nk  # noqa: E402

SEEDS = 200
ENTRIES = {"leiden_modularity": ("modularity", False, 1.0),
           "leiden_modularity_weighted": ("modularity", True, 1.0),
           "leiden_cpm": ("cpm", False, 0.1)}


def lead_p(top, nxt):
    n = top + nxt
    return sum(math.comb(n, k) for k in range(top, n + 1)) / 2 ** n


def mode(qs):
    counts, first = Counter(), {}
    for q in qs:
        key = round(q, 11)
        counts[key] += 1
        first.setdefault(key, q)
    top = max(counts.values())
    best = max(k for k, c in counts.items() if c == top)
    nxt = max([c for k, c in counts.items() if k != best], default=0)
    return first[best], top, nxt, lead_p(top, nxt)


def simple_positive(fx, weighted):
    pairs = {(min(a, b), max(a, b)) for a, b in zip(fx.src, fx.tgt)}
    return (all(a != b for a, b in zip(fx.src, fx.tgt)) and len(pairs) == len(fx.src)
            and (not weighted or min(fx.weights) > 0))


def igraph_runs(fx, objective, w, res):
    g = ig.Graph(n=fx.n, edges=list(zip(fx.src, fx.tgt)), directed=False)
    out = []
    for s in range(SEEDS):
        random.seed(s)
        if objective == "cpm":
            out.append(g.community_leiden(objective_function="CPM", weights=w, n_iterations=-1, resolution=res).quality)
        else:
            cl = g.community_leiden(objective_function="modularity", weights=w, n_iterations=-1)
            out.append(g.modularity(cl.membership, weights=w))
    return out


def leidenalg_runs(fx, objective, w, res):
    g = ig.Graph(n=fx.n, edges=list(zip(fx.src, fx.tgt)), directed=False)
    two_m = 2.0 * (sum(w) if w is not None else len(fx.src))
    out = []
    for s in range(SEEDS):
        if objective == "cpm":
            p = la.find_partition(g, la.CPMVertexPartition, resolution_parameter=res, n_iterations=-1, seed=s)
            out.append((p.quality() - res * fx.n) / two_m)
        else:
            out.append(la.find_partition(g, la.ModularityVertexPartition, weights=w, n_iterations=-1, seed=s).quality())
    return out


def networkit_runs(fx, objective, w, res):
    if objective != "modularity":
        return None
    nk.setNumberOfThreads(1)
    g = nk.Graph(fx.n, weighted=w is not None)
    for i, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        if w is not None:
            g.addEdge(a, b, w[i])
        else:
            g.addEdge(a, b)
    out = []
    for s in range(SEEDS):
        nk.setSeed(s, False)
        alg = nk.community.ParallelLeiden(g, randomize=True, iterations=100, gamma=1.0)
        alg.run()
        out.append(nk.community.Modularity().getQuality(alg.getPartition(), g))
    return out


def main():
    for entry in sys.argv[1:] or sorted(ENTRIES):
        objective, weighted, res = ENTRIES[entry]
        for name in common.fixture_names():
            fx = common.load_fixture(name)
            if fx.directed or not fx.src or (weighted and fx.weights is None):
                continue
            w = [float(x) for x in fx.weights] if weighted else None
            if w is not None and min(w) < 0:
                continue                      # igraph's modularity takes no negative weight
            line, ref = [f"{entry:27s} {name:24s}"], None
            for tool, fn in (("igraph", igraph_runs), ("leidenalg", leidenalg_runs), ("networkit", networkit_runs)):
                if tool != "igraph" and not simple_positive(fx, weighted):
                    continue
                qs = fn(fx, objective, w, res)
                if qs is None:
                    continue
                q, top, nxt, p = mode(qs)
                ref = q if tool == "igraph" else ref
                same = "=" if tool != "igraph" and round(q, 11) == round(ref, 11) else " "
                line.append(f"{tool}{same}{q:.11f} {top:3d}/{nxt:<3d} p {p:.2g}{' settled' if p < 0.05 else ''}")
            print(" | ".join(line), flush=True)


if __name__ == "__main__":
    main()
