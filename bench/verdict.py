#!/usr/bin/env python3
"""Verdicts from the cell records of bench/rounds.py: timing-truth checks, machine load, equal work,
ratios with bootstrap intervals, the A/A control, and the published page.

    python3 bench/verdict.py report cells/*.jsonl --page bench/results/hosted.md --csv bench/results/hosted-ratios.csv
    python3 bench/verdict.py export --tools-only cells/*.jsonl -o tools.jsonl
    python3 bench/verdict.py rows cells/*.jsonl -o rows.csv          # rows in the hosted.csv schema

Checks per cell (flags; a flagged cell gets no ratio). A timed request is one call, or a batch of
`repeats` calls; the checks are made on requests, so a batch of short calls is held to them too.
- clock: the subject's own time of a request may not exceed the runner's wall time of it
  (`clock-fast`), and may not leave out more than CLOCK_ABS seconds and more than CLOCK_REL of it
  (`time-outside-clock`, on the median over the samples), unless the subject declares what its clock
  leaves out. With requests of at least 50 ms (rounds.py BATCH_S) a subject that passes has shaved at
  most about 6% off its time, less than the band.
  A subject that declares a coarse clock (`clock_resolution`, seconds) is not compared on calls
  shorter than RESOLUTION_FACTOR steps of it (`clock-resolution`).
- threads: CPU time of the subject's process group over all timed requests, divided by their wall
  time, may not exceed the threads the subject says it used by more than half a core
  (`threads-exceed`; on the requests of at least CHECK_REQ_S, and only with CHECK_MIN_S of them in
  the cell: the CPU clock ticks every 10 ms). In mode `one` a subject must say it used one thread (`not-one-thread`) and, where the
  runner held it to one CPU, every thread of its group must still be held there after the rounds
  (`not-pinned`).
- load: the CPU time everything else on the machine used during the timed requests, divided by
  their wall time, may not exceed the job's load limit in cores (`busy-machine`; same minimum of wall
  time). A cell without that measurement (records made before it existed) is not checked and is
  counted as such on the page.
- equal work: subjects are compared only within one thread mode and one declared work class
  (measures.yaml `work`); within a class, digest keys under `check` must agree; a subject outside
  the majority is flagged `unequal-work` (two that disagree with no majority: `digest-disagrees`, both).
  A cell of the measure's default class whose digest holds none of the check keys cannot be held to
  the others' work: `work-unproven`. A measure with `work: reference` (betweenness) is held to numbers
  computed from the graph file (bench/reference.py, in the record as `reference`) in place of the other
  subjects, in every class: a digest that differs is `unequal-work`, even when every subject has the
  same wrong one; one that lacks a number is `work-unproven`.
- samples: fewer than 7 timed samples: `few-samples`.
- matched threads: the reference of a tool is one that ran the same number of threads (in mode `one`
  always one; in mode `all` tools that used four cores are compared with each other and tools that
  used one with each other), so no verdict sets four threads against one.

Ratio = median time of the subject / median time of the class reference, from the same job and mode
(same machine, interleaved rounds), with a 95% bootstrap interval that resamples rounds (paired). The
interval measures the spread between the rounds of two running processes; it does not cover what
differs between two starts of the same program. The A/A pair (the control tool run as two subjects)
measures that: the band of a job is the largest of 10%, the median A/A half-width and the 95th
percentile of the A/A pairs' distance from 1 (the largest distance with fewer than 20 pairs). A ratio
is `faster` or `slower` when its whole interval clears the band (marked "wide interval" when the
interval is wider than the band on a log scale), `within band` when its whole interval lies inside
the band, and `unresolved` otherwise. The page counts the A/A pairs whose interval holds 1 and those
the band itself would call faster or slower.
"""
from __future__ import annotations

import argparse
import collections
import csv
import json
import math
import os
import random
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

MIN_SAMPLES = 7
BAND = 0.10
CLOCK_ABS = 0.003       # seconds of a request a subject's clock may leave out
CLOCK_REL = 0.05        # or this share of the request, whichever is larger
RESOLUTION_FACTOR = 20  # a call must take this many steps of the subject's declared clock, or it is not timed by it
THREADS_MARGIN = 0.5    # cores above the declared threads
CHECK_REQ_S = 0.03      # the checks that read 10 ms CPU ticks use requests of at least this wall time,
CHECK_MIN_S = 0.1       # and need this much of it in a cell
LOAD_LIMIT = 0.25       # cores of foreign CPU time per second of timed wall time (rounds.py LOAD_LIMIT)
REFERENCE_PREFERENCE = ["pyigraph", "igraph", "networkx", "networkit", "graphtool", "network", "ergm"]
MODE_LABEL = {"one": "one thread", "all": "all cores"}
MODE_ORDER = {"one": 0, "all": 1}


