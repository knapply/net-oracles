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
  (`time-outside-clock`, on the median over the samples), whatever the subject says of it. Only an adapter that starts
  another program for each request (measures.yaml `kernel_programs`; never a candidate) is timed by that program's clock,
  and one more call in a request may not cost the runner more than that clock says (`clock-short`). With requests of at least 50 ms (rounds.py BATCH_S) a subject that passes has shaved at
  most about 6% off its time, less than the band; of a shorter request it may leave out CLOCK_SHORT at most
  (of one of BATCH_MAX calls, each under 5 us, CLOCK_ABS: 0.3 us a call).
  A subject that declares a coarse clock (`clock_resolution`, seconds) is not compared on calls
  shorter than RESOLUTION_FACTOR steps of it (`clock-resolution`).
- threads: CPU time of the subject's process group over all timed requests, divided by their wall
  time, may not exceed the threads the subject says it used by more than the CPU clock can err (cores_limit)
  (`threads-exceed`; on the requests of at least CHECK_REQ_S, and only with CHECK_MIN_S of them in
  the cell: the CPU clock ticks every 10 ms), nor the threads offered, whatever it says and whatever its mask is when it is read
  back; where that cannot be measured, `cores-unmeasured`. In mode `one` a subject must say it used one thread (`not-one-thread`) and, where the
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
  the others' work: `work-unproven`. A measure with `work: reference` (every one of the graph
  groups) is held to numbers computed from the graph file (bench/reference.py, in the record as
  `reference`) in place of the other subjects, in every class: a digest that differs is `unequal-work`,
  even when every subject has the same wrong one; one that lacks a number is `work-unproven`.
- conversion: a backend whose adapter made it convert the graph again in every call (measures.yaml
  `conversion`) is not compared with tools that convert it once: `conversion-in-call`.
- samples: fewer than 7 timed samples: `few-samples`.
- every timed answer: the digest is taken after every timed request, from the request's own answer, and each is
  held to the graph like the first (`unequal-work (after a timed call: ...)`; `rounds-unchecked` when some
  are missing). The requests are alike, so a subject cannot tell a call that counts from one that is checked.
  Of a batch only the last answer is seen: a call alone, timed after the rounds, may not take much longer than a
  call of the batch (`batch-short`).
- kept answers: after the rounds every subject loads the same graph under other node names and is timed on one call at once
  (rounds.py unseen_calls); for the triad census, which no names change, a few pairs of arcs are exchanged too. An answer to another graph is `unequal-work (on the same graph under other names: ...)`; a call that takes far
  longer than one on the graph it had is `kept-answer`; a cell where it could not be asked is `unseen-unchecked`. `faster` and
  `slower` must hold between these calls too, or the ratio is `unresolved`. Handing over a digest may not take
  the time of the work (`late-work`): it is held to what the same subject takes on a graph with as many nodes and next to no
  edges, so on a fast machine and a slow one alike, and what it takes beyond that counts with the call for `faster` and `slower`; and no process may leave the group whose memory is read (`left-group`). The limits, what
  they were chosen from and what no rule here can see: bench/PROTOCOL.md, "An answer has to be worked out".
- cores: what counts is the cores a subject used, measured (its CPU time over the wall time of its timed
  requests), not the threads it declares. In mode `one` a subject has used one only where its process was held to
  one CPU (`not-pinned` otherwise). In mode `all` a ratio is given only between tools that each used more than one
  core, MORE_THAN_ONE, with both figures beside it; a tool that used one has its ratio in mode `one`.

- alone: every other subject is stopped while one is timed; one that could run all the same is `not-alone`, and records of
  this protocol (PROTOCOL) that do not say it are too.
- rest: a subject that went on using CPU for the whole second after an answer that the runner waits is `not-at-rest`: it works off the clock.
- memory of the machine: the stopped subjects keep theirs; `short-of-memory` where less than MEMORY_LEFT of it was left after a timed request.
- pages: `paged` where most of the timed requests had to wait for a page from a disk: memory was short, or the page cache had been emptied.

Replicates (`join_replicates`): a tool's cell is clean only when every replicate job that was planned finished it
without a flag. Else the worst flag is shown with its count (`over-budget in 2 of 3`), and unless that is one
of SOFT (the machine was busy, the clock too coarse) the tool gets no ratio at all, in no replicate.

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
import re
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

PROTOCOL = "bench-cell/2"  # the way of measuring of this version (rounds.py SCHEMA); records of an earlier one are shown, never mixed with it
SETTLE_FAILED = 9.0     # rounds.py
MIN_SAMPLES = 7
BAND = 0.10
CLOCK_ABS = 0.003       # seconds of a request a subject's clock may leave out
CLOCK_REL = 0.05        # or this share of the request, whichever is larger
CLOCK_SHORT = 0.10      # but never more than this share: a request of 2 ms has no 3 ms to leave out. Not asked of a request of
BATCH_MAX = 10000       # as many calls as the runner sends at most (rounds.py): 3 ms of it are 0.3 us of a call, and the request itself takes 0.2 ms
RESOLUTION_FACTOR = 20  # a call must take this many steps of the subject's declared clock, or it is not timed by it
CHECK_REQ_S = 0.03      # the checks that read 10 ms CPU ticks use requests of at least this wall time,
CHECK_MIN_S = 0.1       # and need this much of it in a cell
INSTRUMENT = {"d8": "a check of the instrument"}  # groups of graphs so small that they test the runner, not the speed of a tool
# A tool used more than one core when its CPU time per second of wall time is above this. The CPU clock counts
# user and system time in whole ticks of 10 ms, each rounded down: the difference of two readings is off by
# TICK_SD = 5.8 ms (one standard deviation: two roundings, twice), so the shortest cell (7 requests of 50 ms) by
# 5.8 x sqrt(7) / 350 = 4.4%. A cell held to one CPU cannot use more than 1, yet may read more: 36 of the 3,433 of run
# 51712761019 read above 1.05 and one 1.12. What no reading may pass is therefore 4 deviations above (cores_limit).
MORE_THAN_ONE = 1.10
TICK_SD = 0.0058
OVERHEAD_S = 1e-4       # a reference call shorter than this is mostly the cost of the call itself
MEMORY_RESOLVES = 1.0   # MB: what earlier measures may leave resident (rounds.py LEFT_MB), so a smaller figure says no more than that
# A call alone against a call of a batch (`batch-short`). A call alone pays what a batch pays once: caches gone cold and
# sleeping threads to wake. In 5,081 honest cells of hosted runs that made it at most 5.2 times as long, and 0.35 ms longer
# where it was more than 3 times. More than SINGLE_ANY times is never that, on a fast machine or a slow one: both times
# scale with its speed. From SINGLE_FACTOR times on it must also be SINGLE_ABS seconds longer, because the one-time cost
# weighs most on short calls.
SINGLE_ANY = 10
SINGLE_FACTOR = 3.5
SINGLE_ABS = 5e-4
# The first call on a graph the subject had not seen against a call alone on the one it had (`kept-answer`): see
# bench/PROTOCOL.md, "An answer has to be worked out", for the measurements behind these.
KEPT_FACTOR, KEPT_ABS = 4, 3e-3         # longer by more than 4 times its call and 3 ms
KEPT_ANY, KEPT_ANY_ABS = 20, 1e-3       # or by more than 20 times its call, and 1 ms
MARGINAL = 1.15         # what one more call may cost by the runner's clock, in times what the program's own clock says
FETCH_ABS, FETCH_NODE = 5e-3, 4e-6      # seconds, and seconds per node, that the digest of an answer may take to hand over
LATE_ABS, LATE_CALL = 5e-4, 0.5         # and seconds, and times its call, that it may take beyond that of an answer that needed no work
LATER_FACTOR, LATER_MB = 2, 16  # what the timed calls may take beyond the measured one before its memory is no figure
MEMORY_LEFT = 0.10      # of the machine's memory has to be free while a subject is timed: the others are stopped and keep theirs
LOAD_LIMIT = 0.25       # cores of foreign CPU time per second of timed wall time (rounds.py LOAD_LIMIT)
REFERENCE_PREFERENCE = ["pyigraph", "igraph", "networkx", "networkit", "graphtool", "network", "ergm"]
MODE_LABEL = {"one": "one thread", "all": "all cores"}
MODE_ORDER = {"one": 0, "all": 1}
UNRECORDED_COMMIT = "not in them (run 51388136035 was made at `ecd07a7783112cb24f7e1a4b4a15b60e7fe4f52d`, says the workflow)"
# what the graphs of the published records say, for records made before rounds.py wrote it into each cell:
# {sha256 of the graph file: {measure: bench/reference.py reference}} (python3 bench/reference.py)
DEFINITIONS = os.path.join(HERE, "results", "reference-definitions.json")
REFERENCES = os.path.join(HERE, "results", "hosted-references.json")


