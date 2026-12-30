"""scripts/key_teeth.py: what it plants and refuses, on hand-made keys (the committed keys and the check's own
plants run in `scripts/key_teeth.py check`)."""
import json
import math
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import key_teeth as kt  # noqa: E402

ENTRY = "density"           # range 0 to 1 on a simple graph
SPEC = {"entry": ENTRY, "tolerance": {"abs": 1e-9, "rel": 0}, "oracles": {"definition": None, "x": None}}
KEY = {"entry": ENTRY, "tool": "x", "class": "convention", "group": "C0", "within": {"abs": 1e3, "nonfinite": "any",
                                                                                      "shape": True}}
TEETH = {"graphs": {"g": {"meta": {"n": 3, "directed": False, "weighted": True, "tags": []},
                          "edges": ["from,to,weight", "0,1,1.0", "1,2,1.0"]}},
         "values": {"g": {ENTRY: {"definition": [0.6], "x": [0.6]}}},
         "keys": {f"{ENTRY}/x/C0": [["g", "x", "definition"]]}}


def row(**more):
    (r,) = kt.survey({(ENTRY, "x"): [dict(KEY, **more)]}, {ENTRY: SPEC}, TEETH)
    return r


class Teeth(unittest.TestCase):
    def test_a_loose_key_is_flagged_and_the_range_alone_is_no_teeth(self):
        r = row()
        self.assertIn("g:tool:zero:all", r["explained"])
        self.assertIn("g:other:zero:all", r["explained"])
        self.assertNotIn("g:tool:out:all", r["explained"])      # past the range of the measure
        self.assertIn("planted gross errors", kt.said(r))

    def test_a_key_tied_to_its_cause_has_teeth(self):
        r = row(cause="long_cycle")
        self.assertEqual(r["explained"], [])
        self.assertGreater(r["plants"], 5)
        self.assertEqual(kt.said(r), "")

    def test_gives_holds_the_tool_and_other_the_other_side(self):
        r = row(gives=[0], other=[0.6])
        self.assertEqual(r["explained"], ["g:tool:zero:all"])

    def test_what_the_tool_gives_already_is_no_plant(self):
        """The graph shows the defect, one group of all nodes under any name; an error in the other side stays one, and so does
        another wrong division."""
        spec = dict(SPEC, entry="walktrap_membership", compare="partition")
        key = dict(KEY, entry="walktrap_membership", within={"labels": True})
        teeth = dict(TEETH, values={"g": {"walktrap_membership": {"definition": [0.0, 0.0, 2.0], "x": [7.0, 7.0, 7.0]}}},
                     keys={"walktrap_membership/x/C0": [["g", "x", "definition"]]})
        (r,) = kt.survey({("walktrap_membership", "x"): [key]}, {"walktrap_membership": spec}, teeth)
        self.assertNotIn("g:tool:one:all", r["explained"])
        self.assertIn("g:tool:alone:all", r["explained"])
        self.assertIn("g:other:alone:all", r["explained"])

    def test_a_key_without_a_graph_is_refused(self):
        (r,) = kt.survey({(ENTRY, "x"): [KEY]}, {ENTRY: SPEC}, dict(TEETH, keys={}))
        self.assertIn("no graph with its tags", kt.said(r))

    def test_a_key_is_held_to_its_own_error_where_its_defect_is_at_work(self):
        teeth = dict(TEETH, values={"g": {ENTRY: {"definition": [0.6], "x": [0.0]}}},
                     defects={f"{ENTRY}/x/C0": [["g", "x", "definition"]]})

        def rows(**more):
            return kt.survey({(ENTRY, "x"): [dict(KEY, **more)]}, {ENTRY: SPEC}, teeth, "defects")
        (wide,), (tight,), (narrow,) = rows(), rows(gives=[0], other=[0.6]), rows(gives=[1])
        self.assertIn("tool:ones", kt.loose(wide))
        self.assertIn("other:ones", kt.loose(wide))
        self.assertGreater(tight["plants"], 5)
        self.assertEqual(kt.loose(tight), "")
        self.assertEqual(narrow["stale"], ["g:x/definition"])
        self.assertIn("too narrow", kt.loose_problems([narrow], [], 0)[0])
        line = {"entry": ENTRY, "tool": "x", "group": "C0", "plants": kt.loose(wide), "reason": "why"}
        self.assertIn("list it in", kt.loose_problems([wide], [], 0)[0])
        self.assertEqual(kt.loose_problems([wide], [line], 1), [])
        self.assertIn("tighten the key", kt.loose_problems([wide], [dict(line, plants="tool:ones")], 1)[0])
        self.assertIn("may only shrink", kt.loose_problems([wide], [line], 0)[0])
        self.assertIn("remove the line", kt.loose_problems([tight], [line], 1)[0])

    def test_a_key_may_not_leave_out_a_tool_it_could_meet(self):
        def out(tools, **more):
            spec = dict(SPEC, oracles={"definition": None, "x": None, **tools}, **more)
            return kt.left_out(dict(KEY, against=["definition"]), spec)
        same = [{"same_as": "definition/density_as_y"}]
        self.assertEqual(out({"y": None}), ["y"])
        self.assertEqual(out({"y": {"differs_when": ["loops"], "expect": same}}), ["y"])
        self.assertEqual(out({"y": {"differs_when": ["directed", "undirected"]}}), ["y"])       # held to no reading
        self.assertEqual(out({"y": {"differs_when": ["directed", "undirected"], "expect": same}}), [])
        self.assertEqual(out({"y": {"differs_when": ["weighted"], "expect": same}}), ["y"])
        self.assertEqual(out({"y": {"differs_when": ["weighted"], "expect": same}}, requires_weights=True), [])
        self.assertEqual(out({"y": {"only_on": ["pair"]}}), [])
        self.assertEqual(kt.left_out(KEY, dict(SPEC, oracles={"definition": None, "x": None, "y": None})), [])  # any tool

    def test_a_tool_no_graph_has_a_value_of_is_stood_in_for(self):
        spec = {ENTRY: dict(SPEC, oracles={"definition": None, "x": None, "y": None})}
        teeth = dict(TEETH, values={"g": {ENTRY: {"definition": [0.6], "x": [0.0]}}},
                     defects={f"{ENTRY}/x/C0": [["g", "x", "definition"]]})

        def stood(**more):
            known = {(ENTRY, "x"): [dict(KEY, against=["definition", "y"], **more)]}
            alike, tools = kt.stood_in(known, teeth)
            self.assertEqual(tools, {f"{ENTRY}/x/C0": ["y"]})
            (r,) = kt.survey(known, spec, alike, "defects")
            return r
        tight = stood(gives=[0], other=[0.6])
        self.assertEqual((tight["stale"], tight["explained"]), ([], []))
        self.assertGreater(tight["plants"], 5)
        self.assertTrue(stood(gives=[1])["stale"])          # the right value of y is not known through this key
        self.assertTrue(stood()["explained"])               # and this one excuses any error of y

    def test_keys_of_one_group_explain_their_graphs_between_them(self):
        """Two keys of one entry, tool and group: a recorded graph is out of date only where neither explains it."""
        teeth = dict(TEETH, values={"g": {ENTRY: {"definition": [0.6], "x": [0.0]}}},
                     defects={f"{ENTRY}/x/C0": [["g", "x", "definition"]]})
        for second, stale in ((0, []), (0.5, ["g:x/definition"])):
            keys = [dict(KEY, gives=[g], other=[0.6]) for g in (1, second)]
            (r,) = kt.survey({(ENTRY, "x"): keys}, {ENTRY: SPEC}, teeth, "defects")
            self.assertEqual((r["stale"], r["graphs"]), (stale, int(not stale)))

    def test_a_second_key_of_a_group_is_not_covered_by_the_graphs_of_the_first(self):
        """The planted case: two keys share entry, tool and group, the graphs speak of the first alone."""
        first = dict(KEY, gives=[0], other=[0.6])
        plain = dict(TEETH, values={"g": {ENTRY: {"definition": [0.6], "x": [0.0]}}},
                     defects={f"{ENTRY}/x/C0": [["g", "x", "definition"]]})
        for part in ("keys", "defects"):
            for second, bare in (({"when": ["loops"]}, True), ({"against": ["y"]}, True), ({}, False)):
                known = {(ENTRY, "x"): [first, dict(first, **second)]}
                rows = kt.survey(known, {ENTRY: SPEC}, plain, part)
                self.assertEqual(rows[0]["bare"], [f"{ENTRY}/x/C0 (2)"] if bare else [])
                self.assertEqual(len(kt.bare_problems(rows, part)), int(bare))
        self.assertIn("C0 (2): no recorded graph shows", kt.bare_problems(
            kt.survey({(ENTRY, "x"): [first, dict(first, when=["loops"])]}, {ENTRY: SPEC}, plain, "defects"), "defects")[0])

    def test_add_keeps_the_graphs_of_the_other_key_of_the_group(self):
        more = {"graphs": {"h": TEETH["graphs"]["g"]}, "values": {"h": TEETH["values"]["g"]},
                "keys": {f"{ENTRY}/x/C0": [["h", "x", "definition"]]}}
        name = f"{ENTRY}/x/C0"
        self.assertEqual(kt.merged(TEETH, more, {name})["keys"][name], [["g", "x", "definition"], ["h", "x", "definition"]])
        self.assertEqual(sorted(kt.merged(TEETH, more, {name})["graphs"]), ["g", "h"])
        self.assertEqual(kt.merged(TEETH, more)["keys"][name], [["h", "x", "definition"]])     # sought anew

    def test_defect_plants_are_neither_the_defect_nor_the_right_value(self):
        t, o = [(0.0,), (0.5,), (0.25,)], [(1.0,), (0.5,), (0.25,)]
        got = kt.defect_plants(t, o, "values", (0.0, 1.0))
        for _s, name, w in got:
            alike = kt.same if name in kt.SMALL else kt.near_to
            self.assertFalse(alike(w, t) or alike(w, o), name)
        self.assertEqual({(s, n) for s, n, _w in got if n in kt.SMALL} >= {(s, n) for s in ("tool", "other") for n in
                                                                          ("nan_one", "mean", "scaled", "millionth", "percent_one")}, True)
        tool = {n: w for s, n, w in got if s == "tool"}
        self.assertEqual(tool["agreeing_moved"], [(0.0,), (0.75,), (0.25,)])
        self.assertEqual(tool["defect_moved"], [(0.25,), (0.5,), (0.25,)])

    def test_wrong_names_on_both_sides(self):
        """label_plants: each of the definition's names in turn another one, and names that are none on either side."""
        got = kt.label_plants([3.0, 1.0], [2.0, 5.0, 1.0], True)
        other = [w for s, _n, w in got if s == "other"]
        for w in ([3.0, 5.0, 1.0], [2.0, 6.0, 1.0], [2.0, 5.0, 2.0], [2.5, 5.0, 1.0]):
            self.assertIn(w, other)
        self.assertIn([3.0, 3.0], [w for s, _n, w in got if s == "tool"])
        self.assertIn([0.0, 0.0], [w for _s, _n, w in kt.label_plants([1.0, 1.0], [0.0, 1.0], True)])        # a mark turned
        self.assertFalse([n for s, n, _w in kt.label_plants([3.0], [2.0], False) if n.startswith("another")])

    def test_small_errors(self):
        got = dict(kt.small_plants([(0.0,), (0.5,), (0.25,)], "values"))
        beside = dict(kt.small_plants([(0.5,), (-math.inf,), (0.25,)], "values"))       # a side that has an infinity
        self.assertEqual(set(beside) - set(got), {"inf_turned", "inf_gone"})
        self.assertEqual(set(got) | set(beside), set(kt.SMALL))
        self.assertEqual([got["inf_one"], got["neg_inf_one"]], [[(x,), (0.5,), (0.25,)] for x in (math.inf, -math.inf)])
        self.assertEqual([beside["inf_turned"], beside["inf_gone"]], [[(0.5,), (x,), (0.25,)] for x in (math.inf, 0.75)])
        self.assertTrue(math.isnan(got["nan_one"][0][0]) and got["nan_one"][1:] == [(0.5,), (0.25,)])
        self.assertEqual((got["mean"], got["scaled"]), ([(0.25,)] * 3, [(0.0,), (0.75,), (0.375,)]))
        self.assertEqual((got["percent_one"][1:], got["exchanged"]), ([(0.505,), (0.25,)], [(0.5,), (0.0,), (0.25,)]))
        self.assertAlmostEqual(got["millionth"][1][0], 0.5000005, 12)
        self.assertEqual(kt.small_plants([0, 0, 1], "partition") + kt.small_plants([math.nan], "values"), [])

    def test_a_tool_that_the_key_leaves_out_is_named(self):
        """The planted case: `y` could be met and is not in `against`. It is no gap where it has no value on every network of
        which the key speaks, and it is one again where the key speaks of another."""
        spec = lambda **y: {"oracles": {"definition": {}, "x": {}, "y": y}}  # noqa: E731
        key = {"entry": ENTRY, "tool": "x", "against": ["definition"]}
        self.assertEqual(kt.left_out(key, spec()), ["y"])
        self.assertEqual(kt.left_out(key, spec(undefined_when=["disconnected"])), ["y"])
        self.assertEqual(kt.left_out(dict(key, when=["disconnected"]), spec(undefined_when=["disconnected"])), [])
        self.assertEqual(kt.left_out(dict(key, when=["disconnected", "loops"]), spec(undefined_when=["disconnected"])), ["y"])

    def test_a_tool_may_be_named_by_another_key_of_the_group(self):
        spec = {"oracles": {"definition": {}, "x": {}, "y": {}}}
        key = {"entry": ENTRY, "tool": "x", "group": "C0", "against": ["definition"]}
        beside = dict(key, against=["y"])
        self.assertEqual(kt.left_out(key, spec, [key, beside]), [])
        self.assertEqual(kt.left_out(beside, spec, [key, beside]), [])
        for other in (dict(beside, group="C1"), dict(beside, when=["loops"])):                 # another fault; other networks
            self.assertEqual(kt.left_out(key, spec, [key, other]), ["y"])

    def test_a_small_error_of_the_other_side_is_flagged_and_one_beneath_the_bound_is_counted_apart(self):
        """The planted case: a key whose size covers 1% excuses it on either side; a cause that holds the other side does
        not. An error of the tool below the bound that is computed for it is no gap of the key, and no agreement either."""
        def errors(**more):
            (r,) = kt.survey({(ENTRY, "x"): [dict(KEY, **more)]}, {ENTRY: SPEC},
                             dict(TEETH, values={"g": {ENTRY: {"definition": [0.6], "x": [0.5]}}},
                                  defects={f"{ENTRY}/x/C0": [["g", "x", "definition"]]}), "defects")
            return {tuple(b.split(":")[1:3]) for b in r["explained"]}, r["beneath"]
        wide, _none = errors(within={"abs": 0.2})
        self.assertLessEqual({("tool", "percent_one"), ("other", "percent_one"), ("other", "millionth")}, wide)
        held, _none = errors(within={"abs": 0.2}, other=[0.6])
        self.assertFalse([b for b in held if b[0] == "other"])
        with mock.patch.dict(kt.causes.DERIVED, {"planted": lambda n, directed, edges: 0.11}):
            kt.causes._derived.cache_clear()
            loose, low = errors(within={"derived": "planted"})
        self.assertNotIn(("tool", "percent_one"), loose)
        self.assertTrue([b for b in low if ":tool:percent_one:" in b])
        self.assertFalse([b for b in low if ":other:" in b])

    def test_the_list_may_only_shrink(self):
        bad, good = row(), row(cause="long_cycle")
        line = {"entry": ENTRY, "tool": "x", "group": "C0", "reason": "why"}
        self.assertIn("tie it to its cause", kt.problems([bad], [], 0)[0])
        self.assertEqual(kt.problems([bad], [line], 1), [])
        self.assertIn("may only shrink", kt.problems([bad], [line], 0)[0])
        self.assertIn("lower the pin", kt.problems([bad], [line], 2)[0])
        self.assertIn("remove the line", kt.problems([good], [line], 1)[0])

    def test_plants_differ_from_the_value(self):
        for mode, v in (("values", [0.0, 0.0]), ("partition", [0.0, 0.0]), ("sets", [(1.0, 2.0)])):
            for _name, w in kt.plants(v, mode, (0.0, 1.0)):
                self.assertFalse(kt.same(w, v))
        self.assertEqual(dict(kt.plants([0.5], "values", (0.0, 1.0)))["out"], [1.01])

    def test_a_sample_of_two_columns_has_an_error_planted_in_each(self):
        v = [(0.5, 2.0), (0.4, 3.0)]
        wrong = [[any(r[c] != s[c] for r, s in zip(w, v)) for c in (0, 1)] for _n, w in kt.plants(v, "distribution", None)]
        self.assertIn([True, False], wrong)
        self.assertIn([False, True], wrong)

    def test_a_graph_is_recorded_only_where_the_cause_is_absent_and_the_sides_agree(self):
        with tempfile.TemporaryDirectory() as tmp:
            # the sides agree on a and c, and c has the cause
            for name, edges, x in (("a", "0,1,1.0\n1,2,1.0", "0.6"), ("b", "0,1,1.0", "0.3"), ("c", "0,1,1.0\n1,2,0.0", "0.5")):
                d = Path(tmp) / "graphs" / name
                d.mkdir(parents=True)
                (d / "edges.csv").write_text("from,to,weight\n" + edges + "\n")
                (d / "meta.json").write_text(json.dumps({"n": 3, "directed": False, "weighted": True, "tags": []}))
                for o, v in (("definition", "0.6" if name != "c" else "0.5"), ("x", x)):
                    f = Path(tmp) / "values" / o / name / f"{ENTRY}.csv"
                    f.parent.mkdir(parents=True)
                    f.write_text(f"value\n{v}\n")
            known = {(ENTRY, "x"): [dict(KEY, cause="zero_tie_joins")]}
            got = kt.build([Path(tmp)], known, {ENTRY: SPEC})
            self.assertEqual([g["edges"] for g in got["graphs"].values()], [["from,to,weight", "0,1,1.0", "1,2,1.0"]])
            self.assertEqual(json.loads(kt.text_of(got)), json.loads(json.dumps(got | {"defects": {}, "beyond": {}})))

    def test_a_cause_is_planted_on_above_its_limit(self):
        """A complete graph of 9 nodes has too many divisions to list. The key needs a graph there, its cause refuses the plants, and
        a cause that says yes once it has given up is flagged."""
        entry = "girvan_newman_cut3"
        spec = {"entry": entry, "compare": "partition", "tolerance": {"abs": 0, "rel": 0}, "oracles": {"igraph": None, "networkx": None}}
        key = {"entry": entry, "tool": "networkx", "class": "convention", "group": "C24", "against": ["igraph"], "alone": ["igraph"],
               "cause": "division_into_three", "within": {"shape": True}}
        known = {(entry, "networkx"): [key]}
        self.assertEqual(kt.limited(known), known)
        self.assertEqual(kt.limited({(ENTRY, "x"): [dict(KEY, cause="long_cycle")]}), {})
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "graphs").mkdir()
            teeth = kt.build_beyond([Path(tmp)], known, {entry: spec})
        self.assertEqual([(g["meta"]["n"], len(g["edges"])) for g in teeth["graphs"].values()], [(9, 37)])

        def held(teeth):
            return kt.survey(known, {entry: spec}, teeth, "beyond")
        (r,) = held(teeth)
        self.assertEqual(r["plants"], 4)
        self.assertEqual((r["explained"], r["stale"], kt.bare_problems([r], "beyond")), ([], [], []))
        with mock.patch.dict(kt.causes.CAUSES, division_into_three=lambda c: True):
            self.assertEqual(len(held(teeth)[0]["explained"]), 4)
        with mock.patch.dict(kt.causes.GIVES_UP, division_into_three=lambda c: False):
            self.assertEqual(len(held(teeth)[0]["stale"]), 1)
        self.assertIn("is above the limit of its cause", kt.bare_problems(held(dict(teeth, beyond={})), "beyond")[0])

    def test_the_sides_another_key_refers_to_stay(self):
        graph = {"meta": {}, "edges": []}
        old = {"graphs": {"g": graph}, "values": {"g": {"e": {"x": [1.0], "y": [2.0]}}}, "keys": {"e/x/C1": [["g", "x", "y"]]}}
        new = {"graphs": {"g": graph}, "values": {"g": {"e": {"x": [1.0], "z": [3.0]}}}, "keys": {"e/x/C2": [["g", "x", "z"]]}}
        self.assertEqual(kt.merged(old, new)["values"], {"g": {"e": {"x": [1.0], "y": [2.0], "z": [3.0]}}})


if __name__ == "__main__":
    unittest.main()
