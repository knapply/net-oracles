"""scripts/loosening.py: each kind of loosening is planted, and its reverse, a tightening, must need nothing."""
import copy
import json
import re
import subprocess
import sys
import tempfile
import unittest
from fnmatch import fnmatch
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import judging as J  # noqa: E402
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
DELIVERS = "entry\toracle\tdelivers\tgives\ne\ta\tsteps\tthe distances\nf\ta\tvalue\t-\n"
TIED = "fixture\tloops\tclass\nkite\tonce\tunique\nstar8\tonce\tunresolved\n"
RELABEL = '[object]\nedge_group_checks = ["b"]\nexcluded_checks = ["m"]\n[rules]\nexcluded_tags = ["t"]\n'
ASKED = "entry\tkind\ndegree\tnode\nharmonic\tnode\n"
CASE = '{"entry": "e", "tool": "a", "also": ["f", "g"], "settled": "x"}'
KNOWN = '[[known]]\nentry = "e"\ngraph = "k"\nvalue = 6\ntol = 0\n'
SHARE = 'z = 5\n[[total]]\nentries = ["e", "f"]\n'
PLANTS += [
    ("data/findings.json", '[{"id": "F1"}, {"id": "F2"}]', ', {"id": "F2"}', ""),
    ("agreement/delivers.tsv", DELIVERS, "steps\tthe distances", "value\t-"),
    ("agreement/delivers.tsv", DELIVERS, "steps", "object"),
    ("harness/tool_arithmetic.tsv", "file\tline\tkind\tentries\tw\na.py\tx = 2 * y\tformula\te\tw\n", "formula", "input"),
    ("harness/tool_arithmetic.tsv", "file\tline\tkind\tentries\tw\na.py\tx = 2 * y\tformula\te\tw\n", "e\tw\n", "e\tw\na.py\tz = 3\tinput\te\tw\n"),
    # a pair more that may pass unjudged, and one that may pass on smaller networks than before
    ("fuzz/known/open_pairs.tsv", "entry\tside\tagainst\tkind\tmin_n\treason\n", "reason\n", "reason\ne\ta\tb\tunjudged\t100\tw\n"),
    ("fuzz/known/open_pairs.tsv", "entry\tside\tagainst\tkind\tmin_n\treason\ne\ta\tb\tunjudged\t100\tw\n", "\t100\t", "\t50\t"),
    ("fuzz/same_values.tsv", "path\tbefore\tafter\treason\n", "reason\n", "reason\na.py\t12\t34\tw\n"),
    ("harness/zero_division.tsv", "rule\twhat\twords\twhy\nconvention\te\t0 at a node\tw\n", "0 at a node", "1 at a node"),
    ("harness/hits_uniqueness.tsv", TIED, "kite\tonce\tunique", "kite\tonce\tnot_unique"),
    ("harness/inseparable.toml", '[[open]]\nentries = ["e", "f"]\nreason = "r"\n', '"f"]', '"f", "g"]'),
    ("harness/labels.toml", '[names]\nnodes = ["e", "f"]\n[numbers]\ng = "edits"\n', ', "f"', ""),
    ("harness/labels.toml", '[names]\nnodes = ["e", "f"]\n[numbers]\ng = "edits"\n', "[numbers]\n", '[numbers]\nf = "sizes"\n'),
    ("runner/catalog/renaming.tsv", ASKED, "harmonic\tnode\n", ""),
    ("runner/catalog/renaming.tsv", ASKED, "harmonic\tnode", "harmonic\tgraph"),
    ("harness/one_source.tsv", "entry\tfixture\tsources\ne\tg\tdefinition\n", "e\tg\tdefinition\n", "e\tg\tdefinition\nf\tg\tdefinition\n"),
    ("runner/catalog/relabel.toml", RELABEL, '["b"]', "[]"),
    ("runner/catalog/relabel.toml", RELABEL, '["m"]', '["m", "n"]'),
    ("runner/catalog/relabel.toml", RELABEL, '["t"]', '["t", "u"]'),
    ("runner/catalog/graphs.toml", '[k]\nn = 4\n[m]\nn = 5\n', "n = 4", "n = 5"),
    ("runner/catalog/graphs.toml", '[k]\nn = 4\n[m]\nn = 5\n', "[m]\nn = 5\n", ""),
    ("runner/catalog/sampling.toml", SHARE, ', "f"', ""),
    ("runner/catalog/known.toml", KNOWN, "value = 6", "value = 7"),
    ("harness/declared_pin.toml", "unchecked = 5\nopen = 1\n", "open = 1\n", ""),
    ("harness/sizes/limits.yaml", "fns: {a: linear}\nvariants:\n  - {class: dense, match: {fn: b}}\n", "class: dense", "class: linear"),
    ("fuzz/cases/c/case.json", CASE, ', "g"', ""),
    ("fuzz/cases/c/case.json", CASE, '"settled"', '"unstable"'),
    ("fuzz/cases/c/edges.csv", "0,1\n1,2\n", "1,2\n", ""),
    ("harness/fixtures/kite/meta.json", '{"tags": ["loops"]}', '"loops"', '"loops", "directed"'),
    ("runner/adapters/host.py", "LIMIT = 1.5\n", "1.5", "2.5"),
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
    ("data/findings.json", '[{"id": "F1"}]', '"F1"}', '"F1"}, {"id": "F2"}'),
    ("agreement/delivers.tsv", DELIVERS, "value\t-", "steps\tthe distances"),
    ("agreement/delivers.tsv", DELIVERS, "f\ta\tvalue\t-\n", "f\ta\tvalue\t-\ng\ta\tvalue\t-\n"),              # a side that is new
    ("harness/hits_uniqueness.tsv", TIED, "unresolved", "unique"),
    ("runner/catalog/relabel.toml", RELABEL, '["m"]', "[]"),
    ("runner/catalog/renaming.tsv", ASKED, "degree\tnode\n", "degree\tnode\ndensity\tgraph\n"),
    ("harness/one_source.tsv", "entry\tfixture\tsources\ne\tg\tdefinition\n", "e\tg\tdefinition\n", ""),
    ("runner/catalog/graphs.toml", '[k]\nn = 4\n', "n = 4\n", "n = 4\n[m]\nn = 5\n"),
    ("runner/catalog/known.toml", KNOWN.replace("6", "[-1]"), "[-1]", '"NA"'),
    ("fuzz/cases/c/case.json", CASE, '"settled": "x"', '"settled": "y"'),
    ("fuzz/cases/c/case.json", CASE, '"g"]', '"g", "h"]'),
]

