"""Pairs that pass without a judgement of both values (fuzz/triage.py, Open pairs): each is counted, and one that
fuzz/known/open_pairs.tsv does not name fails the night. The values are those of fuzz/known/teeth.json, graphs of
runs, with a wrong value planted on one side."""
import contextlib
import io
import json
import math
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve()
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT / "scripts"), str(HERE.parents[1]), str(ROOT)]
import key_teeth as kt  # noqa: E402
import triage  # noqa: E402
from runner import in_words, proven  # noqa: E402

LISTED = triage.load_open()
GARBAGE = lambda v: [abs(x) * 1.5 + 7 if x == x else 7.0 for x in v]  # noqa: E731


class Night(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = kt.manifest_of()
        cls.teeth = json.loads(kt.TEETH.read_text())

    def night(self, entry, g, wrong=None, listed=LISTED, without=(), manifest=None):
        """The triage of a run of that graph and entry alone, `wrong` ({side: values}) planted."""
        manifest = {entry: (manifest or self.manifest)[entry]}
        sides = {o: kt.decode(v) for o, v in self.teeth["values"][g][entry].items() if o not in without} | (wrong or {})
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            d = root / "graphs" / g
            d.mkdir(parents=True)
            (d / "meta.json").write_text(json.dumps(self.teeth["graphs"][g]["meta"]))
            (d / "edges.csv").write_text("\n".join(self.teeth["graphs"][g]["edges"]) + "\n")
            for o, v in sides.items():
                o, _, e = o.partition("/")
                (root / "values" / o / g).mkdir(parents=True, exist_ok=True)
                (root / "values" / o / g / f"{e or entry}.csv").write_text("value\n" + "".join(f"{x!r}\n" for x in v))
            return triage.triage(root, manifest, {}, may_open=listed)

    def said(self, res):
        return {(x["side"], x["against"], x["kind"]): x["new"] for x in res["open"]}

    def test_plant_a_wrong_definition_where_a_reading_judges(self):
        """constraint_weighted on 15dd86211a99: 0 or 1.2 of the definition stayed untested, for want of the readings. With
        them each tool is judged, and the definition by its formula worked out a second time."""
        right = kt.decode(self.teeth["values"]["15dd86211a99"]["constraint_weighted"]["definition"])
        self.assertEqual(self.night("constraint_weighted", "15dd86211a99")["pairs"], {"agree": 6})
        readings = [o for o in self.teeth["values"]["15dd86211a99"]["constraint_weighted"] if "/" in o]
        self.assertEqual(len(readings), 2)
        for f in (0.0, 1.2, 0.99):
            wrong = {"definition": [f * x for x in right]}
            res = self.night("constraint_weighted", "15dd86211a99", wrong)
            self.assertEqual(res["pairs"], {"agree": 3, "differs": 3}, f)
            self.assertTrue(triage.failing(res, {"unknown"}))
            with mock.patch.dict(proven.AGAIN, clear=True):
                self.assertEqual(self.night("constraint_weighted", "15dd86211a99", wrong)["pairs"], {"agree": 3, "other_unjudged": 3})
            res = self.night("constraint_weighted", "15dd86211a99", wrong, without=readings)      # as it was
            self.assertEqual(res["pairs"], {"agree": 3, "untested": 3}, f)
            self.assertFalse(triage.failing(res, {"changed", "cases", "unknown"}))
            self.assertTrue(triage.failing(res, {"open"}))
            self.assertIn("NEWOPEN constraint_weighted | ", triage.summary(res))

    def test_plant_a_value_that_nothing_judges(self):
        """bb_disparity_kept on d37a7740493d: the definition's values reversed fail by the rule worked out a second time.
        Without the rule they pass beside backbone's own reading, where the list names the pair; one that it does not is red."""
        right = kt.decode(self.teeth["values"]["d37a7740493d"]["bb_disparity_kept"]["definition"])
        wrong = {"definition": [1 - x for x in right]}
        res = self.night("bb_disparity_kept", "d37a7740493d", wrong)
        self.assertEqual(self.said(res), {})
        self.assertTrue(triage.failing(res, {"unknown"}))
        line = dict(entry="bb_disparity_kept", side="definition", against="backbone", kind="unjudged", min_n="0", reason="-")
        with mock.patch.dict(proven.AGAIN, clear=True):
            res = self.night("bb_disparity_kept", "d37a7740493d", wrong, [line])
            self.assertEqual(self.said(res), {("definition", "backbone", "unjudged"): 0})
            self.assertFalse(triage.failing(res, {"open"}))
            self.assertIn("  bb_disparity_kept: unjudged 1", triage.summary(res))
            res = self.night("bb_disparity_kept", "d37a7740493d", wrong, [])
            self.assertTrue(triage.failing(res, {"open"}))
            self.assertFalse(triage.failing(res, {"changed", "cases", "unknown"}))

    def test_plant_words_alone_are_listed_or_red(self):
        spec = json.loads(json.dumps(self.manifest["bb_disparity_kept"]))
        spec["oracles"] = {"backbone": {"differs_when": ["undirected"]}, "definition": {"differs_when": ["undirected"]}}
        g, right = "d37a7740493d", kt.decode(self.teeth["values"]["d37a7740493d"]["bb_disparity_kept"]["backbone"])
        res = self.night("bb_disparity_kept", g, {"backbone": GARBAGE(right)}, manifest={"bb_disparity_kept": spec})
        self.assertEqual(self.said(res), {("backbone", "definition", "words"): 1, ("definition", "backbone", "words"): 1})
        self.assertTrue(triage.failing(res, {"open"}))
        line = dict(entry="bb_disparity_kept", side="backbone", against="*", kind="words", min_n="0", reason="-")
        other = dict(line, side="definition")
        for lines, red in (([line, other], False), ([dict(line, min_n="5"), other], True), ([dict(line, kind="unjudged"), other], True),
                           ([dict(line, against="definition", min_n="4"), other], False), ([other], True),
                           ([dict(line, min_n="0-4"), other], False), ([dict(line, min_n="0-3"), other], True)):
            res = self.night("bb_disparity_kept", g, {"backbone": GARBAGE(right)}, lines, manifest={"bb_disparity_kept": spec})
            self.assertEqual(triage.failing(res, {"open"}), red, lines)

    def test_plant_garbage_on_the_sides_that_were_declared_in_words(self):
        seen = set()
        for entry, side in (("bb_disparity", "networkit"), ("clustering_barrat", "igraph"), ("clustering_barrat", "pyigraph"),
                            ("cx_cbc", "centiserve"), ("betweenness_weighted_strength", "tnet"), ("dm_periphery_weighted", "networkx")):
            block = self.manifest[entry]["oracles"][side]
            for g, st in self.teeth["values"].items():
                if side not in st.get(entry, {}) or not triage.documented(block, g, triage.tags_of(self.teeth["graphs"][g]["meta"])):
                    continue
                v = kt.decode(st[entry][side])
                res = self.night(entry, g, {side: GARBAGE(v)})
                self.assertFalse([x for x in res["rows"] if side in (x["a"], x["b"]) and x["outcome"] == "documented"],
                                 (entry, side, g))
                self.assertTrue(triage.failing(res, {"unknown"}), (entry, side, g))
                seen.add((entry, side))
        self.assertGreaterEqual(len(seen), 4)


class WorkedOutAgain(unittest.TestCase):
    """judge_cell with sides that nothing else judges, on an entry whose value the runner works out a second time: a path of
    three nodes, 1 at the middle one."""

    def outcome(self, st, sides, outcomes, entry="betweenness_normalized"):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "edges.csv").write_text("from,to,weight\n0,1,1.0\n1,2,1.0\n")
            meta = {"n": 3, "directed": False, "weighted": False}
            prove = triage.prover(Path(tmp), meta, None, {}, st, "values")
            spec = {"tolerance": {"rel": 1e-9, "abs": 1e-9}, "oracles": sides}
            got = triage.judge_cell(spec, st, {k: (v, "") for k, v in outcomes.items()}, "g", {"undirected"}, None, None, prove, entry)
            return {k: v[0] for k, v in got.items()}

    def test_plant_a_wrong_value_on_a_side_that_only_a_declared_difference_meets(self):
        right, own = [0.0, 1.0, 0.0], {"differs_when": ["undirected"], "expect": [{"values": {"is": [0], "at": [0, 1, 2]}}]}
        for side in ("definition", "igraph"):
            sides, pair = {side: {}, "sna": own}, {(side, "sna"): "documented"}
            for v, due in ((right, "documented"), ([0.0, 1.1, 0.0], "differs"), ([math.nan] * 3, "differs"), ([0.0, 1.0], "differs")):
                self.assertEqual(self.outcome({side: v, "sna": [0.0] * 3}, sides, pair), {(side, "sna"): due}, (side, v))
            # without the rule each of them stays open
            for v in (right, [0.0, 1.1, 0.0]):
                self.assertEqual(self.outcome({side: v, "sna": [0.0] * 3}, sides, pair, "an entry without one"), {(side, "sna"): "other_unjudged"})

    def test_a_tool_is_held_with_the_room_of_its_own_tolerance(self):
        own = {"differs_when": ["undirected"], "expect": [{"values": {"is": [0], "at": [0, 1, 2]}}]}
        for tol, due in (({}, "differs"), ({"tolerance": {"rel": 0, "abs": 0.005}}, "documented")):
            self.assertEqual(self.outcome({"igraph": [0.0, 0.998, 0.0], "sna": [0.0] * 3}, {"igraph": tol, "sna": own},
                                          {("igraph", "sna"): "documented"}), {("igraph", "sna"): due})

    def test_a_right_side_does_not_hide_the_other_that_nothing_judges(self):
        """igraph right, python-igraph wrong, both beside the constant of sna alone: only the first pair is judged. A
        side that declares a difference of its own in words is not wrong for differing."""
        own = {"differs_when": ["undirected"], "expect": [{"values": {"is": [0], "at": [0, 1, 2]}}]}
        st = {"igraph": [0.0, 1.0, 0.0], "networkit": [0.0, 1.2, 0.0], "sna": [0.0] * 3}
        got = self.outcome(st, {"igraph": {}, "networkit": {}, "sna": own},
                           {("igraph", "sna"): "documented", ("networkit", "sna"): "documented"})
        self.assertEqual(got, {("igraph", "sna"): "documented", ("networkit", "sna"): "differs"})
        got = self.outcome(st, {"igraph": {}, "networkit": {"differs_when": ["undirected"]}, "sna": own},
                           {("igraph", "networkit"): "documented"})
        self.assertEqual(got, {("igraph", "networkit"): "documented"})

    def test_a_tool_astray_of_the_definition_is_wrong_beside_the_others_too(self):
        """An entry with no second working out: the definition stands, and a tool that differs from it undeclared does not
        become an open question beside a third side. One that agrees with it, or declares its difference, is left as it was."""
        own, entry = {"differs_when": ["undirected"], "expect": [{"values": {"is": [0], "at": [0, 1, 2]}}]}, "an entry without one"
        pair, st = {("igraph", "sna"): "documented"}, {"definition": [0.0, 1.0, 0.0], "igraph": [0.0, 1.2, 0.0], "sna": [0.0] * 3}
        for beside, due in (("differs", "differs"), ("agree", "documented"), ("documented", "other_unjudged")):
            got = self.outcome(st, {"definition": {}, "igraph": {}, "sna": own}, {("definition", "igraph"): beside, **pair}, entry)
            self.assertEqual(got["igraph", "sna"], due, beside)
        # the definition itself is never the one astray
        got = self.outcome(st, {"definition": {}, "igraph": {}, "sna": own},
                           {("definition", "igraph"): "differs", ("definition", "sna"): "documented"}, entry)
        self.assertNotEqual(got["definition", "sna"], "differs")

    def test_a_side_with_the_definitions_value_is_judged_as_the_definition_is(self):
        """The reading that igraph declares is not at hand. Where it gives the definition's value nothing is open: a third side is
        documented, right or wrong beside both alike."""
        entry, st = "betweenness_normalized", {"definition": [0.0, 1.0, 0.0], "igraph": [0.0, 1.0, 0.0], "sna": [0.0] * 3}
        def got(beside, third):
            own = {"differs_when": ["undirected"], "expect": [{"values": {"is": [0], "at": [0, 1, 2]}}]}
            return self.outcome(st, {"definition": {}, "igraph": {}, "sna": own},
                                {("definition", "igraph"): beside, ("definition", "sna"): third, ("igraph", "sna"): "untested"}, entry)["igraph", "sna"]
        for third in ("documented", "differs", "agree"):
            self.assertEqual(got("agree", third), third)
        # planted: where igraph has another value than the definition, or nothing is said of the third side, it stays open
        self.assertEqual(got("documented", "documented"), "untested")
        self.assertEqual(got("untested", "documented"), "untested")
        self.assertEqual(got("agree", "untested"), "untested")

    def statuses(self, values):
        """{pair: status} on that path; boost has a key of 0.2 beside any side, sna declares the constant it gives."""
        spec = {"tolerance": {"rel": 1e-9, "abs": 1e-9},
                "oracles": {"definition": {"call": "-"}, "boost": {"call": "-"},
                            "sna": {"call": "-", "differs_when": ["undirected"], "expect": [{"values": {"is": [0], "at": [0, 1, 2]}}]}}}
        key = {"entry": "betweenness_normalized", "tool": "boost", "class": "oracle_bug", "group": "O0", "within": {"abs": 0.2}}
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp) / "graphs" / "g"
            d.mkdir(parents=True)
            (d / "meta.json").write_text(json.dumps({"n": 3, "directed": False, "weighted": False, "tags": ["undirected"]}))
            (d / "edges.csv").write_text("from,to,weight\n0,1,1.0\n1,2,1.0\n")
            for o, v in values.items():
                (Path(tmp) / "values" / o / "g").mkdir(parents=True)
                (Path(tmp) / "values" / o / "g" / "betweenness_normalized.csv").write_text("value\n" + "".join(f"{x!r}\n" for x in v))
            res = triage.triage(Path(tmp), {"betweenness_normalized": spec}, {("betweenness_normalized", "boost"): [key]})
        return {(r["a"], r["b"]): (r["status"], r["group"]) for r in res["rows"] if r["outcome"] == "differs"}

    def test_a_wrong_value_has_the_key_it_has_beside_the_definition(self):
        right, sna = [0.0, 1.0, 0.0], [0.0] * 3
        known, unknown = ("known", "O0"), ("unknown", "-")
        self.assertEqual(self.statuses({"definition": right, "boost": [0.0, 1.1, 0.0], "sna": sna}),
                         {("boost", "definition"): known, ("boost", "sna"): known})
        # planted: a fault beyond the key is unknown beside both, and so is one that no definition stands beside
        self.assertEqual(self.statuses({"definition": right, "boost": [0.0, 1.5, 0.0], "sna": sna}),
                         {("boost", "definition"): unknown, ("boost", "sna"): unknown})
        self.assertEqual(self.statuses({"boost": [0.0, 1.1, 0.0], "sna": sna}), {("boost", "sna"): unknown})


