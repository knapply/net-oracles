"""runner/declared.py: the forms of a documented difference (`expect`, harness/declared.md) and
their verdict on a tool's vector against the established one."""
import json
import math
import unittest
from pathlib import Path

import yaml

from runner import cells, declared as d, objects, places, references as refs

TOL = {"abs": 0.0, "rel": 1e-12}
X = [1.0, 2.0, 3.0]


class Forms(unittest.TestCase):
    def test_well_formed(self):
        for e in ([{"scale": 2}], [{"within": {"rel": 1e-6}}], [{"values": [0, "-inf", "inf"]}],
                  [{"ge": True}], [{"le": True}], [{"permutation": True}], [{"same_as": "sna"}],
                  [{"values": [0]}, {"scale": 0.5}], [{"same_as": "2 * sna"}]):
            self.assertEqual(d.problems(e, ("sna",)), [], e)

    def test_malformed(self):
        for e in ([], {"scale": 2}, [{"scale": 2, "ge": True}], [{"scale": "two"}], [{"scale": 1}], [{"scale": 0}],
                  [{"within": {"tol": 1}}], [{"values": []}], [{"twice": True}], [{"same_as": "nobody"}],
                  [{"ge": False}], [{"property": "no_such_check"}],
                  [{"same_as": "2 * nobody"}], [{"same_as": "1 * sna"}], [{"same_as": "two * sna"}]):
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

    def test_one_factor_for_the_whole_answer(self):
        x = [0.0, 3.5, 12.0, 7.25, 1.0]
        self.assertEqual(d.holds([{"scale": 2}], [0.0, 7.0, 12.0, 14.5, 1.0], x, TOL)[0], False)   # some doubled
        self.assertEqual(d.holds([{"scale": 2}], [2 * v for v in x], x, TOL)[0], True)
        self.assertEqual(d.holds([{"scale": 2}, {"scale": 3}], [0.0, 7.0, 36.0, 14.5, 2.0], x, TOL)[0], False)
        self.assertEqual(d.holds([{"scale": 2}, {"values": {"is": ["nan"], "at": [2]}}], [0.0, 7.0, math.nan, 14.5, 2.0], x, TOL)[0], True)

    def test_a_form_that_takes_in_every_answer_holds_nothing(self):
        ref, unit = [0.2, 0.9], (0.0, 1.0)
        wide, fine = {"within": {"abs": 1}}, {"within": {"abs": 0.05}}
        self.assertEqual(d.holding([wide, fine], "value", ref, unit), [fine])
        self.assertEqual(d.holding([{"within": {"abs": 0.8}}], "value", ref, unit), [])     # from 0.2 it reaches 0 and 1
        self.assertEqual(d.holding([{"within": {"rel": 1}}], "value", ref), [])
        self.assertEqual(d.bounding([{"ge": True}], [1.0, 1.0], unit), [])                  # at the top already
        self.assertEqual(d.bounding([{"ge": True}], [0.5, 1.0], unit), [{"ge": True}])
        reads_the_tool_alone = [{"values": [0]}, {"instead": [0]}, {"same_as": "sna"}, {"property": "mis_check"}]
        self.assertEqual(d.holding(reads_the_tool_alone, "value", ref), [])
        self.assertEqual(d.holding(reads_the_tool_alone, "tool", ref), reads_the_tool_alone[2:3])

    def test_values_per_element(self):
        e = [{"values": {"is": [0, "nan"], "at": [1, 2]}}]
        self.assertEqual(d.holds(e, [1.0, 0.0, math.nan], X, TOL)[0], True)
        self.assertEqual(d.holds(e, [1.0, 0.5, 3.0], X, TOL)[0], False)

    def test_a_constant_is_due_at_its_place_alone(self):
        nan, inf = math.nan, math.inf
        net = lambda n, directed, *edges: objects.Graph(n, directed, [(a, b, w) for a, b, w in edges], True)  # noqa: E731
        pathway = net(3, True, (0, 1, 1), (1, 2, 1))          # 0 reaches all, 2 is reached by all
        looped = net(2, False, (0, 1, 1), (1, 1, 1))
        cold = net(4, False, (0, 1, -1), (1, 2, -1), (2, 0, -1), (2, 3, -1), (3, 3, 5))
        for form, right, x, g, elsewhere in (
                ([0], [0.0, 2.0], [nan, 2.0], None, [nan, 0.0]),
                ({"is": [0], "at": "no_value"}, [0.0, 2.0], [nan, 2.0], None, [nan, 0.0]),
                ({"is": ["nan"], "at": {"established": 0}}, [nan, 2.0], [0.0, 2.0], None, [0.0, nan]),
                ({"is": [0], "at": [1]}, [3.0, 0.0], [3.0, 1.0], None, [0.0, 1.0]),
                # the numbers of two lines, `3 1` and `4 1`: the lengths are none of them
                ({"is": [0], "at": [1, 3]}, [-inf, 2.0, 2.0, 3.0, 0.0, 2.0, 4.0, 0.0], [-inf, 2.0, 2.0, 3.0, 1.0, 2.0, 4.0, 1.0],
                 None, [-inf, 2.0, 2.0, 0.0, 1.0, 2.0, 4.0, 1.0]),
                ({"is": [0], "at": "nodes_not_reaching_all"}, [0.5, 0.0, 0.0], [0.5, 1.0, nan], pathway, [0.0, 1.0, nan]),
                ({"is": [0], "at": "nodes_not_reached_by_all"}, [0.0, 0.0, 0.5], [nan, 1.0, 0.5], pathway, [nan, 1.0, 0.0]),
                ({"is": ["inf"], "at": "some_pair_unreached"}, [inf], [2.0], pathway, None),
                ({"is": ["inf"], "at": "only_node"}, [inf], [nan], net(1, False), None),
                ({"is": ["nan"], "at": "fewer_than_three_nodes"}, [nan, nan], [0.0, 1.0], looped, None),
                ({"is": [2], "at": "ends_of_loops"}, [1.0, 0.0, 1.0, 2.0], [1.0, 0.0, 1.0, 0.0], looped, [1.0, 2.0, 1.0, 0.0]),
                ({"is": ["-inf"], "at": "triangle_nodes_without_positive_weight"}, [-inf, -inf, -inf, 0.0], [1.0, 1.0, 1.0, 0.0],
                 cold, [1.0, 1.0, 1.0, -inf]),
                ({"is": ["-inf"], "at": "triangle_without_positive_weight"}, [-inf], [1.0], cold, None)):
            e = [{"values": form}]
            self.assertEqual(d.problems(e), [], form)
            self.assertIs(d.holds(e, right, x, TOL, graph=g)[0], True, form)
            if elsewhere is not None:
                self.assertIs(d.holds(e, elsewhere, x, TOL, graph=g)[0], False, form)
            if g is not None:
                self.assertTrue(d.reads_network(e))
                self.assertIs(d.holds(e, right, x, TOL, graph=lambda g=g: g)[0], True, form)
                self.assertIsNone(d.holds(e, right, x, TOL)[0], form)                          # no network: undecided
                self.assertIs(d.holds(e, [v + 0.25 for v in x], [3.0] * len(x), TOL)[0], False, form)
        # on a network where the rule names nothing, the constant is wrong
        ring = net(3, True, (0, 1, 1), (1, 2, 1), (2, 0, 1))
        for rule, (kind, _f) in places.RULES.items():
            x = [2.5] * {"node": 3, "cell": 9, "one": 1, "any": 5}[kind]
            for i in range(len(x)):
                self.assertIs(d.holds([{"values": {"is": [0], "at": rule}}], [*x[:i], 0.0, *x[i + 1:]], x, TOL, graph=ring)[0], False, rule)
        for bad in ({"is": [0]}, {"is": [0], "at": "somewhere"}, {"is": [0], "at": []}, {"is": [0], "at": [-1]}, {"is": [0], "at": [1, 1]},
                    {"is": [0], "at": {"established": "NA"}}, {"is": [0], "at": {"is": 0}}, {"is": [], "at": [0]}, ["nan"]):
            self.assertTrue(d.problems([{"values": bad}]), bad)

    def test_two_constants_for_one_missing_value(self):
        zero, one = [{"values": [0]}], [{"values": [1]}]
        self.assertIs(d.holds_pair(zero, [0.0, 2.0], one, [1.0, 2.0], TOL)[0], True)        # no value behind either
        self.assertIs(d.holds_pair(zero, [0.0, 2.0], one, [0.5, 2.0], TOL)[0], False)
        at = [{"values": {"is": ["nan"], "at": {"established": 0}}}]
        self.assertIs(d.holds_pair(at, [math.nan], [{"values": {"is": [7], "at": {"established": 0}}}], [7.0], TOL)[0], True)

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
        none = [{"instead": ["NA"]}]
        self.assertEqual(d.problems(none), [])
        self.assertEqual(d.holds(none, [cells.NA], X, TOL)[0], True)
        for t in ([float("nan")], [-1.0], [cells.NA, cells.NA]):      # NA and nothing like it
            self.assertEqual(d.holds(none, t, X, TOL)[0], False, t)
        self.assertTrue(d.problems([{"values": ["NA"]}]))             # a cell of a longer answer is no NA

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
        self.assertEqual(d.holds([{"values": {"is": [0], "at": [0]}}], [0.0, 2.0, 3.0], X, TOL, None, "le")[0], True)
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
        a, b, zero = [0.0, 2.0, 3.0], [1.0, 4.0, 6.0], [{"values": {"is": [0], "at": [0]}}]
        self.assertEqual(d.holds_pair(zero, a, [{"scale": 2}], b, TOL)[0], True)
        self.assertEqual(d.holds_pair(zero, a, [{"scale": 2}], [1.0, 4.0, 7.0], TOL)[0], False)
        # the factor holds for the whole answer: one element equal, the next doubled, is no convention
        self.assertEqual(d.holds_pair(zero, a, [{"scale": 2}], [1.0, 2.0, 6.0], TOL)[0], False)
        self.assertEqual(d.holds_pair(zero, a, None, X, TOL)[0], True)
        self.assertIsNone(d.holds_pair(None, a, None, b, TOL)[0])


