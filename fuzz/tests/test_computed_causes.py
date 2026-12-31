"""Causes that run the tool's own procedure, or find every row of a sample for themselves (fuzz/causes.py,
fuzz/leiden_runs.py; fuzz.md, O51, O42, C24, C34, C39, H18): each holds with the tool's value and not with a wrong one.

    python3 -m pytest -q fuzz/tests/test_computed_causes.py
"""
import csv
import itertools
import json
import math
import random
import sys
import unittest
import warnings
from collections import Counter
from pathlib import Path
from unittest import mock

import networkx as nx

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "fuzz"), str(ROOT / "harness"), str(ROOT)]
import causes  # noqa: E402
from fuzz import leiden_runs  # noqa: E402


def holds(name, n, edges, tool, other, directed=False):
    return causes.CAUSES[name](causes.Case(n, edges, directed, tool, other))


def saved(name):
    with open(ROOT / "fuzz" / "cases" / name / "edges.csv") as f:
        return [(int(r["from"]), int(r["to"]), float(r.get("weight") or 1)) for r in csv.DictReader(f)]


def cycle4(chord, directed=False):
    ring = [(0, 2), (2, 1), (1, 3), (3, 0)] if directed else [(0, 1), (1, 2), (2, 3), (3, 0)]
    return [(u, v, 1.0) for u, v in [*ring, chord, chord]]

def column(values):
    return [(float(x),) for x in values]


class EdgeCases(unittest.TestCase):
    """Values of nothing, and sums and lengths of 0 (hosted fuzz of seed 20261225000; fuzz.md, C21, C60, O7, O33)."""

    def refuses(self, name, n, edges, tool, other, directed=False):
        """The cause holds, and with a wrong value on either side, or the sides exchanged, it does not."""
        self.assertTrue(holds(name, n, edges, tool, other, directed), name)
        self.assertFalse(holds(name, n, edges, other, tool, directed), "exchanged")
        for i in range(len(tool)):
            for wrong in (tool[i][0] + 0.25 if math.isfinite(tool[i][0]) else 0.25, -1.0):
                self.assertFalse(holds(name, n, edges, [*tool[:i], (wrong,), *tool[i + 1:]], other, directed), (i, wrong))
            for wrong in (other[i][0] + 0.25 if math.isfinite(other[i][0]) else 0.25, -1.0):
                self.assertFalse(holds(name, n, edges, tool, [*other[:i], (wrong,), *other[i + 1:]], directed), (i, wrong))

    def test_networkx_counts_a_loop_of_no_length_and_halves_from_three_nodes_on(self):
        """s003_path of seed 20270205999."""
        ties = [(1, 1, 0.0), (0, 1, 3.0)]
        self.refuses("loop_among_predecessors", 2, ties, column([0, 1]), column([0, 0]))
        self.refuses("loop_among_predecessors", 3, ties, column([0, 0.5, 0]), column([0, 0, 0]))
        self.assertFalse(holds("loop_among_predecessors", 2, ties, column([0, 0.5]), column([0, 0])))

    def test_boost_counts_an_edge_of_no_length_from_one_end(self):
        triangle = [(0, 1, 0.0), (0, 2, 1.0), (1, 2, 1.0)]
        self.refuses("zero_length_edges_one_way", 3, triangle, column([0.5, 0.25, 0]), column([0.5, 0.5, 0]))
        self.assertFalse(holds("zero_length_edges_one_way", 3, [(0, 1, 1.0), (0, 2, 1.0), (1, 2, 1.0)],
                               column([0.5, 0.25, 0]), column([0, 0, 0])))

    def test_the_bound_for_a_mean_there_is_none_of(self):
        path = [(0, 1, 1e8), (1, 2, 1e8)]
        for name, sign in (("bound_for_no_least_mean", 1), ("bound_for_no_largest_mean", -1)):
            nan = column([math.nan])
            self.assertTrue(holds(name, 3, path, column([sign * 2e8]), nan, True))
            self.assertFalse(holds(name, 3, path, column([-sign * 2e8]), nan, True))
            self.assertFalse(holds(name, 3, path, column([sign * 1e8]), nan, True))
            self.assertFalse(holds(name, 3, [(0, 1, 1e8), (1, 0, 1e8)], column([sign * 2e8]), nan, True))   # a cycle
            self.assertFalse(holds(name, 3, [(0, 1, 1e7), (1, 2, 1e7)], column([sign * 2e7]), nan, True))   # no rounding

    def test_a_strength_of_nothing(self):
        edges = [(0, 1, 1.0), (0, 2, 2.0), (0, 3, -3.0), (1, 2, 5.0)]       # node 0 has the strength 0, and one triangle: 3 / 0
        def held(tool, right, edges=edges, n=4):
            return holds("zero_strength_or_no_pair", n, edges, column(tool), column(right))
        inf, nan = math.inf, math.nan
        tool, right = [inf, 0.5, 0.5, nan], [nan, 0.5, 0.5, nan]
        self.assertTrue(held(tool, right))
        for i in (1, 2):
            self.assertFalse(held([*tool[:i], inf, *tool[i + 1:]], right))
            self.assertFalse(held(tool, [*right[:i], 0.7, *right[i + 1:]]))
        self.assertFalse(held([0.25, 0.5, 0.5, nan], right))
        # the sign is that of the sum over the triangles; two ties that cancel make that 0 too, and 0 / 0 is no infinity
        self.assertFalse(held([-inf, *tool[1:]], right))
        turned = [(u, v, -w if u == 0 else w) for u, v, w in edges]
        self.assertTrue(held([-inf, *tool[1:]], right, turned))
        self.assertFalse(held(tool, right, turned))
        pair = [(0, 1, 1.0), (0, 2, -1.0), (1, 2, 2.0)]
        for y in (inf, -inf):
            self.assertFalse(held([y, 0.5, 0.5], [nan, 0.5, 0.5], pair, 3))
        # weights that are not whole can leave a rounding of either sign, and a loop is counted by each tool in its own way
        for free in ([(u, v, w / 10) for u, v, w in edges], [*edges, (0, 0, 0.0)]):
            for y in (inf, -inf):
                self.assertTrue(held([y, *tool[1:]], right, free))
        # node 4 has one neighbour, node 5 none: 0 by the tool, no value by the other side, and no other number
        more = [*edges, (1, 4, 1.0)]
        tool, right = [inf, 0.5, 0.5, 0, 0, 0], [nan, 0.5, 0.5, nan, nan, nan]
        for t, o, may in ((tool, right, True), (right, tool, True), ([inf, 0.5, 0.5, 0, 1, 0], right, False),
                          ([inf, 0.5, 0.5, 0, nan, 0], [nan, 0.5, 0.5, nan, 0, nan], False),
                          ([nan, 0.5, 0.5, 0, 0, 0], [nan, 0.5, 0.5, 1, 1, 1], False), ([inf, 0.5, 0, 0, 0, 0], right, False)):
            self.assertEqual(held(t, o, more, 6), may, (t, o))

    def test_nobody_away(self):
        edges = [(0, 1, 0.0), (2, 3, 2.0)]
        self.refuses("nobody_away", 4, edges, column([math.inf, math.inf, 0.5, 0.5]), column([0, 0, 0.5, 0.5]))


class WalktrapPassesOver(unittest.TestCase):
    """igraph's Walktrap where nothing ties (F010; fuzz.md, O60), on the 8 nodes of the case."""

    @classmethod
    def setUpClass(cls):
        cls.edges = saved("walktrap_merges--igraph--e2db3329")
        run = causes._walktrap_run(causes.Case(8, cls.edges, False, [], []), False)
        cls.right = [tuple(map(float, m)) for m in run[0]]
        cls.right_two = cls.labels(run[1][-2])
        try:
            import igraph
        except ImportError:
            raise unittest.SkipTest("python-igraph is not installed") from None
        g = igraph.Graph(n=8, edges=[e[:2] for e in cls.edges])
        w = [e[2] for e in cls.edges]
        walk = g.community_walktrap(steps=4)
        cls.merges = [tuple(map(float, m)) for m in walk.merges]
        two = walk.as_clustering(2).membership
        cls.two = cls.labels([[v for v in range(8) if two[v] == x] for x in set(two)])
        weighted = g.community_walktrap(weights=w, steps=4)
        cls.best = max(g.modularity(weighted.as_clustering(k), weights=w) for k in range(1, 9))

    @staticmethod
    def labels(groups):
        at = {v: i for i, x in enumerate(sorted(groups, key=min)) for v in x}
        return column(at[v] for v in range(8))

    def test_the_merges(self):
        name = "new_group_passed_over"
        self.assertNotEqual(self.merges, self.right)
        self.assertTrue(holds(name, 8, self.edges, self.merges, self.right))
        self.assertFalse(holds(name, 8, self.edges, self.right, self.merges))
        self.assertFalse(holds(name, 8, self.edges, self.right, self.right))
        for k in range(len(self.right) - 1):
            swapped = lambda m: [*m[:k], m[k + 1], m[k], *m[k + 2:]]       # noqa: B023, E731
            self.assertFalse(holds(name, 8, self.edges, self.merges, swapped(self.right)), k)
        self.assertFalse(holds(name, 8, self.edges, self.merges[:-1], self.right))
        self.assertFalse(holds(name, 8, self.edges, [(6.0, 7.0), *self.merges[1:]], self.right))

    def test_two_groups(self):
        name = "two_groups_of_another_run"
        self.assertTrue(holds(name, 8, self.edges, self.two, self.right_two))
        as_igraph = lambda c: column([x[0] + 1 for x in c])      # noqa: E731  igraph's cut_at() names its groups 1 and 2
        self.assertTrue(holds(name, 8, self.edges, as_igraph(self.two), self.right_two))
        self.assertFalse(holds(name, 8, self.edges, as_igraph(self.right_two), self.right_two))
        self.assertFalse(holds(name, 8, self.edges, self.right_two, self.two))
        self.assertFalse(holds(name, 8, self.edges, self.right_two, self.right_two))
        self.assertFalse(holds(name, 8, self.edges, column([0] * 8), self.right_two))
        self.assertFalse(holds(name, 8, self.edges, column(range(8)), self.right_two))
        a, b = map(int, self.right[0])                       # the first merge of every run: two nodes kept apart
        parted = [x[0] for x in self.two]
        parted[a] = 1 - parted[b]
        first: dict = {}
        self.assertFalse(holds(name, 8, self.edges, column(first.setdefault(x, len(first)) for x in parted), self.right_two))

    def test_the_best_level(self):
        name, right = "best_level_of_another_run", 0.02833552261212237
        self.assertTrue(holds(name, 8, self.edges, column([self.best]), column([right])))
        self.assertFalse(holds(name, 8, self.edges, column([right]), column([self.best])))
        self.assertFalse(holds(name, 8, self.edges, column([right]), column([right])))


class DegreesReadAlike(unittest.TestCase):
    """NetworkX's Weisfeiler-Lehman classes (F452; fuzz.md, C61)."""

    def test_two_neighbourhoods_that_read_2112(self):
        edges, name = saved("wl_subgraph_classes--networkx--73e5247d"), "degrees_joined_without_a_mark"
        case = causes.Case(28, edges, False, [], [])
        right, tool = causes._wl_rounds(case, False), causes._wl_rounds(case, True)
        g = nx.Graph([e[:2] for e in edges])
        with warnings.catch_warnings(action="ignore"):
            hashes = nx.weisfeiler_lehman_subgraph_hashes(g, iterations=2)
        self.assertEqual(hashes[0], hashes[1])
        self.assertEqual(tool[0][:2], tool[1][:2])
        self.assertNotEqual(right[0][:2], right[1][:2])
        self.assertTrue(holds(name, 28, edges, tool, right))
        self.assertFalse(holds(name, 28, edges, right, tool))
        self.assertFalse(holds(name, 28, edges, right, right))
        self.assertFalse(holds(name, 28, edges, [tool[2], *tool[1:]], right))
        self.assertFalse(holds(name, 28, edges, tool, [right[2], *right[1:]]))


class RunsOnAForest(unittest.TestCase):
    """The modularity of Girvan and Newman's division where edges tie, each side held to a run that was carried out (fuzz.md, C24)."""
    NAME = "runs_of_the_division_on_a_forest"

    def test_every_run_of_small_trees_and_no_other_value(self):
        import random
        rng, several = random.Random(11), 0
        for _ in range(25):
            n = rng.randint(5, 11)
            edges = [(rng.randrange(max(0, v - 3), v), v, 1.0) for v in range(1, n) if rng.random() < 0.9]
            if not edges:
                continue
            may = {float(q) for q, _p in causes._divisions(n, tuple(sorted((u, v) for u, v, _w in edges)), 0)}
            self.assertEqual({round(float(q), 12) for q in causes._runs_on_a_forest(causes.Case(n, edges, False, [], []), 400)}, {round(q, 12) for q in may})
            several += len(may) > 1
            one, unit = min(may), 1 / (4 * len(edges) ** 2)
            for x in may:
                self.assertTrue(holds(self.NAME, n, edges, [one], [x]))
                for wrong in (x + unit, x - unit, x + 0.01):
                    if all(abs(wrong - q) > 1e-9 for q in may):
                        self.assertFalse(holds(self.NAME, n, edges, [one], [wrong]))
                        self.assertFalse(holds(self.NAME, n, edges, [wrong], [one]))
        self.assertGreater(several, 1)

    def test_no_forest(self):
        self.assertFalse(holds(self.NAME, 3, [(0, 1, 1.0), (1, 2, 1.0), (0, 2, 1.0)], [0.0], [0.0]))
        self.assertFalse(holds(self.NAME, 3, [(0, 1, 1.0), (1, 2, 1.0), (1, 2, 1.0)], [0.0], [0.0]))


