"""A waived row whose block states its difference in words alone (runner/verify.py documented_fit): the rule of the words
(runner/words.py) judges the candidate's answer where the cell has no established value, and the tool's where it has one."""
import math
import unittest
from unittest import mock

from runner import objects, verify, words
from runner.schema import Outcome

TOL = {"abs": 0.0, "rel": 1e-9}
PATH = objects.Graph(3, False, [(0, 1, 1.0), (1, 2, 1.0)], True)
HALF = math.sqrt(0.5)


def meta(entry="eigenvector", oracle="igraph", g=PATH, **more):
    return {"fixture": "g", "entry": entry, "oracle": oracle, "decl": "differs", "special": None, "waiver": "tag", "graph": g,
            "established": None, **more}


def fit(m, ours, ref):
    return verify.documented_fit(m, ours, ref, TOL)


class WordsFit(unittest.TestCase):
    def test_a_candidate_whose_answer_the_words_refuse_differs(self):
        """igraph's vector has a largest entry of 1 (the reference here is not it, so that the two differ)."""
        ref = [0.7, 1.0, 0.7]
        self.assertIn(verify.AS_DECLARED, fit(meta(), [HALF, 1.0, HALF], ref)[1])
        ok, why = fit(meta(), [HALF, 7.0, HALF], ref)
        self.assertIs(ok, False)
        self.assertIn("a vector of size", why)
        out, detail, _cls = verify.settle(meta(), [HALF, 7.0, HALF], ref, TOL, {"relation": "differs", "values": [HALF, 7.0, HALF]}, None)
        self.assertEqual(out, Outcome.mismatch_value, detail)

    def test_no_value_is_not_refused_where_the_definition_gives_none(self):
        """The cell's definition row says that the measure has no value on the network: an answer of none is the definition's,
        and the form of the tool's own answer is not asked of it. A number is still held to the words, and so is none where the
        definition has a value."""
        tell, tri = {"relation": "differs", "values": [math.nan]}, objects.Graph(3, False, [(0, 1, 1.0), (1, 2, 1.0), (0, 2, 1.0)], False)

        def of(ours, **more):
            m = meta("nxo_prominent_greedy", "networkx", tri, params={"k": 3}, **more)
            with mock.patch.object(verify, "documented_fit", return_value=(False, "the words of the block refuse it")):
                return verify.settle(m, ours, [3.0, 0.0, 1.0, 2.0], TOL, dict(tell, values=ours), None)
        out, detail, _cls = of([math.nan], definition_none=True)
        self.assertEqual(out, Outcome.documented, detail)
        self.assertIn(verify.NONE_AS_DEFINITION, detail)
        self.assertNotEqual(of([math.nan])[0], Outcome.documented)
        self.assertNotEqual(of([7.0, 0.0, 0.0, 0.0], definition_none=True)[0], Outcome.documented)

    def test_a_candidate_that_is_right_by_the_definition_is_not_refused(self):
        """One tie: igraph gives the modularity of the two nodes alone, -1/2, and the best merger's is 0."""
        one = meta("fast_greedy", g=objects.Graph(2, False, [(0, 1, 1.0)], True))
        ok, why = fit(one, [0.0], [-0.5])
        self.assertIsNone(ok)
        self.assertIn("right by the definition", why)
        self.assertNotIn(verify.AS_DECLARED, why)
        self.assertIs(fit(one, [0.25], [-0.5])[0], False)

    def test_without_a_rule_or_a_decision_the_row_is_held_by_its_pin_and_counted_so(self):
        for m in (meta(oracle="nobody"), meta(g=None)):
            ok, why = fit(m, [HALF, 7.0, HALF], [HALF, 1.0, HALF])
            self.assertIsNone(ok)
            self.assertIn(verify.IN_WORDS, why)
            self.assertEqual(verify.row_group("documented", m, why), ("not_judged", "pinned"))

    def test_the_tools_own_value_is_asked_where_the_cell_is_established(self):
        ours = [0.5, HALF, 0.5]
        right = meta(established=(True, "definition"))
        self.assertIn(verify.AS_DECLARED, fit(right, ours, [HALF, 1.0, HALF])[1])
        self.assertIn("not what its words say", fit(right, ours, [HALF, 7.0, HALF])[1])
        self.assertIs(fit(meta(established=(False, "definition")), ours, [HALF, 1.0, HALF])[0], False)

    def test_a_row_that_a_rule_judges_can_fail(self):
        self.assertFalse(verify.cannot_fail(meta(), [HALF, 1.0, HALF], TOL))
        self.assertTrue(verify.cannot_fail(meta(oracle="nobody"), [HALF, 1.0, HALF], TOL))


