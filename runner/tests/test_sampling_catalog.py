"""runner/catalog/sampling.toml against the manifest and the committed reference values: every row
it lists has a tolerance no wider than its derivation, and the reference's mean at every index (a
vector with no variation) passes only where the reference is itself an estimate whose variation is
within its own sampling error."""
import csv
import math
import os
import unittest

import yaml

from runner import verify
from runner.schema import Outcome

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
GOLDEN = os.path.join(ROOT, "harness", "golden")

# (entry, source) rows where the mean of a committed reference still passes: the source is an
# estimate, and on these networks its values differ by no more than its own sampling error. The
# list may only shrink (more draws behind a source remove a row); a new row is a failure.
FLAT_PASSES = {
    ("epi_sir_continuous", "eon"), ("epi_sis_continuous", "eon"), ("rw_end", "networkx"), ("rw_end", "pyigraph"),
    ("rst_edge_freq_nx", "networkx"),
}


def manifest():
    out = {}
    mdir = os.path.join(ROOT, "harness", "manifest")
    for name in sorted(os.listdir(mdir)):
        if name.endswith(".yaml"):
            with open(os.path.join(mdir, name)) as f:
                out.update(yaml.safe_load(f) or {})
    return out


def golden(source, fixture, entry):
    path = os.path.join(GOLDEN, source, fixture, entry + ".csv")
    if not os.path.exists(path):
        return None
    vals = []
    with open(path) as f:
        for row in csv.reader(f):
            for c in row:
                try:
                    vals.append(float(c))
                except ValueError:
                    pass
    return vals


