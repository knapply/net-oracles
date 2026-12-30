"""The verify lane as a gate: each test plants one way the lane could pass a wrong candidate and
checks that it fails. Pure functions and synthetic files only; no candidate and no goldens."""
import contextlib
import io
import json
import math
import os
import shutil
import tempfile
import unittest

from runner import cells, config, judge as judgemod, plan as planmod, references as refs, verify
from runner.schema import Outcome

EXAMPLE = os.path.join(config.REPO, "examples", "candidate-networkx")

INF, NAN = math.inf, math.nan
TOL0 = {"abs": 0.0, "rel": 0.0}
TOL9 = {"abs": 0.0, "rel": 1e-9}


class FirstLook(unittest.TestCase):
    """A row without a pin outside the gate: what can be tested is, and the rest is not judged."""
    META = {"special": None, "decl": "differs", "waiver": "tag", "mode": "values", "expect": [{"scale": 2.0}],
            "decl_reason": "", "range": None, "has_golden": True}

    def look(self, ours, ref, **kw):
        meta = dict(self.META, **kw)
        self.assertEqual(verify.settle(meta, ours, ref, TOL9, None, None)[0], verify.UNPINNED)      # the gate
        out, _d, cls = verify.first_look(meta, ours, ref, TOL9, None)
        return str(out), str(cls)

    def test_a_value_that_fits_neither_the_reference_nor_the_declared_difference_fails(self):
        self.assertEqual(self.look([1.0, 2.5], [2.0, 4.0])[0], "mismatch.value")

    def test_a_declared_difference_that_holds_is_documented(self):
        self.assertEqual(self.look([1.0, 2.0], [2.0, 4.0]), ("documented", "documented"))

    def test_a_row_with_nothing_to_hold_it_to_is_not_judged(self):
        self.assertEqual(self.look([1.0, 2.5], [2.0, 4.0], expect=None), ("not_judged", "unpinned"))
        self.assertEqual(self.look([1.0], [], decl="undefined", waiver=None, decl_reason="no value",
                                   has_golden=False),
                         ("not_judged", "unpinned"))

    def test_the_reason_is_told_without_a_pin(self):
        for kw, group, words in ((dict(why=verify.ONLY_ON), "no_source", "the source is compared on other networks"),
                                 (dict(why="undefined"), "no_source", "declared without a value there (two answers)"),
                                 (dict(why=verify.NOT_COMPUTED), "no_source", "not computed there")):
            m = dict(self.META, decl="undefined", waiver=None, decl_reason="two answers", has_golden=False, **kw)
            _o, detail, cls = verify.first_look(m, [1.0], [], TOL9, None)
            self.assertIn(words, detail)
            self.assertEqual((cls, verify.row_group(cls, m, detail)), (verify.UNPINNED, (group, kw["why"])))
        m = dict(self.META, expect=None)
        _o, detail, cls = verify.first_look(m, [1.0, 2.5], [2.0, 4.0], TOL9, None)
        self.assertEqual(verify.row_group(cls, m, detail), ("not_judged", verify.UNPINNED))

    def test_not_judged_neither_fails_nor_agrees(self):
        r = judgemod.Row("a/b/c", "verify", Outcome.not_judged)
        self.assertEqual(r.klass, "pass")
        self.assertNotEqual(r.outcome, Outcome.match)


