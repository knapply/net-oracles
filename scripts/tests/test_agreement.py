"""Tests of the cross-tool agreement lane (scripts/agreement.py): the pair and unit rules on
small hand-made sides, and `trace` on the committed data and on planted untraceable rows."""
import collections
import csv
import json
import math
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import agreement as ag  # noqa: E402


def side(tool, klass="value", values=(1.0,), waiver=""):
    row = {"class": klass, "compare": "values", "abs": 0.0, "rel": 0.0, "flags": "-"}
    return {"row": row, "values": list(values), "tool": tool, "lib": tool, "partial": False, "waiver": waiver,
            "state": "values"}


def pair(a, b, outcome, known=""):
    return {"fixture": "g", "entry": "e", "a": min(a, b), "b": max(a, b), "outcome": outcome, "known": known}


class Pairs(unittest.TestCase):
    def test_tolerance_is_the_sum_of_the_two_sides(self):
        t = ag.pair_tol({"abs": 1e-12, "rel": 0.0}, {"abs": 0.0, "rel": 1e-9})
        self.assertEqual(t, {"abs": 1e-12, "rel": 1e-9})
        # equal tolerances: twice one, the bound of two references on either side of the value
        self.assertEqual(ag.pair_tol({"abs": 0.005, "rel": 0.0}, {"abs": 0.005, "rel": 0.0}), {"abs": 0.01, "rel": 0.0})
        # unequal: the looser side is not doubled (Gephi's 0.02 against a side exact to 2e-11)
        t = ag.pair_tol({"abs": 0.02, "rel": 0.0}, {"abs": 2e-11, "rel": 2e-10})
        self.assertEqual(ag.compare_values([0.0], [0.026], False, False, t)[0], "differs")
        self.assertEqual(ag.compare_values([0.0], [0.019], False, False, t)[0], "agree")

    def test_compare(self):
        tol = {"abs": 0.0, "rel": 1e-9}
        self.assertEqual(ag.compare_values([1.0, 2.0], [1.0, 2.0 + 1e-12], False, False, tol)[0], "agree")
        self.assertEqual(ag.compare_values([1.0, 2.0], [1.0, 2.1], False, False, tol)[0], "differs")
        self.assertEqual(ag.compare_values([], [], False, False, tol)[0], "vacuous")
        self.assertEqual(ag.compare_values([float("nan")], [float("nan")], False, False, tol)[0], "agree")
        self.assertEqual(ag.compare_values([float("nan")], [0.0], False, False, tol)[0], "differs")
        # a partial side is compared where it publishes a value
        self.assertEqual(ag.compare_values([1.0, 5.0], [1.0, float("nan")], False, True, tol)[0], "agree")
        self.assertEqual(ag.compare_values([1.0, 5.0], [float("nan"), float("nan")], False, True, tol)[0], "vacuous")

    def test_known_keys(self):
        known = {("e", "x"): [{"entry": "e", "tool": "x", "class": "oracle_bug", "group": "O1", "when": ["loops"],
                               "within": {"abs": 1.0}}],
                 ("e", "*"): [{"entry": "e", "tool": "*", "class": "harness", "group": "H1", "against": ["y"],
                               "within": {"abs": 1.0}}]}
        v = ([1.0], [2.0], False, False)
        self.assertEqual(ag.known_for(known, "e", "x", "y", {"directed"}, v), [])
        self.assertEqual([r["group"] for r in ag.known_for(known, "e", "x", "z", {"loops"}, v)], ["O1"])
        self.assertEqual(sorted(r["group"] for r in ag.known_for(known, "e", "y", "x", {"loops"}, v)), ["O1"])
        # `against` of a `*` key names the other side of the pair
        self.assertEqual(ag.known_for(known, "e", "q", "z", set(), v), [])
        nan = float("nan")      # `other`: only where the other side has no value
        o1 = {("e", "x"): [{"group": "O1", "entry": "e", "tool": "x", "against": ["y"], "other": [nan],
                           "within": {"nonfinite": "any"}}]}
        self.assertEqual(len(ag.known_for(o1, "e", "x", "y", set(), ([1e-8], [nan], False, False))), 1)
        self.assertEqual(len(ag.known_for(o1, "e", "y", "x", set(), ([nan], [1e-8], False, False))), 1)
        self.assertEqual(ag.known_for(o1, "e", "x", "y", set(), ([1e-8], [0.0], False, False)), [])
        self.assertEqual(ag.known_for(o1, "e", "x", "y", set()), [])

    def test_known_key_within(self):
        # a key bound by `within` explains a disagreement of the size it records, not a larger one
        known = {("e", "x"): [{"entry": "e", "tool": "x", "class": "harness", "group": "H9",
                               "within": {"rel": 1e-3}}]}
        small = ([1.0, 2.0], [1.0, 2.001], False, False)
        large = ([1.0, 2.0], [1.0, 2.1], False, False)
        self.assertEqual([r["group"] for r in ag.known_for(known, "e", "x", "y", set(), small)], ["H9"])
        self.assertEqual(ag.known_for(known, "e", "x", "y", set(), large), [])
        self.assertEqual(ag.known_for(known, "e", "x", "y", set()), [])

    def test_a_key_of_the_rows_of_a_leiden_sample_explains_nothing_without_a_third_side(self):
        """On this tree a sample of one iteration has only rows that stable divisions have: the rule holds, and the fuzz leaves the pair open."""
        from fuzz import leiden_runs
        from runner import references as refs
        ties = ((2, 0), (1, 2), (3, 2), (4, 2), (7, 4), (6, 7), (5, 3))
        one = [tuple(map(float, r)) for r in leiden_runs.networkx_rows(8, tuple((*e, 1) for e in ties), ("cpm", 0.1), 200)]
        flat = [refs.flatten(side) for side in (one, [min(one)] * 3 + [max(one)] * 197)]
        key = {"entry": "e", "tool": "*", "class": "convention", "group": "C34", "within": {"abs": 200.0}, "against": ["x", "y"]}
        graph = (8, 1.0, lambda: ([(*e, 1.0) for e in ties], False))
        for cause, n in (("stable_divisions_cpm", 0), ("stable_cpm_laws", 1)):
            got = ag.known_for({("e", "*"): [dict(key, cause=cause)]}, "e", "x", "y", set(), (*flat, False, False), graph=graph)
            self.assertEqual(len(got), n, cause)

    def test_known_key_gives(self):
        # a key that blames the tool for a constant output does not explain another wrong output
        known = {("e", "x"): [{"entry": "e", "tool": "x", "class": "oracle_bug", "group": "O9",
                               "against": ["y"], "gives": [0], "within": {"abs": 2}}]}
        zeros, other = ([0.0, 0.0], [1.0, 2.0], False, False), ([1.0, 2.1], [1.0, 2.0], False, False)
        self.assertEqual([r["group"] for r in ag.known_for(known, "e", "x", "y", set(), zeros)], ["O9"])
        back = (zeros[1], zeros[0], False, False)
        self.assertEqual([r["group"] for r in ag.known_for(known, "e", "y", "x", set(), back)], ["O9"])
        self.assertEqual(ag.known_for(known, "e", "x", "y", set(), other), [])
        self.assertEqual(ag.known_for(known, "e", "x", "y", set(), back), [])
        self.assertEqual(ag.known_for(known, "e", "x", "y", set()), [])

    def test_a_key_without_within_explains_nothing(self):
        known = {("e", "x"): [{"entry": "e", "tool": "x", "class": "harness", "group": "H9"}]}
        self.assertEqual(ag.known_for(known, "e", "x", "y", set(), ([1.0], [2.0], False, False)), [])

    def test_an_infinite_first_value_is_no_group(self):
        known = {("e", "x"): [{"entry": "e", "tool": "x", "class": "harness", "group": "H9",
                               "within": {"nonfinite": "tool"}}]}
        inf = float("inf")
        self.assertEqual(len(ag.known_for(known, "e", "d", "x", set(), ([0.4], [-inf], False, False))), 1)
        self.assertEqual(ag.known_for(known, "e", "d", "x", set(), ([-inf], [0.4], False, False)), [])

    def test_within_reads_the_graph(self):
        known = {("e", "x"): [{"entry": "e", "tool": "x", "class": "harness", "group": "H9",
                               "within": {"pairs": 1.0, "weighted": True}}]}
        v = ([20.0], [0.0], False, False)
        self.assertEqual(ag.known_for(known, "e", "x", "y", set(), v, "values", (2, 4.0)), [])
        self.assertEqual(len(ag.known_for(known, "e", "x", "y", set(), v, "values", (2, 5.0))), 1)


