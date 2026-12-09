"""The canonical form and its hash; bundles."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from catalogue import bundle  # noqa: E402
from catalogue.graph import Graph, canonical, fixture_sha256  # noqa: E402


class Canonical(unittest.TestCase):
    def g(self, **kw):
        base = dict(ids=["b", "a", "Võro"], edges=[(0, 1), (1, 2), (0, 1), (2, 2)], directed=True,
                    weights=[1, 2.5, 1, -0.1], weight_name="w", edge_columns={"layer": ["x", "y", "x", "y"]},
                    node_columns={"name": ["B", "A", None]})
        base.update(kw)
        return Graph(**base)

    def test_stable_and_exact(self):
        h, nodes, edges = canonical(self.g())
        self.assertEqual(nodes.decode(), "index\tid\tname\n0\tb\tB\n1\ta\tA\n2\tVõro\t\n")
        self.assertEqual(edges.decode().splitlines()[1:], ["b\ta\t1\tx", "a\tVõro\t2.5\ty", "b\ta\t1\tx", "Võro\tVõro\t-0.1\ty"])
        self.assertEqual(fixture_sha256(self.g()), fixture_sha256(self.g()))

    def test_every_part_moves_the_hash(self):
        ref = fixture_sha256(self.g())
        for kw in (dict(directed=False), dict(weights=[1, 2.5, 1, -0.2]), dict(edges=[(1, 0), (1, 2), (0, 1), (2, 2)]),
                   dict(ids=["b", "a", "Voro"]), dict(edge_columns={"layer": ["x", "y", "x", "x"]})):
            self.assertNotEqual(fixture_sha256(self.g(**kw)), ref, kw)

    def test_refuses_malformed(self):
        for kw in (dict(ids=["a", "a", "c"]), dict(ids=["a\tb", "a", "c"]), dict(edges=[(0, 5)]),
                   dict(weights=[1, 2, 3]), dict(weights=[1, float("nan"), 1, 1]),
                   dict(ids=["b", "a", "Võro"])):
            with self.assertRaises(ValueError, msg=kw):
                self.g(**kw).check()

    def test_two_mode_edges_cross_modes(self):
        g = self.g(types=[0, 1, 0], edges=[(0, 1)], weights=[1], edge_columns={})
        g.check()
        with self.assertRaises(ValueError):
            self.g(types=[0, 0, 1], edges=[(0, 1)], weights=[1], edge_columns={}).check()


class Bundle(unittest.TestCase):
    def test_deterministic_and_checked(self):
        files = [("a.txt", b"one"), ("b.xml", b"<x/>" * 1000)]
        b1, b2 = bundle.make(files), bundle.make(list(files))
        self.assertEqual(b1, b2)
        self.assertEqual(list(bundle.members(b1).items()), files)
        import hashlib
        pins = [{"name": n, "sha256": hashlib.sha256(d).hexdigest(), "bytes": len(d)} for n, d in files]
        self.assertEqual(bundle.unpack(pins, b1), dict(files))
        pins[1]["bytes"] += 1
        with self.assertRaises(ValueError):
            bundle.unpack(pins, b1)


if __name__ == "__main__":
    unittest.main()
