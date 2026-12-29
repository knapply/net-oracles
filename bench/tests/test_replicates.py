"""What a published ratio rests on: every replicate of it, every timed answer, a second source for the
references, a baseline for every memory figure, measured cores and the size of the call. Each rule has a
planted case that it must catch.

    python3 -m unittest discover -s bench/tests -v
"""
import copy
import csv
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

import numpy as np
import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
BENCH = os.path.dirname(HERE)
ROOT = os.path.dirname(BENCH)
sys.path.insert(0, BENCH)
sys.path.insert(0, HERE)
import common  # noqa: E402
import definitions as D  # noqa: E402
import published  # noqa: E402
import reference as R  # noqa: E402
import rounds  # noqa: E402
import verdict as V  # noqa: E402
from test_equal_work import GRAPHS, MEAS, SOURCES, site  # noqa: E402
from test_fairness import LINUX, PLANTS, cell  # noqa: E402

DEPTHS = {"depths": {"reached": 4, "sum": 6, "id_sum": 14, "at_sources": [0], "rtol": 0}}


def three(tool, change=None, at=(), **kw):
    """The cells of `tool` in three replicates; `change` is applied to those numbered in `at`."""
    out = [cell(tool, mode="one", job=f"g12/r{i + 1}", reference=copy.deepcopy(DEPTHS), **kw) for i in range(3)]
    for i in at:
        change(out[i])
    return out


def wrong(c):
    c["digest"]["id_sum"] += 1


def late(c):  # right on the first call, wrong after a timed one
    c.update(answers_checked=7, other_digests=[c["digest"] | {"sum": 5}])


def busy(c):
    c["foreign"] = [0.2] * 7


def unfinished(c):
    c.update(status="over-budget", samples=[0.1], outer=[0.1], cpu=[0.1], foreign=[0.0])


def fast_clock(c):
    c["samples"] = [2 * x for x in c["samples"]]