class Cells(unittest.TestCase):
    """judge_pairs on a pack of one network made by hand: the outcomes that read a whole cell (runner/pairs.py)."""

    def judge(self, spec: dict, goldens: dict, tags=("loops",)) -> dict:
        import yaml

        import refpack
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp)
        files = {"fixtures/g/meta.json": json.dumps({"n": 3, "directed": False, "weighted": False, "tags": list(tags)}),
                 "fixtures/g/edges.csv": "from,to\n0,1\n1,2\n", "manifest/m.yaml": yaml.safe_dump({"e": spec}),
                 **{f"golden/{o}/g/e.csv": "value\n" + "".join(f"{x!r}\n" for x in v) for o, v in goldens.items()}}
        for name, text in files.items():
            (tmp / name).parent.mkdir(parents=True, exist_ok=True)
            (tmp / name).write_text(text)
        rows = refpack.rows({k: v.encode() for k, v in files.items()})
        pairs, _sides = ag.judge_pairs(str(tmp), rows, {}, {})
        return {(p["a"], p["b"]): (p["outcome"], p["detail"]) for p in pairs}

    def one(self, spec, goldens, **more):
        return {k: v[0] for k, v in self.judge(spec, goldens, **more).items()}

    READING = {"tolerance": {"rel": 1e-12, "abs": 0.0}, "oracles": {
        "definition": {}, "x": {"differs_when": ["loops"], "expect": [{"same_as": "definition/e_as_x"}]}, "y": {}}}

    def test_a_reading_without_a_golden_file_documents_nothing(self):
        got = self.judge(self.READING, {"definition": [1.0, 2.0, 3.0], "x": [0.123] * 3})
        self.assertEqual(got["definition", "x"][0], "untested")
        self.assertIn("definition/e_as_x", got["definition", "x"][1])

    def test_a_limit_orders(self):
        spec = {"compare": "le", "tolerance": {"rel": 1e-9, "abs": 0.0}, "oracles": {"definition": {}, "x": {}}}
        self.assertEqual(self.one(spec, {"definition": [5.0], "x": [5.0]}, tags=()), {("definition", "x"): "bound"})
        for a, b in ((5.0, 4.0), (4.0, 5.0), (math.nan, 5.0), (5.0, math.nan)):
            self.assertEqual(self.one(spec, {"definition": [a], "x": [b]}, tags=()), {("definition", "x"): "differs"}, (a, b))

    def test_two_sides_without_a_number_agree_on_no_value(self):
        spec = {"tolerance": {"rel": 1e-12, "abs": 0.0}, "oracles": {"definition": {}, "x": {}, "y": {}}}
        none, pair_ = [math.nan] * 3, ("definition", "x")
        self.assertEqual(self.one(spec, {"definition": none, "x": none}), {pair_: "agree_no_value"})
        self.assertEqual(self.one(spec, {"x": none, "y": none}), {("x", "y"): "no_value"})
        # the definition gives numbers: two tools that decline alike establish nothing against it
        got = self.one(spec, {"definition": [1.0, 2.0, 3.0], "x": none, "y": none})
        self.assertEqual((got["x", "y"], got[pair_]), ("no_value", "differs"))
        # one number makes it a value, and -1 is one
        for v in ([math.nan, math.nan, 0.5], [-1.0] * 3, [math.nan, -1.0, math.nan]):
            self.assertEqual(self.one(spec, {"definition": v, "x": v}), {pair_: "agree"})
        # a script that stops at a size of its own has not said that there is no value
        with mock.patch.object(ag, "script_limits", lambda: {"e"}):
            self.assertEqual(self.one(spec, {"definition": none, "x": none}), {pair_: "no_value"})
        spec["compare"] = "le"
        self.assertEqual(self.one(spec, {"definition": none, "x": none}), {pair_: "agree_no_value"})

    def test_a_value_that_nobody_judges(self):
        spec = dict(self.READING, oracles=dict(self.READING["oracles"], x={"differs_when": ["loops"], "expect": [{"values": {"is": [0], "at": [0, 1, 2]}}]}))
        for wrong in ([1.0, 2.0, 3.0], [9.0, 9.0, 9.0]):
            self.assertEqual(self.one(spec, {"definition": wrong, "x": [0.0] * 3}), {("definition", "x"): "other_unjudged"})
        self.assertEqual(self.one(spec, {"definition": [1.0, 2.0, 3.0], "x": [0.0] * 3, "y": [1.0, 2.0, 3.0]}),
                         {("definition", "x"): "documented", ("definition", "y"): "agree", ("x", "y"): "documented"})
        self.assertEqual(ag.unjudged_rows([{"fixture": "g", "entry": "e", "a": "definition", "b": "x", "outcome": "other_unjudged",
                                            "unjudged": "definition"}]),
                         [{"entry": "e", "side": "definition", "judged_on": 0, "unjudged_on": 1, "networks": "g"}])


