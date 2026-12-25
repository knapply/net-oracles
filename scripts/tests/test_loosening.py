"""scripts/loosening.py: each kind of loosening is planted, and its reverse, a tightening, must need nothing."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import loosening as L  # noqa: E402

ENTRY = """e:
  tolerance: {rel: 1.0e-9, abs: 0}
  oracles:
    a:
      call: "f()"
      expect: [{scale: 2}]
      differs_when: [loops]
      differs_on: [karate]
      reason: because
    b:
      call: "g()"
"""
KEY = '[[key]]\nentry = "e"\ntool = "a"\ngroup = "O1"\nwhen = ["loops"]\nwithin = {abs = 0.01}\nwhat = "r"\n'
SUITE = "import unittest\n\n\nclass T(unittest.TestCase):\n    def test_a(self):\n        pass\n\n    def test_b(self):\n        pass\n"
FLOW = """on:
  schedule:
    - cron: "1 2 * * *"
  push:
    paths: ["a/**", "b/**"]
jobs:
  j:
    steps:
      - run: python x.py check
      - run: python y.py check
"""
# (path, text, old, new): the change loosens
PLANTS = [
    ("harness/manifest/core.yaml", ENTRY, "1.0e-9", "1.0e-4"),
    ("harness/manifest/core.yaml", ENTRY, "[loops]", "[loops, directed]"),
    ("harness/manifest/core.yaml", ENTRY, "[karate]", "[karate, kite]"),
    ("harness/manifest/core.yaml", ENTRY, "      expect: [{scale: 2}]\n", ""),
    ("harness/manifest/core.yaml", ENTRY, '    b:\n      call: "g()"\n', ""),
    ("harness/manifest/core.yaml", ENTRY, '      call: "g()"\n', '      call: "g()"\n      undefined_when: [directed]\n'),
    ("harness/manifest/core.yaml", ENTRY, '      call: "g()"\n', '      call: "g()"\n      tolerance: {rel: 1.0e-3, abs: 0}\n'),
    ("fuzz/known/oracle_bugs.toml", KEY, "abs = 0.01", "abs = 1.0"),
    ("fuzz/known/oracle_bugs.toml", KEY, "within = {abs = 0.01}\n", ""),
    ("fuzz/known/oracle_bugs.toml", KEY, 'when = ["loops"]\n', ""),
    ("fuzz/known/oracle_bugs.toml", KEY, KEY, KEY + KEY.replace("O1", "O2")),
    ("harness/value_ranges.tsv", "measure\tlow\thigh\twhy\ne\t-1\t1\tr\nf\t0\t1\tr\n", "-1\t1", "-1\t100"),
    ("harness/value_ranges.tsv", "measure\tlow\thigh\twhy\ne\t-1\t1\tr\nf\t0\t1\tr\n", "f\t0\t1\tr\n", ""),
    ("harness/golden_missing.tsv", "entry\toracle\tfixture\treason\n", "reason\n", "reason\ne\ta\tkarate\tx\n"),
    ("harness/declared_pin.toml", "unchecked = 5\n", "5", "6"),
    ("runner/judge.py", 'T = {"rel": 1e-9}\nCAP = 1e-6\n', "1e-9", "1e-7"),
    ("runner/judge.py", 'T = {"rel": 1e-9}\nCAP = 1e-6\n', "CAP = 1e-6\n", ""),
    ("runner/selftest.py", 'PLANTS = ["A", "K2"]\n', ', "K2"', ""),
    ("scripts/tests/test_x.py", SUITE, "def test_b", "def check_b"),
    ("scripts/tests/test_x.py", SUITE, "    def test_b", '    @unittest.skip("later")\n    def test_b'),
    ("scripts/tests/test_x.py", SUITE, "class T", '@unittest.skipIf(True, "x")\nclass T'),
    ("runner/requirements.txt", "networkx==3.7 \\\n    --hash=sha256:aa\n", "3.7", "3.6.1"),
    ("runner/catalog/known.toml", '[[known]]\nentry = "e"\ngraph = "k"\nvalue = 6\ntol = 0\n', "tol = 0", "tol = 1"),
    (".github/workflows/t.yml", FLOW, "      - run: python y.py check\n", ""),
    (".github/workflows/t.yml", FLOW, "python y.py check", "python y.py check || true"),
    (".github/workflows/t.yml", FLOW, ', "b/**"', ""),
    (".github/workflows/t.yml", FLOW, '  schedule:\n    - cron: "1 2 * * *"\n', ""),
    (".github/workflows/t.yml", FLOW, "      - run: python y.py", "      - if: false\n        run: python y.py"),
    (".github/workflows/t.yml", FLOW, "      - run: python y.py", "      - continue-on-error: true\n        run: python y.py"),
]
# changes that hold something more strictly, or not at all less
TIGHTER = [
    ("harness/manifest/core.yaml", ENTRY, "1.0e-9", "1.0e-12"),
    ("harness/manifest/core.yaml", ENTRY, "differs_when: [loops]\n", "differs_when: []\n"),
    ("harness/manifest/core.yaml", ENTRY, "reason: because", "reason: another word"),
    ("fuzz/known/oracle_bugs.toml", KEY, "0.01", "0.001"),
    ("harness/declared_pin.toml", "unchecked = 5\n", "5", "4"),
    ("scripts/tests/test_x.py", SUITE, "class T", "class U(unittest.TestCase):\n    def test_c(self):\n        pass\n\n\nclass T"),
    (".github/workflows/t.yml", FLOW, "      - run: python y.py", "      - if: ${{ !cancelled() }}\n        run: python y.py"),
    (".github/workflows/t.yml", FLOW, '    paths: ["a/**", "b/**"]\n', ""),
]


def between(path, a, b):
    return L.loosenings(L.facts({path: a}), L.facts({path: b}))


class Plants(unittest.TestCase):
    def test_each_loosening_is_an_item(self):
        for path, text, old, new in PLANTS:
            with self.subTest(path=path, old=old, new=new):
                self.assertIn(old, text)
                self.assertTrue(between(path, text, text.replace(old, new, 1)))

    def test_a_tightening_needs_nothing(self):
        for path, text, old, new in TIGHTER:
            with self.subTest(path=path, old=old, new=new):
                self.assertIn(old, text)
                self.assertEqual(between(path, text, text.replace(old, new, 1)), {})

    def test_the_item_says_what_from_and_to(self):
        self.assertEqual(list(between(*PLANTS[0][:2], ENTRY.replace("1.0e-9", "1.0e-4"))), ["e: tolerance rel: 1e-09 -> 0.0001"])


class Ledger(unittest.TestCase):
    ITEMS = {"e: tolerance rel: 1e-09 -> 0.0001": ("e: tolerance rel", "")}
    WHY = "the stopping rule of the method leaves up to this much, computed from the graph in the note"

    def test_what_it_refuses(self):
        good = {"why": self.WHY, "items": list(self.ITEMS)}
        self.assertEqual(L.problems(self.ITEMS, [good], []), [])
        for now, before in (([], []), ([dict(good, why="x")], []), ([good, good], []),
                            ([dict(good, items=[*good["items"], "f: not so"])], []),
                            ([good], [{"why": self.WHY, "items": ["an older one"]}])):
            with self.subTest(now=now, before=before):
                self.assertTrue(L.problems(self.ITEMS, now, before))

    def test_a_group_of_the_base_stays_and_covers_nothing_new(self):
        old = {"why": self.WHY, "items": list(self.ITEMS)}
        self.assertEqual(L.problems({}, [old], [old]), [])
        self.assertTrue(L.problems(self.ITEMS, [old], [old]))


class Whole(unittest.TestCase):
    def test_a_repository_from_the_change_to_the_reason(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)

            def git(*a):
                subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-C", d, *a], check=True, capture_output=True)
            git("init", "-q", "-b", "main")
            f = root / "harness/manifest/core.yaml"
            f.parent.mkdir(parents=True)
            f.write_text(ENTRY)
            git("add", "-A")
            git("commit", "-qm", "one")
            f.write_text(ENTRY.replace("1.0e-9", "1.0e-4"))
            self.assertEqual(list(L.found(root, "HEAD")), ["e: tolerance rel: 1e-09 -> 0.0001"])
            git("commit", "-qam", "The tolerance is the bound of the stopping rule, which the note derives.")
            items = L.found(root, "HEAD^1")
            (g,) = L.rewrite(items, [], [], L.origins(root, "HEAD^1"), root)
            self.assertIn("bound of the stopping rule", g["why"])
            self.assertEqual(L.problems(items, [g], []), [])


if __name__ == "__main__":
    unittest.main()