class Replicates(unittest.TestCase):
    def judged(self, cells, jobs=None, refused=()):
        aa, rows, band = V.analyse(jobs or {}, cells, MEAS, refused)
        b = [r for r in rows if r["subject"] == "networkx"]
        line = next((ln for ln in V.page({}, aa, rows, band, []).splitlines() if "| networkx" in ln), "")
        return b, (lambda x: x[6:8] + x[8:9] + x[10:12])([x.strip() for x in line.split("|")])

    def test_clean_in_all_three(self):
        rows, (_, ratio, _, n, v) = self.judged(three("pyigraph") + three("networkx", inner=0.3))
        self.assertEqual((ratio, n, v), ("3", "3 of 3", "slower"))
        self.assertEqual({(r["finished"], r["clean"], r["replicate_flag"]) for r in rows}, {(3, 3, "")})

    def test_one_bad_replicate_leaves_no_ratio_and_is_shown_with_its_count(self):
        for change, flag in ((wrong, "unequal-work"), (late, "unequal-work (after a timed call"), (unfinished, "over-budget"), (fast_clock, "clock-fast")):
            for at in ((0,), (0, 2), (0, 1, 2)):
                with self.subTest(flag=flag, at=at):
                    rows, (_, ratio, _, n, v) = self.judged(three("pyigraph") + three("networkx", change, at, inner=0.3))
                    self.assertEqual([r["ratio"] for r in rows], [None] * 3)
                    self.assertEqual(ratio, "")
                    self.assertTrue(v.startswith("no ratio: " + flag) and v.endswith(f"in {len(at)} of 3"), v)
                    self.assertEqual(n, f"{3 - len(at) if change is unfinished else 3} of 3")

    def test_answers_nothing_can_be_held_to_are_unproven_not_wrong(self):
        # networkit draws new betweenness sources in every call: each answer differs, and none can be judged
        c = cell("networkit", entry="betweenness", mode="one", digest={"sum_sampled": 83568.0}, answers_checked=7,
                 other_digests=[{"sum_sampled": 71360.0}, {"sum_sampled": 71136.0}])
        V.analyse({}, [c], MEAS)
        self.assertEqual([f.partition(" (")[0] for f in c["flags"] if "work" in f], ["work-unproven"], c["flags"])
        self.assertTrue(V.declared_class(MEAS, c).startswith("17 sampled sources"))  # one more than asked for: F380
        c = three("networkx")[0]  # an answer after a timed call that lacks what the first one showed
        c.update(answers_checked=7, other_digests=[{"reached": 4}])
        V.analyse({}, [c], MEAS)
        self.assertTrue([f for f in c["flags"] if f.startswith("work-unproven (after a timed call: its digest lacks")], c["flags"])

    def test_the_worst_flag_is_the_one_shown(self):
        cells = three("networkx", busy, (0, 1), inner=0.3)
        wrong(cells[2])
        _, (_, ratio, _, _, v) = self.judged(three("pyigraph") + cells)
        self.assertEqual(ratio, "")
        self.assertTrue(v.startswith("no ratio: unequal-work") and v.endswith("in 1 of 3"), v)

    def test_a_busy_replicate_takes_away_itself_and_says_so(self):
        rows, (_, ratio, _, n, v) = self.judged(three("pyigraph") + three("networkx", busy, (1,), inner=0.3))
        self.assertEqual([r["ratio"] is None for r in rows], [False, True, False])
        self.assertEqual((ratio, n), ("3", "3 of 3"))
        self.assertTrue(v.startswith("slower (from 2 of 3 replicates): busy-machine") and v.endswith("in 1 of 3"), v)

    def test_a_replicate_that_is_missing_or_refused_counts(self):
        jobs = {(f"g12/r{i}", "one"): {"job": f"g12/r{i}", "mode": "one"} for i in (1, 2, 3)}
        gone = (three("pyigraph") + three("networkx", inner=0.3))
        gone = [c for c in gone if not (c["job"] == "g12/r2" and c["subject"]["name"] == "networkx")]
        rows, cells = self.judged(gone, jobs)
        self.assertEqual((cells[1], cells[3], cells[4]), ("", "2 of 3", "no ratio: no-record in 1 of 3"))
        two = [c for c in three("pyigraph") + three("networkx", inner=0.3) if c["job"] != "g12/r3"]
        refusal = {"kind": "refused", "job": "g12/r3", "mode": "one", "graph": "g", "reason": "busy machine"}
        rows, cells = self.judged(two, refused=[refusal])
        self.assertEqual((cells[1], cells[3], cells[4]), ("", "2 of 3", "no ratio: refused in 1 of 3"))
        # a whole job that never reported, known from what the others say was planned
        planned = {("g12/r1", "one"): {"job": "g12/r1", "mode": "one", "planned": ["g12/r1", "g12/r2", "g12/r3"]}}
        rows, cells = self.judged(two, planned)
        self.assertEqual((cells[1], cells[4]), ("", "no ratio: no-record in 1 of 3"))

    def test_no_ratio_is_taken_against_a_tool_that_was_wrong_once(self):
        rows, _ = self.judged(three("pyigraph", wrong, (0,)) + three("igraph", inner=0.2) + three("networkx", inner=0.3))
        self.assertEqual({r["reference"] for r in rows}, {"igraph"})
        self.assertAlmostEqual(rows[0]["ratio"], 1.5)

    def test_hosted_csv_follows_the_same_rule(self):
        cells = three("networkx", wrong, (0,), inner=0.1)
        for i, c in enumerate(cells):
            c["samples"] = [0.1 * (i + 1)] * 7
            c["outer"] = c["cpu"] = [0.1 * (i + 1) + 1e-4] * 7
        jobs = {}
        ratios = V.csv_text(V.analyse(jobs, cells, MEAS)[1], V.RATIO_COLS)
        row, = published.hosted_rows(jobs, cells, [], ratios)
        self.assertEqual((row["job"], row["seconds"], row["replicates"]), ("g12/r2", "0.2", 3))  # the lower of the two clean ones
        self.assertTrue(row["flag"].startswith("unequal-work") and row["flag"].endswith("in 1 of 3"))
        for c in cells[:2]:
            unfinished(c)
        ratios = V.csv_text(V.analyse(jobs, cells, MEAS)[1], V.RATIO_COLS)
        row, = published.hosted_rows(jobs, cells, [], ratios)
        self.assertEqual((row["job"], row["status"], row["replicates"], row["flag"]), ("g12/r3", "ok", 1, "over-budget in 2 of 3"))

    def test_the_published_page(self):
        with open(os.path.join(BENCH, "results", "hosted-ratios.csv"), newline="") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual([r for r in rows if r["ratio"] and int(r["finished"]) < int(r["planned"])], [])
        with open(os.path.join(BENCH, "results", "hosted.md")) as f:
            census = [ln for ln in f if ln.startswith("| dkron12 |") and "16 MAN counts" in ln and "| networkx" in ln]
        cut = [r for r in rows if (r["graph"], r["entry"], r["subject"]) == ("dkron12", "triad_census", "networkx")]
        self.assertEqual(len(census), len({r["mode"] for r in cut}))
        for ln, mode in zip(census, ("one", "all")):  # the longest calls of the published run: not finished in every replicate
            r = next(r for r in cut if r["mode"] == mode)
            self.assertIn(f"| {r['finished']} of {r['planned']} | " + (f"no ratio: {r['replicate_flag']} |" if r["replicate_flag"] else ""), ln)


