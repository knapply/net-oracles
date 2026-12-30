"""The definition oracles that solve a fixed point, an eigenproblem or a closed form, against
answers in exact rational arithmetic or closed forms that share nothing with them:

- PageRank, Katz centrality: the linear systems solved by Gaussian elimination in fractions;
- eigenvector centrality: closed forms (star, complete graph, path) and the defining equation;
- SimRank: the fixed point's own equations, checked entry by entry;
- the harmonic function: its linear system solved in fractions, and the capped iteration it
  replaced shown to differ from it on a long chain;
- average degree connectivity on a digraph: the two-arc example worked by hand;
- eigenvector centrality where two classes tie and one feeds the other: the rank in fractions;
- trophic incoherence with parallel arcs: sqrt(<x^2> - 1) over the arcs; arcs of weight 0 as no feeding;
- NetworkX's iterates against the fixed points: every fixture inside the bound its stopping rule
  leaves (fuzz/compare.py _nx_power_bound), NetworkX run here on small graphs inside it too, and
  a value just outside it still a disagreement;
- the eigenvalue certificate (harness/eigen_check.py): the characteristic polynomial in exact
  arithmetic with Sturm's count of its roots around each computed eigenvalue, and a planted
  wrong eigenvalue refused.
"""

import math
import sys
import unittest
from fractions import Fraction as Fr
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "harness"))
sys.path.insert(0, str(ROOT / "harness" / "oracles"))

import common  # noqa: E402
import eigen_check  # noqa: E402
import assortativity_definition_oracle as assort  # noqa: E402
import centrality_extra_definition_oracle as cx  # noqa: E402
import nx_order_definition_oracle as nxo  # noqa: E402
import nx_power_definition_oracle as nxp  # noqa: E402
import similarity_definition_oracle as sim  # noqa: E402
import spectral_matrices_definition_oracle as smd  # noqa: E402
import topography_definition_oracle as topo  # noqa: E402


def fixture(name, n, edges, directed=False, weights=None):
    return common.Fixture(name, n, directed, weights is not None, [], [a for a, _ in edges],
                          [b for _, b in edges], list(weights) if weights is not None else None)


def random_graph(n, p, seed, directed=False, loops=False):
    import random
    r = random.Random(seed)
    edges = [(a, b) for a in range(n) for b in range(n)
             if (a != b or loops) and (directed or a <= b) and r.random() < p]
    return fixture(f"rnd{n}_{seed}", n, edges, directed)


def path(n):
    return fixture(f"path{n}", n, [(i, i + 1) for i in range(n - 1)])


def star(n):
    return fixture(f"star{n}", n, [(0, i) for i in range(1, n)])


def complete(n):
    return fixture(f"complete{n}", n, [(a, b) for a in range(n) for b in range(a + 1, n)])


def adjacency(fx):
    m = [[Fr(0)] * fx.n for _ in range(fx.n)]
    for a, b in zip(fx.src, fx.tgt):
        m[a][b] += 1
        if not fx.directed and a != b:
            m[b][a] += 1
    return m


def solve(a, b):
    """Gauss-Jordan elimination in fractions: the x with a x = b."""
    n = len(a)
    m = [[Fr(x) for x in row] + [Fr(b[i])] for i, row in enumerate(a)]
    for c in range(n):
        p = next(r for r in range(c, n) if m[r][c] != 0)
        m[c], m[p] = m[p], m[c]
        m[c] = [x / m[c][c] for x in m[c]]
        for r in range(n):
            if r != c and m[r][c] != 0:
                f = m[r][c]
                m[r] = [x - f * y for x, y in zip(m[r], m[c])]
    return [m[i][n] for i in range(n)]


GRAPHS = [star(5), path(6), complete(4), random_graph(9, 0.4, 1), random_graph(9, 0.3, 2, True),
          fixture("dcycle5", 5, [(i, (i + 1) % 5) for i in range(5)], True),
          random_graph(12, 0.3, 7, True, loops=True), fixture("dpath5", 5, [(i, i + 1) for i in range(4)], True)]