# one value of every key, and one that lets more pass; what stands beside it, where the key needs company
MANY = ["karate", "kite"]
ROOM = ({"rel": 1e-9, "abs": 0}, {"rel": 1e-3, "abs": 0})
VALUE = {
    ("entry", "oracles"): ({"a": {"call": "f()"}, "b": {"call": "g()"}}, {"a": {"call": "f()"}}),
    ("entry", "non_numbers"): (["nan"], ["nan", "inf"]),
    **{("oracle", k): (MANY, [*MANY, "star8"]) for k in ("undefined_when", "undefined_on", "differs_when", "differs_on", "pending_on")},
    **{("oracle", k): (MANY, ["kite"]) for k in ("only_on", "held_on", "witness", "exact_on")},
    ("oracle", "expect"): ([{"scale": 2}], [{"scale": 2}, {"scale": 3}]),
    ("entry", "object"): ({"check": "tour", "lines": "l"}, {"check": "cycle", "lines": "l"}),
    ("known", "alone"): (["b"], ["b", "c"]), ("known", "unjudged"): (["b"], ["b", "c"]),
}
BESIDE = {("oracle", "held_on"): {"differs_when": ["loops"]}, ("oracle", "expect"): {"differs_when": ["loops"]}}


def with_key(at, key, x):
    """The text of a manifest, or of a file of known keys, in which one key has the value x (None: it is not there)."""
    entry = {"tolerance": {"rel": 1e-2, "abs": 0}, "oracles": {"a": {"call": "f()"}, "b": {"call": "g()"}}}
    if at == "known":
        r = {"entry": "e", "tool": "a", "group": "G", "what": "r", **({} if x is None else {key: x})}
        return "[[key]]\n" + "".join(f"{k} = " + (("{" + ", ".join(f"{a} = {b}" for a, b in v.items()) + "}") if isinstance(v, dict)
                                                  else json.dumps(v)) + "\n" for k, v in r.items())
    block = entry if at == "entry" else entry["oracles"]["a"]
    block.update(copy.deepcopy(BESIDE.get((at, key), {})))
    block.pop(key, None)
    if x is not None:
        block[key] = x
    return yaml.safe_dump({"e": entry})


