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

    def test_nodes_and_cubes(self):
        for size, most in (("nodes", 2.0), ("cubes", 8.0)):     # n = 2
            key = dict(KEY, within={size: 1.0})
            self.assertEqual(run({"x": [most], "y": [0.0]}, [key]), {("x", "y"): "known"}, size)
            self.assertEqual(run({"x": [most * 1.1], "y": [0.0]}, [key]), {("x", "y"): "unknown"}, size)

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

    def test_missing_or_vacuous_within_refused(self):
        for w in ("", "within = {tol = 1}", "within = {}", "within = {rel = 1.0}", "within = {abs = inf}",
                  "within = {nonfinite = true}", "within = {shape = false}", "within = {abs = 1.0}\nalone = [\"y\"]\nagainst = [\"z\"]"):
            with tempfile.TemporaryDirectory() as tmp, self.subTest(w):
                (Path(tmp) / "k.toml").write_text(
                    f'[[key]]\nentry = "e"\ntool = "x"\nclass = "harness"\ngroup = "H0"\n{w}\n')
                with self.assertRaises(ValueError):
                    triage.load_known(Path(tmp))

    def test_the_committed_keys_are_bounded(self):
        self.assertGreater(len(triage.load_known()), 100)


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

    def test_a_stop_of_one_entry_covers_that_entry_only(self):
        line = "a_networkx_oracle.py\tValueError: k \\d\tloops\t0\tk above n\n"
        for entry, want in (("e", ("stopped", "known")), ("another", ("silent", "unknown"))):
            ran = dict(self.RAN, **{"a_networkx_oracle.py": {
                "errors": [{"graph": "h", "entry": entry, "tail": "ValueError: k 3"}]}})
            rows, stops, _t = self.judge(self.V, ran, stops=line)
            self.assertEqual((rows[("networkx", "h")], stops), (want, ["known"]), entry)
        self.assertIn("STOPPED a_networkx_oracle.py on h at another", self.judge(self.V, ran)[2])

    def test_a_reason_the_script_gives_is_known_by_its_line(self):
        """The plant: the tool's cell declined with a reason. One line per script and reason lists it; a line
        for an error does not, nor one for another number, another tool's reason or a reason of another script."""
        said = {"graph": "h", "entry": "e", "oracle": "networkx", "tail": "declined: more than 5 nodes"}
        ran = dict(self.RAN, **{"a_networkx_oracle.py": {"declined": [said]}})
        rows, stops, text = self.judge(self.V, ran, n=6)
        self.assertEqual((rows[("networkx", "h")], stops), (("declined", "unknown"), []))
        self.assertIn("SILENT e | networkx x1 (declined; e.g. h) [declined: more than 5 nodes]", text)
        for line, want in (("a_networkx_oracle.py\t^declined: more than 5 nodes$\t\t6\tMAX\n", "known"),
                           ("a_networkx_oracle.py\t^declined: more than 5 nodes$\t\t7\tMAX\n", "unknown"),
                           ("a_networkx_oracle.py\t^declined: more than 7 nodes$\t\t6\tMAX\n", "unknown"),
                           ("a_networkx_oracle.py\tmore than 5 nodes\t\t0\tnames no reason\n", "unknown"),
                           ("b_networkx_oracle.py\t^declined: more than 5 nodes$\t\t6\tMAX\n", "unknown")):
            self.assertEqual(self.judge(self.V, ran, stops=line, n=6)[0][("networkx", "h")], ("declined", want), line)
        other = dict(self.RAN, **{"a_networkx_oracle.py": {"declined": [dict(said, oracle="sna")]}})
        self.assertEqual(self.judge(self.V, other, n=6)[0][("networkx", "h")], ("silent", "unknown"))

    def test_an_entry_belongs_to_the_script_of_its_area(self):
        """An area script and the tool's general one both run: the entry is answered by either."""
        ran = {"a_networkx_oracle.py": {}, "networkx_oracle.py": {}}
        self.assertEqual(triage.scripts_of("networkx", "a", ran, set()), ["a_networkx_oracle.py", "networkx_oracle.py"])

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


if __name__ == "__main__":
    unittest.main()
