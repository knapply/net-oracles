#!/usr/bin/env python3
"""What a seeded search reaches over its seeds: runner/catalog/search_spread.tsv, the bound of the rows
that compare a candidate with the best result of another tool's search (runner/spread.py says how).

    python3 harness/tools/search_spread.py draw TOOL [--part I/K] [--only ENTRY/NETWORK] > draws.tsv
    python3 harness/tools/search_spread.py table draws.tsv [...] > runner/catalog/search_spread.tsv

`draw` runs in the environment of TOOL (infomap, graphtool or gephi) and prints `entry, oracle, network,
draw, value`, one line each. One draw is the whole of the entry's own call, its restarts included, and no
two draws share a seed:

- infomap: the entry's Infomap(num_trials = 10, seed = s) runs the trials of the seeds s to s + 9 (the
  best of the ten single trials, on 400 of 400 seeds on each of four networks), so draw d has the seed
  1 + 10 d. The seeds 1 to 200 in a row would be some 20 independent draws and not 200;
- graphtool: the entry is the least of 10 runs, seeded 1000 to 1009; draw d has the seeds 1000 + 10 d on;
- gephi: the entry is the mean of 20 runs and has no seed; draw d is the runs 20 d to 20 d + 19 of one JVM.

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
sys.path[:0] = [str(HARNESS), str(HARNESS / "oracles")]

DRAWS = 200
ENTRIES = {
    "infomap": ("infomap_native", "infomap_native_weighted", "infomap_partition", "infomap_partition_weighted"),
    "graphtool": ("sbm_fit_vs_graphtool", "sbm_fit_dc_vs_graphtool"),
    "gephi": ("louvain_quality",),
}
MOST_IS_BEST = {"louvain_quality"}          # a modularity; the others are lengths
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


DRAWN = {"infomap": infomap_draws, "graphtool": graphtool_draws, "gephi": gephi_draws}


def draw(tool, part, only):
    import common                # `table` runs without the tools and their packages
    i, k = part
    if tool == "gephi" and k > 1:
        sys.exit("gephi: one run hangs on those before it, so its draws are made on one machine")
    manifest = common.load_manifest()
    for name in common.fixture_names():
        fx = common.load_fixture(name)
        for entry in ENTRIES[tool]:
            if only and only != f"{entry}/{name}" or not (common.GOLDEN / tool / name / f"{entry}.csv").is_file() \
                    or not common.applies(manifest[entry], fx):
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
    a = ap.parse_args()
    if a.cmd == "draw":
        i, k = map(int, a.part.split("/"))
        return draw(a.tool, (i, k), a.only)
    print("\t".join(HEAD))
    for r in table(x for f in a.files for x in f.read_text().splitlines()):
        print("\t".join(r))


if __name__ == "__main__":
    main()
