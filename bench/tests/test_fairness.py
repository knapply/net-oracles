"""Speed and memory evidence of the bench: machine load, thread modes, the clock and thread checks on
requests, memory per call, the A/A band, pinned inputs and the published files.

    python3 -m unittest discover -s bench/tests -v

Every alarm has a planted fault here that it must raise on, and an honest case it must stay quiet on;
bench/selftest.py plants the same faults in real runs. Needs numpy and pyyaml; the tests that start a
subject need Linux's /proc.
"""
import copy
import csv
import gzip
import json
import os
import shutil
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
BENCH = os.path.dirname(HERE)
sys.path.insert(0, BENCH)

import common  # noqa: E402
import graphs  # noqa: E402
import published  # noqa: E402
import rounds  # noqa: E402
import run  # noqa: E402
import session  # noqa: E402
import verdict as V  # noqa: E402

PLANTS = os.path.join(BENCH, "plants")
LINUX = os.path.isdir("/proc/self/task")
MEAS = {"measures": {"bfs": {"label": "bfs", "work": {"default": "one search", "check": {"reached": 0}}}}}

DEPTHS = {"reached": 4, "sum": 6, "id_sum": 14, "at_sources": [0]}  # the path 0 1 2 3 searched from 0


def cell(subject="a", inner=0.1, outer=None, cpu=None, n=7, reps=1, threads=1, mode="all", job="j/r1", role="tool", entry="bfs",
         graph="g", foreign=0.0, **kw):
    """A cell record: `inner`, `outer`, `cpu` and `foreign` are per call (per request / reps), as rounds.py writes them."""
    outer = inner + 0.0002 / reps if outer is None else outer
    cpu = inner if cpu is None else cpu
    c = {"schema": "bench-cell/1", "kind": "cell", "job": job, "mode": mode, "run": "1", "entry": entry, "label": entry,
         "graph": {"name": graph, "n": 4, "m": 3, "directed": False, "sha256": "0" * 64},
         "subject": {"name": subject, "adapter": subject.split("~")[0], "role": role, "version": "1", "outside_clock": ""},
         "status": "ok", "work": "", "samples": [inner] * n, "outer": [outer] * n, "cpu": [cpu] * n,
         "foreign": None if foreign is None else [foreign] * n, "order": list(range(n)), "threads": threads, "repeats": reps,
         "batched": reps > 1, "digest": dict(DEPTHS), "reference": {"depths": DEPTHS | {"rtol": 0}}, "note": ""}
    if mode == "one":
        c["cpus_allowed"] = 1
    c.update(kw)
    return c


def flags(c, job=None):
    return [f.split(" ")[0] for f in V.timing_flags(c, job)]


class Answers(unittest.TestCase):
    def test_seconds_is_a_list_or_one_number(self):
        self.assertEqual(rounds.seconds_of({"seconds": [0.5, 1]}), [0.5, 1.0])
        self.assertEqual(rounds.seconds_of({"seconds": 0.25}), [0.25])       # the mean of a batch
        self.assertEqual(rounds.seconds_of({"seconds": 0}), [0.0])
        for bad in ({}, {"seconds": []}, {"seconds": None}, {"seconds": "1"}, {"seconds": [None]}, {"seconds": -1},
                    {"seconds": float("nan")}, {"seconds": True}):
            self.assertEqual(rounds.seconds_of(bad), [], bad)

    def test_a_digest_without_the_check_key_is_flagged(self):
        good, bad, own = cell("a"), cell("b", digest={"sum": 4}), cell("c", digest={}, work="another method")
        flags = V.work_flags([good, bad, own], MEAS)
        self.assertEqual({k: [x.split(" ")[0] for x in v] for k, v in flags.items()}, {id(bad): ["work-unproven"]})


GAPBS_OUT = """Graph has 5 nodes and 4 undirected edges for degree: 0
Trial Time:          0.00001
{stats}
Verification:           {verdict}
Verification Time:   0.00002
Average Time:        0.00001
"""
GAPBS_STUB = """#!{python}
import os, sys
with open({log!r}, "a") as f:
    f.write(" ".join(sys.argv[1:]) + " threads=" + os.environ["OMP_NUM_THREADS"] + "\\n")
print("Trial Time:          0.00001")
if "-a" in sys.argv: print({stats!r})
if "-v" in sys.argv: print("Verification:           " + {verdict!r})
"""


