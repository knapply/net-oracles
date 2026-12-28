"""Probe, never to be merged: the partitions behind the seeded searches on each platform, with their labels.

    python probe/partitions.py TOOL OUT      # TOOL: pyigraph, leidenalg, networkit, infomap

For every entry and network of the platforms run that differed: the labels of each seed, the definition's checks on each
distinct partition (runner/layers.py), the number of groups among partitions of one exact quality, and the first
numbers of the tool's own random stream where it can be asked for them."""
import hashlib
import json
import math
import platform
import random
import sys
from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "harness"), str(ROOT / "harness" / "oracles")]
import common  # noqa: E402
import unit  # noqa: E402
from runner import layers  # noqa: E402

TOOL, OUT = sys.argv[1], Path(sys.argv[2])
SEEDS = 600
UP = math.nextafter(0.1, 1)
NETS = ["davis_twomode", "florentine", "gnp_und_dense", "gnp_und_sparse", "karate", "les_miserables",
        "real_small_activsg200", "real_weights_und", "southern_women", "twomode_random", "twomode_weighted",
        "uniform_weights", "weighted_und"]


def canon(lab):
    seen = {}
    return tuple(seen.setdefault(int(c), len(seen)) for c in lab)


def tenth(fx, lab):
    inside = sum(lab[a] == lab[b] for a, b in {(min(e), max(e)) for e in zip(fx.src, fx.tgt)})
    return Fraction(20 * inside - sum(k * k for k in Counter(lab).values()), 20 * len({(min(e), max(e)) for e in zip(fx.src, fx.tgt)}))


def digest(x):
    return hashlib.sha256(json.dumps(x).encode()).hexdigest()[:12]


def searches(fx):
    """name -> (seed -> (labels, quality), objective, resolution, weighted)"""
    edges = list(zip(fx.src, fx.tgt))
    w = [float(x) for x in fx.weights] if fx.weights else None
    if w is not None and min(w) <= 0:
        w = None
    out = {}
    if TOOL == "pyigraph":
        import igraph as ig
        g = ig.Graph(n=fx.n, edges=edges, directed=False)

        def cpm(res):
            def run(s):
                random.seed(s)
                c = g.community_leiden(objective_function="CPM", weights=None, n_iterations=-1, resolution=res)
                return c.membership, c.quality
            return run

        def mod(weights):
            def run(s):
                random.seed(s)
                c = g.community_leiden(objective_function="modularity", weights=weights, n_iterations=-1, resolution=1.0)
                return c.membership, g.modularity(c.membership, weights=weights, resolution=1.0)
            return run
        out["cpm"] = (cpm(0.1), "cpm", 0.1, False)
        out["cpm_up"] = (cpm(UP), "cpm", UP, False)
        out["modularity"] = (mod(None), "modularity", 1.0, False)
        if w:
            out["modularity_weighted"] = (mod(w), "modularity", 1.0, True)
    elif TOOL == "leidenalg":
        import igraph as ig
        import leidenalg as la
        g = ig.Graph(n=fx.n, edges=edges, directed=False)

        def cpm(res):
            def run(s):
                p = la.find_partition(g, la.CPMVertexPartition, resolution_parameter=res, n_iterations=-1, seed=s)
                return p.membership, (p.quality() - res * fx.n) / (2 * g.ecount())
            return run

        def mod(s):
            p = la.find_partition(g, la.ModularityVertexPartition, n_iterations=-1, seed=s)
            return p.membership, p.quality()
        out["cpm"] = (cpm(0.1), "cpm", 0.1, False)
        out["cpm_up"] = (cpm(UP), "cpm", UP, False)
        out["modularity"] = (mod, "modularity", 1.0, False)
    elif TOOL == "networkit":
        import communities_networkit_oracle as script
        import networkit as nk

        def runs(weighted):
            g = script.lane_graph(fx, weighted)

            def run(s):
                nk.setNumberOfThreads(1)
                nk.setSeed(s, False)
                alg = nk.community.ParallelLeiden(g, randomize=True, iterations=script.ITERATIONS, gamma=1.0)
                alg.run()
                p = alg.getPartition()
                return p.getVector(), float(nk.community.Modularity().getQuality(p, g))
            return g and run
        for name, weighted in (("modularity", False), ("modularity_weighted", True)):
            if (weighted and not w) or not runs(weighted):
                continue
            out[name] = (runs(weighted), "modularity", 1.0, weighted)
    return out


def stream():
    """The first numbers of the tool's generator, through its own functions."""
    if TOOL == "pyigraph":
        import igraph as ig
        random.seed(5)
        a = [random.random() for _ in range(3)]
        random.seed(5)
        b = digest(ig.Graph.Erdos_Renyi(n=50, m=100).get_edgelist())
        random.seed(5)
        return {"python": a, "Erdos_Renyi(50, 100)": b, "permutation": digest(ig.Graph.Barabasi(60, 2).get_edgelist())}
    if TOOL == "networkit":
        import networkit as nk
        nk.setSeed(5, False)
        g = nk.Graph(1000)
        return {"randomNode": [nk.graphtools.randomNode(g) for _ in range(12)]}
    return {}


