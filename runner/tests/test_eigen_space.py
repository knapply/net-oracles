"""runner/eigen_space.py: where the leading eigenvalue is repeated the vectors of its eigenspace are answers and nothing
else is. s061_power_law of fuzz seed 20270111333: a triangle with weights 1, 1, -1 and a node tied by weight 0."""
import json
import math
import os
import random
import sys
import tempfile
import types
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [ROOT, os.path.join(ROOT, "harness"), os.path.join(ROOT, "harness", "oracles")]

try:
    import numpy as np
    import topography_definition_oracle as topo
except ImportError:      # pragma: no cover
    np = None

from runner import eigen_space as es, verify  # noqa: E402
from runner.schema import Outcome  # noqa: E402

EDGES, WEIGHTS = [(2, 0), (0, 1), (1, 3), (1, 2)], [1.0, 1.0, 0.0, -1.0]
PARAMS = {"fn": "eigenvector", "mode": "in", "weighted": True, "scale": "unit", "loops": "once"}
TOL = (1e-9, 1e-10)


def unit(*x):
    size = math.sqrt(sum(v * v for v in x))
    return [v / size for v in x]


GOOD = (unit(2, 1, 1, 0), unit(1, 1, 0, 0), unit(1, 0, 1, 0), unit(1, 3, -2, 0))
BAD = {"the eigenvalue -2": unit(-1, 1, 1, 0), "one element off": unit(2, 1, 1.001, 0), "the node without a tie": unit(2, 1, 1, 0.01),
       "too short": [0.9 * v for v in GOOD[0]], "the sign": [-v for v in GOOD[0]], "zero": [0.0] * 4,
       "no number": [math.nan] * 4, "a value short": GOOD[1][:3]}


@unittest.skipIf(np is None, "numpy")
class EigenSpace(unittest.TestCase):
    def space(self, edges=EDGES, weights=WEIGHTS, n=4, directed=False, **params):
        return es.of_graph(dict(PARAMS, **params), n, edges, weights, directed)

    def test_the_vectors_of_the_space_and_no_other(self):
        sp = self.space()
        self.assertEqual((sp.count, round(sp.value, 12), round(sp.next, 12)), (2, 1, 0))
        for x in GOOD:
            self.assertEqual(es.check(sp, PARAMS, x, *TOL), (True, ""), x)
        for what, x in BAD.items():
            self.assertFalse(es.check(sp, PARAMS, x, *TOL)[0], what)

    def test_only_an_exact_repetition_of_a_positive_leading_value(self):
        self.assertIsNone(self.space(weights=[1.0, 1.0, 0.0, 1.0]))                    # 2, -1, -1
        self.assertIsNone(self.space(weights=[1.0, 1.0, 0.0, -1.0 + 2.0 ** -52]))      # apart by a rounding, not equal
        self.assertIsNone(self.space(weights=[0.0] * 4))
        self.assertIsNone(self.space(directed=True))
        self.assertEqual(self.space(weighted=False, edges=[(0, 1), (2, 3)]).count, 2)

    def test_two_equal_components_with_positive_weights_take_no_negative_element(self):
        sp = self.space(edges=[(0, 1), (2, 3)], weights=[2.0, 2.0])
        self.assertTrue(es.check(sp, PARAMS, unit(1, 1, 3, 3), *TOL)[0])
        self.assertFalse(es.check(sp, PARAMS, unit(-1, -1, 3, 3), *TOL)[0])
        self.assertFalse(es.check(sp, PARAMS, unit(1, 2, 3, 3), *TOL)[0])

    def test_what_an_iteration_may_leave_is_its_stopping_rule_s(self):
        sp = self.space()
        left = es.left_by(sp, 1e-14)
        self.assertLess(left, 2e-13)
        self.assertEqual(es.left_by(sp, None), 0.0)
        off = unit(2, 1, 1 + 1e-6, 0)
        self.assertFalse(es.check(sp, PARAMS, off, 0.0, 0.0, left)[0])
        self.assertTrue(es.check(sp, PARAMS, off, 0.0, 0.0, 2e-6)[0])
        self.assertFalse(es.check(sp, PARAMS, GOOD[0], *TOL, 1e-4)[0])                 # too much to judge

    def test_the_definition_gives_no_value_there(self):
        rng, seen = random.Random(5), 0
        for _ in range(1500):
            n = rng.randint(2, 7)
            edges = [(u, v) for u in range(n) for v in range(u, n) if rng.random() < 0.6]
            if not edges:
                continue
            ws = [float(rng.choice((-1, 0, 1, 1, 2))) for _ in edges]
            sp = self.space(edges=edges, weights=ws, n=n)
            fx = types.SimpleNamespace(n=n, directed=False, weighted=True, src=[u for u, _v in edges], tgt=[v for _u, v in edges],
                                       weights=ws)
            if sp is not None:
                seen += 1
                self.assertIsNone(topo.eigenvector(fx, PARAMS), (edges, ws))
        self.assertGreater(seen, 20)

    def test_a_candidate_is_judged_by_it(self):
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "meta.json"), "w", encoding="utf-8") as f:
                json.dump({"n": 4, "directed": False, "weighted": True}, f)
            with open(os.path.join(d, "edges.csv"), "w", encoding="utf-8") as f:
                f.write("from,to,weight\n" + "".join(f"{u},{v},{w}\n" for (u, v), w in zip(EDGES, WEIGHTS)))
            meta = {"decl": "subspace", "special": None, "mode": "values", "fixture": "g", "params": PARAMS,
                    "subspace": {"dir": d, "uniqueness": "eigenvector", "rel": TOL[0], "abs": TOL[1], "golden_cell": None}}

            def settle(x):
                return verify.settle(meta, x, [], {"abs": TOL[1], "rel": TOL[0]}, None, None)
            for x in GOOD:
                self.assertEqual(settle(x)[::2], (Outcome.match, verify.SUBSPACE_CHECKED), x)
            for what, x in BAD.items():
                self.assertIn(settle(x)[0], (Outcome.mismatch_value, Outcome.mismatch_shape), what)


if __name__ == "__main__":
    unittest.main()