class JointError(unittest.TestCase):
    """The error of a published ratio is the wider of the interval over rounds and the range of the replicates."""

    def judged(self, times, cpus=("A", "A", "A"), group="g12", noise=0.0, base=0.1):
        cells, jobs = [], {}
        for i, (x, cpu) in enumerate(zip(times, cpus)):
            job = f"{group}/r{i + 1}"
            jobs[(job, "one")] = {"job": job, "mode": "one", "environment": {"cpu": cpu}}
            for tool, sec in (("pyigraph", base), ("networkx", base * x)):
                c = cell(tool, mode="one", job=job, inner=sec, reps=rounds.batch_repeats(sec), reference=copy.deepcopy(DEPTHS))
                if tool == "networkx" and noise:
                    c["samples"] = [sec * (1 + noise * k) for k in (-1, -.6, -.3, 0, .3, .6, 1)]
                    c["outer"] = c["cpu"] = [s + 1e-5 for s in c["samples"]]
                cells.append(c)
        aa, rows, band = V.analyse(jobs, cells, MEAS)
        return [r for r in rows if r["subject"] == "networkx"], V.page(jobs, aa, rows, band, [], cells)

    def test_the_error_holds_every_replicate(self):
        rows, page = self.judged((2.0, 3.0, 2.4))
        for r in rows:  # no spread between rounds: each replicate's own interval is a point, and says nothing of the others
            self.assertLess(r["hi"] / r["lo"], 1.001)
            self.assertAlmostEqual(r["joint_ratio"], 2.4)
            self.assertAlmostEqual(r["joint_lo"], 2.0)
            self.assertAlmostEqual(r["joint_hi"], 3.0)
            self.assertEqual(r["joint_verdict"], "slower (wide interval)")
        self.assertIn("| 2.4 | [2, 3] | 2 and 2.4 and 3 on A |", page)

    def test_the_error_is_the_interval_over_rounds_where_that_is_wider(self):
        rows, _ = self.judged((2.0, 2.0, 2.0), noise=0.2)
        self.assertEqual(rows[0]["ratio_low"], rows[0]["ratio_high"])
        self.assertLess(rows[0]["joint_lo"], 1.95)
        self.assertGreater(rows[0]["joint_hi"], 2.05)

    def test_one_replicate_that_does_not_agree_leaves_no_verdict(self):
        for times in ((1.5, 1.5, 1.0), (1.5, 1.5, 0.6), (0.6, 0.6, 1.02)):
            rows, page = self.judged(times)
            self.assertEqual({r["joint_verdict"] for r in rows}, {"unresolved (the replicates disagree)"}, times)
            self.assertIn("| unresolved (the replicates disagree) |", page)
        self.assertEqual(self.judged((0.6, 0.6, 0.7))[0][0]["joint_verdict"].split(" ")[0], "faster")

    def test_the_row_says_that_the_processors_differ(self):
        rows, page = self.judged((2.0, 2.0, 3.0), ("Intel(R) Xeon(R) 6975P-C", "Intel(R) Xeon(R) 6975P-C", "AMD EPYC 9V45 96-Core Processor"))
        self.assertIn("| 3 on AMD EPYC 9V45; 2 and 2 on Intel Xeon 6975P-C | 3 of 3 | slower (wide interval) (processors differ) |", page)
        self.assertEqual(rows[0]["processors"], "AMD EPYC 9V45; Intel Xeon 6975P-C")
        self.assertNotIn("processors differ", self.judged((2.0, 2.0, 3.0))[1])

    def test_no_speed_claim_from_the_instrument_check_or_from_call_overhead(self):
        for kw, why in (({"group": "d8"}, "a check of the instrument"), ({"base": 5e-5}, "mostly call overhead")):
            rows, page = self.judged((3.0, 3.0, 3.0), **kw)
            self.assertEqual({(r["joint_verdict"], r["no_claim"]) for r in rows}, {(f"no speed claim ({why})", why)})
            line = next(ln for ln in page.splitlines() if "| networkx" in ln)
            self.assertNotIn("slower", line)
            self.assertEqual("**d8 is a check of the instrument, no speed claim**" in page, "group" in kw)
            table = list(csv.DictReader(io.StringIO(V.csv_text(rows, V.RATIO_COLS))))
            self.assertEqual({r["no_claim"] for r in table}, {why})
        rows, page = self.judged((3.0, 3.0, 3.0))  # the same times on another group
        self.assertEqual({(r["joint_verdict"], r["no_claim"]) for r in rows}, {("slower", "")})

    def test_the_published_files_make_no_claim_from_d8(self):
        with open(os.path.join(BENCH, "graphs.yaml")) as f:
            groups = yaml.safe_load(f)["groups"]
        self.assertLessEqual(set(V.INSTRUMENT), set(groups))
        with open(os.path.join(BENCH, "..", "data", "benchmarks", "hosted.csv"), newline="") as f:
            d8 = [r for r in csv.DictReader(f) if r["job"].startswith("d8/")]
        self.assertTrue(d8)
        self.assertEqual([r for r in d8 if "no speed claim" not in r["flag"]], [])
        with open(os.path.join(BENCH, "..", "benchmarks.md")) as f:
            medians = f.read().partition("### Median time per measure (hosted)")[2]
        for g in groups["d8"]["graphs"]:
            self.assertNotIn(g, medians)