class Words(unittest.TestCase):
    """A documented side whose block has no `expect` is held to what its words say, by its rule of runner/words.py. The
    committed networks, blocks and answers, one number of a tool's changed."""

    def judge(self, g: str, entry: str, side: str, change=None):
        """({(a, b): (outcome, detail)}, {side: (state, against)}) with the rows of one side's answer changed."""
        import yaml

        import refpack
        spec = next(s for _f, k, s in ag.refs.load_manifest(str(ROOT / "harness")) if k == entry)
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp)
        files = {f"fixtures/{g}/{n}": (ROOT / "harness/fixtures" / g / n).read_text() for n in ("meta.json", "edges.csv")}
        files["manifest/m.yaml"] = yaml.safe_dump({entry: spec})
        for o in spec["oracles"]:
            p = ROOT / "harness/golden" / o / g / f"{entry}.csv"
            if p.exists():
                head, *rows = p.read_text().split("\n")
                files[f"golden/{o}/{g}/{entry}.csv"] = "\n".join([head, *(change(rows) if change and o == side else rows)])
        for name, text in files.items():
            (tmp / name).parent.mkdir(parents=True, exist_ok=True)
            (tmp / name).write_text(text)
        rows = refpack.rows({k: v.encode() for k, v in files.items()})
        library = ag.tools_info()[0]
        pairs, sides = ag.judge_pairs(str(tmp), rows, {}, library)
        units = ag.units_of(pairs, sides, library)
        return {(p["a"], p["b"]): (p["outcome"], p["detail"]) for p in pairs}, {u["oracle"]: u["outcome"] for u in units}

    def test_plants_values_that_the_words_do_not_allow(self):
        def first(x):
            return lambda rows: [x, *rows[1:]]
        for g, entry, side, change in (
                ("karate", "fast_greedy", "igraph", first("1.5")), ("multi_loops_und", "fast_greedy", "igraph", first("-3")),
                ("weighted_dir", "eigenvector_networkx", "graphtool", first("-0.5")), ("weighted_dir", "eigenvector", "igraph", first("7")),
                ("weighted_dir", "max_cliques", "jgrapht", lambda rows: rows[:2])):
            pairs, units = self.judge(g, entry, side)
            mine = {k: v for k, v in pairs.items() if side in k}
            self.assertTrue(mine, (g, entry))
            self.assertNotIn("differs", {v[0] for v in mine.values()}, (g, entry, mine))
            pairs, units = self.judge(g, entry, side, change)
            told = [v for k, v in pairs.items() if side in k and v[0] == "differs" and ag.UNDECLARED in v[1]]
            self.assertTrue(told, (g, entry, pairs))
            self.assertEqual(units[side], "differs", (g, entry))

    def test_a_fault_that_the_block_names_on_the_network_stays_documented(self):
        """igraph's walktrap on karate, F010: the block lists the network for it. Another number is none of its runs."""
        for change, due in ((None, "convention"), (lambda rows: ["1.5", *rows[1:]], "differs")):
            pairs, units = self.judge("karate", "walktrap", "igraph", change)
            self.assertEqual(units["igraph"], due, pairs)

    def test_an_undecided_side_is_at_its_word_and_is_counted(self):
        pairs, _units = self.judge("gnp_und_sparse", "fast_greedy", "igraph")
        got = {k: v for k, v in pairs.items() if "igraph" in k and v[0] == "not_judged"}
        self.assertTrue(got and all(v[1].startswith(ag.WORDS) for v in got.values()), pairs)
        self.assertFalse([v for v in pairs.values() if ag.WORDS in v[1] and v[0] != "not_judged"])
        self.assertEqual(ag.unjudged_rows([{"fixture": "g", "entry": "e", "a": "x", "b": "y", "outcome": o, **u} for o, u in (
            ("not_judged", {}), ("other_unjudged", {"unjudged": "x"}))])[0]["judged_on"], 0)
        out = ag.in_words_alone([dict(fixture="g", entry="fast_greedy", outcome=o, detail=d) for o, d in got.values()]
                                + [dict(fixture="g", entry="other", outcome="documented", detail="max diff 1")],
                                [dict(fixture=g, entry="x", oracle="y", at_its_word=g != "c") for g in "abc"])
        self.assertEqual(out, {"pairs": len(got), "alone": 2, "networks": {"fast_greedy/igraph": 1, "x/y": 2}})

    def test_plant_a_side_that_stands_alone_is_held_to_its_words(self):
        """The definition has no value there (the shortest paths of weighted_dir tie), and NetworkX is the only tool."""
        g, entry, side = "weighted_dir", "cx_reaching_local_weighted", "networkx"
        pairs, units = self.judge(g, entry, side)
        self.assertEqual((pairs, units[side]), ({}, "alone"))
        pairs, units = self.judge(g, entry, side, lambda rows: ["9.5", *rows[1:]])
        self.assertEqual((pairs, units[side]), ({}, "differs"))

    def test_plant_a_value_inside_a_wide_window_is_held_to_the_method(self):
        """Within the distance that the block states, and the quality of no groups, the energy of no groups, or the end of no
        run of the greedy mergers."""
        for g, entry, side, wrong in (("karate", "leiden_cpm", "pyigraph", "0.57"), ("twomode_weighted", "fast_greedy", "networkx", "0.213"),
                                      ("twomode_weighted", "fast_greedy", "definition", "0.213"),
                                      ("twomode_weighted", "spinglass_energy", "pyigraph", "-8.119"),
                                      ("twomode_weighted", "spinglass_energy_simple", "pyigraph", "-22.0123")):
            with self.subTest(g=g, entry=entry, side=side):
                pairs, units = self.judge(g, entry, side)
                self.assertNotIn("differs", {*units.values(), *(v[0] for v in pairs.values())})
                pairs, units = self.judge(g, entry, side, lambda rows: [wrong])
                self.assertIn("differs", {units.get(side), *(v[0] for v in pairs.values())}, (pairs, units))

    def test_a_value_inside_a_wide_window_is_said_to_be_no_more(self):
        """No network is at hand for the rule here; and a distance of a rounding is a test of the value, no window."""
        prove = lambda *_a: None
        prove.within = lambda side, v, forms: ag.words.within("leiden_cpm", side, None, v, forms)
        block = {"oracles": {"pyigraph": {"expect": [{"within": {"abs": 0.05, "rel": 0}}]}}}
        sides = [(n, side(n, c), [x]) for n, c, x in (("networkit", "value", 0.5475), ("pyigraph", "documented", 0.53))]
        for s in sides:
            s[1]["partial"] = False
        ok, why = ag.as_declared(block, "g", *sides, {"abs": 0, "rel": 1e-12}, {}, "", None, prove)
        self.assertTrue(ok)
        self.assertEqual(why, "inside a declared window: pyigraph (inside a declared window of 9.4% of the value)")
        got = ag.in_windows([{"outcome": "documented", "detail": why + "; index 0", "entry": "leiden_cpm", "fixture": "g"}])
        self.assertEqual(got, {"pairs": 1, "sides": {"leiden_cpm/pyigraph": {"networks": 1, "widest_percent": 9.4, "around_zero": 0}}})
        block["oracles"]["pyigraph"]["expect"] = [{"within": {"abs": 1e-6}}]
        sides[1] = ("pyigraph", sides[1][1], [0.5475005])
        self.assertEqual(ag.as_declared(block, "g", *sides, {"abs": 0, "rel": 1e-12}, {}, "", None, prove), (True, "every element as declared"))

    def test_plant_a_side_beyond_a_proven_bound_is_no_convention(self):
        """The modularity of python-igraph's Leiden on davis_twomode, twice what it is: above the largest that any groups have."""
        pairs, units = self.judge("davis_twomode", "leiden_modularity", "pyigraph")
        self.assertNotIn("differs", units.values(), pairs)
        pairs, units = self.judge("davis_twomode", "leiden_modularity", "pyigraph", lambda rows: [repr(2 * float(rows[0])), *rows[1:]])
        self.assertIn("differs", {v[0] for v in pairs.values()}, pairs)
        self.assertEqual(units["pyigraph"], "differs", pairs)


