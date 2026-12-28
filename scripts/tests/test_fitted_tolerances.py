"""The tolerances of the fitted power laws and network autocorrelation models: what a search in double precision reaches is let
through, what a search that stops earlier returns is not, and the bounds that the manifest gives for the tools hold."""
import json
import math
import re
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "harness"), str(ROOT / "harness" / "oracles")]
import common  # noqa: E402
import graph_theory_definition_oracle as gt  # noqa: E402
import inference_definition_oracle as inf  # noqa: E402
import numpy as np  # noqa: E402
import unit  # noqa: E402
from runner import judge  # noqa: E402

LAGS = ("network_lag_model", "network_lag_model_weighted", "network_error_model")


def search(f, a, b, stop):
    """Golden-section search for the largest f on (a, b), as a tool does that only compares values: it ends where the best
    value rises by less than `stop` of itself in a step, or where two values can no longer be told apart."""
    r = (math.sqrt(5) - 1) / 2
    c, d = b - r * (b - a), a + r * (b - a)
    fc, fd = f(c), f(d)
    while b - a > 1e-12:
        was = max(fc, fd)
        if fc > fd:
            b, d, fd = d, c, fc
            c = b - r * (b - a)
            fc = f(c)
        else:
            a, c, fc = c, d, fd
            d = a + r * (b - a)
            fd = f(d)
        if stop and b - a < 0.1 and abs(max(fc, fd) - was) <= stop * abs(was):
            break
    return (a + b) / 2


