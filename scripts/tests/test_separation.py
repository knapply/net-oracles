"""The scan for measures no network tells apart (scripts/separation.py), on a small planted harness.

    python3 -m unittest discover -s scripts/tests -p 'test_separation.py'
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import separation  # noqa: E402

ENTRY = """{name}:
  params: {{fn: {name}}}
  applies_to: any
{more}  tolerance: {{rel: {rel}, abs: 0}}
  oracles:
    definition:
      call: planted
{block}"""
NETWORKS = {"dot": 1, "triangle": 3, "square": 4}


class Planted(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = Path(d.name)
        for g, n in NETWORKS.items():
            (self.root / "fixtures" / g).mkdir(parents=True)
            (self.root / "fixtures" / g / "meta.json").write_text(json.dumps(
                {"n": n, "directed": False, "weighted": False, "tags": ["onemode"] + ["edgeless"] * (n == 1)}))
        (self.root / "manifest").mkdir()
        self.text = ""

    def entry(self, name, values, rel="1.0e-9", more="", block=""):
        """One entry with the lines of its reference on each network."""
        self.text += ENTRY.format(name=name, rel=rel, more=more, block=block)
        for g, lines in values.items():
            p = self.root / "golden" / "definition" / g
            p.mkdir(parents=True, exist_ok=True)
            (p / f"{name}.csv").write_text("value\n" + "".join(f"{x}\n" for x in lines))

    def references(self):
        (self.root / "manifest" / "planted.yaml").write_text(self.text)
        return separation.References(self.root)

    def found(self):
        return set(separation.pairs(self.references()))

    def test_equal_everywhere_is_found_and_one_network_is_enough_to_part(self):
        self.entry("a", {"triangle": [1, 2], "square": [3, 4]})
        self.entry("b", {"triangle": [1, 2], "square": [3, 4]})
        self.entry("c", {"triangle": [1, 2], "square": [3, 5]})
        self.assertEqual(self.found(), {("a", "b")})

    def test_the_comparison_is_by_numbers_and_the_entry_s_tolerance(self):
        self.entry("a", {"triangle": ["0.1"]})
        self.entry("b", {"triangle": ["1.0e-1"]})
        self.entry("c", {"triangle": ["0.1000000000001"]})
        self.entry("d", {"triangle": ["0.1001"]})
        self.assertEqual(self.found(), {("a", "b"), ("a", "c"), ("b", "c")})

    def test_a_pass_in_one_direction_keeps_the_pair(self):
        self.entry("exact", {"triangle": [1.0]}, rel="0")
        self.entry("loose", {"triangle": [1.001]}, rel="0.1")
        self.assertEqual(self.found(), {("exact", "loose")})

    def test_a_bound_is_read_as_a_value(self):
        self.entry("bound", {"triangle": [5]}, more="  compare: ge\n")
        self.entry("above", {"triangle": [7]})
        self.entry("same", {"triangle": [5]})
        self.assertEqual(self.found(), {("bound", "same")})

    def test_an_answer_that_does_not_take_the_form_is_no_pass(self):
        """Rows, single numbers and a nan in one answer (the statistics of a model's terms) have no order, so
        no sorted answer is equal to it."""
        self.entry("mixed", {"triangle": [2, 1]})
        self.entry("ordered", {"triangle": [1, 2]}, more="  compare: sorted\n")
        self.assertEqual(self.found(), {("mixed", "ordered")})
        block = separation.refs.reference_block
        rows = lambda v, spec: [(float("nan"), 1.0), float("nan"), 2.0] if v == [2, 1] else block(v, spec)  # noqa: E731
        with mock.patch.object(separation.refs, "reference_block", rows):
            self.assertEqual(self.found(), set())

    def test_only_a_side_that_stands_is_a_reference(self):
        """Equal on the triangle; on the square the side of `b` that differs is declared to, and the side
        of `c` is undefined, so neither parts anything."""
        self.entry("a", {"triangle": [1], "square": [2]})
        self.entry("b", {"triangle": [1], "square": [9]}, block="      differs_on: [square]\n      reason: planted\n")
        self.entry("c", {"triangle": [1], "square": [9]},
                   block="      undefined_on: [square]\n      undefined_reason: planted\n")
        self.assertEqual(self.found(), {("a", "b"), ("a", "c"), ("b", "c")})

    def test_a_node_alone_tells_nothing(self):
        self.entry("a", {"dot": [0]})
        self.entry("b", {"dot": [0]})
        self.assertEqual(self.found(), set())

    def check(self, **data):
        return separation.check(self.references(), data)

    def test_every_pair_needs_a_line_and_every_line_a_pair(self):
        for name, last in (("a", 4), ("b", 4), ("c", 4), ("d", 5)):
            self.entry(name, {"triangle": [1], "square": [last]})
        full = [{"entries": ["a", "b", "c"], "reason": "one quantity"}]
        self.assertEqual(self.check(equal=full, open_pairs=0), [])
        with self.subTest("a new pair"):
            got = self.check(equal=[{"entries": ["a"], "with": ["b", "c"], "reason": "one quantity"}], open_pairs=0)
            self.assertEqual(len(got), 1)
            self.assertIn("b and c: no network tells them apart (square, triangle)", got[0])
        with self.subTest("a line that no longer holds"):
            got = self.check(equal=[*full, {"entries": ["a", "d"], "reason": "stale"}], open_pairs=0)
            self.assertEqual(got, ["a and d: listed, but told apart on square: drop the line"])
        with self.subTest("a name the manifest does not have"):
            got = self.check(equal=[*full, {"entries": ["a", "z"], "reason": "gone"}], open_pairs=0)
            self.assertEqual(got, ["a and z: listed, but the manifest has no entry z: drop the line"])
        with self.subTest("no reason"):
            self.assertEqual(self.check(equal=[{"entries": ["a", "b", "c"], "reason": " "}], open_pairs=0),
                             ["equal a, b, c: no reason"])
        with self.subTest("a pair listed twice"):
            got = self.check(equal=[*full, {"entries": ["b", "a"], "reason": "again"}], open_pairs=0)
            self.assertEqual(got, ["a and b: listed more than once"])

    def test_a_copy_whose_tools_all_differ_is_refused(self):
        """b has a's value and its one tool is declared to differ from it on every network: the value is counted at a, and
        nothing holds the tool. Where the tool stands on one network, or the entry is a bound on it, b reads it."""
        two = {"triangle": [1, 2], "square": [3, 4]}
        listed = [{"entries": ["a", "b"], "reason": "one quantity"}]
        tool = "    sna:\n      call: planted\n"
        for g in ("triangle", "square"):
            for name, last in (("a", 4), ("b", 9)):
                p = self.root / "golden" / "sna" / g
                p.mkdir(parents=True, exist_ok=True)
                (p / f"{name}.csv").write_text("value\n" + ("1\n2\n" if g == "triangle" else f"3\n{last}\n"))
        for block, copies in (("      differs_when: [undirected]\n", 1), ("      differs_on: [square]\n", 0),
                              ("      differs_when: [undirected]\n      compare: le\n", 0)):
            with self.subTest(block):
                self.text = ""
                self.entry("a", two, block=tool)
                self.entry("b", two, block=tool + block)
                got = self.check(equal=listed, open_pairs=0)
                self.assertEqual([x for x in got if "b is a copy of a" in x], got)
                self.assertEqual(len(got), copies)

    def test_the_open_pairs_are_pinned(self):
        self.entry("a", {"triangle": [1]})
        self.entry("b", {"triangle": [1]})
        block = [{"entries": ["a", "b"], "reason": "needs a weighted network"}]
        self.assertEqual(self.check(open=block, open_pairs=1), [])
        self.assertIn("may only fall", self.check(open=block, open_pairs=0)[0])
        self.assertIn("lower it", self.check(open=block, open_pairs=2)[0])

    def test_an_entry_whose_reference_never_varies_is_left_to_its_own_check(self):
        self.entry("a", {"dot": [1], "triangle": [1], "square": [1]})
        self.entry("b", {"triangle": [1], "square": [1]})
        self.assertEqual(self.found(), set())


if __name__ == "__main__":
    unittest.main()
