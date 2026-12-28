"""A column or a file that the pages count from and that data/ lacks fails scripts/build.py by its name; it is never
read as 0."""
import contextlib
import io
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import agreement  # noqa: E402
import build as b  # noqa: E402


class Needs(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.data = Path(self.tmp.name)
        for f, cols in b.NEEDED.items():
            (self.data / f).parent.mkdir(exist_ok=True)
            (self.data / f).write_text(",".join(cols) + "\n")

    def tearDown(self):
        self.tmp.cleanup()

    def test_what_the_lane_writes_is_what_the_pages_need(self):
        self.assertEqual(b.absent(self.data), [])
        written = {"agreement/states.csv": ["measure", "tool", "state", *agreement.OUTCOMES],
                   "agreement/unjudged.csv": agreement.UNJUDGED_COLUMNS}
        for f, cols in written.items():
            self.assertEqual(set(b.NEEDED[f]) - set(cols), set(), f)

    def test_plant_a_column_that_is_not_there(self):
        for f, cols in b.NEEDED.items():
            for gone in cols:
                (self.data / f).write_text(",".join(c for c in cols if c != gone) + "\n")
                self.assertTrue(any(f in e and gone in e for e in b.absent(self.data)), (f, gone))
            (self.data / f).write_text(",".join(cols) + "\n")

    def test_plant_a_file_that_is_not_there(self):
        for f in b.NEEDED:
            shutil.move(self.data / f, self.data / "away")
            self.assertTrue(any(f in e for e in b.absent(self.data)), f)
            shutil.move(self.data / "away", self.data / f)

    def test_plant_check_refuses_the_table_of_an_earlier_lane(self):
        f = self.data / "agreement/states.csv"
        f.write_text(",".join(c for c in b.NEEDED["agreement/states.csv"] if c != "untested") + "\n")
        said = io.StringIO()
        with mock.patch.object(b, "DATA", str(self.data)), contextlib.redirect_stdout(said):
            self.assertEqual(b.main(["--check"]), 1)
        self.assertIn("no column untested", said.getvalue())

    def test_plant_a_file_the_data_page_names(self):
        page = (ROOT / "data.md").read_text()
        for lost in b.not_there(page):          # what the next recount writes
            self.assertIn("unjudged.csv", lost)
        wrong = page.replace("data/tools.json", "data/toolz.json", 1)
        self.assertTrue(any("toolz.json" in e for e in b.not_there(wrong)))
        wrong = page.replace("summary.json, outside.csv", "summary.json, outsides.csv", 1)
        self.assertTrue(any("agreement/outsides.csv" in e for e in b.not_there(wrong)))


if __name__ == "__main__":
    unittest.main()
