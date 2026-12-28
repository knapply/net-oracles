"""The inertia counts of harness/eigen_check.py: they place an eigenvalue without an eigensolver, and
an eigenvalue that is not where it is said to be is refused (planted)."""
import math
import sys
import unittest
from fractions import Fraction
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "harness"))
import eigen_check as ec  # noqa: E402


def cycle(n):
    a = np.zeros((n, n))
    for i in range(n):
        a[i, (i + 1) % n] = a[(i + 1) % n, i] = 1.0
    return a


def star(n):
    a = np.zeros((n, n))
    a[0, 1:] = a[1:, 0] = 1.0
    return a


class Counts(unittest.TestCase):
    def test_closed_forms(self):
        # adjacency of a cycle: 2 cos(2 pi k / n); signless Laplacian of a star: n, 1 (n - 2 times), 0
        for n in (5, 8, 33):
            vals = sorted((2 * math.cos(2 * math.pi * k / n) for k in range(n)), reverse=True)
            for rank, x in enumerate(vals, 1):
                ec.certify_position(cycle(n), x, rank)
            q = star(n) + np.diag(star(n).sum(axis=1))
            for rank, x in enumerate([float(n)] + [1.0] * (n - 2) + [0.0], 1):
                ec.certify_position(q, x, rank)

    def test_the_count_is_right_between_eigenvalues(self):
        n = 9
        q = star(n) + np.diag(star(n).sum(axis=1))
        for s, want in ((-0.5, n), (0.5, n - 1), (1.5, 1), (n - 0.5, 1), (n + 0.5, 0)):
            got, err = ec.count_above(q, s)
            self.assertEqual(got, want)
            self.assertLess(err, 1e-11)

    def test_two_by_two_blocks(self):
        # a zero diagonal makes the factorization pivot on blocks of order 2
        self.assertEqual(ec.count_above(np.array([[0.0, 1.0], [1.0, 0.0]]), 0.0)[0], 1)
        self.assertEqual(ec._positive(np.array([[2.0, 1.0], [1.0, 2.0]])), 2)
        self.assertEqual(ec._positive(np.array([[-2.0, 1.0], [1.0, -2.0]])), 0)


class Plants(unittest.TestCase):
    def test_the_second_eigenvalue_given_as_the_largest(self):
        a = star(9) + np.diag(star(9).sum(axis=1))
        with self.assertRaisesRegex(RuntimeError, "not number 1"):
            ec.certify_position(a, 1.0, 1)          # an eigenvalue, with a true eigenvector, but not the largest

    def test_a_value_beside_an_eigenvalue(self):
        a = cycle(8)
        for wrong in (2 + 1e-8, 2 - 1e-8):
            with self.assertRaises(RuntimeError):
                ec.certify_position(a, wrong, 1)

    def test_a_missed_copy_of_a_repeated_eigenvalue(self):
        a = cycle(8)                                # sqrt(2) is second and third
        ec.certify_position(a, math.sqrt(2), 2)
        ec.certify_position(a, math.sqrt(2), 3)
        with self.assertRaises(RuntimeError):
            ec.certify_position(a, math.sqrt(2), 4)

    def test_a_factorization_that_is_wrong_is_not_trusted(self):
        import scipy.linalg
        keep = scipy.linalg.ldl
        scipy.linalg.ldl = lambda m, lower=True: (np.eye(len(m)), -np.eye(len(m)), None)
        try:
            with self.assertRaisesRegex(RuntimeError, "factorization leaves"):
                ec.certify_position(cycle(8), 5.0, 1)
        finally:
            scipy.linalg.ldl = keep



