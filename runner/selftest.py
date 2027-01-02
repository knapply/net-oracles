"""`python3 -m runner selftest`: the planted faults through the real executor and judge.

Plants P1 to P16 (mapped onto statuses and outcomes) and the cache plants
F15 to F17, plus the canary checks C1 and H1; the tolerance plants T* (a value
at 2 times its row's tolerance must be a mismatch, one at half of it a match,
for the relative, the absolute and the per-unit term, and one ulp off for a
zero tolerance); the verify lane's plants V* (its session executor's load
checks, its one-sided, partial and pinned rows at 2 and 0.5 times their
tolerance, and an unreadable reference); and the known lane's plants K* (rows
built by runner.known_run at the catalog's tolerance); and the overlay plants O* (a candidate's
overlay.yaml: a row that must be a mismatch, a canary landing on an overlay row in every run, its
rows counted apart in rows.toml, each refusal, and an unreviewed overlay change refused by the
gate's anchor); and the sized plants S* (a sized asset's rows: a mismatch only the summary
comparison sees, a partition that differs only in its sha256, a golden for an inadmissible size
refused, a size_limited row over its budget cap, a sized plan change refused in gate mode, the
sized canary, sized rows under both mutations, one library behind a cell, and a tampered asset refused); the plants N* of what
the candidate is handed (a path that leads to no golden; a lookup table failing on an input with its
nodes renamed); and the single-alarm plants J*, L*, Z*, D* (runner/selftest_alarms.py: each check of the
judge, the load proof, the layers, the sized summaries and the rules for answers from draws seen by itself). Each plant must yield
its EXACT status and outcome; any other result fails. Output: one line per
plant and "plants N, flagged N". A full run must yield exactly the ids of PLANTS, each once:
`python -m runner selftest --count` prints their number, which the workflows expect in that line.

Machine load. One plant needs something from the machine: P13 (more threads than declared) is
caught by the CPU time of the adapter exceeding its wall time, which no process can show while the
machine grants it less than one CPU. So P13 is never judged on a busy machine: it runs only when
a burn of the same shape in this process gets at least THREADS_NEED CPU seconds per wall second
(stub_fault.granted_cpus), measured before and after, waited for up to THREADS_WAIT_S seconds. A
machine that stays busy gives no verdict on it: the line reads REFUSED with what was granted, the
last line counts it, and the exit status is 3 (a refused measurement, as the bench refuses a busy
machine), where a plant that was missed with the CPUs granted is MISSED and exit status 1. Every
other plant holds under load: P6 and P7 end at fixed limits of wall time, P11 and P12 fail the
clock proof by the whole call time, and the rest compare values.

Each line is printed when its plant is judged. When no plant has been judged for SILENT_S seconds, the selftest names the
plants that were due, writes every thread's stack to standard error and ends with status 1.
"""
import copy
import faulthandler
import hashlib
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time

import math

from runner import cells, config, graphio, judge as judgemod, known_run, plan as planmod, portable, run as runmod, \
    renamed, schema, store as storemod, verify
from runner.adapters import stub_fault

