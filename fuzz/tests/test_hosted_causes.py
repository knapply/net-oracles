"""The causes and bounds of the hosted fuzz of seed 20261226000 and of the round of seed 20270120333 (fuzz.md, H12, H24, O13,
O46, O60, O63 to O65, C39, C52): each holds the answer it was written for and refuses it with a small fault put in, on the
tool's side and on the other."""
import inspect
import math
import json
import random
import sys
import unittest
import unittest.mock
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "fuzz"), str(ROOT)]

import causes  # noqa: E402
import compare  # noqa: E402
import triage  # noqa: E402
from fuzz import leiden_runs  # noqa: E402

FOUR = [(0, 1, 5e-6), (1, 3, 5e-6), (0, 2, 5e-6), (2, 3, 5.0001e-6)]
TRIANGLES = [(0, 1), (0, 2), (1, 2), (3, 4), (3, 5), (4, 5), (2, 3)]


def rows(values):
    return [x if isinstance(x, tuple) else (float(x),) for x in values]


def holds(name, n, edges, t, o, directed=False):
    return causes.holds(name, n, [(u, v, float(w)) for u, v, w in edges], directed, rows(t), rows(o), 1e-12, 1e-14)


class LouvainRuns(unittest.TestCase):
    """louvain_quality_weighted (C37): the mean of 20 runs on a small network."""
    SIX = [(0, 4, 2.5), (0, 5, 2.5), (5, 1, 1.5), (2, 3, 0.5), (4, 2, 1.5)]
    FOUR = [(0, 1, 2.0), (1, 2, 1.0), (2, 3, 8.0), (3, 0, 5.0)]

    def test_each_mean_is_of_twenty_ends(self):
        low, high = 41.5 / 289, 51.5 / 289              # each a modularity over (2 m)^2 = 17^2
        mean = lambda k: [(k * high + (20 - k) * low) / 20]     # noqa: E731
        said = lambda x, y, n=6, e=self.SIX, d=False: causes.holds("means_of_twenty_louvain_runs", n, e, d, x, y)     # noqa: E731
        self.assertTrue(said(mean(9), mean(17)) and said(mean(17), mean(9)))
        self.assertTrue(said([0.04375], [7 / 128], 4, self.FOUR))
        for x in ([high / 2], [0.0], [mean(9)[0] * 1.01], [mean(9)[0] + 1e-9], [-mean(9)[0]], [math.nan], [0.2], [], mean(9) * 2):
            self.assertFalse(said(x, mean(17)), x)
            self.assertFalse(said(mean(17), x), x)
        self.assertFalse(said(mean(9), mean(17), d=True))
        self.assertFalse(said([0.04375], [7 / 128], 4, [(u, v, 1.0) for u, v, _w in self.FOUR]))
        self.assertFalse(said(mean(9), mean(17), 8))

    def test_the_ends(self):
        ends = causes._louvain_ends(causes.Case(4, self.FOUR, False, [], []))
        self.assertEqual(ends, [0.0, 7 / 128])
        self.assertIsNone(causes._louvain_ends(causes.Case(4, [(0, 1, -1.0), (1, 2, 3.0)], False, [], [])))
        self.assertIsNone(causes._louvain_ends(causes.Case(3, [(0, 1, 0.0)], False, [], [])))


class Held(unittest.TestCase):
    """`both`: the cause holds the two answers, and neither with a fault put in."""

    def both(self, name, n, edges, t, o, faults_t, faults_o, directed=False):
        self.assertTrue(holds(name, n, edges, t, o, directed), name)
        for bad in faults_t:
            self.assertFalse(holds(name, n, edges, bad, o, directed), (name, "tool", bad))
        for bad in faults_o:
            self.assertFalse(holds(name, n, edges, t, bad, directed), (name, "other", bad))


