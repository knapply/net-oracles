"""scripts/declared.py: what it refuses, on hand-made declarations (the plants on the committed
tree run in `scripts/declared.py check` itself)."""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "harness"))
import declared as dc  # noqa: E402
import yaml  # noqa: E402
from runner import declared as dmod, objects, references as refs  # noqa: E402

K = ("e", "x")


def cell(state, how="tags", **more):
    return {"fixture": "g", "state": state, "how": how, **more}


def probs(block, cells=(), listed=None, pin=None, cases=None, undefined=None):
    listed = {} if listed is None else listed
    return dc.problems({K: block}, {K: list(cells)}, listed, len(listed) if pin is None else pin,
                       cases or {}, undefined or {})


class BoundsOnListedNetworks(unittest.TestCase):
    B = {"differs_when": ["loops"], "differs_on": ["g"], "expect": [{"values": [0]}, {"within": {"abs": 0.5, "only_on": ["g"]}}]}

    def test_the_form_holds_on_its_networks_alone(self):
        there, elsewhere = dmod.forms_on(self.B["expect"], "g"), dmod.forms_on(self.B["expect"], "h")
        self.assertEqual(there, [{"values": [0]}, {"within": {"abs": 0.5}}])
        self.assertEqual(elsewhere, [{"values": [0]}])
        self.assertIsNone(dmod.forms_on(None, "g"))
        self.assertTrue(dmod.holds(there, [1.4], [1.0], {})[0])
        self.assertFalse(dmod.holds(there, [1.6], [1.0], {})[0])
        self.assertIs(dmod.holds(elsewhere, [1.4], [1.0], {})[0], False)

    def test_a_reader_that_forgets_the_network_stops(self):
        with self.assertRaisesRegex(ValueError, "forms_on"):
            dmod.holds(self.B["expect"], [1.4], [1.0], {})

    def test_malformed_lists(self):
        def bad(on, covered=("g", "h")):
            return dmod.problems([{"within": {"abs": 0.5, "only_on": on}}], covered=covered)
        self.assertEqual(bad(["g"]), [])
        for on in ([], "g", ["g", "g"]):
            self.assertIn("a list of networks, each once", bad(on)[0])
        self.assertIn("no network that the block's difference covers", bad(["nowhere"])[0])
        self.assertIn("belongs to a block of the manifest", bad(["g"], None)[0])
        self.assertIn("finite, not negative, not all zero", dmod.problems([{"within": {"only_on": ["g"]}}], covered=("g",))[0])

    def test_a_network_where_nothing_needs_the_bound(self):
        ok = [cell("differs", "fixtures", fits=True, detail="", needless=False), cell("differs", fixture="h", fits=True, detail="")]
        self.assertEqual(probs(self.B, ok), [])
        for c, said in ((cell("agrees", "fixtures"), "the tool agrees there"),
                        (cell("no_comparator", "fixtures"), "nothing to compare there"),
                        (cell("no_output", "fixtures"), "nothing to compare there"),
                        (cell("differs", "fixtures", fits=True, detail="", needless=True), "another form of the block")):
            self.assertIn(said, "".join(probs(self.B, [c, ok[1]])))
        self.assertIn("not the declared difference", probs(self.B, [cell("differs", "fixtures", fits=False, detail="", needless=False), ok[1]])[0])
        # no output of the tool is committed yet, on any network
        self.assertEqual(probs(self.B, [cell("no_output", "fixtures"), cell("no_output", fixture="h")]), [])

    def test_every_other_network_keeps_a_form(self):
        import check_manifest as cm
        self.assertEqual(cm.bare_networks(self.B, {"g", "h"}), [])
        alone = dict(self.B, expect=self.B["expect"][1:])
        self.assertIn("no form holds on h", cm.bare_networks(alone, {"g", "h"})[0])
        self.assertIn("outside the corpus", cm.bare_networks(alone, {"g"})[0])
        self.assertEqual(cm.bare_networks({"differs_on": ["g"], "expect": alone["expect"]}, {"g"}), [])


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


