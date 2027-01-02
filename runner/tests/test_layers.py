"""The randomized lane's checks (runner/layers.py): the objectives on hand-derived values, each
property against a planted fault, the tests against SciPy and against laws known to agree or
differ, and the properties on the reference tools' own partitions of every lane fixture (NetworkX
here; python-igraph where it is installed). Pure functions; no candidate."""
import itertools
import json
import math
import os
import random
import sys
import unittest
import unittest.mock
from fractions import Fraction

from runner import config, layers, objects, one_value, randomized, references as refs

HARNESS = os.path.join(config.REPO, "harness")
# two triangles 0-1-2 and 3-4-5 joined by the edge 2-3
BARBELL = [(0, 1), (0, 2), (1, 2), (3, 4), (3, 5), (4, 5), (2, 3)]
SPLIT = [0.0, 0.0, 0.0, 1.0, 1.0, 1.0]


def g6(weighted=False):
    return layers.SimpleGraph(6, [(a, b, 2.0) for a, b in BARBELL] if weighted else BARBELL, weighted)


class Objectives(unittest.TestCase):
    def test_modularity_by_hand(self):
        # m = 7; each triangle holds 3 edges and strength 7: 6/7 - 2 (7/14)^2 = 5/14
        self.assertEqual(layers.modularity(g6(), SPLIT), Fraction(5, 14))
        self.assertEqual(layers.modularity(g6(True), SPLIT), Fraction(5, 14))      # weights scale out
        self.assertEqual(layers.modularity(g6(), [0.0] * 6), 0)
        # gamma 0.5: 6/7 - 0.5 * 1/2
        self.assertEqual(layers.modularity(g6(), SPLIT, 0.5), Fraction(6, 7) - Fraction(1, 4))

    def test_cpm_and_energy_by_hand(self):
        # (2 W - gamma sum n_c^2) / 2m = (12 - 0.1 * 18) / 14 with gamma the double nearest 0.1
        g = Fraction(0.1)
        self.assertEqual(layers.cpm(g6(), SPLIT, 0.1), (12 - g * 18) / 14)
        # H = -(W - sum_c sum_{i<j in c} k_i k_j / 2m): in each triangle k = 2, 2, 3: pairs 4 + 6 + 6
        self.assertEqual(layers.spinglass_energy(g6(), SPLIT), -(6 - Fraction(32, 14)))
        # H = -(m Q + sum k^2 / 4m) (the manifest's identity)
        q = layers.modularity(g6(), SPLIT)
        self.assertEqual(layers.spinglass_energy(g6(), SPLIT), -(7 * q + Fraction(4 + 4 + 9 + 9 + 4 + 4, 28)))

    def test_no_edge_is_undefined(self):
        g = layers.SimpleGraph(3, [(0, 0)])
        self.assertIsNone(layers.modularity(g, [0.0, 1.0, 2.0]))
        self.assertEqual(layers.recompute_check(g, [0.0, 1.0, 2.0], math.nan, {"objective": "modularity"})[0], True)

    def test_recompute_tolerance(self):
        spec = {"objective": "modularity", "tol": 1e-12}
        self.assertTrue(layers.recompute_check(g6(), SPLIT, 5 / 14, spec)[0])
        self.assertFalse(layers.recompute_check(g6(), SPLIT, 5 / 14 + 1e-9, spec)[0])
        self.assertFalse(layers.recompute_check(g6(), SPLIT, math.nan, spec)[0])


def _h(xs):
    """-sum x log2 x over the positive x."""
    return -sum(x * math.log2(x) for x in xs if x > 0)