class Units(unittest.TestCase):
    def test_an_untested_difference_is_no_convention(self):
        sd = {"definition": side("definition"), "x": side("x", "documented", waiver="tag")}
        self.assertEqual(ag.settle_unit("x", sd, [pair("x", "definition", "untested")])[0], "untested")
        self.assertEqual(ag.settle_unit("definition", sd, [pair("x", "definition", "untested")])[0], "unconfirmed")
        self.assertEqual(ag.settle_unit("x", sd, [pair("x", "definition", "other_unjudged")])[0], "convention")

    def test_a_difference_that_nothing_judged_is_no_convention(self):
        sd = {"definition": side("definition"), "x": side("x", "documented", waiver="tag"), "y": side("y", "documented", waiver="tag")}
        word = dict(pair("x", "y", "not_judged"), detail="declared in words alone: x; index 0")
        self.assertEqual(ag.settle_unit("x", sd, [word]), ("not_judged", "y"))
        self.assertEqual(ag.settle_unit("y", sd, [word])[0], "convention")            # its own declared form was held
        both = dict(word, detail="declared in words alone: x, y; index 0")
        self.assertEqual([ag.settle_unit(s, sd, [both])[0] for s in "xy"], ["not_judged"] * 2)
        seeds = dict(word, detail="rounding decides the law of quality")
        self.assertEqual([ag.settle_unit(s, sd, [seeds])[0] for s in "xy"], ["not_judged"] * 2)
        held = pair("x", "definition", "documented")
        self.assertEqual(ag.settle_unit("x", dict(sd, definition=side("definition")), [held, word])[0], "convention")
        self.assertIsNone(ag.state_of(collections.Counter(not_judged=9)))
        self.assertTrue(ag.documented_unjudged({"outcome": "not_judged", "waiver": "tag"}))

    def test_a_statistic_that_rounding_decides_is_left_out(self):
        spec = {"randomized": {"statistics": ["quality", "groups"], "alpha": 0.001}}
        flat = lambda q, k: [x for i in range(200) for x in (q + i % 7, k + i % 3)]
        def judged(a, b, away):
            with mock.patch.object(ag, "unflatten", lambda v: list(zip(v[::2], v[1::2]))):
                return ag.compare_distribution(spec, a, b, away)
        one, other, groups = flat(0, 3), flat(5, 3), flat(0, 9)
        self.assertEqual(judged(one, other, ())[0], "differs")
        # one partition as two libraries add its modularity up (631 / 51200, runner/tests/test_layers.py): one law
        sums = [[x for _ in range(20) for x in (q, 2.0)] for q in (0.012324218750000058, 0.012324218749999782, 0.0123242189)]
        self.assertEqual(judged(sums[0], sums[1], ())[0], "agree")
        self.assertEqual(judged(sums[0], sums[2], ())[0], "differs")
        self.assertEqual(judged(one, other, {"quality": "why"}), ("agree", "rounding decides the law of quality"))
        self.assertEqual(judged(one, groups, {"quality": "why"})[0], "differs")
        self.assertEqual(judged(one, other, {"quality": "", "groups": ""}),
                         ("not_judged", "rounding decides the law of quality; rounding decides the law of groups"))
        told = [dict(pair("x", "y", o), entry="s", fixture="g", detail=d) for o, d in (
            ("not_judged", "rounding decides the law of quality"), ("agree", "rounding decides the law of quality"),
            ("not_judged", "declared in words alone: x; index 0"))]
        self.assertEqual(ag.by_rounding(told), {"pairs": 1, "in_part": 1, "networks": {"s": ["g"]}})
        self.assertEqual(ag.in_words_alone(told, [])["pairs"], 1)

    def test_no_value_is_no_agreeing_value(self):
        sd = {"definition": side("definition"), "x": side("x"), "y": side("y")}
        for oc in ("agree_no_value", "no_value"):
            self.assertEqual(ag.settle_unit("x", sd, [pair("x", "definition", oc)])[0], oc)
            self.assertIsNone(ag.state_of(collections.Counter({oc: 9, "constant": 2, "agree": 1})))
        self.assertEqual(ag.settle_unit("x", sd, [pair("x", "definition", "agree_no_value"), pair("x", "y", "agree")])[0], "agree_no_value")
        self.assertTrue(ag.documented_unjudged({"outcome": "agree_no_value", "waiver": "tag"}))
        why = ag.not_judged_reason(("m", "x"), collections.Counter(agree_no_value=2), collections.defaultdict(list, agree_no_value=["a/e", "b/e"]))
        self.assertEqual(why["short"], "Not judged: it agrees only where neither side has a value.")

    def test_definition_decides(self):
        sd = {"definition": side("definition"), "x": side("x"), "y": side("y")}
        mine = [pair("x", "definition", "differs"), pair("x", "y", "agree")]
        self.assertEqual(ag.settle_unit("x", sd, mine)[0], "differs")

    def test_without_definition_any_tool(self):
        sd = {"x": side("x"), "y": side("y"), "z": side("z")}
        self.assertEqual(ag.settle_unit("x", sd, [pair("x", "y", "agree"), pair("x", "z", "differs")])[0], "agree")
        self.assertEqual(ag.settle_unit("x", sd, [])[0], "alone")

    def test_documented(self):
        sd = {"definition": side("definition"), "x": side("x", "documented", waiver="tag"), "y": side("y")}
        self.assertEqual(ag.settle_unit("x", sd, [pair("x", "definition", "documented")])[0], "convention")
        sd["x"] = side("x")
        sd["definition"] = side("definition", "documented")
        self.assertEqual(ag.settle_unit("x", sd, [pair("x", "definition", "documented")])[0], "unconfirmed")

    def test_shared_convention_is_not_agreement(self):
        sd = {"x": side("x", "documented", waiver="tag"), "y": side("y", "documented", waiver="tag")}
        self.assertEqual(ag.settle_unit("x", sd, [pair("x", "y", "agree")])[0], "convention")

    def test_known_classes(self):
        sd = {"definition": side("definition"), "x": side("x")}
        for cls, want in (("convention", "convention"), ("oracle_bug", "known_bug"), ("harness", "excluded")):
            p = pair("x", "definition", "known", known=f"x:{cls}:G1")
            self.assertEqual(ag.settle_unit("x", sd, [p])[0], want)
        p = pair("x", "definition", "known", known="definition:oracle_bug:O4")
        self.assertEqual(ag.settle_unit("x", sd, [p])[0], "unconfirmed")

    def test_states(self):
        C = collections.Counter
        self.assertEqual(ag.state_of(C(agree=3)), "checked-agrees")
        self.assertEqual(ag.state_of(C(agree=3, convention=1)), "checked-convention")
        self.assertIsNone(ag.state_of(C(agree=3, differs=1)))
        self.assertIsNone(ag.state_of(C(agree=3, convention=1, differs=1)))
        self.assertIsNone(ag.state_of(C(agree=3, documented_unjudged=1)))
        self.assertIsNone(ag.state_of(C(alone=5)))

    def test_no_state_rests_on_a_network_outside_the_corpus(self):
        """A difference documented on a larger network takes no state away and is written beside the entry; the
        same difference documented on a network of the corpus still does (the planted case)."""
        manifest = {"e": {"oracles": {"definition": None, "networkx": {"differs_on": ["large"]}}}}
        agreed = [{"fixture": g, "entry": "e", "oracle": "networkx", "tool": "networkx", "outcome": "agree", "waiver": ""}
                  for g in ("a", "b", "c")]

        def state(units):
            cnt = collections.Counter(u["outcome"] for u in units)
            cnt["documented_unjudged"] = sum(map(ag.documented_unjudged, units))
            return ag.state_of(cnt)
        out = ag.outside_units(manifest, {"a", "b", "c"}, {"networkx": "networkx"})
        self.assertEqual([(u["fixture"], u["outcome"]) for u in out], [("large", "outside")])
        self.assertEqual(state(agreed + out), "checked-agrees")
        self.assertEqual(ag.outside_rows([dict(u, measure="m") for u in agreed + out]),
                         [{"measure": "m", "tool": "networkx", "entry": "e", "networks": "large"}])
        for outcome in ("agree", "alone", "notrun", "bound", "constant", "vacuous", "one_source"):
            planted = dict(agreed[0], fixture="d", outcome=outcome, waiver="cell")
            self.assertIsNone(state(agreed + out + [planted]), outcome)
        self.assertIsNone(state(agreed + [dict(agreed[0], fixture="d", outcome="undefined_valued")]))


