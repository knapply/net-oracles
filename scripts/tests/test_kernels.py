"""What a definition or the judge decides does not follow the processor (scripts/kernels.py): a few networks on which it once
did, under every kernel this machine can run, and the difference planted."""
import contextlib
import io
import os
import subprocess
import sys
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "harness"), str(ROOT / "harness" / "oracles"), str(ROOT / "fuzz"), str(ROOT)]
import generators  # noqa: E402
import kernels  # noqa: E402
import run as fuzz_run  # noqa: E402

LONG = 427            # a path of so many nodes: the middle one's component is 3e-13 to 1.2e-12 of rounding, by the kernel
SCAN = """
import numpy as np
a = np.eye({n}, k=1) + np.eye({n}, k=-1)
k = a.sum(0)
b = a - np.outer(k, k) / k.sum()
b -= np.diag(b.sum(1))
u = np.abs(np.linalg.eigh(b)[1][:, -1])
print(int(u[{n} // 2] / u.max() < 1e-12))
"""


def write(where: Path) -> None:
    path = [(v, v + 1) for v in range(LONG - 1)]
    triangles = [(0, 1), (1, 2), (0, 2), (3, 4), (4, 5), (3, 5)]
    for name, g in (("long_path", generators.FuzzGraph(LONG, path, False)),
                    ("two_triangles", generators.FuzzGraph(6, triangles, False)),        # either is the core
                    ("four_events", generators.FuzzGraph(5, [(4, 0), (2, 4), (1, 4), (3, 4)], True, [1.0, 1.0, 3.0, 1.0])),
                    ("wide_weights", generators.draw(890022, "medium"))):                  # weights from 1e-6 to 1e6
        fuzz_run.write_fixture(where, name, g, "drawn")
    for name in ("karate", "kite", "path10", "cut_node_multi", "multi_loops_und", "twomode_split", "weighted_dir"):
        (where / name).symlink_to(ROOT / "harness" / "fixtures" / name)