class Collected(unittest.TestCase):
    """No timed call pays for the garbage of the calls before it."""

    @unittest.skipUnless(LINUX, "needs /proc")
    def test_the_runner_has_it_collected_before_every_timed_call(self):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "cells.jsonl")
            p = subprocess.run([sys.executable, os.path.join(BENCH, "rounds.py"), "--graphs", "road8", "--adapters-dir", PLANTS, "--cache", d, "--threads", "1",
                                "--aa", "", "--tools", "plant_garbage", "--measures", "work", "--rounds", "7", "--out", out, "--job", "t/r1", "--allow-busy"],
                               capture_output=True, text=True, timeout=600)
            self.assertEqual(p.returncode, 0, p.stderr[-500:])
            c = V.read([out])[1][0]
        self.assertLess(max(c["samples"]), 0.04, c)  # 20 ms; 60 ms in a call after which nothing was collected
        self.assertIn("collect", c)

    def test_the_plant_does_pay_when_nobody_collects(self):
        call = {"op": "call", "entry": "work", "repeats": 1}
        p = subprocess.run([sys.executable, os.path.join(PLANTS, "plant_garbage.py"), "--session"], capture_output=True, text=True, timeout=60,
                           input="\n".join(json.dumps(x) for x in ({"op": "hello"}, call, call, {"op": "collect"}, call, {"op": "quit"})))
        secs = [json.loads(x)["seconds"][0] for x in p.stdout.splitlines() if '"call"' in x]
        self.assertEqual([s >= 0.06 for s in secs], [False, True, False], secs)

    @unittest.skipUnless(shutil.which("Rscript"), "needs R")
    def test_r_collects_when_it_is_asked(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "a.R")
            with open(path, "w") as f:  # every call leaves an object whose finalizer counts it when it is collected
                f.write(f"""source({json.dumps(os.path.join(BENCH, 'adapters', 'common.R'))})
gone <- 0
bench_main(tool = "a", version = function() "1", load = function(ctx) NULL, calls = list(left = function(G, ctx) {{
  seen <- gone; e <- new.env(); reg.finalizer(e, function(x) gone <<- gone + 1); rm(e); function() list(gone = seen) }}))
""")
            call = {"op": "call", "entry": "left", "repeats": 1, "keep": True}
            seen = []
            for ask in (False, True):
                msgs = [{"op": "hello"}, call] + [{"op": "collect"}] * ask + [call, {"op": "fetch", "handle": "2"}, {"op": "quit"}]
                p = subprocess.run(["Rscript", path, "--session"], capture_output=True, text=True, timeout=120, input="\n".join(json.dumps(x) for x in msgs) + "\n")
                got = [json.loads(x) for x in p.stdout.splitlines()]
                self.assertTrue(got[0]["collect"])
                seen.append(next(x for x in got if x["op"] == "fetch")["digest"]["gone"])
        self.assertEqual(seen, [0, 1])