class MapEquation(unittest.TestCase):
    """The two-level map equation (Rosvall and Bergstrom 2008) on cases worked by hand:
    L = q log q - 2 sum q_c log q_c - sum p log p + sum (q_c + P_c) log(q_c + P_c)."""

    def test_undirected_by_hand(self):
        # barbell: m = 7, p = (2, 2, 3, 3, 2, 2) / 14; each triangle exits by one link: q_c = 1/14,
        # P_c = 1/2, q = 1/7
        p = [x / 14 for x in (2, 2, 3, 3, 2, 2)]
        want = (1 / 7) * math.log2(1 / 7) - 4 * (1 / 14) * math.log2(1 / 14) + _h(p) \
            + 2 * (1 / 14 + 1 / 2) * math.log2(1 / 14 + 1 / 2)
        self.assertAlmostEqual(layers.map_equation(g6(), SPLIT), want, delta=1e-15)
        self.assertAlmostEqual(layers.map_equation(g6(True), SPLIT), want, delta=1e-15)   # weights scale out
        # one module: no exit, L = H(p); singletons: q_v = p_v, L = 2 + H(p)
        self.assertAlmostEqual(layers.map_equation(g6(), [0.0] * 6), _h(p), delta=1e-15)
        self.assertAlmostEqual(layers.map_equation(g6(), [float(v) for v in range(6)]), 2 + _h(p), delta=1e-14)
        self.assertIsNone(layers.map_equation(layers.SimpleGraph(3, []), [0.0, 1.0, 2.0]))

    def test_directed_cycle_by_hand(self):
        # the 3-cycle 0 -> 1 -> 2 -> 0: p uniform by symmetry; one module never exits (L = log2 3);
        # each singleton exits by its link and by teleporting elsewhere: q_v = (1/3)(1 - tau / 3)
        tau = layers.MAP_TAU
        fl = layers.teleport_flow(3, [(0, 1, 1.0), (1, 2, 1.0), (2, 0, 1.0)])
        for x in fl.p:
            self.assertAlmostEqual(x, 1 / 3, delta=1e-16)
        self.assertAlmostEqual(layers.map_equation_of(fl, [0.0] * 3), math.log2(3), delta=1e-15)
        q = (1 / 3) * (1 - tau / 3)
        want = 3 * q * math.log2(3 * q) - 6 * q * math.log2(q) + math.log2(3) + 3 * (q + 1 / 3) * math.log2(q + 1 / 3)
        self.assertAlmostEqual(layers.map_equation_of(fl, [0.0, 1.0, 2.0]), want, delta=1e-14)

    def test_dangling_node_by_hand(self):
        # 0 -> 1 only: node 1 always teleports (to 0 or 1 with probability 1/2 each), node 0 with
        # probability tau. p_0 = (tau p_0 + p_1) / 2 gives p_1 = (2 - tau) p_0, p_0 = 1 / (3 - tau).
        tau = layers.MAP_TAU
        fl = layers.teleport_flow(2, [(0, 1, 1.0)])
        p0 = 1 / (3 - tau)
        self.assertAlmostEqual(fl.p[0], p0, delta=1e-16)
        self.assertAlmostEqual(fl.p[1], (2 - tau) * p0, delta=1e-16)
        q0, q1 = p0 * (tau / 2 + 1 - tau), (2 - tau) * p0 / 2
        want = ((q0 + q1) * math.log2(q0 + q1) - 2 * (q0 * math.log2(q0) + q1 * math.log2(q1)) + _h(fl.p)
                + (q0 + fl.p[0]) * math.log2(q0 + fl.p[0]) + (q1 + fl.p[1]) * math.log2(q1 + fl.p[1]))
        self.assertAlmostEqual(layers.map_equation_of(fl, [0.0, 1.0]), want, delta=1e-14)

    def test_both_ways_is_the_directed_flow(self):
        # the teleport objective on an undirected graph is the directed flow of both directions
        g = g6()
        fl = layers.teleport_flow(6, [(a, b, 1.0) for a, b in BARBELL] + [(b, a, 1.0) for a, b in BARBELL])
        self.assertAlmostEqual(layers.map_equation_teleport(g, SPLIT), layers.map_equation_of(fl, SPLIT), delta=1e-15)
        # the teleportation lengthens the description of the split (exits that teleport)
        self.assertGreater(layers.map_equation_teleport(g, SPLIT), layers.map_equation(g, SPLIT))

    def test_against_the_definition_oracle(self):
        # harness/oracles/map_equation.py (a second implementation: numpy's linear solve for the
        # directed flow) on random partitions of every lane fixture, weighted and not
        sys.path.insert(0, os.path.join(HARNESS, "oracles"))
        try:
            import map_equation as me
        except ImportError:
            self.skipTest("numpy is not installed")
        r, n = random.Random(5), 0
        for gid, og, _spec in lane_graphs("louvain_seeds"):
            for w in (False, True):
                g = layers.SimpleGraph.from_objects_graph(og, w)
                arcs = layers.both_ways(g)
                und = _Fx(og)
                und.weights = [float(g.adj[a][b]) for a, b in zip(und.src, und.tgt)]
                und.directed = False
                d = type("D", (), {})()
                d.n, d.directed = g.n, True
                d.src, d.tgt, d.weights = [a for a, _b, _w in arcs], [b for _a, b, _w in arcs], [float(x) for *_ab, x in arcs]
                for _ in range(3):
                    lab = [float(r.randrange(4)) for _ in range(g.n)]
                    self.assertAlmostEqual(layers.map_equation(g, lab), me.map_equation(und, lab, True), delta=1e-12, msg=gid)
                    self.assertAlmostEqual(layers.map_equation_teleport(g, lab), me.map_equation(d, lab, True),
                                           delta=1e-12, msg=gid)
                    n += 1
        self.assertGreater(n, 40)

    def test_moves_and_merges_against_recomputation(self):
        # the gains of layer (b) equal the change of the recomputed map equation, best move and merge
        og = dict((gid, og) for gid, og, _s in lane_graphs("louvain_seeds"))["karate"]
        g = layers.SimpleGraph.from_objects_graph(og, False)
        r = random.Random(2)
        for name in ("map_equation", "map_equation_teleport"):
            lab = [float(r.randrange(5)) for _ in range(g.n)]
            L0 = layers.objective(name, g, lab, 1.0)
            best = max(L0 - layers.objective(name, g, lab[:v] + [B] + lab[v + 1:], 1.0)
                       for v in range(g.n) for B in {lab[u] for u in g.adj[v]} | {99.0} if B != lab[v])
            self.assertAlmostEqual(layers._gains_node(g, lab, name, 1)[0], best, delta=1e-12)
            pairs = {tuple(sorted((lab[v], lab[u]))) for v in range(g.n) for u in g.adj[v] if lab[u] != lab[v]}
            best = max(L0 - layers.objective(name, g, [a if x == b else x for x in lab], 1.0) for a, b in pairs)
            self.assertAlmostEqual(layers._gains_merge(g, lab, name, 1)[0], best, delta=1e-12)

    def test_properties_on_the_barbell(self):
        spec = {"objective": "map_equation", "properties": ["node_optimal", "merge_optimal"], "slack": 1e-10}
        self.assertEqual([ok for _n, ok, _d in layers.property_checks(g6(), SPLIT, spec)], [True] * 3)
        # one triangle cut in two: merging it back shortens the description
        got = {n: ok for n, ok, _d in layers.property_checks(g6(), [0.0, 0.0, 2.0, 1.0, 1.0, 1.0], spec)}
        self.assertFalse(got["merge_optimal"])
        self.assertFalse(got["node_optimal"])
        spec = dict(spec, objective="map_equation_teleport")
        self.assertTrue(layers.prop_merge_optimal(g6(), SPLIT, spec)[0])
        self.assertFalse(layers.prop_merge_optimal(g6(), [0.0, 0.0, 2.0, 1.0, 1.0, 1.0], spec)[0])

    def test_recompute_of_a_reported_codelength(self):
        spec = {"objective": "map_equation", "tol": 1e-12}
        L = layers.map_equation(g6(), SPLIT)
        self.assertTrue(layers.recompute_check(g6(), SPLIT, L, spec)[0])
        self.assertFalse(layers.recompute_check(g6(), SPLIT, L + 1e-9, spec)[0])


class Spinglass(unittest.TestCase):
    """The Hamiltonian of Reichardt and Bornholdt (2006) at gamma as igraph's community_spinglass
    defines it: H = -sum_{i<j} (A_ij - gamma k_i k_j / 2m) delta(c_i, c_j)."""

    def test_gamma_by_hand(self):
        # barbell split: 6 links inside; per triangle the pairs' k_i k_j sum to 4 + 6 + 6 = 16
        for gamma in (0.5, 1.0, 2.0):
            want = -(6 - Fraction(gamma) * 32 / 14)
            self.assertEqual(layers.spinglass_energy(g6(), SPLIT, gamma), want)

    def test_against_igraphs_modularity(self):
        # H = -(m Q_gamma + gamma sum_i k_i^2 / 4m), Q_gamma igraph's modularity at resolution gamma
        try:
            import igraph as ig
        except ImportError:
            self.skipTest("python-igraph is not installed")
        og = dict((gid, og) for gid, og, _s in lane_graphs("louvain_seeds"))["karate"]
        g = layers.SimpleGraph.from_objects_graph(og, False)
        G = ig.Graph(n=og.n, edges=[(a, b) for a, b, _w in og.edges])
        r = random.Random(3)
        sq = sum(float(k) ** 2 for k in g.k)
        for gamma in (0.5, 1.0, 1.5):
            lab = [r.randrange(4) for _ in range(g.n)]
            q = G.modularity(lab, resolution=gamma)
            want = -(float(g.m) * q + gamma * sq / (4 * float(g.m)))
            self.assertAlmostEqual(float(layers.spinglass_energy(g, [float(x) for x in lab], gamma)), want, delta=1e-12)