class StaleWaivers(unittest.TestCase):
    def test_a_cell_that_agrees_needs_a_line_and_a_line_needs_such_a_cell(self):
        def unit(g, outcome, waiver="cell"):
            return {"fixture": g, "entry": "e", "oracle": "o", "against": "definition", "outcome": outcome, "waiver": waiver}
        units = [unit("g", "agree"), unit("h", "convention"), unit("k", "agree", "tag")]
        stale, bad = ag.stale_waivers(units, {("g", "e", "o"): "why"})
        self.assertEqual(([u["fixture"] for u in stale], bad), (["g"], []))
        self.assertIn("g/e/o is listed in differs_on", ag.stale_waivers(units, {})[1][0])
        self.assertEqual(ag.stale_waivers(units, {("g", "e", "o"): "why", ("h", "e", "o"): "why"})[1],
                         ["stale_waivers.toml: h/e/o is no cell that agrees against its listing: drop the line"])


class OneSource(unittest.TestCase):
    """Equality with a restatement of the tool, or with our own formula on its output, is no agreement."""
    MANIFEST = {"e": {"oracles": {"definition": None, "networkx": None, "igraph": None}}}

    def outcome(self, lin, *pairs, tool="networkx"):
        full = {"library": {"networkx": "networkx", "igraph": "igraph"}, "wrapper": [], "shared": [], "restated": [], "delivers": {}, **lin}
        units = [{"fixture": "g", "entry": "e", "oracle": tool, "tool": tool, "outcome": "agree"}]
        ag.one_source(units, [pair(a, b, "agree") for a, b in pairs], self.MANIFEST, {"e": "area"}, full)
        return units[0]["outcome"], units[0].get("steps")

    def test_the_rule(self):
        copy = {"restated": [{"area": "area", "lineage": "networkx", "entries": ["e"]}]}
        steps = {"delivers": {("networkx", "e"): ("steps", "parts")}}
        nd, ni = ("networkx", "definition"), ("networkx", "igraph")
        self.assertEqual(self.outcome({}, nd), ("agree", None))
        self.assertEqual(self.outcome(copy, nd), ("one_source", False))
        self.assertEqual(self.outcome(steps, nd), ("one_source", True))
        self.assertEqual(self.outcome(copy, nd, ni), ("agree", None))
        # the definition that restates NetworkX is another source for igraph
        self.assertEqual(self.outcome(copy, ("igraph", "definition"), tool="igraph"), ("agree", None))

    def test_the_state(self):
        self.assertIsNone(ag.state_of(collections.Counter(one_source=5)))
        self.assertEqual(ag.state_of(collections.Counter(one_source=5, agree=2)), "checked-agrees")
        z = ag.not_judged_reason(("m", "t"), collections.Counter(one_source=1), collections.defaultdict(list, restated=["karate/e"]))
        self.assertIn("restates this tool's own procedure", z["why"])
        self.assertTrue(z["short"].startswith("Not judged: one source."))


