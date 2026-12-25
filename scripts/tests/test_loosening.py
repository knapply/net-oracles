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
HELD = ENTRY.replace("differs_when: [loops]", "differs_when: [loops]\n      held_on: [kite, star8]")
NOWHERE = "e:\n  applies_to: undirected\n  oracles:\n    a:\n      undefined_when: [undirected]\n"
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
    ("harness/manifest/core.yaml", HELD, "[kite, star8]", "[kite]"),
    ("harness/manifest/core.yaml", HELD, "      held_on: [kite, star8]\n", ""),
    ("harness/manifest/core.yaml", NOWHERE.replace("undefined_when: [undirected]", "only_on: [kite]"), "only_on: [kite]",
     "undefined_when: [undirected]"),
    ("harness/manifest/core.yaml", NOWHERE.replace("undirected]", "loops]"), "undefined_when: [loops]", "only_on: [kite]"),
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
    ("harness/manifest/core.yaml", ENTRY, "[loops]\n", "[loops]\n      held_on: [kite]\n"),
    ("harness/manifest/core.yaml", HELD, "      differs_when: [loops]\n      held_on: [kite, star8]\n", ""),
    ("harness/manifest/core.yaml", NOWHERE, "undefined_when: [undirected]", "only_on: [kite]"),      # it had no value anywhere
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

    def test_a_file_that_is_gone(self):
        """With its last line a file of pins, locks or steps takes every bound it held."""
        kinds = {p: t for p, t, *_ in PLANTS}
        for path in ("harness/declared_pin.toml", "runner/judge.py", "runner/requirements.txt", ".github/workflows/t.yml"):
            self.assertEqual(list(L.loosenings(L.facts({path: kinds[path]}), {})), [f"{path}: - the file"])
        for path in ("harness/golden_missing.tsv", "fuzz/known/oracle_bugs.toml"):          # exceptions gone
            self.assertEqual(L.loosenings(L.facts({path: kinds[path]}), {}), {})

    def test_a_tightening_needs_nothing(self):
        for path, text, old, new in TIGHTER:
            with self.subTest(path=path, old=old, new=new):
                self.assertIn(old, text)
                self.assertEqual(between(path, text, text.replace(old, new, 1)), {})

    def test_a_tag_taken_away_beside_a_nan(self):
        path, key = "fuzz/known/oracle_bugs.toml", KEY + "gives = [nan]\n"
        self.assertEqual(list(between(path, key, key.replace('when = ["loops"]\n', 'cause = "c"\n'))),
                         ['known key e/a/O1: when: ["loops"] -> none'])

    def test_a_key_that_gives_nan_equals_itself(self):
        nan = KEY + "gives = [nan, 1.0]\nother = [2.0, nan]\n"
        self.assertEqual(between("fuzz/known/oracle_bugs.toml", nan, nan + "# a word\n"), {})
        self.assertTrue(between("fuzz/known/oracle_bugs.toml", nan, nan.replace("[nan, 1.0]", "[nan, 3.0]")))

    def test_the_item_says_what_from_and_to(self):
        self.assertEqual(list(between(*PLANTS[0][:2], ENTRY.replace("1.0e-9", "1.0e-4"))), ["e: tolerance rel: 1e-09 -> 0.0001"])


