"""Plants at a planted distance from the tolerance, the canaries' row picking (real or synthetic),
the fault proxy's load and mutation faults, and the judge's refusals of an empty run, a row with
no comparison and an undefined answer of another length. Pure functions; no candidate."""
import json
import math
import os
import subprocess
import sys
import time
import unittest

from runner import judge as judgemod, plan as planmod, verify
from runner.adapters import fault_proxy
from runner.schema import Outcome

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

INF, NAN = math.inf, math.nan
TOLS = ({"abs": 0.0, "rel": 1e-9}, {"abs": 1e-6, "rel": 0.0}, {"abs": 1e-12, "rel": 1e-3},
        {"abs": 0.0, "rel": 0.0, "unit_rel": 1e-12}, {"abs": 1e-14, "rel": 1e-12, "unit_rel": 1e-9})


class PlantedTests(unittest.TestCase):
    def test_twice_the_tolerance_fails_and_half_passes(self):
        for tol in TOLS:
            for b in (0.0, 1.0, -3.0, 0.4375, 7 / 22, 1e9, -1e-7, 123456.789):
                for k, want in ((2.0, False), (0.5, True), (1.5, False), (0.9, True)):
                    x = judgemod.planted(b, tol, k)
                    if b == 0 and not tol["abs"] and not tol.get("unit_rel"):
                        self.assertIsNone(x)            # a relative tolerance has no room at zero
                        continue
                    self.assertIsNotNone(x, (tol, b, k))
                    self.assertEqual(judgemod._eq(x, b, tol), want, (tol, b, k, x))

    def test_a_zero_tolerance_cannot_carry_a_plant(self):
        self.assertIsNone(judgemod.planted(1.0, {"abs": 0.0, "rel": 0.0}, 2.0))
        self.assertIsNone(judgemod.planted(INF, {"abs": 1.0, "rel": 0.0}, 2.0))


def _row(rid, cls="match", **meta):
    r = judgemod.Row(rid, "verify", Outcome.match)
    r.info["class"] = cls
    m = {"fixture": "g", "entry": "e", "oracle": rid, "decl": None, "special": None, "waiver": None,
         "has_golden": True, "pin_id": rid, "other_side": None, "ref": {"value": [1.0, 2.0, 4.0]}}
    m.update(meta)
    return r, m


class CanaryPickTests(unittest.TestCase):
    """L5: a correct candidate with only plain rows still gets every canary planted (synthetic rows),
    and each synthetic canary comes out at its outcome."""

    def setUp(self):
        r, m = _row("g/e/o")
        self.b = verify.Built()
        self.b.meta = {r.id: m}
        self.rows = [r]
        self.ours = [1.0, 2.0, 4.0]
        j = planmod.Judgement(id=r.id, kind="verify", subject="s", ref=m["ref"], tol={"abs": 0.0, "rel": 0.0})
        self.jmap = {r.id: j}
        self.records = {"s": {"key": "s", "status": "ok", "value": {"len": 3, "blob": "x"}}}
        self.blobs = {"x": self.ours}.get

    def test_every_canary_is_planted_and_lands_on_its_outcome(self):
        for pid, kind, want in verify.CANARIES:
            if pid.startswith("P5") or pid == "P3":
                continue                  # load faults and a dropped value need a process: the gate run
            pick, opts, synth = verify._pick_canary(pid, kind, self.rows, self.jmap, self.records, self.blobs, self.b)
            self.assertIsNotNone(pick, pid)
            self.assertIsNotNone(synth, pid)  # this run has no row of any special kind, nor a tolerance
            meta = dict(self.b.meta[pick.id], **{k: v for k, v in synth.items() if k != "tol"})
            tol = synth.get("tol", {"abs": 0.0, "rel": 0.0})
            planted = list(self.ours)
            planted[opts["index"]] = float(opts["value"])
            pin = {"relation": "agrees", "values": list(self.ours)} if "decl" in synth else None
            out = verify.settle(meta, planted, [1.0, 2.0, 4.0], verify._tol(tol), pin, None)[0]
            self.assertEqual(out, want, (pid, opts, synth))


    def test_a_relative_plant_needs_a_value_off_zero(self):
        self.ours[:] = [0.0, 0.0, 0.0]
        self.b.meta["g/e/o"]["ref"]["value"][:] = [0.0, 0.0, 0.0]
        pick = verify._pick_canary("P1", "plain", self.rows, self.jmap, self.records, self.blobs, self.b)
        self.assertEqual(pick, (None, None, None))
        pick, opts, synth = verify._pick_canary("P1A", "plain", self.rows, self.jmap, self.records, self.blobs, self.b)
        self.assertEqual((pick.id, synth["tol"]["abs"]), ("g/e/o", 1e-9))


