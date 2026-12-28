"""scripts/examples.py: the functions behind the worked examples agree with NetworkX on random networks, where it is
installed, and the check notices a changed number."""
import itertools
import random
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import examples as ex  # noqa: E402

try:
    import networkx as nx
except ImportError:
    nx = None


def nets(directed=False):
    rng = random.Random(7)
    for _ in range(25):
        n = rng.randint(3, 6)
        pairs = itertools.permutations("abcdef"[:n], 2) if directed else itertools.combinations("abcdef"[:n], 2)
        text = " ".join(list("abcdef"[:n]) + [(">" if directed else "").join(p) for p in pairs if rng.random() < .5])
        g = ex.Net(text)
        if not g.edges: continue
        G = (nx.DiGraph if directed else nx.Graph)(g.edges); G.add_nodes_from(g.nodes)
        yield g, G


class Examples(unittest.TestCase):
    def test_a_changed_number_is_stale(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "examples.json"
            with mock.patch.object(ex, "OUT", out):
                out.write_text(ex.text(), encoding="utf-8")
                self.assertEqual(ex.main(["check"]), 0)
                out.write_text(ex.text().replace("a 0, b 2, c 2, d 0", "a 0, b 2, c 3, d 0"), encoding="utf-8")
                self.assertEqual(ex.main(["check"]), 1)

    @unittest.skipUnless(nx, "NetworkX is not installed")
    def test_undirected(self):
        for g, G in nets():
            self.near(g, lambda v: ex.between(g, v), nx.betweenness_centrality(G, normalized=False))
            self.near(g, lambda v: ex.core(g, v), nx.core_number(G))
            self.near(g, lambda v: ex.tri(g, v), nx.triangles(G))
            self.near(g, lambda v: ex.local(g, v) or 0, nx.clustering(G))
            self.near([v for v in g.nodes if g.out[v]], lambda v: ex.constraint(g, v), nx.constraint(G))
            self.assertEqual(ex.cliques(g), sorted("".join(sorted(c)) for c in nx.find_cliques(G)))
            self.assertEqual(sorted(g.parts()), sorted(sorted(c) for c in nx.connected_components(G)))
            half = [set(g.nodes[:2]), set(g.nodes[2:])]
            self.assertAlmostEqual(float(ex.modularity(g, half)), nx.community.modularity(G, half))
            if nx.is_connected(G):
                x = nx.eigenvector_centrality(G, max_iter=10000, tol=1e-12)
                self.near(g, ex.leading(g).get, {v: x[v] / max(x.values()) for v in x}, 6)

    @unittest.skipUnless(nx, "NetworkX is not installed")
    def test_directed(self):
        for g, G in nets(True):
            self.near(g, ex.pagerank(g).get, nx.pagerank(G, tol=1e-13, max_iter=5000), 8)

    def near(self, g, mine, theirs, places=9):
        for v in getattr(g, "nodes", g): self.assertAlmostEqual(float(mine(v)), float(theirs[v]), places)


if __name__ == "__main__":
    unittest.main()
