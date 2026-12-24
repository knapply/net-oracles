"""The triage's rules on a hand-made run: a known key's `when`, `against` and `within`,
and the contradicted state; a planted disagreement larger than a key's `within` is
not explained by it.

    python3 -m unittest discover -s fuzz/tests -v
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "fuzz"))
import triage  # noqa: E402

MANIFEST = {"e": {"tolerance": {"rel": 1e-12, "abs": 0.0},
                  "oracles": {o: {"call": "-"} for o in ("definition", "x", "y", "z", "igraph", "pyigraph")}}}


def run(values: dict, keys: list[dict], tags=("weighted",)) -> dict:
    """{(a, b): status} of the triage of one graph `g` and entry `e`."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "graphs" / "g").mkdir(parents=True)
        (root / "graphs" / "g" / "meta.json").write_text(json.dumps(
            {"n": 2, "directed": False, "weighted": True, "tags": list(tags)}))
        (root / "graphs" / "g" / "edges.csv").write_text("from,to,weight\n0,1,-3.0\n")
        for o, v in values.items():
            d = root / "values" / o / "g"
            d.mkdir(parents=True)
            (d / "e.csv").write_text("value\n" + "".join(f"{x!r}\n" for x in v))
        known = {}
        for k in keys:
            known.setdefault((k["entry"], k["tool"]), []).append(k)
        res = triage.triage(root, MANIFEST, known)
    return {(r["a"], r["b"]): r["status"] for r in res["rows"] if r["outcome"] == "differs"}


KEY = {"entry": "e", "tool": "x", "class": "harness", "group": "H0", "alone": ["y"],
       "within": {"abs": 10.0, "nonfinite": "tool"}}
NAN = float("nan")