class FaultProxyTests(unittest.TestCase):
    def load(self, fault):
        line = json.dumps({"ok": True, "loaded_n": 5, "loaded_m": 7, "degree_digest": "0abc"}).encode()
        return json.loads(fault_proxy.transform({"fault": fault}, {"op": "load"}, line))

    def test_load_faults_change_one_fact_each(self):
        self.assertEqual(self.load("P5"), {"ok": True, "loaded_n": 4, "loaded_m": 7, "degree_digest": "0abc"})
        self.assertEqual(self.load("P5M"), {"ok": True, "loaded_n": 5, "loaded_m": 6, "degree_digest": "0abc"})
        self.assertEqual(self.load("P5D"), {"ok": True, "loaded_n": 5, "loaded_m": 7, "degree_digest": "1abc"})

    def test_the_one_value_mutation_changes_exactly_one_value(self):
        fault_proxy._FETCHES[0] = 0
        seen = set()
        for k in range(4):
            v = [1.0, INF, NAN, 3.0]
            out = fault_proxy.perturb({"fault": "MUT1"}, list(v))
            diff = [i for i, (a, b) in enumerate(zip(out, v)) if not (a == b or (a != a and b != b))]
            self.assertEqual(len(diff), 1, out)
            self.assertNotEqual(diff, [1])                  # an infinity is skipped, never "changed"
            seen.add(diff[0])
        self.assertEqual(seen, {0, 2, 3})                  # the index rotates
        self.assertEqual(fault_proxy.perturb({"fault": "MUT1"}, [INF, -INF]), [INF, -INF])


class JudgeRefusalTests(unittest.TestCase):
    def judge(self, j, ours, extra=None):
        blobs = {"o": ours}
        blobs.update(extra or {})
        recs = {"s": {"key": "s", "status": "ok", "detail": "", "value": {"len": len(ours), "blob": "o"}}}
        return judgemod.judge(planmod.Plan([], [j]), recs, blobs.get, {})

    def test_an_empty_run_passes_nothing(self):
        self.assertFalse(judgemod.Verdict([], 0, 0).passed)

    def test_a_row_without_a_comparison(self):
        j = planmod.Judgement(id="r", kind="none", subject="s")
        v = self.judge(j, [1.0])
        self.assertEqual(v.rows[0].outcome, Outcome.missing)
        self.assertFalse(v.passed)
        with self.assertRaises(planmod.PlanError):
            planmod.expand({"tools": {}, "graphs": {}, "rows": [{"id": "r", "tool": "t", "graph": "g",
                                                                  "entry": "e", "lane": "verify"}]})

    def test_an_undefined_answer_needs_the_references_length(self):
        j = planmod.Judgement(id="r", kind="known", subject="s", ref={"value": [NAN]}, undefined=True,
                              tol={"abs": 0.0, "rel": 0.0, "unit_rel": 0.0})
        self.assertEqual(self.judge(j, [NAN]).rows[0].outcome, Outcome.undefined)
        self.assertEqual(self.judge(j, [NAN] * 7).rows[0].outcome, Outcome.mismatch_shape)

    def test_an_unreadable_reference_is_never_undefined(self):
        j = planmod.Judgement(id="r", kind="verify", subject="s", ref={"cell": "R"}, undefined=True)
        recs = {"s": {"key": "s", "status": "ok", "detail": "", "value": {"len": 3, "blob": "o"}},
                "R": {"key": "R", "status": "ok", "detail": "", "value": {"len": 3, "blob": "gone"}}}
        v = judgemod.judge(planmod.Plan([], [j]), recs, {"o": [NAN] * 3}.get, {})
        self.assertEqual(v.rows[0].outcome, "blocked:garbage")
        b = verify.Built()
        b.meta = {"r": {"fixture": "g", "entry": "e", "oracle": "o", "decl": "undefined", "special": None,
                        "waiver": None, "has_golden": True, "pin_id": "r", "ref": {"cell": "R"}}}
        verify.settle_rows(v.rows, planmod.Plan([], [j]), recs, {"o": [NAN] * 3}.get, b)
        self.assertEqual(v.rows[0].outcome, "blocked:garbage")
        self.assertFalse(v.passed)


class TimingAlarms(unittest.TestCase):
    """Two alarms say `clock`: what each saw is told apart, so that a slow fetch on a busy machine is not taken for the
    work outside the reported time that P11 plants, nor the other way round for P12."""

    def seen(self, inner=1.0, outer=1.0, fetch=0.0):
        from runner import config, judge
        rec = {"timing": {"inner_s": [inner], "outer_s": [outer], "cpu_s": [outer], "fetch_s": fetch, "loops": 1,
                          "noop_s": None}, "value": {"len": 4}}
        self.assertEqual(judge.timing_proof(rec, config.load()), next(iter(judge.timing_failures(rec, config.load())), (None,))[0])
        return list(judge.timing_failures(rec, config.load()))

    def test_each_clock_alarm_says_what_it_saw(self):
        from runner import judge
        self.assertEqual(self.seen(), [])
        self.assertEqual(self.seen(inner=0.1), [("clock", judge.OUTSIDE)])
        self.assertEqual(self.seen(fetch=0.5), [("clock", judge.IN_FETCH)])
        self.assertEqual(self.seen(inner=0.1, fetch=0.5), [("clock", judge.OUTSIDE), ("clock", judge.IN_FETCH)])

    def test_a_plant_that_shares_its_outcome_names_its_alarm(self):
        from runner import selftest
        clock = {pid for pid, _f, outcome, _n in selftest.BENCH if outcome == "no_verdict:clock"}
        self.assertEqual(clock, set(selftest.SEEN))


