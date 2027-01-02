"""Conditioned tolerances on linear solves, eigenvectors and PageRank (manifest `conditioned`; fuzz.md, "Conditioned tolerances").

The graphs are drawn again from their fuzz seeds (fuzz/generators.py), so these tests pin their
inputs without copies:

- m009_sbm of seed 20261220000 (graph seed 20261220009, sbm): bonacich_unit; I - A has condition
  number 8.27e3. Solved at 40 digits (mpmath), node 9 is -0.031579737095235697; the definition
  oracle gave -0.031579737095003904 and igraph -0.031579737095663 (push fuzz run 50551268529),
  past the pair tolerance.
- m006_gnp_dense of seed 20261218707 (graph seed 20261218713, gnp_dense): bonacich_sna, condition
  number 3.61e4; at node 94 the exact value is -0.73379896088987609, the definition gave
  -0.7337989608897875 and sna -0.7337989608653784 (fuzz run 50577511501).
- m001_path of seed 20261220606 (graph seed 20261220607, path; 117 nodes, one pair of parallel
  edges, fractional resistances): a tree, so resistance distances are sums of edge resistances
  and are computed here exactly in rationals; its Laplacian has condition number 1.1e5. The
  definition oracle gave the Kirchhoff index 664168.9177275088 and NetworkX 664168.9177260305
  (deep fuzz of seed 20261220606), 2.2e-12 apart (relative), past the pair tolerance of 2e-12;
  the exact value is 664168.91772735...

- m001_path of seed 20261220808 (graph seed 20261220809, path; 112 nodes, two loops of weight 2
  holding two localized eigenvectors): the leading eigenvalue of A (loops twice) and of D + A
  are 6.25e-8 apart from the next. At 45 digits (mpmath.eigsy) the leading eigenvector of D + A
  is 0.5946034744199236 at node 24 (eig_signless_largest, index 28), where the definition oracle
  gave 0.594603477080806 and NetworkX 0.5946034809149944; eigenvector centrality (scale max) is
  0.1715728698902915 at node 0, where the definition gave 0.17157286551305428 and python-igraph
  0.1715728695798968 (deep fuzz of seed 20261220808).
- m013_messy of seed 20261220808 (graph seed 20261220821, messy; 39 nodes, disconnected): the
  Perron vector of the weighted adjacency lives on one node with a loop (5.565848), and node 7
  lies in a component whose own leading eigenvalue is 5.563316, so its exact centrality is 0;
  rustworkx's power iteration (tol 1e-14) stops with 3.4869954724045073e-10 there, which the
  documented stopping rule reproduces here step by step.

- m007_gnm of seed 20261221808 (graph seed 20261221815, gnm; 111 nodes, directed): personalized
  PageRank, where NetworkX's power iteration (tol 1e-14) leaves 1.26e-12 at node 20, whose exact
  value is 0 (python-igraph's).

Each test holds the bound above what the tools left, and shows that a fault just above it, on
one element, is still a disagreement, as are a sign flip and a singular system.
"""
import functools
import math
import random
import sys
import unittest
from unittest import mock
from collections import defaultdict
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "fuzz"), str(ROOT / "harness")]
import compare  # noqa: E402
import generators  # noqa: E402
import triage  # noqa: E402

try:
    import numpy as np
except ImportError:      # pragma: no cover
    np = None

EXACT_9, DEFINITION_9, IGRAPH_9 = -0.031579737095235697, -0.031579737095003904, -0.031579737095663
EXACT_94, DEFINITION_94, SNA_94 = -0.73379896088987609, -0.7337989608897875, -0.7337989608653784
KF_DEFINITION, KF_NETWORKX = 664168.9177275088, 664168.9177260305
EXACT_24, DEFINITION_24, NETWORKX_24 = 0.5946034744199236, 0.594603477080806, 0.5946034809149944
EXACT_0, DEFINITION_0, PYIGRAPH_0 = 0.1715728698902915, 0.17157286551305428, 0.1715728695798968
RUSTWORKX_7 = 3.4869954724045073e-10
NETWORKX_PPR_20 = 1.2647446226710707e-12


@functools.lru_cache(maxsize=None)
def drawn(seed, family):
    g = generators.draw(seed, "medium", family)
    w = g.weights or [1.0] * len(g.edges)
    return g.n, [(a, b, x) for (a, b), x in zip(g.edges, w)], g.directed


@functools.lru_cache(maxsize=None)
def manifest():
    return triage.load_manifest(ROOT / "harness" / "manifest")


def edges_text(edges):
    return "from,to,weight\n" + "".join(f"{a},{b},{w!r}\n" for a, b, w in edges)


def outcome(entry, va, vb, graph, a="definition", b="igraph"):
    """pair_outcome of the entry's two oracles on the graph's values, with its conditioned bound."""
    spec = manifest()[entry]
    n, edges, directed = graph
    o = spec["oracles"]
    cond = lambda oa=None, ob=None: compare.conditioned_of(spec, n, edges_text(edges), directed,  # noqa: E731
                                                            (oa, ob))
    return triage.pair_outcome(spec, o[a] or {}, o[b] or {}, va, vb, "g", set(), a, b, None, cond)


def bonacich(graph, simple=False):
    """The scores in double precision (numpy's LU), scaled to norm sqrt(n)."""
    n, edges, _ = graph
    a = np.zeros((n, n))
    for u, v, _w in edges:
        if u != v:
            a[u, v] = 1.0 if simple else a[u, v] + 1.0
    x = np.linalg.solve(np.eye(n) - a, a @ np.ones(n))
    return [float(v) for v in x * math.sqrt(n / float(x @ x))]


class NeedsNumpy(unittest.TestCase):
    def setUp(self):
        if np is None:
            self.skipTest("numpy")


class BonacichUnit(NeedsNumpy):
    graph = property(lambda self: drawn(20261220009, "sbm"))

    def bound(self):
        n, edges, directed = self.graph
        return compare.conditioned_bound("bonacich", n, edges, directed, {"exponent": 1.0})

    def test_the_bound_holds_the_tools_and_is_tight(self):
        b = self.bound()
        self.assertGreater(b[9], abs(IGRAPH_9 - EXACT_9))
        self.assertGreater(b[9], abs(DEFINITION_9 - EXACT_9))
        # 6.0e-10, against 9.5e-9 for every element under the former a priori bound (H16)
        self.assertLess(b[9], 7e-10)
        self.assertLess(b[9], 2e-8 * abs(EXACT_9))

    def test_the_tools_agree_under_the_bound_only(self):
        va = bonacich(self.graph)
        vd, vi = list(va), list(va)
        vd[9], vi[9] = DEFINITION_9, IGRAPH_9
        spec = manifest()["bonacich_unit"]
        o = spec["oracles"]
        self.assertEqual(triage.pair_outcome(spec, o["definition"], o["igraph"], vd, vi, "g", set(),
                                             "definition", "igraph")[0], "differs")
        self.assertEqual(outcome("bonacich_unit", vd, vi, self.graph), ("agree", "conditioned"))

    def test_plant_a_fault_just_above_the_bound(self):
        va = bonacich(self.graph)
        b = self.bound()
        below, above = list(va), list(va)
        below[9] += 1.9 * b[9]
        above[9] += 2.1 * b[9]
        self.assertEqual(outcome("bonacich_unit", va, below, self.graph)[0], "agree")
        self.assertEqual(outcome("bonacich_unit", va, above, self.graph)[0], "differs")

    def test_plant_a_fault_the_former_bound_explained(self):
        # 1e-7 relative on node 9: within the former key's 2 * 9.5e-9, past the new bound
        va = bonacich(self.graph)
        vb = list(va)
        vb[9] *= 1 + 1e-7
        self.assertEqual(outcome("bonacich_unit", va, vb, self.graph)[0], "differs")

    def test_plant_a_sign_flip(self):
        va = bonacich(self.graph)
        self.assertEqual(outcome("bonacich_unit", va, [-v for v in va], self.graph)[0], "differs")

    def test_a_singular_system_has_no_bound(self):
        # a directed 2-cycle: A has the eigenvalue 1, so I - A is singular
        graph = (3, [(0, 1, 1.0), (1, 0, 1.0), (1, 2, 1.0)], True)
        self.assertIsNone(compare.conditioned_bound("bonacich", 3, graph[1], True, {"exponent": 1.0}))
        self.assertEqual(outcome("bonacich_unit", [1.0, 1.0, 1.0], [1.0, 1.0, 1.0 + 1e-9], graph)[0],
                         "differs")


class BonacichSna(NeedsNumpy):
    graph = property(lambda self: drawn(20261218713, "gnp_dense"))

    def test_the_bound_holds_sna(self):
        n, edges, directed = self.graph
        b = compare.conditioned_bound("bonacich", n, edges, directed, {"exponent": 1.0, "simple": True})
        self.assertGreater(b[94], abs(SNA_94 - EXACT_94))
        self.assertLess(b[94], 3.5e-9)          # 3.0e-9; the former bound was 3.2e-8
        va = bonacich(self.graph, simple=True)
        vd, vs = list(va), list(va)
        vd[94], vs[94] = DEFINITION_94, SNA_94
        self.assertEqual(outcome("bonacich_sna", vd, vs, self.graph, b="sna"), ("agree", "conditioned"))
        vs[94] = va[94] + 2.1 * b[94]
        self.assertEqual(outcome("bonacich_sna", va, vs, self.graph, b="sna")[0], "differs")


@functools.lru_cache(maxsize=None)
def exact_resistance():
    """Resistance distances of m001_path in rationals: a tree whose parallel edges join in
    parallel (conductances 1 / w summed), so R_ij is the sum of the edge resistances on the path."""
    n, edges, _ = drawn(20261220607, "path")
    cond = defaultdict(Fraction)
    for a, b, w in edges:
        if a != b:
            cond[(min(a, b), max(a, b))] += 1 / Fraction(w)
    adj = defaultdict(dict)
    for (a, b), c in cond.items():
        adj[a][b] = adj[b][a] = 1 / c
    r = []
    for s in range(n):
        d, stack = {s: Fraction(0)}, [s]
        while stack:
            v = stack.pop()
            for u, x in adj[v].items():
                if u not in d:
                    d[u] = d[v] + x
                    stack.append(u)
        r.append([d[t] for t in range(n)])
    return r, sum(r[i][j] for i in range(n) for j in range(i + 1, n))


class Resistance(NeedsNumpy):
    graph = property(lambda self: drawn(20261220607, "path"))

    def test_the_kirchhoff_index_of_the_two_tools(self):
        n, edges, _ = self.graph
        _, kf = exact_resistance()
        (k,) = compare.conditioned_bound("kirchhoff", n, edges, False, {"weighted": True})
        for v in (KF_DEFINITION, KF_NETWORKX):
            self.assertLess(abs(Fraction(v) - kf), k)
        self.assertLess(k, 1e-9 * float(kf))        # 6.4e-4, 9.6e-10 relative
        self.assertEqual(outcome("cx_effective_resistance_weighted", [KF_DEFINITION], [KF_NETWORKX],
                                 self.graph, b="networkx"), ("agree", "conditioned"))
        self.assertEqual(outcome("cx_effective_resistance_weighted", [float(kf)], [float(kf) + 2.1 * k],
                                 self.graph, b="networkx")[0], "differs")

    def test_the_matrix_of_a_double_precision_inverse(self):
        n, edges, _ = self.graph
        r, _ = exact_resistance()
        b = compare.conditioned_bound("resistance", n, edges, False, {"weighted": True})
        c = np.zeros((n, n))
        for u, v, w in edges:
            c[u, v] += 1 / w
            c[v, u] += 1 / w
        lap = np.diag(c.sum(axis=1)) - c
        j = np.full((n, n), 1.0 / n)
        y = np.linalg.inv(lap + j) - j
        d = np.diag(y)
        ours = d[:, None] + d[None, :] - 2 * y
        np.fill_diagonal(ours, 0.0)
        for i in range(n):
            for k in range(n):
                self.assertLessEqual(abs(Fraction(float(ours[i, k])) - r[i][k]), Fraction(b[i][k]))
        exact = [tuple(float(x) for x in row) for row in r]
        mine = [tuple(float(x) for x in row) for row in ours]
        self.assertEqual(outcome("cx_resistance_weighted", exact, mine, self.graph, b="networkx")[0], "agree")
        planted = [list(row) for row in exact]
        planted[1][40] += 2.1 * b[1][40]
        planted[40][1] += 2.1 * b[40][1]
        self.assertEqual(outcome("cx_resistance_weighted", exact, [tuple(x) for x in planted], self.graph,
                                 b="networkx")[0], "differs")

    def test_between_components_only_infinity(self):
        edges = [(0, 1, 2.0), (2, 3, 0.5)]
        b = compare.conditioned_bound("resistance", 4, edges, False, {"weighted": True})
        self.assertEqual(b[0][2], 0.0)
        inf = math.inf
        exact = [(0.0, 2.0, inf, inf), (2.0, 0.0, inf, inf), (inf, inf, 0.0, 0.5), (inf, inf, 0.5, 0.0)]
        wrong = [list(r) for r in exact]
        wrong[0][2] = wrong[2][0] = 1e300
        self.assertFalse(compare.agree(exact, [tuple(r) for r in wrong], 0.0, 0.0, "values", None,
                                       compare.conditioned_of(manifest()["cx_resistance_weighted"], 4,
                                                              edges_text(edges), False)))
        self.assertIsNone(compare.conditioned_bound("kirchhoff", 4, edges, False, {"weighted": True}))

    def test_negative_weights_have_no_bound(self):
        edges = [(0, 1, 1.0), (1, 2, 1.0), (0, 2, -2.0)]
        self.assertIsNone(compare.conditioned_bound("resistance", 3, edges, False, {"weighted": True}))


