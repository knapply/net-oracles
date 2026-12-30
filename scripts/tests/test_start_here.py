"""The page "Start here" says what the files hold (scripts/start_here.py), and its links lead somewhere.

    python3 -m unittest discover -s scripts/tests -p 'test_start_here.py'

Every number of the page is read from the tree when it is built, and a sentence that the files do not bear out stops the
build. Each test here plants one fault in a copy of the files that the page reads and sees the build refuse it; the last
class runs the library that runner/JUDGE_YOUR_LIBRARY.md prints and holds the quoted verdict to what the runner prints.
"""
import os
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT)]
import build  # noqa: E402
import start_here  # noqa: E402


class Page(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = build.load_all()
        cls.files = build.build(cls.d)
        cls.text = cls.files["start.md"]
        cls.method = cls.files["method.md"]

    def setUp(self):
        """A copy of what the page reads of the tree: the network, its reference outputs for the two entries, the record and the summary."""
        self.root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.root)
        for rel in [f"harness/fixtures/{start_here.NETWORK}/edges.csv", start_here.RECORD, "data/agreement/summary.json", start_here.GUIDE]:
            self.copy(rel)
        for tool in os.listdir(ROOT / "harness" / "golden"):
            for entry in (start_here.ENTRY, start_here.NORMALIZED):
                rel = f"harness/golden/{tool}/{start_here.NETWORK}/{entry}.csv"
                if (ROOT / rel).exists(): self.copy(rel)

    def copy(self, rel):
        os.makedirs(os.path.dirname(os.path.join(self.root, rel)), exist_ok=True)
        shutil.copy(ROOT / rel, os.path.join(self.root, rel))

    def edit(self, rel, old, new):
        fp = os.path.join(self.root, rel)
        text = start_here.read(fp)
        self.assertIn(old, text, rel)
        with open(fp, "w", encoding="utf-8") as f: f.write(text.replace(old, new, 1))

    def helpers(self):
        return {"table": build.table, "esc": build.esc, "code": build.code, "state_tag": build.state_tag, "cite": lambda k: k,
                "coverage": {"measures": 1, "checked": 1, "listed": 1}, "n_run": 1, "n_small": 1}

    def page(self, method=None):
        return start_here.page(self.d, self.helpers(), method or self.method, self.root)

    def refused(self, what):
        with self.assertRaises(start_here.Unheld) as e: self.page()
        self.assertIn(what, str(e.exception))

    def test_the_copy_builds_and_the_table_is_that_of_the_files(self):
        text = self.page()
        ref, twice = start_here.golden("definition"), start_here.golden(start_here.DIFFERENT)
        top = ref.index(max(ref))
        self.assertEqual(twice[top], 2 * ref[top])
        row = "<tr><td>%d</td><td>%s</td><td>%s</td><td>%s</td></tr>" % (top, start_here.num(ref[top]), start_here.num(ref[top]), start_here.num(twice[top]))
        self.assertIn(row, text)
        self.assertIn(row, self.text)
        for v, x in enumerate(ref):                                  # every row of the page, from the files
            self.assertIn("<tr><td>%d</td><td>%s</td>" % (v, start_here.num(x)), self.text)
        self.assertEqual(len(re.findall(r"<tr><td>\d+</td>", self.text)), len(ref))

    def test_the_counts_of_the_first_lines_are_those_of_the_home_page(self):
        cov = build.page_text.coverage(self.d["measures"], self.d["concepts"], self.d["definitions"], self.d["capabilities"])
        self.assertIn("of %d measures listed, %d have a tool that was run and checked" % (cov["measures"], cov["checked"]), self.text)
        run = sum(1 for t in self.d["tools"] if t["role"] == "checked")
        self.assertIn("This site runs %d tools" % run, self.text)
        self.assertIn("(%d run," % run, self.files["index.md"])

    def test_a_source_that_is_said_to_agree_and_does_not(self):
        self.edit(f"harness/golden/networkx/{start_here.NETWORK}/{start_here.ENTRY}.csv", "\n14\n", "\n14.00001\n")
        self.refused("alone differs")

    def test_an_answer_that_is_not_twice_the_reference(self):
        self.edit(f"harness/golden/{start_here.DIFFERENT}/{start_here.NETWORK}/{start_here.ENTRY}.csv", "\n28\n", "\n27\n")
        self.refused("twice the reference value")

    def test_a_different_answer_that_came_to_agree(self):
        shutil.copy(os.path.join(self.root, f"harness/golden/definition/{start_here.NETWORK}/{start_here.ENTRY}.csv"),
                    os.path.join(self.root, f"harness/golden/{start_here.DIFFERENT}/{start_here.NETWORK}/{start_here.ENTRY}.csv"))
        self.refused("alone differs")

    def test_a_printed_table_that_is_not_the_reference_rounded(self):
        self.edit(f"harness/golden/published/{start_here.NETWORK}/{start_here.NORMALIZED}.csv", "0.222", "0.223")
        self.refused("rounded to three decimals")

    def test_a_network_whose_hanging_node_is_tied_in(self):
        fp = os.path.join(self.root, f"harness/fixtures/{start_here.NETWORK}/edges.csv")
        with open(fp, "a", encoding="utf-8") as f: f.write("7,9\n")
        with self.assertRaises(start_here.Unheld): self.page()

    def test_a_planted_fault_that_was_missed(self):
        self.edit("data/agreement/summary.json", '"ok": true', '"ok": false')
        self.refused("planted")

    def test_a_record_that_names_other_values_than_the_table(self):
        self.edit(start_here.RECORD, "index 7: 28.0 against 14.0", "index 7: 27.0 against 14.0")
        self.refused("recorded verdict")

    def test_a_record_without_its_last_line(self):
        fp = os.path.join(self.root, start_here.RECORD)
        lines = start_here.read(fp).split("\n")
        with open(fp, "w", encoding="utf-8") as f: f.write("\n".join(x for x in lines if not x.startswith("verify ")))
        self.refused("last line")

    def test_the_ten_words_are_sentences_of_the_method_page(self):
        listed = re.findall(r"^- \*\*(.+?)\*\*: (.*)$", self.text.split("## Ten words")[1], re.M)
        self.assertEqual([w for w, _s in listed], list(start_here.WORDS))
        self.assertEqual(len(listed), 10)
        for word, sentence in listed:
            self.assertIn(sentence.rstrip("."), self.method, word)
        with self.assertRaises(start_here.Unheld):
            self.page(self.method.replace("- **Oracle**:", "- **Source**:"))

    def test_the_phrase_for_an_answer_no_convention_explains_is_the_runners(self):
        said = re.search(r"reads `([^`]+)`, with the smallest network", self.text)[1]
        self.assertIn(said, (ROOT / "runner" / "readings.py").read_text())