# labels of old records that said something else than what was timed
RELABEL = {"load (read and build; memory = resident graph)": "load (build the graph from arrays in memory; memory = resident graph)"}


def mode_of(rec):
    """The thread mode of a record; records made before modes existed offered every CPU."""
    return rec.get("mode") or "all"


def read_all(paths):
    """({(job, mode): job record}, cells, refused records) of record files (plain or .gz), all made by one way of measuring."""
    import gzip
    jobs, cells, refused, made = {}, [], [], set()
    known = json.load(open(REFERENCES)) if os.path.exists(REFERENCES) else {}
    for p in paths:
        with (gzip.open(p, "rt") if str(p).endswith(".gz") else open(p)) as f:
            for ln in f:
                if not ln.strip():
                    continue
                d = json.loads(ln)
                if d.get("kind") in ("job", "cell", "refused"):  # smoke.py has the lines of run.py, which are no records of a session, in the same file
                    made.add(d.get("schema"))
                if d.get("kind") == "job":
                    jobs[(d["job"], mode_of(d))] = d
                elif d.get("kind") == "cell":
                    d["label"] = RELABEL.get(d["label"], d["label"])
                    ref = known.get(d["graph"].get("sha256"), {}).get(d["entry"])
                    if ref and "reference" not in d:
                        d["reference"] = ref
                    cells.append(d)
                elif d.get("kind") == "refused":
                    refused.append(d)
    if len(made) > 1:
        raise ValueError(f"records of different protocols are never put together: {', '.join(sorted(map(str, made)))} in {', '.join(map(str, paths))}")
    return jobs, cells, refused


def read(paths):
    return read_all(paths)[:2]


def declared_class(meas, cell):
    """The work class: the subject's own declaration, else measures.yaml for its adapter,
    else the one a key of its digest marks, else the default."""
    if cell.get("work"):
        return cell["work"]
    w = (meas["measures"].get(cell["entry"], {}) or {}).get("work") or {}
    if cell["subject"]["adapter"] in (w.get("tools") or {}):
        return w["tools"][cell["subject"]["adapter"]]
    for key, cls in (w.get("marks") or {}).items():
        if key in (cell.get("digest") or {}):
            return cls
    return w.get("default", "")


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


def cores_limit(cell, cores):
    """The most that `cores` cores may read on the CPU clock in this cell: MORE_THAN_ONE's margin, or 4 deviations of the
    clock's rounding over the cell's requests where that is more."""
    reps = cell.get("repeats") or 1
    walls = [w * reps for w in cell.get("outer") or [] if w * reps >= CHECK_REQ_S]
    return cores + max(MORE_THAN_ONE - 1, 4 * TICK_SD * math.sqrt(len(walls)) / sum(walls) if walls else 0)


def ran_on(cell):
    """"one" or "several": the cores the subject used, measured, not declared. In mode `one` it is one only
    where the process was held to one CPU, read back after the rounds, and the CPU clock says no more. None where the record cannot say."""
    used = cpu_cores(cell)
    if mode_of(cell) == "one":
        return None if cell.get("cpus_allowed") != 1 else "several" if (used or 0) > cores_limit(cell, 1) else "one"
    return None if used is None else "several" if used > MORE_THAN_ONE else "one"


def memory_hidden(cell):
    """Why the memory of a cell is no figure, or "": the timed calls took much more than the one call it was measured on
    (`rounds_mb`, `call_mb`), or processes of the tool held or touched as much more where no sample could see it (`unseen_mb`)."""
    m = cell.get("memory") or {}
    if m.get("call_mb") is None:
        return ""
    if m.get("unmarked"):
        return "it set back the kernel's mark of its own peak"
    most = LATER_FACTOR * m["call_mb"] + LATER_MB
    if (m.get("rounds_mb") or 0) > most:
        return f"its timed calls took up to {m['rounds_mb']:.0f} MB, the measured one {m['call_mb']:.0f}"
    if m["call_mb"] + (m.get("unseen_mb") or 0) > most:
        return f"processes that came and went may have held {m['unseen_mb']:.0f} MB more than was seen"
    return ""


def memory_of(cell):
    """The memory part of an ok cell, or {} where it is no figure for the tool: the memory before the graph
    was read after every call had been made on a small graph (`primed`: imports, compiled code and thread pools are then in
    no figure, for every tool alike), the process that ran the kernel seen by the sampler (`kernel_seen`), and the timed
    calls no hungrier than the measured one (memory_hidden)."""
    if memory_hidden(cell):
        return {}
    m = cell.get("memory") or {}
    return m if cell["status"] == "ok" and m.get("primed") and m.get("kernel_seen") and m.get("above_preload_mb") is not None else {}


def first_call(cell):
    """Wall seconds of the first call on the graph, nothing kept from earlier calls: a conversion of the graph
    and, for a tool that reads it in every call, the reading are in it. None for records that do not hold it."""
    f = cell.get("first") or {}
    return f.get("seconds") if cell["status"] == "ok" and f.get("fresh") else None


def registered(cell, meas, key):
    """Whether measures.yaml names the cell's adapter under `key`. A candidate is never in a register, whatever it calls
    itself: what a subject says of itself lifts no rule."""
    return cell["subject"]["role"] != "candidate" and cell["subject"]["adapter"] in ((meas or {}).get(key) or ())


def unseen_times(cell, program=False):
    """(seconds of the first call on a graph the subject had not seen, seconds of a call alone on the one it had), or
    None: the shortest of the renamed copies (rounds.py unseen_calls) and, beside it, the call alone after the rounds
    where the timed ones were batches (never under a call of a batch: less the cost of an empty request it can read 0). By the runner's clock; for another program's kernel by its own, as its samples."""
    first = [x["seconds" if program else "outer"] for x in cell.get("unseen") or [] if "outer" in x]
    if not first or not cell.get("outer"):
        return None
    again = median(cell["samples"]) if program else max(cell.get("single") or 0.0, min(cell["outer"]))
    return min(first), again


def late_times(cell):
    """(the longest a digest took to hand over: the shortest of the timed rounds or of the renamed copies, whichever is longer; that of an
    answer on a graph with next to no edges, the median; what the first call on a renamed copy left to the fetch), or
    None without these measurements. The third is what the fetch took beyond twice that median, or beyond the longest of
    those fetches where that is less: noise is under it, and so is what the subject's digest itself takes."""
    blank, copies = cell.get("blank"), [x["fetch"] for x in cell.get("unseen") or [] if "fetch" in x]
    if not blank or not copies:
        return None
    usual = statistics.median(blank)
    return max(min(copies), cell.get("fetch") or 0.0), usual, max(min(copies) - min(2 * usual, max(blank)), 0.0)


def remembered(cell):
    """Whether a cell from before the runner asked for unseen graphs is known to time a kept answer: the components of a connected
    graph by igraph for Python. In the records its first call took 19 to 36 ms on 65,536 nodes and its timed ones 1.5 to
    2.9 ms, on every connected graph and on no other; the R package of that run (1.6.0) shows nothing of it."""
    return cell["entry"] == "components" and cell["subject"]["adapter"] == "pyigraph" and not cell.get("lone_node") \
        and (cell.get("digest") or {}).get("components") == 1


def unseen_flags(cell, meas):
    """The flags of an ok cell from its calls on renamed copies of the graph (see the module text)."""
    if "unseen" not in cell:
        if remembered(cell):
            return ["kept-answer (this version keeps with a connected graph that it is connected, and does not search it again)"]
        return ["unseen-unchecked (never asked about a graph it had not seen)"] if cell["subject"]["role"] == "candidate" else []
    out = []
    failed = next((x["note"] for x in cell["unseen"] if "note" in x), None if cell["unseen"] else "not asked")
    if failed:
        out.append(f"unseen-unchecked ({failed})")
    elif cell.get("blank") == []:
        out.append("unseen-unchecked (no answer on a graph with next to no edges)")
    known = reference_flag(cell, meas) if (meas["measures"].get(cell["entry"], {}).get("work") or {}).get("reference") else ""
    for x in cell["unseen"] if known is None else []:
        if "note" in x:
            continue
        ref = {f: d | (x.get("reference") or {}).get(f, {}) for f, d in (cell.get("reference") or {}).items() if d}
        at = {k: v for k, v in cell["digest"].items() if k == "at_sources"}
        f = reference_flag(cell | {"digest": at | x["digest"], "reference": ref}, meas)
        if f and not f.startswith("work-unproven (the right answer is 0"):
            kind, _, why = f.partition(" (")
            on = "with a few pairs of arcs exchanged" if x.get("exchanged") else "under other names"
            out.append(f"{kind} (on the same graph {on}: {why}")
            break
    got = unseen_times(cell, registered(cell, meas, "kernel_programs"))
    if got:
        first, again = got
        # a registered backend converts the graph on its first call: no longer than the tool took to load it
        more = first - again - (min(x["load"] for x in cell["unseen"] if "outer" in x) if registered(cell, meas, "conversion") else 0)
        if more > KEPT_ABS + KEPT_FACTOR * again or (more > KEPT_ANY_ABS and more > KEPT_ANY * again):
            out.append(f"kept-answer (the first call on a graph it had not seen takes {first:.3g} s, a call on the one it had {again:.3g} s)")
    return out


