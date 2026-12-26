"""How an answer follows a renaming of the nodes, as scripts/renaming.py measures it for runner/catalog/renaming.tsv."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT)]
import renaming  # noqa: E402
from runner import renamed  # noqa: E402

# the ties 0 - 1, 2 - 1, 2 - 3; node i becomes the i-th of the list, and the new file has the old rows 2, 0, 1
WAY = renamed.Renaming([2, 0, 3, 1], [2, 0, 1], [(0, 1), (2, 1), (2, 3)], False)


class Measured(unittest.TestCase):
    def test_a_kind_holds_on_every_network_and_is_seen_on_one(self):
        self.assertEqual(renaming.kind_of([{"node"}, {"node", "graph"}]), "node")
        self.assertEqual(renaming.kind_of([{"node"}, set()]), None)                     # a tie settled by number
        self.assertEqual(renaming.kind_of([{"node", "graph"}, {"graph"}]), "graph")
        self.assertEqual(renaming.kind_of([set(renamed.KINDS)] * 2), None)              # no value anywhere says nothing
        self.assertEqual(renaming.kind_of([]), None)

    def test_a_vector_that_follows_and_one_that_does_not(self):
        tol = {"abs": 0.0, "rel": 0.0}
        self.assertEqual(renaming.follows([1.5, 2.5, 3.5, 4.5], [2.5, 4.5, 1.5, 3.5], "values", tol, WAY), {"node"})
        self.assertEqual(renaming.follows([1.5, 2.5, 3.5, 4.5], [1.5, 2.5, 3.5, 4.5], "values", tol, WAY), {"graph"})
        self.assertEqual(renaming.follows([4.5], [5.5], "values", tol, WAY), set())


if __name__ == "__main__":
    unittest.main()