class GapbsProof(unittest.TestCase):
    """The suite's own analysis and verifier as the proof of equal work, in a run that is not timed. The
    output here is written by the test; the `bench` workflow's smoke job runs the suite itself and
    fails when no digest comes out of it."""
    STATS = {"bfs": ("bfs", "BFS Tree has 4 nodes and 6 edges", {"reached": 4}),
             "components": ("cc", "There are 2 components", {"components": 2}),
             "triangles": ("tc", "7 triangles", {"triangles": 7})}

    def setUp(self):
        sys.path.insert(0, os.path.join(os.path.dirname(rounds.__file__), "adapters"))
        try:
            import gapbs
        finally:
            sys.path.pop(0)
        self.g, self.dir = gapbs, tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir)

    def test_the_count_is_taken_only_from_a_verified_run(self):
        for entry, (_k, stats, want) in self.STATS.items():
            text = GAPBS_OUT.format(stats=stats, verdict="PASS")
            self.assertEqual(self.g.digest_from(entry, text), want)
            for bad in (text.replace("PASS", "FAIL"), text.replace("Verification:", "Checked:"), text.replace(stats, ""),
                        text + stats + "\n", ""):
                self.assertEqual(self.g.digest_from(entry, bad), {}, (entry, bad))
        self.assertEqual(self.g.digest_from("pagerank", GAPBS_OUT.format(stats="", verdict="PASS")), {})

    def test_every_check_of_a_shared_class_has_a_proof(self):
        import yaml
        with open(os.path.join(os.path.dirname(rounds.__file__), "measures.yaml")) as f:
            meas = yaml.safe_load(f)["measures"]
        for entry in self.g.KERNELS:
            work = meas[entry]["work"]
            if work.get("check") and "gapbs" not in (work.get("tools") or {}):
                self.assertIn(self.g.PROOF[entry][0], work["check"], entry)

    def test_the_proof_is_a_run_of_the_same_command_and_leaves_the_times_alone(self):
        graph, log = os.path.join(self.dir, "g.edges"), os.path.join(self.dir, "log")
        self.g.DIR, keep = self.dir, self.g.DIR
        self.addCleanup(setattr, self.g, "DIR", keep)
        for entry, (name, stats, want) in self.STATS.items():
            path = os.path.join(self.dir, name)
            with open(path, "w") as f:
                f.write(GAPBS_STUB.format(python=sys.executable, log=log, stats=stats, verdict="PASS"))
            os.chmod(path, 0o755)
            real = self.g.common.read_header, self.g.common.pick_sources
            self.g.common.read_header, self.g.common.pick_sources = lambda p: (5, False), lambda *a, **k: [3]
            try:
                times, _, err = self.g.kernel(graph, entry, 2, 1)
                self.assertEqual((times, err), ([1e-05], ""))
                self.assertEqual(self.g.proof(graph, entry, 2), want)
            finally:
                self.g.common.read_header, self.g.common.pick_sources = real
            with open(log) as f:
                timed, proof = f.read().splitlines()[-2:]
            self.assertEqual(proof, timed.replace(" -a threads=", " -a -v threads="))


class MachineLoad(unittest.TestCase):
    def test_busy_time_of_proc_stat(self):
        text = "cpu  100 5 30 1000 40 2 3 7 9 1\ncpu0 1 1 1 1 1 1 1 1 1 1\n"
        self.assertEqual(session.parse_stat_busy(text), (100 + 5 + 30 + 2 + 3 + 7, 7))  # idle, iowait and guest are not busy time
        self.assertEqual(session.parse_stat_busy("cpu 1 2 3 4\n"), (6, 0))                # an old kernel's shorter line
        with self.assertRaises(ValueError):
            session.parse_stat_busy("intr 1 2 3\n")

    def gate(self, loads, wait=10, limit=0.25):
        loads, now = list(loads), [0.0]

        def measure(window):
            now[0] += window
            return loads.pop(0)
        return session.quiet_gate(limit, wait, 1.0, measure, lambda: now[0])

    def test_a_quiet_machine_passes_at_once(self):
        self.assertEqual(self.gate([0.03]), (True, [0.03]))

    def test_a_planted_busy_machine_is_refused(self):
        quiet, seen = self.gate([2.0] * 50, wait=5)
        self.assertFalse(quiet)
        self.assertEqual(seen, [2.0] * 5)  # five one-second windows in the five seconds: it does not wait for ever

    def test_a_machine_that_settles_passes(self):
        self.assertEqual(self.gate([1.5, 0.9, 0.1, 3.0]), (True, [1.5, 0.9, 0.1]))

    def test_just_over_the_limit_is_busy_and_at_the_limit_is_not(self):
        self.assertFalse(self.gate([0.2501] * 3, wait=0)[0])
        self.assertTrue(self.gate([0.25], wait=0)[0])

    def test_an_unmeasurable_load_is_not_quiet(self):
        self.assertEqual(self.gate([None, 0.0]), (False, [None]))

    @unittest.skipUnless(LINUX, "needs /proc")
    def test_machine_load_sees_a_planted_hog(self):
        import subprocess
        hog = subprocess.Popen([sys.executable, "-c", "while True: pass"])
        try:
            self.assertGreater(session.machine_load(0.5), 0.5)  # one process burning a CPU, whatever else runs
        finally:
            hog.kill()
            hog.wait()

    def test_busy_cell_is_flagged_and_a_quiet_one_is_not(self):
        self.assertIn("busy-machine", flags(cell(foreign=0.1 * 2.0)))        # two cores of other work
        self.assertIn("busy-machine", flags(cell(foreign=0.1 * 0.26)))       # just over the limit
        self.assertNotIn("busy-machine", flags(cell(foreign=0.1 * 0.24)))
        self.assertNotIn("busy-machine", flags(cell(foreign=0.0)))

    def test_load_is_judged_on_requests_so_batched_calls_are_held_to_it(self):
        c = cell(inner=0.0005, reps=100, foreign=0.0005 * 1.0)  # 0.5 ms calls, 50 ms requests, one core of other work
        self.assertIn("busy-machine", flags(c))

    def test_the_jobs_own_limit_is_used(self):
        c = cell(foreign=0.1 * 0.5)
        self.assertNotIn("busy-machine", flags(c, {"load_limit": 1.0}))
        self.assertIn("busy-machine", flags(c, {"load_limit": 0.25}))

    def test_a_cell_without_the_measurement_is_unchecked_and_counted_so(self):
        c = cell(foreign=None)
        self.assertIsNone(V.foreign_cores(c))
        self.assertNotIn("busy-machine", flags(c))
        short = cell(inner=0.002, foreign=0.002 * 3)  # 14 ms of requests in all: too little for 10 ms ticks
        self.assertIsNone(V.foreign_cores(short))
        jobs = {("j/r1", "all"): {"job": "j/r1", "mode": "all", "environment": {}}}
        cells = [c, short, cell(subject="b", foreign=0.0)]
        aa, rows, band = V.analyse(jobs, cells, MEAS)
        s = V.aa_summary(jobs, cells, aa, band)[0]
        self.assertEqual((s["cells"], s["load_measured"], s["busy"]), (3, 1, 0))

    def test_a_busy_cell_gets_no_ratio(self):
        jobs = {("j/r1", "all"): {"job": "j/r1", "mode": "all"}}
        cells = [cell("pyigraph"), cell("b", inner=0.2, foreign=0.2 * 2)]
        _, rows, _ = V.analyse(jobs, cells, MEAS)
        b = next(r for r in rows if r["subject"] == "b")
        self.assertEqual((b["verdict"], b["ratio"]), ("flagged", None))
        self.assertAlmostEqual(b["foreign_cores"], 2.0, places=1)