class CurrentFlowCloseness(NeedsNumpy):
    """cx_cfc on the 427-node path of fuzz/cases/information_centrality--sna--44b25893 (L + J has
    condition number 7.9e6): the exact value at node v is 1 / sum_u d(u, v), the path a tree of
    unit resistances."""

    def setUp(self):
        super().setUp()
        case = ROOT / "fuzz" / "cases" / "information_centrality--sna--44b25893"
        import json
        meta = json.loads((case / "meta.json").read_text())
        self.graph = (meta["n"], compare.weighted_edges((case / "edges.csv").read_text()), meta["directed"])

    def exact(self):
        n, edges, _ = self.graph
        adj = defaultdict(set)
        for a, b, _w in edges:
            if a != b:
                adj[a].add(b)
                adj[b].add(a)
        out = []
        for s in range(n):
            d, stack = {s: 0}, [s]
            while stack:
                v = stack.pop()
                for u in adj[v]:
                    if u not in d:
                        d[u] = d[v] + 1
                        stack.append(u)
            out.append(Fraction(1, sum(d.values())))
        return out

    def test_the_bound_holds_an_inverse_and_flags_a_fault(self):
        n, edges, _ = self.graph
        exact = self.exact()
        b = compare.conditioned_bound("closeness", n, edges, False, {"fn": "cx_current_flow_closeness"})
        c = np.zeros((n, n))
        for u, v, _w in edges:
            c[u, v] += 1.0
            c[v, u] += 1.0
        lap = np.diag(c.sum(axis=1)) - c
        j = np.full((n, n), 1.0 / n)
        y = np.linalg.inv(lap + j) - j
        d = np.diag(y)
        ours = 1.0 / (d[:, None] + d[None, :] - 2 * y).sum(axis=1)
        for v in range(n):
            self.assertLessEqual(abs(Fraction(float(ours[v])) - exact[v]), Fraction(b[v]))
        ex = [float(x) for x in exact]
        self.assertEqual(outcome("cx_cfc", ex, [float(x) for x in ours], self.graph, b="networkx")[0], "agree")
        planted = list(ex)
        planted[200] += 2.1 * b[200]
        self.assertEqual(outcome("cx_cfc", ex, planted, self.graph, b="networkx")[0], "differs")


def saved(name):
    import json
    case = ROOT / "fuzz" / "cases" / name
    meta = json.loads((case / "meta.json").read_text())
    return meta["n"], compare.weighted_edges((case / "edges.csv").read_text()), meta["directed"]


class WalksOnALaplacian(NeedsNumpy):
    """Current-flow betweenness, second-order centrality and Kemeny's constant on the two graphs of seed 20261230020
    with weights over many orders of magnitude. EXACT is the definition's (decimal arithmetic: harness/laplacian.py,
    held to rationals in scripts/tests/test_laplacian.py); the other values are NetworkX's 3.7."""
    MILD = "rws_nodes_weighted--networkx--a204be14"                  # s025_gnp_dense, weights 4.6e-6 to 1e5
    HARD = "cx_effective_resistance_weighted--networkx--9309f841"    # s021_cycle, 6.5e-5 to 7.4e5
    SECOND = ([1644.2359217065894, 548.60511623874208, 548.61217688765998, 553.37010185088286],
              [1644.2359216974721, 548.60511623880211, 548.61217688772001, 553.370101850943])
    KEMENY = ([54548828.482509248], [54548827.907255761])

    def judge(self, entry, exact, tool, graph):
        return outcome(entry, exact, tool, graph, b="networkx")[0]

    def test_the_rounding_of_the_tool_agrees_and_a_fault_past_the_bound_does_not(self):
        for entry, kind, (exact, tool), name in (
                ("cx_second_order_weighted", "second_order", self.SECOND, self.MILD),
                ("cx_kemeny_weighted", "kemeny", self.KEMENY, self.HARD)):
            graph = saved(name)
            self.assertEqual(self.judge(entry, exact, tool, graph), "agree")
            b = compare.conditioned_bound(kind, *graph, manifest()[entry]["params"])
            for x, y, k in zip(exact, tool, b):
                self.assertLess(abs(x - y), k)
                self.assertLess(k, 1e-6 * x)
            for i, k in enumerate(b):
                self.assertEqual(self.judge(entry, exact, [x + 2.1 * k * (i == j) for j, x in enumerate(exact)], graph),
                                 "differs")

    def test_an_eigenvalue_of_0_beside_one_of_1e7(self):
        """All n nodes joined by ties of weight w: 0 once and n w n - 1 times. m004_clique of seed 20270116888 (137 nodes, largest
        eigenvalue 1.17e7) had -6.8e-9 from the definition's solver and -3.5e-9 from NetworkX's for the 0."""
        n, w = 40, 2.0 ** 18
        graph = (n, [(a, b, w) for a in range(n) for b in range(a)], False)
        exact, params = [0.0] + [n * w] * (n - 1), manifest()["gsp_laplacian_weighted"]["params"]
        k = compare.conditioned_bound("spectrum", *graph, params)[0]
        self.assertLess(8e-9, k)
        self.assertLess(k, 1e-13 * n * w)
        with mock.patch.dict(manifest()["gsp_laplacian_weighted"], conditioned="spectrum"):      # the entry does not name it yet
            for i in (0, 1, n - 1):
                for off, want in ((8e-9, "agree"), (-1.9 * k, "agree"), (0.1 * w, "differs"), (-0.1 * w, "differs")):
                    tool = [x + off * (i == j) for j, x in enumerate(exact)]
                    self.assertEqual(self.judge("gsp_laplacian_weighted", exact, tool, graph), want, (i, off))
            self.assertEqual(self.judge("gsp_laplacian_weighted", exact, [2.1 * k, *exact[1:]], graph), "differs")
            small = (n, [(a, b, 1.0) for a, b, _w in graph[1]], False)      # weights of 1: the tolerance decides
            self.assertEqual(self.judge("gsp_laplacian_weighted", [0.0] + [n] * (n - 1), [3e-9] + [n] * (n - 1), small), "differs")
        self.assertIsNone(compare.conditioned_bound("spectrum", *graph, {**params, "kind": "normalized_laplacian"}))

    def test_past_the_cap_there_is_a_bound_for_a_key_alone(self):
        n, edges, directed = saved(self.HARD)
        for entry, kind in (("cx_cfb_weighted", "current_flow"), ("cx_second_order_weighted", "second_order"),
                            ("cx_cfc_weighted", "closeness"), ("cx_resistance_weighted", "resistance"),
                            ("cx_effective_resistance_weighted", "kirchhoff"),
                            ("information_centrality_weighted", "closeness")):
            params = manifest()[entry]["params"]
            self.assertIsNone(compare.conditioned_bound(kind, n, edges, directed, params), entry)
            self.assertIsNotNone(compare.conditioned_bound(kind, n, edges, directed, params, cap=math.inf), entry)

    def test_a_path_whose_values_are_known(self):
        """Unit weights on a path: node v carries v (n - 1 - v) of the (n - 1)(n - 2) / 2 pairs."""
        n = 40
        edges = [(i, i + 1, 1.0) for i in range(n - 1)]
        b = compare.conditioned_bound("current_flow", n, edges, False, {"fn": "cx_current_flow", "weighted": True})
        self.assertLess(max(b), 1e-8)
        c = np.diag(np.ones(n - 1), 1) + np.diag(np.ones(n - 1), -1)
        x = np.linalg.inv((np.diag(c.sum(axis=1)) - c)[1:, 1:])
        x = np.pad(x, ((1, 0), (1, 0)))
        for v in range(1, n - 1):
            cur = sum(np.abs((x[v] - x[u])[:, None] - (x[v] - x[u])[None, :]) for u in (v - 1, v + 1)) / 2
            cur[v, :] = cur[:, v] = 0
            got = cur.sum() / ((n - 1) * (n - 2))
            self.assertLessEqual(abs(got - 2 * v * (n - 1 - v) / ((n - 1) * (n - 2))), b[v])

    def test_no_bound_where_the_measure_has_no_value(self):
        for edges in ([(0, 1, 1.0), (2, 3, 1.0)], [(0, 1, 1.0), (1, 2, 1.0), (2, 3, 0.0)],
                      [(0, 1, 1.0), (1, 2, -1.0), (2, 3, 1.0)]):
            for kind in ("current_flow", "second_order", "kemeny"):
                self.assertIsNone(compare.conditioned_bound(kind, 4, edges, False, {"weighted": True}, cap=math.inf))


class Centralization(NeedsNumpy):
    """centralization_eigenvector: on a cycle the value is 0 and each side gives the rounding of its vector, over the tolerance
    of 1e-14 (4.9e-14 and 4.0e-15 on m002_cycle of seed 20261225000); a bound from the gap in place of the key H4."""
    SPEC = property(lambda self: manifest()["centralization_eigenvector"])

    def judge(self, a, b, n, edges):
        return outcome("centralization_eigenvector", [a], [b], (n, edges, False), b="graphtool")[0]

    def test_on_a_cycle_and_off_it(self):
        for n in (9, 39, 60, 134):
            ring = [(i, (i + 1) % n, 1.0) for i in range(n)]
            (k,) = compare.conditioned_of(self.SPEC, n, edges_text(ring), False)
            self.assertLess(k, 1e-12 * n)
            for off, want in ((0.9 * k, "agree"), (1.1 * k + 2.1e-14, "differs")):
                self.assertEqual(self.judge(0.0, off, n, ring), want)
                self.assertEqual(self.judge(off, 0.0, n, ring), want)
        self.assertEqual(self.judge(5.2561e-14, 4.0328e-15, 39, [(i, (i + 1) % 39, 1.0) for i in range(39)]), "agree")

    def test_it_holds_every_small_error_of_the_vector_and_little_more(self):
        """Vectors of matrices as far from A as the bound allows, for a path (all elements differ), a cycle and a star."""
        rng = np.random.default_rng(5)
        for edges, n in (([(i, i + 1, 1.0) for i in range(29)], 30), ([(i, (i + 1) % 30, 1.0) for i in range(30)], 30),
                         ([(0, i, 1.0) for i in range(1, 30)], 30)):
            a, _ = compare._eigen_matrix("eigenvector", n, edges, False, CENTRALITY)
            (k,) = compare.conditioned_bound("eigenvector_centralization", n, edges, False, {})
            size = 1e-9 / (compare.tau(n) * np.linalg.norm(a, 2))        # the same bound for a perturbation of norm 1e-9

            def value(m):
                x = np.abs(np.linalg.eigh(m)[1][:, -1])
                return float((1 - x / x.max()).sum() / (n - 2))
            worst = 0.0
            for _ in range(200):
                e = rng.normal(size=(n, n))
                e += e.T
                worst = max(worst, abs(value(a + 1e-9 * e / np.linalg.norm(e, 2)) - value(a)))
            self.assertLess(worst, 1.05 * k * size)
            self.assertGreater(worst, k * size / 200)

    def test_no_bound_without_one_vector(self):
        for n, edges in ((6, [(0, 1, 1.0), (1, 2, 1.0), (2, 0, 1.0), (3, 4, 1.0), (4, 5, 1.0), (5, 3, 1.0)]), (4, []), (2, [(0, 1, 1.0)])):
            self.assertIsNone(compare.conditioned_bound("eigenvector_centralization", n, edges, False, {}))


SIGNLESS = {"fn": "graph_eigenvectors", "kind": "signless_laplacian", "count": 2, "end": "largest"}
CENTRALITY = {"fn": "eigenvector", "mode": "in", "scale": "max", "loops": "twice"}
WEIGHTED_UNIT = {"fn": "eigenvector", "mode": "in", "weighted": True, "scale": "unit", "loops": "once"}


