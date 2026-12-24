"""Objects of other lineages for the object checks (runner/objects.py), one per (entry, fixture) of
the corpus where the entry has a reference: NetworkX's maximal independent sets, greedy and
equitable colourings, clique_removal sets and label propagation partitions, and igraph's
feedback arc and vertex sets and Leiden partitions, each built exactly as the entry's own oracle
builds the object it checks (harness/oracles/*_networkx_oracle.py,
graph_theory_pyigraph_oracle.py; the Leiden call is communities_pyigraph_oracle.py's). NetworkX's
maximum flows, threshold creation orders, tours, seeded Louvain, Leiden, label propagation and fluid communities are
built as graph_theory_networkx_oracle.py, community_nx_networkx_oracle.py and
communities_networkx_oracle.py build them. JGraphT's matchings and Held-Karp tours are the ones its
own driver checks, written by it when it is given a third argument:

    javac -d CLASSES -cp JARS harness/oracles/system/jgrapht/Oracle.java
    java -cp JARS:CLASSES Oracle harness/fixtures OUT objects
    python3 -m runner.tests.object_cases [OUT] > NEW; mv NEW runner/tests/data/object_cases.json

(JARS: the three jars harness/oracles/jgrapht_oracle.py names, pinned in harness/tools/locks/
downloads.txt). Without OUT the recorded JGraphT objects are kept.

The recorded file is what runner/tests/test_objects.py reads (igraph is not installed where the
runner's tests run); its header names the library versions that wrote it. NetworkX is installed
there, and the test also rebuilds the NetworkX objects live and holds them to the recorded ones.
"""
import json
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HARNESS = os.path.join(REPO, "harness")

ENTRIES = ("mis_check", "color_independent_set_valid", "color_smallest_last_valid", "color_largest_first_valid",
           "color_saturation_largest_first_valid", "st_coloring_valid",
           "ap_clique_removal_valid", "label_prop_fixed_point", "label_prop_fixed_point_fast",
           "label_prop_fixed_point_retention", "label_prop_fixed_point_semisync",
           "label_prop_fixed_point_weighted", "gt_fas_valid", "gt_fas_eades_valid", "gt_fas_eades_bound",
           "gt_fvs_valid", "leiden_connected", "leiden_connected_cpm")
NX_ENTRIES = ENTRIES[:12]
NX_ANSWERS = ("gt_threshold_valid", "gt_tsp_heuristics_valid", "nx_seeded_labels_valid", "nx_louvain_seeded_valid",
              "nx_leiden_seeded_valid", "fluid_groups", "flow_max_flow_valid", "flow_max_flow_valid_multi")
JGRAPHT_ENTRIES = ("gt_match_valid", "gt_tsp_exact_valid")
JGRAPHT_VERSION = "1.5.2"
CASES = os.path.join(REPO, "runner", "tests", "data", "object_cases.json")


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


def _oracle(name):
    """A NetworkX oracle script of the harness as a module: its own graph builders are used, so the
    object is the one the script checks."""
    import importlib
    for d in (HARNESS, os.path.join(HARNESS, "oracles")):
        if d not in sys.path:
            sys.path.insert(0, d)
    return importlib.import_module(name)


