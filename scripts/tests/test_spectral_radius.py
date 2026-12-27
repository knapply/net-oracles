"""harness/spectral_radius.py and its R form against exact values. The radius is a parameter the scripts work out and hand to
the tools, so every side of a comparison shares an error in it."""
import math
import re
import shutil
import subprocess
import sys
import unittest
from fractions import Fraction
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "harness", ROOT / "harness" / "oracles"):
    sys.path.insert(0, str(p))
import common  # noqa: E402
import radius_digits  # noqa: E402
import spectral_radius as sr  # noqa: E402
import unit  # noqa: E402


def chain(blocks, seed=0):
    """The blocks on the diagonal, each feeding the next by one arc, the nodes in a drawn order."""
    n = sum(len(b) for b in blocks)
    a, at = np.zeros((n, n)), 0
    for b in blocks:
        k = len(b)
        a[at:at + k, at:at + k] = b
        if at:
            a[at - 1, at] = 1
        at += k
    order = np.random.default_rng(seed).permutation(n)
    return a[np.ix_(order, order)]


def cycle(k, w=1.0):
    a = np.zeros((k, k))
    for i in range(k):
        a[i, (i + 1) % k] = w
    return a


def complete(k):
    return np.ones((k, k)) - np.eye(k)


def spread(a, step=7):
    """D^-1 A D for D = 2^0, 2^step, ...: the eigenvalues of A, exactly, from elements up to 2^(step n) apart."""
    d = np.exp2(step * np.arange(len(a)))
    return a * d[None, :] / d[:, None]


def star(k):
    a = np.zeros((k, k))
    a[0, 1:] = a[1:, 0] = 1
    return a


CASES = [(f"{m} cycles of {k} in a chain", chain([cycle(k)] * m, seed), 1.0) for m in range(2, 9) for k in (2, 3, 5) for seed in (0, 1)]
CASES += [
    ("three complete graphs of 4 in a chain", chain([complete(4)] * 3), 3.0),
    ("components of other sizes with one radius: K_3, a star of 5 nodes, a loop of weight 2", chain([complete(3), star(5), np.array([[2.0]])]), 2.0),
    ("a component of the radius 3 between two of 2", chain([complete(3), complete(4), complete(3)]), 3.0),
    ("an undirected cycle, whose second eigenvalue is repeated", cycle(6) + cycle(6).T, 2.0),
    ("the path of 4 nodes", np.diag([1.0] * 3, 1) + np.diag([1.0] * 3, -1), (1 + math.sqrt(5)) / 2),
    ("a cycle of weights 1e-6, 1, 1e9", np.array([[0, 1e-6, 0], [0, 0, 1], [1e9, 0, 0]]), 10.0),
    ("a complete graph of 15, its weights 2^196 apart", spread(complete(15)), 14.0),
    ("a signed cycle of 30, its weights 2^87 apart", spread(np.where(cycle(30) > 0, np.where(np.arange(30) == 3, -1, 1)[:, None], 0) * 2.0, 3), 2.0),
    ("no cycle", chain([np.zeros((1, 1))] * 9), 0.0),
    ("no cycle, heavy", 1e9 * np.triu(np.ones((30, 30)), 1)[::-1, ::-1], 0.0),
    ("one node", np.zeros((1, 1)), 0.0),
    ("no node", np.zeros((0, 0)), 0.0),
    ("a signed cycle of 4: the fourth roots of -16", cycle(4) * np.array([[1, 2, 1, 1], [1, 1, 2, 1], [1, 1, 1, 2], [-2, 1, 1, 1]]), 2.0),
    ("a signed symmetric matrix", np.array([[0.0, -3.0], [-3.0, 0.0]]), 3.0),
]


def off(got, want):
    return abs(got - want) / (want or 1.0)