class TimedAnswers(unittest.TestCase):
    """The answers that are checked are those of the calls that are timed."""

    @unittest.skipUnless(LINUX, "needs /proc")
    def test_a_subject_that_works_only_when_it_is_checked(self):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "cells.jsonl")
            p = subprocess.run([sys.executable, os.path.join(BENCH, "rounds.py"), "--graphs", "road8", "--adapters-dir", PLANTS, "--cache", d, "--threads", "1",
                                "--aa", "", "--tools", "plant_honest,plant_first_only,plant_batch", "--measures", "bfs", "--rounds", "7", "--out", out,
                                "--job", "t/r1", "--planned", "t/r1", "--allow-busy"], capture_output=True, text=True, timeout=600)
            self.assertEqual(p.returncode, 0, p.stderr[-500:])
            jobs, cells = V.read([out])
        self.assertEqual(next(iter(jobs.values()))["planned"], ["t/r1"])
        V.analyse(jobs, cells, MEAS)
        got = {c["subject"]["name"]: c for c in cells}
        self.assertGreaterEqual(got["plant_honest"]["answers_checked"], 7)
        self.assertEqual(got["plant_honest"]["other_digests"], [])
        for flag in ("unequal-work", "batch-short", "rounds-unchecked"):
            self.assertFalse([f for f in got["plant_honest"]["flags"] if f.startswith(flag)], got["plant_honest"]["flags"])
        self.assertTrue([f for f in got["plant_first_only"]["flags"] if f.startswith("unequal-work (after a timed call")], got["plant_first_only"]["flags"])
        self.assertGreater(got["plant_batch"]["repeats"], 1)
        self.assertTrue([f for f in got["plant_batch"]["flags"] if f.startswith("batch-short")], (got["plant_batch"]["flags"], got["plant_batch"].get("single")))
        self.assertEqual(got["plant_batch"]["repeats"], V.BATCH_MAX)
        self.assertFalse([f for f in got["plant_batch"]["flags"] if f.startswith("time-outside-clock")], got["plant_batch"]["flags"])  # its clock is true

    def test_every_request_is_the_same_request(self):
        with open(os.path.join(BENCH, "rounds.py")) as f:
            text = f.read()
        self.assertNotIn('"keep": False', text)

    def test_answers_that_were_not_taken_are_said(self):
        self.assertIn("rounds-unchecked (the answers of 1 of 7 timed requests)", V.timing_flags(cell(mode="one", answers_checked=1)))
        self.assertEqual(V.timing_flags(cell(mode="one", answers_checked=7)), [])

    def test_a_call_alone_and_a_call_of_a_batch(self):
        batch = {"inner": 0.001, "reps": 50, "mode": "one"}
        self.assertEqual(V.timing_flags(cell(**batch, single=0.0025)), [])
        self.assertIn("batch-short", V.timing_flags(cell(**batch, single=0.0045))[0])

    def test_a_slow_moment_of_the_machine_hides_no_call_alone(self):
        """Requests take 60 us more for a while (measured: 1 burst of 5 empty requests in 20 had none without it). A call of 50 us alone
        must not read 0 for it, or a subject that works for the last call of a batch only has no flag."""
        class Slow:
            kernel, dead, sent = "own", None, 0

            def request(self, req, budget, watch=False):
                self.sent += 1
                took = 15e-6 + (60e-6 if self.sent <= 7 else 0) + (50e-6 if req["op"] == "call" else 0)
                return {"ok": True, "status": "ok", "seconds": [5e-5], "handle": "1", "digest": {"sum": 1}}, took, 0.0
        s = rounds.Subject("x", "x", "tool", [], {})
        s.s, s.hello = Slow(), {}
        w = {"reps": 10000, "answers": 0, "digest": {"sum": 1}, "others": []}
        single = rounds.after_rounds(s, w, "g/bfs", "bfs", type("A", (), {"threads": 1, "budget": 60}))["single"]
        self.assertAlmostEqual(single, 5e-5, 9)
        self.assertIn("batch-short", " ".join(V.timing_flags(cell(mode="one", inner=1.2e-7, reps=10000, single=single))))

    def test_one_slow_trial_does_not_leave_the_batch_small(self):
        """A subject of 60 us a call whose first trial the machine held up for 50 ms: a batch of 17 calls, sized for a slow warm-up, would last 1 ms."""
        class Held:
            kernel, dead, trials = "own", None, 0

            def request(self, req, budget, watch=False):
                self.trials += 1
                took = 6e-5 * req["repeats"] + (0.05 if self.trials in held else 0)
                return {"ok": True, "status": "ok", "seconds": [took / req["repeats"]]}, took, 0.0
        for held in ((1,), (2,), ()):
            s = rounds.Subject("x", "x", "tool", [], {})
            s.s, s.hello = Held(), {}
            self.assertGreaterEqual(rounds.size_batch(s, {"op": "call"}, 0.003, 17, 60), 0.05 / 6e-5, held)

    def test_the_batch_check_does_not_depend_on_the_speed_of_the_machine(self):
        # seconds of a call of the batch and of a call alone, on hosted runners: plant_batch on road8 (the search it skips
        # takes under 0.1 ms there, and passed the former limit of 3 times and 0.1 ms) and dkron8; the honest cells nearest to it
        lies = [(1.2e-7, 9.243e-5), (1.2e-7, 1.181e-4)]
        honest = [(3.32e-5, 1.042e-4), (5.58e-5, 1.498e-4), (1.9896e-4, 3.7376e-4), (1.341e-5, 3.553e-5)]
        for speed in (0.1, 0.25, 1, 4):  # a machine ten times as fast, to one four times as slow
            for each, alone in lies + honest:
                c = cell(mode="one", inner=each * speed, reps=10000, single=alone * speed)
                self.assertEqual([f for f in V.timing_flags(c) if f.startswith("batch-short")] != [], (each, alone) in lies, (speed, each, alone))

    def test_a_run_of_the_suite_with_another_count(self):
        sys.path.insert(0, os.path.join(BENCH, "adapters"))
        try:
            import gapbs
        finally:
            sys.path.pop(0)
        self.assertEqual(gapbs.counts("bfs", "Trial Time: 0.1\nTrial Time: 0.1\nBFS Tree has 3 nodes and 6 edges\n"), [3])
        self.assertEqual(gapbs.answer_digest("bfs", {"reached": 4}, [3]), {"reached": 3})  # its own count, not the verified one
        self.assertEqual(gapbs.answer_digest("bfs", {"reached": 4}, []), {})               # a run that printed none
        self.assertEqual(gapbs.answer_digest("bfs", {}, [4]), {})                          # the verifier did not pass