class Clock(unittest.TestCase):
    def test_honest_cell_has_no_flags(self):
        self.assertEqual(flags(cell()), [])
        self.assertEqual(flags(cell(inner=0.0005, reps=100)), [])

    def test_a_clock_that_leaves_out_15_percent_is_flagged(self):
        self.assertIn("time-outside-clock", flags(cell(inner=0.085, outer=0.1)))   # passed the former limit of a quarter
        self.assertIn("time-outside-clock", flags(cell(inner=0.017, outer=0.02, reps=3)))  # a 20 ms call, batched
        self.assertNotIn("time-outside-clock", flags(cell(inner=0.097, outer=0.1)))        # 3 ms and 3%: within both limits

    def test_small_absolute_gaps_are_allowed_up_to_3_ms_of_a_request(self):
        self.assertNotIn("time-outside-clock", flags(cell(inner=0.0475, outer=0.050)))    # 2.5 ms of a 50 ms request
        self.assertIn("time-outside-clock", flags(cell(inner=0.046, outer=0.050)))        # 4 ms and 8%

    def test_the_gap_is_judged_on_the_request_not_on_one_call_of_a_batch(self):
        # 100 calls of 0.4 ms in a 50 ms request: 10 ms of the request are outside the subject's clock
        self.assertIn("time-outside-clock", flags(cell(inner=0.0004, outer=0.0005, reps=100)))

    def test_a_declared_gap_is_flagged_all_the_same(self):
        for role in ("tool", "candidate"):
            c = cell("shave", inner=0.01, outer=0.1, role=role)
            c["subject"]["outside_clock"] = "the reading of the answer into Python objects"
            self.assertIn("time-outside-clock", flags(c), role)

    def test_only_a_registered_program_is_timed_by_its_own_clock_and_that_is_checked(self):
        meas = {"kernel_programs": {"gapbs": "reads its graph in every request"}}

        def said(marginal, name="gapbs", role="tool", **kw):
            c = cell(name, inner=0.05, outer=0.1, role=role, unseen=[], **({} if marginal is None else {"marginal": marginal}), **kw)
            return [f.split(" ")[0] for f in V.timing_flags(c, None, meas)]
        self.assertEqual(said(0.051), [])
        self.assertEqual(said(0.06), ["clock-short"])         # one more call costs the runner 60 ms
        self.assertEqual(said(None), ["clock-short"])          # not checked
        self.assertEqual(said(0.051, name="other"), ["time-outside-clock"])
        self.assertEqual(said(0.051, role="candidate"), ["time-outside-clock"])  # whatever it calls itself
        with open(os.path.join(BENCH, "measures.yaml")) as f:
            import yaml
            self.assertEqual(list(yaml.safe_load(f)["kernel_programs"]), ["gapbs"])

    def test_a_clock_ahead_of_the_runners_is_flagged(self):
        self.assertIn("clock-fast", flags(cell(inner=0.2, outer=0.1)))
        self.assertIn("clock-fast", flags(cell(inner=0.0006, outer=0.0005, reps=100)))  # 10 ms more than the request took

    def test_a_call_shorter_than_twenty_steps_of_the_declared_clock_is_flagged(self):
        def coarse(inner, reps=1):
            c = cell(inner=inner, reps=reps)
            c["subject"] |= {"clock_resolution": 1e-5, "outside_clock": "prints five decimals"}
            return flags(c)
        self.assertIn("clock-resolution", coarse(3e-7, 10000))   # mostly printed as zero
        self.assertIn("clock-resolution", coarse(1.9e-4, 300))
        self.assertNotIn("clock-resolution", coarse(2.1e-4, 250))
        self.assertNotIn("clock-resolution", coarse(0.1))
        self.assertNotIn("clock-resolution", flags(cell(inner=3e-7, reps=10000)))  # a clock without a declared step

    def test_few_samples(self):
        self.assertIn("few-samples", flags(cell(n=6)))