class Fitted(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.man = common.load_manifest()

    def outcome(self, entry, got, want, side=None):
        spec = self.man[entry]
        tol = (spec["oracles"][side] if side else spec)["tolerance"]
        return str(judge.compare(got, want, [], dict(judge.DEFAULT_TOL, **tol))[0])

    def tail(self, name):
        return gt.above_xmin(common.load_fixture(name), 2.0)

    def test_an_exponent_found_in_double_precision_and_one_from_an_early_stop(self):
        for name in ("karate", "florentine", "gnp_dir_sparse", "repeated_arc_dir"):
            xs = self.tail(name)
            best = gt.alpha_discrete(xs, 2.0)
            full, early = (search(lambda a: gt.loglik_discrete(a, xs, 2.0), 1.01, 20.0, stop) for stop in (0, 1e-8))
            for entry, f in (("gt_plfit_alpha", lambda a: a), ("gt_plfit_distance", lambda a: gt.distance_discrete(a, xs, 2.0))):
                self.assertEqual(self.outcome(entry, [f(full)], [f(best)]), "match", (name, entry))
                self.assertNotEqual(self.outcome(entry, [f(early)], [f(best)]), "match", (name, entry))
            top = gt.loglik_discrete(best, xs, 2.0)
            self.assertEqual(self.outcome("gt_plfit_loglik", [gt.loglik_discrete(full, xs, 2.0)], [top]), "match", name)
            self.assertNotEqual(self.outcome("gt_plfit_loglik", [gt.loglik_discrete(best + 1e-4, xs, 2.0)], [top]), "match", name)
            self.assertEqual(self.outcome("gt_plfit_loglik", [gt.loglik_discrete(best + 1e-4, xs, 2.0)], [top], "powerlaw"), "match", name)

    def test_a_rho_found_in_double_precision_and_one_from_an_early_stop(self):
        for name in ("karate", "gnp_und_sparse", "uniform_weights"):
            fx = common.load_fixture(name)
            for entry in LAGS:
                e = self.man[entry]["params"]
                if e.get("weighted") and not fx.weighted:
                    continue
                beta, (rho, sigma, ll) = inf.lnam(fx, e)
                w = inf.weight_matrix(fx, bool(e.get("weighted")))
                y, x = np.array(inf.num7(fx.n), float), np.column_stack([np.ones(fx.n), [(3 * v) % 5 for v in range(fx.n)]])

                def at(r):
                    top, b, s = inf.lnam_profile(w, y, x, e["model"], r)
                    return [*b, r, s, top]
                want = [*beta, rho, sigma, ll]
                f = lambda r: inf.lnam_profile(w, y, x, e["model"], r)[0]  # noqa: E731
                full, early = (search(f, max(rho - 0.3, -0.999), min(rho + 0.35, 0.999), stop) for stop in (0, 1.5e-8))
                self.assertEqual(self.outcome(entry, at(full), want), "match", (name, entry))
                self.assertNotEqual(self.outcome(entry, at(early), want), "match", (name, entry))

    def test_the_line_from_both_sides(self):
        # each entry with its own golden values: half the tolerance away matches, twice the tolerance does not
        for entry in ("gt_plfit_alpha", "gt_plfit_alpha_small", "gt_plfit_distance", "gt_plfit_loglik", "gt_plfit_loglik_small",
                      "lr_qap", *LAGS):
            spec = self.man[entry]
            path = ROOT / "harness" / "golden" / "definition" / "weighted_dir" / f"{entry}.csv"
            want = [float(v) for v in re.split(r"[\s;,]+", path.read_text())[1:] if v not in ("", "NA", "nan")]
            t = spec["tolerance"]
            self.assertLessEqual(max(t.values()), 1e-6, entry)
            for i, v in enumerate(want):
                for times, same in ((0.5, True), (2.0, False)):
                    got = list(want)
                    got[i] += times * (t["abs"] + t["rel"] * abs(v))
                    self.assertEqual(self.outcome(entry, got, want) == "match", same, (entry, i, times))
            for side, os_ in spec["oracles"].items():       # and a tool that stops earlier says so in its own block
                if side != "definition":
                    self.assertTrue(max(os_["tolerance"].values()) >= 1e-6 and "note" in os_ or entry == "gt_plfit_loglik_small", (entry, side))

    def test_what_a_tools_exponent_leaves_of_the_other_values(self):
        # the bounds in the notes of powerlaw and python-igraph, over exponents a: the information of one degree is at most
        # 1 / (a - 1) of its share of -L, and the law above a point moves by at most 1 / (e (a - 1))
        for a in (1.05, 1.2, 1.37, 1.6, 2.0, 3.0, 5.0, 9.0, 20.0):
            slope = gt.scaled_zeta_slope(a, 2.0) / gt.scaled_zeta(a, 2.0)
            h = 1e-4
            information = (gt.scaled_zeta_slope(a + h, 2.0) / gt.scaled_zeta(a + h, 2.0)
                           - gt.scaled_zeta_slope(a - h, 2.0) / gt.scaled_zeta(a - h, 2.0)) / (2 * h)
            size = -a * slope + math.log(gt.scaled_zeta(a, 2.0))      # -L of one degree where the law has the tail's mean logarithm
            self.assertLessEqual(information, size / (a - 1), a)
            for x in (3, 5, 10, 100, 10 ** 4, 10 ** 8):
                moved = abs(gt.share_from(a + h, x, 2.0) - gt.share_from(a - h, x, 2.0)) / (2 * h)
                self.assertLessEqual(moved, 1 / (math.e * (a - 1)) + 1e-9, (a, x))


class NoEstimate(unittest.TestCase):
    def net(self, n, src, tgt, directed=True, weights=None):
        return SimpleNamespace(n=n, src=src, tgt=tgt, directed=directed, weighted=weights is not None, weights=weights)

    def test_rho_that_no_likelihood_depends_on_has_no_estimate(self):
        lag, error = {"model": "lag"}, {"model": "error"}
        self.assertIsNone(inf.lnam(self.net(6, [1], [0]), lag))     # the response of node 0 is 0: rho multiplies nothing
        self.assertIn("rho is not identified", unit.WHY[-1])
        for fx, e in ((self.net(6, [0], [1]), lag), (self.net(6, [1, 0], [0, 1]), lag),
                      (self.net(6, [1], [0]), error)):
            self.assertEqual(len(inf.lnam(fx, e)[1]), 3)
        for net, e in ((self.net(6, [1, 2], [0, 0]), lag), (self.net(4, [2, 1, 1, 0, 2], [3, 0, 3, 0, 0]), error)):
            self.assertIsNone(inf.lnam(net, e))
        self.assertFalse(inf.rho_in_no_term(self.net(6, [0, 1], [1, 0]), False, "lag"))      # a cycle: rho is in the determinant
        self.assertTrue(inf.rho_in_no_term(self.net(6, [1, 3], [0, 3]), False, "lag"))       # a loop is left out of the model

    def test_a_maximum_at_the_end_is_the_end(self):
        end = json.loads(json.dumps(inf.lnam(common.load_fixture("two_cliques"), {"model": "error"})))[1][0]
        self.assertEqual(abs(end), 1.0)


if __name__ == "__main__":
    unittest.main()
