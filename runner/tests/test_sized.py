"""runner/sized.py against the harness's generating copy (harness/sizes/sized.py): the same
admission decisions on the repository's limits and manifest, the same summaries, and the same
verdicts of the summary comparison; and the flat-vector round trip the judge relies on."""
import importlib.util
import math
import os
import random
import unittest

from runner import config, references, sized

HARNESS = os.path.join(config.REPO, "harness")
GENERATING = os.path.join(HARNESS, "sizes", "sized.py")


def _harness_sized():
    spec = importlib.util.spec_from_file_location("harness_sizes_sized", GENERATING)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@unittest.skipUnless(os.path.exists(GENERATING), "no harness/sizes/sized.py (an extracted runner asset)")
class SameAsHarness(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.h = _harness_sized()
        cls.limits = sized.load_limits(HARNESS)

    def test_admission(self):
        manifest = references.load_manifest(HARNESS)
        sizes = [(1000, 60000), (2000, 9000), (5000, 15000), (12000, 50000), (60000, 300000),
                 (100000, 400000), (200000, 1000000), (400000, 2000000)]
        n_checked = 0
        for _a, _key, spec in manifest:
            if "params" not in spec:
                continue
            for oracle, os_ in (spec.get("oracles") or {}).items():
                for n, m in sizes:
                    for tier in ("mid", "large"):
                        want = self.h.admitted(oracle, spec, os_ or {}, n, m, tier)
                        self.assertEqual(sized.admitted(self.limits, oracle, spec, os_ or {}, n, m, tier), want,
                                         (_key, oracle, n, m, tier))
                        n_checked += 1
        self.assertGreater(n_checked, 1000)

    def test_summaries_and_verdicts(self):
        rng = random.Random(3)
        n = 3000
        floats = [rng.random() * 10 for _ in range(n)]
        ints = [float(rng.randrange(40)) for _ in range(n)]
        groups = [tuple(sorted(rng.sample(range(90), 3))) for _ in range(2000)]
        for v in (floats, ints, groups, floats[:5], [1.0, math.inf, float("nan")] * 500):
            a, b = sized.summarize(v), self.h.summarize(v)
            self.assertEqual(repr(a), repr(b))
        cases = []
        bumped = floats[:]
        bumped[11] += 1.0
        moved = ints[:]
        moved[100], moved[200] = moved[200] + 1, moved[100] - 1
        regrouped = groups[:]
        regrouped[0] = (0, 1, 2)
        cases += [(floats, floats, 1e-9, 1e-12, "values", False), (bumped, floats, 1e-9, 1e-12, "values", False),
                  (ints, ints, 0, 0, "values", True), (moved, ints, 0, 0, "values", True),
                  (groups, groups, 0, 0, "sets", True), (regrouped, groups, 0, 0, "sets", True),
                  ([x - 1 for x in floats], floats, 1e-9, 0, "ge", False),
                  ([x - 1 for x in floats], floats, 1e-9, 0, "le", False), (floats[:-1], floats, 1e-9, 0, "values", False)]
        for ours, ref, rel, abs_, mode, exact in cases:
            s = self.h.summarize(ref)
            self.assertEqual(sized.summary_agree(ours, s, rel, abs_, mode, exact)[0],
                             self.h.summary_agree(ours, s, rel, abs_, mode, exact)[0], (mode, exact))


class Flat(unittest.TestCase):
    def test_unflatten_round_trip(self):
        for vals, mode in (([3.0, 1.0, 2.0], "values"), ([(1.0, 2.0), (3.0,), ()], "values"),
                           ([(2.0, 1.0), (5.0,)], "sets"), ([4.0, 4.0, 1.0], "partition"), ([(7.0,), (1.0,)], "sets")):
            canon = references.canonical(vals, mode)
            back = sized.unflatten(references.flatten(canon), mode)
            want = [g if isinstance(g, tuple) else (g,) for g in canon] if mode == "sets" else canon
            # a one-number group and a number summarize alike within a grouped vector
            self.assertEqual(sized.summarize(back), sized.summarize(want), (vals, mode))
            self.assertEqual(len(back), len(want))

    def test_exact(self):
        self.assertTrue(sized.is_exact("partition", {"rel": 1e-9}))
        self.assertTrue(sized.is_exact("values", {"rel": 0, "abs": 0}))
        self.assertFalse(sized.is_exact("values", {"rel": 1e-12}))

    def test_candidate_budget(self):
        lim = {"classes": {"linear": "n_plus_m", "paths": "nm", "dense": "n"}, "fns": {"degree": "linear",
                                                                                     "betweenness": "paths"}}
        spec = {"params": {"fn": "degree"}}
        self.assertIsNone(sized.candidate_admission(None, lim, spec, 10 ** 6, 10 ** 7))
        self.assertIsNone(sized.candidate_admission({"linear": 100}, lim, spec, 40, 60))
        self.assertIn("over", sized.candidate_admission({"linear": 100}, lim, spec, 40, 61))
        self.assertIn("names no paths", sized.candidate_admission({"linear": 100}, lim,
                                                                  {"params": {"fn": "betweenness"}}, 4, 6))


if __name__ == "__main__":
    unittest.main()