class Within(unittest.TestCase):
    def test_small_difference_is_known(self):
        st = run({"x": [1.0, 2.0005], "y": [1.0, 2.0]}, [dict(KEY, within={"rel": 1e-3})])
        self.assertEqual(st, {("x", "y"): "known"})

    def test_planted_larger_difference_is_unknown(self):
        st = run({"x": [1.0, 2.5], "y": [1.0, 2.0]}, [dict(KEY, within={"rel": 1e-3})])
        self.assertEqual(st, {("x", "y"): "unknown"})

    def test_peak_is_of_the_side_not_blamed(self):
        key = dict(KEY, within={"peak": 1.0})
        self.assertEqual(run({"x": [3.0], "y": [2.0]}, [key]), {("x", "y"): "known"})
        self.assertEqual(run({"x": [5.0], "y": [2.0]}, [key]), {("x", "y"): "unknown"})
        any_side = dict(KEY, tool="*", within={"peak": 1.0})
        del any_side["alone"]
        self.assertEqual(run({"x": [5.0], "y": [2.0]}, [any_side]), {("x", "y"): "unknown"})

    def test_pairs_and_weighted(self):
        key = dict(KEY, within={"pairs": 1.0})                 # n = 2, the largest weight 3
        self.assertEqual(run({"x": [4.0], "y": [0.0]}, [key]), {("x", "y"): "known"})
        self.assertEqual(run({"x": [5.0], "y": [0.0]}, [key]), {("x", "y"): "unknown"})
        key = dict(KEY, within={"pairs": 1.0, "weighted": True})
        self.assertEqual(run({"x": [12.0], "y": [0.0]}, [key]), {("x", "y"): "known"})
        self.assertEqual(run({"x": [13.0], "y": [0.0]}, [key]), {("x", "y"): "unknown"})

    def test_a_planted_nan_of_the_other_tool_is_unknown(self):
        self.assertEqual(run({"x": [NAN], "y": [2.0]}, [KEY]), {("x", "y"): "known"})
        self.assertEqual(run({"x": [2.0], "y": [NAN]}, [KEY]), {("x", "y"): "unknown"})

    def test_another_length_needs_shape(self):
        self.assertEqual(run({"x": [1.0, 2.0], "y": [1.0]}, [KEY]), {("x", "y"): "unknown"})
        self.assertEqual(run({"x": [1.0, 2.0], "y": [1.0]}, [dict(KEY, within={"shape": True})]),
                         {("x", "y"): "known"})

    def test_within_absolute(self):
        key = dict(KEY, within={"abs": 1e-6})
        self.assertEqual(run({"x": [0.0], "y": [5e-7]}, [key]), {("x", "y"): "known"})
        self.assertEqual(run({"x": [0.0], "y": [5e-6]}, [key]), {("x", "y"): "unknown"})

    def test_within_by_column(self):
        """A seed sample's modularity and its number of groups are bounded apart: a modularity off by 1
        is not known because the number of groups may differ by more."""
        fits = lambda b, w: triage.within_fn(("x", "y"), [(0.5, 3.0), (0.4, 4.0)], b, "distribution")(
            dict(KEY, within=w))
        self.assertTrue(fits([(0.4, 4.0), (0.4, 4.0)], {"abs": [0.11, 1.0]}))
        self.assertFalse(fits([(0.5, 3.0), (1.4, 4.0)], {"abs": [0.11, 1.0]}))
        self.assertTrue(fits([(0.5, 3.0), (1.4, 4.0)], {"abs": 1.0}))
        self.assertFalse(fits([(0.5, 3.0), (0.4, 6.0)], {"abs": [0.11, 1.0]}))
        self.assertFalse(fits([(0.5, 3.0), (0.4, 4.0)], {"abs": [0.11]}))

    def test_missing_or_vacuous_within_refused(self):
        for w in ("", "within = {tol = 1}", "within = {}", "within = {rel = 1.0}", "within = {abs = inf}",
                  "within = {nonfinite = true}", "within = {abs = []}", "within = {abs = [1.0, inf]}",
                  "within = {abs = [1.0], peak = 1.0}", "within = {abs = [1.0], weighted = true}", "within = {shape = false}", "within = {abs = 1.0}\nalone = [\"y\"]\nagainst = [\"z\"]"):
            with tempfile.TemporaryDirectory() as tmp, self.subTest(w):
                (Path(tmp) / "k.toml").write_text(
                    f'[[key]]\nentry = "e"\ntool = "x"\nclass = "harness"\ngroup = "H0"\n{w}\n')
                with self.assertRaises(ValueError):
                    triage.load_known(Path(tmp))

    def test_the_committed_keys_are_bounded(self):
        self.assertGreater(len(triage.load_known()), 100)

    def test_gives_names_the_wrong_output(self):
        """The plant: a key for a tool that returns 0 everywhere does not excuse another wrong vector."""
        key = dict(KEY, against=["y"], gives=[0], within={"abs": 10.0})
        self.assertEqual(run({"x": [0.0, 0.0], "y": [1.0, 2.0]}, [key]), {("x", "y"): "known"})
        for wrong in ([0.0, 2.0], [1.0, 2.0005], [3.0, 3.0]):
            self.assertEqual(run({"x": wrong, "y": [1.0, 2.0]}, [key]), {("x", "y"): "unknown"}, wrong)
        self.assertEqual(run({"x": [1.0, 2.0], "y": [0.0, 0.0]}, [key]), {("x", "y"): "unknown"})

    def test_the_igraph_eigenvector_keys_excuse_zeros_only(self):
        known = triage.load_known(ROOT / "fuzz" / "known")
        for entry in ("eigenvector", "eigenvector_weighted"):
            (key,) = [k for k in known[(entry, "igraph")] if k["group"] == "O15"]
            self.assertTrue(triage.gives(key, [0.0, 0.0]))
            self.assertFalse(triage.gives(key, [5.96e-8, 4.3143e-5, 1.0]))

    def test_malformed_gives_refused(self):
        for tool, given in (("x", "[]"), ("x", "0"), ("x", '["0"]'), ("*", "[0]")):
            with tempfile.TemporaryDirectory() as tmp:
                (Path(tmp) / "k.toml").write_text(f'[[key]]\nentry = "e"\ntool = "{tool}"\nclass = "oracle_bug"\n'
                                                  f'group = "O0"\nwhen = ["loops"]\nwithin = {{abs = 1.0}}\ngives = {given}\n')
                with self.assertRaises(ValueError):
                    triage.load_known(Path(tmp))


class AbsentDefinition(unittest.TestCase):
    """The plant of a new bug of y on an entry whose known key blames x: the definition did not run."""
    BARE = {k: v for k, v in KEY.items() if k != "alone"}

    def test_nobody_to_ask_is_unknown_unless_the_key_names_the_pair(self):
        values = {"x": [1.0], "y": [2.0]}
        self.assertEqual(run(values, [self.BARE]), {("x", "y"): "unknown"})
        self.assertEqual(run(values, [KEY]), {("x", "y"): "known"})

    def test_a_third_tool_that_sides_with_the_blamed_one_contradicts_the_key(self):
        st = run({"x": [1.0], "y": [2.0], "z": [1.0]}, [KEY])
        self.assertEqual((st[("x", "y")], st[("y", "z")]), ("changed", "unknown"))

    def test_a_third_tool_that_sides_with_the_other_one_bears_the_key_out(self):
        self.assertEqual(run({"x": [1.0], "y": [2.0], "z": [2.0]}, [self.BARE])[("x", "y")], "known")

    def test_two_bindings_of_one_library_are_one_witness(self):
        self.assertEqual(run({"igraph": [2.0], "x": [1.0], "pyigraph": [2.0]}, [self.BARE]),
                         {("igraph", "x"): "unknown", ("pyigraph", "x"): "unknown"})

    def test_the_definition_alone_is_asked_where_it_answered(self):
        st = run({"definition": [2.0], "x": [1.0], "y": [2.0], "z": [1.0]}, [self.BARE])
        self.assertEqual(st[("x", "y")], "known")