class OddValues(unittest.TestCase):
    """Every rule, asked of an infinity, of no number and of numbers that are no node: a verdict, never an error."""
    TRIANGLE = objects.Graph(5, False, [(0, 1, 1.0), (1, 2, 1.0), (0, 2, 1.0), (2, 3, 2.0), (3, 4, 1.0)], True)

    def test_no_rule_breaks(self):
        for x in (math.inf, -math.inf, math.nan, 1e300, -1.0, 0.5, 99.0):
            for n in (1, 5):
                rows = [[x], *([float(i)] for i in range(1, n))]
                for (entry, side) in words.OWN:
                    with self.subTest(entry=entry, side=side, x=x, n=n):
                        for net in (self.TRIANGLE, objects.Graph(5, True, self.TRIANGLE.edges, True)):
                            words.verdict(entry, side, net, rows)
                for (entry, side), rule in words.WITHIN.items():
                    with self.subTest(entry=entry, side=side, x=x, n=n):
                        rule(self.TRIANGLE, [r[0] for r in rows])

    def test_an_infinity_among_nodes_groups_and_modularities_is_refused(self):
        for entry, side in (("max_cliques", "jgrapht"), ("fast_greedy_membership", "networkx"), ("walktrap", "igraph"), ("walktrap_weighted", "igraph")):
            for x in (math.inf, math.nan):
                if x == x or not entry.startswith("walktrap"):
                    net = objects.Graph(3, True, [(0, 1, 1.0), (1, 2, 1.0)], True) if entry == "max_cliques" else self.TRIANGLE
                    self.assertTrue(words.verdict(entry, side, net, [[x]]), (entry, x))

    def test_an_error_on_finite_values_is_not_hidden(self):
        def broken(g, v):
            raise ValueError("a fault of the rule")
        with mock.patch.dict(words.AT_LEAST, {("e", "t"): broken}):
            self.assertRaises(ValueError, words.verdict, "e", "t", self.TRIANGLE, [[1.0]])


class Windows(unittest.TestCase):
    """A block whose `expect` is a distance of a tenth of the value: runner/words.py within."""
    TREE = objects.Graph(4, False, [(0, 1, 1.0), (1, 2, 1.0), (2, 3, 1.0)], True)
    WIDE = [{"within": {"rel": 0, "abs": 0.4}}]

    def test_an_answer_of_the_method_is_tested_and_another_refused(self):
        """A path of four nodes: the mergers end at two pairs, 1/6, whichever goes first."""
        m = meta("fast_greedy", "networkx", self.TREE, expect=self.WIDE)
        ok, why = fit(m, [1 / 6], [0.0])
        self.assertIsNone(ok)
        self.assertIn(verify.AS_DECLARED, why)
        for bad in (0.17, 1 / 6 + 1 / 36, 0.0123):
            ok, why = fit(m, [bad], [0.0])
            self.assertIs(ok, False, why)
            self.assertIn("no answer of the method", why)

    def test_what_no_rule_finds_right_is_counted_as_inside_a_window(self):
        m = meta("leiden_modularity", "pyigraph", self.TREE, expect=self.WIDE)
        ok, why = fit(m, [1 / 6], [0.0])
        self.assertIsNone(ok)
        self.assertNotIn(verify.AS_DECLARED, why)
        self.assertEqual(verify.row_group("documented", m, why), ("manifest", "window"))
        self.assertIs(fit(m, [0.17], [0.0])[0], False)
        narrow = meta("leiden_modularity", "pyigraph", self.TREE, expect=[{"within": {"abs": 1e-6}}])
        self.assertIn(verify.AS_DECLARED, fit(narrow, [0.1666669], [1 / 6])[1])


if __name__ == "__main__":
    unittest.main()
