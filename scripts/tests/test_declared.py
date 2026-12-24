"""scripts/declared.py: what it refuses, on hand-made declarations (the plants on the committed
tree run in `scripts/declared.py check` itself)."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import declared as dc  # noqa: E402

K = ("e", "x")


def cell(state, how="tags", **more):
    return dict({"fixture": "g", "state": state, "how": how}, **more)


def probs(block, cells=(), listed=None, pin=None, cases=None, undefined=None):
    listed = {} if listed is None else listed
    return dc.problems({K: block}, {K: list(cells)}, listed, len(listed) if pin is None else pin,
                       cases or {}, undefined or {})


class Declared(unittest.TestCase):
    def test_a_checked_declaration_that_holds(self):
        b = {"differs_when": ["loops"], "expect": [{"values": [0]}]}
        self.assertEqual(probs(b, [cell("differs", fits=True, detail="")]), [])

    def test_a_new_declaration_without_expect_is_refused(self):
        b = {"differs_when": ["loops"]}
        got = probs(b, [cell("differs")])
        self.assertEqual(len(got), 1)
        self.assertIn("a declared difference with no expect", got[0])
        self.assertEqual(probs(b, [cell("differs")], {K: "tags"}), [])

    def test_the_list_may_only_shrink(self):
        b = {"differs_when": ["loops"]}
        self.assertIn("may only shrink", probs(b, [cell("differs")], {K: "tags"}, pin=0)[0])
        self.assertIn("lower the pin", probs(b, [cell("differs")], {K: "tags"}, pin=2)[0])
        e = dict(b, expect=[{"values": [0]}])
        self.assertIn("has an expect by now", probs(e, [cell("differs", fits=True, detail="")], {K: "tags"})[0])

    def test_a_wrong_value_under_the_declaration_is_refused(self):
        b = {"differs_when": ["loops"], "expect": [{"values": [0]}]}
        got = probs(b, [cell("differs", fits=False, detail="index 0: 5 against 1 fits none of values")])
        self.assertEqual(len(got), 1)
        self.assertIn("not the declared difference (values [0])", got[0])

    def test_a_tag_that_never_differs_is_refused_without_a_witness(self):
        b = {"differs_when": ["loops"], "expect": [{"values": [0]}]}
        got = probs(b, [cell("agrees"), cell("agrees")])
        self.assertEqual(len(got), 1)
        self.assertIn("agrees with the established value on every tagged fixture (2)", got[0])
        w = dict(b, witness=["c"])
        self.assertEqual(probs(w, [cell("agrees")], cases={"c": {"loops"}}), [])
        self.assertIn("is no case", probs(w, [cell("agrees")])[0])
        self.assertIn("carries none of the tags", probs(w, [cell("agrees")], cases={"c": {"weighted"}})[0])
        self.assertIn("drop the witness", probs(w, [cell("differs", fits=True, detail="")],
                                                cases={"c": {"loops"}})[0])

    def test_a_one_sided_form_needs_the_end_of_the_range_it_leaves_open(self):
        for e, form, end in (("density_simple", "ge", None), ("e", "ge", "high"), ("e", "le", "low")):
            got = dc.range_problems({(e, "x"): {"expect": [{form: True}]}})
            self.assertEqual(len(got), int(end is not None), got)
            if end:
                self.assertIn(f"no {end} end", got[0])
        self.assertEqual(dc.range_problems({K: {"expect": [{"values": [0]}]}}), [])

    def test_the_plant_past_the_range(self):
        self.assertEqual(dc.past_the_range([0.5, 1.0], [0.2, 1.0], [{"ge": True}], (0.0, 1.0)), [11.5, 1.0])
        self.assertEqual(dc.past_the_range([0.1], [0.2], [{"le": True}], (0.0, 1.0)), [-7.5])
        self.assertIsNone(dc.past_the_range([0.1], [0.2], [{"ge": True}], (0.0, float("inf"))))

    def test_both_directions_need_a_reason(self):
        b = {"differs_when": ["directed", "undirected"], "expect": [{"values": [0]}]}
        got = probs(b, [cell("differs", fits=True, detail="")])
        self.assertEqual(len(got), 1)
        self.assertIn("names both directed and undirected", got[0])
        self.assertEqual(probs(dict(b, everywhere="ties that no tag marks"),
                               [cell("differs", fits=True, detail="")]), [])
        u = {"undefined_when": ["directed", "undirected"]}
        self.assertIn("undefined_when names both", dc.problems({}, {}, {}, 0, {}, {K: u})[0])
        self.assertEqual(dc.problems({}, {}, {}, 0, {}, {K: dict(u, everywhere="why")}), [])

    def test_everywhere_names_every_direction_the_entry_has(self):
        b = {"differs_when": ["undirected"], "expect": [{"values": [0]}], "everywhere": "ties that no tag marks"}
        cells = {K: [cell("differs", fits=True, detail="")]}
        self.assertIn("everywhere without every direction", dc.problems({K: b}, cells, {}, 0, {}, {})[0])
        self.assertEqual(dc.problems({K: b}, cells, {}, 0, {}, {}, {K[0]: {"undirected"}}), [])
        self.assertIn("everywhere without every direction", dc.problems({K: b}, cells, {}, 0, {}, {}, {K[0]: {"directed"}})[0])


if __name__ == "__main__":
    unittest.main()
