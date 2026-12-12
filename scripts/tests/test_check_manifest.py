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

    def test_other_side_is_accepted_on_a_one_sided_row(self):
        """The key the judge reads: with it the row leaves the list of open sides."""
        spec, name, ospec = self.oracle_of(*ONE_SIDED)
        self.assertIn(spec.get("compare") or ospec.get("compare"), ("ge", "le"))
        spec["other_side"] = {"abs": 0, "rel": 0.5}
        got = cm.check()
        self.assertEqual(len(got), len(spec["oracles"]), got)
        self.assertTrue(all("one_sided_open.tsv" in p and "remove the line" in p for p in got))
        rows = {(ONE_SIDED[1], o) for o in spec["oracles"]}
        self.assertEqual(cm.check(cm.load_open_sides() - rows), [])
        del spec["other_side"]
        ospec["other_side"] = {"rel": 0.5}
        self.assertEqual(cm.check(cm.load_open_sides() - {(ONE_SIDED[1], name)}), [])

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
        """The plant: the list of open sides without one of its rows, as if the row were new."""
        spec, name, _ = self.oracle_of(*ONE_SIDED)
        got = cm.check(cm.load_open_sides() - {(ONE_SIDED[1], name)})
        self.assertEqual(len(got), 1)
        self.assertIn(f"{ONE_SIDED[1]}: oracle {name}: a one-sided row needs other_side", got[0])

    def test_the_judge_reads_the_key_the_checker_accepts(self):
        text = (ROOT / "runner" / "verify.py").read_text()
        self.assertIn('os_.get("other_side", spec.get("other_side"))', text)


if __name__ == "__main__":
    unittest.main()