class JudgeNotAtHand(Night):
    """A pack without some of the tools: core_k2 has the definition, NetworkX, which declares another reading where edges are
    parallel, and graph-tool, which judges the definition."""
    SPEC = {"tolerance": {"rel": 0.0, "abs": 0.0}, "oracles": {
        "definition": {"call": "-"}, "graphtool": {"call": "-"}, "sna": {"call": "-", "undefined_when": ["loops"]},
        "networkx": {"call": "-", "differs_when": ["loops"], "expect": [{"same_as": "definition/e_as_networkx"}]}}}

    def pack(self, root, sides):
        d = root / "graphs" / "g"
        d.mkdir(parents=True)
        (d / "meta.json").write_text(json.dumps({"n": 2, "directed": False, "weighted": False, "tags": ["loops"]}))
        (d / "edges.csv").write_text("from,to\n0,1\n1,1\n")
        for o, v in sides.items():
            (root / "values" / o / "g").mkdir(parents=True)
            (root / "values" / o / "g" / "e.csv").write_text("value\n" + "".join(f"{x!r}\n" for x in v))
        (root / "values" / "definition" / "g" / "e_as_networkx.csv").write_text("value\n2.0\n4.0\n")

    def run_of(self, sides, *args):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.pack(root, sides)
            (root / "manifest").mkdir()
            (root / "manifest" / "m.yaml").write_text(json.dumps({"e": self.SPEC}))
            out = root / "out.json"
            with contextlib.redirect_stdout(io.StringIO()) as said, contextlib.redirect_stderr(io.StringIO()):
                code = triage.main([str(root), "--out", str(out), "--jobs", "1", "--fail-on", "open", *args])
            return code, said.getvalue(), json.loads(out.read_text())["open"]
    D, X = [1.0, 2.0], [2.0, 4.0]

    def test_plant_a_full_pack_without_one_tool(self):
        """All tools: the definition is judged. Without graph-tool the pack is red, and says which tool it lacks."""
        full = {"definition": self.D, "graphtool": self.D, "networkx": self.X, "sna": self.D}
        self.assertEqual(self.run_of(full)[::2], (0, []))
        code, said, _open = self.run_of({o: v for o, v in full.items() if o != "graphtool"})
        self.assertEqual(code, 1)
        self.assertIn("MISSING graphtool:", said)
        self.assertIn("NEWOPEN e | definition | networkx x1", said)

    def lost(self, *, rec=None, wrote=False, listed=True, big=(), others=(), sides=("definition", "networkx")) -> tuple[int, int, bool]:
        """(lost to a time limit, new, whether the night fails) of the pairs beside networkx, whose reading the script `rec` of the
        definition writes, or did not."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.pack(root, {o: {"definition": self.D, "networkx": self.X}[o] for o in sides})
            if not wrote:
                (root / "values" / "definition" / "g" / "e_as_networkx.csv").unlink()
            stop = {"script": "m_definition_oracle.py", "output": triage.re.compile(triage.TIME_LIMIT), "when": set(), "min_n": 0 if listed else 3,
                    "sometimes": False, "ties": 0, "of": set(), "slow": set(), "reason": "-"}
            res = triage.triage(root, {"e": self.SPEC}, {}, ([stop], {}), {"m_definition_oracle.py": rec or {}, **{s: {} for s in others}},
                                too_large=big, areas={"e_as_networkx": "m", "e": "other"})
            text = triage.summary(res)
            self.assertEqual("judge lost to a time limit" in text, any(x["ended"] for x in res["open"]))
            self.assertEqual("NEWOPEN" in text, any(x["new"] for x in res["open"]))
            return sum(x["ended"] for x in res["open"]), sum(x["new"] for x in res["open"]), triage.failing(res | {"missing": []}, {"open"})

    def test_plant_a_reading_that_was_lost_to_a_time_limit_and_one_that_was_not(self):
        late, one = {"timeouts": ["g"]}, {"errors": [{"graph": "g", "entry": "e_as_networkx", "tail": triage.TIME_LIMIT}]}
        for rec in (late, one, {"over_budget": ["g"]}):
            self.assertEqual(self.lost(rec=rec), (1, 0, False), rec)
        said = {"graph": "g", "entry": "e_as_networkx", "oracle": "definition", "tail": "declined: no unique value"}
        for why, how in (
                ("the script ran to its end", {}),
                ("it ended at its limit on another network", {"rec": {"timeouts": ["h"]}}),
                ("another entry of it did", {"rec": {"errors": [{"graph": "g", "entry": "e2", "tail": triage.TIME_LIMIT}]}}),
                ("it failed", {"rec": {"errors": [{"graph": "g", "entry": "-", "tail": "MemoryError: "}]}}),
                ("it said why it writes none, before its limit", {"rec": late | {"declined": [said]}}),
                ("no line expects the limit on so small a network", {"rec": late, "listed": False}),
                ("the value was left out for its size", {"rec": late, "big": ["definition/g/e_as_networkx.csv"]}),
                ("two scripts may write it, and one ran to its end", {"rec": late, "others": ["definition_oracle.py"]})):
            self.assertEqual(self.lost(**how), (0, 1, True), why)
        # the reading is there: the pair is judged by it, whatever ended later, and what is left open is the definition's value
        self.assertEqual(self.lost(rec=late, wrote=True), (0, 1, True))

    def test_a_tool_that_is_declared_missing_is_counted_apart(self):
        sides = {"definition": self.D, "networkx": self.X}
        code, said, (x,) = self.run_of(sides, "--without", "graphtool,sna")
        self.assertEqual((code, x["away"], x["new"], x["judges"]), (0, 1, 0, ["graphtool"]))
        self.assertNotIn("NEWOPEN", said)
        self.assertIn("judge not at hand", said)
        # sna alone is away and has no value on such a network: nobody would judge the pair, and it is new
        code, said, _open = self.run_of(sides | {"graphtool": [9.0, 9.0]}, "--without", "sna")
        self.assertIn("graphtool", said)
        code, said, _open = self.run_of(sides, "--without", "sna")
        self.assertIn("NEWOPEN e | definition | networkx x1", said)
        self.assertEqual(code, 1)

    def test_a_tool_that_is_declared_missing_and_is_there(self):
        full = {"definition": self.D, "graphtool": self.D, "networkx": self.X, "sna": self.D}
        code, said, _open = self.run_of(full, "--without", "sna")
        self.assertEqual(code, 1)
        self.assertIn("MISSING sna: --without names it, and the pack has its values", said)

    def test_plant_the_silence_of_a_tool_that_is_away(self):
        """graph-tool's script ran without the tool, so it has no value anywhere: unknown, unless it is said to be away."""
        def quiet(sides, without, version=False):
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                self.pack(root, sides)
                if version:
                    (root / "values" / "graphtool").mkdir()
                    (root / "values" / "graphtool" / "VERSION").write_text("graph-tool 1\n")
                res = triage.triage(root, {"e": self.SPEC}, {}, ([], {}), {"m_graphtool_oracle.py": {}}, areas={"e": "m"}, without=without)
                return [(s["tool"], s["how"], s["status"]) for s in res["silences"]]
        sides = {"definition": self.D, "networkx": self.X}
        self.assertEqual(quiet(sides, ()), [("graphtool", "never", "unknown")])
        self.assertEqual(quiet(sides, ("sna",)), [("graphtool", "never", "unknown")])
        self.assertEqual(quiet(sides, ("graphtool",)), [("graphtool", "not in the pack", "known")])
        # it wrote its version: named, and there, it excuses nothing
        self.assertEqual(quiet(sides, ("graphtool",), True), [("graphtool", "never", "unknown")])

    def test_the_tools_that_no_pack_holds_have_their_scripts_left_out(self):
        import run
        for o in triage.IN_NO_PACK:
            scripts = [p.name for p in (ROOT / "harness" / "oracles").iterdir() if o in p.name.lower().replace("r_s", "rs")]
            self.assertTrue(scripts and set(scripts) <= set(run.LEFT_OUT), (o, scripts))


