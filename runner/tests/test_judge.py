import copy
import unittest

from runner import config, judge, plan as pm, schema
from runner.schema import Outcome
from runner.tests.test_schema import good

NAN = float("nan")
CFG = config.load()


class FakePlan:
    def __init__(self, js):
        self.judgements = js

    @property
    def required(self):
        return len(self.judgements)


def J(**kw):
    d = dict(id="j", kind="verify", subject="s", ref={"value": [1.0, 2.0, 3.0]}, others=[], tol={})
    d.update(kw)
    return pm.Judgement(**d)


def rec(key, values, status="ok"):
    r = good()
    r["key"] = key
    if status != "ok":
        r.update(status=status, value=None, timing=None)
    else:
        r["value"]["len"] = len(values)
    return r


def run(j, values, status="ok", blobs_extra=None, extra_recs=()):
    r = rec("s", values, status)
    recs = [r, *extra_recs]
    blobs = {"c" * 64: values}
    blobs.update(blobs_extra or {})
    r2 = r["value"]
    if r2:
        r2["blob"] = "c" * 64
    v = judge.judge(FakePlan([j]), recs, blobs.get, CFG)
    return v.rows[0].outcome, v


class CompareTests(unittest.TestCase):
    def test_outcomes(self):
        self.assertEqual(run(J(), [1.0, 2.0, 3.0])[0], "match")
        self.assertEqual(run(J(), [1.0, 2.0, 3.0 + 1e-6])[0], "mismatch.value")
        self.assertEqual(run(J(), [1.0, 2.0])[0], "mismatch.shape")
        self.assertEqual(run(J(), [3.0, 2.0, 1.0])[0], "mismatch.permuted")
        self.assertEqual(run(J(), [1.0, NAN, 3.0])[0], "mismatch.value")
        self.assertEqual(run(J(others=[{"value": [9.0, 9.0, 9.0]}]), [9.0, 9.0, 9.0])[0], "mismatch.swapped")

    def test_tolerance_is_what_it_says(self):
        self.assertEqual(run(J(tol={"rel": 1e-3}), [1.0, 2.0, 3.0 * 1.0005])[0], "match")
        self.assertEqual(run(J(tol={"abs": 0, "rel": 0}), [1.0, 2.0, 3.0 + 1e-12])[0], "mismatch.value")

    def test_special_values(self):
        j = J(ref={"value": [NAN, float("inf"), 0.0]})
        self.assertEqual(run(j, [NAN, float("inf"), -0.0])[0], "match")
        self.assertEqual(run(j, [1.0, float("inf"), 0.0])[0], "mismatch.value")
        self.assertEqual(run(j, [NAN, float("-inf"), 0.0])[0], "mismatch.value")

    def test_documented_undefined_and_blocked(self):
        self.assertEqual(run(J(documented="convention x"), [1.0, 2.0, 4.0])[0], "documented")
        self.assertEqual(run(J(undefined=True, ref={"value": [NAN]}), [NAN])[0], "undefined")
        self.assertEqual(run(J(undefined=True, ref={"value": [NAN]}), [0.0])[0], "mismatch.value")
        self.assertEqual(run(J(), [], status="crash")[0], "blocked:crash")
        out, v = run(J(), [], status="crash")
        self.assertFalse(v.passed)

    def test_a_documented_known_cell_is_held_to_its_declared_value(self):
        kw = dict(kind="known", documented="convention x", documented_value=[1.0, 2.0, 4.0])
        self.assertEqual(run(J(**kw), [1.0, 2.0, 4.0])[0], "documented")
        self.assertEqual(run(J(**kw), [1.0, 2.0, 5.0])[0], "drift")
        self.assertEqual(run(J(**kw), [1.0, 2.0])[0], "drift")
        self.assertEqual(run(J(**kw), [1.0, 2.0, 3.0])[0], "stale_waiver")
        self.assertEqual(run(J(kind="known", documented="convention x"), [1.0, 2.0, 4.0])[0], "unpinned")
        out, v = run(J(**kw), [1.0, 2.0, 5.0])
        self.assertFalse(v.passed)

    def test_a_known_cell_declared_unsupported_that_answers_is_stale(self):
        self.assertEqual(run(J(kind="known", allow_unsupported=True), [1.0, 2.0, 3.0])[0], "stale_waiver")
        out, v = run(J(kind="known", allow_unsupported=True), [], status="unsupported")
        self.assertEqual(out, "blocked:unsupported")
        self.assertTrue(v.passed)

    def test_missing_and_required_judged(self):
        v = judge.judge(FakePlan([J(), J(id="k", subject="t")]), [rec("s", [1.0, 2.0, 3.0])], {}.get, CFG)
        self.assertEqual(sorted(r.outcome for r in v.rows), ["blocked:garbage", "missing"])
        self.assertEqual((v.required, v.judged), (2, 1))
        self.assertFalse(v.passed)
        self.assertIn("required 2, judged 1", v.summary_lines())

    def test_reference_cell(self):
        j = J(ref={"cell": "r"})
        refrec = rec("r", [1.0, 2.0, 3.0])
        refrec["value"]["blob"] = "d" * 64
        out, _ = run(j, [1.0, 2.0, 3.0], extra_recs=[refrec], blobs_extra={"d" * 64: [1.0, 2.0, 3.0]})
        self.assertEqual(out, "match")
        bad = rec("r", [], status="timeout")
        self.assertEqual(run(j, [1.0, 2.0, 3.0], extra_recs=[bad])[0], "blocked:timeout")
        self.assertEqual(run(j, [1.0, 2.0, 3.0])[0], "missing")

    def test_canaries(self):
        out, v = run(J(canary=True, expect="mismatch.value"), [1.0, 2.0, 3.0])
        self.assertEqual(out, "harness_hole")
        self.assertFalse(v.passed)
        out, v = run(J(canary=True, expect="mismatch.value"), [9.0, 2.0, 3.0])
        self.assertEqual(out, "mismatch.value")
        self.assertTrue(v.passed)
        self.assertIn("canaries at their planted outcome 1 of 1", v.summary_lines())

    def test_a_canary_passes_only_at_its_named_outcome(self):
        out, v = run(J(canary=True, expect="mismatch.shape"), [9.0, 2.0, 3.0])
        self.assertEqual(out, "harness_hole")
        self.assertFalse(v.passed)
        out, v = run(J(canary=True), [9.0, 2.0, 3.0])
        self.assertFalse(v.passed, "a canary that names no outcome cannot pass")

    def test_cache_stale_rows(self):
        v = judge.judge(FakePlan([]), [], {}.get, CFG, [{"id": "x", "fields": ["subject.version"]}])
        self.assertEqual(v.rows[0].outcome, "cache_stale")
        self.assertEqual(v.rows[0].klass, "INFRA")


