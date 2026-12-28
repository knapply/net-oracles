"""The versions and counts in data/reasons.json come from the data, and a page cannot cite a finding the data
lacks (scripts/reasons.py, scripts/build.py)."""
import contextlib
import copy
import csv
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import build  # noqa: E402
import defects  # noqa: E402
import reasons  # noqa: E402


class Generated(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.d, ignore_errors=True)
        for p in ("tools.json", "findings.json", "capabilities.csv", "entries.csv", "reasons.json", "imported.json", "agreement/states.csv"):
            (self.d / p).parent.mkdir(exist_ok=True)
            shutil.copy(defects.DATA / p, self.d / p)
        self.assertEqual(defects.stale(self.d), [])

    def edit(self, name, f):
        x = json.loads((self.d / name).read_text())
        f(x)
        (self.d / name).write_text(json.dumps(x, indent=1, ensure_ascii=False) + "\n")

    def test_a_new_version_makes_every_text_with_the_old_one_stale(self):
        self.edit("tools.json", lambda ts: next(t for t in ts if t["id"] == "sna").update(version_tested="99.1"))
        self.assertEqual(defects.stale(self.d), ["reasons.json"])
        (self.d / "reasons.json").write_text(defects.files(self.d)[self.d / "reasons.json"])
        self.assertEqual(defects.stale(self.d), [])
        ran = [r for r in json.loads((self.d / "reasons.json").read_text())
               if r["tool"] == "sna" and r["state"] == "checked-convention"]
        self.assertTrue(ran and all("sna 99.1" in r["reason"] and r["tool_version"] == "99.1" for r in ran))

    def test_a_new_count_makes_the_text_stale(self):
        with (self.d / "capabilities.csv").open(newline="") as f:
            rows = list(csv.DictReader(f))
        r = next(r for r in rows if r["state"] == "checked-convention")
        r["comparisons_agreeing"] = "4321"
        (self.d / "capabilities.csv").write_bytes(defects.csv_text(rows, "\r\n").encode())
        self.assertIn("reasons.json", defects.stale(self.d))
        self.assertIn("4321 agree", defects.files(self.d)[self.d / "reasons.json"])

    def test_a_number_typed_into_the_generated_text_is_stale(self):
        def f(rs):
            r = next(r for r in rs if r["state"] == "checked-convention")
            r["reason"] = r["reason"].replace("Of ", "Of 1", 1)
        self.edit("reasons.json", f)
        self.assertEqual(defects.stale(self.d), ["reasons.json"])

    def test_a_version_or_a_count_typed_into_why_is_refused(self):
        tools = {t["id"]: t for t in json.loads((self.d / "tools.json").read_text())}
        rs = json.loads((self.d / "reasons.json").read_text())
        self.assertEqual(reasons.problems(rs, tools), [])
        r = next(r for r in rs if r["state"] == "checked-convention" and r["tool"] == "networkx"
                 and r.get("why_from") != "manifest")          # a person wrote it, not the agreement lane
        why = r["why"]
        for typed in (f"NetworkX {tools['networkx']['version_tested']} drops the loop.", "NetworkX 2.8 drops the loop.",
                      "It differs on 12 comparisons.", "12 differ and 30 agree."):
            r["why"] = why + " " + typed
            with self.subTest(typed=typed):
                self.assertTrue(reasons.problems(rs, tools))


class Build(unittest.TestCase):
    def test_an_unknown_argument_is_refused(self):
        for argv in (["--chek"], ["--check", "extra"], ["--c"]):
            with self.subTest(argv=argv), contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as e:
                build.main(argv)
            self.assertEqual(e.exception.code, 2)

    def test_a_page_that_shows_a_finding_the_data_lacks_is_caught(self):
        d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, d, ignore_errors=True)
        (d / "tools").mkdir()
        (d / "findings.md").write_text("F001 stands; flake code F401x, value 1F600 and AF027 are no findings.\n")
        self.assertEqual(build.check_citations({"F001"}, str(d)), [])
        (d / "findings.md").write_text("## F001\n\nwithdrawn: F027.\n")
        (d / "tools" / "networkx.md").write_text("[a defect](../findings.html#f028)\n")
        self.assertEqual(build.check_citations({"F001"}, str(d)),
                         ["findings.md cites F027, which is not a finding", "tools/networkx.md cites F028, which is not a finding"])
        (d / "tools" / "networkx.md").unlink()
        (d / "findings.md").write_text("replayed (finding F-SIZES-1); the option -F-X\n")      # a working name, never an id
        self.assertEqual(build.check_citations({"F001"}, str(d)), ["findings.md cites F-SIZES-1, which is not a finding"])


class EdgeCases(unittest.TestCase):
    """A finding cited beside an edge case of data/definitions is about that tool, measure and case. HITS of igraph on
    disconnected networks once cited F040, which is about networks without edges."""

    @classmethod
    def setUpClass(cls):
        cls.data = build.load_all()

    def errors(self, concept, case, tool, **new):
        d = copy.deepcopy({k: self.data[k] for k in ("definitions",)}) | {k: v for k, v in self.data.items() if k != "definitions"}
        hit = [e["tools"][tool] for df in d["definitions"].values() for c, x in df["concepts"].items() if c == concept
               for e in x.get("edge_cases", []) if e["case"] == case]
        hit[0].update(new)
        return " ".join(build.check_definitions(d))

    def test_the_repository_holds(self):
        self.assertEqual(build.check_definitions(self.data), [])

    def test_plants(self):
        for (concept, case, tool), new, why in (
                (("hits", "disconnected", "igraph"), dict(finding="F040"), "F040 does not speak of the case"),
                (("walktrap", "self_loops", "igraph"), dict(finding="F010"), "F010 does not speak of the case"),
                (("pagerank", "self_loops", "gephi"), dict(finding="F007"), "F007 is about networkx"),
                (("pagerank", "self_loops", "gephi"), dict(finding="F019"), "F019 is about the measure hits"),
                (("pagerank", "self_loops", "gephi"), dict(finding="F105"), "unknown finding F105"),       # retired
                (("pagerank", "self_loops", "gephi"), dict(finding="F999"), "unknown finding F999"),
                (("pagerank", "self_loops", "gephi"), dict(behaviour="Rank is lost (F105)."), "the text cites F105")):
            self.assertIn(why, self.errors(concept, case, tool, **new))


if __name__ == "__main__":
    unittest.main()
