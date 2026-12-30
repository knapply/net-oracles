"""Betweenness by whole arrays (harness/oracles/between_exact.py) beside the paths listed one by one, and where it hands over to the long way."""
import itertools
import random
import sys
import unittest
from collections import Counter
from fractions import Fraction
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "harness"), str(ROOT / "harness" / "oracles")]
import along_exact  # noqa: E402
import between_exact  # noqa: E402
import common  # noqa: E402
import core_definition_oracle as core  # noqa: E402
import exact_lengths  # noqa: E402
import listed_paths  # noqa: E402
import topography_definition_oracle as topography  # noqa: E402
import unit  # noqa: E402

KINDS = ["003", "012", "102", "021D", "021U", "021C", "111D", "111U", "030T", "030C", "201", "120D", "120U", "120C", "210", "300"]


def one_by_one(n, arcs):
    rows = [[] for _ in range(n)]
    for a, b, x in arcs:
        if a != b:
            rows[a].append((b, x, 1))
    d, out = exact_lengths.distances(n, arcs), [Fraction(0)] * n
    for s in range(n):
        count, inside = listed_paths.from_source(n, rows, d[s], s, [10 ** 7])
        for t in range(n):
            for v, k in inside[t].items():
                if isinstance(v, int):
                    out[v] += Fraction(k, count[t])
    return out


def one_by_one_along(n, arcs):
    """The share of the paths of each pair that take one arc a -> b of the least length, the paths listed."""
    rows = [[] for _ in range(n)]
    for a, b, x in arcs:
        if a != b:
            rows[a].append((b, x))
    d, out = exact_lengths.distances(n, arcs), {}
    for s in range(n):
        for t in range(n):
            if s != t and d[s][t] is not None:
                paths, open_ = [], [(s, 0, ())]
                while open_:
                    v, far, taken = open_.pop()
                    if v == t:
                        paths.append(taken)
                        continue
                    open_ += [(w, far + x, (*taken, (v, w, i))) for i, (w, x) in enumerate(rows[v])
                              if d[w][t] is not None and far + x + d[w][t] == d[s][t]]
                for taken in paths:
                    for a, b, i in taken:
                        out[a, b, i] = out.get((a, b, i), 0) + Fraction(1, len(paths))
    return {k: {x for (a, b, _i), x in out.items() if (a, b) == k} for k in {(a, b) for a, b, _i in out}}


def ladder(steps, copies=2):
    """A chain of pairs of nodes with `copies` parallel arcs each: copies^steps paths from end to end."""
    return steps + 1, [(i, i + 1, 1) for i in range(steps) for _ in range(copies)]