def signed(v):
    v = v / np.linalg.norm(v)
    big = np.abs(v).max()
    first = int(np.nonzero(np.abs(v) >= big * (1 - 1e-6))[0][0])
    return -v if v[first] < 0 else v


class EigenPath(NeedsNumpy):
    """The leading eigenvectors of m001_path of seed 20261220808 (gap 6.25e-8)."""

    graph = property(lambda self: drawn(20261220809, "path"))

    def pairs(self):
        """eig_signless_largest's values from numpy's eigh, laid out as the oracles lay them out."""
        n, edges, directed = self.graph
        m, _ = compare._eigen_matrix("eigenpairs", n, edges, directed, SIGNLESS)
        vals, vecs = np.linalg.eigh(m)
        return [float(vals[-1]), float(vals[-2]), 1.0, 1.0] + [float(x) for x in signed(vecs[:, -1])] + \
            [float(x) for x in signed(vecs[:, -2])]

    def test_the_signless_bound_holds_the_tools(self):
        n, edges, directed = self.graph
        b = compare.conditioned_bound("eigenpairs", n, edges, directed, SIGNLESS)
        self.assertEqual(len(b), 4 + 2 * n)
        self.assertEqual(b[2:4], [0.0, 0.0])                # the simple flags: exact
        for side in (DEFINITION_24, NETWORKX_24, self.pairs()[28]):
            self.assertLessEqual(abs(side - EXACT_24), b[28])
        self.assertLess(b[28], 1e-6)                        # the bound is 150 times what they left
        self.assertGreater(abs(NETWORKX_24 - EXACT_24), b[28] / 100)

    def test_the_signless_pair_agrees_under_the_bound_only(self):
        n, edges, directed = self.graph
        va, vb = self.pairs(), self.pairs()
        va[28], vb[28] = DEFINITION_24, NETWORKX_24
        spec = manifest()["eig_signless_largest"]
        o = spec["oracles"]
        self.assertEqual(triage.pair_outcome(spec, o["definition"], o["networkx"], va, vb, "g", set(),
                                             "definition", "networkx")[0], "differs")
        self.assertEqual(outcome("eig_signless_largest", va, vb, self.graph, b="networkx"), ("agree", "conditioned"))
        k = compare.conditioned_of(spec, n, edges_text(edges), directed)
        vb[28] = DEFINITION_24 + 0.95 * k[28]
        self.assertEqual(outcome("eig_signless_largest", va, vb, self.graph, b="networkx")[0], "agree")
        vb[28] = DEFINITION_24 + 1.05 * k[28]
        self.assertEqual(outcome("eig_signless_largest", va, vb, self.graph, b="networkx")[0], "differs")

    def test_a_planted_eigenvalue_or_flag_is_still_a_difference(self):
        n, edges, directed = self.graph
        k = compare.conditioned_of(manifest()["eig_signless_largest"], n, edges_text(edges), directed)
        va = self.pairs()
        self.assertLess(k[0], 2.1e-12)                              # the two sides, each within its own                       # an eigenvalue gets no wider allowance
        for i, delta in ((0, 1.01 * (2e-9 + 2e-9 * va[0]) + k[0]), (2, -1.0)):
            vb = list(va)
            vb[i] += delta
            self.assertEqual(outcome("eig_signless_largest", va, vb, self.graph, b="networkx")[0], "differs")

    def test_the_centrality_bound_holds_the_tools(self):
        n, edges, directed = self.graph
        b = compare.conditioned_bound("eigenvector", n, edges, directed, CENTRALITY)
        for side in (DEFINITION_0, PYIGRAPH_0):
            self.assertLessEqual(abs(side - EXACT_0), b[0])
        self.assertLess(b[0], 2.5e-7)
        m, _ = compare._eigen_matrix("eigenvector", n, edges, directed, CENTRALITY)
        vals, vecs = np.linalg.eigh(m)
        x = np.abs(vecs[:, -1])
        ours = [float(v) for v in x / x.max()]
        self.assertLessEqual(abs(ours[0] - EXACT_0), b[0])
        va, vb = list(ours), list(ours)
        va[0], vb[0] = DEFINITION_0, PYIGRAPH_0
        self.assertEqual(outcome("eigenvector", va, vb, self.graph, b="pyigraph"), ("agree", "conditioned"))
        vb[0] = DEFINITION_0 + 2.1 * b[0]
        self.assertEqual(outcome("eigenvector", va, vb, self.graph, b="pyigraph")[0], "differs")
        vb = [-v for v in va]
        self.assertEqual(outcome("eigenvector", va, vb, self.graph, b="pyigraph")[0], "differs")

    def test_a_digraph_read_without_direction_has_the_bound_of_its_symmetric_matrix(self):
        """graph-tool's Lanczos vector of the 129 nodes of m013_messy, seed 20261225, was 2.1e-13 off at a node of
        another component, whose eigenvalue lies 0.039 below the leading one."""
        n, edges, _ = self.graph
        both = dict(CENTRALITY, mode="all")
        und = compare.conditioned_bound("eigenvector", n, edges, False, both)
        self.assertEqual(compare.conditioned_bound("eigenvector", n, edges, True, both), und)
        self.assertEqual(manifest()["eigenvector_undirected"]["conditioned"], "eigenvector")
        m, _ = compare._eigen_matrix("eigenvector", n, edges, True, both)
        x = np.abs(np.linalg.eigh(m)[1][:, -1])
        va = [float(v) for v in x / x.max()]
        i = max(range(n), key=lambda j: und[j])
        graph = (n, edges, True)
        for share, want in ((1.9, "agree"), (2.1, "differs")):
            vb = list(va)
            vb[i] += share * und[i]
            self.assertEqual(outcome("eigenvector_undirected", va, vb, graph, b="graphtool")[0], want, share)

    def test_a_directed_graph_or_a_tie_has_no_bound(self):
        self.assertIsNone(compare.conditioned_bound("eigenvector", 3, [(0, 1, 1.0), (1, 2, 1.0), (2, 0, 1.0)],
                                                    True, CENTRALITY))
        # two identical triangles: the leading eigenvalue is double, the vector not unique
        tri = [(0, 1, 1.0), (1, 2, 1.0), (2, 0, 1.0), (3, 4, 1.0), (4, 5, 1.0), (5, 3, 1.0)]
        self.assertIsNone(compare.conditioned_bound("eigenvector", 6, tri, False, CENTRALITY))
        b = compare.conditioned_bound("eigenpairs", 6, tri, False, SIGNLESS)
        self.assertEqual(b[4:], [0.0] * 12)                 # each vector: the flat tolerance alone


class EigenPower(NeedsNumpy):
    """eigenvector_weighted_networkx on m013_messy of seed 20261220808: rustworkx's power iteration
    against the dense definition at node 7, whose exact value is 0."""

    graph = property(lambda self: drawn(20261220821, "messy"))

    def power(self, tol):
        """rustworkx's (and NetworkX's) rule: x <- (x + A x) / ||.||_2 from all ones, until the
        change per step has 1-norm below n tol."""
        n, edges, directed = self.graph
        m, _ = compare._eigen_matrix("eigenvector", n, edges, directed, WEIGHTED_UNIT)
        x = np.ones(n)
        for _ in range(10 ** 6):
            last = x
            x = last + m @ last
            x = x / np.linalg.norm(x)
            if np.abs(x - last).sum() < n * tol:
                return x
        raise AssertionError("no convergence")

    def test_the_stopping_rule_explains_rustworkx(self):
        n, edges, directed = self.graph
        x = self.power(1e-14)
        self.assertAlmostEqual(x[7] / RUSTWORKX_7, 1.0, delta=1e-9)
        dense = compare.conditioned_bound("eigenvector", n, edges, directed, WEIGHTED_UNIT)
        power = compare.conditioned_bound("eigenvector", n, edges, directed, WEIGHTED_UNIT, 1e-14)
        self.assertLess(dense[7], RUSTWORKX_7 / 50)         # a dense solver's allowance would not hold it
        self.assertLessEqual(RUSTWORKX_7, power[7])
        self.assertGreater(RUSTWORKX_7, power[7] / 3)       # and the stopping rule's is tight
        m, _ = compare._eigen_matrix("eigenvector", n, edges, directed, WEIGHTED_UNIT)
        vals, vecs = np.linalg.eigh(m)
        exact = np.abs(vecs[:, -1])
        self.assertTrue(all(abs(x[i] - exact[i]) <= power[i] for i in range(n)))

    def test_the_pair_and_a_planted_fault(self):
        n, edges, directed = self.graph
        m, _ = compare._eigen_matrix("eigenvector", n, edges, directed, WEIGHTED_UNIT)
        vals, vecs = np.linalg.eigh(m)
        dense = [float(v) if abs(v) >= 1e-13 else 0.0 for v in np.abs(vecs[:, -1])]
        rx = [float(v) for v in self.power(1e-14)]
        e = "eigenvector_weighted_networkx"
        self.assertEqual(outcome(e, dense, rx, self.graph, b="rustworkx"), ("agree", "conditioned"))
        # the same difference between two dense sides is a disagreement: the allowance is the rule's
        o = manifest()[e]["oracles"]
        two_dense = compare.conditioned_of(manifest()[e], n, edges_text(edges), directed, (o["definition"], o["networkx"]))
        self.assertLess(two_dense[7], RUSTWORKX_7 / 25)
        k = compare.conditioned_of(manifest()[e], n, edges_text(edges), directed,
                                   (manifest()[e]["oracles"]["definition"], manifest()[e]["oracles"]["rustworkx"]))
        planted = list(rx)
        planted[7] = 1.05 * k[7]
        self.assertEqual(outcome(e, dense, planted, self.graph, b="rustworkx")[0], "differs")
        planted[7] = 0.95 * k[7]
        self.assertEqual(outcome(e, dense, planted, self.graph, b="rustworkx")[0], "agree")