class Properties(unittest.TestCase):
    spec = {"objective": "modularity", "resolution": 1.0, "slack": 1e-10,
            "properties": ["connected", "node_optimal", "merge_optimal", "dominant"]}

    def test_the_split_has_every_property(self):
        self.assertEqual([ok for _n, ok, _d in layers.property_checks(g6(), SPLIT, self.spec)], [True] * 5)

    def test_planted_faults(self):
        # node 5 moved into the other triangle's group: that group falls in pieces, node 5 gains by
        # moving back, and its label is not its neighbours'
        bad = [0.0, 0.0, 0.0, 1.0, 1.0, 0.0]
        got = {n: ok for n, ok, _d in layers.property_checks(g6(), bad, self.spec)}
        self.assertEqual(got, {"partition": True, "connected": False, "node_optimal": False,
                               "merge_optimal": True, "dominant": False})
        # one triangle split in two: merging them back gains
        got = {n: ok for n, ok, _d in layers.property_checks(g6(), [0.0, 0.0, 2.0, 1.0, 1.0, 1.0], self.spec)}
        self.assertFalse(got["merge_optimal"])
        self.assertFalse(got["node_optimal"])
        self.assertTrue(got["connected"])

    def test_not_a_partition(self):
        got = layers.property_checks(g6(), [0.0] * 5, self.spec)
        self.assertEqual([ok for _n, ok, _d in got], [False] * 5)
        got = layers.property_checks(g6(), [0.0] * 5 + [math.inf], self.spec)
        self.assertFalse(got[0][1])

    def test_groups_k_and_cpm_moves(self):
        self.assertTrue(layers.prop_groups_k(g6(), SPLIT, {"k": 2})[0])
        self.assertFalse(layers.prop_groups_k(g6(), SPLIT, {"k": 3})[0])
        # at CPM gamma 0.1 every node of the split is placed optimally; at gamma 5 a singleton wins
        self.assertTrue(layers.prop_node_optimal(g6(), SPLIT, {"objective": "cpm", "resolution": 0.1})[0])
        self.assertFalse(layers.prop_node_optimal(g6(), SPLIT, {"objective": "cpm", "resolution": 5.0})[0])


class Tests(unittest.TestCase):
    def test_two_sums_of_one_quality_are_one_value(self):
        """The path 0 - 1 - 2 - 3 with weights 1, 1, 158, groups {0, 1} and {2, 3}: the modularity is 631 / 51200, on the
        border of two values of ten places, and NetworkX 3.7 and python-igraph 1.0.0 add it up on either side of it."""
        from fractions import Fraction
        m, inside, degrees = 160, 1 + 158, (3, 317)
        exact = Fraction(inside, m) - sum(Fraction(d, 2 * m) ** 2 for d in degrees)
        self.assertEqual(exact, Fraction(631, 51200))
        self.assertEqual(exact * 10**11 % 10, 5)                                    # a tie of the eleventh place
        one, other = 0.012324218750000058, 0.012324218749999782                     # what the two libraries give
        for x in (one, other):
            self.assertLess(abs(Fraction(x) - exact), Fraction(1, 10**15))
        self.assertNotEqual(round(one, layers.STAT_DIGITS), round(other, layers.STAT_DIGITS))
        a, b = one_value.as_one([one] * 20 + [0.25] * 20, [other] * 20 + [0.25] * 20)
        self.assertEqual(a, b)
        self.assertTrue(all(p == 1.0 for _t, _x, p in layers.two_sample(a, b)))
        # plants: another quality stays another value, 2e-10 away as well as far away, and on either side
        for shift in (2e-10, -2e-10, 1e-3):
            a, b = one_value.as_one([one] * 20, [other + shift] * 20)
            self.assertNotEqual(a, b, shift)
            self.assertTrue(all(p < 1e-8 for _t, _x, p in layers.two_sample(a, b)), shift)
        nan, inf = math.nan, math.inf
        a, b = one_value.as_one([nan, inf, -inf, 1.0], [1.0 + 2e-16, inf])
        self.assertTrue(a[0] != a[0] and a[1:] == [inf, -inf, 1.0] and b == [1.0, inf])
        # no chain: values each within the step of the next are not all one, a group is no wider than the step
        a, _b = one_value.as_one([0.0, 0.7e-10, 1.4e-10, 2.1e-10], [])
        self.assertEqual(a, [0.0, 0.0, 1.4e-10, 1.4e-10])

    def test_against_scipy(self):
        from scipy import stats
        rng = random.Random(3)
        for shift in (0.0, 0.2, 1.0):
            a = [rng.gauss(0, 1) for _ in range(200)]
            b = [rng.gauss(shift, 1) for _ in range(180)]
            d, p = layers.ks_2samp(a, b)
            ref = stats.ks_2samp(a, b, method="asymp")
            self.assertAlmostEqual(d, ref.statistic, places=12)
            # Stephens' correction is a little more conservative than SciPy's plain asymptotics
            self.assertGreaterEqual(p, ref.pvalue * 0.5)
            self.assertLessEqual(p, max(ref.pvalue * 3, 1e-300))
        for df, x in ((1, 3.84), (5, 11.07), (12, 40.0), (3, 0.5)):
            self.assertAlmostEqual(layers.gammaincc(df / 2, x / 2), stats.chi2.sf(x, df), places=10)
        a = [1] * 50 + [2] * 30 + [3] * 20
        b = [1] * 30 + [2] * 40 + [3] * 30
        stat, df, p = layers.chi2_homogeneity(a, b)
        ref = stats.chi2_contingency([[50, 30, 20], [30, 40, 30]], correction=False)
        self.assertAlmostEqual(stat, ref.statistic, places=10)
        self.assertEqual(df, ref.dof)
        self.assertAlmostEqual(p, ref.pvalue, places=10)

    def test_laws(self):
        rng = random.Random(5)
        outcomes = [0.40, 0.41, 0.42]
        a = [rng.choice(outcomes) for _ in range(200)]
        b = [rng.choice(outcomes) for _ in range(200)]
        self.assertTrue(all(p > 0.01 for _t, _x, p in layers.two_sample(a, b)))
        # always the most frequent answer, or one of the three uniformly at another weight
        self.assertTrue(any(p < 1e-6 for _t, _x, p in layers.two_sample([0.41] * 200, a)))
        c = [rng.choices(outcomes, [0.6, 0.3, 0.1])[0] for _ in range(200)]
        self.assertTrue(any(p < 1e-6 for _t, _x, p in layers.two_sample(c, a)))

    def test_holm(self):
        self.assertEqual(layers.holm([0.0001, 0.02, 0.0004, 0.9], 0.001), [True, False, False, False])
        self.assertEqual(layers.holm([0.0001, 0.0002], 0.001), [True, True])
        self.assertEqual(layers.holm([], 0.001), [])

    def test_blocks_round_trip(self):
        bs = [[0.4, 0.0, 1.0], [], [0.3, 1.0, 1.0]]
        self.assertEqual(layers.blocks(layers.encode_blocks(bs)), bs)
        with self.assertRaises(layers.LayerError):
            layers.blocks([3.0, 1.0])
        with self.assertRaises(layers.LayerError):
            layers.blocks([1.5, 1.0])


