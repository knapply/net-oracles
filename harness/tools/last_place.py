#!/usr/bin/env python3
"""Whether the law of a seeded search's statistic survives a change of the resolution by one unit in the last place
(the evidence of harness/randomized.md, "Statistics that rounding decides").

    python3 harness/tools/last_place.py TOOL [ENTRY...]      # TOOL: pyigraph, leidenalg, networkit, networkx
    python3 harness/tools/last_place.py table FILE...        # the verdict per entry and statistic, from such outputs

A search whose merges tie exactly is decided there by rounding, which another processor or compiler does otherwise. The
law of a statistic that follows such ties is then a property of the build and not of the method, and no candidate can be
held to it. A change of the resolution by one unit in the last place moves every tie to one side and nothing else by
more than rounding, so it shows on one machine what another build would do.

For each seeds entry with a resolution and each lane fixture the sample of the seeds 0..SEEDS-1 (environment SEEDS,
default 600) is drawn at the entry's resolution, at the next double above and at the next below. Each statistic of the two
moved samples is tested against the first with the lane's two tests (runner/layers.py two_sample; Holm at the entry's
alpha over the tool's tests of that entry). The same seeds are used, which makes the samples alike and the tests cautious:
a rejection is sure, a pass says that nothing was seen in SEEDS runs. One line per entry, fixture, statistic and side:
the test's smallest p, whether it is rejected, and the two means. Each tool runs in its own environment
(harness/oracles/envs). The tools are run as black boxes.
"""
import math
import os
import random
import sys
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [ROOT, os.path.join(ROOT, "harness", "oracles"), os.path.join(ROOT, "harness")]

HARNESS = os.path.join(ROOT, "harness")
SEEDS = int(os.environ.get("SEEDS", "600"))
COLUMNS = ("tool", "entry", "fixture", "statistic", "side", "p", "verdict", "mean", "mean_moved")


def pyigraph(n, edges, w, e):
    import igraph as ig
    g = ig.Graph(n=n, edges=edges, directed=False)

    def run(seed, res):
        random.seed(seed)
        if e["fn"] == "louvain_modularity":
            return g.community_multilevel(weights=w, resolution=res).membership
        kind = "CPM" if e.get("objective") == "cpm" else "modularity"
        return g.community_leiden(objective_function=kind, weights=w, n_iterations=-1, resolution=res).membership
    return run


def leidenalg(n, edges, w, e):
    if e["fn"] != "leiden":
        return None
    import igraph as ig
    import leidenalg as la
    g = ig.Graph(n=n, edges=edges, directed=False)
    kind = la.CPMVertexPartition if e.get("objective") == "cpm" else la.RBConfigurationVertexPartition
    return lambda seed, res: la.find_partition(g, kind, weights=w, resolution_parameter=res, n_iterations=-1, seed=seed).membership


def networkit(n, edges, w, e):
    if e["fn"] != "leiden" or e.get("objective") != "modularity":
        return None
    import networkit as nk
    from communities_networkit_oracle import ITERATIONS
    nk.setNumberOfThreads(1)
    g = nk.Graph(n, weighted=w is not None)
    for i, (a, b) in enumerate(edges):
        g.addEdge(a, b, *([] if w is None else [w[i]]))

    def run(seed, res):
        nk.setSeed(seed, False)
        alg = nk.community.ParallelLeiden(g, randomize=True, iterations=ITERATIONS, gamma=res)
        alg.run()
        return alg.getPartition().getVector()
    return run


def networkx(n, edges, w, e):
    import networkx as nx
    g = nx.Graph()
    g.add_nodes_from(range(n))
    for i, (a, b) in enumerate(edges):
        g.add_edge(a, b, weight=1.0 if w is None else w[i])
    if e["fn"] == "louvain_modularity":
        def find(seed, res):
            return nx.community.louvain_communities(g, weight="weight", resolution=res, seed=seed)
    else:
        def find(seed, res):
            return nx.community.leiden_communities(g, weight="weight", resolution=res, seed=seed,
                                                   metric="cpm" if e.get("objective") == "cpm" else "modularity")

    def run(seed, res):
        lab = [0] * n
        for c, group in enumerate(find(seed, res)):
            for v in group:
                lab[v] = c
        return lab
    return run


