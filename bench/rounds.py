#!/usr/bin/env python3
"""Interleaved timing rounds: every tool of a graph group in one process tree on one machine.

    python3 bench/rounds.py --group g12 --rounds 7 --out cells.jsonl
    python3 bench/rounds.py --graphs kron10 --tools networkx,pyigraph --candidate bench/example_candidate --out cells.jsonl

For each graph, every subject (each adapter, an A/A twin of the control tool, and each candidate) is
started once as a session (bench/PROTOCOL.md), primed (it loads a graph of PRIME_N nodes and makes every
call three times, so that what a tool imports, compiles or starts on first use is in no figure below but in
`start`), and loads the graph; its answer is checked against the
file (node and edge counts, degree digest). Then, per measure, each subject makes one warm-up call
(its result is fetched, outside the clock, for the digest; the resident memory of its process group is
taken on this call, never on a timed one; whatever the subject kept from earlier calls on the graph is
dropped before it, so its wall time, `first`, is what a first call costs, a conversion of the graph included), and `--rounds` rounds follow, in an order rotated every
round (A B C, B C A, C A B, ...), so that drift on the machine falls on every subject alike. Each
call's own time (inner), the runner's wall time of the request (outer), the CPU time of the subject's
process group and the CPU time everything else on the machine used meanwhile (foreign) are recorded
per sample. Every timed request is the same request as the warm-up, and the digest of each answer is fetched
after the clock has stopped and before the next subject's turn: a subject cannot tell which call is checked. Calls shorter than BATCH_S are batched (repeats per request until about BATCH_S) and
marked, so that every timed request is long enough for the clock, thread and load checks.

After the rounds each subject is asked for one call on each of up to UNSEEN renamed copies of the graph, which it cannot have
an answer for (unseen_calls), and for the digest of up to BLANK answers that took no work (blank_fetches); the cell's record holds these beside the timed calls. No rule rests on what a subject
says of itself: an adapter's own clock is taken in place of the runner's only where measures.yaml `kernel_programs` names it.

Thread modes. `--threads 1` is mode `one`: every subject is offered one thread and its process is
held to one CPU by its affinity mask, set before it runs any code, fixed by a filter of the kernel from then on (hold.py;
`hold` in the job record: "filter", or "mask" where there is none) and read back after the rounds.
`--threads 0` is mode `all`: every CPU offered. Subjects are compared within one mode only.

One at a time. While a subject has a request, every process of all the others is stopped (session.py, `Session.on`): no work a
subject does between its calls falls on another's. `alone` in the record: how many subjects were stopped, and how many of their
processes were found able to run after a timed request. `faults`: the pages each timed request had to wait for from a disk.
Stopped subjects keep their memory: `machine_mb` is the least that was left after a timed request, and what the machine has.

Machine load. Before the subjects of a graph start, the machine must be quiet: at most `--load-limit`
cores busy over one second (session.machine_load), waited for up to `--quiet-wait` seconds. A graph
on a machine that stays busy is refused (a `refused` record, no cells, exit code 3) unless
`--allow-busy`; the foreign CPU time of every sample lets verdict.py refuse a busy cell afterwards.

Inputs. A graph is used only when its file has the sha256 pinned in graphs.lock (graphs.py); a
graph without a pin needs `--allow-unpinned`, and one that differs from its pin is always refused.

One JSON line per (subject, graph, measure) cell goes to --out (schema bench-cell/2, below); verdicts
(ratios, intervals, flags) are derived from these records by bench/verdict.py, never stored in them.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import random
import shutil
import signal
import statistics
import sys
import tempfile
import time

import numpy as np
import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common  # noqa: E402
import graphs as G  # noqa: E402
import reference as REF  # noqa: E402
import run as R  # noqa: E402
import hold as H  # noqa: E402
from session import Session, adopt_orphans, graph_proof, load_record, memory_left, quiet_gate, scrubbed_env, thread_env  # noqa: E402

SCHEMA = "bench-cell/2"  # the way of measuring, too: records of two are never put together (verdict.py read_all, published.py)
BATCH_S = 0.05     # a call shorter than this is repeated within one request to about this long
BATCH_MAX = 10000  # repeats per request at most
LOAD_LIMIT = 0.25  # cores busy with other work above which a machine, or a cell, is busy
EXIT_REFUSED = 3  # a graph was refused: busy machine, or an input that is not the pinned one
SETTLE_FAILED = 9.0  # recorded as the settle time of a subject that kept using CPU after its answer for the whole wait
CONTROL_PREFERENCE = ["pyigraph", "networkx", "igraph", "networkit"]


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def load_candidate(d):
    """A candidate directory: candidate.toml (name, protocol, cmd, threads, [limits], [work]) and an
    optional entries.toml (measure id -> opaque call spec the candidate understands)."""
    import tomllib
    d = os.path.abspath(d)
    with open(os.path.join(d, "candidate.toml"), "rb") as f:
        c = tomllib.load(f)
    if int(c.get("protocol", 0)) != 1:
        sys.exit(f"{d}: candidate.toml must say protocol = 1")
    if any(w in str(x) for x in c.get("cmd", []) for w in ("{python}", "{dir}")):
        sys.exit(f"{d}: candidate.toml was made for judging: its cmd holds {{python}} or {{dir}}, which only `python3 -m runner verify` fills in. "
                 "Timing is another protocol and needs a program of its own (bench/PROTOCOL.md, bench/example_candidate; "
                 "runner/JUDGE_YOUR_LIBRARY.md section 6 sets the two beside each other)")
    entries = {}
    if os.path.exists(os.path.join(d, "entries.toml")):
        with open(os.path.join(d, "entries.toml"), "rb") as f:
            entries = tomllib.load(f)
    return {"name": c["name"], "dir": d, "cmd": list(c["cmd"]), "limits": dict(c.get("limits", {})),
            "work": dict(c.get("work", {})), "entries": entries, "threads": c.get("threads", [1])}


class Subject:
    def __init__(self, name, adapter, role, cmd, env, cwd=None, limits_as=None, limits=None, entries=None, work=None, cpus=None, program=False, other_forms=False, fixed=False):
        self.fixed = fixed  # whether the kernel refuses to change the CPUs it is held to (hold.py)
        self.other_forms = other_forms  # its adapter may build another form of the graph before the clock (measures.yaml `other_forms`)
        self.program = program  # an adapter that starts another program for each call (measures.yaml `kernel_programs`)
        self.name, self.adapter, self.role, self.cmd, self.env, self.cwd = name, adapter, role, cmd, env, cwd
        self.cpus = cpus  # the CPUs the subject's process is held to (mode one), or None
        self.preload_mb = self.loaded_mb = None  # resident memory of the group before and after the load
        self.limits_as = limits_as or adapter
        self.limits = limits or {}  # a candidate's own size gates (candidate.toml [limits])
        self.entries = entries or {}
        self.work = dict(work or {})
        self.s = None
        self.hello = None
        self.loaded = None
        self.image_mb = {}   # kernel processes only: what one holds on the priming graph, per entry
        self.start_s = {}    # seconds of the first call of each entry in the process, on the priming graph
        self.failure = None  # why this subject cannot take part on the current graph
        self.holds = None    # the file of the graph it has loaded: the one to be timed, or a copy of it (unseen_calls)

    def prime(self, path, threads, ids, budget):
        """Load the small graph at `path` and make every call PRIME_CALLS times: False when the session does not survive it.
        A call that fails here is left to fail, or not, on the real graph."""
        n, directed, m = common.read_header(path) + (os.path.getsize(path) // 8 - 3,)
        self.start_s, self.image_mb = {}, {}
        ld, _, _ = self.s.request({"op": "load", "path": path, "format": "netedge1", "n": n, "m": m, "directed": directed, "sha256": "",
                                   "bytes": os.path.getsize(path), "threads": threads}, 8 * budget)
        for mid in ids if ld and ld.get("ok") else []:
            if mid == "load" or mid not in self.hello.get("entries", []):
                continue
            req = {"op": "call", "cell": f"prime/{mid}", "entry": mid, "params": {}, "threads": threads, "repeats": 1, "keep": True}
            if self.entries.get(mid):
                req["spec"] = self.entries[mid]
            self.ready(mid)
            for k in range(PRIME_CALLS):
                ans, outer, _ = self.s.request(req, budget)
                if ans is None:
                    return False
                if ans.get("status") != "ok":
                    break
                if k == 0:
                    self.start_s[mid] = round(outer, 6)
                if ans.get("handle") is not None:
                    self.answer(ans["handle"], budget)
            secs = seconds_of(ans) if self.s.kernel == "child" and ans.get("status") == "ok" else []
            if secs:  # the program itself, which a tool inside the subject's process has in its baseline
                base = self.s.memory_mark()
                ans, _, _ = self.s.request(req | {"repeats": batch_repeats(sum(secs) / len(secs))}, 8 * budget, watch=True)
                if ans is None:
                    return False
                if ans.get("status") == "ok" and self.s.kernel_seen:
                    self.image_mb[mid] = max(self.s.memory_peak()[0] - base, 0.0)
        return ld is not None

    def start(self, path, threads, proof, budget, prime=None, ids=()):
        """Start the session and load `path`; returns False (with self.failure) when it cannot."""
        self.stop()
        self.failure = None
        self.s = Session(self.cmd, env=self.env, cwd=self.cwd, cpus=self.cpus, fixed=self.fixed)
        h, _, _ = self.s.request({"op": "hello", "protocol": 1}, 300)
        if not h or not h.get("ok"):
            self.failure = ("not-installed" if h and "ModuleNotFound" in str(h.get("note", "")) else "error",
                            (h or {}).get("note") or (h or {}).get("error") or self.s.dead or "no answer to hello")
            if not h:
                self.failure = ("error", f"no answer to hello ({self.s.dead}, exit code {self.s.p.poll()}): " + self.s.stderr_tail(200))
            return False
        self.hello = h
        self.s.kernel = "child" if self.program and h.get("kernel") == "child" else "own"  # nobody else's word for it
        self.primed = bool(prime)
        if prime and not self.prime(prime, threads, ids, budget):
            self.failure = ("error", f"on the priming graph: {self.s.dead or 'no answer to load'}")
            return False
        self.forget()
        self.preload_mb = self.s.rss_mb()  # the interpreter, the tool's modules and what it started, no graph to speak of
        self.work = {**self.work, **(h.get("work") or {})}
        ld, outer = self.read(path, threads, proof, budget)
        if ld is None:
            return False
        self.loaded = ld | {"outer": outer}
        self.forget()  # what the loader freed goes back to the system first: the figure is what stays with the graph
        self.loaded_mb = self.s.rss_mb()
        self.s.strays()  # what it started is its own, not the next subject's
        return True

    def read(self, path, threads, proof, budget):
        """Have the session load `path`: (its answer, wall seconds), or (None, seconds) with self.failure."""
        size, self.holds = os.path.getsize(path), None
        # `directed` is the edge file's own flag (graph_proof reads the header), never a constant
        ld, outer, _ = self.s.request({"op": "load", "path": path, "format": "netedge1", "n": proof["n"], "m": proof["m"],
                                       "directed": proof["directed"], "sha256": "", "bytes": size, "threads": threads}, 8 * budget)
        if not ld or not ld.get("ok"):
            self.failure = ("over-budget" if self.s.dead == "timeout" else "error", (ld or {}).get("note") or self.s.dead or "load failed")
            return None, outer
        bad = [k for k in proof_keys(proof) if int(ld.get(k, -1)) != proof[k]]
        if "directed" in ld and bool(ld["directed"]) != proof["directed"]:
            bad.append(f"directed ({ld['directed']} vs {proof['directed']})")
        if bad:
            self.failure = ("wrong-graph", "load answer differs from the file in " + ", ".join(
                k if k.startswith("directed") else f"{k} ({ld.get(k)} vs {proof[k]})" for k in bad))
            return None, outer
        self.holds = path
        return ld, outer

    def forget(self):
        """Ask the subject to drop what it kept from earlier calls on the graph (PROTOCOL.md `forget`)."""
        if self.hello.get("forget"):
            self.s.request({"op": "forget"}, 300)

    def ready(self, mid):
        """Have the adapter build the form of the graph that this call takes, before the clock (PROTOCOL.md `ready`): the seconds
        it took by the runner's clock, or None where it was not asked. Only the adapters of measures.yaml `other_forms` are."""
        if not self.other_forms or mid not in (self.hello.get("forms") or ()):
            return None
        return self.s.request({"op": "ready", "entry": mid}, 300)[1]

    def collect(self):
        """Have a runtime that frees memory in pauses of its own choosing (R) do so now, outside the clock, so that no timed
        call pays for the garbage of the calls before it (PROTOCOL.md `collect`). Returns the seconds it took, or None."""
        if not self.hello.get("collect"):
            return None
        return self.s.request({"op": "collect"}, 300)[1]

    def memory(self, mid, base, peak, method):
        """The memory part of the record of the watched call just made."""
        return cell_memory(self.preload_mb, base, peak, self.s.watch_procs, method, self.primed, self.s.kernel_seen,
                           self.s.kernel == "child", self.image_mb.get(mid), self.s.unseen_mb) | ({"unmarked": True} if self.s.unmarked else {})

    def answer(self, handle, budget):
        """The digest of a kept answer, computed by the subject after its clock has stopped."""
        f, self.fetch_s, _ = self.s.request({"op": "fetch", "handle": handle}, 8 * budget)
        return (f or {}).get("digest") or {}

    def leftovers_mb(self):
        """What earlier calls left resident beside the graph, MB (a kernel process leaves nothing)."""
        return 0.0 if self.s.kernel == "child" or self.loaded_mb is None else self.s.rss_mb() - self.loaded_mb

    def alive(self):
        return self.s is not None and not self.s.dead and self.failure is None

    def stop(self):
        if self.s:
            self.s.close()
        self.s = None