class Unexplained(unittest.TestCase):
    def test_a_difference_names_itself_without_an_option(self):
        """The counts say that something differs; the log says what."""
        tables = {"rows.csv": "fixture,entry,a,b,outcome,detail\nkarate,x,definition,igraph,differs,index 3: 1 against 2\n"
                              "karate,x,definition,sna,agree,\n",
                  "units.csv": "fixture,entry,oracle,outcome,against\nkarate,x,igraph,differs,definition\n"
                               "karate,x,sna,agree,\n"}
        self.assertEqual(ag.unexplained_lines(tables),
                         ["differs: pair karate/x definition against igraph: index 3: 1 against 2",
                          "differs: unit karate/x/igraph against definition"])
        self.assertEqual(ag.unexplained_lines(tables, 1)[1], "... and 1 more (rows.csv, units.csv)")


class Trace(unittest.TestCase):
    def test_committed_rows_trace(self):
        self.assertEqual(ag.trace(), [])

    def _planted(self, edit):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp)
        shutil.copytree(ag.DATA / "agreement", tmp / "agreement")
        shutil.copy(ag.DATA / "findings.json", tmp / "findings.json")
        rows = list(csv.DictReader((ag.DATA / "capabilities.csv").open(newline="")))
        planted = edit(rows)
        with (tmp / "capabilities.csv").open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=ag.COLUMNS, lineterminator="\r\n")
            w.writeheader()
            w.writerows(rows)
        return ag.trace(tmp), planted

    def test_planted_untraceable_rows_fail(self):
        def edit(rows):
            out = []
            # a row nothing compares, claimed checked
            r = next(r for r in rows if r["state"] == "reported-in-docs")
            r["state"] = "checked-agrees"
            out.append(f"{r['measure']}/{r['tool']}")
            # a row with no independent value, claimed checked
            r = next(r for r in rows if r["state"] == "not-judged")
            r["state"] = "checked-agrees"
            out.append(f"{r['measure']}/{r['tool']}")
            # an agreeing row claimed to differ by convention
            r = next(r for r in rows if r["state"] == "checked-agrees" and r["measure"] != out[0].split("/")[0])
            r["state"] = "checked-convention"
            out.append(f"{r['measure']}/{r['tool']}")
            # a row of a tool that no unit of the measure has
            rows.append({"measure": rows[0]["measure"], "tool": "planted-tool", "state": "checked-agrees",
                         "api_names": "", "comparisons_agreeing": "1", "comparisons_differing": "0", "source": ""})
            out.append(f"{rows[0]['measure']}/planted-tool")
            return out

        bad, planted = self._planted(edit)
        self.assertEqual(sorted(b.split(": ")[0] for b in bad), sorted(planted))

    def test_states_row_without_the_claimed_unit_fails(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp)
        shutil.copy(ag.DATA / "capabilities.csv", tmp / "capabilities.csv")
        shutil.copy(ag.DATA / "findings.json", tmp / "findings.json")
        (tmp / "agreement").mkdir()
        rows = list(csv.DictReader((ag.DATA / "agreement" / "states.csv").open(newline="")))
        r = next(r for r in rows if r["state"] == "checked-agrees")
        r["agree"] = "0"
        with (tmp / "agreement" / "states.csv").open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
        self.assertEqual([b.split(": ")[0] for b in ag.trace(tmp)], [f"{r['measure']}/{r['tool']}"])

    def test_full_tables(self):
        states = "measure,tool,state," + ",".join(ag.OUTCOMES) + "\n" + "m,x,checked-agrees," + \
            ",".join("1" if o == "agree" else "0" for o in ag.OUTCOMES) + "\n"
        unit = {"fixture": "g", "entry": "e", "oracle": "x", "tool": "x", "measure": "m", "outcome": "agree"}
        pair = {"fixture": "g", "entry": "e", "a": "definition", "b": "x"}
        self.assertEqual(ag.trace_full(states, [unit], [pair]), [])
        self.assertEqual(len(ag.trace_full(states, [unit], [])), 1)            # a unit without its pair
        self.assertEqual(len(ag.trace_full(states, [unit, dict(unit, fixture="h")], [pair, dict(pair, fixture="h")])), 1)