def mode_of(rec):
    """The thread mode of a record; records made before modes existed offered every CPU."""
    return rec.get("mode") or "all"


def read_all(paths):
    """({(job, mode): job record}, cells, refused records) of record files (plain or .gz)."""
    import gzip
    jobs, cells, refused = {}, [], []
    for p in paths:
        with (gzip.open(p, "rt") if str(p).endswith(".gz") else open(p)) as f:
            for ln in f:
                if not ln.strip():
                    continue
                d = json.loads(ln)
                if d.get("kind") == "job":
                    jobs[(d["job"], mode_of(d))] = d
                elif d.get("kind") == "cell":
                    cells.append(d)
                elif d.get("kind") == "refused":
                    refused.append(d)
    return jobs, cells, refused


def read(paths):
    return read_all(paths)[:2]


def declared_class(meas, cell):
    """The work class: the subject's own declaration, else measures.yaml for its adapter, else the default."""
    if cell.get("work"):
        return cell["work"]
    w = (meas["measures"].get(cell["entry"], {}) or {}).get("work") or {}
    for key, cls in (w.get("marks") or {}).items():
        if key in (cell.get("digest") or {}):
            return cls
    return (w.get("tools") or {}).get(cell["subject"]["adapter"], w.get("default", ""))


def per_second(cell, key):
    """The sum of the per-request quantity `key` (CPU seconds) over the cell's timed requests of at
    least CHECK_REQ_S, per second of their wall time; None without the measurement or with less than
    CHECK_MIN_S of such wall time."""
    reps = cell.get("repeats") or 1
    q, o = cell.get(key) or [], cell.get("outer") or []
    if not q or len(q) != len(o) or any(x is None for x in q):
        return None
    pairs = [(x * reps, w * reps) for x, w in zip(q, o) if w * reps >= CHECK_REQ_S]
    wall = sum(w for _, w in pairs)
    return sum(x for x, _ in pairs) / wall if wall >= CHECK_MIN_S else None


def foreign_cores(cell):
    """Cores of foreign CPU time during the cell's timed requests, or None (per_second)."""
    return per_second(cell, "foreign")


def cpu_cores(cell):
    """Cores of the subject's own CPU time during the cell's timed requests, or None (per_second)."""
    return per_second(cell, "cpu")


def timing_flags(cell, job=None):
    """The timing-truth and load flags of one ok cell (see the module text)."""
    if cell["entry"] == "load":
        return []  # one load per session start: its wall time includes reading the file, by design
    job = job or {}
    flags = []
    reps = cell.get("repeats") or 1
    s, o = cell.get("samples") or [], cell.get("outer") or []
    if len(s) < MIN_SAMPLES:
        flags.append("few-samples")
    pairs = [(i * reps, x * reps) for i, x in zip(s, o)]  # whole requests
    if pairs:
        if any(i > x * 1.02 + 0.002 for i, x in pairs):
            flags.append("clock-fast")
        gap = statistics.median([x - i for i, x in pairs])
        if gap > max(CLOCK_ABS, CLOCK_REL * statistics.median([x for _, x in pairs])) and not cell["subject"].get("outside_clock"):
            flags.append("time-outside-clock")
    res = cell["subject"].get("clock_resolution")
    if res and s and statistics.median(s) < RESOLUTION_FACTOR * float(res):
        flags.append(f"clock-resolution (its clock counts in steps of {float(res):.3g} s)")
    th = cell.get("threads") or 1
    used = cpu_cores(cell)
    if used is not None and used > th + THREADS_MARGIN:
        flags.append("threads-exceed")
    if mode_of(cell) == "one":
        if th != 1:
            flags.append(f"not-one-thread (declares {th})")
        if job.get("pinned_cpus") and (cell.get("cpus_allowed") or 0) != len(job["pinned_cpus"]):
            flags.append(f"not-pinned (its threads may run on {cell.get('cpus_allowed') or 'an unknown number of'} CPUs)")
    busy = foreign_cores(cell)
    if busy is not None and busy > float(job.get("load_limit") or LOAD_LIMIT):
        flags.append(f"busy-machine ({busy:.2f} cores of other work)")
    return flags


