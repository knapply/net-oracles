"""The definition's search for maximal cliques ends at a number of steps, and the entries after it are computed all the same:
a dense network of a fuzz run took all the time of the script, and nothing judged its modularity."""
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "harness"), str(ROOT / "harness" / "oracles")]
import subgroups_definition_oracle as oracle  # noqa: E402
import unit  # noqa: E402
from common import Fixture  # noqa: E402


class CliqueLimit(unittest.TestCase):
    def setUp(self):
        # 4 groups of 3 nodes, every two of different groups tied: 3 ** 4 maximal cliques
        edges = [(a, b) for a in range(12) for b in range(a) if a // 3 != b // 3]
        self.fx = Fixture("karate", 12, False, False, [], [a for a, _b in edges], [b for _a, b in edges], [1.0] * len(edges))

    def test_below_the_limit_every_clique(self):
        self.assertEqual(len(oracle.maximal_cliques(self.fx)), 81)

    def test_plant_a_limit_that_is_reached(self):
        with mock.patch.object(oracle, "CLIQUE_STEPS", 80):
            for fn in ("max_cliques", "clique_number"):
                with self.assertRaises(unit.Declined) as why:
                    oracle.compute(self.fx, {"fn": fn})
            self.assertIsNotNone(oracle.compute(self.fx, {"fn": "modularity"}))
        self.assertIn(f"more than {oracle.CLIQUE_STEPS} steps", str(why.exception))


if __name__ == "__main__":
    unittest.main()
