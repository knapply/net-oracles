"""Causes that say a tool's difference is rounding, or an equality it takes for granted (fuzz/causes.py; fuzz.md, O46 to
C53, H19, H20): each holds on the smallest graph that shows it, with the tool's value as it was printed or worked
out by hand, and not on a value that is wrong in another way.

    python3 -m pytest -q fuzz/tests/test_rounding_causes.py
"""
import csv
import json
import math
import random
import sys
import unittest
from fractions import Fraction
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "fuzz"), str(ROOT / "harness"), str(ROOT)]
import causes  # noqa: E402

NAN = math.nan


def holds(name, n, edges, tool, other, directed=False):
    return causes.CAUSES[name](causes.Case(n, edges, directed, [(float(x),) for x in tool], [(float(x),) for x in other]))


def saved(name):
    with open(ROOT / "fuzz" / "cases" / name / "edges.csv") as f:
        return [(int(r["from"]), int(r["to"]), float(r["weight"])) for r in csv.DictReader(f)]


class TiedLengths(unittest.TestCase):
    def test_a_short_edge_far_away_is_walked_back(self):
        # the path 1 - 0 - 2 with lengths 1 and 1e10: one route joins 1 and 2 (F100, printed by igraph)
        path = [(0, 1, 1.0), (0, 2, 1e10)]
        self.assertTrue(holds("lengths_tied", 3, path, [1.5, 0, 0], [1, 0, 0]))
        self.assertTrue(holds("lengths_tied_strength", 3, [(0, 1, 1.0), (0, 2, 1e-10)], [1.5, 0, 0], [1, 0, 0]))
        for wrong in ([1.4, 0, 0], [0, 0, 0], [15, 0, 0], [1, 0, 0]):
            self.assertFalse(holds("lengths_tied", 3, path, wrong, [1, 0, 0]), wrong)
        self.assertFalse(holds("lengths_tied", 3, path, [1.5, 0, 0], [0.9, 0, 0]))
        self.assertFalse(holds("lengths_tied", 3, [(0, 1, 1.0), (0, 2, 1e9)], [1.5, 0, 0], [1, 0, 0]))

    def test_every_pair_of_a_path_has_one_route(self):
        edges = saved("betweenness_weighted--igraph--c7c7155c")
        near = {v: set() for v in range(27)}
        for u, v, _w in edges:
            near[u].add(v)
            near[v].add(u)

        def side(v, x):
            seen, todo = {v}, [x]
            while todo:
                y = todo.pop()
                if y not in seen:
                    seen.add(y)
                    todo += near[y]
            return len(seen) - 1
        want = [float(math.prod(side(v, x) for x in near[v])) if len(near[v]) == 2 else 0.0 for v in range(27)]
        c = causes.Case(27, edges, False, [], [])
        got = causes._infinite_lengths(c, False, 0, False, 0, lambda w: w)
        self.assertEqual(got, want)
        self.assertEqual(want[0], 153.0)
        tied = causes._infinite_lengths(c, False, 1e-10, False, 0, lambda w: w)
        self.assertEqual(tied[0], 148.5)
        self.assertTrue(holds("lengths_tied", 27, edges, tied, want))


    def test_short_routes_tie_at_a_fixed_distance(self):
        """What igraph 1.0.0 printed for a square whose two ways round differ by 1e-10, and by 3e-10."""
        tied, right = [0.5] * 4, [1, 1, 0, 0]
        square = lambda more: [(0, 1, 5e-6), (1, 3, 5e-6), (0, 2, 5e-6), (2, 3, 5e-6 + more)]       # noqa: E731
        self.assertTrue(holds("lengths_tied", 4, square(1e-10), tied, right))
        self.assertFalse(holds("lengths_tied", 4, square(3e-10), tied, right))
        for wrong in ([0.5, 0.5, 0.5, 0.505], [0] * 4, [math.nan] * 4, [1, 0.99, 0, 0]):
            self.assertFalse(holds("lengths_tied", 4, square(1e-10), wrong, right), wrong)
            self.assertFalse(holds("lengths_tied", 4, square(1e-10), tied, wrong), wrong)
        # from the even nodes to 0 and 3, what igraph printed; the other side counts both ends of a pair
        half, whole = [0, 0.25, 0.25, 0], [0, 1, 0, 0]
        loop = [(1, 1, 3.0), (1, 0, 7.0), *square(1e-10)]           # a loop and a longer parallel edge are not seen
        self.assertTrue(holds("lengths_tied_subset", 4, square(1e-10), half, whole))
        self.assertTrue(holds("lengths_tied_subset", 4, loop, half, whole))
        self.assertFalse(holds("lengths_tied_subset", 4, square(3e-10), half, whole))
        for wrong in (whole, [0, 0.5, 0, 0], [0, 0.25, 0.2525, 0], [0] * 4, [math.nan] * 4, [0, 0.5, 0.5, 0]):
            self.assertFalse(holds("lengths_tied_subset", 4, square(1e-10), wrong, whole), wrong)
        for wrong in (half, [0, 0.99, 0, 0], [0, 0.5, 0.5, 0], [0] * 4, [math.nan] * 4):
            self.assertFalse(holds("lengths_tied_subset", 4, square(1e-10), half, wrong), wrong)


