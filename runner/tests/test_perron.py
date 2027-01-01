"""runner/perron.py: proven bounds for the largest eigenvalue, and the judges that rest on them, on networks whose weights lie so
far apart that an eigenvalue solver is off."""
import math
import random
import unittest
from fractions import Fraction
from pathlib import Path

import numpy as np

from runner import again, declared, in_words, objects, perron, proven, words


def cycle(weights, chords=()):
    n = len(weights)
    return objects.Graph(n, True, [(i, (i + 1) % n, w) for i, w in enumerate(weights)] + list(chords), True)


def matrix(g):
    a = np.zeros((g.n, g.n))
    for s, t, w in g.edges:
        a[t, s] += w
    return a


def due(weights):
    """The vector of a cycle: x at the next node is w x over the geometric mean; largest number 1."""
    mean = math.fsum(map(math.log, weights)) / len(weights)
    logs = [0.0]
    for w in weights[:-1]:
        logs.append(logs[-1] + math.log(w) - mean)
    return [math.exp(x - max(logs)) for x in logs]


def far_apart(n, seed=4):
    rng = random.Random(seed)
    w = [10 ** rng.uniform(-6, 5.95) for _ in range(n)]
    w[1], w[n // 2] = 1e-6, 9e5
    return w


LONG, FIVE = far_apart(181), [1e-6, 9e5, 1e-6, 9e5, 1.0]


class Bounds(unittest.TestCase):
    def test_they_hold_the_eigenvalue_of_a_cycle_in_fractions(self):
        """The n-th power of it is the product of the weights."""
        for w in (FIVE, far_apart(30), LONG):
            low, high, *_ = perron.enclosure(matrix(cycle(w)))
            product = math.prod(map(Fraction, w))
            self.assertLessEqual(Fraction(low) ** len(w), product)
            self.assertGreaterEqual(Fraction(high) ** len(w), product)
            self.assertTrue(perron.met(low, high))

    def test_the_solver_is_off_on_the_long_one_and_not_on_five_nodes(self):
        self.assertIs(perron.solver_is_off(matrix(cycle(LONG))), True)
        self.assertIs(perron.solver_is_off(matrix(cycle(FIVE))), False)
        self.assertIsNone(perron.solver_is_off(-matrix(cycle(FIVE))))

    def test_random_matrices_of_every_scale_and_in_parts(self):
        rng = np.random.default_rng(5)
        for _ in range(150):
            n = int(rng.integers(1, 25))
            a = (rng.random((n, n)) < rng.choice([0.05, 0.2, 0.7])) * np.exp(rng.normal(size=(n, n)) * rng.choice([0, 1, 4]))
            low, high, _parts = perron.radius(a)
            self.assertTrue(perron.met(low, high))
            self.assertAlmostEqual((low + high) / 2, max(np.linalg.eigvals(a).real, default=0), delta=1e-3 * max(high, 1))

    def test_the_vector_and_its_bound(self):
        for w in (FIVE, far_apart(30), LONG):
            x, err = perron.vector(matrix(cycle(w)))
            self.assertLess(err, 1e-8)
            self.assertLessEqual(max(abs(p / q - 1) for p, q in zip(x, due(w))), max(err, 1e-11))

    def test_eigenvalues_of_any_signs_are_given_only_with_a_bound(self):
        got, off = perron.values([[0, 1], [-1, 0]])
        self.assertAlmostEqual(max(got.imag), 1, delta=off + 1e-15)
        self.assertIsNone(perron.values([[1, 1], [-1, -1]]))            # one vector for an eigenvalue that is there twice
        self.assertEqual(perron.values([[0, 1], [0, 0]])[0].tolist(), [0, 0])       # two parts, each by itself
        long = perron.values(matrix(cycle([-LONG[0], *LONG[1:]])))
        self.assertTrue(long is None or long[1] > 1)


class SmallShares(unittest.TestCase):
    """The communicability betweenness where the exponential of the ties spans many places."""

    def test_a_path_of_twelve(self):
        """Seed 20270216002, s003_path: runner/again.py gave up on it, and the definition stood there without a judge."""
        from runner import again, objects, proven
        ties = [(11, 3), (11, 10), (10, 5), (5, 4), (7, 8), (4, 0), (0, 8), (8, 7), (2, 7), (6, 2), (9, 6), (9, 1)]
        right = [0.55661646682842414, 0.0066754503174131672, 0.44669237477971857, 0.0066754503174131672, 0.51999449445459156, 0.44669237477971857,
                 0.33650536806408871, 0.51999449445459156, 0.55661646682842414, 0.18853663048173308, 0.33650536806408871, 0.18853663048173308]
        g, rule = objects.Graph(12, False, [(a, b, 1.0) for a, b in ties], False), proven.AGAIN["cx_cbc"]
        self.assertIsNone(again.AGAIN["cx_cbc"](g, right))
        self.assertEqual(rule(g, right), "")
        for i in (1, 4, 11):
            for x in (right[i] * (1 + 1e-6), right[i] + 1e-7, 0.0, math.nan):
                self.assertTrue(rule(g, [*right[:i], x, *right[i + 1:]]), (i, x))

    def test_on_small_networks_it_is_the_older_one(self):
        from runner import again, objects, proven
        rng = random.Random(8)
        for n in (0, 1, 2, 3, 6, 9, 14):
            for p in (0.1, 0.3, 0.8):
                g = objects.Graph(n, False, [(a, b, 1.0) for a in range(n) for b in range(a, n) if rng.random() < p], False)
                try:
                    old = again.communicability_betweenness(g)
                except again.TooLarge:
                    continue
                for x, y in zip(old, proven.communicability_betweenness(g), strict=True):
                    self.assertTrue(math.isnan(x) and math.isnan(y) or abs(x - y) < 1e-8, (n, p, x, y))
        with self.assertRaises(again.TooLarge):
            proven.communicability_betweenness(objects.Graph(251, False, [], False))
        far = objects.Graph(190, False, [(a, a + 1, 1.0) for a in range(189)], False)        # its ends are below the doubles
        self.assertIsNone(proven.AGAIN["cx_cbc"](far, [0.0] * 190))


class Judged(unittest.TestCase):
    """A right vector is never called wrong, and a wrong one is."""
    RULES = (lambda g, v: proven.AGAIN["eigenvector_weighted"](g, v),
             *((lambda g, v, side=side: words.verdict("eigenvector_weighted", side, g, v)) for side in ("igraph", "pyigraph", "graphtool")))

    def test_both_sides_on_the_long_cycle(self):
        g, right = cycle(LONG), due(LONG)
        rounded = [x + 3e-13 * (-1) ** i if x != 1 else 1.0 for i, x in enumerate(right)]
        rounded = [max(x, 0.0) for x in rounded]
        a = matrix(g)
        vals, vecs = np.linalg.eig(a)
        solver = abs(vecs[:, int(np.argmax(vals.real))].real)           # what a tool that trusts the solver gives
        wrong = {"the solver's": list(solver / solver.max()), "ones": [1.0] * g.n, "turned": right[1:] + right[:1],
                 "one number": [0.5 if i == 7 else x for i, x in enumerate(right)]}
        for rule in self.RULES:
            self.assertEqual(rule(g, right), "")
            self.assertEqual(rule(g, rounded), "")
            for name, v in wrong.items():
                self.assertIn("no eigenvector", rule(g, v) or "", name)

    def test_both_sides_on_five_nodes(self):
        """The solver is right here; what called a right vector wrong was a residual held to the eigenvalue and not to the matrix."""
        g, right = cycle(FIVE), due(FIVE)
        a = matrix(g)
        near = [x + 1e-12 if x != 1 else 1.0 for x in right]
        self.assertGreater(np.linalg.norm(a @ near - 0.81 ** 0.2 * np.array(near)), 1e-7)
        rule = proven.AGAIN["eigenvector_weighted"]
        self.assertEqual([rule(g, right), rule(g, near)], ["", ""])
        for v in ([1.0] * 5, right[1:] + right[:1], [0.5 if x < 1e-3 else x for x in right]):
            self.assertIn("no eigenvector", rule(g, v) or "")

    def test_an_error_of_1e_7_in_the_scale_of_the_answer_is_one(self):
        """What is left over is not made smaller by the length of a vector whose largest number is 1."""
        rng = random.Random(3)
        g = objects.Graph(30, False, [(i, j, 1.0) for i in range(30) for j in range(i) if rng.random() < 0.6], True)
        vals, vecs = np.linalg.eigh(matrix(g) + matrix(g).T)
        x = abs(vecs[:, -1])
        x /= x.max()
        rule = proven.AGAIN["eigenvector_weighted"]
        least = int(np.argmin(x))
        self.assertEqual(rule(g, list(x)), "")
        self.assertIn("no eigenvector", rule(g, [y + 1.5e-7 * (i == least) for i, y in enumerate(x)]) or "")

    def test_a_weight_below_0(self):
        """The eigenvalues of the parts are held by themselves: the whole has too few vectors where a node has no arc back."""
        ties = [(0, 1, 2.0), (1, 2, 1.0), (2, 0, 3.0), (0, 2, 1.0), (2, 1, -0.5), (3, 4, 1.0), (4, 0, 1.0), (2, 5, 1.0), (5, 6, 1.0)]
        g = objects.Graph(7, True, ties, True)
        vals, vecs = np.linalg.eig(matrix(g))
        x = vecs[:, int(np.argmax(vals.real))].real
        x = x / x[int(np.argmax(abs(x)))]
        rule = proven.AGAIN["eigenvector_weighted"]
        self.assertEqual(rule(g, list(x)), "")
        self.assertIn("no eigenvector", rule(g, [y + 1e-5 * (i == 5) for i, y in enumerate(x)]) or "")

    def test_who_judges_asks_the_proven_rules(self):
        """runner/again.py still has a rule of each of these names; nobody outside of runner/ that judges may take that one."""
        root = Path(__file__).resolve().parents[2]
        for file in ("runner/verify.py", "fuzz/triage.py"):
            text = (root / file).read_text()
            self.assertIn("proven.AGAIN.get(", text, file)
            self.assertNotRegex(text, r"(?<!proven\.)\bAGAIN\b", file)
        for entry, rule in proven.PROVEN.items():
            self.assertIs(proven.AGAIN[entry], rule)
            self.assertIsNot(again.AGAIN.get(entry), rule)
        self.assertEqual(set(proven.PROVEN) - set(again.AGAIN), {"walks_ppr_push_weighted", "cx_kemeny_weighted", "bonacich_weighted",
                                                                 "bonacich_weighted_negative", "bonacich_weighted_rescale"})         # they have no older rule
        g = cycle(LONG)
        self.assertIn("no eigenvector", again.AGAIN["eigenvector_weighted"](g, due(LONG)))      # what the old one says of a right vector
        self.assertEqual(proven.AGAIN["eigenvector_weighted"](g, due(LONG)), "")

    def test_no_cycle_and_no_class_are_no_number(self):
        path, tri = (objects.Graph(3, False, ties, False) for ties in ([(0, 1, 1.0), (1, 2, 1.0)], [(0, 1, 1.0), (1, 2, 1.0), (0, 2, 1.0)]))
        rule = proven.AGAIN["cyc_girth"]
        self.assertEqual((rule(path, [math.inf]), rule(tri, [3.0])), ("", ""))
        self.assertTrue(rule(path, [-2.0]) and rule(path, [3.0]) and rule(tri, [math.inf]))
        apart = objects.Graph(3, False, [(0, 1, 1.0)], True)                 # node 2 is reached from no seed
        for key in ("nxo_local_global_weighted", "nxo_harmonic_function"):
            rule = proven.AGAIN[key]
            self.assertEqual(rule(apart, [0.0, 0.0, math.nan]), "", key)
            self.assertTrue(rule(apart, [0.0, 0.0, -1.0]) and rule(apart, [0.0, 0.0, 0.0]), key)

    def test_the_weighted_pagerank_that_starts_again(self):
        """Two nodes, a tie of weight 1 and a loop of weight 1 at the first: from there the walk stays with 2/3, for the loop has two ends;
        x = 0.2 + 0.7 (2/3 x + 1 - x), so x = 27/37. With the loop once, as NetworkX has it, x = 0.9/1.35 = 2/3."""
        rule, g = proven.AGAIN["walks_ppr_push_weighted"], objects.Graph(2, False, [(0, 1, 1.0), (0, 0, 1.0)], True)
        x = 27 / 37
        self.assertEqual(rule(g, [x, 1 - x]), "")
        for v in ([2 / 3, 1 / 3], [x + 5e-9, 1 - x], [x, 1 - x - 5e-9], [1 - x, x], [x], [math.nan, 1 - x]):
            self.assertTrue(rule(g, v), v)
        self.assertIsNone(rule(objects.Graph(2, False, [(0, 1, -1.0)], True), [0.5, 0.5]))

    def test_the_property_of_igraph(self):
        g, right = cycle(LONG), due(LONG)
        self.assertIs(declared.has_property("eigenvector_weighted_igraph", g, {}, right)[0], True)
        self.assertIs(declared.has_property("eigenvector_weighted_igraph", g, {}, [1.0] * g.n)[0], False)
        self.assertIsNone(declared.has_property("eigenvector_weighted_igraph", g, {}, [0.0] * g.n)[0])      # 0 everywhere: not decided

    def test_the_rules_named_here_are_those_of_the_solver(self):
        from runner import in_words
        self.assertEqual({k for k in in_words.OWN if k[0].startswith("eigenvector") and k[1] != "networkit"}, set(words.EIGEN))

    def test_katz_takes_half_of_one_over_the_proven_root(self):
        g = cycle(LONG)
        x = np.array(proven.katz(g))
        low, high, _ = perron.radius(matrix(g))
        y = np.linalg.solve(np.eye(g.n) - matrix(g) / (low + high), np.ones(g.n))
        self.assertLess(abs(x - y / np.linalg.norm(y)).max(), 1e-9)

    def test_two_leading_parts_have_no_one_vector(self):
        """Two cycles apart with the same eigenvalue; one behind the other has one."""
        two = objects.Graph(4, True, [(0, 1, 1.0), (1, 0, 1.0), (2, 3, 1.0), (3, 2, 1.0)], True)
        self.assertIsNone(proven.AGAIN["eigenvector_weighted"](two, [1.0, 1.0, 0.0, 0.0]))
        behind = objects.Graph(4, True, [*two.edges, (1, 2, 1.0)], True)
        self.assertEqual(proven.AGAIN["eigenvector_weighted"](behind, [0.0, 0.0, 1.0, 1.0]), "")
        self.assertIn("no eigenvector", proven.AGAIN["eigenvector_weighted"](behind, [1.0, 1.0, 1.0, 1.0]))

    def test_little_left_over_beside_a_near_eigenvalue_is_no_right_vector(self):
        """Two ties of weights 1 and 0.99998: the eigenvalues 1 and 0.99998, and 1, 1, 0, 0 the vector of the largest. With a
        thousandth of the other's vector beside it, 2e-8 is left of A x - x, and that passed for right. In fractions: A x is
        1, 1, 0.00099998, 0.00099998, which is no multiple of x."""
        ties = [(0, 1, 1.0), (2, 3, 0.99998)]
        wrong = [Fraction(1), Fraction(1), Fraction(1, 1000), Fraction(1, 1000)]
        ax = [wrong[1], wrong[0], Fraction("0.99998") * wrong[3], Fraction("0.99998") * wrong[2]]
        self.assertNotEqual(ax[0] / wrong[0], ax[2] / wrong[2])
        below = [*ties, (4, 5, -0.5)]               # with a weight below 0 the eigenvalues are the solver's, held by a bound
        for entry, directed, edges in (("eigenvector_weighted", False, ties), ("eigenvector_weighted", False, below),
                                       ("eigenvector_weighted", True, [(a, b, w) for x, y, w in ties for a, b in ((x, y), (y, x))])):
            g = objects.Graph(max(max(e[:2]) for e in edges) + 1, directed, edges, True)
            rule, more = proven.AGAIN[entry], [0.0] * (g.n - 4)
            self.assertEqual(rule(g, [1.0, 1.0, 0.0, 0.0, *more]), "")
            self.assertEqual(rule(g, [1.0, 1.0, 1e-15, 0.0, *more]), "")
            for part in (1e-3, 1e-4, 1e-6):
                self.assertIsNone(rule(g, [1.0, 1.0, part, part, *more]), part)
            self.assertIn("no eigenvector", rule(g, [1.0, 1.0, 0.01, 0.01, *more]))
        two = objects.Graph(2, False, [(0, 0, 0.5), (1, 1, 0.49999)], True)         # the smallest: two loops, each counted twice
        self.assertEqual(proven.AGAIN["eigenvector_weighted"](two, [1.0, 0.0]), "")
        self.assertIsNone(proven.AGAIN["eigenvector_weighted"](two, [1.0, 0.001]))
        self.assertFalse(perron.near_the_line(np.diag([1.0, 0.99998]), 1.0, 2e-8))
        self.assertTrue(perron.near_the_line(np.diag([1.0, 0.5]), 1.0, 2e-8))
        self.assertTrue(perron.near_the_line(np.array([[3.0]]), 3.0, 1.0))

    def test_an_eigenpair_is_held_to_the_distance_of_the_next_eigenvalue(self):
        """Two ties of weights 1 and 1.00000003: the Laplacian has 0 twice, then 2 with the vector 1, -1, 0, 0 over its length, then
        2.00000006. With 0.0002 of the vector of that one beside it, 1.7e-11 is left of L x - 2 x, and the older rule calls it right:
        at node 2, L x is 2.00000006 times x and not 2 times."""
        g = objects.Graph(4, False, [(0, 1, 1.0), (2, 3, 1.00000003)], True)
        self.assertNotEqual(Fraction("1.00000003") * 2 * Fraction(2, 10000), 2 * Fraction(2, 10000))

        def answer(part):
            x = np.array([1.0, -1.0, part, -part])
            return [0.0, 0.0, 2.0, 0.0, 0.0, 1.0, *[math.nan] * 8, *(x / np.linalg.norm(x))]
        old, rule = again.AGAIN["eig_laplacian_weighted"], proven.AGAIN["eig_laplacian_weighted"]
        self.assertEqual([old(g, answer(0.0)), rule(g, answer(0.0))], ["", ""])
        self.assertEqual(old(g, answer(2e-4)), "")
        for part in (2e-4, 1e-5, 1e-6):
            self.assertIsNone(rule(g, answer(part)), part)
        # a solver's own rounding, 4 * 2^-52 of the row sum 2 over the distance 6e-8, holds no vector nearer than 3e-8 on this network
        self.assertEqual(rule(g, answer(1e-8)), "")
        self.assertIn("vector 2 is not", rule(g, answer(1e-2)))
        self.assertEqual(rule(g, answer(1e-13)), "")
        long = answer(0.0)[:14] + [x * (1 + 5e-9) for x in answer(0.0)[14:]]           # the length 5e-9 off, where the entry asks for 1e-9
        self.assertEqual([old(g, long), rule(g, long)], ["", None])
        self.assertEqual(rule(g, long, 1e-8), "")                                       # within the room of a tool that states it
        for entry in ("eig_laplacian_smallest", "eig_laplacian_smallest_lanczos", "eig_laplacian_weighted"):      # the tool's rule in words too
            self.assertIn((entry, "networkit"), in_words.OWN)
            self.assertIs(words.OWN[entry, "networkit"], words.NEAR[entry, "networkit"])
        said = [words.verdict("eig_laplacian_weighted", "networkit", g, answer(part)) for part in (0.0, 2e-4, 1e-2)]
        self.assertEqual(said[:2], ["", None])
        self.assertIn("vector 2 is not", said[2])
        self.assertEqual(in_words.verdict("eig_laplacian_weighted", "networkit", g, answer(2e-4)), "")
        for entry in ("eig_laplacian_smallest", "eig_laplacian_smallest_lanczos", "eig_laplacian_weighted", "eig_adjacency_smallest",
                      "eig_adjacency_largest", "eig_adjacency_largest_lanczos", "hits_hubs_networkx", "hits_authorities_networkx"):
            self.assertIs(proven.AGAIN[entry], proven.PROVEN[entry])

    def test_hub_scores_are_held_to_the_distance_of_the_next_eigenvalue(self):
        """Two parts of 6 and 7 nodes whose largest eigenvalues of A A' are 11.45099 and 11.45063: the scores are those of the first part
        and 0 in the other. With 0.0002 of the other part's vector beside them, 1e-8 of the eigenvalue is left over, and the older rule
        calls it right; the other part by itself has no vector of 11.45099."""
        first = [(0, 1), (0, 2), (0, 3), (0, 4), (1, 2), (1, 3), (1, 5), (2, 3), (2, 5)]
        other = [(0, 1), (0, 3), (0, 4), (0, 5), (0, 6), (1, 2), (2, 3), (2, 6), (3, 4), (3, 6), (4, 5)]
        g = objects.Graph(13, False, [(a, b, 1.0) for a, b in first] + [(a + 6, b + 6, 1.0) for a, b in other])
        a = np.zeros((13, 13))
        for x, y, _w in g.edges:
            a[x, y] = a[y, x] = 1
        m = a @ a
        top, lead = (np.linalg.eigh(m[s, s]) for s in (slice(0, 6), slice(6, 13)))
        self.assertGreater(top[0][-1], lead[0][-1] * (1 + 2e-5))                        # the first part leads, by 3e-5 of itself
        self.assertGreater(top[0][-1] - top[0][-2], 1.0)
        right, beside = np.zeros(13), np.zeros(13)
        right[:6], beside[6:] = abs(top[1][:, -1]), abs(lead[1][:, -1])
        old, rule = again.AGAIN["hits_hubs_networkx"], proven.AGAIN["hits_hubs_networkx"]
        for entry in ("hits_hubs_networkx", "hits_authorities_networkx"):
            self.assertEqual(proven.AGAIN[entry](g, list(right / right.sum())), "", entry)
        wrong = right + 2e-4 * beside
        self.assertGreater(min(wrong[6:] / wrong.sum()), 1e-5)                          # where 0 is due
        self.assertEqual(old(g, list(wrong / wrong.sum())), "")
        self.assertIsNone(rule(g, list(wrong / wrong.sum())))
        self.assertTrue(rule(g, list((right + 1e-2 * beside) / (right + 1e-2 * beside).sum())))
        one = right / right.sum()
        self.assertEqual(rule(g, [x * (1 + 5e-10) for x in one]), None)                 # the sum 5e-10 off
        self.assertEqual(rule(g, [x * (1 + 5e-10) for x in one], 1e-9), "")
        # a committed network: the score 0.00064 of node 2 a millionth of itself off, where the entry asks for 2e-11
        root = Path(__file__).resolve().parents[2] / "harness"
        loops = objects.Graph.from_csv(root / "fixtures/multi_loops_dir/edges.csv", 20, True, False)
        due = [float(x) for x in (root / "golden/definition/multi_loops_dir/hits_hubs_networkx.csv").read_text().split()[1:]]
        moved = [x * (1 + 1e-6 * (i == 2)) for i, x in enumerate(due)]
        self.assertLess(due[2], 1e-3)
        self.assertEqual([old(loops, due), rule(loops, due), old(loops, moved)], ["", "", ""])
        self.assertIsNone(rule(loops, moved))


if __name__ == "__main__":
    unittest.main()