def nx_answer(entry, fx):
    """NetworkX's answer for an entry of NX_ANSWERS as the entry's `object` describes it, None where
    NetworkX has none (NA in its reference)."""
    import random

    import networkx as nx
    com = nx.community
    if entry == "gt_threshold_valid":
        from networkx.algorithms import threshold
        g = _oracle("graph_theory_networkx_oracle").simple_undirected(fx)
        order = threshold.creation_sequence(dict(g.degree()), with_labels=True)
        return None if order is None else [(v, int(kind == "d")) for v, kind in order]
    if entry == "gt_tsp_heuristics_valid":
        m = _oracle("graph_theory_networkx_oracle")
        if fx.n < 3 or "negative_weights" in fx.tags:
            return None
        gg = m.closure(fx)
        apx = nx.approximation
        try:
            tours = [apx.christofides(gg, weight="weight"), apx.greedy_tsp(gg, weight="weight", source=0),
                     apx.greedy_tsp(gg, weight="weight", source=fx.n - 1),
                     apx.simulated_annealing_tsp(gg, "greedy", weight="weight", source=0, seed=7),
                     apx.threshold_accepting_tsp(gg, "greedy", weight="weight", source=0, seed=7)]
        except nx.NetworkXError:
            return None
        return [x for t in map(m.rotate, tours) for x in [m.length(gg, t)] + t]
    if entry.startswith("flow_max_flow_valid"):
        m = _oracle("flow_networkx_oracle")
        problem = m.problem(fx, entry.endswith("_multi"))
        if problem is None or "negative_weights" in fx.tags:
            return None
        s, t, cap, _cost = problem
        g, src, snk = m.with_terminals(m.flow_graph(fx, cap), s, t)
        value, flow = nx.maximum_flow(g, src, snk, capacity="capacity")
        lines = [value]
        for a, c, w in zip(fx.src, fx.tgt, cap):          # parallel edges are one in NetworkX's graph: filled in turn
            f = 0.0
            if a != c:
                net = flow[a][c] - (0 if fx.directed else flow[c][a])
                f = max(-w, min(w, net))
                flow[a][c] -= f
            lines.append(f)
        return lines
    if entry == "fluid_groups":
        g = _simple(nx, fx)
        try:
            groups = list(com.asyn_fluidc(g, 3, seed=1))
        except nx.NetworkXException:
            return None
        where = {v: i for i, c in enumerate(groups) for v in c}
        return [where[v] for v in range(fx.n)]
    m = _oracle("community_nx_networkx_oracle")
    if entry == "nx_seeded_labels_valid":
        a, f, c = m._seeded_runs(fx)
        return [(a[v], f[v], None if c is None else c[v]) for v in range(fx.n)]
    g = m.simple(fx)
    if entry == "nx_louvain_seeded_valid":
        return [tuple(sorted(c)) for c in com.louvain_communities(g, seed=random.Random(7))]
    if entry == "nx_leiden_seeded_valid":
        return [(k,) + tuple(sorted(c)) for k, metric in enumerate(("cpm", "modularity"))
                for c in com.leiden_communities(g, seed=random.Random(7), metric=metric)]
    return None


def jgrapht_cases(out, fixtures):
    """The JGraphT cases: read from the driver's output directory `out`, or the recorded ones."""
    if not out:
        with open(CASES) as f:
            return [c for c in json.load(f)["cases"] if c["source"] == "jgrapht"]
    cases = []
    for entry in JGRAPHT_ENTRIES:
        for fx in fixtures:
            p = os.path.join(out, fx.name, entry + ".object.csv")
            if os.path.isfile(p):
                with open(p) as f:
                    cases.append({"entry": entry, "fixture": fx.name, "source": "jgrapht",
                                  "lines": [float(x) for x in f.read().split()[1:]]})
    return cases


def nx_object(entry, fx):
    """The object NetworkX gives for `entry` on fixture `fx` (its lines), or None where the entry's
    NetworkX oracle has none."""
    import networkx as nx
    if entry in NX_ANSWERS:
        return nx_answer(entry, fx)
    apx = nx.algorithms.approximation
    sorted_graph = nx.Graph()
    sorted_graph.add_nodes_from(range(fx.n))
    sorted_graph.add_edges_from(sorted({(min(a, b), max(a, b)) for a, b in zip(fx.src, fx.tgt) if a != b}))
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


def build(manifest, jgrapht=None):
    """{"versions": ..., "cases": [{entry, fixture, source, lines}]} over the fixtures each entry
    applies to."""
    import networkx as nx
    import igraph as ig
    common, fixtures = _fixtures()
    cases = []
    for entry in ENTRIES + NX_ANSWERS:
        spec = manifest[entry]
        for fx in fixtures:
            kind = spec.get("applies_to", "any")
            if (kind == "directed" and not fx.directed) or (kind == "undirected" and fx.directed):
                continue
            if spec.get("requires_weights") and not fx.weighted:
                continue
            if any(fx.name in (o or {}).get("undefined_on", []) for o in spec["oracles"].values()):
                continue
            src = "networkx" if entry in NX_ENTRIES + NX_ANSWERS else "igraph"
            obj = nx_object(entry, fx) if src == "networkx" else ig_object(entry, fx)
            if obj is not None:
                cases.append({"entry": entry, "fixture": fx.name, "source": src, "lines": _jsonable(obj)})
    cases += jgrapht_cases(jgrapht, fixtures)
    return {"versions": {"networkx": nx.__version__, "igraph": ig.__version__, "jgrapht": JGRAPHT_VERSION},
            "cases": cases}


def main():
    sys.path.insert(0, HARNESS)
    import common
    data = build(common.load_manifest(), sys.argv[1] if len(sys.argv) > 1 else None)
    json.dump(data, sys.stdout, sort_keys=True, separators=(",", ":"))
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
