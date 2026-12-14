"""fuzz/compare.py reads reference format 2 with the one parser (runner/cells.py) and matches a
non-number only with the same non-number: NA (no value) never with NaN or a number, a genuine -1
never with a non-number."""
import math
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from fuzz import compare  # noqa: E402
from runner import cells  # noqa: E402

NA = cells.NA


class Cells(unittest.TestCase):
    def test_read_values_keeps_na_apart(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "x.csv"
            p.write_text("value\nNA\nnan\n-1\ninf\n\n1 NA\n")
            v = compare.read_values(p)
        self.assertTrue(cells.is_na(v[0]))
        self.assertTrue(math.isnan(v[1]) and not cells.is_na(v[1]))
        self.assertEqual(v[2:5], [-1.0, math.inf, ()])
        self.assertTrue(cells.is_na(v[5][1]))

    def test_agree_matches_non_numbers_with_themselves_only(self):
        for mode in ("values", "sorted", "partition", "sets", "ge", "le"):
            self.assertTrue(compare.agree([NA], [NA], 0, 0, mode), mode)
            self.assertTrue(compare.agree([math.nan], [math.nan], 0, 0, mode), mode)
            self.assertFalse(compare.agree([NA], [math.nan], 0, 0, mode), mode)
            self.assertFalse(compare.agree([-999.0], [NA], 0, 0, mode), mode)
            self.assertFalse(compare.agree([-1.0], [math.nan], 0, 0, mode), mode)
        # a partition of no labels is not the partition of one group
        self.assertFalse(compare.agree(compare.canonical([0.0, 0.0], "partition"),
                                       compare.canonical([NA, NA], "partition"), 0, 0))

    def test_an_infinity_matches_only_itself(self):
        # under a relative tolerance |inf - x| <= rel * inf holds for every finite x: fuzz run
        # 49373309628 found keyplayer's -inf "agreeing" with 0.667 that way
        for mode in ("values", "sorted", "partition", "sets"):
            for inf in (math.inf, -math.inf):
                self.assertTrue(compare.agree([inf], [inf], 1e-12, 1e-14, mode), mode)
                self.assertFalse(compare.agree([inf], [0.6666666666666666], 1e-12, 1e-14, mode), mode)
                self.assertFalse(compare.agree([0.5], [inf], 1e-12, 1e-14, mode), mode)
                self.assertFalse(compare.agree([inf], [-inf], 1e-12, 1e-14, mode), mode)
        self.assertFalse(compare.agree([-math.inf], [1.0], 1e-12, 0, "ge"))
        self.assertTrue(compare.agree([math.inf], [1.0], 1e-12, 0, "ge"))
        self.assertFalse(compare.agree([1.0], [math.inf], 1e-12, 0, "ge"))
        self.assertTrue(compare.agree([-math.inf], [1.0], 1e-12, 0, "le"))
        self.assertFalse(compare.agree([math.inf], [1.0], 1e-12, 0, "le"))
        self.assertTrue(compare.agree([math.inf], [math.inf], 1e-12, 0, "ge"))


if __name__ == "__main__":
    unittest.main()
