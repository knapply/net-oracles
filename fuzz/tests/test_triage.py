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

    def test_malformed_within_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "k.toml").write_text(
                '[[key]]\nentry = "e"\ntool = "x"\nclass = "harness"\ngroup = "H0"\nwithin = {tol = 1}\n')
            with self.assertRaises(ValueError):
                triage.load_known(Path(tmp))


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


if __name__ == "__main__":
    unittest.main()