class Threads(unittest.TestCase):
    def test_four_threads_declared_as_one(self):
        self.assertIn("threads-exceed", flags(cell(cpu=0.4)))
        self.assertNotIn("threads-exceed", flags(cell(cpu=0.4, threads=4)))
        self.assertNotIn("threads-exceed", flags(cell(cpu=0.109)))  # within what the CPU clock can tell from one
        self.assertIn("threads-exceed", flags(cell(cpu=0.145)))     # passed as one core under the former margin of half a core
        self.assertNotIn("threads-exceed", flags(cell(cpu=0.409, threads=4, cpus_allowed=4)))

    def test_short_calls_are_checked_once_batched(self):
        c = cell(inner=0.005, cpu=0.02, reps=10)  # 5 ms calls on four threads, 50 ms requests
        self.assertAlmostEqual(V.cpu_cores(c), 4.0, places=1)
        self.assertIn("threads-exceed", flags(c))

    def test_requests_too_short_for_the_cpu_clock_are_not_judged(self):
        c = cell(inner=0.005, cpu=0.02)  # 5 ms requests: half a tick of the CPU clock each
        self.assertIsNone(V.cpu_cores(c))
        self.assertNotIn("threads-exceed", flags(c))

    def test_a_mask_lifted_inside_the_call_and_put_back_is_seen_by_the_cpu_clock(self):
        # the record of such a subject: declares one thread, is on one CPU when read back, used 1.64 (NetworkX over 4 processes)
        lifted = cell("lifted", mode="one", inner=1.02, cpu=1.02 * 1.644)
        self.assertEqual(flags(lifted), ["threads-exceed"])
        self.assertEqual(V.ran_on(lifted), "several")
        honest = cell("twin", mode="one", inner=1.33, cpu=1.33)
        self.assertEqual((flags(honest), V.ran_on(honest)), ([], "one"))
        rows = V.analyse({}, [cell("networkx", mode="one", inner=1.33), lifted, honest], MEAS)[1]
        self.assertEqual({r["subject"]: r["ratio"] for r in rows}, {"networkx": 1.0, "lifted": None, "twin": 1.0})

    def test_mode_all_holds_a_subject_to_the_cpus_offered(self):
        two = {"threads_offered": 2}  # the runner itself may use two of the four CPUs of its machine
        lied = lambda **kw: cell(mode="all", threads=2, cpus_allowed=2, **kw)
        self.assertEqual(flags(lied(cpu=0.4), two), ["threads-exceed"])      # lifted and put back
        self.assertEqual(flags(cell(mode="all", threads=4, cpu=0.4, cpus_allowed=2), two), ["threads-exceed"])  # and declared
        self.assertEqual(flags(cell(mode="all", threads=2, cpu=0.2, cpus_allowed=4), two), ["not-pinned"])
        self.assertEqual(flags(lied(cpu=0.2), two), [])
        self.assertEqual(flags(cell(mode="all", threads=4, cpu=0.4, cpus_allowed=4), {"threads_offered": 4}), [])

    def test_a_one_thread_cell_too_short_for_the_cpu_clock_is_not_taken_on_trust(self):
        # a subject slow until its batch is sized and then quick has requests of 2.5 ms, in which no core can be counted
        self.assertEqual(flags(cell(mode="one", inner=0.0025)), ["cores-unmeasured"])

    def test_the_published_cells_of_one_thread_used_one_core(self):
        jobs, cells, _ = V.read_all([published.RECORDS])
        held = [c for c in cells if c["status"] == "ok" and c["entry"] != "load" and c["mode"] == "one"]
        self.assertGreater(len(held), 3000)
        got = {(c["job"], c["graph"]["name"], c["entry"], c["subject"]["name"]): set(flags(c, jobs[c["job"], "one"])) for c in held}
        self.assertFalse([k for k, f in got.items() if "threads-exceed" in f])
        # where one core cannot be told from several, the cell says so, and its replicate gives no ratio
        unsure = {k for k, f in got.items() if "cores-unmeasured" in f}
        with open(os.path.join(BENCH, "results", "hosted-ratios.csv"), newline="") as f:
            rows = {(r["job"], r["graph"], r["entry"], r["subject"]): r for r in csv.DictReader(f) if r["mode"] == "one"}
        self.assertEqual({k: rows[k]["ratio"] for k in unsure}, dict.fromkeys(unsure, ""))
        self.assertFalse([k for k in unsure if "cores-unmeasured" not in rows[k]["flags"]])

    def test_mode_one_needs_one_declared_thread(self):
        self.assertIn("not-one-thread", flags(cell(mode="one", threads=4, cpu=0.1)))
        self.assertNotIn("not-one-thread", flags(cell(mode="one")))
        self.assertNotIn("not-one-thread", flags(cell(mode="all", threads=4)))

    def test_mode_one_subject_that_left_its_cpu_is_flagged(self):
        job = {"pinned_cpus": [3]}
        self.assertIn("not-pinned", flags(cell(mode="one", cpus_allowed=4), job))
        self.assertIn("not-pinned", flags(cell(mode="one", cpus_allowed=None), job))  # not read back: not proven
        self.assertNotIn("not-pinned", flags(cell(mode="one", cpus_allowed=1), job))
        self.assertIn("not-pinned", flags(cell(mode="one", cpus_allowed=4), {"pinned_cpus": None}))  # not held: no one-thread result
        self.assertNotIn("not-pinned", flags(cell(mode="all", cpus_allowed=4), job))

    def test_thread_modes(self):
        self.assertEqual([rounds.thread_mode(t) for t in (1, 0, 8)], ["one", "all", "t8"])
        self.assertEqual(V.mode_of({}), "all")  # records made before modes existed offered every CPU

    def test_thread_environment(self):
        env = session.thread_env(1, {})
        self.assertEqual(set(env), set(session.THREAD_VARS))
        self.assertEqual(set(env.values()), {"1"})
        self.assertIn("OMP_THREAD_LIMIT", env)

    def test_modes_are_never_compared_with_each_other(self):
        cells = [cell("pyigraph", mode="one", inner=0.4), cell("b", mode="one", inner=0.8),
                 cell("pyigraph", mode="all", inner=0.1, threads=4, cpu=0.4), cell("b", mode="all", inner=0.1)]
        _, rows, band = V.analyse({}, cells, MEAS)
        self.assertEqual(set(band), {("j/r1", "one"), ("j/r1", "all")})
        got = {(r["mode"], r["subject"]): r for r in rows}
        self.assertAlmostEqual(got[("one", "b")]["ratio"], 2.0)   # against the reference of its own mode
        self.assertEqual((got[("all", "b")]["ratio"], got[("all", "b")]["verdict"]), (None, "one core used"))
        page = V.page({}, [], rows, band, [])
        self.assertIn("### j, one thread: bfs", page)
        self.assertIn("### j, all cores: bfs", page)
        self.assertIn("| Cores used |", page)
        self.assertIn("| b 1 | 1.00 | 0.1 |", page)

    @unittest.skipUnless(LINUX and hasattr(os, "sched_setaffinity") and len(os.sched_getaffinity(0)) > 1, "needs two CPUs and /proc")
    def test_a_pinned_subject_is_held_and_one_that_lifts_the_pin_is_seen(self):
        cpu = max(os.sched_getaffinity(0))
        for plant, want in (("plant_honest", 1), ("plant_unpin", None)):
            s = session.Session([sys.executable, os.path.join(PLANTS, plant + ".py"), "--session"], cpus={cpu})
            try:
                self.assertTrue(s.request({"op": "hello", "protocol": 1}, 60)[0]["ok"])
                allowed = s.allowed_cpus()
                if want:
                    self.assertEqual(allowed, {cpu})
                else:
                    self.assertGreater(len(allowed), 1)
            finally:
                s.close()

    @unittest.skipUnless(LINUX, "needs /proc")
    def test_the_runner_waits_for_a_subject_whose_threads_work_on_after_the_answer(self):
        s = session.Session([sys.executable, os.path.join(PLANTS, "plant_honest.py"), "--session"])
        try:
            self.assertTrue(s.request({"op": "hello", "protocol": 1}, 60)[0]["ok"])
            path = os.path.join(tempfile.mkdtemp(), "g.edges")
            import numpy as np
            common.write_edges(path, 3, False, np.array([0, 1]), np.array([1, 2]))
            self.assertTrue(s.request({"op": "load", "path": path, "threads": 1}, 60)[0]["ok"])
            ans, outer, _ = s.request({"op": "call", "entry": "linger", "repeats": 1, "keep": False}, 60)
            self.assertEqual(ans["status"], "ok")
            self.assertLess(outer, 0.25)                 # the answer came while the thread was still working
            waited = s.settle()
            self.assertGreater(waited, 0.1)              # the runner waited the work out
            before = session.tree_cpu(s.p.pid)
            time.sleep(0.1)
            self.assertEqual(session.tree_cpu(s.p.pid), before)  # and the subject is at rest now
            s.request({"op": "call", "entry": "rest", "repeats": 1, "keep": False}, 60)
            self.assertLess(s.settle(), 0.2)             # a subject at rest costs one step
            s.request({"op": "call", "entry": "linger", "repeats": 1, "keep": False}, 60)
            self.assertIsNone(s.settle(step=0.05, limit=0.1))       # one that does not come to rest in time is reported
        finally:
            s.close()