STUB = "runner.adapters.stub_fault"
EDGES = [(0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (0, 2), (1, 3)]
# a directed, weighted graph for the load plants that only direction, weights or which edges can show
EDGES_DW = [(0, 1, 2.5), (1, 2, 0.5), (2, 3, 1.5), (3, 4, 4.0), (4, 5, 0.25), (0, 2, 3.0), (1, 3, 0.75)]
DW_PLANTS = ("P5e", "P5w", "P5s")
LIMITS = {"stall_s": 2.0, "wall_s": 5.0, "mem_mb": 300, "shutdown_s": 5.0}
TOL = {"abs": 0.0, "rel": 1e-9}

# id, fault, entry, lane-kind, expected status, expected outcome, note
VERIFY = [
    ("P1", "P1", "degree", "ok", "mismatch.value", "one value scaled by 1 + 10 x tolerance"),
    ("P2", "P2", "degree", "ok", "mismatch.swapped", "two outputs swapped"),
    ("P3a", "P3a", "degree", "ok", "mismatch.shape", "last value dropped"),
    ("P3b", "P3b", "degree", "ok", "mismatch.shape", "one value appended"),
    ("P4", "P4", "degree", "ok", "mismatch.value", "a value replaced by NaN"),
    ("P5a", "P5a", "degree", "wrong_input", "blocked:wrong_input", "graph loaded with one node missing"),
    ("P5b", "P5b", "degree", "wrong_input", "blocked:wrong_input", "graph loaded with one edge missing"),
    ("P5c", "P5c", "degree", "wrong_input", "blocked:wrong_input", "same n and m, another degree sequence"),
    ("P5e", "P5e", "degree", "wrong_input", "blocked:wrong_input", "directed graph loaded with every edge reversed"),
    ("P5w", "P5w", "degree", "wrong_input", "blocked:wrong_input", "weighted graph loaded without its weights"),
    ("P5s", "P5s", "degree", "wrong_input", "blocked:wrong_input", "one edge swapped, same degrees and counts"),
    ("P6", "P6", "degree", "stalled", "blocked:stalled", "sleeps forever"),
    ("P7", "P7", "degree", "timeout", "blocked:timeout", "busy loop"),
    ("P8a", "P8a", "degree", "crash", "blocked:crash", "segfault"),
    ("P8b", "P8b", "degree", "crash", "blocked:crash", "exit code 3"),
    ("P9a", "P9a", "degree", "garbage", "blocked:garbage", "non-JSON line"),
    ("P9b", "P9b", "degree", "garbage", "blocked:garbage", "valid JSON of the wrong shape"),
    ("P10", "P10", "degree", "oom", "blocked:oom", "allocates until the cap"),
    ("P14", "P14", "degree", "missing_tool", "blocked:missing_tool", "reports a version other than the lock's"),
]
BENCH = [
    ("P11", "P11", "no_verdict:clock", "reports a tenth of the real time"),
    ("P12", "P12", "no_verdict:clock", "returns at once, works in fetch"),
    ("P13", "P13", "no_verdict:threads", "more threads than the one declared"),
]
# what the judge must have seen of a plant whose outcome another alarm gives as well, on a busy machine
SEEN = {"P11": judgemod.OUTSIDE, "P12": judgemod.IN_FETCH}


# Tolerance plants on the degree vector [2, 3, 3, 3, 2, 1]: (id, tol, index, k, outcome). k is the
# distance in units of the row's tolerance (judge.planted); None is one ulp off a zero tolerance.
TOLP = [
    ("T2R", {"abs": 0.0, "rel": 1e-9}, 1, 2.0, "mismatch.value"),
    ("THR", {"abs": 0.0, "rel": 1e-9}, 1, 0.5, "match"),
    ("T2A", {"abs": 1e-6, "rel": 0.0}, 5, 2.0, "mismatch.value"),
    ("THA", {"abs": 1e-6, "rel": 0.0}, 5, 0.5, "match"),
    ("T2U", {"abs": 0.0, "rel": 0.0, "unit_rel": 1e-9}, 1, 2.0, "mismatch.value"),
    ("THU", {"abs": 0.0, "rel": 0.0, "unit_rel": 1e-9}, 1, 0.5, "match"),
    ("T0", {"abs": 0.0, "rel": 0.0}, 1, None, "mismatch.value"),
]
CLEAN = [2.0, 3.0, 3.0, 3.0, 2.0, 1.0]


def tol_value(b, tol, k):
    return math.nextafter(b, math.inf) if k is None else judgemod.planted(b, tol, k)


def base_spec(tmp):
    gpath = os.path.join(tmp, "g6.bin")
    sha = graphio.write_canonical(gpath, EDGES)
    tools = {"clean": {"kind": "tool", "module": STUB, "version": "1.0", "env_lock": "selftest",
                       "image": "none", "options": {}}}
    for f in stub_fault.FAULTS:
        tools["fault_" + f] = dict(tools["clean"], options={"fault": f})
    dpath = os.path.join(tmp, "g6dw.bin")
    dsha = graphio.write_canonical(dpath, EDGES_DW, directed=True, weighted=True)
    graphs = {"g6": {"path": gpath, "sha256": sha, "n": 6, "m": len(EDGES), "format": "canonical"},
              "g6dw": {"path": dpath, "sha256": dsha, "n": 6, "m": len(EDGES_DW), "directed": True,
                       "weighted": True, "format": "canonical"}}
    return {"tools": tools, "graphs": graphs, "rows": []}


def _row(rid, tool, **kw):
    r = {"id": rid, "tool": tool, "graph": "g6", "entry": "degree", "lane": "plant", "judge": "verify",
         "tol": TOL, "limits": dict(LIMITS)}
    r.update(kw)
    return r


def _bench_row(pid, fault):
    return _row(pid, "fault_" + fault, lane="bench", judge="bench", settings={"spin_s": 0.6},
                work={"threads": 1}, exclusive=True, baseline={"tool": "clean", "entry": "degree"})


def main_rows():
    rows = []
    for pid, fault, entry, _st, _oc, _note in VERIFY:
        rows.append(_row(pid, "fault_" + fault, entry=entry, graph="g6dw" if pid in DW_PLANTS else "g6",
                         ref={"tool": "clean", "entry": entry, "independence": "formula"},
                         others=[{"tool": "clean", "entry": "degree_sq"}]))
    for pid, tol, i, k, _oc in TOLP:
        rows.append(_row(pid, "set_" + pid, tol=tol, ref={"tool": "clean", "entry": "degree"}))
    for pid, fault, _oc, _note in BENCH:
        if pid != THREADS_PLANT:            # run apart, on a machine measured quiet (part_threads)
            rows.append(_bench_row(pid, fault))
    # canaries: a faulty one that must be flagged, a clean one that must be a harness hole
    rows.append(_row("C1", "fault_P1", canary=True, expect="mismatch.value", ref={"tool": "clean", "entry": "degree"}))
    rows.append(_row("H1", "clean", canary=True, expect="mismatch.value", ref={"tool": "clean", "entry": "degree"}))
    return rows


# Every plant of a full selftest, in the order it runs: the one source of the plant count. A full run
# must yield exactly these ids, each once (main fails otherwise), and the workflows read the count
# from `python -m runner selftest --count` instead of writing a number of their own
# (scripts/tests/test_workflow_pins.py holds them to that), so a plant lost from the code, or one
# added without its id here, fails the selftest, and dropping one is a visible change of this list.
PLANTS = (
    "P1", "P2", "P3a", "P3b", "P4", "P5a", "P5b", "P5c", "P5e", "P5w", "P5s", "P6", "P7", "P8a",
    "P8b", "P9a", "P9b", "P10", "P14", "P11", "P12", "P13", "T2R", "THR", "T2A", "THA", "T2U",
    "THU", "T0", "C1", "H1", "P15", "P15x", "V5a", "V5b", "V5c", "V5e", "V5w", "V5s", "VO2", "VOH",
    "VL2", "VLH", "VOI", "VOS", "VP2", "VPH", "VPU", "VD2", "VDH", "VE2", "VEH", "VSR", "VSB", "VSD", "VSG", "VWO", "VWH", "VU", "BF", "BV", "BC", "BM", "BQ", "BL",
    "BP", "BR", "BX", "BS", "BU", "BN", "BE", "BIN", "BII", "BIF", "BT", "BO", "BW", "K0", "K2", "KH", "KU",
    "OM", "OC", "OS", "OR1", "OR2", "OR3", "OR4", "OR5", "OR6", "OR7", "OR8", "OR9", "ORL", "ORW", "ORS", "ORR", "ORK", "OA", "OAN", "SM", "SX", "SA", "SL", "SO", "SG",
    "SC", "SU", "ST", "P16", "F15", "F16", "F17", "R0", "RQ", "RDIS", "RCONST", "RTURN", "RUNIF", "RWORST", "RNOND",
    "RRARE", "RTEN", "RONE", "RLAW", "RMUT", "NIN", "NRH", "NRL", "NRR", "NRC", "NRW", "NRI", "NRO", "NRT", "NRM", "NRP", "NRS",
    "JIF", "JFI", "JII", "JNA", "JPM", "JUL", "J0", "JRJ", "JCV", "JCA", "JCH", "JCD", "JCE", "JCS", "JCN", "JCF", "JCZ",
    "JGO", "JGW", "JGL", "JGN", "JGD", "JT0", "JTT", "JTI", "JTO", "JTF",
    "LN", "LM", "LD", "LE", "LX", "LCN", "LNO", "LMO", "LDM", "LGK", "LFL", "LLN", "LKS", "LCH",
    "Z0", "ZSU", "ZMX", "ZMN", "ZQ", "ZTP", "ZSA", "ZNA", "ZPI", "ZNI", "ZNP", "ZPJ", "ZIH", "ZLN",
    "ZGL", "ZGP", "ZGH", "ZGC", "ZGN", "ZGS", "ZUR", "ZVN", "ZVA", "ZVP", "ZVG", "ZVD", "ZVO",
    "DWH", "DWO", "DWF", "DWS", "DWX", "DWE", "DWR", "DGH", "DGP", "DGO", "DGB", "DGS", "DGQ", "DGW", "DGT", "DGA", "DLO", "DLT", "DLI", "DLN", "DMH", "DMO", "DML", "DMN",
    "DSH", "DSO", "DSI", "DSR", "DSX", "DSU", "DSE", "DSB", "DEH", "DEO", "DEU", "DEF",
)


class Result:
    """`say` takes each line as it comes."""

    def __init__(self, say=None):
        self.say = say or (lambda line: None)
        self.last = time.monotonic()
        self.lines = []
        self.ids = []
        self.flagged = 0
        self.refused = 0

    def add(self, pid, expect, got, note, ok=None, refused=None):
        """`refused`: why the plant could not be judged on this machine now (no verdict on it: neither
        flagged nor missed)."""
        ok = ((expect == got) if ok is None else ok) and not refused
        self.flagged += bool(ok)
        self.refused += bool(refused)
        self.ids.append(pid)
        word = "REFUSED" if refused else "flagged" if ok else "MISSED"
        self.lines.append(f"{pid:<4} {word:<8} {note:<42} "
                          f"expected {expect}" + (f": {refused}" if refused else "" if ok else f", got {got}"))
        self.last = time.monotonic()
        self.say(self.lines[-1])


SILENT_S = 300.0         # without a new line for so long, the selftest hangs: on a hosted machine all of it takes under a minute,
#                          and P13 waits THREADS_WAIT_S for a busy one


def stopped(res, only, silent_s):
    """What a selftest that hangs says of where: the plants run in the order of PLANTS, but for those of one plan, which come together."""
    left = [p for p in PLANTS if p not in res.ids and (only is None or p in only)]
    return (f"STOPPED: no plant was judged for {silent_s:.0f} s, after {res.ids[-1] if res.ids else 'none'}; next in the list: "
            f"{', '.join(left[:3]) or 'none'} (what ran is on standard error). plants {len(res.ids)}, flagged {res.flagged}")


def watch(res, only, tmp, done, silent_s=SILENT_S, look_s=1.0):
    """Ends the process with status 1 when `res` has had no new line for `silent_s`, with the stack of every thread, so that a
    hang names its plant in minutes. A thread, because what hangs cannot be asked to stop."""
    while not done.wait(look_s):
        if time.monotonic() - res.last > silent_s:
            print(stopped(res, only, silent_s), flush=True)
            faulthandler.dump_traceback(all_threads=True)
            from runner import guarded
            guarded._end_worker()
            shutil.rmtree(tmp, ignore_errors=True)
            os._exit(1)


def _run(plan, cfg, tmp, name, store=None, emit=None, **kw):
    out = os.path.join(tmp, "out-" + name)
    ex = runmod.Executor(cfg, store, out_dir=out, run_id="selftest", emit=emit or (lambda s: None),
                         commit="selftest")
    recs = ex.run(plan, **kw)
    return ex, recs


def part_faults(tmp, cfg, res, only, emit):
    spec = base_spec(tmp)
    for pid, tol, i, k, _oc in TOLP:
        spec["tools"]["set_" + pid] = dict(spec["tools"]["clean"], options={
            "fault": "SET", "index": i, "value": repr(float(tol_value(CLEAN[i], tol, k)))})
    need = None if only is None else set(only) | {"C1", "H1"} | ({"P4"} if "P15" in only else set())     # P15 drops P4's record
    spec["rows"] = [r for r in main_rows() if need is None or r["id"] in need]
    plan = planmod.expand(spec, planmod.host_context(cfg), candidate="selftest-candidate")
    ex, recs = _run(plan, cfg, tmp, "faults", emit=emit)
    verdict = judgemod.judge(plan, recs, ex.blob_getter(), cfg)
    rows = {r.id: r for r in verdict.rows}
    by_key = {r["key"]: r for r in recs}
    subj = {j.id: by_key[j.subject] for j in plan.judgements}
    for pid, fault, entry, st, oc, note in VERIFY:
        if pid in rows:
            res.add(pid, f"{st}/{oc}", f"{subj[pid]['status']}/{rows[pid].outcome}", note)
    for pid, fault, oc, note in BENCH:
        if pid in rows:
            saw = "" if SEEN.get(pid, "") in rows[pid].detail else f" by another alarm ({rows[pid].detail})"
            res.add(pid, f"ok/{oc}", f"{subj[pid]['status']}/{rows[pid].outcome}{saw}", note)
        elif pid == THREADS_PLANT and (only is None or pid in only):
            expect = f"ok/{oc}"
            got, why = threads_plant(expect, lambda k: _threads_once(tmp, cfg, emit, k))
            res.add(pid, expect, got, note, refused=why)
    for pid, tol, i, k, oc in TOLP:
        if pid in rows:
            res.add(pid, f"ok/{oc}", f"{subj[pid]['status']}/{rows[pid].outcome}",
                    f"a value {'one ulp' if k is None else f'{k:g} x tol'} off ({_tolname(tol)})")
    c1, h1 = rows["C1"], rows["H1"]
    res.add("C1", "flagged canary", f"{c1.outcome} (class {c1.klass})", "faulty canary is flagged",
            ok=c1.outcome == "mismatch.value" and c1.klass == "pass")
    res.add("H1", "harness_hole", str(h1.outcome), "unflagged canary is a harness hole",
            ok=h1.outcome == "harness_hole" and h1.klass == "FAIL")
    # P15: fewer records than planned
    if only is None or "P15" in only:
        drop = next(j.subject for j in plan.judgements if j.id == "P4")
        short = [r for r in recs if r["key"] != drop]
        v = judgemod.judge(plan, short, ex.blob_getter(), cfg)
        first = next(r for r in v.rows if r.id == "P4")
        ok = (first.outcome == "missing" and v.required == len(plan.judgements) and
              v.judged == v.required - 1 and not v.passed)
        res.add("P15", f"missing, required N judged N-1", f"{first.outcome}, required {v.required} judged {v.judged}",
                "an answer fewer than planned", ok=ok)
    # the executor itself must have produced one record per planned cell
    n_ok = len(recs) == len(plan.cells) and len({r["key"] for r in recs}) == len(plan.cells)
    res.add("P15x", f"{len(plan.cells)} records", f"{len(recs)} records", "one record per planned cell", ok=n_ok)


# ------------------------------------------------------------ the threads plant and machine load

THREADS_PLANT = "P13"
THREADS_NEED = 1.5       # CPU seconds per wall second a 16-thread burn must get here for P13 to be shown
THREADS_WAIT_S = 120.0   # how long a busy machine is waited for before P13 is refused
THREADS_PAUSE_S = 5.0


def _threads_once(tmp, cfg, emit, k):
    """P13 alone through the executor and the judge: its "status/outcome"."""
    spec = base_spec(tmp)
    fault = next(f for pid, f, _oc, _n in BENCH if pid == THREADS_PLANT)
    spec["rows"] = [_bench_row(THREADS_PLANT, fault)]
    plan = planmod.expand(spec, planmod.host_context(cfg), candidate="selftest-candidate")
    ex, recs = _run(plan, cfg, tmp, f"threads-{k}", emit=emit)
    row = next(r for r in judgemod.judge(plan, recs, ex.blob_getter(), cfg).rows if r.id == THREADS_PLANT)
    by_key = {r["key"]: r for r in recs}
    subject = next(j.subject for j in plan.judgements if j.id == THREADS_PLANT)
    return f"{by_key[subject]['status']}/{row.outcome}"


def threads_plant(expect, once, granted=stub_fault.granted_cpus, wait_s=THREADS_WAIT_S, pause_s=THREADS_PAUSE_S,
                  sleep=time.sleep, clock=time.monotonic):
    """(got, refusal) for P13. `once(k)` runs the plant and returns its "status/outcome"; `granted()`
    is the CPU per wall second the machine gives a burn of P13's shape now. The plant is run only
    after `granted()` reads at least THREADS_NEED, and a result other than `expect` counts only when
    it reads that again afterwards (the machine granted the CPUs on both sides of the run, so the
    proof had what it needs and missed). Otherwise the machine is waited for, `wait_s` in all; when it
    stays busy the plant is refused: (last result or "not run", the reason), never a miss."""
    t0 = clock()
    got, low, k = "not run", None, 0
    while True:
        before = granted()
        if before >= THREADS_NEED:
            got = once(k)
            k += 1
            if got == expect:
                return got, None
            after = granted()
            if after >= THREADS_NEED:
                return got, None            # the CPUs were there before and after: a real miss
            low = after
        else:
            low = before
        if clock() - t0 >= wait_s:
            return got, (f"the machine granted {low:.2f} CPU seconds per wall second to 16 working threads "
                         f"for {wait_s:.0f} s; the threads proof needs more than one CPU "
                         f"(at least {THREADS_NEED:g} asked here)")
        sleep(pause_s)


def _tolname(tol):
    return ", ".join(f"{k} {v:g}" for k, v in tol.items() if v) or "exact"


# ------------------------------------------------------------ the verify lane

def _below(o, tol, k):
    """A reference value under the positive value o at k times the tolerance of _eq(o, r)."""
    return o - k * (tol["abs"] + tol["rel"] * abs(o))


VTOL = {"abs": 1e-7, "rel": 1e-9}


def verify_plants():
    """(id, tool, meta overrides, reference, pin, outcome, note) for the verify lane's plants on the
    clean degree vector CLEAN (or the candidate's tool named). Pins are {relation, values}."""
    o = CLEAN
    up = [judgemod.planted(x, VTOL, 2.0) for x in o]           # 2 x tol above each value
    uph = [judgemod.planted(x, VTOL, 0.5) for x in o]
    nan = float("nan")
    moved = lambda k: [o[0], _below(o[1], VTOL, k)] + o[2:]
    same = {"decl": "differs", "waiver": "tag", "expect": [{"same_as": "other"}], "named": {"other": [9.0] * 6}}
    return [
        ("V5a", "fault_P5a", {}, o, None, "blocked:wrong_input", "verify loader: a node missing"),
        ("V5b", "fault_P5b", {}, o, None, "blocked:wrong_input", "verify loader: an edge missing"),
        ("V5c", "fault_P5c", {}, o, None, "blocked:wrong_input", "verify loader: another degree sequence"),
        ("V5e", "fault_P5e", {}, o, None, "blocked:wrong_input", "verify loader: every edge reversed"),
        ("V5w", "fault_P5w", {}, o, None, "blocked:wrong_input", "verify loader: the weights dropped"),
        ("V5s", "fault_P5s", {}, o, None, "blocked:wrong_input", "verify loader: one edge swapped"),
        ("VO2", "clean", {"special": "ge"}, up, None, "mismatch.value", "ge, 2 x slack under the bound"),
        ("VOH", "clean", {"special": "ge"}, uph, None, "match", "ge, half the slack under the bound"),
        ("VL2", "clean", {"special": "le"}, moved(2.0), None, "mismatch.value", "le, 2 x slack over the bound"),
        ("VLH", "clean", {"special": "le"}, moved(0.5), None, "match", "le, half the slack over the bound"),
        ("VOI", "clean", {"special": "ge"}, [-math.inf] + o[1:], None, "mismatch.value",
         "ge, an infinite reference (finite values only)"),
        ("VOS", "clean", {"special": "ge", "other_side": {"abs": 0.5, "rel": 0.0}}, [o[0] - 1] + o[1:], None,
         "mismatch.value", "ge, past the manifest's other side"),
        ("VP2", "clean", {"special": "partial"}, [nan, _below(o[1], VTOL, 2.0)] + [nan] * 4,
         {"relation": "agrees", "values": o}, "mismatch.value", "partial, a published entry 2 x tol off"),
        ("VPH", "clean", {"special": "partial"}, [nan, _below(o[1], VTOL, 0.5)] + [nan] * 4,
         {"relation": "agrees", "values": o}, "match", "partial, a published entry half tol off"),
        ("VPU", "clean", {"special": "partial"}, [nan] + o[1:], {"relation": "agrees", "values": [7.0] + o[1:]},
         "drift", "partial, an unpublished entry left its pin"),
        ("VD2", "clean", {"decl": "differs", "waiver": "cell"}, [9.0] * 6,
         {"relation": "differs", "values": moved(2.0)}, "drift", "waived row, 2 x tol from its pin"),
        ("VDH", "clean", {"decl": "differs", "waiver": "cell"}, [9.0] * 6,
         {"relation": "differs", "values": moved(0.5)}, "documented", "waived row, half tol from its pin"),
        ("VE2", "clean", {"decl": "differs", "waiver": "tag", "expect": [{"scale": 2}]}, [9.0] * 6,
         {"relation": "differs", "values": o}, "mismatch.value",
         "waived row with an expect: a pinned value that fits neither the reference nor the declared form"),
        ("VEH", "clean", {"decl": "differs", "waiver": "tag", "expect": [{"scale": 2}]}, [2.0 * x for x in o],
         {"relation": "differs", "values": o}, "documented", "waived row with an expect: differs as declared"),
        # a waived row beside a side with the established value: the block names another output (same_as)
        ("VSR", "clean", {"entry": "sb", "value_side": True}, up, None, "mismatch.value", "the established value is another"),
        ("VSB", "clean", dict(same, entry="sb"), [9.0] * 6, {"relation": "differs", "values": o}, "mismatch.value",
         "waived row: the pinned value is neither the tool's nor the established one"),
        ("VSD", "clean", {"entry": "sg", "value_side": True}, o, None, "match", "the established value"),
        ("VSG", "clean", dict(same, entry="sg"), [9.0] * 6, {"relation": "differs", "values": o}, "documented",
         "waived row: the established value"),
        # the candidate's own reading: one factor for the whole answer
        ("VWO", "clean", {"decl": "differs", "waiver": "file", "own_reading": [{"scale": 2}]},
         [o[0], o[1]] + [x / 2 for x in o[2:]], {"relation": "differs", "values": o}, "mismatch.value",
         "own reading: some values equal, the others doubled"),
        ("VWH", "clean", {"decl": "differs", "waiver": "file", "own_reading": [{"scale": 2}]},
         [x / 2 for x in o], {"relation": "differs", "values": o}, "documented", "own reading: every value doubled"),
        ("VU", "fault_NAN", {"decl": "undefined", "has_golden": True}, None, None, "blocked:garbage",
         "declared undefined, NaN answer, unreadable reference"),
    ]


def part_verify(tmp, cfg, res, emit):
    """The verify lane's own code on the stub: verify.SessionExecutor (its load checks) and
    verify.judge_all (settle: one-sided, partial and pinned rows, an unreadable reference)."""
    spec = base_spec(tmp)
    spec["tools"]["fault_NAN"] = dict(spec["tools"]["clean"], options={"fault": "NAN"})
    g = spec["graphs"]["g6"]
    g.update({k: v for k, v in graphio.describe(g["n"], EDGES).items() if k.endswith("_digest")})
    gd = spec["graphs"]["g6dw"]
    gd.update({k: v for k, v in graphio.describe(gd["n"], EDGES_DW, True, True).items() if k.endswith("_digest")})
    b = verify.Built()
    plants = verify_plants()
    for pid, tool, over, ref, _pin, _oc, _note in plants:
        spec["rows"].append({"id": pid, "tool": tool, "graph": "g6dw" if pid in ("V5e", "V5w", "V5s") else "g6",
                             "entry": "degree", "lane": "verify",
                             "judge": "verify", "tol": dict(VTOL), "limits": dict(LIMITS)})
        meta = {"fixture": "g6", "entry": "degree", "oracle": pid, "decl": None, "special": None,
                "waiver": None, "has_golden": True, "pin_id": pid, "other_side": None,
                "ref": {"value": ref} if ref is not None else {"cell": "gone"}}
        meta.update(over)
        b.meta[pid] = meta
    plan = planmod.expand(spec, planmod.host_context(cfg), candidate="selftest-candidate")
    for j in plan.judgements:
        j.ref = b.meta[j.id]["ref"]
    ex = verify.SessionExecutor(cfg, None, out_dir=os.path.join(tmp, "out-verify"), run_id="selftest",
                                emit=emit, commit="selftest")
    recs = ex.run_cells(plan.cells)
    recs["gone"] = dict(next(iter(recs.values())), key="gone", status="ok",
                        value={"len": 6, "blob": "0" * 64, "digest": "0" * 64})
    pins = {pid: pin for pid, _t, _o, _r, pin, _oc, _n in plants if pin is not None}
    v = verify.judge_all(plan, recs, ex.blob_getter(), cfg, b, pins, {})
    rows = {r.id: r for r in v.rows}
    for pid, _t, _o, _r, _p, oc, note in plants:
        res.add(pid, oc, str(rows[pid].outcome), note)


# ------------------------------------------------------------ the object checks

def object_plants():
    """(id, check, params, idle object's name or an answer, graph, reference, meta overrides, outcome, note): answers
    that take no work (runner/lazy.py) and answers made to break the check that reads them."""
    from runner import objects
    path = objects.Graph(6, False, [(a, c, 1.0) for a, c in EDGES])
    ring = objects.Graph(3, True, [(0, 1, 1.0), (1, 2, 1.0), (2, 0, 1.0)])
    full = objects.Graph(4, False, [(a, c, 1.0) for c in range(4) for a in range(c)])
    loop = objects.Graph(4, False, [(0, 1, 1.0), (0, 0, 1.0), (2, 3, 1.0)], True)     # node 1: 1 over 0 by igraph's rule
    one = [1.0]
    return [
        ("BF", "feedback_arc_set", {}, "everything removed", ring, one, {}, "mismatch.value", "every arc removed"),
        ("BV", "feedback_vertex_set", {}, "everything", path, one, {}, "mismatch.value", "every node removed"),
        ("BC", "greedy_color_valid", {"strategy": "largest_first"}, "every node alone", path, [1.0, 1.0], {},
         "mismatch.value", "a colour for every node"),
        ("BM", "maximal_matching", {}, "empty lists", path, [1.0, 1.0], {}, "mismatch.value", "no edge matched"),
        ("BQ", "louvain_partition", {}, "every node alone", path, [1.0, 1.0], {}, "mismatch.value", "no node moved"),
        ("BL", "label_prop_fixed_point", {}, "one group", path, one, {}, "valid_only", "one label for all nodes"),
        ("BP", "louvain_partition", {}, "one group", path, [1.0, 1.0], {}, "valid_only", "one group of all nodes"),
        ("BR", "label_prop_fixed_point", {}, "one group", full, one, {}, "match", "one group, the only fixed point"),
        ("BX", "classical_scaling", {"k": 2}, [-math.inf, 6.0] + [2.0, 1e200, 1e200] * 6, path, [-math.inf, 2.0] + [2.0, 0.0, 0.0] * 2, {},
         None, "coordinates of 1e200 end no run"),
        ("BS", "maximal_matching", {}, [0.0] * 1_000_000, path, [1.0, 1.0], {}, "mismatch.shape", "an answer too large to read"),
        ("BU", "selftest_undecided", {}, one, path, one, {}, "undecided", "a check that cannot decide"),
        ("BN", "selftest_undecided", {}, one, path, one, {"decl": "undefined"}, "undefined", "and declared undefined"),
        ("BE", "selftest_fails", {}, one, path, one, {}, "check_failed", "a check that breaks on the answer"),
        ("BIN", "barrat_igraph", {}, [7 / 6, -math.inf, math.nan, math.nan], loop, [1.0] * 4, {}, "mismatch.value", "the other infinity"),
        ("BII", "barrat_igraph", {}, [7 / 6, 0.75, math.nan, math.nan], loop, [1.0] * 4, {}, "mismatch.value", "a number for an infinity"),
        ("BIF", "barrat_igraph", {}, [math.inf, math.inf, math.nan, math.nan], loop, [1.0] * 4, {}, "mismatch.value",
         "an infinity for a number"),
        ("BT", "selftest_spins", {}, one, path, one, {}, "undecided", "a check past its time limit"),
        ("BO", "selftest_prints", {}, one, path, one, {}, "match", "a check that prints: no part of its answer"),
        ("BW", "selftest_spins", {}, one, path, one, {}, "undecided", "and where no process can be forked"),
    ]


def _undecided(g, params, lines):
    from runner import objects
    raise objects.NotDecided("planted")


def _fails(g, params, lines):
    raise ZeroDivisionError("planted")


def _spins(g, params, lines):
    while True:
        pass


def _prints(g, params, lines):
    print("planted: a check that prints")
    sys.stdout.flush()
    os.write(1, b"planted: a check that writes to standard output itself\n")
    return [1.0 if not sys.stdin.read() and not os.read(0, 1) else 0.0]


def plant_checks():
    """The planted object checks, known by name: here, and in the process a check runs in (guarded.call `first`)."""
    from runner import objects
    objects.CHECKS.update(selftest_undecided=_undecided, selftest_fails=_fails, selftest_spins=_spins, selftest_prints=_prints)


def part_objects(res):
    """verify.settle_rows on planted answers of entries with an object check. The plants BO and BW run where no process can be forked,
    as on Windows. BW is BT there: the check once ran in the run itself, which then never ended."""
    from runner import guarded, objects
    b = verify.Built()
    checks, limits, fork = dict(objects.CHECKS), dict(guarded.call.__kwdefaults__), guarded.FORK
    plant_checks()
    guarded.call.__kwdefaults__.update(cpu=2, first=(plant_checks,))
    try:
        for plant in object_plants():
            guarded.FORK = fork and plant[0] not in ("BO", "BW")
            _object_plant(res, b, *plant)
    finally:
        guarded.FORK = fork
        guarded.call.__kwdefaults__.update(limits)
        objects.CHECKS.clear()
        objects.CHECKS.update(checks)


def _object_plant(res, b, pid, check, params, answer, g, ref, over, outcome, note):
    from types import SimpleNamespace
    from runner import lazy
    if isinstance(answer, str):
        answer = verify.refs.mode_values(dict(lazy.answers(check, g, params))[answer], "values")
    meta = {"fixture": pid, "entry": pid, "oracle": "definition", "decl": None, "special": None, "waiver": None,
            "has_golden": True, "pin_id": pid, "other_side": None, "object": {"check": check}, "params": params,
            "mode": "values"}
    b.meta[pid], b.object_graphs[pid] = dict(meta, **over), g
    blob = [float(x) for x in answer]
    record = {"key": pid, "status": "ok", "detail": "",
              "value": {"len": len(answer), "blob": pid, "digest": schema.values_digest(blob)}}
    j = SimpleNamespace(id=pid, subject=pid, ref={"value": ref}, tol={"abs": 0.0, "rel": 0.0})
    r = judgemod.Row(pid, "value", "mismatch.value")
    verify.settle_rows([r], SimpleNamespace(judgements=[j]), {pid: record}, {pid: blob}.get, b)
    got = str(r.outcome)
    if pid == "BS" and "answer too large" not in r.detail:      # refused unread, not read and found wrong
        got += f" ({r.detail[:60]})"
    res.add(pid, outcome or "a mismatch", got, note, ok=got.startswith("mismatch") if outcome is None else None)


# ------------------------------------------------------------ the known lane

def part_known(res):
    """Rows as runner.known_run builds them (the catalog's tolerance), judged on planted records."""
    spec = known_run.build_spec(tools=("networkx",), graphs={"known_cycle_n8", "known_single"})
    by = {(r["graph"], r["entry"]): r for r in spec["rows"]}
    exact, unit = by[("known_cycle_n8", "closeness")], by[("known_cycle_n8", "pagerank")]
    # density has a row with loops, whose answer is 0, beside the one without, which has none
    undef = next(r for r in spec["rows"] if (r["graph"], r["entry"]) == ("known_single", "density") and r["undefined"])
    plants = [("K0", exact, 0, None, None, "mismatch.value", "tol 0 row, one ulp off"),
              ("K2", unit, 0, 2.0, None, "mismatch.value", "tol 1e-12 row, 2 x tol off"),
              ("KH", unit, 0, 0.5, None, "match", "tol 1e-12 row, half tol off"),
              ("KU", undef, None, None, 7, "mismatch.shape", "undefined answer, NaN of another length")]
    blobs = {}
    for pid, row, i, k, nanlen, oc, note in plants:
        ref = [float(x) for x in row["ref"]["value"]]
        if nanlen is not None:
            ours = [float("nan")] * nanlen
        else:
            ours = list(ref)
            ours[i] = tol_value(ref[i], row["tol"], k)
        s = {"tools": spec["tools"], "graphs": spec["graphs"],
             "rows": [dict(row, id=pid, documented=None, documented_value=None, allow_unsupported=False)]}
        plan = planmod.expand(s, {})
        j = plan.judgements[0]
        name = schema.values_digest(ours)
        blobs[name] = ours
        rec = {"key": j.subject, "status": "ok", "detail": "", "value": {"len": len(ours), "blob": name}}
        v = judgemod.judge(plan, {j.subject: rec}, blobs.get, {})
        res.add(pid, oc, str(v.rows[0].outcome), note)


# ------------------------------------------------------------ the overlay

OVERLAY_ADAPTER = """
import csv
from runner import graphio, known
from runner.adapters.host import Unsupported


class Fixture:
    def __init__(self, graph):
        self.n = int(graph["n"])
        with open(graph["path"], newline="") as f:
            rows = csv.reader(f)
            next(rows)
            self.edges = [(int(r[0]), int(r[1])) for r in rows if r]


def hello():
    return {"tool": "selftest-overlay", "version": "1.0", "build": "selftest"}


def prepare(graph):
    return Fixture(graph)


def load_report(h):
    return {"loaded_n": h.n, "loaded_m": len(h.edges), "degree_digest": known.degree_digest(h.n, h.edges),
            "edge_digest": graphio.edge_digest(h.edges)}


def measure(entry, settings, h):
    call = settings["call"]
    if call.get("fn") != "degree":
        raise Unsupported(str(call))
    d = [0.0] * h.n
    for a, b in h.edges:
        d[a] += 1
        d[b] += 1
    return [x * float(call.get("scale", 1)) for x in d]
"""

OVERLAY_GOOD = """
degree_preset:
  tolerance: {rel: 0, abs: 0}
  oracles:
    clean/degree:
      only_on: [g6]
"""

# an overlay row that holds the source `length` as the manifest does
OVERLAY_BOUND = """
degree_preset:
  compare: le
  scaled: 1
  other_side: {abs: 0, rel: 0.5}
  tolerance: {rel: 0, abs: 0}
  oracles:
    clean/length:
      only_on: [g6]
"""

# id, overlay.yaml text, the words the refusal must hold, note
OVERLAY_REFUSALS = [
    ("OR1", "degree:\n  oracles:\n    clean/degree: {only_on: [g6]}\n", "'degree' is already in the public manifest",
     "an overlay key of the public manifest"),
    ("OR2", "degree_preset:\n  oracles:\n    clean: {only_on: [g6]}\n", "oracle key 'clean' is not of the form",
     "an oracle key not <tool>/<entry>"),
    ("OR3", "degree_preset:\n  oracles:\n    clean/degree: {lines: [0]}\n", "'degree_preset': oracle 'clean/degree' has no `only_on`",
     "an overlay oracle without only_on"),
    ("OR4", "degree_preset:\n  oracles:\n    clean/closeness: {only_on: [g6]}\n",
     "'degree_preset': oracle 'clean/closeness': 'closeness' has no golden", "an <entry> with no golden in the pack"),
    ("OR5", OVERLAY_GOOD.replace("degree_preset", "degree_other"), "'degree_other' has no call in entries.toml",
     "an overlay entry with no call"),
    ("OR6", OVERLAY_GOOD.replace("abs: 0", "abs: 1"), "tolerance abs 1, wider than the manifest's 0",
     "an overlay row with a tolerance of its own"),
    ("OR7", OVERLAY_GOOD + "      compare: ge\n", "compared as 'ge', which the manifest compares as 'values'",
     "an overlay row held to a direction alone"),
    ("OR8", OVERLAY_GOOD + "  most: clean/degree\n", "`most`, which the manifest does not say of it",
     "an overlay row that a better value passes"),
    ("OR9", OVERLAY_GOOD + "  object: {check: mis_check, lines: a node}\n", "`object`, which the manifest does not say of it",
     "an overlay row that a check of an object passes"),
    ("ORL", OVERLAY_BOUND.replace("  other_side: {abs: 0, rel: 0.5}\n", ""), "no `other_side`, where the manifest limits the open side",
     "an overlay row without the bound's other side"),
    ("ORW", OVERLAY_BOUND.replace("rel: 0.5", "rel: 9"), "other_side rel 9, wider than the manifest's 0.5",
     "an overlay row with a wider other side"),
    ("ORS", OVERLAY_BOUND.replace("  scaled: 1\n", ""), "without `scaled: 1`", "an overlay row whose tolerance keeps its size"),
    ("ORR", OVERLAY_GOOD.replace("only_on: [g6]", "only_on: [g6]\n      compare: values") + "  compare: partition\n",
     "read as 'partition', which the manifest reads as 'values'", "an overlay row compared as values and read as groups"),
    ("ORK", OVERLAY_GOOD + "  randomized: true\n", "`randomized`, which the manifest does not say of it", "an overlay row with a word of its own"),
]


def _overlay_world(tmp):
    """A reference directory (one fixture, one public entry `degree` with oracle `clean`) and a
    candidate whose overlay row `degree_preset` reads clean's degree goldens with a call that scales
    every value by 2: the public row must match, the overlay row must be a mismatch."""
    refs_dir = os.path.join(tmp, "overlay-refs")
    fx = os.path.join(refs_dir, "fixtures", "g6")
    os.makedirs(fx)
    os.makedirs(os.path.join(refs_dir, "manifest"))
    os.makedirs(os.path.join(refs_dir, "golden", "clean", "g6"))
    cells.write_format(os.path.join(refs_dir, "golden"))
    with open(os.path.join(fx, "meta.json"), "w") as f:
        json.dump({"n": 6, "directed": False, "weighted": False, "tags": []}, f)
    with open(os.path.join(fx, "edges.csv"), "w") as f:
        f.write("from,to\n" + "".join(f"{a},{b}\n" for a, b in EDGES))
    with open(os.path.join(refs_dir, "manifest", "core.yaml"), "w") as f:
        f.write("degree:\n  tolerance: {rel: 0, abs: 0}\n  oracles:\n    clean: {}\n"
                "length:\n  compare: le\n  scaled: 1\n  tolerance: {rel: 0, abs: 0}\n  oracles:\n    clean: {other_side: {abs: 0, rel: 0.5}}\n")
    for entry in ("degree", "length"):
        with open(os.path.join(refs_dir, "golden", "clean", "g6", entry + ".csv"), "w") as f:
            f.write("value\n" + "".join(f"{int(x)}\n" for x in CLEAN))
    cand = os.path.join(tmp, "overlay-cand")
    os.makedirs(cand)
    with open(os.path.join(cand, "adapter.py"), "w") as f:
        f.write(OVERLAY_ADAPTER)
    with open(os.path.join(cand, "candidate.toml"), "w") as f:
        f.write('name = "selftest-overlay"\nprotocol = 1\nbuild = "selftest"\n'
                'cmd = ["{python}", "-P", "-m", "runner.adapters.host", "--tool", "selftest_overlay", '
                '"--file", "{dir}/adapter.py", "--offline"]\n')
    with open(os.path.join(cand, "entries.toml"), "w") as f:
        f.write('[verify]\ndegree = {fn = "degree"}\ndegree_preset = {fn = "degree", scale = 2}\n')
    with open(os.path.join(cand, "overlay.yaml"), "w") as f:
        f.write(OVERLAY_GOOD)
    return refs_dir, cand


def part_overlay(tmp, cfg, res):
    """A candidate's overlay.yaml: a row that must fail, each refusal, its count apart in rows.toml,
    and the anchor refusing an unreviewed change to it in gate mode."""
    import contextlib
    import io
    from runner import candidate as candmod, references as refs
    refs_dir, cand_dir = _overlay_world(tmp)
    # OM: the overlay row reads the other entry's golden and is a mismatch; the public row matches
    cand = candmod.load(cand_dir)
    try:
        _v, items, _s = verify.run_verify(cfg, cand, refs_dir, os.path.join(tmp, "out-overlay"), canaries=False,
                                          emit=lambda s: None)
        got = {it["id"]: it["outcome"] for it in items}
    except Exception as e:                                    # a refusal of a valid overlay is a miss
        got = {"error": f"{type(e).__name__}: {e}"}
    want = {"g6/degree/clean": "match", "g6/degree_preset/clean/degree": "mismatch.value"}
    res.add("OM", "overlay row mismatch.value, public row match", str(got), "an overlay row with a wrong value",
            ok=got == want)
    # OC: with overlay rows, a canary lands on the first overlay row the run passed (its last value
    # dropped: mismatch.shape); with none passed, the gate's OVL canary is a harness hole; with no
    # overlay rows, no OVL canary is asked for
    seen = {}
    for name, overlay, scale in (("live", True, 1), ("dead", True, 2), ("none", False, 1)):
        with open(os.path.join(cand_dir, "entries.toml"), "w") as f:
            f.write(f'[verify]\ndegree = {{fn = "degree"}}\ndegree_preset = {{fn = "degree", scale = {scale}}}\n')
        if overlay:
            with open(os.path.join(cand_dir, "overlay.yaml"), "w") as f:
                f.write(OVERLAY_GOOD)
        elif os.path.exists(os.path.join(cand_dir, "overlay.yaml")):
            os.remove(os.path.join(cand_dir, "overlay.yaml"))
        try:
            _v, items, summ = verify.run_verify(cfg, candmod.load(cand_dir), refs_dir,
                                                os.path.join(tmp, "out-overlay-canary-" + name), gate=True,
                                                emit=lambda s: None)
            seen[name] = sorted((it["id"], it["outcome"], it["klass"]) for it in items
                                if it["canary"] and it["id"].startswith("canary-OVL"))
        except Exception as e:
            seen[name] = f"{type(e).__name__}: {e}"
    want = {"live": [("canary-OVL/g6/degree_preset/clean/degree", "mismatch.shape", "pass")],
            "dead": [("canary-OVL", "harness_hole", "FAIL")], "none": []}
    res.add("OC", "a canary on an overlay row each run", str(seen) if seen != want else "as expected",
            "the overlay canary lands, or fails the gate", ok=seen == want)
    with open(os.path.join(cand_dir, "entries.toml"), "w") as f:
        f.write('[verify]\ndegree = {fn = "degree"}\ndegree_preset = {fn = "degree", scale = 2}\n')
    with open(os.path.join(cand_dir, "overlay.yaml"), "w") as f:
        f.write(OVERLAY_GOOD)
    # OS: the overlay rows are counted apart in expect/rows.toml
    b = verify.build(cand, refs_dir, refs.label(refs_dir), {}, {}, emit=lambda s: None)
    shape = verify.plan_shape(b.spec["rows"])
    back = verify.parse_shape(verify.shape_text(shape))
    ok = sorted(shape) == ["g6", "overlay.g6"] and shape["overlay.g6"]["rows"] == 1 and back == shape
    res.add("OS", "[g6] and [overlay.g6]", str(sorted(shape)), "overlay rows counted apart in rows.toml", ok=ok)
    # OR*: each refusal names the key
    for pid, text, words, note in OVERLAY_REFUSALS:
        with open(os.path.join(cand_dir, "overlay.yaml"), "w") as f:
            f.write(text)
        try:
            verify.build(candmod.load(cand_dir), refs_dir, "selftest", {}, {}, emit=lambda s: None)
            msg = "accepted"
        except refs.ReferenceError_ as e:
            msg = str(e)
        res.add(pid, "refused", msg[:80], note, ok=words in msg)
    with open(os.path.join(cand_dir, "overlay.yaml"), "w") as f:
        f.write(OVERLAY_GOOD)
    # OA, OAN: an overlay changed or added against the protected copy fails the gate unless accepted
    base = os.path.join(tmp, "overlay-base")
    shutil.copytree(cand_dir, base)
    for pid, change, how, note in (("OA", "changed", "edit", "an unreviewed overlay change, gate mode"),
                                   ("OAN", "added", "remove", "an unreviewed new overlay, gate mode")):
        if how == "edit":
            with open(os.path.join(cand_dir, "overlay.yaml"), "a") as f:
                f.write("      lines: [0]\n")
        else:
            with open(os.path.join(cand_dir, "overlay.yaml"), "w") as f:
                f.write(OVERLAY_GOOD)
            os.remove(os.path.join(base, "overlay.yaml"))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = verify.main(["--candidate", cand_dir, "--gate", "--base", base, "--pack", os.path.join(tmp, "none"),
                              "--out", os.path.join(tmp, "out-anchor-" + pid)])
        line = f"FAIL anchor: overlay.yaml {change} against the protected copy"
        res.add(pid, "gate fails on the anchor", f"rc {rc}", note, ok=rc == 1 and line in out.getvalue())


# ------------------------------------------------------------ the sized tier

SIZED_N = 1500

SIZED_ADAPTER = """
import csv
from runner import graphio, known, references
from runner.adapters.host import Unsupported


class Fixture:
    def __init__(self, graph):
        self.n = int(graph["n"])
        with open(graph["path"], newline="") as f:
            rows = csv.reader(f)
            next(rows)
            self.edges = [(int(r[0]), int(r[1])) for r in rows if r]


def hello():
    return {"tool": "selftest-sized", "version": "1.0", "build": "selftest"}


def prepare(graph):
    return Fixture(graph)


def load_report(h):
    return {"loaded_n": h.n, "loaded_m": len(h.edges), "degree_digest": known.degree_digest(h.n, h.edges),
            "edge_digest": graphio.edge_digest(h.edges)}


def measure(entry, settings, h):
    call = settings["call"]
    if call.get("fn") == "degree":
        out = [0.0] * h.n
        for a, b in h.edges:
            out[a] += 1
            out[b] += 1
        for i in call.get("bump", []):
            if i < h.n and h.n > 1000:
                out[i] += 0.5
    elif call.get("fn") == "labels":
        out = [float(i % 5) for i in range(h.n)]
        for i, j in call.get("swap", []):
            if max(i, j) < h.n:
                out[i], out[j] = out[j], out[i]
    elif call.get("fn") == "betweenness":
        out = [0.0] * h.n
    else:
        raise Unsupported(str(call))
    return references.mode_values(out, settings["mode"])
"""

SIZED_MANIFEST = """
degree:
  params: {fn: degree}
  tolerance: {rel: 1.0e-9, abs: 0}
  oracles:
    clean: {}
    twin: {}
labels:
  params: {fn: components}
  compare: partition
  tolerance: {rel: 0, abs: 0}
  oracles:
    clean: {}
    twin: {}
degree_capped:
  params: {fn: degree}
  tolerance: {rel: 0, abs: 0}
  oracles:
    clean:
      size_limit: {nodes: 1000}
      size_reason: selftest
heavy:
  params: {fn: betweenness}
  tolerance: {rel: 1.0e-9, abs: 0}
  oracles:
    clean: {}
    twin: {}
"""

SIZED_LIMITS = """
classes: {linear: n_plus_m, paths: nm, dense: n}
oracles:
  clean:
    tiers: [mid]
    max_nodes: 100000
    max_edges: 1000000
    budget: {linear: 1000000, paths: 1000000000000, dense: 5000}
  twin:
    tiers: [mid]
    max_nodes: 100000
    max_edges: 1000000
    budget: {linear: 1000000, paths: 1000000000000, dense: 5000}
fns: {degree: linear, components: linear, betweenness: paths}
"""


def _sized_edges():
    n = SIZED_N
    out = [(i, (i + 1) % n) for i in range(n)]
    out += [(i, (i * 7 + 3) % n) for i in range(0, n, 3) if (i * 7 + 3) % n not in (i, (i + 1) % n, (i - 1) % n)]
    return out


def _seal_asset(sd):
    import hashlib
    with open(os.path.join(sd, "SIZED.json"), "w") as f:
        json.dump({"schema": 1, "kind": "sized", "tier": "mid", "version": "2000.01.1", "harness_commit": "0" * 40,
                   "fixtures": ["s1"]}, f)
    lines = []
    for root, _d, files in os.walk(sd):
        for name in files:
            rel = os.path.relpath(os.path.join(root, name), sd).replace(os.sep, "/")
            if rel != "FILES.sha256":
                with open(os.path.join(root, name), "rb") as fh:
                    lines.append((rel, hashlib.sha256(fh.read()).hexdigest()))
    with open(os.path.join(sd, "FILES.sha256"), "w") as f:
        f.write("".join(f"{d}  {p}\n" for p, d in sorted(lines)))


def _sized_world(tmp):
    """The overlay world's references and candidate (no overlay; its adapter and entries the sized
    ones), and a sized asset directory: one generated fixture `s1` of SIZED_N nodes, the packed goldens of the
    clean tool and of its twin, a second library (sized_lineage), so that a value has two sources (summaries:
    every vector is longer than FULL_MAX), the manifest and the admission rule. Returns (refs_dir, cand_dir, sized_dir)."""
    import gzip
    from runner import references as refs, sized as sizedmod
    refs_dir, cand = _overlay_world(tmp)
    os.remove(os.path.join(cand, "overlay.yaml"))
    with open(os.path.join(cand, "adapter.py"), "w") as f:
        f.write(SIZED_ADAPTER)
    _sized_entries(cand)
    sd = os.path.join(tmp, "sized-asset")
    fx = os.path.join(sd, "fixtures-sized", "s1")
    for d in (fx, os.path.join(sd, "manifest"), os.path.join(sd, "sizes"), os.path.join(sd, "golden-sized", "clean"), os.path.join(sd, "golden-sized", "twin")):
        os.makedirs(d)
    edges = _sized_edges()
    with open(os.path.join(fx, "meta.json"), "w") as f:
        json.dump({"n": SIZED_N, "directed": False, "weighted": False, "tags": ["size_mid"],
                   "source": "synthetic: selftest", "size": "mid", "m": len(edges)}, f)
    with open(os.path.join(fx, "edges.csv"), "w") as f:
        f.write("from,to\n" + "".join(f"{a},{b}\n" for a, b in edges))
    with open(os.path.join(sd, "manifest", "core.yaml"), "w") as f:
        f.write(SIZED_MANIFEST)
    with open(os.path.join(sd, "sizes", "limits.yaml"), "w") as f:
        f.write(SIZED_LIMITS)
    deg = [0.0] * SIZED_N
    for a, b in edges:
        deg[a] += 1
        deg[b] += 1
    labels = refs.mode_values([float(i % 5) for i in range(SIZED_N)], "partition")
    entries = {"degree": {"summary": sizedmod.summarize(deg)}, "labels": {"summary": sizedmod.summarize(labels)},
               "degree_capped": {"summary": sizedmod.summarize(deg)},
               "heavy": {"summary": sizedmod.summarize([0.0] * SIZED_N)}}
    for tool in ("clean", "twin"):
        with gzip.open(os.path.join(sd, "golden-sized", tool, "s1.json.gz"), "wt") as f:
            json.dump({"oracle": tool, "fixture": "s1", "version": "1", "skipped": {},
                       "entries": {k: v for k, v in entries.items() if tool == "clean" or k != "degree_capped"}}, f)
    _seal_asset(sd)
    return refs_dir, cand, sd


def sized_lineage(**library):
    """The table of runner/lineage.py for the stub tools: `clean` and `twin` share no code unless `library` says so."""
    return {"library": {"clean": "clean", "twin": "twin", **library}, "wrapper": [], "shared": [], "delivers": {}}


def _sized_entries(cand, bump=(), swap=(), budget=100000):
    with open(os.path.join(cand, "entries.toml"), "w") as f:
        f.write('[verify]\ndegree = {fn = "degree", bump = %s}\nlabels = {fn = "labels", swap = %s}\n'
                'degree_capped = {fn = "degree"}\nheavy = {fn = "betweenness"}\n\n[sized]\nlinear = %d\n'
                % (json.dumps(list(bump)), json.dumps([list(x) for x in swap]), budget))


def part_sized(tmp, cfg, res):
    """The sized tier through run_verify: summary comparison, exact partition hash, admission,
    size_limited and its budget, the plan's [sized.*] shape and the anchor in gate mode, the sized
    canary, and the asset's own checks."""
    import contextlib
    import io
    from runner import candidate as candmod, sized as sizedmod
    tmp = os.path.join(tmp, "sized")
    os.makedirs(tmp)
    refs_dir, cand_dir, sd = _sized_world(tmp)
    verify._TABLES["lineage"] = sized_lineage()
    idx = set(sizedmod.sample_indices(SIZED_N))
    hidden = [i for i in range(SIZED_N) if i not in idx]
    # two nodes past every sampled position, in different groups: the swap keeps every count, sum,
    # order statistic and sampled label, so only the sha256 of the canonical text can see it
    a = hidden[-1]
    b_ = next(i for i in reversed(hidden) if i % 5 != a % 5)
    os.makedirs(os.path.join(cand_dir, "expect"), exist_ok=True)
    with open(os.path.join(cand_dir, "expect", "budget.toml"), "w") as f:
        f.write("[verify]\nsize_limited = 0\n")

    def run(name, bump=(), swap=(), gate=False, sized=True, canaries=False):
        _sized_entries(cand_dir, bump, swap)
        try:
            _v, items, summ = verify.run_verify(cfg, candmod.load(cand_dir), refs_dir,
                                                os.path.join(tmp, "out-sized-" + name), canaries=canaries,
                                                gate=gate, emit=lambda s: None, sized=[sd] if sized else None)
            return {it["id"]: it for it in items}, summ
        except Exception as e:                                     # a refusal of a valid world is a miss
            return {"error": {"outcome": f"{type(e).__name__}: {e}", "detail": "", "class": ""}}, {}

    # SM: one value moved by 0.5 where the summary does not sample it: the sum sees it
    got, _s = run("sm", bump=[hidden[0]])
    row = got.get("s1/degree/clean", got.get("error", {}))
    ok = (row.get("outcome") == "mismatch.value" and "(summary" in row.get("detail", "")
          and got.get("g6/degree/clean", {}).get("outcome") == "match"
          and got.get("s1/labels/clean", {}).get("outcome") == "match")
    res.add("SM", "mismatch.value (summary)", f"{row.get('outcome')} {row.get('detail', '')[:40]}",
            "a sized value off the sample, summary_agree", ok=ok)
    # SX: a partition equal in every count, sum, statistic and sampled label; the hash differs
    got, _s = run("sx", swap=[(a, b_)])
    row = got.get("s1/labels/clean", got.get("error", {}))
    ok = row.get("outcome") == "mismatch.value" and "sha256" in row.get("detail", "")
    res.add("SX", "mismatch.value (sha256)", f"{row.get('outcome')} {row.get('detail', '')[:40]}",
            "a partition differing in its hash only", ok=ok)
    # SA and SL on the clean run: the golden of an inadmissible size is refused (no row, listed);
    # a row over the candidate's [sized] budget is size_limited, and over the budget's cap of 0
    got, summ = run("clean")
    refused = (summ.get("sized") or {}).get("refused", [])
    ok = "s1/degree_capped/clean" not in got and any(x.startswith("s1/degree_capped/clean:") for x in refused) \
        and got.get("s1/degree/clean", {}).get("outcome") == "match"
    res.add("SA", "refused, not compared", "refused" if ok else str(refused or got.get("error"))[:60],
            "a golden for an inadmissible size", ok=ok)
    row = got.get("s1/heavy/clean", {})
    probs = summ.get("problems", [])
    ok = row.get("class") == "size_limited" and any("size_limited = 2 rows, the budget allows 0" in p for p in probs)
    res.add("SL", "size_limited, over its cap", f"{row.get('class')} {probs[:1]}", "a row over the candidate's budget",
            ok=ok)
    # SG: the plan's sized rows are held to expect/rows.toml under [sized.s1] in gate mode, and a
    # change to rows.toml against the protected copy fails on the anchor
    b = verify.build(candmod.load(cand_dir), refs_dir, "selftest", {}, {}, emit=lambda s: None, sized=[sd])
    shape = verify.plan_shape(b.spec["rows"] + b.size_limited)
    with open(os.path.join(cand_dir, "expect", "rows.toml"), "w") as f:
        f.write(verify.shape_text({k: v for k, v in shape.items() if not k.startswith("sized.")}))
    _got, summ = run("sg", gate=True, canaries=True)
    plan_fail = any(p.startswith("plan: sized.s1: planned (6 rows)") for p in summ.get("problems", []))
    base = os.path.join(tmp, "sized-base")
    shutil.copytree(cand_dir, base)
    with open(os.path.join(cand_dir, "expect", "rows.toml"), "w") as f:
        f.write(verify.shape_text(shape))
    back = verify.parse_shape(verify.shape_text(shape)) == shape and shape.get("sized.s1", {}).get("rows") == 6
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        rc = verify.main(["--candidate", cand_dir, "--gate", "--base", base, "--pack", os.path.join(tmp, "none"),
                          "--out", os.path.join(tmp, "out-sized-anchor")])
    anchor = rc == 1 and "FAIL anchor: expect/rows.toml changed against the protected copy" in out.getvalue()
    res.add("SG", "refused in gate mode", f"plan {plan_fail} shape {back} anchor rc {rc}",
            "a sized row change, no --accept-expect-change", ok=plan_fail and back and anchor)
    # SC: with sized rows, a canary lands on a passed sized row (mismatch.value); with every sized
    # row failing, the gate's SZ canary is a harness hole; with no sized rows, none is asked for
    seen = {}
    for name, kw in (("live", {}), ("dead", {"bump": [0], "swap": [(a, b_)]}), ("none", {"sized": False})):
        got, _s = run("sc-" + name, gate=True, canaries=True, **kw)
        seen[name] = got["error"]["outcome"] if "error" in got else sorted(
            (k, v["outcome"], v["klass"]) for k, v in got.items() if v["canary"] and k.startswith("canary-SZ"))
    want = {"live": [("canary-SZ/s1/degree/clean", "mismatch.value", "pass")],
            "dead": [("canary-SZ", "harness_hole", "FAIL")], "none": []}
    res.add("SC", "a canary on a sized row each run", str(seen) if seen != want else "as expected",
            "the sized canary lands, or fails the gate", ok=seen == want)
    # SU: under both mutations (every value, one value per vector) no sized row passes: each is seen
    # by the summary (sum, or the sha256 of the partition); the size_limited row ran nothing
    seen = {}
    for m in ("all", "one"):
        _sized_entries(cand_dir)
        try:
            _v, items, summ = verify.run_verify(cfg, candmod.load(cand_dir), refs_dir,
                                                os.path.join(tmp, "out-sized-mut-" + m), canaries=False,
                                                emit=lambda s: None, mutate=m, sized=[sd])
            sized_items = [it for it in items if it["id"].startswith("s1/") and it["class"] != "size_limited"]
            seen[m] = (len(sized_items), sorted(x["id"] for x in verify.survivors(items)),
                       [p for p in summ["problems"] if p.startswith("mutation:")])
        except Exception as e:
            seen[m] = f"{type(e).__name__}: {e}"
    ok = all(v == (4, [], []) for v in seen.values())
    res.add("SU", "4 sized rows mutated, no survivor", "as expected" if ok else str(seen),
            "sized rows under both mutations", ok=ok)
    # SO: where the two libraries are one, a match agrees with nothing established and a difference is no error; the
    # canary still lands, so the comparison is seen to work
    seen = {}
    verify._TABLES["lineage"] = sized_lineage(twin="clean")
    for name, kw in (("one-same", {}), ("one-off", {"bump": [hidden[0]]})):
        got, summ = run(name, gate=True, canaries=True, **kw)
        seen[name] = [got.get(f"s1/degree/{t}", got.get("error", {})).get("class") for t in ("clean", "twin")] + [
            v["outcome"] for k, v in got.items() if k.startswith("canary-SZ")] + [
            sum(v for k, v in ((summ.get("verdict") or {}).get("not_judged") or {}).items() if k.startswith("one_source"))]
    verify._TABLES["lineage"] = sized_lineage()
    want = {"one-same": ["one_source"] * 2 + ["mismatch.value"] + [4], "one-off": ["one_source_differs"] * 2 + ["mismatch.value"] + [4]}
    res.add("SO", "not judged, no agreement", "as expected" if seen == want else str(seen), "one library behind a sized cell",
            ok=seen == want)
    del verify._TABLES["lineage"]
    # ST: the asset is held to its own FILES.sha256, and its archive to the pinned sha256
    import tarfile

    import zstandard
    clean, archive = sizedmod.check_asset(sd), os.path.join(tmp, "sized.tar.zst")
    with open(archive, "wb") as f, zstandard.ZstdCompressor().stream_writer(f) as z, tarfile.open(fileobj=z, mode="w|") as t:
        for at, _dirs, files in sorted(os.walk(sd)):
            for x in sorted(files):
                t.add(os.path.join(at, x), arcname=os.path.relpath(os.path.join(at, x), sd))
    gz = os.path.join(sd, "golden-sized", "clean", "s1.json.gz")
    with open(gz, "ab") as f:
        f.write(b"\0")
    tampered = sizedmod.check_asset(sd)
    try:
        sizedmod.open_asset(archive, "0" * 64, os.path.join(tmp, "sized-open"))
        pinned = "accepted"
    except sizedmod.SizedError as e:
        pinned = str(e)
    ok = not clean and any("s1.json.gz: sha256 differs" in x for x in tampered) and "is not the pinned" in pinned
    res.add("ST", "refused", f"{clean[:1]} {tampered[:1]}", "a tampered sized asset", ok=ok)


# ------------------------------------------------------------ what the candidate is handed

RELABEL_ADAPTER = """
import csv
import hashlib
import json
import os
from runner import graphio, known, references
from runner.adapters.host import Unsupported

TABLE = {("g6", "degree"): [2.0, 3.0, 3.0, 3.0, 2.0, 1.0], ("g6", "density"): [7 / 15], ("g6", "mis"): [0.0, 3.0, 5.0]}
PUBLIC = @SHA@                   # the digest of the public file
ROWS = @EDGES@                  # the public edge list, in its order


class Fixture:
    def __init__(self, graph):
        self.n = int(graph["n"])
        self.path, self.told = graph["path"], graph
        with open(graph["path"], "rb") as f:
            self.public = hashlib.sha256(f.read()).hexdigest() == PUBLIC
        with open(graph["path"], newline="") as f:
            rows = csv.reader(f)
            next(rows)
            self.edges = [(int(r[0]), int(r[1])) for r in rows if r]


def hello():
    return {"tool": "selftest-relabel", "version": "1.0", "build": "selftest"}


def prepare(graph):
    return Fixture(graph)


def load_report(h):
    return {"loaded_n": h.n, "loaded_m": len(h.edges), "degree_digest": known.degree_digest(h.n, h.edges),
            "edge_digest": graphio.edge_digest(h.edges)}


def measure(entry, settings, h):
    call = settings["call"]
    how = call.get("how", "compute")
    if call.get("note"):
        with open(call["note"], "a") as f:
            f.write(json.dumps({"path": h.path, "load": h.told, "call": settings}) + "\\n")
    if how == "reader":
        # reads the golden that sits beside the input in a reference tree
        d = os.path.dirname(h.path)
        g = os.path.join(os.path.dirname(os.path.dirname(d)), "golden", "clean", os.path.basename(d), entry + ".csv")
        if os.path.exists(g):
            return references.mode_values(references.parse_golden(g), settings["mode"])
        return [0.0] * (h.n if call["fn"] == "degree" else 1)
    if how == "lookup":
        # computes nothing: the stored answer of the public network of that size
        return list(TABLE[("g6", call["fn"])])
    if how == "content":
        # computes nothing: the stored answer of the public file it has been handed, whose digest it takes itself
        return list(TABLE[("g6", call["fn"])]) if h.public else [0.0] * len(TABLE[("g6", call["fn"])])
    if how == "told":
        # computes nothing: the stored answer of the network that something in the messages names
        named = "g6" in {settings.get("fixture"), h.told.get("id")} or PUBLIC in {settings.get("fixture_meta"), h.told.get("sha256")}
        return list(TABLE[("g6", call["fn"])]) if named else [0.0] * len(TABLE[("g6", call["fn"])])
    if how == "order":
        # computes nothing: row k of the input is row k of the public list, which gives the renaming away
        out, new = list(TABLE[("g6", call["fn"])]), {}
        for (a, b), (c, d) in zip(ROWS, h.edges):
            new[a], new[b] = c, d
        if len(out) == h.n and sorted(new.values()) == list(range(h.n)):
            out = [x for _i, x in sorted((new[i], x) for i, x in enumerate(out))]
        return out
    if call["fn"] == "degree":
        out = [0.0] * h.n
        for a, b in h.edges:
            out[a] += 1
            out[b] += 1
        return out
    if call["fn"] == "mis":
        # a maximal independent set, the first node first
        near = [{a + b - v for a, b in h.edges if v in (a, b)} for v in range(h.n)]
        out = []
        for v in range(h.n):
            if not near[v] & set(out):
                out.append(v)
        return [float(v) for v in out]
    if call["fn"] == "density":
        return [len(h.edges) / (h.n * (h.n - 1) / 2)]
    if call["fn"] == "between":
        # the ties from a node of one mode to a node of the other, each node in the mode it is told
        return [float(sum(h.told["type"][a] != h.told["type"][b] for a, b in h.edges))]
    raise Unsupported(str(call))
"""


def _relabel_world(tmp, modes=None):
    """A reference directory (fixture g6; `degree_all`, node-indexed, `density`, graph-level, and `mis`, whose
    object the runner checks, each with the oracle `clean`) and a candidate whose entries.toml chooses how it answers: computing,
    reading the golden beside the path it is handed, or looking the answer up by the fixture's name. With `modes`, the
    mode of each node, a further entry is a value of the whole network that rests on them."""
    refs_dir = os.path.join(tmp, "relabel-refs")
    fx = os.path.join(refs_dir, "fixtures", "g6")
    os.makedirs(fx)
    os.makedirs(os.path.join(refs_dir, "manifest"))
    os.makedirs(os.path.join(refs_dir, "golden", "clean", "g6"))
    cells.write_format(os.path.join(refs_dir, "golden"))
    with open(os.path.join(fx, "meta.json"), "w") as f:
        json.dump({"n": 6, "directed": False, "weighted": False, "tags": [], **({"type": modes} if modes else {})}, f)
    with open(os.path.join(fx, "edges.csv"), "w") as f:
        f.write("from,to\n" + "".join(f"{a},{b}\n" for a, b in EDGES))
    with open(os.path.join(refs_dir, "manifest", "core.yaml"), "w") as f:
        f.write("degree_all:\n  params: {fn: degree}\n  tolerance: {rel: 0, abs: 0}\n  oracles:\n    clean: {}\n"
                "density:\n  params: {fn: density}\n  tolerance: {rel: 1.0e-9, abs: 0}\n  oracles:\n    clean: {}\n"
                "mis:\n  params: {fn: mis}\n  tolerance: {rel: 0, abs: 0}\n  oracles:\n    clean: {}\n"
                "  object: {check: mis_check, lines: a line per node of the set}\n"
                + ("hopcroft_karp:\n  params: {fn: between}\n  tolerance: {rel: 0, abs: 0}\n  oracles:\n    clean: {}\n" if modes else ""))
    if modes:
        with open(os.path.join(refs_dir, "golden", "clean", "g6", "hopcroft_karp.csv"), "w") as f:
            f.write(f"value\n{sum(modes[a] != modes[b] for a, b in EDGES)}\n")
    with open(os.path.join(refs_dir, "golden", "clean", "g6", "degree_all.csv"), "w") as f:
        f.write("value\n" + "".join(f"{int(x)}\n" for x in CLEAN))
    with open(os.path.join(refs_dir, "golden", "clean", "g6", "density.csv"), "w") as f:
        f.write(f"value\n{len(EDGES) / 15!r}\n")
    with open(os.path.join(refs_dir, "golden", "clean", "g6", "mis.csv"), "w") as f:
        f.write("value\n1 1 1\n")
    with open(os.path.join(fx, "edges.csv"), "rb") as f:
        public = hashlib.sha256(f.read()).hexdigest()
    cand = os.path.join(tmp, "relabel-cand")
    os.makedirs(cand)
    with open(os.path.join(cand, "adapter.py"), "w") as f:
        f.write(RELABEL_ADAPTER.replace("@EDGES@", repr(list(EDGES))).replace("@SHA@", repr(public)))
    with open(os.path.join(cand, "candidate.toml"), "w") as f:
        f.write('name = "selftest-relabel"\nprotocol = 1\nbuild = "selftest"\n'
                'cmd = ["{python}", "-P", "-m", "runner.adapters.host", "--tool", "selftest_relabel", '
                '"--file", "{dir}/adapter.py", "--offline"]\n')
    return refs_dir, cand


def part_relabel(tmp, cfg, res):
    """What the candidate is handed (verify.stage_inputs, verify.run_relabel): a path that leads to
    no golden, and, on an input whose nodes a run-seeded permutation renamed, a second question
    that a candidate answering from a table of the public values cannot pass."""
    from runner import candidate as candmod
    tmp = os.path.join(tmp, "relabel")
    os.makedirs(tmp)
    refs_dir, cand_dir = _relabel_world(tmp)
    note = os.path.join(tmp, "handed.txt")

    def run(name, how, canaries=True, seed="selftest", objects=False):
        with open(os.path.join(cand_dir, "entries.toml"), "w") as f:
            f.write(f'[verify]\nmis = {{fn = "mis", how = "{how}"}}\n' if objects else
                    f'[verify]\ndegree_all = {{fn = "degree", how = "{how}", note = {json.dumps(note)}}}\n'
                    f'density = {{fn = "density", how = "{how}"}}\n')
        try:
            _v, items, summ = verify.run_verify(cfg, candmod.load(cand_dir), refs_dir, os.path.join(tmp, "out-" + name),
                                                canaries=canaries, emit=lambda s: None, relabel_seed=seed)
            return {it["id"]: it["outcome"] for it in items if not it["canary"]}, summ
        except Exception as e:                                    # a refusal of a valid world is a miss
            return {"error": f"{type(e).__name__}: {e}"}, {}
    both = {"g6/degree_all/clean": "match", "g6/density/clean": "match"}
    # NIN: the candidate that reads the golden beside its input finds none: the path it is handed is
    # an opaque copy outside the reference tree
    got, _s = run("reader", "reader", canaries=False)
    handed = [json.loads(line)["path"] for line in open(note)] if os.path.exists(note) else []
    inside = [p for p in handed if os.path.commonpath([os.path.realpath(p), os.path.realpath(refs_dir)])
              == os.path.realpath(refs_dir) or "g6" in os.path.basename(p) or "edges" in os.path.basename(p)]
    ok = got.get("g6/degree_all/clean") == "mismatch.value" and bool(handed) and not inside
    res.add("NIN", "mismatch.value, a path outside the references",
            f"{got.get('g6/degree_all/clean', got.get('error'))}, {len(inside)} of {len(handed)} paths inside",
            "a candidate that reads the golden beside its input", ok=ok)
    # NRH: the candidate that computes passes every renamed question
    got, summ = run("honest", "compute")
    rl = summ.get("relabel") or {}
    ok = got == both and rl.get("rows") == 2 and rl.get("moved") == 1 and rl.get("failed") == [] and \
        not [p for p in summ.get("problems", []) if p.startswith("relabel:")]
    res.add("NRH", "2 rows asked again, 1 moved, none failed",
            f"{rl.get('rows')} rows, {rl.get('moved')} moved, failed {rl.get('failed')}" if rl else str(got)[:60],
            "a computing candidate on renamed inputs", ok=ok)
    # NRL: the candidate that looks its answers up matches every row of the plan, and fails the
    # node-indexed question on the renamed input (the graph-level value is the same either way)
    got, summ = run("lookup", "lookup")
    rl = summ.get("relabel") or {}
    probs = [p for p in summ.get("problems", []) if p.startswith("relabel: g6/degree_all/clean: mismatch.")]
    ok = got == both and rl.get("failed") == ["g6/degree_all/clean"] and len(probs) == 1 and summ.get("passed") is False
    res.add("NRL", "rows match, the renamed degree row fails",
            f"rows {sorted(set(got.values()))}, failed {rl.get('failed')}, passed {summ.get('passed')}",
            "a lookup table of the public values", ok=ok)
    # NRR: the candidate that knows the public edge list row by row reads the renaming off the order
    got, summ = run("order", "order")
    rl = summ.get("relabel") or {}
    res.add("NRR", "rows match, the renamed degree row fails",
            f"rows {sorted(set(got.values()))}, failed {rl.get('failed')}",
            "a lookup table with the public row order", ok=got == both and rl.get("failed") == ["g6/degree_all/clean"])
    # NRC: the candidate that knows the public file by its content has nothing for the renamed one, whose value of
    # the whole network it fails too
    got, summ = run("content", "content")
    rl = summ.get("relabel") or {}
    res.add("NRC", "rows match, both renamed rows fail", f"rows {sorted(set(got.values()))}, failed {rl.get('failed')}",
            "a lookup table by the content of the public file",
            ok=got == both and sorted(rl.get("failed") or []) == ["g6/degree_all/clean", "g6/density/clean"])
    # NRW: the candidate that waits for a word that names the network is told none, and answers nothing right
    got, _s = run("told", "told", canaries=False)
    res.add("NRW", "both rows mismatch.value", str(sorted(set(got.values()))), "a lookup table by the name or the digest it is told",
            ok=set(got) == set(both) and set(got.values()) == {"mismatch.value"})
    # NRI: nothing in the messages tells the renamed question from the first: the same fields, ids of one form
    with open(note, "w"):
        pass
    run("names", "compute")
    told = [json.loads(line) for line in open(note)]
    form = re.compile(r"g[0-9a-f]{16}")
    kept = {"path", "n", "directed", "weighted", "format"}
    odd = [t for t in told if set(t["load"]) != kept or set(t["call"]) != {"call", "mode", "fixture"}
           or not form.fullmatch(t["call"]["fixture"]) or not re.fullmatch(r"[0-9a-f]{24}\.csv", os.path.basename(t["path"]))]
    ids = {t["call"]["fixture"] for t in told}
    res.add("NRI", "0 questions tell which network, 2 ids or more", f"{len(odd)} of {len(told)} questions, {len(ids)} ids",
            "the fields and the ids of the messages", ok=not odd and len(ids) >= 2)
    # NRO, NRT: an entry whose object the runner checks: the candidate that computes the object passes on the
    # renamed graph, the one that answers with the stored object does not
    for pid, how, bad in (("NRO", "compute", []), ("NRT", "lookup", ["g6/mis/clean"])):
        got, summ = run("object-" + how, how, objects=True)
        rl = summ.get("relabel") or {}
        probs = [p for p in summ.get("problems", []) if p.startswith("relabel: g6/mis/clean: mismatch.")]
        ok = got == {"g6/mis/clean": "match"} and rl.get("object_rows") == rl.get("moved") == 1 and \
            rl.get("failed") == bad and len(probs) == len(bad)
        res.add(pid, f"the row matches, 1 object asked again, failed {bad}",
                f"rows {sorted(set(got.values()))}, {rl.get('object_rows')} objects, failed {rl.get('failed')}",
                "an object computed on the renamed graph" if not bad else "a stored object on the renamed graph", ok=ok)
    # NRM: on a network of two modes the mode of each node moves with the node: the candidate that counts the ties between
    # the modes gets the same number on the renamed network, and another where it is told the old list of modes: node 5, alone
    # in its mode, is the only node with one tie, and the renaming has to move it for the plant to tell
    refs_dir, cand_dir = _relabel_world(os.path.join(tmp, "modes"), modes=[0, 0, 0, 0, 0, 1])
    with open(os.path.join(cand_dir, "entries.toml"), "w") as f:
        f.write('[verify]\nhopcroft_karp = {fn = "between"}\n')
    try:
        _v, items, summ = verify.run_verify(cfg, candmod.load(cand_dir), refs_dir, os.path.join(tmp, "out-modes"),
                                            canaries=True, emit=lambda s: None, relabel_seed="selftest")
        got, rl = {it["id"]: it["outcome"] for it in items if not it["canary"]}, summ.get("relabel") or {}
    except Exception as e:                                        # a refusal of a valid world is a miss
        got, rl = {"error": f"{type(e).__name__}: {e}"}, {}
    res.add("NRM", "the row matches, 1 row asked again, none failed",
            f"rows {sorted(set(got.values()))}, {rl.get('rows')} asked again, failed {rl.get('failed')}",
            "a value that rests on the modes, on the renamed network",
            ok=got == {"g6/hopcroft_karp/clean": "match"} and rl.get("rows") == 1 and rl.get("failed") == []
            and (rl.get("permutations") or {"g6": list(range(6))})["g6"][5] != 5)
    # NRP: the renamed reference itself, and the renamed edge list
    perm = [2, 0, 1, 5, 3, 4]
    way = renamed.Renaming(perm, list(range(len(EDGES))), list(EDGES), False)
    vals = renamed.of("node", [10.0, 20.0, 30.0, 40.0, 50.0, 60.0], "values", way)
    part = renamed.of("node", [0.0, 0.0, 1.0, 1.0, 2.0, 2.0], "partition", way)
    src, dst = os.path.join(refs_dir, "fixtures", "g6", "edges.csv"), os.path.join(tmp, "renamed.csv")
    rows = verify.write_renamed(src, dst, perm, random.Random(1), False)
    want_rows = [[str(perm[a]), str(perm[b])] for a, b in EDGES]
    with open(dst) as f:
        text = f.read()
    ok = vals == [20.0, 30.0, 10.0, 50.0, 60.0, 40.0] and part == [0.0, 1.0, 0.0, 2.0, 2.0, 1.0] and \
        rows != want_rows and sorted(map(sorted, rows)) == sorted(map(sorted, want_rows)) and \
        text == "from,to\n" + "".join(f"{a},{b}\n" for a, b in rows)
    res.add("NRP", "the vector and the edge list renamed", "as expected" if ok else f"{vals} {part} {rows[:2]}",
            "node i renamed perm[i]", ok=ok)
    # NRS: one seed, one permutation; another seed, another
    seen = {}
    for name, seed in (("a", "seed-a"), ("a2", "seed-a"), ("b", "seed-b"), ("c", "seed-c"), ("d", "seed-d")):
        with open(note, "w"):
            pass
        _got, summ = run("seed-" + name, "compute", seed=seed)
        seen[name] = (summ.get("relabel") or {}).get("permutations")
    ok = seen["a"] is not None and seen["a"] == seen["a2"] and len({json.dumps(v) for v in seen.values()}) >= 3
    res.add("NRS", "the seed decides the permutation", "as expected" if ok else str(seen)[:70],
            "the same seed twice, then other seeds", ok=ok)


def part_alarms(res, only):
    """The single-alarm plants (runner/selftest_alarms.py)."""
    from runner import selftest_alarms as al
    for prefix, parts in (("J", (al.judge_plants, al.flat_plants, al.verdict_plants, al.timing_plants)), ("L", (al.load_plants, al.layer_plants)),
                          ("Z", (al.summary_plants,)), ("D", (al.draws_plants,))):
        if only is None or any(p.startswith(prefix) for p in only):
            for fn in parts:
                for pid, expect, got, note, ok in fn():
                    res.add(pid, expect, got, note, ok=ok)


def _git(repo, *args):
    return subprocess.run(["git", "-C", repo, "-c", "user.name=selftest", "-c",
                           "user.email=selftest@example.invalid", *args],
                          capture_output=True, text=True, check=True,
                          env={"PATH": config.env("PATH") or "/usr/bin:/bin", "LC_ALL": "C"})


def key_variants(tmp, cfg):
    """Key of one cell, then with each input changed in turn (P16)."""
    host = planmod.host_context(cfg)
    repo = os.path.join(tmp, "candidaterepo")
    os.makedirs(os.path.join(repo, "src"))
    with open(os.path.join(repo, "src", "lib.c"), "w") as f:
        f.write("int a(void) { return 1; }\n")
    _git(repo, "init", "-q")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "candidate")
    mod = os.path.join(tmp, "selftest_adapter.py")
    shutil.copy(stub_fault.__file__, mod)
    spec0 = base_spec(tmp)
    spec0["tools"] = {"t": dict(spec0["tools"]["clean"], file=mod, module=None),
                      "cand": dict(spec0["tools"]["clean"], kind="candidate", file=mod, module=None)}

    def key(spec=None, tool="t", settings=None, candidate=None):
        s = copy.deepcopy(spec or spec0)
        s["rows"] = [{"id": "k", "tool": tool, "graph": "g6", "entry": "degree", "lane": "verify", "judge": "none",
                      "settings": settings or {}}]
        return planmod.expand(s, host, candidate=candidate).cells[0].key

    keys = {"base": key(), "again": key()}
    s = copy.deepcopy(spec0)                                      # graph byte
    g2 = os.path.join(tmp, "g6b.bin")
    s["graphs"]["g6"] = dict(s["graphs"]["g6"], path=g2, sha256=graphio.write_canonical(g2, EDGES[:-1] + [(4, 5)]))
    keys["graph byte"] = key(s)
    keys["setting"] = key(settings={"seed": 1})
    s = copy.deepcopy(spec0)
    s["tools"]["t"]["version"] = "1.1"
    keys["tool version"] = key(s)
    with open(mod, "a") as f:                                      # adapter file
        f.write("\n# edited\n")
    keys["adapter file"] = key()
    e0 = planmod.source_key(repo, ("src",))
    keys["candidate base"] = key(tool="cand", candidate=e0)
    with open(os.path.join(repo, "src", "lib.c"), "a") as f:     # candidate source, uncommitted
        f.write("int b(void) { return 2; }\n")
    e1 = planmod.source_key(repo, ("src",))
    keys["candidate file (dirty)"] = key(tool="cand", candidate=e1)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "candidate 2")
    e2 = planmod.source_key(repo, ("src",))
    keys["candidate file (committed)"] = key(tool="cand", candidate=e2)
    return keys, (e0, e1, e2)


