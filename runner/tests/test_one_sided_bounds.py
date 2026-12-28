"""B13: the one-sided rows (compare: ge or le) that accepted any finite value on their open side
now state its bound (`other_side` in the manifest, from the measure's mathematics), and the judge
enforces it. Plants: for every such row and every committed reference, a candidate value just past
the bound fails and the reference itself passes; and one value per kind of bound that the
mathematics rules out (a correlation above 1, a p-value above 1, a negative codelength, a b-matching
below half the optimum, a criterion below the exhaustive minimum) fails."""
import math
import sys
import unittest
import unittest.mock
from pathlib import Path

from runner import readings, verify
from runner.schema import Outcome

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "harness"))
from common import GOLDEN, golden_source, load_fixture, load_manifest, read_values  # noqa: E402

# The 43 rows of harness/one_sided_open.tsv before B13 (entry, oracle).
ROWS = [
    ("ap_large_clique_size", "definition"), ("bcapprox_mean", "definition"),
    ("blockmodel_search_generalized_k3", "blockmodeling"), ("blockmodel_search_generalized_k3", "definition"),
    ("blockmodel_search_regular", "blockmodeling"), ("blockmodel_search_regular", "definition"),
    ("blockmodel_search_structural", "blockmodeling"), ("blockmodel_search_structural", "definition"),
    ("blockmodel_search_structural_k3", "blockmodeling"), ("blockmodel_search_structural_k3", "definition"),
    ("bmatching_greedy_half", "definition"), ("bmatching_greedy_half", "networkx"),
    ("bmatching_greedy_upper", "definition"), ("bmatching_greedy_upper", "networkx"),
    ("clapprox_mean", "definition"), ("core_periphery_minres_vs_cpnet", "cpnet"),
    ("core_periphery_ones_vs_cpnet", "cpnet"), ("core_periphery_vs_cpnet", "cpnet"),
    ("core_periphery_weighted_vs_cpnet", "cpnet"), ("core_periphery_zeros_vs_cpnet", "cpnet"),
    ("gt_match_half_bound", "jgrapht"), ("gt_match_half_bound", "networkx"),
    ("gt_match_upper_bound", "jgrapht"), ("gt_match_upper_bound", "networkx"),
    ("gt_tsp_christofides_ratio", "definition"), ("gt_tsp_christofides_ratio", "jgrapht"),
    ("gt_tsp_heuristics_bound", "definition"), ("gt_tsp_heuristics_bound", "jgrapht"),
    ("infomap_native", "infomap"), ("infomap_native_weighted", "infomap"), ("infomap_partition", "infomap"),
    ("infomap_partition_weighted", "infomap"), ("infomap_quality", "igraph"),
    ("layout_stress_vs_kamada_kawai", "networkx"), ("layout_stress_vs_kamada_kawai_weighted", "networkx"),
    ("leiden_quality", "networkx"), ("rst_chi_square", "definition"),
    ("sbm_fit_dc_vs_graphtool", "graphtool"), ("sbm_fit_vs_graphtool", "graphtool"),
    ("steiner_bounds_kou", "definition"), ("steiner_bounds_kou_weighted", "definition"),
    ("steiner_bounds_mehlhorn", "definition"), ("steiner_bounds_mehlhorn_weighted", "definition"),
]

MANIFEST = load_manifest(include_presets=True)


def row(entry, oracle):
    """(mode, tol, other_side) as the judge's plan builds them (runner/verify.py)."""
    spec = MANIFEST[entry]
    os_ = spec["oracles"][oracle]
    mode = os_.get("compare") or spec.get("compare")
    t = os_.get("tolerance") or spec["tolerance"]
    other = os_.get("other_side", spec.get("other_side"))
    return mode, {"abs": float(t["abs"]), "rel": float(t["rel"])}, (
        None if other is None else {"abs": float(other.get("abs", 0)), "rel": float(other.get("rel", 0))})


def references(entry, oracle):
    """Every committed reference vector of the row (flattened), by fixture."""
    source, variant = golden_source(oracle, entry)
    out = {}
    for d in sorted((GOLDEN / source).iterdir()) if (GOLDEN / source).is_dir() else []:
        vals = read_values(source, d.name, variant)
        if vals:
            flat = [float(x) for v in vals for x in (v if isinstance(v, tuple) else (v,))]
            if all(math.isfinite(x) for x in flat):
                out[d.name] = flat
    return out