def _dense_brute(g, nodes, objective, resolution):
    """A second implementation of layers' `dense`, by its definition read top down: memoized on
    frozensets, every split of a set into two, rational arithmetic. Slow; for a few nodes only."""
    r = Fraction(float(resolution))
    norm = (lambda S: sum((g.k[v] for v in S), Fraction(0))) if objective == "modularity" else len
    gamma = r / (2 * g.m) if objective == "modularity" else r
    C = frozenset(nodes)

    def e(A, B):
        return sum((w for a in A for b, w in g.adj[a].items() if b in B), Fraction(0))

    def well(S):
        return e(S, C - S) >= gamma * norm(S) * (norm(C) - norm(S))
    memo = {}

    def dense(S):
        if S not in memo:
            if len(S) == 1:
                memo[S] = True
            else:
                xs = sorted(S)
                memo[S] = any(dense(X) and dense(S - X) and well(X) and well(S - X)
                              and e(X, S - X) >= gamma * norm(X) * norm(S - X)
                              for k in range(1, len(xs)) for X in map(frozenset, itertools.combinations(xs, k))
                              if xs[0] in X)
        return memo[S]
    return dense(C)


class LeidenDense(unittest.TestCase):
    """The Leiden refinement's density (layers.prop_dense): hand-worked cases, a second
    implementation, and its teeth (partitions that are connected, node optimal and merge optimal
    and still are no outcome of a stable Leiden iteration)."""
    CYCLE4 = [(0, 1), (1, 2), (2, 3), (3, 0)]

    def dense(self, n, edges, lab, objective, gamma):
        g = layers.SimpleGraph(n, edges)
        return layers.prop_dense(g, lab, {"objective": objective, "resolution": gamma})[0]

    def test_path_of_three_by_hand(self):
        # a - b - c in one group, CPM: the only tree is {a} + {b, c} (or its mirror): E = 1 >= 2 gamma,
        # and {a} well connected, 1 >= gamma * 1 * 2: dense exactly when gamma <= 1/2
        P3 = [(0, 1), (1, 2)]
        self.assertTrue(self.dense(3, P3, [0.0] * 3, "cpm", 0.5))
        self.assertFalse(self.dense(3, P3, [0.0] * 3, "cpm", 0.5000001))

    def test_four_cycle_by_hand(self):
        # The 4-cycle in one group, CPM. gamma 0.5: {a} + path {b, c, d}, E = 2 >= 0.5 * 3, the path
        # {b} + {c, d}, E = 1 >= 0.5 * 2, and every part well connected to the cycle ({c, d}: 2 >= 0.5 * 2
        # * 2). gamma 0.6: a node and the path fail inside the path (1 < 0.6 * 2), two edges fail
        # (2 < 0.6 * 2 * 2), two opposite nodes have no edge: no tree. Yet the group is connected and
        # node optimal at 0.6 (a node alone gains (3 gamma - 2) / m < 0), and python-igraph's Leiden at
        # CPM 0.6 never returns it (two groups of two, 200 seeds): what only `dense` rejects.
        lab = [0.0] * 4
        self.assertTrue(self.dense(4, self.CYCLE4, lab, "cpm", 0.5))
        self.assertFalse(self.dense(4, self.CYCLE4, lab, "cpm", 0.6))
        g = layers.SimpleGraph(4, self.CYCLE4)
        spec = {"objective": "cpm", "resolution": 0.6, "slack": 0}
        for name in ("connected", "node_optimal", "merge_optimal"):
            self.assertTrue(layers.PROPERTIES[name](g, lab, spec)[0], name)

    def test_five_cycle_modularity(self):
        # The 5-cycle in one group at modularity 1: gamma = 1 / 2m = 1/10, ||S|| = 2 |S|. A node and the
        # 4-path pass (E = 2 >= 0.1 * 2 * 8), but the 4-path splits only with E = 1 against ||X|| ||T||
        # of 12 or 16 (1 < 1.2), and an edge and the 3-path fail (2 < 0.1 * 4 * 6): not dense, though
        # connected and node optimal
        C5 = [(0, 1), (1, 2), (2, 3), (3, 4), (4, 0)]
        g = layers.SimpleGraph(5, C5)
        lab = [0.0] * 5
        spec = {"objective": "modularity", "resolution": 1.0, "slack": 0}
        self.assertTrue(layers.prop_node_optimal(g, lab, spec)[0])
        self.assertFalse(layers.prop_dense(g, lab, spec)[0])
        self.assertFalse(_dense_brute(g, list(range(5)), "modularity", 1.0))

    def test_singletons_and_cliques(self):
        K5 = [(a, b) for a in range(5) for b in range(a + 1, 5)]
        self.assertTrue(self.dense(5, K5, [0.0] * 5, "cpm", 0.9))
        self.assertTrue(self.dense(5, K5, [float(v) for v in range(5)], "cpm", 5.0))
        self.assertFalse(self.dense(5, K5, [0.0] * 5, "cpm", 1.01))       # every split: E = |X||T| < gamma |X||T|

    def test_disconnected_group_is_not_dense(self):
        # group 0 is {0, 1, 2, 4, 5}: the triangle and the two nodes cut off with node 3
        self.assertFalse(self.dense(6, BARBELL, [0.0, 0.0, 0.0, 1.0, 0.0, 0.0], "cpm", 0.01))

    def test_a_search_out_of_budget_is_reported_not_decided(self):
        # a ring of 13 is dense at CPM 0.02 (the search finds a tree) and not at 0.1 (an arc of two
        # nodes has 2 edges out against 0.1 * 2 * 11, so no two arcs make the ring): both decided.
        # With no budget for the search a group above DENSE_MAX nodes is not decided, and said so,
        # while one within it is decided by the subsets, either way
        n = layers.DENSE_MAX + 1
        ring = [(v, (v + 1) % n) for v in range(n)]
        low, high = {"objective": "cpm", "resolution": 0.02}, {"objective": "cpm", "resolution": 0.1}
        self.assertEqual(layers.prop_dense(layers.SimpleGraph(n, ring), [0.0] * n, low), (True, ""))
        self.assertFalse(layers.prop_dense(layers.SimpleGraph(n, ring), [0.0] * n, high)[0])
        with unittest.mock.patch.object(layers, "DENSE_WORK", 3):
            for spec in (low, high):
                ok, detail = layers.prop_dense(layers.SimpleGraph(n, ring), [0.0] * n, spec)
                self.assertTrue(ok)
                self.assertIn("not decided on 1 group(s) of 13 to 13 nodes", detail)
            small = [(v, (v + 1) % 12) for v in range(12)]
            self.assertEqual(layers.prop_dense(layers.SimpleGraph(12, small), [0.0] * 12, low), (True, ""))
            # 12 nodes at 0.1: arcs of one and two nodes only (three: 2 < 0.1 * 3 * 9)
            self.assertFalse(layers.prop_dense(layers.SimpleGraph(12, small), [0.0] * 12, high)[0])

    def test_a_group_the_search_cannot_finish_stays_not_decided(self):
        # two cliques of 15 joined by one edge, one group, CPM 0.3: every subset of a clique of up
        # to 8 nodes is a dense, well-connected part (tens of thousands), and the search ends on
        # its budget with neither a tree nor the proof that there is none. 30 nodes are far past the
        # subsets: the group is reported as not decided, and `dense` neither fails nor claims it.
        K = [(a, b) for a in range(15) for b in range(a + 1, 15)]
        g = layers.SimpleGraph(30, K + [(a + 15, b + 15) for a, b in K] + [(0, 15)])
        self.assertEqual(layers.dense_tree(g, list(range(30)), "cpm", 0.3, 0.0), (None, None))
        self.assertEqual(layers.prop_dense(g, [0.0] * 30, {"objective": "cpm", "resolution": 0.3}),
                         (True, "not decided on 1 group(s) of 30 to 30 nodes"))
        # beside a second group that is decided and not dense (a path of five: an end node has 1 edge
        # out against 0.3 * 1 * 4), the property fails
        g2 = layers.SimpleGraph(35, K + [(a + 15, b + 15) for a, b in K] + [(0, 15)]
                                + [(30, 31), (31, 32), (32, 33), (33, 34)])
        ok, detail = layers.prop_dense(g2, [0.0] * 30 + [1.0] * 5, {"objective": "cpm", "resolution": 0.3})
        self.assertFalse(ok)
        self.assertIn("group 1 (5 nodes)", detail)

    def test_where_the_search_does_not_apply(self):
        # a slack above gamma ||X|| ||T|| lets two parts without an edge merge, so the search (which
        # tries only pairs joined by an edge) steps aside: the subsets decide up to DENSE_MAX nodes,
        # a larger group is not decided
        path = [(v, v + 1) for v in range(13)]
        g = layers.SimpleGraph(14, path)
        size, gamma, eps, wt = layers._dense_setup(g, list(range(14)), "cpm", 0.01, 1.0)
        self.assertEqual(layers._dense_search(size, gamma, eps, wt, 10 ** 6), (None, None))
        ok, detail = layers.prop_dense(g, [0.0] * 14, {"objective": "cpm", "resolution": 0.01, "slack": 1.0})
        self.assertTrue(ok)
        self.assertIn("not decided", detail)
        g5 = layers.SimpleGraph(5, path[:4])
        self.assertEqual(layers.prop_dense(g5, [0.0] * 5, {"objective": "cpm", "resolution": 0.01, "slack": 1.0}),
                         (True, ""))

    def test_the_search_against_the_subsets(self):
        # every answer of the search is the subsets' answer (2 to 11 nodes, weighted and not, both
        # objectives, both answers), under any budget: a search cut short says None, never the wrong
        # answer; and every tree it returns passes the separate checker
        rng = random.Random(20261223)
        seen = {True: 0, False: 0, None: 0}
        cut_short = 0
        for _ in range(1500):
            n = rng.randint(2, 11)
            p = rng.choice([0.25, 0.4, 0.55, 0.8])
            edges = [(a, b, rng.choice([1.0, 2.0, 0.5, 3.0])) for a in range(n) for b in range(a + 1, n)
                     if rng.random() < p]
            if not edges:
                continue
            g = layers.SimpleGraph(n, edges, weighted=rng.random() < 0.5)
            nodes = rng.sample(range(n), rng.randint(2, n))
            for objective, r in (("cpm", rng.choice([0.05, 0.1, 0.2, 0.3, 0.5, 0.8, 1.0])),
                                 ("modularity", rng.choice([0.25, 0.5, 1.0, 2.0, 3.0]))):
                slack = rng.choice([0.0, 0.0, 1e-10])
                size, gamma, eps, wt = layers._dense_setup(g, nodes, objective, r, slack)
                want = layers._dense_subsets(size, gamma, eps, wt)
                got, _tree = layers._dense_search(size, gamma, eps, wt, 10 ** 9)
                seen[got] += 1
                self.assertIn(got, (want, None), (n, edges, nodes, objective, r, slack))
                for work in (0, 1, 3, 10, 30):
                    part, _ = layers._dense_search(size, gamma, eps, wt, work)
                    self.assertIn(part, (want, None), (work, n, edges, nodes, objective, r, slack))
                    cut_short += part is None and got is not None
                ans, tree = layers.dense_tree(g, nodes, objective, r, slack)
                self.assertEqual(ans, want)
                if got:
                    self.assertEqual(layers.dense_tree_problem(g, nodes, tree, objective, r, slack), "")
        self.assertGreater(min(seen[True], seen[False]), 500, seen)
        self.assertGreater(seen[None], 20, seen)           # a node of strength 0: the subsets decide
        self.assertGreater(cut_short, 500)

    def test_the_search_against_the_subsets_past_twelve_nodes(self):
        # 13 and 14 nodes, where the lane's subsets stop: the subsets run here all the same (3^14
        # pairs) and give the search's answer, both answers among them
        rng = random.Random(1213)
        seen = {True: 0, False: 0}
        for i in range(8):
            n = 13 + i % 2
            p = [0.2, 0.3, 0.45, 0.6][i % 4]
            edges = [(a, b) for a in range(n) for b in range(a + 1, n) if rng.random() < p]
            edges += [(v, v + 1) for v in range(n - 1)]              # connected
            g = layers.SimpleGraph(n, edges)
            for r in (0.15, 0.3, 0.45):
                size, gamma, eps, wt = layers._dense_setup(g, list(range(n)), "cpm", r, 0.0)
                got, _tree = layers._dense_search(size, gamma, eps, wt, 10 ** 9)
                self.assertIsNotNone(got)
                self.assertEqual(got, layers._dense_subsets(size, gamma, eps, wt), (n, edges, r))
                seen[got] += 1
        self.assertGreater(min(seen.values()), 3, seen)

    @staticmethod
    def cycle_dense(n, gamma):
        """Whether the n-cycle in one group is dense under CPM, by hand: a part is an arc (two parts
        without an edge do not merge), an arc of j < n nodes has two edges out, so it is well connected
        when 2 >= gamma j (n - j), two neighbouring arcs of a and b nodes share one edge, and the
        last two share two."""
        gamma = Fraction(gamma)
        well = [None] + [2 >= gamma * j * (n - j) for j in range(1, n)]
        arc = [False] * n
        for j in range(1, n):
            arc[j] = well[j] and (j == 1 or any(arc[a] and arc[j - a] and 1 >= gamma * a * (j - a) for a in range(1, j)))
        return any(arc[a] and arc[n - a] and 2 >= gamma * a * (n - a) for a in range(1, n))

    def test_cycles_of_any_length_by_hand(self):
        # cycles of 3 to 40 nodes, far past the subsets' 12: the answer worked out on arcs (above)
        # against the search, with both answers past 12 nodes and no cycle left undecided
        seen = {True: 0, False: 0}
        for n in range(3, 41):
            ring = [(v, (v + 1) % n) for v in range(n)]
            g = layers.SimpleGraph(n, ring)
            for num in (2, 5, 10, 20, 30, 50, 80, 120, 200, 300, 450, 600):
                gamma = float(Fraction(num, 1000))
                ans, tree = layers.dense_tree(g, list(range(n)), "cpm", gamma, 0.0)
                self.assertEqual(ans, self.cycle_dense(n, Fraction(gamma)), (n, num))
                if ans:
                    self.assertEqual(layers.dense_tree_problem(g, list(range(n)), tree, "cpm", gamma, 0.0), "")
                if n > layers.DENSE_MAX:
                    seen[ans] += 1
        self.assertGreater(min(seen.values()), 40, seen)

    def test_the_tree_checker_has_teeth(self):
        # the 4-cycle at CPM 0.5 with the tree of the hand-worked case, then three faulty trees
        g = layers.SimpleGraph(4, self.CYCLE4)
        nodes = [0, 1, 2, 3]
        self.assertEqual(layers.dense_tree_problem(g, nodes, (0, (1, (2, 3))), "cpm", 0.5, 0.0), "")
        self.assertIn("holds 3 of", layers.dense_tree_problem(g, nodes, (1, (2, 3)), "cpm", 0.5, 0.0))
        self.assertIn("lowers the quality", layers.dense_tree_problem(g, nodes, ((0, 2), (1, 3)), "cpm", 0.5, 0.0))
        self.assertIn("share node", layers.dense_tree_problem(g, nodes, ((0, 1), (1, (2, 3))), "cpm", 0.5, 0.0))
        # two triangles joined by an edge at CPM 0.4: a triangle has 1 edge out against 0.4 * 3 * 3
        tri = [(0, 1), (1, 2), (2, 0), (3, 4), (4, 5), (5, 3), (2, 3)]
        g6 = layers.SimpleGraph(6, tri)
        self.assertIn("not well connected",
                      layers.dense_tree_problem(g6, list(range(6)), (((0, 1), 2), ((3, 4), 5)), "cpm", 0.4, 0.0))
        self.assertIn("not in the community", layers.dense_tree_problem(g6, [0, 1, 2], ((0, 1), 5), "cpm", 0.1, 0.0))

    def test_against_the_second_implementation(self):
        rng = random.Random(20261222)
        seen = {True: 0, False: 0}
        for _ in range(400):
            n = rng.randint(2, 7)
            edges = [(a, b) for a in range(n) for b in range(a + 1, n) if rng.random() < 0.55]
            if not edges:
                continue
            w = [(a, b, rng.choice([1.0, 2.0, 0.5])) for a, b in edges]
            g = layers.SimpleGraph(n, w, weighted=True)
            k = rng.randint(1, 3)
            lab = [float(rng.randrange(k)) for _ in range(n)]
            for objective, gamma in (("cpm", rng.choice([0.1, 0.3, 0.5, 0.8])), ("modularity", rng.choice([0.5, 1.0, 2.0]))):
                got = layers.prop_dense(g, lab, {"objective": objective, "resolution": gamma})[0]
                want = all(_dense_brute(g, nodes, objective, gamma) for nodes in layers.groups_of(lab).values())
                self.assertEqual(got, want, (n, w, lab, objective, gamma))
                seen[got] += 1
        self.assertGreater(min(seen.values()), 50, seen)


