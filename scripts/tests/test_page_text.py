"""The generated pages say what stands behind an entry (scripts/page_text.py, scripts/entries.py, scripts/build.py).

    python3 -m unittest discover -s scripts/tests -p 'test_page_text.py'
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "harness")]
import build  # noqa: E402
import entries  # noqa: E402
import page_text  # noqa: E402


class Pages(unittest.TestCase):
    """The pages of the data as they stand, built once; each test plants one fault in a copy."""

    @classmethod
    def setUpClass(cls):
        cls.d = build.load_all()
        cls.files = build.build(cls.d)

    def planted(self, page, old, new):
        self.assertIn(old, self.files[page])
        return {**self.files, page: self.files[page].replace(old, new)}


class Steps(Pages):
    PAGE = "measures/centrality/betweenness.md"

    def test_the_file_is_current(self):
        self.assertEqual((ROOT / entries.OUT).read_text(), entries.current())

    def test_the_pages_give_every_step(self):
        self.assertEqual(build.check_steps(self.d, self.files), [])
        self.assertIn("halved on undirected networks", self.files[self.PAGE])
        self.assertIn("twice the reference value on undirected networks", self.files["findings.md"].split("{#f060}")[1].split("\n## ")[0])

    def test_a_page_that_drops_the_step_is_refused(self):
        bad = build.check_steps(self.d, self.planted(self.PAGE, "halved on undirected networks", "compared"))
        self.assertTrue(any("betweenness/networkit does not give the step" in e for e in bad), bad)

    def test_a_page_that_says_only_agrees_is_refused(self):
        for page in (self.PAGE, "tools/networkit.md"):
            bad = build.check_steps(self.d, self.planted(page, page_text.AGREES_AFTER, "checked, agrees"))
            self.assertTrue(any(page in e for e in bad), bad)

    def test_a_matrix_that_drops_the_step_is_refused(self):
        bad = build.check_steps(self.d, self.planted("matrix.md", "halved on undirected networks", "ok"))
        self.assertTrue(any("matrix.md: betweenness/networkit" in e for e in bad), bad)


if __name__ == "__main__":
    unittest.main()