def past(mode, b, tol, other):
    """A value just past the open side's bound of reference b."""
    reach = other["abs"] + other["rel"] * abs(b) + tol["abs"] + tol["rel"] * abs(b)
    step = 1e-6 * max(1.0, abs(b)) + 2 * tol["rel"] * (abs(b) + reach)
    return b + reach + step if mode == "ge" else b - reach - step


class EveryFormerlyOpenRow(unittest.TestCase):
    def test_every_row_has_a_bound(self):
        for entry, oracle in ROWS:
            mode, _tol, other = row(entry, oracle)
            self.assertIn(mode, ("ge", "le"), entry)
            self.assertIsNotNone(other, (entry, oracle))

    def test_a_value_past_the_bound_fails_and_the_reference_passes(self):
        checked = 0
        for entry, oracle in ROWS:
            mode, tol, other = row(entry, oracle)
            refs = references(entry, oracle)
            self.assertTrue(refs, f"{entry} / {oracle}: no committed reference to plant against")
            for fixture, ref in refs.items():
                with self.subTest(entry=entry, oracle=oracle, fixture=fixture):
                    self.assertEqual(verify.raw_outcome(mode, ref, ref, tol, other)[0], Outcome.match)
                    for i in range(len(ref)):
                        bad = list(ref)
                        bad[i] = past(mode, ref[i], tol, other)
                        got = verify.raw_outcome(mode, bad, ref, tol, other)
                        self.assertEqual(got[0], Outcome.mismatch_value, got)
                        self.assertIn("past the other side", got[1])
                        # without the bound the same value passed: the plant needs it
                        self.assertEqual(verify.raw_outcome(mode, bad, ref, tol, None)[0], Outcome.match)
                        checked += 1
        self.assertGreater(checked, 400)


class WhatTheMathematicsRulesOut(unittest.TestCase):
    def judge(self, entry, oracle, ours, ref):
        mode, tol, other = row(entry, oracle)
        return verify.raw_outcome(mode, ours, ref, tol, other)[0]

    def test_a_correlation_above_one_fails_against_a_reference_of_minus_one(self):
        # the tightest reach of the form abs + rel |b| that admits every correlation (abs 1, rel 1)
        self.assertEqual(self.judge("core_periphery_vs_cpnet", "cpnet", [1.0], [-1.0]), Outcome.match)
        self.assertEqual(self.judge("core_periphery_vs_cpnet", "cpnet", [1.01], [-1.0]), Outcome.mismatch_value)

    def test_a_p_value_above_one_fails(self):
        self.assertEqual(self.judge("rst_chi_square", "definition", [1.0], [1e-4]), Outcome.match)
        self.assertEqual(self.judge("rst_chi_square", "definition", [1.001], [1e-4]), Outcome.mismatch_value)

    def test_a_negative_codelength_stress_or_residual_fails(self):
        for entry, oracle, b in (("infomap_native", "infomap", 4.2), ("layout_stress_vs_kamada_kawai", "networkx", 3.0),
                                 ("core_periphery_minres_vs_cpnet", "cpnet", 12.0),
                                 ("sbm_fit_vs_graphtool", "graphtool", 80.0)):
            self.assertEqual(self.judge(entry, oracle, [0.0], [b]), Outcome.match, entry)
            self.assertEqual(self.judge(entry, oracle, [-0.5], [b]), Outcome.mismatch_value, entry)

    def test_a_matching_below_half_the_maximum_fails(self):
        self.assertEqual(self.judge("gt_match_upper_bound", "networkx", [6.5, 13.0], [13.0, 13.0]), Outcome.match)
        self.assertEqual(self.judge("gt_match_upper_bound", "networkx", [6.4, 13.0], [13.0, 13.0]), Outcome.mismatch_value)
        self.assertEqual(self.judge("bmatching_greedy_half", "definition", [26.0], [13.0]), Outcome.match)
        self.assertEqual(self.judge("bmatching_greedy_half", "definition", [26.1], [13.0]), Outcome.mismatch_value)

    def test_a_criterion_below_the_exhaustive_minimum_fails(self):
        self.assertEqual(self.judge("blockmodel_search_regular", "definition", [3.0], [3.0]), Outcome.match)
        self.assertEqual(self.judge("blockmodel_search_regular", "definition", [2.0], [3.0]), Outcome.mismatch_value)

    def test_a_tour_shorter_than_the_optimum_fails(self):
        # Christofides' reference is 3/2 OPT = 18, so OPT = 12
        self.assertEqual(self.judge("gt_tsp_christofides_ratio", "definition", [12.0], [18.0]), Outcome.match)
        self.assertEqual(self.judge("gt_tsp_christofides_ratio", "definition", [11.9], [18.0]), Outcome.mismatch_value)

    def test_a_steiner_tree_heavier_than_its_guarantee_or_lighter_than_the_optimum_fails(self):
        # kite's reference: [0, 2 (1 - 1/t) OPT, -OPT] = [0, 7.5, -5] (t = 4 terminals, OPT = 5)
        ref = [0.0, 7.5, -5.0]
        self.assertEqual(self.judge("steiner_bounds_mehlhorn", "definition", [0.0, 5.0, -5.0], ref), Outcome.match)
        self.assertEqual(self.judge("steiner_bounds_mehlhorn", "definition", [0.0, 7.5, -7.5], ref), Outcome.match)
        self.assertEqual(self.judge("steiner_bounds_mehlhorn", "definition", [-1.0, 5.0, -5.0], ref),
                         Outcome.mismatch_value)  # a negative defect count
        self.assertEqual(self.judge("steiner_bounds_mehlhorn", "definition", [0.0, 2.9, -5.0], ref),
                         Outcome.mismatch_value)  # index 1 below 0.4 of its reference (OPT is 5)