def timing_flags(cell, job=None, meas=None):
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
    res = cell["subject"].get("clock_resolution")
    coarse = bool(res and s and statistics.median(s) < RESOLUTION_FACTOR * float(res))
    if pairs:
        # a clock of coarse steps (a time printed to 10 us) is off by up to one in every call; that has a flag of its own below
        step = float(res) * reps if coarse else 0
        if any(i > x * 1.02 + 0.002 + step for i, x in pairs):
            flags.append("clock-fast")
        gap = statistics.median([x - i for i, x in pairs])
        program = registered(cell, meas, "kernel_programs")
        whole = statistics.median([x for _, x in pairs])
        least = CLOCK_ABS if reps >= BATCH_MAX else min(CLOCK_ABS, CLOCK_SHORT * whole)
        if gap > max(least, CLOCK_REL * whole) and not program:
            flags.append("time-outside-clock")
        if program and not coarse and "unseen" in cell:  # its own clock is taken, and held to the runner's
            more, own = cell.get("marginal"), cell.get("marginal_own", statistics.median(s))
            if more is None:
                flags.append("clock-short (its own clock was not checked)")
            elif more > MARGINAL * own + float(res or 0):
                flags.append(f"clock-short (one more call takes {more:.3g} s of the runner's time and {own:.3g} s of its own)")
    if coarse:
        flags.append(f"clock-resolution (its clock counts in steps of {float(res):.3g} s)")
    th = cell.get("threads") or 1
    used = cpu_cores(cell)
    # measured, whatever the mask says when it is read back: a subject can lift it inside a call and put it back
    offered = 1 if mode_of(cell) == "one" else float(job.get("threads_offered") or math.inf)
    most = min(th, offered)
    if used is not None and used > cores_limit(cell, most):
        flags.append(f"threads-exceed (used {used:.2f} cores, {most:g} " + ("offered)" if th > most else "declared)"))
    if mode_of(cell) == "one":
        if th != 1:
            flags.append(f"not-one-thread (declares {th})")
        if cell.get("cpus_allowed") != 1:
            flags.append(f"not-pinned (its threads may run on {cell.get('cpus_allowed') or 'an unknown number of'} CPUs)")
    elif (cell.get("cpus_allowed") or 0) > offered:
        flags.append(f"not-pinned (its threads may run on {cell['cpus_allowed']} CPUs, and {offered:g} were offered)")
    if used is None and "few-samples" not in flags:
        flags.append("cores-unmeasured (too little CPU time to tell one core from several)")
    if "answers_checked" in cell and cell["answers_checked"] < len(s):
        flags.append(f"rounds-unchecked (the answers of {cell['answers_checked']} of {len(s)} timed requests)")
    alone, each = cell.get("single"), median(o) if o else None
    if alone is not None and (alone > SINGLE_ANY * each or (alone > SINGLE_FACTOR * each and alone - each > SINGLE_ABS)):
        flags.append(f"batch-short (a call alone takes {alone / each:.3g} times a call of the batch)")
    if cell.get("schema") == PROTOCOL and (cell.get("alone") or {}).get("awake") != 0:
        n = (cell.get("alone") or {}).get("awake")
        flags.append(f"not-alone ({n or 'an unknown number of'} processes of other subjects could run during its timed requests)")
    if (cell.get("settle") or 0) >= SETTLE_FAILED:
        flags.append("not-at-rest (it still used CPU time a second after an answer)")
    if statistics.median(cell.get("faults") or [0]) > 0:
        flags.append(f"paged (its timed requests waited for pages from a disk: {statistics.median(cell['faults']):g} in the median)")
    free, whole = cell.get("machine_mb") or (None, None)
    if cell.get("schema") == PROTOCOL and (not free or free < MEMORY_LEFT * whole):
        flags.append("short-of-memory (" + (f"{free} of the machine's {whole} MB were left" if free else "what was left is not in the record") + ")")
    if cell.get("left_group"):
        flags.append(f"left-group ({cell['left_group']} of its processes left its process group: their memory is in no figure)")
    late = late_times(cell)
    if late and late[0] - late[1] > max(LATE_ABS, late[1], LATE_CALL * max(alone or 0.0, min(o))):
        flags.append(f"late-work (handing over the digest takes {late[0]:.3g} s, outside the clock, and {late[1]:.3g} s where there was next to nothing to work out)")
    elif cell.get("fetch") is not None and not registered(cell, meas, "kernel_programs") and cell["fetch"] > FETCH_ABS + FETCH_NODE * cell["graph"]["n"]:
        flags.append(f"late-work (handing over the digest of an answer takes {cell['fetch']:.3g} s, outside the clock)")
    busy = foreign_cores(cell)
    if busy is not None and busy > float(job.get("load_limit") or LOAD_LIMIT):
        flags.append(f"busy-machine ({busy:.2f} cores of other work)")
    return flags


def close(x, y, rtol):
    try:
        return x == y or abs(float(x) - float(y)) <= rtol * max(abs(float(x)), abs(float(y)), 1e-300) < math.inf    # an infinity is itself alone
    except (TypeError, ValueError):
        return x == y


def within(a, b, rtol, atol):
    if isinstance(a, bool) or not isinstance(a, (int, float)):
        return False
    return a == b or abs(a - b) <= rtol * abs(b) + atol < math.inf         # an infinity is itself alone


def reference_flag(cell, meas):
    """The flag of an ok cell held to its record's `reference` (bench/reference.py), or None. The answers its
    class may give are measures.yaml's `work: reference`."""
    work = meas["measures"][cell["entry"]]["work"]
    adapter, cls = cell["subject"]["adapter"], declared_class(meas, cell)
    if adapter in (work.get("no_proof") or {}):
        return f"work-unproven ({work['no_proof'][adapter]})"
    forms = {f: x for f, x in work["reference"].items()
             if x.get("class", work.get("default")) == cls and adapter in x.get("tools", [adapter])}
    if not forms:
        return "work-unproven (nothing to hold its work class to)"
    dig, named = cell.get("digest") or {}, (cell.get("digest") or {}).get("form")
    said = (work.get("forms") or {}).get(adapter, named)
    if named is not None:
        if named not in forms or named != said:
            return f"unequal-work (the answer {named!r} is not the one its work class or the tool gives)"
        forms = {named: forms[named]}
    whole = [f for f, x in forms.items() if all(k in dig for k in x["keys"])]
    if not whole:
        lack = [k for k in min((x["keys"] for x in forms.values()), key=len) if k not in dig]
        return f"work-unproven (its digest lacks {', '.join(lack)})"
    if len(whole) > 1:
        return f"work-unproven (its digest does not say which answer it holds: {', '.join(whole)})"
    form, keys = whole[0], forms[whole[0]]["keys"]
    ref = (cell.get("reference") or {}).get(forms[form].get("of", form)) or {}
    if "rtol" not in ref or any(k not in ref for k in keys):
        return "work-unproven (the record holds no reference)"
    seen = False
    for k in keys:
        a, b = (x if isinstance(x, list) else [x] for x in (dig[k], ref[k]))
        if len(a) != len(b):
            return f"unequal-work ({k} has {len(a)} values, not {len(b)})"
        for x, y in zip(a, b):
            if not within(x, y, ref["rtol"], (ref.get("atol") or {}).get(k, 0)):
                return f"unequal-work ({k} {x} vs {y} from the graph)"
            seen = seen or bool(y)
    return None if seen else "work-unproven (the right answer is 0 throughout on this graph, which shows no work)"


def definitions():
    """{sha256 of a graph file: {measure: {form: digest}}} computed from the definitions (bench/definitions.py)."""
    with open(DEFINITIONS) as f:
        return json.load(f)