class Scope(unittest.TestCase):
    """A key that says nothing of what it excuses is refused where the keys are read."""

    def load(self, more: str):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "k.toml").write_text(
                '[[key]]\nentry = "e"\ntool = "x"\nclass = "convention"\ngroup = "C0"\n' + more)
            return triage.load_known(Path(tmp))

    def test_planted_unscoped_key_is_refused(self):
        with self.assertRaises(ValueError) as c:
            self.load("")
        self.assertIn("`within` is missing", str(c.exception))

    def test_scoped_keys_load(self):
        for more in ('when = ["loops"]\n', 'against = ["definition"]\n', ''):
            self.assertEqual(len(self.load(more + 'within = {abs = 1e-9}\n')), 1)

    def test_every_committed_key_loads(self):
        self.assertGreater(len(triage.load_known(ROOT / "fuzz" / "known")), 100)


def committed(entry: str, values: dict, edges: list[tuple], n: int, named=None) -> dict:
    """{(a, b): status} of the triage of one weighted graph with the committed manifest and keys;
    `named`: {entry: {oracle: values}} of further entries."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "graphs" / "g").mkdir(parents=True)
        (root / "graphs" / "g" / "meta.json").write_text(json.dumps(
            {"n": n, "directed": False, "weighted": True, "tags": ["weighted"]}))
        (root / "graphs" / "g" / "edges.csv").write_text(
            "from,to,weight\n" + "".join(f"{a},{b},{w}\n" for a, b, w in edges))
        for e, sides in {entry: values, **(named or {})}.items():
            for o, v in sides.items():
                d = root / "values" / o / "g"
                d.mkdir(parents=True, exist_ok=True)
                (d / f"{e}.csv").write_text("value\n" + "".join(f"{x!r}\n" for x in v))
        res = triage.triage(root, triage.load_manifest(ROOT / "harness" / "manifest"), triage.load_known())
    return {(r["a"], r["b"]): r["status"] for r in res["rows"] if r["outcome"] == "differs" and r["entry"] == entry}


class Cause(unittest.TestCase):
    """A key whose bound admits any value of the measure is tied to its cause: a wrong value on a graph
    without the cause is unknown."""
    PATH = [(i, i + 1, 1.5 + 0.37 * i) for i in range(11)]
    SMALL = [(a, b, 1.0) for a in range(6) for b in range(a + 1, 6)]
    PAIR = ("definition", "networkx")

    def subset(self, values, edges, n, kept):
        named = {"assort_numeric_subset_set_values": {"definition": [kept]}}
        return committed("assort_numeric_subset", dict(zip(self.PAIR, ([v] for v in values))), edges, n, named)

    def test_planted_subset_coefficients_are_unknown_where_no_edge_drops(self):
        for d, x in ((0.25, -0.95), (-0.99, 0.25), (0.25, NAN), (NAN, 0.25)):
            with self.subTest(definition=d, networkx=x):
                self.assertEqual(self.subset((d, x), self.PATH, 12, x), {self.PAIR: "unknown"})

    def test_a_subset_coefficient_is_known_only_as_that_of_the_edges_kept(self):
        self.assertEqual(self.subset((-0.241, -0.32), self.SMALL, 6, -0.32), {self.PAIR: "known"})
        self.assertEqual(self.subset((-0.241, -0.95), self.SMALL, 6, -0.32), {self.PAIR: "unknown"})
        self.assertEqual(self.subset((-0.241, NAN), self.SMALL, 6, -0.32), {self.PAIR: "unknown"})

    def test_planted_betweenness_is_unknown_where_no_tie_is_lost(self):
        right = [float(i * (11 - i)) for i in range(12)]
        wrong = [x + 4.9 * (i == 5) for i, x in enumerate(right)]
        for tool in ("networkx", "graphtool"):
            sides = {"definition": right, "igraph": right, tool: wrong}
            st = committed("betweenness_weighted_strength", sides, self.PATH, 12)
            self.assertEqual(set(st.values()), {"unknown"}, st)
            self.assertEqual(len(st), 2, st)

    def test_the_betweenness_of_a_graph_that_loses_a_tie_is_known(self):
        case = ROOT / "fuzz" / "cases" / "betweenness_weighted_strength--networkx--a9fc0937"
        edges = triage.weighted_edges((case / "edges.csv").read_text())
        right = [100.0] * 140
        read = [101.0] + right[1:]
        for value, status in ((read, "known"), ([102.0] + right[1:], "unknown")):      # as the reading, and not
            st = committed("betweenness_weighted_strength",
                           {"definition": right, "igraph": right, "networkx": value}, edges, 140,
                           {"betweenness_weighted_strength_as_networkx": {"definition": read}})
            self.assertEqual(set(st.values()), {status}, st)

    def test_lost_ties(self):
        # lengths 2 + 2 = 4 add exactly: a tie, and none is lost
        self.assertFalse(triage.lost_ties(3, False, [(0, 1, 0.5), (1, 2, 0.5), (0, 2, 0.25)]))
        # whole numbers: 1 + 1 + 1/3 and 1/3 + 1 + 1 are one length, two sums in double precision
        ring = [(0, 1, 1.0), (1, 2, 1.0), (2, 3, 3.0), (0, 4, 3.0), (4, 5, 1.0), (5, 3, 1.0)]
        self.assertTrue(triage.lost_ties(6, False, ring))
        # unequal lengths, no tie at all
        self.assertFalse(triage.lost_ties(12, False, self.PATH))

    def test_a_key_with_an_unknown_cause_is_refused(self):
        for more in ('cause = "weather"\n', 'same_as = "definition"\n'):
            with self.assertRaises(ValueError):
                Scope().load(more + 'within = {abs = 1e-9}\n')


class AsDeclared(unittest.TestCase):
    """A disagreement on a tagged graph is documented only as the block's `expect` declares."""

    def status(self, x, expect=None, extra=None, y=(9.0, 2.0)):
        block = {"call": "-", "differs_when": ["weighted"]}
        if expect is not None:
            block["expect"] = expect
        manifest = {"e": {"tolerance": {"rel": 1e-12, "abs": 0.0},
                          "oracles": dict({"definition": {"call": "-"}, "x": block}, **(extra or {}))}}
        values = {"definition": [1.0, 2.0], "x": x}
        if extra:
            values["y"] = list(y)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "graphs" / "g").mkdir(parents=True)
            (root / "graphs" / "g" / "meta.json").write_text(json.dumps(
                {"n": 2, "directed": False, "weighted": True, "tags": ["weighted"]}))
            (root / "graphs" / "g" / "edges.csv").write_text("from,to,weight\n0,1,1.0\n")
            for o, v in values.items():
                d = root / "values" / o / "g"
                d.mkdir(parents=True)
                (d / "e.csv").write_text("value\n" + "".join(f"{v_!r}\n" for v_ in v))
            res = triage.triage(root, manifest, {})
        return {(r["a"], r["b"]): (r["outcome"], r["status"], r["detail"]) for r in res["rows"]}

    def test_without_an_expect_any_difference_is_documented(self):
        self.assertEqual(self.status([5.0, 2.0])[("definition", "x")][0], "documented")

    def test_the_declared_difference_is_documented(self):
        self.assertEqual(self.status([2.0, 4.0], [{"scale": 2}])[("definition", "x")][0], "documented")
        self.assertEqual(self.status([0.0, 2.0], [{"values": [0]}])[("definition", "x")][0], "documented")

    def test_planted_wrong_value_under_the_tag_is_not_documented(self):
        oc, st, detail = self.status([2.0, 4.5], [{"scale": 2}])[("definition", "x")]
        self.assertEqual((oc, st), ("differs", "unknown"))
        self.assertIn("not the declared difference", detail)

    def test_a_marker_in_place_of_a_list(self):
        """`instead`: the tool's -1 where the definition gives a list, and no other output."""
        self.assertEqual(self.status([-1.0], [{"instead": [-1]}])[("definition", "x")][0], "documented")
        for wrong in ([1.0], [-1.0, -1.0], [1.0, -1.0], [1.0, 2.0, -1.0]):
            self.assertEqual(self.status(wrong, [{"instead": [-1]}])[("definition", "x")][0], "differs", wrong)

    def test_same_as_reads_the_named_oracle_on_the_graph(self):
        y = {"y": {"call": "-", "differs_when": ["weighted"]}}
        self.assertEqual(self.status([9.0, 2.0], [{"same_as": "y"}], y)[("definition", "x")][0], "documented")
        self.assertEqual(self.status([8.0, 2.0], [{"same_as": "y"}], y)[("definition", "x")][0], "differs")

    def test_same_as_with_another_number_of_rows(self):
        """A subset of another length equals the reading of the same length, and no other vector does."""
        spec = {"tolerance": {"rel": 0.0, "abs": 0.0}}
        tool = {"differs_when": ["loops"], "expect": [{"same_as": "definition/e_as_x"}]}
        for mine, named, want in (([0.0, 1.0, 2.0], [0.0, 1.0, 2.0], True), ([], [], True),
                                  ([0.0, 1.0, 2.0], [0.0, 1.0, 3.0], False), ([], [0.0], False)):
            sides = ("definition", {}, [2.0]), ("x", tool, mine)
            for a, b in (sides, sides[::-1]):
                got = triage.as_declared(spec, a, b, "g", {"loops"}, 0.0, 0.0, lambda _n, v=named: v)
                self.assertEqual(got[0], want, (mine, named, a[0]))

    def test_same_as_holds_for_a_list_of_another_length(self):
        """A node set of another size than the entry's: equal to the named output or not."""
        for named, want in (([9.0, 2.0, 3.0], "documented"), ([9.0, 2.0, 4.0], "differs"),
                            ([9.0, 2.0], "differs")):
            y = {"y": {"call": "-", "differs_when": ["weighted"]}}
            got = self.status([9.0, 2.0, 3.0], [{"same_as": "y"}], y, named)[("definition", "x")][0]
            self.assertEqual(got, want, named)


