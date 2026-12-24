"""runner/declared.py: the forms of a documented difference (`expect`, harness/declared.md) and
their verdict on a tool's vector against the established one."""
import math
import unittest

from runner import declared as d

TOL = {"abs": 0.0, "rel": 1e-12}
X = [1.0, 2.0, 3.0]


class Forms(unittest.TestCase):
    def test_well_formed(self):
        for e in ([{"scale": 2}], [{"within": {"rel": 1e-6}}], [{"values": [0, "nan", "inf"]}],
                  [{"ge": True}], [{"le": True}], [{"permutation": True}], [{"same_as": "sna"}],
                  [{"values": [0]}, {"scale": 0.5}], [{"same_as": "2 * sna"}]):
            self.assertEqual(d.problems(e, ("sna",)), [], e)

    def test_malformed(self):
        for e in ([], {"scale": 2}, [{"scale": 2, "ge": True}], [{"scale": "two"}], [{"scale": 1}],
                  [{"within": {"tol": 1}}], [{"values": []}], [{"twice": True}], [{"same_as": "nobody"}],
                  [{"ge": False}], [{"same_as": "2 * nobody"}], [{"same_as": "1 * sna"}], [{"same_as": "two * sna"}]):
            self.assertTrue(d.problems(e, ("sna",)), e)


class Holds(unittest.TestCase):
    def test_equal_holds_under_any_expect(self):
        self.assertEqual(d.holds([{"scale": 2}], X, X, TOL)[0], True)

    def test_scale(self):
        self.assertEqual(d.holds([{"scale": 2}], [2.0, 4.0, 6.0], X, TOL)[0], True)
        ok, why = d.holds([{"scale": 2}], [2.0, 4.0, 6.5], X, TOL)
        self.assertEqual(ok, False)
        self.assertIn("index 2", why)

    def test_values_per_element(self):
        e = [{"values": [0, "nan"]}]
        self.assertEqual(d.holds(e, [1.0, 0.0, math.nan], X, TOL)[0], True)
        self.assertEqual(d.holds(e, [1.0, 0.5, 3.0], X, TOL)[0], False)

    def test_within_is_a_bound(self):
        e = [{"within": {"abs": 1e-3}}]
        self.assertEqual(d.holds(e, [1.0, 2.0005, 3.0], X, TOL)[0], True)
        self.assertEqual(d.holds(e, [1.0, 2.5, 3.0], X, TOL)[0], False)

    def test_one_sided(self):
        self.assertEqual(d.holds([{"le": True}], [1.0, 1.5, 3.0], X, TOL)[0], True)
        self.assertEqual(d.holds([{"le": True}], [1.0, 2.5, 3.0], X, TOL)[0], False)
        self.assertEqual(d.holds([{"ge": True}], [1.0, 2.5, 3.0], X, TOL)[0], True)
        # a one-sided form holds the range of the measure too, on both sides
        self.assertEqual(d.holds([{"ge": True}], [1.0, 2.5, 3.0], X, TOL, rng=(0.0, 3.0))[0], True)
        self.assertEqual(d.holds([{"ge": True}], [1.0, 2.5, 3.5], X, TOL, rng=(0.0, 3.0))[0], False)
        self.assertEqual(d.holds([{"le": True}], [-1.0, 2.0, 3.0], X, TOL, rng=(0.0, 3.0))[0], False)

    def test_permutation(self):
        self.assertEqual(d.holds([{"permutation": True}], [3.0, 1.0, 2.0], X, TOL)[0], True)
        self.assertEqual(d.holds([{"permutation": True}], [3.0, 1.0, 1.0], X, TOL)[0], False)

    def test_instead_is_the_whole_output(self):
        e = [{"instead": [-1]}]
        self.assertEqual(d.problems(e), [])
        self.assertTrue(d.problems([{"instead": []}]))
        self.assertEqual(d.holds(e, [-1.0], X, TOL)[0], True)
        for t in ([1.0], [-1.0, -1.0, -1.0], [1.0, 2.0, -1.0], []):
            self.assertEqual(d.holds(e, t, X, TOL)[0], False, t)

    def test_length(self):
        self.assertEqual(d.holds([{"scale": 2}], [2.0, 4.0], X, TOL)[0], False)

    def test_same_as_with_a_factor(self):
        e = [{"same_as": "2 * sna"}]
        self.assertEqual(d.same_as(e), ["sna"])
        self.assertTrue(d.holds(e, [2.0, 6.0, 4.0], X, TOL, {"sna": [1.0, 3.0, 2.0]})[0])
        self.assertIs(d.holds(e, [1.0, 3.0, 2.0], X, TOL, {"sna": [1.0, 3.0, 2.0]})[0], False)
        self.assertIsNone(d.holds(e, [1.0, 3.0, 2.0], X, TOL)[0])

    def test_same_as(self):
        e = [{"same_as": "sna"}]
        t = [5.0, 2.0, 3.0]
        self.assertEqual(d.holds(e, t, X, TOL, {"sna": [5.0, 2.0, 3.0]})[0], True)
        self.assertEqual(d.holds(e, t, X, TOL, {"sna": [6.0, 2.0, 3.0]})[0], False)
        self.assertIsNone(d.holds(e, t, X, TOL, {"sna": None})[0])
        self.assertIsNone(d.holds(e, t, X, TOL)[0])

    def test_two_documented_sides(self):
        a, b = [0.0, 2.0, 3.0], [1.0, 2.0, 6.0]
        self.assertEqual(d.holds_pair([{"values": [0]}], a, [{"scale": 2}], b, TOL)[0], True)
        self.assertEqual(d.holds_pair([{"values": [0]}], a, [{"scale": 2}], [1.0, 2.0, 7.0], TOL)[0], False)
        self.assertEqual(d.holds_pair([{"values": [0]}], a, None, X, TOL)[0], True)
        self.assertIsNone(d.holds_pair(None, a, None, b, TOL)[0])


if __name__ == "__main__":
    unittest.main()