class Everywhere(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        have, unfit = kernels.fit()
        for why in unfit.values():
            print(f"\n::notice title=kernels::{why}; it is left out", flush=True)
        if len(have) < 2:
            why = "; ".join([f"nothing compared: this machine runs {', '.join(have) or 'none'} of the kernels", *unfit.values()])
            print(f"\n::warning title=kernels::{why}", flush=True)
            raise unittest.SkipTest(why)
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.networks = Path(cls.tmp.name)
        write(cls.networks)
        cls.kernels = [k for k in ("Prescott", "Haswell", "SkylakeX") if k in have] if "Haswell" in have else have

    def decided(self, script, entries=(), nodes=100):
        got = {k: kernels.run(script, k, self.networks, entries, nodes, 20) for k in self.kernels}
        self.assertEqual(kernels.differences(script, got), [])
        return got[self.kernels[0]]

    def test_the_groups(self):
        got = {**self.decided("groups", ("leading_eigen", "leading_eigen_membership"), LONG),
               **self.decided("groups", ("core_periphery_minres_coreness",))}
        self.assertEqual(sorted(set(sum(got["leading_eigen_membership long_path"], []))), sorted({str(i) for i in range(20)}))
        self.assertEqual(got["core_periphery_minres_coreness two_triangles"], [["nan"]] * 6)

    def test_the_eigenvectors(self):
        got = self.decided("nx_power")
        self.assertIsNotNone(got["nxp_eigenvector_weighted_capped wide_weights"])
        for script in ("eigenvectors", "topography", "graph_matrices"):
            self.assertGreater(len(self.decided(script)), 40)

    def test_the_estimate_that_does_not_exist(self):
        """Four events, all to one node or from it: the likelihood rises for ever. The search alone stopped at a coefficient of
        -72 or of -73, or ran away."""
        got = self.decided("rem", ("rem_fit_window",))
        self.assertEqual(got["rem_fit_window four_events"], [["NA"]] * 6)
        self.assertNotEqual(got["rem_fit_window kite"], [["NA"]] * 6)

    def test_the_judge(self):
        got = self.decided(kernels.JUDGE, ("leading_eigen_membership", "eigenvector", "eig_laplacian_smallest", "hits_hubs"), LONG)
        kind, signs = got["leading_eigen_membership long_path"]
        self.assertEqual((kind, sorted(map(len, signs))), ("Divisions", [1, LONG // 2, LONG // 2]))

    def test_the_kernels_differ_where_they_are_asked_to(self):
        """The old way: the middle component as the eigensolver gives it, under or over the threshold of a zero."""
        have = kernels.fit()[0]
        if not {"Haswell", "Zen", "Sandybridge"} & set(have):
            self.skipTest(f"nothing compared: only the oldest kernel and {', '.join(sorted(set(have) - {'Prescott'}))}")
        said = {k: subprocess.run([sys.executable, "-c", SCAN.format(n=LONG)], capture_output=True, text=True, check=True, env={
            **os.environ, "OPENBLAS_CORETYPE": k, "OPENBLAS_NUM_THREADS": "1"}).stdout.strip() for k in have}
        self.assertEqual(set(said.values()), {"0", "1"}, said)


class Trial(unittest.TestCase):
    """A kernel that ends a bare eigensolver is left out and named; a trial that fails otherwise, and a script that a signal
    ends, are errors."""
    CRASH = "import os, signal\nif os.environ['OPENBLAS_CORETYPE'] == 'Haswell':\n    os.kill(os.getpid(), signal.SIGSEGV)\n"

    def test_a_kernel_that_crashes_is_left_out(self):
        fit, unfit = kernels.tried(["Prescott", "Haswell", "SkylakeX"], self.CRASH)
        self.assertEqual((fit, list(unfit)), (["Prescott", "SkylakeX"], ["Haswell"]))
        self.assertIn("Haswell cannot run on this machine", unfit["Haswell"])
        self.assertIn("signal 11", unfit["Haswell"])

    def test_a_trial_that_fails_says_nothing_of_the_kernel(self):
        with self.assertRaisesRegex(RuntimeError, "no_such_module"):
            kernels.tried(["Prescott"], "import no_such_module")

    def planted(self, unfit):
        """Everywhere as on a machine where the kernels of `unfit` crash: (its result, what it printed)."""
        have = [k for k in ("Prescott", "Haswell", "SkylakeX") if k not in unfit]
        said = io.StringIO()
        with mock.patch.object(kernels, "fit", lambda: (have, {k: f"{k} cannot run on this machine" for k in unfit})), \
                mock.patch.object(kernels, "run", side_effect=RuntimeError("ends with status -11")), \
                contextlib.redirect_stdout(said):
            result = unittest.TestResult()
            unittest.TestSuite([Everywhere("test_the_groups")]).run(result)
        return result, said.getvalue()

    def test_fewer_than_two_kernels_is_a_skip_that_says_so(self):
        result, said = self.planted(["Haswell", "SkylakeX"])
        self.assertEqual((len(result.skipped), result.errors, result.failures), (1, [], []))
        self.assertIn("nothing compared", result.skipped[0][1])
        self.assertIn("::warning", said)

    def test_a_script_that_crashes_under_a_kernel_that_passed_is_an_error(self):
        result, said = self.planted(["SkylakeX"])
        self.assertEqual((len(result.errors), result.skipped), (1, []))
        self.assertIn("SkylakeX cannot run on this machine", said)


class Rising(unittest.TestCase):
    """Whether a relational event model has an estimate (rem_definition_oracle.py `rising`)."""

    def test_the_directions_against_a_linear_programme(self):
        import numpy as np
        import unit
        from scipy.optimize import linprog
        rem = unit.load_unit(ROOT / "harness" / "oracles" / "rem_definition_oracle.py")
        rng, seen = np.random.default_rng(20261226), {True: 0, False: 0}
        for k in range(400):
            p, high = int(rng.integers(1, 5)), int(rng.integers(2, 5))
            size = int(rng.integers(2, 9)), p
            rows = [rng.integers(0, high, size) / (7 if k % 3 == 0 else 1) for _ in range(int(rng.integers(1, 9)))]
            obs = [int(rng.integers(size[0])) for _ in rows]
            r = np.concatenate([x[o] - x for o, x in zip(obs, rows)])
            up = linprog(-r.sum(0), A_ub=-r, b_ub=np.zeros(len(r)), bounds=[(-1, 1)] * p)
            none = bool(np.linalg.matrix_rank(r) < p or -up.fun > 1e-7)
            found = rem.rising(obs, rows, p)
            self.assertEqual(bool(found), none, (obs, rows))
            for q in found:
                self.assertGreater((r @ np.array([float(x) for x in q])).min(), -1e-9)
            seen[none] += 1
        self.assertGreater(min(seen.values()), 100)


class Digits(unittest.TestCase):
    """Two vectors that moved by more than their tolerance from one kernel to another are right to the last digits, from a start as
    far off as the eigensolver or the solver may leave it."""

    def test_a_solution_of_bonacich_s_system(self):
        import numpy as np
        import unit
        spectral = unit.load_unit(ROOT / "harness" / "oracles" / "spectral_definition_oracle.py")
        a = np.zeros((7, 7))
        for i in range(6):
            a[i, i + 1] = a[i + 1, i] = 1.0
        b, system = a.sum(1), np.eye(7) - 0.375 * a
        left = [[Fraction(x) for x in [*row, c]] for row, c in zip(system.tolist(), b.tolist())]
        for i in range(7):                                                                          # Gauss and Jordan
            left[i] = [x / left[i][i] for x in left[i]]
            left = [r if j == i else [x - r[i] * y for x, y in zip(r, left[i])] for j, r in enumerate(left)]
        exact = np.array([float(r[-1]) for r in left])
        got = spectral.refined(a, 0.375, np.linalg.inv(system), exact * (1 + 1e-9 * np.arange(7)), b)
        self.assertLessEqual(np.abs(got / exact - 1).max(), 2.3e-16)

    def test_a_leading_vector(self):
        import numpy as np
        from eigen_check import sharp_leading
        a = np.zeros((12, 12))
        for i in range(12):
            for j in (1, 3):
                a[i, (i + j) % 12] = a[(i + j) % 12, i] = 1.0
        vals, vecs = np.linalg.eigh(a)
        vecs[:, -1] += 1e-13 * np.arange(12)
        v = sharp_leading([[Fraction(int(x)) for x in row] for row in a], vals, vecs)
        self.assertLessEqual(np.ptp(np.abs(v)) / np.abs(v).max(), 1e-16)                   # every node alike: the network is regular


class Compared(unittest.TestCase):
    def test_what_counts_as_decided_otherwise(self):
        was = [["1", "0.5"], ["NA"]]
        self.assertEqual(kernels.moved(was, [["1", "0.50000000000001"], ["NA"]]), "")
        for now in (None, [["1", "0.5"]], [["1"], ["0.5"]], [["1", "0.5"], ["0"]], [["2", "0.5"], ["NA"]], [["1", "-0.5"], ["NA"]],
                    [["1", "nan"], ["NA"]], [["inf", "0.5"], ["NA"]]):
            self.assertNotEqual(kernels.moved(was, now), "", now)
            self.assertNotEqual(kernels.moved(now, was), "", now)
        self.assertEqual(kernels.moved(None, None), "")

    def test_a_cell_is_reported_once_and_a_late_one_never(self):
        a, b = {"e g": [["1"]], "e h": [["1"]]}, {"e g": None, "e h": kernels.LATE}
        self.assertEqual(kernels.differences("s", {"x": a, "y": b, "z": b}), ["s: e g: x and y: a value under one alone"])
        self.assertEqual(kernels.differences(kernels.JUDGE, {"x": {"e g": ["Space", 2]}, "y": {"e g": None}}),
                         ["judge: e g: x and y: ['Space', 2] and None"])

    def test_every_definition_with_a_solver_is_looked_at(self):
        self.assertGreater(len(kernels.scripts()), 20)
        for s in kernels.scripts()[:-1]:
            self.assertTrue((ROOT / "harness" / "oracles" / f"{s}_definition_oracle.py").exists(), s)


if __name__ == "__main__":
    unittest.main()