def brec(key, per_call, outer=None, cpu=None, fetch=0.001, noop=None, loops=1, nvals=3):
    r = good()
    r["key"] = key
    n = len(per_call)
    r["timing"] = {"inner_s": [t * loops for t in per_call],
                   "outer_s": outer or [t * loops + 0.0005 for t in per_call],
                   "cpu_s": cpu or [t * loops for t in per_call], "fetch_s": fetch, "loops": loops,
                   "noop_s": noop}
    return r


class BenchTests(unittest.TestCase):
    def verdict(self, a, b, **kw):
        j = pm.Judgement(id="b", kind="bench", subject="a", baseline="b", flags=kw.pop("flags", {}))
        v = judge.judge(FakePlan([j]), [brec("a", a, **kw), brec("b", b)], {}.get, CFG)
        return v.rows[0]

    def test_loss_win_tie(self):
        base = [0.10 + 0.001 * i for i in range(9)]
        self.assertEqual(self.verdict([t * 1.2 for t in base], base).outcome, "loss")
        self.assertEqual(self.verdict([t / 1.3 for t in base], base).outcome, "win")
        self.assertEqual(self.verdict(list(base), base).outcome, "tie")

    def test_too_few_samples(self):
        self.assertEqual(self.verdict([0.1] * 3, [0.1] * 3).outcome, "no_verdict:noisy")

    def test_reasons(self):
        base = [0.1 + 0.001 * i for i in range(9)]
        self.assertEqual(self.verdict(base, base, flags={"adapter_unproven": True}).outcome, "no_verdict:adapter_unproven")
        self.assertEqual(self.verdict(base, base, flags={"stale": True}).outcome, "no_verdict:stale")
        self.assertEqual(self.verdict(base, base, flags={"unequal_work": "different settings"}).outcome,
                         "no_verdict:unequal_work")
        slow_outer = [t * 2 for t in base]
        self.assertEqual(self.verdict(base, base, outer=slow_outer).outcome, "no_verdict:clock")
        self.assertEqual(self.verdict(base, base, fetch=0.5).outcome, "no_verdict:clock")
        long = [0.5 + 0.001 * i for i in range(9)]
        self.assertEqual(self.verdict(long, long, cpu=[t * 4 for t in long]).outcome, "no_verdict:threads")
        self.assertEqual(self.verdict(long, long, cpu=[t * 1.05 for t in long]).outcome, "tie")
        self.assertEqual(self.verdict(base, base, noop=0.05).outcome, "no_verdict:unresolved")

    def test_inner_longer_than_outer_is_a_clock_fault(self):
        base = [0.1 + 0.001 * i for i in range(9)]
        self.assertEqual(self.verdict(base, base, outer=[t / 2 for t in base]).outcome, "no_verdict:clock")

    def test_sub_millisecond_rows_are_not_headline(self):
        base = [0.0002 + 0.000001 * i for i in range(9)]
        r = self.verdict([t * 2 for t in base], base)
        self.assertEqual(r.outcome, "loss")
        self.assertFalse(r.headline)


if __name__ == "__main__":
    unittest.main()