class Between(unittest.TestCase):
    def test_beside_the_paths_one_by_one(self):
        rng = random.Random(8)
        for _ in range(250):
            n = rng.randint(1, 8)
            arcs = [(rng.randrange(n), rng.randrange(n), rng.choice((1, 1, 2, 3, 2 ** 40 + 1))) for _ in range(rng.randint(0, 3 * n))]
            self.assertEqual(between_exact.through(n, arcs), one_by_one(n, arcs), (n, arcs))
        self.assertEqual(between_exact.through(0, []), [])

    def test_along_an_arc_beside_the_paths_one_by_one(self):
        rng = random.Random(9)
        for _ in range(250):
            n = rng.randint(1, 7)
            arcs = [(rng.randrange(n), rng.randrange(n), rng.choice((1, 1, 2, 3, 2 ** 40 + 1))) for _ in range(rng.randint(0, 3 * n))]
            got = {k: {x} for k, x in along_exact.along(n, arcs).items() if x}
            self.assertEqual(got, one_by_one_along(n, arcs), (n, arcs))
        self.assertEqual(along_exact.along(*ladder(40)), {(i, i + 1): Fraction((i + 1) * (40 - i), 2) for i in range(40)})
        self.assertIsNone(along_exact.along(*ladder(60)))
        self.assertIsNone(along_exact.along(3, [(0, 1, 0), (1, 2, 1)]))

    def test_distances_are_proved_and_not_believed(self):
        """Every entry of a right table moved by one, up or down, to infinity or from it: refused."""
        rng = random.Random(11)
        for _ in range(40):
            n = rng.randint(2, 6)
            arcs = between_exact.least([(rng.randrange(n), rng.randrange(n), rng.randint(1, 4)) for _ in range(2 * n)])
            if not arcs:
                continue
            d, (a, b, length) = between_exact.distances(n, arcs), between_exact.ends(arcs)
            self.assertTrue(between_exact.proved(d, a, b, length))
            for s, t in itertools.product(range(n), repeat=2):
                for x in {d[s, t] + 1, d[s, t] - 1, float("inf"), 3.0} - {d[s, t]}:
                    wrong = d.copy()
                    wrong[s, t] = x
                    self.assertFalse(between_exact.proved(wrong, a, b, length), (n, arcs, s, t, x))

    def test_the_triad_census_beside_every_triple(self):
        rng = random.Random(10)
        for _ in range(300):
            n, directed = rng.randint(0, 8), rng.random() < .7
            edges = [(rng.randrange(n), rng.randrange(n)) for _ in range(rng.randint(0, 3 * n))]
            arcs = {p for a, b in edges if a != b for p in ((a, b), (b, a))[:2 - directed]}
            want = Counter(core.classify(x, arcs) if arcs & set(itertools.permutations(x, 2)) else "003" for x in itertools.combinations(range(n), 3))
            got = core.triad_census(common.Fixture("t", n, directed, False, [], [a for a, _b in edges], [b for _a, b in edges], None))
            self.assertEqual(got, [float(want[k]) for k in KINDS], (n, directed, edges))

    def test_lengths_that_a_double_does_not_tell_apart_go_the_long_way(self):
        """0 -> 1 -> 2 is one unit shorter than 0 -> 2: 2^60 and 2^60 + 1 are one double."""
        arcs = [(0, 1, 2 ** 59), (1, 2, 2 ** 59), (0, 2, 2 ** 60 + 1)]
        self.assertIsNone(between_exact.through(3, arcs))
        fx = common.Fixture("t", 3, True, True, [], [0, 1, 0], [1, 2, 2], [1.0, 2.0 ** -60, 1.0])
        self.assertEqual(core.betweenness(fx, True, False), [0.0, 0.0, 0.0])
        self.assertIsNone(between_exact.through(3, [(0, 1, 0), (1, 2, 1)]))

    def test_numbers_of_paths_beyond_64_bits_go_the_long_way(self):
        n, arcs = ladder(60)
        self.assertIsNone(between_exact.through(n, arcs))
        fx = common.Fixture("t", n, True, False, [], [a for a, _b, _x in arcs], [b for _a, b, _x in arcs], None)
        want = [float(i * (n - 1 - i)) for i in range(n)]
        self.assertEqual(core.betweenness(fx, False, False), want)
        self.assertEqual([float(x) for x in topography.betweenness(fx, False)], want)
        self.assertEqual(between_exact.through(*ladder(40)), [i * (40 - i) for i in range(41)])

    def test_the_work_is_bounded_and_said(self):
        n = 201
        fx = common.Fixture("t", n, True, False, [], list(range(n)), [(i + 1) % n for i in range(n)], None)
        self.assertEqual(set(core.betweenness(fx, False, False)), {float((n - 1) * (n - 2) // 2)})
        between_exact._kept.clear()
        with mock.patch.object(between_exact, "MOST_BETWEEN", 1000), self.assertRaisesRegex(unit.Declined, "^more than 1000 nodes between the pairs on their shortest paths$"):
            core.betweenness(fx, False, False)
        many = common.Fixture("t", 1001, True, False, ["directed"], [0], [1], None)
        for entry in ("betweenness_networkx", "centralization_betweenness"):
            with self.assertRaisesRegex(unit.Declined, "^more than 1000 nodes$"):
                topography.cell(entry, common.load_area("topography")[entry], many)


if __name__ == "__main__":
    unittest.main()