class Batching(unittest.TestCase):
    def test_repeats(self):
        self.assertEqual(rounds.batch_repeats(0.2), 1)
        self.assertEqual(rounds.batch_repeats(0.05), 1)
        self.assertEqual(rounds.batch_repeats(0.02), 3)       # 60 ms: at least the batch length
        self.assertEqual(rounds.batch_repeats(0.0005), 100)
        self.assertEqual(rounds.batch_repeats(1e-9), rounds.BATCH_MAX)
        for inner in (0.049, 0.013, 0.0007, 0.00002):
            self.assertGreaterEqual(rounds.batch_repeats(inner) * inner, rounds.BATCH_S)

    def test_a_batch_is_long_enough_for_every_check(self):
        self.assertGreaterEqual(rounds.BATCH_S, V.CHECK_REQ_S)
        self.assertGreaterEqual(V.MIN_SAMPLES * rounds.BATCH_S, V.CHECK_MIN_S)
        # what a subject can shave unnoticed off the shortest request is less than the band
        self.assertLess(max(V.CLOCK_ABS / rounds.BATCH_S, V.CLOCK_REL), V.BAND)
        self.assertEqual(rounds.LOAD_LIMIT, V.LOAD_LIMIT)
        self.assertEqual(run.LOAD_LIMIT, V.LOAD_LIMIT)

    def test_the_shared_adapter_times_a_batch_with_one_pair_of_clock_readings(self):
        import io

        class A(common.Adapter):
            tool = "t"
            calls = {"x": lambda G, c: None}

            def version(self):
                return "1"

            def load(self, ctx):
                return None
        path = os.path.join(tempfile.mkdtemp(), "g.edges")
        import numpy as np
        common.write_edges(path, 3, False, np.array([0, 1]), np.array([1, 2]))
        reqs = [{"op": "hello"}, {"op": "load", "path": path}, {"op": "call", "entry": "x", "repeats": 500}, {"op": "quit"}]
        out = io.StringIO()
        stdout = sys.stdout
        try:
            common.session(A, io.StringIO("".join(json.dumps(r) + "\n" for r in reqs)), out)
        finally:
            sys.stdout = stdout
        ans = [json.loads(ln) for ln in out.getvalue().splitlines()]
        self.assertEqual(len(ans[2]["seconds"]), 1)  # the mean of the batch, not 500 clock pairs


