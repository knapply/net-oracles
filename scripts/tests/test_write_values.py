"""harness/common.py write_values: a reference output is written whole or not at all. Written in
place, a vector whose computation failed part way left its first rows, which read back as a valid
shorter vector."""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "harness"))
import common  # noqa: E402


class Whole(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.keep = common.GOLDEN
        common.GOLDEN = Path(self.tmp.name)
        self.file = common.GOLDEN / "o" / "f" / "v.csv"

    def tearDown(self):
        common.GOLDEN = self.keep
        self.tmp.cleanup()

    def test_the_bytes_are_the_codec(self):
        common.write_values("o", "f", "v", [1, 0.1, (2, 3.5), float("nan"), float("inf")])
        self.assertEqual(self.file.read_bytes(), b"value\n1\n0.10000000000000001\n2 3.5\nnan\ninf\n")
        self.assertEqual(sorted(p.name for p in self.file.parent.iterdir()), ["v.csv"])

    def test_a_failure_part_way_leaves_the_committed_file(self):
        """The plant: five values, the computation of the fourth fails."""
        def values():
            yield from (0, 1, 2)
            raise RuntimeError("the tool failed on the fourth value")
        common.write_values("o", "f", "v", [9, 9, 9, 9, 9])
        before = self.file.read_bytes()
        with self.assertRaises(RuntimeError):
            common.write_values("o", "f", "v", values())
        self.assertEqual(self.file.read_bytes(), before)
        self.assertEqual(sorted(p.name for p in self.file.parent.iterdir()), ["v.csv"])

    def test_a_failure_part_way_writes_no_new_file(self):
        def values():
            yield 0
            raise RuntimeError("x")
        with self.assertRaises(RuntimeError):
            common.write_values("o", "f", "w", values())
        self.assertFalse((self.file.parent / "w.csv").exists())


if __name__ == "__main__":
    unittest.main()