def reference_sources(cells, meas, second=None):
    """[(graph, measure, form, what the definition says, tools)] for every reference in the records that a cell is held
    to: "agrees", "differs" or "" (too large a graph), and the tools whose every answer is the reference's."""
    second = definitions() if second is None else second
    at = {}
    lone = {(c["graph"].get("sha256"), c["entry"]): c["graph"]["n"] for c in cells if c.get("lone_node")}
    for c in cells:
        work = (meas["measures"].get(c["entry"]) or {}).get("work") or {}
        if c["status"] != "ok" or not work.get("reference"):
            continue
        for form, x in work["reference"].items():
            of = x.get("of", form)
            ref = (c.get("reference") or {}).get(of)
            if not ref or "rtol" not in ref:
                continue
            got = at.setdefault((c["graph"]["name"], c["entry"], of), [ref, c["graph"].get("sha256"), set(), set()])
            adapter, dig = c["subject"]["adapter"], c.get("digest") or {}
            if c["subject"]["role"] == "tool" and declared_class(meas, c) == x.get("class", work.get("default")) and adapter in x.get("tools", [adapter]) \
                    and all(k in dig for k in x["keys"]) and dig.get("form", (work.get("forms") or {}).get(adapter, form)) == form:
                got[2 if reference_flag(c, meas) is None else 3].add(c["subject"]["name"])
    out = []
    for (g, e, of), (ref, sha, yes, no) in sorted(at.items()):
        d = (second.get(sha) or {}).get(e, {}).get(of)
        if d is not None and (sha, e) in lone:
            from reference import with_lone_node
            d = with_lone_node({of: d}, lone[sha, e])[of]
        pairs = [(x if isinstance(x, list) else [x], y if isinstance(y, list) else [y], (ref.get("atol") or {}).get(k, 0)) for k, x in (d or {}).items() for y in [ref.get(k)]]
        same = all(len(x) == len(y) and all(within(a, b, ref["rtol"], t) for a, b in zip(x, y)) for x, y, t in pairs)
        out.append((g, e, of, "" if d is None else "agrees" if same else "differs", sorted(yes - no)))
    return out


def sources_text(cells, meas):
    """What each reference rests on besides bench/reference.py, for the page."""
    got = reference_sources(cells, meas) if meas else []
    if not got:
        return []
    alone = [x for x in got if not x[3] and not x[4]]
    off = [x for x in got if x[3] == "differs"]
    L = ["What the answers are held to is itself computed twice where the graph is small enough: by `bench/reference.py` and, sharing no code with it, "
         "from the definition of the measure (`bench/definitions.py`). On the larger graphs the second source is a tool whose answer is the same.", "",
         f"- {sum(1 for x in got if x[3] == 'agrees')} of {len(got)} references are confirmed from the definition;",
         f"- {sum(1 for x in got if not x[3] and x[4])} more by at least one tool;",
         f"- {len(alone)} by neither" + (": " + "; ".join(f"{e} ({of}) on {', '.join(sorted(x[0] for x in alone if x[1:3] == (e, of)))}" for e, of in sorted({x[1:3] for x in alone})) if alone else "") + "."]
    if off:
        L += [f"- **{len(off)} differ from the definition**: " + "; ".join(f"{e} ({of}) on {g}" for g, e, of, _, _ in off) + "."]
    return L + [""]


def fit_flags(cells, tol):
    """{id(cell): [flags]} for the fits of one (job, graph, entry): the coefficients of two subjects may
    differ by `tol` standard errors (the larger of theirs). A fit is held to a tool's, never to another
    candidate's; one with nothing beside it shows nothing."""
    def series(c, key):
        x = (c.get("digest") or {}).get(key)
        return [] if x is None else x if isinstance(x, list) else [x]
    out = {}
    for c in cells:
        others = [o for o in cells if o["subject"]["role"] == "tool" and o["subject"]["adapter"] != c["subject"]["adapter"]]
        coef = series(c, "coef")
        if not coef:
            out[id(c)] = ["work-unproven (its digest lacks coef)"]
        elif not others:
            out[id(c)] = ["work-unproven (no other fit to hold it to)"]
        else:
            for o in others:
                want, ses = series(o, "coef"), [series(c, "se"), series(o, "se")]
                se = [max([s[i] for s in ses if i < len(s) and isinstance(s[i], (int, float))] or [0]) for i in range(len(want))]
                if any(len(want) != len(k) or not all(s > 0 and within(x, y, 0, tol * s) for x, y, s in zip(k, want, se))
                       for k in [coef] + [series({"digest": d}, "coef") for d in c.get("other_digests") or []]):
                    out[id(c)] = [f"unequal-work (coefficients more than {tol:g} standard errors from {o['subject']['name']}'s)"]
    return out


def work_flags(cells, meas):
    """{id(cell): [flags]} for cells of one (job, graph, entry), by class and check keys."""
    out = collections.defaultdict(list)
    work = (meas["measures"].get(cells[0]["entry"], {}) or {}).get("work") or {}
    chk, default = work.get("check") or {}, work.get("default")
    if work.get("agreement"):
        return fit_flags([c for c in cells if c["status"] == "ok"], meas["agreement"][cells[0]["entry"]])
    by_class = collections.defaultdict(list)
    for c in cells:
        # an answer after a timed request that is not the warm-up's to the last digit is held to the same
        for d in (c.get("other_digests") or []) if c["status"] == "ok" else []:
            f = reference_flag(c | {"digest": d}, meas) if work.get("reference") else \
                next((f"unequal-work ({k} {d.get(k)} vs {c['digest'].get(k)} on its first call)" for k in chk
                      if not close(d.get(k), (c.get("digest") or {}).get(k), float(chk[k]))), None)
            if f and f != (reference_flag(c, meas) if work.get("reference") else None):  # not what its first answer gets anyway
                kind, _, why = f.partition(" (")  # one that cannot be held to anything is unproven, not wrong
                out[id(c)].append(f"{kind} (after a timed call: {why}")
                break
        if c["status"] == "ok":
            by_class[declared_class(meas, c)].append(c)
            if work.get("reference"):
                f = reference_flag(c, meas)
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


# What may be wrong with a cell, the worst first. After any of HARD in any replicate the tool gets no ratio: the
# answer, the clock or the run cannot be trusted, and the replicates without it are not better ones but lucky
# ones. After SOFT, which says something of the machine at that time, the replicates that are clean still give a ratio, and the page says how many are not.
HARD = ["unequal-work", "digest-disagrees", "wrong-graph", "kept-answer", "work-unproven", "refused", "error", "not-installed", "unsupported", "over-budget",
        "no-record", "rounds-unchecked", "batch-short", "late-work", "clock-fast", "time-outside-clock", "clock-short", "unseen-unchecked", "left-group", "not-pinned", "not-one-thread", "threads-exceed",
        "few-samples", "not-at-rest", "conversion-in-call"]
SOFT = ["clock-resolution", "busy-machine", "not-alone", "paged", "short-of-memory", "cores-unmeasured"]


def group_of(job):
    return job.split("/")[0]


def join_replicates(jobs, cells, refused=()):
    """{(group, mode, graph, entry, subject): what its replicates are worth together}, for cells whose `flags` are
    set. `planned`: every job of the group and mode, those named by a job record as planned and those that have only a
    refusal included; `finished`: status ok; `clean`: the jobs whose cell finished with no flag. The cell as a whole
    is clean only when every planned one is; else `flag` is the worst thing wrong with any, with its count."""
    planned = collections.defaultdict(set)
    for (job, mode), j in jobs.items():
        planned[(group_of(job), mode)] |= {job} | set(j.get("planned") or [])
    no = {(r["job"], mode_of(r), r["graph"]) for r in refused}
    for job, mode, _ in no:
        planned[(group_of(job), mode)].add(job)
    by = collections.defaultdict(dict)
    for c in cells:
        planned[(group_of(c["job"]), mode_of(c))].add(c["job"])
        by[(group_of(c["job"]), mode_of(c), c["graph"]["name"], c["entry"], c["subject"]["name"])][c["job"]] = c
    out = {}
    for key, mine in by.items():
        plan, wrong, why = sorted(planned[key[:2]]), collections.defaultdict(set), {}
        for job in plan:
            c = mine.get(job)
            if c is None:
                got = ["refused" if (job, key[1], key[2]) in no else "no-record"]
            else:
                got = [c["status"]] if c["status"] != "ok" else c["flags"]
            for f in got:
                k = f.split(" ")[0]
                wrong[k].add(job)
                why.setdefault(k, f)
        order = HARD + SOFT
        worst = min(wrong, key=lambda k: order.index(k) if k in order else 0, default="")
        bad = set().union(*wrong.values())
        out[key] = {"planned": len(plan), "finished": sum(1 for c in mine.values() if c["status"] == "ok"), "clean": sorted(set(plan) - bad),
                    "hard": any(k not in SOFT for k in wrong),
                    "flag": f"{why[worst]} in {len(wrong[worst])} of {len(plan)}" if wrong else ""}
    return out


