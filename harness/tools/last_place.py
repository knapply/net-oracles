#!/usr/bin/env python3
"""Whether the law of a seeded search's statistic survives a change of the resolution by one unit in the last place
(the evidence of harness/randomized.md, "Statistics that rounding decides").

    python3 harness/tools/last_place.py TOOL [ENTRY...] > FILE     # TOOL: pyigraph, leidenalg, networkit, networkx
    python3 harness/tools/last_place.py write FILE...              # runner/catalog/last_place.tsv from all of them
    python3 harness/tools/last_place.py failures TOOL [ENTRY...]   # the seeds whose partition fails the definition

A search whose merges tie exactly is decided there by rounding, which another processor or compiler does otherwise. The
law of a statistic that follows such ties is then a property of the build and not of the method, and no candidate can be
held to it. A change of the resolution by one unit in the last place moves every tie to one side and nothing else by
more than rounding, so it shows on one machine what another build would do.

For each seeds entry with a resolution and each network of its lane the sample of the seeds 0..SEEDS-1 (environment
SEEDS, default 1200) is drawn at the entry's resolution, at the next double above and at the next below. Each statistic of
the two moved samples is tested against the first with the lane's two tests (runner/layers.py two_sample). `write` judges
them: Holm at the entry's alpha over every test of the entry, all libraries and both sides together, so that a network
is on the list by chance in one of 1/alpha entries at most; a statistic is decided by rounding on a network when any
library's test is rejected there. The same seeds are used on both sides, which makes the samples alike and the tests
cautious: a rejection is sure, a pass says that nothing was seen in SEEDS runs. Each tool runs in its own environment
(harness/oracles/envs), as a black box.
"""
import math
import os
import platform
import random
import sys
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [ROOT, os.path.join(ROOT, "harness", "oracles"), os.path.join(ROOT, "harness")]

HARNESS = os.path.join(ROOT, "harness")
SEEDS = int(os.environ.get("SEEDS", "1200"))
COLUMNS = ("entry", "network", "statistic", "tool", "side", "test", "p", "seeds", "mean", "mean_moved")
FAILURES = ("entry", "property", "network", "tool", "system", "failures", "seeds")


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


def graphs(key, spec):
    """(network, its simple graph, edges, weights) of the entry's lane."""
    from runner import layers, objects, randomized
    weighted = bool(spec["randomized"].get("weighted"))
    for gid, fx in sorted(randomized.lane_fixtures(HARNESS, spec).items()):
        g = layers.SimpleGraph.from_objects_graph(
            objects.Graph.from_csv(fx["path"], fx["n"], fx["directed"], fx["weighted"]), weighted)
        with open(fx["path"], encoding="utf-8") as f:
            lines = [x.split(",") for x in f.read().split()[1:]]
        if lines:
            yield gid, g, fx["n"], [(int(x[0]), int(x[1])) for x in lines], [float(x[2]) for x in lines] if weighted else None


def samples(tool, key, spec, seeds):
    """One line per test of a moved sample against the unmoved one."""
    from runner import layers
    r = spec["randomized"]
    res = float(spec["params"]["resolution"])
    for gid, g, n, edges, w in graphs(key, spec):
        run = TOOLS[tool](n, edges, w, spec["params"])
        if run is None:
            return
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
                for test, _x, p in layers.two_sample(here[name], moved[name]):
                    yield (key, gid, name, tool, side, test.split()[0], f"{p:.3g}", seeds,
                           f"{sum(here[name]) / seeds:.8g}", f"{sum(moved[name]) / seeds:.8g}")


def failures(tool, key, spec, seeds):
    """One line per property of the definition and network: the seeds whose partition fails it."""
    from runner import layers
    r = spec["randomized"]
    for gid, g, n, edges, w in graphs(key, spec):
        run = TOOLS[tool](n, edges, w, spec["params"])
        if run is None:
            return
        held, bad = {}, dict.fromkeys(r["properties"], 0)
        for s in range(seeds):
            lab = tuple(float(x) for x in run(s, float(spec["params"]["resolution"])))
            if lab not in held:
                held[lab] = [name for name, ok, _d in layers.property_checks(g, lab, r) if not ok]
            for name in held[lab]:
                bad[name] += 1
        for name in r["properties"]:
            yield key, name, gid, tool, platform.system() + " " + platform.machine(), bad[name], seeds


def lines(paths):
    for path in paths:
        with open(path, encoding="utf-8") as f:
            head, *rest = f.read().splitlines()
        for x in rest:
            yield dict(zip(head.split("\t"), x.split("\t")))


def written(paths):
    """The text of runner/catalog/last_place.tsv: per entry, network and statistic whether the law survives, by Holm at
    the entry's alpha over every test of the entry, all libraries and both sides together."""
    from runner import layers, randomized, references as refs, rounding
    specs = {k: s for _a, k, s in refs.load_manifest(HARNESS)}
    by_entry = defaultdict(list)
    for x in lines(paths):
        by_entry[x["entry"]].append(x)
    out = ["\t".join(rounding.LAW_COLUMNS)]
    for key, tests in sorted(by_entry.items()):
        seeds = {x["seeds"] for x in tests}
        if len(seeds) != 1:
            raise SystemExit(f"{key}: samples of {sorted(seeds)} seeds")
        alpha = float(specs[key]["randomized"]["alpha"])
        fixtures = randomized.lane_fixtures(HARNESS, specs[key])
        rejected = layers.holm([float(x["p"]) for x in tests], alpha, len(tests))
        cells = defaultdict(list)
        for x, bad in zip(tests, rejected):
            cells[x["network"], x["statistic"]].append((float(x["p"]), x, bad))
        for (gid, name), got in sorted(cells.items()):
            p, x, _bad = min(got, key=lambda t: t[0])
            who = sorted({t["tool"] for _p, t, bad in got if bad})
            out.append("\t".join(map(str, (key, gid, name, "decided by rounding" if who else "survives", f"{p:.3g}",
                                           f"{x['tool']}, {x['side']}, {x['test']}", ", ".join(who) or "-",
                                           ", ".join(sorted({t["tool"] for _p, t, _b in got})), alpha, len(tests),
                                           seeds.copy().pop(), rounding.digest(fixtures[gid]["path"])))))
    return "\n".join(out) + "\n"


def main(argv):
    if argv[:1] == ["write"]:
        from runner import rounding
        with open(rounding.LAWS, "w", encoding="utf-8") as f:
            f.write(written(argv[1:]))
        return
    what = failures if argv[:1] == ["failures"] else samples
    argv = argv[1:] if what is failures else argv
    if not argv or argv[0] not in TOOLS:
        raise SystemExit(__doc__)
    from runner import references as refs
    specs = {k: s for _a, k, s in refs.load_manifest(HARNESS)}
    print(*(FAILURES if what is failures else COLUMNS), sep="\t")
    for key, spec in sorted(specs.items()):
        if spec.get("compare") != "distribution" or "resolution" not in spec["params"] or (argv[1:] and key not in argv[1:]):
            continue
        if argv[0] in spec["oracles"]:
            for x in what(argv[0], key, spec, SEEDS):
                print(*x, sep="\t", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
