"""fuzz/conditions.py: each condition that a line of silent.tsv or stops.tsv may name, on networks that meet it and that do not."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import conditions as c  # noqa: E402


def met(n, edges, weights=None, directed=False):
    return c.met(c.CONDITIONS, n, directed, edges, weights)


PATH, LOOP = [(0, 1), (1, 2)], [(0, 0)]
# condition: (networks that meet it, networks next to them that do not)
CASES = {
    "no_tie": ([(1, LOOP), (3, [])], [(2, [(0, 1)])]),
    "no_tie_first_bare": ([(1, []), (3, []), (2, [(1, 1)])], [(0, []), (3, PATH), (1, LOOP)]),
    "ties_on_one_side": ([(3, [(0, 2)])], [(3, PATH), (3, []), (1, LOOP)]),
    "all_weights_0": ([(3, PATH, [0, 0])], [(3, PATH, [0, 1]), (3, PATH), (3, [], [])]),
    "tie_weights_0": ([(2, [(0, 1), (0, 0)], [0, 5]), (1, LOOP, [2])], [(2, [(0, 1)], [1]), (2, [(0, 1)])]),
    "no_weight_above_0": ([(3, PATH, [0, -1])], [(3, PATH, [0, 1])]),
    "weights_sum_to_0": ([(3, PATH, [1, -1])], [(3, PATH, [1, -2])]),
    "edges_sum_to_0": ([(3, PATH, [1, -1])], [(3, [], []), (3, PATH, [1, 1])]),
    "pair_sums_to_0": ([(2, [(0, 1), (1, 0)], [1, -1])], [(3, PATH, [1, -1])]),
    "strength_0": ([(3, PATH, [1, -1])], [(3, PATH, [1, 1])]),
    "strength_below_0": ([(3, PATH, [1, -2])], [(3, PATH, [1, 1])]),
    "tie_weight_0": ([(3, PATH, [1, 0])], [(3, [*PATH, (0, 0)], [1, 1, 0])]),
    "tie_weight_below_0": ([(3, PATH, [1, -1])], [(3, [*PATH, (0, 0)], [1, 1, -1])]),
    "connected": ([(3, PATH), (1, [])], [(3, [(0, 1)]), (0, [])]),
    "apart_without_0": ([(3, PATH, [1, 0])], [(3, [*PATH, (2, 0)], [1, 0, 1]), (3, PATH, [1, 1])]),
    "triangle": ([(3, [*PATH, (2, 0)])], [(3, [*PATH, (2, 2)]), (4, [*PATH, (2, 3), (3, 0)])]),
    "reaches_at_0": ([(2, [(0, 1)], [0])], [(2, [(0, 1)], [1])]),
    "negative_closed_walk": ([(2, [(0, 1)], [-1]), (1, LOOP, [-1]), (2, [(0, 1), (1, 0)], [2, -3], True)],
                             [(2, [(0, 1)], [-1], True), (2, [(0, 1), (1, 0)], [2, -2], True)]),
    "negative_closed_walk_ties": ([(2, [(0, 1)], [-1])], [(1, LOOP, [-1])]),
    "negative_closed_walk_strength": ([(2, [(0, 1), (1, 0)], [2, -1], True)], [(2, [(0, 1), (1, 0)], [2, -3], True)]),
    "not_from_basal": ([(2, [(0, 1), (1, 0)], None, True), (2, [(0, 0), (0, 1)], None, True)], [(2, [(0, 1)], None, True), (2, [(0, 1)])]),
    "not_from_basal_ties": ([(2, [(0, 1), (1, 0)], None, True)], [(2, [(0, 0), (0, 1)], None, True)]),
    "not_from_basal_weighted": ([(2, [(0, 1), (1, 0)], [1, 2], True)], [(2, [(0, 1), (1, 0)], [1, 0], True)]),
    "returned_arc": ([(2, [(0, 1), (1, 0)], None, True)], [(2, [(0, 1), (0, 1)], None, True), (2, [(0, 1), (1, 0)])]),
    "acyclic": ([(3, PATH, None, True)], [(3, [*PATH, (2, 0)], None, True), (1, LOOP, None, True), (3, PATH)]),
    "degeneracy_over_60": ([(62, [(a, b) for a in range(62) for b in range(a)])], [(61, [(a, b) for a in range(61) for b in range(a)])]),
}


class Conditions(unittest.TestCase):
    def test_each_condition_on_networks_with_and_without_it(self):
        self.assertEqual(set(CASES), set(c.CONDITIONS))
        for name, (yes, no) in CASES.items():
            for want, nets in ((True, yes), (False, no)):
                for net in nets:
                    self.assertEqual(name in met(*net), want, (name, net if len(net[1]) < 9 else net[0]))


if __name__ == "__main__":
    unittest.main()
