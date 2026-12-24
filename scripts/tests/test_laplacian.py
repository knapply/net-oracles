"""harness/laplacian.py against rational arithmetic, and the definition oracles that read it: with weights over
eleven orders of magnitude a double-precision inverse left them seven digits (fuzz seed 20261230020, s021_cycle)."""
import importlib.util
import sys
import types
import unittest
from fractions import Fraction
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "harness"))
import laplacian  # noqa: E402

EDGES = [(3, 6, 0.327684), (2, 3, 420904.0), (2, 7, 6.52942e-05), (1, 7, 0.000656957), (1, 5, 740254.0),
         (5, 4, 0.686481), (0, 4, 0.0603389), (6, 0, 0.0123183)]
N = 8


def rational(edges) -> list[list[Fraction]]:
    """The resistance distances of conductances `edges`, by Gauss-Jordan elimination on L + J / n in rationals."""
    a = [[Fraction(1, N)] * N + [Fraction(int(i == j)) for j in range(N)] for i in range(N)]
    for u, v, w in edges:
        w = Fraction(w)
        a[u][u] += w
        a[v][v] += w
        a[u][v] -= w
        a[v][u] -= w
    for i in range(N):
        a[i] = [x / a[i][i] for x in a[i]]
        for r in range(N):
            if r != i:
                f = a[r][i]
                a[r] = [x - f * y for x, y in zip(a[r], a[i])]
    y = [row[N:] for row in a]
    return [[y[i][i] + y[j][j] - 2 * y[i][j] for j in range(N)] for i in range(N)]


def oracle(area: str):
    spec = importlib.util.spec_from_file_location(area, ROOT / f"harness/oracles/{area}_definition_oracle.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


FX = types.SimpleNamespace(n=N, directed=False, weighted=True, weights=[w for *_e, w in EDGES], tags=[], name="cycle",
                           src=[u for u, _v, _w in EDGES], tgt=[v for _u, v, _w in EDGES])


class Laplacian(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = rational(EDGES)
        cls.cx = oracle("centrality_extra")

    def near(self, got, want):
        """Within a few units of the last double digit of every value."""
        for g, w in zip(got, want, strict=True):
            self.assertLessEqual(abs(Fraction(g) - w), abs(w) * Fraction(1, 2 ** 49), (g, float(w)))

    def test_every_resistance_to_the_last_digit(self):
        c = np.zeros((N, N))
        for u, v, w in EDGES:
            c[u, v] = c[v, u] = w
        got = laplacian.resistances(c).astype(float)
        self.near([got[i, j] for i in range(N) for j in range(N)], [x for row in self.r for x in row])

    def test_closeness_and_information(self):
        self.near(self.cx.compute({"params": {"fn": "cx_current_flow_closeness", "weighted": True}}, FX),
                  [1 / sum(row) for row in self.r])
        self.near(oracle("roles").information_centrality(FX, True), [N / sum(row) for row in self.r])

    def test_effective_resistance_reads_the_weights_as_resistances(self):
        r = rational([(u, v, 1.0 / w) for u, v, w in EDGES])
        self.near(self.cx.compute({"params": {"fn": "cx_effective_resistance", "weighted": True}}, FX),
                  [sum(r[i][j] for i in range(N) for j in range(i))])

    def test_kemeny(self):
        d = [sum(Fraction(w) for u, v, w in EDGES if i in (u, v)) for i in range(N)]
        want = sum(d[i] * d[j] * self.r[i][j] for i in range(N) for j in range(i)) / sum(d)
        self.near([self.cx.kemeny(FX, True)], [want])

    def test_an_edge_is_in_a_spanning_tree_with_probability_w_r(self):
        self.near(oracle("trees_random").edge_probabilities(FX, True), [Fraction(w) * self.r[u][v] for u, v, w in EDGES])

    def test_current_flow_betweenness(self):
        """The current of every pair in rationals: half the current at a node over the pairs without it."""
        c = [[Fraction(0)] * N for _ in range(N)]
        for u, v, w in EDGES:
            c[u][v] = c[v][u] = Fraction(w)
        want = [Fraction(0)] * N
        for s in range(N):
            for t in range(s):
                pot = [(self.r[t][v] - self.r[s][v]) / 2 for v in range(N)]
                for v in set(range(N)) - {s, t}:
                    want[v] += sum(abs(c[v][u] * (pot[v] - pot[u])) for u in range(N)) / 2
        got = self.cx.compute({"params": {"fn": "cx_current_flow", "weighted": True}}, FX)
        for g, w in zip(got, want):
            self.assertAlmostEqual(g, float(2 * w / ((N - 1) * (N - 2))), delta=1e-14)


if __name__ == "__main__":
    unittest.main()