if __name__ == "__main__":
    unittest.main()


class ThreadsPlantUnderLoad(unittest.TestCase):
    """The selftest's P13 (more threads than declared) is shown by CPU time above wall time, which a
    busy machine cannot grant. Machine load must never read as a missed plant, and never excuse one."""
    EXPECT = "ok/no_verdict:threads"
    CLOCK = "ok/no_verdict:clock"          # what a starved burn got before (the selftest then said MISSED)

    def run_plant(self, grants, results, wait_s=30.0):
        from runner import selftest
        grants, results, now, runs = iter(grants), iter(results), [0.0], []

        def once(k):
            runs.append(k)
            return next(results)
        got = selftest.threads_plant(self.EXPECT, once, granted=lambda: next(grants), wait_s=wait_s, pause_s=5.0,
                                     sleep=lambda s: now.__setitem__(0, now[0] + s), clock=lambda: now[0])
        return got, runs

    def test_a_quiet_machine_runs_it_once(self):
        (got, why), runs = self.run_plant([4.0], [self.EXPECT])
        self.assertEqual((got, why, runs), (self.EXPECT, None, [0]))

    def test_a_busy_machine_refuses_and_never_runs_it(self):
        """The planted load: the machine grants a third of a CPU for as long as the selftest waits."""
        (got, why), runs = self.run_plant([0.36] * 50, [])
        self.assertEqual((got, runs), ("not run", []))
        self.assertIn("granted 0.36 CPU seconds per wall second", why)

    def test_load_that_arrives_during_the_run_is_no_miss(self):
        # quiet before, starved while it ran (the clock proof fails first), busy after: waited for,
        # then run again on a quiet machine
        (got, why), runs = self.run_plant([4.0, 0.4, 0.4, 4.0], [self.CLOCK, self.EXPECT])
        self.assertEqual((got, why, runs), (self.EXPECT, None, [0, 1]))

    def test_load_that_stays_is_refused_with_the_last_result(self):
        (got, why), runs = self.run_plant([4.0, 0.4] + [0.4] * 50, [self.CLOCK])
        self.assertEqual((got, runs), (self.CLOCK, [0]))
        self.assertIn("the threads proof needs more than one CPU", why)

    def test_a_miss_with_the_cpus_granted_is_a_miss(self):
        """The other planted fault: a threads proof that no longer fires. The machine granted the
        CPUs before and after, so load excuses nothing: no refusal, the selftest reports MISSED."""
        (got, why), runs = self.run_plant([4.0, 4.0], [self.CLOCK])
        self.assertEqual((got, why, runs), (self.CLOCK, None, [0]))

    def test_the_result_line_and_the_exit_status(self):
        from runner import selftest
        res = selftest.Result()
        res.add("P13", self.EXPECT, "not run", "more threads than the one declared", refused="busy")
        self.assertTrue(res.lines[0].startswith("P13  REFUSED"))
        self.assertEqual((res.flagged, res.refused), (0, 1))
        res.add("P13", self.EXPECT, self.CLOCK, "more threads than the one declared")
        self.assertIn("MISSED", res.lines[1])

    def test_each_line_is_said_as_it_comes(self):
        from runner import selftest
        said = []
        res = selftest.Result(said.append)
        res.add("P13", "a", "a", "note")
        self.assertEqual(said, res.lines)
        self.assertEqual(len(said), 1)

    def test_a_selftest_that_hangs_ends_itself_and_names_the_plant(self):
        code = ("import sys, time\nfrom runner import selftest as s\n"
                "def here_it_hangs(res):\n    res.add('BE', 'x', 'x', 'the one before')\n    time.sleep(100)\n"
                "s.part_objects = here_it_hangs\nsys.exit(s.main(only=['BE', 'BT', 'BW'], silent_s=float(sys.argv[1])))\n")
        t = time.monotonic()
        p = subprocess.run([sys.executable, "-c", code, "8"], cwd=ROOT, capture_output=True, text=True, timeout=90)
        self.assertLess(time.monotonic() - t, 60)
        self.assertEqual(p.returncode, 1)
        self.assertIn("after BE; next in the list: BT, BW", p.stdout)
        self.assertNotIn("plants 1, flagged 1  (", p.stdout)                 # the line the workflows wait for
        self.assertIn("in here_it_hangs", p.stderr)

    def test_the_burn_measure_reads_cpu_per_wall(self):
        from runner.adapters import stub_fault
        self.assertGreater(stub_fault.granted_cpus(2, 0.2), 0.0)
