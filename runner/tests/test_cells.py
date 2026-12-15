"""Reference format 2: non-numbers are out of band (runner/cells.py), and the judge matches them only
with themselves. Planted faults: a candidate that answers an in-band marker where the reference has
no value, a reference that holds a genuine -1, a non-number the manifest entry does not declare, and
cells that format 2 does not spell."""
import math
import os
import tempfile
import unittest

from runner import cells, judge, references as refs, schema
from runner.schema import Outcome

TOL = {"abs": 0.0, "rel": 1e-9}
NA, NAN, INF = cells.NA, math.nan, math.inf


def outcome(ours, ref, tol=TOL):
    return judge.compare(ours, ref, [], tol)[0]


class Codec(unittest.TestCase):
    def test_tokens_round_trip(self):
        for x, text in ((NAN, "nan"), (INF, "inf"), (-INF, "-inf"), (NA, "NA"), (-1.0, "-1"), (-999.0, "-999"),
                        (0.1, "0.10000000000000001"), (-0.0, "-0")):
            self.assertEqual(cells.format_cell(x), text)
            back = cells.parse_cell(text)
            self.assertEqual(cells.kind(back), cells.kind(x), text)
            self.assertEqual(cells.bits(back), cells.bits(x)) if x == x else None

    def test_na_is_a_nan_told_apart_by_its_bits(self):
        self.assertTrue(NA != NA and NA != -999.0 and NA != -1.0)
        self.assertTrue(cells.is_na(NA))
        self.assertFalse(cells.is_na(NAN) or cells.is_na(-1.0) or cells.is_na(INF))
        self.assertEqual(cells.kind(float(NA)), "NA")          # float() keeps the payload
        self.assertEqual(cells.bits(NA), 0x7FF80000000007A2)

    def test_format_2_refuses_what_it_does_not_spell(self):
        for tok in ("NaN", "Inf", "-Inf", "-nan", "1e999", "-1e999", "infinity", "", "1,5", "0x10", "+nan"):
            with self.assertRaises(cells.CellError, msg=tok):
                cells.parse_cell(tok)

    def test_format_1_is_read_as_it_was(self):
        """A pack of format 1 (no golden/FORMAT) keeps its meaning: NA and NaN were both NaN, the area
        markers were numbers."""
        rows = cells.parse_text("value\nNA\nNaN\n-999\nInf\n\n1 NA\n", 1)
        self.assertTrue(math.isnan(rows[0]) and not cells.is_na(rows[0]))
        self.assertTrue(math.isnan(rows[1]))
        self.assertEqual(rows[2], -999.0)
        self.assertEqual(rows[3], INF)
        self.assertEqual(rows[4], ())
        self.assertTrue(math.isnan(rows[5][1]) and not cells.is_na(rows[5][1]))

    def test_format_of_a_directory(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(cells.format_of(d), 1)
            with open(os.path.join(d, "FORMAT"), "w") as f:
                f.write("2\n")
            self.assertEqual(cells.format_of(d), 2)
            with open(os.path.join(d, "FORMAT"), "w") as f:
                f.write("3\n")
            with self.assertRaises(cells.CellError):
                cells.format_of(d)

    def test_the_committed_tree_is_format_2(self):
        golden = os.path.join(os.path.dirname(__file__), "..", "..", "harness", "golden")
        self.assertEqual(cells.format_of(golden), cells.FORMAT)

    def test_canonical_text_spells_na_as_null(self):
        """The canonical text (and the digest) of a vector keeps NA apart from NaN, and reads back."""
        text = schema.values_text([1.0, NA, NAN, -INF])
        self.assertEqual(text, "[1.0,null,NaN,-Infinity]")
        back = schema.values_from_text(text)
        self.assertEqual([cells.kind(x) for x in back], ["num", "NA", "nan", "-inf"])
        self.assertNotEqual(schema.values_digest([NA]), schema.values_digest([NAN]))


class Judge(unittest.TestCase):
    def test_marker_answer_where_the_reference_has_no_value_fails(self):
        """The plant of B26 and B33: a candidate answering -999 (or -1, or NaN) where the reference
        says no value is a mismatch, and so is NA where the reference holds -999 as a number."""
        for ours in ([-999.0], [-1.0], [NAN], [0.0], [INF]):
            self.assertEqual(outcome(ours, [NA]), Outcome.mismatch_value, ours)
        self.assertEqual(outcome([NA], [-999.0]), Outcome.mismatch_value)
        self.assertEqual(outcome([NA], [NA]), Outcome.match)

    def test_a_genuine_minus_one_is_a_number(self):
        """A reference -1 (an assortativity of -1, a correlation of -1) is matched by -1 only, never by
        a non-number; read from its file it is the number -1."""
        ref = refs.parse_golden_text("value\n-1\n-999\n")
        self.assertEqual(ref, [-1.0, -999.0])
        self.assertEqual(outcome([-1.0, -999.0], ref), Outcome.match)
        for ours in ([NAN, -999.0], [NA, -999.0], [-1.0, NA], [-1.0, NAN]):
            self.assertNotEqual(outcome(ours, ref), Outcome.match, ours)

    def test_nan_matches_nan_and_infinities_their_sign(self):
        self.assertEqual(outcome([NAN, INF, -INF], [NAN, INF, -INF]), Outcome.match)
        self.assertEqual(outcome([INF], [-INF]), Outcome.mismatch_value)
        self.assertEqual(outcome([-1000.0], [INF]), Outcome.mismatch_value)

    def test_modes_keep_non_numbers_apart(self):
        for mode in ("values", "sorted", "partition", "sets"):
            a = refs.mode_values([1.0, NA, 2.0], mode)
            b = refs.mode_values([1.0, NAN, 2.0], mode)
            self.assertEqual(outcome(a, a), Outcome.match, mode)
            self.assertNotEqual(outcome(a, b), Outcome.match, mode)
        # a partition whose labels are all "no value" is not the partition of one group
        self.assertNotEqual(outcome(refs.mode_values([0.0, 0.0], "partition"),
                                    refs.mode_values([NA, NA], "partition")), Outcome.match)


class Declared(unittest.TestCase):
    def tree(self, d, text, fmt="2"):
        g = os.path.join(d, "golden")
        os.makedirs(os.path.join(g, "o", "f"))
        if fmt:
            with open(os.path.join(g, "FORMAT"), "w") as f:
                f.write(fmt + "\n")
        p = os.path.join(g, "o", "f", "e.csv")
        with open(p, "w") as f:
            f.write(text)
        return p

    def test_a_non_number_the_entry_does_not_declare_is_refused(self):
        """NaN matches NaN only where the manifest says NaN is the answer: a reference holding a
        token its entry does not list in non_numbers is refused, not judged."""
        with tempfile.TemporaryDirectory() as d:
            p = self.tree(d, "value\n1\nnan\n")
            vals, why = refs.read_reference(p, {"non_numbers": ["nan"]})
            self.assertEqual(why, None)
            self.assertTrue(math.isnan(vals[1]))
            for spec in ({}, {"non_numbers": ["NA"]}, {"non_numbers": ["inf", "-inf"]}):
                vals, why = refs.read_reference(p, spec)
                self.assertIsNone(vals)
                self.assertIn("nan", why)

    def test_a_cell_format_2_does_not_spell_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            p = self.tree(d, "value\nNaN\n")
            vals, why = refs.read_reference(p, {"non_numbers": ["nan"]})
            self.assertIsNone(vals)
            self.assertIn("NaN", why)

    def test_format_1_needs_no_declaration(self):
        with tempfile.TemporaryDirectory() as d:
            p = self.tree(d, "value\nNaN\n-999\n", fmt=None)
            vals, why = refs.read_reference(p, {})
            self.assertIsNone(why)
            self.assertEqual(vals[1], -999.0)


if __name__ == "__main__":
    unittest.main()