def flag_cells(jobs, cells, meas):
    """Give every cell its `flags`."""
    for c in cells:
        c["flags"] = timing_flags(c, jobs.get((c["job"], mode_of(c))), meas) if c["status"] == "ok" else []
    by_cell = collections.defaultdict(list)
    for c in cells:
        by_cell[(c["job"], mode_of(c), c["graph"]["name"], c["entry"])].append(c)
    for cs in by_cell.values():
        wf = work_flags(cs, meas)
        for c in cs:
            c["flags"] += wf.get(id(c), [])
            if c["status"] == "ok" and c["entry"] != "load":
                c["flags"] += unseen_flags(c, meas)
            if c["status"] == "ok" and c["entry"] != "load" and c["subject"]["adapter"] in meas.get("conversion", []) \
                    and c["subject"].get("conversion") != "cached":
                c["flags"].append("conversion-in-call (its adapter made it convert the graph again in every call)")
    return by_cell


def analyse(jobs, cells, meas, refused=()):
    """Returns (aa rows, ratio rows, {(job, mode): band}); every cell gets its `flags`."""
    by_cell = flag_cells(jobs, cells, meas)
    joined = join_replicates(jobs, cells, refused)

    def key_of(c):
        return group_of(c["job"]), mode_of(c), c["graph"]["name"], c["entry"], c["subject"]["name"]
    # the cores of a tool are one kind for all its replicates: several only when it used several in each
    kinds = collections.defaultdict(set)
    for c in cells:
        if c["status"] == "ok" and c["entry"] != "load":
            kinds[key_of(c)].add(ran_on(c))

    def kind(c):
        got = kinds[key_of(c)] - {None}
        return None if not got else "several" if got == {"several"} else "one"
    def same_program(c):
        """Fit for the A/A pair: two runs of one program need no proof that they did the same work."""
        return all(f.startswith(("work-unproven", "conversion-in-call", "cores-unmeasured")) for f in c["flags"])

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
    pref = {t: i for i, t in enumerate(REFERENCE_PREFERENCE)}

    def rank(c):  # the reference: a tool that is clean in as many replicates as possible, so that all have the same one
        return -len(joined[key_of(c)]["clean"]), pref.get(c["subject"]["name"], 99), c["subject"]["name"]
    rows = []
    for (job, mode, g, e), cs in by_cell.items():
        if e == "load":
            continue
        classes = collections.defaultdict(list)
        for c in cs:
            if c["subject"]["role"] != "control":
                classes[(declared_class(meas, c), kind(c) if c["status"] == "ok" else None)].append(c)
        for (cls, cores), members in classes.items():
            # a ratio in mode all is for tools that used more than one core; the others have theirs in mode one
            serial = mode != "one" and cores != "several"
            usable = [] if serial else [c for c in members if c["status"] == "ok" and not c["flags"] and not joined[key_of(c)]["hard"]]
            ref = min((c for c in usable if c["subject"]["role"] == "tool"), key=rank, default=None)
            for c in members:
                busy, mem = foreign_cores(c) if c["status"] == "ok" else None, memory_of(c)
                together = joined[key_of(c)]
                row = {"job": job, "mode": mode, "group": job.split("/")[0], "graph": g, "entry": e, "label": c["label"], "class": cls,
                       "subject": c["subject"]["name"], "role": c["subject"]["role"], "version": c["subject"].get("version", ""),
                       "status": c["status"], "flags": "; ".join(c["flags"]), "median_seconds": median(c.get("samples") or []) if c["status"] == "ok" else None,
                       "samples": len(c.get("samples") or []), "batched": c.get("batched", False), "threads": c.get("threads"),
                       "reference": ref["subject"]["name"] if ref else "",
                       "cores": cpu_cores(c) if c["status"] == "ok" else None, "ran_on": ran_on(c) if c["status"] == "ok" else None,
                       "reference_threads": ref.get("threads") if ref else None, "reference_cores": cpu_cores(ref) if ref else None,
                       "reference_ran_on": ran_on(ref) if ref else None, "ratio": None, "lo": None, "hi": None, "verdict": "",
                       "band": band[(job, mode)], "foreign_cores": busy, "peak_mb": mem.get("above_preload_mb"),
                       "baseline_mb": mem.get("preload_mb"), "memory_note": memory_hidden(c) if c["status"] == "ok" else "", "planned": together["planned"], "finished": together["finished"],
                       "clean": len(together["clean"]), "replicate_flag": together["flag"], "call_overhead": False,
                       "without_kept": median(c["rebuilt"]["without"]) / median(c["rebuilt"]["with"]) if c["status"] == "ok" and c.get("rebuilt") else None,
                       "call_mb": mem.get("call_mb"), "first_seconds": first_call(c), "start_seconds": (c.get("first") or {}).get("start"),
                       "cpu": (jobs.get((job, mode)) or {}).get("environment", {}).get("cpu", ""), "note": c.get("note", "")}
                if c["status"] != "ok":
                    row["verdict"] = c["status"]
                elif c["flags"]:
                    row["verdict"] = "flagged"
                elif together["hard"]:
                    row["verdict"] = "withheld"  # this replicate is clean, another is not
                    c["withheld"] = True
                elif serial:
                    row["verdict"] = "one core used"
                elif ref is None:
                    row["verdict"] = "no reference"
                elif c is ref:
                    row.update(ratio=1.0, lo=1.0, hi=1.0, verdict="reference")
                else:
                    a, b = (unseen_times(x, registered(x, meas, "kernel_programs")) for x in (c, ref))
                    row["unseen_ratio"] = a[0] / b[0] if a and b and b[0] else None
                    r, lo, hi = ratio_interval(c["samples"], ref["samples"])
                    row.update(ratio=r, lo=lo, hi=hi, verdict=borne_out(classify(r, lo, hi, band[(job, mode)]), c, ref, meas))
                row["call_overhead"] = bool(row["ratio"] is not None and median(ref["samples"]) < OVERHEAD_S)
                rows.append(row)
    together = collections.defaultdict(list)
    for r in rows:
        together[(r["group"], r["mode"], r["graph"], r["entry"], r["class"], r["subject"])].append(r)
    peers = collections.Counter(key[:5] for key, rs in together.items() if any(r["ratio"] is not None for r in rs))
    for key, rs in together.items():  # short in one replicate is short in all: the cell is in or out as a whole
        why = INSTRUMENT.get(key[0]) or ("mostly call overhead" if any(r["call_overhead"] for r in rs) else "")
        for r in rs:
            r["no_claim"], r["alone"] = why, peers[key[:5]] < 2
        for r in rs:
            r.update(join_ratios(rs))
    out = {(r["group"], r["mode"], r["graph"], r["entry"], r["subject"]): r["no_claim"] for r in rows if r["ratio"] is not None}
    for c in cells:
        c["no_claim"] = out.get(key_of(c), "")
    return aa, rows, band


NOT_BORNE_OUT = "unresolved (not so on a graph neither had seen)"


def borne_out(verdict, cell, ref, meas):
    """`faster` and `slower` must also hold between the first calls on a graph that neither had seen (unseen_times): an
    answer kept under the limits of `kept-answer` wins nothing by it, nor does work left to the fetch of the digest under those of
    `late-work`, which is added to the call (late_times). Not asked where a side converts the graph on that call."""
    a, b = (unseen_times(c, registered(c, meas, "kernel_programs")) for c in (cell, ref))
    if a is None or b is None or registered(cell, meas, "conversion") or registered(ref, meas, "conversion"):
        return verdict
    a, b = (x[0] + (late_times(c) or (0, 0, 0.0))[2] for x, c in ((a, cell), (b, ref)))
    wrong = (verdict.startswith("faster") and a >= b) or (verdict.startswith("slower") and a <= b)
    return NOT_BORNE_OUT if wrong else verdict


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


def cores_text(rows):
    """The cores a tool used in the replicates of one cell, as measured: the median, and the range where they differ."""
    used = [r["cores"] for r in rows if r.get("cores") is not None]
    if not used:
        return ""
    return f"{median(used):.2f}" + (f" ({min(used):.2f} to {max(used):.2f})" if max(used) - min(used) > 0.1 else "")