class SaidWhereTheVerdictIs(unittest.TestCase):
    def test_every_row_and_the_first_screen_say_that_it_is_a_limit(self):
        """A row that passes on one side says which side is not judged, and the screen counts such rows apart."""
        m, items = load_manifest(), []
        for entry, oracle in ROWS:
            how = m[entry]["oracles"][oracle].get("compare", m[entry].get("compare"))
            meta = dict(special=how, other_side=None, other_proven=False, values=None)
            _out, detail, cls = verify.settle(dict(meta, decl=None, rel=None), [1.0], [1.0], {"abs": 0.0, "rel": 0.0}, None, None)
            self.assertEqual((cls, detail.split(" (")[0]), (verify.ONE_SIDED, "within its bound; not judged " + {"ge": "above", "le": "below"}[how] + " it"))
            items.append(dict(entry=entry, oracle=oracle, fixture="karate", outcome="match", klass="pass", detail=detail, canary=False, **{"class": cls}))
        with unittest.mock.patch.object(readings, "explain", lambda *a: ({}, m)):
            lines, _declare = readings.screen(items, None, None)
        said = [ln for ln in lines if ln.startswith("BOUND ONLY")]
        self.assertEqual(len(said), 1, lines)
        self.assertIn(f"{len(ROWS)} rows", said[0])
        self.assertIn("not counted as agreed", said[0])


class TheTourBoundsPremise(unittest.TestCase):
    def test_the_heuristics_row_runs_on_at_most_18_nodes(self):
        """gt_tsp_heuristics_bound's other_side (rel 8) holds because a tour of n closure edges is at
        most n / 2 times the optimum and the row runs on at most 18 nodes."""
        for oracle in ("definition", "jgrapht"):
            refs = references("gt_tsp_heuristics_bound", oracle)
            self.assertTrue(refs)
            for fixture in refs:
                self.assertLessEqual(load_fixture(fixture).n, 18, (oracle, fixture))

    def test_the_steiner_rows_use_at_most_five_terminals(self):
        for entry in ("steiner_bounds_kou", "steiner_bounds_kou_weighted", "steiner_bounds_mehlhorn",
                      "steiner_bounds_mehlhorn_weighted"):
            self.assertEqual(MANIFEST[entry]["params"]["terminals"], "few", entry)


if __name__ == "__main__":
    unittest.main()