class TheList(unittest.TestCase):
    def test_the_sides_in_words_are_the_blocks_without_a_form(self):
        """A block given its form leaves both lists; one without a form is on both, unless a rule of runner/in_words.py says on any
        network whether its words are so."""
        rows = [ln.split("\t") for ln in (ROOT / "harness/declared_unchecked.tsv").read_text().splitlines()
                if ln and not ln.startswith("#")][1:]
        unchecked = {(e, o) for e, o, scope in rows if "tags" in scope}
        words = {(r["entry"], r["side"]) for r in LISTED if r["kind"] == "words" and r["against"] == "*"}
        self.assertLessEqual(words - unchecked, set(in_words.OWN))
        self.assertLessEqual(unchecked - words, set(in_words.OWN))
        self.assertTrue(unchecked - words and unchecked - set(in_words.OWN))

    def test_every_line_names_sides_of_its_entry(self):
        manifest = kt.manifest_of()
        for r in LISTED:
            if r["entry"] != "*":
                self.assertLessEqual({r["side"], r["against"]} - {"*"}, set(manifest[r["entry"]]["oracles"]), r)

    def test_a_line_may_go_by_the_ties_beside_the_nodes(self):
        """`; or from N ties`: a small network of many ties is open, and one of as many nodes with few ties is not."""
        row = {"entry": "cx_bc_subset_nx_weighted", "a": "networkx", "b": "pyigraph", "open": [("untested", ["networkx"])], "detail": ""}
        rows = [dict(row, graph=g) for g in ("dense", "sparse", "large", "less")]
        nodes, ties = {"dense": 400, "sparse": 1300, "large": 1391, "less": 400}, {"dense": 79800, "sparse": 5000, "large": 5000, "less": 78999}
        got = triage.open_pairs(rows, LISTED, nodes, ties)
        self.assertEqual([(x["count"], x["new_graphs"]) for x in got], [(4, ["sparse", "less"])])
        self.assertEqual([x["new_graphs"] for x in triage.open_pairs(rows, LISTED, nodes)], [["dense", "sparse", "less"]])

    def test_a_line_twice_or_of_no_kind_is_refused(self):
        good = "e\tx\ty\twords\t0\tr\n"
        for bad in (good + good, good.replace("words", "word"), good.replace("0", "few"), good.replace("\tr\n", "\t\n")):
            with tempfile.TemporaryDirectory() as tmp:
                (Path(tmp) / "open_pairs.tsv").write_text("\t".join(triage.OPEN_COLS) + "\n" + bad)
                with self.assertRaises(ValueError):
                    triage.load_open(Path(tmp))


if __name__ == "__main__":
    unittest.main()
