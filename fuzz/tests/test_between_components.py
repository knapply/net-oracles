"""Communicability between components (fuzz.md, H5 retired 18 December 2026).

exp(A) is block diagonal over the connected components, so the entry of two nodes in different
components is exactly 0; double-precision tools leave rounding there of the order of eps times
the largest entry (fuzz run 50300082496, seed 20261218303, m000_isolates: netrankr and NetworkX
4.69e-4 where exp(A) reaches 6.75e11, over every absolute tolerance fixed in advance). The
comparison (fuzz/compare.py, manifest `between_components: exp`) judges such an entry against 0
on each side within (n + lambda) eps exp(lambda), lambda bounded from the graph; every other
entry, an isolated node's diagonal of 1 included, stays elementwise under the entry's tolerance.

The graph: 30 nodes, a clique on the 20 nodes i with i % 3 != 1, a path on the next three and
seven isolates. Its exact communicability in closed form: in K_k, (e^(k-1) + (k-1)/e) / k on the
diagonal and (e^(k-1) - 1/e) / k off it; on the path a - b - c, (cosh r + 1) / 2 at a and c,
cosh r at b, sinh r / r for a neighbouring pair and (cosh r - 1) / 2 for a, c (r = sqrt 2); 1 at
an isolate. mpmath's expm at 50 digits gives the same to 1.7e-16 relative.
"""
import functools
import math
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "fuzz"))
import compare  # noqa: E402
import triage  # noqa: E402

N = 30
CLIQUE = [i for i in range(N) if i % 3 != 1]
REST = [i for i in range(N) if i % 3 == 1]
PATH = REST[:3]
EDGES = [(a, b) for i, a in enumerate(CLIQUE) for b in CLIQUE[i + 1:]] + [(PATH[0], PATH[1]), (PATH[1], PATH[2])]
LAMBDA = len(CLIQUE) - 1          # the largest eigenvalue: K_20's 19


def exact():
    k = len(CLIQUE)
    m = [[0.0] * N for _ in range(N)]
    for i in range(N):
        m[i][i] = 1.0
    for a in CLIQUE:
        for b in CLIQUE:
            m[a][b] = (math.exp(k - 1) + (k - 1) * math.exp(-1)) / k if a == b else (math.exp(k - 1) - math.exp(-1)) / k
    r = math.sqrt(2)
    a, b, c = PATH
    m[a][a] = m[c][c] = (math.cosh(r) + 1) / 2
    m[b][b] = math.cosh(r)
    m[a][b] = m[b][a] = m[b][c] = m[c][b] = math.sinh(r) / r
    m[a][c] = m[c][a] = (math.cosh(r) - 1) / 2
    return [tuple(row) for row in m]


@functools.lru_cache(maxsize=None)
def entry():
    return triage.load_manifest(ROOT / "harness" / "manifest")["cx_communicability"]


class Bound(unittest.TestCase):
    def test_upper_bound_of_the_largest_eigenvalue(self):
        labels, bound = compare.components_and_scale(N, EDGES)
        self.assertEqual(len(set(labels)), 1 + 1 + 7)
        lam = math.log(bound / ((N + LAMBDA) * compare.EPS))    # about the bound's own lambda
        self.assertGreaterEqual(bound, (N + LAMBDA) * compare.EPS * math.exp(LAMBDA))
        self.assertLess(lam - LAMBDA, 1e-2)
        # far below the largest entry: 2.2e-13 of it here
        self.assertLess(bound, 1e-12 * max(max(r) for r in exact()))

    def test_bound_holds_on_random_graphs_against_numpy(self):
        try:
            import numpy as np
        except ImportError:
            self.skipTest("numpy")
        rng = np.random.default_rng(20261218)
        for _ in range(40):
            n = int(rng.integers(4, 60))
            edges = [(int(a), int(b)) for a, b in rng.integers(0, n, size=(int(rng.integers(1, 3 * n)), 2))]
            got = compare.components_and_scale(n, edges)
            if got is None:
                continue
            a = np.zeros((n, n))
            for u, v in edges:
                a[u, v] = a[v, u] = 1.0
            lam = float(np.linalg.eigvalsh(a).max())
            lam_ub = math.log(got[1] / compare.EPS) - math.log(n + lam)     # n + lam_ub >= n + lam
            self.assertGreaterEqual(lam_ub, lam - 1e-9)

    def test_one_component_or_none(self):
        self.assertIsNone(compare.components_and_scale(3, [(0, 1), (1, 2)]))
        self.assertIsNone(compare.components_and_scale(1, []))
        self.assertIsNone(compare.components_and_scale(0, []))
        self.assertIsNone(compare.between_of(entry(), 4, [(0, 1)], True))       # directed: not read


