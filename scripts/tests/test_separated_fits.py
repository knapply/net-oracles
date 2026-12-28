"""lr_qap where the logistic likelihood has no maximum: the definition and r_inference.R decide it exactly and give no value."""
import itertools
import random
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "harness"), str(ROOT / "harness" / "oracles")]
import common  # noqa: E402
import inference_definition_oracle as inference  # noqa: E402
import unit  # noqa: E402

# No maximum on either. Newton's steps can come to rest on both, at coefficients of 37, where the matrix of the step is singular but
# for its rounding; whether they do is up to the processor
FALSE_ENDS = ((6, False, "011111101101110100111011100101110110"), (8, True, "0" * 33 + "1" + "0" * 5 + "1" + "0" * 24))


def net(n, directed, bits):
    ties = [(i, j) for i in range(n) for j in range(n) if bits[i * n + j] == "1" and (directed or i < j)]
    return common.Fixture(name="t", n=n, directed=directed, weighted=False, tags=[], src=[a for a, _ in ties], tgt=[b for _, b in ties],
                          weights=[1.0] * len(ties))


def cases():
    """The two above, networks with every dyad tied and with none, and random ones."""
    rng, out = random.Random(3), list(FALSE_ENDS)
    for n, d, p in [(4, True, 0), (4, True, 1), (5, False, 0), (5, False, 1)] + [
            (rng.randrange(3, 8), rng.random() < 0.5, rng.random()) for _ in range(150)]:
        m = [[int(i != j and rng.random() < p) for j in range(n)] for i in range(n)]
        out.append((n, d, "".join(str(m[i][j] if d else m[min(i, j)][max(i, j)]) for i in range(n) for j in range(n))))
    return out


def separable(x, y):
    """The same question asked of another method: a linear programme for the direction."""
    from scipy.optimize import linprog
    a = x * (2 * y - 1)[:, None]
    return np.linalg.matrix_rank(x) < 3 or -linprog(-a.sum(axis=0), A_ub=-a, b_ub=np.zeros(len(a)), bounds=[(-1, 1)] * 3).fun > 1e-7


class Separated(unittest.TestCase):
    def test_the_rule_is_what_a_linear_programme_finds(self):
        found = []
        for c in cases():
            _a, _cs, x, y = inference.lrqap_design(net(*c))
            found.append(inference.no_maximum(x, y))
            self.assertEqual(found[-1], separable(x, y), c)
        self.assertTrue(20 < sum(found) < len(found) - 20, sum(found))

    def test_no_value_where_newton_comes_to_rest_without_a_maximum(self):
        rest = np.array([-37.0, 0.0, 1.0]), np.full(3, 6.7e7), -1e-15           # what such an end looks like
        entries = {}, {"part": "null_deviance"}, {"part": "p", "reps": 5, "seed": 1}
        with mock.patch.object(inference, "logistic_fit", lambda _x, _y: rest):
            for c, e in itertools.product(FALSE_ENDS, entries):
                with self.assertRaisesRegex(unit.Declined, "no maximum"):
                    inference.compute(net(*c), {"fn": "lr_qap", **e})
            # without the question asked first, that end is the answer
            with mock.patch.object(inference, "no_maximum", lambda _x, _y: False):
                for c, e in itertools.product(FALSE_ENDS, entries):
                    self.assertTrue(inference.compute(net(*c), {"fn": "lr_qap", **e}))

    def test_the_script_in_r_decides_the_same(self):
        if not shutil.which("Rscript"):
            self.skipTest("no R")
        text = (ROOT / "harness" / "oracles" / "r_inference.R").read_text()
        rule = re.search(r"^no_maximum <- function.*?^}$", text, re.M | re.S).group(0)
        self.assertEqual(text.count("no_maximum("), 2)         # before netlogit, and for the null deviance
        code, due = [rule], []
        for c in itertools.islice(cases(), 60):
            _a, _cs, x, y = inference.lrqap_design(net(*c))
            due.append(inference.no_maximum(x, y))
            code.append("cat(no_maximum(matrix(c(%s), ncol = 3), c(%s)), '')" % (
                ", ".join(str(int(v)) for v in x.T.ravel()), ", ".join(str(int(v)) for v in y)))
        out = subprocess.run(["Rscript", "-"], input="\n".join(code), capture_output=True, text=True, check=True).stdout
        self.assertEqual([w == "TRUE" for w in out.split()], due)


if __name__ == "__main__":
    unittest.main()
