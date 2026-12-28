"""scripts/citations.py: a work named in a source file has a line that says what was opened of it."""
import importlib.util
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
spec = importlib.util.spec_from_file_location("citations", ROOT / "scripts" / "citations.py")
citations = importlib.util.module_from_spec(spec)
spec.loader.exec_module(citations)

LINE = {"file": "a.py", "citation": "Brandes 2001", "opened": "abstract", "where": "a place", "holds": "an algorithm"}


class Works(unittest.TestCase):
    def test_names(self):
        self.assertEqual(citations.works("as in Freeman (1977); Pons and Latapy 2006"), {"Freeman 1977", "Pons and Latapy 2006"})

    def test_a_name_broken_over_two_lines_of_a_comment_is_read(self):
        self.assertEqual(citations.works("# by Clauset, Newman and\n# Moore (2004)"), {"Clauset, Newman and Moore 2004"})

    def test_a_date_is_no_work(self):
        self.assertEqual(citations.works("in December 2026"), set())


class Register(unittest.TestCase):
    def bad(self, found=(("a.py", "Brandes 2001"),), rows=(LINE,), pin=0, old=()):
        return citations.problems(set(found), list(rows), pin, set(old))

    def test_a_covered_name_passes(self):
        self.assertEqual(self.bad(), [])

    def test_a_new_name_without_a_line_is_found(self):
        self.assertIn("a.py names Moore 1959", self.bad(found=(("a.py", "Brandes 2001"), ("a.py", "Moore 1959")))[0])

    def test_the_line_of_one_file_does_not_cover_another(self):
        self.assertIn("b.py names Brandes 2001", self.bad(found=(("a.py", "Brandes 2001"), ("b.py", "Brandes 2001")))[0])

    def test_a_line_that_nothing_needs_is_found(self):
        self.assertIn("no longer names it", self.bad(found=())[0])

    def test_a_line_without_its_facts_is_found(self):
        for change in ({"where": ""}, {"holds": " "}, {"opened": "memory"}):
            self.assertIn("line 1 takes", self.bad(rows=(dict(LINE, **change),))[0], change)

    def test_a_record_holds_nothing_of_the_content(self):
        self.assertIn("a record says nothing", self.bad(rows=(dict(LINE, opened="record"),))[0])
        self.assertEqual(self.bad(rows=(dict(LINE, opened="record", holds="named alone"),)), [])

    def test_the_old_list_only_falls(self):
        old = {("c.py", "Burt 1992"), ("d.py", "Burt 1992")}
        found = {("a.py", "Brandes 2001")} | old
        self.assertEqual(self.bad(found=found, old=old, pin=2), [])
        self.assertIn("may only fall", self.bad(found=found, old=old, pin=1)[0])
        self.assertIn("lower it", self.bad(found=found, old=old, pin=3)[0])
        self.assertIn("no longer names it", self.bad(old=old, pin=2)[0])


class Tree(unittest.TestCase):
    def test_a_name_planted_in_a_source_file_is_found(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "runner").mkdir()
            (Path(d) / "runner" / "x.py").write_text('"""The rule of Nobody and Noone (1901)."""\n')
            self.assertEqual(citations.named(Path(d)), {("runner/x.py", "Nobody and Noone 1901")})

    def test_a_reason_repeated_from_the_manifest_is_counted_there(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            for f, text in (("harness/manifest/a.yaml", "by Nobody (1901)"), ("data/reasons.json", '"by Nobody (1901) and Noone (1902)"'),
                            ("data/conventions.json", '"by Nobody (1901) and Noone (1902)"')):
                (Path(d) / f).parent.mkdir(parents=True, exist_ok=True)
                (Path(d) / f).write_text(text)
            self.assertEqual(citations.named(Path(d)), {("harness/manifest/a.yaml", "Nobody 1901"), ("data/reasons.json", "Noone 1902"),
                                                            ("data/conventions.json", "Noone 1902")})

    def test_the_tree_passes(self):
        self.assertEqual(citations.main(["check"]), 0)


if __name__ == "__main__":
    unittest.main()
