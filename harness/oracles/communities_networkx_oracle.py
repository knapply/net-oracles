#!/usr/bin/env python3
"""Golden values for community detection from NetworkX (Hagberg, Schult,
and Swart 2008).

- Semi-synchronous label propagation: the partition of
  `nx.community.label_propagation_communities` (deterministic) on the
  simple undirected graph.
- Partition quality: the mean modularity, over seeds 1 to `seeds`, of the
  partitions of `asyn_lpa_communities` (label propagation; a node keeps
  a dominant label, and the method stops after a sweep without change,
  which is the candidate's retention variant),
  `fast_label_propagation_communities`, `asyn_fluidc` (fluid
  communities), and `leiden_communities` (with the modularity metric),
  each evaluated with `nx.community.modularity` on the multigraph.
- Fixed points of label propagation (exact property): the fraction of nodes
  whose label is dominant among their neighbours (by total weight when
  weighted; a node without neighbours counts as dominant) in NetworkX's own
  partition with seed 1, on the simple graph it ran on: `asyn_lpa_communities`
  for the dominance and retention variants (it stops only when every label is
  dominant), `fast_label_propagation_communities` and
  `label_propagation_communities` for the fast and semi-synchronous ones. Any
  correct label propagation ends at a fixed point, so the value is 1; this is
  that property shown on another lineage's procedure.
- Fluid communities, number of groups: the groups of `asyn_fluidc(G, k,
  seed = 1)` on connected simple graphs of at least k nodes, -1 where NetworkX
  finds the network disconnected or too small (the method does not apply).
- Girvan-Newman cut: the first partition of `girvan_newman` with the asked
  number of groups (removal of the edge of highest betweenness, the first in
  edge order on ties), on connected simple graphs.
- Leiden CPM quality: the mean over seeds of the CPM quality (1/2m) sum_ij
  (A_ij - gamma) delta of `leiden_communities(metric = 'cpm', resolution =
  gamma)`. NetworkX's undirected CPM is sum_C E_C - gamma n_C^2 / 2 (its
  docstring prints the directed n_C^2), the same objective at the same gamma.
- Partition comparison: NetworkX has none of these measures, so none are
  written.

    python3 oracles/communities_networkx_oracle.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import networkx as nx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import (applies, fixture_names, load_fixture, load_manifest,  # noqa: E402
                    write_values, write_version)

ORACLE = "networkx"
MEASURES = {"label_propagation", "fluid_communities", "leiden", "girvan_newman_cut"}


def multigraph(fx):
    g = nx.MultiGraph()
    g.add_nodes_from(range(fx.n))
    for i, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        g.add_edge(a, b, weight=fx.weights[i] if fx.weighted else 1.0)
    return g


def simple(fx, weighted=False):
    """Simple undirected graph; with `weighted`, parallel edges add up."""
    g = nx.Graph()
    g.add_nodes_from(range(fx.n))
    for i, (a, b) in enumerate(zip(fx.src, fx.tgt)):
        if a == b:
            continue
        w = fx.weights[i] if (weighted and fx.weighted) else 1.0
        if g.has_edge(a, b):
            if weighted:
                g[a][b]["weight"] += w
        else:
            g.add_edge(a, b, weight=w)
    return g


def labels_of(groups, n):
    lab = [0] * n
    for c, members in enumerate(groups):
        for v in members:
            lab[v] = c
    return lab


def mean_modularity(fx, run, seeds, weighted):
    g = multigraph(fx)
    weight = "weight" if weighted else None
    if g.number_of_edges() == 0:
        return [-1.0]
    qs = []
    for s in range(1, seeds + 1):
        groups = [set(c) for c in run(s)]
        qs.append(nx.community.modularity(g, groups, weight=weight))
    return [sum(qs) / len(qs)]


def dominant_fraction(g, groups, weight):
    """Share of the nodes of g whose label is dominant among their neighbours."""
    lab = {v: c for c, members in enumerate(groups) for v in members}
    ok = 0
    for v in g:
        score = {}
        for u, d in g[v].items():
            if u != v:
                score[lab[u]] = score.get(lab[u], 0.0) + (d.get(weight, 1.0) if weight else 1.0)
        ok += not score or score.get(lab[v], 0.0) == max(score.values())
    return ok / g.number_of_nodes()


def cpm_quality(fx, groups, gamma):
    """(1/2m) sum_ij (A_ij - gamma) delta on the fixture's edges (a loop adds 2 to A_ii)."""
    m = len(fx.src)
    if m == 0:
        return -1.0
    lab = labels_of(groups, fx.n)
    inside = sum(lab[a] == lab[b] for a, b in zip(fx.src, fx.tgt))
    sizes = [len(c) for c in groups]
    return (2 * inside - gamma * sum(x * x for x in sizes)) / (2 * m)