class Ledger(unittest.TestCase):
    ITEM = "e: tolerance rel: 1e-09 -> 0.0001"
    ITEMS = {ITEM: ("e: tolerance rel", "")}
    WHY = "the stopping rule of the method leaves up to this much, computed from the graph in the note"

    def test_what_it_refuses(self):
        good = {"from": "item", "why": self.WHY, "items": list(self.ITEMS)}
        self.assertEqual(L.problems(self.ITEMS, [good], []), [])
        for now, before in (([], []), ([dict(good, why="x")], []), ([good, good], []),
                            ([dict(good, items=[*good["items"], "f: not so"])], []),
                            ([good], [{"why": self.WHY, "items": ["an older one"]}])):
            with self.subTest(now=now, before=before):
                self.assertTrue(L.problems(self.ITEMS, now, before))

    def test_where_a_reason_comes_from_is_held(self):
        said = {"abcdef1234": "The bound of the note takes the place of the flat one. More follows."}
        text = {self.ITEM: ("e: tolerance rel", "a reason of more than five words stands beside it")}
        item, beside = {"from": "item", "why": self.WHY, "items": [self.ITEM]}, {"from": "beside", "items": [self.ITEM]}
        commit = {"from": "commit", "why": said["abcdef1234"], "commits": ["abcdef123"], "items": [self.ITEM]}
        for items, group in ((self.ITEMS, item), (text, beside), (self.ITEMS, commit)):
            self.assertEqual(L.problems(items, [group], [], said), [])
        for what, items, group in (
                ("a commit's message said to be written for the item", self.ITEMS,
                 dict(item, why="The bound of the note takes the place of the flat one, and this is the whole of it.")),
                ("no text beside the rule, or one as old as the base", self.ITEMS, beside),
                ("a text beside the rule that says nothing", {self.ITEM: ("e: tolerance rel", "as above")}, beside),
                ("two places for one reason", text, dict(beside, why=self.WHY)),
                ("a message that is not the commit's", self.ITEMS, dict(commit, why=self.WHY)),
                ("a commit that is not there", self.ITEMS, dict(commit, commits=["1234567"])),
                ("an abbreviation that names any commit", self.ITEMS, dict(commit, commits=["a"])),
                ("not said", self.ITEMS, {"why": self.WHY, "items": [self.ITEM]}),
                ("a person, unproven", self.ITEMS, dict(item, **{"from": "person"}))):
            with self.subTest(what):
                self.assertTrue(L.problems(items, [group], [], said))

    def test_write_keeps_what_was_written_and_drafts_the_rest(self):
        said = {"c1": "A message."}
        mine = {"from": "item", "why": self.WHY, "items": ["e: tolerance rel: 1e-09 -> 1e-05", "gone: x"]}
        items = {**self.ITEMS, "b: y": ("b", "a reason of five words here"), "c: z": ("c", "")}
        got = L.rewrite(items, [mine], [], {"c": "c1"}, said)
        self.assertEqual([(g["from"], g["items"]) for g in got], [("item", [self.ITEM]), ("commit", ["c: z"]), ("beside", ["b: y"])])

    def test_what_is_gone_has_no_reason_beside_it(self):
        old = ENTRY.replace("reason: because", "reason: a text of the base that is old")
        new = old.replace("base that is old", "tree that is new").replace('    b:\n      call: "g()"\n', "")
        self.assertEqual(between("harness/manifest/core.yaml", old, new), {"entry e: - b": ("entry e", "")})

    def test_a_group_of_the_base_stays_and_covers_nothing_new(self):
        old = {"why": self.WHY, "items": list(self.ITEMS)}
        self.assertEqual(L.problems({}, [old], [old]), [])
        self.assertTrue(L.problems(self.ITEMS, [old], [old]))