def proof_keys(proof):
    """The load-answer keys checked against the file: counts and squared degrees, and on a directed
    graph the squared out-degrees too (a reversed or symmetrized reading does not match them)."""
    return ("n", "m", "deg_sq", "out_sq") if proof.get("directed") else ("n", "m", "deg_sq")


def applies(meas, mid, directed):
    """False when the measure is declared for directed graphs only (measures.yaml `applies_to`) and the graph is not."""
    return (meas["measures"].get(mid, {}) or {}).get("applies_to", "any") != "directed" or bool(directed)


def thread_mode(threads):
    """one (one thread each), all (every CPU offered), or t<N>."""
    return "one" if threads == 1 else "all" if not threads else f"t{threads}"


def pin_cpus(a):
    """The CPUs every subject is held to: in mode one, the highest CPU this process may run on."""
    if a.threads != 1 or a.no_pin or not hasattr(os, "sched_setaffinity"):
        return None
    return {max(os.sched_getaffinity(0))}


NO_SECONDS = "the answer to a call holds no seconds: a number, or a list of one number per repeat (bench/PROTOCOL.md)"


def seconds_of(ans):
    """The `seconds` of an answer as a list: the protocol takes one number per repeat, or one number, the
    mean of a batch. [] where it holds neither."""
    s = ans.get("seconds")
    s = s if isinstance(s, list) else [s]
    good = s and all(isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) and x >= 0 for x in s)
    return [float(x) for x in s] if good else []