class PageRankPower(NeedsNumpy):
    """walks_ppr_push on m007_gnm of seed 20261221808 (graph seed 20261221815, gnm; 111 nodes,
    directed): node 20 is not reachable from the restart nodes 0 and n - 1, so its exact value is
    0, which python-igraph gave; NetworkX's pagerank (tol 1e-14) stops with 1.2647446226710707e-12
    there (deep fuzz of seed 20261221808)."""

    graph = property(lambda self: drawn(20261221815, "gnm"))

    def networkx(self, graph=None):
        """NetworkX's documented iteration: x <- d (x M + dangling mass p) + (1 - d) p from the
        uniform vector, until the change has 1-norm below n tol."""
        n, edges, directed = graph or self.graph
        arcs = [(a, b) for a, b, _w in edges] + ([] if directed else [(b, a) for a, b, _w in edges if a != b])
        out = np.zeros(n)
        for a, _b in arcs:
            out[a] += 1
        m = np.zeros((n, n))
        for a, b in arcs:
            m[a, b] += 1 / out[a]
        p = np.zeros(n)
        p[0], p[n - 1] = 2 / 3, 1 / 3
        x = np.full(n, 1 / n)
        for _ in range(100000):
            last = x
            x = 0.85 * (x @ m + x[out == 0].sum() * p) + 0.15 * p
            if np.abs(x - last).sum() < n * 1e-14:
                return x
        raise AssertionError("no convergence")

    def reached(self):
        n, edges, _ = self.graph
        nbrs = defaultdict(set)
        for a, b, _w in edges:
            nbrs[a].add(b)
        seen, stack = {0, n - 1}, [0, n - 1]
        while stack:
            for w in nbrs[stack.pop()]:
                if w not in seen:
                    seen.add(w)
                    stack.append(w)
        return seen

    def test_the_stopping_rule_explains_networkx(self):
        n, edges, directed = self.graph
        self.assertTrue(directed)
        self.assertNotIn(20, self.reached())
        x = self.networkx()
        self.assertAlmostEqual(x[20] / NETWORKX_PPR_20, 1.0, delta=1e-6)
        params = manifest()["walks_ppr_push"]["params"]
        b = compare.conditioned_bound("pagerank", n, edges, directed, params, 1e-14)
        self.assertLessEqual(NETWORKX_PPR_20, b[20])
        self.assertGreater(NETWORKX_PPR_20, b[20] / 6)
        # PRPACK has no documented rule: nothing beyond the flat tolerance
        self.assertEqual(compare.conditioned_bound("pagerank", n, edges, directed, params), [0.0] * n)
        # the same rule given as the threshold on the step itself
        self.assertEqual(compare.conditioned_bound("pagerank", n, edges, directed, params, power_step=n * 1e-14), b)

    def test_the_pair_and_a_planted_fault(self):
        n, edges, directed = self.graph
        nx_ = [float(v) for v in self.networkx()]
        reach = self.reached()
        ig = [v if i in reach else 0.0 for i, v in enumerate(nx_)]
        e = "walks_ppr_push"
        spec = manifest()[e]
        o = spec["oracles"]
        self.assertEqual(triage.pair_outcome(spec, o["networkx"], o["pyigraph"], nx_, ig, "g", set(),
                                             "networkx", "pyigraph")[0], "differs")
        self.assertEqual(outcome(e, nx_, ig, self.graph, a="networkx", b="pyigraph"), ("agree", "conditioned"))
        k = compare.conditioned_of(spec, n, edges_text(edges), directed, (o["networkx"], o["pyigraph"]))
        planted = list(ig)
        planted[20] = nx_[20] + 1.05 * k[20]
        self.assertEqual(outcome(e, nx_, planted, self.graph, a="networkx", b="pyigraph")[0], "differs")

    def test_an_undirected_graph_without_zero_weights(self):
        """m005_gnp_sparse of seed 20261222202 (graph seed 20261222207; 79 nodes, undirected,
        disconnected, fractional weights, none 0): NetworkX left 1.0215962400525764e-12 at node 19,
        outside the restart nodes' component, where python-igraph gave 0."""
        graph = drawn(20261222207, "gnp_sparse")
        n, edges, directed = graph
        self.assertFalse(directed)
        self.assertTrue(all(w != 0 for _a, _b, w in edges))
        x = [float(v) for v in self.networkx(graph)]
        self.assertAlmostEqual(x[19] / 1.0215962400525764e-12, 1.0, delta=1e-6)
        ig = list(x)
        ig[19] = 0.0
        e = "walks_ppr_push"
        self.assertEqual(outcome(e, x, ig, graph, a="networkx", b="pyigraph"), ("agree", "conditioned"))
        o = manifest()[e]["oracles"]
        k = compare.conditioned_of(manifest()[e], n, edges_text(edges), directed, (o["networkx"], o["pyigraph"]))
        ig[19] = x[19] - 1.05 * k[19]
        self.assertEqual(outcome(e, x, ig, graph, a="networkx", b="pyigraph")[0], "differs")

    def test_a_push_candidate_and_negative_weights(self):
        n, edges, directed = self.graph
        params = manifest()["walks_ppr_push"]["params"]
        cand = compare.conditioned_bound("pagerank", n, edges, directed, params, None, True)
        out = defaultdict(int)
        for a, _b, _w in edges:
            out[a] += 1
        push = params["eps"] * sum(max(out[v], 1) for v in range(n))
        self.assertAlmostEqual(cand[0], push + compare.tau(n) * 1.85 / 0.15, delta=1e-18)
        weighted = dict(manifest()["walks_ppr_push_weighted"]["params"])
        self.assertIsNone(compare.conditioned_bound("pagerank", 2, [(0, 1, -1.0)], True, weighted, 1e-14))


if __name__ == "__main__":
    unittest.main()


# ---- HITS (conditioned: hits) -------------------------------------------------------------------

# A path of 24 nodes with the edges 4-5 and 18-19 doubled and a loop at 11 (undirected, loops once):
# each doubled edge holds a localized state of A near 2.5, so A^T A = A^2 has its two largest
# eigenvalues 1.96e-3 apart at 6.2493 (relative gap 3.1e-4): unique and determined, but slow for a
# power iteration. Its hubs (= authorities: A is symmetric), sum 1, by inverse iteration at 50 digits
# (mpmath):
HITS_PATH = (24, [(i, i + 1) for i in range(23)] + [(4, 5), (18, 19), (11, 11)])
HITS_EXACT = [0.0072802896600331008106, 0.018199648723497512912, 0.038216143741106968987,
              0.077335065433970864412, 0.15511009609707073638, 0.15520863116230965827,
              0.077778458672187135114, 0.039226026274443855714, 0.020280812641245217984,
              0.011473009496620859804, 0.0084000163354003782334, 0.0095257905120085595768,
              0.0058872623061325531954, 0.005191495601331770311, 0.0070907098221620132238,
              0.012534231531758072274, 0.024243017481202713648, 0.048069731051990665256,
              0.0959242094056534663, 0.095863311386252124292, 0.047795698960391131163,
              0.023618875750955668888, 0.01124800149443010003, 0.0044994664578448732155]
HITS_PARAMS = {"fn": "hits", "which": "hubs", "loops": "once", "scale": "sum"}


class HitsPower(NeedsNumpy):
    """hits_hubs_networkx and hits_authorities_networkx (manifest `conditioned: hits`): the dense SVD
    of the definition oracle against the power iterations of NetworkX and rustworkx (tol 1e-13),
    which stop when the 1-norm of their step falls below tol (both sources read; `power_step`)."""

    graph = property(lambda self: (HITS_PATH[0], [(a, b, 1.0) for a, b in HITS_PATH[1]], False))

    def matrix(self):
        from runner import hits_spectrum
        n, edges, directed = self.graph
        return hits_spectrum.hits_matrix(n, directed, [(a, b) for a, b, _w in edges], "once")

    def networkx(self):
        """NetworkX's _hits_power_iteration: h from 1/n, a = A^T h, h = A a, h /= max(h), until the
        1-norm of the step of h is below tol; hubs h, authorities A^T h_{k-1}, each to sum 1."""
        a = self.matrix()
        h = np.full(len(a), 1.0 / len(a))
        for _ in range(200000):
            last = h
            au = last @ a
            h = a @ au
            h = h / h.max()
            if np.abs(h - last).sum() < 1e-13:
                return h / h.sum(), au / au.sum()
        raise AssertionError("no convergence")

    def rustworkx(self):
        """rustworkx's hits (src/link_analysis.rs): a from 1/n, new = A^T (A a), new /= max(new), until
        the 1-norm of the step is below tol, returning the last a (not new) and hubs A a."""
        m = self.matrix()
        a = np.full(len(m), 1.0 / len(m))
        for _ in range(1000000):
            new = m.T @ (m @ a)
            new = new / new.max()
            if np.abs(new - a).sum() < 1e-13:
                h = m @ a
                return h / h.sum(), a / a.sum()
            a = new
        raise AssertionError("no convergence")

    def dense(self):
        from runner import hits_spectrum
        sp = hits_spectrum.classify(self.matrix())
        self.assertEqual(sp.cls, "unique")
        x = np.abs(hits_spectrum.basis(sp, "hubs")[:, 0])
        return x / x.sum()

    def test_the_bounds_hold_every_side(self):
        n, edges, directed = self.graph
        exact = np.array(HITS_EXACT)
        dense = compare.conditioned_bound("hits", n, edges, directed, HITS_PARAMS)
        power = compare.conditioned_bound("hits", n, edges, directed, HITS_PARAMS, power_step=1e-13)
        graphblas = compare.conditioned_bound("hits", n, edges, directed, HITS_PARAMS, power_tol=1e-13)
        self.assertTrue(all(b <= c for b, c in zip(power, graphblas)))     # n tol is looser than tol
        worst = 0.0
        for x, b in [(self.dense(), dense)] + [(v, power) for v in self.networkx() + self.rustworkx()]:
            err = np.abs(x - exact)
            self.assertTrue((err <= np.array(b)).all())
            worst = max(worst, float((err / np.array(b)).max()))
        self.assertGreater(worst, 0.01)                    # not vacuous: the power sides use 5% of theirs
        # the power iterations leave 6.8e-12 at node 19 (relative 7.1e-11), past the pair tolerance
        hubs, _ = self.networkx()
        self.assertGreater(abs(hubs[19] - exact[19]) / exact[19], 4e-11)

    def test_the_tools_agree_under_the_bound_only_and_a_planted_fault(self):
        try:
            import networkx as nx
            import rustworkx as rx
        except ImportError:                                 # pragma: no cover
            nx = rx = None
        n, edges, directed = self.graph
        nxh, nxa = self.networkx()
        rxh, rxa = self.rustworkx()
        if nx is not None:
            # the replays are the tools' own iterations (the sparse products round alike to 1e-15)
            g = nx.Graph()
            g.add_nodes_from(range(n))
            for a, b, _w in edges:
                if g.has_edge(a, b):
                    g[a][b]["weight"] += 1.0
                else:
                    g.add_edge(a, b, weight=1.0)
            h, au = nx.hits(g, max_iter=200000, tol=1e-13, normalized=True)
            self.assertLess(max(abs(h[i] - nxh[i]) for i in range(n)), 1e-15)
            self.assertLess(max(abs(au[i] - nxa[i]) for i in range(n)), 1e-15)
            d = rx.PyDiGraph()
            d.add_nodes_from(range(n))
            d.add_edges_from([(a, b, 1.0) for a, b, _w in edges] + [(b, a, 1.0) for a, b, _w in edges if a != b])
            h, au = rx.hits(d, weight_fn=float, max_iter=1000000, tol=1e-13)
            self.assertLess(max(abs(h[i] - rxh[i]) for i in range(n)), 1e-15)
            self.assertLess(max(abs(au[i] - rxa[i]) for i in range(n)), 1e-15)
        dense = [float(v) for v in self.dense()]
        for e, nxv, rxv in (("hits_hubs_networkx", nxh, rxh), ("hits_authorities_networkx", nxa, rxa)):
            spec = manifest()[e]
            self.assertEqual(spec["conditioned"], "hits")
            nxv, rxv = [float(v) for v in nxv], [float(v) for v in rxv]
            self.assertEqual(outcome(e, dense, nxv, self.graph, b="networkx"), ("agree", "conditioned"))
            self.assertEqual(outcome(e, dense, rxv, self.graph, b="rustworkx"), ("agree", "conditioned"))
            o = spec["oracles"]
            k = compare.conditioned_of(spec, n, edges_text(edges), directed, (o["definition"], o["networkx"]))
            planted = list(dense)
            planted[19] = nxv[19] + 1.05 * k[19]
            self.assertEqual(outcome(e, planted, nxv, self.graph, b="networkx")[0], "differs")
            planted[19] = nxv[19] + 0.95 * k[19]
            self.assertEqual(outcome(e, planted, nxv, self.graph, b="networkx")[0], "agree")
            # the allowance is the stopping rule's: two dense sides get far less
            two_dense = compare.conditioned_of(spec, n, edges_text(edges), directed, (o["definition"], o["sknetwork"]))
            self.assertGreater(k[19], 5 * two_dense[19])

    def test_the_residue_of_h9_on_exact_zeros(self):
        """The two graphs of H9's retired cases, with the values of the hosted fuzz run 50747259911
        (seed 20261221): rustworkx's and NetworkX's residue on exact zeros is what their stopping
        rule leaves on the graph's gap, so each agrees within the entry's pair tolerance or under the bound of the graph (neither side's
        tolerance for the committed fixtures is read on a fuzz graph), and a fault 1.05 times the bound on the exact zero where rustworkx's residue is largest does not."""
        hubs = (8, [(6, 5), (5, 3), (2, 1), (0, 6), (1, 3), (6, 2), (1, 5), (3, 0), (7, 1), (7, 4), (0, 4),
                    (5, 7), (4, 7)], [0, 0.34729635533386072, 0, 0, 0.12061475842818321, 0.30540728933227862,
                                      0.22668159690567749, 0],
                {"networkx": [1.3166833434249977e-13, 0.34729635533373254, 7.3070412881769118e-14,
                              5.7573507905569706e-186, 0.12061475842813872, 0.30540728933216593,
                              0.22668159690559384, 1.6418772738054932e-13],
                 "rustworkx": [1.3732745556555389e-13, 0.34729635533372705, 7.621098822497125e-14,
                               1.0820280106324431e-185, 0.12061475842813681, 0.3054072893321611,
                               0.22668159690559023, 1.7124453612066247e-13]})
        auth = (5, [(2, 3), (2, 3), (4, 4), (1, 2), (3, 4), (0, 1)], [0, 0, 0, 1, 0],
                {"networkx": [0, 1.6155871338925403e-27, 1.6155871338925403e-27, 0.99999999999994316,
                              5.6843418860804784e-14],
                 "rustworkx": [0, 1.2924697071139588e-26, 1.2924697071139588e-26, 0.99999999999988631,
                               1.1368683772160311e-13]})
        for e, (n, arcs, exact, tools) in (("hits_hubs_networkx", hubs), ("hits_authorities_networkx", auth)):
            graph = (n, [(a, b, 1.0) for a, b in arcs], True)
            for tool, got in tools.items():
                # NetworkX's 5.7e-14 on the authorities graph is inside the entry's pair tolerance (1e-13)
                flat = (e, tool) == ("hits_authorities_networkx", "networkx")
                self.assertEqual(outcome(e, exact, got, graph, b=tool), ("agree", "" if flat else "conditioned"),
                                 (e, tool))
            spec = manifest()[e]
            o = spec["oracles"]
            k = compare.conditioned_of(spec, n, edges_text(graph[1]), True, (o["definition"], o["rustworkx"]))
            i = max((j for j in range(n) if exact[j] == 0), key=lambda j: abs(tools["rustworkx"][j]))
            planted = list(exact)
            planted[i] = exact[i] + 1.05 * k[i]
            self.assertEqual(outcome(e, exact, planted, graph, b="rustworkx")[0], "differs")
            self.assertLess(abs(tools["rustworkx"][i] - exact[i]), k[i])

    def test_igraph_arpack_on_a_slowly_separating_path(self):
        """hits_hubs and hits_authorities (scale max, loops twice): m001_path of seed 20261220808
        (graph seed 20261220809; 112 nodes, doubled edges and loops), fuzz run 51004412274: R igraph
        and python-igraph (ARPACK) came out 4.3e-8 from the definition, past the pair tolerance, and
        within 0.02 of the bound of two exact vectors of perturbed matrices."""
        from runner import hits_spectrum
        n, edges, directed = drawn(20261220809, "path")
        self.assertEqual((n, len(edges)), (112, 113))
        params = {"fn": "hits", "which": "hubs", "loops": "twice", "scale": "max"}
        a = hits_spectrum.hits_matrix(n, directed, [(f, t) for f, t, _w in edges], "twice")
        sp = hits_spectrum.classify(a)
        self.assertEqual(sp.cls, "unique")
        x = np.abs(hits_spectrum.basis(sp, "hubs")[:, 0])
        x = [float(v) for v in x / x.max()]
        graph = (n, edges, directed)
        side = compare.conditioned_bound("hits", n, edges, directed, params)
        # this machine's SVD and the hosted definition's differ by 1.1e-8 at node 2: each is
        # within its own bound of the exact vector, which is all a dense SVD promises here
        hosted = {2: 0.4142135821995072, 0: 0.1715728698902915}
        for i, v in hosted.items():
            self.assertLess(abs(x[i] - v), 2 * side[i])
        for e in ("hits_hubs", "hits_authorities"):
            spec = manifest()[e]
            self.assertEqual(spec["conditioned"], "hits")
            o = spec["oracles"]
            k = compare.conditioned_of(spec, n, edges_text(edges), directed, (o["definition"], o["igraph"]))
            for tool, i, got in (("igraph", 2, 0.4142135997313704), ("pyigraph", 0, 0.1715728695798968)):
                d = list(x)
                d[i] = hosted[i]
                y = list(d)
                y[i] = got
                self.assertEqual(outcome(e, d, y, graph, b=tool)[0], "agree", (e, tool))
                self.assertLess(abs(got - hosted[i]), 0.05 * k[i])
                y[i] = d[i] + 1.05 * k[i]
                self.assertEqual(outcome(e, d, y, graph, b=tool)[0], "differs", (e, tool))
        # the undirected graph's hubs are its authorities: one bound serves both
        self.assertEqual(compare.conditioned_bound("hits", n, edges, directed, params),
                         compare.conditioned_bound("hits", n, edges, directed, dict(params, which="authorities")))

    def test_a_power_side_on_a_repeated_singular_value(self):
        """s096_sbm of seed 20261224808 (deep; 10 nodes, 7 edges, two isomorphic blocks reach
        sigma_1 = sqrt 3, the next singular value (1 + sqrt 5) / 2): no unique answer, so each side
        is judged by the subspace property. rustworkx's power iteration leaves 6.0e-14 on nodes
        outside the leading subspace, over the entry's abs 5e-14 but within what its stopping rule
        allows there (residual over the gap below the cluster, 6.3e-13), and a value 1e-9 off it
        still fails."""
        from runner import hits_spectrum
        n, arcs = 10, [(0, 7), (0, 9), (1, 4), (1, 8), (2, 9), (3, 8), (6, 7)]
        rx_hubs = [0.24999999999995168, 5.9744154971166726e-14, 0.12499999999997584, 3.6923918401322027e-14,
                   3.6923918401322027e-14, 0, 0.12499999999997584, 0.24999999999995162, 5.9744154971166726e-14,
                   0.24999999999995162]
        nx_hubs = [0.28571428571423463, 5.5238899069994381e-14, 0.14285714285711731, 3.4139517126381492e-14,
                   3.4139517126381492e-14, 0, 0.14285714285711731, 0.214285714285676, 5.5238899069994381e-14,
                   0.214285714285676]
        e = "hits_hubs_networkx"
        spec = manifest()[e]
        sp = hits_spectrum.spectrum_of(n, False, arcs, spec["params"])
        self.assertEqual((sp.cls, sp.multiplicity), ("not_unique", 2))
        o = spec["oracles"]
        self.assertTrue(compare.subspace_valid(spec, o["rustworkx"], sp, rx_hubs)[0])
        self.assertTrue(compare.subspace_valid(spec, o["networkx"], sp, nx_hubs)[0])
        rel, abs_ = compare.tolerance(spec, o["rustworkx"])
        ok, why = hits_spectrum.subspace_check(sp, rx_hubs, "hubs", "sum", rel, abs_)      # no allowance
        self.assertFalse(ok)
        self.assertIn("index 1", why)
        planted = list(rx_hubs)
        planted[1] += 1e-9
        planted[0] -= 1e-9
        self.assertFalse(compare.subspace_valid(spec, o["rustworkx"], sp, planted)[0])
        self.assertEqual(compare.power_residual(o["definition"], sp), 0.0)
        r = compare.power_residual(o["rustworkx"], sp)
        self.assertLess(r / (sp.sigma1 ** 2 - sp.next ** 2) * float(np.linalg.norm(rx_hubs)), 7e-13)

    def test_a_tie_or_an_undetermined_vector_has_no_bound(self):
        n, edges, directed = self.graph
        self.assertIsNone(compare.conditioned_bound("hits", 10, [(i, i + 1, 1.0) for i in range(9)], False,
                                                    HITS_PARAMS))       # path10: a tie
        far = [(i, i + 1, 1.0) for i in range(59)] + [(10, 11, 1.0), (45, 46, 1.0), (30, 30, 1.0)]
        self.assertIsNone(compare.conditioned_bound("hits", 60, far, False, HITS_PARAMS))
        self.assertIsNone(compare.conditioned_bound("hits", n, edges, directed, dict(HITS_PARAMS, fn="eigenvector")))