class ToolsAgainstTheExactValue(unittest.TestCase):
    def test_networkx(self):
        try:
            import networkx as nx
        except ImportError:
            self.skipTest("networkx")
        g = nx.Graph()
        g.add_nodes_from(range(N))
        g.add_edges_from(EDGES)
        c = nx.communicability(g)
        got = [tuple(c[i][j] for j in range(N)) for i in range(N)]
        ref = exact()
        labels, bound = compare.components_and_scale(N, EDGES)
        for i in range(N):
            for j in range(N):
                if labels[i] == labels[j]:
                    self.assertLessEqual(abs(got[i][j] - ref[i][j]), 1e-12 * abs(ref[i][j]), (i, j))
                else:
                    self.assertLessEqual(abs(got[i][j]), bound, (i, j))
        spec = entry()
        o = spec["oracles"]
        between = compare.between_of(spec, N, EDGES, False)
        self.assertEqual(triage.pair_outcome(spec, o["definition"], o["networkx"], ref, got, "g", set(),
                                             "definition", "networkx", between)[0], "agree")


class Judgement(unittest.TestCase):
    """The rounding seen between components passes; a wrong value anywhere else does not."""

    def setUp(self):
        self.spec = entry()
        self.o = self.spec["oracles"]
        self.between = compare.between_of(self.spec, N, EDGES, False)
        self.ref = exact()
        self.labels, self.bound = self.between

    def outcome(self, a, b, between="default"):
        between = self.between if between == "default" else between
        return triage.pair_outcome(self.spec, self.o["netrankr"], self.o["networkx"], a, b, "g", set(),
                                   "netrankr", "networkx", between)[0]

    def plant(self, i, j, value, symmetric=True):
        m = [list(r) for r in self.ref]
        m[i][j] = value
        if symmetric:
            m[j][i] = value
        return [tuple(r) for r in m]

    def test_rounding_between_components(self):
        iso, k = REST[3], CLIQUE[0]
        noisy = self.plant(iso, k, 4.4e-9)                 # NetworkX here, locally (OpenBLAS)
        self.assertEqual(self.outcome(self.ref, noisy, None), "differs")     # elementwise, abs 2e-10
        self.assertEqual(self.outcome(self.ref, noisy), "agree")
        self.assertEqual(self.outcome(self.ref, self.plant(iso, k, -0.9 * self.bound)), "agree")

    def test_planted_faults_are_caught(self):
        iso, k, p = REST[3], CLIQUE[0], PATH[0]
        faults = {
            "a nonzero entry off by 1e-6 relative": self.plant(CLIQUE[1], CLIQUE[2], self.ref[CLIQUE[1]][CLIQUE[2]] * (1 + 1e-6)),
            "a clique diagonal off by 1e-8 relative": self.plant(k, k, self.ref[k][k] * (1 + 1e-8)),
            "an isolate's diagonal e instead of 1": self.plant(iso, iso, math.e),
            "an isolate's diagonal 1 + 1e-8": self.plant(iso, iso, 1 + 1e-8),
            "an isolate's diagonal 0": self.plant(iso, iso, 0.0),
            "a path entry off by 1e-8 relative": self.plant(p, PATH[1], self.ref[p][PATH[1]] * (1 + 1e-8)),
            "a cross entry of 1.1 bound": self.plant(iso, k, 1.1 * self.bound),
            "a cross entry of 1": self.plant(p, k, 1.0),
            "a cross entry NaN": self.plant(iso, k, math.nan),
            "a cross entry inf": self.plant(iso, k, math.inf),
            "an entry missing from a row": [r[:-1] if i == 0 else r for i, r in enumerate(self.ref)],
        }
        for what, bad in faults.items():
            self.assertEqual(self.outcome(self.ref, bad), "differs", what)
            self.assertEqual(self.outcome(bad, self.ref), "differs", what)

    def test_both_sides_wrong_alike_between_components(self):
        # elementwise two equal wrong values agree; against the exact 0 they do not
        bad = self.plant(REST[3], CLIQUE[0], 5.0)
        self.assertEqual(self.outcome(bad, bad, None), "agree")
        self.assertEqual(self.outcome(bad, bad), "differs")

    def test_detail_names_the_entry(self):
        ok, detail = compare.compare(self.ref, self.plant(REST[3], CLIQUE[0], 1.0), "values", 2e-9, 2e-10,
                                     names=("netrankr", "networkx"), between=self.between)
        self.assertFalse(ok)
        self.assertIn(f"index {CLIQUE[0]}, {REST[3]} (between components", detail)     # the mirror comes first

    def test_replay_of_a_candidate_reads_the_graph(self):
        # the replay calls the same compare with the oracle's own tolerance
        ok, _ = compare.compare(self.plant(REST[3], CLIQUE[0], 0.0), self.plant(REST[3], CLIQUE[0], 4.4e-9),
                                "values", 1e-9, 1e-10, between=self.between)
        self.assertTrue(ok)


if __name__ == "__main__":
    unittest.main()
