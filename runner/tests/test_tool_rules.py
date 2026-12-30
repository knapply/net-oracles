"""The rules of runner/tool_rules.py against values that the tools gave. What each was tried on, with the tool itself or
the values of nightly runs: python-igraph 1.0.0 on 4,000 random networks (loops, parallel edges, weights of 0) and
NetworKit 11.3 on 3,000, each without a difference; R igraph 2.3.4 on 106 networks of a night, NetworKit on 29, tnet on
52 and NetworkX on 9, again without one; R igraph 1.6.0 on 3,000 of up to 8 nodes with loops, a third each with weights of
0 and with weights below 0, without one (594 of them have an infinite value); centiserve on 74, of which 70 agree within 1e-8 and three hold the rounding of
its exponential (key O9 of fuzz/known), and one has more nodes than the rule is worked out for."""
import math
import unittest

from runner import objects, tool_rules

nan, inf = math.nan, math.inf
LOOPS = (6, "4,4,0 0,5,1 2,1,2 4,3,2 5,5,0 3,2,1 1,0,1")
# rule: [((nodes, edges[, weights]), what the tool gave)]
GAVE = {
    "barrat_igraph": [(LOOPS, [1.0, 0, 0, 1.3333333333333333, 0.75, 0.75]),
                      ((4, "0,1,1 1,1,1 2,3,1"), [inf, 7 / 6, nan, nan]),               # one tie, beside a loop and not
                      ((3, "0,1,-1 1,1,-2 1,2,3"), [inf, 11 / 6, inf])],
    "barrat_pyigraph": [(LOOPS, [0, 0, 0, 0, 0, 0])],
    "disparity_networkit": [
        (LOOPS, [1.0, 0.0, 0.33333333333333337, 0.0, 1.0, 0.6666666666666667, 0.5]), ((2, "0,1,1 0,1,3"), [0.5, 0.5]),
        ((5, "0,1,0 1,2,0 2,0,0 2,3,0"), [1.0, 1.0, 1.0, 1.0])],
    "betweenness_tnet": [
        ((3, "0,1,2 0,2,0"), [0, 0, nan]),
        ((8, "3,2,4.676053 6,0,0.513383 6,0,1.891058 3,2,0.896646 6,6,4.764778 0,3,2.93197 4,0,0.720126 2,6,3.002453 "
             "6,1,0.959775 0,0,4.34159"), [4, 0, 2, 2, 0, 0, 4, nan])],
    "periphery_networkx": [
        ((8, "7,5,1.101817 4,1,3.135044 2,4,2.423544 4,3,4.697573 3,6,0.289791 2,7,1.072019 1,0,0.344894"), [6])],
    "communicability_centiserve": [
        ((3, "0,1,1 0,1,1 1,2,1 2,0,1 2,2,1"), [0.6833744722668434, 0.6833744722668433, 0.46618113211875123]),
        ((5, "0,4,1 1,2,1 1,4,1 2,4,1"), [nan, nan, nan, 0, nan])],
}


def network(n, edges):
    return objects.Graph(n, False, [e.split(",") for e in edges.split()], True)


def verdict(name, g, values):
    return all(objects.CHECKS[name](g, {}, [(float(x),) for x in values]))


