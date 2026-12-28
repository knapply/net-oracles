"""The list of scripts/mutation_campaign.py: every mutation applies to the runner as it is, names
plants the selftest runs, and the alarms a review found unguarded are on it."""
import ast
import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("mutation_campaign", ROOT / "scripts" / "mutation_campaign.py")
mc = importlib.util.module_from_spec(spec)
sys.modules["mutation_campaign"] = mc
spec.loader.exec_module(mc)


class Campaign(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.tmp = Path(d.name)

    def test_every_mutation_applies(self):
        self.assertEqual(mc.apply_problems(), [])

    def test_every_named_plant_is_run(self):
        self.assertEqual(mc.plant_problems(), [])

    def test_a_rewritten_check_is_reported(self):
        (self.tmp / "runner").mkdir()
        for name in {m[1] for m in mc.MUTATIONS}:
            text = (ROOT / "runner" / name).read_text()
            if name == "judge.py":
                text = text.replace("    if math.isinf(a) or math.isinf(b):\n        return False\n", "")
            (self.tmp / "runner" / name).parent.mkdir(parents=True, exist_ok=True)
            (self.tmp / "runner" / name).write_text(text)
        bad = mc.apply_problems(self.tmp)
        self.assertEqual(len(bad), 1)
        self.assertTrue(bad[0].startswith("inf-finite: its check occurs 0 times"), bad)

    def test_the_alarms_once_unguarded_are_listed(self):
        ids = set(mc.by_id())
        self.assertEqual({"inf-finite", "undefined-length", "nothing-judged", "sum", "extremes", "order-statistics", "sample",
                "counts", "nonfinite-positions", "connected", "node-optimal", "merge-optimal", "dominant",
                "finite-labels", "opaque-input", "renamed-answer", "group-sizes", "no-variation"} - ids, set())
        self.assertGreaterEqual(len(mc.MUTATIONS), 137)

    def test_a_plant_without_a_mutation_or_a_reason_is_named(self):
        sys.path.insert(0, str(ROOT))
        from runner.selftest import PLANTS as plants
        self.assertEqual(mc.unproved(plants), [])
        self.assertIn("ZZ: no mutation", " ".join(mc.unproved([*plants, "ZZ"])))
        less = [m for m in mc.MUTATIONS if "JFI" not in m[4]]
        self.assertEqual([x.split(":")[0] for x in mc.unproved(plants, less)], ["JIF", "JFI"])
        self.assertIn("a reason for a plant that a mutation names", mc.unproved(plants, by_reason={**mc.BY_REASON, "JFI": "x"})[-1])
        self.assertIn("does not run", mc.unproved(plants, by_reason={**mc.BY_REASON, "ZZ": "x"})[-1])
        self.assertIn("P13: no mutation", mc.unproved(plants, by_reason={"VSD": "x", "P13": " "})[0])

    def test_killed_survived_and_broken_are_told_apart(self):
        m = mc.by_id()["inf-finite"]
        for seen, state in (({"JIF": "MISSED", "JFI": "MISSED"}, "KILLED"), ({"JIF": "MISSED", "JFI": "flagged"}, "SURVIVED"),
                            ({"JIF": "flagged", "JFI": "flagged"}, "SURVIVED"),
                            ({"JIF": "flagged"}, "BROKEN")):
            with mock.patch.object(mc, "run_selftest", lambda cwd, plants, timeout, seen=seen: (seen, "tail")):
                self.assertEqual(mc.run_mutant(m, self.tmp, 5)[1], state)


class SuitesThatRunNothing(unittest.TestCase):
    """The hosted checks run `python -m unittest discover`, which passes over a function outside a
    TestCase without a word: this file's five were such functions until 24 December 2026."""

    @staticmethod
    def problems(text):
        tree = ast.parse(text)
        loose = [n.name for n in tree.body if isinstance(n, ast.FunctionDef) and n.name.startswith("test")]
        held = [m for n in tree.body if isinstance(n, ast.ClassDef) and n.bases
                for m in n.body if isinstance(m, ast.FunctionDef) and m.name.startswith("test")]
        return loose + ([] if held else ["no test in a class"])

    def test_every_test_file_has_tests_that_unittest_finds(self):
        files = [p for d in ("scripts", "runner", "fuzz", "bench", "sizes", "harness", "answers")
                 for p in sorted((ROOT / d).rglob("test_*.py")) if "tests" in p.parts]
        self.assertGreater(len(files), 50)
        self.assertEqual({str(p.relative_to(ROOT)): self.problems(p.read_text()) for p in files
                          if self.problems(p.read_text())}, {})

    def test_a_loose_test_and_an_empty_file_are_named(self):
        self.assertEqual(self.problems("def test_a():\n    pass\n"), ["test_a", "no test in a class"])
        self.assertEqual(self.problems("class A(T):\n    def test_a(self):\n        pass\n"), [])
