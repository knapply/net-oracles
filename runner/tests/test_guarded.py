"""A check of a candidate's object is a verdict on one row, whatever the answer: runner/guarded.py, and the row
outcomes of runner/verify.py for answers that break, stall or outgrow a check."""
import math
import os
import time
import unittest
from types import SimpleNamespace
from unittest import mock

from runner import guarded, judge as judgemod, objects, schema, verify
from runner.tests.test_objects import _harness, graph_of

PATH = objects.Graph(6, False, [(i, i + 1, 1.0) for i in range(5)])
ONE_EMPTY_LINE = [-math.inf, 1.0, 0.0]


def settle(check, answer, ref, graph=PATH, params=None, decl=None):
    """The row of one answer, as verify.settle_rows leaves it."""
    b = verify.Built()
    b.object_graphs["g"] = graph
    b.meta["r"] = {"fixture": "g", "entry": "e", "oracle": "o", "decl": decl, "special": None, "waiver": None,
                   "has_golden": True, "pin_id": "r", "other_side": None, "object": {"check": check},
                   "params": params or {}, "mode": "values"}
    answer = [float(x) for x in answer]
    rec = {"key": "r", "status": "ok", "detail": "",
           "value": {"len": len(answer), "blob": "a", "digest": schema.values_digest(answer)}}
    j = SimpleNamespace(id="r", subject="r", ref={"value": [float(x) for x in ref]}, tol={"abs": 0.0, "rel": 0.0})
    row = judgemod.Row("r", "value", "mismatch.value")
    verify.settle_rows([row], SimpleNamespace(judgements=[j]), {"r": rec}, {"a": answer}.get, b)
    return row


class Rows(unittest.TestCase):
    def test_coordinates_beyond_the_range_of_a_square(self):
        row = settle("classical_scaling", [-math.inf, 6.0] + [2.0, 1e200, 1e200, 2.0, 1e200, -1e200] * 3, [0.0] * 4,
                     params={"k": 2})
        self.assertEqual(row.klass, "FAIL")

    def test_an_empty_line(self):
        for check in ("closed_tour", "five_closed_tours", "fluid_group_count", "two_matchings_valid", "maximum_flow",
                      "christofides_tour_valid", "junction_tree_valid", "planar_embedding_valid", "tour_walks_valid"):
            for answer in (ONE_EMPTY_LINE, [-math.inf, 6.0] + [0.0] * 6, [-math.inf, 2.0, 1.0, 1.0, 0.0]):
                row = settle(check, answer, [1.0])
                self.assertEqual(row.klass, "FAIL", check)
                self.assertNotIn("fails on this answer", row.detail, check)       # read, not stumbled over
        self.assertEqual(settle("tree_decomposition_valid", [-math.inf, 2.0, 1.0, 1.0, 0.0], [1.0, 1.0]).klass, "FAIL")

    def test_a_size_that_the_answer_states_is_not_allocated(self):
        params = {"cases": [[1, 1]], "family": "undirected"}
        for n in (1e18, 1e200, 1e9, -1.0, 0.5):
            t = time.monotonic()
            row = settle("degree_realization_valid", [-math.inf, 1.0, 2.0, n, 0.0], [-math.inf, 1.0, 2.0, 1.0, 1.0],
                         params=params)
            self.assertEqual(row.klass, "FAIL", n)
            self.assertLess(time.monotonic() - t, 60)

    def test_an_answer_too_large(self):
        row = settle("maximal_matching", [0.0] * 1_000_000, [1.0, 1.0])
        self.assertEqual((row.klass, str(row.outcome)), ("FAIL", "mismatch.shape"))
        self.assertIn("refused: ", row.detail)

    def test_one_arc_over_and_over_is_read_in_time_in_step_with_its_length(self):
        ring = objects.Graph(300, True, [(i, (i + 1) % 300, 1.0) for i in range(300)] +
                             [(i, (i + 7) % 300, 1.0) for i in range(300)])
        t = time.process_time()
        try:
            objects.evaluate({"check": "fas_eades_bound"}, ring, {}, [-math.inf, 90_000.0] + [2.0, 0.0, 1.0] * 90_000)
        except objects.ObjectError:
            pass
        self.assertLess(time.process_time() - t, 5)


class Undecided(unittest.TestCase):
    """The runner's own limit is no verdict on the answer."""

    def settle(self, **kw):
        def cannot(g, params, lines):
            raise objects.NotDecided("90 edge sets")
        with mock.patch.dict(objects.CHECKS, {"planted": cannot}):
            return settle("planted", [1.0], [1.0], **kw)

    def test_is_an_outcome_of_its_own(self):
        row = self.settle()
        self.assertEqual((str(row.outcome), row.info["class"], row.klass), ("undecided", verify.UNDECIDED, "pass"))
        self.assertIn("90 edge sets", row.detail)
        self.assertIn(verify.UNDECIDED, verify.NOT_VALUE_CHECKED)
        self.assertNotIn(verify.UNDECIDED, verify.AGREED)
        self.assertEqual(verify.row_group(verify.UNDECIDED, {}), ("undecided", "undecided"))

    def test_a_declared_undefined_cell_stays_undefined(self):
        row = self.settle(decl="undefined")
        self.assertEqual((str(row.outcome), row.info["class"]), ("undefined", "undefined"))

    def test_a_search_cut_short_is_not_an_error_of_the_answer(self):
        """state_migration: so many edges tie that not every choice can be followed, and an answer was called wrong
        where the search stopped."""
        g = graph_of(_harness().load_fixture("real_small_state_migration"))
        with mock.patch.object(objects, "GN_WORK", 1000):
            row = settle("girvan_newman", [0.0] * (g.n - 1) + [1.0], [1.0], graph=g, params={"k": 2})
        self.assertEqual(str(row.outcome), "undecided", row.detail)

    def test_the_summary_counts_both(self):
        groups = {g: {} for g in verify.GROUPS}
        groups["agreed"]["match"], groups["valid_only"]["valid_only"], groups["undecided"]["undecided"] = 5, 3, 2
        line = verify.verdict_line("run", True, groups)
        for words in ("5 rows agreed", "3 valid only", "2 undecided"):
            self.assertIn(words, line)


class Limits(unittest.TestCase):
    def test_what_a_call_gives(self):
        def raises(e):
            raise e
        self.assertEqual(guarded.call(lambda x: x + 1, 2), (guarded.OK, 3))
        self.assertEqual(guarded.call(raises, KeyError("a"), known=(KeyError,)), ("KeyError", "'a'"))
        how, why = guarded.call(raises, ZeroDivisionError("b"), known=(KeyError,))
        self.assertEqual((how, why), (guarded.FAILED, "ZeroDivisionError: b"))

    @unittest.skipUnless(hasattr(os, "fork"), "no process of its own here")
    def test_time_and_memory_have_an_end(self):
        def spins():
            while True:
                pass
        self.assertEqual(guarded.call(spins, cpu=1)[0], guarded.STOPPED)
        self.assertEqual(guarded.call(time.sleep, 60, wall=1)[0], guarded.STOPPED)
        self.assertEqual(guarded.call(lambda: len(bytearray(1 << 30)), extra=1 << 28)[0], guarded.STOPPED)
        self.assertEqual(guarded.call(lambda: 1), (guarded.OK, 1))                 # the caller is under no limit

    @unittest.skipUnless(hasattr(os, "fork"), "no process of its own here")
    def test_a_check_that_dies_is_a_verdict(self):
        self.assertEqual(guarded.call(os._exit, 7)[0], guarded.FAILED)


if __name__ == "__main__":
    unittest.main()