class WhenAgainstChanged(unittest.TestCase):
    def test_when(self):
        key = dict(KEY, when=["zero_weights"])
        self.assertEqual(run({"x": [1.0], "y": [2.0]}, [key]), {("x", "y"): "unknown"})
        self.assertEqual(run({"x": [1.0], "y": [2.0]}, [key], tags=("zero_weights",)), {("x", "y"): "known"})

    def test_against(self):
        key = dict(KEY, against=["definition"])
        self.assertEqual(run({"x": [1.0], "y": [2.0]}, [key]), {("x", "y"): "unknown"})

    def test_contradicted_when_the_definition_sides_with_the_blamed_tool(self):
        st = run({"definition": [1.0], "x": [1.0], "y": [2.0]}, [KEY])
        self.assertEqual(st[("x", "y")], "changed")

    def test_any_side_key_is_never_contradicted(self):
        st = run({"definition": [1.0], "x": [1.0], "y": [2.0]}, [KEY, dict(KEY, tool="*", when=["weighted"])])
        self.assertEqual(st[("x", "y")], "known")



class CaseOfADeclaredKey(unittest.TestCase):
    """A case passes when its tool still differs there and the tool's own manifest block
    documents it (a key that the manifest declares too, as scripts/known_bugs.py asks), and
    fails when the documentation is the other side's or the tool agrees."""

    def case(self, values, blocks, wrote=None, **extra):
        manifest = {"e": {"tolerance": {"rel": 1e-12, "abs": 0.0},
                          "oracles": {o: dict({"call": "-"}, **b) for o, b in blocks.items()}}}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            g = root / "graphs" / "case-c"
            g.mkdir(parents=True)
            (g / "meta.json").write_text(json.dumps(
                {"n": 2, "directed": False, "weighted": True, "tags": ["zero_weights"]}))
            for o, v in values.items():
                d = root / "values" / o / "case-c"
                d.mkdir(parents=True)
                (d / "e.csv").write_text("value\n" + "".join(f"{x!r}\n" for x in v))
            cases = root / "cases" / "c"
            cases.mkdir(parents=True)
            (cases / "case.json").write_text(json.dumps(
                {"entry": "e", "tool": "x", "class": "oracle_bug", "group": "O0", **extra}))
            (g / "edges.csv").write_text("from,to,weight\n0,1,0.0\n")
            for o, v in (wrote or {}).items():
                (root / "values" / o).mkdir(parents=True, exist_ok=True)
                (root / "values" / o / "VERSION").write_text(v + "\n")
            saved, triage.CASES = triage.CASES, root / "cases"
            try:
                key = {"entry": "e", "tool": "x", "class": "oracle_bug", "group": "O0", "when": ["zero_weights"],
                       "within": {"abs": 2.0}}
                res = triage.triage(root, manifest, {("e", "x"): [key]})
            finally:
                triage.CASES = saved
        return [c["result"] for c in res["cases"]]

    def test_documented_by_the_tool(self):
        self.assertEqual(self.case({"definition": [1.0], "x": [2.0]},
                                   {"definition": {}, "x": {"differs_when": ["zero_weights"]}}), ["reproduced"])

    def test_documented_by_the_other_side(self):
        res = self.case({"definition": [1.0], "x": [2.0]},
                        {"definition": {"differs_when": ["zero_weights"]}, "x": {}})
        self.assertTrue(res[0].startswith("not reproduced"), res)

    def test_tool_agrees(self):
        res = self.case({"definition": [1.0], "x": [1.0]},
                        {"definition": {}, "x": {"differs_when": ["zero_weights"]}})
        self.assertTrue(res[0].startswith("not reproduced"), res)

    def test_a_witness_must_differ_on_its_case(self):
        """A block that names the case graph as the witness of its tag declaration: the case's own
        line, and one line of class `witness`, which fails when the tool agrees there."""
        res = self.case({"definition": [1.0], "x": [2.0]},
                        {"definition": {}, "x": {"differs_when": ["zero_weights"], "witness": ["c"]}})
        self.assertEqual(res, ["reproduced", "reproduced"])
        res = self.case({"definition": [1.0], "x": [1.0]},
                        {"definition": {}, "x": {"differs_when": ["zero_weights"], "witness": ["c"]}})
        self.assertEqual(len(res), 2)
        self.assertTrue(res[1].startswith("not reproduced"), res)


    NR = {"not_runnable": "y rejects it", "value": {"e": [2.0]}, "versions": {"x": "x 1", "y": "y 1"}}
    UN = {"unstable": "it varies", "versions": {"x": "x 1"}}

    def plants(self, extra, values, versions, *said):
        res = self.case(values, {"definition": {}, "x": {}, "y": {}, "z": {}}, versions, **extra)[0]
        for s in said:
            self.assertIn(s, res)
        self.assertEqual(triage.passed({"result": res}), not res.startswith("not reproduced"))
        return res

    def test_not_runnable_holds_for_its_value_and_versions_only(self):
        ran = {"x": "x 1", "y": "y 1"}
        values = {"x": [2.0]}
        self.assertTrue(self.plants(dict(self.NR, versions={"x": "x 1"}), values, {"x": "x 1"}).startswith("not runnable:"))
        self.plants(dict(self.NR, versions={"x": "x 1"}), {"x": [2.5]}, {"x": "x 1"}, "not reproduced", "no longer gives")
        self.plants(dict(self.NR, versions={"x": "x 1"}), values, {"x": "x 2"}, "not reproduced", "measure it again")
        self.plants(dict(self.NR), values, {"x": "x 1"}, "not reproduced", "y 'absent'")
        self.plants(dict(self.NR), {"x": [2.0], "y": [2.0]}, ran, "not reproduced")

    def test_an_undetermined_component_is_not_compared_and_the_others_are(self):
        value = [[0.0, 2.0], [-1.0, None]]
        good = [(0.0, 2.0), (-1.0, 63.9)]
        for got, same in ((good, True), ([(0.0, 2.0), (-1.0, 66.8)], True), ([(0.0, 2.5), (-1.0, 63.9)], False),
                          ([(0.0, 2.0), (-0.5, 63.9)], False), (good[:1], False), (good + [(1.0,)], False),
                          ([(0.0, 2.0), (-1.0,)], False), ([(0.0, 2.0), (-1.0, 63.9, 1.0)], False)):
            a, b = triage.determined(got, value)
            self.assertEqual(triage.compare(a, b, "values", 1e-9, 1e-9, False, False, ("x", "the case"))[0], same, got)

    def test_a_null_needs_its_reason_and_a_number_beside_it(self):
        for v, why in (([[1.0, None]], ""), ([[1.0, 2.0]], "x"), ([[None, None]], "x"), ([None], "x")):
            with self.assertRaises(ValueError):
                self.case({"x": [1.0]}, {"x": {}}, None, **dict(self.NR, value={"e": v}, undetermined=why))

    def test_unstable_holds_while_no_other_pair_disagrees(self):
        good = {"definition": [1.0], "x": [1.0], "y": [1.0], "z": [1.0]}
        self.assertTrue(self.plants(self.UN, good, {"x": "x 1"}).startswith("unstable:"))
        self.plants(self.UN, good, {"x": "x 2"}, "not reproduced", "measure it again")
        self.plants(self.UN, dict(good, y=[5.0]), {"x": "x 1"}, "not reproduced", "does not explain")

    def test_an_excuse_without_its_measurement_is_refused(self):
        for bad in ({"unstable": "x"}, {"not_runnable": "x", "versions": {"x": "1"}}):
            with self.assertRaises(ValueError):
                self.case({"x": [1.0]}, {"x": {}}, None, **bad)