class PackVersions(unittest.TestCase):
    """agreement/pin.toml [tool_versions] is the pinned pack's PACK.json tool_versions (what
    data/tools.json pack_version is held to): a pack whose versions differ is refused."""

    def test_the_pin_holds_a_version_for_every_tool_it_names(self):
        pin = ag.load_pin()
        self.assertIn("tool_versions", pin)
        self.assertEqual(ag.pack_versions_problems({"tool_versions": dict(pin["tool_versions"])}, pin), [])

    def test_plant_a_pack_of_other_versions(self):
        pin = {"tool_versions": {"networkit": "networkit 11.3", "sknetwork": "scikit-network 0.33.0"}}
        meta = {"tool_versions": {"networkit": "networkit 11.3", "sknetwork": "scikit-network 0.33.5"}}
        self.assertIn("on sknetwork", ag.pack_versions_problems(meta, pin)[0])
        self.assertIn("no [tool_versions]", ag.pack_versions_problems(meta, {})[0])


if __name__ == "__main__":
    unittest.main()


class Precision(unittest.TestCase):
    """An exact oracle side declares its own precision: two such sides are held to it, not to the
    entry's sampling tolerance (runner/JUDGE_FINDINGS.md R4)."""
    # karate's first edges: the exact spanning tree probabilities and the old pinv's (12 bits)
    EXACT = [0.19306451722866702, 0.20762570348259959, 0.25009855380753421]
    OLD_PINV = [0.193115234375, 0.207763671875, 0.250244140625]

    def setUp(self):
        import yaml
        with open(ROOT / "harness" / "manifest" / "trees_random.yaml") as f:
            self.spec = yaml.safe_load(f)["rst_edge_freq"]
        self.row = {"abs": 0.025, "rel": 0.0}

    def test_the_old_pinv_passes_the_sampling_tolerance(self):
        tol = ag.pair_tol(self.row, self.row)
        self.assertEqual(ag.compare_values(self.EXACT, self.OLD_PINV, False, False, tol)[0], "agree")

    def test_the_old_pinv_fails_the_declared_precision(self):
        pd, pn = ag.precision(self.spec, "definition"), ag.precision(self.spec, "networkx")
        self.assertIsNotNone(pd)
        tol = ag.pair_tol(self.row, self.row, pd, pn)
        self.assertEqual(ag.compare_values(self.EXACT, self.OLD_PINV, False, False, tol)[0], "differs")
        self.assertEqual(ag.compare_values(self.EXACT, [x * (1 + 1e-13) for x in self.EXACT], False, False,
                                           tol)[0], "agree")

    def test_an_estimate_beside_an_exact_value_has_its_own_tolerance_alone(self):
        """The exact side's row allows for a candidate's draws, and the exact value has none: 0.03 away from it
        is outside the 0.025 of the estimate and inside the sum of the two tolerances."""
        pd = ag.precision(self.spec, "definition")
        for tol in (ag.pair_tol(self.row, self.row, pd, None), ag.pair_tol(self.row, self.row, None, pd)):
            self.assertAlmostEqual(tol["abs"], 0.025, places=11)
            self.assertEqual(ag.compare_values([0.5, 0.2], [0.53, 0.2], False, False, tol)[0], "differs")
            self.assertEqual(ag.compare_values([0.5, 0.2], [0.524, 0.2], False, False, tol)[0], "agree")
        self.assertEqual(ag.pair_tol(self.row, self.row), {"abs": 0.05, "rel": 0.0})       # neither side exact

    def test_an_exact_side_says_its_precision(self):
        """Every side whose call says that it is exact, on an entry with a sampling tolerance, declares it."""
        import yaml
        for name in ("random_walks", "readings", "ergm", "similarity", "trees_random"):
            with open(ROOT / "harness" / "manifest" / f"{name}.yaml") as f:
                for e, spec in yaml.safe_load(f).items():
                    tol = spec.get("tolerance") or {}
                    if spec.get("compare", "values") != "values" or float(tol.get("abs", 0)) < 5e-4:
                        continue
                    d = (spec["oracles"].get("definition") or {})
                    call = d.get("call", "")
                    if ("exact" in call or e.startswith(("rw_end", "rws_visits"))) and "larger fixtures the mean" not in call:
                        self.assertIn("precision", d, e)