def lane_graphs(entry_key):
    spec = {k: s for _a, k, s in refs.load_manifest(HARNESS)}[entry_key]
    for gid, g in sorted(randomized.lane_fixtures(HARNESS, spec).items()):
        og = objects.Graph.from_csv(g["path"], g["n"], g["directed"], g["weighted"])
        yield gid, og, spec


class _Fx:
    """An objects.Graph read as the oracles read a fixture (n, src, tgt, weights, weighted)."""

    def __init__(self, og):
        self.n, self.weighted = og.n, og.weighted
        self.src = [a for a, _b, _w in og.edges]
        self.tgt = [b for _a, b, _w in og.edges]
        self.weights = [w for _a, _b, w in og.edges]


class ReferencePartitions(unittest.TestCase):
    """Every property of an entry holds on the reference tools' own partitions of every lane
    fixture (20 seeds each): the checks accept what a correct method returns."""

    def _check(self, key, run, seeds=20):
        n = 0
        for gid, og, spec in lane_graphs(key):
            r = spec["randomized"]
            g = layers.SimpleGraph.from_objects_graph(og, bool(r.get("weighted")))
            for s in range(seeds):
                lab = run(og, r, s)
                for name, ok, detail in layers.property_checks(g, lab, r):
                    self.assertTrue(ok, f"{key} {gid} seed {s}: {name}: {detail}")
            n += 1
        self.assertGreater(n, 3, key)

    def test_networkx(self):
        import networkx as nx

        def graph(og, r):
            G = nx.Graph()
            G.add_nodes_from(range(og.n))
            G.add_weighted_edges_from((a, b, w if r.get("weighted") else 1.0) for a, b, w in og.edges)
            return G, ("weight" if r.get("weighted") else None)

        def labels(groups, n):
            lab = [0.0] * n
            for i, c in enumerate(groups):
                for v in c:
                    lab[v] = float(i)
            return lab

        def louvain(og, r, s):
            G, w = graph(og, r)
            return labels(nx.community.louvain_communities(G, weight=w, resolution=r["resolution"], seed=s), og.n)

        def lpa(og, r, s):
            G, w = graph(og, r)
            return labels(nx.community.asyn_lpa_communities(G, weight=w, seed=s), og.n)

        def fast(og, r, s):
            G, w = graph(og, r)
            return labels(nx.community.fast_label_propagation_communities(G, weight=w, seed=s), og.n)
        for key in ("louvain_seeds", "louvain_seeds_weighted", "louvain_seeds_resolution", "louvain_modularity",
                    "louvain_modularity_resolution"):
            self._check(key, louvain)
        self._check("label_prop_retention_seeds", lpa)
        self._check("label_prop_fast_seeds", fast)

        def fluid(og, r, s):
            G, _w = graph(og, r)
            return labels(nx.community.asyn_fluidc(G, r["k"], seed=s), og.n)
        self._check("fluid_seeds", fluid)

    def test_pyigraph(self):
        try:
            import igraph as ig
        except ImportError:
            self.skipTest("python-igraph is not installed")

        def run_lpa(og, r, s, variant):
            g = ig.Graph(n=og.n, edges=[(a, b) for a, b, _w in og.edges])
            w = [x for _a, _b, x in og.edges] if r.get("weighted") else None
            random.seed(s)
            return ig.GraphBase.community_label_propagation(g, weights=w, variant=variant)

        def run(fn):
            def go(og, r, s):
                g = ig.Graph(n=og.n, edges=[(a, b) for a, b, _w in og.edges])
                w = [x for _a, _b, x in og.edges] if r.get("weighted") else None
                random.seed(s)
                return [float(x) for x in fn(g, w, r).membership]
            return go
        for key in ("louvain_seeds", "louvain_seeds_weighted", "louvain_seeds_resolution", "louvain_modularity",
                    "louvain_modularity_resolution"):
            self._check(key, run(lambda g, w, r: g.community_multilevel(weights=w, resolution=r["resolution"])))
        for key in ("leiden_seeds", "leiden_seeds_weighted"):
            self._check(key, run(lambda g, w, r: g.community_leiden(objective_function="modularity", weights=w,
                                                                    n_iterations=-1)))
        self._check("leiden_seeds_cpm", run(lambda g, w, r: g.community_leiden(
            objective_function="CPM", weights=w, n_iterations=-1, resolution=r["resolution"])))
        for key, variant in (("label_prop_seeds", "dominance"), ("label_prop_retention_seeds", "retention"),
                             ("label_prop_fast_seeds", "fast")):
            self._check(key, lambda og, r, s, variant=variant: [float(x) for x in run_lpa(og, r, s, variant)])
        self._check("fluid_seeds", run(lambda g, w, r: g.community_fluid_communities(r["k"])))
        self._check("spinglass_quality", run(lambda g, w, r: g.community_spinglass(weights=w)), seeds=5)

    def test_leidenalg(self):
        # the Leiden entries' properties (dense among them) on leidenalg's own partitions (GPL: run as a
        # black box), the second source of leiden_seeds, _weighted and _cpm
        try:
            import igraph as ig
            import leidenalg as la
        except ImportError:
            self.skipTest("leidenalg is not installed")

        def run(og, r, s):
            g = ig.Graph(n=og.n, edges=[(a, b) for a, b, _w in og.edges])
            w = [x for _a, _b, x in og.edges] if r.get("weighted") else None
            if r["objective"] == "cpm":
                p = la.find_partition(g, la.CPMVertexPartition, weights=w, resolution_parameter=r["resolution"],
                                      n_iterations=-1, seed=s)
            else:
                p = la.find_partition(g, la.ModularityVertexPartition, weights=w, n_iterations=-1, seed=s)
            return [float(x) for x in p.membership]
        for key in ("leiden_seeds", "leiden_seeds_weighted", "leiden_seeds_cpm"):
            self._check(key, run)

    def test_networkit_leiden(self):
        # NetworKit's ParallelLeiden (one thread, iterated until stable) meets the same properties: a
        # third library, permissive, recorded in harness/randomized.md (no CPM)
        try:
            import networkit as nk
        except ImportError:
            self.skipTest("networkit is not installed")

        def run(og, r, s):
            nk.setNumberOfThreads(1)
            nk.setSeed(s, False)
            G = nk.Graph(og.n, weighted=bool(r.get("weighted")))
            for a, b, x in og.edges:
                G.addEdge(a, b, x) if r.get("weighted") else G.addEdge(a, b)
            alg = nk.community.ParallelLeiden(G, iterations=100, randomize=True, gamma=r["resolution"])
            alg.run()
            return [float(x) for x in alg.getPartition().getVector()]
        for key in ("leiden_seeds", "leiden_seeds_weighted"):
            self._check(key, run, seeds=10)

    def test_infomap(self):
        # infomap_quality's block on Infomap's own partitions with its flow (every link both ways,
        # teleportation 0.15 to nodes, recorded): merge optimal, and the codelength Infomap reports is
        # the map equation of its partition within the entry's tol (layer (a) on a second library)
        try:
            from infomap import Infomap
        except ImportError:
            self.skipTest("infomap is not installed")
        import warnings
        reported = []

        def run(og, r, s):
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                im = Infomap(two_level=True, directed=True, silent=True, num_trials=10, seed=s + 1,
                             recorded_teleportation=True, teleportation_probability=0.15, to_nodes=True)
                for v in range(og.n):
                    im.add_node(v)
                for a, b, _w in og.edges:
                    im.add_link(a, b, 1.0)
                    im.add_link(b, a, 1.0)
                im.run()
                mods = im.get_modules()
                lab = [float(mods[v]) for v in range(og.n)]
                reported.append((og, r, lab, im.codelength))
            return lab
        self._check("infomap_quality", run, seeds=5)
        for og, r, lab, length in reported:
            g = layers.SimpleGraph.from_objects_graph(og, False)
            ok, detail = layers.recompute_check(g, lab, length, r)
            self.assertTrue(ok, detail)

    def test_definition(self):
        sys.path.insert(0, os.path.join(HARNESS, "oracles"))
        import communities_definition_oracle as d

        def run(variant):
            def go(og, r, s):
                adj = d.adjacency(_Fx(og), bool(r.get("weighted")))
                return [float(x) for x in d.RULES[variant](adj, random.Random(s))]
            return go
        for key, variant in (("label_prop_seeds", "dominance"), ("label_prop_retention_seeds", "retention"),
                             ("label_prop_fast_seeds", "fast")):
            self._check(key, run(variant))