class Links(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = build.build(build.load_all())

    def broken(self, old=None, new=None, page="start.md"):
        files = self.files
        if old:
            self.assertIn(old, files[page])
            files = {**files, page: files[page].replace(old, new)}
        return start_here.broken_links(("start.md", "index.md"), files)

    def test_every_link_of_the_page_and_of_the_home_page_leads_somewhere(self):
        self.assertEqual(self.broken(), [])
        self.assertGreater(len(re.findall(r"\]\(|href=", self.files["start.md"])), 60)

    def test_a_page_that_is_not_there(self):
        self.assertEqual(len(self.broken("](matrix.html)", "](matrices.html)")), 1)

    def test_an_anchor_that_its_page_does_not_hold(self):
        self.assertEqual(len(self.broken("method.html#reference-value)", "method.html#reference-values)")), 1)
        self.assertEqual(len(self.broken('href="start.html#path-library"', 'href="start.html#path-author"', "index.md")), 1)
        self.assertEqual(len(self.broken("{#path-library}", "{#path-author}")), 1)        # the home page leads there

    def test_a_file_of_the_repository_that_is_gone(self):
        self.assertEqual(len(self.broken("harness/oracles/core_definition_oracle.py)", "harness/oracles/core_oracle.py)")), 1)

    def test_a_section_that_the_guide_does_not_have(self):
        self.assertEqual(len(self.broken("#3-read-the-answer)", "#3-read-the-verdict)")), 1)

    def test_every_box_of_the_map_is_a_link_and_stands_in_the_list_under_it(self):
        part = self.files["start.md"].split("{#parts}")[1].split("## Three paths")[0]
        boxes = re.findall(r'<g class="b [a-z]*"><a href="([^"]+)"><rect[^>]*/><text class="h"[^>]*>([^<]+)</text>', part)
        self.assertEqual(len(boxes), 8)
        for href, head in boxes:
            line = next(x for x in part.split("\n") if re.match(r"\d+\. \*\*%s\*\*" % re.escape(head), x))
            self.assertIn("](%s)" % href, line)


class Verdict(unittest.TestCase):
    """The lines that the page quotes are what the runner prints for the guide's library today."""

    @classmethod
    def setUpClass(cls):
        cls.ran = start_here.run()

    def test_the_record_is_what_the_runner_prints(self):
        self.assertEqual(start_here.stale(ran=self.ran), [])

    def test_a_runner_that_says_something_else_is_noticed(self):
        wrongs, fails, last = self.ran
        self.assertEqual(len(start_here.stale(ran=([w.replace("2 times", "3 times") for w in wrongs], fails, last))), 1)
        self.assertEqual(len(start_here.stale(ran=(wrongs, [f for f in fails if "/definition:" not in f], last))), 1)
        self.assertEqual(len(start_here.stale(ran=(wrongs, fails, last.replace("verify fails", "verify passes")))), 1)

    def test_the_library_judged_is_the_one_the_guide_prints(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(sorted(start_here.printed_library(d)), ["adapter.py", "candidate.toml", "entries.toml"])


if __name__ == "__main__":
    unittest.main()
