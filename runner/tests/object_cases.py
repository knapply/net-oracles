"""Objects of other lineages for the object checks (runner/objects.py), one per (entry, fixture) of
the corpus where the entry has a reference: NetworkX's spanning forests (Prim), maximal independent sets, greedy and
equitable colourings, clique_removal sets and label propagation partitions, and igraph's
feedback arc and vertex sets and Leiden partitions, each built exactly as the entry's own oracle
builds the object it checks (harness/oracles/*_networkx_oracle.py,
graph_theory_pyigraph_oracle.py; the Leiden call is communities_pyigraph_oracle.py's).

    python3 -m runner.tests.object_cases > runner/tests/data/object_cases.json

The recorded file is what runner/tests/test_objects.py reads (igraph is not installed where the
runner's tests run); its header names the library versions that wrote it. NetworkX is installed
there, and the test also rebuilds the NetworkX objects live and holds them to the recorded ones.
"""
import json
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HARNESS = os.path.join(REPO, "harness")

ENTRIES = ("tree_mst_forest", "mis_check", "color_independent_set_valid", "color_smallest_last_valid", "st_coloring_valid",
           "ap_clique_removal_valid", "label_prop_fixed_point", "label_prop_fixed_point_fast",
           "label_prop_fixed_point_retention", "label_prop_fixed_point_semisync",
           "label_prop_fixed_point_weighted", "gt_fas_valid", "gt_fas_eades_valid", "gt_fas_eades_bound",
           "gt_fvs_valid", "leiden_connected", "leiden_connected_cpm")
NX_ENTRIES = ENTRIES[:11]


def _fixtures():
    sys.path.insert(0, HARNESS)
    import common
    return common, [common.load_fixture(n) for n in common.fixture_names()]


def _simple(nx, fx, weighted=False):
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


def nx_object(entry, fx):
    """The object NetworkX gives for `entry` on fixture `fx` (its lines), or None where the entry's
    NetworkX oracle has none."""
    import networkx as nx
    apx = nx.algorithms.approximation
    sorted_graph = nx.Graph()
    sorted_graph.add_nodes_from(range(fx.n))
    sorted_graph.add_edges_from(sorted({(min(a, b), max(a, b)) for a, b in zip(fx.src, fx.tgt) if a != b}))
    if entry == "tree_mst_forest":
        g = nx.MultiGraph()
        g.add_nodes_from(range(fx.n))
        for i, (a, b) in enumerate(zip(fx.src, fx.tgt)):
            g.add_edge(a, b, weight=fx.weights[i] if fx.weighted else 1.0)
        return [(u, v, d["weight"]) for u, v, _k, d in
                nx.minimum_spanning_edges(g, algorithm="prim", keys=True, data=True)]
    if entry == "mis_check":
        g = nx.Graph()
        g.add_nodes_from(range(fx.n))
        g.add_edges_from((a, b) for a, b in zip(fx.src, fx.tgt))
        looped = {a for a, b in zip(fx.src, fx.tgt) if a == b}
        start = [v for v in range(fx.n) if v not in looped][:1]
        return sorted(nx.maximal_independent_set(g, start, seed=11))
    if entry.startswith("color_") and entry.endswith("_valid"):
        strategy = entry[len("color_"):-len("_valid")]
        c = nx.greedy_color(sorted_graph, strategy=strategy)
        return [c[v] for v in range(fx.n)]
    if entry == "st_coloring_valid":
        g = sorted_graph
        big = max((d for _, d in g.degree), default=0)
        cols = [nx.greedy_color(g, "largest_first"), nx.greedy_color(g, "largest_first", interchange=True),
                nx.greedy_color(g, "DSATUR"), nx.equitable_color(g, big + 1), nx.equitable_color(g, big + 3)]
        return [c[v] for c in cols for v in range(fx.n)]
    if entry == "ap_clique_removal_valid":
        iset, cliques = apx.clique_removal(sorted_graph)
        return [tuple(sorted(iset))] + [tuple(sorted(c)) for c in cliques]
    if entry.startswith("label_prop_fixed_point"):
        if fx.n == 0:
            return None
        weighted = entry.endswith("_weighted")
        g = _simple(nx, fx, weighted)
        weight = "weight" if weighted else None
        if entry in ("label_prop_fixed_point", "label_prop_fixed_point_retention", "label_prop_fixed_point_weighted"):
            groups = nx.community.asyn_lpa_communities(g, weight=weight, seed=1)
        elif entry == "label_prop_fixed_point_fast":
            groups = nx.community.fast_label_propagation_communities(g, weight=weight, seed=1)
        else:
            groups = nx.community.label_propagation_communities(g)
        lab = [0] * fx.n
        for c, members in enumerate(groups):
            for v in members:
                lab[v] = c
        return lab
    return None