def compute(spec: dict, fx):
    e = spec["params"]
    fn = e["fn"]
    weighted = e.get("weighted", False)
    weight = "weight" if weighted else None
    if fn == "girvan_newman_cut":
        g = simple(fx)
        if fx.n < e["groups"] or len(fx.src) != g.number_of_edges() or not nx.is_connected(g):
            return None
        for groups in nx.community.girvan_newman(g):
            if len(groups) == e["groups"]:
                return labels_of(groups, fx.n)
        return None
    if fn == "label_propagation":
        variant = e.get("variant", "dominance")
        output = e.get("output", "membership")
        if output == "fixed_point":
            if fx.n == 0:
                return None
            g = simple(fx, weighted)
            if variant in ("dominance", "retention"):
                groups = nx.community.asyn_lpa_communities(g, weight=weight, seed=1)
            elif variant == "fast":
                groups = nx.community.fast_label_propagation_communities(g, weight=weight, seed=1)
            else:
                groups = nx.community.label_propagation_communities(g)
            return [dominant_fraction(g, [set(c) for c in groups], weight)]
        if output == "membership" and variant == "semi_synchronous":
            groups = nx.community.label_propagation_communities(simple(fx))
            return labels_of(groups, fx.n)
        if output == "quality":
            g = simple(fx, weighted)
            if variant == "retention":
                def run(s):
                    return nx.community.asyn_lpa_communities(g, weight=weight, seed=s)
            elif variant == "fast":
                def run(s):
                    return nx.community.fast_label_propagation_communities(g, weight=weight,
                                                                           seed=s)
            else:
                return None
            return mean_modularity(fx, run, e["seeds"], weighted)
        return None
    if fn == "fluid_communities" and e.get("output") == "groups":
        g = simple(fx)
        if fx.n < e["k"] or not nx.is_connected(g):
            return [-1.0]
        return [len(list(nx.community.asyn_fluidc(g, e["k"], seed=1)))]
    if fn == "fluid_communities" and e.get("output") == "quality":
        g = simple(fx)
        if fx.n < 2 or not nx.is_connected(g) or e["k"] > fx.n:
            return [-1.0]

        def run(s):
            return nx.community.asyn_fluidc(g, e["k"], seed=s)
        return mean_modularity(fx, run, e["seeds"], False)
    if fn == "leiden" and e.get("output") == "mean_quality" \
            and e.get("objective", "modularity") == "modularity":
        g = simple(fx, weighted)

        def run(s):
            return nx.community.leiden_communities(g, weight=weight, seed=s,
                                                   metric="modularity",
                                                   resolution=e.get("resolution", 1.0))
        return mean_modularity(fx, run, e["seeds"], weighted)
    if fn == "leiden" and e.get("output") == "mean_quality" and e.get("objective") == "cpm":
        g = simple(fx)
        if g.number_of_edges() == 0:
            return [-1.0]
        gamma = e["resolution"]
        qs = [cpm_quality(fx, [set(c) for c in nx.community.leiden_communities(
            g, weight=None, seed=s, metric="cpm", resolution=gamma)], gamma)
            for s in range(1, e["seeds"] + 1)]
        return [sum(qs) / len(qs)]
    return None


def main() -> None:
    manifest = load_manifest()
    count = 0
    for name in fixture_names():
        fx = load_fixture(name)
        for variant, spec in manifest.items():
            if spec["params"]["fn"] not in MEASURES:
                continue
            if ORACLE not in spec["oracles"] or not applies(spec, fx):
                continue
            if name in spec["oracles"][ORACLE].get("undefined_on", []):
                continue
            values = compute(spec, fx)
            if values is None:
                continue
            write_values(ORACLE, name, variant, values)
            count += 1
    write_version(ORACLE, f"networkx {nx.__version__}")
    print(f"networkx (communities): wrote {count} golden files")


if __name__ == "__main__":
    main()
