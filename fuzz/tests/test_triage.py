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
                  "oracles": {"definition": {"call": "-"}, "x": {"call": "-"}, "y": {"call": "-"}}}}


def run(values: dict, keys: list[dict], tags=("weighted",)) -> dict:
    """{(a, b): status} of the triage of one graph `g` and entry `e`."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "graphs" / "g").mkdir(parents=True)
        (root / "graphs" / "g" / "meta.json").write_text(json.dumps(
            {"n": 2, "directed": False, "weighted": True, "tags": list(tags)}))
        for o, v in values.items():
            d = root / "values" / o / "g"
            d.mkdir(parents=True)
            (d / "e.csv").write_text("value\n" + "".join(f"{x!r}\n" for x in v))
        known = {}
        for k in keys:
            known.setdefault((k["entry"], k["tool"]), []).append(k)
        res = triage.triage(root, MANIFEST, known)
    return {(r["a"], r["b"]): r["status"] for r in res["rows"] if r["outcome"] == "differs"}


KEY = {"entry": "e", "tool": "x", "class": "harness", "group": "H0"}


class Within(unittest.TestCase):
    def test_small_difference_is_known(self):
        st = run({"x": [1.0, 2.0005], "y": [1.0, 2.0]}, [dict(KEY, within={"rel": 1e-3})])
        self.assertEqual(st, {("x", "y"): "known"})

    def test_planted_larger_difference_is_unknown(self):
        st = run({"x": [1.0, 2.5], "y": [1.0, 2.0]}, [dict(KEY, within={"rel": 1e-3})])
        self.assertEqual(st, {("x", "y"): "unknown"})

    def test_without_within_any_size_is_known(self):
        st = run({"x": [1.0, 2.5], "y": [1.0, 2.0]}, [KEY])
        self.assertEqual(st, {("x", "y"): "known"})

    def test_within_absolute(self):
        key = dict(KEY, within={"abs": 1e-6})
        self.assertEqual(run({"x": [0.0], "y": [5e-7]}, [key]), {("x", "y"): "known"})
        self.assertEqual(run({"x": [0.0], "y": [5e-6]}, [key]), {("x", "y"): "unknown"})

    def test_gives_names_the_wrong_output(self):
        """The plant: a key for a tool that returns 0 everywhere does not excuse another wrong vector."""
        key = dict(KEY, against=["y"], gives=[0])
        self.assertEqual(run({"x": [0.0, 0.0], "y": [1.0, 2.0]}, [key]), {("x", "y"): "known"})
        for wrong in ([0.0, 2.0], [1.0, 2.0005], [3.0, 3.0]):
            self.assertEqual(run({"x": wrong, "y": [1.0, 2.0]}, [key]), {("x", "y"): "unknown"}, wrong)
        self.assertEqual(run({"x": [1.0, 2.0], "y": [0.0, 0.0]}, [key]), {("x", "y"): "unknown"})

    def test_against_gives_nan_cannot_excuse_a_number(self):
        """The plant: a key that holds only where the definition has no value (O1) leaves a number
        that differs from the definition's number unknown, however small."""
        nan = float("nan")
        key = dict(KEY, against=["y"], against_gives=[nan])
        self.assertEqual(run({"x": [1.5e-8], "y": [nan]}, [key]), {("x", "y"): "known"})
        for own, other in (([1.5e-8], [0.0]), ([nan], [0.3]), ([0.5, 1.0], [0.5, nan])):
            self.assertEqual(run({"x": own, "y": other}, [key]), {("x", "y"): "unknown"}, (own, other))
        o1 = [r for rs in triage.load_known().values() for r in rs if r["group"] == "O1"]
        self.assertEqual(len(o1), 5)
        for r in o1:
            self.assertTrue(r["against_gives"] == [r["against_gives"][0]] and r["against_gives"][0] != r["against_gives"][0], r)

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
                                                  f'group = "O0"\nwhen = ["loops"]\ngives = {given}\n')
                with self.assertRaises(ValueError):
                    triage.load_known(Path(tmp))

    def test_malformed_within_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "k.toml").write_text(
                '[[key]]\nentry = "e"\ntool = "x"\nclass = "harness"\ngroup = "H0"\nwithin = {tol = 1}\n')
            with self.assertRaises(ValueError):
                triage.load_known(Path(tmp))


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
        self.assertIn("no when, against or within", str(c.exception))

    def test_scoped_keys_load(self):
        for more in ('when = ["loops"]\n', 'against = ["definition"]\n', 'within = {abs = 1e-9}\n'):
            self.assertEqual(len(self.load(more)), 1)

    def test_every_committed_key_loads(self):
        self.assertGreater(len(triage.load_known(ROOT / "fuzz" / "known")), 100)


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

    def case(self, values, blocks):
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
                {"entry": "e", "tool": "x", "class": "oracle_bug", "group": "O0"}))
            saved, triage.CASES = triage.CASES, root / "cases"
            try:
                key = {"entry": "e", "tool": "x", "class": "oracle_bug", "group": "O0", "when": ["zero_weights"]}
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