class NoLoosening(unittest.TestCase):
    """What the rules leave out, each beside the case that looks like it and stays in the list."""

    def items(self, before: dict[str, str], after: dict[str, str]) -> list[str]:
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)

            def git(*a):
                subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-C", d, *a], check=True, capture_output=True)
            git("init", "-q", "-b", "main")
            for files in (before, after):
                for p, t in files.items():
                    (root / p).parent.mkdir(parents=True, exist_ok=True)
                    (root / p).write_text(t)
                git("add", "-A")
                git("commit", "-qm", "x", "--allow-empty")
            return list(L.found(root, "HEAD^1"))

    def pairs(self, path, text, none, some):
        for new in none:
            with self.subTest("no loosening", new=new):
                self.assertEqual(self.items({path: text}, {path: new}), [])
        for new in some:
            with self.subTest("a loosening", new=new):
                self.assertTrue(self.items({path: text}, {path: new}))

    def test_a_renamed_test(self):
        suite = SUITE.replace("def test_b(self):\n        pass", "def test_b(self):\n        self.assertTrue(f())")
        self.pairs("scripts/tests/test_x.py", suite, [suite.replace("test_b", "test_c")],
                   [suite.replace("test_b", "test_c").replace("f()", "True"),
                    suite.replace("    def test_b", '    @unittest.skip("x")\n    def test_c'),
                    suite.replace("class T", '@unittest.skip("x")\nclass U')])

    def test_an_install_without_hashes(self):
        pip = FLOW + "      - run: python -m pip install numpy==2.0\n"
        self.pairs(".github/workflows/t.yml", pip, [FLOW, FLOW + "      - run: python harness/tools/pip_lock.py install x.txt numpy\n"],
                   [pip.replace("      - run: python y.py check\n", "")])
        held = FLOW + "      - run: python -m pip install --require-hashes -r x.txt\n"
        self.pairs(".github/workflows/t.yml", held, [], [pip])

    def test_a_command_on_a_wider_condition(self):
        some = FLOW.replace("- run: python y.py", "- if: a == 'x'\n        run: python y.py")
        self.pairs(".github/workflows/t.yml", some, [FLOW, some.replace("a == 'x'", "a == 'x' || a == 'y'"), some.replace("python y", "python3 y")],
                   [some.replace("a == 'x'", "a == 'y'"), some.replace("y.py check", "y.py")])
        checks = ".github/workflows/checks.yml"
        gone = {".github/workflows/t.yml": FLOW.replace("      - run: python y.py check\n", "")}
        self.assertEqual(self.items({".github/workflows/t.yml": FLOW, checks: FLOW}, gone), [])
        self.assertTrue(self.items({".github/workflows/t.yml": FLOW, checks: some}, gone))

    def test_a_token_where_a_marker_had_stood(self):
        m, g = "harness/manifest/core.yaml", "harness/golden/a/pair/e.csv"
        new = {m: ENTRY.replace("  tolerance", "  non_numbers: [nan]\n  tolerance"), g: "value\nnan\n1\n"}
        self.assertEqual(self.items({m: ENTRY, g: "value\n-1\n1\n"}, new), [])
        self.assertEqual(self.items({m: ENTRY, g: "value\n0\n1\n"}, new), ["e: non_numbers: + nan"])
        self.assertEqual(self.items({m: ENTRY, g: "value\nnan\n1\n"}, new), ["e: non_numbers: + nan"])

    def test_the_exception_to_a_demand(self):
        k = "fuzz/known/oracle_bugs.toml"
        new = {k: KEY.replace("within", 'alone = ["b"]\nwithin')}
        self.assertEqual(self.items({k: KEY, "fuzz/triage.py": "X = 'within'\n"}, new), [])
        self.assertTrue(self.items({k: KEY, "fuzz/triage.py": "X = k.get('alone') or k.get(\"alone\")\n"}, new))

    def test_an_entry_held_elsewhere(self):
        m, two = "harness/manifest/core.yaml", ENTRY + ENTRY.replace("e:", "f:", 1)
        def base(f):
            return {m: two, "harness/golden/definition/pair/e.csv": "e\n1\n", "harness/golden/definition/pair/f.csv": f"f\n{f}\n"}
        self.assertEqual(self.items(base(1), {m: ENTRY}), [])
        self.assertEqual(self.items(base(2), {m: ENTRY}), ["the manifest: entries: - f"])
        self.assertTrue(self.items({**base(1), m: two + '    c:\n      call: "h()"\n'}, {m: ENTRY}))      # a tool only f had
        self.assertTrue(self.items({m: two}, {m: ENTRY}))                                                 # no value to compare

    def test_a_lock_that_holds_more(self):
        one = "d41d8cd98f00b204e9800998ecf8427e"
        lock = f"https://x/a.conda#{one}\nhttps://x/b.conda#{one}\n"
        self.pairs("harness/tools/locks/t.lock", lock, [lock + f"https://x/c.conda#{one}\n", lock.replace(f"b.conda#{one}", f"b.conda#{one}{one}")],
                   [lock.replace(f"https://x/b.conda#{one}\n", ""), lock.replace("b.conda", "b2.conda"), lock.replace(f"b.conda#{one}", "b.conda#" + one[::-1]),
                    lock.replace(f"b.conda#{one}", "b.conda")])

    def test_a_bench_held_to_the_graph(self):
        old = "measures:\n  m:\n    work: {check: {a: 1}}\nlimits:\n  rel: {default: 5, slow: 9}\n"
        self.pairs("bench/measures.yaml", old, [old.replace("{check: {a: 1}}", "{reference: r}"), old.replace(", slow: 9", "")],
                   [old.replace("{check: {a: 1}}", "{}"), old.replace("default: 5, slow: 9", "default: 10")])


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
            (g,) = L.rewrite(items, [], [], L.origins(root, "HEAD^1"), L.messages(root, "HEAD^1"))
            self.assertIn("bound of the stopping rule", g["why"])
            self.assertEqual(L.problems(items, [g], [], L.messages(root, "HEAD^1")), [])


if __name__ == "__main__":
    unittest.main()