def batch_repeats(inner):
    """Repeats per request for a call that took `inner` seconds on its warm-up."""
    return 1 if inner >= BATCH_S else min(BATCH_MAX, max(1, math.ceil(BATCH_S / max(inner, 1e-6))))


def size_batch(subj, req, inner, reps, budget):
    """Repeats per request, sized on untimed batches: a first call (`inner` seconds, `reps` from it) is often slower than the
    calls after it. After a first call of a second and more another is made only where the first converted the graph: the
    call after that may take 5 ms, and one of those alone is too short for the CPU clock. Two trials in turn must find the size
    enough: one that the machine held up says so of any."""
    enough = 0
    for _ in range(6):
        if reps >= BATCH_MAX or (reps == 1 and inner >= 1.0 and not subj.hello.get("conversion")):
            break
        subj.collect()
        trial, _, _ = subj.s.request(req | {"repeats": reps}, budget * reps)
        if trial and trial.get("handle") is not None:
            subj.answer(trial["handle"], budget)
        secs = seconds_of(trial) if trial and trial.get("status") == "ok" else []
        if not secs:
            break  # the rounds record the failure
        need = batch_repeats(sum(secs) / len(secs))
        enough = enough + 1 if need <= reps else 0
        if enough == 2:
            break
        reps = max(reps, need)
    return reps


PRIME_N = 40
AFTER = 5  # requests of each kind after the rounds (after_rounds)
ALONE, ALONE_S = 20, 0.1  # and of a call alone up to this many, within this many seconds: an empty request takes 15 us, or 50 for a while
AFTER_S = 5.0   # and no more of the long ones (`marginal`) after this many seconds
UNSEEN = 3      # renamed copies of the graph a subject is asked about once each (unseen_calls)
EXCHANGED = 4   # pairs of arcs exchanged in each copy where the answer is the same under any names (the triad census)
UNSEEN_S = 2.0  # and no further copy after this many seconds
BLANK = 5       # calls on a graph with next to no edges, for what the digest itself takes (blank_fetches)
LEFT_MB = 1.0  # more than this left resident by earlier measures, and the subject starts afresh before the next one
PRIME_CALLS = 3  # R compiles a function on its second or third call, which takes memory of its own


def prime_graph(cache, directed):
    """The small graph every subject is primed on: a ring of PRIME_N nodes with chords, so that it has
    triangles, and on a directed graph some reciprocal pairs."""
    import numpy as np
    path = os.path.join(cache, f"prime-{'directed' if directed else 'undirected'}.edges")
    u = np.arange(PRIME_N)
    a, b = np.concatenate([u, u, u[::4]]), np.concatenate([(u + 1) % PRIME_N, (u + 2) % PRIME_N, (u[::4] + (PRIME_N - 1 if directed else 7)) % PRIME_N])
    common.write_edges(path, PRIME_N, directed, a, b)
    with open(path + ".sources", "w") as f:
        f.write("\n".join(map(str, range(0, 32, 2))) + "\n")
    return path


def commit_of():
    """The commit this code was run from, with `+changes` when bench/ differs from it."""
    import subprocess
    try:
        def git(*x):
            return subprocess.run(["git", "-C", HERE, *x], capture_output=True, text=True, timeout=30, check=True).stdout.strip()
        return git("rev-parse", "HEAD") + ("+changes" if git("status", "--porcelain", "--", ".") else "")
    except (OSError, subprocess.SubprocessError):
        return ""


def check_answer(w, digest):
    """Count the digest of a timed request; one that is not the warm-up's to the last digit is kept, and
    bench/verdict.py holds it to the graph too (sums of a parallel run may differ in the last digits)."""
    w["answers"] += 1
    if digest != w["digest"] and digest not in w["others"]:
        w["others"].append(digest)