class SecondSource(unittest.TestCase):
    """bench/reference.py held to bench/definitions.py."""

    def graph(self, d, directed):
        g = GRAPHS[directed]
        path = os.path.join(d, "g.edges")
        common.write_edges(path, g.n, directed, g.edges[:, 0], g.edges[:, 1])
        with open(path + ".sources", "w") as f:
            f.write("\n".join(map(str, SOURCES)))
        return path, g

    def test_every_reference_of_the_graph_measures(self):
        with tempfile.TemporaryDirectory() as d:
            for directed in (True, False):
                path, g = self.graph(d, directed)
                second = D.of_file(path)
                for m in D.MEASURES:
                    if m == "triad_census" and not directed:
                        continue
                    ref = R.reference(m, g)
                    self.assertEqual(set(second[m]), set(ref), m)
                    for form, x in second[m].items():
                        for k, v in x.items():
                            got = ref[form][k]
                            for a, b in zip(*(y if isinstance(y, list) else [y] for y in (v, got))):
                                self.assertTrue(V.within(a, b, ref[form]["rtol"], (ref[form].get("atol") or {}).get(k, 0)), (directed, m, form, k, a, b))

    def sna(self, freeman):
        """sna's cell on dgnm10, where one node alone reaches every other, against a reference."""
        sha = next(k for k, v in V.definitions().items() if v["graph"] == "dgnm10")
        right = V.definitions()[sha]["closeness"]["freeman"]
        self.assertGreater(right["sum"], 0)
        c = cell("sna", mode="one", entry="closeness", graph="dgnm10", digest=right | {"form": "freeman"}, reference={"freeman": (freeman or right) | {"rtol": 1e-9}})
        c["graph"]["sha256"] = sha
        return c

    def test_the_wrong_reference_that_was_published_is_found(self):
        old = self.sna({"sum": 0.0, "id_sum": 0.0, "at_sources": [0.0] * 16})
        self.assertEqual(V.reference_sources([old], MEAS), [("dgnm10", "closeness", "freeman", "differs", [])])
        self.assertIn("differ from the definition", "\n".join(V.sources_text([old], MEAS)))
        self.assertTrue(any("closeness (freeman) on dgnm10 is not what the definition gives" in w for w in published.protocol_problems([old])))
        new = self.sna(None)
        self.assertEqual(V.reference_sources([new], MEAS), [("dgnm10", "closeness", "freeman", "agrees", ["sna"])])

    def test_a_reference_with_no_second_source_is_named(self):
        c = self.sna(None)
        c["graph"] |= {"sha256": "f" * 64, "name": "large"}
        self.assertIn("1 more by at least one tool", "\n".join(V.sources_text([c], MEAS)))
        c["digest"] = {}
        self.assertIn("1 by neither: closeness (freeman) on large.", "\n".join(V.sources_text([c], MEAS)))

    def test_the_file_covers_the_small_bench_graphs(self):
        import yaml
        with open(os.path.join(BENCH, "graphs.yaml")) as f:
            groups = yaml.safe_load(f)["groups"]
        have = {v["graph"]: set(v) - {"graph"} for v in V.definitions().values()}
        for g in groups["d8"]["graphs"] + groups["g12"]["graphs"]:
            self.assertEqual(have.get(g), set(D.MEASURES) - (set() if g.startswith("d") else {"triad_census"}), g)


class Memory(unittest.TestCase):
    MEM = {"primed": True, "kernel_seen": True, "preload_mb": 313.5, "above_preload_mb": 0.2, "call_mb": 0.2}

    def row(self, **kw):
        c = cell(mode="one", memory=self.MEM | kw)
        aa, rows, band = V.analyse({}, [c], MEAS)
        page = V.page({}, aa, rows, band, [])
        return next(ln for ln in page.splitlines() if ln.startswith("| g |")), page, c

    def test_a_pool_taken_earlier_shows_in_the_baseline_beside_the_figure(self):
        # a tool that takes 300 MB on its first call and works in them: 0.2 MB, read alone, would say it needs none
        line, page, c = self.row()
        self.assertTrue(line.endswith("| 314 | under 1 (not resolved) |"), line)
        self.assertIn("| Baseline MB | Peak MB above it |", page)
        self.assertTrue(self.row(above_preload_mb=57.31)[0].endswith("| 314 | 57.3 |"))
        self.assertEqual([(r["baseline_megabytes"], r["peak_megabytes"]) for r in V.legacy_rows([c])], [("313.5", "0.2")])

    def test_no_ratio_of_memory(self):
        head = next(ln for ln in self.row()[1].splitlines() if ln.startswith("| Graph |"))
        self.assertEqual([x.strip() for x in head.split("|") if "ratio" in x.lower()], ["Ratio", "Ratio of each replicate"])  # of the times
        self.assertFalse([c for c in V.RATIO_COLS if "mb" in c and "ratio" in c])

    @unittest.skipUnless(LINUX, "needs /proc")
    def test_the_loader_is_not_in_the_memory_of_load(self):
        stub = ("import json, sys\nheld = None\nfor line in sys.stdin:\n    op = json.loads(line)['op']\n    r = {'op': op, 'ok': True}\n"
                "    if op == 'hello':\n        r |= {'name': 'x', 'version': '1', 'protocol': 1, 'entries': ['load'], 'forget': True}\n"
                "    elif op == 'load':\n        held = bytearray(b'x') * (60 << 20)\n        r |= {'n': 2, 'm': 1, 'deg_sq': 2, 'deg_max': 1, 'directed': False, 'seconds': [0.1]}\n"
                "    elif op == 'forget':\n        held = None\n    print(json.dumps(r), flush=True)\n")
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "g.edges")
            common.write_edges(path, 2, False, np.array([0]), np.array([1]))
            s = rounds.Subject("x", "x", "tool", [sys.executable, "-c", stub], dict(os.environ))
            try:
                self.assertTrue(s.start(path, 1, {"n": 2, "m": 1, "deg_sq": 2, "deg_max": 1, "directed": False}, 60), s.failure)
                self.assertLess(s.loaded_mb - s.preload_mb, 5)
            finally:
                s.stop()


