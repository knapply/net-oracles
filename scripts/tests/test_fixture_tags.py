"""The tags of every small fixture follow from its edges. `applies_to`, `differs_when` and
`undefined_when` select rows by the tags in a fixture's meta.json, so a tag that is wrong there
moves rows between value-checked and excused without touching the manifest: each meta.json is
held to the tags its edges.csv implies (common.structure_tags), and to its own counts."""
import csv
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "harness"))
import common  # noqa: E402

DECLARED = {"edge_case", "directed", "undirected"}      # tags a structure does not imply


def problems(d: Path) -> list[str]:
    """What the meta.json of fixture directory `d` says that its edges.csv does not bear out."""
    meta = json.loads((d / "meta.json").read_text())
    with open(d / "edges.csv", newline="") as fh:
        rows = list(csv.DictReader(fh))
    edges = [(int(r["from"]), int(r["to"])) for r in rows]
    out = []
    weighted = bool(rows) and "weight" in rows[0] or bool(meta.get("weighted")) and not rows
    if weighted != bool(meta.get("weighted")):
        out.append(f"weighted is {meta.get('weighted')}, the edge file says {weighted}")
    if any(not 0 <= v < meta["n"] for e in edges for v in e):
        out.append(f"an edge names a node outside 0..{meta['n'] - 1}")
        return out
    weights = [float(r["weight"]) for r in rows] if meta.get("weighted") and weighted else None
    got = common.structure_tags(meta["n"], edges, bool(meta["directed"]), weights, meta.get("type"))
    want = set(meta.get("tags", [])) - DECLARED
    if got != want:
        out.append(f"tags: meta.json has {sorted(want - got)} that the edges do not imply and lacks "
                   f"{sorted(got - want)}")
    return out


class FixtureTags(unittest.TestCase):
    def test_every_small_fixture_has_the_tags_of_its_edges(self):
        dirs = sorted(p.parent for p in (ROOT / "harness" / "fixtures").glob("*/meta.json"))
        self.assertGreaterEqual(len(dirs), 28)
        self.assertEqual({d.name: p for d in dirs if (p := problems(d))}, {})

    def test_a_wrong_tag_is_reported(self):
        """The plant: karate tagged `loops`, which its edges do not imply, and a weighted fixture
        whose meta.json says it has no weights."""
        import shutil
        import tempfile
        src = ROOT / "harness" / "fixtures"
        with tempfile.TemporaryDirectory() as t:
            a = Path(t) / "karate"
            shutil.copytree(src / "karate", a)
            self.assertEqual(problems(a), [])
            meta = json.loads((a / "meta.json").read_text())
            meta["tags"] = sorted(set(meta["tags"]) | {"loops"})
            (a / "meta.json").write_text(json.dumps(meta))
            self.assertIn("['loops'] that the edges do not imply", " ".join(problems(a)))
            b = Path(t) / "weighted_und"
            shutil.copytree(src / "weighted_und", b)
            self.assertEqual(problems(b), [])
            meta = json.loads((b / "meta.json").read_text())
            meta["weighted"] = False
            (b / "meta.json").write_text(json.dumps(meta))
            self.assertTrue(problems(b))


if __name__ == "__main__":
    unittest.main()
