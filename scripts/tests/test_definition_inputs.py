"""Definitions on inputs where a formula runs but its measure has no value, or where a document leaves
room for two readings: negative weights in a diversity, parallel edges in a tour, a likelihood
without a finite maximum, TSPLIB's integer distances.

    python3 -m unittest discover -s scripts/tests -p 'test_definition_inputs.py'
"""
import math
import sys
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for p in ("harness", "harness/oracles"):
    sys.path.insert(0, str(ROOT / p))
import ergm_definition_oracle as ergm  # noqa: E402
import graph_theory_definition_oracle as gt  # noqa: E402
import io_formats_definition_oracle as io  # noqa: E402


def graph(n, edges, directed=False):
    return types.SimpleNamespace(name="g", n=n, directed=directed, src=[e[0] for e in edges],
                                 tgt=[e[1] for e in edges], weights=[float(e[2]) for e in edges])


# TSPLIB's ulysses16 (Groetschel and Padberg; the library's ulysses16.tsp and ulysses16.opt.tour)
ULYSSES16 = [(38.24, 20.42), (39.57, 26.15), (40.56, 25.32), (36.26, 23.12), (33.48, 10.54), (37.56, 12.19),
             (38.42, 13.11), (37.52, 20.44), (41.23, 9.10), (41.17, 13.05), (36.08, -5.21), (38.47, 15.13),
             (38.15, 15.35), (37.51, 15.17), (35.49, 14.32), (39.36, 19.56)]
TOUR = [1, 14, 13, 12, 7, 6, 15, 5, 11, 9, 10, 16, 3, 2, 4, 8]


class Tsplib(unittest.TestCase):
    def test_the_published_optimal_tour_has_its_published_length(self):
        """6859 (the library's list of optimal lengths); 6917 with the degrees rounded."""
        self.assertEqual(sum(io.tsp_distance("GEO", ULYSSES16[a - 1], ULYSSES16[b - 1])
                             for a, b in zip(TOUR, TOUR[1:] + TOUR[:1])), 6859)

    def test_manhattan_rounds_the_sum(self):
        self.assertEqual(io.tsp_distance("MAN_2D", (0, 0), (0.5, 0.5)), 1)


class Domains(unittest.TestCase):
    def test_diversity_has_no_value_with_a_negative_weight(self):
        self.assertIsNone(gt._diversity(graph(3, [(0, 1, 3), (1, 2, -1), (0, 2, 2)]), {"weighted": True}))
        self.assertIsNotNone(gt._diversity(graph(3, [(0, 1, 3), (1, 2, 1), (0, 2, 2)]), {"weighted": True}))

    def test_a_tour_takes_the_lightest_parallel_edge(self):
        one = graph(3, [(0, 1, 1), (1, 2, 1), (0, 2, 1)])
        for edges in ([(0, 1, 2), (0, 1, 1), (1, 2, 1), (0, 2, 1)], [(0, 1, 1), (0, 1, 2), (1, 2, 1), (0, 2, 1)]):
            self.assertEqual(gt.tsp_closure(graph(3, edges)), gt.tsp_closure(one))

    def test_the_exponent_of_a_power_law_has_no_upper_bound(self):
        """The likelihood, which has one maximum, is lower on both sides of the exponent found. The search once
        stopped at 50, and the cut-off was wrong with it."""
        for xs, low in (([82, 83], 82), ([133, 133, 134], 133), ([242] * 10 + [243] * 5 + [244] * 4 + [245] * 3 + [251], 242)):
            def loglik(a):
                z = sum((1 + k / low) ** -a for k in range(4000))       # noqa: B023
                return -a * sum(math.log(x / low) for x in xs) - len(xs) * math.log(z)      # noqa: B023
            a = gt.alpha_discrete(xs, low)
            self.assertGreater(a, 60)
            self.assertGreater(loglik(a), max(loglik(a - 0.01), loglik(a + 0.01)))
            self.assertAlmostEqual(gt.share_from(a, low, low), 1.0, places=14)

    def test_separated_data_have_no_finite_maximum(self):
        """Every tie at x = 1 and none at x = 0: the likelihood rises for ever (Albert and Anderson
        1984). With one tie and one non-tie at each x the estimate is 0, 0."""
        self.assertIsNone(ergm.logistic_mle([((1, 0), 0), ((1, 0), 0), ((1, 1), 1), ((1, 1), 1)]))
        got = ergm.logistic_mle([((1, 0), 0), ((1, 0), 1), ((1, 1), 0), ((1, 1), 1)])
        self.assertLess(max(abs(b) for b in got), 1e-12)


if __name__ == "__main__":
    unittest.main()