TOOLS = {"pyigraph": pyigraph, "leidenalg": leidenalg, "networkit": networkit, "networkx": networkx}


def rows_of(tool, key, spec, seeds=SEEDS):
    from runner import layers, objects, randomized
    r, e = spec["randomized"], spec["params"]
    res, tests, rows = float(e["resolution"]), [], []
    for gid, fx in sorted(randomized.lane_fixtures(HARNESS, spec).items()):
        g = layers.SimpleGraph.from_objects_graph(
            objects.Graph.from_csv(fx["path"], fx["n"], fx["directed"], fx["weighted"]), bool(r.get("weighted")))
        with open(fx["path"], encoding="utf-8") as f:
            lines = [x.split(",") for x in f.read().split()[1:]]
        edges = [(int(x[0]), int(x[1])) for x in lines]
        w = [float(x[2]) for x in lines] if r.get("weighted") else None
        run = TOOLS[tool](fx["n"], edges, w, e) if edges else None
        if run is None:
            continue
        known = {}

        def sample(at):
            out = defaultdict(list)
            for s in range(seeds):
                lab = tuple(float(x) for x in run(s, at))
                if lab not in known:
                    known[lab] = [layers.statistic(name, g, lab, r) for name in r["statistics"]]
                for name, x in zip(r["statistics"], known[lab]):
                    out[name].append(x)
            return out
        here = sample(res)
        for side, at in (("above", math.nextafter(res, math.inf)), ("below", math.nextafter(res, 0.0))):
            moved = sample(at)
            for name in r["statistics"]:
                k = len(rows)
                rows.append([tool, key, gid, name, side, 1.0, "survives", sum(here[name]) / seeds, sum(moved[name]) / seeds])
                tests += [(k, p) for _test, _x, p in layers.two_sample(here[name], moved[name])]
    for (k, p), bad in zip(tests, layers.holm([p for _k, p in tests], float(r["alpha"]), len(tests))):
        rows[k][5] = min(rows[k][5], p)
        if bad:
            rows[k][6] = "decided by rounding"
    return rows


def table(paths):
    seen = defaultdict(lambda: defaultdict(set))
    count = defaultdict(set)
    for path in paths:
        with open(path, encoding="utf-8") as f:
            for line in f.read().splitlines()[1:]:
                x = dict(zip(COLUMNS, line.split("\t")))
                k = (x["entry"], x["statistic"])
                count[k, x["tool"]].add(x["fixture"])
                seen[k][x["tool"]] |= {x["fixture"]} if x["verdict"] != "survives" else set()
    print("entry\tstatistic\ttool\tfixtures\tdecided by rounding on")
    for k in sorted(seen):
        for tool in sorted(seen[k]):
            print(*k, tool, len(count[k, tool]), ", ".join(sorted(seen[k][tool])) or "none", sep="\t")


def main(argv):
    if argv[:1] == ["table"]:
        return table(argv[1:])
    if not argv or argv[0] not in TOOLS:
        raise SystemExit(__doc__)
    from runner import references as refs
    specs = {k: s for _a, k, s in refs.load_manifest(HARNESS)}
    print(*COLUMNS, sep="\t")
    for key, spec in sorted(specs.items()):
        if spec.get("compare") != "distribution" or "resolution" not in spec["params"] or (argv[1:] and key not in argv[1:]):
            continue
        if argv[0] in spec["oracles"]:
            for x in rows_of(argv[0], key, spec):
                print(*x[:5], f"{x[5]:.3g}", x[6], f"{x[7]:.8g}", f"{x[8]:.8g}", sep="\t", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