class Memory(unittest.TestCase):
    def test_cell_memory(self):
        m = rounds.cell_memory(50.0, 80.0, 180.0, 2, "hwm+sampled")
        self.assertEqual((m["above_preload_mb"], m["call_mb"], m["processes"]), (130.0, 100.0, 2))
        self.assertEqual(rounds.cell_memory(50.0, 80.0, 70.0, 1, "sampled")["call_mb"], 0.0)  # a peak below the base: no negative
        self.assertIsNone(rounds.cell_memory(None, 80.0, 90.0, 1, "sampled"))

    def test_a_lifetime_peak_is_never_reported_as_the_peak_of_a_call(self):
        self.assertIsNone(common.peak_above(10.0, False))
        if LINUX:
            self.assertIsNotNone(common.peak_above(0.0, True))

    def test_records_without_memory_per_call_publish_none(self):
        old = cell(memory_mb=84.7)  # the session's high-water mark, as the records before 22 December 2026 held it
        new = cell(memory_mb=12.5, memory=rounds.cell_memory(50.0, 60.0, 62.5, 1, "hwm+sampled", primed=True))
        self.assertEqual([r["peak_megabytes"] for r in V.legacy_rows([old, new])], ["", "12.5"])

    @unittest.skipUnless(LINUX, "needs /proc")
    def test_peak_per_call_in_the_process_in_a_child_and_not_carried_over(self):
        s = session.Session([sys.executable, os.path.join(PLANTS, "plant_honest.py"), "--session"])
        try:
            self.assertTrue(s.request({"op": "hello", "protocol": 1}, 60)[0]["ok"])
            path = os.path.join(tempfile.mkdtemp(), "g.edges")
            import numpy as np
            common.write_edges(path, 3, False, np.array([0, 1]), np.array([1, 2]))
            self.assertTrue(s.request({"op": "load", "path": path, "threads": 1}, 60)[0]["ok"])
            got = {}
            for entry in ("alloc", "alloc_child", "rest"):
                base = s.memory_mark()
                ans, _, _ = s.request({"op": "call", "entry": entry, "repeats": 1, "keep": False}, 60, watch=True)
                self.assertEqual(ans["status"], "ok")
                peak, method = s.memory_peak()
                got[entry] = (peak - base, s.watch_procs, method)
            self.assertGreater(got["alloc"][0], 90)
            self.assertGreater(got["alloc_child"][0], 90)       # held by a child process, never by the subject itself
            self.assertGreaterEqual(got["alloc_child"][1], 2)
            self.assertLess(got["rest"][0], 8, got)              # the 96 MB of the calls before are not counted to it
            self.assertIsNotNone(s.foreign)
        finally:
            s.close()


class Band(unittest.TestCase):
    def pair(self, ratio, half=0.01):
        return {"ratio": ratio, "lo": ratio * (1 - half), "hi": ratio * (1 + half), "halfwidth": half}

    def test_band_covers_what_two_starts_of_one_program_differ_by(self):
        self.assertEqual(V.job_band([]), V.BAND)
        self.assertEqual(V.job_band([self.pair(1.01), self.pair(0.99)]), V.BAND)
        self.assertAlmostEqual(V.job_band([self.pair(1.01), self.pair(1.30)]), 0.30)       # fewer than 20 pairs: the largest
        many = [self.pair(1.01)] * 37 + [self.pair(1.2), self.pair(1.5), self.pair(1.8)]  # 40 pairs
        self.assertAlmostEqual(V.job_band(many), 0.2)                                      # the 95th percentile: the 38th
        self.assertAlmostEqual(V.job_band([self.pair(1.0, half=0.4)]), 0.4)                # the median half-width still counts

    def test_a_noisy_control_withholds_the_verdict(self):
        def job(twin):
            return [cell("pyigraph", mode="one", inner=0.1), cell("pyigraph~aa", mode="one", inner=twin, role="control"), cell("b", mode="one", inner=0.12)]
        _, rows, band = V.analyse({}, job(0.1), MEAS)
        self.assertEqual(next(r for r in rows if r["subject"] == "b")["verdict"], "slower")
        aa, rows, band = V.analyse({}, job(0.13), MEAS)  # the same tool started twice differs by 30%
        self.assertAlmostEqual(band[("j/r1", "one")], 0.30)
        self.assertEqual(next(r for r in rows if r["subject"] == "b")["verdict"], "within band")
        self.assertFalse(aa[0]["verdict"].startswith(("faster", "slower")))  # the band does not call the control pair itself

    def test_the_page_counts_the_control_pairs_the_interval_misses(self):
        jobs = {("j/r1", "all"): {"job": "j/r1", "mode": "all", "environment": {"cpu": "x", "cores_offered": 4}}}
        cells = [cell("pyigraph", inner=0.1), cell("pyigraph~aa", inner=0.103, role="control"),
                 cell("pyigraph", inner=0.1, graph="h"), cell("pyigraph~aa", inner=0.1, role="control", graph="h")]
        aa, rows, band = V.analyse(jobs, cells, MEAS)
        s = V.aa_summary(jobs, cells, aa, band)[0]
        self.assertEqual((s["aa"], s["covers"], s["called"]), (2, 1, 0))
        self.assertIn("| 1 of 2 |", V.page(jobs, aa, rows, band, ["1"], cells))

    def test_a_flagged_control_cell_is_no_evidence_of_the_noise(self):
        cells = [cell("pyigraph", inner=0.1), cell("pyigraph~aa", inner=0.2, role="control", foreign=0.2 * 3)]
        aa, _, band = V.analyse({}, cells, MEAS)
        self.assertEqual((aa, band[("j/r1", "all")]), ([], V.BAND))