class Certificate(unittest.TestCase):
    """The bound on a whole decomposition, with products formed by error-free splitting."""

    def test_the_products_of_the_leading_parts_are_exact(self):
        r = np.random.default_rng(1)
        for n in (1, 37, 300):
            x = r.standard_normal((n, 3)) * 10.0 ** r.integers(-9, 9, (n, 3))
            y = r.standard_normal((n, 3))
            (x1, x2), (y1, y2) = ec.split(x), ec.split(y)
            self.assertTrue((x1 + x2 == x).all() and (y1 + y2 == y).all())
            g = x1.T @ y1
            for i in range(3):
                for j in range(3):
                    self.assertEqual(Fraction(g[i, j]),
                                     sum(Fraction(a) * Fraction(b) for a, b in zip(x1[:, i], y1[:, j])))

    def test_a_path_of_427_nodes_is_certified_without_a_wider_bound(self):
        """The rounding of plain products alone passes the limit there (fuzz run 51722706999)."""
        n = 427
        m = np.diag(np.ones(n - 1), 1)
        m += m.T
        vals, vecs = np.linalg.eigh(m)
        self.assertGreater(ec.eigen_bound(m, vals, vecs), 2 * ec.CERTIFIED)
        got, _vecs, bound = ec.certified_eigh(m)
        exact = np.sort(2 * np.cos(np.pi * np.arange(1, n + 1) / (n + 1)))
        self.assertLess(np.abs(got - exact).max(), bound)
        self.assertLess(bound, 2 * ec.CERTIFIED)

    def test_planted_faults_are_refused(self):
        n = 300
        m = np.diag(np.arange(n) % 7.0) + star(n)
        vals, vecs = np.linalg.eigh(m)
        self.assertLess(ec.split_bound(m, vals, vecs), 1e-10)
        self.assertGreater(ec.split_bound(m, vals + 1e-6 * (np.arange(n) == 5), vecs), 9e-7)
        self.assertGreater(ec.split_bound(m, vals, vecs * (1 + 1e-6)), 1e-6)
        twice = vecs.copy()
        twice[:, 3] = twice[:, 4]
        self.assertEqual(ec.split_bound(m, vals, twice), float("inf"))

class Vectors(unittest.TestCase):
    def test_a_known_vector_of_a_matrix_that_is_not_symmetric(self):
        # eigenvalues 1, 1 + 1e-7 and 3; for the second (1, 1e-7, 0) over 1
        near = Fraction(1, 10 ** 7)
        m = [[Fraction(1), Fraction(1), 0], [0, 1 + near, 0], [0, 0, Fraction(3)]]
        got = ec.exact_vector(m, float(1 + near), np.array([1.0, 1.1e-7, 1e-12]))
        self.assertLess(max(abs(Fraction(float(a)) - b) for a, b in zip(got, (1, near, 0))), Fraction(1, 10 ** 17))

    def test_plants_nothing_is_proved(self):
        """A repeated eigenvalue has no one vector; a start far from every vector, and one that is no number, prove none."""
        twice = [[Fraction(2), 0, 0], [0, Fraction(2), 0], [0, 0, Fraction(1)]]
        self.assertIsNone(ec.exact_vector(twice, 2.0, np.array([1.0, 0.0, 0.0])))
        self.assertIsNone(ec.exact_vector([[Fraction(0)] * 2] * 2, 0.0, np.array([1.0, 0.0])))
        self.assertIsNone(ec.exact_vector([[Fraction(1), 0], [0, Fraction(2)]], 1.0, np.array([math.nan, 1.0])))

    def test_the_root_and_the_pair(self):
        self.assertLess(abs(ec.exact_root(Fraction(2, 7)) ** 2 - Fraction(2, 7)), Fraction(1, 2 ** 229))
        u, v = ec.exact_pair([[Fraction(3), 0], [0, Fraction(2)], [0, 0]], 3.0, np.array([1, 1e-9, 1e-9]), np.array([1, -1e-9]))
        self.assertLess(max(abs(u - [1, 0, 0]).max(), abs(v - [1, 0]).max()), 1e-18)


if __name__ == "__main__":
    unittest.main()