class Silence(unittest.TestCase):
    """The plant: a tool that wrote nothing on a graph, disagreeing with nobody."""

    def judge(self, values, ran, stops="", silent="", n=2, too_large=()):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for g in ("g", "h"):
                (root / "graphs" / g).mkdir(parents=True)
                (root / "graphs" / g / "meta.json").write_text(json.dumps(
                    {"n": n, "directed": False, "weighted": False, "tags": ["loops"]}))
                (root / "graphs" / g / "edges.csv").write_text("from,to\n0,0\n")
            for o, gs in values.items():
                for g in gs:
                    (root / "values" / o / g).mkdir(parents=True)
                    (root / "values" / o / g / "e.csv").write_text("value\n1.0\n")
                (root / "values" / o).mkdir(parents=True, exist_ok=True)
                (root / "values" / o / "VERSION").write_text("1\n")
            k = root / "known"
            k.mkdir()
            (k / "stops.tsv").write_text("\t".join(triage.STOP_COLS) + "\n" + stops)
            (k / "silent.tsv").write_text("\t".join(triage.SILENT_COLS) + "\n" + silent)
            man = {"e": {"oracles": {o: {"call": "-"} for o in values}}}
            res = triage.triage(root, man, {}, triage.load_silences(k), ran, too_large, {"e": "a"})
        return ({(r["tool"], r["graph"]): (r["how"], r["status"]) for r in res["silent_rows"]},
                [r["status"] for r in res["stops"]], triage.summary(res))

    RAN = {"a_networkx_oracle.py": {}, "r_a.R": {}, "a_definition_oracle.py": {}}
    V = {"definition": ["g", "h"], "networkx": ["g"]}

    def test_a_planted_silence_is_a_row_and_unknown(self):
        rows, _st, text = self.judge(self.V, self.RAN)
        self.assertEqual(rows, {("networkx", "h"): ("silent", "unknown")})
        self.assertIn("SILENT e | networkx x1", text)

    def test_a_listed_silence_is_known_on_its_graphs_only(self):
        for line, want in (("networkx\te\tloops\t0\tself-loops\n", "known"),
                           ("networkx\te\tloops\t50\tself-loops\n", "unknown"),
                           ("networkx\te\tnull_graph\t0\tno nodes\n", "unknown"),
                           ("networkx\te\tnever\t0\tnever answers\n", "known"),
                           ("sna\te\t\t0\tanother tool\n", "unknown")):
            self.assertEqual(self.judge(self.V, self.RAN, silent=line)[0][("networkx", "h")], ("silent", want), line)

    def test_a_tool_that_answers_nothing_in_the_whole_run(self):
        v = {"definition": ["g", "h"], "sna": []}
        self.assertEqual(self.judge(v, self.RAN)[0], {("sna", "g"): ("never", "unknown"), ("sna", "h"): ("never", "unknown")})
        line = "sna\te\tnever\t0\topen: no value yet\n"
        self.assertEqual({s for _h, s in self.judge(v, self.RAN, silent=line)[0].values()}, {"known"})

    def test_a_planted_stop_of_a_script_is_unknown_until_listed(self):
        ran = dict(self.RAN, **{"a_networkx_oracle.py": {"errors": [{"graph": "h", "tail": "x | ValueError: k 3"}]}})
        rows, stops, text = self.judge(self.V, ran)
        self.assertEqual((rows[("networkx", "h")], stops), (("stopped", "unknown"), ["unknown"]))
        self.assertIn("STOPPED a_networkx_oracle.py on h", text)
        line = "a_networkx_oracle.py\tValueError: k \\d\tloops\t0\tk above n\n"
        rows, stops, _t = self.judge(self.V, ran, stops=line)
        self.assertEqual((rows[("networkx", "h")], stops), (("stopped", "known"), ["known"]))
        self.assertEqual(self.judge(self.V, ran, stops=line.replace("k ", "j "))[1], ["unknown"])

    def test_a_time_limit_is_a_stop_of_its_own(self):
        ran = dict(self.RAN, **{"a_networkx_oracle.py": {"timeouts": ["h"]}})
        self.assertEqual(self.judge(self.V, ran, stops="*\t.*\t\t0\tanything\n")[1], ["unknown"])
        line = "a_networkx_oracle.py\ttime limit\t\t50\tslow\n"
        self.assertEqual(self.judge(self.V, ran, stops=line)[1], ["unknown"])
        self.assertEqual(self.judge(self.V, ran, stops=line, n=60)[1], ["known"])

    def test_a_value_left_out_for_its_size(self):
        self.assertEqual(self.judge(self.V, self.RAN, too_large=["networkx/h/e.csv"])[0],
                         {("networkx", "h"): ("too large", "known")})

    def test_a_tool_the_fuzz_does_not_run_is_not_silent(self):
        self.assertEqual(self.judge(self.V, {"b_networkx_oracle.py": {}})[0], {})


