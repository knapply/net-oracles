"""The definition oracle's Monte Carlo maximum likelihood (harness/oracles/ergm_definition_oracle.py,
mc_mle) against the exact estimate on graphs small enough to enumerate, and its sampler's change
statistics against a recount from scratch."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "harness"))
sys.path.insert(0, str(ROOT / "harness" / "oracles"))
import ergm_definition_oracle as d  # noqa: E402


def random_pairs(n, directed, density, seed):
    rng = np.random.default_rng(seed)
    return {t for t in d.dyads(n, directed) if rng.random() < density}


class McMle(unittest.TestCase):
    def check(self, terms, n, directed, seed, tol):
        pairs = random_pairs(n, directed, 0.45, seed)
        exact = d.exact_mle_enumerated(terms, n, directed, pairs)
        mc = d.mc_mle(terms, n, directed, pairs, 1)
        # Monte Carlo error: a few hundredths on graphs this small, where the
        # estimate's own standard errors are of order one.
        self.assertTrue(np.allclose(mc, exact, rtol=0, atol=tol), (mc, exact))

    def test_undirected_gwesp_seven_nodes(self):
        self.check(["edges", "gwesp:0.5"], 7, False, 5, 0.05)

    def test_directed_otp_gwesp_five_nodes(self):
        self.check(["edges", "mutual", "gwesp:0.5", "nodematch:mod3"], 5, True, 5, 0.08)

    def test_simulated_means_against_enumeration(self):
        # The sampler's means at fixed coefficients against the exact means over every graph.
        for directed, n, terms, coef in (
                (False, 6, ["edges", "gwesp:0.5", "triangle", "gwdegree:0.5"], [-2.5, 0.4, 0.0, -0.3]),
                (True, 5, ["edges", "mutual", "gwesp:0.5", "ctriple", "gwdsp:0.5"], [-2.5, 1, 0.3, 0, -0.05])):
            pairs = random_pairs(n, directed, 0.5, 4)
            exact = d.exact_means_enumerated(terms, coef, n, directed)
            mc = d.mc_means(terms, coef, n, directed, pairs, 1)
            self.assertTrue(np.allclose(mc, exact, rtol=0.01, atol=0.01), (mc, exact))

    def test_change_statistics_recount(self):
        # Every chain's running statistics and two-path counts after many toggles
        # agree with a recount of its graph (ToggleChains.recount raises otherwise).
        for directed, terms in ((False, ["edges", "gwesp:0.7", "nodematch:mod3", "triangle", "gwdegree:0.4",
                                         "gwdsp:0.6"]),
                                (True, ["edges", "mutual", "gwesp:0.7", "nodematch:mod3", "ctriple", "gwdsp:0.6"])):
            n = 9
            ch = d.ToggleChains(terms, n, directed, random_pairs(n, directed, 0.4, 3), 8,
                                np.random.Generator(np.random.PCG64(2)))
            ch.run(np.zeros(len(terms)), 3000)
            ch.recount()


if __name__ == "__main__":
    unittest.main()