class Epsilon(unittest.TestCase):
    PATH = [(v, v + 1, 1.0 if v < 5 else 1e9) for v in range(6)]

    def test_the_center_of_a_path(self):
        self.assertTrue(holds("least_within_epsilon", 7, self.PATH, [1], [5]))        # graph-tool 4.1, one thread
        self.assertTrue(holds("largest_within_epsilon", 7, self.PATH, [5], [0, 6]))     # its periphery
        self.assertFalse(holds("least_within_epsilon", 7, self.PATH, [5], [5]))
        self.assertFalse(holds("least_within_epsilon", 7, self.PATH, [1], [4]))
        self.assertFalse(holds("least_within_epsilon", 7, self.PATH[:-1] + [(5, 6, 1e6)], [1], [5]))
        for wrong in ([], [-6], [1, 1], [1.5], [7]):
            self.assertFalse(holds("least_within_epsilon", 7, self.PATH, wrong, [5]), wrong)
        for other in ([0], [6], [6, 0], [1]):
            self.assertFalse(holds("largest_within_epsilon", 7, self.PATH, [5], other), other)


class WithinTheStatedShare(unittest.TestCase):
    """graph-tool's periphery takes eccentricities for one that differ by up to 1e-12 of themselves, as its documentation says."""
    # out of the node 5 the arms 0 to 4: the eccentricity of each is its own length and the longest other
    LENGTHS = (1.0, 1.0, 1 - 5e-13, 1 - 3e-12, 0.5)

    def test_the_line(self):
        star = [(5, v, w) for v, w in enumerate(self.LENGTHS)]
        held = lambda tool, other: holds("largest_within_stated", 6, star, tool, other)     # noqa: E731
        self.assertTrue(held([0, 1, 2], [0, 1]))
        for wrong in ([0, 1], [0, 2], [0, 1, 2, 3], [0, 1, 3], [2], [], [0, 1, 2, 5], [0, 1, 1.5], [2, 1, 0]):
            self.assertFalse(held(wrong, [0, 1]), wrong)
        for wrong in ([0], [0, 1, 2], [0, 1, 3], [], [3], [1, 0]):
            self.assertFalse(held([0, 1, 2], wrong), wrong)


class ExtremeWithinRounding(unittest.TestCase):
    """The weighted center and periphery from igraph's distances, two eccentricities one within 2 n u. Seed 20270118111, m002_cycle:
    on a ring of 102 arcs the two largest are 5192148.886156339 and 1.2e-8 less, ten units of 2^-53 of them each a sum of 101
    lengths rounds by. On a directed ring a node's eccentricity is the length of the ring less the arc into the node."""
    RING = [(0, 1, 2e-9), (1, 2, 1e6), (2, 3, 1000000.000000001), (3, 0, 1e-9)]

    def holds(self, name, tool, other, ring=RING):
        return holds(name, len(ring), ring, tool, other, directed=True)

    def test_a_ring(self):
        self.assertTrue(self.holds("largest_within_rounding", [0, 1], [0]))          # 4.5 units of 2^-53 apart, 8 allowed
        self.assertTrue(self.holds("least_within_rounding", [2, 3], [3]))
        for tool, other in (([0, 1], [1]), ([0, 1], [0, 1]), ([0], [0]), ([1], [0]), ([0, 2], [0]), ([0, 1, 2], [0]), ([1, 0], [0]),
                            ([0, 0.5], [0]), ([0, 4], [0]), ([], [0]), ([0, 1], [])):
            self.assertFalse(self.holds("largest_within_rounding", tool, other), (tool, other))
        for tool, other in (([2, 3], [2]), ([0, 3], [3]), ([3], [3]), ([2], [3])):
            self.assertFalse(self.holds("least_within_rounding", tool, other), (tool, other))
        self.assertFalse(self.holds("largest_within_rounding", [0, 1], [0], [(0, 1, 2e-8), *self.RING[1:]]))     # 86 units
        self.assertFalse(self.holds("largest_within_rounding", [0, 1], [0], [(0, 1, 1e-9), *self.RING[1:]]))     # a tie: both are right

    def test_what_must_not_be_left_out(self):
        ring = [(0, 1, 1.1e-9), (1, 2, 1.2e-9), (2, 3, 2e6), (3, 0, 1e-9)]               # 0, 1 and 2 within one unit
        self.assertTrue(self.holds("largest_within_rounding", [0, 1, 2], [0], ring))
        self.assertFalse(self.holds("largest_within_rounding", [0, 2], [0], ring))