def ig_object(entry, fx):
    """igraph's object for a feedback entry (its lines), as graph_theory_pyigraph_oracle.py
    builds it."""
    import igraph as ig

    def fas(g, method):
        try:
            return g.feedback_arc_set(method=method)
        except TypeError:
            return g.feedback_arc_set(algo=method)
    if entry.startswith("leiden_connected"):
        # igraph's Leiden partition, called as communities_pyigraph_oracle.py calls it (seed 1)
        import random
        if fx.n == 0:
            return None
        h = ig.Graph(n=fx.n, edges=list(zip(fx.src, fx.tgt)), directed=False)
        random.seed(1)
        if entry.endswith("_cpm"):
            cl = h.community_leiden(objective_function="CPM", n_iterations=-1, resolution=0.05)
        else:
            cl = h.community_leiden(objective_function="modularity", n_iterations=-1)
        return list(cl.membership)
    g = ig.Graph(n=fx.n, edges=list(zip(fx.src, fx.tgt)), directed=fx.directed)
    if entry == "gt_fas_valid":
        return sorted(fas(g, "ip"))
    if entry == "gt_fas_eades_valid":
        return sorted(fas(g, "eades"))
    if entry == "gt_fvs_valid":
        return sorted(g.feedback_vertex_set())
    if entry == "gt_fas_eades_bound":
        pairs = {(a, b) for a, b in zip(fx.src, fx.tgt) if a != b}
        arcs = sorted((a, b) for a, b in pairs if (b, a) not in pairs or a < b)
        h = ig.Graph(n=fx.n, edges=arcs, directed=True)
        return [arcs[i] for i in sorted(fas(h, "eades"))]
    return None


def _jsonable(lines):
    return [list(x) if isinstance(x, tuple) else x for x in lines]


def build(manifest):
    """{"versions": ..., "cases": [{entry, fixture, source, lines}]} over the fixtures each entry
    applies to."""
    import networkx as nx
    import igraph as ig
    common, fixtures = _fixtures()
    cases = []
    for entry in ENTRIES:
        spec = manifest[entry]
        for fx in fixtures:
            kind = spec.get("applies_to", "any")
            if (kind == "directed" and not fx.directed) or (kind == "undirected" and fx.directed):
                continue
            if spec.get("requires_weights") and not fx.weighted:
                continue
            if any(fx.name in (o or {}).get("undefined_on", []) for o in spec["oracles"].values()):
                continue
            src = "networkx" if entry in NX_ENTRIES else "igraph"
            obj = nx_object(entry, fx) if src == "networkx" else ig_object(entry, fx)
            if obj is not None:
                cases.append({"entry": entry, "fixture": fx.name, "source": src, "lines": _jsonable(obj)})
    return {"versions": {"networkx": nx.__version__, "igraph": ig.__version__}, "cases": cases}


def main():
    sys.path.insert(0, HARNESS)
    import common
    data = build(common.load_manifest())
    json.dump(data, sys.stdout, sort_keys=True, separators=(",", ":"))
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