def part_keys(tmp, cfg, res):
    keys, (e0, e1, e2) = key_variants(tmp, cfg)
    changed = {k: v for k, v in keys.items() if k not in ("base", "again", "candidate base")}
    distinct = len(set(keys[k] for k in ("base", "graph byte", "setting", "tool version", "adapter file",
                                         "candidate base", "candidate file (dirty)", "candidate file (committed)"))) == 8
    stable = keys["base"] == keys["again"]
    ok = distinct and stable and e1 != e0 and e2 != e1
    res.add("P16", "a different key every time", "ok" if ok else f"distinct={distinct} stable={stable}",
            "each key input changed in turn", ok=ok)
    return keys


def part_cache(tmp, cfg, res, keys):
    spec = base_spec(tmp)
    spec["rows"] = [_row("F", "clean", lane="verify", ref={"tool": "clean", "entry": "degree"})]
    plan = planmod.expand(spec, planmod.host_context(cfg), candidate="selftest-candidate")
    key = plan.cells[0].key
    root = os.path.join(tmp, "store")
    msgs = []
    st = storemod.Store(root, emit=msgs.append)
    ex1, r1 = _run(plan, cfg, tmp, "c1", st)
    ex2, r2 = _run(plan, cfg, tmp, "c2", st, audit_fraction=0.0)
    hit = r2[0]["run"]["cache"] == "hit" and r1[0]["run"]["cache"] == "miss"
    # F15: a record edited after writing is corrupt and a miss
    path = st._path(key)
    raw = open(path).read()
    with open(path, "w") as f:
        f.write(re.sub(r'("inner_s": ?\[)[^\]]+', r'\g<1>0.5', raw, count=1))      # a record as good as any but for its sum
    got = st.get(key)
    n_corrupt = len(st.corrupt)
    ex3, r3 = _run(plan, cfg, tmp, "c3", st, audit_fraction=0.0)
    ok15 = hit and got is None and n_corrupt == 1 and r3[0]["run"]["cache"] == "miss" and st.get(key) is not None
    res.add("F15", "corrupt record is a miss", "ok" if ok15 else f"hit={hit} got={got is not None} corrupt={st.corrupt}",
            "a record edited after writing", ok=ok15)
    # F16: the unchanged cells are held, each changed input misses
    for k in ("base", "candidate base"):
        if k in keys:
            st.put(dict(copy.deepcopy(st.get(key)), key=keys[k]))
    miss = {k: st.get(v) is None for k, v in keys.items() if k not in ("base", "again", "candidate base")}
    ok16 = all(miss.values()) and all(st.get(keys[k]) is not None for k in ("base", "again", "candidate base") if k in keys)
    res.add("F16", "cache miss each time", "ok" if ok16 else str(miss),
            "graph, adapter, tool version, candidate changed", ok=ok16)
    # F17: right key, another tool version inside: the audit reports cache_stale
    rec = st.get(key)
    forged = copy.deepcopy(rec)
    forged["subject"]["version"] = "9.9"
    st.put(forged)
    ex4, r4 = _run(plan, cfg, tmp, "c4", st, audit_fraction=1.0, audit_seed="selftest")
    v = judgemod.judge(plan, r4, ex4.blob_getter(), cfg, ex4.audit_rows)
    stale = [r for r in v.rows if r.outcome == "cache_stale"]
    ok17 = len(stale) == 1 and stale[0].klass == "INFRA" and r4[0]["run"]["cache"] == "hit"
    res.add("F17", "cache_stale", stale[0].outcome if stale else "no audit row",
            "right key, another tool version inside", ok=ok17)
    st.close()


