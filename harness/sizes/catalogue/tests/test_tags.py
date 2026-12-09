"""catalogue.tags keeps a verbatim copy of the harness's structure_tags (the package imports
nothing of the harness): the copy must give the same tags on every committed small fixture and
on random graphs. The coverage tags are checked on graphs built to have, or lack, each one."""
import csv
import json
import random
import sys
import unittest
from pathlib import Path

HARNESS = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(HARNESS / "sizes"))

from catalogue import tags as T  # noqa: E402
from catalogue.graph import Graph  # noqa: E402


def harness_structure_tags():
    sys.path.insert(0, str(HARNESS))
    try:
        import common
    finally:
        sys.path.remove(str(HARNESS))
    return common.structure_tags


def fixture(d: Path):
    meta = json.loads((d / "meta.json").read_text())
    with open(d / "edges.csv", newline="") as f:
        rows = list(csv.reader(f))
    head, rows = rows[0], rows[1:]
    edges = [(int(r[0]), int(r[1])) for r in rows]
    w = [float(r[2]) for r in rows] if meta.get("weighted") and len(head) > 2 else None
    types = meta.get("type")
    return meta["n"], edges, meta["directed"], w, types


class StructureCopy(unittest.TestCase):
    def test_committed_fixtures(self):
        ref = harness_structure_tags()
        dirs = sorted(p for p in (HARNESS / "fixtures").iterdir() if (p / "meta.json").exists())
        self.assertTrue(dirs)
        for d in dirs:
            try:
                args = fixture(d)
            except (ValueError, IndexError, KeyError):
                continue
            self.assertEqual(T.structure_tags(*args), ref(*args), d.name)

    def test_random_graphs(self):
        ref = harness_structure_tags()
        rnd = random.Random(7)
        for _ in range(300):
            n = rnd.randint(0, 12)
            m = rnd.randint(0, 30) if n else 0
            edges = [(rnd.randrange(n), rnd.randrange(n)) for _ in range(m)]
            directed = rnd.random() < 0.5
            w = [rnd.choice([1, 2, 0, -1, 0.5]) for _ in edges] if rnd.random() < 0.5 else None
            self.assertEqual(T.structure_tags(n, edges, directed, w, None), ref(n, edges, directed, w, None))


def g(n, edges, directed=False, weights=None, **kw):
    return Graph([str(i) for i in range(n)], edges, directed, weights, "w" if weights else None, **kw)


class Coverage(unittest.TestCase):
    def test_every_coverage_tag_known(self):
        self.assertTrue(set(T.COVERAGE) <= T.TAG_NAMES)

    def test_examples(self):
        path = g(60, [(i, i + 1) for i in range(59)])
        self.assertTrue({"tree", "planar", "high_diameter", "undirected", "pendant_path"} <= T.coverage_tags(path))
        k5 = g(5, [(i, j) for i in range(5) for j in range(i + 1, 5)])
        c = T.coverage_tags(k5)
        self.assertIn("complete", c)
        self.assertIn("dense", c)
        self.assertNotIn("planar", c)
        dag = g(3, [(0, 1), (1, 2), (0, 2)], directed=True)
        self.assertTrue({"dag", "reciprocity_zero", "directed"} <= T.coverage_tags(dag))
        mutual = g(2, [(0, 1), (1, 0)], directed=True)
        self.assertIn("reciprocity_one", T.coverage_tags(mutual))
        signed = g(3, [(0, 1), (1, 2)], weights=[1, -1])
        self.assertIn("signed", T.coverage_tags(signed))
        self.assertTrue({"pairs", "forest"} <= T.coverage_tags(g(4, [(0, 1), (2, 3)])))


if __name__ == "__main__":
    unittest.main()
