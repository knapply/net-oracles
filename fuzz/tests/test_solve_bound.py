"""Bonacich power on an ill-conditioned I - A (fuzz.md, H16; known key bonacich_unit, igraph).

The case graph (fuzz/cases/bonacich_unit--igraph--1f886131, m009_sbm of fuzz seed 20261220000):
A has the eigenvalue 1.0101, so I - A has condition number 8.27e3. Solved at 40 digits (mpmath),
node 9 is -0.031579737095235697; the definition oracle gave -0.031579737095003904 and igraph
-0.031579737095663 (push fuzz run 50551268529), over the pair tolerance. The key explains a pair
only within twice compare.solve_bound, computed from the graph alone; these tests hold the bound
above the rounding the tools leave and show that a fault of 1e-6 (relative) on node 9 is still
unknown, as are a singular I - A and a sign flip.
"""
import functools
import json
import math
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "fuzz"))
import compare  # noqa: E402
import triage  # noqa: E402

CASE = ROOT / "fuzz" / "cases" / "bonacich_unit--igraph--1f886131"
EXACT_9 = -0.031579737095235697
DEFINITION_9 = -0.031579737095003904
IGRAPH_9 = -0.031579737095663


def graph():
    meta = json.loads((CASE / "meta.json").read_text())
    return meta["n"], compare.read_edges((CASE / "edges.csv").read_text()), meta["directed"]


@functools.lru_cache(maxsize=None)
def solved():
    """The scores in double precision (numpy's LU), scaled to norm sqrt(n)."""
    import numpy as np
    n, edges, _ = graph()
    a = np.zeros((n, n))
    for u, v in edges:
        if u != v:
            a[u, v] += 1.0
    x = np.linalg.solve(np.eye(n) - a, a @ np.ones(n))
    return [float(v) for v in x * math.sqrt(n / float(x @ x))]


@functools.lru_cache(maxsize=None)
def spec():
    return triage.load_manifest(ROOT / "harness" / "manifest")["bonacich_unit"]


def judged(va, vb, n=None, edges=None, directed=None):
    """The status of the pair (definition, igraph) under the known keys of fuzz/known."""
    if n is None:
        n, edges, directed = graph()
    known = triage.load_known()
    beta = float(spec()["params"]["exponent"])
    solve = lambda kind: compare.solve_bound(kind, n, edges, directed, beta)  # noqa: E731
    fits = triage.within_fn(va, vb, "values", solve=solve)
    return triage.resolve(known, "bonacich_unit", "definition", "igraph", {}, {}, set(), fits)[0]


class Bound(unittest.TestCase):
    def setUp(self):
        try:
            import numpy  # noqa: F401
        except ImportError:
            self.skipTest("numpy")

    def test_the_bound_of_the_case_graph(self):
        n, edges, directed = graph()
        b = compare.solve_bound("bonacich", n, edges, directed, 1.0)
        self.assertGreater(b, 9.0e-9)
        self.assertLess(b, 1.0e-8)
        # above what each tool left there, and far below the elements judged
        self.assertGreater(b, abs(IGRAPH_9 - EXACT_9))
        self.assertGreater(b, abs(DEFINITION_9 - EXACT_9))
        self.assertLess(b, 1e-6 * abs(EXACT_9))

    def test_the_tools_disagree_past_the_tolerance(self):
        spec_ = spec()
        o = spec_["oracles"]
        va = solved()
        vd, vi = list(va), list(va)
        vd[9], vi[9] = DEFINITION_9, IGRAPH_9
        self.assertEqual(triage.pair_outcome(spec_, o["definition"], o["igraph"], vd, vi, "g", set(),
                                             "definition", "igraph")[0], "differs")
        self.assertEqual(judged(vd, vi), "known")

    def test_plant_a_fault_of_1e_6_on_node_9(self):
        va = solved()
        vb = list(va)
        vb[9] = va[9] * (1 + 1e-6)
        self.assertEqual(judged(va, vb), "unknown")

    def test_plant_a_sign_flip(self):
        va = solved()
        self.assertEqual(judged(va, [-v for v in va]), "unknown")

    def test_plant_a_singular_system(self):
        # a directed 2-cycle: A has the eigenvalue 1, so I - A is singular; no bound, no key
        edges = [(0, 1), (1, 0), (1, 2)]
        self.assertIsNone(compare.solve_bound("bonacich", 3, edges, True, 1.0))
        self.assertEqual(judged([1.0, 1.0, 1.0], [1.0, 1.0, 1.0 + 1e-12], 3, edges, True), "unknown")

    def test_without_a_graph_the_key_explains_nothing(self):
        known = triage.load_known()
        fits = triage.within_fn([0.0], [1e-12], "values")
        self.assertEqual(triage.resolve(known, "bonacich_unit", "definition", "igraph", {}, {}, set(), fits)[0],
                         "unknown")

    def test_a_key_with_both_bounds_is_refused(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "k.toml").write_text('[[key]]\nentry = "x"\ntool = "y"\nclass = "harness"\ngroup = "H0"\n'
                                            'solve_bound = "bonacich"\nwithin = {rel = 1e-9}\n')
            with self.assertRaises(ValueError):
                triage.load_known(Path(d))


SNA_CASE = ROOT / "fuzz" / "cases" / "bonacich_sna--sna--1978197e"
SNA_EXACT_94 = -0.73379896088987609
SNA_DEFINITION_94 = -0.7337989608897875
SNA_94 = -0.7337989608653784


class SnaOnTheZeroOneAdjacency(unittest.TestCase):
    """bonacich_sna on m006_gnp_dense of seed 20261218707 (fuzz run 50577511501)."""

    def setUp(self):
        try:
            import numpy  # noqa: F401
        except ImportError:
            self.skipTest("numpy")
        meta = json.loads((SNA_CASE / "meta.json").read_text())
        self.n, self.directed = meta["n"], meta["directed"]
        self.edges = compare.read_edges((SNA_CASE / "edges.csv").read_text())

    def solved(self):
        import numpy as np
        a = np.zeros((self.n, self.n))
        for u, v in self.edges:
            if u != v:
                a[u, v] = 1.0
        x = np.linalg.solve(np.eye(self.n) - a, a @ np.ones(self.n))
        return [float(v) for v in x * math.sqrt(self.n / float(x @ x))]

    def judged(self, va, vb):
        known = triage.load_known()
        solve = lambda kind: compare.solve_bound(kind, self.n, self.edges, self.directed, 1.0)  # noqa: E731
        fits = triage.within_fn(va, vb, "values", solve=solve)
        return triage.resolve(known, "bonacich_sna", "definition", "sna", {}, {}, set(), fits)[0]

    def test_the_bound_and_the_tools(self):
        b = compare.solve_bound("bonacich", self.n, self.edges, self.directed, 1.0)
        self.assertGreater(b, abs(SNA_94 - SNA_EXACT_94))
        self.assertLess(b, 1e-6 * abs(SNA_EXACT_94))
        va = self.solved()
        vd, vs = list(va), list(va)
        vd[94], vs[94] = SNA_DEFINITION_94, SNA_94
        self.assertEqual(self.judged(vd, vs), "known")

    def test_plant_a_fault_of_1e_6_on_node_94(self):
        va = self.solved()
        vb = list(va)
        vb[94] = va[94] * (1 + 1e-6)
        self.assertEqual(self.judged(va, vb), "unknown")


if __name__ == "__main__":
    unittest.main()