def close(x, y, rtol):
    try:
        return abs(float(x) - float(y)) <= rtol * max(abs(float(x)), abs(float(y)), 1e-300)
    except (TypeError, ValueError):
        return x == y


def reference_flag(cell, keys, why=""):
    """The flag of an ok cell held to its record's `reference` (bench/reference.py), or None. `why`: the
    reason the subject's tool can give no proof (measures.yaml no_proof)."""
    dig, ref = cell.get("digest") or {}, cell.get("reference") or {}
    lack = [k for k in keys if k not in dig]
    if lack:
        return f"work-unproven ({why or 'its digest lacks ' + ', '.join(lack)})"
    if "rtol" not in ref or any(k not in ref for k in keys):
        return "work-unproven (the record holds no reference)"
    for k in keys:
        a, b = (x if isinstance(x, list) else [x] for x in (dig[k], ref[k]))
        if len(a) != len(b):
            return f"unequal-work ({k} has {len(a)} values, not {len(b)})"
        for x, y in zip(a, b):
            if isinstance(x, bool) or not isinstance(x, (int, float)) or not abs(x - y) <= ref["rtol"] * abs(y):
                return f"unequal-work ({k} {x} vs {y} from the graph)"
    return None


def work_flags(cells, meas):
    """{id(cell): [flags]} for cells of one (job, graph, entry), by class and check keys."""
    out = collections.defaultdict(list)
    work = (meas["measures"].get(cells[0]["entry"], {}) or {}).get("work") or {}
    chk, default = work.get("check") or {}, work.get("default")
    by_class = collections.defaultdict(list)
    for c in cells:
        if c["status"] == "ok":
            by_class[declared_class(meas, c)].append(c)
            if work.get("reference"):
                f = reference_flag(c, work["reference"], (work.get("no_proof") or {}).get(c["subject"]["adapter"], ""))
                if f:
                    out[id(c)].append(f)
            if chk and declared_class(meas, c) == default and not set(chk) & set(c.get("digest") or {}):
                out[id(c)].append(f"work-unproven (its digest has none of {', '.join(sorted(chk))})")
    for cls, cs in by_class.items():
        for key, rtol in chk.items():
            have = [c for c in cs if key in (c.get("digest") or {})]
            if len(have) < 2:
                continue
            groups = []
            for c in have:
                for g in groups:
                    if close(g[0]["digest"][key], c["digest"][key], float(rtol)):
                        g.append(c)
                        break
                else:
                    groups.append([c])
            groups.sort(key=len, reverse=True)
            if len(groups) == 1:
                continue
            if len(groups[0]) > len(have) / 2:
                for g in groups[1:]:
                    for c in g:
                        out[id(c)].append(f"unequal-work ({key} {c['digest'][key]} vs {groups[0][0]['digest'][key]})")
            else:
                for c in have:
                    out[id(c)].append(f"digest-disagrees ({key})")
    return out


def median(xs):
    return statistics.median(xs) if xs else float("nan")


def ratio_interval(a, b, n=2000, seed=1):
    """median(a) / median(b) and its 95% bootstrap interval, resampling rounds (pairs a[i], b[i])."""
    k = min(len(a), len(b))
    a, b = a[:k], b[:k]
    r = median(a) / median(b)
    rng = random.Random(seed)
    boot = []
    for _ in range(n):
        idx = [rng.randrange(k) for _ in range(k)]
        mb = median([b[i] for i in idx])
        if mb > 0:
            boot.append(median([a[i] for i in idx]) / mb)
    boot.sort()
    return r, boot[int(0.025 * len(boot))], boot[min(int(0.975 * len(boot)), len(boot) - 1)]


def halfwidth(r, lo, hi):
    return (hi - lo) / 2 / r if r > 0 else float("inf")


def job_band(pairs):
    """The band of a job from its A/A pairs: the largest of BAND, the median half-width of their
    intervals, and the 95th percentile of their distance from 1 (the largest with fewer than 20)."""
    if not pairs:
        return BAND
    dev = sorted(abs(x["ratio"] - 1) for x in pairs)
    p95 = dev[-1] if len(dev) < 20 else dev[math.ceil(0.95 * len(dev)) - 1]
    return max(BAND, median([x["halfwidth"] for x in pairs]), p95)