class Inputs(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)

    def graph(self):
        import numpy as np
        path = os.path.join(self.dir, "g.edges")
        common.write_edges(path, 4, False, np.array([0, 1, 2]), np.array([1, 2, 3]))
        return path

    def test_the_pinned_file_passes_and_one_changed_byte_is_refused(self):
        path = self.graph()
        pin = {"n": 4, "m": 3, "directed": False, "sha256": graphs.sha256(path)}
        graphs.check_pin("g", path, pin=pin)
        with open(path, "r+b") as f:
            f.seek(-1, os.SEEK_END)
            f.write(b"\x09")
        with self.assertRaises(graphs.PinError):
            graphs.check_pin("g", path, pin=pin)
        with self.assertRaises(graphs.PinError):
            graphs.check_pin("g", path, allow_unpinned=True, pin=pin)  # allowing unpinned graphs never excuses a wrong one

    def test_a_graph_without_a_pin_needs_to_be_allowed(self):
        path = self.graph()
        with self.assertRaises(graphs.PinError):
            graphs.check_pin("g", path, pin=None)
        graphs.check_pin("g", path, allow_unpinned=True, pin=None)

    def test_lock_file(self):
        pins = graphs.read_lock()
        self.assertEqual(pins["kron12"]["n"], 4096)
        bad = os.path.join(self.dir, "lock")
        for text in ("g 4 3 0 abc\n", "g 4 3 2 " + "0" * 64 + "\n", ("g 4 3 0 " + "0" * 64 + "\n") * 2):
            with open(bad, "w") as f:
                f.write(text)
            with self.assertRaises(graphs.PinError):
                graphs.read_lock(bad)

    def test_every_graph_the_workflow_times_is_pinned(self):
        import yaml
        with open(os.path.join(BENCH, "graphs.yaml")) as f:
            gr = yaml.safe_load(f)
        pins = graphs.read_lock()
        sys.path.insert(0, BENCH)
        import smoke
        used = {g for grp in gr["groups"].values() for g in grp["graphs"]} | set(smoke.GRAPHS.split(","))
        used |= {g for v in smoke.MODEL_GRAPHS.values() for g in v.split(",")} | {"road8", "kron8", "dkron8", "dgnm8"}
        self.assertEqual(sorted(g for g in used if g not in pins and "download" not in gr["graphs"][g]), [])

    def test_materialize_refuses_a_cached_file_that_is_not_the_pinned_graph(self):
        import yaml
        with open(os.path.join(BENCH, "graphs.yaml")) as f:
            gr = yaml.safe_load(f)
        path = graphs.materialize("road8", gr["graphs"]["road8"], gr["seed"], self.dir)  # built from the seed: the pinned graph
        self.assertEqual(graphs.sha256(path), graphs.read_lock()["road8"]["sha256"])
        with open(path, "r+b") as f:
            f.seek(-1, os.SEEK_END)
            last = f.read(1)
            f.seek(-1, os.SEEK_END)
            f.write(bytes([last[0] ^ 1]))
        with self.assertRaises(graphs.PinError):
            graphs.materialize("road8", gr["graphs"]["road8"], gr["seed"], self.dir)


class Published(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.root, True)
        self.records = os.path.join(self.root, "bench", "results", "hosted-cells.jsonl.gz")
        os.makedirs(os.path.dirname(self.records))

    def recs(self, group="g12", seconds=(0.1, 0.3, 0.2)):
        out = []
        for i, sec in enumerate(seconds):
            job = f"{group}/r{i + 1}"
            out.append({"schema": "bench-cell/1", "kind": "job", "job": job, "mode": "all", "run": "7", "event": "schedule", "subjects": ["pyigraph", "cand"],
                        "environment": {"date": "2026-12-21T00:00:00Z", "cpu": f"cpu{i}", "cores_offered": 4, "cores_logical": 4, "memory": "16 GB"}})
            out.append(cell("pyigraph", inner=sec, job=job))
            out.append(cell("cand", inner=sec / 2, job=job, role="candidate"))
        return out

    def write(self, recs):
        published.dump(published.tools_only(recs), self.records)
        for rel, text in published.derive(self.records).items():
            os.makedirs(os.path.dirname(os.path.join(self.root, rel)), exist_ok=True)
            with open(os.path.join(self.root, rel), "w", newline="") as f:
                f.write(text)

    def test_published_files_are_what_the_records_give(self):
        self.write(self.recs())
        self.assertEqual(published.check(self.records, self.root), [])

    def test_a_changed_number_on_a_published_page_is_caught(self):
        self.write(self.recs())
        for rel in ("bench/results/hosted.md", "bench/results/hosted-ratios.csv", "data/benchmarks/hosted.csv",
                    "data/benchmarks/hosted-environments.json"):
            path = os.path.join(self.root, rel)
            text = open(path, newline="").read()
            with open(path, "w", newline="") as f:
                f.write(text.replace("0.2", "0.1", 1) if "0.2" in text else text.replace("cpu1", "cpu9", 1))
            self.assertEqual(published.check(self.records, self.root), [rel])
            with open(path, "w", newline="") as f:
                f.write(text)
        os.remove(os.path.join(self.root, "bench/results/hosted-aa.csv"))
        self.assertEqual(published.check(self.records, self.root), ["bench/results/hosted-aa.csv"])

    def test_a_cell_without_proof_keeps_its_time_and_the_change_is_in_the_data(self):
        recs = self.recs()
        for r in recs:
            if r["kind"] == "cell" and r["subject"]["name"] == "pyigraph":
                r["digest"] = {}
        self.write(recs)
        out = published.derive(self.records)
        ch = json.loads(out["bench/results/hosted-changes.json"])
        self.assertEqual([(c["flag"], c["cells"]) for c in ch if c.get("cells") and c["flag"] != "one-core-used"], [("work-unproven", {"pyigraph": {"bfs": 3}})])
        self.assertIn("pyigraph: 3 timed cells, bfs: its digest lacks reached, sum, id_sum, at_sources", out["bench/results/hosted.md"])
        self.assertIn(",0.2,", out["data/benchmarks/hosted.csv"])

    def test_no_candidate_is_published(self):
        self.write(self.recs())
        with gzip.open(self.records, "rt") as f:
            text = f.read()
        self.assertNotIn("cand", text)
        self.assertNotIn("cand", "".join(published.derive(self.records).values()))

    def test_a_row_is_the_median_replicate_and_names_its_job(self):
        self.write(self.recs())
        import csv
        rows = list(csv.DictReader(open(os.path.join(self.root, "data/benchmarks/hosted.csv"))))
        self.assertEqual([(r["seconds"], r["job"], r["thread_mode"]) for r in rows], [("0.2", "g12/r3", "all")])
        envs = json.load(open(os.path.join(self.root, "data/benchmarks/hosted-environments.json")))
        self.assertEqual([(e["suite"], e["cpu"], e["run_id"]) for e in envs][2], ("g12-r3", "cpu2", "7"))

    def test_a_run_replaces_its_own_groups_only(self):
        old = published.tools_only(self.recs("g12") + self.recs("g14"))
        new = published.tools_only(self.recs("g12", seconds=(0.5,)))
        merged = published.merge(old, new)
        self.assertEqual(sorted({r["job"] for r in merged}), ["g12/r1", "g14/r1", "g14/r2", "g14/r3"])

    def test_the_same_records_give_the_same_bytes(self):
        a, b = os.path.join(self.root, "a.gz"), os.path.join(self.root, "b.gz")
        recs = published.tools_only(self.recs())
        published.dump(recs, a)
        published.dump(list(reversed(copy.deepcopy(recs))), b)
        self.assertEqual(open(a, "rb").read(), open(b, "rb").read())


