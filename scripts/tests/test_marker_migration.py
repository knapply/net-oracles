"""scripts/marker_migration.py: a rewrite of the reference outputs may change only the cells that
spelt a non-number. Planted faults: a number that moves, a cell that appears or goes, a marker
written as a number.

    python3 -m unittest discover -s scripts/tests -p 'test_marker_migration.py'
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import marker_migration as mm  # noqa: E402


class Compare(unittest.TestCase):
    def test_markers_written_as_tokens_pass(self):
        old = "value\n-999\n-1000 3 -1001\n\n-1\nNaN\nInf\n-nan\n-1000000000\n"
        new = "value\nnan\ninf 3 -inf\nnan\nNA\nnan\ninf\nnan\ninf\n"
        problems, pairs = mm.compare(old, new)
        self.assertEqual(problems, [])
        self.assertEqual(len(pairs), 9)
        self.assertIn(("<empty line>", "nan"), pairs)
        self.assertIn(("-1", "NA"), pairs)

    def test_a_number_that_moves_fails(self):
        problems, _ = mm.compare("value\n-999\n0.5\n", "value\nnan\n0.50000000000000011\n")
        self.assertEqual(len(problems), 1)
        self.assertIn("'0.5'", problems[0])

    def test_a_marker_written_as_a_number_fails(self):
        for new in ("value\n0\n", "value\n-1\n", "value\nNaN\n"):
            problems, _ = mm.compare("value\n-999\n", new)
            self.assertEqual(len(problems), 1, new)

    def test_a_genuine_number_written_as_a_token_fails(self):
        problems, _ = mm.compare("value\n2\n", "value\nNA\n")
        self.assertEqual(len(problems), 1)

    def test_shape_changes_fail(self):
        self.assertTrue(mm.compare("value\n1\n", "value\n1\n2\n")[0])
        self.assertTrue(mm.compare("value\n1 -999\n", "value\nnan\n")[0])
        self.assertTrue(mm.compare("value\n", "values\n")[0])
        self.assertTrue(mm.compare("value\n 1\n", "value\n1\n")[0])          # blanks are bytes too


if __name__ == "__main__":
    unittest.main()
