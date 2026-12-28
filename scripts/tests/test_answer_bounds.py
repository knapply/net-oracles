"""The bounds of scripts/answer_bounds.py: true where the exact answer is known, tight, and a value
moved outside its tolerance fails."""

import math
import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent.parent
for p in (ROOT / "scripts", ROOT / "harness"):
    sys.path.insert(0, str(p))
import answer_bounds as ab  # noqa: E402
import common  # noqa: E402

FAST = ["ergm_fit_mple", "pagerank_networkx"]       # the workflow checks runs the whole check besides


class Closure(unittest.TestCase):
    def test_equals_the_definition(self):
        r = np.random.default_rng(3)
        off = ~np.eye(9, dtype=bool)
        for _ in range(20):
            x = r.random((9, 9)) * (r.random((9, 9)) < 0.4)
            np.fill_diagonal(x, 0)
            for name, f in ab.CLOSURES.items():
                want = ab.rem.statistic(name, x, x, x, 1.0, "min")
                np.testing.assert_allclose(f(x)[off], want[off], rtol=1e-13, atol=1e-13)


class Likelihood(unittest.TestCase):
    def check(self, entry, fixture, kind):
        spec = common.load_manifest()[entry]["params"]
        fx = common.load_fixture(fixture)
        p = len(spec["stats"] if kind == "rem" else spec["terms"])
        exact = np.array([float(x) for x in common.read_values("definition", fixture, entry)[:p]])
        r = np.random.default_rng(5)
        for size in (1e-1, 1e-2, 1e-3, 1e-5, 1e-7):
            at = exact + size * r.uniform(-1, 1, p)
            b = ab.KINDS[kind](fx, spec, [at], ["definition"])[0]
            far = np.abs(at - exact)
            self.assertTrue(np.all(far <= b + 1e-12), (entry, size, far, b))
            if size <= 1e-3:                       # first order: the bound is the distance
                self.assertLess(float(np.max(b)), 1.2 * float(np.max(far)) + 1e-9)

    def test_the_bound_holds_the_maximum_and_is_tight(self):
        self.check("rem_fit_basic", "kite", "rem")
        self.check("rem_fit_recency", "florentine", "rem")
        self.check("ergm_mple_undirected", "karate", "logit")

    def test_far_from_any_maximum_there_is_no_bound(self):
        fx = common.load_fixture("kite")
        spec = common.load_manifest()["ergm_mple_undirected"]["params"]
        self.assertTrue(math.isinf(ab.logit_bounds(fx, spec, [np.full(3, 40.0)], ["ergm"])[0].max()))


class OwnLikelihood(unittest.TestCase):
    """The one-normalizer likelihood of rem_fit_ties' remstats side: where it has no maximum, and
    where the tool stops short of one."""
    entry, side = "rem_fit_ties", "remstats"

    def problem(self, fixture, reason):
        man = common.load_manifest()[self.entry]
        fx = common.load_fixture(fixture)
        v = ab.returned("rem", man["params"], self.side, fixture, self.entry, fx.n)
        old = dict(ab.OWN[self.entry, self.side])
        ab.OWN[self.entry, self.side][fixture] = reason
        try:
            return ab.own_problem(self.entry, self.side, fx, man["params"], v, ab.tolerance(man, self.side))
        finally:
            ab.OWN[self.entry, self.side] = old

    def test_the_reasons_hold(self):
        self.assertIsNone(self.problem("complete5_dir", (0, 1, 1)))
        self.assertIsNone(self.problem("complete6", ab.EARLY))

    def test_a_wrong_reason_is_refused(self):
        self.assertIn("does not grow", self.problem("complete6", (0, 1, 1)))        # it has a maximum
        self.assertIn("no maximum", self.problem("complete5_dir", ab.EARLY))        # it has none
        self.assertIn("within its tolerance", self.problem("kite", ab.EARLY))       # the tool reaches it

    def test_the_slope_is_the_growth(self):
        fx = common.load_fixture("complete5_dir")
        spec = common.load_manifest()[self.entry]["params"]
        total, points = ab.own_events(fx, spec)
        d = np.array([0.0, 1.0, 1.0])

        def value(t):
            return t * float(total @ d) - sum(
                float((t * X @ d).max()) + math.log(float(c @ np.exp(t * (X @ d - (X @ d).max())))) for X, c in points)
        self.assertAlmostEqual((value(200.0) - value(100.0)) / 100, ab.own_slope(fx, spec, d), places=9)