class Pins(unittest.TestCase):
    def test_the_committed_excuses_are_pinned(self):
        self.assertEqual(triage.pin_problems(), [])

    def test_a_planted_new_excuse_is_seen(self):
        self.assertIn("may only fall", triage.check_pins({"a": 3}, {"a": 2})[0])
        self.assertIn("lower the pin", triage.check_pins({"a": 1}, {"a": 2})[0])
        self.assertEqual(len(triage.check_pins({"a": 1}, {"b": 1})), 2)


class ListingCutShort(unittest.TestCase):
    """A group's FILES.sha256 cut short in transfer (seed 20261215303 on the branch fuzz-triage-6,
    run 49539760040: a last line without its two-space separator) made run.py receive raise
    ValueError and fail the pack job, where an incomplete download is meant to be fetched again."""

    def test_truncated_listing_is_incomplete_not_an_error(self):
        import hashlib
        import importlib
        run = importlib.import_module("run")
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            (d / "a.csv").write_text("value\n1\n")
            h = hashlib.sha256((d / "a.csv").read_bytes()).hexdigest()
            (d / run.LISTING).write_text(f"{h}  a.csv\n")
            self.assertTrue(run.listing_ok(d))
            (d / run.LISTING).write_text(f"{h}  a.csv\n{h[:20]}")
            self.assertFalse(run.listing_ok(d))


