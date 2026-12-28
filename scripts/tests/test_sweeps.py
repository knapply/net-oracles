"""Plants for scripts/sweeps.py: a count over many graphs that no sweep prints is refused, however it is written or lost."""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import sweeps  # noqa: E402


class Counts(unittest.TestCase):
    def test_sentences_that_count(self):
        for text, want in (("On 9,930 of 119,317 random graphs of 4 to 6 nodes the value is wrong.", {9930, 119317}),
                           ("In 97 of 400 calls node 0 gets a score near 0.", {97, 400}),
                           ("The formula equals its scores on 400 random graphs.", {400}),
                           ("Of 200 random directed graphs of 5 to 10 nodes 141 changed.", {200, 141}),
                           ("33 of 200 seeds do this.", {33, 200}),
                           ("It differs on 5 directed fixtures.", {5}),
                           ("On 4,090 networks all but 21 runs are right.", {4090, 21}),
                           ("About 1 percent of small graphs lose cycles.", {1}),
                           ("It fails on about 1 dense graph in 40 of 12 nodes: about 1 in 40.", {1, 40})):
            with self.subTest(text):
                self.assertLessEqual(want, set(sweeps.counts(text)))

    def test_a_sentence_that_goes_on(self):
        for text in ("On 600 of them it raises.", "On the other 40 it does not.", "On 676 the two answers differ."):
            self.assertEqual(sweeps.counts(text), [])
            self.assertEqual(len(sweeps.counts(text, after=True)), 1)

    def test_sentences_that_do_not(self):
        for text in ("0, 2, 0 for the betweenness of the path of 3 nodes.", "On a graph of 2,000 nodes the scores are off by 1e-3.",
                     "One edge of weight 3 counts as three.", "The first node is one of the 3 nodes of degree 5.",
                     "The rule holds on every random graph tried."):
            with self.subTest(text):
                self.assertEqual(sweeps.counts(text), [])


class Plants(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.root = Path(self.dir.name)
        shutil.copytree(ROOT / sweeps.SWEEPS, self.root / sweeps.SWEEPS)
        shutil.copy(ROOT / sweeps.FINDINGS, self.root / sweeps.FINDINGS)

    def tearDown(self):
        self.dir.cleanup()

    def edit(self, name, a, b):
        p = self.root / name
        self.assertIn(a, p.read_text())
        p.write_text(p.read_text().replace(a, b, 1))

    def hit(self, *words):
        found = sweeps.check(self.root)
        self.assertTrue(any(all(w in x for w in words) for x in found), found)

    def test_the_tree(self):
        self.assertEqual(sweeps.check(self.root), [])

    def test_a_changed_number(self):
        self.edit(sweeps.FINDINGS, "1103 of 11164 groups", "110 of 11164 groups")
        self.hit("F030 evidence", "no sweep prints 110")

    def test_a_new_count_without_a_sweep(self):
        findings = json.loads((self.root / sweeps.FINDINGS).read_text())
        f = next(f for f in findings if f["id"] == "F001")
        f["evidence"] += " It happened on 77 of 3,000 random graphs."
        (self.root / sweeps.FINDINGS).write_text(json.dumps(findings))
        self.hit("F001 evidence", "77, 3000")

    def test_a_changed_output(self):
        self.edit(sweeps.SWEEPS / "F113.txt", "InternalError with every seed: 600", "InternalError with every seed: 601")
        self.hit("F113 evidence", "600")

    def test_an_output_that_is_gone_or_empty(self):
        (self.root / sweeps.SWEEPS / "F140.txt").write_text("")
        self.hit("F140.py", "no output is recorded")
        (self.root / sweeps.SWEEPS / "F140.txt").unlink()
        self.hit("F140.py", "no output is recorded")

    def test_a_program_that_is_gone(self):
        (self.root / sweeps.SWEEPS / "F140.py").unlink()
        self.hit("F140.txt", "without its program")

    def test_a_directory_that_is_emptied(self):
        for p in (self.root / sweeps.SWEEPS).glob("F*"):
            p.unlink()
        self.hit("0 sweeps, fewer than")

    def test_a_sweep_of_no_finding(self):
        for end in (".py", ".txt"):
            shutil.copy(self.root / sweeps.SWEEPS / f"F140{end}", self.root / sweeps.SWEEPS / f"F999{end}")
        self.hit("no finding F999")

    def test_an_environment_no_job_runs(self):
        self.edit(sweeps.SWEEPS / "F140.py", "# env: networkit", "# env: infomap")
        self.hit("F140.py", "no job runs the environment infomap")
        self.edit(sweeps.SWEEPS / "F140.py", "# env: infomap", "# env: nowhere")
        self.hit("F140.py", "unknown environment")

    def test_a_program_that_reads_our_networks(self):
        self.edit(sweeps.SWEEPS / "F140.py", "import random\n", "import random\nfrom harness import common\n")
        self.hit("F140.py", "takes something from this repository")

    def test_a_line_that_nothing_needs(self):
        p = self.root / sweeps.NONE
        p.write_text(p.read_text() + "F001\tno such words\tplanted\n")
        self.hit("no sentence of F001 needs")

    def test_a_run_that_prints_something_else(self):
        p = self.root / sweeps.SWEEPS / "F001.py"
        p.write_text('# env: main\nprint("graphs: 3")\n')
        p.with_suffix(".txt").write_text("graphs: 3\n")
        go = lambda: sweeps.run(self.root, "main", ["F001"], sys.executable, False, 60)
        self.assertEqual(go(), 0)
        p.with_suffix(".txt").write_text("graphs: 4\n")
        self.assertEqual(go(), 1)
        p.write_text('# env: main\nprint("graphs: 4")\nraise SystemExit(1)\n')
        self.assertEqual(go(), 1)
        self.assertEqual(sweeps.run(self.root, "main", ["F002"], sys.executable, False, 60), 1)


if __name__ == "__main__":
    unittest.main()
