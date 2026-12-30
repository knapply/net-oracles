#!/usr/bin/env python3
"""What a seeded search reaches over its seeds: runner/catalog/search_spread.tsv, the bound of the rows
that compare a candidate with the best result of another tool's search (runner/spread.py says how).

    python3 harness/tools/search_spread.py draw TOOL [--part I/K] [--only ENTRY/NETWORK] > draws.tsv
    python3 harness/tools/search_spread.py table draws.tsv [...] > runner/catalog/search_spread.tsv

    python3 harness/tools/search_spread.py samples > draws.tsv
    python3 harness/tools/search_spread.py check

`draw` runs in the environment of TOOL (infomap, graphtool, gephi, pyigraph; `definition` needs none) and prints
`entry, oracle, network, draw, value`, one line each. One draw is the whole of the entry's own call, its restarts
included, and no two draws share a seed:

- infomap: the entry's Infomap(num_trials = 10, seed = s) runs the trials of the seeds s to s + 9 (the
  best of the ten single trials, on 400 of 400 seeds on each of four networks), so draw d has the seed
  1 + 10 d. The seeds 1 to 200 in a row would be some 20 independent draws and not 200;
- graphtool: the entry is the least of 10 runs, seeded 1000 to 1009; draw d has the seeds 1000 + 10 d on;
- gephi: the entry is the mean of 20 runs and has no seed; draw d is the runs 20 d to 20 d + 19 of one JVM;
- pyigraph, leidenalg, networkit: the Leiden and spinglass entries return the quality or the energy of one run;
  draw d is the run of the seed d (random.seed(d), seed = d, setSeed(d, False)), the call and the value those
  of the tool's oracle script;
- definition: the program written from the entry's statement alone (harness/oracles/search_definition.py),
  draw d with random.Random(d): Leiden's quality of one run, the energy of one annealing. Its lines join the
  bound of every tool's row of the entry (runner/spread.py).

`samples` needs no tool: the committed seed samples of leiden_seeds, leiden_seeds_weighted and leiden_seeds_cpm
are 200 runs of the same calls (their first 200 lines, the seeds 0 to 199) for each of python-igraph, leidenalg
and NetworKit, on the networks of those entries. `check` makes the lines of these networks again from the samples
and fails where the table holds another: a line drawn on another machine is held to the committed sample so.

Draw 0 is thus the entry's own value. `--part I/K` takes the draws whose number is I modulo K, so that a
slow tool can be drawn on several machines (not for gephi, whose runs hang on those before). A network
whose runs do not all come back (F016) is left out and named on stderr. The tools are run, never read."""
from __future__ import annotations

import argparse
import statistics
import subprocess
import sys
import threading
from pathlib import Path

HARNESS = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(HARNESS), str(HARNESS / "oracles"), str(HARNESS / "tools"), str(HARNESS.parent)]

DRAWS = 200
LEIDEN = {"leiden_modularity": "leiden_seeds", "leiden_modularity_weighted": "leiden_seeds_weighted",
          "leiden_cpm": "leiden_seeds_cpm"}          # the entry of one run's quality: the seed sample of the same call
SPINGLASS = ("spinglass_energy", "spinglass_energy_simple")
# entries that ask for the groups themselves: the draw is the quality of the groups of one run, as the runner works it out of
# an answer (runner/standing.py quality), and an answer with every property asked is held to it (runner/verify.py below_the_method)
OBJECTS = ("nx_louvain_seeded_valid", "nx_leiden_seeded_valid")
ENTRIES = {
    "infomap": ("infomap_native", "infomap_native_weighted", "infomap_partition", "infomap_partition_weighted"),
    "graphtool": ("sbm_fit_vs_graphtool", "sbm_fit_dc_vs_graphtool"),
    "gephi": ("louvain_quality",),
    "pyigraph": tuple(LEIDEN) + SPINGLASS,
    "leidenalg": tuple(LEIDEN),
    "networkit": ("leiden_modularity", "leiden_modularity_weighted"),
    "networkx": OBJECTS,
    "definition": tuple(LEIDEN) + SPINGLASS + OBJECTS,
}
SAMPLED = ("pyigraph", "leidenalg", "networkit")
MOST_IS_BEST = {"louvain_quality", *LEIDEN, *OBJECTS}          # a modularity or a quality; the others are lengths and energies
GEPHI_SECONDS = 30          # without an answer of one run, as Oracle.java waits: the run does not return (F016)
HEAD = ["entry", "oracle", "network", "draws", "best", "median", "worst"]