def between(path, a, b):
    return L.loosenings(L.facts({path: a}), L.facts({path: b}))


class Plants(unittest.TestCase):
    def test_each_loosening_is_an_item(self):
        for path, text, old, new in PLANTS:
            with self.subTest(path=path, old=old, new=new):
                self.assertIn(old, text)
                self.assertTrue(between(path, text, text.replace(old, new, 1)))

    def test_a_finding_that_moves_to_the_withdrawn_ones_is_no_loosening(self):
        both = ("data/findings.json", "data/findings_withdrawn.json")
        old, moved, gone = (L.facts(dict(zip(both, t))) for t in (('[{"id": "F1"}, {"id": "F2"}]', "[]"), ('[{"id": "F1"}]', '[{"id": "F2"}]'), ('[{"id": "F1"}]', "[]")))
        self.assertEqual(L.loosenings(old, moved), {})
        self.assertEqual(list(L.loosenings(old, gone)), ["the findings: - F2"])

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

    def test_every_key_changed_and_taken_away(self):
        """The table KEYS against what the readers do: the looser value of each key is an item and the stricter none; that the
        key goes, or comes, is an item where its absence lets more pass, or less."""
        for (at, k), key in L.KEYS.items():
            if key.looser == "prose" or (at, k) == ("entry", "oracles"):
                continue
            path = "fuzz/known/oracle_bugs.toml" if at == "known" else "harness/manifest/core.yaml"
            x, y = VALUE.get((at, k), ROOM if key.looser == "greater" else ("one", "other"))
            none, one, loose = (with_key(at, k, v) for v in (None, x, y))
            with self.subTest(of=at, key=k):
                self.assertTrue(between(path, one, loose), "the looser value")
                self.assertEqual(bool(between(path, loose, one)), key.looser == "any change", "the stricter value")
                self.assertEqual(bool(between(path, one, none)), key.absent != "strictest", "the key goes")
                self.assertEqual(bool(between(path, none, one)), key.absent in ("strictest", "change"), "the key comes")

    def test_an_inherited_bound_is_compared_with_what_then_holds(self):
        path, precise = "harness/manifest/core.yaml", with_key("oracle", "precision", {"rel": 1e-10, "abs": 0})
        self.assertEqual(list(between(path, precise, with_key("oracle", "precision", None))),
                         ["e/a: precision rel: 1e-10 -> none (0.01 holds)"])
        same = with_key("oracle", "tolerance", {"rel": 1e-2, "abs": 0})
        self.assertEqual(between(path, same, with_key("oracle", "tolerance", None)), {})
        self.assertEqual(between(path, with_key("oracle", "tolerance", None), same), {})
        self.assertTrue(between(path, with_key("oracle", "tolerance", None), with_key("oracle", "precision", {"rel": 0.5, "abs": 0})))

    def test_the_table_names_every_key_that_exists(self):
        sys.path.insert(0, str(ROOT / "harness"))
        text = (ROOT / "harness/check_manifest.py").read_text()         # it imports the judge: read, not imported
        for at, name in (("entry", "ENTRY_KEYS"), ("oracle", "ORACLE_KEYS")):
            have = set(re.findall(r'"(\w+)"', re.search(rf"^{name} = \{{(.*?)\}}", text, re.M | re.S)[1]))
            self.assertEqual(have, {k for a, k in L.KEYS if a == at})
        used = {k for f in ("conventions", "harness", "oracle_bugs")
                for r in L.tomllib.loads((ROOT / f"fuzz/known/{f}.toml").read_text())["key"] for k in r}
        self.assertEqual(used - {k for a, k in L.KEYS if a == "known"}, set())

    def test_every_file_that_says_what_passes_has_a_reader_or_a_reason(self):
        files = subprocess.run(["git", "ls-files"], cwd=ROOT, check=True, capture_output=True, text=True).stdout.splitlines()
        bare = [f for f in files if f.startswith(L.WATCHED) and L.reader(f) is None
                and not any(fnmatch(f, p) for p in (*L.UNREAD, *L.PACK_PINS))]
        self.assertEqual(bare, [])
        self.assertEqual([p for p in L.UNREAD if not any(fnmatch(f, p) for f in files)], [])

    def test_a_network_that_is_gone(self):
        case = L.facts({"fuzz/cases/c/case.json": CASE, "fuzz/cases/c/edges.csv": "0,1\n"})
        self.assertEqual(list(L.loosenings(case, {})), ["fuzz/cases/c: - the network"])
        self.assertEqual(L.loosenings({}, case), {})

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

    CODE = "runner/verify.py: cannot_fail(): does 123456789abc -> cba987654321"

    def test_a_change_of_judging_code_says_what_it_lets_pass(self):
        items = {self.CODE: ("runner/verify.py: cannot_fail(): does", "")}
        good = {"from": "item", "lets_pass": "fewer", "why": self.WHY, "items": [self.CODE]}
        self.assertEqual(L.problems(items, [good], []), [])
        said = {"abcdef1234": "One word. More."}
        for g in ({k: v for k, v in good.items() if k != "lets_pass"}, dict(good, lets_pass="nothing"), dict(good, why="short"),
                  {"from": "commit", "why": said["abcdef1234"], "commits": ["abcdef1234"], "items": [self.CODE]}):
            with self.subTest(g):
                self.assertTrue(L.problems(items, [g], [], said))
        self.assertTrue(L.problems(self.ITEMS, [{"from": "item", "lets_pass": "more", "why": self.WHY, "items": [self.ITEM]}], []))

    def test_a_second_change_of_a_function_needs_its_own_reason(self):
        first = {"from": "item", "lets_pass": "fewer", "why": self.WHY, "items": [self.CODE]}
        again = self.CODE.replace("cba987654321", "000000000000")
        (g,) = L.rewrite({again: ("runner/verify.py: cannot_fail(): does", "")}, [first], [], {}, {})
        self.assertEqual((g["lets_pass"], g["items"]), ("", [again]))
        self.assertIn(self.WHY, g["why"])
        self.assertTrue(L.problems({again: ("x", "")}, [g], []))

    def test_write_keeps_what_was_written_and_drafts_the_rest(self):
        said = {"c1": "A message."}
        mine = {"from": "item", "why": self.WHY, "items": ["e: tolerance rel: 1e-09 -> 1e-05", "gone: x"]}
        items = {**self.ITEMS, "b: y": ("b", "a reason of five words here"), "c: z": ("c", "")}
        got = L.rewrite(items, [mine], [], {"c": "c1"}, said)
        self.assertEqual([(g["from"], g["items"]) for g in got], [("item", [self.ITEM]), ("commit", ["c: z"]), ("beside", ["b: y"])])

    def test_what_is_gone_has_no_reason_beside_it(self):
        WHY = "The bound is the one that the stopping rule of the tool leaves, as its documentation says of it."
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

    def test_a_label_of_the_base_is_corrected_beside_it(self):
        WHY = "The bound is the one that the stopping rule of the tool leaves, as its documentation says of it."
        old = {"from": "item", "lets_pass": "the same", "why": WHY, "items": ["f: does a -> b"]}
        right = {"item": "f: does a -> b", "said": "the same", "lets_pass": "more", "why": WHY}
        self.assertEqual(L.miscorrected([right], [], [old]), [])
        self.assertEqual(L.miscorrected([right], [right], [old]), [])
        self.assertEqual(L.corrections(L.correction_text(right)), [right])
        for wrong in ({**right, "item": "f: does a -> c"}, {**right, "said": "fewer"}, {**right, "lets_pass": "the same"},
                      {**right, "lets_pass": "less"}, {**right, "why": "It was wrong."}, {k: v for k, v in right.items() if k != "why"}):
            self.assertTrue(L.miscorrected([wrong], [], [old]), wrong)
        self.assertTrue(L.miscorrected([], [right], [old]))                  # history stays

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