# ---- Group betweenness (conditioned: group_endpoints) -------------------------------------------

# m011_bipartite of seed 20261223303 (graph seed 20261223314, bipartite; 163 nodes, connected):
# NetworkX's group_betweenness_centrality of nodes 0, 1, 2 unnormalized (deep fuzz of the seed).
GROUP_NETWORKX, GROUP_EXACT = 0.05625000000037517, Fraction(9, 160)


class GroupEndpoints(NeedsNumpy):
    """group_betweenness_raw: NetworkX sums the path betweenness of the members with their endpoints
    (966 here) and subtracts them, so its rounding is relative to 966, not to the value 0.05625."""

    graph = property(lambda self: drawn(20261223314, "bipartite"))

    def exact(self):
        """Sum over pairs of non-members of the share of shortest paths through a member, in
        rationals (paths counted by breadth-first search with and without the group)."""
        n, edges, _ = self.graph
        nbrs = defaultdict(set)
        for a, b, _w in edges:
            if a != b:
                nbrs[a].add(b)
                nbrs[b].add(a)
        group = set(compare.group_members(n))

        def counts(s, avoid):
            dist, sig, order = {s: 0}, {s: 1}, [s]
            for u in order:
                for w in nbrs[u] - avoid:
                    if w not in dist:
                        dist[w], sig[w] = dist[u] + 1, 0
                        order.append(w)
                    if dist[w] == dist[u] + 1:
                        sig[w] += sig[u]
            return dist, sig
        total = Fraction(0)
        for s in range(n):
            if s in group:
                continue
            d, sg = counts(s, set())
            d2, sg2 = counts(s, group)
            for t in d:
                if t > s and t not in group:
                    kept = sg2[t] if d2.get(t) == d[t] else 0
                    total += Fraction(sg[t] - kept, sg[t])
        return total

    def test_the_bound_holds_networkx_and_a_planted_fault(self):
        n, edges, directed = self.graph
        self.assertEqual(self.exact(), GROUP_EXACT)
        e = "group_betweenness_raw"
        spec = manifest()[e]
        b = compare.conditioned_bound("group_endpoints", n, edges, directed, spec["params"])
        err = abs(Fraction(GROUP_NETWORKX) - GROUP_EXACT)
        self.assertLessEqual(err, b[0])
        self.assertGreater(err, b[0] / 50)                  # 0.043 of it
        self.assertAlmostEqual(b[0], 163 * 2.0 ** -53 * 966 / 2, delta=1e-20)   # TAU X / 2, X = 966
        ex = float(GROUP_EXACT)
        self.assertEqual(outcome(e, [ex], [GROUP_NETWORKX], self.graph, b="networkx"), ("agree", "conditioned"))
        k = compare.conditioned_of(spec, n, edges_text(edges), directed)
        self.assertEqual(outcome(e, [ex], [ex + 1.05 * k[0]], self.graph, b="networkx")[0], "differs")
        self.assertEqual(outcome(e, [ex], [ex + 0.95 * k[0]], self.graph, b="networkx")[0], "agree")
        try:
            import networkx as nx
        except ImportError:                                 # pragma: no cover
            return
        g = nx.Graph()
        g.add_nodes_from(range(n))
        g.add_edges_from((a, b_) for a, b_, _w in edges if a != b_)
        self.assertEqual(nx.group_betweenness_centrality(g, [0, 1, 2], normalized=False), GROUP_NETWORKX)

    def test_the_endpoint_count_on_disconnected_and_directed_graphs(self):
        # nodes 0, 1, 2 with 0 -> 3 -> 4 and 5 isolated: NetworkX's count of the reachable pairs
        # (u, v), u != v, with u or v in the group, as its source counts them
        arcs = [(0, 3, 1.0), (3, 4, 1.0), (1, 0, 1.0)]
        raw = {"fn": "group", "measure": "betweenness", "normalized": False}
        b = compare.conditioned_bound("group_endpoints", 6, arcs, True, raw)
        pairs = {(0, 3), (0, 4), (1, 0), (1, 3), (1, 4)}            # from 0 and 1; into 0: (1, 0)
        self.assertEqual(b, [compare.tau(6) * len(pairs)])
        b = compare.conditioned_bound("group_endpoints", 6, arcs, False, raw)
        # undirected: from 0, 1 to {0, 1, 3, 4} less itself, 1 for a member and 2 otherwise
        self.assertEqual(b, [compare.tau(6) * (1 + 2 + 2 + 1 + 2 + 2) / 2])
        self.assertIsNone(compare.conditioned_bound("group_endpoints", 6, arcs, True, dict(raw, weighted=True)))


# ---- Degree assortativity (conditioned: assortativity) --------------------------------------------

# l003_clique of seed 20261221 (graph seed 20261224, clique, large tier; 400 nodes, 79802 edges
# with parallel ones): igraph's assortativity_degree(directed = TRUE) (fuzz run 50747259911) and
# the exact coefficient (the definition oracle's rationals).
ASSORT_IGRAPH, ASSORT_EXACT = -2.5064747592053278e-05, -2.506265664160401e-05