class Plants(unittest.TestCase):
    """The plants on a small tree: one entry whose only documented side differs on a tag."""

    def tree(self, d, blocks):
        h = Path(d)
        (h / "manifest").mkdir()
        (h / "manifest" / "area.yaml").write_text(yaml.safe_dump({
            e: {"params": {"fn": "x"}, "applies_to": "any", "tolerance": {"rel": 0, "abs": 1e-6},
                "oracles": {"definition": {"call": "d"},
                            "networkx": {"call": "n", "differs_when": ["loops"], "reason": "r", "expect": x}}}
            for e, x in blocks.items()}))
        (h / "fixtures" / "g").mkdir(parents=True)
        (h / "fixtures" / "g" / "meta.json").write_text(
            '{"n": 2, "directed": false, "weighted": false, "tags": ["loops"]}')
        (h / "fixtures" / "g" / "edges.csv").write_text("from,to\n0,1\n1,1\n")
        for o, v in (("definition", "0\n2\n"), ("networkx", "0\n4\n")):
            (h / "golden" / o / "g").mkdir(parents=True)
            for e in blocks:
                (h / "golden" / o / "g" / f"{e}.csv").write_text("value\n" + v)
        return h

    def test_the_tags_plant_takes_a_block_without_a_wrong_value(self):
        """The first block in order can carry a wrong value; the plant of tags that never differ
        would overwrite it, and the wrong value would be reported as missed."""
        # the count holds one value between one and two tolerances for each block that can carry it
        for blocks, count in (({"a": [{"scale": 2}], "b": [{"values": {"is": [4], "at": [1]}}]}, 6),      # both can: one gives it up; b its constant elsewhere, twice
                              ({"a": [{"scale": 2}], "b": [{"within": {"abs": 1e300}}]}, 3)):   # b admits any number
            with tempfile.TemporaryDirectory() as d:
                h = self.tree(d, blocks)
                decls, cells = dc.survey(h)
                self.assertEqual([c["fits"] for cs in cells.values() for c in cs], [True, True])
                n, flagged, missed = dc.plants(decls, cells, h)
                self.assertEqual((n, flagged, missed), (count, count, []))

    def test_a_reading_that_is_not_at_hand_excuses_no_wrong_value(self):
        """The two declarations whose plant was counted as missed: the tool's own value fits a plain form, the
        reading beside it has no output yet, and a wrong value is then undecided, which fails the check too."""
        import json
        with tempfile.TemporaryDirectory() as d:
            h = self.tree(d, {"a": [{"same_as": "definition/a_as_n"}, {"values": {"is": [4], "at": [1]}}]})
            decls, cells = dc.survey(h)
            self.assertEqual([c["fits"] for c in cells[("a", "networkx")]], [True])
            _d, planted = dc.survey(h, lambda e, o, g, t, others: [0.0, 9.0])
            got = dc.problems(decls, planted, {}, 0, {}, {})
            self.assertEqual(len(got), 1)
            self.assertIn("a/networkx on g: ", got[0])
            self.assertIn("not at hand: definition/a_as_n", got[0])
            # a block that never differs, for the tags plant to leave the wrong value where it is
            self.assertNotIn("a wrong value under its expect was not refused", json.dumps(dc.plants(decls, cells, h)[2]))

    def test_the_plant_goes_where_the_reading_is_at_hand(self):
        import shutil
        with tempfile.TemporaryDirectory() as d:
            h = self.tree(d, {"a": [{"same_as": "definition/a_as_n"}, {"values": {"is": [4], "at": [1]}}], "b": [{"values": {"is": [4], "at": [1]}}]})
            for root in (h / "fixtures", h / "golden" / "definition", h / "golden" / "networkx"):
                shutil.copytree(root / "g", root / "h")
            (h / "golden" / "definition" / "h" / "a_as_n.csv").write_text("value\n0\n4\n")
            decls, cells = dc.survey(h)
            seen = []
            real = dc.cell_problems
            dc.cell_problems = lambda k, b, c: seen.append((k[0], c["fixture"], c.get("fits", ""))) or real(k, b, c)
            try:
                self.assertEqual(dc.plants(decls, cells, h)[2], [])
            finally:
                dc.cell_problems = real
            self.assertIn(("a", "h", False), seen)
            self.assertNotIn(("a", "g", None), seen)

    def test_a_constant_that_passes_anywhere_is_missed(self):
        from unittest import mock
        with tempfile.TemporaryDirectory() as d:
            h = self.tree(d, {"b": [{"values": {"is": [4], "at": [1]}}]})
            decls, cells = dc.survey(h)
            self.assertEqual(dc.place_plants(decls, cells, h), (1, 1, []))
            real = dc.not_due(decls["b", "networkx"], cells["b", "networkx"][0], None)
            self.assertEqual(real, [4.0, 2.0])
            anywhere = lambda place, other, graph=None, same=None: lambda i, x: True  # noqa: E731
            with mock.patch.object(dmod.places, "due", anywhere), mock.patch.object(dc, "not_due", lambda b, c, g: real):
                missed = dc.place_plants(decls, cells, h)[2]
            self.assertEqual(len(missed), 2, missed)

    def test_a_plant_that_the_check_does_not_name_is_missed(self):
        with tempfile.TemporaryDirectory() as d:
            h = self.tree(d, {"a": [{"scale": 2}], "b": [{"values": {"is": [4], "at": [1]}}]})
            decls, cells = dc.survey(h)
            real = dc.cell_problems
            dc.cell_problems = lambda k, b, c: []
            try:
                self.assertTrue(dc.plants(decls, cells, h)[2])
            finally:
                dc.cell_problems = real

    def test_wrong_values_by_mode(self):
        sets = refs.mode_values([(0.0, 1.0), (2.0,)], "sets")
        g = objects.Graph(3, False, [(0, 1, 1.0), (1, 2, 1.0)])
        for t, x, e, mode in (([2.0, 4.0], [1.0, 2.0], [{"scale": 2}], "sorted"),
                              (refs.mode_values([(0.0,), (2.0,)], "sets"), sets, [{"le": True}], "sets"),
                              (sets, refs.mode_values([(0.0,), (2.0,)], "sets"), [{"ge": True}], "sets"),
                              ([0.0, 1.0, 2.0], [0.0, 0.0, 1.0], [{"le": True}], "partition"),
                              ([0.0, 0.0, 0.0], [0.0, 0.0, 1.0], [{"ge": True}], "partition"),
                              ([1.0, 0.0, 1.0], [0.0, 1.0, 0.0], [{"property": "greedy_color_valid"}], "values"),
                              ([1.0, 0.0, 1.0], None, [{"property": "greedy_color_valid"}], "values")):
            w = dc.wrong(t, x, e, mode, g, {})
            self.assertIsNotNone(w, (e, mode))
            got = (dmod.has_property("greedy_color_valid", g, {}, w) if x is None
                   else dmod.holds(e, w, x, dc.PLANT_TOL, None, mode, g, {}))
            self.assertEqual(got[0], False, (e, mode, w))
        self.assertIsNone(dc.wrong([1.0], [2.0], [{"ge": True}, {"le": True}]))

    def test_a_reading_is_tested_where_no_value_exists(self):
        """Without an established value the tool is still held to its reading; an output of the same
        entry, an output not at hand and an element form beside it decide nothing."""
        e, named = [{"same_as": "definition/m_as_t"}], {"definition/m_as_t": [1.0, 2.0], "sna": [1.0, 2.0]}
        for t, exp, want in (([1.0, 2.0], e, True), ([1.0, 3.0], e, False), ([1.0, 3.0], [*e, {"values": [3]}], None),
                             ([1.0, 3.0], [{"same_as": "sna"}], None), ([1.0, 3.0], [{"scale": 2}], None),
                             ([-1.0], [*e, {"instead": [-1]}], True)):
            self.assertEqual(dmod.holds_alone(exp, t, dc.PLANT_TOL, named)[0], want, (t, exp))
        self.assertIsNone(dmod.holds_alone(e, [1.0, 3.0], dc.PLANT_TOL, {})[0])
        w = dc.wrong([1.0, 2.0], None, e, named=named)
        self.assertEqual(dmod.holds_alone(e, w, dc.PLANT_TOL, named)[0], False)


if __name__ == "__main__":
    unittest.main()
