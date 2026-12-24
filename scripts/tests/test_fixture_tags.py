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

    def test_periodic_and_complete_against_networkx(self):
        """On every digraph and graph of up to 4 nodes (and named ones): `periodic` where NetworkX
        calls a strongly connected digraph not aperiodic, `complete` where every pair is joined."""
        import itertools

        import networkx as nx
        seen = {"periodic": 0, "complete": 0}
        cases = [(n, True, E) for n in (1, 2, 3, 4) for r in range(n * (n - 1) + 1)
                 for E in itertools.combinations(list(itertools.permutations(range(n), 2)), r)]
        cases += [(n, False, E) for n in (2, 3, 4) for r in range(n * (n - 1) // 2 + 1)
                  for E in itertools.combinations(list(itertools.combinations(range(n), 2)), r)]
        cases += [(9, True, [(i, (i + 1) % 9) for i in range(9)] + [(0, 4)]),      # lengths 9 and 6
                  (3, True, [(0, 1), (1, 2), (2, 0), (0, 0)]),                     # a loop left out
                  (3, False, [(0, 1), (0, 1), (1, 2), (0, 2), (1, 1)])]
        for n, directed, E in cases:
            tags = common.structure_tags(n, list(E), directed, None, None)
            G = nx.DiGraph() if directed else nx.Graph()
            G.add_nodes_from(range(n))
            G.add_edges_from(e for e in E if e[0] != e[1])
            periodic = directed and n > 1 and nx.is_strongly_connected(G) and not nx.is_aperiodic(G)
            complete = n >= 3 and G.number_of_edges() == n * (n - 1) // (1 if directed else 2)
            self.assertEqual(("periodic" in tags, "complete" in tags), (periodic, complete), (n, directed, E))
            seen = {"periodic": seen["periodic"] + periodic, "complete": seen["complete"] + complete}
        self.assertTrue(all(seen.values()), seen)


if __name__ == "__main__":
    unittest.main()
