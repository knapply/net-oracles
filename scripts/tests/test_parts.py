"""scripts/parts.py: every test file runs in exactly one part, and a part cannot pass without its tests."""
import io
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import parts as P  # noqa: E402

GOOD = "import unittest\n\n\nclass {c}(unittest.TestCase):\n    def test_a(self):\n        self.assertEqual({x}, 1)\n"


class Parts(unittest.TestCase):
    def test_each_file_is_in_one_part_whatever_the_times_say(self):
        files, seconds = P.files(), P.times()
        for n in (1, 2, 3, 7):
            for t in (seconds, {}, {"test_gone.py": 1000.0}, dict.fromkeys(files[:3], 500.0)):
                got = P.parts(files, t, n)
                self.assertEqual(sorted(f for p in got for f in p), files)
                self.assertEqual(len(got), n)

    def test_the_long_files_are_spread(self):
        self.assertEqual(P.parts(["a", "b", "c", "d"], {"a": 90, "b": 80, "c": 10, "d": 5}, 2), [["a", "d"], ["b", "c"]])

    def test_a_file_without_a_time_counts_as_the_middle_one(self):
        self.assertEqual(P.parts(["a", "b", "new"], {"a": 30, "b": 20, "x": 1}, 2), [["a"], ["b", "new"]])

    def test_the_committed_times_are_of_files_there_are(self):
        self.assertEqual(sorted(set(P.times()) - set(P.files())), [])

    def test_the_workflow_runs_every_part(self):
        job = yaml.safe_load((ROOT / ".github/workflows/checks.yml").read_text())["jobs"]["scripts"]
        part = job["strategy"]["matrix"]["part"]
        self.assertEqual(part, list(range(1, len(part) + 1)))
        self.assertEqual(set(job["strategy"]["matrix"]), {"part"})
        runs = [s["run"] for s in job["steps"] if "scripts/parts.py run" in s.get("run", "")]
        self.assertEqual(runs, ['python scripts/parts.py run "${{ matrix.part }}/${{ strategy.job-total }}"'])

    def run_on(self, files: dict[str, str], known=None) -> tuple[int, str]:
        with tempfile.TemporaryDirectory() as d:
            for f, t in files.items():
                (Path(d) / f).write_text(t)
            out, path = io.StringIO(), list(sys.path)
            try:
                return P.run(sorted(files), Path(d), out, known=known), out.getvalue()
            finally:
                sys.path[:] = path
                for f in files:
                    sys.modules.pop(f[:-3], None)

    def test_what_makes_a_part_red(self):
        good = GOOD.format(c="A", x=1)
        rc, out = self.run_on({"test_part_x.py": good, "test_part_y.py": GOOD.format(c="B", x=1)})
        self.assertEqual(rc, 0, out)
        self.assertIn("Ran 2 tests", out)
        self.assertIn("test_part_x.py\t0", out)
        for what, text in (("a test that fails", GOOD.format(c="B", x=2)), ("a file that cannot be read", "import no_such_module\n"),
                           ("a file without a test", "x = 1\n")):
            with self.subTest(what):
                self.assertEqual(self.run_on({"test_part_x.py": good, "test_part_y.py": text})[0], 1)

    def test_a_skipped_test_has_its_line(self):
        one = GOOD.format(c="A", x=1).replace("    def", '    @unittest.skip("no tool")\n    def')
        whole = GOOD.format(c="B", x=1).replace("class", '@unittest.skip("no tool")\nclass')
        first = whole.replace("    def", '    @classmethod\n    def setUpClass(cls):\n        raise unittest.SkipTest("no tool")\n\n    def').replace(
            '@unittest.skip("no tool")\n', "")
        module = 'import unittest\n\n\ndef setUpModule():\n    raise unittest.SkipTest("no tool")\n\n\n' + GOOD.format(c="D", x=1).split("\n\n\n", 1)[1]
        for text, name in ((one, "test_part_x.A.test_a"), (whole, "test_part_x.B.test_a"), (first, "test_part_x.B"), (module, "test_part_x")):
            with self.subTest(name):
                f = {"test_part_x.py": text}
                self.assertEqual(self.run_on(f)[0], 0)                               # not on a hosted machine
                rc, out = self.run_on(f, {})
                self.assertEqual(rc, 1, out)
                self.assertIn(f"{name} was skipped (no tool)", out)
                rc, out = self.run_on(f, {name: "no tool there", "test_part_of_another_job.A.test_a": "no tool there"})
                self.assertEqual(rc, 0, out)
        rc, out = self.run_on({"test_part_x.py": GOOD.format(c="A", x=1)}, {"test_part_x.A.test_a": "no tool there"})
        self.assertEqual(rc, 1)
        self.assertIn("test_part_x.A.test_a is listed in scripts/tests/skipped.tsv and was not skipped", out)

    def test_the_committed_list_names_tests_there_are(self):
        for suite, (root, _top) in P.SUITES.items():
            for name in P.listed(suite):
                f, *rest = name.split(" (")[0].split(".")         # a subTest has its parameters behind the name
                text = (root / f"{f}.py").read_text()
                for word in rest:
                    self.assertRegex(text, rf"(?m)^\s*(?:class|def) {word}\b", name)
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "s.tsv"
            for bad in ("a\tb\tc\n", "suite\ttest\twhy\nbench\ttest_a\t\n", "suite\ttest\twhy\nnone\ttest_a\tno tool\n"):
                p.write_text(bad)
                self.assertRaises(SystemExit, P.listed, "bench", p)

    def test_the_other_suites_run_through_the_same_door(self):
        text = "\n".join(p.read_text() for p in sorted((ROOT / ".github/workflows").glob("*.yml")))
        for suite in sorted(set(P.SUITES) - {"scripts"}):
            self.assertIn(f"python scripts/parts.py all {suite}\n", text)


if __name__ == "__main__":
    unittest.main()
