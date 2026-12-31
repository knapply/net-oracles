"""scripts/prose_numbers.py: a number of a page written by hand that the tree contradicts, or that nothing covers, fails."""
import importlib.util
import re
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("prose_numbers", ROOT / "scripts" / "prose_numbers.py")
pn = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pn)

README = """# x

[![id](https://x.org/0000-0003)](https://x.org/0000-0003)

1. The first of 40 rules (`limit = 7`, [page](a/2.html)).

At most 10% of the rows, of
1,000 values, measured on 3 May.
"""
TABLE = """
badges = '[![id](https://x.org/0000-0003)](https://x.org/0000-0003)'
[[number]]
says = "The first of {40} rules"
file = "a.txt"
count = '^rule'
[[number]]
says = "At most {10}% of the rows"
file = "a.py"
pattern = 'SHARE = ([\\d.]+)'
times = 100
[[number]]
says = "rows, of {1,000} values"
file = "a.py"
pattern = 'MOST = (\\d+)'
[[number]]
says = "measured on {3} May"
record = "the day of the measurement"
"""


class Numbers(unittest.TestCase):
    def world(self, readme=README, table=TABLE, code="SHARE = 0.10\nMOST = 1000\n"):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        root = Path(d.name)
        (root / "data").mkdir()
        (root / "README.md").write_text(readme)
        (root / "data/prose_numbers.toml").write_text(table)
        (root / "a.py").write_text(code)
        (root / "a.txt").write_text("rule\n" * 40)
        return pn.check(root)[0]

    def test_the_tree(self):
        self.assertEqual(pn.check()[0], [])

    def test_a_clean_page(self):
        self.assertEqual(self.world(), [])

    def test_a_changed_number_fails(self):
        for a, b in (("40 rules", "940 rules"), ("10%", "12%"), ("1,000", "1,001"), ("3 May", "4 May")):
            bad = self.world(README.replace(a, b))
            self.assertEqual(len(bad), 1, bad)
            self.assertIn("says " + b.split()[0].rstrip("%"), bad[0])

    def test_a_changed_badge_fails(self):
        self.assertIn("row of badges", self.world(README.replace("org/0000-0003)]", "org/0000-0004)]"))[0])
        self.assertIn("row of badges", self.world(README.replace("[![id]", "[[id]"))[0])

    def test_a_changed_tree_fails(self):
        self.assertIn("a.py has 20", self.world(code="SHARE = 0.20\nMOST = 1000\n")[0])

    def test_a_number_nothing_covers_fails(self):
        self.assertIn("no line of", self.world(README + "\nAnd 12 more.\n")[0])

    def test_a_line_without_its_words_or_its_file_or_its_reason_fails(self):
        self.assertIn("does not say this any more", self.world(table=TABLE + '[[number]]\nsays = "gone {1} words"\nrecord = "a b c d"\n')[0])
        self.assertIn("finds no number", self.world(code="MOST = 1000\n")[0])
        self.assertIn("finds 2 numbers that differ", self.world(code="SHARE = 0.1\nMOST = 1000\nMOST = 2\n")[0])
        self.assertIn("a record in words", self.world(table=TABLE.replace("the day of the measurement", "x"))[0])

    def test_an_emptied_table_leaves_every_number_uncovered(self):
        bad = self.world(table=TABLE.split("[[number]]")[0])
        self.assertGreaterEqual(sum("no line of" in b for b in bad), 4, bad)

    def test_every_number_of_the_page_is_seen_when_it_changes(self):
        """The mistake a person makes, at each place in turn: a digit in front."""
        text = (ROOT / "README.md").read_text()
        rows = pn.tomllib.loads((ROOT / pn.TABLE).read_text())["number"]
        held = {}
        for r in rows:
            for pos, got in pn.spans(text, r["says"]):
                held[pos] = (got, r)
        at = pn.numbers(text)
        self.assertGreater(len(at), 50)
        for pos, got in at:
            r = held[pos][1]
            due = pn.said(r["says"]) if "record" in r else pn.value(ROOT, r)[0]
            self.assertNotEqual("9" + got.replace(",", ""), due.replace(",", ""), got)
            self.assertEqual(got.replace(",", ""), due.replace(",", ""), got)

    COMMIT = "0123456789abcdef0123456789abcdef01234567"

    def pages(self, bench, table, pin="a" * 40):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        root = Path(d.name)
        (root / "data").mkdir()
        (root / "bench").mkdir()
        (root / "README.md").write_text("nothing here\n")
        (root / "bench/README.md").write_text(bench)
        (root / "data/prose_numbers.toml").write_text(table)
        (root / "pin").write_text(f"commit = {pin}\nfiles = 1234\n")
        return root

    HELD = """[[number]]
page = "bench/README.md"
says = "build --commit {%s} --out"
file = "pin"
pattern = '^commit = (\\w+)'
[[number]]
page = "bench/README.md"
says = "holds {999} files of 7"
file = "pin"
pattern = '^files = (\\d+)'
[[number]]
page = "bench/README.md"
says = "holds 999 files of {7}"
record = "a number of no file"
""" % COMMIT

    def test_a_commit_in_a_command_and_a_second_page_are_held_and_written(self):
        """The command that builds the pack names the pinned commit; `write` puts it there, and the words of the table follow."""
        root = self.pages("```sh\nbuild --commit %s --out x 3\n```\nIt holds 999 files of 7.\n" % self.COMMIT, self.HELD)
        bad = pn.check(root)[0]
        self.assertEqual(len(bad), 2, bad)
        self.assertIn("says 0123", bad[0])
        self.assertIn("says 999 where pin has 1234", bad[1])
        self.assertEqual(len(pn.write(root)), 2)
        self.assertEqual(pn.check(root)[0], [])
        self.assertEqual((root / "bench/README.md").read_text(), "```sh\nbuild --commit %s --out x 3\n```\nIt holds 1,234 files of 7.\n" % ("a" * 40))
        self.assertIn('says = "holds 1,234 files of {7}"', (root / "data/prose_numbers.toml").read_text())
        self.assertEqual(pn.write(root), [])
        (root / "bench/README.md").write_text((root / "bench/README.md").read_text() + "```sh\nbuild --commit %s\n```\n" % self.COMMIT)
        self.assertIn("no line of", pn.check(root)[0][0])

    def test_a_line_held_whole_and_the_numbers_of_headings(self):
        page = "## 1. First\n\nSee section 1.\n- Run 55 took 3 to 4 minutes.\n"
        table = '[[passage]]\npage = "bench/README.md"\nstarts = "- Run 55"\nnumbers = "55 3 4"\nrecord = "read off its own page"\n'
        self.assertEqual(pn.check(self.pages(page, table))[0], [])
        self.assertIn("are not those", pn.check(self.pages(page.replace("4 min", "5 min"), table))[0][0])
        self.assertIn("section 2", pn.check(self.pages(page.replace("section 1", "section 2"), table))[0][0])
        self.assertIn("0 lines", pn.check(self.pages(page.replace("- Run", "Run"), table))[0][0])

    def test_the_canaries_are_as_many_as_the_pages_say(self):
        text = (ROOT / "runner/verify.py").read_text()
        n = len(re.findall(r'^    \("[A-Z0-9]+", "', text.split("\nCANARIES = (")[1].split("\n)")[0], re.M))
        self.assertIn(f"outcome {n} of {n}", (ROOT / "runner/JUDGE_YOUR_LIBRARY.md").read_text())
        self.assertEqual(n, 13)
        self.assertIn("plants thirteen canaries", (ROOT / "README.md").read_text())


if __name__ == "__main__":
    unittest.main()
