"""The generated pages say what stands behind an entry (scripts/page_text.py, scripts/entries.py, scripts/build.py).

    python3 -m unittest discover -s scripts/tests -p 'test_page_text.py'
"""
import collections
import re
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


class Lists(Pages):
    def test_llms_lists_every_file_of_the_data(self):
        self.assertEqual(build.unlisted(self.files), [])
        gone = self.planted("llms.txt", "- data/citations.tsv:", "- data/citations_unread.tsv:")
        self.assertEqual(len(build.unlisted(gone)), 1)
        self.assertIn("data/citations.tsv", build.unlisted(gone)[0])
        held = [f for f, _t in build.OTHER_FILES]
        self.assertEqual(len(build.unlisted(self.files, [*held, "new.json", "schema/new.json"])), 1)       # a new file nobody listed
        self.assertEqual(len(build.unlisted(self.files, [f for f in held if f != "imported.json"])), 1)      # a listed one that is gone
        for f in ("citations.tsv", "agreement/sized.csv", "agreement/states.csv"):
            self.assertIn(f.rsplit("/")[-1], self.files["data.md"])

    def test_an_answer_without_work_is_counted_by_its_status(self):
        """not-established.md counts 30 and answers/lanes.md 14: the page says which are which."""
        counted = [o["entry"] for o in self.d["open"] if o["state"] == "no_work"]
        status = {r["entry"]: r["status"] for r in self.d["corroboration"]}
        trivial = [e for e in counted if status[e] == "trivial"]
        page = self.files["not-established.md"]
        self.assertIn("is `trivial`, %d of them" % len(trivial), page.replace("<code>", "`").replace("</code>", "`"))
        self.assertIn("%d have sources that agree only where the answer takes no work" % len(trivial), (ROOT / "answers" / "lanes.md").read_text())
        self.assertLess(len(trivial), len(counted))

    def test_the_references_say_how_many_works_have_no_recorded_reading(self):
        row = lambda f, w, o: {"file": f, "citation": w, "opened": o}
        text = build.readings([row("a", "Ash 1990", "record"), row("b", "Ash 1990", "paper"), row("a", "Elm 1991", "none")], {("a", "Oak 1992"), ("c", "Ash 1990")})
        self.assertIn("name 3 works", text)
        self.assertIn("For 1 of them", text)
        self.assertIn("the text for 1)", text)
        self.assertIn("the other **2** no reading", text)
        self.assertIn(build.readings(*self.d["readings"]), self.files["references.md"])


class Steps(Pages):
    PAGE = "measures/centrality/betweenness.md"

    def test_the_file_is_current(self):
        self.assertEqual((ROOT / entries.OUT).read_text(), entries.current()[0])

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


class Fitted(Pages):
    """A tool that equals a rule fitted to its own output: the page of the measure says what that is worth."""
    def test_a_page_that_leaves_it_out_is_refused(self):
        page, line = "measures/inference-qap-null-models/network_autocorrelation.md", "</code>: fitted to the tool's output"
        bad = build.check_steps(self.d, self.planted(page, line, "</code>"))
        self.assertEqual(bad, [f"page {page}: network_autocorrelation_correlation_sna of sna does not say that its rule is "
                               "fitted to the tool's output"])
        self.assertIn("no second source", self.files[page])


class Reference(Pages):
    def test_every_page_says_the_same_of_the_reference_value(self):
        """Two pages said two things: "not another tool's answer", and "the other tools' otherwise"."""
        for page in ("index.md", "method.md", "llms.txt"):
            self.assertIn(page_text.REFERENCE, self.files[page])
            rest = self.files[page].replace(page_text.REFERENCE, "").lower()
            self.assertNotRegex(rest, r"reference value\W+(is|:) the (value of the )?published|not another tool's answer")

    def test_what_it_says_of_the_programs_imports_is_so(self):
        """It said "shares no code with any tool", while the programs use NumPy and SciPy, and one of them NetworkX."""
        import ast
        here = {p.stem: p for d in ("harness", "harness/oracles") for p in (ROOT / d).glob("*.py")}
        packages = collections.defaultdict(set)
        todo, seen = sorted(p for n, p in here.items() if n.endswith("definition_oracle")), set()
        self.assertGreater(len(todo), 60)
        while todo:
            p = todo.pop()
            if p in seen:
                continue
            seen.add(p)
            for x in ast.walk(ast.parse(p.read_text())):
                for n in [a.name for a in x.names] if isinstance(x, ast.Import) else [x.module or ""] if isinstance(x, ast.ImportFrom) else []:
                    if n.split(".")[-1] in here:
                        todo.append(here[n.split(".")[-1]])
                    elif n.split(".")[0] not in sys.stdlib_module_names:
                        packages[n.split(".")[0]].add(p.stem)
                        if n == "scipy.sparse.csgraph":
                            packages[n].add(p.stem)
        self.assertEqual(set(packages) - {"derived", "runner"}, {"numpy", "scipy", "scipy.sparse.csgraph", "networkx", "yaml", "conda_lock"})
        self.assertEqual(packages["networkx"], {"centrality_extra_definition_oracle"})
        self.assertEqual(packages["scipy.sparse.csgraph"], {"between_exact"})


