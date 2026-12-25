"""The tolerance of the Monte Carlo ERGM fits (ergm_fit_exact*) comes from the experiment the entry
asks for, not from any tool's differences: it is at least three standard errors of a maximum
likelihood estimate from `chains` x `samples` draws. The standard error is the delta method's,
sqrt(diag(I^-1 V I^-1) / draws), with I the information of the (possibly partly missing) data and V
the variance of the statistics at the exact estimate, both from the tally of every graph on the
subgraph's nodes. The draws are taken as independent, so the true error is no smaller."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path[:0] = [str(ROOT / "harness"), str(ROOT / "harness" / "oracles")]
try:
    import numpy as np
except ImportError:
    np = None
SIGMAS = 3


def standard_errors(e, fx):
    """The standard error of each coefficient, or None where the estimate is not finite."""
    import ergm_definition_oracle as D
    pairs = {(a, b) if fx.directed else (min(a, b), max(a, b)) for a, b in zip(fx.src, fx.tgt) if a != b}
    keep = D.subgraph_nodes(e["nodes"], fx.name)
    at = {v: i for i, v in enumerate(keep)}
    sub = {(at[i], at[j]) for i, j in pairs if i in at and j in at}
    missing = [tuple(x) for x in e.get("missing", [])]
    b = D.exact_mle_enumerated(e["terms"], len(keep), fx.directed, sub, missing)
    if b is None or not np.all(np.isfinite(b)):
        return None
    t, count = D.tally(e["terms"], len(keep), fx.directed)
    _, w = D.log_partition(t, count, np.array(b))
    d = t - w @ t
    v = d.T @ (d * w[:, None])
    some = D.consistent_tally(e["terms"], len(keep), fx.directed, sub, missing)
    inv = np.linalg.inv(D.score(t, count, *some, np.array(b))[1])
    return np.sqrt(np.diag(inv @ v @ inv) / (e["chains"] * e["samples"]))


@unittest.skipIf(np is None, "needs NumPy")
class Tolerance(unittest.TestCase):
    def test_every_monte_carlo_fit_is_held_to_three_standard_errors(self):
        import common
        seen, worst = 0, 0.0
        for key, spec in common.load_manifest_by_area()["ergm"].items():
            e = spec["params"]
            if "burnin" not in e or "nodes" not in e or "fixtures" not in e or e["fn"] != "ergm_fit":
                continue
            for name in e["fixtures"]:
                se = standard_errors(e, common.load_fixture(name))
                if se is None:
                    continue
                seen += 1
                worst = max(worst, float(se.max()))
                self.assertLessEqual(SIGMAS * float(se.max()), spec["tolerance"]["abs"], (key, name))
        self.assertGreater(seen, 15)
        self.assertGreater(SIGMAS * worst, 0.1)     # the 0.1 of every entry before was too small for two


if __name__ == "__main__":
    unittest.main()
