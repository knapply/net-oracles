"""runner/declared.py: the forms of a documented difference (`expect`, harness/declared.md) and
their verdict on a tool's vector against the established one."""
import math
import unittest

from runner import declared as d, objects, references as refs

TOL = {"abs": 0.0, "rel": 1e-12}
X = [1.0, 2.0, 3.0]


class Forms(unittest.TestCase):
    def test_well_formed(self):
        for e in ([{"scale": 2}], [{"within": {"rel": 1e-6}}], [{"values": [0, "nan", "inf"]}],
                  [{"ge": True}], [{"le": True}], [{"permutation": True}], [{"same_as": "sna"}],
                  [{"values": [0]}, {"scale": 0.5}]):
            self.assertEqual(d.problems(e, ("sna",)), [], e)

    def test_malformed(self):
        for e in ([], {"scale": 2}, [{"scale": 2, "ge": True}], [{"scale": "two"}], [{"scale": 1}],
                  [{"within": {"tol": 1}}], [{"values": []}], [{"twice": True}], [{"same_as": "nobody"}],
                  [{"ge": False}], [{"property": "no_such_check"}]):
            self.assertTrue(d.problems(e, ("sna",)), e)

    def test_each_mode_takes_the_forms_that_mean_something_there(self):
        every = {"scale": 2, "within": {"abs": 1}, "values": [0], "ge": True, "le": True, "permutation": True,
                 "same_as": "sna", "property": "mis_check"}
        for mode, forms in d.FORMS_OF.items():
            for k, v in every.items():
                got = d.problems([{k: v}], ("sna",), mode)
                self.assertEqual(got == [], k in forms, (mode, k, got))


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

    def test_instead_in_every_mode(self):
        for mode in ("sorted", "sets", "partition", "distribution"):
            self.assertEqual(d.problems([{"instead": [-1]}], (), mode), [])
            self.assertEqual(d.holds([{"instead": [-1]}], [-1.0], X, TOL, None, mode)[0], True, mode)

    def test_sorted_lists_position_by_position(self):
        self.assertEqual(d.holds([{"scale": 2}], [2.0, 4.0, 6.0], X, TOL, None, "sorted")[0], True)
        self.assertEqual(d.holds([{"scale": 2}], [2.0, 4.0, 7.0], X, TOL, None, "sorted")[0], False)
        self.assertEqual(d.holds([{"within": {"abs": 0.1}}], [1.0, 2.05, 3.0], X, TOL, None, "sorted")[0], True)
        self.assertEqual(d.holds([{"within": {"abs": 0.1}}], [1.0, 2.5, 3.0], X, TOL, None, "sorted")[0], False)

    def test_one_sided_groups(self):
        sets = lambda *g: refs.mode_values(list(g), "sets")  # noqa: E731
        x = sets((0.0, 1.0, 2.0), (3.0, 4.0))
        for t, le, ge in ((sets((0.0, 1.0), (3.0, 4.0)), True, False),        # one part is smaller
                          (sets((0.0, 1.0, 2.0)), True, False),               # a group left out
                          (sets((0.0, 1.0, 2.0, 5.0), (3.0, 4.0)), False, True),
                          (sets((0.0, 3.0), (3.0, 4.0)), False, False)):      # across two groups
            self.assertEqual(d.holds([{"le": True}], t, x, TOL, None, "sets")[0], le, t)
            self.assertEqual(d.holds([{"ge": True}], t, x, TOL, None, "sets")[0], ge, t)
        part = [0.0, 0.0, 1.0, 1.0]
        for t, le, ge in (([0.0, 1.0, 2.0, 2.0], True, False), ([0.0] * 4, False, True),
                          ([0.0, 1.0, 0.0, 1.0], False, False)):
            self.assertEqual(d.holds([{"le": True}], t, part, TOL, None, "partition")[0], le, t)
            self.assertEqual(d.holds([{"ge": True}], t, part, TOL, None, "partition")[0], ge, t)

    def test_a_bound_entry_is_a_plain_vector(self):
        self.assertEqual(d.holds([{"values": [0]}], [0.0, 2.0, 3.0], X, TOL, None, "le")[0], True)
        self.assertEqual(d.holds([{"values": [0]}], [0.5, 2.0, 3.0], X, TOL, None, "le")[0], False)

    def test_property_reads_the_answer_and_the_graph(self):
        g = objects.Graph(3, False, [(0, 1, 1.0), (1, 2, 1.0)])
        e = [{"property": "greedy_color_valid"}]
        x = [0.0, 1.0, 0.0]
        self.assertEqual(d.holds(e, [1.0, 0.0, 1.0], x, TOL, graph=g)[0], True)
        ok, why = d.holds(e, [1.0, 1.0, 0.0], x, TOL, graph=g)
        self.assertEqual(ok, False)
        self.assertIn("greedy_color_valid: test 1 of 2 gives 0.0", why)
        self.assertEqual(d.holds(e, [1.0, 0.0], x, TOL, graph=g)[0], False)     # no colouring at all
        self.assertIsNone(d.holds(e, [1.0, 1.0, 0.0], x, TOL)[0])               # no graph: undecided

    def test_length(self):
        self.assertEqual(d.holds([{"scale": 2}], [2.0, 4.0], X, TOL)[0], False)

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