class Command(unittest.TestCase):
    """What a mistyped command says."""

    def run_main(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            rc = verify.main(["--candidate", EXAMPLE, *args])
        return rc, out.getvalue()

    def test_an_unknown_fixture_is_an_error_that_names_the_nearest(self):
        rc, text = self.run_main("--fixtures", "karate,kitee")
        self.assertEqual(rc, 2)
        self.assertIn("no fixture named kitee (nearest: kite)", text)

    def test_entries_that_select_nothing_are_an_error(self):
        rc, text = self.run_main("--fixtures", "karate", "--entries", "^degre_all$")
        self.assertEqual(rc, 2)
        self.assertIn("selects none of the candidate's", text)

    def test_nothing_is_written_into_the_repository_by_default(self):
        self.assertFalse(hasattr(verify, "DEFAULT_OUT"))
        seen = []
        real = verify.run_verify
        verify.run_verify = lambda cfg, cand, refs_dir, out_dir, *a, **kw: (seen.append(out_dir),
                                                                          (_ for _ in ()).throw(RuntimeError("stop")))
        try:
            self.assertEqual(self.run_main()[0], 2)
        finally:
            verify.run_verify = real
        self.assertFalse(os.path.abspath(seen[0]).startswith(config.REPO + os.sep))


class CanaryOutcomeTests(unittest.TestCase):
    """A canary passes only at the outcome it was planted for."""

    def test_canary_at_another_failing_outcome_is_a_hole(self):
        r = judgemod.Row("canary-P1/x", "verify", "blocked:missing_tool", canary=True, expect=Outcome.mismatch_value)
        self.assertEqual(r.klass, "FAIL")
        r = judgemod.Row("canary-P1/x", "verify", Outcome.mismatch_value, canary=True, expect=Outcome.mismatch_value)
        self.assertEqual(r.klass, "pass")

    def test_judge_turns_an_unexpected_canary_outcome_into_a_harness_hole(self):
        j = planmod.Judgement(id="canary-P3/x", kind="verify", subject="s", ref={"value": [1.0, 2.0]},
                              canary=True, expect=Outcome.mismatch_shape)
        recs = {"s": {"key": "s", "status": "crash", "detail": "adapter exited before hello"}}
        v = judgemod.judge(planmod.Plan([], [j]), recs, lambda name: None, {})
        self.assertEqual(v.rows[0].outcome, Outcome.harness_hole)
        self.assertIn("expected mismatch.shape", v.rows[0].detail)
        self.assertFalse(v.passed)

    def test_every_canary_names_its_outcome_and_row_kind(self):
        kinds = {k for _, k, _ in verify.CANARIES}
        self.assertTrue({"plain", "ordered", "partial"} <= kinds)
        for pid, kind, want in verify.CANARIES:
            self.assertTrue(want, pid)
        self.assertIn("INF", {p for p, _, _ in verify.CANARIES})

    def test_ordered_and_partial_faults_cross_the_tolerance(self):
        for mode in ("ge", "le"):
            for b in (0.0, 5.0, -3.0, 1e9):
                for tol in (TOL0, TOL9, {"abs": 1e-6, "rel": 1e-3}):
                    a = verify.fault_value("ORD", mode, b, tol)
                    self.assertEqual(verify.ordered_outcome(mode, [a], [b], tol)[0], Outcome.mismatch_value)
                    a = verify.fault_value("INF", mode, b, tol)
                    self.assertTrue(math.isinf(a))
                    self.assertEqual(verify.ordered_outcome(mode, [a], [b], tol)[0], Outcome.mismatch_value)
        a = verify.fault_value("PART", None, 2.0, TOL9)
        self.assertEqual(verify.partial_outcome([a, 1.0], [2.0, NAN], TOL9)[0], Outcome.mismatch_value)


class OrderedInfinityTests(unittest.TestCase):
    """The ge/le slack must not swallow an infinity."""

    def test_infinity_on_the_wrong_side_is_a_mismatch(self):
        for tol in (TOL0, TOL9, {"abs": 1e-9, "rel": 1e-6}):
            self.assertEqual(verify.ordered_outcome("ge", [-INF], [5.0], tol)[0], Outcome.mismatch_value)
            self.assertEqual(verify.ordered_outcome("le", [INF], [5.0], tol)[0], Outcome.mismatch_value)
            self.assertEqual(verify.ordered_outcome("ge", [1.0], [INF], tol)[0], Outcome.mismatch_value)
            self.assertEqual(verify.ordered_outcome("le", [1.0], [-INF], tol)[0], Outcome.mismatch_value)

    def test_any_infinity_in_a_one_sided_row_is_a_mismatch(self):
        # M2: an infinity on the bound's own side used to match, so +inf passed every ge row
        for tol in (TOL0, TOL9):
            self.assertEqual(verify.ordered_outcome("ge", [INF], [5.0], tol)[0], Outcome.mismatch_value)
            self.assertEqual(verify.ordered_outcome("le", [-INF], [5.0], tol)[0], Outcome.mismatch_value)
            self.assertEqual(verify.ordered_outcome("ge", [INF], [INF], tol)[0], Outcome.mismatch_value)
            self.assertEqual(verify.ordered_outcome("le", [-INF], [-INF], tol)[0], Outcome.mismatch_value)


class FlattenTests(unittest.TestCase):
    """Group boundaries cannot be confused with an infinite value."""

    def test_groups_are_prefixed_with_their_length(self):
        a = refs.mode_values([(1.0, INF), (2.0,)], "values")
        b = refs.mode_values([(1.0,), (INF, 2.0)], "values")
        self.assertNotEqual(a, b)
        self.assertEqual(a, [-INF, 2.0, 2.0, 1.0, INF, 1.0, 2.0])

    def test_empty_groups_are_not_a_plain_vector_of_zeros(self):
        self.assertNotEqual(refs.mode_values([(), (), ()], "values"), refs.mode_values([0.0, 0.0, 0.0], "values"))

    def test_plain_vectors_stay_plain(self):
        self.assertEqual(refs.mode_values([1.0, (2.0,), INF], "values"), [1.0, 2.0, INF])


class DeclaredFileTests(unittest.TestCase):
    """Entries of expect/documented.toml that name nothing, or no longer apply, are reported."""

    def setUp(self):
        self.manifest = [("a", "deg", {"oracles": {"igraph": {}, "sna": {}}})]
        self.catalog = {"karate": {}, "empty": {}}

    def test_misspelt_entries(self):
        declared = {("karate", "deg", "igraph"): "r", ("karte", "deg", "igraph"): "r",
                    ("karate", "degre", "igraph"): "r", ("karate", "deg", "networkx"): "r"}
        bad = verify.declared_problems(declared, self.manifest, self.catalog)
        self.assertEqual(len(bad), 3)
        self.assertTrue(all("names no" in x for x in bad), bad)

    def test_stale_entries(self):
        rows = [{"id": "karate/deg/igraph", "fixture": "karate", "entry": "deg", "oracle": "igraph",
                 "outcome": "match", "waiver": "file"}]
        stale = verify.stale_declarations({("karate", "deg", "igraph"): "r", ("empty", "deg", "sna"): "r"}, rows,
                                          planned={"karate/deg/igraph", "empty/deg/sna"})
        self.assertEqual(len(stale), 2)


class GateTests(unittest.TestCase):
    """The gate refuses filters and holds the plan to a committed shape."""

    def test_gate_refuses_filters_and_writes(self):
        pack = ["--pack", "p.tar.zst", "--pack-sha256", "0" * 64, "--base", "b"]
        # M3: --pin and --write-expect rewrite what the gate is held to
        for extra in (["--fixtures", "karate"], ["--entries", "^degree"], ["--no-canaries"], ["--refs", "/x"],
                      ["--mutate"], ["--pin"], ["--write-expect"]):
            with self.assertRaises(SystemExit) as c, contextlib.redirect_stderr(io.StringIO()):
                verify.main(["--candidate", "c", "--gate"] + pack + extra)
            self.assertEqual(c.exception.code, 2, extra)

    def test_gate_needs_a_base_and_an_empty_out(self):
        d = tempfile.mkdtemp()
        pack = ["--pack", "p.tar.zst", "--pack-sha256", "0" * 64]
        with open(os.path.join(d, "left-over"), "w") as f:
            f.write("x")
        for extra in ([], ["--base", "b", "--out", d]):
            with self.assertRaises(SystemExit) as c, contextlib.redirect_stderr(io.StringIO()):
                verify.main(["--candidate", "c", "--gate"] + pack + extra)
            self.assertEqual(c.exception.code, 2, extra)
        for extra in (["--base", "b"], ["--accept-expect-change"]):
            with self.assertRaises(SystemExit) as c, contextlib.redirect_stderr(io.StringIO()):
                verify.main(["--candidate", "c"] + pack + extra)
            self.assertEqual(c.exception.code, 2, extra)

    def test_gate_reads_only_a_pack(self):
        for args in ([], ["--pack-sha256", "0" * 64]):
            with self.assertRaises(SystemExit) as c:
                verify.main(["--candidate", "c", "--gate"] + args)
            self.assertEqual(c.exception.code, 2)

    def test_gate_needs_the_candidates_pin(self):
        d = tempfile.mkdtemp()
        cand = os.path.join(d, "cand")
        shutil.copytree(EXAMPLE, cand)
        os.remove(os.path.join(cand, "pin.toml"))
        base = os.path.join(d, "base")
        shutil.copytree(cand, base)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = verify.main(["--candidate", cand, "--gate", "--pack", os.path.join(d, "p.tar.zst"),
                              "--out", os.path.join(d, "out"), "--base", base])
        self.assertEqual(rc, 2)
        self.assertIn("pin.toml", out.getvalue())

    def test_a_pack_is_held_to_the_pin(self):
        d = tempfile.mkdtemp()
        for sub in ("fixtures", "manifest", "golden"):
            os.makedirs(os.path.join(d, sub))
        pin = {"tag": "2026.12.1", "commit": "a" * 40, "refpack_sha256": "b" * 64}
        with open(os.path.join(d, "PACK.json"), "w") as f:
            json.dump({"schema": refs.PACK_SCHEMA, "kind": "refpack", "version": "2026.12.1",
                       "harness_commit": "a" * 40}, f)
        self.assertEqual(refs.pin_problems(d, pin, "b" * 64), [])
        self.assertTrue(refs.pin_problems(d, pin, "c" * 64))
        self.assertTrue(refs.pin_problems(d, dict(pin, tag="2026.12.2"), "b" * 64))
        self.assertTrue(refs.pin_problems(d, dict(pin, commit="c" * 40), "b" * 64))
        self.assertTrue(refs.pin_problems(d, {"tag": "2026.12.1"}, "b" * 64))

    def test_a_pack_without_its_markers_is_refused(self):
        d = tempfile.mkdtemp()
        for sub in ("fixtures", "manifest", "golden"):
            os.makedirs(os.path.join(d, sub))
        cells.write_format(os.path.join(d, "golden"))
        self.assertEqual(refs.check_dir(d), [])
        bad = refs.check_dir(d, pack=True)
        self.assertTrue(any("PACK.json" in x for x in bad) and any("FILES.sha256" in x for x in bad), bad)
        with open(os.path.join(d, "PACK.json"), "w") as f:
            json.dump({"schema": refs.PACK_SCHEMA, "kind": "refpack"}, f)
        self.assertTrue(refs.check_dir(d, pack=True))
        self.assertTrue(refs.check_dir(d))

    def test_a_pack_with_another_digest_is_refused(self):
        d = tempfile.mkdtemp()
        p = os.path.join(d, "refpack-x.tar.zst")
        with open(p, "wb") as f:
            f.write(b"not a pack")
        with self.assertRaises(refs.ReferenceError_):
            refs.open_pack(p, "0" * 64, os.path.join(d, "out"))

    def test_expectation_drift_is_reported(self):
        rows = [{"id": "karate/deg/igraph", "graph": "karate"}, {"id": "karate/deg/sna", "graph": "karate"},
                {"id": "empty/deg/igraph", "graph": "empty"}]
        exp = verify.plan_shape(rows)
        self.assertEqual(verify.shape_problems(exp, exp), [])
        fewer = verify.plan_shape(rows[:2])
        self.assertTrue(verify.shape_problems(exp, fewer))
        renamed = verify.plan_shape(rows[:2] + [{"id": "empty/deg/sna", "graph": "empty"}])
        self.assertTrue(verify.shape_problems(exp, renamed))
        text = verify.shape_text(exp)
        self.assertEqual(verify.parse_shape(text), exp)

    def test_canaries_are_not_counted_in_required(self):
        rows = [judgemod.Row("karate/deg/igraph", "verify", Outcome.match),
                judgemod.Row("canary-P1/karate/deg/igraph", "verify", Outcome.mismatch_value, canary=True,
                             expect=Outcome.mismatch_value)]
        s = verify.summarize(judgemod.Verdict(rows, 1, 1), 1, 0.0, verify.Built(), "p" * 40, {})
        self.assertEqual(s["required"], 1)
        self.assertEqual((s["canaries"], s["canaries_expected"]), (1, 1))


class VacuousTests(unittest.TestCase):
    """An empty-against-empty match is its own class, not a match."""

    def test_vacuous(self):
        meta = {"decl": None, "special": None, "has_golden": True, "waiver": None}
        out = verify.settle(meta, [], [], TOL9, None, None)
        self.assertEqual((out[0], out[2]), (Outcome.match, "vacuous"))
        out = verify.settle(meta, [1.0], [1.0], TOL9, None, None)
        self.assertEqual((out[0], out[2]), (Outcome.match, "match"))


if __name__ == "__main__":
    unittest.main()