def after_rounds(subj, w, cell, mid, a):
    """Untimed requests after the rounds, for the record:
    - `single`: where the timed requests were batches, the shortest wall time of a request of one call, less that of an
      empty request, the two sent in turn. Only the last answer of a batch can be checked; a subject that does its work for that one
      alone takes far longer for a call alone than for one of a batch (verdict.py `batch-short`). Not asked of a
      kernel that is a process of its own: there it is the program that repeats the call, not the subject;
    - `rebuilt`: for a tool that keeps more than the converted graph between calls (`keeps`), its own times of
      single calls in turn, one that finds it (`with`) and one before which the tool was made to drop it (`without`);
    - `marginal`, `marginal_own`: for an adapter that starts another program for each request (`kernel_programs`), whose own clock is
      the only one that leaves out the start and the reading of the graph: what one more call in the same request adds
      to the runner's wall time, from requests of the batch and of twice the batch in turn. The start and the
      reading are in both and cancel, so the first is the kernel's time by a clock that is not the program's; the
      second is what the program's own clock says of the same requests (a call of the rounds may be another by a quarter)."""
    out = {}
    req = {"op": "call", "cell": cell, "entry": mid, "params": {}, "threads": a.threads, "keep": True}
    if subj.entries.get(mid):
        req["spec"] = subj.entries[mid]

    def one(reps):  # no collection before it: after one a call in R takes half a millisecond more, which is not skipped work
        ans, outer, _ = subj.s.request(req | {"repeats": reps}, a.budget * reps)
        secs = seconds_of(ans) if ans and ans.get("status") == "ok" else []
        if secs and ans.get("handle") is not None:
            check_answer(w, subj.answer(ans["handle"], a.budget))
        return (outer, sum(secs) / len(secs)) if secs else None
    if w["reps"] > 1 and subj.s.kernel == "own":
        empty, got, spent = [], [], time.perf_counter()
        while len(got) < ALONE and (len(got) < AFTER or time.perf_counter() - spent < ALONE_S):  # in turn: a slow moment falls on both
            empty.append(subj.s.request({"op": "calib"}, 60)[1])
            got.append(one(1))
        if all(got):
            out["single"] = round(max(min(x[0] for x in got) - min(empty), 0.0), 9)
    if subj.s.kernel == "child":
        more, spent = [], time.perf_counter()
        for _ in range(AFTER):
            got = one(w["reps"]), one(2 * w["reps"])
            if not all(got):
                break
            more.append([got[1][k] * f - got[0][k] for k, f in ((0, 1), (1, 2))])  # wall time of a request; the mean of its calls
            if time.perf_counter() - spent > AFTER_S:
                break
        if more:
            out["marginal"] = round(statistics.mean(x[0] for x in more) / w["reps"], 9)
            out["marginal_own"] = round(statistics.mean(x[1] for x in more), 9)
    if subj.hello.get("keeps") and not subj.s.dead:
        got = {"with": [], "without": []}
        for _ in range(AFTER):
            got["with"].append(one(1))
            subj.s.request({"op": "forget", "only": "derived"}, 60)
            got["without"].append(one(1))
        if all(got["with"] + got["without"]):
            out["rebuilt"] = {k: [round(x[1], 9) for x in xs] for k, xs in got.items()}
    return out


def renamed_file(path, folder, mask, change=None):
    """The graph of `path` with every node under another name (reference.rename), and its sources, written to `folder`
    under the same file name: nothing in the request says which of the two it is. `change`: a function of (n, edges) that gives other edges."""
    n, directed, edges = common.read_edges(path)
    if change:
        edges = change(n, edges)
    e = REF.rename(edges, mask, n)
    out = os.path.join(folder, f"{mask:x}", os.path.basename(path))
    common.write_edges(out, n, directed, e[:, 0], e[:, 1])
    with open(path + ".sources") as f, open(out + ".sources", "w") as g:
        g.write("\n".join(str(REF.rename(int(s), mask, n)) for s in f.read().split()) + "\n")
    return out


class Copies:
    """Up to UNSEEN renamed copies of one graph, the same for every subject of a cell, made when the first asks. The
    masks are drawn anew for each cell and run, so no answer to them can lie anywhere from before. `census`: the 16 counts of
    the graph, where they are all that is asked. No name changes them, so in every copy a few pairs of arcs are exchanged too
    (reference.exchanged), and `other` holds, by mask, the reference of the copy."""

    def __init__(self, path, folder, n, census=None):
        self.census, self.other = census, {}
        self.path, self.folder, self.masks, self.files = path, tempfile.mkdtemp(prefix="graph-", dir=folder), [], []
        self.masks = random.SystemRandom().sample(range(1, 1 << REF.id_width(n)), min(UNSEEN, (1 << REF.id_width(n)) - 1))

    def __iter__(self):
        for k, mask in enumerate(self.masks):
            if k == len(self.files):
                self.files.append(renamed_file(self.path, self.folder, mask, self.census and (lambda n, e, m=mask: self.exchange(n, e, m))))
            yield mask, self.files[k]

    def exchange(self, n, edges, mask):
        for _ in range(5):          # as good as always the first: the counts have to change
            e, change = REF.exchanged(n, edges, random.SystemRandom().randrange, EXCHANGED)
            if any(change):
                self.other[mask] = {"census": {"census": [a + b for a, b in zip(self.census, change)]}}
                return e
        return edges

    def drop(self):
        shutil.rmtree(self.folder, ignore_errors=True)


def unseen_calls(subj, w, cell, mid, copies, proof, a):
    """The first call on a graph the subject has not seen: the same graph under other node names, loaded into the
    running session, so that the work is the same, what a tool compiles and starts is there, and no answer can be.
    The call follows the load at once: a subject that goes on working after its answer to `load` does it on the
    clock. One call per copy, up to UNSEEN of them or UNSEEN_S seconds: `mask`, `load` and `outer` (the runner's
    wall time of the load and of the call), `seconds` (the subject's own), `fetch` (the runner's, of handing the digest over) and the digest (its values at the sources are left
    out where they are those of the cell's own digest); `note` where there is none. verdict.py `kept-answer`."""
    req = {"op": "call", "cell": cell, "entry": mid, "params": {}, "threads": a.threads, "repeats": 1, "keep": True}
    if subj.entries.get(mid):
        req["spec"] = subj.entries[mid]
    out, t0 = [], time.perf_counter()
    for mask, path in copies:
        got = {"mask": mask}
        out.append(got)
        ld, took = subj.read(path, a.threads, proof, a.budget)
        got["load"] = round(took, 6)
        if ld is None:
            got["note"] = "load: " + ": ".join(subj.failure)[-200:]
            subj.failure = None
            break
        subj.ready(mid)
        ans, outer, _ = subj.s.request(req, 4 * a.budget)
        secs = seconds_of(ans) if ans and ans.get("status") == "ok" else []
        if not secs:
            got["note"] = str((ans or {}).get("note") or subj.s.dead or "no seconds")[-200:]
            break
        d = subj.answer(ans["handle"], a.budget) if ans.get("handle") is not None else {}
        if ans.get("handle") is not None:
            got["fetch"] = round(subj.fetch_s, 6)
        if d.get("at_sources") == w["digest"].get("at_sources"):
            d = {k: v for k, v in d.items() if k != "at_sources"}
        got |= {"outer": round(outer, 9), "seconds": round(sum(secs) / len(secs), 9), "digest": d}
        if time.perf_counter() - t0 > UNSEEN_S:
            break
    return out


def blank_file(path, folder):
    """A graph with the nodes, the direction and the sources of `path` and next to no edges (a ring through the sources),
    written to `folder` under the same file name: an answer on it is as long, and takes next to no work."""
    n, directed, _ = common.read_edges(path)
    out = os.path.join(folder, os.path.basename(path))
    shutil.copyfile(path + ".sources", out + ".sources")
    ring = np.array(common.pick_sources(None, n, "", graph_path=path) or [0], dtype=np.int64)
    if len(ring) < 3:
        ring = np.arange(min(n, 3))
    common.write_edges(out, n, directed, ring, np.roll(ring, -1))
    return out