def memory_text(rows):
    """The baseline and the peak above it, two table cells: the median of the replicates and, of more than one, the smallest and the
    largest; a peak the method does not resolve is marked, not given, and one that is no figure has the reason in its place."""
    have = [r for r in rows if r.get("peak_mb") is not None]
    why = sorted({r["memory_note"] for r in rows if r.get("memory_note")})
    if not have:
        return " | " + (f"no figure: {'; '.join(why)}" if why else "")

    def say(xs, one):
        return one(median(xs)) + (f" ({one(min(xs))} to {one(max(xs))})" if len(xs) > 1 else "")

    def mb(x):
        return f"under {MEMORY_RESOLVES:g}" if x < MEMORY_RESOLVES else fnum(x, 4 if x >= 100 else 3)
    peaks = [r["peak_mb"] for r in have]
    peak = f"under {MEMORY_RESOLVES:g} (not resolved)" if max(peaks) < MEMORY_RESOLVES else say(peaks, mb)
    return say([r["baseline_mb"] for r in have], "{:.0f}".format) + " | " + peak + (f" (from {len(have)} of {len(rows)} replicates: {'; '.join(why)})" if why else "")


def named(rows):
    """The tool with its version, for a table: the release that was timed is part of the result."""
    vs = sorted({r["version"] for r in rows if r.get("version")})
    return f"{rows[0]['subject']} {' / '.join(vs)}".strip()


def processor(cpu):
    """A processor model as the page names it: without marks and the count of cores."""
    return re.sub(r"\s+", " ", re.sub(r"\((R|TM)\)|\d+-Core|Processor|CPU( @.*)?", " ", cpu or "")).strip() or "model not recorded"


def join_ratios(rs):
    """What the replicates of one cell say together (rows of one group, mode, graph, entry, class and subject):
    - `joint_ratio`, `joint_lo`, `joint_hi`: the median of their ratios, and the published error of it, from the lowest end
      of any replicate's interval to the highest. That is never narrower than one bootstrap interval, nor than the range of
      the ratios (`ratio_low` to `ratio_high`, a range and no standard error: there are three at most);
    - `joint_verdict`: `faster` or `slower` only where that joint interval and the interval of every replicate say it;
    - `processors`: the models the ratios were measured on."""
    ok = [r for r in rs if r["ratio"] is not None]
    out = dict.fromkeys(("joint_ratio", "joint_lo", "joint_hi", "ratio_low", "ratio_high"), None) | {"joint_verdict": "", "processors": ""}
    if not ok:
        return out
    refs, models = sorted({r["reference"] for r in ok}), sorted({processor(r.get("cpu")) for r in ok})
    out["processors"] = "; ".join(models)
    if len(refs) > 1:
        return out | {"joint_verdict": "references differ between replicates (" + ", ".join(refs) + ")"}
    xs = [r["ratio"] for r in ok]
    lo, hi = min(min(r["lo"], r["ratio"]) for r in ok), max(max(r["hi"], r["ratio"]) for r in ok)
    out |= {"joint_ratio": median(xs), "joint_lo": lo, "joint_hi": hi, "ratio_low": min(xs), "ratio_high": max(xs)}
    if all(r["verdict"] == "reference" for r in ok):
        return out | {"joint_verdict": "nothing to compare with" if ok[0]["alone"] else "reference"}
    said = {r["verdict"].split(" (")[0] for r in ok}
    v = classify(median(xs), lo, hi, max(r["band"] for r in ok))
    if said & {"faster", "slower"} and len(said) > 1:
        v = "unresolved (the replicates disagree)"
    if v.startswith(("faster", "slower")) and NOT_BORNE_OUT in {r["verdict"] for r in ok}:
        v = NOT_BORNE_OUT
    if ok[0]["no_claim"]:
        v = f"no speed claim ({ok[0]['no_claim']})"
    return out | {"joint_verdict": v + (" (processors differ)" if len(models) > 1 else "")}


def own_ratios(rows):
    """The replicates' own ratios by processor model: "2 and 3 on A; 8 on B"."""
    by = collections.defaultdict(list)
    for r in rows:
        by[processor(r.get("cpu"))].append(r["ratio"])
    return "; ".join(" and ".join(f"{x:.3g}" for x in sorted(xs)) + f" on {m}" for m, xs in sorted(by.items()))


def held_text(cells):
    """What the cells held to one CPU read on the CPU clock, where more than 1 is impossible."""
    used = [cpu_cores(c) for c in cells if mode_of(c) == "one" and c["status"] == "ok" and c["entry"] != "load"]
    used = [u for u in used if u is not None]
    return f"; the {len(used)} cells held to one CPU, which cannot use more than 1, read up to {max(used):.2f}" if used else ""


def interval_name(aa):
    """What the interval is worth, as the A/A pairs of the same records show it."""
    n, held = len(aa), sum(1 for x in aa if x["lo"] <= 1 <= x["hi"])
    return f"Interval over rounds and replicates (within one job it held 1 in {100 * held / n:.0f}% of the A/A pairs)" if n else "Interval over rounds and replicates (no A/A pair to try it on)"