class PowerFixedPoints(unittest.TestCase):
    def test_pagerank_is_the_rational_solution(self):
        for fx in GRAPHS:
            n, m, alpha = fx.n, adjacency(fx), Fr(85, 100)
            s = [sum(r) for r in m]
            p = [Fr(1, n)] * n
            system = [[(1 if u == v else 0) - alpha * (m[u][v] / s[u] if s[u] else p[v]) for u in range(n)]
                      for v in range(n)]
            want = solve(system, [(1 - alpha) * p[v] for v in range(n)])
            got = nxp.pagerank(fx, {})
            self.assertLess(max(abs(g - float(w)) for g, w in zip(got, want)), 1e-14, fx.name)

    def test_katz_is_the_rational_solution(self):
        for fx in GRAPHS:
            n, m, alpha = fx.n, adjacency(fx), Fr(5, 100)
            system = [[(1 if u == v else 0) - alpha * m[u][v] for u in range(n)] for v in range(n)]
            x = solve(system, [1] * n)
            norm = math.sqrt(sum(float(t) ** 2 for t in x))
            got = nxp.katz(fx, {"alpha": 0.05})
            self.assertLess(max(abs(g - float(w) / norm) for g, w in zip(got, x)), 1e-14, fx.name)

    def test_katz_has_no_value_where_the_series_diverges(self):
        self.assertEqual(nxp.katz(complete(6), {"alpha": 0.25}), [common.NA])     # alpha rho = 1.25
        self.assertIsNotNone(nxp.katz(complete(6), {"alpha": 0.15}))               # alpha rho = 0.75

    def test_eigenvector_closed_forms(self):
        want = [2 / math.sqrt(8)] + [1 / math.sqrt(8)] * 4            # star: centre sqrt(n - 1), leaves 1
        for g, w in zip(nxp.eigenvector(star(5), {}), want):
            self.assertAlmostEqual(g, w, delta=1e-14)
        for g in nxp.eigenvector(complete(5), {}):
            self.assertAlmostEqual(g, 1 / math.sqrt(5), delta=1e-14)
        n = 7                                                          # path: sin(pi (i + 1) / (n + 1))
        want = [math.sin(math.pi * (i + 1) / (n + 1)) for i in range(n)]
        norm = math.sqrt(sum(t * t for t in want))
        for g, w in zip(nxp.eigenvector(path(n), {}), want):
            self.assertAlmostEqual(g, w / norm, delta=1e-14)

    def test_eigenvector_satisfies_its_equation_on_reducible_digraphs(self):
        for fx in GRAPHS:
            try:
                got = nxp.eigenvector(fx, {})
            except nxp.unit.Declined:
                continue
            a = np.array([[float(t) for t in r] for r in adjacency(fx)])
            x = np.array(got)
            rho = float(x @ (a.T @ x))
            self.assertLess(float(np.abs(a.T @ x - rho * x).max()), 1e-13, fx.name)
            self.assertTrue((x >= 0).all() and abs(float(np.linalg.norm(x)) - 1) < 1e-14, fx.name)

    def test_eigenvector_of_tied_classes_in_a_chain_is_unique(self):
        """Arcs 0 <-> 1, 1 -> 2, 2 <-> 3: both classes have root 1 and the first feeds the second.
        In exact arithmetic A' - I has rank 3, so the eigenvalue 1 has one eigenvector, (0, 0, 1, 1):
        x_0 = x_1 (rows 0 and 1), then row 2, x_2 = x_1 + x_3, with row 3, x_3 = x_2, gives x_1 = 0."""
        edges = [(0, 1), (1, 0), (1, 2), (2, 3), (3, 2)]
        chain = fixture("tied_chain", 4, edges, True)
        m = [[Fr(int((j, i) in edges)) - (i == j) for j in range(4)] for i in range(4)]   # A' - I
        rank = 0
        for col in range(4):
            piv = next((r for r in range(rank, 4) if m[r][col] != 0), None)
            if piv is None:
                continue
            m[rank], m[piv] = m[piv], m[rank]
            for r in range(4):
                if r != rank and m[r][col] != 0:
                    f = m[r][col] / m[rank][col]
                    m[r] = [x - f * y for x, y in zip(m[r], m[rank])]
            rank += 1
        self.assertEqual(rank, 3)
        for i in range(4):                                             # (0, 0, 1, 1) A = (0, 0, 1, 1)
            self.assertEqual(sum(x * int((j, i) in edges) for j, x in enumerate((0, 0, 1, 1))), (0, 0, 1, 1)[i])
        got = nxp.eigenvector(chain, {})
        for x, want in zip(got, (0, 0, math.sqrt(0.5), math.sqrt(0.5))):
            self.assertAlmostEqual(x, want, delta=1e-15)
        for x, want in zip(topo.eigenvector(chain, {"mode": "in", "scale": "max", "loops": "twice"}), [0.0, 0.0, 1.0, 1.0], strict=True):
            self.assertAlmostEqual(x, want, delta=1e-15)
        for x, want in zip(topo.eigenvector(chain, {"mode": "out", "scale": "max", "loops": "twice"}), [1.0, 1.0, 0.0, 0.0], strict=True):
            self.assertAlmostEqual(x, want, delta=1e-15)
        # one tied class feeding two that do not feed each other: a nonnegative vector for each, no value
        fork = fixture("tied_fork", 6, [(0, 1), (1, 0), (2, 3), (3, 2), (4, 5), (5, 4), (0, 2), (0, 4)], True)
        with self.assertRaisesRegex(nxp.unit.Declined, "repeated"):
            nxp.eigenvector(fork, {})
        self.assertIsNone(topo.eigenvector(fork, {"mode": "in", "scale": "max", "loops": "twice"}))
        # ... and the same fork read the other way has one: the two feed the third
        for x, want in zip(topo.eigenvector(fork, {"mode": "out", "scale": "max", "loops": "twice"}), [1.0, 1.0, 0.0, 0.0, 0.0, 0.0], strict=True):
            self.assertAlmostEqual(x, want, delta=1e-15)

    def test_eigenvector_has_no_value_without_a_unique_leading_vector(self):
        two = fixture("two_triangles", 6, [(0, 1), (1, 2), (2, 0), (3, 4), (4, 5), (5, 3)])
        with self.assertRaises(nxp.unit.Declined):  # two classes reach rho = 2
            nxp.eigenvector(two, {})
        with self.assertRaises(nxp.unit.Declined):  # a directed path: nilpotent
            nxp.eigenvector(GRAPHS[-1], {})

    def test_simrank_solves_its_equations(self):
        for fx in (random_graph(7, 0.35, 101, True), random_graph(8, 0.4, 102)):
            n = fx.n
            s = sim.simrank(fx, {})
            preds = [sorted({a for a, b in zip(fx.src, fx.tgt) if b == v} |
                            ({b for a, b in zip(fx.src, fx.tgt) if a == v} if not fx.directed else set()))
                     for v in range(n)]
            for u in range(n):
                for v in range(n):
                    if u == v:
                        want = 1.0
                    elif not preds[u] or not preds[v]:
                        want = 0.0
                    else:
                        want = 0.9 * sum(s[a * n + b] for a in preds[u] for b in preds[v]) / (
                            len(preds[u]) * len(preds[v]))
                    self.assertAlmostEqual(s[u * n + v], want, delta=1e-13)