class IgraphFastStart(unittest.TestCase):
    """The reason on the pyigraph side of label_prop_fast_seeds: igraph's fast variant follows the law
    of the queue started in index order. The definition oracle's rule with that start has the law of
    igraph's golden seed samples on every lane fixture (Holm over all tests at the entry's alpha), and
    with the paper's random start it does not on les_miserables."""

    def setUp(self):
        sys.path.insert(0, os.path.join(HARNESS, "oracles"))
        import communities_definition_oracle as d
        self.d = d
        self.spec = {k: s for _a, k, s in refs.load_manifest(HARNESS)}["label_prop_fast_seeds"]

    def _sample(self, og, start):
        r = self.spec["randomized"]
        g = layers.SimpleGraph.from_objects_graph(og, False)
        adj = self.d.adjacency(_Fx(og), False)
        out = []
        for s in range(r["seeds"]):
            lab = [float(x) for x in self.d.fast(adj, random.Random(s), start)]
            out.append(tuple(layers.statistic(n, g, lab, r) for n in r["statistics"]))
        return out

    def _pvalues(self, a, b):
        return [p for j in range(len(self.spec["randomized"]["statistics"]))
                for _t, _x, p in layers.two_sample([t[j] for t in a], [t[j] for t in b])]

    def test_index_start_has_igraphs_law(self):
        ps, n = [], 0
        for gid, og, _spec in lane_graphs("label_prop_fast_seeds"):
            ig = randomized.reference_sample(HARNESS, "pyigraph", gid, "label_prop_fast_seeds",
                                             randomized.block_size(self.spec))
            if ig is None:
                continue
            n += 1
            ps += self._pvalues(self._sample(og, "index"), ig)
        self.assertGreaterEqual(n, 15)
        self.assertFalse(any(layers.holm(ps, self.spec["randomized"]["alpha"])))

    def test_random_start_has_not(self):
        og = dict((gid, og) for gid, og, _s in lane_graphs("label_prop_fast_seeds"))["les_miserables"]
        ig = randomized.reference_sample(HARNESS, "pyigraph", "les_miserables", "label_prop_fast_seeds",
                                         randomized.block_size(self.spec))
        self.assertLess(min(self._pvalues(self._sample(og, "random"), ig)), 1e-20)