class LeadingEigenFreedom(unittest.TestCase):
    """Two sides may differ in a node of zero component of the leading eigenvector, and in nothing else
    (runner/leading_eigen.py). The graph is s007_gnp_sparse of fuzz seed 28492: by weight the path
    0-4-1-3-2, whose middle node 1 has component zero, and node 5 without ties."""
    EDGES = "from,to,weight\n2,3,2.0\n1,4,2.0\n1,3,1.0\n0,4,2.0\n1,3,1.0\n"

    def outcome(self, a, b, output="membership"):
        spec = {"params": {"fn": "leading_eigen", "weighted": True, "output": output}, "applies_to": "undirected",
                "uniqueness": "leading_eigen", "compare": "partition" if output == "membership" else "values",
                "tolerance": {"rel": 0, "abs": 0}, "oracles": {"definition": {}, "igraph": {}}}
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "graphs" / "g").mkdir(parents=True)
            (root / "graphs" / "g" / "meta.json").write_text(json.dumps(
                {"n": 6, "directed": False, "weighted": True, "tags": ["isolates", "disconnected"]}))
            (root / "graphs" / "g" / "edges.csv").write_text(self.EDGES)
            for tool, v in (("definition", a), ("igraph", b)):
                (root / "values" / tool / "g").mkdir(parents=True)
                (root / "values" / tool / "g" / "le.csv").write_text("value\n" + "".join(f"{x}\n" for x in v))
            res = triage.triage(root, {"le": spec}, {})
        return {k: v for k, v in res["pairs"].items()}, [r["detail"] for r in res["rows"]]

    def test_the_free_nodes_may_differ(self):
        self.assertEqual(self.outcome([0, 0, 1, 1, 0, 0], [0, 1, 1, 1, 0, 1]), ({"subspace": 1}, []))
        self.assertEqual(self.outcome([0, 0, 1, 1, 0, 0], [1, 1, 0, 0, 1, 1]), ({"agree": 1}, []))

    def test_a_planted_wrong_partition_is_a_difference_and_named(self):
        for bad in ([0, 0, 1, 0, 0, 0], [0, 2, 1, 1, 0, 0], [0, 0, 0, 0, 0, 0], [0, 0, 1, 1, 0, 2]):
            pairs, detail = self.outcome([0, 0, 1, 1, 0, 0], bad)
            self.assertEqual(pairs, {"differs": 1}, bad)
            self.assertIn("igraph", detail[0])
            self.assertNotIn("definition ", detail[0])


if __name__ == "__main__":
    unittest.main()
