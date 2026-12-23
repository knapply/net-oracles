"""harness/check_manifest.py on the committed manifest and on entries broken on purpose: an
oracle's own tolerance, and the bound of a one-sided row's open side (`other_side`), which the
judge reads and the checker used to refuse as an unknown key."""
import copy
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "harness"))
import check_manifest as cm  # noqa: E402

ONE_SIDED = ("layout", "layout_stress_vs_kamada_kawai")     # a `le` entry


class Manifest(unittest.TestCase):
    def setUp(self):
        self.real = cm.load_manifest_by_area
        self.areas = copy.deepcopy(self.real(include_presets=True))
        cm.load_manifest_by_area = lambda include_presets=True: self.areas

    def tearDown(self):
        cm.load_manifest_by_area = self.real

    def oracle_of(self, area, key):
        spec = self.areas[area][key]
        name = sorted(spec["oracles"])[0]
        return spec, name, spec["oracles"][name]

    def test_the_committed_manifest_is_clean(self):
        self.assertEqual(cm.check(), [])

    def test_a_tolerance_fitted_to_the_differences_is_refused(self):
        """The plant: a note that sets its tolerance by the largest difference seen."""
        every = {k: v for es in self.areas.values() for k, v in es.items()}
        spec = every["birank"]
        for note in ("the tolerance is about twice the largest difference seen (0.0063).",
                     "both stop an iterative optimizer (largest difference seen 5.5e-10).",
                     "within 4.3e-8 relative (largest seen), hence rel 1e-7."):
            spec["note"] = note
            got = cm.unbounded_problems(every, cm.load_unbounded())
            self.assertEqual(["derive the" in p and p.startswith("birank") for p in got], [True], note)
        spec["note"] = ("three decimals are printed, so half a unit in the last place is 5e-4; "
                        "largest difference seen 4.8e-4.")
        self.assertEqual(cm.unbounded_problems(every, cm.load_unbounded()), [])

    def test_the_unbounded_list_only_shrinks(self):
        every = {k: v for es in self.areas.values() for k, v in es.items()}
        rows = cm.load_unbounded()
        self.assertEqual(cm.unbounded_problems(every, rows), [])
        self.assertTrue(cm.unbounded_problems(every, rows + [("degree_all", "*", "why")]))
        self.assertTrue(cm.unbounded_problems(every, rows[1:]))
        gone = [("no_such_entry", "*", "why")] + rows[1:]
        self.assertTrue(any("no such tolerance" in p for p in cm.unbounded_problems(every, gone)))

    def test_prose_names_no_candidate(self):
        """The plant: a reason stated relative to one tool under judgement."""
        area, key = next((a, k) for a, es in self.areas.items() for k, s in es.items()
                         if any(o.get("reason") for o in s["oracles"].values()))
        oracle = next(o for o in self.areas[area][key]["oracles"].values() if o.get("reason"))
        oracle["reason"] = "NetworkX counts a loop once, the candidate twice."
        self.assertTrue(any("relative to 'the candidate'" in p for p in cm.check()))

    def test_a_citation_of_a_missing_document_is_refused(self):
        got = cm.prose_problems({}, {"x.yaml": "a\n# see docs/drafts/gone.md\n"}, ROOT)
        self.assertEqual(got, ["x.yaml:2: cites docs/drafts/gone.md, which does not exist"])

    def test_a_misspelt_oracle_tolerance_is_refused(self):
        """The plant: `ab` for `abs` in an oracle's own tolerance (read as an exact comparison)."""
        area, key = next((a, k) for a, es in self.areas.items() for k, s in es.items()
                         if any(isinstance(o, dict) and "tolerance" in o for o in s["oracles"].values()))
        name = next(n for n, o in self.areas[area][key]["oracles"].items() if "tolerance" in o)
        for bad in ({"ab": 1e-9, "rel": 0}, {"abs": 1e-9}, {"abs": -1, "rel": 0}, {"abs": "x", "rel": 0}, 1e-9):
            self.areas[area][key]["oracles"][name]["tolerance"] = bad
            got = [p for p in cm.check() if "tolerance" in p]
            self.assertEqual(len(got), 1, (bad, got))
            self.assertIn(f"{key}: oracle {name}: tolerance", got[0])

    def open_row(self):
        """The ONE_SIDED row with its bound taken away, as an open row on the list (the list is
        empty since every committed one-sided row has its bound)."""
        spec, name, ospec = self.oracle_of(*ONE_SIDED)
        spec.pop("other_side", None)
        ospec.pop("other_side", None)
        return spec, name, ospec, cm.load_open_sides() | {(ONE_SIDED[1], o) for o in spec["oracles"]}

    def test_other_side_is_accepted_on_a_one_sided_row(self):
        """The key the judge reads: with it the row leaves the list of open sides."""
        spec, name, ospec, listed = self.open_row()
        self.assertIn(spec.get("compare") or ospec.get("compare"), ("ge", "le"))
        self.assertEqual(cm.check(listed), [])
        spec["other_side"] = {"abs": 0, "rel": 0.5}
        got = cm.check(listed)
        self.assertEqual(len(got), len(spec["oracles"]), got)
        self.assertTrue(all("one_sided_open.tsv" in p and "remove the line" in p for p in got))
        rows = {(ONE_SIDED[1], o) for o in spec["oracles"]}
        self.assertEqual(cm.check(listed - rows), [])
        del spec["other_side"]
        ospec["other_side"] = {"rel": 0.5}
        self.assertEqual(cm.check(listed - {(ONE_SIDED[1], name)}), [])

    def test_a_malformed_other_side_is_refused(self):
        spec, name, ospec = self.oracle_of(*ONE_SIDED)
        for bad in ({"abs": -1}, {"ab": 1}, {}, 0.5, {"abs": True}):
            ospec["other_side"] = bad
            self.assertTrue(any(f"oracle {name}: other_side" in p for p in cm.check()), bad)

    def test_other_side_on_a_value_row_is_refused(self):
        area, key = next((a, k) for a, es in self.areas.items() for k, s in es.items()
                         if s.get("compare", "values") == "values"
                         and not any(isinstance(o, dict) and "compare" in o for o in s["oracles"].values()))
        spec, name, ospec = self.oracle_of(area, key)
        ospec["other_side"] = {"abs": 1}
        self.assertTrue(any("other_side on a row that is not one-sided" in p for p in cm.check()))
        del ospec["other_side"]
        spec["other_side"] = {"abs": 1}
        self.assertTrue(any("other_side on an entry with no one-sided row" in p for p in cm.check()))

    def test_a_new_one_sided_row_must_bound_its_open_side(self):
        """The plant: a one-sided row without its bound that the list does not hold, as if new."""
        spec, name, _, _ = self.open_row()
        got = cm.check(cm.load_open_sides())
        self.assertEqual(len(got), 1)
        self.assertIn(f"{ONE_SIDED[1]}: oracle {name}: a one-sided row needs other_side", got[0])

    def test_the_list_of_open_sides_is_empty(self):
        """B13: every one-sided row of the committed manifest bounds its open side."""
        self.assertEqual(cm.load_open_sides(), set())

    def test_sampled_needs_a_reason_and_no_precision(self):
        spec, name, ospec = self.oracle_of(*ONE_SIDED)
        ospec["sampled"] = "draws without a seed it controls"
        self.assertEqual(cm.check(), [])
        for bad in ("", "  ", True, 1):
            ospec["sampled"] = bad
            self.assertTrue(any(f"oracle {name}: sampled must say why" in p for p in cm.check()), bad)
        ospec["sampled"] = "draws without a seed it controls"
        ospec["precision"] = {"abs": 0, "rel": 1e-12}
        self.assertTrue(any(f"oracle {name}: a sampled side declares no precision" in p for p in cm.check()))

    def test_a_rerun_band_needs_its_reason_and_fits_the_tolerance(self):
        spec, name, ospec = self.oracle_of(*ONE_SIDED)
        ospec["tolerance"] = {"abs": 1e-6, "rel": 1e-3}
        ospec["rerun"] = {"abs": 1e-7, "rel": 1e-7}
        ospec["rerun_reason"] = "an optimizer stopped on a flat objective (measured)"
        self.assertEqual(cm.check(), [])
        ospec["rerun_reason"] = ""
        self.assertTrue(any(f"oracle {name}: rerun needs rerun_reason" in p for p in cm.check()))
        ospec["rerun_reason"] = "x"
        ospec["rerun"] = {"abs": 1e-5, "rel": 1e-7}
        self.assertTrue(any(f"oracle {name}: rerun is wider than the side's tolerance" in p for p in cm.check()))
        ospec["rerun"] = {"abs": 1e-7}
        self.assertTrue(any(f"oracle {name}: rerun must be" in p for p in cm.check()))
        ospec["rerun"] = {"abs": 1e-7, "rel": 1e-7}
        ospec["sampled"] = "draws"
        self.assertTrue(any(f"oracle {name}: rerun and sampled together" in p for p in cm.check()))

    def test_the_judge_reads_the_key_the_checker_accepts(self):
        text = (ROOT / "runner" / "verify.py").read_text()
        self.assertIn('os_.get("other_side", spec.get("other_side"))', text)


if __name__ == "__main__":
    unittest.main()