def blank_fetches(subj, cell, mid, path, a):
    """What handing over a digest costs the subject when there was next to nothing to work out: the wall time of the
    fetches of up to BLANK calls, or UNSEEN_S seconds, on the graph of blank_file (verdict.py `late-work`), or [] where it gave no answer."""
    req = {"op": "call", "cell": cell, "entry": mid, "params": {}, "threads": a.threads, "repeats": 1, "keep": True}
    if subj.entries.get(mid):
        req["spec"] = subj.entries[mid]
    if subj.read(path, a.threads, graph_proof(path), a.budget)[0] is None:
        subj.failure = None
        return []
    subj.ready(mid)
    out, t0 = [], time.perf_counter()
    while len(out) < BLANK and (not out or time.perf_counter() - t0 < UNSEEN_S):
        ans, _, _ = subj.s.request(req, a.budget)
        if not ans or ans.get("status") != "ok" or ans.get("handle") is None or not subj.answer(ans["handle"], a.budget):
            return []
        out.append(round(subj.fetch_s, 6))
    return out


def cell_memory(preload, base, peak, procs, method, primed=False, seen=True, child=False, image=None, unseen=0.0):
    """The memory part of a cell record (MB): `preload` before the graph was read, `base` before the
    call (graph loaded), `peak` during it. A kernel that is a process of its own (`child`) reads the graph
    itself: its figure is what the call added, less the `image` it holds on the priming graph; the wrapper's
    own memory is not the tool's. `unseen`: what the group may have held beyond `peak` (session.py _unseen). Without a sample of that process, or without its image, there is no figure."""
    if preload is None or base is None:
        return None
    peak = max(peak or 0.0, base)
    m = {"preload_mb": round(preload, 1), "base_mb": round(base, 1), "processes": procs, "method": method, "primed": primed,
         "kernel_seen": bool(seen and (not child or image is not None))}
    if child and image is not None:
        m["image_mb"] = round(image, 1)
    if not m["kernel_seen"]:
        return m
    m["unseen_mb"] = round(unseen, 1)
    call = max(peak - base - (image if child else 0.0), 0.0)
    return m | {"peak_mb": round(peak, 1), "above_preload_mb": round(call if child else max(peak - preload, 0.0), 1), "call_mb": round(call, 1)}


def hold_of(a):
    """What keeps the subjects on their CPUs: "filter" (hold.py), "mask" (the mask alone) or None (they are held to none)."""
    if not pin_cpus(a):
        return None
    if a.hold == "filter" and not H.available():
        sys.exit("--hold filter: this kernel does not let a process give up the changing of its mask")
    return "mask" if a.hold == "mask" or not H.available() else "filter"


def plan_subjects(a, adapters, meas):
    tools = a.tools.split(",") if a.tools else [t for t in sorted(adapters) if t not in meas.get("timing_exclude", [])]
    missing = [t for t in tools if t not in adapters]
    if missing:
        sys.exit("no adapter for: " + ", ".join(missing))
    subjects = []
    cpus, fixed = pin_cpus(a), hold_of(a) == "filter"
    for t in tools:
        cmd = R.command(t, adapters[t]) + ["--session"]
        subjects.append(Subject(t, t, "tool", cmd, thread_env(a.threads), cpus=cpus, fixed=fixed, program=t in (meas.get("kernel_programs") or {}),
                                other_forms=t in (meas.get("other_forms") or {})))
    aa = a.aa if a.aa is not None else next((t for t in CONTROL_PREFERENCE if t in tools), "")
    if aa:
        if aa not in tools:
            sys.exit(f"--aa {aa}: not among the tools")
        subjects.append(Subject(aa + "~aa", aa, "control", R.command(aa, adapters[aa]) + ["--session"], thread_env(a.threads), limits_as=aa,
                                cpus=cpus, fixed=fixed, program=aa in (meas.get("kernel_programs") or {}), other_forms=aa in (meas.get("other_forms") or {})))
    for d in a.candidate:
        c = load_candidate(d)
        subjects.append(Subject(c["name"], c["name"], "candidate", c["cmd"], scrubbed_env(a.threads), cwd=c["dir"],
                                limits=c["limits"], entries=c["entries"], work=c["work"], cpus=cpus, fixed=fixed))
    return subjects, aa


