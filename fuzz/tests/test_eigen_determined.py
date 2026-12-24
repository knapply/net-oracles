"""The determinacy rule of the definition oracle's eigenvector centrality
(harness/oracles/topography_definition_oracle.py, determined): the oracle declines where double
precision does not determine the leading eigenvector to an angle of 1e-5 (n u ||A|| ||S||, S the
group inverse of A - lambda I), and answers on a well-conditioned graph. fuzz.md, Conditioned
tolerances (eigenvector)."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "fuzz"), str(ROOT / "harness"), str(ROOT / "harness" / "oracles")]
import generators  # noqa: E402

try:
    import numpy as np
    import topography_definition_oracle as topo  # noqa: E402
except ImportError:      # pragma: no cover
    np = None


class Fx:
    def __init__(self, n, edges, directed, weighted=True):
        self.n, self.directed, self.weighted = n, directed, weighted
        self.src = [a for a, _b, _w in edges]
        self.tgt = [b for _a, b, _w in edges]
        self.weights = [w for _a, _b, w in edges]


def drawn(seed, family):
    g = generators.draw(seed, "medium", family)
    w = g.weights or [1.0] * len(g.edges)
    return g.n, [(a, b, x) for (a, b), x in zip(g.edges, w)], g.directed


PARAMS = {"fn": "eigenvector", "mode": "in", "weighted": True, "scale": "max", "loops": "twice"}


@unittest.skipIf(np is None, "numpy")
class Determined(unittest.TestCase):
    def test_a_nearly_defective_leading_pair_declines(self):
        """m002_cycle of deep fuzz seed 20261226101 (graph seed 20261226103; 117 nodes, directed,
        weights 1 and 2): the two largest eigenvalues are 2 +- 1.58e-8 (exact, 50 digits), the
        group inverse has norm 7.5e10, so n u ||A|| ||S|| = 3.2e-3; python-igraph lay 1.2e-7 from
        the exact vector (1.4e-4 relative at node 1), the definition 4e-9. The vector is unique
        but not determined in double precision: the definition declines."""
        n, edges, directed = drawn(20261226103, "cycle")
        self.assertEqual((n, directed), (117, True))
        self.assertIsNone(topo.eigenvector(Fx(n, edges, directed), PARAMS))

    def test_a_well_conditioned_graph_answers(self):
        """A directed 5-cycle with one chord: a simple Perron root well apart from the rest."""
        edges = [(0, 1, 1.0), (1, 2, 1.0), (2, 3, 1.0), (3, 4, 1.0), (4, 0, 1.0), (0, 2, 1.0)]
        x = topo.eigenvector(Fx(5, edges, True), PARAMS)
        self.assertIsNotNone(x)
        self.assertAlmostEqual(max(x), 1.0)

    def test_the_rule_on_a_symmetric_matrix_is_the_gap(self):
        """For a symmetric matrix ||S|| = 1 / delta, so the rule is n u ||A|| / delta <= 1e-5."""
        a = np.diag([2.0, 2.0 - 1e-12, 1.0])
        vals, vecs = np.linalg.eigh(a)
        self.assertFalse(topo.determined(a, vals, vecs, 2, True))
        b = np.diag([2.0, 1.0, 0.5])
        vals, vecs = np.linalg.eigh(b)
        self.assertTrue(topo.determined(b, vals, vecs, 2, True))


if __name__ == "__main__":
    unittest.main()