def after(run, s):
    """The generator's next number once the search is over: the same where the search drew as many numbers."""
    run(s)
    return random.random()


def leiden():
    for name in NETS:
        fx = common.load_fixture(name)
        if any(a == b for a, b in zip(fx.src, fx.tgt)):
            continue
        for what, (run, objective, res, weighted) in searches(fx).items():
            adj = layers.SimpleGraph.from_objects_graph(graph_of(name, fx), weighted)
            spec = {"objective": objective, "resolution": res, "weighted": weighted, "tol": 1e-12, "slack": 1e-10,
                    "properties": ["connected", "node_optimal", "merge_optimal", "dense"]}
            labels, held, bad, groups, equal = [], {}, Counter(), Counter(), defaultdict(Counter)
            for s in range(SEEDS):
                lab, q = run(s)
                lab = canon(lab)
                if lab not in held:
                    checks = layers.property_checks(adj, [float(x) for x in lab], spec)
                    ok, detail = layers.recompute_check(adj, [float(x) for x in lab], q, spec)
                    held[lab] = [n for n, good, _d in checks + [("recompute", ok, detail)] if not good]
                    # layers.cpm takes 0.1 as the double it is, which breaks the ties that are looked for: one tenth here
                    exact = tenth(fx, lab) if objective == "cpm" else layers.objective(objective, adj, [float(x) for x in lab], res)
                    held[lab] = (held[lab], str(Fraction(exact)))
                bad.update(held[lab][0])
                labels.append(lab)
                k = max(lab) + 1
                groups[k] += 1
                equal[held[lab][1]][k] += 1
            row = {"tool": TOOL, "net": name, "search": what, "distinct": len(held), "bad": dict(bad),
                   "groups": dict(sorted(groups.items())), "labels_digest": digest(labels),
                   "quality": float(sum(Fraction(q) * sum(c.values()) for q, c in equal.items()) / SEEDS),
                   "best": float(max(Fraction(q) for q in equal)),
                   "qualities_with_several_group_counts": sum(len(c) > 1 for c in equal.values()),
                   "runs_there": sum(sum(c.values()) for c in equal.values() if len(c) > 1), "seeds": SEEDS,
                   "equal": {q: dict(sorted(c.items())) for q, c in equal.items()}, "labels": labels}
            if TOOL == "pyigraph":
                row["next_draw"] = digest([after(run, s) for s in range(20)])
            yield row


def graph_of(name, fx):
    from runner import objects
    return objects.Graph.from_csv(str(common.FIXTURES / name / "edges.csv"), fx.n, fx.directed, fx.weighted)


def infomap():
    import map_equation as defn
    from infomap import Infomap
    for name in ["complete6", "karate", "gnp_dir_sparse", "gnp_und_sparse", "real_small_activsg200", "real_small_go_slim",
                 "real_small_osm_village", "real_weights_und", "uniform_weights", "weighted_und"]:
        fx = common.load_fixture(name)
        for trials, seeds in ((1, range(1, 31)), (10, range(1, 6))):
            got, bad = [], 0
            for s in seeds:
                im = Infomap(two_level=True, directed=fx.directed, silent=True, num_trials=trials, seed=s)
                for v in range(fx.n):
                    im.add_node(v)
                for a, b in zip(fx.src, fx.tgt):
                    if a != b:
                        im.add_link(a, b, 1.0)
                im.run()
                m = im.get_modules()
                lab = canon([m[v] for v in range(fx.n)])
                if not fx.directed and not any(a == b for a, b in zip(fx.src, fx.tgt)):
                    bad += abs(defn.map_equation(fx, list(lab), False) - im.codelength) > 1e-9
                got.append((im.codelength, lab))
            lengths = [x for x, _l in got]
            yield {"tool": TOOL, "net": name, "search": f"trials {trials}", "bad": {"codelength": bad} if bad else {},
                   "distinct": len({lab for _x, lab in got}), "quality": sum(lengths) / len(lengths), "best": min(lengths),
                   "groups": dict(Counter(max(lab) + 1 for _x, lab in got)), "labels_digest": digest([lab for _x, lab in got]),
                   "seeds": len(got), "lengths": lengths, "labels": [lab for _x, lab in got]}


rows = []
print("machine", platform.system(), platform.machine(), sys.version.split()[0])
print("stream", json.dumps(stream()), flush=True)
for r in infomap() if TOOL == "infomap" else leiden():
    rows.append(r)
    print(json.dumps({k: v for k, v in r.items() if k not in ("labels", "equal", "lengths")}), flush=True)
OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(json.dumps({"machine": [platform.system(), platform.machine()], "stream": stream(), "rows": rows}))
