"""The candidate's value of every cell that is not value-checked (declared undefined, waived, a
partial table with nothing published) is pinned in the candidate's expect/pins.tsv and judged
against its pin. Pure functions; no candidate."""
import math
import os
import tempfile
import unittest

from runner import verify
from runner.schema import Outcome

INF, NAN = math.inf, math.nan
TOL0 = {"abs": 0.0, "rel": 0.0}
TOL9 = {"abs": 0.0, "rel": 1e-9}


class DigestTests(unittest.TestCase):
    """The candidate's value of an unchecked cell is pinned by a digest that is
    stable within the cell's tolerance and exact where the tolerance is zero."""

    def test_spelling_and_length(self):
        d = verify.value_digest
        self.assertNotEqual(d([NAN], TOL9), d([INF], TOL9))
        self.assertNotEqual(d([INF], TOL9), d([-INF], TOL9))
        self.assertNotEqual(d([], TOL9), d([NAN], TOL9))
        self.assertNotEqual(d([1.0], TOL9), d([1.0, 1.0], TOL9))
        self.assertEqual(d([-0.0], TOL0), d([0.0], TOL0))

    def test_tolerance_sets_the_precision(self):
        d = verify.value_digest
        self.assertEqual(d([0.1 + 0.2], TOL9), d([0.3], TOL9))
        self.assertNotEqual(d([0.1 + 0.2], TOL0), d([0.3], TOL0))
        self.assertNotEqual(d([1.0], TOL9), d([1.0 + 1e-6], TOL9))
        self.assertEqual(d([1e-17], {"abs": 1e-12, "rel": 1e-9}), d([-1e-17], {"abs": 1e-12, "rel": 1e-9}))


class PinCanaryTests(unittest.TestCase):
    def test_canaries_plant_in_waived_and_undefined_rows_and_expect_drift(self):
        by = {k: (p, w) for p, k, w in verify.CANARIES}
        self.assertEqual(by["documented"], ("DOC", verify.DRIFT))
        self.assertEqual(by["undefined"], ("UND", verify.DRIFT))


class PinTests(unittest.TestCase):
    """Declared-undefined and waived cells hold their pinned candidate value."""

    def pin(self, vals, relation, tol=TOL9):
        return {"relation": relation, "digest": verify.value_digest(vals, tol)}

    def test_declared_undefined_without_golden(self):
        meta = {"decl": "undefined", "special": None, "has_golden": False, "waiver": None}
        p = self.pin([2.0, 3.0], "noref")
        self.assertEqual(verify.settle(meta, [2.0, 3.0], [], TOL9, p, None)[:3:2], (Outcome.undefined, "undefined"))
        self.assertEqual(verify.settle(meta, [5.0, 3.0], [], TOL9, p, None)[0], verify.DRIFT)
        self.assertEqual(verify.settle(meta, [2.0, 3.0], [], TOL9, None, None)[0], verify.UNPINNED)

    def test_declared_undefined_with_golden_needs_a_reason_when_it_differs(self):
        meta = {"decl": "undefined", "special": None, "has_golden": True, "waiver": None}
        p = self.pin([2.0], "differs")
        self.assertEqual(verify.settle(meta, [2.0], [7.0], TOL9, p, None)[0], verify.UNEXPLAINED)
        self.assertEqual(verify.settle(meta, [2.0], [7.0], TOL9, p, "golden uses another convention")[0],
                         Outcome.undefined)
        p = self.pin([7.0], "agrees")
        self.assertEqual(verify.settle(meta, [7.0], [7.0], TOL9, p, None)[0], Outcome.undefined)
        self.assertEqual(verify.settle(meta, [7.0], [7.0], TOL9, p, "a reason that no longer applies")[0],
                         verify.STALE_REASON)

    def test_waived_cell(self):
        meta = {"decl": "differs", "special": None, "has_golden": True, "waiver": "cell"}
        p = self.pin([2.0], "differs")
        self.assertEqual(verify.settle(meta, [2.0], [7.0], TOL9, p, None)[0], Outcome.documented)
        self.assertEqual(verify.settle(meta, [3.0], [7.0], TOL9, p, None)[0], verify.DRIFT)
        self.assertEqual(verify.settle(meta, [7.0], [7.0], TOL9, p, None)[0], verify.DRIFT)
        self.assertEqual(verify.settle(meta, [7.0], [7.0], TOL9, self.pin([7.0], "differs"), None)[0],
                         verify.STALE_WAIVER)
        out = verify.settle(meta, [7.0], [7.0], TOL9, self.pin([7.0], "agrees"), None)
        self.assertEqual((out[0], out[2]), (Outcome.match, "waived_match"))

    def test_a_file_waiver_that_matches_is_stale(self):
        meta = {"decl": "differs", "special": None, "has_golden": True, "waiver": "file"}
        self.assertEqual(verify.settle(meta, [7.0], [7.0], TOL9, self.pin([7.0], "agrees"), None)[0],
                         verify.STALE_WAIVER)

    def test_tag_waiver_that_matches_is_a_match_held_by_its_pin(self):
        meta = {"decl": "differs", "special": None, "has_golden": True, "waiver": "tag"}
        p = self.pin([7.0], "agrees")
        self.assertEqual(verify.settle(meta, [7.0], [7.0], TOL9, p, None)[0], Outcome.match)
        self.assertEqual(verify.settle(meta, [8.0], [7.0], TOL9, p, None)[0], verify.DRIFT)

    def test_partial_table_without_published_entries_is_pinned(self):
        meta = {"decl": None, "special": "partial", "has_golden": True, "waiver": None}
        p = self.pin([4.0, 5.0], "vacuous")
        self.assertEqual(verify.settle(meta, [4.0, 5.0], [NAN, NAN], TOL9, p, None)[::2], (Outcome.match, "vacuous"))
        self.assertEqual(verify.settle(meta, [4.0, 6.0], [NAN, NAN], TOL9, p, None)[0], verify.DRIFT)

    def test_pins_file_round_trips(self):
        pins = {"karate/deg/igraph": {"relation": "differs", "digest": "0123456789abcdef"}}
        p = os.path.join(tempfile.mkdtemp(), "pins.tsv")
        verify.write_pins(p, pins)
        self.assertEqual(verify.load_pins(p), pins)


if __name__ == "__main__":
    unittest.main()