class PageRank(unittest.TestCase):
    def test_the_bound_holds_the_exact_vector(self):
        man = common.load_manifest()
        for entry in ("pagerank", "pagerank_networkx", "pagerank_uniform_dangling"):
            for fixture in ("multi_loops_und", "multi_loops_dir", "gnp_dir_sparse"):
                fx = common.load_fixture(fixture)
                x = np.array([float(v) for v in common.read_values("definition", fixture, entry)])
                y = x + 1e-4 * np.random.default_rng(1).uniform(-1, 1, fx.n)
                b, exact = ab.pagerank_bounds(fx, man[entry]["params"], [y, x], ["a", "b"])
                self.assertGreaterEqual(float(b[0]), float(np.abs(x - y).sum()))
                self.assertLess(float(exact[0]), 1e-13)


class Minres(unittest.TestCase):
    def test_the_bound_holds_the_minimizer(self):
        entry = "core_periphery_minres_coreness"
        fx = common.load_fixture("gnp_und_dense")
        x = np.array([float(v) for v in common.read_values("definition", fx.name, entry)])
        for size in (1e-6, 1e-9):
            y = x + size * np.random.default_rng(2).uniform(-1, 1, fx.n)
            y /= np.linalg.norm(y)
            b = ab.minres_bounds(fx, {}, [y], ["definition"])[0]
            self.assertGreaterEqual(float(b[0]), float(np.abs(x - y).max()))
            self.assertLess(float(b[0]), 200 * size)

    def test_a_tolerance_wider_than_the_objective_resolves_is_refused(self):
        entry = "core_periphery_minres_coreness"
        spec = common.load_manifest()[entry]
        fx = common.load_fixture("gnp_und_dense")
        x = np.array([float(v) for v in common.read_values("definition", fx.name, entry)])
        window = ab.objective_window(fx, spec["params"], x)
        self.assertLess(spec["tolerance"]["abs"], window)
        self.assertGreater(2.0e-9, window)         # the tolerance the entry had

    def test_an_exact_fit_has_no_window(self):
        spec = common.load_manifest()["core_periphery_minres_coreness"]
        for fixture, exact in (("complete6", True), ("complete5_dir", True), ("gnp_und_dense", False)):
            v = np.array([float(x) for x in common.read_values("definition", fixture, "core_periphery_minres_coreness")])
            w = ab.objective_window(common.load_fixture(fixture), spec["params"], v)
            self.assertEqual(math.isinf(w), exact, (fixture, w))


class Rows(unittest.TestCase):
    def test_every_planted_value_fails(self):
        self.assertEqual(ab.plant_problems(), [])

    def test_the_quick_rows_hold(self):
        self.assertEqual(ab.problems(FAST), [])

    def test_a_row_outside_its_tolerance_is_reported(self):
        man = common.load_manifest()
        spec = man["ergm_mple_undirected"]
        old = spec["oracles"]["ergm"]["tolerance"]
        spec["oracles"]["ergm"]["tolerance"] = {"rel": 1e-8, "abs": 1e-11}
        load, ab.common.load_manifest = ab.common.load_manifest, lambda *a, **k: man
        try:
            got = ab.problems(["ergm_mple_undirected"])
        finally:
            ab.common.load_manifest = load
            spec["oracles"]["ergm"]["tolerance"] = old
        self.assertTrue(any("ergm: multi_loops_und" in p for p in got), got)


if __name__ == "__main__":
    unittest.main()
