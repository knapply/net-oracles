"""scripts/conventions.py: a row of data/conventions.json says of a side what its manifest block says."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "harness")]
import conventions as cv  # noqa: E402
from common import load_manifest  # noqa: E402


def row(outcome, note="", **more):
    return {"variant": "m", "tool": "t", "outcome": outcome, "differs_when": [], "undefined_when": [], "only_on": [], "note": note, "tolerance": {"rel": 0.0, "abs": 0.0}, **more}


def manifest(**block):
    return {"m": {"oracles": {"definition": {}, "t": {"call": "f", **block}}}}


class Rows(unittest.TestCase):
    def test_a_stale_word_is_found(self):
        """`agrees` over a declared difference, in each form a block can declare one."""
        for block in ({"differs_when": ["loops"]}, {"differs_on": ["kite"]}, {"expect": [{"scale": 2}]}):
            bad = cv.problems([row("agrees", note="n")], manifest(reason="r", **block))
            self.assertTrue(any('outcome is "agrees", by its block "differs"' in b for b in bad), bad)
        for block in ({"undefined_when": ["loops"]}, {"undefined_on": ["kite"]}, {"only_on": ["kite"]}, {"pending_on": ["kite"]}):
            bad = cv.problems([row("agrees")], manifest(**block))
            self.assertTrue(any('by its block "no-value-on-some-inputs"' in b for b in bad), bad)
        self.assertTrue(cv.problems([row("differs", note="n")], manifest()))
        self.assertEqual(cv.problems([row("agrees")], manifest()), [])

    def test_the_lists_follow_too(self):
        right = row("differs", note="n", differs_when=["loops"], differs_on_inputs=["kite"], no_value_on_inputs=["pair"])
        block = manifest(differs_when=["loops"], differs_on=["kite"], undefined_on=["pair"])
        self.assertEqual(cv.problems([right], block), [])
        for wrong in (dict(right, differs_when=[]), dict(right, differs_on_inputs=["pair"]), {k: v for k, v in right.items() if k != "no_value_on_inputs"}):
            self.assertEqual(len(cv.problems([wrong], block)), 1)

    def test_a_side_that_is_gone_and_a_difference_without_a_reason(self):
        self.assertIn("no such side", cv.problems([row("agrees")], {})[0])
        self.assertIn("no such side", cv.problems([dict(row("agrees"), tool="u")], manifest())[0])
        self.assertIn("says why", cv.problems([row("differs", differs_when=["loops"])], manifest(differs_when=["loops"]))[0])
        self.assertEqual(cv.problems([row("documented")], {}), [])

    def test_a_changed_word_brings_its_reason(self):
        b = {"differs_when": ["loops"], "undefined_when": ["null_graph"], "reason": "two\n lines", "undefined_reason": "none"}
        self.assertEqual(cv.due(row("agrees", note="old"), manifest(**b))["note"], "two lines")
        self.assertEqual(cv.due(row("differs", note="old"), manifest(**b))["note"], "old")
        self.assertEqual(cv.due(row("differs", note="old"), manifest(**{"undefined_when": ["null_graph"], "undefined_reason": "none"}))["note"], "none")
        self.assertEqual(cv.due(row("differs", note="old"), manifest(**{}))["note"], "")

    def test_plant_a_side_that_differs_and_has_no_row(self):
        block = manifest(differs_when=["loops"], reason="r")
        self.assertIn("m/t: differs by its block and has no row", cv.problems([], block, {"t"})[0])
        self.assertEqual(cv.problems([], block, {"u"}), [])                # a tool without a page
        for quiet in (manifest(), manifest(undefined_when=["loops"])):
            self.assertEqual(cv.problems([], quiet, {"t"}), [])
        block["m"].update(applies_to="any", tolerance={"rel": 1e-9, "abs": 0})
        new = cv.new_row("m", "t", block, {("m", "t"): ("degree", "manifest.d/x.yaml")})
        self.assertEqual((new["measure"], new["outcome"], new["note"], new["tolerance"]["rel"]), ("degree", "differs", "r", 1e-9))
        self.assertEqual(cv.problems([new], block, {"t"}), [])

    def test_plant_the_rows_of_a_measure_deleted_and_the_file_emptied(self):
        rows, m = json.loads(cv.FILE.read_text()), load_manifest()
        self.assertEqual(cv.problems(rows, m), [])
        cut = [r for r in rows if (r["measure"], r["tool"]) not in (("betweenness", "networkx"), ("betweenness_normalized", "networkx"))]
        gone = [r for r in rows if r not in cut and r["outcome"] == "differs"]
        self.assertGreaterEqual(len(gone), 2)
        self.assertEqual(len(cv.problems(cut, m)), len(gone))
        self.assertGreater(len(cv.problems([], m)), 500)

    def test_plant_another_tolerance(self):
        block = manifest(tolerance={"rel": 1e-6})
        self.assertIn("tolerance", cv.problems([row("agrees")], block)[0])
        self.assertEqual(cv.problems([row("agrees", tolerance={"rel": 1e-6, "abs": 0.0})], block), [])

    def test_a_limit_is_said(self):
        """Whether the entry, the tool's block or the definition's compares by a limit."""
        for where in ("entry", "t", "definition"):
            m = manifest()
            (m["m"] if where == "entry" else m["m"]["oracles"][where])["compare"] = "le"
            self.assertTrue(any('bound is null, by its block "at most"' in b for b in cv.problems([row("agrees")], m)), where)
            self.assertEqual(cv.problems([row("agrees", bound="at most")], m), [])
            self.assertTrue(cv.problems([row("agrees", bound="at least")], m))
        self.assertTrue(cv.problems([row("agrees", bound="at most")], manifest()))

    def test_the_repository(self):
        self.assertEqual(cv.problems(json.loads(cv.FILE.read_text(encoding="utf-8")), load_manifest()), [])

    def test_an_unknown_argument_writes_nothing(self):
        before = cv.FILE.stat().st_mtime_ns
        self.assertEqual([cv.main(a) for a in ([], ["--help"], ["write", "x"])], [2, 2, 2])
        self.assertEqual(cv.FILE.stat().st_mtime_ns, before)


if __name__ == "__main__":
    unittest.main()