class Cores(unittest.TestCase):
    def rows(self, *cells):
        return {(r["job"], r["subject"]): r for r in V.analyse({}, list(cells), MEAS)[1]}

    def cell(self, tool, cores, job="j/r1", **kw):
        return cell(tool, inner=0.2, cpu=0.2 * cores, threads=4, cpus_allowed=4, job=job, reference=copy.deepcopy(DEPTHS), **kw)

    def test_a_tool_that_uses_a_part_of_a_second_core_is_not_one_that_uses_one(self):
        # nx-parallel's triangles used 1.34 to 2.8 cores by graph and were cut at 1.5
        got = self.rows(self.cell("networkit", 3.9), self.cell("nx_parallel", 1.34))
        r = got[("j/r1", "nx_parallel")]
        self.assertEqual((r["ran_on"], r["reference"]), ("several", "networkit"))
        aa, rows, band = V.analyse({}, [self.cell("networkit", 3.9), self.cell("nx_parallel", 1.34)], MEAS)
        self.assertIn("(cores 1.34 against 3.90)", V.page({}, aa, rows, band, []))

    def test_no_all_cores_ratio_on_one_core_in_any_replicate(self):
        for used in (1.0, 1.05, 1.1):
            r = self.rows(self.cell("networkit", 3.9), self.cell("graphtool", used))[("j/r1", "graphtool")]
            self.assertEqual((r["ratio"], r["verdict"]), (None, "one core used"), used)
        got = self.rows(*[self.cell(t, c, job=j) for t, j, c in (("networkit", "j/r1", 3.9), ("networkit", "j/r2", 3.9), ("graphtool", "j/r1", 2.0), ("graphtool", "j/r2", 1.0))])
        self.assertEqual([got[(j, "graphtool")]["ratio"] for j in ("j/r1", "j/r2")], [None, None])

    def test_one_thread_only_where_the_process_was_held(self):
        for allowed in (None, 4):
            c = cell(mode="one", cpus_allowed=allowed)
            self.assertIsNone(V.ran_on(c))
            self.assertIn("not-pinned", V.timing_flags(c)[0])
        self.assertEqual(V.ran_on(cell(mode="one")), "one")

    def test_the_limit_is_above_all_that_one_core_ever_showed(self):
        held = [x for x in published.load(published.RECORDS) if x["kind"] == "cell" and x["status"] == "ok" and x["entry"] != "load" and x.get("mode") == "one"]
        used = [u for u in map(V.cpu_cores, held) if u is not None]
        self.assertGreater(len(used), 3000)
        self.assertEqual([c["graph"]["name"] for c in held if (V.cpu_cores(c) or 0) > V.cores_limit(c, 1)], [])
        self.assertIn(f"which cannot use more than 1, read up to {max(used):.2f}", V.held_text(held))

    def test_what_the_rounding_of_the_clock_can_make_of_one_core_is_no_fault(self):
        # graphblas, pagerank on dkron14, held to one CPU in run 51712761019: 7 requests of 53 ms, 1.12 on a clock of 10 ms steps
        c = cell("graphblas", mode="one", inner=0.0532 / 17, reps=17)
        c["cpu"] = [x / 17 for x in (0.05, 0.06, 0.07, 0.06, 0.06, 0.06, 0.06)]
        self.assertGreater(V.cpu_cores(c), V.MORE_THAN_ONE)
        said = lambda c: [w for w in published.protocol_problems([c]) if "used more than the limit" in w]
        self.assertEqual(said(c), [])
        c["cpu"] = [0.07 / 17] * 7
        self.assertEqual(len(said(c)), 1)
        c = cell(mode="all", inner=0.0532 / 17, reps=17, threads=1, cpu=0.06 / 17)
        self.assertFalse([f for f in V.timing_flags(c) if f.startswith("threads-exceed")])
        self.assertIn("threads-exceed (used 1.17 cores, 1 declared)", V.timing_flags(cell(mode="all", inner=1.0, threads=1, cpu=1.17)))  # ergm's helper, over whole seconds

        self.assertTrue(any("used more than the limit for one core" in w for w in published.protocol_problems([cell(mode="one", cpu=0.115)])))