class ProtocolEvidence(unittest.TestCase):
    """published.protocol_problems: records without the protocol's evidence are refused."""

    MEM = {"above_preload_mb": 5.0, "call_mb": 1.0}

    def recs(self):
        out = []
        for mode, offered in (("one", 1), ("all", 4)):
            out.append({"schema": "bench-cell/1", "kind": "job", "job": "g12/r1", "mode": mode, "run": "7", "subjects": ["pyigraph"],
                        "environment": {"cores_offered": 4}, "threads_offered": offered,
                        "pinned_cpus": [3] if mode == "one" else None})
            for name, sec, th in (("pyigraph", 0.3, 1), ("networkx", 0.9, 1), ("networkit", 0.1, offered), ("graphtool", 0.2, offered)):
                out.append(cell(name, inner=sec, job="g12/r1", mode=mode, threads=th, cpu=sec * th, memory=dict(self.MEM),
                                load={"before_cores": 0.01}, cpus_allowed=1 if mode == "one" else 4))
        return out

    def first(self, recs, name=None):
        return next(r for r in recs if r["kind"] == "cell" and (name is None or r["subject"]["name"] == name))

    def refused(self, recs, words):
        got = published.protocol_problems(recs)
        self.assertTrue(any(words in w for w in got), got)

    def test_honest_records_pass(self):
        self.assertEqual(published.protocol_problems(self.recs()), [])

    def test_a_missing_mode_is_refused(self):
        self.refused([r for r in self.recs() if r["mode"] == "all"], "no job record in mode one")
        self.refused([r for r in self.recs() if r["kind"] == "job" or r["mode"] == "one"], "no timed cell in mode all")

    def test_a_cell_without_a_mode_is_refused(self):
        recs = self.recs()
        del self.first(recs)["mode"]
        self.refused(recs, "name no thread mode")

    def test_a_cell_without_load_is_refused(self):
        recs = self.recs()
        self.first(recs)["foreign"] = None
        self.refused(recs, "no load during")
        recs = self.recs()
        self.first(recs)["foreign"][3] = None
        self.refused(recs, "no load during")
        recs = self.recs()
        del self.first(recs)["load"]
        self.refused(recs, "no load before")

    def test_a_cell_without_memory_is_refused(self):
        recs = self.recs()
        self.first(recs)["memory"] = None
        self.refused(recs, "no memory")

    def test_threads_offered_and_the_hold_are_checked(self):
        for key, value, words in (("threads_offered", 4, "mode one offered 4"), ("pinned_cpus", None, "not held to one CPU")):
            recs = self.recs()
            recs[0][key] = value
            self.refused(recs, words)

    def test_a_verdict_sets_equal_cores_against_each_other(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "r.jsonl")
            with open(path, "w") as f:
                f.writelines(json.dumps(r) + "\n" for r in self.recs())
            rows = V.outputs([path])["_"][4]
        got = {(r["mode"], r["subject"]): (r["reference"], r["verdict"]) for r in rows}
        self.assertEqual(got[("one", "networkit")], ("pyigraph", "faster"))
        self.assertEqual(got[("all", "networkx")], ("", "one core used"))  # its ratio is in mode one
        self.assertEqual(got[("all", "networkit")], ("networkit", "reference"))    # four cores: not against pyigraph's one
        self.assertEqual(got[("all", "graphtool")], ("networkit", "slower"))
        # planted: a row that sets four cores against one
        bad = [dict(r, reference="pyigraph", reference_ran_on="one") if (r["mode"], r["subject"]) == ("all", "graphtool") else r for r in rows]
        why = published.protocol_problems(self.recs(), bad)
        self.assertTrue(any("not between equal kinds of cores" in w and "graphtool on several against pyigraph on one" in w for w in why), why)

    def test_check_and_write_refuse_records_without_the_evidence(self):
        import contextlib
        import io
        with tempfile.TemporaryDirectory() as root:
            records = os.path.join(root, "bench", "results", "hosted-cells.jsonl.gz")
            os.makedirs(os.path.dirname(records))
            tools = self.recs()
            for r in tools:
                if r["kind"] == "cell":
                    r["foreign"] = None
            published.dump(tools, records)
            argv, sys.argv = sys.argv, ["published.py", "write", "--records", records, "--root", root]
            try:
                with self.assertRaises(SystemExit) as e:
                    published.main()
                self.assertIn("records refused", str(e.exception))
                self.assertFalse(os.path.exists(os.path.join(root, "bench/results/hosted.md")))
                sys.argv = ["published.py", "check", "--records", records, "--root", root]
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    self.assertEqual(published.main(), 1)
                self.assertIn("RECORDS REFUSED", out.getvalue())
            finally:
                sys.argv = argv


class OneShot(unittest.TestCase):
    @unittest.skipUnless(LINUX, "needs /proc")
    def test_spawn_measures_the_foreign_load(self):
        load = {}
        out, _, rc, wall, rss = run.spawn([sys.executable, "-c", "import time; time.sleep(0.3); print('x')"], 30, None, load)
        self.assertEqual((out.strip(), rc), ("x", 0))
        self.assertIsNotNone(load["foreign_cores"])
        self.assertGreaterEqual(load["foreign_cores"], 0.0)


if __name__ == "__main__":
    unittest.main()
