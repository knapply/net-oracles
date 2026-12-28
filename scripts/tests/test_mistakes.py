"""scripts/mistakes.py: a mistake whose place is gone is named, and the tree is what it was after each."""
import contextlib
import importlib.util
import io
import tempfile
import unittest
from pathlib import Path
from unittest import mock

spec = importlib.util.spec_from_file_location("mistakes", Path(__file__).resolve().parents[1] / "mistakes.py")
mistakes = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mistakes)


class Applies(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name)
        (self.root / "a.txt").write_text("one two\n")
        (self.root / "c.csv").write_text("measure,tool,n,m\nx,igraph,3,0\nx,networkx,9,0\ny,networkx,,0\n")
        p = mock.patch.object(mistakes, "ROOT", self.root)
        p.start()
        self.addCleanup(p.stop)

    def files(self):
        return {p.name: p.read_bytes() for p in self.root.iterdir()}

    def test_planted_a_mistake_whose_place_is_gone(self):
        before = self.files()
        todo = {
            "good": ("a word changed", lambda: mistakes.sub("a.txt", "two", "three")),
            "words": ("words that are gone", lambda: mistakes.sub("a.txt", "four", "five")),
            "file": ("a file that is gone", lambda: mistakes.delete("b.txt")),
            "same": ("nothing changed", lambda: mistakes.keep("a.txt")),
            "half": ("the second place gone", lambda: (mistakes.sub("a.txt", "one", "1"), mistakes.sub("c.csv", "zzz", ""))),
            "new": ("a file added", lambda: mistakes.append("a.txt", "more")),
        }
        self.assertEqual([x.split("\t")[0] for x in mistakes.stale(todo)], ["words", "file", "same", "half"])
        self.assertEqual(self.files(), before)
        self.assertEqual(mistakes.KEEP, {})

    def test_a_count_is_found_by_its_row_whatever_it_is(self):
        mistakes.count("c.csv", "n", measure="x", tool="networkx")
        self.assertIn("x,networkx,10,0\n", (self.root / "c.csv").read_text())
        mistakes.restore()
        for row in ({"measure": "z", "tool": "networkx"}, {"measure": "x"}, {"measure": "y", "tool": "networkx"}):   # none, two, no number
            with self.assertRaises(LookupError):
                mistakes.count("c.csv", "n", **row)

    def test_a_number_that_a_hosted_run_writes_is_taken_from_the_file(self):
        """The plant: the table written anew with other numbers, on which a mistake that names one is gone."""
        head = "tool,seconds,flag\n"
        for rows, want in (("a,2.6047,busy\nb,,\nc,0.0,\nd,0.1057,\ne,3,\n", "d,0.2057,\n"), ("a,7.25,\nd,0.1057,\n", "a,6.25,\n")):
            (self.root / "h.csv").write_text(head + rows)
            mistakes.cell("h.csv", "seconds", mistakes.digit, flag="")
            got = (self.root / "h.csv").read_text().splitlines(keepends=True)
            self.assertEqual([x for x, y in zip(got, (head + rows).splitlines(keepends=True)) if x != y], [want])
            mistakes.restore()
            self.assertEqual((self.root / "h.csv").read_text(), head + rows)
        (self.root / "h.csv").write_text(head + "a,2.6047,busy\n")
        with self.assertRaises(LookupError):
            mistakes.cell("h.csv", "seconds", mistakes.digit, flag="")

    def test_check_fails_where_one_is_gone(self):
        clean = mock.patch.object(mistakes.subprocess, "run", return_value=mock.Mock(stdout=""))
        for old, status in (("two", 0), ("four", 1)):
            with clean, mock.patch.object(mistakes, "M", {"a": ("a word", lambda old=old: mistakes.sub("a.txt", old, "x"))}), \
                    contextlib.redirect_stdout(io.StringIO()) as said:
                self.assertEqual(mistakes.main(["check"]), status)
            self.assertIn(f"1 mistakes, {status} no longer apply", said.getvalue())


if __name__ == "__main__":
    unittest.main()