class SamplingCatalog(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cat = verify.load_sampling()
        cls.man = manifest()
        cls.entries = sorted({e for e, _s in cls.cat})

    def rows(self):
        for e in self.entries:
            spec = self.man[e]
            for src, os_ in spec["oracles"].items():
                yield e, src, spec, os_.get("tolerance", spec.get("tolerance", {})), verify.sampling_of(self.cat, e, src)

    def test_every_entry_exists_with_its_draws(self):
        for e in self.entries:
            self.assertIn(e, self.man)
            p = self.man[e].get("params") or {}
            n = p.get("draws", p.get("runs"))
            if n is not None:
                self.assertEqual(n, self.cat[(e, None)]["draws"], e)
        for (e, src) in self.cat:
            if src is not None:
                self.assertIn(src, self.man[e]["oracles"], f"{e}: {src} is no source of the entry")

    def test_tolerances_are_no_wider_than_derived(self):
        seen = 0
        for e, src, _spec, tol, rec in self.rows():
            if e == "panther":          # shares near 0: a tolerance relative to the share, and never above the
                self.assertLess(float(tol["abs"]) + float(tol["rel"]), 0.06)      # Bernstein bound (runner/estimates.py)
                continue
            self.assertEqual(float(tol.get("rel", 0)), 0.0, f"{e}/{src}")
            self.assertLessEqual(float(tol["abs"]), verify.derived_tolerance(rec) + 1e-12,
                                 f"{e}/{src}: abs {tol['abs']} is wider than {rec}")
            seen += 1
        self.assertGreaterEqual(seen, 30)

    def test_every_committed_reference_has_the_one_total(self):
        """What verify.load_totals claims, on every committed reference: the sampled and the exact sides of a
        cell have the same sum. An entry left out of the list has cells where they differ, or one side only."""
        totals, seen = verify.load_totals(), 0
        for e in sorted(totals):
            self.assertEqual(self.man[e].get("compare", "values"), "values")
            for fx in sorted(os.listdir(os.path.join(GOLDEN, "definition"))):
                refs = [golden(src, fx, e) for src in self.man[e]["oracles"]]
                refs = [r for r in refs if r]
                for r in refs[1:]:
                    self.assertEqual(verify.other_total(r, refs[0]), "", f"{e} on {fx}")
                    seen += 1
        self.assertGreater(seen, 300)

    def test_derivation(self):
        d = verify.derived_tolerance
        self.assertEqual(d({"draws": 20000, "reference": 0, "z": 5.0}), 0.018)
        self.assertEqual(d({"draws": 20000, "reference": 20000, "z": 5.0}), 0.025)
        self.assertEqual(d({"draws": 20000, "reference": 2000, "z": 5.0}), 0.059)
        self.assertEqual(d({"draws": 4000, "reference": 40000, "z": 5.0}), 0.042)
        self.assertEqual(verify.reference_noise({"draws": 1, "reference": 0, "z": 5.0}, [0.1, 0.9]), 0.0)
        self.assertEqual(verify.reference_noise(None, [0.1, 0.9]), 0.0)
        self.assertAlmostEqual(verify.reference_noise({"draws": 1, "reference": 10000, "z": 5.0}, [0.5, 0.1]),
                               10 * math.sqrt((0.25 + 1e-4) / 1e4))

    def test_the_mean_passes_only_within_a_sampled_reference_s_error(self):
        passes, judged = set(), 0
        for e, src, spec, tol, rec in self.rows():
            if spec.get("compare", "values") != "values" or "compare" in spec["oracles"][src]:
                continue
            tol = {"abs": float(tol["abs"]), "rel": 0.0}
            meta = {"special": None, "mode": "values", "other_side": None, "sampled_reference": rec}
            for fx in sorted(os.listdir(os.path.join(GOLDEN, src))) if os.path.isdir(os.path.join(GOLDEN, src)) else ():
                ref = golden(src, fx, e)
                fin = [v for v in ref or () if math.isfinite(v)]
                if len(fin) < 2 or len(fin) != len(ref):
                    continue
                judged += 1
                mean = [sum(fin) / len(fin)] * len(fin)
                if verify.row_raw(meta, mean, ref, tol)[0] == Outcome.match and max(fin) - min(fin) > 1e-6:
                    self.assertTrue(rec["reference"], f"{e}/{src} on {fx}: the mean passes an exact reference")
                    passes.add((e, src))
        self.assertGreater(judged, 300)
        self.assertEqual(passes - FLAT_PASSES, set(), "the mean of a reference passes on a new row")
        self.assertEqual(FLAT_PASSES - passes, set(), "rows that no longer pass a flat vector: remove them from the list")

    def test_a_promised_error_is_the_tolerance_of_the_entry_and_the_exact_measure_has_its_own(self):
        for (e, src), err in verify.load_promised().items():
            tol = self.man[e]["oracles"][src]["tolerance"]
            self.assertEqual((float(tol["rel"]), float(tol["abs"])), (0.0, err), f"{e}/{src}")
            self.assertEqual(self.man[e]["tolerance"], tol, f"{e}: an estimate as good as the source's is wrong beside the exact side")
        self.assertEqual({e for e, _s in verify.load_promised()}, {"cx_cfb_approx_exact"})
        self.assertLess(float(self.man["cx_cfb"]["tolerance"]["abs"]), 1e-9)

    def test_an_exact_flat_answer_passes_a_promised_estimate_and_a_constant_no_exact_side(self):
        e, tol = "cx_cfb_approx_exact", {"abs": 0.05, "rel": 0.0}
        meta = {"special": None, "mode": "values", "other_side": None}
        exact, est = golden("definition", "complete6", e), golden("networkx", "complete6", e)
        self.assertEqual(verify.row_raw(dict(meta, promised=0.05), exact, est, tol)[0], Outcome.match)
        self.assertEqual(verify.row_raw(meta, exact, est, tol)[0], Outcome.mismatch_value)        # without the record
        self.assertEqual(verify.row_raw(dict(meta, promised=0.05), [v + 0.06 for v in exact], est, tol)[0], Outcome.mismatch_value)
        # more variation than twice the error is real: here every value is within the tolerance and the range is 0.09,
        # which a smaller error does not explain
        self.assertEqual(verify.row_raw(dict(meta, promised=0.04), [0.5] * 3, [0.455, 0.5, 0.545], tol)[0], Outcome.mismatch_value)
        seen = 0
        for fx in sorted(os.listdir(os.path.join(GOLDEN, "definition"))):
            ref = golden("definition", fx, e) or []
            fin = [v for v in ref if math.isfinite(v)]
            if len(fin) > 1 and max(fin) - min(fin) > 1e-6:
                seen += 1
                got = verify.row_raw(meta, [sum(fin) / len(fin)] * len(fin), ref, tol)[0]
                self.assertNotEqual(got, Outcome.match, fx)
                self.assertNotEqual(verify.row_raw(meta, [0.0] * len(fin), ref, tol)[0], Outcome.match, fx)
        self.assertGreater(seen, 10)


if __name__ == "__main__":
    unittest.main()