class RowTolerance(unittest.TestCase):
    def test_a_value_between_one_and_two_tolerances_is_refused(self):
        """The runner (verify.settle) and scripts/declared.py judge through one function at the
        row's own tolerance; at the sum of two references' it would pass (`scripts/declared.py check` plants such
        values on the committed tree)."""
        row, x = {"abs": 1e-6, "rel": 0.0}, [1.0, 2.0]
        tool, expect = [1.0 + 1.5e-6, 2.0], [{"values": [0]}]
        self.assertIs(d.holds_for_row(expect, tool, x, row)[0], False)
        self.assertIs(d.holds_for_row(expect, tool, x, {"abs": 2e-6, "rel": 0.0})[0], True)


class CurrentFlowRests(unittest.TestCase):
    """The current-flow entries that subtract a constant from a throughput declare the solve's
    rounding relative to the throughput (an absolute part), not to the small rest: every committed
    value holds at the runner's one-sided tolerance, and ten times the bound does not."""

    def test_the_bound_holds_and_ten_times_it_does_not(self):
        root = Path(__file__).resolve().parent.parent.parent
        manifest = yaml.safe_load((root / "harness" / "manifest" / "centrality_extra.yaml").read_text())
        fixture = "real_small_senate_month"
        n = json.loads((root / "harness" / "fixtures" / fixture / "meta.json").read_text())["n"]

        def golden(tool, entry):
            path = root / "harness" / "golden" / tool / fixture / f"{entry}.csv"
            return [float(x) for x in path.read_text().split()[1:]]
        for entry, term in (("cx_cfb_subset", 107 / (2 * (n - 1) * (n - 2))),):
            spec = manifest[entry]
            block = spec["oracles"]["networkx"]
            within = block["expect"][0]["within"]
            self.assertLessEqual(within["abs"], within["rel"] * term, entry)     # derived, not fitted
            tol = {k: float(v) for k, v in spec["tolerance"].items()}
            exact, tool = golden("definition", entry), golden("networkx", entry)
            self.assertIs(d.holds(block["expect"], tool, exact, tol)[0], True, entry)
            for i in (111, 102, 0):
                bound = within["abs"] + within["rel"] * abs(exact[i])
                for sign in (1, -1):
                    planted = list(exact)
                    planted[i] += math.copysign(10 * bound, sign)
                    self.assertIs(d.holds(block["expect"], planted, exact, tol)[0], False, (entry, i))


if __name__ == "__main__":
    unittest.main()