class Assortativity(unittest.TestCase):
    """assortativity_degree: the degrees are nearly equal, so the numerator Exy - Ex Ey is 1.3e12
    times smaller than its terms, and the formula evaluated with means in double precision moves it
    by 8.3e-5 (relative); igraph's value is exactly that evaluation."""

    @functools.lru_cache(maxsize=None)
    def sums(self):
        g = generators.draw(20261224, "large", "clique")
        deg = [0] * g.n
        for a, b in g.edges:
            deg[a] += 1
            deg[b] += 1
        pairs = [p for a, b in g.edges for p in (((deg[a], deg[b]), (deg[b], deg[a])) if a != b
                                                   else ((deg[a], deg[a]), (deg[a], deg[a])))]
        m = len(pairs)
        return g, m, (sum(x for x, _ in pairs), sum(y for _, y in pairs), sum(x * y for x, y in pairs),
                      sum(x * x for x, _ in pairs), sum(y * y for _, y in pairs))

    def test_igraph_is_the_formula_with_means_and_within_the_bound(self):
        g, m, (sx, sy, sxy, sxx, syy) = self.sums()
        self.assertLess(max(sx, sy, sxy, sxx, syy), 2 ** 53)              # the sums are exact
        ex, ey = sx / m, sy / m
        r = (sxy / m - ex * ey) / math.sqrt((sxx / m - ex * ex) * (syy / m - ey * ey))
        self.assertEqual(r, ASSORT_IGRAPH)                                 # bit for bit
        exact = (Fraction(sxy, m) - Fraction(sx, m) * Fraction(sy, m))
        var = Fraction(sxx, m) - Fraction(sx, m) ** 2
        self.assertEqual(float(exact) / float(var), ASSORT_EXACT)          # x and y have one law here
        edges = [(a, b, 1.0) for a, b in g.edges]
        e = "assortativity_degree"
        spec = manifest()[e]
        b = compare.conditioned_bound("assortativity", g.n, edges, False, spec["params"])
        err = abs(ASSORT_IGRAPH - ASSORT_EXACT)
        self.assertLessEqual(err, b[0])
        self.assertGreater(err, b[0] / 10)                                 # 0.15 of it
        graph = (g.n, edges, False)
        self.assertEqual(outcome(e, [ASSORT_EXACT], [ASSORT_IGRAPH], graph), ("agree", "conditioned"))
        k = compare.conditioned_of(spec, g.n, edges_text(edges), False)
        self.assertEqual(outcome(e, [ASSORT_EXACT], [ASSORT_EXACT + 1.05 * k[0]], graph)[0], "differs")
        self.assertEqual(outcome(e, [ASSORT_EXACT], [ASSORT_EXACT - 0.95 * k[0]], graph)[0], "agree")
        self.assertEqual(outcome(e, [ASSORT_EXACT], [-ASSORT_EXACT], graph)[0], "differs")   # a sign flip

    def test_the_h1_graph(self):
        """The saved case of H1 (127 nodes, 16004 arcs): igraph 7.5e-8 and, directions ignored,
        1.15e-6 (relative) from the exact value, each within its bound."""
        case = ROOT / "fuzz" / "cases" / "assort_degree--networkx--03d6e530"
        import json
        meta = json.loads((case / "meta.json").read_text())
        edges = compare.weighted_edges((case / "edges.csv").read_text())
        exact = -1.2498437695288088e-4
        for e, tool in (("assortativity_degree", -1.2498438631080997e-4),
                        ("assortativity_degree_undirected", -1.2498424250323803e-4)):
            b = compare.conditioned_bound("assortativity", meta["n"], edges, True, manifest()[e]["params"])
            self.assertLessEqual(abs(tool - exact), b[0])
            self.assertEqual(outcome(e, [exact], [tool], (meta["n"], edges, True)), ("agree", "conditioned"))

    def test_no_bound_where_a_variance_vanishes_or_the_sums_are_inexact(self):
        star = [(0, i, 1.0) for i in range(1, 6)]               # every arc joins degrees 5 and 1
        p = {"fn": "assortativity_degree", "directed": True, "loops": "twice"}
        self.assertIsNone(compare.conditioned_bound("assortativity", 6, star, True, p))
        self.assertIsNone(compare.conditioned_bound("assortativity", 6, star, False, dict(p, weighted=True)))


class ModularityMatrix(unittest.TestCase):
    """gm_modularity_weighted: A - k_out k_in' / m where one arc holds nearly the whole weight, as
    on s129_power_law of seed 20261224777, whose edges are these."""
    N = 5
    EDGES = [(0, 3, 0.0731004), (2, 3, 0.000139265), (2, 0, 207690.0), (4, 2, 0.231423), (1, 0, 0.000850891),
             (1, 4, 0.000129734)]

    def exact(self, edges, n, directed=True):
        from fractions import Fraction as F
        a = [[F(0)] * n for _ in range(n)]
        for u, v, w in edges:
            a[u][v] += F(w)
            if not directed and u != v:
                a[v][u] += F(w)
        out, into = [sum(r) for r in a], [sum(c) for c in zip(*a)]
        return [a[i][j] - out[i] * into[j] / sum(out) for i in range(n) for j in range(n)]

    def rounded(self, edges, n, directed=True):
        """The formula in double precision, the sums taken in edge order."""
        a = [[0.0] * n for _ in range(n)]
        out, into, m = [0.0] * n, [0.0] * n, 0.0
        for u, v, w in edges:
            for i, j in ((u, v),) if directed or u == v else ((u, v), (v, u)):
                a[i][j] += w
                out[i] += w
                into[j] += w
                m += w
        return [a[i][j] - out[i] * into[j] / m for i in range(n) for j in range(n)]

    def bound(self, edges, n, directed=True):
        return compare.conditioned_bound("modularity_matrix", n, edges, directed, {"weighted": True})

    def off(self, got, want):
        from fractions import Fraction as F
        return [abs(float(F(x) - y)) for x, y in zip(got, want)]

    def test_the_dominant_arc(self):
        x, b = self.exact(self.EDGES, self.N), self.bound(self.EDGES, self.N)
        got = self.rounded(self.EDGES, self.N)
        cell = 2 * self.N
        self.assertAlmostEqual(float(x[cell]), 0.30465268566272974, delta=1e-15)
        self.assertGreater(self.off(got, x)[cell], 2e-12 * float(x[cell]))        # outside the flat tolerance
        self.assertTrue(all(e <= z for e, z in zip(self.off(got, x), b)))
        self.assertTrue(compare.agree(got, [float(t) for t in x], 2e-12, 2e-12, cond=[2 * z for z in b]))

    def test_plant_a_fault_above_the_bound_in_every_cell(self):
        x, b = [float(t) for t in self.exact(self.EDGES, self.N)], self.bound(self.EDGES, self.N)
        self.assertLess(max(b), 1e-9)              # 207690 is a term of the cell: the bound is 1e-15 of it
        for k in range(len(x)):
            bad = list(x)
            bad[k] += 1.01 * (2 * b[k] + 2e-12 + 2e-12 * abs(x[k]))
            self.assertFalse(compare.agree(bad, x, 2e-12, 2e-12, cond=[2 * z for z in b]), k)

    def test_random_graphs_stay_within_it(self):
        import random
        r = random.Random(5)
        for directed in (True, False):
            for _ in range(60):
                n = r.randint(2, 9)
                edges = [(r.randrange(n), r.randrange(n), 10 ** r.uniform(-6, 6)) for _ in range(r.randint(1, 30))]
                b = self.bound(edges, n, directed)
                if b is None:                      # one edge between two nodes: every cell cancels to 0
                    continue
                err = self.off(self.rounded(edges, n, directed), self.exact(edges, n, directed))
                self.assertTrue(all(e <= z for e, z in zip(err, b)))

    def test_no_bound_where_the_total_cancels(self):
        self.assertIsNone(self.bound([(0, 1, 1.0), (1, 2, -1.0)], 3))
        self.assertIsNone(self.bound([(0, 1, 0.1), (1, 2, 0.2), (2, 0, -0.30000000000000004)], 3))
        self.assertIsNone(self.bound([], 3))
        self.assertIsNone(compare.conditioned_bound("modularity_matrix", 5, self.EDGES, True, {}))


@unittest.skipIf(np is None, "numpy not installed")
class DirectedPowerIteration(unittest.TestCase):
    """eigenvector_weighted_networkx on digraphs, x <- (I + A') x (rustworkx, tol 1e-14). Fuzz of seed 20270105777,
    m005_gnp_sparse: 8.3e-10 for 0 at a node with a loop of 9 beside a leading eigenvalue of 9.00137."""
    PARAMS = {"fn": "eigenvector", "mode": "in", "scale": "unit", "weighted": True, "loops": "once"}

    def bound(self, n, edges, tol=1e-14, **k):
        return compare.conditioned_bound("eigenvector", n, edges, True, {**self.PARAMS, **k}, power_tol=tol)

    def iterate(self, n, edges, tol, steps=300_000):
        m, x = np.eye(n), np.ones(n) / math.sqrt(n)
        for u, v, w in edges:
            m[v, u] += w
        for _ in range(steps):
            y = m @ x
            y /= np.linalg.norm(y)
            step, x = np.abs(y - x).sum(), y
            if step < n * tol:
                val, vec = np.linalg.eig(m)
                v = np.abs(vec[:, np.argmax(val.real)].real)
                return x, v / np.linalg.norm(v)
        return None, None

    def test_a_loop_just_below_the_leading_class(self):
        edges = [(0, 0, 9.0), (1, 2, 9.0), (2, 1, 9.0), (1, 3, 0.02), (3, 2, 9.0), (0, 4, 1.0)]    # 9.0099 or so beside 9
        b = self.bound(5, edges)
        x, right = self.iterate(5, edges, 1e-14)
        self.assertLess(right[0], 1e-13)
        self.assertGreater(x[0], 5e-12)
        self.assertTrue(x[0] <= b[0] < 1e-9, (x[0], b))
        self.assertFalse(compare.agree([(float(v),) for v in x], [(0.0,) if v < 1e-13 else (float(v),) for v in right], 1e-12, 1e-13))
        self.assertEqual(self.bound(5, edges, None), [0.0] * 5)                             # a side that does not iterate
        self.assertIsNone(self.bound(5, edges, scale="max"))
        self.assertIsNone(self.bound(5, [*edges, (0, 1, -1.0)]))

    def test_the_iteration_stays_within_it(self):
        import random
        r, seen = random.Random(1), 0
        for _ in range(150):
            n = r.randint(3, 14)
            edges = [(r.randrange(n), r.randrange(n), float(r.randint(1, 9))) for _ in range(r.randint(n, 3 * n))]
            tol = 10.0 ** -r.randint(7, 13)
            b = compare.conditioned_bound("nx_power", n, edges, True, {"fn": "nxp_eigenvector", "weighted": True}, power_tol=tol)
            x, right = self.iterate(n, edges, tol, 20_000) if b else (None, None)
            if x is not None:
                seen += 1
                self.assertLessEqual((np.abs(x - right) - np.array(b)).max(), 1e-13)
        self.assertGreater(seen, 100)


class NetworkXEigenvectorFromTheUniformStart(unittest.TestCase):
    """nxp_eigenvector where I + A' is so far from symmetric that the bound from the norms has no value. Round of seed
    20270117999, m008_power_law: no cycle but one loop, so I + A' has the eigenvalue 2 once and 1 in Jordan blocks of up to
    11, and NetworkX's vector is 1.2e-5 from the definition's at node 0. The bound is what the documented iteration
    leaves: uniform start, x <- x + A'x, stopped at the first step below n tol."""

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(Path(compare.__file__).resolve().parent))
        import run
        seed, size, family = next((s, z, f) for name, s, z, f in run.plan(20270117999, 5, 1, 0) if name == "m008_power_law")
        g = run.draw(seed, size, family)
        cls.n, cls.edges = g.n, [(a, b, 1.0) for a, b in g.edges]
        cls.m = np.eye(cls.n)
        for a, b, w in cls.edges:
            cls.m[b, a] += w
        vals, vecs = np.linalg.eig(cls.m)
        v = np.abs(vecs[:, np.argmax(vals.real)].real)
        cls.right, cls.vals = v / np.linalg.norm(v), vals

    def bound(self, tol=1e-6, **k):
        return compare.conditioned_bound("nx_power", self.n, self.edges, True, {"fn": "nxp_eigenvector", **k}, power_tol=tol)

    def iterate(self, tol, x=None):
        x = np.full(self.n, self.n ** -0.5) if x is None else x
        while True:
            last, x = x, self.m @ x
            x /= np.linalg.norm(x)
            if np.abs(x - last).sum() < self.n * tol:
                return x, last

    def agree(self, x, b):
        return compare.agree([(float(v),) for v in x], [(float(v),) for v in self.right], 1e-10, 1e-12, cond=b)

    def test_the_spectrum(self):
        self.assertEqual((self.n, len(self.edges)), (43, 110))
        self.assertEqual(sorted(np.round(self.vals.real, 6)), [1.0] * 42 + [2.0])           # the leading one is simple
        p = self.m - np.eye(self.n)
        p[24, 24] = 0.0                                                                     # without the loop: no cycle
        self.assertTrue(np.linalg.matrix_power(p, 10).any())
        self.assertFalse(np.linalg.matrix_power(p, 11).any())

    def test_the_values_of_the_round(self):
        b, (x, _) = self.bound(), self.iterate(1e-6)
        self.assertAlmostEqual(self.right[0], 0.21779498695046928, delta=1e-13)
        self.assertAlmostEqual(x[0], 0.2177827942127781, delta=1e-13)
        self.assertFalse(self.agree(x, None))
        self.assertTrue(self.agree(x, b))
        self.assertLess(max(b), 1.3e-5)
        self.assertTrue(self.agree(self.iterate(1e-8)[0], b))                               # a side that goes on

    def test_wrong_vectors(self):
        b, (x, last) = self.bound(), self.iterate(1e-6)
        self.assertFalse(self.agree(last, b))                                               # stopped one step too early
        self.assertFalse(self.agree(self.iterate(1e-5)[0], b))                              # stopped at a looser rule
        self.assertFalse(self.agree(self.iterate(1e-6, np.eye(self.n)[24])[0], self.bound(1e-9)))   # another start
        moved = x.copy()
        moved[0] -= 1e-6                                                                    # one element, the 6th digit
        self.assertFalse(self.agree(moved, b))
        zero = int(np.argmin(self.right))
        moved = x.copy()
        moved[zero] += 1.3e-5                                                               # a node nothing reaches
        self.assertFalse(self.agree(moved, b))

    def test_no_bound(self):
        self.assertIsNone(self.bound(max_iter=43))                                          # the rule is met at step 44
        self.assertIsNotNone(self.bound(max_iter=44))
        self.assertEqual(self.bound(None), [0.0] * self.n)                                  # the definition's side
        self.assertIsNone(compare._nx_eigenvector_from_uniform(self.m, self.right, 1e12, 43e-6, 100))   # lost in rounding