class Hosted(unittest.TestCase):
    """What the first full run (51712761019) showed the bench itself to get wrong."""

    def test_the_publishing_step_commits_every_file_it_writes(self):
        # index.md counts the rows; it was not in the commit, and `git pull --rebase` refuses a changed tree
        with open(os.path.join(BENCH, "..", ".github", "workflows", "bench.yml")) as f:
            step = f.read().partition("- name: Commit (main only)")[2]
        order = [step.index(x) for x in ("scripts/build.py\n", "git add -u\n", "git commit ", "git pull --rebase", "git push")]
        self.assertEqual(order, sorted(order))

    def test_a_clock_of_coarse_steps_does_not_run_fast(self):
        c = cell("gapbs", mode="one", inner=1.0e-5, outer=0.7e-5, cpu=0.7e-5, reps=4989)  # prints 10 us for a call of 7
        c["subject"]["clock_resolution"] = 1e-5
        self.assertEqual([f.split(" ")[0] for f in V.timing_flags(c)], ["clock-resolution"])
        c["samples"] = [2.5e-5] * 7  # more than a step ahead
        self.assertIn("clock-fast", V.timing_flags(c))
        del c["subject"]["clock_resolution"]
        c["samples"] = [1.0e-5] * 7
        self.assertIn("clock-fast", V.timing_flags(c))

    def test_a_reference_with_nothing_beside_it_has_no_ratio(self):
        aa, rows, band = V.analyse({}, [cell("pyigraph", mode="one", reference=copy.deepcopy(DEPTHS))], MEAS)
        self.assertEqual(rows[0]["joint_verdict"], "nothing to compare with")
        line = next(ln for ln in V.page({}, aa, rows, band, []).splitlines() if "| pyigraph" in ln)
        self.assertEqual([x.strip() for x in line.split("|")][7:10], ["", "", ""])

    @unittest.skipUnless(LINUX, "needs /proc")
    def test_no_collection_before_a_call_alone_and_batches_after_a_slow_conversion(self):
        # its first call converts the graph (1.1 s), the others take 5 ms; it says how many calls came right after a collection
        stub = ("""import json, sys, time
first, fresh, n = True, False, []
for line in sys.stdin:
    q = json.loads(line); op = q['op']; r = {'op': op, 'ok': True}
    if op == 'hello':
        r |= {'name': 'x', 'version': '1', 'protocol': 1, 'entries': ['work'], 'collect': True, 'conversion': 'cached'}
    elif op == 'collect':
        fresh = True
    elif op == 'call':
        t = time.perf_counter(); time.sleep(1.1 if first else 0.005 * q['repeats']); dt = time.perf_counter() - t
        n.append((q['repeats'], fresh)); first = fresh = False
        r |= {'status': 'ok', 'threads': 1, 'seconds': [dt / q['repeats']], 'handle': '1'}
    elif op == 'fetch':
        r['digest'] = {'calls': n}
    print(json.dumps(r), flush=True)
""")
        s = rounds.Subject("x", "x", "tool", [sys.executable, "-c", stub], dict(os.environ))
        try:
            s.s = rounds.Session(s.cmd, env=s.env, cwd=s.cwd)
            s.hello = s.s.request({"op": "hello"}, 60)[0]
            s.s.kernel = "own"
            call = {"op": "call", "entry": "work", "repeats": 1, "keep": True}
            inner = rounds.seconds_of(s.s.request(call, 60)[0])[0]
            self.assertGreater(inner, 1.0)
            reps = rounds.size_batch(s, call, inner, rounds.batch_repeats(inner), 60)
            self.assertIn(reps, range(7, 11))  # calls of 5 to 7 ms
            sized = len(s.answer("1", 60)["calls"])
            w = {"reps": reps, "answers": 0, "digest": {}, "others": []}
            rounds.after_rounds(s, w, "g/work", "work", type("A", (), {"threads": 1, "budget": 60}))
            calls = s.answer("1", 60)["calls"]
        finally:
            s.stop()
        self.assertTrue(all(fresh for _, fresh in calls[1:sized]), calls)  # as the timed calls are
        self.assertEqual(calls[sized:], [[1, False]] * len(calls[sized:]))
        self.assertIn(len(calls[sized:]), range(rounds.AFTER, rounds.ALONE + 1))


class CallOverhead(unittest.TestCase):
    def test_a_ratio_to_a_very_short_call_is_marked_and_in_no_summary(self):
        for sec, marked in ((5e-5, True), (2e-4, False)):
            cells = [cell("pyigraph", mode="one", inner=sec, reps=1000, reference=copy.deepcopy(DEPTHS)),
                     cell("networkx", mode="one", inner=sec * 20, reps=100, reference=copy.deepcopy(DEPTHS))]
            aa, rows, band = V.analyse({}, cells, MEAS)
            self.assertEqual("(mostly call overhead) |" in V.page({}, aa, rows, band, []), marked)
            table = list(csv.DictReader(io.StringIO(V.csv_text(rows, V.RATIO_COLS))))
            got = []
            site().hosted_medians(table, lambda head, body: got.append(body) or "", {})
            self.assertEqual(got == [], marked)


class Kept(unittest.TestCase):
    def test_what_a_tool_keeps_beyond_the_graph_is_said_with_both_times(self):
        c = cell("graphblas", mode="one", rebuilt={"with": [0.2] * 5, "without": [0.3] * 5})
        c["subject"] |= {"conversion": "cached", "keeps": "matrices derived from the graph"}
        aa, rows, band = V.analyse({}, [c], MEAS)
        self.assertIn("- graphblas, bfs: 1.5 times as long (cells 1.5 to 1.5); it keeps matrices derived from the graph", V.page({}, aa, rows, band, [], [c]))

    def test_only_the_derived_part_is_dropped(self):
        try:
            import graphblas_algorithms  # noqa: F401
        except ImportError:
            self.skipTest("graphblas-algorithms is not installed")
        from test_equal_work import Adapters
        a = Adapters.make(self, "graphblas")
        g = GRAPHS[False]
        ctx = common.Context(g.n, False, g.edges.astype(np.uint32), SOURCES, 1)
        G = a.load(ctx)
        a.calls["triangles"](G, ctx)()
        converted = [x for b in G.__networkx_cache__["backends"].values() for x in b.values()]
        self.assertTrue(converted and any(x._cache for x in converted))
        a.forget_derived(G)
        self.assertFalse(any(x._cache for x in converted))
        self.assertEqual([x for b in G.__networkx_cache__["backends"].values() for x in b.values()], converted)


if __name__ == "__main__":
    unittest.main()