class Code(unittest.TestCase):
    """The code that judges, in a repository: the record of the base against the functions of the tree."""
    OLD = {"runner/verify.py": "def cannot_fail(x):\n    \"\"\"Whether.\"\"\"\n    return x > 1\n\n\ndef other(x):\n    return cannot_fail(x)\n",
           "scripts/key_teeth.py": "from runner import verify\n\n\ndef small_plants(v):\n    return [v, verify.other(v)]\n",
           "scripts/bib.py": "def names(x):\n    return x\n",
           "harness/oracles/cores_networkx_oracle.py": "import networkx as nx\n\n\ndef f(g):\n    return nx.core_number(g)\n"}

    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = Path(d.name)
        self.git("init", "-q", "-b", "main")
        self.commit(self.OLD)

    def git(self, *a):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-C", str(self.root), *a], check=True,
                              capture_output=True, text=True).stdout

    def commit(self, files, record=True):
        for p, t in files.items():
            (self.root / p).parent.mkdir(parents=True, exist_ok=True)
            (self.root / p).write_text(t)
        if record:
            (self.root / J.RECORD).parent.mkdir(parents=True, exist_ok=True)
            (self.root / J.RECORD).write_text(J.text_of(J.judged(J.tree_files(self.root))))
        self.git("add", "-A")
        self.git("commit", "-qm", "x", "--allow-empty")

    def changed(self, path, old, new):
        self.assertIn(old, self.OLD[path])
        self.commit({path: self.OLD[path].replace(old, new)})
        got = [i.partition(" does ")[0] for i in L.found(self.root, "HEAD^1")]
        self.git("reset", "-q", "--hard", "HEAD^1")
        return got

    def test_a_changed_body(self):
        verify, teeth, oracle = "runner/verify.py", "scripts/key_teeth.py", "harness/oracles/cores_networkx_oracle.py"
        for path, old, new, what in ((verify, "    return x > 1", "    return False\n    return x > 1", "cannot_fail():"),
                                     (verify, "x > 1", "x >= 1", "cannot_fail():"), (verify, "x > 1", "x > 1e-2", "cannot_fail():"),
                                     (teeth, "    return [v", "    return []\n    return [v", "small_plants():"),
                                     (oracle, "nx.core_number(g)", "nx.core_number(nx.Graph(g))", "the file:"),
                                     (verify, "def other(x):\n    return cannot_fail(x)\n", "", "other():")):
            with self.subTest(path=path, new=new):
                self.assertEqual(self.changed(path, old, new), [f"{path}: {what}"])

    def test_words_and_layout_are_no_change_and_a_check_of_our_files_is_not_held(self):
        v = "runner/verify.py"
        for path, old, new in ((v, "Whether.", "Whether not."), (v, "return x > 1", "return (x >  # a word\n            1)"),
                               (v, "def cannot_fail(x)", "def cannot_fail(x: int) -> bool"), ("scripts/bib.py", "return x", "return 2 * x"),
                               (v, "def other(x)", "def another(x)")):
            with self.subTest(new=new):
                self.assertEqual(self.changed(path, old, new), [])

    def test_a_base_older_than_the_rule_is_compared_from_the_first_record_on(self):
        self.git("rm", "-q", J.RECORD)
        self.commit({}, record=False)
        old = self.git("rev-parse", "HEAD").strip()
        self.commit({"runner/verify.py": self.OLD["runner/verify.py"].replace("> 1", "> 2")}, record=False)
        self.assertEqual(L.of_code(self.root, old), {})
        self.commit({})                                                     # the rule comes, with the code as it is
        self.assertEqual(L.of_code(self.root, old), {})
        self.commit({"runner/verify.py": self.OLD["runner/verify.py"].replace("> 1", "> 3")})
        self.assertEqual(len(L.of_code(self.root, old)), 1)

    def test_a_record_that_moves_is_no_new_start(self):
        self.git("rm", "-q", J.RECORD)
        self.commit({J.FIRST_AT: J.text_of(J.judged(J.tree_files(self.root)))}, record=False)
        first = self.git("rev-parse", "HEAD").strip()
        self.git("rm", "-q", J.FIRST_AT)
        self.commit({"runner/verify.py": self.OLD["runner/verify.py"].replace("> 1", "> 3")})
        self.assertEqual(len(L.of_code(self.root, first)), 1)
        # and a base older than the record: the first record is the one before the move
        self.git("checkout", "-q", "--orphan", "other")
        self.git("rm", "-q", "--cached", J.RECORD)
        (self.root / J.RECORD).unlink()
        self.commit({"runner/verify.py": self.OLD["runner/verify.py"]}, record=False)
        bare = self.git("rev-parse", "HEAD").strip()
        self.commit({J.FIRST_AT: J.text_of(J.judged(J.tree_files(self.root)))}, record=False)
        self.git("rm", "-q", J.FIRST_AT)
        self.commit({"runner/verify.py": self.OLD["runner/verify.py"].replace("> 1", "> 3")})
        self.assertEqual(len(L.of_code(self.root, bare)), 1)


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
