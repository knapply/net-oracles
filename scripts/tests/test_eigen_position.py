"""The inertia counts of harness/eigen_check.py: they place an eigenvalue without an eigensolver, and
an eigenvalue that is not where it is said to be is refused (planted)."""
import math
import sys
import unittest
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


if __name__ == "__main__":
    unittest.main()