class ClassicalScaling(unittest.TestCase):
    """classical_mds_points on a path: the hop distances lie on a line, so B has one eigenvalue that is not 0, the sum of
    the squared distances to the middle. Deep fuzz of seed 20261230828, a path of 170 nodes: python-igraph's second axis has
    the squared length 2.33e-10 beside 409402.5."""

    def bound(self, n, edges):
        return compare.conditioned_bound("classical_scaling", n, edges, False, {"fn": "classical_mds", "k": 2, "output": "points"})

    def test_the_path(self):
        n = 170
        exact = sum(Fraction(2 * i - n + 1, 2) ** 2 for i in range(n))
        self.assertEqual(float(exact), 409402.5)
        b = self.bound(n, [(i, i + 1, 1.0) for i in range(n - 1)])
        self.assertEqual(b[1], (0.0, 0.0))
        self.assertTrue(b[0][0] == b[0][1] <= 3e-14 * float(exact), b)
        right, room = [(float(exact), 0.0), (1.0, 0.0)], [tuple(2 * x for x in r) for r in b]
        igraph = [(409402.50000000035, 2.3283064365386963e-10), (1.0, 0.0)]
        self.assertFalse(compare.agree(igraph, right, 1e-10, 1e-10))
        self.assertTrue(compare.agree(igraph, right, 1e-10, 1e-10, cond=room))
        off = 1.01 * room[0][1] + 1e-10
        self.assertFalse(compare.agree([(409402.5, off), (1.0, 0.0)], right, 1e-10, 1e-10, cond=room))
        self.assertFalse(compare.agree([(409402.5, 0.0), (0.0, 0.0)], right, 1e-10, 1e-10, cond=room))    # no eigenvectors

    def test_random_graphs_stay_within_it(self):
        import random
        from runner import objects
        r = random.Random(4)
        for _ in range(60):
            n = r.randint(3, 40)
            edges = [(r.randrange(n), r.randrange(n), 1.0) for _ in range(r.randint(1, 2 * n))]
            sq = [[x * x for x in row] for row in objects.scaling_distances(objects.Graph(n, False, edges).simple_adj())]
            d = np.array(sq, float)
            j = np.eye(n) - 1 / n
            one, two = np.linalg.eigvalsh(-j @ d @ j / 2), np.linalg.eigvalsh(-(d - d.mean(0) - d.mean(1)[:, None] + d.mean()) / 2)
            self.assertLessEqual(np.abs(one - two)[-2:].max(), 2 * self.bound(n, edges)[0][0])
            every = compare.conditioned_bound("classical_scaling", n, edges, False, {"fn": "classical_mds", "k": 2, "output": "eigenvalues"})
            self.assertEqual(every, [self.bound(n, edges)[0][0]] * n)
            self.assertLessEqual(np.abs(one - two).max(), 2 * every[0])

    def test_every_eigenvalue_of_a_street_network(self):
        """real_small_osm_village: the largest eigenvalue is 6822.36, and an eigenvalue 0 came back as 1.604e-12."""
        import json
        d = ROOT / "harness" / "fixtures" / "real_small_osm_village"
        n = json.loads((d / "meta.json").read_text())["n"]
        edges = [(int(a), int(b), 1.0) for a, b in (x.split(",")[:2] for x in (d / "edges.csv").read_text().split()[1:])]
        right = [float(x) for x in (ROOT / "harness/golden/definition/real_small_osm_village/classical_mds_eigenvalues.csv").read_text().split()[1:]]
        room = [2 * x for x in compare.conditioned_bound("classical_scaling", n, edges, False, {"fn": "classical_mds", "k": 2, "output": "eigenvalues"})]
        self.assertLess(room[0], 5e-14 * right[0])
        at = min(range(n), key=lambda i: abs(right[i]))
        for off, flat, due in ((1.604e-12, False, True), (1.01 * room[0] + 1e-12, False, False), (1e-6, False, False)):
            got = [x + off * (i == at) for i, x in enumerate(right)]
            self.assertEqual(compare.agree(got, right, 1e-11, 1e-12), flat)
            self.assertEqual(compare.agree(got, right, 1e-11, 1e-12, cond=room), due, off)

    def stress(self, n, edges):
        return compare.conditioned_bound("classical_scaling", n, edges, False, {"fn": "classical_mds", "k": 2, "output": "stress"})

    def test_the_stress_of_a_path(self):
        """0 as the points lie on a line. Fuzz of seed 20270103555, m001_path: python-igraph 2.18e-14 for a tolerance of 1e-14."""
        b = self.stress(169, [(i, i + 1, 1.0) for i in range(168)])
        self.assertTrue(1.1e-14 < b[0] < 1e-9, b)
        self.assertFalse(compare.agree([2.18e-14], [0.0], 1e-10, 1e-14))
        self.assertTrue(compare.agree([2.18e-14], [0.0], 1e-10, 1e-14, cond=[2 * b[0]]))
        self.assertFalse(compare.agree([2.02 * b[0] + 1e-14], [0.0], 1e-10, 1e-14, cond=[2 * b[0]]))

    def test_the_stress_by_two_ways_to_form_the_matrix(self):
        import random
        from runner import objects
        r, seen = random.Random(5), 0
        for t in range(80):
            n = r.randint(4, 40)
            edges = [(r.randrange(v), v, 1.0) if t % 2 else (r.randrange(n), r.randrange(n), 1.0) for v in range(1, n)]
            d = np.array(objects.scaling_distances(objects.Graph(n, False, edges).simple_adj()), float)
            sq, j, out = d ** 2, np.eye(n) - 1 / n, []
            for m in (-j @ sq @ j / 2, -(sq - sq.mean(0) - sq.mean(1)[:, None] + sq.mean()) / 2):
                w, v = np.linalg.eigh((m + m.T) / 2)
                x = v[:, -2:] * np.sqrt(np.maximum(w[-2:], 0))
                at = np.triu_indices(n, 1)
                far = np.sqrt(((x[at[0]] - x[at[1]]) ** 2).sum(1))
                out.append(np.linalg.norm(far - d[at]) / max(np.linalg.norm(far), 1e-300))
            b = self.stress(n, edges)
            if b is not None:
                seen += 1
                self.assertLessEqual(abs(out[0] - out[1]), 2 * b[0])
                self.assertLess(b[0], 1e-5)
        self.assertGreater(seen, 50)