class Cuts(unittest.TestCase):
    def test_whole_numbers_do_not_round(self):
        def rounds(weights):
            return holds("capacities_rounded", 2, [(0, 1, w) for w in weights], [], [])
        for weights in ([1.0, 1e6], [0.5, 0.25, 3.0], []):
            self.assertFalse(rounds(weights), weights)
        for weights in ([0.1, 0.2], [2.0 ** 52, 0.5], [2.0 ** 60, 1.0]):
            self.assertTrue(rounds(weights), weights)


class Systems(unittest.TestCase):
    def test_elimination_and_the_sum_over_walks(self):
        edges = saved("katz_weighted--networkx--44678c79")
        m, x = causes._katz_system(6, True, edges, 0.5)
        # the digraph has no cycle: x_v = 1 + sum of alpha w x_u in whole fractions
        into = {v: [(u, Fraction(w)) for u, t, w in edges if t == v] for v in range(6)}

        def exact(v):
            return 1 + sum((Fraction(1, 2) * w * exact(u) for u, w in into[v]), Fraction(0))
        want = np.array([float(exact(v)) for v in range(6)])
        self.assertLess((abs(x - want) / want).max(), 1e-14)
        right = want / np.linalg.norm(want)
        tool = np.linalg.solve(np.eye(6) - m, np.ones(6))
        tool = tool / np.linalg.norm(tool)
        self.assertGreater((abs(tool - right) / right).max(), 1e-9)
        self.assertTrue(holds("katz_eliminated_050", 6, edges, tool, right, True))
        self.assertLess(abs(tool - right).max(), causes.derived("katz_digits_050", 6, edges, True))
        self.assertFalse(holds("katz_eliminated_050", 6, edges, right[::-1], right, True))
        self.assertFalse(holds("katz_eliminated_050", 6, edges, tool, tool * 1.01, True))
        self.assertLess(causes.derived("katz_digits_050", 3, [(0, 1, 1.0), (1, 2, 2.0)], True), 1e-14)

    def test_a_node_that_feeds_on_itself(self):
        # node 2 takes 1 - e of its food from itself, e = 7.73e-4 / 30500.000773: its level is 1 + 1 / e
        edges = [(2, 1, 0.397), (2, 2, 30500.0), (0, 2, 0.000773)]
        level = float(1 + (Fraction("0.000773") + 30500) / Fraction("0.000773"))
        bound = causes.derived("trophic_digits", 3, edges, True)
        self.assertLess(abs(39456664.29753112 - level), bound)      # NetworkX 3.7, off by 0.057
        self.assertGreater(abs(39456664.29753112 - level), 1e-9 * level)
        self.assertLess(bound, 1e-5 * level)
        self.assertLess(causes.derived("trophic_digits", 3, [(0, 1, 1.0), (1, 2, 1.0)], True), 1e-13)

    def test_kemeny_from_the_inverse_without_the_first_node(self):
        # K = sum over i < j of d_i d_j R_ij / sum d, in whole fractions on a path: R_ij is the sum of 1 / w between them
        def exact(weights):
            w = [Fraction(x) for x in weights]
            d = [a + b for a, b in zip([0] + w, w + [0])]
            return float(sum(d[i] * d[j] * sum(1 / x for x in w[i:j]) for j in range(len(d)) for i in range(j)) / sum(d))
        light = [1.0] * 5 + [1e9]
        k = exact(light)
        edges = [(i, i + 1, w) for i, w in enumerate(light)]
        bound = causes.derived("kemeny_grounded_digits", 7, edges, False)
        self.assertGreater(abs(25.5000002585 - k), 1e-9 * k)        # graph-tool 4.6, a light edge at its first node
        self.assertLess(abs(25.5000002585 - k), bound)
        self.assertLess(bound, 1e-3 * k)
        # numbered from the heavy end nothing is lost, and a value as far off as above is no rounding
        turned = [(6 - a, 6 - b, w) for a, b, w in edges]
        self.assertLess(causes.derived("kemeny_grounded_digits", 7, turned, False), 1e-10 * k)
        self.assertLess(causes.derived("kemeny_grounded_digits", 3, [(0, 1, 1.0), (1, 2, 1.0)], False), 1e-13)
        # two parts have no constant, and an edge of weight 1e-20 beside one of 1 no bound
        self.assertEqual(causes.derived("kemeny_grounded_digits", 4, [(0, 1, 1.0), (2, 3, 1.0)], False), 0.0)
        self.assertEqual(causes.derived("kemeny_grounded_digits", 3, [(0, 1, 1e-20), (1, 2, 1.0)], False), 0.0)

    def test_no_worst_case_as_large_as_the_answer(self):
        """Trees with a few more ties, weights over 14 powers of ten: the bounds from the condition number came to 0.64 of Kemeny's
        constant and to 3.4 times the largest information centrality, so that half the right answer, or none of it, passed."""
        rng, seen = random.Random(4), 0
        for _ in range(250):
            n = rng.randrange(3, 14)
            w = lambda: 10 ** rng.uniform(-7, 7)                                                      # noqa: E731
            edges = [(i, rng.randrange(i), w()) for i in range(1, n)] + [(a, b, w()) for a in range(n) for b in range(a) if rng.random() < 0.15]
            arcs = [(b, a, x) for a, b, x in edges]
            for name, method in (("kemeny_grounded_digits", "kemeny_grounded"), ("information_digits", "information_inverse"),
                                 ("information_digits_of_a_tree", "information")):
                most = causes._largest(method, n, False, edges)
                for ties, directed in ((edges, False), (arcs, True))[:1 if name.startswith("kemeny") else 2]:
                    room = causes.derived(name, n, ties, directed)
                    seen += room > 0
                    self.assertLessEqual(room, causes.MOST_LOST * most, (name, n, ties))
        self.assertGreater(seen, 400)

    def test_a_cycle_whose_weights_leave_no_worst_case(self):
        """m002_cycle of seed 20261228000: 135 nodes, weights from 1.3e-6 to 8.5e5. What the two methods lose is measured: it holds the tools' values, and
        no error of a tenth of a value."""
        teeth = json.loads((ROOT / "fuzz/known/teeth.json").read_text())
        edges = [(int(a), int(b), float(w)) for a, b, w in (e.split(",") for e in teeth["graphs"]["4cfbecab1a5a"]["edges"][1:])]
        k, tool = 3141834512860.118, 3141889681415.906
        room = causes.derived("kemeny_grounded_digits", 135, edges, False)
        self.assertLess(abs(tool - k), room)
        self.assertLess(room, 1e-3 * k)
        self.assertEqual(causes.derived("kemeny_grounded_digits", 135, [*edges, (0, 0, 1.0)], False), 0.0)
        right, sna = 1.4302552553685052e-06, 1.4302324202441043e-06
        room = causes.derived("information_digits", 135, edges, False)
        self.assertLess(abs(sna - right), room)
        self.assertLess(room, 1e-3 * right)
        self.assertEqual(causes.derived("information_digits", 4, [(0, 1, 1.0), (1, 2, 1.0), (2, 3, 1.0)], False), 0.0)

    def test_the_root_of_a_variance_of_zero(self):
        # two nodes: the walk is back after two steps, always; graph-tool 4.6 gives the root of 8.9e-16 (4 u), not 0
        edges = [(0, 1, 3.300826)]
        bound = causes.derived("second_order_digits", 2, edges, False)
        self.assertLess(2.9802322387695312e-08, bound)
        self.assertLess(bound, 1e-6)
        from fuzz import compare
        self.assertIsNone(compare.conditioned_bound("second_order", 2, edges, False, {"weighted": True}))

    def test_a_laplacian_too_badly_conditioned_for_doubles(self):
        # a path: the resistance of its ends is the sum of the lengths
        from fuzz import compare
        edges = [(0, 1, 1e-7), (1, 2, 3e6), (2, 3, 2e-7), (3, 4, 5.0)]
        params = {"weighted": True}
        self.assertIsNone(compare.conditioned_bound("resistance", 5, edges, False, params))
        rows = compare.conditioned_bound("resistance", 5, edges, False, params, cap=math.inf)
        lap = np.zeros((5, 5))
        for u, v, w in edges:
            lap[[u, v], [u, v]] += 1 / w
            lap[[u, v], [v, u]] -= 1 / w
        y = np.linalg.pinv(lap, rcond=1e-20, hermitian=True)
        error = abs(y[0, 0] + y[4, 4] - 2 * y[0, 4] - 3000005.0000003)
        self.assertLess(error, 2 * rows[0][4])
        self.assertLess(rows[0][4], 1e7)

    def test_parts_without_an_information(self):
        two = [(0, 1, 1.0), (2, 3, 2.0), (1, 2, 0.0)]
        self.assertTrue(holds("information_of_parts", 5, two, [1e-16, -2e-16, 0, 1e-17, 0], [NAN] * 4 + [0]))
        self.assertFalse(holds("information_of_parts", 5, two, [1, 1, 1, 1, 0], [NAN] * 4 + [0]))
        self.assertFalse(holds("information_of_parts", 5, two, [0, 0, 0, 0, 1e-16], [NAN] * 4 + [0]))
        self.assertFalse(holds("information_of_parts", 4, two[:2] + [(1, 2, 1.0)], [0] * 4, [NAN] * 4))