class ConsensusNotDetermined(unittest.TestCase):
    """The Romney-Batchelder consensus on `pair` (one arc 0 -> 1): informant 0 reports the arc,
    informant 1 nothing. The start of EM is an exact fixed point at which the posterior of the dyad
    is 1/2, so the model does not say whether it is a tie."""
    def test_the_start_is_an_exact_fixed_point_with_a_posterior_of_one_half(self):
        import css_definition_oracle as css
        fx = common.load_fixture("pair")
        rep = css.reports(fx)
        self.assertEqual(rep, [[[0, 1], [0, 0]], [[0, 0], [0, 0]]])
        dyads = [(0, 1), (1, 0)]
        x = [[Fr(s[i][j]) for i, j in dyads] for s in rep]
        p = [sum(x[k][t] for k in range(2)) / 2 for t in range(2)]
        self.assertEqual(p, [Fr(1, 2), Fr(0)])
        h = [sum(x[k][t] * p[t] for t in range(2)) / sum(p) for k in range(2)]
        f = [sum(x[k][t] * (1 - p[t]) for t in range(2)) / (2 - sum(p)) for k in range(2)]
        pi = sum(p) / 2
        self.assertEqual((h, f, pi), ([Fr(1), Fr(0)], [Fr(1, 3), Fr(0)], Fr(1, 4)))
        new = []
        for t in range(2):
            a, b = pi, 1 - pi
            for k in range(2):
                a *= h[k] if x[k][t] else 1 - h[k]
                b *= f[k] if x[k][t] else 1 - f[k]
            new.append(a / (a + b))
        self.assertEqual(new, p)
        self.assertIsNone(css.romney_batchelder(rep))

    def test_a_decided_consensus_is_kept(self):
        import css_definition_oracle as css
        self.assertIsNotNone(css.romney_batchelder(css.reports(common.load_fixture("kite"))))