class Trees(Held):
    def path(self, n, seed=1):
        at = list(range(n))
        random.Random(seed).shuffle(at)
        return at, [(at[i], at[i + 1], 1.0) for i in range(n - 1)]

    def test_information_is_counted_on_a_tree(self):
        n = 300
        at, edges = self.path(n)
        right = [0.0] * n
        for i, v in enumerate(at):
            right[v] = n / (i * (i + 1) / 2 + (n - 1 - i) * (n - i) / 2)
        off = [x * (1 + 1e-13) for x in right]
        self.both("other_is_unit_information", n, edges, off, right, [], [[right[0] * (1 + 1e-6), *right[1:]]])
        # no tree: a cycle's resistances are k (n - k) / n
        cycle = [(i, (i + 1) % 9, 2.0) for i in range(9)]
        due = 9 / sum(k * (9 - k) / 9 for k in range(1, 9))
        self.both("other_is_unit_information", 9, cycle, [due * (1 + 1e-13)] * 9, [due] * 9, [], [[due * 1.001] * 9])
        # and one too large for decimals, by a step of refinement: a cycle, and the same without a tie of it and with a chord
        n = 302
        self.assertGreater(n, causes.EXACT_NODES)
        ring = [(i, (i + 1) % n, 1.0) for i in range(n)]
        due = n / sum(Fraction(k * (n - k), n) for k in range(1, n))
        self.assertLess(max(abs(x / float(due) - 1) for x in causes._refined_information(n, ring)), 1e-15)
        self.both("other_is_unit_information", n, ring, [float(due)] * n, [float(due)] * n, [], [[float(due) * (1 + 1e-9)] * n])
        self.assertFalse(holds("other_is_unit_information", n, [*ring, (0, 150, 1)], [float(due)] * n, [float(due)] * n))

    def test_information_digits_grow_with_the_condition_number(self):
        size = lambda n: causes.derived("unit_information_digits", n, self.path(n)[1], False)      # noqa: E731
        largest = lambda n: n / (2 * sum(range(1, n // 2 + 1)))                                    # noqa: E731
        self.assertLess(abs(size(427) / largest(427) / 5e-11 - 1), 0.02)
        self.assertLess(size(20) / largest(20), 1e-14)                          # a well conditioned path gets next to nothing
        self.assertEqual(causes.derived("unit_information_digits", 4, [(0, 1, 1.0), (2, 3, 1.0)], False), 0.0)

    def test_mean_edge_flow(self):
        n = 30
        at, edges = self.path(n)
        right = [2 * (i + 1) * (n - 1 - i) / 2 / ((n - 1) * (n - 2)) for i in range(n - 1)]
        off = [x + 1e-13 for x in right]
        self.both("other_is_unit_edge_flow_mean", n, edges, off, right, [], [[right[0] * 1.001, *right[1:]], [n * x for x in right]])

    def test_potentials_on_a_long_path(self):
        u = 2.0 ** -53
        size = lambda n: causes.derived("potential_digits", n, self.path(n)[1], False)     # noqa: E731
        self.assertAlmostEqual(size(40) / (6 * u * 39), 1.0, places=9)
        self.assertAlmostEqual(size(400) / (40 * u * 399), 1.0, places=9)
        self.assertAlmostEqual(size(2517) / (251.7 * u * 2516), 1.0, places=9)             # by its longest path: any size
        n, edges = 2517, self.path(2517)[1]
        self.assertEqual(causes.derived("potential_digits", n, edges[1:], False), 0.0)     # in two parts

    def test_resistances_of_a_network_in_parts(self):
        # 0-1-2 of lengths 2 and 3, 3 alone, 4-5 of length 7
        edges, inf = [(0, 1, 2.0), (1, 2, 3.0), (4, 5, 7.0)], math.inf
        want = [[0, 2, 5, inf, inf, inf], [2, 0, 3, inf, inf, inf], [5, 3, 0, inf, inf, inf], [inf, inf, inf, 0, inf, inf],
                [inf, inf, inf, inf, 0, 7], [inf, inf, inf, inf, 7, 0]]
        o = [tuple(map(float, r)) for r in want]
        t = [tuple(x * (1 + 1e-13) for x in r) for r in o]
        wrong = [tuple(6.9 if x == 7 else x for x in r) for r in o]
        joined = [tuple(9.0 if x == inf else x for x in r) for r in o]
        self.both("other_is_resistance", 6, edges, t, o, [], [wrong, joined])


class LeidenRows(Held):
    def test_every_stable_division_of_a_path_passes(self):
        from itertools import combinations
        seen = others = 0
        for m in range(8, 17):
            for k in range(2, m):
                for cut in combinations(range(1, m + 1), k - 1):
                    d = [2 * (b - a) for a, b in zip((0, *cut), (*cut, m + 1))]
                    d[0], d[-1] = d[0] - 1, d[-1] - 1
                    if all(a * b >= 2 * m and abs(a - b) <= 2 for a, b in zip(d, d[1:])):
                        seen += 1
                        q = 1 - (k - 1) / m - sum(x * x for x in d) / (4 * m * m)
                        self.assertTrue(leiden_runs.on_a_path(m, round(q, 10), k), (m, d))
                        self.assertFalse(leiden_runs.on_a_path(m, round(q + 1 / (4 * m * m), 10), k), (m, d))
                        others += leiden_runs.on_a_path(m, round(q, 10), k + 1)
        self.assertGreater(seen, 30)
        self.assertLess(others, seen / 5)             # with another number of groups hardly a row could be one

    def test_a_long_path(self):
        n = 500
        edges = [(i, i + 1, 1.0) for i in range(n - 1)]

        def row(pieces):
            d = [2 * x for x in pieces]
            d[0], d[-1], m = d[0] - 1, d[-1] - 1, n - 1
            return 1 - (len(d) - 1) / m - sum(x * x for x in d) / (4 * m * m), float(len(d))
        t, o = [row([25] * 20), row([24, 26] * 10)] * 3, [row([25] * 20)] * 6
        unequal, crowded = row([15, 35] * 10), row([10] * 50)       # a node gains by moving over; two pieces gain by joining
        self.both("stable_divisions", n, edges, t, o, [[unequal, *t[1:]], [crowded, *t[1:]]], [[unequal, *o[1:]]])
        # a branch is no path, and its rows are looked for one by one
        self.assertFalse(leiden_runs._is_path(4, ((0, 1, 1), (0, 2, 1), (0, 3, 1))))
        self.assertFalse(leiden_runs._is_path(5, ((0, 1, 1), (2, 3, 1), (3, 4, 1), (4, 2, 1))))

    def test_loops_taken_off_a_move(self):
        # s032_messy: apart (12 - 0.2) / 14, in one group (14 - 0.4) / 14
        edges = [(0, 0, 1)] * 4 + [(0, 1, 1)] + [(1, 1, 1)] * 2
        self.both("move_short_of_the_loops", 2, edges, [11.8 / 14], [13.6 / 14], [[13.6 / 14], [0.85]], [[11.8 / 14], [0.98]])
        # one loop at a node is right in leidenalg: nothing to explain
        self.assertFalse(holds("move_short_of_the_loops", 2, [(0, 0, 1), (0, 1, 1), (1, 1, 1)], [3.8 / 6], [5.6 / 6]))


class Paths(Held):
    def test_two_routes_tied(self):
        self.both("lengths_tied_sampled", 4, FOUR, [1 / 6] * 4, [1 / 3, 1 / 3, 0, 0],
                  [[1 / 3, 1 / 3, 0, 0], [1 / 6, 1 / 6, 1 / 6, 0.17]], [[1 / 6] * 4, [1 / 3, 1 / 3, 0.001, 0]])

    def test_first_node_of_a_lower_bound(self):
        # F170's network: distance sums 15 10 10 9 10 15 11, and node 2 has a bound of 9
        edges = [(0, 1, 1), (1, 2, 1), (1, 3, 1), (2, 3, 1), (2, 6, 1), (3, 4, 1), (4, 5, 1), (4, 6, 1)]
        from itertools import permutations
        from runner import objects
        g = objects.Graph(7, False, [(a, b, 1.0) for a, b, _w in edges])
        kinds = {rule: [p for p in permutations(range(7), 3) if objects.CHECKS[rule](g, {}, list(map(float, p))) == [1.0]]
                 for rule in ("group_closeness_greedy", "group_closeness_cut")}
        greedy, cut = kinds["group_closeness_greedy"], [p for p in kinds["group_closeness_cut"] if p[0] == 2]
        self.assertTrue(greedy and cut)
        self.both("first_node_of_a_lower_bound", 7, edges, cut[0], greedy[0],
                  [greedy[-1], (1, *cut[0][1:]) if cut[0][1] != 1 else (0, *cut[0][1:])], [cut[0], cut[0][::-1]])

    def test_compactness_has_the_bound_of_its_distances(self):
        edges = [(0, 1, 1e-6), (1, 2, 3.0)]
        params = {"fn": "compactness", "weighted": True}
        plain = compare.conditioned_bound("path_sums", 3, edges, False, params)
        self.assertIsNotNone(plain)
        self.assertLess(plain[0], 1e-9)
        offset = compare._path_sums_bound(3, edges, False, params, 1.0)
        # one length of 1e-6 beside an offset of 1: 1 / d moves by some u / d^2, two of the six pairs
        self.assertTrue(2 / 6 * 2.0 ** -53 * 1e12 < offset[0] < 2 / 6 * 6 * 2.0 ** -53 * 1e12, offset)


class Matrices(Held):
    def test_a_loop_added_and_taken_off(self):
        arcs = [(0, 1, 0.397), (0, 0, 1e7), (1, 0, 2.0)]
        o = [(0.397, -0.397), (-2.0, 2.0)]
        lost = (0.397 + 1e7) - 1e7
        self.assertNotEqual(lost, 0.397)
        t = [(lost, -0.397), (-2.0, 2.0)]
        self.both("loop_added_and_taken_off", 2, arcs, t, o,
                  [[(0.39698, -0.397), (-2.0, 2.0)], [(lost, -0.39699999988), (-2.0, 2.0)], [(lost, -0.397), (-2.0, 2.0 + 1e-9)]],
                  [t, [(0.397 + 1e7, -0.397), (-2.0, 2.0)]], directed=True)
        room = causes.derived("loop_digits", 2, [(u, v, float(w)) for u, v, w in arcs], True)
        self.assertTrue(abs(lost - 0.397) < room < 1e-8, room)
        self.assertEqual(causes.derived("loop_digits", 2, [(0, 1, 1e7)], True), 0.0)

    def test_a_node_as_near_to_two_generators(self):
        """s036_isolates of seed 20270123666: with the arcs of a pair counted apart node 4 is as near to node 6 as to node 2,
        and python-igraph's draw gave it to node 2. A partition that no draw gives at that radius stays unknown."""
        edges = [(a, b, 1.0) for a, b in ((0, 4), (0, 6), (0, 5), (2, 4), (2, 6), (4, 0), (4, 6), (6, 0), (6, 4), (5, 2))]
        right, drawn = [0, 1, 2, 3, 0, 4, 0], [0, 1, 2, 3, 2, 4, 0]
        self.assertTrue(holds("arcs_both_ways_searched", 7, edges, drawn, right, True))
        for wrong in ([0, 1, 2, 3, 4, 5, 6], [0, 1, 2, 3, 1, 4, 0], [0, 1, 2, 3, 2, 4, 3], [0, 0, 2, 3, 2, 4, 0]):
            self.assertFalse(holds("arcs_both_ways_searched", 7, edges, wrong, right, True), wrong)
        self.assertFalse(holds("arcs_both_ways_searched", 7, edges, drawn, drawn, True))

    def test_strengths_that_cancel(self):
        self.both("strengths_cancel", 4, FOUR, [5.169855605932926e-06], [0.0], [[math.nan], [-5.169855605932926e-06], [5e-6]], [[5.17e-6], [0.01]])
        room = causes.derived("newman_strength_digits", 4, FOUR, False)
        self.assertTrue(5.17e-6 < room < 1e-2, room)                             # the key's size: a value off by more is refused
        self.assertLess(causes.derived("newman_strength_digits", 4, [(0, 1, 1.0), (1, 2, 1.0), (2, 3, 1.0)], False), 1e-12)

    def test_the_inverted_zero_in_spanning_trees(self):
        n = 12
        edges = [(i, j, 1) for i in range(n) for j in range(i)]
        off, right = 0.16796875, 1 / 6
        self.both("zero_eigenvalue_inverted_edges", n, edges, [off] * 66, [right] * 66,
                  [[0.168123456789] * 66, [0.75] * 66], [[off] * 66])
        pairs = [(e, f) for e in range(8) for f in range(e + 1, 8)]
        near = [len({*edges[e][:2]} & {*edges[f][:2]}) for e, f in pairs]
        # R^2 - K^2 with R = 2 / n, K = 1 / n for two edges with a node in common and 0 for others
        o = [(4 - k) / n ** 2 for k in near]
        r = off
        t = [r * r - (r / 2) ** 2 * k for k in near]
        self.both("zero_eigenvalue_inverted_pairs", n, edges, t, o, [[x + 1e-5 * math.pi for x in t], [0.5] * 28], [t])

    def test_an_eigenvalue_below_the_threshold(self):
        ties = lambda w: [(u, v, w) for u, v in TRIANGLES]            # noqa: E731
        two = 5 / 14
        self.both("small_eigenvalue_left_whole_weighted", 6, ties(1e-9), [0.0], [two], [[two], [0.1]], [[0.0], [0.3]])
        self.assertFalse(holds("small_eigenvalue_left_whole_weighted", 6, ties(1e-8), [0.0], [two]))      # igraph divides there
        # two small components left in one group beside a tie of 635: 9.4e-13 of modularity, and no other value so near passes
        far = [(0, 4, 0.00188617), (5, 6, 635.037), (3, 1, 0.000100366), (2, 7, 0.00445137)]
        t, o = 2.0275320630080972e-05, 2.0275321569284772e-05
        held = lambda t, o: holds("small_eigenvalue_left_whole_weighted", 8, far, [t], [o])               # noqa: E731
        self.assertTrue(held(t, o))
        for x, y in ((o, o), (o, t), ((t + o) / 2, o), (t - 1e-13, o), (t + 1e-13, o), (o + 1e-13, o), (t, o + 1e-7)):
            self.assertFalse(held(x, y), (x, y))

    def test_an_iteration_that_stops_early(self):
        import numpy as np
        n = 70
        edges = [(i, i + 1, 1) for i in range(n - 1)] + [(9, 10, 1), (n - 12, n - 11, 1)]
        a = np.zeros((n, n))
        for u, v, _w in edges:
            a[u, v] += 1
            a[v, u] += 1
        lam, vec = np.linalg.eigh(a)
        self.assertLess(lam[-1] - lam[-2], 1e-6)
        o, x = np.abs(vec[:, -1]), np.full(n, 1 / n)
        for _ in range(100):
            last, x = x, x + a @ x
            x = x / np.linalg.norm(x)
            if np.abs(x - last).sum() < n * 1e-6:
                break
        self.assertGreater(np.abs(o - x).max(), 1e-4)
        self.both("nx_eigenvector_stops_early", n, edges, list(x), list(o), [list(o), [x[0] + 1e-6, *x[1:]]], [list(x)])

    def test_an_iteration_that_stops_early_on_weights_far_apart(self):
        a, b, c = 716055.0, 1.27558e-06, 0.00041024
        r = (a * b * c) ** (1 / 3)                       # x1 r = a x0, x2 r = b x1, x0 r = c x2
        o = [r / a, 1.0, b / r]
        o = [x / math.hypot(*o) for x in o]
        t = [6.986994963858108e-07, 0.9999999999988638, 1.3357872362375841e-06]            # NetworkX 3.7
        self.both("nx_eigenvector_stops_early_weighted", 3, [(0, 1, a), (1, 2, b), (2, 0, c)], t, o,
                  [o, [2 * t[0], *t[1:]], [t[0], t[1], 1.01 * t[2]]], [t, [2 * o[0], *o[1:]]], directed=True)
        # not strongly connected: a vector above 0 need not be the only one
        self.assertFalse(holds("nx_eigenvector_stops_early_weighted", 2, [(0, 0, 1.0), (1, 1, 1.0)], [0.6, 0.8], [0.6, 0.8], True))


class Voronoi(Held):
    def test_the_modularity_of_the_cells(self):
        def held(rng):
            n = 7
            arcs = [(u, v, 1.0) for u in range(n) for v in range(n) if u != v and rng.random() < 0.35]
            case = causes.Case(n, tuple(arcs), True, [], [])
            if not causes._arcs_and_reverses(case) or (best := causes._voronoi_best(case)) is None:
                return None
            whole = len({e[:2] for e in arcs}) ** 2
            o, found = causes._quality(case, best) / whole, [q for q, _x in causes._voronoi_cells(case, True)]
            for q in found:
                if q > max(found[0], found[-1]) and abs(q / whole - o) > 1e-6:
                    return n, arcs, q / whole, o
            return None
        got = next(x for seed in range(300) if (x := held(random.Random(seed))))
        n, arcs, t, o = got
        self.both("arcs_both_ways_modularity", n, arcs, [t], [o], [[t + 1e-6]], [[o + 1e-6]], directed=True)


class Walks(Held):
    def test_a_search_given_up_is_an_open_pair(self):
        from runner import again, in_words
        edges = [(u, v, 1.0) for u, v in TRIANGLES]
        case = causes.Case(6, tuple(edges), False, [], [])
        due = 5 / 14
        self.assertEqual(again.AGAIN["walktrap_weighted"](case, [due]), "")
        self.assertFalse(holds("queue_not_searched_out", 6, edges, [0.1], [due]))            # the search ends: no run gives 0.1
        tries, in_words.TRIES = in_words.TRIES, 0
        try:
            in_words._search.cache_clear()
            self.assertTrue(holds("queue_not_searched_out", 6, edges, [0.1], [due]))
            self.assertFalse(holds("queue_not_searched_out", 6, edges, [0.1], [due + 0.01]))  # the definition's must be its own
            self.assertFalse(holds("queue_not_searched_out", 6, edges, [0.9], [due]))         # no modularity of six nodes
        finally:
            in_words.TRIES = tries


class Judged(unittest.TestCase):
    """What the triage does with a size, a range and an undeclared difference."""

    def test_a_derived_size_is_beside_the_conditioned_bound(self):
        a, b = [1.0, 5.0], [1.0 + 3e-6, 5.0]
        gap = lambda leaves: compare.difference(a, b, "values", rel=1e-12, leaves=leaves)["excess"]       # noqa: E731
        self.assertAlmostEqual(gap(None), 3e-6, places=10)
        self.assertAlmostEqual(gap([2e-6, 0.0]), 1e-6, places=10)
        self.assertAlmostEqual(gap([0.0, 2e-6]), 3e-6, places=10)               # the bound of another element is no help
        self.assertAlmostEqual(gap([2e-6]), 3e-6, places=10)                    # not one an element: not read

    def test_the_range_is_not_asked_of_a_rounding_between_components(self):
        spec = {"entry": "cx_communicability", "tool": "networkx", "group": "H21", "within": {"abs": 1e-3}}
        part, room = [0, 0, 1], 1e-9
        right = [(1.5, 0.5, 0.0), (0.5, 1.5, 0.0), (0.0, 0.0, 1.0)]
        for x, due in ((-0.9e-9, True), (-2e-6, False)):
            t = [(1.5001, 0.5, x), (0.5, 1.5, 0.0), (x, 0.0, 1.0)]
            fits = triage.within_fn(("definition", "networkx"), right, t, "values", between=(part, room), top=1.5, n=3,
                                    graph=lambda: ([(0, 1, 1.0)], False), tol=(1e-12, 1e-12))
            self.assertEqual(bool(fits(spec)), due, x)

    def test_the_flow_is_read_where_the_least_is_lost(self):
        import ast
        import types
        tree = ast.parse((ROOT / "harness/oracles/graphtool_core_oracle.py").read_text())
        one = types.ModuleType("one")
        one.math = math
        exec(compile(ast.Module([x for x in tree.body if getattr(x, "name", "") == "flow_value"], []), "flow", "exec"), one.__dict__)
        due = 0.00345634604                     # 0 -> 1 of 45312.6, then 1 -> 2 that is full
        arcs, res = [(0, 1, 45312.6), (1, 2, due)], [45312.6 - due, 0.0]
        self.assertNotEqual(one.flow_value(arcs, res, {0}), due)
        self.assertEqual(one.flow_value(arcs, res, {0}, {0, 1}), due)
        # what enters one set and does not leave the other is no flow: the source's side is read
        self.assertEqual(one.flow_value(arcs, [45311.6, 0.0], {0}, {0, 1}), 1.0)


class Round(unittest.TestCase):
    """The round of seed 20270121444."""

    def test_the_current_of_a_loop_on_as_many_edges_as_nodes(self):
        """0-1 and a loop at 1: two edges, two nodes, and the value of the loop's edge must not be read as node 1's."""
        edges = [(0, 1, 2.5), (1, 1, 1.5)]
        self.assertTrue(holds("loops_carry_current", 2, edges, [0.5, 0.5], [0.5, 0.0]))
        for t, o in (([0.5, 0.6], [0.5, 0.0]), ([0.5, 0.5], [0.4, 0.0]), ([0.6, 0.0], [0.5, 0.0])):
            self.assertFalse(holds("loops_carry_current", 2, edges, t, o), (t, o))

    def test_copies_of_zero(self):
        """Three paths of 3, 4 and 5 nodes: 0 three times. The tool may have one copy or two, with the vectors of what follows."""
        import numpy as np
        nan = math.nan
        edges = [(i, i + 1, 1.0) for i in range(11) if i not in (2, 6)]
        a = np.zeros((12, 12))
        for u, v, _w in edges:
            a[u, v] = a[v, u] = 1
        d = a.sum(1)
        lam, q = np.linalg.eigh(np.eye(12) - a / np.sqrt(np.outer(d, d)))
        q = [list(x if x[np.argmax(np.abs(x) > np.abs(x).max() * (1 - 1e-6))] > 0 else -x) for x in q.T]
        self.assertLess(abs(lam[2]), 1e-12)
        self.assertGreater(lam[3], 0.1)
        o = [0.0, 0.0, 0.0, 0.0] + [nan] * 24
        one = [0.0, lam[3], 0.0, 1.0] + [nan] * 12 + q[3]
        two = [lam[3], lam[4], 1.0, 1.0] + q[3] + q[4]
        for t in (one, two):
            self.assertTrue(holds("copies_of_zero_missed", 12, edges, t, o))
        # planted: an eigenvalue of its own left out, a wrong flag, a vector of the other sign, a wrong other side, nothing missed
        flipped = [0.0, lam[3], 0.0, 1.0] + [nan] * 12 + [-x for x in q[3]]
        for t, right in (([lam[4], lam[5], 1.0, 1.0] + q[4] + q[5], o), ([0.0, lam[3], 0.0, 0.0] + one[4:], o), (flipped, o),
                         (one, [0.0, 0.1] + o[2:]), (o, o)):
            self.assertFalse(holds("copies_of_zero_missed", 12, edges, t, right))
        joined = [*edges, (2, 3, 1.0), (6, 7, 1.0)]
        self.assertFalse(holds("copies_of_zero_missed", 12, joined, one, o))

    def test_the_walk_that_starts_again(self):
        """0 -> 1 and 2 -> 0: 1 has no way out, 2 is never reached. x0 = 1 / 1.8, x1 = 0.8 x0."""
        arcs, due = [(0, 1, 3.0), (2, 0, 2.0)], [1 / 1.8, 0.8 / 1.8, 0.0]
        rest = [due[0], due[1] - 5e-14, 5e-14]
        for name in ("other_is_restarted_walk", "other_is_restarted_walk_weighted"):
            self.assertTrue(holds(name, 3, arcs, rest, due, directed=True))
            self.assertFalse(holds(name, 3, arcs, rest, [due[0], due[1] - 1e-9, 1e-9], directed=True))
        split = [(0, 1, 3.0), (0, 2, 1.0)]
        self.assertTrue(holds("other_is_restarted_walk", 3, split, [0], [1 / 1.8, 0.4 / 1.8, 0.4 / 1.8], directed=True))
        self.assertTrue(holds("other_is_restarted_walk_weighted", 3, split, [0], [1 / 1.8, 0.6 / 1.8, 0.2 / 1.8], directed=True))
        self.assertAlmostEqual(causes.derived("walk_stop_digits", 123, arcs, True), 4.92e-12, 20)


class SeedOfThe27th(Held):
    """The causes and the bound of the hosted fuzz of seed 20270213777 (fuzz.md, H22, H23, H26 to H29, C62, O25, O48)."""

    def test_weights_that_doubles_no_longer_tell_apart(self):
        arcs = [(0, 1, 3.0), (0, 2, 6.0), (2, 1, 1e16)]
        tool = [0.9937678048936227, 3.443737680000146e-89, 0.08062612500877224]
        # the last by hand: T = 10^16 + 9, p = 10^16 (10^16 + 3) / T^2, and P(X >= 10^16) of at most 10 terms
        total, p = 10 ** 16 + 9, Fraction(10 ** 16 * (10 ** 16 + 3), (10 ** 16 + 9) ** 2)
        mean = float(total * (1 - p))                                          # of the 9 or fewer that miss: Poisson to 1e-14
        self.assertAlmostEqual(sum(math.exp(-mean) * mean ** j / math.factorial(j) for j in range(10)), 0.06985366069940979, 12)
        right = [0.9937678048936227, 3.44373767999996e-89, 0.06985366069940979]
        self.both("weights_above_2_53", 3, arcs, tool, right, [right, [*tool[:2], 0.0806262], [0.9937, *tool[1:]]],
                  [tool, [*right[:2], 0.0698537]], directed=True)
        self.assertFalse(holds("weights_above_2_53", 3, [(0, 1, 3.0), (0, 2, 6.0), (2, 1, 1e15)], tool, right, True))
        self.assertFalse(holds("weights_above_2_53", 3, arcs, tool, right))                      # its undirected form is another
        for i in range(3):                                                                       # no number is no answer of either side
            for t, o in ((tool, [*right[:i], math.nan, *right[i + 1:]]), ([*tool[:i], math.nan, *tool[i + 1:]], right)):
                self.assertFalse(holds("weights_above_2_53", 3, arcs, t, o, True))

    def test_reciprocals_added_into_one_double(self):
        """A star of 401 nodes with ties of length 0.7, so nearly every term is 1 / 1.4 and most roundings go one way."""
        n, leg = 401, 0.7
        star = [(0, i, leg) for i in range(1, n)]
        one, terms = 0.0, []
        for ds in ([1 + leg] * (n - 1), *[[1 + leg] + [1 + leg + leg] * (n - 2)] * (n - 1)):
            for d in ds:                                                       # igraph keeps 1 + d
                one += 1 / (d - 1)
        for d in [leg] * (2 * n - 2) + [leg + leg] * ((n - 1) * (n - 2)):
            terms.append(1 / d)
        right, tool = math.fsum(terms) / (n * (n - 1)), one / (n * (n - 1))
        self.assertGreater(abs(tool - right), 4e-13 * right)
        self.both("reciprocals_in_one_sum", n, star, [tool], [right], [[right], [tool * (1 + 1e-12)]], [[tool], [right * (1 + 1e-11)]])

    def test_one_sum_on_a_digraph_and_of_the_lengths(self):
        """The star with an arc each way: the same terms. And the lengths themselves, of weights 1 / 0.7, over the pairs that a path joins."""
        n, leg = 401, 1 / (1 / 0.7)
        star = [(a, b, 0.7) for i in range(1, n) for a, b in ((0, i), (i, 0))]
        one = math.fsum([0.0])
        for ds in ([1 + 0.7] * (n - 1), *[[1 + 0.7] + [1 + 0.7 + 0.7] * (n - 2)] * (n - 1)):
            for d in ds:
                one += 1 / (d - 1)
        right, tool = ((2 * n - 2) / 0.7 + (n - 1) * (n - 2) / 1.4) / (n * (n - 1)), one / (n * (n - 1))
        self.both("reciprocals_in_one_sum", n, star, [tool], [right], [[right], [tool * (1 + 1e-12)]], [[tool], [right * (1 + 1e-11)]], directed=True)
        self.assertFalse(holds("reciprocals_in_one_sum", n, star[2:], [tool], [right], True))
        light, one = [(a, b, 1 / 0.7) for a, b, _w in star], 0.0
        for ds in ([leg] * (n - 1), *[[leg] + [leg + leg] * (n - 2)] * (n - 1)):
            for d in ds:
                one += d
        right, tool = ((2 * n - 2) * leg + (n - 1) * (n - 2) * 2 * leg) / (n * (n - 1)), one / (n * (n - 1))
        self.assertGreater(abs(tool - right), 4e-13 * right)
        for edges, directed in (light, True), (light[::2], False):
            self.both("lengths_in_one_sum", n, edges, [tool], [right], [[right], [tool * (1 + 1e-12)], [tool / 2]], [[tool], [right * (1 + 1e-11)]], directed)
        few = light[:20]                                # on 11 nodes nothing adds up
        self.assertFalse(holds("lengths_in_one_sum", 11, few, [tool], [right], True))

    def test_a_search_that_ends_at_a_lesser_maximum(self):
        teeth = json.loads((ROOT / "fuzz/known/teeth.json").read_text())
        edges = [(int(a), int(b), float(w)) for a, b, w in (e.split(",") for e in teeth["graphs"]["44ff2729f29a"]["edges"][1:])]
        tool, right = 0.18157482450483425, 0.18171353755684194
        self.both("stopped_at_a_lesser_maximum", 54, edges, [tool], [right], [[tool - 1e-6], [tool * 0.99], [right], [0.0], [0.17]],
                  [[tool], [right + 1e-6], [0.19], [1.0]], directed=True)
        self.assertFalse(holds("stopped_at_a_lesser_maximum", 54, edges[:-60], [tool], [right], True))

    def test_a_lesser_maximum_on_more_than_60_nodes(self):
        """A random digraph of 64 nodes. Of 150 searches by another program (L-BFGS-B of scipy) from starts of its own 3 end at the greater value, 97 at the
        lesser one, and none above. Beyond 130 nodes the cause does not speak."""
        r, n = random.Random(8), 64
        arcs = [(a, b, 1.0) for a in range(n) for b in range(n) if a != b and r.random() < .045]
        self.assertEqual(len(arcs), 185)
        less, right = 0.17014555364, 0.173361859226
        self.both("stopped_at_a_lesser_maximum", n, arcs, [less], [right], [[less - 1e-6], [less * 0.99], [right], [0.0]],
                  [[less], [right + 1e-6], [right * 1.01], [1.0]], directed=True)
        self.assertFalse(holds("stopped_at_a_lesser_maximum", 131, arcs, [less], [right], True))

    def test_the_vector_of_a_number_that_is_nearly_an_eigenvalue(self):
        """The path 0 -> 1 -> ... -> 114 with loops at 27 and 50: the eigenvalues are 0 and, twice, 1, whose one vector is 0 before node 50 and 1 from
        there on. For any z but those y_k = y_(k - 1) / z, over z - 1 at a loop, fails at node 0 alone, where 0 = z y_0: by 1e-16 of the length of y for z = 0.72 + 0.14 i."""
        import numpy as np
        n, loops, z = 115, (27, 50), 0.72 + 0.14j
        arcs = [(k, k + 1, 1.0) for k in range(n - 1)] + [(k, k, 1.0) for k in loops]

        def vector(z, turn=0.4):
            y = [1 + 0j]
            for k in range(1, n):
                y.append(y[-1] / (z - (k in loops)))
            x = np.maximum((np.array(y) / abs(y[-1]) * complex(math.cos(turn), math.sin(turn))).real, 0)
            return (x / x.max()).tolist()
        x, right, near = vector(z), [float(k >= 50) for k in range(n)], "vector_of_a_near_eigenvalue"
        for turn in (0.4, 2.0, 5.0):
            self.assertTrue(holds(near, n, arcs, vector(z, turn), right, True), turn)
        at = [k for k in range(n) if x[k] == 0]
        off = [[v + e * (k == i) for k, v in enumerate(x)] for e in (1e-6, 1e-3) for i in (0, 40, at[-1], next(k for k in range(100, n) if 0 < x[k] < 0.9))]
        for bad in (*off, right, [0.0] * n, [1.0] * n, [v / 2 for v in x], vector(1.2 + 0.4j), vector(0.7 + 0j), [math.nan] * n):
            # a planted error at one node; the right vector; none; another size; a number further off that rounding does not hide; a real one
            self.assertFalse(holds(near, n, arcs, bad, right, True))
        self.assertFalse(holds(near, n, arcs, x, right, False))
        other = "other_is_leading_vector"
        self.assertTrue(holds(other, n, arcs, x, right, True))
        for bad in (x, [v + 1e-6 * (k == 60) for k, v in enumerate(right)], [v + 1e-6 * (k == 3) for k, v in enumerate(right)], [0.0] * n):
            self.assertFalse(holds(other, n, arcs, x, bad, True))

    def test_the_positive_part_of_another_eigenvector(self):
        """A ring of nine nodes with the arcs 0 -> 3 and 4 -> 4 and 1 -> 2 twice: the leading eigenvalue is real and alone, and the others come in
        complex pairs. The real part of the vector of one of them, at any turn, with its values below 0 set to 0, is the tool's answer; the same
        with one element moved, at another scale, or the vector of no eigenvalue is not."""
        import cmath
        import numpy as np
        n = 9
        arcs = [(k, (k + 1) % n, 1.0) for k in range(n)] + [(0, 3, 1.0), (4, 4, 1.0), (1, 2, 1.0)]
        b = np.zeros((n, n))
        for u, v, _w in arcs:
            b[v, u] += 1
        values, vectors = np.linalg.eig(b)
        lead = int(values.real.argmax())
        self.assertLess(abs(values[lead].imag), 1e-12)
        right = (vectors[:, lead].real / vectors[:, lead].real.max()).tolist()
        k = max((i for i in range(n) if values[i].imag > 0.1), key=lambda i: abs(values[i]))
        name, other = "missed_leading_vector", "other_is_leading_vector"

        def part(turn, y=vectors[:, k]):
            x = np.maximum((y * cmath.exp(1j * turn)).real, 0)
            return (x / x.max()).tolist()
        for turn in (0.3, 1.7, 4.0):
            x = part(turn)
            self.assertGreaterEqual(sum(v > 0 for v in x), 3)
            self.assertIn(0.0, x)                                     # something was cut: the rule of the uncut part does not hold it
            self.assertTrue(holds(name, n, arcs, x, right, True), turn)
            self.assertTrue(holds(other, n, arcs, x, right, True))
            self.assertFalse(holds(other, n, arcs, x, x, True))
            at, up = x.index(0.0), next(i for i, v in enumerate(x) if 0 < v < 0.9)
            for bad in ([v + 1e-6 * (i == at) for i, v in enumerate(x)], [v + 1e-6 * (i == up) for i, v in enumerate(x)],
                        [v + 0.25 * (i == up) for i, v in enumerate(x)], x[::-1], right, [1.0] * n, [float(v > 0) for v in x],
                        part(turn, vectors[:, k] + 1e-3 * vectors[:, lead]), [math.nan] * n):
                self.assertFalse(holds(name, n, arcs, bad, right, True), (turn, bad))
            self.assertFalse(holds(name, n, arcs, x, right, False))
        # two elements above 0 are as many as the numbers fitted: nothing is left to hold them to
        two = [1.0, 0.5] + [0.0] * (n - 2)
        self.assertFalse(holds(name, n, arcs, two, right, True))

    def test_near_vectors_where_only_ties_of_weight_0_close_the_cycle(self):
        """A ring of nine nodes, the tie 2 -> 3 of weight 0 and three below 0: every eigenvalue is 0. python-igraph 1.0.0 gives the first vector with the
        eigenvalue 0.00048 after random.seed(1) and the second with 0.00071 after random.seed(3): each belongs to a matrix within rounding of the ring's.
        A vector of the eigenvalue 0 itself (1 at node 2) does too, and so does one with another small number at node 0 or 1, as another start gives; one with an
        element moved by 1e-9 behind a tie of weight 0, by a thousandth at node 0 or 1, at another scale, or of the ring without its weights does not."""
        n, name = 9, "near_vectors_without_a_cycle_of_weight"
        arcs = [(k, (k + 1) % n, w) for k, w in enumerate((-1.0, 2.0, 0.0, 3.0, -2.0, 0.0, 1.0, -3.0, 2.0))]
        one = [-5.445512386995744e-08, 0.00024010404254387773, 1.0, 0.0, -2.4980018774114458e-14, 3.228628568747312e-11, 0.0,
               -8.354428501120503e-15, 1.614319835488939e-11]
        two = [-1.2030809959646865e-07, 0.00035692311863369487, 1.0, 0.0, -1.225131185711112e-13, 1.0611456834134592e-10, 0.0,
               -4.081457654255075e-14, 5.30573951929825e-11]
        exact = [0.0, 0.0, 1.0, 0.0, 0.0, 0.5, 0.0, 0.0, 0.0]
        faults = [[v + e * (i == k) for i, v in enumerate(one)] for k, e in ((3, 1e-9), (4, 1e-9), (6, 1e-9), (7, 1e-9), (8, 1e-9), (0, 1e-3), (1, 1e-3))] + [
            [v / 2 for v in one], [-v for v in one], one[::-1], [0.0] * n, [1.0] * n, [float(i == 3) for i in range(n)], [math.nan] * n, one[:-1]]
        self.both(name, n, arcs, one, two, faults, faults, directed=True)
        self.assertTrue(holds(name, n, arcs, one, exact, True))
        self.assertTrue(holds(name, n, arcs, [v + 1e-9 * (i == 1) for i, v in enumerate(one)], two, True))
        self.assertFalse(holds(name, n, arcs, one, two, False))
        self.assertFalse(holds(name, n, [(u, v, w or 1e-3) for u, v, w in arcs], one, two, True))       # the cycle has a weight: an eigenvalue that is not 0
        self.assertFalse(holds(name, n, [e for e in arcs if e[2]], one, two, True))                    # no cycle at all: other keys speak there

    def test_near_vectors_with_0_for_what_is_below_0(self):
        """A ring of 24 nodes, one tie of weight 0 and 23 of weight 2: x_k = Re(z^k) / 2^k along the ties before the largest element, z = 0.15 + 0.035i.
        The real part is below 0 from the seventh on, where the angle of z passes a right angle, and R igraph writes 0 there."""
        n, name, z = 24, "near_vectors_without_a_cycle_of_weight", complex(0.15, 0.035)
        arcs = [(k, (k + 1) % n, 0.0 if k == n - 1 else 2.0) for k in range(n)]
        x = [(z ** (n - 1 - k)).real / 2 ** (n - 1 - k) for k in range(n)]
        self.assertEqual([k for k in range(n) if x[k] < 0][-1], n - 8)
        cut, one = [max(v, 0.0) for v in x], [0.0] * (n - 1) + [1.0]
        self.assertTrue(holds(name, n, arcs, cut, one, True))
        self.assertTrue(holds(name, n, arcs, [v / math.sqrt(sum(a * a for a in x)) for v in x], one, True))                 # at length 1
        for k in range(n - 7, n - 1):
            self.assertFalse(holds(name, n, arcs, [v * (1 + 1e-2 * (i == k)) for i, v in enumerate(cut)], one, True), k)
            self.assertFalse(holds(name, n, arcs, [v * (i != k) for i, v in enumerate(cut)], one, True), k)
        self.assertFalse(holds(name, n, arcs, [v + 1e-6 * (i == 3) for i, v in enumerate(cut)], one, True))

    def test_the_eigenvalue_zero_of_a_digraph_without_a_cycle(self):
        """0 -> 1 -> 2 with weights -1 and 1, and 1 -> 3 with -2: x = (0, 1, 0, 0) leaves B x = (0, 0, 1, -2), the eigenvector, and B B x = 0."""
        arcs, gephi = [(0, 1, -1.0), (1, 2, 1.0), (1, 3, -2.0)], None
        x, z = [1.0] * 4, [0.0] * 4
        for _ in range(10 ** 6):
            z = [z[0], z[1] + x[0], z[2] + x[1], z[3] + x[1]]
            x = [y / max(z) for y in z]
        gephi = x
        self.assertFalse(holds("other_is_vector_of_0_weighted", 4, arcs, gephi, [y + 1e-5 * (i == 1) for i, y in enumerate(gephi)], True))
        other = "other_is_vector_of_0_weighted"
        self.assertTrue(holds(other, 4, arcs, gephi, gephi, True))
        for bad in ([0.0, 0.0, -0.5, 1.0], [0.0, 0.0, 0.5, -1.0], [0.0, 0.0, 0.0, 1.0], [0.0, 1.0, 0.0, 0.0], [0.0] * 4, [math.nan] * 4):
            self.assertFalse(holds(other, 4, arcs, gephi, bad, True), bad)                     # the first three: some of many vectors of 0
        # with the way 0 -> 1 -> 2 -> 3 besides 0 -> 3 the one vector is 1 at node 3
        one = [(0, 1, -1.0), (1, 2, 1.0), (2, 3, -2.0), (0, 3, 1.0)]
        for right in ([0.0, 0.0, 0.0, 1.0], [0.0, 0.0, 0.0, -1.0]):
            self.assertTrue(holds(other, 4, one, gephi, right, True), right)
        for bad in ([0.0, 0.0, 1.0, 0.0], [0.0, 0.0, 1e-6, 1.0], [0.0, 0.0, 0.0, 0.5], [0.0] * 4, [math.nan] * 4):
            self.assertFalse(holds(other, 4, one, gephi, bad, True), bad)
        rule = "second_vector_without_a_cycle_weighted"
        self.assertTrue(holds(rule, 4, arcs, [0.0, 1.0, 0.0, 0.0], gephi, True))
        for bad in ([0.0, 0.0, -0.5, 1.0], [1.0, 0.0, 0.0, 0.0], [0.0] * 4, [0.0, 2.0, 0.0, 0.0], [0.01, 1.0, 0.0, 0.0], [0.0, 1.0, 0.0, 0.01]):
            # an eigenvector; B B x is not 0; none; another size twice; not at right angles
            self.assertFalse(holds(rule, 4, arcs, bad, gephi, True), bad)
        self.assertFalse(holds(rule, 4, [(a, b, abs(w)) for a, b, w in arcs], [0.0, 1.0, 0.0, 0.0], gephi, True))
        self.assertFalse(holds(rule, 4, [*arcs, (2, 1, 1.0)], [0.0, 1.0, 0.0, 0.0], gephi, True))       # with a cycle

    def test_the_routes_that_doubles_part(self):
        """Two ways from 0 to 2: 1/10 + 1/5 by node 1 and 1/4 + 1/20 by node 3, equal in fractions and not in doubles, so the tool has one route
        where there are two."""
        self.assertNotEqual(1 / 10 + 1 / 5, 1 / 4 + 1 / 20)
        ties = [(0, 1, 10.0), (1, 2, 5.0), (0, 3, 4.0), (3, 2, 20.0)]
        c = causes.Case(4, ties, False, [], [])
        tool = causes._infinite_lengths(c, False, 0, False, 0, lambda w: 1 / w)
        right = causes._infinite_lengths(c, False, 0, False, 0, lambda w: 1 / Fraction(w))
        self.assertNotEqual([float(x) for x in right], tool)
        self.assertTrue(holds("strength_routes_in_doubles", 4, ties, tool, right))
        self.assertFalse(holds("strength_routes_in_doubles", 4, ties, right, tool))
        self.assertFalse(holds("strength_routes_in_doubles", 4, ties, [x + (i == 0) for i, x in enumerate(tool)], right))

    def test_a_search_that_misses_the_limit(self):
        ties = [(1, 2), (0, 11), (5, 7), (6, 9), (9, 11), (5, 8), (6, 7), (4, 9), (6, 10), (1, 10)]
        edges = [(*e, 1.0) for e in ties]
        limit, less = math.sqrt(3 * 56 / (10 * 63)), math.sqrt(0.175)                   # 10 ties among 66 pairs, 3 of them at one node
        self.both("missed_one_dominating_node", 12, edges, [less], [limit], [[less + 1e-4], [less * (1 + 1e-6)], [limit], [0.0]], [[less], [limit + 1e-6]])

    def test_ends_that_tie_exactly_and_not_in_doubles(self):
        path = [(0, 1, 5.8), (1, 2, 7.8), (2, 3, 4.8), (3, 4, 6.7)]
        self.assertLess(5.8 + 7.8 + 4.8 + 6.7, 6.7 + 4.8 + 7.8 + 5.8)
        self.both("farthest_in_doubles", 5, path, [4], [0, 4], [[0], [0, 4], [3], []], [[4], [], [0, 3, 4]])
        self.both("farthest_in_doubles_beside_none", 6, path, [4], [], [[0], [0, 4]], [[0, 4], [4]])
        self.both("farthest_in_doubles_beside_none", 5, path, [4], [0, 4], [[0]], [[]])

    def test_no_leading_vector_beside_a_complex_pair(self):
        import numpy as np
        arcs = [(0, 1, 1.0), (1, 2, 1.0), (2, 0, -1.0), (0, 0, 2.0), (1, 1, 2.0), (2, 2, 1.5)]
        a = np.zeros((3, 3))
        for u, v, w in arcs:
            a[u, v] += w
        values, vectors = np.linalg.eig(a.T)
        k = max(range(3), key=lambda i: (values[i].real, values[i].imag))
        self.assertGreater(abs(values[k].imag), 0.1)

        def turned(by):
            x = (vectors[:, k] * complex(math.cos(by), math.sin(by))).real
            return list(x / (x.max() if x.max() > -x.min() else x.min()))
        off = turned(0.3)
        off[1] += 1e-6
        real = vectors[:, next(i for i in range(3) if abs(values[i].imag) < 1e-9)].real
        self.both("plane_of_a_complex_pair", 3, arcs, turned(0.3), turned(1.1), [off, list(real / abs(real).max()), [-x for x in turned(0.3)]], [off], directed=True)
        self.assertFalse(holds("plane_of_a_complex_pair", 3, [(u, v, abs(w)) for u, v, w in arcs], turned(0.3), turned(1.1), True))

    def test_nodes_in_no_tie_can_be_exchanged(self):
        arcs = ((0, 0), (0, 1), (1, 2))
        self.assertEqual(causes._reversals(11, arcs, False), 5000)             # 8 nodes in no tie: 8! ways
        self.assertEqual(causes._reversals(9, arcs, False), 720)               # 6 of them: counted, 6!
        self.assertEqual(causes._reversals(9, arcs, True), 36)                 # 3 of either label
        self.assertEqual(causes._reversals(10, arcs, True), 0)                 # an even n: the reversal exchanges the labels
        edges = [(*a, 1.0) for a in arcs]
        self.both("fewer_mappings", 11, edges, [(0.0, 0.0)], [(5000.0, 1.0)], [[(5000.0, 1.0)]], [[(4999.0, 1.0)], [(0.0, 0.0)]], directed=True)

    def test_nine_nodes_have_every_partition_tried(self):
        """A ring with one tie heavier by 1e-8: three paths of three nodes, cut beside that tie or through it."""
        w = [1 + 1e-8, *[1.0] * 8]
        ring = [(i, (i + 1) % 9, w[i]) for i in range(9)]
        exact = [Fraction(x) for x in w]
        total = sum(exact)

        def score(first):                                                      # ties first, first + 3 and first + 6 are cut
            groups = [[(first + 1 + 3 * g + k) % 9 for k in range(3)] for g in range(3)]
            within = sum(x for i, x in enumerate(exact) if (i - first) % 3)
            return float(within / total - sum((sum(exact[v] + exact[v - 1] for v in g) / (2 * total)) ** 2 for g in groups))
        best, near = score(1), score(0)
        self.assertTrue(1e-10 < best - near < 1e-7)
        self.both("near_best_partition", 9, ring, [near], [best], [[best], [near - 1e-9]], [[best + 1e-9]])

    def test_an_iterate_of_unit_ties(self):
        """The iterate of a step whose length still changes by 1e-9 to its rounding; every length and each step from the matrix."""
        import numpy as np
        n = 730
        a = np.zeros((n, n))
        a[0, 1:] = a[1:, 0] = 1
        a[0, 0] = a[5, 5] = 1
        edges = [(0, i, 9.0 * i) for i in range(1, n)] + [(0, 0, 2.0), (5, 5, 7.0)]
        x, last, steps = np.ones(n), 0.0, 0
        while True:
            x = a @ x
            length = float(np.linalg.norm(x))
            x, steps = x / length, steps + 1
            if abs(length - last) < 1e-9:
                break
            last = length
        name = "iterate_at_a_rounded_stop_unweighted"
        early = np.ones(n)
        for _ in range(steps // 2):
            early = a @ early
            early /= np.linalg.norm(early)
        self.both(name, n, edges, list(x / x.max()), [0.0] * n, [list(early / early.max()), list(x / x.max() + 1e-8)], [])

    def test_the_centralization_of_an_iteration(self):
        cycle = [(i, (i + 1) % 9, 1.0) for i in range(9)]
        bound = causes.derived("centralization_of_an_iteration", 9, cycle, True)
        self.assertIsInstance(bound, float)
        self.assertTrue(1e-15 < bound < 1e-11, bound)
        self.assertEqual(causes.derived("centralization_of_an_iteration", 3, [], True), 0.0)

    def test_causes_that_work_out_both_sides(self):
        for name in ("equal_votes", "votes_of_rounding", "weights_above_2_53", "reciprocals_in_one_sum", "missed_one_dominating_node",
                     "farthest_in_doubles", "farthest_in_doubles_beside_none", "other_is_perron",
                     "plane_of_another_pair", "other_is_vector_of_0_weighted"):
            self.assertTrue(causes.computes_other([name]), name)
        for name in ("iterate_at_a_rounded_stop_unweighted", "plane_of_a_complex_pair", "communicability_leaks", *causes.ROWS):
            self.assertFalse(causes.computes_other([name]), name)
        self.assertEqual(causes.ROWS, {"one_iteration_beside_stable", "one_iteration_short_of_stable", "one_iteration_of_leiden_modularity",
                                       "one_iteration_among_stable", "stable_divisions", "stable_divisions_cpm", "means_of_stable_divisions_cpm"})
        self.assertFalse(causes.BOTH & causes.DEFINED or (causes.BOTH | causes.DEFINED) & causes.PART)
        self.assertLessEqual(causes.BOTH | causes.DEFINED | causes.PART, set(causes.CAUSES))

    def test_a_vector_that_is_one_of_many_does_not_stand_in_for_a_third_side(self):
        """0->1, 0->2 (-2), 1->3: every vector of the plane of nodes 2 and 3 solves B y = 0, so the rule takes none of them for the one, and a
        rule that looks at the other side in part leaves the pair to a third."""
        arcs = [(0, 1, 1.0), (0, 2, -2.0), (1, 3, 1.0)]
        tool, sides = [0.0, 1.0, 0.0, 0.0], ([0, 0, 0, 1], [0, 0, 1, 0], [0, 0, -1, 0.25])
        names = ["second_vector_without_a_cycle_weighted", "other_is_vector_of_0_weighted"]
        for other in sides:
            self.assertTrue(holds(names[0], 4, arcs, tool, other, True))
            self.assertFalse(holds(names[1], 4, arcs, tool, other, True))
        with_a_cycle = [(1, 2, 1.0), (2, 1, 1.0), (1, 0, -1.0), (2, 0, 1.0)]                         # 0 is not the leading eigenvalue
        self.assertFalse(holds(names[1], 3, with_a_cycle, [0, 1, 0], [1, 0, 0], True))
        key = {"tool": "pyigraph", "cause": "communicability_leaks"}
        t, o = "pyigraph", "graphtool"
        self.assertEqual(triage.blame(key, o, {(o, t): ("differs", "")}, [t, o]), "open")
        third = {(o, t): ("differs", ""), ("gephi", t): ("agree", ""), ("gephi", o): ("differs", "")}
        self.assertEqual(triage.blame(key, o, third, [t, o, "gephi"]), "contradicted")
        self.assertEqual(triage.blame({**key, "cause": "other_is_pagerank"}, o, third, [t, o, "gephi"]), "borne out")
        self.assertEqual(triage.blame(key, o, {(o, t): ("differs", ""), ("gephi", t): ("differs", ""), ("gephi", o): ("agree", "")},
                                      [t, o, "gephi"]), "borne out")

    def test_a_sample_is_held_to_the_scale_of_its_own_side(self):
        """The sampled betweenness on 0-1, 1-3, 0-2 and 2-3, two routes of which igraph takes for one length, and on 9 nodes, where the
        scale of NetworkX is another: a value on the scale of the other reading does not pass for the sum."""
        n = 9
        ties = [(0, 1, 5e-6), (1, 3, 5e-6), (0, 2, 5e-6), (2, 3, 5.0001e-6), *((3, v, 1.0) for v in range(4, n))]
        drawn, pairs = random.Random(3).sample(range(n), 7), (n - 1) * (n - 2)
        one = causes.Case(n, ties, False, [], [])

        def sums(near):
            return [2 / pairs * x for x in causes._infinite_lengths(one, False, near, False, 0, lambda w: w, tuple(drawn))]
        plain, off = sums(0), sums(1e-10)
        mean = lambda x: [v * n / 7 for v in x]                                                     # noqa: E731
        reading = [v * (n - 1) / (6 if i in drawn else 7) for i, v in enumerate(plain)]
        self.assertNotEqual(plain, off)
        for name, right, wrong in (("lengths_tied_sampled", mean(plain), reading), ("lengths_tied_sampled_as_networkx", reading, mean(plain))):
            self.assertTrue(holds(name, n, ties, mean(off), right))
            self.assertFalse(holds(name, n, ties, mean(off), wrong))


class SeedOfThe28th(Held):
    """The causes of the hosted fuzz of seed 20270214888 (fuzz.md, C21, C34, H25, O15, O60)."""

    def test_two_leftovers_of_a_loop_below_zero(self):
        inf = math.inf
        arcs = [(0, 1, 3.0), (2, 2, -2.0)]
        boost, rust = [0, 3, inf, inf, 0, inf, inf, inf, -4], [0, 3, inf, inf, 0, inf, inf, inf, 0]
        self.assertEqual(causes.derived("loops_in_one_pass", 3, [(u, v, w) for u, v, w in arcs], True), 4.0)
        self.both("negative_cycle", 3, arcs, boost, rust, [[*boost[:-1], -2], [0, 2, *boost[2:]]], [[*rust[:-1], -1], [0, 2, *rust[2:]]], directed=True)
        self.assertFalse(holds("negative_cycle", 3, [(0, 1, 3.0), (2, 2, 2.0)], boost, rust, True))         # no such loop

    def test_a_walk_that_reads_no_weights(self):
        arcs, due = [(0, 1, -3.0), (2, 0, 2.0)], [1 / 1.8, 0.8 / 1.8, 0.0]
        self.both("other_is_restarted_walk", 3, arcs, [0], due, [], [[due[0], due[1] - 1e-9, 1e-9]], directed=True)
        self.assertFalse(holds("other_is_restarted_walk_weighted", 3, arcs, [0], due, True))

    def test_zero_on_three_nodes_with_a_loop(self):
        arcs = [(0, 1, 2.5), (2, 1, 3.0), (1, 0, 2.5), (1, 2, 1.0), (2, 2, 1.5)]            # 3.407, -2.867, 0.960
        name, right = "missed_leading_vector_weighted", [0.7337277968605352, 1.0, 0.5243128788013066]
        self.both(name, 3, arcs, [0] * 3, right, [right, [0, 0, 1e-3]], [], directed=True)
        self.assertTrue(holds("other_is_leading_vector_weighted", 3, arcs, [0] * 3, right, True))
        self.assertFalse(holds("other_is_leading_vector_weighted", 3, arcs, [0] * 3, [0.73, *right[1:]], True))
        self.assertFalse(holds(name, 4, [*arcs, (0, 3, 0.1), (3, 0, 0.1)], [0] * 4, [0] * 4, True))     # four nodes
        self.assertFalse(holds(name, 3, [*arcs[:4], (2, 2, 40.0)], [0] * 3, right, True))               # the second far smaller
        self.assertFalse(holds("missed_leading_vector", 3, arcs, [0] * 3, right, True))                 # seen with weights only

    def test_the_means_of_stable_divisions(self):
        """Thirty nodes, each tied to two of three others: 0.1975 to 0.2708."""
        from fuzz import leiden_runs
        n, edges = 33, [(h, 3 + i, 1.0) for i in range(30) for h in ((0, 1), (0, 2), (1, 2))[i % 3]]
        case = causes.Case(n, edges, False, [], [])
        low, high = leiden_runs.stable_span(n, causes._plain_edges(case), ("cpm", 0.1))
        self.assertLess(low, high)
        unit = 1 / (400 * len(edges))
        self.assertGreater(high - low, 4 * unit)
        t, o = low + unit, high - unit
        self.both("means_of_stable_divisions_cpm", n, edges, [t], [o], [[low - unit], [high + unit], [t + unit / 3], [o]],
                  [[low - unit], [high + unit], [o - unit / 3], [t]])

    def test_the_search_for_stable_divisions_finds_no_other(self):
        from fuzz import leiden_runs
        n, edges = 33, tuple((h, 3 + i, 1) for i in range(30) for h in ((0, 1), (0, 2), (1, 2))[i % 3])
        got = leiden_runs.stable_span(n, edges, ("cpm", 0.1))
        rows = {(round(q, 10), k) for q in got for k in range(1, n + 1)}
        left = leiden_runs.unseen(n, edges, ("cpm", 0.1), frozenset(rows))
        self.assertEqual({q for q, _k in rows - left}, {round(q, 10) for q in got})
        planted = (round(got[0] + 1 / (400 * len(edges)), 10), 3)                    # no division has that quality
        self.assertIn(planted, leiden_runs.unseen(n, edges, ("cpm", 0.1), frozenset({*(rows - left), planted})))

    def test_the_search_answers_from_its_own_rows_alone(self):
        """A search for other rows of the same network leaves nothing behind: the next one looks for each of its rows again, found or
        not before. The identical call alone is answered from the cache."""
        from fuzz import leiden_runs
        n, edges, cpm = 33, tuple((h, 3 + i, 1) for i in range(30) for h in ((0, 1), (0, 2), (1, 2))[i % 3]), ("cpm", 0.1)
        got = leiden_runs.stable_span(n, edges, cpm)
        every = frozenset((round(got[1], 10), k) for k in range(1, n + 1))
        planted = (round(got[0] + 1 / (400 * len(edges)), 10), 3)
        leiden_runs._unseen.cache_clear()
        true = every - leiden_runs.unseen(n, edges, cpm, every)
        self.assertTrue(true)
        self.assertEqual(leiden_runs.unseen(n, edges, cpm, frozenset({*true, planted})), {planted})
        again = unittest.mock.patch.object(leiden_runs, "_leiden", side_effect=InterruptedError)
        with again:
            self.assertEqual(leiden_runs.unseen(n, edges, cpm, frozenset({planted, *true})), {planted})
            for rows in (true, frozenset({planted}), frozenset({planted, *every})):
                with self.assertRaises(InterruptedError):
                    leiden_runs.unseen(n, edges, cpm, rows)
        self.assertIsNotNone(leiden_runs._unseen.cache_info().maxsize)

    def test_the_search_finds_the_rows_of_the_whole_method(self):
        """Two samples of the method itself, by other seeds than the search has, on a network of a few hubs: none of their rows is missed,
        whichever is asked for first."""
        import random
        from fuzz import leiden_runs
        rng, n = random.Random(3), 40
        edges = tuple((u, v, 1) for u, v in sorted({(rng.randrange(4), rng.randrange(4, n)) for _ in range(130)}))
        cpm, nbrs = ("cpm", 0.1), [{} for _ in range(n)]
        for u, v, _w in edges:
            nbrs[u][v] = nbrs[v][u] = 1

        def sample(seeds):
            labs = [leiden_runs._leiden(n, nbrs, [1] * n, 0.1, random.Random(s)) for s in seeds]
            return frozenset((round(leiden_runs.quality(n, edges, lab, cpm), 10), len(set(lab))) for lab in labs)
        a, b = sample(range(1000, 1200)), sample(range(2000, 2200))
        self.assertGreater(len(a ^ b), 1)
        for order in ((a, b), (b, a)):
            leiden_runs._unseen.cache_clear()
            self.assertEqual([leiden_runs.unseen(n, edges, cpm, rows) for rows in order], [frozenset()] * 2)

    def test_the_search_answers_from_the_network_whatever_the_order_of_its_edges(self):
        """Of 1,956 rows between the lowest and the highest quality a short search comes upon about 90; were its draws led by the order
        of the edges, 72 rows would be found in one order and not in the other."""
        import random
        from fuzz import leiden_runs
        rng, n, cpm = random.Random(5), 60, ("cpm", 0.1)
        for _ in range(120):
            rng.randrange(4), rng.randrange(4, 40)
        edges = [(u, v, 1) for u, v in sorted({(rng.randrange(8), rng.randrange(8, n)) for _ in range(180)})]
        other = [(v, u, w) for u, v, w in edges]
        random.Random(1).shuffle(other)
        low, high = leiden_runs.stable_span(n, tuple(edges), cpm)
        self.assertEqual(leiden_runs.stable_span(n, tuple(other), cpm), (low, high))
        unit = 1 / (10 * len(edges))
        rows = frozenset((round(low + i * unit, 10), k) for k in range(2, 14) for i in range(int((high - low) / unit) + 1))
        found = [leiden_runs.unseen(n, tuple(e), cpm, rows, 50_000) for e in (edges, other)]
        self.assertTrue(0 < len(found[0]) < len(rows) - 50)
        self.assertEqual(*found)
        self.assertNotEqual(*(leiden_runs._unseen(n, tuple(e), cpm, rows, 50_000) for e in (edges, other)))

    def test_a_sample_of_one_iteration_that_passes_by_its_rows_is_left_open(self):
        """The planted fault: a library that ends after one iteration, on a network where each of its rows is also one that some stable
        division has. The rule of rows lets it pass, so the pair is known only where a third library has the law of each side."""
        from fuzz import leiden_runs
        n, e = 8, tuple((*x, 1) for x in ((2, 0), (1, 2), (3, 2), (4, 2), (7, 4), (6, 7), (5, 3)))
        short, _rows = leiden_runs.networkx_unstable(n, e, ("cpm", 0.1), 200)
        self.assertTrue(short)                                          # divisions that a node's move improves
        wrong = [tuple(map(float, r)) for r in leiden_runs.networkx_rows(n, e, ("cpm", 0.1), 200)]
        right = [max(wrong)] * 188 + [min(wrong)] * 12
        edges = [(u, v, 1.0) for u, v, _w in e]
        self.assertTrue(holds("stable_divisions_cpm", n, edges, wrong, right))      # as if both were right
        key = {"entry": "leiden_seeds_cpm", "tool": "*", "class": "convention", "group": "C34", "cause": "stable_divisions_cpm",
               "against": ["leidenalg", "networkit", "networkx", "pyigraph"]}
        known, fits = {("leiden_seeds_cpm", "*"): [key]}, lambda r: True

        def status(outcomes, *sides):
            sides = ("leidenalg", "networkit", *sides)
            pairs = {(a, b): (outcomes.get((a, b), "differs"), "") for i, a in enumerate(sides) for b in sides[i + 1:]}
            return triage.resolve(known, "leiden_seeds_cpm", "leidenalg", "networkit", pairs, dict.fromkeys(sides, right), frozenset(),
                                  fits, lambda x, y: fits)[0]
        self.assertEqual(status({}), "in part")
        self.assertEqual(status({("networkit", "pyigraph"): "agree"}, "pyigraph"), "in part")                    # leidenalg stands alone
        self.assertEqual(status({("networkit", "pyigraph"): "agree", ("leidenalg", "networkx"): "agree"}, "networkx", "pyigraph"),
                         "in part")                                     # NetworkX ends after one iteration as well
        self.assertEqual(status({("networkit", "pyigraph"): "agree", ("leidenalg", "pyigraph"): "agree"}, "pyigraph"), "known")
        self.assertEqual(triage.by_rows_alone(key, "leidenalg", "networkit", {("networkit", "pyigraph"): ("agree", "")},
                                              ["leidenalg", "networkit", "pyigraph"]), ["leidenalg"])
        for cause in ("stable_cpm_laws", "one_best_quality"):           # rules that do not rest on the rows of stable divisions
            known["leiden_seeds_cpm", "*"] = [{**key, "cause": cause}]
            self.assertEqual(status({}), "known")

    def test_a_blamed_library_beside_rows_needs_a_third(self):
        key = {"entry": "leiden_seeds_cpm", "tool": "networkx", "class": "oracle_bug", "group": "O42", "cause": "one_iteration_beside_stable"}
        rows = {"entry": "leiden_seeds_cpm", "tool": "*", "class": "convention", "group": "C34", "cause": "stable_divisions_cpm",
                "against": ["leidenalg", "networkx", "pyigraph"]}
        known, st = {("leiden_seeds_cpm", "networkx"): [key], ("leiden_seeds_cpm", "*"): [rows]}, dict.fromkeys(("leidenalg", "networkx", "pyigraph"), [1.0])

        def status(third, sides=st):
            out = {("leidenalg", "networkx"): ("differs", ""), ("leidenalg", "pyigraph"): (third, ""), ("networkx", "pyigraph"): ("differs", "")}
            return triage.resolve({**known, ("leiden_seeds_cpm", "*"): []} if sides is st else known, "leiden_seeds_cpm", "leidenalg", "networkx",
                                  out, sides, frozenset(), lambda r: r["tool"] != "*", lambda x, y: lambda r: True)[0]
        self.assertEqual(status("agree"), "known")
        self.assertEqual(status("differs"), "in part")
        self.assertEqual(status("differs", dict(st)), "in part")        # another key of rows does not make the third agree

    def test_each_side_of_a_pair_is_searched_for_by_itself(self):
        """The rows that a search is asked for are those of one sample, whichever sample stands beside it."""
        from fuzz import leiden_runs
        n, edges = 33, [(h, 3 + i, 1.0) for i in range(30) for h in ((0, 1), (0, 2), (1, 2))[i % 3]]
        low, high = leiden_runs.stable_span(n, tuple((u, v, 1) for u, v, _w in edges), ("cpm", 0.1))
        a, b, c = ([(q, k)] * 20 for q, k in ((low, 3.0), (high, 3.0), (high, 4.0)))
        for name, right in (("stable_divisions_cpm", a), ("one_iteration_among_stable", a)):
            asked = []
            with unittest.mock.patch.object(causes, "_cpm_of_connected", return_value=True), \
                    unittest.mock.patch.object(leiden_runs, "unseen", side_effect=lambda n, e, o, rows: asked.append(rows) or frozenset()):
                for other in (b, c):
                    causes.holds(name, n, edges, False, right, other)
            self.assertEqual(set(asked), {frozenset({(round(q, 10), k)}) for (q, k), *_ in (a, b, c)}, name)

    def test_the_divisions_of_one_iteration_are_asked_themselves(self):
        """NetworkX's sample is made here seed by seed: only a row that none of its stable divisions has is searched for. On the tree 12
        of 200 seeds end where a node gains by moving, with the row of the stable division that 24 others end in."""
        from fuzz import leiden_runs
        ring = tuple((i, (i + 1) % 30, 1) for i in range(30))
        tree = tuple((*e, 1) for e in ((2, 0), (1, 2), (3, 2), (4, 2), (7, 4), (6, 7), (5, 3)))
        for n, e, found in ((30, ring, False), (8, tree, True)):
            some, rows = leiden_runs.networkx_unstable(n, e, ("cpm", 0.1), 200)
            self.assertEqual((some, bool(rows)), (True, not found))
            sample = list(leiden_runs.networkx_rows(n, e, ("cpm", 0.1), 200))
            self.assertLess(rows, {(round(q, 10), k) for q, k in sample})
            case = causes.Case(n, [(u, v, 1.0) for u, v, _w in e], False, sample, sample)
            self.assertEqual(causes._come_upon(case, e, ("cpm", 0.1), sample), found)

    def test_walktrap_beyond_the_search(self):
        from runner import again, in_words
        edges, due, square = [(u, v, 1.0) for u, v in TRIANGLES], 5 / 14, 4 * len(TRIANGLES) ** 2
        case = causes.Case(6, tuple(edges), False, [], [])
        least = max(causes._levels_of_every_run(case, False, 4))
        self.assertAlmostEqual(least * square, round(least * square), 9)
        some, groups = least + 1 / square, [0, 0, 0, 1, 1, 1]
        self.assertEqual(again.AGAIN["walktrap_membership"](case, groups), "")
        names = ("queue_not_searched_out_plain", "queue_not_searched_out_two_steps")
        for name in names:
            self.assertFalse(holds(name, 6, edges, [some], [due]), name)             # the search ends, and no run gives it
        kept = in_words.TRIES, in_words.LARGE
        for tries, large in ((0, kept[1]), (kept[0], 5)):                            # given up, or not begun
            in_words.TRIES, in_words.LARGE = tries, large
            try:
                in_words._search.cache_clear()
                for name in names:
                    self.both(name, 6, edges, [some], [due], [[least - 1 / square], [some + 0.3 / square], [0.9], [some, some]], [[due + 0.01]])
                first = causes._walktrap_run(case, False)[0][0][0]
                apart = [2 if v == first else x for v, x in enumerate(groups)]       # the first merge, which every run makes, undone
                self.both("groups_of_another_run", 6, edges, groups, groups, [apart, [0, 1, 0, 0, 1, 1], [0, 0, 0, 0, 0, 0], [0, 0, 0, 1, 1, 0.5], [0, 0, 0, 7, 7, 7]], [apart])
                with unittest.mock.patch.dict(again.AGAIN, {"walktrap_membership": lambda g, v: None}):      # as above 500 nodes
                    self.both("groups_of_another_run", 6, edges, groups, groups, [apart, [0, 1, 0, 0, 1, 1], [0, 0, 0, 0, 0, 0], [0, 0, 0, 1, 1, 0.5], [0, 0, 0, 7, 7, 7]], [apart])
            finally:
                in_words.TRIES, in_words.LARGE = kept
                in_words._search.cache_clear()


class SeedOfThe30th(Held):
    """The hosted fuzz of seed 20261230200 (fuzz.md, O15 and O68)."""

    def test_a_vector_of_another_pair(self):
        """Two rings of three nodes with a weight below 0, the second a third as large again and moved to the left by its loops, and one tie."""
        import numpy as np
        arcs = [(0, 1, 1.0), (1, 2, 1.0), (2, 0, -1.0), *((v, v, 2.0) for v in range(3)),
                (3, 4, 4.0), (4, 5, 4.0), (5, 3, -4.0), *((v, v, -4.0) for v in range(3, 6)), (2, 3, 0.5), (3, 0, 0.25)]
        a = np.zeros((6, 6))
        for u, v, w in arcs:
            a[u, v] += w
        values, vectors = np.linalg.eig(a.T)
        up = [k for k in range(6) if values[k].imag > 0.1]
        first = max(up, key=lambda k: values[k].real)
        other = max((k for k in up if k != first), key=lambda k: abs(values[k]))
        self.assertGreater(abs(values[other]), abs(values[first]))

        def turned(k, by):
            x = (vectors[:, k] * complex(math.cos(by), math.sin(by))).real
            return list(x / (x.max() if x.max() > -x.min() else x.min()))
        right, wrong = turned(first, 0.3), turned(other, 0.4)
        moved = lambda x: [y + 1e-6 * (abs(y) < 1) * (i == 1) for i, y in enumerate(x)]  # noqa: E731
        self.assertNotEqual(moved(right), right)
        self.assertNotEqual(moved(wrong), wrong)
        self.both("plane_of_another_pair", 6, arcs, wrong, right, [right, turned(first, 1.1), moved(wrong), [0.0] * 6, [math.nan] * 6],
                  [wrong, turned(other, 1.0), moved(right), [0.0] * 6, [math.nan] * 6], directed=True)
        self.assertFalse(holds("plane_of_another_pair", 6, [(u, v, abs(w)) for u, v, w in arcs], wrong, right, True))
        self.assertFalse(holds("plane_of_a_complex_pair", 6, arcs, wrong, right, True))

    def test_events_that_grew_old(self):
        """Four nodes: 0 -> 1 and 3 -> 2 by turns, and one event 0 -> 2 near the start alone."""
        sys.path.insert(0, str(ROOT / "harness"))
        from types import SimpleNamespace
        from derived.rem import event_stream
        edges = [(0, 1, 1.0), (0, 2, 1.0), (1, 1, 1.0)] + [((0, 1, 1.0), (1, 2, 1.0))[k % 2] for k in range(3000)]
        s, r, *_ = event_stream(SimpleNamespace(src=[e[0] for e in edges], tgt=[e[1] for e in edges], weights=None))
        self.assertEqual(causes._events(causes.Case(3, edges, True, [], [])), list(zip(s, r)))
        few = [(4, 0, 1.0), (0, 1, 1.0), (1, 2, 1.0), (2, 2, 1.0), (3, 1, 1.0), (4, 1, 1.0), (4, 2, 1.0)] * 3

        def counted(n, events, age):            # from the whole history at every event
            out = []
            for t, (a, b) in enumerate(events):
                past = {e for i, e in enumerate(events[:t]) if age is None or t - 1 - i < age}
                n_ab = [[sum((h, x) in past and (h, y) in past for h in range(n) if h not in (x, y)) for y in range(n)] for x in range(n)]
                cells = [n_ab[x][y] for x in range(n) for y in range(n) if x != y]
                out.append((n_ab[a][b], sum(cells), sum(c * c for c in cells)))
            return out
        events = causes._events(causes.Case(5, few, True, [], []))
        for age in (None, 1, 4, 9):
            self.assertEqual(causes._shared_senders(5, events, age), counted(5, events, age), age)
        # a stream of more than 5,376 events: a wheel of arcs used all along, and one arc at the start alone
        n, many = 4, [((0, 1, 1.0), (3, 2, 1.0))[k % 2] for k in range(3200)]
        named = causes._events(causes.Case(6400, [(2 * k, 2 * k + 1, 1.0) for k in range(3200)], True, [], []))
        many[next(a // 2 for a, b in named if a < b and named.count((a, b)) == 1 and (b, a) not in named)] = (0, 2, 1.0)
        events = causes._events(causes.Case(n, many, True, [], []))
        right, tool = causes._shared_senders(n, events, None), causes._shared_senders(n, events, 5 * 1075 + 1)
        at = next(i for i, (x, y) in enumerate(zip(right, tool)) if x != y)
        self.assertGreater(at, 5376)

        def moved(rows, i, c):
            return [tuple(x + (j == c) for j, x in enumerate(row)) if k == i else row for k, row in enumerate(rows)]
        name = "old_events_forgotten"
        faults = [(i, c) for i in (0, at, len(right) - 1) for c in range(3)]
        self.assertTrue(causes.holds(name, n, many, True, tool, right))
        for bad in [right, tool[:-1], [(math.nan,) * 3] * len(tool), causes._shared_senders(n, events, 5 * 1075), *(moved(tool, *f) for f in faults)]:
            self.assertFalse(causes.holds(name, n, many, True, bad, right))
        for bad in [tool, right[:-1], [(0, 0, 0)] * len(right), *(moved(right, *f) for f in faults)]:
            self.assertFalse(causes.holds(name, n, many, True, tool, bad))
        self.assertFalse(causes.holds(name, n, many[:2000], True, right[:3000], right[:3000]))


class Seed20261231800(unittest.TestCase):
    """The causes of the networks of seed 20261231800 (fuzz.md, C9, C24, C53, O32, H32)."""

    def test_a_centralization_over_zero(self):
        name, loops = "centralization_over_zero", [(0, 0, 1), (0, 0, 1), (1, 1, 1), (1, 1, 1)]
        self.assertTrue(holds(name, 2, loops, [math.inf], [math.nan]))
        for t, o in (([math.nan], [math.inf]), ([-math.inf], [math.nan]), ([1.0], [math.nan]), ([math.inf], [0.0]), ([math.inf], [math.inf]), ([], [math.nan]),
                     ([math.inf] * 2, [math.nan])):
            self.assertFalse(holds(name, 2, loops, t, o))
        for n, edges in ((2, loops[:3]), (2, [(0, 1, 1)]), (3, [*loops, (2, 2, 1), (2, 2, 1)])):        # one leading part; three nodes
            self.assertFalse(holds(name, n, edges, [math.inf], [math.nan]))

    def test_a_run_of_the_division_is_carried_out(self):
        name = "runs_of_the_division_drawn"
        ring = [(v, (v + 1) % 6, 1) for v in range(6)]                                # all six edges tie, and then two or three
        rng, runs = random.Random(1), {}
        division = causes._Division(causes.Case(6, ring, False, [], []))
        for _ in range(40):
            q, best = division.run(rng.choice)
            runs[q] = runs.get(q, set()) | set(best)
        m, deg = 6, [2] * 6
        for q, best in runs.items():
            for part in best:                                                         # the modularity, counted here from its definition
                inside = sum(any(u in g and v in g for g in part) for u, v, _w in ring)
                self.assertEqual(Fraction(q), Fraction(inside, m) - sum(Fraction(sum(deg[v] for v in g), 2 * m) ** 2 for g in part))
        labels = [[next(i for i, g in enumerate(part) if v in g) for v in range(6)] for best in runs.values() for part in best]
        self.assertGreater(len(labels), 1)
        for x in labels:
            self.assertTrue(holds(name, 6, ring, x, labels[0]))
        for bad in ([0] * 6, list(range(6)), [0, 1, 0, 1, 0, 1], [*labels[0][:5], math.nan], labels[0][:5]):
            if bad not in labels:
                self.assertFalse(holds(name, 6, ring, bad, labels[0]), bad)
                self.assertFalse(holds(name, 6, ring, labels[0], bad), bad)
        q = float(max(runs))
        self.assertTrue(holds(name, 6, ring, [q], [q]))
        for bad in (q + 1e-9, q / 2, -q, math.nan, math.inf):
            self.assertFalse(holds(name, 6, ring, [bad], [q]))
            self.assertFalse(holds(name, 6, ring, [q], [bad]))

    def test_flows_beside_a_large_capacity(self):
        name = "flows_of_large_capacities"
        edges = [(0, 1, 863220.0), (1, 2, 1e-4), (0, 2, 3e-5), (2, 3, 2e-4)]
        # by hand: node 0 passes 3e-5 of each of the flows 1-2 and 1-3; node 1 passes 1e-4 of 0-2 and 0-3; node 2 3e-5 of 0-1 and all of 0-3 and 1-3
        right = [6e-5, 2e-4, 2.9e-4, 0.0]
        room = causes.flows_in_rounding(4, False, edges)
        self.assertEqual(room, 2 * 3 * 4 * 2.0 ** -53 * 863220.0)
        near = [x + s * room / 2 for x, s in zip(right, (1, -1, 1, 0))]
        self.assertTrue(holds(name, 4, edges, near, right) and holds(name, 4, edges, right, near))
        for bad in ([x + 3 * room for x in right], [*right[:3], 1e-6], [x * 2 for x in right], [0.0] * 4, [math.nan, *right[1:]], [math.inf] * 4, right[:3]):
            self.assertFalse(holds(name, 4, edges, bad, right))
            self.assertFalse(holds(name, 4, edges, right, bad))

    def test_the_sets_held_together_by_k_paths(self):
        """The cut of fewer than k nodes is looked for between two nodes with fewer than k neighbours in common only, and the sets are those found over all subsets."""
        rng = random.Random(3)
        for _ in range(40):
            n = rng.randint(4, 7)
            edges = [(u, v, 1) for u in range(n) for v in range(u) if rng.random() < rng.choice((0.4, 0.6, 0.9))]
            right = causes._blocks(causes.Case(n, edges, False, [], []))[1]
            near = {v: {a + b - v for a, b, _w in edges if v in (a, b)} for v in range(n)}

            def held(s, k):
                """Whether no k - 1 nodes part the set"""
                from itertools import combinations
                def whole(s):
                    seen, stack = {min(s)}, [min(s)]
                    while stack:
                        for w in near[stack.pop()] & s - seen:
                            seen.add(w)
                            stack.append(w)
                    return seen == s
                return len(s) > k and all(whole(s - set(x)) for z in range(k) for x in combinations(s, z))
            subsets = [{v for v in range(n) if i >> v & 1} for i in range(1, 2 ** n)]
            want = set()
            for k in range(1, n):
                good = [s for s in subsets if held(s, k)]
                want |= {(k, frozenset(s)) for s in good if not any(s < t for t in good)}
            self.assertEqual({(k, s) for k, s in right if len(s) > k}, want)

    def test_nodes_all_tied_to_one_another(self):
        from itertools import combinations
        rng = random.Random(4)
        for _ in range(150):
            n = rng.randint(1, 9)
            near = {v: set() for v in range(n)}
            for u, v in combinations(range(n), 2):
                if rng.random() < rng.choice((0.3, 0.7, 0.95)):
                    near[u].add(v)
                    near[v].add(u)
            inside = frozenset(rng.sample(range(n), rng.randint(1, n)))
            most = max(k for k in range(1, len(inside) + 1) if any(all(b in near[a] for a, b in combinations(x, 2)) for x in combinations(inside, k)))
            self.assertEqual([causes._all_tied(near, inside, k) for k in range(1, n + 2)], [k <= most for k in range(1, n + 2)])

    def test_a_set_of_a_large_network_has_two_names(self):
        """Node 1001 at k = 1 and node 1 at k = 2 are the number 2001."""
        n = 1010
        edges = [*((v, v + 1, 1.0) for v in range(n - 1)), (0, 3, 1.0)]                # a square on a path
        whole, square = tuple(float(1000 + v) for v in range(n)), (2000.0, 2001.0, 2002.0, 2003.0)
        said = lambda t, o: causes.holds("blocks_not_maximal", n, edges, False, t, o)     # noqa: E731
        self.assertTrue(said([whole], [whole, square]))
        for t, o in (([whole], [whole]), ([whole], [whole, square[:3]]), ([whole[:-1]], [whole, square]), ([whole, square[:3]], [whole, square]), ([], [whole, square]),
                     ([whole, square], [whole])):
            self.assertFalse(said(t, o))


class Seed20261231900(unittest.TestCase):
    """The causes of the networks of seed 20261231900 (fuzz.md, C27, O15, O48)."""

    def test_the_lightest_leaves_of_a_star_left_out(self):
        name, n = "near_best_partition", 13
        weights = [3e-6, 1e-5, 4e-4, 0.002, 0.03, 0.4, 7.0, 90.0, 1100.0, 23000.0, 150000.0, 240000.0]
        edges = [(0, v, w) for v, w in enumerate(weights, 1)]
        m = sum(map(Fraction, weights))

        def apart(k):
            """The modularity with the k lightest leaves each alone, from its definition"""
            w = [Fraction(x) for x in weights]
            return (m - sum(w[:k])) / m - ((2 * m - sum(w[:k])) ** 2 + sum(x * x for x in w[:k])) / (2 * m) ** 2
        for k in range(4, 8):
            self.assertTrue(-1e-7 < apart(k) < 0)
            self.assertTrue(holds(name, n, edges, [float(apart(k))], [0.0]), k)
        x = float(apart(7))
        for bad in (0.0, -x, x * 1.01, x / 2, -1e-6, float(apart(10)), math.nan, math.inf):
            self.assertFalse(holds(name, n, edges, [bad], [0.0]), bad)
        for bad in (1e-9, x, 0.2, math.nan):
            self.assertFalse(holds(name, n, edges, [x], [bad]), bad)

    def test_the_shorter_of_two_loops(self):
        arcs = [(1, 0, 2), (0, 0, 1), (2, 3, 3), (3, 1, 1), (3, 3, 0), (3, 3, 3), (1, 3, 3)]
        for edges in (arcs, [*arcs[:4], arcs[5], arcs[4], arcs[6]]):
            self.assertTrue(holds("loop_among_predecessors", 4, edges, [0, 2, 0, 6], [0, 2, 0, 2], True))
            for bad in ([0, 2, 0, 2], [0, 2, 0, 5], [0, 2, 0, 10], [0, 3, 0, 6], [0, 2, 0, math.nan]):
                self.assertFalse(holds("loop_among_predecessors", 4, edges, bad, [0, 2, 0, 2], True))
            self.assertFalse(holds("loop_among_predecessors", 4, edges, [0, 2, 0, 6], [0, 2, 0, 3], True))
        self.assertFalse(holds("loop_among_predecessors", 4, [*arcs[:4], *arcs[5:]], [0, 2, 0, 6], [0, 2, 0, 2], True))

    def test_zero_beside_a_second_value_below_0(self):
        """Three nodes tied to each other, the eigenvalue 2, a loop at a fourth and nodes without a tie."""
        name, three = "missed_leading_vector_weighted", [(a, b, 1.0) for a in range(3) for b in range(3) if a != b]
        for n, loop, due in ((190, -1.5, True), (190, 1.5, False), (190, -1.3, False), (150, -1.5, False), (150, -1.95, True), (190, 1.9, True)):
            right = [1.0] * 3 + [0.0] * (n - 3)
            self.assertEqual(holds(name, n, [*three, (3, 3, loop)], [0] * n, right, True), due, (n, loop))
            self.assertFalse(holds(name, n, [*three, (3, 3, loop)], right, right, True))

    def test_a_vector_of_another_value_not_converged(self):
        """The eigenvalue 2 of three nodes tied to each other leads, and 0.1 +- 2.5 i of two others is larger in size: a vector of that plane, one element
        of it moved by 0.002, is such a one on more than 100 nodes."""
        name = "missed_leading_vector_weighted"
        arcs = [*((a, b, 1.0) for a in range(3) for b in range(3) if a != b), (3, 3, 0.1), (4, 4, 0.1), (4, 3, 2.5), (3, 4, -2.5)]
        for n, off, due in ((110, 0, True), (110, 0.002, True), (110, 0.005, False), (100, 0.002, False), (100, 0.0005, True)):
            x = [0.0] * 3 + [1.0, 0.3, off] + [0.0] * (n - 6)
            self.assertEqual(holds(name, n, arcs, x, [1.0] * 3 + [0.0] * (n - 3), True), due, (n, off))
            self.assertFalse(holds(name, n, arcs, [v / 4 for v in x], [1.0] * 3 + [0.0] * (n - 3), True))        # not of igraph's scale
        self.assertFalse(holds(name, 110, arcs, [0.0] * 9 + [0.25] + [0.0] * 100, [1.0] * 3 + [0.0] * 107, True))    # 0 everywhere, one element moved

    def test_a_repeated_leading_value_missed_at_one_node(self):
        """A cycle of three, a tie out of it and two loops: the eigenvalue 1 three times."""
        arcs = [(0, 1, 1), (1, 2, 1), (2, 0, 1), (0, 3, 1), (4, 4, 1), (5, 5, 1)]
        right, tool = [0.2, 0.2, 0.2, 0.2, 1.0, 0.0], [0.2, 0.2, 0.2, 0.18, 1.0, 0.0]
        self.assertTrue(holds("missed_leading_vector", 6, arcs, tool, right, True))
        self.assertTrue(causes.holds("other_is_leading_vector", 6, [(u, v, 1.0) for u, v, _w in arcs], True, rows(tool), rows(right)))
        for good in (right, [0, 0, 0, 0, 1, 0], [1, 1, 1, 1, 0.5, 0.25]):
            self.assertFalse(holds("missed_leading_vector", 6, arcs, good, right, True))
        for bad in ([0.2, 0.2, 0.2, 0.9, 1.0, 0.0], [1, 0, 0, 0, 0, 0], [1, 0.5, 1, 1, 0, 0], [math.nan] * 6, [x / 2 for x in tool], [x * 0.99 for x in tool]):
            self.assertFalse(holds("missed_leading_vector", 6, arcs, bad, right, True))
            self.assertFalse(holds("missed_repeated_leading_vector", 6, arcs, bad, right, True))
        self.assertTrue(holds("missed_repeated_leading_vector", 6, arcs, tool, right, True))
        self.assertFalse(holds("missed_repeated_leading_vector", 6, arcs, [0] * 6, right, True))

    def test_a_reading_is_asked_about_the_numbers_as_written(self):
        """Edges of weight 2 and -2 between two nodes: the network's Laplacian has 0 twice, and that of the last edge alone -4 with one vector."""
        import tempfile
        half, nan = math.sqrt(0.5), math.nan
        wrote = [-4.0, 0.0, 1.0, 1.0, half, -half, half, half]
        blank = [-4.0, 0.0, 1.0, 1.0, nan, nan, nan, nan]
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "edges.csv").write_text("from,to,weight\n0,1,2.0\n1,0,-2.0\n")
            meta = {"n": 2, "directed": False, "weighted": True}

            def said(raw, st):
                return triage.prover(Path(d), meta, {}, {}, {"networkit": [(x,) for x in st]}, "values", "eig_laplacian_weighted",
                                     raw and {"networkit": [(x,) for x in raw]}).own("networkit")
            self.assertEqual(said(wrote, blank), "")
            self.assertEqual(said(None, wrote), "")
            self.assertTrue(said(None, blank))
            self.assertTrue(said([-4.0, 0.0, 1.0, 1.0, half, half, half, half], blank))

    def test_zeros_on_a_ring_of_arcs(self):
        """Weights 8, 1 and 1/8 around three nodes: r = 1, and x is 1/8, 1, 1."""
        ring = [(0, 1, 8.0), (1, 2, 1.0), (2, 0, 0.125)]
        name, other, none = "zeros_on_a_ring_of_arcs", "other_is_of_a_ring_within_rounding", [0.0] * 3
        for a, b in zip(causes._vector_of_a_ring(causes.Case(3, ring, True, none, none)), [0.125, 1.0, 1.0], strict=True):
            self.assertAlmostEqual(a, b, delta=1e-15)
        self.assertTrue(holds(name, 3, ring, none, [0.125, 1, 1], True))
        for bad in ([0, 0, 1e-300], [0.125, 1, 1], [math.nan] * 3, [0, 0]):
            self.assertFalse(holds(name, 3, ring, bad, [0.125, 1, 1], True))
        for arcs in ([*ring, (0, 2, 1.0)], ring[:2], [(0, 1, 8.0), (1, 0, 1.0), (2, 2, 0.125)], [*ring[:2], (2, 0, 0.0)], [*ring[:2], (2, 0, -1.0)]):
            self.assertFalse(holds(name, 3, arcs, none, [1, 1, 1], True), arcs)
        self.assertFalse(holds(name, 3, ring, none, [0.125, 1, 1], False))
        # double precision knows this vector: no other one is within a rounding of it
        for x in ([0.125, 1, 1], [0.13, 1, 1]):
            self.assertFalse(holds(other, 3, ring, none, x, True))

    def test_the_plane_of_a_pair_beside_a_real_root(self):
        """B B x = -3 x on two nodes, and the eigenvalue 0 of a third."""
        arcs = [(0, 1, 3.0), (1, 0, -1.0), (2, 0, 1.0)]
        name = "plane_of_a_pair_beside_a_real_root"
        for x in ([1, 0, 0], [0, 1, 0], [-0.5, 1, 0]):
            self.assertTrue(holds(name, 3, arcs, x, [1, 1, 1], True), x)
        for x in ([1, 0, 0.01], [0, 0, 1], [0, 0, 0], [0.5, 0, 0], [math.nan, 1, 0]):
            self.assertFalse(holds(name, 3, arcs, x, [1, 1, 1], True), x)
        self.assertFalse(holds(name, 3, [*arcs, (2, 2, 1.0)], [1, 0, 0], [1, 1, 1], True))          # the real root 1 leads
        self.assertFalse(holds(name, 3, [(0, 1, 3.0), (1, 0, 1.0), (2, 0, 1.0)], [1, 0, 0], [1, 1, 1], True))
        self.assertFalse(holds(name, 3, arcs, [1, 0, 0], [1, 1, 1], False))

    def test_a_consensus_that_the_rounds_end_on_their_way(self):
        """Four nodes and 11 arcs: the EM holds sna's structure from its 7th step to its 14th and ends elsewhere."""
        arcs = [(3, 0), (2, 0), (1, 0), (0, 1), (1, 2), (1, 3), (2, 1), (2, 3), (0, 2), (3, 1), (0, 3)]
        sna, end = [(0, 1, 0, 0), (0, 0, 0, 1), (1, 0, 0, 1), (1, 0, 0, 0)], [(0, 1, 0, 0), (0, 0, 0, 1), (1, 0, 0, 0), (0, 0, 0, 0)]

        def says(t, o):
            return causes.holds("two_consensus_fits", 4, [(u, v, 1.0) for u, v in arcs], True, [tuple(map(float, r)) for r in t], [tuple(map(float, r)) for r in o])
        self.assertTrue(says(sna, end))
        self.assertFalse(says(end, sna))
        for i in range(4):
            for j in range(4):
                if i != j:                      # one cell of it turned
                    self.assertFalse(says([tuple(1 - x if (i, j) == (a, b) else x for b, x in enumerate(r)) for a, r in enumerate(sna)], end), (i, j))


if __name__ == "__main__":
    unittest.main()