class Exact(unittest.TestCase):
    def test_the_known_values(self):
        for name, a, want in CASES:
            with self.subTest(name):
                self.assertLess(off(sr.spectral_radius(a), want), 2e-14)
                self.assertLess(off(sr.spectral_radius(a.T), want), 2e-14)

    def test_plant_the_eigenvalues_of_the_whole_matrix(self):
        """The way it was: five cycles of two nodes in a chain have the radius 1, and it gave 1.0004."""
        whole = max(off(float(max(abs(np.linalg.eigvals(chain([cycle(2)] * 5, seed))))), 1.0) for seed in range(20))
        self.assertGreater(whole, 1e-6)
        self.assertLess(max(off(sr.spectral_radius(chain([cycle(2)] * 5, seed)), 1.0) for seed in range(20)), 2e-14)

    def test_between_rows_and_in_fractions(self):
        """On drawn matrices whose largest component is no closed form: the characteristic polynomial, in fractions, changes
        its sign between r (1 - 1e-11) and r (1 + 1e-11)."""
        rng = np.random.default_rng(3)
        for _ in range(12):
            n = int(rng.integers(3, 8))
            a = np.where(rng.random((n, n)) < 0.7, rng.integers(1, 9, (n, n)), 0).astype(float)
            r = sr.spectral_radius(a)

            def det(x):
                m = [[(x if i == j else 0) - Fraction(float(a[i, j])) for j in range(n)] for i in range(n)]
                out = Fraction(1)
                for c in range(n):
                    p = next((i for i in range(c, n) if m[i][c]), None)
                    if p is None:
                        return Fraction(0)
                    if p != c:
                        m[c], m[p], out = m[p], m[c], -out
                    out *= m[c][c]
                    for i in range(c + 1, n):
                        f = m[i][c] / m[c][c]
                        m[i] = [u - f * v for u, v in zip(m[i], m[c])]
                return out
            low, high = (det(Fraction(r) * (1 + s * Fraction(1, 10 ** 11))) for s in (-1, 1))
            self.assertLess(low * high, 0)

    def test_a_large_component_without_its_matrix(self):
        """A cycle of 200 ties both ways and one chord, with and without the block formed."""
        n = 200
        a = cycle(n) + cycle(n).T
        a[0, 7] = a[7, 0] = 1
        want, keep = float(np.linalg.eigvalsh(a)[-1]), sr.DENSE
        self.assertLess(off(sr.spectral_radius(a), want), 2e-13)
        try:
            sr.DENSE = 10
            self.assertLess(off(sr.spectral_radius(a), want), 2e-12)
        finally:
            sr.DENSE = keep

    def test_a_radius_that_is_not_determined_is_not_given(self):
        # one component, eigenvalue 2 twice with one vector: [[3, 1], [-1, 1]]
        with self.assertRaisesRegex(unit.Declined, "not determined"):
            sr.spectral_radius(np.array([[3.0, 1.0], [-1.0, 1.0]]))

    def test_a_network(self):
        fx = common.Fixture("x", 3, False, True, [], [0, 0, 1, 1], [1, 1, 2, 1], [1.0, 2.0, 3.0, 0.5])
        a = np.array([[0, 3, 0], [3, 0.5, 3], [0, 3, 0]])
        self.assertLess(off(sr.of_network(fx, True), float(np.linalg.eigvalsh(a)[-1])), 1e-14)


class Digits(unittest.TestCase):
    """harness/radius_digits.py on whole-number matrices S J S^-1 without a zero, whose eigenvalues are those of J."""

    def matrix(self, j, seed, size=2):
        n, rng = len(j), np.random.default_rng(seed)
        low, up = (np.eye(n, dtype=object) * 1 + f(rng.integers(-size, size + 1, (n, n)), k).astype(object) for f, k in ((np.tril, -1), (np.triu, 1)))

        def inverse(t):                 # unit triangular: (1 + N)^-1 = 1 - N + N^2 - ...
            nil, out, term = t - np.eye(n, dtype=object) * 1, np.eye(n, dtype=object) * 1, np.eye(n, dtype=object) * 1
            for _ in range(n):
                term = -term.dot(nil)
                out = out + term
            return out
        a = low.dot(up).dot(np.array(j, dtype=object)).dot(inverse(up)).dot(inverse(low))
        self.assertLess(max(abs(x) for x in a.ravel()), 2 ** 53)
        return a.astype(float)

    def jordan(self, *values, link=()):
        j = np.diag(np.array(values, dtype=object))
        for i in link:
            j[i, i + 1] = 1
        return j

    def test_eigenvalues_known_exactly(self):
        lost = 0
        for name, j, want in (("one", self.jordan(5, 4, -3, 1), 5.0), ("both signs", self.jordan(5, -5, 3, 1), 5.0),
                              ("a repeated one below", self.jordan(5, 2, 2, 2, -3, link=(1, 2)), 5.0), ("near", self.jordan(-1000, 999, 3, 1), 1000.0),
                              ("a complex pair", np.array([[3, -4, 0, 0], [4, 3, 0, 0], [0, 0, 2, 1], [0, 0, 0, 2]], dtype=object), 5.0)):
            for seed in range(4):
                a = self.matrix(j, seed)
                with self.subTest(name, seed=seed):
                    self.assertLess(off(radius_digits.spectral_radius(a), want), 1e-12)
                    self.assertLess(off(radius_digits._of_block(a), want), 1e-12)
                try:
                    sr.spectral_radius(a)
                except unit.Declined:
                    lost += 1
        self.assertGreater(lost, 5)             # that double precision alone does not settle

    def test_a_repeated_leading_one_is_not_given(self):
        with self.assertRaisesRegex(unit.Declined, "nor by its digits"):
            radius_digits.spectral_radius(self.matrix(self.jordan(5, 5, 2, 1, link=(0,)), 1))

    def test_a_component_whose_powers_vanish(self):
        zero = np.array([[0.0, 0, 1], [0, 0, 1], [2, -2, 0]])
        self.assertEqual(radius_digits.spectral_radius(zero), 0.0)
        self.assertLess(off(radius_digits.spectral_radius(chain([zero, cycle(4), zero])), 1.0), 1e-14)

    def test_plant_an_eigenvalue_above_the_one_taken(self):
        a = self.matrix(self.jordan(5, 4, -3, 1), 1, 1)
        vals, right = np.linalg.eig(a)
        other, left = np.linalg.eig(a.T)
        for value, others, below in ((5, 4, True), (4, 5, False)):
            x, y = right[:, [np.argmin(abs(vals - value))]], left[:, [np.argmin(abs(other - value))]].T
            self.assertIs(radius_digits._others_below(a, x, y / (y @ x), others * 1.01), True)
            self.assertIs(radius_digits._others_below(a, x, y / (y @ x), float(value)), below)


