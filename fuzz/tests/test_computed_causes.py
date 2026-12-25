"""Causes that run the tool's own procedure, or find every row of a sample for themselves (fuzz/causes.py,
fuzz/leiden_runs.py; fuzz.md, O51, O42, C24, C34, C39, H18): each holds with the tool's value and not with a wrong one.

    python3 -m pytest -q fuzz/tests/test_computed_causes.py
"""
import csv
import math
import sys
import unittest
from pathlib import Path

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


class Divisions(unittest.TestCase):
    # 2 7 8 9 3 and five isolates: 2 8 9 and 3 7 (modularity 1/9), or the five nodes together (0)
    HOUSE = [(2, 7, 1.0), (2, 8, 1.0), (2, 9, 2.0), (7, 3, 1.0), (8, 9, 2.0), (9, 3, 2.0)]

    def test_the_spread_of_tied_runs(self):
        edges = saved("girvan_newman--networkx--3eca365a")
        self.assertAlmostEqual(2 * causes.derived("tied_division_spread", 8, edges, False), 1 / 81, 9)
        self.assertEqual(causes.derived("tied_division_spread", 3, [(0, 1, 1.0), (1, 2, 1.0), (0, 2, 1.0)], False), 0)
        self.assertTrue(holds("division_of_tied_edges", 8, edges, [(0.0,)], [(1 / 81,)]))
        self.assertFalse(holds("division_of_tied_edges", 8, edges, [(0.006,)], [(1 / 81,)]))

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

    def test_one_iteration_and_no_other(self):
        ring = tuple((i, (i + 1) % 30, 1) for i in range(30))
        edges = [(u, v, 1.0) for u, v, _w in ring]
        tool = leiden_runs.networkx_rows(30, ring, ("cpm", 0.1), 12)
        other = [(leiden_runs.quality(30, ring, [v // 5 for v in range(30)], ("cpm", 0.1)), 6.0)] * 12
        self.assertGreater(other[0][0], sum(q for q, _k in tool) / 12)
        self.assertTrue(holds("one_iteration_of_leiden", 30, edges, tool, other))
        self.assertFalse(holds("one_iteration_of_leiden", 30, edges, other, tool))
        self.assertFalse(holds("one_iteration_of_leiden", 30, edges, [(tool[0][0], tool[0][1] + 1), *tool[1:]], other))
        self.assertFalse(holds("one_iteration_of_leiden", 30, edges, [tool[-1], *tool[1:-1], (tool[0][0] - 0.01, tool[0][1])], other))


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
        self.assertTrue(2.0 ** -34 < 2 * room < 1e-8, room)
        self.assertTrue(math.isfinite(room))
        self.assertTrue(holds("modularity_in_doubles", 1, loops, [2.0 ** -34], [0.0]))
        self.assertFalse(holds("modularity_in_doubles", 1, loops, [1e-9], [0.0]))


if __name__ == "__main__":
    unittest.main()
