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

    def test_what_an_entry_is_compared_with(self):
        lib = {"igraph": "igraph", "pyigraph": "igraph", "networkx": "networkx"}
        self.assertEqual(entries.against(["definition", "igraph"], "igraph", lib), "definition")
        self.assertEqual(entries.against(["igraph", "networkx/other"], "igraph", lib), "tools")
        self.assertEqual(entries.against(["igraph", "pyigraph"], "igraph", lib), "nothing")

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


class Definitions(unittest.TestCase):
    """No tool is judged on a page without a written definition, and no note says "never run" of what was run."""

    def bad(self, status="partial", note="", ran=(("cycle_ratio", "boost"),)):
        return page_text.untrue_notes("cycle_ratio", {"status": status, "note": note}, set(ran), {"cycle_ratio", "cat_other"}, ["UCINET"])

    def test_a_judged_tool_needs_a_definition(self):
        self.assertIn("no written definition", self.bad("name_only", "Only a name.")[0])
        self.assertEqual(self.bad("name_only", "Documented only, never run.", ran=()), [])

    def test_never_run_is_not_said_of_what_was_run(self):
        self.assertIn("was never run, and it was", self.bad(note="cycle_ratio (Boost) was never run.")[0])
        self.assertIn("of the whole concept", self.bad(note="Documented only (Boost), never run.")[0])
        self.assertEqual(self.bad(note="cat_other (JGraphT) was never run. UCINET's form is documented only, never run."), [])


if __name__ == "__main__":
    unittest.main()