class EveryScript(unittest.TestCase):
    def scripts(self):
        return sorted(p for p in (ROOT / "harness" / "oracles").iterdir() if p.suffix in (".py", ".R"))

    def named(self, text, suffix):
        """What a script that takes a parameter as a fraction of the radius does wrong."""
        code = re.sub(r"#.*", "", text)
        if not re.search(r"alpha_fraction|exponent_fraction|_fraction\"\)|\+ \"_fraction\"", code):
            return []
        out = [] if re.search(r"\bspectral_radius\(|\bof_network\(", code) else ["no spectral_radius"]
        return out + re.findall(r"eigvals\(|eigen\([^)]*only\.values", code)

    def test_every_script_with_such_a_parameter_takes_the_shared_radius(self):
        seen = 0
        for p in self.scripts():
            text = p.read_text()
            self.assertEqual(self.named(text, p.suffix), [], p.name)
            seen += "spectral_radius" in text
        self.assertGreaterEqual(seen, 9)

    def test_plants(self):
        self.assertEqual(self.named('lam = max(abs(np.linalg.eigvals(a)))\nalpha = e["alpha_fraction"] / lam', ".py"), ["no spectral_radius", "eigvals("])
        self.assertEqual(self.named('lam <- max(Mod(eigen(m, only.values = TRUE)$values))\ne$alpha_fraction / lam', ".R"),
                         ["no spectral_radius", "eigen(m, only.values"])


@unittest.skipUnless(shutil.which("Rscript"), "R")
class InR(unittest.TestCase):
    def test_the_known_values_and_the_old_way(self):
        rows = []
        for _name, a, want in CASES:
            cells = ", ".join(repr(float(x)) for x in a.T.ravel())
            rows.append(f"list(matrix(c({cells}), {len(a)}, {len(a)}), {want!r})" if len(a) else "list(matrix(0, 0, 0), 0)")
        code = (f'source("{ROOT / "harness" / "oracles" / "r_lib" / "radius.R"}")\n'
                'if (!requireNamespace("igraph", quietly = TRUE)) { cat("NONE\\n"); quit() }\n'
                f"for (x in list({', '.join(rows)})) for (m in list(x[[1]], t(x[[1]])))\n"
                '  cat(sprintf("%.3g\\n", abs(spectral_radius(m) - x[[2]]) / (if (x[[2]] > 0) x[[2]] else 1)))\n'
                'got <- tryCatch(spectral_radius(matrix(c(3, -1, 1, 1), 2, 2)), error = function(err) conditionMessage(err))\n'
                'cat(got, "\\n")\n')
        run = subprocess.run(["Rscript", "-"], input=code, capture_output=True, text=True, timeout=300)
        self.assertEqual(run.returncode, 0, run.stderr[-2000:])
        lines = run.stdout.split("\n")
        if lines[0] == "NONE":
            self.skipTest("igraph for R")
        self.assertIn("not determined", lines[2 * len(CASES)])
        for (name, _a, _want), pair in zip(CASES, zip(lines[::2], lines[1::2])):
            with self.subTest(name):
                self.assertLess(max(map(float, pair)), 2e-14)


if __name__ == "__main__":
    unittest.main()
