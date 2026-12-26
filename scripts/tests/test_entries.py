"""Every value of a tool belongs to a measure or has a reason (scripts/entries.py)."""
import copy
import sys
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "harness")]
import agreement  # noqa: E402
import entries  # noqa: E402

MANIFEST = {"a": {"params": {"fn": "degree"}, "oracles": {"definition": {}, "networkx": {}}},
            "b": {"params": {"fn": "strange"}, "oracles": {"definition": {}, "igraph/a": {}, "NA": {}}}}
MEASURES = {"degree", "density"}


def bad(placed, manifest=MANIFEST):
    links = agreement.measure_links(manifest, MEASURES, {(x["entry"], x["tool"]): x["measure"] for x in placed.get("map", [])},
                                    {(x["entry"], x["tool"]): x["why"] for x in placed.get("skip", [])})
    return entries.unplaced(manifest, links, MEASURES, placed)


class Placed(unittest.TestCase):
    B = {"entry": "b", "tool": "igraph"}

    def test_the_tree_places_every_value(self):
        self.assertEqual(entries.current()[1], [])
        placed = tomllib.loads((ROOT / "agreement" / "map.toml").read_text())
        self.assertTrue(placed["skip"])
        self.assertIsInstance(placed["missing"], list)      # empty while the list has every measure a value is evidence for

    def test_a_value_with_neither_link_nor_reason_is_named(self):
        self.assertEqual(len(bad({})), 1)
        self.assertIn("b/igraph: its value is computed and belongs to no measure", bad({})[0])
        new = dict(copy.deepcopy(MANIFEST), c={"params": {"fn": "newer"}, "oracles": {"sna": {}}})
        self.assertIn("c/sna", bad({"skip": [dict(self.B, why="a bound")]}, new)[0])

    def test_each_of_the_three_places_is_enough(self):
        for kind, key, said in (("map", "measure", "density"), ("skip", "why", "a bound"), ("missing", "wanted", "burstiness")):
            self.assertEqual(bad({kind: [{**self.B, key: said}]}), [])
            self.assertTrue(bad({kind: [{**self.B, key: " "}]}), kind)

    def test_a_line_that_is_wrong_is_named(self):
        self.assertIn("is no measure", bad({"map": [dict(self.B, measure="nothing")]})[0])
        self.assertIn("stands twice", bad({"map": [dict(self.B, measure="density")], "skip": [dict(self.B, why="x")]})[0])
        self.assertIn("is not run", bad({"map": [dict(self.B, measure="density"), {"entry": "b", "tool": "sna", "measure": "density"}]})[0])
        self.assertIn("has a measure, degree", " ".join(bad({"missing": [dict(self.B, wanted="x"), {"entry": "a", "tool": "networkx", "wanted": "x"}]})))


if __name__ == "__main__":
    unittest.main()