class Partitions(unittest.TestCase):
    def test_the_next_best_partition_within_the_solvers_tolerance(self):
        edges = saved("rws_nodes_weighted--networkx--a204be14")
        self.assertTrue(holds("near_best_partition", 4, edges, [-2.217481753774564e-11], [0]))     # igraph
        for wrong in ([-3e-11], [-4.642133061833736e-06], [1e-11], [0]):
            self.assertFalse(holds("near_best_partition", 4, edges, wrong, [0]), wrong)
        star = [(8, 0, 0.0576437), (9, 0, 1.8285e-05), (4, 0, 55841.6), (1, 0, 245.924), (7, 0, 8.68632), (6, 0, 327.451), (5, 0, 51837.9),
                (2, 0, 617563.0), (3, 0, 0.192917)]                                             # s022_star of seed 20261230500
        self.assertTrue(holds("near_best_partition", 10, star, [-4.899187511836087e-14], [0]))
        for wrong in ([-4.7e-14], [-9e-5], [0]):
            self.assertFalse(holds("near_best_partition", 10, star, wrong, [0]), wrong)

    def test_a_partition_just_below_the_best_on_eleven_nodes(self):
        """Seed 20270102010, s012_components: 678,570 partitions, of which those near the best are scored."""
        arcs = [
                (10, 3, 4.76073e-05), (10, 1, 269.19), (10, 6, 1.02664e-05), (3, 10, 0.000230873), (3, 1, 535274.0), (3, 4, 0.000295012),
                (1, 3, 0.000475566), (1, 6, 2.37876), (4, 10, 0.00110478), (4, 3, 7.86761e-05), (4, 1, 1.28387e-05), (4, 6, 376418.0),
                (6, 10, 91956.3), (6, 3, 0.000942599), (6, 1, 271.989), (6, 4, 7.13364e-06), (9, 5, 58.0685), (5, 9, 6.66537e-06),
                (8, 0, 1.43934e-05), (2, 7, 0.000129907),
        ]
        best, near = 0.49729781816219626, 0.49729781814786383          # by fractions; igraph
        self.assertTrue(holds("near_best_partition", 11, arcs, [near], [best], True))
        for bad in (best, near - 1e-13, near + 1e-13, best - 1e-6, 0.0, math.nan):
            self.assertFalse(holds("near_best_partition", 11, arcs, [bad], [best], True), bad)
        for bad in (best + 1e-11, near, 0.0, math.nan):
            self.assertFalse(holds("near_best_partition", 11, arcs, [near], [bad], True), bad)

    def test_a_mixture_beside_an_iteration_that_has_not_ended(self):
        def explained(x, y, edges=None, directed=False):
            return holds("mixture_of_parts_beside_an_iterate", 10, edges or ties, x, y, directed)
        # two rings of three joined both ways, eigenvalue 2, and a path of four, 1.618: Gephi has not left it after a million steps
        ring = lambda a: [(a, a + 1, 1.0), (a + 1, a + 2, 1.0), (a + 2, a, 1.0)]        # noqa: E731
        ties = [*ring(0), *ring(3), (6, 7, 5.0), (7, 8, 1.0), (8, 9, 1.0)]
        from runner import at_least
        due = lambda e, d: at_least.gephi_iterate(causes.Case(10, e, d, [], []), d)[0]     # noqa: E731
        iterate, mixed = due(ties, False), [1, 1, 1, -0.4, -0.4, -0.4, 0, 0, 0, 0]
        self.assertTrue(1e-9 < iterate[7] < 0.1)
        self.assertTrue(explained(mixed, iterate) and explained(iterate, mixed))
        arcs = [*ties, *((b, a, w) for a, b, w in ties)]                        # an arc each way, read as one tie
        self.assertTrue(explained(mixed, due(arcs, True), arcs, True))
        for x, y in ((mixed, [1.0] * 6 + [0.0] * 4), (mixed, [v + 1e-6 * (k == 7) for k, v in enumerate(iterate)]), (mixed, [v / 2 for v in iterate]),
                     ([1, 1, 1, 0.4, 0.4, 0.4, 0, 0, 0, 0], iterate),       # no part below 0
                     ([1, 1, 1, -0.4, -0.4, -0.4, 0, 1e-9, 0, 0], iterate), ([1, 1, 1, -1.1, -1.1, -1.1, 0, 0, 0, 0], iterate),
                     (mixed, [NAN] * 10), (mixed, mixed), (iterate, iterate)):
            self.assertFalse(explained(x, y), (x, y))
        self.assertFalse(explained(mixed, iterate, ties[1:]))                # one part has the eigenvalue alone

    def test_nothing_is_drawn_on_no_nodes(self):
        self.assertTrue(holds("no_tree_on_no_nodes", 0, [], [0, 1], []))
        for x, y, n in (([1, 1], [], 0), ([0, 0], [], 0), ([0], [], 0), ([0, 1], [0, 1], 0), ([], [], 0), ([0, 1], [], 1)):
            self.assertFalse(holds("no_tree_on_no_nodes", n, [], x, y), (x, y, n))

    def test_zeros_beside_gephis_iterate(self):
        arcs = [(0, 1, 3.0), (1, 2, 1.0), (2, 0, 1.0), (2, 1, 1.0)]
        from runner import at_least
        due = at_least.gephi_iterate(causes.Case(3, arcs, True, [], []))[0]
        self.assertTrue(holds("other_is_gephis_iterate", 3, arcs, [0, 0, 0], due, True))
        for wrong in ([0, 0, 0], [due[0] + 1e-6, *due[1:]], [NAN] * 3, due[:2]):
            self.assertFalse(holds("other_is_gephis_iterate", 3, arcs, [0, 0, 0], wrong, True), wrong)

    def test_a_shared_leading_eigenvalue(self):
        def explained(x, y, edges):
            return holds("leading_eigenvalue_of_parts", 6, edges, x, y, True)
        pairs = [(0, 3, 1.0), (3, 0, 1.0), (4, 2, 2.0), (2, 4, 1.0)]
        one = [1, 0, 0, 1, 0, 0]
        for x in ([1, 0, 1, 1, 1, 0], [1, 0, -0.19, 1, -0.19, 0], [1, 0, -1, 1, -1, 0], one):      # 4.1, 4.6, the ends
            self.assertTrue(explained(x, one, pairs), x)
        for wrong in ([1, 0, 1, 0, 0, 0],                       # no eigenvector
                      [1, 0, -0.19, 1, -0.19 - 1e-12, 0],       # a hair off the space
                      [1, 1e-12, 0, 1, 0, 0],                   # weight on a node without a tie
                      [1, 0, -1.01, 1, -1.01, 0],               # a sum below 0: graph-tool's sign is turned there
                      [0.5, 0, 0.5, 0.5, 0.5, 0], [0] * 6, [NAN] * 6):
            self.assertFalse(explained(wrong, one, pairs), wrong)
        self.assertFalse(explained(one, [1, 0, -0.19, 1, -0.19, 0], pairs))          # igraph's has nothing below 0
        self.assertFalse(explained([1, 0, 1, 1, 1, 0], one, [*pairs, (0, 3, 1.0)]))  # one part has the eigenvalue alone
        self.assertEqual(causes.derived("leading_parts_spread", 6, pairs, True), 2)
        self.assertEqual(causes.derived("leading_parts_spread", 6, [*pairs, (0, 3, 1.0)], True), 0)
        # a loop counts twice: one node with a loop and a pair joined twice share 2; the pair's sum is twice the node's
        self.assertEqual(causes.derived("leading_parts_spread", 3, [(0, 0, 1.0), (1, 2, 1.0), (2, 1, 1.0)], True), 3)

    def test_two_leading_values_of_one_part(self):
        """A cycle with loops at two nodes: far apart the leading values are one double, near each other two."""
        n = 120
        ring = [(i, (i + 1) % n, 1.0) for i in range(n)]
        far, near = [*ring, (0, 0, 1.0), (60, 60, 1.0)], [*ring, (0, 0, 1.0), (6, 6, 1.0)]
        a = np.zeros((n, n))
        for u, v, _w in far:
            a[u, v] += 1
            a[v, u] += 1
        w, q = np.linalg.eigh(a)
        self.assertLess(w[-1] - w[-2], 1e-13)

        def mixed(first, second):
            """The vector of the two with these values at nodes 0 and 60."""
            return q[:, -2:] @ np.linalg.solve(q[[0, 60], -2:], [first, second])
        graphtool, igraph = mixed(1, -0.25), abs(mixed(1, 0.9999))
        for x in (graphtool, igraph, mixed(-0.4, 1), mixed(1, 0)):
            x /= x.max()
            self.assertTrue(holds("near_pair_of_leading_values", n, far, x, igraph / igraph.max(), True))
            self.assertFalse(holds("near_pair_of_leading_values", n, near, x, igraph, True))
        for wrong in (graphtool + 1e-9 * (np.arange(n) == 30), graphtool / 2, np.ones(n), np.zeros(n), np.full(n, NAN), mixed(1, -1.2)):
            self.assertFalse(holds("near_pair_of_leading_values", n, far, wrong, igraph, True))
        self.assertFalse(holds("near_pair_of_leading_values", n, far, igraph, graphtool, True))      # igraph's has nothing below 0

        def centralization(x):
            return [float((1 - x / x.max()).sum() / (n - 2))]
        ends = centralization(mixed(1, 1)), centralization(graphtool)
        self.assertTrue(holds("centralization_of_a_near_pair", n, far, *ends, True))
        self.assertFalse(holds("centralization_of_a_near_pair", n, near, *ends, True))
        room = causes.derived("near_pair_centralization", n, far, True)
        self.assertLess(abs(ends[0][0] - ends[1][0]), room)
        self.assertLess(room, 0.06)
        self.assertEqual(causes.derived("near_pair_centralization", n, near, True), 0)
        for wrong in ([ends[0][0] - room], [ends[1][0] + room], [NAN], [0.0]):
            self.assertFalse(holds("centralization_of_a_near_pair", n, far, wrong, ends[1], True), wrong)
            self.assertFalse(holds("centralization_of_a_near_pair", n, far, ends[1], wrong, True), wrong)

    def test_a_likelihood_without_an_end(self):
        """sna on s024_gnp_sparse of seed 20261231700, beside the same network with an arc more, which has a maximum."""
        arcs = [(0, 1, 1.0), (0, 3, 1.0), (1, 0, 1.0), (1, 2, 1.0), (2, 0, 1.0), (2, 3, 1.0), (3, 1, 1.0), (3, 2, 1.0)]
        sna = [(0.33333333210504357, 2.3333333339474769), (-15532.527086711007, 0.3333333331797988, 26.977558337468729)]
        due = [(0.0909090909090913, 2.4545454545454546), (-1.0, 0.30151134457776446, -0.87996358722196111)]

        def explained(tool, other, edges=arcs):
            return causes.CAUSES["likelihood_without_end"](causes.Case(4, edges, True, tool, other))
        self.assertTrue(explained(sna, due))
        self.assertEqual(causes.derived("runaway_likelihood", 4, arcs, True), math.inf)
        for wrong in ([sna[0], (-15000.0, *sna[1][1:])], [sna[0], (*sna[1][:2], 27.0)], [(0.34, sna[0][1]), sna[1]], due, [(NAN, NAN), (NAN,) * 3]):
            self.assertFalse(explained(wrong, due), wrong)
        self.assertFalse(explained(sna, [due[0], (-1.0, 0.31, due[1][2])]))
        self.assertFalse(explained(sna, sna))
        more = [*arcs, (0, 2, 1.0)]
        self.assertFalse(explained(sna, due, more))
        self.assertEqual(causes.derived("runaway_likelihood", 4, more, True), 0)
        self.assertEqual(causes.derived("runaway_likelihood", 4, [], True), 0)

    def test_the_interval_of_rho_with_weights_below_0(self):
        """sna on s015_messy of seed 20261231600, whose W has a complex pair of size 16.39: the definition ends at 1 / 16.39, sna beyond it.
        Weights below 0 that are alone in their rows are 1 in W, and W without weights has none below 0: there the interval ends at 1."""
        ties = [(6, 5, 1.797302), (8, 4, -1.227316), (4, 0, -0.487316), (0, 7, -1.062519), (7, 7, 3.774998), (6, 7, 3.026489), (2, 8, -0.910593), (0, 8, -0.877744), (11, 4, 0.593772), (0, 5, -1.25211), (8, 10, 3.270764)]
        ties += [(0, 3, -0.15878), (10, 7, -1.653336), (4, 6, -1.83627), (11, 11, 1.831992), (4, 1, 1.802682), (7, 2, 1.646081), (9, 0, -1.888416), (2, 4, 1.108805), (9, 6, 3.324789), (10, 10, -1.024512), (11, 10, -1.988965)]
        sna = [(-0.14336811392867874, 1.3445797844244496), (0.1659367551109785, 3.3046322473745233, -28.691164091199884)]
        due = [(1.7472411330138549, 1.0674409115258447), (0.06099637741534368, 3.0371341939795067, -29.562489965872892)]

        def explained(tool, other, edges=ties):
            return causes.CAUSES["own_likelihood"](causes.Case(12, edges, False, tool, other))
        self.assertTrue(explained(sna, due))
        self.assertFalse(explained(due, sna))               # the definition beyond its own interval
        for wrong in ([(-0.144, sna[0][1]), sna[1]], [sna[0], (0.17, *sna[1][1:])], [sna[0], (*sna[1][:2], -28.6)]):
            self.assertFalse(explained(wrong, due), wrong)
            self.assertFalse(explained(sna, wrong), wrong)
        self.assertFalse(explained(sna, due, [(u, v, abs(w)) for u, v, w in ties]))
        case = causes.Case(12, ties, False, [], [])
        self.assertAlmostEqual(causes._end_of_rho(causes._rows_at_1(case, True)), due[1][0], delta=1e-14)
        self.assertEqual(causes._end_of_rho(causes._rows_at_1(case, False)), 1.0)
        star = causes.Case(5, [(k, 0, -float(k)) for k in range(1, 5)], True, [], [])
        self.assertEqual(causes._end_of_rho(causes._rows_at_1(star, True)), 1.0)

    def test_the_places_of_one_arc(self):
        """sna and the definition on s015_messy of seed 20261231700: ten nodes, the arc 2 -> 0 and a loop."""
        ties = [(7, 7, 2.0), (7, 7, 7.0), (2, 0, 9.0), (2, 0, 2.0)]
        sna = [(0.31, 0.78, 0.271), (0.724, 0.254, 0.763), (0.31, 0.518, 0.552)]
        due = [(0.6831275720164609, 0.5967078189300411, 0.3065843621399177), (0.38271604938271603, 0.4691358024691358, 0.7592592592592593),
               (0.6831275720164609, 0.9032921810699589, 0.668724279835391)]

        def explained(tool, other, edges=ties):
            return causes.CAUSES["relabeling_tails_of_ties"](causes.Case(10, edges, True, tool, other))
        self.assertTrue(explained(sna, due))
        self.assertFalse(explained(due, sna))
        self.assertFalse(explained(sna, sna))
        self.assertFalse(explained(due, due))
        for i in range(3):
            for j in range(3):
                for x, y in ((sna, due), (due, sna)):
                    moved = [tuple(v + 0.17 * (r == i and k == j) for k, v in enumerate(row)) for r, row in enumerate(x)]
                    self.assertFalse(explained(*((moved, y) if x is sna else (y, moved))), (i, j))
        self.assertFalse(explained(sna, due, [(0, 1, 1.0), (1, 2, 1.0), (2, 3, 1.0), (3, 4, 1.0)]))      # 5 nodes with ties: 30,240 places

    def test_a_shared_leading_eigenvalue_in_unit_vectors(self):
        # case eigenvector--any--6671a84b: four ties that share no node
        ties = [(0, 6, 1.0), (2, 4, 1.0), (3, 7, 1.0), (5, 1, 1.0)]
        gt = [0.2528218300727177, -0.20464947931838712, 0.50254784604448, -0.3763580413508507,
              0.50254784604448, -0.20464947931838715, 0.2528218300727177, -0.3763580413508507]
        even = [0.3535533905932738] * 8

        def explained(x, y, edges=ties, directed=False):
            return holds("leading_eigenvalue_of_parts_unit", 8, edges, x, y, directed)
        self.assertTrue(explained(gt, even))
        off = [gt[0] + 1e-9, *gt[1:]]
        for x, y in ((off, even), (gt, [even[0] + 1e-9, *even[1:]]), (even, gt), ([2 * v for v in gt], even), (gt, [0.0] * 8),
                     ([-v for v in gt], even), ([NAN] * 8, even), (gt, [NAN] * 8)):
            self.assertFalse(explained(x, y), (x, y))
        self.assertFalse(explained(gt, even, [*ties, (0, 6, 1.0)]))      # one tie doubled has the eigenvalue alone
        self.assertFalse(explained(gt, even, directed=True))
        self.assertAlmostEqual(causes.derived("leading_parts_spread_unit", 8, ties, False), math.sqrt(2), 14)
        self.assertEqual(causes.derived("leading_parts_spread_unit", 8, [*ties, (0, 6, 1.0)], False), 0)
        # a loop counts once here: one node with a loop and a tie share the eigenvalue 1
        self.assertAlmostEqual(causes.derived("leading_parts_spread_unit", 3, [(0, 0, 1.0), (1, 2, 1.0)], False), 2, 14)

    def test_a_p_value_on_the_level(self):
        # node 1: weights 8 and 2 (p = 1/5 for the 8)
        path = [(1, 2, 2.0), (2, 3, 8.0), (1, 0, 8.0)]
        self.assertTrue(holds("p_at_level", 4, path, [0, 1, 1], [0, 0, 0]))
        self.assertFalse(holds("p_at_level", 4, path, [1, 1, 1], [0, 0, 0]))
        self.assertFalse(holds("p_at_level", 4, path, [0, 1, 1], [0, 0, 1]))
        self.assertFalse(holds("p_at_level", 4, [(1, 2, 2.0), (2, 3, 7.0), (1, 0, 7.0)], [0, 1, 1], [0, 0, 0]))

    def test_the_spacing_below_one_over_the_smallest_length(self):
        edges = saved("rws_nodes_weighted--networkx--a204be14")
        self.assertAlmostEqual(causes.derived("smallest_tie_digits", 4, edges, False), 2.0 ** -53 / 4.56579e-06, 20)


if __name__ == "__main__":
    unittest.main()