class LeidenLaws(unittest.TestCase):
    """Two seed samples of the CPM quality at 0.1 (fuzz.md, C34 and O42)."""

    def test_one_iteration_that_ends_in_stable_divisions(self):
        edges, name = saved("leiden_seeds_cpm--any--cba6d2ce"), "one_iteration_among_stable"
        tool = [tuple(map(float, r)) for r in leiden_runs.networkx_rows(15, tuple(edges), ("cpm", 0.1), 200)]
        for best in (0, 150):                               # the other mean is the lower one, then the higher one
            other = [(0.5675, 3.0)] * best + [(0.5475, 4.0)] * (200 - best)
            self.assertTrue(holds(name, 15, edges, tool, other))
            self.assertTrue(holds(name, 15, edges, other, tool))        # a key of either side
            # one row that is not NetworkX's for its seed; and one no stable division has (the network as one group)
            wrong = (0.5675, 3.0) if tool[0] != (0.5675, 3.0) else (0.5475, 4.0)
            self.assertFalse(holds(name, 15, edges, [wrong, *tool[1:]], other))
            self.assertFalse(holds(name, 15, edges, tool, [*other[:-1], (0.4375, 1.0)]))
        self.assertFalse(holds(name, 15, edges, tool, tool))

    @staticmethod
    def triangles(k, joined, light=0.01):
        """k triangles, the first `joined` pairs of them each held together by one light tie."""
        return [(3 * i + a, 3 * i + b, 1.0) for i in range(k) for a, b in ((0, 1), (1, 2), (0, 2))] \
            + [(6 * i, 6 * i + 3, light) for i in range(joined)]

    def test_laws_of_many_groups(self):
        """The numbers of the 2,979 nodes of seed 20261229100: a few low seeds on one side."""
        def near(low, q, few=16, nodes=2109, k=703, ties=self.triangles(703, 10)):
            best = (0.992594, float(k))
            return holds("seed_laws_near_of_many_groups", nodes, ties, [best] * 200, [(q, low)] * few + [best] * (200 - few))
        self.assertTrue(near(697.0, 0.992582))
        self.assertFalse(near(696.0, 0.992582))                             # seven groups apart
        self.assertTrue(near(2994.0, 0.992582, nodes=9000, k=3000, ties=self.triangles(3000, 10)))
        self.assertFalse(near(2993.0, 0.992582, nodes=9000, k=3000, ties=self.triangles(3000, 10)))          # nor on a larger network
        self.assertFalse(near(697.0, 0.99257))                              # the modularities are apart as well
        pairs = [(2 * i, 2 * i + 1, 1.0) for i in range(296)] + [(4 * i, 4 * i + 2, 0.01) for i in range(10)]
        for nodes in (999, 1000):                                           # the network is smaller
            self.assertEqual(near(697.0, 0.992582, nodes=nodes, ties=pairs), nodes == 1000)
        self.assertFalse(near(97.0, 0.992582, k=103, nodes=1000, ties=[(0, v, 1.0) for v in range(1, 910)]))             # few groups
        self.assertFalse(near(697.0, 0.992582, few=60))                     # more than a few seeds: the means are apart
        self.assertFalse(near(697.0, 0.992594, few=200))                    # no seed of either reaches a number of groups of the other
        # two groups that no tie joins are one in every seed, or in a few: neither method can leave that
        for joined, few in ((0, 200), (0, 16), (5, 16)):
            self.assertFalse(near(697.0, 0.992582, few=few, ties=self.triangles(703, joined)), (joined, few))

    def test_groups_that_no_tie_joins(self):
        """1,000 triangles apart from one another: six pairs, three or one of them as one group each, or one triangle in two."""
        ties, right = self.triangles(1000, 0), [(0.999, 1000.0)] * 200
        for k in (994.0, 997.0, 999.0):
            wrong = [(0.999 - 2 * (1000 - k) / 1000 ** 2, k)] * 200
            for name in ("seed_laws_near", "seed_laws_near_of_many_groups"):
                self.assertFalse(holds(name, 3000, ties, right, wrong), (name, k))
                self.assertFalse(holds(name, 3000, ties, wrong, right), (name, k))
        split = 1 - 2 / 3000 - (999 * 36 + 4 + 16) / 6000 ** 2              # one triangle parted: two of its ties cut
        for q, may in ((split, True), (1 - 1 / 3000 + 1e-6, False)):        # one group more cuts a tie at least
            self.assertEqual(holds("seed_laws_near", 3000, ties, right, [(q, 1001.0)] * 200), may)
        self.assertFalse(holds("seed_laws_near", 2979, self.triangles(703, 10), [(0.992594, 703.0)] * 200, [(0.992582, 699.0)] * 200))

    def test_one_iteration_on_a_large_network(self):
        import random
        rng, name = random.Random(3), "one_iteration_of_leiden_modularity"
        edges = [(u, v, 1.0) for u, v in sorted({tuple(sorted(rng.sample(range(420), 2))) for _ in range(700)})]
        tool = [tuple(map(float, r)) for r in leiden_runs.networkx_rows(420, tuple(edges), ("modularity", 1.0), 12)]
        unit = 1 / (4 * len(edges) ** 2)
        other = [(q + 20_000 * unit, k) for q, k in tool]
        self.assertTrue(holds(name, 420, edges, tool, other))
        self.assertFalse(holds(name, 420, edges, tool[::-1], other))        # the rows of other seeds
        self.assertFalse(holds(name, 420, edges, other, tool))              # the side that iterates lies lower
        self.assertFalse(holds(name, 420, edges, tool, [(other[0][0] + unit / 2, other[0][1]), *other[1:]]))    # no division has it
        for q, k in ((0.999, 2.0), (0.999, 420.0), (other[0][0], 1.0), (other[0][0], 419.0)):       # no such number of groups has it
            self.assertFalse(holds(name, 420, edges, tool, [(round(q / unit) * unit, k)] * 12), (q, k))
        low = min(tool)
        self.assertFalse(holds(name, 420, edges, tool, [(low[0] - 20 * unit, low[1]), *other[1:]]))     # one row below the tool's

    def test_a_row_the_search_did_not_come_upon(self):
        from unittest import mock
        edges, rows = [(i, i + 1, 1.0) for i in range(300)], [(i / 1000, 100.0) for i in range(120)]
        side = [rows[i % 120] for i in range(200)]
        for missed in (0, 1):
            with mock.patch.object(causes, "_cpm_of_connected", return_value=True), \
                    mock.patch.object(leiden_runs, "unseen", return_value=frozenset(rows[:missed])):
                self.assertEqual(holds("stable_divisions_cpm", 301, edges, side, side), not missed)

    def test_the_number_of_groups_grows_with_the_network(self):
        # pairs of nodes, each a group of its own or halves: quality (2 e - S / 10) / 2 m
        def sample(n, k, seeds=4):          # k groups of n nodes on n / 2 separate edges
            m, single = n // 2, 2 * k - n
            joined = (n - single) // 2
            return [((2 * joined - (4 * joined + single) / 10) / (2 * m), float(k))] * seeds
        for n, apart, may in ((100, 1, True), (100, 4, False), (1000, 13, True), (1000, 16, False)):
            edges = [(2 * i, 2 * i + 1, 1.0) for i in range(n // 2)]
            a, b = sample(n, n // 2 + 1), sample(n, n // 2 + 1 + apart)
            near = abs(a[0][0] - b[0][0]) <= 0.0081
            self.assertEqual(holds("stable_cpm_laws", n, edges, a, b), may and near, (n, apart))
        # one row of a hundred far off leaves the means where they are: the rows are held too
        for n, apart, may in ((100, 15, False), (1000, 25, True), (1000, 40, False)):
            edges = [(2 * i, 2 * i + 1, 1.0) for i in range(n // 2)]
            a = sample(n, n // 2 + 1, 100)
            self.assertEqual(holds("stable_cpm_laws", n, edges, a, [*a[1:], *sample(n, n // 2 + 1 + apart, 1)]), may, (n, apart))


def _loops_and_weights():
    edges = [(2, 10, 0.000879366), (1, 8, 2.29847e-05), (8, 9, 5.28127), (1, 3, 0.000853044), (5, 6, 0.867122),
             (3, 9, 0.00329656), (1, 4, 0.0001071), (8, 8, 0.000744688), (3, 8, 4.77246e-05), (6, 7, 250939.0),
             (2, 5, 57129.5), (0, 9, 0.0003885), (9, 9, 30.4728), (1, 9, 0.000395233), (4, 10, 0.00220544), (0, 8, 0.00119683)]
    true = [1.1212878441592527e-05, 0.53849478197876643, 0.46666666666666667, 0.28890049073114249, 0.55555555555555558,
            0.35555555555555557, 0.2, 0.0, 0.15859265813787421, 0.39749996433174112, 0.53333333333333333]
    tool = [1.1204297252439173e-05, 0.53849481740979221, 0.46666670427008888, 0.28890050840545739, 0.555555591122746,
            0.35555563517437555, 0.20000017542858536, 4.6308236455337866e-09, 0.26298077914965901, 4273.3868703749895,
            0.53333336890052452]
    return edges, true, tool


LOOPS_AND_WEIGHTS = _loops_and_weights()        # case cx_cfb_weighted--networkx--537dc78e: the network, the measure, NetworkX's


class Chords(unittest.TestCase):
    def test_the_smallest_graph(self):
        right, tool = [(1.0, 3.0)], [(1.0, 3.0), (0.0, 1.0, 2.0, 3.0)]
        self.assertTrue(holds("chord_beside_start", 4, cycle4((1, 3)), tool, right))
        # NetworkX does see the chord 0 - 2; and an edge, a cycle left out or a wrong right side are no such error
        self.assertFalse(holds("chord_beside_start", 4, cycle4((0, 2)), [(0.0, 2.0), tool[1]], [(0.0, 2.0)]))
        self.assertFalse(holds("chord_beside_start", 4, cycle4((1, 3)), [(1.0, 3.0), (0.0, 1.0, 3.0)], right))
        self.assertFalse(holds("chord_beside_start", 4, cycle4((1, 3)), right, right))
        self.assertFalse(holds("chord_beside_start", 4, cycle4((1, 3)), tool, []))

    def test_the_digest(self):
        d = causes._digest
        right, tool = [(1, 3)], [(1, 3), (0, 1, 2, 3)]
        self.assertTrue(holds("chord_beside_start_digest", 4, cycle4((1, 3)), d(tool), d(right)))
        self.assertFalse(holds("chord_beside_start_digest", 4, cycle4((1, 3)), d([(1, 3), (0, 1, 2)]), d(right)))
        self.assertFalse(holds("chord_beside_start_digest", 4, cycle4((0, 2)), d(tool), d([(0, 2)])))

    def test_the_search_is_networkx_s(self):
        for directed in (False, True):
            for chord in ((0, 2), (1, 3), (2, 3), (3, 2), (1, 2)):
                edges = cycle4(chord, directed)
                g = (nx.MultiDiGraph if directed else nx.MultiGraph)([e[:2] for e in edges])
                right, _may, more = causes._chords_unseen(causes.Case(4, edges, directed, [], []), None)
                self.assertEqual(sorted(sorted(c) for c in nx.chordless_cycles(g)), sorted(sorted(c) for c in right + more), edges)


class NodeZeroOfTwo(unittest.TestCase):
    """igraph's vectors on two nodes whose matrix is diagonal (F122, F430)."""

    def test_eigenvector(self):
        first, second = [1.0, 0.0], [0.0, 1.0]
        for name, arcs, directed, want in (
                ("eigenvector_of_node_0", [(1, 1, 9.0)], False, True), ("eigenvector_of_node_0", [(1, 1, 9.0)], True, True),
                ("eigenvector_of_node_0", [(0, 0, 9.0), (1, 1, 1.0), (1, 1, 1.0)], False, True),
                ("eigenvector_of_node_0", [(0, 0, 1.0), (1, 1, 9.0)], False, False),            # a tie: no side is right
                ("eigenvector_of_node_0_weighted", [(0, 0, 1.0), (1, 1, 9.0)], False, True),
                ("eigenvector_of_node_0_weighted", [(0, 0, 9.0), (1, 1, 1.0)], False, False),
                ("eigenvector_of_node_0", [(0, 1, 1.0), (1, 1, 1.0)], False, False), ("eigenvector_of_node_0", [(1, 0, 1.0)], True, False)):
            self.assertEqual(holds(name, 2, arcs, first, second, directed), want, (name, arcs))
        self.assertFalse(holds("eigenvector_of_node_0", 2, [(1, 1, 1.0)], second, first))
        self.assertFalse(holds("eigenvector_of_node_0", 2, [(1, 1, 1.0)], [1.0, 1.0], second))
        self.assertFalse(holds("eigenvector_of_node_0", 3, [(1, 1, 1.0)], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0]))

    def test_hits(self):
        nan = float("nan")
        for arcs, directed, right, tools in (
                ([(1, 0, 1.0)], True, [1.0, 0.0], ([0.0, 0.0], [nan, nan])), ([(1, 1, 1.0)], True, [0.0, 1.0], ([0.0, 0.0], [nan, nan])),
                ([(1, 0, 1.0), (1, 1, 1.0)], True, [1.0, 1.0], ([0.0, 0.0],)), ([(1, 1, 1.0)], False, [0.0, 1.0], ([1.0, 0.0],)),
                ([(0, 0, 1.0), (1, 1, 1.0), (1, 1, 1.0)], True, [0.0, 1.0], ([1.0, 0.0],))):
            self.assertTrue(holds("hub_of_node_0", 2, arcs, [1.0, 0.0], [0.0, 1.0], directed), arcs)
            for t in tools:
                self.assertTrue(holds("authority_of_node_0", 2, arcs, t, right, directed), (arcs, t))
                self.assertFalse(holds("authority_of_node_0", 2, arcs, t, [0.5, 0.5], directed), (arcs, t))
            self.assertFalse(holds("authority_of_node_0", 2, arcs, [0.5, 1.0], right, directed), arcs)
        # an authority shared by the two: no hub alone
        self.assertFalse(holds("hub_of_node_0", 2, [(0, 1, 1.0), (1, 1, 1.0)], [1.0, 0.0], [0.0, 1.0], True))
        self.assertTrue(holds("authorities_of_node_0", 2, [(1, 0, 1.0)], [nan, nan], [0.0, 0.0], True))
        self.assertFalse(holds("authorities_of_node_0", 2, [(0, 0, 1.0), (1, 1, 1.0), (1, 1, 1.0)], [nan, nan], [0.0, 0.0], True))
        # undirected, the loops at node 1 alone (s002_isolates of seed 20261231700): igraph has no number, python-igraph node 0
        for w in ([(1, 1, 1.0)], [(1, 1, -2.0), (1, 1, 3.0)]):
            self.assertTrue(holds("authority_of_node_0", 2, w, [nan, nan], [0.0, 1.0]))
            self.assertTrue(holds("authorities_of_node_0", 2, w, [nan, nan], [1.0, 0.0]))
            self.assertTrue(holds("no_authority_of_node_0", 2, w, [nan, nan], [0.0, 0.0]))
            self.assertTrue(holds("other_is_gephis_zero_without_links", 2, w, [nan, nan], [0.0, 0.0]))
            self.assertFalse(holds("other_is_gephis_zero_without_links", 2, [*w, (1, 0, 1.0)], [nan, nan], [0.0, 0.0]))
            for other in ([0.0, 0.0], [0.0, 1.0], [nan, nan]):
                self.assertFalse(holds("authorities_of_node_0", 2, w, [nan, nan], other), other)
            self.assertFalse(holds("other_is_gephis_zero_without_links", 2, w, [nan, nan], [0.0, 1.0]))
            self.assertFalse(holds("no_authority_of_node_0", 2, w, [nan, 1.0], [0.0, 0.0]))
        # with a loop at node 0 as well igraph has a number there
        self.assertFalse(holds("authority_of_node_0", 2, [(0, 0, 1.0), (1, 1, 1.0), (1, 1, 1.0)], [nan, nan], [0.0, 1.0]))


class DigitsOfATree(unittest.TestCase):
    def test_networkx_stays_within_and_a_larger_error_does_not(self):
        """Paths, stars and random trees with weights over six to twelve orders of magnitude, against resistances in fractions."""
        from fractions import Fraction
        import random
        rng, seen = random.Random(3), 0
        for i in range(60):
            n, span = rng.randrange(4, 60), rng.choice((3, 5, 6))
            t = (nx.path_graph(n), nx.star_graph(n - 1), nx.from_prufer_sequence([rng.randrange(n) for _ in range(n - 2)]))[i % 3]
            edges = [(u, v, 10 ** rng.uniform(-span, span)) for u, v in t.edges]
            b = causes.derived("information_digits_of_a_tree", n, edges, False)
            g = nx.Graph()
            g.add_weighted_edges_from([(u, v, 1 / Fraction(w)) for u, v, w in edges])
            s = {v: sum(nx.single_source_dijkstra_path_length(g, v).values()) for v in g}
            g = nx.Graph()
            g.add_weighted_edges_from(edges)
            got = nx.information_centrality(g, weight="weight")
            if b:
                seen += 1
                self.assertLessEqual(max(abs(got[v] * n - float(n / s[v])) for v in g), b)
                self.assertLess(b, float(max(n / x for x in s.values())))
        self.assertGreater(seen, 5)
        self.assertEqual(causes.derived("information_digits_of_a_tree", 4, [(0, 1, 1.0), (1, 2, 2.0), (2, 3, 3.0)], False), 0.0)


class PerronInDigits(unittest.TestCase):
    """The leading eigenvector of a ring whose weights span twelve orders of magnitude (seed 20270118111, m002_cycle): NetworkX's
    ARPACK gives another vector at every call, each right for a matrix within rounding of this one. On a ring the eigenvalue
    is the geometric mean g of the weights, and x_(v+1) = w_v x_v / g."""
    N, KEY = 48, ("tool_of_a_matrix_within_rounding", "other_is_perron_in_digits")

    def ring(self, span=6, seed=104):
        r = random.Random(seed)
        w = [10 ** r.uniform(-span, span) for _ in range(self.N)]
        g, at = sum(map(math.log, w)) / self.N, [0.0]
        for x in w[:-1]:
            at.append(at[-1] + math.log(x) - g)
        x = [math.exp(a - max(at)) for a in at]
        size = math.sqrt(sum(a * a for a in x))
        return [(v, (v + 1) % self.N, x) for v, x in enumerate(w)], [a / size for a in x], math.exp(g)

    def of_a_solver(self, edges):
        import numpy as np
        g = nx.DiGraph()
        g.add_nodes_from(range(self.N))
        g.add_weighted_edges_from(edges)
        rng = np.random.default_rng(1)                  # the start that eigenvector_centrality_numpy leaves to ARPACK
        import scipy.sparse.linalg as spla
        a = nx.to_scipy_sparse_array(g, nodelist=range(self.N), weight="weight", dtype=float)
        x = spla.eigs(a.T, k=1, which="LR", v0=rng.standard_normal(self.N), maxiter=5000)[1].ravel().real
        return x / (math.copysign(1, x.sum()) * np.linalg.norm(x))

    def test_the_vector_in_digits(self):
        edges, right, g = self.ring()
        x, root = causes._perron_in_digits(causes.Case(self.N, edges, True, [], []), [1.0] * self.N, 400)
        self.assertAlmostEqual(root / g, 1, delta=1e-12)
        self.assertLess(max(abs(a / b - 1) for a, b in zip(x, right)), 1e-10)
        case = lambda e, directed=True: causes.Case(self.N, e, directed, [], [])  # noqa: E731
        self.assertIsNone(causes._perron_in_digits(case(edges[:-1]), right))                # not strongly connected
        self.assertIsNone(causes._perron_in_digits(case([*edges[:-1], (self.N - 1, 0, -1.0)]), right))
        self.assertIsNone(causes._perron_in_digits(case(edges, False), right))

    def test_a_solver_on_the_ring(self):
        edges, right, _g = self.ring()
        x = [float(a) for a in self.of_a_solver(edges)]
        self.assertGreater(max(abs(a - b) for a, b in zip(x, right)), 1e-3)
        for name in self.KEY:
            self.assertTrue(holds(name, self.N, edges, x, right, True), name)
        for v in range(self.N):                                                             # one element 1e-6 off, on either side
            wrong = [a + 1e-6 * (i == v) for i, a in enumerate(x)]
            size = math.sqrt(sum(a * a for a in wrong))
            self.assertFalse(holds(self.KEY[0], self.N, edges, [a / size for a in wrong], right, True), v)
            self.assertFalse(holds(self.KEY[1], self.N, edges, x, [a + 1e-6 * (i == v) for i, a in enumerate(right)], True), v)
        ones = [self.N ** -0.5] * self.N
        for wrong in (ones, x[1:] + x[:1], [2 * a for a in x], [-a for a in x], x[:-1], [math.nan] * self.N):
            self.assertFalse(holds(self.KEY[0], self.N, edges, wrong, right, True))
        for wrong in (ones, x, right[1:] + right[:1], [2 * a for a in right], right[:-1], [math.nan] * self.N):
            self.assertFalse(holds(self.KEY[1], self.N, edges, x, wrong, True))

    def test_the_largest_element_1(self):
        """The same two vectors with their largest element 1, as python-igraph and graph-tool give them."""
        edges, right, _g = self.ring()
        x, y = [float(a) for a in self.of_a_solver(edges)], [a / max(right) for a in right]
        x = [a / max(x) for a in x]
        for name in self.KEY:
            self.assertTrue(holds(name, self.N, edges, x, y, True), name)
        for v in range(self.N):
            self.assertFalse(holds(self.KEY[0], self.N, edges, [a + 1e-5 * (i == v) * (a < 1) + 1e-3 * (a == 1 and i == v) for i, a in enumerate(x)], y, True), v)
            self.assertFalse(holds(self.KEY[1], self.N, edges, x, [a * (1 - 1e-3 * (a == 1)) + 1e-5 * (i == v) for i, a in enumerate(y)], True), v)

    def test_a_matrix_that_double_precision_holds(self):
        """Weights from 0.5 to 2: no vector but the right one is excused, not even one that solves the equation of another eigenvalue."""
        import numpy as np
        edges, right, _g = self.ring(0.3)
        m = causes._matrix(causes.Case(self.N, edges, True, [], []), True).T
        vals, vecs = np.linalg.eig(m)
        second = vecs[:, np.argsort(-vals.real)[1]].real
        second = second / (math.copysign(1, second.sum()) * np.linalg.norm(second))
        self.assertTrue(holds(self.KEY[1], self.N, edges, right, right, True))
        for x in (second, right):
            self.assertFalse(holds(self.KEY[0], self.N, edges, [float(a) for a in x], right, True))


class DigitsOfACycle(unittest.TestCase):
    """Conductances over twelve orders of magnitude on a cycle and a path, where the condition number leaves no worst-case
    bound: seed 20270112444's m002_cycle and seed 20270113555's m001_path in small. On a cycle R = d (L - d) / L, d and
    L - d the two ways round."""
    N = 100

    def graphs(self):
        import random
        rng = random.Random(4)
        path = [(i, i + 1, 10 ** rng.uniform(-6, 6)) for i in range(self.N - 1)]
        return {"path": path, "cycle": [*path, (0, self.N - 1, 10 ** rng.uniform(-6, 6))]}

    def resistances(self, edges, lengths):
        from fractions import Fraction
        long = [Fraction(w) if lengths else 1 / Fraction(w) for _u, _v, w in edges]
        at, whole = [sum(long[:i]) for i in range(self.N)], sum(long) if len(edges) == self.N else None
        d = [[abs(x - y) for y in at] for x in at]
        return d if whole is None else [[x * (whole - x) / whole for x in row] for row in d]

    def test_information_on_a_directed_cycle(self):
        """The larger direction of each pair counts, so the room is that of the undirected network (seed 20270118111, m002_cycle:
        102 arcs in a ring, NetworkX up to 3.4e-5 of the value off, and no room was given to a directed network)."""
        n, edges = self.N, self.graphs()["cycle"]
        arcs = [*edges, *((v, u, w / 3) for u, v, w in edges[::2])]
        g = nx.Graph()
        g.add_weighted_edges_from(edges)
        right = [float(n / sum(row)) for row in self.resistances(edges, False)]
        got = [n * x for _, x in sorted(nx.information_centrality(g, weight="weight").items())]
        room = causes.derived("information_digits_of_a_tree", n, arcs, True)
        self.assertEqual(room, causes.derived("information_digits_of_a_tree", n, edges, False))
        off = max(abs(x - y) for x, y in zip(got, right))
        self.assertTrue(1e-12 * max(right) < off <= room <= 100 * off, (off, room))
        self.assertLess(room, 1e-2 * max(right))
        case = lambda other: causes.Case(n, arcs, True, got, other, 1e-12, 1e-14)  # noqa: E731
        self.assertTrue(causes.CAUSES["other_is_information_centrality"](case(right)))
        self.assertFalse(causes.CAUSES["other_is_information_centrality"](case([right[0] * (1 + 1e-6), *right[1:]])))
        self.assertEqual(causes.derived("information_digits_of_a_tree", n, [(u, v, 1.0) for u, v, _w in arcs], True), 0.0)

    def test_every_measure_from_the_laplacian(self):
        import numpy as np
        one = lambda g: [v for _, v in sorted(g.items())]  # noqa: E731
        for shape, edges in self.graphs().items():
            g = nx.Graph()
            g.add_weighted_edges_from(edges)
            r, s = self.resistances(edges, True), [sum(row) for row in self.resistances(edges, False)]
            n, room = self.N, {}
            for name, cause, tool, right in (
                    ("current_flow_closeness_digits", "other_is_current_flow_closeness",
                     one(nx.current_flow_closeness_centrality(g, weight="weight")), [float(1 / x) for x in s]),
                    ("resistance_digits", "other_is_resistance",
                     [d[j] for _, d in sorted(nx.resistance_distance(g, weight="weight").items()) for j in range(n)],
                     [float(x) for row in r for x in row]),
                    ("effective_resistance_digits", "other_is_total_resistance",
                     [nx.effective_graph_resistance(g, weight="weight")], [float(sum(map(sum, r)) / 2)]),
                    ("second_order_digits", "other_is_second_order",
                     one(nx.second_order_centrality(g, weight="weight")), None),
                    ("current_flow_digits", "other_is_current_flow",
                     one(nx.current_flow_betweenness_centrality(g, weight="weight")), None)):
                if right is None:
                    right = causes.IN_DOUBLES[name.removesuffix("_digits")][2](causes.Case(n, edges, False, [], []))
                right, b = np.array(right), causes.derived(name, n, edges, False)
                off = np.abs(np.array(tool) - right).max()
                with self.subTest(shape=shape, measure=name):
                    self.assertGreater(off, 1e-9 * right.max())     # over the entry's tolerance
                    self.assertLess(off, b)
                    self.assertLessEqual(b, 0.05 * right.max())
                    self.assertTrue(causes.holds(cause, n, edges, False, tool, right, 1e-9))
                    wrong = right.copy()
                    wrong[-2 if len(wrong) > 1 else 0] *= 1 + 1e-6      # the right value is judged too
                    self.assertFalse(causes.holds(cause, n, edges, False, tool, wrong, 1e-9))
                    self.assertFalse(causes.holds(cause, n, edges, False, tool, right * np.nan, 1e-9))
            self.assertLess(causes.derived("resistance_digits_grounded", n, edges, False), 0.05 * float(max(map(max, r))))

    def test_known_within_the_loss_and_unknown_beyond_it(self):
        from fuzz.tests.test_triage import committed
        edges, n = self.graphs()["cycle"], self.N
        right = [float(1 / sum(row)) for row in self.resistances(edges, False)]
        b = causes.derived("current_flow_closeness_digits", n, edges, False)
        for off, moved, want in ((0.5 * b, 1, "known"), (1.5 * b, 1, "unknown"), (0.5 * b, 1 + 1e-6, "unknown")):
            got = committed("cx_cfc_weighted", {"definition": [x * moved for x in right],
                                                "networkx": [right[0] + off, *right[1:]]}, edges, n)
            self.assertEqual(got[("definition", "networkx")], want, (off, moved))

    def test_the_numbering_the_tool_is_given_where_another_loses_everything(self):
        """Paths with weights over fifteen orders of magnitude, on which some of the 32 numberings lose over 2.5% of the largest value: NetworkX
        stays within what its own numbering loses, and an error beyond that is excused nowhere."""
        import random
        for method, seed, n in (("resistance", 33, 30), ("resistance", 63, 26), ("kemeny", 7, 22), ("kemeny", 13, 20)):
            rng = random.Random(seed)
            self.assertEqual(rng.randrange(12, 31), n)
            edges = [(i, i + 1, 10 ** rng.uniform(-7.3, 7.3)) for i in range(n - 1)]
            right = causes.IN_DOUBLES[method][2](causes.Case(n, edges, False, [], []))
            g = nx.Graph()
            g.add_weighted_edges_from(edges)
            if method == "kemeny":
                tool = [nx.kemeny_constant(g, weight="weight")]
            else:
                d = nx.resistance_distance(g, weight="weight", invert_weight=True)
                tool = [d[i][j] for i in range(n) for j in range(n)]
            room = causes.lost_in_doubles(method, n, False, edges)
            off = max(abs(x - y) for x, y in zip(tool, right))
            self.assertLess(off, room, (method, seed))
            self.assertLessEqual(room, causes.MOST_LOST * max(right), (method, seed))

    def test_nothing_where_the_loss_is_the_size_of_the_value(self):
        edges = [(0, 1, 1e-9), (1, 2, 1e9), (2, 3, 1e-9), (3, 4, 1e9), (0, 4, 1e9)]
        self.assertEqual(causes.lost_in_doubles("resistance", 5, False, [(u, v, 1 / w) for u, v, w in edges]), 0.0)


class DigitsOfASpanningTree(unittest.TestCase):
    """The probabilities of the edges of a random spanning tree, w_e R_e, from a double-precision pseudo-inverse. On a cycle an
    edge is left out with probability (1 / w_e) / sum(1 / w)."""
    ENTRIES = ("rst_edge_freq_weighted", "rst_pair_freq_weighted")

    def probabilities(self, n, edges):
        """The two entries on a cycle: P(e) = 1 - q_e, P(e and f) = 1 - q_e - q_f, q in fractions."""
        from fractions import Fraction
        whole = sum(1 / Fraction(w) for *_e, w in edges)
        q = [1 / Fraction(w) / whole for *_e, w in edges]
        return [float(1 - x) for x in q], [float(1 - q[i] - q[j]) for i in range(8) for j in range(i + 1, 8)]

    def networkx(self, n, edges):
        sys.path.append(str(ROOT / "harness" / "oracles"))
        import common
        import trees_random_networkx_oracle as nxo
        fx = common.Fixture("t", n, False, True, [], [u for u, _v, _w in edges], [v for _u, v, _w in edges], [w for *_e, w in edges])
        return tuple(nxo.compute(fx, {"stat": s, "weighted": True}) for s in ("edge_freq", "pair_freq"))

    def outcome(self, entry, right, tool, edges, n):
        from fuzz.tests.test_triage import committed_rows
        rows = [r for r in committed_rows(entry, {"definition": right, "networkx": tool}, edges, n) if r["entry"] == entry]
        return [(r["outcome"], r["status"], r["open"] if "open" in r else None) for r in rows]

    def test_each_edge_within_its_own_bound(self):
        """Six orders of magnitude up and down on 30 nodes and nine: the loss is over the tolerance and within a fifth of the bound; an
        error beyond the bound is unknown, on the tool's side or on the definition's."""
        import random
        rng = random.Random(11)
        seen = 0
        for n in (9, 30):
            edges = [(i, (i + 1) % n, 10 ** rng.uniform(-5.5, 5.5)) for i in range(n)]
            for k, entry in enumerate(self.ENTRIES):
                right, tool = self.probabilities(n, edges)[k], self.networkx(n, edges)[k]
                want, room = causes._tree_probabilities(causes.Case(n, edges, False, [], []), bool(k))
                self.assertLess(max(abs(x - y) for x, y in zip(want, right)), 1e-15)
                self.assertLess(max(room), causes.MOST_LOST)
                for x, y, b in zip(tool, right, room):
                    self.assertLessEqual(abs(x - y), b / 5)
                off = max(range(len(right)), key=lambda i: abs(tool[i] - right[i]))
                seen += abs(tool[off] - right[off]) > 1e-9
                inside, beyond = list(right), list(right)
                least = min((i for i in range(len(right)) if room[i] > 1e-9), key=lambda i: room[i])
                inside[least] -= 0.9 * room[least]
                beyond[least] -= 1.1 * room[least] + 1e-9       # though another edge may lose more than that
                moved = list(right)
                moved[off] -= 1e-6
                with self.subTest(n=n, entry=entry):
                    if n == 30:
                        self.assertLess(1.1 * room[least] + 1e-9, max(room))
                    self.assertEqual(self.outcome(entry, right, inside, edges, n)[0][:2], ("differs", "known"))
                    self.assertEqual(self.outcome(entry, right, beyond, edges, n)[0][:2], ("differs", "unknown"))
                    self.assertEqual(self.outcome(entry, moved, inside, edges, n)[0][:2], ("differs", "unknown"))
        self.assertGreater(seen, 1)

    def test_a_key_that_names_no_rule_for_it_is_refused(self):
        import tempfile
        import triage
        good = ('[[key]]\nentry = "e"\ntool = "networkx"\nclass = "oracle_bug"\ngroup = "O30"\n'
                'within = {derived = "tree_edge_digits"}\nunjudged = "tree_edges_not_judgeable"\n')
        with tempfile.TemporaryDirectory() as d:
            file = Path(d) / "k.toml"
            file.write_text(good)
            self.assertEqual(list(triage.load_known(Path(d))), [("e", "networkx")])
            for old, new in (("tree_edges_not_judgeable", "no_such_rule"), ('tool = "networkx"', 'tool = "*"'),
                             ('derived = "tree_edge_digits"', "abs = 0.1")):
                file.write_text(good.replace(old, new))
                with self.assertRaisesRegex(ValueError, "`unjudged` names one rule"):
                    triage.load_known(Path(d))

    def test_a_network_that_leaves_no_bound_is_not_judged(self):
        """m002_cycle of seed 20270112444, n u kappa 1.16. With NumPy 2.5.4 (OpenBLAS 0.3.34.106.0) NetworkX 3.7 gives 0.71934 at
        edge 75 with the Haswell kernel and 0.71884 with SkylakeX, with 2.5.5 (0.3.34.237.2) 0.83472 and 0.83432, for
        0.83498: none is agreed, none is known, and each is counted as judged by nothing."""
        import generators
        g = generators.draw(20270112446, "medium", "cycle")
        edges = [(u, v, w) for (u, v), w in zip(g.edges, g.weights)]
        self.assertGreater(len(edges), 75)
        right, pairs = self.probabilities(g.n, edges)
        self.assertAlmostEqual(right[75], 0.8349830066551257, places=15)
        self.assertAlmostEqual(pairs[1], 0.9248339487568935, places=15)
        # the last of each: the run of the seed with NumPy 2.5.5, 1.4e-7 off at the first edge and the first pair. So small an
        # error is no proof: on this network nothing bounds it, and the edge 75 of the same answer may be 7e-4 off
        self.assertAlmostEqual(right[0], 0.9993603379637556, places=15)
        self.assertAlmostEqual(pairs[0], 0.9993602154313634, places=15)
        self.assertEqual(min(causes._tree_probabilities(causes.Case(g.n, edges, False, [], []), False)[1]), math.inf)
        for entry, want, at, values, lost in (
                (self.ENTRIES[0], right, 75, (0.7193418598079806, 0.7188354683708916, 0.8347153877890394, 0.8343167273391345), 0.999360201311066),
                (self.ENTRIES[1], pairs, 1, (0.9608790710466878, 0.9625887085919689, 0.9249114382184175), 0.999360078781803)):
            for at_, x in [*((at, v) for v in values), (0, lost)]:
                tool = [*want[:at_], x, *want[at_ + 1:]]
                self.assertEqual(self.outcome(entry, want, tool, edges, g.n),
                                 [("other_unjudged", "-", [("unjudged", ["networkx"])])], (entry, x))
            wrong = [*want[:at], want[at] + 1e-6, *want[at + 1:]]
            self.assertEqual(self.outcome(entry, wrong, want, edges, g.n)[0][:2], ("differs", "unknown"))      # the definition's error
            for bad in ([10 * x for x in want], [-x for x in want], [math.nan] * len(want), want[:-1]):
                self.assertEqual(self.outcome(entry, want, bad, edges, g.n)[0][:2], ("differs", "unknown"))


class SecondVector(unittest.TestCase):
    """The largest eigenvalue twice, and one eigenvector (F477)."""
    MESSY = [(9, 1, 1), (6, 5, 1), (6, 8, 2), (1, 1, 2), (0, 5, 2), (2, 2, 1), (2, 8, 1), (0, 6, 2), (4, 2, 2), (9, 3, 1), (4, 4, 2), (2, 6, 2),
             (2, 9, 2), (1, 3, 1), (2, 5, 1), (0, 8, 2)]
    GAVE = [0, 0, 2 / 3, 2 / 15, 1 / 3, 2 / 3, 2 / 3, 0, 1, 2 / 3]
    RIGHT = [0, 1, 0, 0.5, 0, 0, 0, 0, 0, 0]
    PAIRS = [(0, 0), (0, 1), (1, 0), (1, 1), (4, 4), (4, 5), (5, 4), (5, 5), (1, 4), (2, 3), (3, 4)]

    def test_the_answer_of_python_igraph(self):
        for name, n, edges, gave, right in (
                ("second_vector_of_a_block_weighted", 10, self.MESSY, self.GAVE, self.RIGHT),
                ("second_vector_of_a_block", 6, [(*e, 1) for e in self.PAIRS], [1, 1, 0, 0, 0.25, 0], [0, 0, 0, 0, 1, 1])):
            def rule(values, arcs=edges, directed=True, name=name, n=n, right=right):
                return holds(name, n, arcs, [(float(x),) for x in values], [(float(x),) for x in right], directed)
            self.assertTrue(rule(gave), name)
            self.assertFalse(rule(right), name)
            self.assertFalse(rule([0.0] * n), name)
            for i in range(n):                              # an error of its own at any node is not this defect
                self.assertFalse(rule([x + 1e-4 * (k == i) for k, x in enumerate(gave)]), (name, i))
            self.assertFalse(rule(gave, directed=False), name)
            # the exact equation: only `right` solves it
            into = [[sum(w for u, v, w in edges if (u, v) == (a, b)) for a in range(n)] for b in range(n)]
            off = [max(abs(sum(row[a] * x[a] for a in range(n)) - 2 * x[b]) for b, row in enumerate(into)) for x in (gave, right)]
            self.assertEqual((off[0] > 0.6, off[1]), (True, 0), name)

    def test_the_pairs_of_the_two_entries(self):
        from fuzz.tests.test_triage import committed_rows
        for entry, n, edges, gave, right in (("eigenvector_weighted", 10, self.MESSY, self.GAVE, self.RIGHT),
                                             ("eigenvector", 6, [(*e, 1) for e in self.PAIRS], [1, 1, 0, 0, 0.25, 0], [0, 0, 0, 0, 1, 1])):
            tags = ("loops", "not_strongly_connected", "weighted")
            for tool, want in (gave, "known"), ([1.0 * (v == n - 2) for v in range(n)], "unknown"):
                rows = committed_rows(entry, {"definition": [float(x) for x in right], "pyigraph": [float(x) for x in tool]},
                                      edges, n, None, True, tags)
                self.assertEqual([(r["outcome"], r["status"]) for r in rows], [("differs", want)], (entry, tool))

    def test_only_one_block_of_two(self):
        apart = [e for e in self.MESSY if e[:2] != (9, 1)]              # no way from node 4 to node 1: two eigenvectors
        lighter = [(u, v, 1 if (u, v) == (4, 4) else w) for u, v, w in self.MESSY]          # the eigenvalue is there once
        for edges in apart, lighter:
            self.assertFalse(holds("second_vector_of_a_block_weighted", 10, edges, [(x,) for x in self.GAVE], [(x,) for x in self.RIGHT], True))


class Mappings(unittest.TestCase):
    ARCS = [(4, 0), (4, 5), (3, 7), (3, 0), (5, 6), (2, 5), (7, 2), (1, 5), (4, 8), (0, 7), (7, 6), (6, 4), (1, 1), (0, 4), (3, 1), (2, 2), (8, 2),
            (3, 4), (5, 0), (8, 0), (6, 7), (5, 8), (8, 7), (0, 5), (6, 0), (4, 6), (2, 7), (6, 5), (4, 3), (0, 8), (8, 5), (1, 3), (0, 3), (4, 2),
            (6, 2), (7, 0), (0, 6), (2, 8), (3, 8), (5, 7), (2, 6), (8, 4), (7, 5), (5, 4), (7, 8), (5, 1), (2, 4), (7, 3), (5, 2), (8, 3)]

    def test_a_network_of_nine_nodes(self):
        """s082_mutual of seed 20270124777: two of the 9! permutations carry the arcs to the copy, and VF2++ gives one (F119)."""
        edges = [(*a, 1.0) for a in self.ARCS]
        self.assertTrue(holds("fewer_mappings", 9, edges, [(1.0, 1.0)], [(2.0, 1.0)], True))
        for t, o in (((2.0, 1.0), (1.0, 1.0)), ((1.0, 1.0), (3.0, 1.0)), ((1.0, 0.0), (2.0, 1.0)), ((3.0, 1.0), (2.0, 1.0))):
            self.assertFalse(holds("fewer_mappings", 9, edges, [t], [o], True), (t, o))
        plain = [e for e in edges if e[0] != e[1]]
        self.assertFalse(holds("fewer_mappings", 9, plain, [(1.0, 1.0)], [(4.0, 1.0)], True))        # no loop, no F119

    MESSY = [(9, 1), (6, 5), (6, 8), (1, 1), (0, 5), (2, 2), (2, 8), (0, 6), (4, 2), (9, 3), (4, 4), (2, 6), (2, 9), (1, 3), (2, 5), (0, 8)]

    def test_one_of_two_on_ten_nodes(self):
        """s049_messy of seed 20270207111: VF2++ gives one of the two maps in this order of the edges. The definition has no
        value on ten nodes; the cause counts the maps, which is the third side."""
        from fuzz.tests.test_triage import committed_rows
        edges = [(*a, 1.0) for a in self.MESSY]
        self.assertEqual(causes._reversals(10, tuple(self.MESSY), False), 2)
        there, back = nx.DiGraph(), nx.DiGraph()
        for g, arcs in (there, self.MESSY), (back, [(9 - u, 9 - v) for u, v in self.MESSY[::-1]]):       # as the script builds it
            g.add_nodes_from(range(10))
            g.add_edges_from(arcs)
        self.assertEqual(len(list(nx.vf2pp_all_isomorphisms(there, back))), 1)
        self.assertTrue(causes.computes_other(["fewer_mappings"]) and causes.computes_other(["fewer_mappings_labels"]))
        for t, o, want in (((1.0, 1.0), (2.0, 1.0), True), ((0.0, 0.0), (2.0, 1.0), True), ((1.0, 1.0), (3.0, 1.0), False),
                           ((2.0, 1.0), (1.0, 1.0), False), ((0.0, 1.0), (2.0, 1.0), False)):
            self.assertEqual(holds("fewer_mappings", 10, edges, [t], [o], True), want, (t, o))
        for t, o, want in ((1.0, 1.0), (2.0, 1.0), "known"), ((1.0, 1.0), (3.0, 1.0), "unknown"), ((2.0, 1.0), (1.0, 1.0), "unknown"):
            rows = committed_rows("vf2pp_iso", {"networkx": [t], "nauty": [o]}, edges, 10, None, True, ("loops", "weighted"))
            self.assertEqual([(r["outcome"], r["status"]) for r in rows], [("differs", want)], (t, o))

    def test_the_count_stops(self):
        every = tuple((u, v) for u in range(12) for v in range(12))
        self.assertEqual(causes._reversals(12, every, False), 5000)                 # the entry's cap
        ring = tuple((i, (i + 1) % 400) for i in range(400))
        self.assertIn(causes._reversals(400, ring, False), (None, 400))


class Divisions(unittest.TestCase):
    # 2 7 8 9 3 and five isolates: 2 8 9 and 3 7 (modularity 1/9), or the five nodes together (0)
    HOUSE = [(2, 7, 1.0), (2, 8, 1.0), (2, 9, 2.0), (7, 3, 1.0), (8, 9, 2.0), (9, 3, 2.0)]

    def test_the_spread_of_tied_runs(self):
        edges = saved("girvan_newman--networkx--3eca365a")
        self.assertAlmostEqual(causes.derived("tied_division_spread", 8, edges, False), 1 / 81, 9)
        self.assertEqual(causes.derived("tied_division_spread", 3, [(0, 1, 1.0), (1, 2, 1.0), (0, 2, 1.0)], False), 0)
        self.assertTrue(holds("division_of_tied_edges", 8, edges, [(0.0,)], [(1 / 81,)]))
        self.assertFalse(holds("division_of_tied_edges", 8, edges, [(0.006,)], [(1 / 81,)]))

    MANY = [(u, v, 1.0) for u, v in itertools.combinations(range(9), 2)]

    def test_above_the_limit_a_pair_is_held_to_what_every_run_has(self):
        """On this network of 20 nodes NetworkX, igraph and the definition agree."""
        fixture = ROOT / "harness" / "fixtures" / "multi_loops_und" / "edges.csv"
        with fixture.open() as f:
            edges = [(int(r["from"]), int(r["to"]), 1.0) for r in csv.DictReader(f)]
        c = causes.Case(20, edges, False, [], [])
        self.assertTrue(causes.GIVES_UP["division_of_tied_edges"](c))
        right, m = 0.22802457466918713, len(causes._simple(c))
        step = 1 / (4 * m * m)
        self.assertTrue(holds("division_of_tied_edges", 20, edges, [(right + step,)], [(right,)]))   # what another run might give
        for bad in (0.2382, right + 0.01, right + step / 2, right / 2, -right, 1.0, math.nan, right * (1 + 1e-6)):
            self.assertFalse(holds("division_of_tied_edges", 20, edges, [(bad,)], [(right,)]), bad)
            self.assertFalse(holds("division_of_tied_edges", 20, edges, [(right,)], [(bad,)]), bad)

    def test_partitions_above_the_limit(self):
        parts = [(float(x),) for x in causes.a_run(9, tuple(e[:2] for e in self.MANY), 3)[-1]]
        self.assertTrue(causes.GIVES_UP["division_into_three"](causes.Case(9, self.MANY, False, [], [])))
        self.assertTrue(holds("division_into_three", 9, self.MANY, parts, parts))
        for bad in ([(0.0,)] * 9, [(float(v),) for v in range(9)], [(float(v % 2),) for v in range(9)], parts[:-1]):
            self.assertFalse(holds("division_into_three", 9, self.MANY, bad, parts))
        # two squares joined by a path of three ties: the middle ties go first, whichever of a square's goes next
        squares = [(0, 1), (1, 2), (2, 3), (3, 0), (3, 4), (4, 5), (5, 6), (6, 7), (7, 5)]
        c = causes.Case(8, [(u, v, 1.0) for u, v in squares], False, [], [])
        levels, over = causes._forced_levels(c, 0)
        self.assertFalse(over)
        for q, best in causes._divisions(8, tuple(sorted(causes._simple(c))), 0):
            self.assertFalse(causes._modularity_of_no_division(c, float(q)))
            self.assertFalse(any(causes._of_no_division(c, p, 0) for p in best))
        apart = causes._labels([0, 1, 0, 1, 2, 3, 3, 3])                    # 0 and 2 are not tied
        self.assertTrue(causes._of_no_division(c, apart, 0))

    def test_every_partition_of_the_highest_modularity_of_a_run(self):
        """s060_gnm of seed 20270110222: three groups and then five at 17/126; between them one at 0.1032."""
        edges = [(u, v, 1.0) for u, v in (
            (7, 9), (1, 2), (7, 4), (6, 7), (9, 10), (8, 3), (8, 7), (9, 4), (10, 1), (7, 1), (6, 0), (8, 1), (0, 9), (2, 10),
            (1, 9), (4, 6), (8, 2), (10, 6), (3, 2), (6, 5), (6, 3))]
        first, second, lower, outside = ([(float(x),) for x in p] for p in (
            (0, 0, 1, 1, 0, 2, 0, 0, 1, 0, 0), (0, 1, 2, 2, 3, 4, 3, 3, 2, 1, 1), (0, 1, 2, 2, 1, 3, 1, 1, 2, 1, 1),
            (0, 1, 1, 0, 2, 0, 0, 2, 1, 2, 2)))
        for a, b in ((first, second), (second, first)):
            self.assertTrue(holds("division_of_tied_edges", 11, edges, a, b))
        for good in (first, second):
            for bad in (lower, outside):
                self.assertFalse(holds("division_of_tied_edges", 11, edges, bad, good))
                self.assertFalse(holds("division_of_tied_edges", 11, edges, good, bad))

    def test_rows_of_stable_divisions(self):
        two, one = (1 / 9, 7.0), (0.0, 6.0)
        self.assertTrue(holds("stable_divisions", 10, self.HOUSE, [two, one, one], [two, two, one]))
        # 3 | 7 | 2 8 9 has modularity 0 as well, but 3 and 7 gain by joining; 2 8 | 3 7 | 9 loses 1/72
        for bad in ((0.0, 8.0), (-1 / 72, 8.0), (1 / 9, 6.0), (0.05, 7.0)):
            self.assertFalse(holds("stable_divisions", 10, self.HOUSE, [two, bad, one], [two, two, one]), bad)
        self.assertFalse(holds("stable_divisions", 10, self.HOUSE, [two] * 3, [two] * 3))
        self.assertFalse(holds("stable_divisions", 10, [*self.HOUSE, (0, 0, 1.0)], [two, one, one], [two, two, one]))

    def test_networkx_s_iteration_seed_by_seed(self):
        g = nx.gnm_random_graph(24, 60, seed=5)
        edges = tuple((u, v, 1) for u, v in g.edges())
        g = nx.Graph()
        g.add_nodes_from(range(24))
        g.add_edges_from(e[:2] for e in edges)
        for metric, gamma in (("cpm", 0.1), ("modularity", 1.0)):
            for seed in range(40):
                want = nx.community.leiden_communities(g, weight=None, resolution=gamma, seed=seed, metric=metric)
                lab = leiden_runs._one_iteration(24, edges, (metric, gamma), seed)
                got = {frozenset(v for v in range(24) if lab[v] == x) for x in lab}
                self.assertEqual(got, {frozenset(c) for c in want}, (metric, seed))

    def test_one_iteration_of_the_modularity(self):
        """s081_bipartite of seed 20270102444: the libraries that iterate reach one division on every seed."""
        edges = [(0, 11), (1, 9), (1, 10), (2, 8), (2, 10), (2, 11), (3, 8), (3, 9), (3, 10), (3, 11), (4, 8), (4, 9), (4, 10), (4, 11),
                 (5, 8), (5, 9), (5, 11), (6, 9), (6, 10), (7, 9), (7, 10)]
        plain = tuple((u, v, 1) for u, v in edges)
        tool = list(leiden_runs.networkx_rows(12, plain, ("modularity", 1.0), 40))
        best = (94 / 441, 2.0)
        name = "one_iteration_of_leiden_modularity"
        self.assertTrue(holds(name, 12, [(*e, 1.0) for e in edges], tool, [best] * 40))
        self.assertTrue(holds(name, 12, [(*e, 2.0) for e in edges], tool, [best] * 40))       # the weights are not read
        for t, o in (([best] * 40, tool), ([*tool[:-1], (0.0, 1.0)], [best] * 40), (tool[::-1], [best] * 40), (tool, [(0.25, 2.0)] * 40),
                     (tool, [*[best] * 39, (1 / 6, 2.0)])):
            self.assertFalse(holds(name, 12, [(*e, 1.0) for e in edges], t, o))

    def test_one_iteration_and_no_other(self):
        ring = tuple((i, (i + 1) % 30, 1) for i in range(30))
        edges = [(u, v, 1.0) for u, v, _w in ring]
        tool = list(leiden_runs.networkx_rows(30, ring, ("cpm", 0.1), 12))
        other = [(leiden_runs.quality(30, ring, [v // 5 for v in range(30)], ("cpm", 0.1)), 6.0)] * 12
        self.assertGreater(other[0][0], sum(q for q, _k in tool) / 12)
        self.assertTrue(holds("one_iteration_of_leiden", 30, edges, tool, other))
        self.assertFalse(holds("one_iteration_of_leiden", 30, edges, other, tool))
        self.assertFalse(holds("one_iteration_of_leiden", 30, edges, [(tool[0][0], tool[0][1] + 1), *tool[1:]], other))
        self.assertFalse(holds("one_iteration_of_leiden", 30, edges, [tool[-1], *tool[1:-1], (tool[0][0] - 0.01, tool[0][1])], other))


    def test_one_iteration_with_the_higher_mean(self):
        """m005_gnp_sparse of seed 20270124777: NetworkX's one iteration ends at 0.5542 on 4 of 200 seeds, a division that
        a further iteration improves, and yet more often at the better of the two stable ones than python-igraph."""
        pairs = [(1, 9), (11, 3), (15, 3), (17, 3), (3, 22), (11, 5), (10, 6), (12, 6), (6, 15), (18, 6), (19, 7), (9, 12)]
        edges, name = [(*e, 1.0) for e in pairs], "one_iteration_beside_stable"
        tool = list(leiden_runs.networkx_rows(23, tuple((*e, 1) for e in pairs), ("cpm", 0.1), 200))
        low, high, short = (0.5625, 12.0), (0.5708333333333333, 13.0), (0.5541666666666667, 13.0)
        other = [low] * 140 + [high] * 60
        self.assertGreater(sum(q for q, _k in tool), sum(q for q, _k in other))
        self.assertTrue(holds(name, 23, edges, tool, other))
        self.assertFalse(holds(name, 23, edges, tool, [short, *other[1:]]))      # the other side is not stable either
        self.assertFalse(holds(name, 23, edges, other, tool))
        self.assertFalse(holds(name, 23, edges, [low, *tool[1:-1], high] if tool[0] != low else [high, *tool[1:]], other))


class Vectors(unittest.TestCase):
    def test_hits_stopped_at_a_mixture(self):
        import numpy as np
        edges = saved("nxp_hits--networkx--6889151b")
        g = nx.MultiGraph()
        g.add_nodes_from(range(70))
        g.add_edges_from(e[:2] for e in edges)
        a = np.zeros((70, 70))
        for u, v, _w in edges:
            a[u, v] += 1
            a[v, u] += u != v
        hubs, auth = nx.hits(g)
        tool = [hubs[v] for v in range(70)] + [auth[v] for v in range(70)]
        x = np.abs(np.linalg.eigh(a)[1][:, -1])
        right = [*(x / x.sum())] * 2
        self.assertTrue(holds("hits_stopped_between_sums", 70, edges, tool, right))
        self.assertFalse(holds("hits_stopped_between_sums", 70, edges, right, tool))
        self.assertFalse(holds("hits_stopped_between_sums", 70, edges, [tool[0] + 1e-6, *tool[1:]], right))

    def test_a_cell_that_is_exactly_nothing(self):
        loops = [(0, 0, 0.000100845), (0, 0, 434944.0)]
        room = causes.derived("modularity_matrix_digits", 1, loops, False)
        self.assertTrue(2.0 ** -34 < room < 1e-8, room)
        self.assertTrue(math.isfinite(room))
        self.assertTrue(holds("modularity_in_doubles", 1, loops, [2.0 ** -34], [0.0]))
        self.assertFalse(holds("modularity_in_doubles", 1, loops, [1e-9], [0.0]))


class Bounds(unittest.TestCase):
    """Part of O9, O11, O12, O31 and O41 that bounds a difference: a value just inside is known, one just outside is not."""

    def test_a_length_shortened_at_the_head_of_the_list(self):
        """O12, F094: 0 - 1 (2), 0 - 2 (3), 0 - 3 (1), 1 - 2 (5), 1 - 3 (5), 2 - 3 (1). The one shortest path
        from 1 to 2 goes over 0 and 3, so these two carry it and one more pair each, both ways: load 4. The first row is what
        sna 2.7.2 gives."""
        edges = [(0, 1, 2.0), (0, 2, 3.0), (0, 3, 1.0), (1, 2, 5.0), (1, 3, 5.0), (2, 3, 1.0)]
        sna, right = [7.0, 1.0, 2.0, 7.0], causes._load(4, False, edges)
        self.assertEqual(right, [4.0, 0.0, 0.0, 4.0])
        self.assertEqual(causes._sna_load(4, False, edges), sna)
        rows = lambda x: [(v,) for v in x]  # noqa: E731
        self.assertTrue(holds("loads_of_sna", 4, edges, rows(sna), rows(right)))
        room = causes.derived("sna_load_gap", 4, edges, False)
        self.assertTrue(3 <= room <= 3 + 1e-7)
        for t, o in (([7.0, 1.0, 2.0, 7.00001], right), (right, right), ([7.0, 1.0, 2.0, 4.0], right), (sna, [4.0, 0.0, 0.0, 4.1])):
            self.assertFalse(holds("loads_of_sna", 4, edges, rows(t), rows(o)), (t, o))
        self.assertEqual(causes._sna_load(3, True, [(1, 0, 3.0)]), [-1.0, -1.0, 0.0])              # F101

    def test_shifted_weights(self):
        for name, sign in (("lightest_of_shifted_weights", 1), ("heaviest_of_shifted_weights", -1)):
            arcs = [(0, 1, 0.001), (1, 2, 1e6), (0, 2, 1e6 + sign)]
            f = nx.minimum_spanning_arborescence if sign > 0 else nx.maximum_spanning_arborescence
            g = nx.DiGraph()
            g.add_weighted_edges_from(arcs)
            tool, right = f(g).size(weight="weight"), 1e6 + 0.001
            self.assertNotEqual(tool, right)
            room = causes.derived("shifted_weight_digits", 3, arcs, True)
            self.assertTrue(abs(tool - right) < room < 1e-8)
            self.assertTrue(holds(name, 3, arcs, [(tool,)], [(right,)]))
            for t, o in ((right + 1.01 * room, right), (right, right + 1), (tool + 1e-5, right), (1e6 + sign, right)):
                self.assertFalse(holds(name, 3, arcs, [(t,)], [(o,)]), (t, o))
        # the room is that of the arcs chosen: an arc of -1e12 which is not among them adds none
        arcs = [(0, 1, 3.5), (1, 2, 0.001), (0, 2, -1e12)]
        least, most, room = causes._shifted_arborescence(causes.Case(3, arcs, True, [], []), True)
        self.assertEqual((least, most), (3.5009765625, 3.5009765625))
        self.assertLess(room, 1e-14)
        for t, want in ((3.5009765625, True), (3.5009, False), (3.4945, False), (3.5076, False)):
            self.assertIs(holds("heaviest_of_shifted_weights", 3, arcs, [(t,)], [(3.501,)], True), want, t)

    def test_the_residue_of_a_coefficient_that_is_nothing(self):
        star = [(3, 1, 1.0), (2, 1, 0.0), (4, 1, 1.0), (6, 1, 1.0), (5, 1, 1.0), (0, 1, 3.0)]
        most = causes._residue_most([(x, 7.0) for x in (1, 0, 1, 1, 1, 3)], 4)
        self.assertTrue(1.1739709930991162e-08 < most < 5e-7, most)
        for t, want in ((1.1739709930991162e-08, True), (0.99 * most, False), (1.01 * most, False), (-1.1739709930991162e-08, False),
                        (0.99 * 1.1739709930991162e-08, False), (0.0, False), (math.inf, False)):
            self.assertIs(holds("strength_variance_zero", 7, star, [(t,)], [(math.nan,)], True), want, t)
        self.assertFalse(holds("strength_variance_zero", 7, star, [(1e-8,)], [(0.0,)], True))

    def test_a_vector_turned_the_wrong_way_has_as_many_residues_as_scores(self):
        # hubs 3 and 4 (score 1/2 each, three arcs to 2 each); 0 and 1 have an arc out as well
        arcs = [(3, 2, 3.0), (4, 2, 3.0), (0, 1, 1.0), (1, 0, 1.0)]
        many = [(u, v, 1.0) for u, v, w in arcs for _ in range(int(w))]
        right = [(0.0,), (0.0,), (0.0,), (0.5,), (0.5,)]
        two, one = [(0.3,), (0.7,), (0.0,), (0.0,), (0.0,)], [(0.0,), (1.0,), (0.0,), (0.0,), (0.0,)]
        self.assertTrue(holds("few_scores_above_zero", 5, many, two, right, True))
        self.assertFalse(holds("few_scores_above_zero", 5, many, one, right, True))
        for low, due in ((-7e-17, True), (-5 * 2.0 ** -53, True), (-6 * 2.0 ** -53, False), (-1e-12, False)):     # graph-tool's rounding of 0
            self.assertIs(holds("few_scores_above_zero", 5, many, two, [(low,), *right[1:]], True), due, low)
        self.assertFalse(holds("few_scores_above_zero", 5, many, [(0.3,), (0.700002,), (0.0,), (0.0,), (0.0,)], right, True))

    def test_communicability_where_the_exponential_decides(self):
        from fuzz import triage
        from fuzz.tests.test_triage import committed
        ring = [(i, (i + 1) % 32, 1.0) for i in range(32)]
        room = triage.cmod.communicability_rounding(32, False, ring)
        self.assertTrue(0.08 < room < 0.09, room)               # a key allows it for the tool, once
        right = causes._communicability_betweenness(causes.Case(32, ring, False, [], []))
        for off, wrong, want in ((0.98 * room, 0, "known"), (1.02 * room, 0, "unknown"), (-1.02 * room, 0, "unknown"),
                                 (0.5 * room, 1e-6, "unknown")):        # the definition has no share in it
            got = committed("cx_cbc", {"definition": [x + wrong for x in right], "networkx": [x + off for x in right]}, ring, 32)
            self.assertEqual(set(got.values()), {want}, (off, wrong))

    def test_the_definition_is_held_where_no_bound_holds_a_tool(self):
        """O9 on a path of 170 nodes: 1 / 169! is no number of double precision, and the value keeps its digits. A constant,
        another normalization, two values exchanged or a NaN on the side of the definition is no rounding of the tool."""
        from fuzz.tests.test_triage import committed
        n, path = 170, [(i, i + 1, 1.0) for i in range(169)]
        self.assertEqual(causes.communicability_rounding(n, False, path), math.inf)
        right = causes._communicability_betweenness(causes.Case(n, path, False, [], []))
        self.assertEqual((right[0], right[1]), (right[-1], right[-2]))
        self.assertAlmostEqual(right[1], 2 * 168 / (169 * 168), 3)      # nearly every walk from node 0 or to it passes node 1
        self.assertLess(right[0], 1e-2)
        for wrong in (None, [math.fsum(right) / n] * n, [x * n / (n - 1) for x in right], [right[1], right[0], *right[2:]],
                      [math.nan, *right[1:]]):
            got = committed("cx_cbc", {"definition": wrong or right, "networkx": [0.3] * n}, path, n)
            self.assertEqual(set(got.values()), {"unknown" if wrong else "known"})

    def test_the_current_of_loops_with_the_rounding_the_weights_leave(self):
        """s215_sbm of seed 20261231232: weights from 2.3e-5 to 2.5e5 and a loop of 30.5 at node 9. NetworkX is the exact
        value with the current of the loops, node 0 grounded, 4273 at node 9; the rounding its solve may leave there is 4.42.
        On a triangle nothing but 1e-8 is left."""
        edges, true, tool = LOOPS_AND_WEIGHTS

        def held(e, t, o):
            return causes.holds("loops_carry_current_weighted", len(o), e, False, [(x,) for x in t], [(x,) for x in o], 0, 0)
        added, room = causes._loop_current(11, tuple(edges))
        self.assertTrue(held(edges, tool, true))
        self.assertTrue(4 < room[0, 9] < 5)
        for share, right in ((0.99, True), (1.01, False), (-1.01, False)):
            t = [a + b for a, b in zip(true, added[0])]
            t[9] += share * room[0, 9]
            self.assertEqual(held(edges, t, true), right)
        ring = [(0, 1, 1.0), (1, 2, 1.0), (0, 2, 1.0), (0, 0, 1.0)]
        added, room = causes._loop_current(3, tuple(ring))
        self.assertLess(room.max(), 1e-12)
        base = [1 / 3] * 3
        for off, right in ((0.0, True), (0.9e-8, True), (1e-7, False)):
            self.assertEqual(held(ring, [base[0] + added[1, 0] + off] + base[1:], base), right)

    def test_the_prominent_group_by_networkx_can_be_another(self):
        """s070_isolates of seed 20261231232, nine nodes, one an isolate: after 4 and 2 the greedy search adds 6 (its share
        8.58 by exact counting), NetworkX 7, whose share its update leaves at 10.25 where 8.42 is right."""
        arcs = [(2, 3), (2, 1), (2, 8), (2, 7), (2, 6), (2, 0), (3, 2), (3, 1), (3, 4), (3, 6), (1, 7), (4, 2), (4, 3), (4, 1),
                (4, 8), (4, 0), (8, 2), (8, 1), (8, 4), (7, 1), (7, 4), (7, 6), (6, 3), (6, 1), (6, 4), (6, 7), (0, 2), (0, 3),
                (0, 7), (0, 6)]
        edges = [(a, b, 1.0) for a, b in arcs]

        def held(t, o):
            row = [[(x[0],), tuple(x[1:])] for x in (t, o)]
            return causes.holds("group_updated_twice", 9, edges, True, *row, 0, 0)
        case = causes.Case(9, edges, True, [], [])
        value, other = (causes._group_share(case, g, False, False) / 30 for g in ([4, 2, 6], [4, 2, 7]))
        self.assertAlmostEqual(value, 0.42, delta=0.005)
        true, tool = (value, 4, 2, 6), (0.48, 4, 2, 7)
        self.assertTrue(held(tool, true))
        for t, o in ((true, true), (tool[:1] + true[1:], true), (true[:1] + tool[1:], true), ((0.49, 4, 2, 7), true),
                     ((0.48, 4, 2, 1), true), (tool, tool), (tool, (other, 4, 2, 7)), (tool, (value + 1e-3, 4, 2, 6)),
                     ((0.48, 4, 2, 7.5), true), (tool, (value, 4, 2, 6.5)), ((0.48, 4, 2, 9), true),
                     (tool, (value, 4, 2, 6.06)), (tool, (value, 4, 2, math.nan)), ((0.48, 4, 2, 7.07), true)):
            self.assertFalse(held(t, o), (t, o))


class NamesInLists(unittest.TestCase):
    """Rules that judge lists of names: each side is held to what its names stand for, one wrong name in either is refused."""

    def test_a_cut_tie_lost(self):
        """0.1 + 0.2 = 0.3 in decimals and not in doubles: 0 - 1, 0 - 2 against 3 - 4, by way of 3."""
        edges = [(0, 1, 0.1), (0, 2, 0.2), (1, 3, 0.7), (2, 3, 0.7), (3, 4, 0.3)]
        small, large = [1, 0, 0, 0, 0], [1, 1, 1, 1, 0]
        held = lambda name, t, o: causes.holds(name, 5, edges, False, t, o)  # noqa: E731
        self.assertTrue(held("cut_tie_lost", small, large))
        self.assertTrue(held("cut_tie_lost_smallest", large, small))
        self.assertFalse(held("cut_tie_lost_smallest", large, [1, 0, 1, 0, 0]))
        for i in range(5):
            for name, t, o in (("cut_tie_lost", small, large), ("cut_tie_lost_smallest", large, small)):
                flip = lambda v: [1 - x if j == i else x for j, x in enumerate(v)]  # noqa: E731,B023
                self.assertFalse(held(name, flip(t), o), (name, i))
                self.assertFalse(held(name, t, flip(o)), (name, i))

    def test_a_third_path_can_be_missed_only_where_a_choice_of_paths_misses_it(self):
        """Between 0 and 1 of four nodes all joined every choice finds the three; in the second network the shortest path
        through 2 and 5 takes an edge of each of two others."""
        k4 = [(0, 1, 1.0), (0, 2, 1.0), (0, 3, 1.0), (1, 2, 1.0), (1, 3, 1.0), (2, 3, 1.0)]
        right = [(1.0, 1.0)] * 6
        self.assertFalse(causes.holds("locally_connected_any_length", 4, k4, False, [(1.0, 0.0)] + right[1:], right))
        self.assertFalse(causes._third_path_missed([[1, 2, 3], [0, 2, 3], [0, 1, 3], [0, 1, 2]], 0, 1))
        pairs = [(0, 1), (0, 2), (2, 5), (5, 1), (2, 6), (6, 7), (7, 8), (8, 1), (0, 3), (3, 4), (4, 9), (9, 5)]
        adj = [sorted({b for a, b in pairs if a == v} | {a for a, b in pairs if b == v}) for v in range(10)]
        self.assertTrue(causes._third_path_missed(adj, 0, 1))
        self.assertFalse(causes._third_path_missed(adj, 0, 1, budget=0))

    def test_a_hash_is_equal_or_wrong(self):
        """A digest one off in one of its nine numbers, which nine digits would let pass."""
        edges = [(0, 1, 1.0), (1, 2, 1.0), (2, 3, 1.0), (0, 3, 1.0), (1, 3, 1.0), (1, 3, 1.0)]
        t, o = causes._digest([(1, 3), (0, 1, 2, 3)]), causes._digest([(1, 3)])
        self.assertTrue(causes.holds("chord_beside_start_digest", 4, edges, False, t, o))
        for i in range(9):
            self.assertFalse(causes.holds("chord_beside_start_digest", 4, edges, False, [x + (j == i) for j, x in enumerate(t)], o))
            self.assertFalse(causes.holds("chord_beside_start_digest", 4, edges, False, t, [x + (j == i) for j, x in enumerate(o)]))


class OtherSide(unittest.TestCase):
    """The rules that hold the side a key does not blame to its right value (a triangle 0, 1, 2 with a tail 3 and a loop
    at 0), beside a tool that reads the loop twice."""
    EDGES = [(0, 1, 1.0), (1, 2, 2.0), (0, 2, 1.0), (2, 3, 1.0), (0, 0, 2.0)]

    def held(self, name, right):
        self.assertTrue(causes.holds(name, 4, self.EDGES, False, [9.0], right, 2e-9, 2e-11))
        for i in range(len(right)):
            for wrong in (right[i] + 1e-4, -right[i] - 1.0, float("nan")):
                self.assertFalse(causes.holds(name, 4, self.EDGES, False, [9.0], [*right[:i], wrong, *right[i + 1:]], 2e-9, 2e-11))
        self.assertFalse(causes.holds(name, 4, self.EDGES, False, [9.0], [], 2e-9, 2e-11))

    def test_modularity(self):
        a, k = [[2, 1, 1, 0], [1, 0, 2, 0], [1, 2, 0, 1], [0, 0, 1, 0]], [4, 3, 4, 1]       # sum 12
        self.held("other_is_modularity", [a[u][v] - k[u] * k[v] / 12 for u in range(4) for v in range(4)])

    def test_kemeny(self):
        # sum over the pairs of d_i d_j R_ij / sum d; R of the triangle with conductances 1, 2, 1: 3/5, 3/5, 2/5
        r = {(0, 1): 0.6, (0, 2): 0.6, (1, 2): 0.4, (0, 3): 1.6, (1, 3): 1.4, (2, 3): 1.0}
        d = [4, 3, 4, 1]
        self.held("other_is_kemeny", [sum(d[i] * d[j] * x for (i, j), x in r.items()) / 12])

    def test_communicability_betweenness(self):
        # by the eigenvectors of A, a network small enough for them
        import numpy as np
        a = np.array([[1.0, 1, 1, 0], [1, 0, 1, 0], [1, 1, 0, 1], [0, 0, 1, 0]])

        def exponential(m):
            w, v = np.linalg.eigh(m)
            return (v * np.exp(w)) @ v.T
        g, right = exponential(a), []
        for r in range(4):
            m = a.copy()
            m[r] = m[:, r] = 0
            h = exponential(m)
            right.append(float(sum(1 - h[p, q] / g[p, q] for p in range(4) for q in range(4) if len({p, q, r}) == 3)) / 6)
        self.held("other_is_communicability_betweenness", right)

    def test_communicability_betweenness_the_long_way_round(self):
        """A ring of 190 nodes: without the node between them two neighbours of it are 188 steps apart, 2! / 188! of the walks'
        weight, which is 0 in double precision, and the sum was carried on until it gave up (seed 20270131444). The value
        from the modified Bessel functions I_k(2) in 60 digits, of the ring and of the path that is left."""
        import math
        from decimal import Decimal, localcontext
        n = 190
        with localcontext() as ctx:
            ctx.prec = 60
            bessel = [sum(1 / Decimal(math.factorial(m) * math.factorial(m + k)) for m in range(40)) for k in range(2 * n + 1)]
            ring = [bessel[d] + bessel[n - d] for d in range(n)]
            total = sum(1 - (bessel[abs(p - q)] - bessel[p + q] - bessel[2 * n - p - q]) / ring[abs(p - q)]
                        for p in range(1, n) for q in range(1, n) if p != q)
            right = float(total / ((n - 1) * (n - 2)))
        got = causes._communicability_betweenness(causes.Case(n, [(i, (i + 1) % n, 1.0) for i in range(n)], False, [], []))
        self.assertLess(max(abs(x - right) for x in got), 1e-15)


class OneIterationAmongStable(unittest.TestCase):
    """NetworkX's one iteration that ends in stable divisions only (fuzz.md, C34): a tree of 8 nodes."""
    TREE = [(2, 0, 1.0), (1, 2, 1.0), (3, 2, 1.0), (4, 2, 1.0), (7, 4, 1.0), (6, 7, 1.0), (5, 3, 1.0)]

    def test_the_tree(self):
        name, tree = "one_iteration_among_stable", self.TREE
        nx_ = [tuple(r) for r in leiden_runs.networkx_rows(8, tuple((u, v, 1) for u, v, _w in tree), ("cpm", 0.1), 200)]
        best, less = max(nx_), min(nx_)
        self.assertEqual((round(best[0], 4), round(less[0], 4), nx_.count(less)), (0.6143, 0.5714, 36))
        igraph = [best] * 197 + [less] * 3
        self.assertTrue(holds(name, 8, tree, nx_, igraph))
        self.assertTrue(holds(name, 8, tree, igraph, nx_))
        one = nx_.index(less)
        off = [*nx_[:one], best, *nx_[one + 1:]]
        self.assertFalse(holds(name, 8, tree, off, igraph))                                   # one seed is off
        self.assertFalse(holds(name, 8, tree, nx_[::-1], igraph))                             # the same law, other seeds
        self.assertFalse(holds(name, 8, tree, nx_, [best] * 199 + [(0.5, 3.0)]))              # no stable division has it

    def test_the_other_side_by_itself(self):
        name, tree = "one_iteration_short_of_stable", self.TREE
        nx_ = [tuple(r) for r in leiden_runs.networkx_rows(8, tuple((u, v, 1) for u, v, _w in tree), ("cpm", 0.1), 200)]
        best = max(nx_)
        self.assertTrue(holds(name, 8, tree, nx_, [best] * 200))
        self.assertFalse(holds(name, 8, tree, [best] * 200, nx_))                            # the sides exchanged
        self.assertFalse(holds(name, 8, tree, nx_, [best] * 199 + [(0.5, 3.0)]))              # no stable division has it


class StopByRounding(unittest.TestCase):
    """NetworKit's iteration with large weights (fuzz.md, H22): seed 20270104666, s036_isolates."""
    EDGES = [(5, 2, 7.06675), (2, 0, 29061.3), (2, 8, 98.6642), (5, 4, 5.77587e-06), (8, 4, 0.0412646), (0, 5, 250.996),
             (5, 8, 0.693961), (0, 8, 910836.0)]
    TOOL = [1, 0, 0.031730234203094086, 0, 4.5257864984533464e-08, 0.00027412161059562923, 0, 0, 0.99109726036246326]

    def test_the_step(self):
        import numpy as np
        a = np.zeros((9, 9))
        for u, v, w in self.EDGES:
            a[u, v] = a[v, u] = w
        right = np.abs(np.linalg.eigh(a)[1][:, -1])
        rows = lambda x: [(float(v),) for v in x]          # noqa: E731
        right, tool = rows(right / right.max()), self.TOOL
        both = lambda t, o: all(holds(n, 9, self.EDGES, rows(t), o)          # noqa: E731
                                for n in ("iterate_at_a_rounded_stop", "other_is_perron_weighted"))
        x = np.ones(9)
        for _ in range(100_000):
            x = a @ x
            x /= np.linalg.norm(x)
        self.assertTrue(both(tool, right))
        self.assertFalse(both(x / x.max(), right))                                             # an iterate long before
        self.assertFalse(both([v + 1e-9 * (i == 2) for i, v in enumerate(tool)], right))       # near one, but none
        self.assertFalse(both([r[0] for r in right], right))                                   # the eigenvector itself
        self.assertFalse(both(tool, rows(tool)))                                               # the other side is not it


class SignOfAnEigenvector(unittest.TestCase):
    """The end of a power iteration from equal numbers on a digraph with negative weights (fuzz.md, C54): s077_gnm of seed
    20270107999, values of graphblas-algorithms and of the definition."""
    EDGES = [(1, 0, -0.233176), (2, 0, -1.165077), (0, 2, 3.753143), (2, 1, -1.502294), (1, 2, -1.999633), (0, 1, 0.518825)]
    TOOL = [-0.32413705833739426, -0.83366560245205479, 0.44714296449864144]
    RIGHT = [0.32413705833739376, 0.83366560245204935, -0.44714296449865204]

    def said(self, tool, right, edges=None, directed=True):
        return holds("iteration_ends_at_the_negative", 3, edges or self.EDGES, [(v,) for v in tool], [(v,) for v in right], directed)

    def test_the_sign(self):
        self.assertTrue(self.said(self.TOOL, self.RIGHT))
        off = lambda v, i, by: [x + by * (i == k) for k, x in enumerate(v)]          # noqa: E731
        for i in range(3):
            self.assertFalse(self.said(off(self.TOOL, i, 1e-9), self.RIGHT))                   # not where the iteration stops
            self.assertFalse(self.said(self.TOOL, off(self.RIGHT, i, 1e-11)))                  # not what a solver leaves
        self.assertFalse(self.said(self.RIGHT, self.TOOL))                                     # the sides exchanged
        self.assertFalse(self.said(self.TOOL, self.TOOL))
        self.assertFalse(self.said([math.nan, *self.TOOL[1:]], self.RIGHT))
        self.assertFalse(self.said(self.TOOL, [math.nan, *self.RIGHT[1:]]))

    def test_where_the_iteration_has_the_sum_s_sign(self):
        """With arcs both ways of one weight the matrix is symmetric, and with weights above 0 the vector has one sign."""
        import numpy as np
        for edges in ([(u, v, w) for a, b, w in ((0, 1, 2.0), (1, 2, -1.0), (0, 2, 0.5)) for u, v in ((a, b), (b, a))],
                      [(u, v, abs(w)) for u, v, w in self.EDGES]):
            a = causes._matrix(causes.Case(3, edges, True, [], []), True)
            x, s, _own, _stopped = causes._signs_of_leading(a)
            self.assertEqual(s, 1.0)
            self.assertFalse(self.said(-x, x, edges))
            y = np.ones(3)
            for _ in range(500):
                y = a.T @ y + y
                y /= np.linalg.norm(y)
            self.assertLess(abs(y - x).max(), 1e-12)

    def test_the_iteration_itself(self):
        import numpy as np
        a = causes._matrix(causes.Case(3, self.EDGES, True, [], []), True)
        y = np.ones(3)
        for _ in range(500):
            y = a.T @ y + y
            y /= np.linalg.norm(y)
        self.assertTrue(self.said(y, self.RIGHT))
        self.assertAlmostEqual(causes.leading_vector_top(3, True, self.EDGES), 1.6673312049041, places=11)


class LongCycle(unittest.TestCase):
    """NetworkX finds no intersection array on a cycle of 26 or more nodes (fuzz.md, O8), and the script writes NA."""

    def test_no_answer_on_a_long_cycle(self):
        def said(n, tool, other=None, chord=()):
            d = n // 2
            right = [2.0] + [1.0] * (2 * d - 2) + [2.0 - n % 2]
            edges = [(k, (k + 1) % n, 1.0) for k in range(n)] + [(*c, 1.0) for c in chord]
            return holds("long_cycle", n, edges, tool, [(x,) for x in (right if other is None else other)])
        none = [(math.nan,)]
        self.assertTrue(said(26, none))
        self.assertTrue(said(27, none))
        self.assertFalse(said(25, none))                                    # NetworkX answers there
        self.assertFalse(said(26, none, chord=[(0, 5)]))                    # no cycle
        self.assertFalse(said(26, none, other=[2.0] + [1.0] * 25))          # another array than the cycle's
        for bad in ([(-1.0,)], [(2.0,), (1.0,)], [], none * 2):
            self.assertFalse(said(26, bad), bad)


class PairsOfEnds(unittest.TestCase):
    """The assortativity coefficient of a nearly regular network in NetworkX's sums (fuzz.md, H1)."""
    EDGES = [(u, v, 1.0) for u in range(60) for v in range(u)] + [(1, 3, 1.0), (4, 9, 1.0), (4, 11, 1.0), (6, 6, 1.0)]

    def test_both_ways_to_count(self):
        c = causes.Case(60, self.EDGES, False, [], [])
        arcs, values = causes._degree_arcs(c, step=2)
        even = causes._even_pairs(c)
        tool = causes._networkx_mixing(arcs, values)
        for name, counted in (("degree_cancellation_both_ends", arcs), ("degree_cancellation_even", even)):
            right = causes._correlation(counted)
            self.assertTrue(holds(name, 60, self.EDGES, [(tool,)], [(right,)]), name)
            self.assertTrue(holds(name, 60, self.EDGES, [(tool,)], [(causes._igraph_sums(counted),)]), name)
            self.assertFalse(holds(name, 60, self.EDGES, [(tool + 1e-10,)], [(right,)]), name)
            self.assertFalse(holds(name, 60, self.EDGES, [(tool,)], [(right + 1e-9,)]), name)


class SmallPartBesideALargeOne(unittest.TestCase):
    """e^A from one eigendecomposition (fuzz.md, H21)."""
    N = 64
    EDGES = [(u, v, 1.0) for u in range(60) for v in range(u) if (u * v) % 7 != 3] + [(61, 62, 1.0)]

    def test_the_leak_is_the_one_the_tool_shows_between_the_parts(self):
        import numpy as np
        a = np.zeros((self.N, self.N))
        for u, v, _w in self.EDGES:
            a[u, v] = a[v, u] = 1
        right = np.zeros_like(a)
        for part in (range(60), (60,), (61, 62), (63,)):
            at = np.ix_(part, part)
            w, v = np.linalg.eigh(a[at])
            right[at] = (v * np.exp(w)) @ v.T
            if len(part) == 60:
                lead, big = v[:, -1], w[-1]
        self.assertTrue(40 < big < 60)
        # the leading eigenvector with 5e-16 to 1e-15 of its length on the small parts, less than n^(1/2) roundings of the solver
        x = np.zeros(self.N)
        x[:60], x[60:] = lead, [5e-16, -7e-16, 7e-16, 1e-15]
        tool = right + math.exp(big) * (np.outer(x, x) - np.outer([*lead, 0, 0, 0, 0], [*lead, 0, 0, 0, 0]))
        leak = tool[63, 63] - 1
        self.assertTrue(1e-9 < leak)
        rows = lambda m: [tuple(map(float, r)) for r in m]          # noqa: E731
        held = lambda t, o: holds("communicability_leaks", self.N, self.EDGES, rows(t), rows(o))    # noqa: E731
        self.assertTrue(held(tool, right) and held(right, tool) and held(tool, tool))
        for i, j, by in ((63, 63, leak), (63, 63, -leak), (63, 63, 0.0063), (60, 60, 1e-9), (61, 62, 1e-6), (62, 62, 1e-10), (3, 3, 1e22)):
            wrong = tool.copy()
            wrong[i, j] += by
            self.assertFalse(held(wrong, right), (i, j, by))
            wrong = right.copy()
            wrong[i, j] += by                                       # the other side has no leak to show for it
            self.assertFalse(held(tool, wrong), (i, j, by))
        # a loop on the large part is entered once (seed 20261230500, l000_isolates): the same leak beside another right answer
        w, v = np.linalg.eigh(np.array([[a[u, t] or float(u == t == 7) for u in range(60)] for t in range(60)]))
        looped = right.copy()
        looped[:60, :60] = (v * np.exp(w)) @ v.T
        y = np.concatenate([v[:, -1], [5e-16, -7e-16, 7e-16, 1e-15]])
        flat = np.concatenate([v[:, -1], [0.0] * 4])
        leaky = looped + math.exp(w[-1]) * (np.outer(y, y) - np.outer(flat, flat))
        self.assertTrue(holds("communicability_leaks", self.N, [*self.EDGES, (7, 7, 1.0)], rows(leaky), rows(looped)))
        self.assertFalse(held(leaky, looped))
        plain = lambda o, edges=self.EDGES: holds("other_is_communicability_and_its_leak", self.N, edges, rows(tool), rows(o))     # noqa: E731
        self.assertTrue(plain(right) and plain(tool) and plain(looped, [*self.EDGES, (7, 7, 1.0)]))
        self.assertFalse(plain(looped) or plain(right * math.nan) or plain(right[:5]))
        for i, j, by in ((63, 63, 1e-8), (61, 62, -1e-6), (3, 3, 1e-6 * right[3, 3])):
            wrong = right.copy()
            wrong[i, j] += by
            self.assertFalse(plain(wrong), (i, j))
        turn = right + 0
        x[63] = 1e-12                                               # farther than rounding turns an eigenvector
        turn[:60, 63] = turn[63, :60] = math.exp(big) * lead * x[63]
        turn[63, 63] += math.exp(big) * x[63] ** 2
        self.assertFalse(held(turn, right))

    def test_a_leak_of_377_where_the_value_is_1(self):
        """The size of seed 20270110222, m000_isolates: known through its key, and one part in a million more is not."""
        import numpy as np
        edges, big = [(u, v, 1.0) for u in range(80) for v in range(u)], 79.0         # K80: the vector is 1 / sqrt(80)
        right = np.full((81, 81), (math.exp(big) - math.exp(-1)) / 80)
        right[range(80), range(80)] += math.exp(-1)
        right[80], right[:, 80] = 0, 0
        right[80, 80], x = 1, math.sqrt(377.1 / math.exp(big))
        tool = right.copy()
        tool[80, :80] = tool[:80, 80] = math.exp(big) * x / math.sqrt(80)
        tool[80, 80] += 377.1
        rows = lambda m: [tuple(map(float, r)) for r in m]          # noqa: E731
        held = lambda t, o: causes.holds("communicability_leaks", 81, edges, False, rows(t), rows(o), 1e-9, 1e-10)    # noqa: E731
        self.assertTrue(held(tool, right))
        self.assertTrue(377.1 < causes.derived("communicability_leak", 81, edges, False) < 1e7)
        for wrong in (378.1 + 4e-4, 377.1, 1, 0, math.nan):
            t, o = tool.copy(), right.copy()
            t[80, 80] = wrong
            o[80, 80] = wrong if wrong != 1 else 1.000001
            self.assertFalse(held(t, right), wrong)
            self.assertFalse(held(tool, o), wrong)


def saved_case(name):
    case = ROOT / "fuzz" / "cases" / name
    with open(case / "edges.csv") as f:
        edges = [(int(a), int(b), float(w)) for a, b, w in list(csv.reader(f))[1:]]
    meta = json.loads((case / "meta.json").read_text())
    return meta["n"], edges, meta["directed"]


class RoundOfSeed20270110222(unittest.TestCase):
    def test_voronoi_cells_with_the_arcs_of_a_pair_apart(self):
        """Every partition of the six nodes on either side: the definition's own alone, and those that some radius gives and no end of the search betters.
        Of 2,000 calls python-igraph gave {0, 1, 3, 4}, {2, 5} in 495, {0, 3, 4}, {1, 2, 5} in 465 and `igraph` in 1,040: it draws
        where a node is as near to two generators."""
        n, edges, directed = saved_case("voronoi_membership--pyigraph--3e03fd5d")
        held = lambda t, o: causes.holds("arcs_both_ways_searched", n, edges, directed,          # noqa: E731
                                         [(float(x),) for x in t], [(float(x),) for x in o])
        igraph, right = (0, 1, 1, 1, 0, 1), (0, 1, 1, 2, 0, 1)
        self.assertTrue(held(igraph, right))
        every = sorted({causes._labels(p) for p in itertools.product(range(n), repeat=n)})
        self.assertEqual(len(every), 203)
        self.assertEqual([p for p in every if held(igraph, p)], [causes._labels(right)])
        self.assertEqual([p for p in every if held(p, right)], [(0, 0, 2, 0, 0, 2), (0, 1, 1, 0, 0, 1), igraph, causes._labels(right)])
        self.assertFalse(held(igraph, [math.nan] * n) or held([math.nan] * n, right) or held(igraph[:-1], right))

    def test_a_node_held_by_an_arc_of_weight_0(self):
        n, edges, directed = saved_case("information_centrality_weighted--networkx--43ee7d33")
        right = [0, 30 / 23, 30 / 17, 15 / 13, 6 / 7, 6 / 7]
        held = lambda t, o: causes.holds("information_of_part", n, edges, directed, [(x,) for x in t], [(x,) for x in o])   # noqa: E731
        self.assertTrue(held([1.3e-15] * n, right))
        for t, o in (([1e-3] * n, right), ([math.nan] * n, right), (right, right), ([1.3e-15] * n, [math.nan] * n),
                     ([1.3e-15] * n, [0, 1.31, *right[2:]]), ([1.3e-15] * n, [1.3e-15] * n), ([1.3e-15] * 5, right)):
            self.assertFalse(held(t, o), (t, o))

    def test_the_eigenvector_beside_networkit_counts_a_loop_twice(self):
        import numpy as np
        n, edges, _d = saved_case("eigenvector_weighted--networkit--2a48fd4c")
        a = np.zeros((n, n))
        for u, v, w in edges:
            a[u, v] += w
            a[v, u] += w                                            # a loop twice
        right = abs(np.linalg.eigh(a)[1][:, -1])
        once = abs(np.linalg.eigh(a - np.diag(np.diag(a)) / 2)[1][:, -1])
        held = lambda x: causes.holds("other_is_perron_loops_twice", n, edges, False, [], [(float(y),) for y in x / x.max()])  # noqa: E731
        self.assertTrue(held(right))
        self.assertFalse(held(once) or held(right * np.nan) or held(right + 1e-3 * right.max()))

    def test_the_second_order_centrality_of_a_network_with_loops(self):
        """The bound for the walk without the loop is that of the entry's times the largest ratio of the nodes' weights."""
        n, edges, _d = saved_case("cx_second_order_weighted--networkx--2a48fd4c")
        bare, more = (causes.derived(k, n, edges, False) for k in ("second_order_digits", "second_order_digits_loops_lost"))
        self.assertTrue(2.1e-4 < bare < more < 1.01 * bare < 0.2)
        ring = lambda w: [(i, (i + 1) % 10, 1.0 if i % 2 else w) for i in range(10)] + [(0, 0, 1.0)]      # noqa: E731
        self.assertGreater(causes.derived("second_order_digits_loops_lost", 10, ring(1e-11), False), 0)
        bound = causes._digits_lost("second_order", "cx_second_order")(10, False, ring(1e-12))                   # a tenth of the value
        self.assertGreater(bound, causes.MOST_LOST * causes._largest("second_order", 10, False, ring(1e-12)))
        self.assertEqual(causes.derived("second_order_digits_loops_lost", 10, ring(1e-12), False), 0)


class EigenvalueZero(unittest.TestCase):
    """The simple eigenvalue 0 that NetworKit's solver leaves out (fuzz.md, O10)."""
    N = 40

    def sides(self, loops, *left_out, n=N, without=()):
        """(edges, the pairs without those at the places `left_out`, the three largest) in the entry's own form."""
        import numpy as np
        edges = [(u, v, 1.0) for u in range(n) for v in range(u) if (u, v) not in without] + [(x, x, 1.0) for x in loops]
        a = np.zeros((n, n))
        for u, v, _w in edges:
            a[u, v] = a[v, u] = 1
        w, v = np.linalg.eigh(a)
        order = list(range(n))[::-1]

        def answer(ks):
            simple = [sum(abs(w - w[k]) < 1e-8) == 1 for k in ks]
            sign = [-1 if v[np.nonzero(abs(v[:, k]) >= abs(v[:, k]).max() * (1 - 1e-6))[0][0], k] < 0 else 1 for k in ks]
            return [(float(w[k]),) for k in ks] + [(float(s),) for s in simple] + [
                (float(g * x) if s else math.nan,) for k, s, g in zip(ks, simple, sign) for x in v[:, k]]
        return edges, answer([k for i, k in enumerate(order) if i not in left_out][:3]), answer(order[:3])

    def held(self, name, edges, t, o, n=N):
        return holds(name, n, edges, t, o)

    def test_what_is_left_out(self):
        name = "adjacency_eigenvalue_zero_missed"
        edges, tool, right = self.sides((1, 3), 1)
        self.assertTrue(self.held(name, edges, tool, right))
        self.assertFalse(self.held(name, edges, right, right))
        self.assertFalse(self.held(name, edges, tool[:6] + right[6:], right))      # not their vectors
        self.assertFalse(self.held(name, *self.sides((1, 3), 2)))
        self.assertFalse(self.held(name, *self.sides((1,), 1)))      # no eigenvalue 0

    def test_without_loops(self):
        """A complete network less one edge: 40 nodes, 38.9512, 0, -1; the solver gives 38.9512, -1, -1."""
        edges, tool, right = self.sides((), 1, without={(5, 3)})
        self.assertEqual([round(x, 4) + 0 for (x,) in tool[:3] + right[:3]], [38.9512, -1, -1, 38.9512, 0, -1])
        self.assertTrue(self.held("adjacency_eigenvalue_zero_missed", edges, tool, right))

    def test_both_sides_are_held(self):
        """A wrong number anywhere, on either side, and a NaN in place of a vector are no known error."""
        ring = [(i, (i + 1) % 12, 1.0) for i in range(12)]
        import numpy as np
        a = np.zeros((12, 12))
        for u, v, _w in ring:
            a[u, v] = a[v, u] = 1
        w = np.linalg.eigvalsh(a)[::-1]
        one = [(1 / math.sqrt(12),)] * 12
        flags, blank = [(1.0,), (0.0,), (0.0,)], [(math.nan,)] * 24
        repeated = (ring, [(float(w[i]),) for i in (0, 1, 3)] + flags + one + blank, [(float(x),) for x in w[:3]] + flags + one + blank)
        for name, n, (edges, tool, right) in (("adjacency_eigenvalue_zero_missed", 40, self.sides((1, 3), 1)),
                                              ("adjacency_eigenvalue_repeated", 12, repeated)):
            self.assertTrue(self.held(name, edges, tool, right, n), name)
            for i in (0, 1, 2, 3, 6, 9):
                for bad in (math.nan, 1.01 * right[i][0] + 1e-3):
                    self.assertFalse(self.held(name, edges, tool, right[:i] + [(bad,)] + right[i + 1:], n), (name, i, bad))
                    self.assertFalse(self.held(name, edges, tool[:i] + [(bad,)] + tool[i + 1:], right, n), (name, i, bad))
            empty = [(math.nan,)] * (3 * n)
            self.assertFalse(self.held(name, edges, tool[:6] + empty, right, n), name)
            self.assertFalse(self.held(name, edges, tool, right[:6] + empty, n), name)


class CutOffByTheGapBelow(unittest.TestCase):
    """The powerlaw package's choice of a cut-off (fuzz.md, O44)."""
    DEGREES = [1] * 3 + [2] * 3 + [3] * 8 + [4] * 9 + [5] * 9 + [6] * 9 + [18, 18, 19, 21, 21, 21, 23, 27]

    def test_the_choice(self):
        with mock.patch.object(causes, "_degrees", lambda c: self.DEGREES):
            for tool, other, ok in ((4, 3, True), (3, 3, False), (4, 4, False), (5, 3, False), (18, 3, False), (7, 3, False)):
                self.assertEqual(holds("cutoff_by_gap_below", 49, [], [(float(tool),)], [(float(other),)]), ok, (tool, other))


class CutOffByAShortFit(unittest.TestCase):
    """igraph's cut-off where its exponent stops short of the best (fuzz.md, O40): the degrees of l002_gnp_dense, seed 20270216001."""
    COUNTS = {327: 2, 328: 3, 329: 1, 331: 1, 332: 1, 333: 1, 334: 3, 336: 2, 337: 3, 338: 5, 339: 8, 340: 6, 341: 5, 342: 6,
              343: 7, 344: 11, 345: 11, 346: 17, 347: 5, 348: 8, 349: 20, 350: 16, 351: 20, 352: 24, 353: 21, 354: 18, 355: 17, 356: 27,
              357: 20, 358: 16, 359: 17, 360: 22, 361: 12, 362: 18, 363: 12, 364: 19, 365: 16, 366: 15, 367: 7, 368: 10, 369: 10, 370: 8,
              371: 4, 372: 3, 373: 4, 374: 4, 375: 4, 376: 3, 377: 2, 378: 1, 379: 2, 381: 1, 383: 1}

    def test_the_choice(self):
        degrees = [d for d, k in self.COUNTS.items() for _ in range(k)]
        with mock.patch.object(causes, "_degrees", lambda c: degrees):
            for tool, other, ok in ((375, 364, True), (374, 364, False), (365, 364, False), (364, 364, False), (383, 364, False),
                                    (375, 365, False), (375, 375, False), (375, 374, False)):
                self.assertEqual(holds("cutoff_by_a_fit_stopped_short", 500, [], [(float(tool),)], [(float(other),)]), ok, (tool, other))
        with mock.patch.object(causes, "_degrees", lambda c: degrees[-49:]):        # fewer than 50: another exponent, not looked at
            self.assertFalse(holds("cutoff_by_a_fit_stopped_short", 49, [], [(375.0,)], [(364.0,)]))


class GapBelowAtTheFoundExponent(unittest.TestCase):
    """The powerlaw package's distance at the exponent its optimizer stops at (fuzz.md, O44): seed 20270105777, m003_star."""
    def test_the_star(self):
        with mock.patch.object(causes, "_degrees", lambda c: [1] * 150 + [2, 3, 153]):
            for tool, other, ok in ((0.25172048494089017, 0.30391976212075666, True), (0.2516, 0.30391976212075666, False),
                                    (0.2518, 0.30391976212075666, False), (0.30391976212075666, 0.30391976212075666, False),
                                    (0.25172048494089017, 0.3035, False)):
                self.assertEqual(holds("gap_below_the_points", 153, [], [(tool,)], [(other,)]), ok, (tool, other))


class PathsListedPartByPart(unittest.TestCase):
    """NetworkX's list of shortest paths (fuzz.md, O16) on digraphs with edges of length 0 and without direction, against
    the list made path by path; seed 20270106888, m009_sbm: 17,840 paths to one node."""
    def by_hand(self, n, directed, edges):
        g = nx.DiGraph()
        g.add_nodes_from(range(n))
        for u, v, w in edges:
            for a, b in ((u, v),) if directed else ((u, v), (v, u)):
                if a != b:
                    g.add_edge(a, b, weight=min(w, g.edges[a, b]["weight"] if g.has_edge(a, b) else w))
        d = nx.single_source_dijkstra_path_length(g, 0)
        out = []
        for t in range(n):
            if t in d:
                ps = [[0]] if t == 0 else [p for p in nx.all_simple_paths(g, 0, t) if nx.path_weight(g, p, "weight") == d[t]]
                back = [u for u in d if g.has_edge(u, 0) and d[u] + g.edges[u, 0]["weight"] == 0]
                out.append((len(ps), sum(1 + sum(u not in p for u in back) for p in ps)))
            else:
                out.append((0, 0))
        return out

    def test_random_graphs(self):
        r, more = random.Random(6), 0
        for _ in range(300):
            n, directed = r.randint(1, 7), r.random() < 0.6
            edges = tuple((r.randrange(n), r.randrange(n), float(r.choice((0, 0, 0, 1, 2)))) for _ in range(r.randint(0, 3 * n)))
            want = self.by_hand(n, directed, edges)
            self.assertEqual(causes._paths_listed(n, directed, edges), want, (n, directed, edges))
            right, tool = [(float(x),) for x, _ in want], [(float(y),) for _, y in want]
            if right != tool:
                more += 1
                self.assertTrue(holds("paths_counted_again", n, edges, tool, right, directed))
                self.assertFalse(holds("paths_counted_again", n, edges, [(tool[0][0] + 1,), *tool[1:]], right, directed))
                self.assertFalse(holds("paths_counted_again", n, edges, tool, [(right[0][0] + 1,), *right[1:]], directed))
                self.assertFalse(holds("paths_counted_again", n, edges, [(math.nan,), *tool[1:]], right, directed))
        self.assertGreater(more, 50)

    def test_a_chain_of_parts(self):
        """2 ways through each of 40 squares: 2^40 paths, listed part by part."""
        edges = [(0, 1, 0.0), (1, 0, 0.0)]
        for i in range(40):
            a = 1 + 3 * i
            edges += [(a, a + 1, 1.0), (a, a + 2, 1.0), (a + 1, a + 3, 1.0), (a + 2, a + 3, 1.0)]
        self.assertEqual(causes._paths_listed(122, True, tuple(edges))[121], (2 ** 40, 2 ** 40))


class ListedPaths(unittest.TestCase):
    """Edges of length 0 on a network with some hundred shortest paths a pair (fuzz.md, C27 and O16)."""
    def test_a_lattice_of_free_edges(self):
        ladder = [(2 * i, 2 * i + 1, 0.0) for i in range(9)] + [(2 * i + s, 2 * i + 2 + s, 1.0) for i in range(8) for s in (0, 1)]
        c = causes.Case(18, ladder, False, [], [])
        listed = causes._on_simple_paths(c)
        paths = causes._paths_listed(18, False, tuple(ladder))
        g = nx.Graph()
        g.add_weighted_edges_from(ladder)
        want = {v: {tuple(p) for p in nx.all_shortest_paths(g, 0, v, weight="weight")} for v in g}
        self.assertEqual([k for k, _ in paths], [len(want[v]) for v in range(18)])
        by_hand = Counter()
        for s in g:
            for t in g:
                if s != t:
                    ps = {tuple(p) for p in nx.all_shortest_paths(g, s, t, weight="weight")}
                    for p in ps:
                        for e in zip(p, p[1:]):
                            by_hand[tuple(sorted(e))] += 0.5 / len(ps)
        for (u, v, _w), x in zip(ladder, listed):
            self.assertAlmostEqual(x, by_hand[u, v], places=9)


class RoundOfSeed20261229000(unittest.TestCase):
    def test_a_mixture_of_two_singular_vectors(self):
        """A cycle in two halves. An answer as far off the leading space as 7.9 units of rounding allow, one at 8.1, and the other side off by 1e-8."""
        import numpy as np
        from runner import hits_spectrum
        n, edges, _d = saved_case("hits_authorities_networkx--sknetwork--99f8e84f")
        a = hits_spectrum.hits_matrix(n, False, [(u, v) for u, v, _w in edges], "once")
        values, q = np.linalg.eigh(a.T @ a)
        self.assertLess(abs(values[-1] - values[-2]), 1e-13 * values[-1])
        self.assertLess(values[-3], values[-1] * (1 - 1e-4))
        lead = q[:, -2:] @ (q[:, -2:].T @ np.ones(n))
        lead /= np.linalg.norm(lead)

        def off(units, i=-3):
            angle = math.sqrt(units * 2.0 ** -53 * values[-1] / (values[-1] - values[i]))
            y = lead * math.sqrt(1 - angle * angle) + angle * q[:, i]
            self.assertGreater(y.min(), 0)
            return [(float(x),) for x in y / y.sum()]
        held = lambda t, o: causes.holds("tied_singular_vector", n, edges, False, t, o)                      # noqa: E731
        right = off(0)
        for i in (-3, -7):
            self.assertTrue(held(off(7.9, i), right))
            self.assertFalse(held(off(8.1, i), right))
        far = [(x + (1e-7 if k == 21 else 0),) for k, (x,) in enumerate(right)]
        self.assertFalse(held(off(1), far) or held(far, right) or held(off(1), [(2 * x,) for (x,) in right]) or held([(2 * x,) for (x,) in right], right))
        self.assertFalse(held(off(1), [(1 / n,)] * n) or held(off(1), right[:-1]) or held([(math.nan,)] * n, right))
        # two arcs: the hubs are in a leading space as well, and are not the answer of this entry
        arcs, two = [(0, 1, 1.0), (2, 3, 1.0)], lambda i, x: [(0.0,)] * i + [(x,), (0.0,), (1 - x,)] + [(0.0,)] * (1 - i)         # noqa: E731
        for i in (0, 1):
            self.assertEqual(causes.holds("tied_singular_vector", 4, arcs, True, two(i, 0.3), two(i, 0.5)), i == 1)
        path = edges[1:]                                     # no longer a cycle: whether or not repeated, these are not its vectors
        self.assertFalse(causes.holds("tied_singular_vector", n, path, False, off(1), right))

    def test_the_nodes_of_component_0_go_together_where_they_are_many(self):
        """A tree whose community of 31 nodes has 27 such: 2^27 divisions. igraph's value, Newman's, and either one moved by 1e-7."""
        n, edges, _d = saved_case("leading_eigen_weighted--igraph--ce71a860")
        held = lambda t, o: causes.holds("pair_left_whole_weighted", n, edges, False, [(t,)], [(o,)])        # noqa: E731
        igraph, right = 0.77621455816535, 0.7762499852387195
        self.assertTrue(held(igraph, right))
        for t, o in ((igraph + 1e-7, right), (igraph - 1e-7, right), (right, igraph), (right, right), (igraph, math.nan), (math.nan, right), (0.0, right)):
            self.assertFalse(held(t, o), (t, o))

    def test_a_copy_left_out_beside_parallel_ties(self):
        """NetworKit's three on the merged cycle: with the copy left out alone; the third a little off, or the entry's own three, is another error."""
        import numpy as np
        n, edges, _d = saved_case("hits_authorities_networkx--sknetwork--99f8e84f")

        def side(merged, take):
            a = np.zeros((n, n))
            for u, v, _w in edges:
                a[u, v] = a[v, u] = 1 if merged else a[u, v] + 1
            w, x = np.linalg.eigh(a)
            w, x = w[::-1], x[:, ::-1]
            alone = [bool(abs(np.delete(w, i) - w[i]).min() > 1e-8) for i in take]
            first = lambda y: y[np.nonzero(abs(y) >= abs(y).max() * (1 - 1e-6))[0][0]]                      # noqa: E731
            vectors = [x[:, i] * np.sign(first(x[:, i])) if one else [math.nan] * n for i, one in zip(take, alone)]
            return [(float(w[i]),) for i in take], [(float(k),) for k in alone], [(float(y),) for v in vectors for y in v]
        (t, tf, tv), (o, of, ov) = side(True, (0, 1, 3)), side(False, (0, 1, 2))
        self.assertEqual([round(x, 3) for (x,) in t + o], [2, 1.975, 1.902, 2.502, 2.498, 1.989])
        held = lambda t, o: causes.holds("adjacency_eigenvalue_repeated", n, edges, False, t, o)              # noqa: E731
        self.assertEqual(held([*t, *tf, *tv], [*o, *of, *ov]), True)
        for i in range(3):
            moved = [(x + 1e-6 * (k == i),) for k, (x,) in enumerate(t)]
            self.assertFalse(held([*moved, *tf, *tv], [*o, *of, *ov]), i)
            moved = [(x + 1e-6 * (k == i),) for k, (x,) in enumerate(o)]
            self.assertFalse(held([*t, *tf, *tv], [*moved, *of, *ov]), i)
        self.assertFalse(held([*o, *of, *ov], [*t, *tf, *tv]))


class RootOfFarWeights(unittest.TestCase):
    """A cycle whose weights lie so far apart that a solver's largest eigenvalue is off: the causes take the proven one, or do not hold."""

    def setUp(self):
        from runner.tests.test_perron import LONG, due
        self.n, self.right = len(LONG), due(LONG)
        self.edges = [(i, (i + 1) % self.n, w) for i, w in enumerate(LONG)]
        self.wrong = self.right[1:] + self.right[:1]

    def holds(self, name, t, o):
        return causes.holds(name, self.n, self.edges, True, [(x,) for x in t], [(x,) for x in o])

    def test_the_leading_vector(self):
        self.assertTrue(self.holds("other_is_perron_weighted", self.wrong, self.right))
        self.assertFalse(self.holds("other_is_perron_weighted", self.right, self.wrong))

    def test_a_network_without_a_cycle_has_the_eigenvalue_0(self):
        """A way there of weight 1 and a way back of weight 0."""
        held = lambda o: causes.holds("other_is_perron_weighted", 2, [(0, 1, 1.0), (1, 0, 0.0)], True, [(0.0,), (0.0,)], o)  # noqa: E731
        self.assertTrue(held([(0.0,), (1.0,)]))
        self.assertFalse(held([(1.0,), (0.0,)]))
        self.assertFalse(held([(1.0,), (1.0,)]))

    def test_nothing_rests_on_the_other_eigenvalues(self):
        import numpy as np
        a = causes._matrix(causes.Case(self.n, self.edges, True, [], []), True)
        with self.assertRaises(ValueError):
            causes._spectrum(a)
        self.assertIsNone(causes._signs_of_leading(a))
        for name in ("nx_eigenvector_stops_early_weighted", "plane_of_a_complex_pair", "iterate_at_a_rounded_stop"):
            self.assertFalse(self.holds(name, self.wrong, self.right), name)
        m, x = causes._katz_system(self.n, True, self.edges, 0.5)
        rho = float(np.exp(np.mean([np.log(w) for *_e, w in self.edges])))
        self.assertAlmostEqual(m.max() / (0.5 * max(w for *_e, w in self.edges) / rho), 1, delta=1e-9)
        self.assertLess(abs(x - m @ x - 1).max(), 1e-9 * x.max())


if __name__ == "__main__":
    unittest.main()