class Rules(unittest.TestCase):
    def test_each_rule_has_a_tolerance_and_a_value_of_its_tool(self):
        self.assertEqual(set(GAVE), set(objects.TOOL_RULES))

    def test_the_tools_values_hold(self):
        for name, cases in GAVE.items():
            for g, gave in cases:
                self.assertTrue(verdict(name, network(*g), gave), (name, g))

    def test_plants_a_wrong_value_of_the_tool_fails(self):
        for name, cases in GAVE.items():
            for g, gave in cases:
                fine = [i for i, x in enumerate(gave) if x == x]
                at = max(fine, key=lambda i: gave[i])
                wrong = [[abs(x) * 1.5 + 7 for x in gave], [nan if i == at else x for i, x in enumerate(gave)],
                         [x * 1.01 if i == at else x for i, x in enumerate(gave)] if gave[at] else None,
                         [0.0 if x != x else x for x in gave] if len(fine) < len(gave) else None,
                         [1.0 - x for x in gave] if name == "disparity_networkit" else None]
                for w in filter(None, wrong):
                    if w == gave:           # 1 - x of a half
                        continue
                    self.assertFalse(verdict(name, network(*g), w), (name, g, w))

    def test_plants_an_infinity_is_no_number_and_no_other_infinity(self):
        infinite = 0
        for name, cases in GAVE.items():
            for g, gave in cases:
                for i, x in enumerate(gave):
                    infinite += math.isinf(x)
                    for y in (-x, 0.75, 1e300, nan) if math.isinf(x) else (inf, -inf):
                        self.assertFalse(verdict(name, network(*g), [*gave[:i], y, *gave[i + 1:]]), (name, g, i, y))
        g = network(4, "0,1,1 1,1,1 2,3,1")
        self.assertTrue(verdict("barrat_igraph", g, [inf, 7 / 6, nan, nan]))
        for wrong in ([-inf, 7 / 6, nan, nan], [0.75, 7 / 6, nan, nan], [inf, inf, nan, nan], [inf, -inf, nan, nan], [inf, 7 / 6, inf, nan]):
            self.assertFalse(verdict("barrat_igraph", g, wrong), wrong)

    def test_weights_beyond_the_range_are_not_decided(self):
        for name in ("barrat_igraph", "barrat_pyigraph"):
            for w in ("1e308", "-1.7e308"):
                with self.assertRaises(objects.NotDecided):
                    verdict(name, network(4, f"0,1,{w} 1,2,{w} 2,0,{w} 0,3,{w}"), [1.0] * 4)

    def test_a_strength_that_cancels_in_doubles_is_not_decided(self):
        """-1 and three times 1/3 at node 0: R igraph 1.6.0 adds them up to 0 and gives -inf; another order leaves -5.6e-17 or 1.1e-16.
        Of the two rules for igraph and the other nodes nothing is left open, nor where the sum is exact in any order."""
        third = 1 / 3
        g = network(4, f"0,3,-1 2,3,1 1,3,0.1 3,3,0 1,2,-0.5 0,0,{third} 0,2,{third}")
        gave = [-inf, 0.5000000000000001, 2.7, -1.875]
        rule = tool_rules.barrat_igraph(g)
        for first in (-inf, inf, -4003199668773775.5):
            with self.assertRaises(objects.NotDecided):
                verdict("barrat_igraph", g, [first, *gave[1:]])
        self.assertTrue(verdict("barrat_igraph", g, rule))
        for wrong in ([0.75, *gave[1:]], [nan, *gave[1:]], [1e9, *gave[1:]], [-inf, 0.6, *gave[2:]], [-inf, inf, *gave[2:]], [*gave[:3], nan]):
            self.assertFalse(verdict("barrat_igraph", g, wrong), wrong)
        share = network(5, "0,1,-1 0,2,0.3333333333333333 0,3,0.3333333333333333 0,4,0.3333333333333333")
        due = tool_rules.disparity_networkit(share)
        self.assertTrue(verdict("disparity_networkit", share, due))
        with self.assertRaises(objects.NotDecided):                                              # a strength of 0 tests nothing
            verdict("disparity_networkit", share, [1.0] * 4)
        self.assertFalse(verdict("disparity_networkit", share, [1.5] * 4))
        fair = network(3, "0,1,-0.1 0,2,0.7")                                                    # both signs, and nothing cancels
        due = tool_rules.disparity_networkit(fair)
        self.assertFalse(verdict("disparity_networkit", fair, [due[0], due[1] * (1 - 1e-9) - 1e-9]))
        exact = network(3, "0,1,-1 0,2,0.5 0,0,0.25 1,2,1")                                    # 0 in every order
        self.assertFalse(any(isinstance(x, tool_rules.Rounded) for x in tool_rules.barrat_igraph(exact)))
        for x in (0.75, 1e16):
            self.assertFalse(verdict("barrat_igraph", exact, [x, *tool_rules.barrat_igraph(exact)[1:]]))

    def test_a_network_beyond_the_rule_is_not_decided(self):
        n = tool_rules.MOST_WALKS + 1
        with self.assertRaises(objects.NotDecided):
            verdict("communicability_centiserve", network(n, "0,1,1"), [0.0] * n)

    def test_burts_constraint_by_hand(self):
        """A triangle: two contacts of share 1/2 each, one more path of 1/4 to either: 2 (3/4)^2. A pair: 1. Weights 1 and
        3 at node 0 of a path: 1/16 + 9/16. A node with a loop alone has no contact. Formula and script agree on the
        committed networks and on 82 of two nights."""
        full, plain = (tool_rules.AGAIN[k] for k in ("constraint_weighted", "constraint"))
        self.assertEqual(plain(network(3, "0,1,5 1,2,1 2,0,1")), [1.125] * 3)
        self.assertEqual(full(network(3, "0,1,1 0,2,3")), [0.625, 1.0, 1.0])
        got = plain(network(3, "0,1,1 0,1,1 2,2,1"))
        self.assertEqual(got[:2], [1.0, 1.0])
        self.assertTrue(math.isnan(got[2]))
        self.assertIsNone(full(network(2, "0,1,-1")))


class ZeroVector(unittest.TestCase):
    """igraph's weighted eigenvector centrality: 0 at every node of a directed cycle (F104), or where only an arc of
    weight 0 closes a cycle (F113); everywhere else a vector of the leading eigenvalue."""
    CYCLE = objects.Graph(3, True, [(0, 1, 1.2), (1, 2, 4.9), (2, 0, 2.5)], True)
    CHORD = objects.Graph(3, True, [(0, 1, 1.0), (1, 2, 1.0), (2, 0, 1.0), (1, 0, 1.0)], True)
    CLOSED_BY_0 = objects.Graph(3, True, [(0, 1, 1.0), (1, 2, 2.0), (2, 0, 0.0)], True)

    def held(self, g, v):
        return tool_rules.eigenvector_weighted_igraph(g, v)

    def test_zero_only_where_the_findings_have_it(self):
        self.assertEqual(self.held(self.CYCLE, [0.0] * 3), "")
        self.assertEqual(self.held(self.CLOSED_BY_0, [0.0] * 3), "")
        self.assertTrue(self.held(self.CHORD, [0.0] * 3))        # cycles of 2 and 3: one eigenvalue is the largest

    def test_another_vector_fails(self):
        self.assertTrue(self.held(self.CYCLE, [1.0, 1.0, 1.0]))
        self.assertTrue(self.held(self.CLOSED_BY_0, [0.0, 0.0, 0.5]))


if __name__ == "__main__":
    unittest.main()