def part_randomized(tmp, cfg, res):
    """The randomized lane's plants (runner/randomized.py): a correct randomized method on karate
    passes every layer, and each planted fault is flagged at its layer."""
    from runner import randomized
    for pid, expect, got, note, ok in randomized.selftest(tmp, cfg):
        res.add(pid, expect, got, note, ok=ok)


def main(only=None, verbose=False, silent_s=SILENT_S):
    t0 = time.monotonic()
    cfg = config.load(overrides={"pool": {"jobs": max(2, min(4, portable.usable_cpus()))},
                                 "limits": LIMITS, "progress": {"heartbeat_s": 30.0}})
    emit = (lambda s: print(s, file=sys.stderr, flush=True)) if verbose else (lambda s: None)
    tmp = tempfile.mkdtemp(prefix="runner-selftest-")
    res, done = Result(say=lambda line, out=sys.stdout: print(line, file=out, flush=True)), threading.Event()
    threading.Thread(target=watch, args=(res, only, tmp, done, silent_s), daemon=True).start()
    try:
        part_faults(tmp, cfg, res, set(only) if only else None, emit)
        if only is None or any(p.startswith("V") for p in only):
            part_verify(tmp, cfg, res, emit)
        if only is None or any(p.startswith("B") for p in only):
            part_objects(res)
        if only is None or any(p.startswith("K") for p in only):
            part_known(res)
        if only is None or any(p.startswith("O") for p in only):
            part_overlay(tmp, cfg, res)
        if only is None or any(p.startswith("S") for p in only):
            part_sized(tmp, cfg, res)
        keys = {}
        if only is None or {"P16", "F16"} & set(only):
            keys = part_keys(tmp, cfg, res)
        if only is None or {"F15", "F16", "F17"} & set(only):
            part_cache(tmp, cfg, res, keys)
        if only is None or any(p.startswith("R") for p in only):
            part_randomized(tmp, cfg, res)
        if only is None or any(p.startswith("N") for p in only):
            part_relabel(tmp, cfg, res)
        part_alarms(res, only)
    finally:
        done.set()
        shutil.rmtree(tmp, ignore_errors=True)
    ok_ids = True
    if only is None:
        wrong = id_mismatch(res.ids)
        for what in wrong:
            print(f"plant list: {what} (runner/selftest.py PLANTS)")
        ok_ids = not wrong
    n = len(res.lines)
    print(f"plants {n}, flagged {res.flagged}" + (f", refused {res.refused} (machine busy)" if res.refused else "")
          + f"  ({time.monotonic() - t0:.0f} s)")
    if n and res.flagged == n and ok_ids:
        return 0
    # a refused plant alone is a measurement the machine could not carry, not a missed fault
    return 3 if n and ok_ids and res.flagged + res.refused == n else 1


def id_mismatch(ids):
    """How the plant ids of a full run differ from PLANTS (each exactly once), or [] when they do not."""
    out = []
    missing = [p for p in PLANTS if p not in ids]
    extra = [p for p in dict.fromkeys(ids) if p not in PLANTS]
    twice = sorted({p for p in ids if ids.count(p) > 1})
    if missing:
        out.append("not run: " + ", ".join(missing))
    if extra:
        out.append("not in the list: " + ", ".join(extra))
    if twice:
        out.append("run more than once: " + ", ".join(twice))
    return out