class ClosedForms(unittest.TestCase):
    def harmonic_by_fractions(self, fx):
        n, m = fx.n, adjacency(fx)
        seeds = {v: (v // 4) % 3 for v in range(0, n, 4)}
        classes = sorted(set(seeds.values()))
        free = [v for v in range(n) if v not in seeds]
        system = [[(sum(m[u]) - m[u][u] if u == v else -m[u][v]) for v in free] for u in free]
        out = {}
        for c in classes:
            rhs = [sum(m[u][l] for l in seeds if seeds[l] == c) for u in free]
            out[c] = dict(zip(free, solve(system, rhs)))
        labels = []
        for v in range(n):
            if v in seeds:
                labels.append(float(seeds[v]))
                continue
            scores = [out[c][v] for c in classes]
            top = max(scores)
            labels.append(None if scores.count(top) > 1 else float(classes[scores.index(top)]))
        return labels

    def test_harmonic_function_is_the_rational_solution(self):
        for fx in (path(9), random_graph(14, 0.3, 5), random_graph(17, 0.35, 6), complete(6)):
            if any(not any(True for a, b in zip(fx.src, fx.tgt) if v in (a, b)) for v in range(fx.n)):
                continue
            got = [None if x != x else x for x in nxo.label_spreading(fx, {"method": "harmonic"})]       # no class is NA
            self.assertEqual(got, self.harmonic_by_fractions(fx), fx.name)

    def test_harmonic_function_is_not_a_capped_iteration(self):
        # 150 unlabelled nodes in a chain behind the seed of class 1 (node 4), every other seed
        # isolated: thirty steps of the iteration from zero reach thirty of them, and the harmonic
        # function is 1 on all of them
        free = [v for v in range(4 * 200) if v % 4 != 0][:150]
        edges = [(4, free[0])] + [(free[i], free[i + 1]) for i in range(149)]
        fx = fixture("chain", 4 * 200, edges)
        got = nxo.label_spreading(fx, {"method": "harmonic"})
        self.assertTrue(all(got[v] == 1.0 for v in free))

    def test_consistency_closed_form(self):
        fx = random_graph(13, 0.3, 9)
        n = fx.n
        a = np.array([[float(t) for t in r] for r in adjacency(fx)])
        np.fill_diagonal(a, 0.0)
        d = a.sum(axis=1)
        s = np.array([[a[i, j] / math.sqrt(d[i] * d[j]) if a[i, j] else 0.0 for j in range(n)] for i in range(n)])
        y = np.zeros((n, 3))
        for v in range(0, n, 4):
            y[v, (v // 4) % 3] = 1.0
        f = np.linalg.inv(np.eye(n) - 0.9 * s) @ y
        want = [float(np.argmax(r)) if r.max() > 0 else -1.0 for r in f]
        self.assertEqual(nxo.label_spreading(fx, {"method": "consistency", "alpha": 0.9}), want)

    def test_average_degree_connectivity_on_two_arcs(self):
        # 0 -> 1, 2 -> 0: nodes 1 and 2 have total degree 1 and the one neighbour 0, of degree 2;
        # node 0 has total degree 2 and the neighbours 1 and 2, of degree 1
        fx = fixture("two_arcs", 3, [(0, 1), (2, 0)], True)
        self.assertEqual(assort.compute(fx, {"fn": "avg_deg_conn"}), [(1.0, 2.0), (2.0, 1.0)])

    def test_trophic_incoherence_counts_parallel_arcs(self):
        # levels 1, 1, 2, 5/2; differences over the five arcs 1, 1, 1, 3/2, 1/2: <x^2> = 1.1
        fx = fixture("five_arcs", 4, [(0, 2), (1, 2), (1, 2), (0, 3), (2, 3)], True)
        got = cx.trophic(fx, {"what": "incoherence"})
        self.assertAlmostEqual(got[0], math.sqrt(0.1), delta=1e-15)

    def test_an_arc_of_weight_zero_is_no_feeding(self):
        # 0 -> 1 (1), 1 -> 2 (0): node 2 feeds on nothing and is basal, levels 1, 2, 1
        fx = fixture("zero_in", 3, [(0, 1), (1, 2)], True, [1.0, 0.0])
        self.assertEqual(cx.trophic(fx, {"what": "levels", "weighted": True}), [1.0, 2.0, 1.0])
        # 0 -> 1 (0), 1 -> 2 (0), 0 -> 2 (1): only 0 -> 2 feeds, levels 1, 1, 2
        fx = fixture("zero_two", 3, [(0, 1), (1, 2), (0, 2)], True, [0.0, 0.0, 1.0])
        self.assertEqual(cx.trophic(fx, {"what": "levels", "weighted": True}), [1.0, 1.0, 2.0])
        # the levels are those of the food web without the arcs of weight 0
        with_zero = fixture("with", 5, [(0, 1), (1, 0), (1, 2), (1, 3), (2, 0), (3, 0), (4, 0)], True,
                            [0.0, 2.0, 0.0, 0.0, 1.0, 3.0, 3.0])
        without = fixture("without", 5, [(1, 0), (2, 0), (3, 0), (4, 0)], True, [2.0, 1.0, 3.0, 3.0])
        got = cx.trophic(with_zero, {"what": "levels", "weighted": True})
        self.assertEqual(got, cx.trophic(without, {"what": "levels", "weighted": True}))
        self.assertEqual(got, [2.0, 1.0, 1.0, 1.0, 1.0])
        # where the arcs of positive weight leave a cycle unreached from a basal node: no level
        fx = fixture("unreached", 3, [(0, 1), (1, 2), (2, 1)], True, [0.0, 1.0, 1.0])
        self.assertTrue(all(math.isnan(x) for x in cx.trophic(fx, {"what": "levels", "weighted": True})))


def golden(oracle, name, entry):
    p = ROOT / "harness" / "golden" / oracle / name / f"{entry}.csv"
    if not p.exists():
        return None
    return [x for x in p.read_text().split("\n")[1:] if x != ""]


class BetheHessian(unittest.TestCase):
    """The regularizer is the papers': r = sqrt(sum d^2 / sum d - 1) (Le and Levina 2015)."""

    EDGES = [(0, 1), (0, 2), (0, 3), (1, 2)]   # degrees 3, 2, 2, 1 and node 4 alone

    def test_the_square_root_by_hand(self):
        import graph_matrices_definition_oracle as gm
        out = gm.bethe(fixture("hh", 5, self.EDGES), False)
        h = [out[i * 5:(i + 1) * 5] for i in range(5)] if len(out) == 25 else out
        flat = [x for row in h for x in (row if isinstance(row, (list, tuple)) else [row])]
        # sum d^2 / sum d - 1 = 18 / 8 - 1 = 5 / 4: r^2 - 1 = 1 / 4, r = sqrt(5) / 2
        self.assertEqual(len(flat), 25)
        self.assertAlmostEqual(flat[24], 0.25, places=15)             # the isolated node
        self.assertAlmostEqual(flat[0], 0.25 + 3, places=15)
        self.assertAlmostEqual(flat[1], -math.sqrt(5) / 2, places=15)
        # planted: the ratio without its root (NetworkX's default) gives 0.5625 on that diagonal
        self.assertNotAlmostEqual(flat[24], 1.25 ** 2 - 1, places=3)

    def test_networkx_at_that_r_is_the_same_matrix(self):
        import networkx as nx
        import graph_matrices_definition_oracle as gm
        g = nx.Graph(self.EDGES)
        g.add_node(4)
        ours = gm.bethe(fixture("hh", 5, self.EDGES), False)
        flat = [x for row in ours for x in (row if isinstance(row, (list, tuple)) else [row])]
        theirs = nx.bethe_hessian_matrix(g, r=math.sqrt(1.25), nodelist=range(5)).toarray().ravel()
        for x, y in zip(flat, theirs):
            self.assertAlmostEqual(x, float(y), places=13)
        default = nx.bethe_hessian_matrix(g, nodelist=range(5)).toarray()
        self.assertAlmostEqual(float(default[4, 4]), 0.5625, places=13)   # finding F136


class IharaBass(unittest.TestCase):
    """On the complete graph of n nodes A has the eigenvalues n - 1 once and -1, n - 1 times, so det(I - uA + u^2 (D - I))
    = (1 - u)(1 - (n - 2) u) (1 + u + (n - 2) u^2)^(n - 1): 0 at u = 1 / (n - 2)."""

    def test_complete_graphs(self):
        inf = float("inf")
        for n in (3, 6, 7, 11, 12, 13):
            got, m = smd.ihara(complete(n)), n * (n - 1) // 2
            for k, u in enumerate((Fr(1, 10), Fr(1, 5))):
                first = (1 - u) * (1 - (n - 2) * u)
                want = first * (1 + u + (n - 2) * u * u) ** (n - 1) * (1 - u * u) ** (m - n)
                with self.subTest(n=n, u=u):
                    self.assertEqual(got[2 * k], (want > 0) - (want < 0))
                    if want == 0:
                        self.assertEqual(got[2 * k + 1], -inf)
                    else:
                        self.assertAlmostEqual(got[2 * k + 1], math.log(abs(want)), places=11)
        self.assertEqual(smd.ihara(complete(7))[2:], [0.0, -inf])
        self.assertEqual(smd.ihara(complete(12))[:2], [0.0, -inf])

    def test_a_determinant_near_zero_is_not_zero(self):
        big = 10 ** 6
        self.assertFalse(smd.determinant_is_zero(np.array([[big, big + 1], [big - 1, big]])))      # 1
        self.assertTrue(smd.determinant_is_zero(np.array([[big, 2 * big], [3, 6]])))
        first = next(smd.primes_below(2 ** 31))
        self.assertFalse(smd.determinant_is_zero(np.array([[first, 0], [0, 1]])))                  # 0 modulo one prime


class StoppingRuleBounds(unittest.TestCase):
    """The bound NetworkX's stopping rule leaves (manifest `conditioned: nx_power`)."""

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(ROOT / "fuzz"))
        sys.path.insert(0, str(ROOT))
        import compare
        cls.compare = compare
        cls.manifest = {k: v for k, v in common.load_area("nx_power").items() if v.get("conditioned") == "nx_power"}

    def bound(self, fx, spec):
        o = spec["oracles"]["networkx"]
        edges = [(a, b, fx.weights[i] if fx.weighted else 1.0) for i, (a, b) in enumerate(zip(fx.src, fx.tgt))]
        return self.compare.conditioned_bound("nx_power", fx.n, edges, fx.directed, spec["params"],
                                              o.get("power_tol"), False, o.get("power_step"))

    def test_the_eight_entries_declare_the_rule(self):
        self.assertEqual(len(self.manifest), 8)
        for entry, spec in self.manifest.items():
            o = spec["oracles"]["networkx"]
            key = "power_step" if spec["params"]["fn"] == "nxp_hits" else "power_tol"
            self.assertEqual(o.get(key), self.compare.NX_POWER_TOL[spec["params"]["fn"]], entry)

    def test_every_fixture_is_inside_its_bound_and_the_flat_tolerance_covers_it(self):
        seen, without = 0, []
        for entry, spec in self.manifest.items():
            flat = float(spec["oracles"]["networkx"]["tolerance"]["abs"])
            for name in common.fixture_names():
                d, t = golden("definition", name, entry), golden("networkx", name, entry)
                if d is None or t is None or "NA" in d or "NA" in t:
                    continue
                fx = common.load_fixture(name)
                b = self.bound(fx, spec)
                if b is None:
                    # no bound only where the rule does not fix the vector, and the manifest says that NetworkX differs
                    self.assertLess(self.gap(fx, spec), 2 * float(spec["oracles"]["networkx"]["power_step"]), (entry, name))
                    self.assertIn(name, spec["oracles"]["networkx"]["differs_on"], (entry, name))
                    without.append((entry, name))
                    continue
                self.assertEqual(len(d), len(b), (entry, name))
                for x, y, k in zip(d, t, b):
                    self.assertLessEqual(abs(float(x) - float(y)), k, (entry, name))
                self.assertLessEqual(max(b), flat, (entry, name))
                seen += 1
        self.assertGreater(seen, 100)
        self.assertEqual(without, [("nxp_hits_raw_weighted", "real_small_osm_village")])

    def gap(self, fx, spec):
        """How far the squares of the two largest singular values of the matrix HITS reads lie apart, relative to the
        larger. A step of the iteration takes off no more than this share of what the second vector adds, so where it is
        below twice the threshold on the step, a mixture of the two vectors stands as the answer."""
        self.assertEqual(spec["params"]["fn"], "nxp_hits")
        a = np.zeros((fx.n, fx.n))
        for k, (u, v) in enumerate(zip(fx.src, fx.tgt)):
            for x, y in {(u, v), (u, v) if fx.directed else (v, u)}:
                a[x, y] += fx.weights[k] if spec["params"].get("weighted") else 1.0
        first, second = np.linalg.svd(a, compute_uv=False)[:2] ** 2
        return (first - second) / first

    def test_networkx_run_here_is_inside_the_bound_of_the_exact_value(self):
        try:
            import networkx as nx
        except ImportError:
            self.skipTest("networkx is not installed")
        cases = [random_graph(14, 0.3, 21), random_graph(15, 0.3, 22, True), path(12), star(7),
                 random_graph(25, 0.2, 23, True, loops=True)]
        ran = 0
        for fx in cases:
            g = (nx.DiGraph if fx.directed else nx.Graph)()
            g.add_nodes_from(range(fx.n))
            g.add_edges_from(zip(fx.src, fx.tgt))
            for fn, exact, call in (
                    ("nxp_pagerank", nxp.pagerank(fx, {}), lambda: nx.pagerank(g)),
                    ("nxp_katz", nxp.katz(fx, {"alpha": 0.05}), lambda: nx.katz_centrality(g, alpha=0.05)),
                    ("nxp_eigenvector", nxp.eigenvector(fx, {}), lambda: nx.eigenvector_centrality(g, max_iter=10000))):
                if exact is None or exact == [common.NA]:
                    continue
                got = call()
                edges = [(a, b, 1.0) for a, b in zip(fx.src, fx.tgt)]
                params = {"fn": fn, "alpha": 0.05} if fn == "nxp_katz" else {"fn": fn}
                b = self.compare.conditioned_bound("nx_power", fx.n, edges, fx.directed, params, 1e-6)
                if b is None:
                    continue
                for v in range(fx.n):
                    self.assertLessEqual(abs(got[v] - exact[v]), b[v], (fx.name, fn, v))
                ran += 1
        self.assertGreater(ran, 9)

    def test_a_value_outside_the_bound_is_a_disagreement(self):
        fx = common.load_fixture("karate")
        spec = self.manifest["nxp_pagerank"]
        b = self.bound(fx, spec)
        self.assertLess(max(b), 2e-4)                       # alpha n tol / (1 - alpha) at n = 34
        exact = nxp.pagerank(fx, {})
        inside = [x + 0.9 * k for x, k in zip(exact, b)]
        outside = list(exact)
        outside[5] += 1.1 * b[5] + 1e-12
        ok, _ = self.compare.compare(exact, inside, "values", 0.0, 1e-13, False, False, ("a", "b"), None, b)
        self.assertTrue(ok)
        ok, _ = self.compare.compare(exact, outside, "values", 0.0, 1e-13, False, False, ("a", "b"), None, b)
        self.assertFalse(ok)

    def test_no_bound_where_the_rule_decides_nothing(self):
        two = [(0, 1, 1.0), (1, 2, 1.0), (2, 0, 1.0), (3, 4, 1.0), (4, 5, 1.0), (5, 3, 1.0)]
        self.assertIsNone(self.compare.conditioned_bound("nx_power", 6, two, False, {"fn": "nxp_eigenvector"}, 1e-6))
        self.assertIsNone(self.compare.conditioned_bound("nx_power", 3, [(0, 1, -1.0)], True,
                                                         {"fn": "nxp_pagerank", "weighted": True}, 1e-6))
        self.assertIsNone(self.compare.conditioned_bound("nx_power", 6, two, False, {"fn": "nxp_katz", "alpha": 0.6}, 1e-6))
        # the definition solves for the fixed point: nothing beyond the flat tolerance
        self.assertEqual(self.compare.conditioned_bound("nx_power", 6, two, False, {"fn": "nxp_pagerank"}), [0.0] * 6)


def charpoly(m):
    """The characteristic polynomial of a rational matrix (Faddeev-LeVerrier), highest power first."""
    n = len(m)
    coeffs = [Fr(1)]
    aux = [[Fr(0)] * n for _ in range(n)]
    for k in range(1, n + 1):
        aux = [[aux[i][j] + (coeffs[-1] if i == j else 0) for j in range(n)] for i in range(n)]
        aux = [[sum(m[i][t] * aux[t][j] for t in range(n)) for j in range(n)] for i in range(n)]
        coeffs.append(-sum(aux[i][i] for i in range(n)) / k)
    return coeffs


def polydivmod(a, b):
    a = a[:]
    q = []
    while len(a) >= len(b):
        f = a[0] / b[0]
        q.append(f)
        a = [x - f * y for x, y in zip(a, b + [Fr(0)] * (len(a) - len(b)))][1:]
    return q, a


def trim(p):
    while len(p) > 1 and p[0] == 0:
        p = p[1:]
    return p


def distinct_roots_between(p, lo, hi):
    """Sturm's theorem: the number of distinct real roots of p in (lo, hi]."""
    n = len(p) - 1
    chain = [p, trim([c * (n - i) for i, c in enumerate(p[:-1])] or [Fr(0)])]
    while any(chain[-1]) and len(chain[-1]) > 1:
        _q, r = polydivmod(chain[-2], chain[-1])
        r = trim([-x for x in r] or [Fr(0)])
        if not any(r):
            break
        chain.append(r)

    def changes(x):
        vals = [sum(c * x ** (len(q) - 1 - i) for i, c in enumerate(q)) for q in chain]
        signs = [v > 0 for v in vals if v != 0]
        return sum(1 for a, b in zip(signs, signs[1:]) if a != b)

    return changes(lo) - changes(hi)


class EigenCertificate(unittest.TestCase):
    def test_every_computed_eigenvalue_is_a_root_of_the_exact_polynomial(self):
        for fx in (path(6), star(6), complete(5), random_graph(8, 0.4, 3), random_graph(9, 0.5, 4),
                   fixture("two_triangles_isolate", 7, [(0, 1), (1, 2), (2, 0), (3, 4), (4, 5), (5, 3)])):
            a = adjacency(fx)
            lap = [[(sum(a[i]) if i == j else 0) - a[i][j] for j in range(fx.n)] for i in range(fx.n)]
            p = charpoly(lap)
            vals = eigen_check.certified_eigvalsh(np.array([[float(x) for x in r] for r in lap]))
            w = Fr(1, 10 ** 9)
            clusters = []
            for v in vals:
                if clusters and v - clusters[-1][-1] < 1e-7:
                    clusters[-1].append(v)
                else:
                    clusters.append([v])
            # every computed cluster encloses exactly one distinct root, and no root lies elsewhere
            total = 0
            for c in clusters:
                got = distinct_roots_between(p, Fr(c[0]) - w, Fr(c[-1]) + w)
                self.assertEqual(got, 1, (fx.name, c))
                total += got
            self.assertEqual(total, distinct_roots_between(p, Fr(-1), Fr(2 * fx.n + 1)), fx.name)

    def test_a_wrong_eigenvalue_is_refused(self):
        m = np.array([[2.0, -1.0, 0.0], [-1.0, 2.0, -1.0], [0.0, -1.0, 2.0]])
        vals, vecs = np.linalg.eigh(m)
        good = eigen_check.eigen_bound(m, vals, vecs)
        self.assertLess(good, 1e-13)
        moved = vals.copy()
        moved[1] += 1e-6
        self.assertGreater(eigen_check.eigen_bound(m, moved, vecs), 5e-7)
        skew = vecs.copy()
        skew[:, 0] = skew[:, 0] + 1e-5 * skew[:, 1]
        self.assertGreater(eigen_check.eigen_bound(m, vals, skew), 1e-6)


if __name__ == "__main__":
    unittest.main()