class ReciprocalMean(unittest.TestCase):
    """compactness (unweighted): deep fuzz of seed 20261228404 met m008_power_law (graph seed
    20261228412: 198 nodes, 382 edges, undirected; its weights, some negative, play no part),
    the definition oracle (exact) 0.32862294689705857 against NetworkX's global_efficiency
    0.32862294689713023, 2.2e-13 relative, above the flat 1e-13. NetworkX adds the 39006 positive
    terms 1 / d in double precision (in its breadth-first order the plain float sum is its value bit
    for bit), and (N + 1) u of the mean bounds such a sum in any order."""

    def graph(self):
        g = generators.draw(20261228412, "medium", "power_law")
        w = g.weights or [1.0] * len(g.edges)
        return g.n, [(a, b, x) for (a, b), x in zip(g.edges, w)], g.directed

    def exact_and_float(self):
        n, edges, _ = self.graph()
        adj = defaultdict(set)
        for a, b, _w in edges:
            if a != b:
                adj[a].add(b)
                adj[b].add(a)
        total, naive = Fraction(0), 0.0
        for s in range(n):
            dist, frontier = {s: 0}, [s]
            while frontier:
                nxt = []
                for v in frontier:
                    for w in sorted(adj[v]):
                        if w not in dist:
                            dist[w] = dist[v] + 1
                            nxt.append(w)
                frontier = nxt
            for t, d in dist.items():
                if d:
                    total += Fraction(1, d)
                    naive += 1 / d
        pairs = n * (n - 1)
        return float(total / pairs), naive / pairs

    def test_the_definition_is_exact_and_the_float_sum_within_the_bound(self):
        exact, naive = self.exact_and_float()
        self.assertEqual(exact, 0.32862294689705857)
        n, edges, directed = self.graph()
        spec = manifest()["compactness"]
        b = compare.conditioned_bound("reciprocal_mean", n, edges, directed, spec["params"])
        err = abs(0.32862294689713023 - exact)
        self.assertLessEqual(abs(naive - exact), b[0])
        self.assertLessEqual(err, b[0])
        graph = (n, edges, directed)
        self.assertEqual(outcome("compactness", [exact], [0.32862294689713023], graph, b="networkx"),
                         ("agree", "conditioned"))
        k = compare.conditioned_of(spec, n, edges_text(edges), directed)
        self.assertEqual(outcome("compactness", [exact], [exact + 1.05 * k[0]], graph, b="networkx")[0], "differs")
        self.assertEqual(outcome("compactness", [exact], [exact - 0.95 * k[0]], graph, b="networkx")[0], "agree")

    def test_global_efficiency_is_the_same_number(self):
        """A star of 500 nodes: 2 (n - 1) pairs at distance 1 and (n - 1) (n - 2) at distance 2."""
        n, spec = 500, manifest()["dm_global_efficiency"]
        edges = [(0, v, 1.0) for v in range(1, n)]
        exact = float(Fraction(2 * (n - 1) + (n - 1) * (n - 2) // 2, n * (n - 1)))
        k, graph = compare.conditioned_of(spec, n, edges_text(edges), False), (n, edges, False)
        for off, want in ((0.95, "agree"), (-0.95, "agree"), (1.05, "differs"), (-1.05, "differs")):
            for x, y in ((exact, exact + off * k[0]), (exact + off * k[0], exact)):
                self.assertEqual(outcome("dm_global_efficiency", [x], [y], graph, b="networkx")[0], want, off)
        self.assertIsNone(compare.conditioned_bound("reciprocal_mean", n, edges, False, {"fn": "dm_index", "index": "size"}))

    def test_no_bound_for_weighted_compactness(self):
        self.assertIsNone(compare.conditioned_bound("reciprocal_mean", 3, [(0, 1, 2.0), (1, 2, 3.0)], False,
                                                    {"fn": "compactness", "weighted": True}))


class PairCorrelation(unittest.TestCase):
    """reciprocity_correlation on l001_gnp_dense of seed 20261230400 (204 nodes, 33,185 arcs): sna 2.7.2 gave 0.00085032948700240643
    where the coefficient is 232151/273012995 = 0.00085032948706342717, 6.1e-14 away and past the flat tolerance; the bound of one
    side is 2.9e-12 there. Here random digraphs made by Python's generator, with the values that sna 2.7.2 prints for them."""
    SNA = ((1, 5, 0.2, -0.33333333333333331), (2, 12, 0.8, -0.12156862745098003), (3, 40, 0.95, 0.0013495276653167686),
           (4, 60, 0.5, -3.1919318124238058e-07), (5, 90, 0.9, 0.011100580752248165), (6, 90, 0.05, 0.01761793514370848),
           (29, 120, 0.8, 0.0011990098694494582))
    PARAMS = {"fn": "reciprocity", "mode": "correlation"}

    @staticmethod
    def graph(seed, n, p):
        r = random.Random(seed)
        return n, [(a, b, 1.0) for a in range(n) for b in range(n) if a != b and r.random() < p], True

    @staticmethod
    def exact(n, edges):
        arcs = {(a, b) for a, b, _w in edges}
        p, both = Fraction(len(arcs), n * (n - 1)), sum((b, a) in arcs for a, b in arcs)
        return (Fraction(both, n * (n - 1)) - p * p) / (p - p * p)

    def test_sna_lies_within_the_bound_of_the_coefficient_in_fractions(self):
        for seed, n, p, sna in self.SNA:
            n, edges, directed = self.graph(seed, n, p)
            b = compare.conditioned_bound("pair_correlation", n, edges, directed, self.PARAMS)
            off = abs(Fraction(sna) - self.exact(n, edges))
            self.assertLessEqual(off, b[0], seed)
            self.assertLessEqual(b[0], 1.1e-12, seed)
        self.assertGreater(off, 1e-14 + 1e-12 * 0.0012)             # the last one is past the flat tolerance, 2.4e-14 for 1.1e-14

    def test_plants_a_value_past_the_bound(self):
        seed, n, p, sna = self.SNA[-1]
        graph = self.graph(seed, n, p)
        exact = float(self.exact(*graph[:2]))
        spec = manifest()["reciprocity_correlation"]
        k = compare.conditioned_of(spec, graph[0], edges_text(graph[1]), True)
        self.assertLess(k[0], 2.1e-12)                              # the two sides, each within its own
        self.assertEqual(outcome("reciprocity_correlation", [exact], [sna], graph, b="sna"), ("agree", "conditioned"))
        for off, want in ((0.95, "agree"), (-0.95, "agree"), (1.05, "differs"), (-1.05, "differs")):
            self.assertEqual(outcome("reciprocity_correlation", [exact], [exact + off * k[0]], graph, b="sna")[0], want, off)
        for bad in (exact * (1 + 1e-8), exact + 1e-11, -exact, 0.0, sna + 1e-11, math.nan):
            self.assertEqual(outcome("reciprocity_correlation", [exact], [bad], graph, b="sna")[0], "differs", bad)

    def test_the_two_ways_of_the_model_stay_within_it(self):
        """The centred sum in the order of the pairs and in the reverse order, with a mean rounded up or down, and the counts."""
        for seed, n, p, _sna in self.SNA:
            n, edges, _d = self.graph(seed, n, p)
            arcs, exact = {(a, b) for a, b, _w in edges}, self.exact(n, edges)
            pairs = [(float((a, b) in arcs), float((b, a) in arcs)) for a in range(n) for b in range(n) if a != b]
            b = compare.conditioned_bound("pair_correlation", n, edges, True, self.PARAMS)[0]
            for order in (pairs, pairs[::-1]):
                for nudge in (1.0, 1 + 2.0 ** -52, 1 - 2.0 ** -53):
                    mean = sum(x for x, _y in order) / len(order) * nudge
                    c = v = 0.0
                    for x, y in order:
                        c += (x - mean) * (y - mean)
                        v += (x - mean) * (x - mean)
                    self.assertLessEqual(abs(Fraction(c / v) - exact), b, seed)
            m, both, big = len(arcs), sum((y, x) in arcs for x, y in arcs), len(pairs)
            self.assertLessEqual(abs(Fraction((both / big - (m / big) * (m / big)) / (m / big - (m / big) * (m / big))) - exact), b, seed)

    def test_no_bound_without_a_variance_or_for_another_measure(self):
        full = [(a, b, 1.0) for a in range(4) for b in range(4) if a != b]
        for edges in (full, [], [(0, 0, 1.0)]):
            self.assertIsNone(compare.conditioned_bound("pair_correlation", 4, edges, True, self.PARAMS))
        self.assertIsNone(compare.conditioned_bound("pair_correlation", 4, full[:5], False, self.PARAMS))
        self.assertIsNone(compare.conditioned_bound("pair_correlation", 4, full[:5], True, {"fn": "reciprocity", "mode": "ratio"}))
        # parallel arcs and loops are read as the entry reads them: an arc is there or not
        one = compare.conditioned_bound("pair_correlation", 4, full[:5], True, self.PARAMS)
        self.assertEqual(compare.conditioned_bound("pair_correlation", 4, [*full[:5], full[0], (2, 2, 1.0)], True, self.PARAMS), one)


class PathSums(unittest.TestCase):
    """harmonic_weighted on m007_gnm of seed 20261223000 (graph seed 20261223007, gnm; 104 nodes, directed,
    lengths from 1e-6 to 7e5): igraph's value at node 7 was 7e-12 from the definition's (fuzz run
    51434129095). igraph gives, bit for bit, what a search gives that keeps 1 + d for every distance d
    (the model below, on all 104 nodes), so a short distance has lost its last digits."""
    graph = property(lambda self: drawn(20261223007, "gnm"))

    def sums(self, start, number=float):
        """sum of 1 / d from every node, the search starting at `start` in the arithmetic of `number`."""
        import heapq
        n, edges, _directed = self.graph
        out = [[] for _ in range(n)]
        for a, b, w in edges:
            out[a].append((b, number(w)))
        res = []
        for s in range(n):
            done, heap, total = set(), [(number(start), s)], number(0)
            while heap:
                x, v = heapq.heappop(heap)
                if v in done:
                    continue
                done.add(v)
                if v != s:
                    total += 1 / (x - number(start))
                for t, w in out[v]:
                    if t not in done:
                        heapq.heappush(heap, (x + w, t))
            res.append(float(total))
        return res

    def bound(self, offset):
        n, edges, directed = self.graph
        return compare.conditioned_bound("path_sums", n, edges, directed,
                                         {"fn": "harmonic", "mode": "out", "weighted": True}, offset=offset)

    def test_each_side_within_its_own_bound_of_the_exact_sums(self):
        exact = self.sums(0, Fraction)
        for offset in (0, 1):
            side, b = self.sums(offset), self.bound(offset)
            self.assertTrue(all(abs(x - y) <= z for x, y, z in zip(side, exact, b)), offset)
        self.assertGreater(max(abs(x - y) / y for x, y in zip(self.sums(1), exact) if y), 5e-11)
        self.assertLess(max(z / y for y, z in zip(exact, self.bound(0)) if y), 1e-14)
        self.assertLess(max(z / y for y, z in zip(exact, self.bound(1)) if y), 3e-10)

    def test_igraph_agrees_under_the_bound_and_a_planted_error_does_not(self):
        exact, off = self.sums(0, Fraction), self.sums(1)
        self.assertEqual(outcome("harmonic_weighted", exact, off, self.graph)[0], "agree")
        b = self.bound(1)
        far = max(range(len(exact)), key=lambda i: b[i] / exact[i] if exact[i] else 0)
        off[far] = exact[far] + 2 * b[far]
        self.assertEqual(outcome("harmonic_weighted", exact, off, self.graph)[0], "differs")

    def test_the_allowance_is_igraphs_alone(self):
        self.assertEqual(outcome("harmonic_weighted", self.sums(0, Fraction), self.sums(1), self.graph,
                                 b="networkx")[0], "differs")

    def test_closeness_and_no_bound_without_lengths(self):
        p = {"fn": "closeness", "mode": "out", "weighted": True, "normalized": True}
        path = [(0, 1, 1e-7), (1, 2, 1e-7)]
        for offset, most in ((0, 1e-14), (1, 1e-7)):
            b = compare.conditioned_bound("path_sums", 3, path, True, p, offset=offset)
            side = 2 / sum((offset + d) - offset for d in (1e-7, 2e-7))
            self.assertLessEqual(abs(side - float(2 / (Fraction(1e-7) * 3))), b[0])
            self.assertLess(b[0] * 1.5e-7, most)
        self.assertIsNone(compare.conditioned_bound("path_sums", 3, [(0, 1, 0.0)], True, p))

    def test_the_fragmentation_without_a_node(self):
        """kpp_distance_fragmentation_single_weighted: seed 20270114666, s026_gnm and random networks. The side that
        keeps 1 + d and the one that keeps d lie within their bounds of the exact value, igraph's agrees, and neither
        twice the bound on igraph's side nor igraph's error under another tool's name does."""
        import random
        r = random.Random(5)
        entry, params = "kpp_distance_fragmentation_single_weighted", {"fn": "kpp_single", "measure": "distance_fragmentation", "weighted": True}

        def value(n, edges, directed, start, number):
            res = []
            for v in range(n):
                rest = [i for i in range(n) if i != v]
                d = {(i, j): number(start) if i == j else math.inf for i in rest for j in rest}
                for _step in rest:
                    for i in rest:
                        for a, b, w in edges:
                            for x, y in ((a, b), (b, a))[:1 if directed else 2]:
                                if v not in (x, y):
                                    d[i, y] = min(d[i, y], d[i, x] + number(w))
                each = [sum((1 / (x - start) for j in rest if j != i and (x := d[i, j]) < math.inf), number(0)) / (n - 2) for i in rest]
                res.append(1 - sum(each, number(0)) / len(rest))
            return res

        graphs = [(4, [(2, 0, 10613.9), (3, 0, 0.0607187), (2, 3, 2.0e-6)], True)]
        for _ in range(40):
            n = r.randint(3, 7)
            graphs.append((n, [(*r.sample(range(n), 2), 10 ** r.uniform(-6, 4)) for _ in range(r.randint(1, 3 * n))], r.random() < 0.5))
        seen = 0
        for g in graphs:
            exact = value(*g, 0, Fraction)
            for start in (0, 1):
                b = compare.conditioned_bound("path_sums", *g, params, offset=start)
                side = value(*g, start, float)
                self.assertTrue(all(abs(Fraction(x) - y) <= z for x, y, z in zip(side, exact, b)), (g, start))
            right = [float(x) for x in exact]
            self.assertEqual(outcome(entry, right, side, g, b="pyigraph")[0], "agree")
            i = max(range(g[0]), key=lambda i: b[i] / max(abs(right[i]), 1e-3))
            if b[i] > 1e-11 * max(abs(right[i]), 1e-3):
                seen += 1
                far = [*side[:i], right[i] + 2 * b[i], *side[i + 1:]]
                self.assertEqual(outcome(entry, right, far, g, b="pyigraph")[0], "differs")
                self.assertEqual(outcome(entry, far, side, g, b="pyigraph")[0], "differs")
                self.assertEqual(outcome(entry, right, far, g, b="keyplayer")[0], "differs")
        self.assertGreater(seen, 10)

    def test_the_largest_distance_and_the_mean(self):
        """diameter_weighted and mean_distance_weighted: seed 20270106888, m000_isolates, where every distance is short
        (diameter 1.18e-4) and python-igraph's lie 2.7e-16 off, 2e-12 of the value."""
        import random
        r = random.Random(3)
        for _ in range(60):
            n = r.randint(2, 9)
            edges = [(r.randrange(n), r.randrange(n), 10 ** r.uniform(-7, -4)) for _ in range(r.randint(1, 3 * n))]
            edges += [(0, 1, 1e-5), (1, 0, 0.0)]
            far = {}
            for start, number in ((0, Fraction), (0, float), (1, float)):
                d = {(i, j): number(start) if i == j else math.inf for i in range(n) for j in range(n)}
                for _step in range(n):
                    for i in range(n):
                        for u, v, w in edges:
                            d[i, v] = min(d[i, v], d[i, u] + number(w))
                far[start, number] = [x - start for (i, j), x in d.items() if i != j and x < math.inf]
            for fn, value in (("diameter", max), ("mean_distance", lambda x: sum(x) / len(x))):
                right = value(far[0, Fraction])
                for start in (0, 1):
                    b = compare.conditioned_bound("path_sums", n, edges, True, {"fn": fn, "mode": "out", "weighted": True}, offset=start)
                    self.assertLessEqual(abs(Fraction(value(far[start, float])) - right), b[0], (fn, start))
                    self.assertLess(b[0], 3e-15 if start else 1e-14 * float(right))      # n u, and a side that adds 1 alone
        long = [(0, 1, 5.0), (1, 2, 1e-5)]
        self.assertLess(compare.conditioned_bound("path_sums", 3, long, True, {"fn": "diameter", "weighted": True}, offset=1)[0], 3e-15)
        self.assertIsNone(compare.conditioned_bound("path_sums", 2, [(0, 1, 1e-12)], True, {"fn": "diameter", "weighted": True}, offset=1))

    def test_a_wrong_diameter_on_either_side(self):
        g = 3, [(0, 1, 1.1e-6), (1, 2, 1.7e-6)], True
        right = 2.8e-6
        off = ((1 + 1.1e-6) + 1.7e-6) - 1
        for entry, x, y in (("diameter_weighted", right, off), ("mean_distance_weighted", 2 * right / 3, 2 * off / 3)):
            self.assertEqual(outcome(entry, [x], [y], g)[0], "agree")
            self.assertEqual(outcome(entry, [x], [y], g, b="networkx")[0], "differs")
            self.assertEqual(outcome(entry, [x], [y + 3e-15], g)[0], "differs")
            self.assertEqual(outcome(entry, [x + 3e-15], [y], g)[0], "differs")
            self.assertEqual(outcome(entry, [math.nan], [y], g)[0], "differs")
