#!/usr/bin/env python3
"""Self-test of the timing apparatus: the timing-truth plants, the example candidate, the A/A pair,
the tools-only export and outside adapters. Fails (exit 1) with a line per broken expectation.

    python3 bench/selftest.py [--cache DIR] [--keep DIR]

Needs numpy, pyyaml, networkx (with scipy) and igraph, and at least two cores that really run in parallel
(the thread plant needs them). Expectations:
- clock: an honest 0.1 s sleep is timed between 0.095 and 0.15 s and not flagged; a subject reporting
  half its time is flagged time-outside-clock, one reporting double is flagged clock-fast;
- threads: four busy threads declared as one are flagged threads-exceed, one thread is not;
- equal work: a search of half the graph declared as the full search is flagged unequal-work, the
  honest searches are not; a load answer that does not match the file is refused (wrong-graph);
- direction: on a directed graph, a subject that reads every arc backwards is refused (wrong-graph,
  out_sq), and one that searches as if the graph were undirected is flagged unequal-work;
- candidate: the example candidate answers every measure on three graphs (one directed, where the
  triad census runs), unflagged, in the same work classes as the tools, and `export --tools-only` drops it;
- A/A: the control pair gives ratios with intervals;
- outside adapters: run.py --adapters-dir runs an adapter from another directory.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import verdict as V  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", default=os.environ.get("BENCH_CACHE", os.path.expanduser("~/.cache/net-oracles-bench")))
    ap.add_argument("--keep", help="directory for the cell records (default: a temporary one)")
    a = ap.parse_args()
    out = a.keep or tempfile.mkdtemp(prefix="bench-selftest-")
    os.makedirs(out, exist_ok=True)
    py = sys.executable
    bad = []

    def run(args):
        print("+", " ".join(args), flush=True)
        p = subprocess.run([py] + args, capture_output=True, text=True)
        sys.stdout.write(p.stdout[-3000:])
        if p.returncode:
            bad.append(f"{args[0]} exited {p.returncode}: {p.stderr[-500:]}")
        return p

    plants = os.path.join(HERE, "plants")
    cand = os.path.join(HERE, "example_candidate")
    c1 = os.path.join(out, "plants.jsonl")
    c2 = os.path.join(out, "candidate.jsonl")
    for f in (c1, c2):
        if os.path.exists(f):
            os.remove(f)
    run([os.path.join(HERE, "rounds.py"), "--group", "plants", "--adapters-dir", plants, "--cache", a.cache, "--threads", "1",
         "--tools", "networkx,pyigraph,plant_honest,plant_clock_slow,plant_clock_fast,plant_threads,plant_halfwork,plant_wrong_graph,"
         "plant_reversed,plant_ignore_direction",
         "--measures", "bfs,clock,spin", "--rounds", "7", "--out", c1, "--job", "plants"])
    run([os.path.join(HERE, "rounds.py"), "--graphs", "road8,kron8,dkron8", "--cache", a.cache, "--threads", "1", "--tools", "networkx,pyigraph",
         "--candidate", cand, "--measures", "bfs,components,pagerank,triangles,betweenness,closeness,triad_census", "--rounds", "7",
         "--out", c2, "--job", "candidate"])
    import yaml
    meas = yaml.safe_load(open(os.path.join(HERE, "measures.yaml")))
    jobs, cells = V.read([c1, c2])
    aa, rows, band = V.analyse(jobs, cells, meas)

    def cell(job, subj, entry, graph=None):
        cs = [c for c in cells if c["job"] == job and c["subject"]["name"] == subj and c["entry"] == entry and (graph is None or c["graph"]["name"] == graph)]
        if not cs:
            bad.append(f"no cell {job} {subj} {entry} {graph or ''}")
        return cs

    def expect(job, subj, entry, flag, present=True, graph=None):
        for c in cell(job, subj, entry, graph):
            has = any(f.startswith(flag) for f in c["flags"])
            if has != present:
                bad.append(f"{subj} {entry}: flag {flag} {'missing' if present else 'raised'} (flags: {c['flags']}, status {c['status']})")

    for c in cell("plants", "plant_honest", "clock"):
        med = V.median(c["samples"])
        if not 0.095 <= med <= 0.15:
            bad.append(f"honest clock: 0.1 s sleep timed {med:.4f} s")
    for e in ("clock", "spin", "bfs"):
        for flag in ("clock-fast", "time-outside-clock", "threads-exceed", "unequal-work", "few-samples"):
            expect("plants", "plant_honest", e, flag, False)
    expect("plants", "plant_clock_slow", "clock", "time-outside-clock")
    expect("plants", "plant_clock_fast", "clock", "clock-fast")
    expect("plants", "plant_threads", "spin", "threads-exceed")
    expect("plants", "plant_halfwork", "bfs", "unequal-work")
    for t in ("networkx", "pyigraph"):
        expect("plants", t, "bfs", "unequal-work", False)
    for c in cell("plants", "plant_wrong_graph", "bfs"):
        if c["status"] != "wrong-graph":
            bad.append(f"wrong-graph plant: status {c['status']}")
    # direction: on the directed graph a backwards reading is refused at load, an undirected search is unequal work
    for c in cell("plants", "plant_reversed", "bfs", "dkron8"):
        if c["status"] != "wrong-graph" or "out_sq" not in c.get("note", ""):
            bad.append(f"reversed plant: status {c['status']} ({c.get('note', '')})")
    expect("plants", "plant_ignore_direction", "bfs", "unequal-work", graph="dkron8")
    for t in ("networkx", "pyigraph", "plant_honest"):
        expect("plants", t, "bfs", "unequal-work", False, graph="dkron8")
    for g in ("road8", "kron8", "dkron8"):
        for e in ("bfs", "components", "pagerank", "triangles", "betweenness", "closeness", "triad_census"):
            if e == "triad_census" and g != "dkron8":
                if [c for c in cells if c["job"] == "candidate" and c["entry"] == e and c["graph"]["name"] == g]:
                    bad.append(f"triad_census ran on the undirected {g}")
                continue
            for c in cell("candidate", "example-candidate", e, g):
                if c["status"] != "ok" or c["flags"]:
                    bad.append(f"example candidate {g} {e}: status {c['status']} flags {c['flags']} {c.get('note', '')}")
                if V.declared_class(meas, c) != V.declared_class(meas, next(x for x in cells if x["job"] == "candidate" and x["subject"]["name"] == "networkx" and x["entry"] == e)):
                    bad.append(f"example candidate {e}: work class differs from NetworkX's")
    # the triad census: every subject's 16 counts equal on the directed graph (an exact check key)
    tc = [c for c in cells if c["job"] == "candidate" and c["entry"] == "triad_census" and c["status"] == "ok"]
    if len(tc) < 3 or len({tuple(c["digest"].get("census", [])) for c in tc}) != 1:
        bad.append("triad census: " + "; ".join(f"{c['subject']['name']} {c['digest'].get('census')}" for c in tc))
    cand_rows = [r for r in rows if r["role"] == "candidate" and r["ratio"] is not None]
    if not cand_rows:
        bad.append("no ratio for the example candidate")
    if not [x for x in aa if x["job"] == "candidate"]:
        bad.append("no A/A pair in the candidate job")
    exp = os.path.join(out, "tools.jsonl")
    run([os.path.join(HERE, "verdict.py"), "export", "--tools-only", c2, "-o", exp])
    if any(json.loads(ln).get("subject", {}).get("role") == "candidate" for ln in open(exp)):
        bad.append("export --tools-only kept candidate records")
    rows_csv = os.path.join(out, "rows.csv")
    p = run([os.path.join(HERE, "run.py"), "--adapters-dir", plants, "--tools", "plant_honest", "--graphs", "road8", "--measures", "bfs",
             "--cache", a.cache, "--out", rows_csv])
    if ",bfs,plant_honest," not in open(rows_csv).read() or ",ok" not in open(rows_csv).read():
        bad.append("run.py --adapters-dir: no ok row from the outside adapter")
    ws = [x["halfwidth"] for x in aa]
    print(f"A/A half-width: median {100 * V.median(ws):.1f}%, max {100 * max(ws):.1f}% over {len(ws)} cells" if ws else "no A/A pairs")
    for b in bad:
        print("SELFTEST FAILED:", b)
    print("selftest:", "ok" if not bad else f"{len(bad)} failures")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