def page(jobs, aa, rows, band, runs, cells=(), refused=(), meas=None):
    """Markdown page: hosted-runner ratios with intervals, the only published timings. Of records that hold a candidate it is the
    page of a run of your own, and says so first; the published records hold none (export --tools-only, published.py)."""
    L = ["---", "title: Hosted comparisons", "layout: default", "parent: Benchmarks", "nav_order: 1", "---", "",
         "{% raw %}", "", "# Hosted comparisons (GitHub-hosted runners)", "",
         "Generated by `bench/verdict.py` from the `bench` workflow" + (f" (runs {', '.join(runs)})" if runs else "") + ". "
         "These are **hosted-runner timings with intervals, not a defended scoreboard**: the machines are shared and vary "
         "between jobs. Within one job every tool ran on the same machine, interleaved in rotated rounds, so ratios between "
         "tools are meaningful there; absolute seconds are not comparable between jobs. Method: `data/benchmarks/method.md`; protocol: `bench/PROTOCOL.md`. "
         "The records every number here is derived from are `bench/results/hosted-cells.jsonl.gz`; "
         "`python3 bench/published.py check` derives this page from them again and fails on any difference.", ""]
    if own := sorted({r["subject"] for r in rows if r["role"] == "candidate"}):
        i = next(i for i, x in enumerate(L) if x.startswith("# "))
        L[1:2], L[i:] = ["title: Timings with a candidate"], [
            f"# Timings with a candidate: {', '.join(own)}", "",
            "Written by `python3 bench/verdict.py report ... --page` from the records of a run that timed "
            f"{', '.join(own)} beside the tools. It is no published page of this repository. The machine is the one of the table below; where the text speaks of hosted "
            "runners it means the published run, made by the same rules (`bench/PROTOCOL.md`).", ""]
    L += ["## Jobs: machine, load and the A/A control", "",
          "Thread modes are never mixed: in mode `one thread` every subject is offered one thread and its process is held to "
          "one CPU; in mode `all cores` every subject is offered every CPU of the runner, and a tool that runs one thread "
          "with no parallel code for a measure uses one (the column Cores used of each table, measured, says so) and has its ratio in mode `one thread` only. Load before: cores busy with other work "
          "in the second before a graph's subjects started (the largest over the job's graphs; a graph is refused above the "
          "limit). Busy cells: cells refused a ratio because other work used more than the limit during their timed calls "
          "(of the cells where that was measured). The control tool runs as two separate subjects; their ratio should be 1. "
          "The interval of a ratio is a bootstrap over the rounds of one job, made to hold 95% of the spread between rounds; it "
          "knows nothing of what stays the same through a job, so it holds 1 for fewer of the A/A pairs (the heading of each table "
          "says for how many). The band is there for the rest: the largest of 10%, the median A/A half-width and the 95th percentile "
          "of the pairs' distance from 1 (the largest distance with fewer than 20 pairs). Called: A/A pairs that the band "
          "would still call faster or slower; the band is made from the same pairs, so a 0 there is no test of it.", ""]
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
          "of its work class (above 1: slower), with an interval (see above). The ratio of each replicate stands "
          "beside it with the processor model it was measured on, and Verdict says where the models differ. Cores used is measured: the tool's CPU time over "
          f"the wall time of its calls. In mode `all cores` a ratio is given only between tools that used more than {MORE_THAN_ONE:g} cores in every "
          "replicate, with the cores of both beside it: a ratio between 4 cores and 2 says what the tools do with the machine, not which is faster per core. "
          "The limit is what the measurement can tell from one: the CPU clock counts in steps of 10 ms, which puts the shortest cells off by 4.4% (one standard "
          "deviation)" + held_text(cells) + ". A tool that used one core there is marked *one core used*; its ratio is in mode `one thread`. "
          "With several replicate jobs (separate machines) "
          "the ratio is the median of the replicates, and its error is the wider of the interval over rounds and the range of the replicates: "
          "from the lowest end of any replicate's interval to the highest. It is a range and no standard error. A tool that has no other beside it with the same work gets no ratio (*nothing to compare with*). *faster* and *slower* are said only where that whole "
          "interval and the interval of every replicate clear the band. A tool is clean only when every planned replicate finished without a "
          "flag; otherwise the worst flag stands in Verdict with its count, and a wrong answer, a refused or unfinished run or a clock that cannot be trusted in any "
          "one replicate leaves it without a ratio. Only tools declaring the same work "
          f"are compared. *Mostly call overhead*: the call of the reference takes under {1000 * OVERHEAD_S:g} ms, so the ratio compares what it costs to call the "
          "tools and hand over the answer more than how they compute it; it is in no summary. Baseline MB: the resident memory of the tool's processes before the graph was read, "
          "after every call had been made on a small graph: interpreter, libraries, compiled code, and any pool a tool takes on a first call and keeps. "
          "Peak MB above it: at the peak during one call. Both are the median of the replicates, with the smallest and the largest of them in brackets: each replicate measures one call on its own machine, so that range is the spread of the figure and no standard error. The two belong together, a pool in the first is missing in the second, and no memory ratio is given. "
          f"Under {MEMORY_RESOLVES:g} MB the method resolves nothing. *No figure*: the kernel's counts leave room for much more than was seen, for the reason beside it. First call s: the wall time of the first call on the graph with "
          "nothing kept from earlier calls. A tool that converts the graph on its first call (graphblas) or reads it in every process "
          "(gapbs) shows that cost here and not in Median s: a user pays it once per graph, or in every process.", ""]
    if not any(r.get("peak_mb") is not None for r in rows):
        L += ["**No memory figure is published for these records**: they read the memory before the graph ahead of imports that the "
              "adapters made later, so the figures were largely those imports (`bench/results/hosted-changes.json`).", ""]
    if not any(r.get("first_seconds") is not None for r in rows):
        L += ["**The first call is not in these records** in a form that can be shown: what an earlier measure had kept was not dropped before it.", ""]
    if {c.get("schema") for c in cells} - {PROTOCOL}:
        L += ["**These records were made under an earlier protocol** (`bench-cell/1`; the present one is `" + PROTOCOL + "`): all tools stayed alive on one CPU between their turns, so "
              "what one did between its calls could fall on another's time, up to the load limit of a quarter of a core, and a tool was held to its CPU by a mask that it could have lifted. None of these "
              "tools used more than one core there, by the CPU clock. No record of the present protocol is put beside them: the next full run replaces them all (`bench/PROTOCOL.md`, *What a full run leaves*).", ""]
    if not any("unseen" in c for c in cells):
        L += ["**These records do not show that every timed answer was worked out**: they were made before the runner asked each tool for a first call on a graph "
              "it had not seen (`bench/PROTOCOL.md`, *An answer has to be worked out*).", ""]
    commits = sorted({j.get("commit") or "" for j in jobs.values()})
    L += ["The commit of the adapters and the runner that made the records: " + ("" + ", ".join(f"`{c}`" if c else "not recorded" for c in commits)
                                                                   if any(commits) else UNRECORDED_COMMIT) + ".", ""]
    unproven = collections.defaultdict(list)
    for c in cells:
        for f in c.get("flags", []):
            if c["subject"]["role"] == "tool" and f.startswith("work-unproven"):
                unproven[(c["subject"]["name"], f.partition(" ")[2])].append(c["entry"])
    if unproven:
        L += ["Some timed cells keep their times and get no ratio (`work-unproven`): nothing in their records proves that the tool did "
              "the same work as the others. Every value a tool returns is held to what the graph itself says "
              "(`bench/reference.py`); records made before that hold less, a count or a sum rounded to six digits. What each is "
              "missing (`digest`: the numbers computed from the result):", ""]
        L += [f"- {name}: {len(es)} timed cells, {', '.join(sorted(set(es)))}: {why.strip('()')}" for (name, why), es in sorted(unproven.items())]
        L += [""]
    again = collections.Counter((c["subject"]["name"], c["entry"]) for c in cells if c["subject"]["role"] == "tool"
                                and any(f.startswith("conversion-in-call") for f in c.get("flags", [])))
    if again:
        L += ["The times of " + ", ".join(f"{name} ({', '.join(sorted(e for t, e in again if t == name))})" for name in sorted({t for t, _ in again}))
              + " hold a conversion of the graph into the backend's own form in every call (`conversion-in-call`). NetworkX keeps the "
              "converted graph by default; the adapter that made these records switched that off. No other tool converts the graph "
              "inside its calls, so these times are not compared with anything. The adapter now leaves the default on: the first "
              "call converts, before the timed ones, and the record says so.", ""]
    kept = collections.defaultdict(list)
    for r in rows:
        if r["role"] == "tool" and r.get("without_kept") and not r["flags"]:
            kept[(r["subject"], r["entry"])].append(r["without_kept"])
    if kept:
        what = {c["subject"]["name"]: c["subject"].get("keeps") for c in cells if c["subject"].get("keeps")}
        L += ["Some tools keep more than the converted graph between calls, so a repeated call is cheaper than a call on a graph that is already converted. "
              "The timed calls use what is kept, as they do for a user. Timed in turn with it and with it dropped before the call, the converted graph kept both times:", ""]
        L += [f"- {name}, {e}: {median(xs):.3g} times as long (cells {min(xs):.3g} to {max(xs):.3g}); it keeps {what.get(name)}" for (name, e), xs in sorted(kept.items())] + [""]
    formed = collections.defaultdict(list)
    for c in cells:
        if c["subject"]["role"] == "tool" and c.get("ready") is not None and c["graph"].get("directed") and c.get("samples"):
            formed[(c["subject"]["name"], c["entry"])].append((c["ready"], median(c["outer"])))
    if formed:
        L += ["Some calls take a directed graph in another form, its reverse or its undirected copy. It is made once before the clock, as a user would make it, "
              "and is in no time below. How long that took, beside one call:", ""]
        L += [f"- {name}, {e}: median {median([a for a, _ in xs]):.3g} s before calls of {median([b for _, b in xs]):.3g} s" for (name, e), xs in sorted(formed.items())] + [""]
    took = collections.defaultdict(list)
    for c in cells:
        if c["subject"]["role"] == "tool" and c.get("collect") is not None and c.get("samples"):
            took[c["subject"]["name"]].append((c["collect"], median(c["outer"]) * (c.get("repeats") or 1)))
    if took:
        L += ["R frees memory in pauses that come when its heap is full, so one call pays for the garbage of the calls before it and the next one does not. Every R tool is "
              "made to collect before each timed request, outside its time; what is collected while a call runs stays in its time. How long that took, beside the timed request:", ""]
        L += [f"- {name}: median {1000 * median([a for a, _ in xs]):.3g} ms before requests of {1000 * median([b for _, b in xs]):.3g} ms" for name, xs in sorted(took.items())] + [""]
    L += sources_text(cells, meas)
    stated = [(m["label"], m["stated"]) for mid, m in ((meas or {}).get("measures") or {}).items()
              if m.get("stated") and any(r["entry"] == mid for r in rows)]
    if stated:
        L += ["What the tools return where they differ:", ""] + [f"- {label}: {' '.join(text.split())}" for label, text in stated] + [""]
    if any(c.get("lone_node") for c in cells):
        names = sorted({c["label"] for c in cells if c.get("lone_node")})
        L += [f"Timed on the graph with one node more that has no edge: {', '.join(names)}. igraph remembers with a connected graph that it is connected and "
              "does not search it again, so repeated calls there would not time the work; with the extra node every call of every tool does it (`bench/PROTOCOL.md`).", ""]
    if any(remembered(c) for c in cells if c["status"] == "ok" and "unseen" not in c):
        L += ["**The components times of igraph for Python on connected graphs are not times of the work** (`kept-answer`): it remembers with the graph that it is "
              "connected, and only the warm-up call searched it. On 65,536 nodes that call took 19 to 36 ms and the timed ones, which stand below, 1.5 to 2.9 ms. No ratio was "
              "taken from them. Its times on graphs of several parts are searches, and so are those of igraph for R in these records (version 1.6.0).", ""]
    interval = interval_name(aa)
    grp = collections.defaultdict(list)
    for r in rows:
        grp[(r["group"], r["mode"], r["graph"], r["entry"], r["class"], r["subject"])].append(r)
    by = collections.defaultdict(list)
    for (gp, mode, g, e, cls, s), rs in grp.items():
        by[(gp, mode, e)].append((g, cls, s, rs))
    for (gp, mode, e) in sorted(by, key=lambda k: (k[0], k[2], MODE_ORDER.get(k[1], 9), k[1])):
        label = by[(gp, mode, e)][0][3][0]["label"]
        L += [f"### {gp}, {MODE_LABEL.get(mode, mode)}: {label}", ""]
        if gp in INSTRUMENT:
            L += [f"**{gp} is {INSTRUMENT[gp]}, no speed claim**: its graphs are so small that a call is mostly the cost of making it and "
                  "varies with the processor. It shows that every tool answers right and is timed by the same rules; nothing here is in any summary.", ""]
        L += [
              f"| Graph | Work class | Tool | Cores used | Median s | First call s | Ratio | {interval} | Ratio of each replicate | Replicates finished | Verdict | Baseline MB | Peak MB above it |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for g, cls, s, rs in sorted(by[(gp, mode, e)], key=lambda x: (x[0], x[1], x[3][0]["verdict"] != "reference", x[2])):
            ok = [r for r in rs if r["ratio"] is not None]
            timed = [r for r in rs if r["median_seconds"] is not None]
            # the times of the clean replicates; of all that finished where there is none
            timed = [r for r in timed if not r["flags"]] or timed
            med = [r["median_seconds"] for r in timed]
            mem = [r for r in rs if r["status"] == "ok"]
            flag, rt, iv = rs[0]["replicate_flag"], "", ""
            own, v = "", rs[0]["joint_verdict"]
            if ok and rs[0]["joint_ratio"] is not None:
                ratio = rs[0]["joint_ratio"]
                iv = "" if v in ("reference", "nothing to compare with") else f"[{rs[0]['joint_lo']:.3g}, {rs[0]['joint_hi']:.3g}]"
                own = "" if v in ("reference", "nothing to compare with") else own_ratios(ok)
                cores = f" (cores {median([r['cores'] for r in ok]):.2f} against {median([r['reference_cores'] for r in ok]):.2f})" \
                    if mode != "one" and v not in ("reference", "nothing to compare with") else ""
                rt = "" if ok[0]["alone"] and v == "nothing to compare with" else "1" if v == "reference" else f"{ratio:.3g}" + cores
                if v != "reference" and any(r["call_overhead"] for r in ok):
                    rt += " (mostly call overhead)"
                if len(ok) < rs[0]["planned"]:
                    v += f" (from {len(ok)} of {rs[0]['planned']} replicates)"
            elif not ok:
                v = "no ratio" if flag else "; ".join(sorted({r["verdict"] for r in rs}))
            v += f": {flag}" if flag else ""
            batched = " (batched)" if any(r["batched"] for r in rs) else ""
            first = [r["first_seconds"] for r in rs if r.get("first_seconds") is not None]
            L.append(f"| {g} | {cls} | {named(rs)} | {cores_text(rs)} | {fnum(median(med)) if med else ''}{batched} | {fnum(median(first)) if first else ''} | {rt} | {iv} | {own} | "
                     f"{rs[0]['finished']} of {rs[0]['planned']} | {v} | {memory_text(mem)} |")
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


RATIO_COLS = ["job", "mode", "group", "graph", "entry", "label", "class", "subject", "role", "version", "status", "samples", "batched", "threads", "cores", "ran_on",
              "median_seconds", "reference", "reference_threads", "reference_cores", "ratio", "lo", "hi", "band", "call_overhead", "verdict", "joint_ratio", "joint_lo", "joint_hi", "ratio_low", "ratio_high", "joint_verdict", "processors", "no_claim", "flags", "planned", "finished", "clean",
              "replicate_flag", "foreign_cores", "baseline_mb", "peak_mb", "call_mb", "without_kept",
              "first_seconds", "start_seconds", "unseen_ratio", "cpu"]
AA_COLS = ["job", "mode", "graph", "entry", "tool", "median_seconds", "ratio", "lo", "hi", "halfwidth", "batched", "verdict"]
LEGACY = ["suite", "graph", "nodes", "edges", "measure", "tool", "tool_version", "seconds", "first_call_seconds", "baseline_megabytes", "peak_megabytes", "threads", "cores_used", "thread_mode",
          "job", "status", "replicates", "flag"]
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
        mem, first = memory_of(c).get("above_preload_mb"), first_call(c)
        out.append({"suite": "hosted", "graph": c["graph"]["name"], "nodes": c["graph"]["n"], "edges": c["graph"]["m"],
                    "measure": c["label"], "tool": TOOL_ID.get(c["subject"]["adapter"], c["subject"]["adapter"]),
                    "tool_version": c["subject"].get("version", ""),
                    "seconds": f"{statistics.median(s):.6g}" if s and c["status"] == "ok" else "",
                    "first_call_seconds": f"{first:.6g}" if first is not None else "",
                    "baseline_megabytes": f"{memory_of(c)['preload_mb']:.6g}" if mem is not None and "preload_mb" in memory_of(c) else "",
                    "peak_megabytes": f"{mem:.6g}" if mem is not None and c["status"] == "ok" else "",
                    "threads": c.get("threads") if c.get("threads") is not None else "",
                    "cores_used": f"{cpu_cores(c):.3g}" if c["status"] == "ok" and cpu_cores(c) is not None else "",
                    "thread_mode": mode_of(c), "job": c["job"],
                    "status": st.get(c["status"], "error"), "replicates": 1 if c["status"] == "ok" else 0,
                    "flag": "; ".join(c.get("flags") or [])})
    return out


def no_ratio(r):
    """Why a row of analyse() has no ratio, in words."""
    if r["status"] != "ok":
        return r["status"] + (f" ({r['note'][-160:]})" if r["note"] else "")
    return {"flagged": r["flags"], "withheld": f"another replicate is not clean: {r['replicate_flag']}",
            "one core used": "it used one core, and in mode all a ratio is given between tools that used several; ask for --threads 1",
            "no reference": f"no tool that did the same work ({r['class']}) finished here without a flag"}[r["verdict"]]


def candidate_lines(cells, rows):
    """What was measured of each candidate, a line for each job, mode, graph and measure: the median of its timed calls with the
    fastest and the slowest, its memory before the graph was read and the peak of a call above that, and the ratio of its median to the
    reference's with the interval and the verdict, or why there is none."""
    ms = lambda s: f"{1000 * s:.3g}"                                                            # noqa: E731
    of = {(c["job"], mode_of(c), c["graph"]["name"], c["entry"], c["subject"]["name"]): c for c in cells}
    out = []
    for r in sort_ratios([r for r in rows if r["role"] == "candidate" and r["status"] != "unsupported"]):
        c = of[(r["job"], r["mode"], r["graph"], r["entry"], r["subject"])]
        said = []
        if r["median_seconds"] is not None:
            said.append(f"median {ms(r['median_seconds'])} ms ({ms(min(c['samples']))} to {ms(max(c['samples']))}, {len(c['samples'])} rounds)")
            peak = r["peak_mb"]
            said.append(f"no memory figure: {r['memory_note'] or 'not taken'}" if peak is None else f"memory {r['baseline_mb']:.0f} MB before the graph, at the peak "
                        + (f"less than {MEMORY_RESOLVES:g}" if peak < MEMORY_RESOLVES else fnum(peak)) + " MB more")
        said.append(f"ratio to {r['reference']} {r['ratio']:.3g} [{r['lo']:.3g}, {r['hi']:.3g}]: {r['verdict']}" + (", mostly call overhead" if r["call_overhead"] else "")
                    if r["ratio"] is not None else f"no ratio: {no_ratio(r)}")
        out.append(f"CANDIDATE {r['subject']} {r['job']} {r['mode']} {r['graph']} {r['entry']}: " + "; ".join(said))
    return out


def outputs(paths, runs=None):
    """{"page", "ratios", "aa"}: the texts of the published page and tables derived from record files."""
    import yaml
    with open(os.path.join(HERE, "measures.yaml")) as f:
        meas = yaml.safe_load(f)
    jobs, cells, refused = read_all(paths)
    aa, rows, band = analyse(jobs, cells, meas, refused)
    if runs is None:
        runs = sorted({str(j["run"]) for j in jobs.values() if j.get("run")})
    return {"page": page(jobs, aa, rows, band, runs, cells, refused, meas), "ratios": csv_text(sort_ratios(rows), RATIO_COLS),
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
    for line in candidate_lines(cells, rows):
        print(line)
    for r in refused:
        print(f"REFUSED {r['job']} {mode_of(r)} {r['graph']}: {r['reason']}")
    for r in flagged:
        if r["role"] == "candidate":
            continue                    # its line above has them
        print(f"FLAG {r['job']} {r['mode']} {r['graph']} {r['entry']} {r['subject']}: {r['flags']}")
    for c in cells:
        if c["status"] not in ("ok", "unsupported"):
            print(f"STATUS {c['job']} {mode_of(c)} {c['graph']['name']} {c['entry']} {c['subject']['name']}: {c['status']} {c.get('note', '')[-160:]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
