"""The largest modularity by the integer program (harness/oracles/partitions_exact.py, above ten nodes) where one tie weighs far
more than the rest: the solver ends a share of the largest cost from the best total, and the modularity is small beside it."""
import sys
import unittest
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "harness"))
sys.path.insert(0, str(ROOT / "harness" / "oracles"))

from common import Fixture  # noqa: E402
import partitions_exact  # noqa: E402

TRIANGLES = [(2, 3), (3, 4), (2, 4), (5, 6), (6, 7), (5, 7), (8, 9), (9, 10), (8, 10)]
PARTS = [0, 0, 1, 1, 1, 2, 2, 2, 3, 3, 3]


def network(heavy):
    """The tie 0-1 of this weight and three triangles of weight 1: eleven nodes in four parts."""
    return Fixture(f"hand{heavy:g}", 11, False, True, [], [0] + [a for a, _b in TRIANGLES], [1] + [b for _a, b in TRIANGLES],
                   [heavy] + [1.0] * 9)


class TestTheLargestModularityIsSeen(unittest.TestCase):
    def test_the_parts_are_the_best_partition_at_weights_alike(self):
        fx = network(1.0)
        self.assertEqual(partitions_exact._optimal_modularity(fx, True, Fraction(1)),
                         partitions_exact.modularity(fx, PARTS, True, Fraction(1)))

    def test_no_value_below_one_that_a_partition_has(self):
        # the program once put every node alone here, modularity 0; the four parts have 1.8e-13, in fractions
        for heavy in (1e12, 1e14, 1e16):
            fx = network(heavy)
            parts = partitions_exact.modularity(fx, PARTS, True, Fraction(1))
            self.assertGreater(parts, 0)
            got = partitions_exact._optimal_modularity(fx, True, Fraction(1))
            self.assertTrue(got == "skip" or got >= parts, (heavy, got, parts))
        self.assertEqual(partitions_exact._optimal_modularity(network(1e14), True, Fraction(1)), "skip")


if __name__ == "__main__":
    unittest.main()
