#!/usr/bin/env python3
"""Golden values for community detection from NetworkX (Hagberg, Schult,
and Swart 2008).

- Semi-synchronous label propagation: the partition of
  `nx.community.label_propagation_communities` (deterministic) on the
  simple undirected graph.
- Partition quality: the mean modularity, over seeds 1 to `seeds`, of the
  partitions of `leiden_communities` (with the modularity metric), evaluated
  with `nx.community.modularity` on the multigraph. (Label propagation and
  fluid communities are checked by their seed samples instead, below.)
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
  seed = 1)` on connected simple graphs of at least k nodes, NA where NetworkX
  finds the network disconnected or too small (the method does not apply).
- Girvan-Newman cut: the first partition of `girvan_newman` with the asked
  number of groups (removal of the edge of highest betweenness, the first in
  edge order on ties), on connected simple graphs.
- Leiden CPM quality: the mean over seeds of the CPM quality (1/2m) sum_ij
  (A_ij - gamma) delta of `leiden_communities(metric = 'cpm', resolution =
  gamma)`. NetworkX's undirected CPM is sum_C E_C - gamma n_C^2 / 2 (its
  docstring prints the directed n_C^2), the same objective at the same gamma.
- Louvain modularity (louvain_modularity*, without a seed sample): NetworkX's
  modularity at the entry's resolution of its own Louvain partition
  (`louvain_communities(seed = 1)`) of the fixture's network, loops and
  parallel edges kept; the definition oracle (groups_definition_oracle.py)
  recomputes the same partition's modularity exactly.
- Partition comparison: NetworkX has none of these measures, so none are
  written.
- Seed samples (the randomized lane, harness/randomized.md): for each seed
  0..N-1 (the entry's `seeds`), one line `quality groups` of NetworkX's
  partition of the simple graph (written only on simple graphs with positive
  weights, as the manifest declares): `louvain_communities` and
  `leiden_communities` (modularity or CPM) at the entry's resolution,
  `asyn_lpa_communities` (the retention rule: a node keeps a dominant
  label, and the run stops after a sweep without change),
  `fast_label_propagation_communities`, and `asyn_fluidc` with the entry's k
  (one line, the modularity, on connected graphs only). The quality is
  `nx.community.modularity` at the entry's resolution, or for CPM (1/2m)
  sum_ij (A_ij - gamma) delta (cpm_quality); groups is the number of groups.

    python3 oracles/communities_networkx_oracle.py
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import networkx as nx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import NA  # noqa: E402
import unit  # noqa: E402

ORACLE = "networkx"
AREA = None
MEASURES = {"label_propagation", "fluid_communities", "leiden", "girvan_newman_cut", "louvain_modularity"}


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
        return [math.nan]  # modularity of a network without edges is 0 / 0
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
        return math.nan  # (1/2m) of an empty sum: 0 / 0
    lab = labels_of(groups, fx.n)
    inside = sum(lab[a] == lab[b] for a, b in zip(fx.src, fx.tgt))
    sizes = [len(c) for c in groups]
    return (2 * inside - gamma * sum(x * x for x in sizes)) / (2 * m)


def seed_sample(e, fx):
    """[(quality, groups)] of NetworkX's partition for each seed 0..seeds-1 (unit.sample_params: the reference
    sample, then the screen blocks)."""
    weighted = bool(e.get("weighted"))
    weight = "weight" if weighted else None
    g = simple(fx, weighted)
    res = float(e.get("resolution", 1.0))
    out = []
    for s in range(int(e["seeds"])):
        if e["fn"] == "louvain_modularity":
            groups = nx.community.louvain_communities(g, weight=weight, resolution=res, seed=s)
        elif e["fn"] == "leiden":
            metric = "cpm" if e.get("objective") == "cpm" else "modularity"
            groups = nx.community.leiden_communities(g, weight=weight, resolution=res, seed=s, metric=metric)
        elif e["fn"] == "label_propagation" and e.get("variant") == "retention":
            groups = nx.community.asyn_lpa_communities(g, weight=weight, seed=s)
        elif e["fn"] == "label_propagation" and e.get("variant") == "fast":
            groups = nx.community.fast_label_propagation_communities(g, weight=weight, seed=s)
        elif e["fn"] == "fluid_communities":
            if int(e["k"]) > fx.n:
                raise unit.Refused("fewer nodes than communities to start")
            groups = [set(c) for c in nx.community.asyn_fluidc(g, int(e["k"]), seed=s)]
            out.append((float(nx.community.modularity(g, groups)),))
            continue
        else:
            return None
        groups = [set(c) for c in groups]
        if e.get("objective") == "cpm":
            q = cpm_quality(fx, groups, res)
        else:
            q = nx.community.modularity(g, groups, weight=weight, resolution=res)
        out.append((float(q), float(len(groups))))
    return out


def compute(spec: dict, fx):
    e = spec["params"]
    fn = e["fn"]
    if e.get("output") == "seed_sample":
        return seed_sample(unit.sample_params(spec, fx), fx)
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
            groups = nx.community.label_propagation_communities(multigraph(fx))
            return labels_of(groups, fx.n)
        return None
    if fn == "fluid_communities" and e.get("output") == "groups":
        try:
            return [len(list(nx.community.asyn_fluidc(simple(fx), e["k"], seed=1)))]
        except nx.NetworkXException:
            return [NA]     # NetworkX's own answer: "Fluid Communities require connected Graphs.",
            #                 "k cannot be bigger than the number of nodes."
    if fn == "louvain_modularity" and "output" not in e:
        # layer (a) of the randomized lane on NetworkX's own partition: its Louvain partition with
        # seed 1 of the fixture's network (loops and parallel edges kept), and NetworkX's modularity
        # of it at the entry's resolution (0 without edges, as NetworkX returns it)
        g = multigraph(fx)
        res = float(e.get("resolution", 1.0))
        groups = [set(c) for c in nx.community.louvain_communities(g, weight=weight, resolution=res, seed=1)]
        return [float(nx.community.modularity(g, groups, weight=weight, resolution=res))]
    if fn == "leiden" and e.get("output") == "mean_quality" \
            and e.get("objective", "modularity") == "modularity":
        g = multigraph(fx)

        def run(s):
            return nx.community.leiden_communities(g, weight=weight, seed=s,
                                                   metric="modularity",
                                                   resolution=e.get("resolution", 1.0))
        return mean_modularity(fx, run, e["seeds"], weighted)
    if fn == "leiden" and e.get("output") == "mean_quality" and e.get("objective") == "cpm":
        g = multigraph(fx)
        if not fx.src:
            return [math.nan]  # no edge: the quality is 0 / 0
        gamma = e["resolution"]
        qs = [cpm_quality(fx, [set(c) for c in nx.community.leiden_communities(
            g, weight=None, seed=s, metric="cpm", resolution=gamma)], gamma)
            for s in range(1, e["seeds"] + 1)]
        return [sum(qs) / len(qs)]
    return None


def version() -> str:
    return f"networkx {nx.__version__}"


def cell(variant, spec, fx):
    if spec["params"]["fn"] not in MEASURES:
        return None
    if fx.name in spec["oracles"][ORACLE].get("undefined_on", []):
        return None
    if spec["params"].get("output") == "seed_sample" and unit.declared_undefined(spec["oracles"][ORACLE], fx):
        return None
    return compute(spec, fx)


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