def gated(subj, mid, nodes, edges, meas):
    lim = meas.get("limits", {})
    own = subj.limits
    if edges > own.get("max_edges", lim.get("max_edges", {}).get(subj.limits_as, float("inf"))):
        return "size gate (max_edges)"
    if mid == "closeness":
        gate = lim["closeness_max_nodes_times_edges"]
        if nodes * edges > own.get("closeness_max_nodes_times_edges", gate.get(subj.limits_as, gate["default"])):
            return "size gate (closeness_max_nodes_times_edges)"
    if mid == "triad_census":
        gate = lim.get("triad_census_max_nodes", {})
        if nodes > own.get("triad_census_max_nodes", gate.get(subj.limits_as, gate.get("default", float("inf")))):
            return "size gate (triad_census_max_nodes)"
    return ""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--group", help="graph group from graphs.yaml (groups)")
    ap.add_argument("--suite", help="suite from graphs.yaml (its graphs)")
    ap.add_argument("--graphs", help="comma-separated graph names")
    ap.add_argument("--tools", help="comma-separated adapter names (default: every adapter not in timing_exclude)")
    ap.add_argument("--measures", help="comma-separated measure ids (default: every non-model measure)")
    ap.add_argument("--rounds", type=int, default=7, help="timed samples per subject and cell (at least 7 for a verdict)")
    ap.add_argument("--aa", help="control tool run twice for the A/A pair (default: first of %s present; '' for none)" % CONTROL_PREFERENCE)
    ap.add_argument("--threads", type=int, default=0, help="threads offered to every subject (0 = every CPU offered: mode all; "
                                                           "1: mode one, each subject held to one CPU)")
    ap.add_argument("--no-pin", action="store_true", help="mode one: do not hold the subjects to one CPU by affinity")
    ap.add_argument("--hold", choices=["best", "filter", "mask"], default="best", help="mode one: what keeps a subject on its CPU: a filter in the kernel "
                                                                                     "(hold.py), or its mask alone, which it can lift (default: the filter where there is one)")
    ap.add_argument("--load-limit", type=float, default=LOAD_LIMIT, help="cores busy with other work above which the machine is busy")
    ap.add_argument("--quiet-wait", type=float, default=120, help="seconds to wait for a quiet machine before a graph is refused")
    ap.add_argument("--allow-busy", action="store_true", help="time on a busy machine all the same (the load is recorded; "
                                                               "verdict.py still refuses busy cells)")
    ap.add_argument("--allow-unpinned", action="store_true", help="accept a graph that has no pin in graphs.lock")
    ap.add_argument("--budget", type=float, default=60, help="seconds per call before the subject is killed")
    ap.add_argument("--cell-budget", type=float, default=600, help="seconds for all rounds of one subject on one cell")
    ap.add_argument("--candidate", action="append", default=[], help="candidate directory (repeatable)")
    ap.add_argument("--adapters-dir", action="append", default=[], help="extra adapters directory (repeatable)")
    ap.add_argument("--cache", default=os.environ.get("BENCH_CACHE", os.path.expanduser("~/.cache/net-oracles-bench")))
    ap.add_argument("--out", required=True, help="cell records, JSON lines (appended)")
    ap.add_argument("--env-out", help="write the environment record to this JSON file")
    ap.add_argument("--planned", default="", help="comma-separated labels of every replicate job of this group (e.g. g12/r1,g12/r2)")
    ap.add_argument("--job", default="", help="job label written to every record (e.g. g12/r1)")
    ap.add_argument("--run-id", default=os.environ.get("GITHUB_RUN_ID", ""))
    a = ap.parse_args()
    a.cache = os.path.abspath(a.cache)  # a candidate runs in its own directory and is given paths in this one

    meas, gr = R.load_yaml("measures.yaml"), R.load_yaml("graphs.yaml")
    adapters = R.discover(a.adapters_dir)
    R.apply_overlays(a.adapters_dir, meas)
    if a.group:
        g = gr["groups"][a.group]
        names = g["graphs"]
        a.budget = g.get("budget", a.budget)
        if not a.tools and g.get("tools"):
            a.tools = ",".join(g["tools"])
        if a.aa is None and "aa" in g:
            a.aa = g["aa"]
    elif a.suite:
        names = gr["suites"][a.suite]["graphs"]
    elif a.graphs:
        names = a.graphs.split(",")
    else:
        sys.exit("give --group, --suite or --graphs")
    ids = sorted(a.measures.split(",") if a.measures else meas["measures"], key=lambda mid: mid != "load")  # the load first: it is that of the graph itself
    subjects, aa = plan_subjects(a, adapters, meas)
    env = R.environment()
    if a.env_out:
        with open(a.env_out, "w") as f:
            json.dump(env, f, indent=1)
    job = a.job or (a.group or "adhoc")
    mode = thread_mode(a.threads)
    pinned = pin_cpus(a)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    out = open(a.out, "a")
    print(json.dumps({"schema": SCHEMA, "kind": "job", "job": job, "mode": mode, "run": a.run_id, "planned": [x for x in a.planned.split(",") if x], "commit": commit_of(), "environment": env, "rounds": a.rounds,
                      "aa": aa, "budget": a.budget, "threads_offered": a.threads or len(os.sched_getaffinity(0)),
                      "pinned_cpus": sorted(pinned) if pinned else None, "hold": hold_of(a), "load_limit": a.load_limit, "batch_s": BATCH_S,
                      "subjects": [s.name for s in subjects]}), file=out, flush=True)
    print(f"job {job} mode {mode}: {len(subjects)} subjects, {len(names)} graphs, {len(ids)} measures, {a.rounds} rounds, "
          f"A/A {aa or 'none'}" + (f", subjects held to CPU {sorted(pinned)}" if pinned else ""), flush=True)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit("stopped from outside"))  # by way of session.end_all: a stopped subject does not end by itself
    t_job = time.perf_counter()
    refused = 0
    adopt_orphans()

    def refuse(gname, reason, **kw):
        print(json.dumps({"schema": SCHEMA, "kind": "refused", "job": job, "mode": mode, "run": a.run_id, "graph": gname,
                          "reason": reason} | kw), file=out, flush=True)
        print(f"::error title=bench {job} {gname}::refused: {reason}", flush=True)
    for subj in subjects:  # what each subject offers, before any graph: no session is started for nothing
        s0 = Session(subj.cmd, env=subj.env, cwd=subj.cwd)
        h, _, _ = s0.request({"op": "hello", "protocol": 1}, 300)
        s0.close()
        if h and h.get("ok"):
            subj.hello = h
    for gname in names:
        spec = gr["graphs"][gname]
        try:
            path = G.materialize(gname, spec, gr["seed"], a.cache, a.allow_unpinned)
        except G.PinError as e:
            refuse(gname, "input: " + str(e))
            refused += 1
            continue
        proof = graph_proof(path)
        digest_file = sha256(path)
        nodes, edges = proof["n"], proof["m"]
        for subj in subjects:  # anything an adapter builds once per graph (not measured)
            if subj.role == "tool" and subj.adapter in adapters:
                R.spawn(R.command(subj.adapter, adapters[subj.adapter]) + ["--prepare", "--graph", path, "--threads", str(a.threads)], 8 * a.budget)
        ginfo = {"name": gname, "n": nodes, "m": edges, "directed": proof["directed"], "sha256": digest_file,
                 "pinned": G.pin_of(gname) is not None}
        for subj in subjects:
            subj.stop()
            subj.failure = None
        # what the graph itself says the answer must be, for the measures held to it (nothing is timed yet)
        asked = [mid for mid in ids if (meas["measures"].get(mid, {}).get("work") or {}).get("reference")
                 and applies(meas, mid, proof["directed"])
                 and any(mid in (s.hello or {}).get("entries", []) and not gated(s, mid, nodes, edges, meas) for s in subjects)]
        t_ref = time.perf_counter()
        references = REF.of_file(path, digest_file, asked)
        sources = common.pick_sources(None, nodes, "", graph_path=path)
        labels = REF.component_labels(REF.Graph(*common.read_edges(path), [])) if "components" in references else None
        whole = apart = {"path": path, "proof": proof, "labels": labels}
        apart_in = tempfile.TemporaryDirectory(prefix="graph-", dir=a.cache)  # until the next graph, or the end
        if any(meas["measures"].get(mid, {}).get("lone_node") for mid in asked):
            lone = common.lone_node_file(path, apart_in.name)
            apart = {"path": lone, "proof": graph_proof(lone), "labels": None if labels is None else np.append(labels, nodes)}
        t_ref = time.perf_counter() - t_ref
        if t_ref > 1:
            print(f"  {gname:9} references  {t_ref:.0f} s (none was kept beside the graph)", flush=True)
        # the machine must be quiet before the subjects of this graph start (nothing of ours is running now)
        quiet, seen = quiet_gate(a.load_limit, 0 if a.allow_busy else a.quiet_wait)
        gload = {"before_cores": None if seen[-1] is None else round(seen[-1], 3), "windows": len(seen), "quiet": quiet} | load_record()
        if not quiet and not a.allow_busy:
            refuse(gname, "busy machine: " + ("the load cannot be measured here" if seen[-1] is None else
                                              f"{seen[-1]:.2f} cores busy with other work after {a.quiet_wait:g} s, limit {a.load_limit:g}"),
                   load=gload)
            refused += 1
            continue
        model = meas.get("models", {}).get(spec.get("model")) if spec.get("model") else None
        if model:
            R.write_model(path, model, meas)
        # the fits have no small graph to be primed on: each is the only tool of its measure, and no memory is published for them
        prime = None if model else prime_graph(a.cache, proof["directed"])
        prime_ids = [mid for mid in ids if applies(meas, mid, proof["directed"])]
        for mid in ids:
            m_is_model = bool(meas["measures"].get(mid, {}).get("model"))
            if m_is_model != bool(model) or (model and mid not in model.get("tasks", [])):
                continue  # model tasks run on model graphs only, and the other way round (as in run.py)
            if not applies(meas, mid, proof["directed"]):
                continue  # a directed-only measure on an undirected graph: no record
            base = {"schema": SCHEMA, "kind": "cell", "job": job, "mode": mode, "run": a.run_id, "graph": ginfo, "load": gload, "entry": mid,
                    "label": meas["measures"].get(mid, {}).get("label", mid), "host": env.get("cpu", "")}
            at = whole
            if meas["measures"].get(mid, {}).get("lone_node"):
                at, base["lone_node"] = apart, True
                references[mid] = REF.with_lone_node(references.get(mid), nodes)
            if mid in references:
                base["reference"] = {f: {k: v for k, v in d.items() if k != "id_bits"} for f, d in references[mid].items()} if references[mid] else references[mid]

            def record(subj, status, **kw):
                rec = base | {"subject": {"name": subj.name, "adapter": subj.adapter, "role": subj.role,
                                          "version": (subj.hello or {}).get("version", ""),
                                          "outside_clock": (subj.hello or {}).get("outside_clock", ""),
                                          "conversion": (subj.hello or {}).get("conversion", ""),
                                          "keeps": (subj.hello or {}).get("keeps", ""),
                                          "clock_resolution": (subj.hello or {}).get("clock_resolution")},
                              "status": status, "work": subj.work.get(mid, "")} | kw
                print(json.dumps(rec), file=out, flush=True)
                return rec

            parts = []
            for subj in subjects:
                why = gated(subj, mid, nodes, edges, meas)
                if why:
                    continue  # not attempted: no record
                if subj.hello and mid not in subj.hello.get("entries", []):
                    continue
                if not subj.alive():
                    if subj.failure and subj.s is not None:
                        record(subj, subj.failure[0], note=subj.failure[1][-300:])
                        continue
                    if not subj.start(at["path"], a.threads, at["proof"], a.budget, prime, prime_ids):
                        record(subj, subj.failure[0], note=subj.failure[1][-300:])
                        continue
                if mid not in subj.hello.get("entries", []):
                    continue
                parts.append(subj)
            if mid == "load":
                for subj in parts:  # the load is timed once per session start; repeated loads are fresh sessions
                    ld = subj.loaded
                    mem = cell_memory(subj.preload_mb, subj.preload_mb, subj.loaded_mb, 1, "resident after the load", subj.primed,
                                      subj.s.kernel == "own")
                    record(subj, "ok", samples=seconds_of(ld), outer=[ld["outer"]], cpu=[], threads=ld.get("threads"),
                           repeats=1, digest={k: ld[k] for k in ("n", "m", "deg_sq") if k in ld},
                           memory=mem, memory_mb=mem.get("above_preload_mb") if mem else None, graph_megabytes=ld.get("graph_megabytes"),
                           note="one load per session start; not interleaved")
                continue
            # warm-up: one call each, result fetched outside the clock
            warm = {}
            for subj in list(parts):
                req = {"op": "call", "cell": f"{gname}/{mid}", "entry": mid, "params": {}, "threads": a.threads, "repeats": 1, "keep": True}
                if subj.entries.get(mid):
                    req["spec"] = subj.entries[mid]
                if subj.holds != at["path"] and subj.read(at["path"], a.threads, at["proof"], a.budget)[0] is None:  # back from a copy
                    record(subj, subj.failure[0], note="the graph read again: " + subj.failure[1][-250:])
                    parts.remove(subj)
                    continue
                subj.forget()  # a first call on this graph, whichever measure came before
                if subj.primed and subj.leftovers_mb() > LEFT_MB:
                    # memory an earlier measure left would be charged to this one, or hide what this one takes
                    if not subj.start(at["path"], a.threads, at["proof"], a.budget, prime, prime_ids):
                        record(subj, subj.failure[0], note=subj.failure[1][-300:])
                        parts.remove(subj)
                        continue
                    subj.forget()
                made = subj.ready(mid)
                mem_base = subj.s.memory_mark()
                ans, outer, cpu = subj.s.request(req, a.budget, watch=True)
                subj.s.strays()
                if ans is None:
                    status = "over-budget" if subj.s.dead == "timeout" else "error"
                    record(subj, status, note=f"warm-up call: {subj.s.dead}"[-300:])
                    subj.stop()
                    parts.remove(subj)
                    continue
                if ans.get("status") != "ok":
                    record(subj, ans.get("status") or "error", note=str(ans.get("note", ""))[-300:])
                    parts.remove(subj)
                    continue
                secs = seconds_of(ans)
                if not secs:
                    record(subj, "error", note=NO_SECONDS)
                    parts.remove(subj)
                    continue
                peak, method = subj.s.memory_peak()  # before the fetch: the call and its kept result only
                mem = subj.memory(mid, mem_base, peak, method)
                dg = {}
                if ans.get("handle") is not None:
                    dg = subj.answer(ans["handle"], a.budget)
                inner = sum(secs) / len(secs)
                reps = batch_repeats(inner)
                if inner * a.rounds > a.cell_budget:
                    record(subj, "over-budget", samples=[inner], outer=[outer], cpu=[cpu], digest=dg, memory=mem,
                           note=f"{a.rounds} rounds of {inner:.3g} s exceed the cell budget of {a.cell_budget:g} s")
                    parts.remove(subj)
                    continue
                subj.s.settle()
                reps = size_batch(subj, req, inner, reps, a.budget)
                if subj.s.kernel == "child" and not subj.s.dead and (reps > 1 or not mem.get("kernel_seen", True)):
                    # the kernel's process came and went between two samples, or was seen only while it started:
                    # a request of a whole batch lasts long enough
                    mem_base = subj.s.memory_mark()
                    again, _, _ = subj.s.request(req | {"repeats": max(reps, batch_repeats(inner))}, a.budget * reps, watch=True)
                    if again and again.get("status") == "ok":
                        peak, method = subj.s.memory_peak()
                        mem = subj.memory(mid, mem_base, peak, method)
                warm[subj.name] = {"digest": dg, "reps": reps, "threads": ans.get("threads"), "inner": [], "outer": [], "cpu": [],
                                   "foreign": [], "order": [], "warm": [inner, outer, cpu], "memory": mem, "answers": 0, "others": [], "awake": 0, "faults": [], "collect": [], "fetch": [], "ready": made}
            # rounds, rotated order
            for r in range(a.rounds):
                k = len(parts)
                order = [parts[(i + r) % k] for i in range(k)] if k else []
                for pos, subj in enumerate(order):
                    w = warm.get(subj.name)
                    if w is None or not subj.alive():
                        continue
                    # the same request as the warm-up's, answer kept: nothing tells the subject which call is checked
                    req = {"op": "call", "cell": f"{gname}/{mid}", "entry": mid, "params": {}, "threads": a.threads,
                           "repeats": w["reps"], "keep": True}
                    if subj.entries.get(mid):
                        req["spec"] = subj.entries[mid]
                    took = subj.collect()
                    if took is not None:
                        w["collect"].append(took)
                    ans, outer, cpu = subj.s.request(req, a.budget * w["reps"])
                    foreign, faults, ended = subj.s.foreign, subj.s.major, subj.s.ended_mb  # before the next request
                    left = memory_left()
                    if left[0] is not None:
                        w["left"] = min(w.get("left", left), left)
                    w["awake"] = max(w["awake"], subj.s.others_awake())
                    if ans and ans.get("status") == "ok" and ans.get("handle") is not None:
                        check_answer(w, subj.answer(ans["handle"], a.budget))
                        w["fetch"].append(subj.fetch_s)
                    subj.s.strays()
                    rest = subj.s.settle()  # its threads are at rest before the next subject is timed
                    w["settle"] = max(w.get("settle", 0.0), SETTLE_FAILED if rest is None else rest)
                    if ans is None or ans.get("status") != "ok":
                        w["fail"] = (("over-budget" if subj.s.dead == "timeout" else "error") if ans is None else ans.get("status", "error"),
                                     (subj.s.dead if ans is None else str(ans.get("note", ""))) or "")
                        if ans is None:
                            subj.stop()
                        continue
                    secs = seconds_of(ans)
                    if not secs:
                        w["fail"] = ("error", NO_SECONDS)
                        continue
                    w["inner"].append(sum(secs) / len(secs))
                    w["outer"].append(outer / w["reps"])
                    w["cpu"].append(cpu / w["reps"])
                    w["foreign"].append(None if foreign is None else foreign / w["reps"])
                    w["order"].append(pos)
                    w["faults"].append(faults)
                    w["ended"] = max(w.get("ended", 0.0), ended / w["reps"])
            copies = None if prime is None else Copies(at["path"], a.cache, at["proof"]["n"], ((references.get(mid) or {}).get("census") or {}).get("census"))
            for subj in parts:
                w = warm.get(subj.name)
                if w is None:
                    continue
                mem = w["memory"]
                if mem and "call_mb" in mem and mem["method"] == "hwm+sampled" and subj.s and not subj.s.dead:
                    # the kernel's marks still stand from the warm-up call: what the timed calls took more than it, in any process
                    # of the group; and what those of them touched that ended in one call
                    mem["rounds_mb"] = round(max(subj.s.marks_mb() - mem["base_mb"], w.get("ended", 0.0), 0.0), 1)
                extra = after_rounds(subj, w, f"{gname}/{mid}", mid, a) if subj.s and not subj.s.dead and "fail" not in w and len(w["inner"]) == a.rounds else {}
                allowed = subj.s.allowed_cpus() if subj.s and not subj.s.dead else None
                if copies and subj.s and not subj.s.dead and "fail" not in w and len(w["inner"]) == a.rounds:
                    extra["unseen"] = unseen_calls(subj, w, f"{gname}/{mid}", mid, copies, at["proof"], a)
                    others = copies.other or {x["mask"]: REF.renamed({mid: references.get(mid)}, x["mask"], at["labels"], sources).get(mid) for x in extra["unseen"]}
                    if mid in references and subj.s.kernel == "own" and not subj.s.dead:  # the digests of the graph groups grow with the nodes, not the edges
                        if "blank" not in at:
                            at["blank"] = blank_file(at["path"], tempfile.mkdtemp(dir=apart_in.name))
                        extra["blank"] = blank_fetches(subj, f"{gname}/{mid}", mid, at["blank"], a)
                    extra["unseen"] = [x | ({"reference": others[x["mask"]]} if others.get(x["mask"]) else {}) | ({"exchanged": EXCHANGED} if x["mask"] in copies.other else {}) for x in extra["unseen"]]
                if subj.s:
                    extra["left_group"] = len(subj.s.strays()) if not subj.s.dead else len(subj.s.left)
                if w["fetch"]:
                    extra["fetch"] = round(min(w["fetch"]), 6)
                status, note = ("ok", "") if "fail" not in w else w["fail"]
                if status == "ok" and len(w["inner"]) < a.rounds:
                    status, note = "error", f"{len(w['inner'])} of {a.rounds} samples"
                record(subj, status, samples=[round(x, 9) for x in w["inner"]], outer=[round(x, 9) for x in w["outer"]],
                       cpu=[round(x, 6) for x in w["cpu"]], foreign=[None if x is None else round(x, 6) for x in w["foreign"]],
                       order=w["order"], alone={"others": len(parts) - 1, "awake": w["awake"]}, faults=w["faults"], machine_mb=[x and round(x) for x in w.get("left", (None, None))], threads=w["threads"], repeats=w["reps"],
                       batched=w["reps"] > 1, warmup=[round(x, 9) for x in w["warm"]], first={"seconds": round(w["warm"][1], 9),
                       "fresh": bool(subj.hello.get("forget")) or subj.s.kernel == "child", "start": subj.start_s.get(mid)}, digest=w["digest"],
                       cpus_allowed=len(allowed) if allowed else None, memory=mem, settle=round(w.get("settle", 0.0), 3),
                       memory_mb=mem.get("above_preload_mb") if mem else None, note=note[-300:] if note else "",
                       answers_checked=w["answers"], other_digests=w["others"],
                       **({"collect": round(statistics.median(w["collect"]), 6)} if w["collect"] else {}),
                       **({"ready": round(w["ready"], 6)} if w["ready"] is not None else {}), **extra)
            if copies:
                copies.drop()
            line = "  ".join(f"{s.name}={statistics.median(warm[s.name]['inner']):.3g}" for s in parts
                             if s.name in warm and warm[s.name]["inner"])
            if line:
                print(f"  {gname:9} {mid:12} {line}", flush=True)
        for subj in subjects:
            subj.stop()
    print(f"done in {time.perf_counter() - t_job:.0f} s" + (f"; {refused} graphs refused" if refused else ""), flush=True)
    return EXIT_REFUSED if refused else 0


if __name__ == "__main__":
    sys.exit(main())
