"""What a definition or the judge decides does not follow the processor (scripts/kernels.py): a few networks on which it once
did, under every kernel this machine can run, and the difference planted."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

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


@unittest.skipIf(len(kernels.available()) < 2, "this processor runs one of the kernels at most")
class Everywhere(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.networks = Path(cls.tmp.name)
        write(cls.networks)
        have = kernels.available()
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
        have = kernels.available()
        if not {"Haswell", "Sandybridge"} & set(have):
            self.skipTest("only the oldest kernel")
        said = {k: subprocess.run([sys.executable, "-c", SCAN.format(n=LONG)], capture_output=True, text=True, check=True, env={
            **os.environ, "OPENBLAS_CORETYPE": k, "OPENBLAS_NUM_THREADS": "1"}).stdout.strip() for k in have}
        self.assertEqual(set(said.values()), {"0", "1"}, said)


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
