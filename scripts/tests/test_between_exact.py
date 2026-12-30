"""Betweenness by whole arrays (harness/oracles/between_exact.py) beside the paths listed one by one, and where it hands over to the long way."""
import random
import sys
import unittest
from fractions import Fraction
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "harness"), str(ROOT / "harness" / "oracles")]
import between_exact  # noqa: E402
import common  # noqa: E402
import core_definition_oracle as core  # noqa: E402
import exact_lengths  # noqa: E402
import listed_paths  # noqa: E402
import topography_definition_oracle as topography  # noqa: E402
import unit  # noqa: E402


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