class Rows(unittest.TestCase):
    def test_a_number_of_minus_infinity_is_no_header(self):
        inf = math.inf
        self.assertEqual(ag.unflatten([-inf, 2.0, 1.0, 5.0, 2.0, 6.0, 7.0]), [(5.0,), (6.0, 7.0)])
        for v in ([-inf, -inf, 3.0], [-inf, 4.0, 4.0], [-inf]):
            self.assertEqual(ag.unflatten(v), [(x,) for x in v])


def ag_common():
    sys.path.insert(0, str(ROOT / "harness"))
    import common
    return common


class PlatformRows(unittest.TestCase):
    """data/agreement/platforms.csv: a script recorded unavailable or failing on a platform leaves
    each entry it computes for its tool without a value there, listed with the recorded reason."""
    HEAD = "platform\ttool\tmeasure\tinput\tkind\tmax_abs\tmax_rel\tdetail\n"
    ROW = "windows\tscript:graphtool_oracle.py\t*\t*\tunavailable\t\t\tenvironment graph-tool not installed\n"

    def rows(self, reasons, record=True):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            (d / "differences.tsv").write_text(self.HEAD + self.ROW)
            (d / "reasons.tsv").write_text("platform\ttool\tmeasure\treason\n" + reasons)
            if record:
                (d / "graphtool_oracle.py.json").write_text('{"inputs": "x", "oracles": ["graphtool"]}\n')
            return ag.platform_rows(set(), {}, {}, data=d, hashes=d)

    def test_a_script_stopped_in_one_cell_lists_only_the_entries_without_a_value(self):
        """The committed data: one search did not return on one network of macOS, and the script had written the ones before."""
        rows, problems = ag.platform_rows(set(), {}, {})
        self.assertEqual(problems, [])
        self.assertEqual([r for r in rows if r["platform"] == "macos" and r["script"] == "graphtool_more_oracle.py"], [])
        names = ag_common().fixture_names()
        with tempfile.TemporaryDirectory() as t:            # stopped in the first cell, or no one knows where: every entry
            d = Path(t)
            (d / "differences.tsv").write_text(self.HEAD + "macos\tscript:graphtool_more_oracle.py\t*\t*\tfails\t\t\tstopped\n")
            (d / "reasons.tsv").write_text("platform\ttool\tmeasure\treason\nmacos\tscript:graphtool_more_oracle.py\t*\twhy\n")
            (d / "graphtool_more_oracle.py.json").write_text('{"inputs": "x", "oracles": ["graphtool"]}\n')
            unknown = ag.platform_rows(set(), {}, {}, data=d, hashes=d)[0]
            stop = "platform\tscript\tentry\tnetwork\nmacos\tgraphtool_more_oracle.py\tcyc_girth\t"
            (d / "stopped.tsv").write_text(stop + names[0] + "\n")
            first = {r["entry"] for r in ag.platform_rows(set(), {}, {}, data=d, hashes=d)[0]}
        self.assertEqual(len(unknown), 119)
        self.assertIn("cyc_girth", first)
        self.assertTrue(0 < len(first) < 119, len(first))      # those before cyc_girth in the manifest have the first network

    def test_a_stop_that_no_failure_records_is_a_problem(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            (d / "differences.tsv").write_text(self.HEAD)
            (d / "reasons.tsv").write_text("platform\ttool\tmeasure\treason\n")
            (d / "stopped.tsv").write_text("platform\tscript\tentry\tnetwork\nmacos\tx_oracle.py\tdegree_all\tkarate\n")
            self.assertEqual(len(ag.platform_rows(set(), {}, {}, data=d, hashes=d)[1]), 1)

    def test_every_entry_of_the_tool_is_listed_with_its_reason(self):
        rows, problems = self.rows("windows\tscript:graphtool_oracle.py\t*\tno win-64 build\n")
        self.assertEqual(problems, [])
        self.assertGreater(len(rows), 10)
        self.assertEqual({(r["platform"], r["tool"], r["outcome"], r["reason"]) for r in rows},
                         {("windows", "graphtool", "not-run", "no win-64 build")})

    def test_plant_no_reason(self):
        rows, problems = self.rows("")
        self.assertEqual(len(problems), 1)
        self.assertIn("graphtool_oracle.py is unavailable with no reason", problems[0])

    def test_plant_no_run_record(self):
        _, problems = self.rows("windows\tscript:graphtool_oracle.py\t*\tx\n", record=False)
        self.assertIn("no run record", problems[0])

    def test_the_committed_list_names_the_windows_gaps(self):
        with open(ag.OUT / "platforms.csv", newline="") as f:
            rows = list(csv.DictReader(f))
        tools = {r["tool"] for r in rows if r["platform"] == "windows" and r["outcome"] == "not-run"}
        self.assertTrue({"graphtool", "nauty", "bct", "boost"} <= tools, tools)
        self.assertTrue(all(r["reason"] for r in rows))