class Neutral(Pages):
    BAD = re.compile(r"u32::|\bpreset\b|\bchosen tool\b|connectedness flag|reproduced step for step|none mark|input edge positions|the candidate's|from memory")

    def test_no_definition_describes_one_implementation(self):
        for x in self.d["concepts"] + self.d["measures"]:
            self.assertIsNone(self.BAD.search(x["definition"]), x["id"])
        self.assertIsNotNone(self.BAD.search("PageRank of every node by power iteration, with a GAP-suite preset."))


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

    def test_the_words_of_a_variant_do_not_say_that_it_was_not_run(self):
        entry = lambda said: {"status": "complete", "variants": {"cycle_ratio": said, "cat_other": "documented only."}}
        bad = lambda said: page_text.untrue_notes("cycle_ratio", entry(said), {("cycle_ratio", "boost")}, {"cycle_ratio", "cat_other"}, [])
        self.assertIn("was run, with boost", bad("The largest ratio; documented only.")[0])
        self.assertEqual(bad("The largest ratio."), [])


class EveryValueIsOnAPage(Pages):
    def errs(self, files):
        self.d["entries"] or self.fail("no entries")
        return build.check_steps(self.d, files)

    def test_a_value_taken_off_its_page_is_missed(self):
        self.assertEqual(self.errs(self.files), [])
        page = next(p for p in self.files if p.endswith("/statistical_backbone.md"))
        cut = dict(self.files, **{page: self.files[page].replace("<code>bb_mlf</code>", "")})
        self.assertIn("the value bb_mlf of backbone is not on it", " ".join(self.errs(cut)))
        cut = dict(self.files, **{"method.md": self.files["method.md"].replace("<code>bmatching_greedy_half</code>", "")})
        self.assertIn("the value bmatching_greedy_half of networkx is not on it", " ".join(self.errs(cut)))


class Coverage(Pages):
    def test_the_home_page_counts_what_the_data_holds(self):
        run = {r["measure"] for r in self.d["capabilities"] if r["state"].startswith("checked-")}
        self.assertIn("%d (%d%%)" % (len(run), round(100 * len(run) / len(self.d["measures"]))), self.files["index.md"])

    def test_the_home_page_says_what_the_timings_hold(self):
        row = {"flag": "", "peak_megabytes": ""}
        self.assertIn("2 timing rows, of which 1 is without a flag", page_text.benchmarks([row, {**row, "flag": "load"}]))
        self.assertIn("No row has a memory figure", page_text.benchmarks([row]))
        self.assertIn("1 of them hold a memory figure", page_text.benchmarks([row, {**row, "peak_megabytes": "3"}]))
        self.assertIn(page_text.benchmarks(self.d["hosted"]), self.files["index.md"])

    def test_a_name_is_not_a_definition(self):
        m = {"id": "x", "concept": "c", "name": "Kneser graph", "variant": "Kneser graph", "definition": "Kneser graph."}
        for entry, counts in ((None, False), ({"status": "name_only"}, False), ({"status": "partial", "variants": {"y": "Words."}}, False),
                              ({"status": "partial", "variants": {"x": "Documented for igraph as a graph; not recorded in detail."}}, False),
                              ({"status": "partial", "variants": {"x": "Subsets, joined when disjoint."}}, True)):
            self.assertEqual(page_text.defined(m, entry), counts, entry)


if __name__ == "__main__":
    unittest.main()
