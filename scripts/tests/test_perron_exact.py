"""harness/perron_exact.py: the leading singular pair in integer arithmetic, against closed forms and against
numpy where doubles suffice; and its refusals."""
import math
import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent.parent
for p in (ROOT, ROOT / "harness", ROOT / "harness" / "oracles"):
    sys.path.insert(0, str(p))
import common  # noqa: E402
import nx_power_definition_oracle as power  # noqa: E402
import perron_exact  # noqa: E402
from runner import hits_spectrum  # noqa: E402


def blocks(a):
    return [(b.rows, b.cols) for b in hits_spectrum.classify(a).blocks]


class Perron(unittest.TestCase):
    def test_against_numpy_where_the_gap_is_wide(self):
        rng = np.random.default_rng(3)
        for trial in range(12):
            a = np.round(rng.random((6, 6)) * (rng.random((6, 6)) < 0.7), 3)
            sp = hits_spectrum.classify(a)
            if sp.cls != "unique":
                continue
            u, s, vt = np.linalg.svd(a)
            if s[1] > 0.9 * s[0]:
                continue
            got = perron_exact.leading(blocks(a), a)
            for x, y in zip(got, (np.abs(u[:, 0]), np.abs(vt[0]))):
                self.assertLess(np.abs(x - y / y.max()).max(), 1e-13, trial)

    def test_two_blocks_apart_by_less_than_a_double_can_tell(self):
        """Two stars of 3 leaves, one with a leaf at weight 1 + 2^-50: its largest singular value is
        larger by 3e-16 of itself, and the vector is that star's alone."""
        a = np.zeros((2, 6))
        a[0, :3] = 1
        a[1, 3:] = 1
        two = [([0], [0, 1, 2]), ([1], [3, 4, 5])]
        self.assertIsNone(perron_exact.leading(two, a), "level: no single answer")
        a[1, 5] = 1 + 2.0 ** -50
        hubs, authorities = perron_exact.leading(two, a)
        self.assertEqual(hubs.tolist(), [0, 1])
        self.assertEqual(authorities.tolist(), [0, 0, 0, 1 / a[1, 5], 1 / a[1, 5], 1])

    def test_a_chain_of_two_nearly_equal_halves(self):
        """K = [[1, e], [e, 1 + e]] with e = 2^-44: the eigenvector is (1, golden ratio) however small e is,
        while the two eigenvalues agree to 13 digits and a wrong mixture has as small a residual."""
        e = 2.0 ** -44
        k = perron_exact._fixed(np.array([[1, e], [e, 1 + e]]))
        low, high, y = perron_exact.perron(k)
        golden = (1 + math.sqrt(5)) / 2
        self.assertAlmostEqual(int(y[0]) / int(y[1]), 1 / golden, 15)
        self.assertLess(perron_exact.sine_bound(k, low, high, y), perron_exact.SINE)
        wrong = np.array([perron_exact.ONE, perron_exact.ONE], dtype=object)
        ratio = [int(u) // int(v) for u, v in zip(k @ wrong, wrong)]
        self.assertGreater(perron_exact.sine_bound(k, min(ratio), max(ratio), wrong), 0.1)

    def test_what_it_refuses(self):
        a = np.ones((perron_exact.MAX_SIDE + 1, perron_exact.MAX_SIDE + 1))
        side = list(range(perron_exact.MAX_SIDE + 1))
        self.assertIsNone(perron_exact.leading([(side, side)], a))
        self.assertIsNone(perron_exact.leading([([0], [0])], np.array([[2.0 ** -300]])))

    def test_osm_village(self):
        """The network this is for. The residual says that it is a singular pair, positivity that it is the
        leading one of its block, and NetworkX's vector is far from it with a residual as small."""
        fx = common.load_fixture("real_small_osm_village")
        a = power.matrix(fx, True)
        self.assertEqual(hits_spectrum.classify(a).cls, "unresolved")
        got = np.array([float(x) for x in power.hits(fx, {"weighted": True, "normalized": False})])
        h, u = got[:fx.n], got[fx.n:]
        s = np.linalg.norm(a.T @ h) / np.linalg.norm(h)
        self.assertLess(np.abs(a @ (a.T @ h) / s ** 2 - h).max(), 1e-13)
        self.assertLess(np.abs(a.T @ h / (a.T @ h).max() - u).max(), 1e-13)
        tool = np.array([float(x) for x in common.read_values("networkx", fx.name, "nxp_hits_raw_weighted")])
        self.assertGreater(np.abs(tool - got).max(), 0.9)


if __name__ == "__main__":
    unittest.main()