def analyse(jobs, cells, meas):
    """Returns (aa rows, ratio rows, {(job, mode): band}); every cell gets its `flags`."""
    for c in cells:
        c["flags"] = timing_flags(c, jobs.get((c["job"], mode_of(c)))) if c["status"] == "ok" else []
    by_cell = collections.defaultdict(list)
    for c in cells:
        by_cell[(c["job"], mode_of(c), c["graph"]["name"], c["entry"])].append(c)
    for cs in by_cell.values():
        wf = work_flags(cs, meas)
        for c in cs:
            c["flags"] += wf.get(id(c), [])
    def same_program(c):
        """Fit for the A/A pair: two runs of one program need no proof that they did the same work."""
        return all(f.startswith("work-unproven") for f in c["flags"])

    aa = []
    for (job, mode, g, e), cs in by_cell.items():
        ctl = [c for c in cs if c["subject"]["role"] == "control" and c["status"] == "ok" and len(c["samples"]) >= MIN_SAMPLES
               and same_program(c)]
        for t in ctl:
            base = next((c for c in cs if c["subject"]["name"] == t["subject"]["adapter"] and c["status"] == "ok"
                         and len(c["samples"]) >= MIN_SAMPLES and same_program(c)), None)
            if base:
                r, lo, hi = ratio_interval(t["samples"], base["samples"])
                aa.append({"job": job, "mode": mode, "graph": g, "entry": e, "tool": base["subject"]["name"], "ratio": r, "lo": lo, "hi": hi,
                           "halfwidth": halfwidth(r, lo, hi), "median_seconds": median(base["samples"]), "batched": base.get("batched", False)})
    band = {}
    for key in {(c["job"], mode_of(c)) for c in cells}:
        band[key] = job_band([x for x in aa if (x["job"], x["mode"]) == key])
    for x in aa:
        x["verdict"] = classify(x["ratio"], x["lo"], x["hi"], band[(x["job"], x["mode"])])
    rows = []
    for (job, mode, g, e), cs in by_cell.items():
        if e == "load":
            continue
        classes = collections.defaultdict(list)
        for c in cs:
            if c["subject"]["role"] != "control":
                classes[(declared_class(meas, c), c.get("threads") if c["status"] == "ok" else None)].append(c)
        for (cls, _threads), members in classes.items():
            usable = [c for c in members if c["status"] == "ok" and not c["flags"]]
            pref = {t: i for i, t in enumerate(REFERENCE_PREFERENCE)}
            usable_tools = sorted([c for c in usable if c["subject"]["role"] == "tool"],
                                  key=lambda c: (pref.get(c["subject"]["name"], 99), c["subject"]["name"]))
            ref = usable_tools[0] if usable_tools else None
            for c in members:
                busy, mem = foreign_cores(c) if c["status"] == "ok" else None, c.get("memory") or {}
                row = {"job": job, "mode": mode, "group": job.split("/")[0], "graph": g, "entry": e, "label": c["label"], "class": cls,
                       "subject": c["subject"]["name"], "role": c["subject"]["role"], "version": c["subject"].get("version", ""),
                       "status": c["status"], "flags": "; ".join(c["flags"]), "median_seconds": median(c.get("samples") or []) if c["status"] == "ok" else None,
                       "samples": len(c.get("samples") or []), "batched": c.get("batched", False), "threads": c.get("threads"),
                       "reference": ref["subject"]["name"] if ref else "",
                       "reference_threads": ref.get("threads") if ref else None, "ratio": None, "lo": None, "hi": None, "verdict": "",
                       "band": band[(job, mode)], "foreign_cores": busy, "peak_mb": mem.get("above_preload_mb"),
                       "call_mb": mem.get("call_mb"), "note": c.get("note", "")}
                if c["status"] != "ok":
                    row["verdict"] = c["status"]
                elif c["flags"]:
                    row["verdict"] = "flagged"
                elif ref is None:
                    row["verdict"] = "no reference"
                elif c is ref:
                    row.update(ratio=1.0, lo=1.0, hi=1.0, verdict="reference")
                else:
                    r, lo, hi = ratio_interval(c["samples"], ref["samples"])
                    row.update(ratio=r, lo=lo, hi=hi, verdict=classify(r, lo, hi, band[(job, mode)]))
                rows.append(row)
    return aa, rows, band