class AgreementByLaw(unittest.TestCase):
    """scripts/agreement.py compares two seed samples by law: igraph's and NetworkX's Louvain agree
    on karate and differ on florentine (the manifest's differs_on, with its reason)."""

    def test_louvain(self):
        import sys
        sys.path.insert(0, os.path.join(config.REPO, "scripts"))
        import agreement
        spec = {k: s for _a, k, s in refs.load_manifest(HARNESS)}["louvain_seeds"]
        self.assertIn("florentine", spec["oracles"]["networkx"]["differs_on"])

        def side(oracle, fx):
            path = refs.golden_path(HARNESS, oracle, fx, "louvain_seeds")
            return refs.mode_values(refs.reference_block(refs.parse_golden(path), spec), "distribution")
        got = {fx: agreement.compare_sides(spec, side("pyigraph", fx), side("networkx", fx), False, False, {})[0]
               for fx in ("karate", "florentine")}
        self.assertEqual(got, {"karate": "agree", "florentine": "differs"})


class ManifestSpecs(unittest.TestCase):
    def test_every_block_is_valid_and_samples_are_read(self):
        n = 0
        for _a, key, spec in randomized.entries(HARNESS):
            self.assertEqual(randomized.spec_problems(key, spec), [], key)
            if not spec["randomized"].get("statistics"):
                continue
            for gid in randomized.lane_fixtures(HARNESS, spec):
                for oracle in spec["oracles"]:
                    smp = randomized.reference_sample(HARNESS, oracle, gid, key, randomized.block_size(spec))
                    if smp is not None:
                        n += 1
                        self.assertEqual(len(smp), spec["randomized"]["seeds"], (key, gid, oracle))
                        self.assertTrue(all(len(t) == len(spec["randomized"]["statistics"]) for t in smp))
        self.assertGreaterEqual(n, 30)

    def test_spec_problems(self):
        base = {"compare": "distribution", "randomized": {
            "returns": "quality_labels", "objective": "modularity", "properties": ["connected"],
            "statistics": ["quality"], "seeds": 200, "alpha": 0.001}}
        self.assertEqual(randomized.spec_problems("e", base), [])
        bad = json.loads(json.dumps(base))
        bad["randomized"].update(alpha=0.2, seeds=10, properties=["nope"], extra=1)
        self.assertEqual(len(randomized.spec_problems("e", bad)), 4)
        self.assertTrue(randomized.spec_problems("e", {"compare": "distribution"}))


if __name__ == "__main__":
    unittest.main()
