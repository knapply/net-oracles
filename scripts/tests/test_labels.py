"""scripts/labels.py: no size is given to names, and an entry of whole numbers that has one is classified."""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "fuzz"), str(ROOT / "harness"), str(ROOT)]
import labels  # noqa: E402
import sized_agreement  # noqa: E402
import triage  # noqa: E402

LISTED = {"names": ["nodes"], "beside": ["rows"], "numbers": ["count"]}
NONE = {"rel": 0, "abs": 0}


def entry(tolerance=None, **more) -> dict:
    return {"tolerance": tolerance or NONE, "oracles": {"definition": {}, "tool": {}}, **more}


def key(e, **within) -> dict:
    return {"entry": e, "tool": "tool", "group": "C1", "within": within}


class Labels(unittest.TestCase):
    MANIFEST = {"nodes": entry(), "rows": entry({"rel": 1e-12, "abs": 0}), "count": entry(), "new": entry(),
                "real": entry({"rel": 1e-9, "abs": 0}), "split": entry(compare="partition")}

    def found(self, manifest=(), keys=(), explained=(), looks=lambda e, _every: (e == "new", e == "new", False),
              fraction=lambda e: "") -> list[str]:
        return labels.problems({**self.MANIFEST, **dict(manifest)}, list(keys), list(explained), LISTED, looks, fraction)

    def test_the_repository(self):
        """Every entry, key and explained difference as committed."""
        self.assertEqual(labels.problems(triage.load_manifest(ROOT / "harness" / "manifest"),
                                         [r for rs in triage.load_known().values() for r in rs],
                                         sized_agreement.load_explained()), [])

    def test_planted_sizes(self):
        self.assertEqual(self.found(), [])
        self.assertEqual(self.found(keys=[key("nodes", labels=True), key("count", abs=2.0), key("split", shape=True)]), [])
        for say, more in (
                ("gives a size to names", {"keys": [key("nodes", peak=1.2)]}),
                ("gives a size to names", {"keys": [key("rows", derived="x")]}),
                ("gives a size to names", {"explained": [{"entry": "nodes", "within": {"abs": 1.0}}]}),
                ("gives a size to groups", {"keys": [key("split", abs=1.0)]}),
                ("a tolerance between names, the entry", {"manifest": {"nodes": entry({"rel": 1e-12, "abs": 0})}}),
                ("a tolerance between names, tool", {"manifest": {"nodes": {**entry(), "oracles": {
                    "definition": {}, "tool": {"tolerance": {"rel": 0, "abs": 1e-9}}}}}}),
                ("a bound between names, oracles.tool.expect.within", {"manifest": {"nodes": {**entry(), "oracles": {
                    "definition": {}, "tool": {"expect": [{"same_as": "x", "within": 1.0}]}}}}}),
                ("a bound between names, conditioned", {"manifest": {"nodes": entry(conditioned="path_sums")}}),
                ("reaches another name", {"manifest": {"rows": entry({"rel": 1e-6, "abs": 0})}}),
                ("are they names?", {"keys": [key("new", abs=1.0)]}),
                ("are they names?", {"manifest": {"new": entry({"rel": 1e-12, "abs": 0})}}),
                ("a number that is not whole", {"fraction": lambda e: "tool/g" * (e in ("nodes", "rows"))}),
                ("is no entry of the manifest", {"manifest": {}, "listed": 1})):
            if more.pop("listed", None):
                got = labels.problems({k: v for k, v in self.MANIFEST.items() if k != "count"}, [], [], LISTED, lambda e, _every: (False,) * 3, lambda e: "")
            else:
                got = self.found(**more)
            self.assertEqual(len(got), 1, (say, more, got))
            self.assertIn(say, got[0])

    def test_what_looks_like_names(self):
        """Read from outputs: node numbers, a count larger than the network, shares, and nodes beside a length."""
        with tempfile.TemporaryDirectory() as d:
            put = lambda e, *rows: (Path(d) / "definition" / "g" / f"{e}.csv").write_text("value\n" + "\n".join(rows) + "\n")  # noqa: E731
            (Path(d) / "definition" / "g").mkdir(parents=True)
            put("nodes", "3", "0", "5")
            put("pairs", "0 1", "0 5")
            put("many", "3", "0", "50")
            put("flags", "1", "0", "1")
            put("share", "0.5", "1", "2")
            put("beside", "0 0.25", "4 0.5", "2 1.5")
            put("group", "0.25", "3 4 1")
            for e, want in (("nodes", (True, True, False)), ("pairs", (True, True, False)), ("many", (True, False, False)),
                            ("flags", (True, False, False)), ("share", (False, False, False)), ("beside", (False, False, True)),
                            ("group", (False, False, True))):
                self.assertEqual(tuple(map(bool, labels.could_name(e, True, Path(d), lambda g: 6))), want, e)
                self.assertEqual(bool(labels.could_name(e, False, Path(d), lambda g: 6)[1]), want[1], e)

    def test_a_length_beside_names_is_found(self):
        """The nodes of a path and its length, in one column: the entry ord_bidir_dijkstra as it stood among the names."""
        with tempfile.TemporaryDirectory() as d:
            for tool, last in (("a", "7"), ("b", "7.5")):
                (Path(d) / tool / "g").mkdir(parents=True)
                (Path(d) / tool / "g" / "path.csv").write_text(f"value\n0\n3\nNA\ninf\n{last}\n")
            self.assertEqual(labels.fraction_in("path", Path(d)), "b/g")
            self.assertEqual(labels.fraction_in("other", Path(d)), "")

    def test_an_explained_difference_of_names_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "sized_explained.toml"
            p.write_text('[[explained]]\nentry = "ord_mcs_order"\ntools = ["a", "b"]\nfixtures = ["g"]\nclass = "convention"\n'
                         'why = "w"\nwithin = {abs = 3.0}\ndirection = "above"\n')
            with self.assertRaisesRegex(SystemExit, "names"):
                sized_agreement.load_explained(p)


if __name__ == "__main__":
    unittest.main()