def classify(r, lo, hi, band):
    """faster / slower when the whole interval clears the band (with "wide interval" when the interval,
    on a log scale, is wider than the band); within band when the whole interval lies inside it;
    otherwise unresolved."""
    wide = math.log(hi / lo) / 2 > math.log(1 + band) if lo > 0 else True
    if hi < 1 / (1 + band):
        return "faster" + (" (wide interval)" if wide else "")
    if lo > 1 + band:
        return "slower" + (" (wide interval)" if wide else "")
    if lo >= 1 / (1 + band) and hi <= 1 + band:
        return "within band"
    return "unresolved"


# ---- outputs ---------------------------------------------------------------------------------------

def fnum(x, p=3):
    return "" if x is None else f"{x:.{p}g}"


def pct(x, p=2):
    return "" if x is None else fnum(100 * x, p) + "%"


def aa_summary(jobs, cells, aa, band, refused=()):
    """One row per (job, mode): the machine, its load, the A/A pairs and what the band does to them."""
    out = []
    for key in sorted(band, key=lambda k: (k[0], MODE_ORDER.get(k[1], 9), k[1])):
        job, mode = key
        j = jobs.get(key) or {}
        env = j.get("environment", {})
        xs = [x for x in aa if (x["job"], x["mode"]) == key]
        mine = [c for c in cells if (c["job"], mode_of(c)) == key and c["status"] == "ok" and c["entry"] != "load"]
        before = [c["load"]["before_cores"] for c in mine if (c.get("load") or {}).get("before_cores") is not None]
        measured = [c for c in mine if foreign_cores(c) is not None]
        out.append({"job": job, "mode": mode, "cpu": env.get("cpu", ""), "cores": env.get("cores_offered", ""),
                    "threads_offered": j.get("threads_offered", ""),
                    "held_to": ("CPU " + ",".join(map(str, j["pinned_cpus"]))) if j.get("pinned_cpus") else ("not held" if mode == "one" else ""),
                    "load_before": max(before) if before else None, "cells": len(mine), "load_measured": len(measured),
                    "busy": sum(1 for c in mine if any(f.startswith("busy-machine") for f in c.get("flags", []))),
                    "refused": sum(1 for r in refused if (r["job"], mode_of(r)) == key),
                    "aa": len(xs), "halfwidth": median([x["halfwidth"] for x in xs]) if xs else None,
                    "max_dev": max(abs(x["ratio"] - 1) for x in xs) if xs else None,
                    "covers": sum(1 for x in xs if x["lo"] <= 1 <= x["hi"]),
                    "called": sum(1 for x in xs if x["verdict"].startswith(("faster", "slower"))), "band": band[key]})
    return out


