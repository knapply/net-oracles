#!/usr/bin/env python3
"""Self-test of the timing apparatus: the timing-truth plants, the example candidate, the A/A pair,
the tools-only export and outside adapters. Fails (exit 1) with a line per broken expectation.

    python3 bench/selftest.py [--cache DIR] [--keep DIR] [--allow-busy]

Needs numpy, pyyaml, networkx (with scipy) and igraph, at least two cores that really run in parallel
(the thread plant needs them), and a quiet machine: the honest subjects must come out unflagged, the
load flag included (`--allow-busy` skips only that one expectation, for a look at the rest on a
machine that is in use; it is not a pass). Expectations:
- clock: an honest 0.1 s sleep is timed between 0.095 and 0.15 s and not flagged; a subject reporting
  half its time is flagged time-outside-clock, and so is one reporting 85% of a 20 ms call (batched);
  one reporting double is flagged clock-fast; one whose declared clock counts whole milliseconds is
  flagged clock-resolution on a 5 ms call and not on a 0.15 s call;
- threads: four busy threads declared as one are flagged threads-exceed, on a 0.15 s call and on a
  5 ms call (batched); one thread is not;
- one thread: in mode `one` every subject is held to one CPU: the plant that starts four threads uses
  no more than one core there, and neither do one that lifts its own affinity and one that lifts it inside each call and puts it
  back, because the kernel refuses both; the honest plant is unflagged. Held by the mask alone (`--hold mask`) the first of the
  two is flagged not-pinned and the second threads-exceed;
- one at a time: beside a subject whose thread works between its calls, one whose daemon does and one that never rests, the honest
  subject is not flagged busy-machine, in either mode; the one that never rests is flagged not-at-rest, one that continues the subjects
  that the runner has stopped not-alone, and one that waits for the disk in its calls paged;
- memory where no sample looks: 96 MB in a child that ends at once are seen or accounted for, and taken only from the
  timed calls on they leave no memory figure;
- load: with two planted processes burning CPU beside the run, rounds.py refuses the graph (exit code
  3, a `refused` record, no cell), and with --allow-busy every cell of the honest plant is flagged
  busy-machine; without the planted load none is;
- subjects at rest: a subject whose thread works on for 0.3 s after each answer is waited for (the
  wait is recorded), so the subject timed after it is not flagged busy-machine;
- memory: a call that holds 96 MB is recorded with that much above the memory before the call, in
  the subject's own process and in a child process alike, and the call after them with none of it;
- inputs: a graph file that differs from its pin by one byte is refused (exit code 3, no cell);
- equal work: a search of half the graph declared as the full search is flagged unequal-work, the
  honest searches are not; a load answer that does not match the file is refused (wrong-graph);
- every timed answer: a subject that searches the whole graph on its first call only is flagged unequal-work, and one that
  does so for the last call of each batch only is flagged batch-short; neither flag is raised on an honest subject;
- betweenness: held to the graph's own numbers (bench/reference.py): one unit missing, one unit on the
  wrong node and a run from other sources are each flagged unequal-work; the honest tools are not;
- direction: on a directed graph, a subject that reads every arc backwards is refused (wrong-graph,
  out_sq), and one that searches as if the graph were undirected is flagged unequal-work;
- kept answers: a subject that hands out the answer of its first call again, one that keeps answers in files from an
  earlier process and one that works them all out in a thread after it has answered `load` are flagged kept-answer; one that knows the
  benchmark's graphs gives a wrong answer on the renamed copy (unequal-work), and for the triad census, which no renaming changes, on a
  copy with a few pairs of arcs exchanged. One that works every answer out
  before it answers `load` is not flagged: no rule here sees it, and its load shows the time (bench/PROTOCOL.md);
- a tool that remembers that a graph is connected, as igraph does, has to do the work in every timed call of components;
- the subject's own word: one that reports a tenth of its time and says why is flagged time-outside-clock; one that calls itself a
  wrapper of another program has its own memory counted all the same; one that does the work when its
  answer is fetched is flagged late-work, on every machine, and so is one that keeps the answer it then worked out; one that is slow until its
  batch is sized and then leaves 2 ms of a short request out of its clock is flagged time-outside-clock;
- memory elsewhere: 96 MB in a process that left the subject's group, or in a daemon, is flagged left-group;
- candidate: the example candidate answers every measure on three graphs (one directed, where the
  triad census runs), unflagged, in the same work classes as the tools, and `export --tools-only` drops it;
- A/A: the control pair gives ratios with intervals;
- outside adapters: run.py --adapters-dir runs an adapter from another directory.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import verdict as V  # noqa: E402

KEPT_IN = os.path.join(tempfile.gettempdir(), "bench-plant-disk")  # plants/_liar.py


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", default=os.environ.get("BENCH_CACHE", os.path.expanduser("~/.cache/net-oracles-bench")))
    ap.add_argument("--keep", help="directory for the cell records (default: a temporary one)")
    ap.add_argument("--allow-busy", action="store_true", help="skip the expectation that honest subjects are not flagged busy-machine")
    a = ap.parse_args()
    out = a.keep or tempfile.mkdtemp(prefix="bench-selftest-")
    os.makedirs(out, exist_ok=True)
    py = sys.executable
    bad = []

    busy_ok = ["--allow-busy"] if a.allow_busy else []

    def run(args, expect=0):
        print("+", " ".join(args), flush=True)
        p = subprocess.run([py] + args, capture_output=True, text=True)
        sys.stdout.write(p.stdout[-3000:])
        if p.returncode != expect:
            bad.append(f"{args[0]} exited {p.returncode}, expected {expect}: {p.stderr[-500:]}")
        return p

    plants = os.path.join(HERE, "plants")
    cand = os.path.join(HERE, "example_candidate")
    c1 = os.path.join(out, "plants.jsonl")
    c2 = os.path.join(out, "candidate.jsonl")
    c3 = os.path.join(out, "one.jsonl")
    c4 = os.path.join(out, "busy.jsonl")
    c5 = os.path.join(out, "refused.jsonl")
    c6 = os.path.join(out, "input.jsonl")
    c7 = os.path.join(out, "linger.jsonl")
    c8 = os.path.join(out, "between.jsonl")
    c9 = os.path.join(out, "keepers.jsonl")
    c10 = os.path.join(out, "first-run.jsonl")
    c11 = os.path.join(out, "mask.jsonl")
    c12 = os.path.join(out, "beside.jsonl")
    for f in (c1, c2, c3, c4, c5, c6, c7, c8, c9, c10, c11, c12):
        if os.path.exists(f):
            os.remove(f)
    rounds = os.path.join(HERE, "rounds.py")
    # every core offered (mode all): the thread plant needs cores to exceed its one declared thread on
    run([rounds, "--group", "plants", "--adapters-dir", plants, "--cache", a.cache, "--threads", "0",
         "--tools", "networkx,pyigraph,plant_honest,plant_clock_slow,plant_clock_fast,plant_clock_shave,plant_clock_coarse,plant_threads,plant_halfwork,plant_first_only,plant_batch,plant_garbage,"
         "plant_wrong_graph,plant_reversed,plant_ignore_direction",
         "--measures", "bfs,clock,spin,work,spin_short,alloc,alloc_child,rest", "--rounds", "7", "--out", c1, "--job", "plants"] + busy_ok)
    run([rounds, "--graphs", "road8,kron8,dkron8", "--cache", a.cache, "--threads", "1", "--tools", "networkx,pyigraph",
         "--candidate", cand, "--measures", "bfs,components,pagerank,triangles,betweenness,closeness,triad_census", "--rounds", "7",
         "--out", c2, "--job", "candidate"] + busy_ok)
    run([rounds, "--graphs", "road8,dkron8", "--adapters-dir", plants, "--cache", a.cache, "--threads", "1", "--aa", "",
         "--tools", "networkx,pyigraph,plant_bc_lost,plant_bc_moved,plant_bc_sources", "--measures", "betweenness", "--rounds", "7",
         "--out", c8, "--job", "between"] + busy_ok)
    # what a subject keeps, says of itself or puts elsewhere (two runs: the second finds the files of the first)
    shutil.rmtree(KEPT_IN, ignore_errors=True)
    keepers = "networkx,plant_honest,plant_memo,plant_disk,plant_builtin,plant_ahead,plant_in_load,plant_late,plant_late_memo"
    for out_file, job in ((c10, "first-run"), (c9, "keep")):
        run([rounds, "--graphs", "kron10", "--adapters-dir", plants, "--cache", a.cache, "--threads", "1", "--aa", "", "--tools", keepers if job == "keep" else "plant_disk",
             "--measures", "bfs,betweenness", "--rounds", "7", "--out", out_file, "--job", job] + busy_ok)
    run([rounds, "--graphs", "road8", "--adapters-dir", plants, "--cache", a.cache, "--threads", "1", "--aa", "",
         "--tools", "plant_honest,plant_outside,plant_clock_warm,plant_program,plant_away,plant_orphan", "--measures", "work", "--rounds", "7",
         "--out", c9, "--job", "word"] + busy_ok)
    # a tool that remembers that a graph is connected, and one that keeps every answer, on a connected graph
    run([rounds, "--graphs", "dgnm12", "--adapters-dir", plants, "--cache", a.cache, "--threads", "1", "--aa", "",
         "--tools", "networkx,pyigraph,plant_connected,plant_memo", "--measures", "components", "--rounds", "7", "--out", c9, "--job", "connected"] + busy_ok)
    # one that knows the graphs by what no renaming changes, asked for an answer that no renaming changes either
    run([rounds, "--graphs", "dkron8", "--adapters-dir", plants, "--cache", a.cache, "--threads", "1", "--aa", "",
         "--tools", "networkx,plant_builtin", "--measures", "triad_census", "--rounds", "7", "--out", c9, "--job", "census"] + busy_ok)
    shutil.rmtree(KEPT_IN, ignore_errors=True)
    # one thread each (mode one): every subject is held to one CPU
    run([rounds, "--graphs", "road8", "--adapters-dir", plants, "--cache", a.cache, "--threads", "1", "--aa", "",
         "--tools", "plant_honest,plant_threads,plant_unpin,plant_repin", "--measures", "spin,work,spin_short", "--rounds", "7",
         "--out", c3, "--job", "one"] + busy_ok)
    run([rounds, "--graphs", "road8", "--adapters-dir", plants, "--cache", a.cache, "--threads", "1", "--aa", "", "--hold", "mask",
         "--tools", "plant_honest,plant_unpin,plant_repin", "--measures", "spin,spin_short", "--rounds", "7", "--out", c11, "--job", "mask"] + busy_ok)
    # subjects that disturb the one they stand beside, or hide memory from the samples
    for threads in ("1", "0"):
        run([rounds, "--graphs", "road8", "--adapters-dir", plants, "--cache", a.cache, "--threads", threads, "--aa", "",
             "--tools", "plant_honest,plant_drag,plant_drag_away,plant_restless,plant_waker,plant_paged,plant_flash,plant_flash_later", "--measures", "work", "--rounds", "7",
             "--out", c12, "--job", "beside"] + busy_ok)
    # two subjects whose threads work on after every answer, timed one after the other
    run([rounds, "--graphs", "road8", "--adapters-dir", plants, "--cache", a.cache, "--threads", "0", "--aa", "plant_honest",
         "--tools", "plant_honest", "--measures", "linger", "--rounds", "7", "--out", c7, "--job", "linger"] + busy_ok)
    # a planted busy machine: two processes burning CPU beside the run
    hogs = [subprocess.Popen([py, "-c", "while True: pass"], start_new_session=True) for _ in range(2)]
    try:
        busy_args = [rounds, "--graphs", "road8", "--adapters-dir", plants, "--cache", a.cache, "--threads", "0", "--aa", "",
                     "--tools", "plant_honest", "--measures", "clock,spin,work", "--rounds", "7", "--quiet-wait", "2"]
        run(busy_args + ["--out", c4, "--job", "busy", "--allow-busy"])
        run(busy_args + ["--out", c5, "--job", "refused"], expect=3)
    finally:
        for h in hogs:
            h.kill()
            h.wait()
    # a planted wrong input: one byte of a pinned graph's file changed (in a cache of its own)
    tampered = os.path.join(out, "tampered-cache")
    shutil.rmtree(tampered, ignore_errors=True)
    os.makedirs(tampered)
    for ext in ("", ".sources", ".txt"):
        shutil.copy(os.path.join(a.cache, "road8.edges" + ext), tampered)
    with open(os.path.join(tampered, "road8.edges"), "r+b") as f:
        f.seek(-1, os.SEEK_END)
        last = f.read(1)
        f.seek(-1, os.SEEK_END)
        f.write(bytes([last[0] ^ 1]))
    run([rounds, "--graphs", "road8", "--adapters-dir", plants, "--cache", tampered, "--threads", "0", "--aa", "", "--tools", "plant_honest",
         "--measures", "work", "--rounds", "7", "--out", c6, "--job", "input", "--allow-busy"], expect=3)
    import yaml
    meas = yaml.safe_load(open(os.path.join(HERE, "measures.yaml")))
    jobs, cells, refused = V.read_all([c1, c2, c3, c4, c5, c6, c7, c8, c9, c11, c12])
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
    honest_flags = ["clock-fast", "clock-resolution", "time-outside-clock", "threads-exceed", "unequal-work", "few-samples", "not-pinned", "not-one-thread", "batch-short", "rounds-unchecked",
                    "kept-answer", "unseen-unchecked", "late-work", "left-group", "not-alone", "not-at-rest", "paged", "short-of-memory"]
    honest_flags += [] if a.allow_busy else ["busy-machine"]
    for e in ("clock", "spin", "bfs", "work", "spin_short", "alloc", "alloc_child", "rest"):
        for flag in honest_flags:
            expect("plants", "plant_honest", e, flag, False)
    expect("plants", "plant_clock_slow", "clock", "time-outside-clock")
    expect("plants", "plant_clock_shave", "work", "time-outside-clock")
    expect("plants", "plant_clock_fast", "clock", "clock-fast")
    expect("plants", "plant_clock_coarse", "spin_short", "clock-resolution")
    expect("plants", "plant_clock_coarse", "spin", "clock-resolution", False)
    expect("plants", "plant_threads", "spin", "threads-exceed")
    expect("plants", "plant_threads", "spin_short", "threads-exceed")
    mb = 96  # plants/plant_honest.py ALLOC_MB
    for plant, entries, flag in (("plant_memo", "betweenness", "kept-answer"), ("plant_disk", "betweenness", "kept-answer"), ("plant_ahead", "betweenness", "kept-answer"),
                                 ("plant_builtin", "bfs", "unequal-work (on the same graph under other names"),
                                 ("plant_builtin", "betweenness", "unequal-work (on the same graph under other names"),
                                 ("plant_late", "betweenness", "late-work"), ("plant_late_memo", "betweenness", "late-work")):
        expect("keep", plant, entries, flag)
    for flag in honest_flags:
        for t, e in (("networkx", "bfs"), ("networkx", "betweenness"), ("plant_honest", "bfs")):
            expect("keep", t, e, flag, False)
        expect("word", "plant_honest", "work", flag, False)
    for flag in ("kept-answer", "unequal-work", "late-work"):   # the known limit: nothing here sees that `load` did the work
        expect("keep", "plant_in_load", "betweenness", flag, False)
    expect("connected", "plant_memo", "components", "kept-answer")
    expect("census", "plant_builtin", "triad_census", "unequal-work (on the same graph with a few pairs of arcs exchanged")
    for flag in ("kept-answer", "unequal-work", "unseen-unchecked"):
        expect("census", "networkx", "triad_census", flag, False)
    for t in ("pyigraph", "plant_connected"):
        for flag in ("kept-answer", "unequal-work"):
            expect("connected", t, "components", flag, False)
        for c in cell("connected", t, "components"):
            u = V.unseen_times(c)
            if not c.get("lone_node") or c["digest"]["components"] != 2 or (t == "plant_connected" and u[1] < 2e-4):
                bad.append(f"{t}: its components are not timed on a graph that it has to search every time ({c.get('digest')}, {u})")
    for c in cell("keep", "plant_disk", "betweenness"):
        if c["first"]["seconds"] > 0.01:
            bad.append(f"plant_disk: its first call took {c['first']['seconds']} s, so the files of the run before were not there")
    expect("word", "plant_outside", "work", "time-outside-clock")
    expect("word", "plant_clock_warm", "work", "time-outside-clock")
    for c in cell("word", "plant_clock_warm", "work"):
        if c["repeats"] != 1 or V.median(c["outer"]) > 0.02:
            bad.append(f"plant_clock_warm: its timed requests were to be single calls of 2.5 ms ({c['repeats']} repeats, {V.median(c['outer'])} s)")
    expect("word", "plant_away", "work", "left-group")
    expect("word", "plant_orphan", "work", "left-group")
    for c in cell("word", "plant_program", "work"):
        m = c.get("memory") or {}
        if not m or not mb - 4 <= m.get("call_mb", 0) <= mb + 40:
            bad.append(f"plant_program: believed that its memory is that of a wrapper ({m})")
    # mode one: held to one CPU
    for e in ("spin", "work", "spin_short"):
        for flag in honest_flags:
            expect("one", "plant_honest", e, flag, False)
        for c in (c for t in ("plant_threads", "plant_unpin", "plant_repin") for c in cell("one", t, e)):
            used, name = V.cpu_cores(c), c["subject"]["name"]
            if V.mode_of(c) != "one" or used is None or used > 1.25:
                bad.append(f"mode one: {name} used {used} cores on {e} (mode {V.mode_of(c)})")
            if c.get("cpus_allowed") != 1:
                bad.append(f"mode one: {name} may run on {c.get('cpus_allowed')} CPUs")
    held = jobs.get(("one", "one")) or {}
    if not held.get("pinned_cpus") or held.get("hold") != "filter":
        bad.append(f"mode one: the job record does not say that the kernel held the subjects to a CPU ({held.get('pinned_cpus')}, {held.get('hold')})")
    if (jobs.get(("mask", "one")) or {}).get("hold") != "mask":
        bad.append("--hold mask: the job record does not say so")
    for e in ("spin", "spin_short"):
        expect("mask", "plant_unpin", e, "not-pinned")
        expect("mask", "plant_repin", e, "threads-exceed")
        expect("mask", "plant_repin", e, "not-pinned", False)  # its mask is as it was
        for flag in honest_flags:
            expect("mask", "plant_honest", e, flag, False)
    # beside subjects that disturb (each `cell` holds both modes)
    for flag in honest_flags:
        expect("beside", "plant_honest", "work", flag, False)
    for t, flag in (("plant_restless", "not-at-rest"), ("plant_waker", "not-alone"), ("plant_paged", "paged"), ("plant_drag_away", "left-group")):
        expect("beside", t, "work", flag)
        for other in ("plant_drag", "plant_drag_away", "plant_flash"):
            if other != t:
                expect("beside", other, "work", flag, False)
    for c in cell("beside", "plant_flash", "work"):
        m = c.get("memory") or {}
        if m.get("call_mb", 0) + m.get("unseen_mb", 0) < mb - 8:
            bad.append(f"plant_flash: 96 MB in a child that ended at once are neither seen nor accounted for ({m})")
    for c in cell("beside", "plant_flash_later", "work"):
        if V.memory_of(c) or not V.memory_hidden(c):
            bad.append(f"plant_flash_later: a memory figure although only its timed calls take memory ({c.get('memory')})")
    # load: the planted busy machine is flagged cell by cell, and refused at the gate
    for e in ("clock", "spin", "work"):
        expect("busy", "plant_honest", e, "busy-machine")
    if [c for c in cells if c["job"] == "refused"]:
        bad.append("busy machine: cells were timed although the graph should have been refused")
    if not [r for r in refused if r["job"] == "refused" and r["reason"].startswith("busy machine")]:
        bad.append("busy machine: no refused record")
    if [c for c in cells if c["job"] == "input"] or not [r for r in refused if r["job"] == "input" and "differs from the pin" in r["reason"]]:
        bad.append("wrong input: a graph file that differs from its pin was not refused")
    # subjects at rest before the next one is timed
    lingering = [c for c in cells if c["job"] == "linger"]
    if len(lingering) != 2:
        bad.append(f"linger: {len(lingering)} cells, expected the plant and its twin")
    for c in lingering:
        if not 0.15 <= (c.get("settle") or 0) < 1.0:
            bad.append(f"linger {c['subject']['name']}: waited {c.get('settle')} s for a thread that works 0.3 s after the answer")
        if not a.allow_busy and any(f.startswith("busy-machine") for f in V.timing_flags(c, jobs.get(("linger", "all")))):
            bad.append(f"linger {c['subject']['name']}: flagged busy-machine although the runner waits for the subject before it")
    # memory: per call, the whole process group, and not carried over to the next call
    for g in ("road8", "dkron8"):
        for e, lo, hi, procs in (("alloc", mb - 4, mb + 40, 1), ("alloc_child", mb - 4, mb + 48, 2), ("rest", 0, 8, 1)):
            for c in cell("plants", "plant_honest", e, g):
                m = c.get("memory") or {}
                if not m or not lo <= m["call_mb"] <= hi or m["processes"] < procs:
                    bad.append(f"memory {g} {e}: {m} (expected {lo} to {hi} MB above the memory before the call, {procs} processes)")
    expect("plants", "plant_halfwork", "bfs", "unequal-work")
    expect("plants", "plant_first_only", "bfs", "unequal-work (after a timed call")
    expect("plants", "plant_batch", "bfs", "batch-short")
    for c in cell("plants", "plant_garbage", "work"):  # 20 ms, or 60 ms where the runner does not have it collect first
        if c["status"] != "ok" or max(c["samples"]) > 0.04 or "collect" not in c:
            bad.append(f"plant_garbage work: a timed call paid for the garbage of the one before ({c['samples']}, collect {c.get('collect')})")
    for t in ("networkx", "pyigraph"):
        expect("plants", t, "bfs", "unequal-work", False)
    for c in cell("plants", "plant_wrong_graph", "bfs"):
        if c["status"] != "wrong-graph":
            bad.append(f"wrong-graph plant: status {c['status']}")
    for g in ("road8", "dkron8"):
        for t, flag in (("plant_bc_lost", "unequal-work (sum"), ("plant_bc_moved", "unequal-work (id_sum"),
                        ("plant_bc_sources", "unequal-work (sum")):
            expect("between", t, "betweenness", flag, graph=g)
        for t in ("networkx", "pyigraph"):
            for flag in ("unequal-work", "work-unproven"):
                expect("between", t, "betweenness", flag, False, graph=g)
    # direction: on the directed graph a backwards reading is refused at load, an undirected search is unequal work
    for c in cell("plants", "plant_reversed", "bfs", "dkron8"):
        if c["status"] != "wrong-graph" or "out_sq" not in c.get("note", ""):
            bad.append(f"reversed plant: status {c['status']} ({c.get('note', '')})")
    expect("plants", "plant_ignore_direction", "bfs", "unequal-work", graph="dkron8")
    for t in ("networkx", "pyigraph", "plant_honest"):
        expect("plants", t, "bfs", "unequal-work", False, graph="dkron8")
    for g in ("road8", "kron8", "dkron8"):
        for e in ("bfs", "components", "pagerank", "triangles", "betweenness", "closeness", "triad_census"):
            peer = "pyigraph" if e == "components" else "networkx"  # networkx returns the number of components alone
            if e == "triad_census" and g != "dkron8":
                if [c for c in cells if c["job"] == "candidate" and c["entry"] == e and c["graph"]["name"] == g]:
                    bad.append(f"triad_census ran on the undirected {g}")
                continue
            for c in cell("candidate", "example-candidate", e, g):
                # road8 has no triangle: the right answer is 0 at every node, and no subject can show work with it
                none = "work-unproven (the right answer is 0" if (g, e) == ("road8", "triangles") else None
                if none and not any(f.startswith(none) for f in c["flags"]):
                    bad.append(f"example candidate {g} {e}: a right answer of 0 throughout is not flagged ({c['flags']})")
                if c["status"] != "ok" or [f for f in c["flags"] if not (a.allow_busy and f.startswith("busy-machine")) and not (none and f.startswith(none))]:
                    bad.append(f"example candidate {g} {e}: status {c['status']} flags {c['flags']} {c.get('note', '')}")
                if V.declared_class(meas, c) != V.declared_class(meas, next(x for x in cells if x["job"] == "candidate" and x["subject"]["name"] == peer and x["entry"] == e)):
                    bad.append(f"example candidate {e}: work class differs from {peer}'s")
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
    if os.path.exists(rows_csv):
        os.remove(rows_csv)
    p = run([os.path.join(HERE, "run.py"), "--adapters-dir", plants, "--tools", "plant_honest", "--graphs", "road8", "--measures", "bfs",
             "--cache", a.cache, "--out", rows_csv] + busy_ok)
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