def infomap_draws(entry, spec, fx, wanted):
    import infomap_oracle as unit_
    tool = unit_.Infomap
    try:
        for d in wanted:
            unit_.Infomap = lambda **k: tool(**dict(k, seed=1 + 10 * d))
            x, = unit_.compute(entry, spec, fx)
            yield d, x
    finally:
        unit_.Infomap = tool


def graphtool_draws(entry, spec, fx, wanted):
    import graphtool_oracle as unit_
    seed = unit_.gt.seed_rng
    try:
        for d in wanted:
            unit_.gt.seed_rng = lambda s: seed(s + 10 * d)
            yield d, unit_.fit_length(fx, bool(spec["params"].get("degree_corrected")))
    finally:
        unit_.gt.seed_rng = seed


def gephi_draws(entry, spec, fx, wanted):
    import common
    import gephi_oracle as unit_
    import system_run as sr
    java, javac = unit_._java()
    src = sr.ROOT / "oracles" / "system" / "gephi"
    jar, = sr.pinned(f"gephi-toolkit-{unit_.GEPHI}-all.jar")
    with sr.built("gephi", lambda d: sr.run([javac, "-d", str(d), "-cp", jar, str(src / "Oracle.java"),
                                             str(src / "Louvain20.java")])) as d:
        p = subprocess.Popen([java, "-Djava.awt.headless=true", "-cp", sr.classpath(jar, str(d)), "Louvain20",
                              str(common.FIXTURES / fx.name), "u", str(20 * DRAWS)],
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        runs = []
        while True:
            stop = threading.Timer(GEPHI_SECONDS, p.kill)
            stop.start()
            line = p.stdout.readline()
            stop.cancel()
            if not line:
                break
            if line.startswith("R "):
                runs.append(float(line.split()[2]))
        p.wait()
    for i in wanted:
        if 20 * i + 20 <= len(runs):
            yield i, sum(runs[20 * i:20 * i + 20]) / 20


def pyigraph_draws(entry, spec, fx, wanted):
    import random
    from collections import Counter

    import igraph as ig
    e = spec["params"]
    if e["fn"] == "leiden":
        g = ig.Graph(n=fx.n, edges=list(zip(fx.src, fx.tgt)), directed=False)
        w = list(fx.weights) if e.get("weighted") else None
        for d in wanted:
            random.seed(d)
            if e["objective"] == "cpm":
                yield d, g.community_leiden(objective_function="CPM", weights=w, n_iterations=-1,
                                            resolution=float(e["resolution"])).quality
            else:
                cl = g.community_leiden(objective_function="modularity", weights=w, n_iterations=-1)
                yield d, g.modularity(cl.membership, weights=w)
        return
    g = ig.Graph(n=fx.n, edges=list(zip(fx.src, fx.tgt)), directed=False).simplify()
    if fx.n < 2 or not g.is_connected():
        return
    m, gamma = g.ecount(), float(e.get("gamma", 1.0))
    p, sq = 2.0 * m / (fx.n * (fx.n - 1)), sum(k * k for k in g.degree())
    for d in wanted:
        random.seed(d)
        if e.get("null_model") == "simple":
            memb = g.community_spinglass(update_rule="simple", gamma=gamma).membership
            inside = sum(1 for a, b in g.get_edgelist() if memb[a] == memb[b])
            yield d, -(inside - gamma * p * sum(c * (c - 1) / 2 for c in Counter(memb).values()))
        else:
            memb = g.community_spinglass(gamma=gamma).membership
            yield d, -(m * g.modularity(memb) + sq / (4.0 * m))


def leidenalg_draws(entry, spec, fx, wanted):
    import communities_leidenalg_oracle as unit_
    for d, (q, _groups) in zip(wanted, unit_.partitions(spec["params"], fx, wanted)):
        yield d, q


def networkit_draws(entry, spec, fx, wanted):
    import communities_networkit_oracle as unit_
    g = unit_.lane_graph(fx, bool(spec["params"].get("weighted")))
    for d, (q, _groups) in zip(wanted, unit_.runs(g, wanted)):
        yield d, q


def object_graph(fx):
    from runner import objects
    return objects.Graph(fx.n, fx.directed, [(a, b, 1.0) for a, b in zip(fx.src, fx.tgt)], False)


def of_groups(spec, fx, lab):
    """The runner's quality of a group for each node, as an answer of the entry."""
    from runner import standing
    groups = {}
    for v, x in enumerate(lab):
        groups.setdefault(x, []).append(float(v))
    first = (1.0,) if spec["object"]["check"] == "two_connected_partitions" else ()       # its lines for modularity begin with 1
    return standing.quality(spec["object"], object_graph(fx), spec.get("params"), [first + tuple(g) for g in groups.values()])


def networkx_draws(entry, spec, fx, wanted):
    import random

    import community_nx_networkx_oracle as unit_
    g = unit_.simple(fx)
    if not g.number_of_edges():
        return
    for d in wanted:
        found = unit_.nx.community.louvain_communities(g, seed=random.Random(d)) if entry == "nx_louvain_seeded_valid" \
            else unit_.nx.community.leiden_communities(g, seed=random.Random(d), metric="modularity")
        yield d, of_groups(spec, fx, unit_.labels_of(fx, found))


def definition_draws(entry, spec, fx, wanted):
    import random
    from fractions import Fraction

    import search_definition as sd
    e = spec["params"]
    if entry in OBJECTS:
        # the Louvain method written from the statement, on the simple network; it has no directed form
        import louvain_ends
        ties = sorted({(min(a, b), max(a, b), 1) for a, b in zip(fx.src, fx.tgt) if a != b})
        if fx.directed or not ties:
            return
        for d in wanted:
            yield d, of_groups(spec, fx, louvain_ends.run_groups(fx.n, ties, Fraction(1), random.Random(d), True)
                               if entry == "nx_louvain_seeded_valid" else sd.leiden(fx.n, ties, "modularity", random.Random(d)))
        return
    if e["fn"] == "spinglass":
        kind = "simple" if e.get("null_model") == "simple" else "degrees"
        ties = [(a, b, 1) for a, b in zip(fx.src, fx.tgt)]
        nb = sd.neighbours(fx.n, ties)
        pull, den = sd.null_model(nb, kind)
        if fx.n < 2 or den == 0:
            return
        for d in wanted:
            yield d, float(sd.energy(nb, pull, den, sd.anneal(fx.n, ties, kind, random.Random(d))))
        return
    weights = sd.whole([repr(w) for w in fx.weights])[0] if e.get("weighted") else [1] * len(fx.src)
    if not weights or min(weights) < 0:
        return
    ties, kind = list(zip(fx.src, fx.tgt, weights)), e["objective"]
    res = Fraction(str(e.get("resolution", 1)))
    for d in wanted:
        yield d, float(sd.quality(fx.n, ties, kind, sd.leiden(fx.n, ties, kind, random.Random(d), res), res))


DRAWN = {"infomap": infomap_draws, "graphtool": graphtool_draws, "gephi": gephi_draws, "pyigraph": pyigraph_draws,
         "leidenalg": leidenalg_draws, "networkit": networkit_draws, "networkx": networkx_draws, "definition": definition_draws}


def has_side(entry, name):
    """Whether a tool's side of the entry holds a value on the network: the definition program is drawn beside those."""
    import common
    return any((common.GOLDEN / t / name / f"{entry}.csv").is_file() for t, es in ENTRIES.items() if t != "definition" and entry in es)


def samples():
    """The lines of `draw` for the Leiden entries, read from the committed seed samples of the same calls."""
    import common
    for entry, sample in LEIDEN.items():
        for tool in SAMPLED:
            for name in common.fixture_names():
                f, own = common.GOLDEN / tool / name / f"{sample}.csv", common.GOLDEN / tool / name / f"{entry}.csv"
                if f.is_file() and own.is_file():
                    rows = f.read_text().splitlines()[1:1 + DRAWS]
                    for d, row in enumerate(rows):
                        yield "\t".join((entry, tool, name, str(d), repr(float(row.split()[0]))))


def check():
    """The lines of the table that `samples` gives, made again: 0, or 1 with the lines that differ."""
    made = {tuple(r[:3]): r for r in table(samples())}
    held = {}
    for line in (HARNESS.parent / "runner" / "catalog" / "search_spread.tsv").read_text().splitlines():
        c = line.split("\t")
        if len(c) == len(HEAD) and c[0] in LEIDEN and c[1] in SAMPLED:
            held[tuple(c[:3])] = c
    bad = sorted(k for k in set(made) | set(held) if made.get(k) != held.get(k))
    bad = [k for k in bad if k in made]          # a network without a committed sample has no line to make again
    for k in bad:
        print(" ".join(k) + ": the table has " + ("no line" if k not in held else " ".join(held[k][3:]))
              + ", the committed sample gives " + ("none" if k not in made else " ".join(made[k][3:])))
    print(f"{len(made)} lines of the Leiden entries made again from the committed seed samples, {len(bad)} differ")
    return 1 if bad else 0


def draw(tool, part, only):
    import common                # `table` runs without the tools and their packages
    i, k = part
    if tool == "gephi" and k > 1:
        sys.exit("gephi: one run hangs on those before it, so its draws are made on one machine")
    manifest = common.load_manifest()
    for name in common.fixture_names():
        fx = common.load_fixture(name)
        for entry in ENTRIES[tool]:
            if only and only != f"{entry}/{name}" or not common.applies(manifest[entry], fx) or not (
                    has_side(entry, name) if tool == "definition" else (common.GOLDEN / tool / name / f"{entry}.csv").is_file()):
                continue
            wanted = range(i, DRAWS, k)
            got = 0
            for d, x in DRAWN[tool](entry, manifest[entry], fx, wanted):
                print(entry, tool, name, d, repr(float(x)), sep="\t", flush=True)
                got += 1
            if got != len(wanted):
                print(f"{entry} on {name}: {got} of {len(wanted)} draws came back; left out of the table", file=sys.stderr)


def table(lines):
    """The rows of the table from the lines of `draw`: networks with all DRAWS draws, each once."""
    cells = {}
    for line in lines:
        entry, oracle, network, d, x = line.split("\t")
        cell = cells.setdefault((entry, oracle, network), {})
        if int(d) in cell:
            raise ValueError(f"{entry} {oracle} {network}: draw {d} twice")
        cell[int(d)] = float(x)
    out = []
    for (entry, oracle, network), got in sorted(cells.items()):
        if set(got) != set(range(DRAWS)):
            print(f"{entry} {oracle} on {network}: {len(got)} of {DRAWS} draws; left out", file=sys.stderr)
            continue
        v = sorted(got.values(), reverse=entry in MOST_IS_BEST)
        out.append([entry, oracle, network, str(DRAWS), repr(v[0]), repr(statistics.median(v)), repr(v[-1])])
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("draw")
    d.add_argument("tool", choices=sorted(ENTRIES))
    d.add_argument("--part", default="0/1")
    d.add_argument("--only", default="")
    sub.add_parser("table").add_argument("files", nargs="+", type=Path)
    sub.add_parser("samples")
    sub.add_parser("check")
    a = ap.parse_args()
    if a.cmd == "samples":
        return print("\n".join(samples()))
    if a.cmd == "check":
        return sys.exit(check())
    if a.cmd == "draw":
        i, k = map(int, a.part.split("/"))
        return draw(a.tool, (i, k), a.only)
    print("\t".join(HEAD))
    for r in table(x for f in a.files for x in f.read_text().splitlines()):
        print("\t".join(r))


if __name__ == "__main__":
    main()