def page(jobs, aa, rows, band, runs, cells=(), refused=()):
    """Markdown page: hosted-runner ratios with intervals, never combined with the headline tables."""
    L = ["---", "title: Hosted comparisons", "layout: default", "parent: Benchmarks", "nav_order: 1", "---", "",
         "{% raw %}", "", "# Hosted comparisons (GitHub-hosted runners)", "",
         "Generated by `bench/verdict.py` from the `bench` workflow" + (f" (runs {', '.join(runs)})" if runs else "") + ". "
         "These are **hosted-runner timings with intervals, not a defended scoreboard**: the machines are shared and vary "
         "between jobs. Within one job every tool ran on the same machine, interleaved in rotated rounds, so ratios between "
         "tools are meaningful there; absolute seconds are not comparable with the headline tables of the Benchmarks page, "
         "and the two are never combined in one table. Method: `data/benchmarks/method.md`; protocol: `bench/PROTOCOL.md`. "
         "The records every number here is derived from are `bench/results/hosted-cells.jsonl.gz`; "
         "`python3 bench/published.py check` derives this page from them again and fails on any difference.", ""]
    L += ["## Jobs: machine, load and the A/A control", "",
          "Thread modes are never mixed: in mode `one thread` every subject is offered one thread and its process is held to "
          "one CPU; in mode `all cores` every subject is offered every CPU of the runner, and a tool that runs one thread "
          "uses one (the Threads column of each table says what a tool ran with). Load before: cores busy with other work "
          "in the second before a graph's subjects started (the largest over the job's graphs; a graph is refused above the "
          "limit). Busy cells: cells refused a ratio because other work used more than the limit during their timed calls "
          "(of the cells where that was measured). The control tool runs as two separate subjects; their ratio should be 1. "
          "The 95% interval of a ratio covers the spread between rounds only, which is why it holds 1 for fewer than 95% "
          "of the A/A pairs; the band covers the rest: the largest of 10%, the median A/A half-width and the 95th percentile "
          "of the pairs' distance from 1 (the largest distance with fewer than 20 pairs). Called: A/A pairs that the band "
          "would still call faster or slower.", ""]
    L += ["| Job | Mode | Runner CPU | Cores | Held to | Load before | Busy cells | Refused graphs | A/A pairs | Median half-width | "
          "Largest distance from 1 | Interval holds 1 | Band | Called |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for x in aa_summary(jobs, list(cells), aa, band, refused):
        load = "not measured" if x["load_before"] is None else f"{x['load_before']:.2f}"
        busy = f"{x['busy']} of {x['load_measured']}" if x["load_measured"] else "not measured"
        L.append(f"| {x['job']} | {MODE_LABEL.get(x['mode'], x['mode'])} | {x['cpu']} | {x['cores']} | {x['held_to']} | {load} | {busy} | "
                 f"{x['refused']} | {x['aa']} | {pct(x['halfwidth'])} | {pct(x['max_dev'])} | "
                 f"{str(x['covers']) + ' of ' + str(x['aa']) if x['aa'] else ''} | {100 * x['band']:.0f}% | {x['called'] if x['aa'] else ''} |")
    if refused:
        L += ["", "Refused graphs (no cell was timed):", ""]
        L += [f"- {r['job']} ({MODE_LABEL.get(mode_of(r), mode_of(r))}) {r['graph']}: {r['reason']}" for r in refused]
    L += ["", "## Ratios to the class reference", "",
          "Per graph group, thread mode and measure: median seconds, and the ratio of each tool's median time to the reference "
          "of its work class that ran the same number of threads (above 1: slower), with the 95% bootstrap interval: in mode "
          "`all cores` the tools that used every core are compared with each other, and the tools that used one with each other; "
          "a verdict never sets several threads against one. With several replicate jobs (separate machines) "
          "the ratio is the median of the replicates and the interval spans all of theirs. Only tools declaring the same work "
          "are compared; flagged cells (clock, threads, load, unequal work) get no ratio. Peak MB: the resident memory of the "
          "tool's process group at its peak during one call, above what it held before the graph was read (the median of the "
          "replicates; empty where the records do not hold it).", ""]
    unproven = collections.defaultdict(list)
    for c in cells:
        for f in c.get("flags", []):
            if c["subject"]["role"] == "tool" and f.startswith("work-unproven"):
                unproven[(c["subject"]["name"], f.partition(" ")[2])].append(c["entry"])
    if unproven:
        L += ["Some timed cells keep their times and get no ratio (`work-unproven`): nothing in their records proves that the tool did "
              "the same work as the others. What each is missing (`digest`: the numbers computed from the result; betweenness is "
              "held to numbers computed from the graph itself, `bench/reference.py`):", ""]
        L += [f"- {name}: {len(es)} timed cells, {', '.join(sorted(set(es)))}: {why.strip('()')}" for (name, why), es in sorted(unproven.items())]
        L += [""]
    grp = collections.defaultdict(list)
    for r in rows:
        if r["role"] == "candidate":
            continue
        grp[(r["group"], r["mode"], r["graph"], r["entry"], r["class"], r["subject"])].append(r)
    by = collections.defaultdict(list)
    for (gp, mode, g, e, cls, s), rs in grp.items():
        by[(gp, mode, e)].append((g, cls, s, rs))
    for (gp, mode, e) in sorted(by, key=lambda k: (k[0], k[2], MODE_ORDER.get(k[1], 9), k[1])):
        label = by[(gp, mode, e)][0][3][0]["label"]
        L += [f"### {gp}, {MODE_LABEL.get(mode, mode)}: {label}", "",
              "| Graph | Work class | Tool | Threads | Median s | Ratio | 95% interval | Replicates | Verdict | Peak MB |",
              "|---|---|---|---|---|---|---|---|---|---|"]
        for g, cls, s, rs in sorted(by[(gp, mode, e)], key=lambda x: (x[0], x[1], x[3][0]["verdict"] != "reference", x[2])):
            ok = [r for r in rs if r["ratio"] is not None]
            med = [r["median_seconds"] for r in rs if r["median_seconds"] is not None]
            mem = [r["peak_mb"] for r in rs if r.get("peak_mb") is not None and r["status"] == "ok"]
            th = ", ".join(str(t) for t in sorted({r["threads"] for r in rs if r["threads"] is not None}))
            if len({r["reference"] for r in ok}) > 1:
                rt, iv, v = "", "", "references differ between replicates (" + ", ".join(sorted({r["reference"] for r in ok})) + ")"
            elif ok:
                ratio = median([r["ratio"] for r in ok])
                lo, hi = min(r["lo"] for r in ok), max(r["hi"] for r in ok)
                b = max(r["band"] for r in ok)
                v = "reference" if all(r["verdict"] == "reference" for r in ok) else classify(ratio, lo, hi, b)
                iv = "" if v == "reference" else f"[{lo:.3g}, {hi:.3g}]"
                rt = "1" if v == "reference" else f"{ratio:.3g}"
            else:
                rt, iv = "", ""
                v = "; ".join(sorted({(r["verdict"] + (f" ({r['flags']})" if r["flags"] else "")) for r in rs}))
            batched = " (batched)" if any(r["batched"] for r in rs) else ""
            L.append(f"| {g} | {cls} | {s} | {th} | {fnum(median(med)) if med else ''}{batched} | {rt} | {iv} | {len(rs)} | {v} | "
                     f"{fnum(median(mem), 4) if mem else ''} |")
        L.append("")
    L += ["(batched): a call shorter than the batch length of its job (50 ms; 1 ms in records made before 22 December 2026), "
          "repeated within one request to about that length; the time is the mean of the batch.", "", "{% endraw %}", ""]
    return "\n".join(L)


def csv_text(rows, cols):
    import io
    f = io.StringIO()
    w = csv.DictWriter(f, cols, extrasaction="ignore", lineterminator="\n")
    w.writeheader()
    for r in rows:
        w.writerow({k: (f"{v:.6g}" if isinstance(v, float) else v) for k, v in r.items()})
    return f.getvalue()


def write_csv(path, rows, cols):
    os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
    with open(path, "w", newline="") as f:
        f.write(csv_text(rows, cols))


RATIO_COLS = ["job", "mode", "group", "graph", "entry", "class", "subject", "role", "version", "status", "samples", "batched", "threads",
              "median_seconds", "reference", "reference_threads", "ratio", "lo", "hi", "band", "verdict", "flags", "foreign_cores", "peak_mb", "call_mb"]
AA_COLS = ["job", "mode", "graph", "entry", "tool", "median_seconds", "ratio", "lo", "hi", "halfwidth", "batched", "verdict"]
LEGACY = ["suite", "graph", "nodes", "edges", "measure", "tool", "tool_version", "seconds", "peak_megabytes", "threads", "thread_mode",
          "job", "status"]
TOOL_ID = {"nx_parallel": "nx-parallel"}


def sort_ratios(rows):
    return sorted(rows, key=lambda r: (r["job"], MODE_ORDER.get(r["mode"], 9), r["mode"], r["graph"], r["entry"], r["class"], r["subject"]))


def sort_aa(aa):
    return sorted(aa, key=lambda r: (r["job"], MODE_ORDER.get(r["mode"], 9), r["mode"], r["graph"], r["entry"]))


def legacy_rows(cells):
    """Rows in the hosted.csv schema (suite `hosted`): tools only, median seconds of the samples, the
    thread mode and the job. `peak_megabytes` is the peak resident memory of the subject's process
    group during one call above what it held before the graph was read, and is left empty for records
    that did not take it per call (those made before the `memory` part existed)."""
    out = []
    st = {"ok": "ok", "over-budget": "over-budget"}
    for c in cells:
        if c["subject"]["role"] != "tool" or c["status"] in ("unsupported", "not-installed"):
            continue
        s = c.get("samples") or []
        mem = (c.get("memory") or {}).get("above_preload_mb")
        out.append({"suite": "hosted", "graph": c["graph"]["name"], "nodes": c["graph"]["n"], "edges": c["graph"]["m"],
                    "measure": c["label"], "tool": TOOL_ID.get(c["subject"]["adapter"], c["subject"]["adapter"]),
                    "tool_version": c["subject"].get("version", ""),
                    "seconds": f"{statistics.median(s):.6g}" if s and c["status"] == "ok" else "",
                    "peak_megabytes": f"{mem:.6g}" if mem is not None and c["status"] == "ok" else "",
                    "threads": c.get("threads") if c.get("threads") is not None else "", "thread_mode": mode_of(c), "job": c["job"],
                    "status": st.get(c["status"], "error")})
    return out


def outputs(paths, runs=None):
    """{"page", "ratios", "aa"}: the texts of the published page and tables derived from record files."""
    import yaml
    with open(os.path.join(HERE, "measures.yaml")) as f:
        meas = yaml.safe_load(f)
    jobs, cells, refused = read_all(paths)
    aa, rows, band = analyse(jobs, cells, meas)
    if runs is None:
        runs = sorted({str(j["run"]) for j in jobs.values() if j.get("run")})
    return {"page": page(jobs, aa, rows, band, runs, cells, refused), "ratios": csv_text(sort_ratios(rows), RATIO_COLS),
            "aa": csv_text(sort_aa(aa), AA_COLS), "_": (jobs, cells, refused, aa, rows, band)}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=["report", "export", "rows"])
    ap.add_argument("cells", nargs="+")
    ap.add_argument("--page")
    ap.add_argument("--csv", help="ratio rows")
    ap.add_argument("--aa-csv")
    ap.add_argument("--json", help="everything, one JSON document")
    ap.add_argument("--tools-only", action="store_true", help="export: drop candidate records")
    ap.add_argument("-o", "--output")
    ap.add_argument("--runs", default=None, help="comma-separated run ids for the page (default: those of the job records)")
    a = ap.parse_args()
    if a.action == "export":
        if not a.tools_only:
            sys.exit("export needs --tools-only")
        jobs, cells, refused = read_all(a.cells)
        with open(a.output, "w") as f:
            for j in jobs.values():
                keep = {c["subject"]["name"] for c in cells if c["subject"]["role"] != "candidate"}
                f.write(json.dumps(j | {"subjects": [s for s in j.get("subjects", []) if s in keep]}) + "\n")
            for r in refused:
                f.write(json.dumps(r) + "\n")
            for c in cells:
                if c["subject"]["role"] != "candidate":
                    f.write(json.dumps(c) + "\n")
        return 0
    if a.action == "rows":
        write_csv(a.output, legacy_rows(read(a.cells)[1]), LEGACY)
        return 0
    out = outputs(a.cells, None if a.runs is None else [r for r in a.runs.split(",") if r])
    jobs, cells, refused, aa, rows, band = out["_"]
    for path, key in ((a.csv, "ratios"), (a.aa_csv, "aa"), (a.page, "page")):
        if path:
            os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
            with open(path, "w", newline="") as f:
                f.write(out[key])
    if a.json:
        with open(a.json, "w") as f:
            json.dump({"band": {f"{j} {m}": b for (j, m), b in band.items()}, "aa": aa, "ratios": rows}, f, indent=1)
    ws = [x["halfwidth"] for x in aa]
    flagged = [r for r in rows if r["flags"]]
    print(f"{len(cells)} cells, {len(rows)} ratio rows, {len(flagged)} flagged; A/A half-width median "
          f"{100 * median(ws):.2f}% max {100 * max(ws):.2f}% over {len(ws)} cells" if ws else f"{len(cells)} cells, no A/A pairs")
    for x in aa_summary(jobs, cells, aa, band, refused):
        print(f"JOB {x['job']} {x['mode']}: band {100 * x['band']:.0f}%, A/A {x['aa']} pairs, {x['covers']} hold 1, {x['called']} called; "
              f"busy cells {x['busy']} of {x['load_measured']} measured; load before {x['load_before']}")
    for r in refused:
        print(f"REFUSED {r['job']} {mode_of(r)} {r['graph']}: {r['reason']}")
    for r in flagged:
        print(f"FLAG {r['job']} {r['mode']} {r['graph']} {r['entry']} {r['subject']}: {r['flags']}")
    for c in cells:
        if c["status"] not in ("ok", "unsupported"):
            print(f"STATUS {c['job']} {mode_of(c)} {c['graph']['name']} {c['entry']} {c['subject']['name']}: {c['status']} {c.get('note', '')[-160:]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
