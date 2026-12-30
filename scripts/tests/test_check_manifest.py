"""harness/check_manifest.py on the committed manifest and on entries broken on purpose: an
oracle's own tolerance, and the bound of a one-sided row's open side (`other_side`), which the
judge reads and the checker used to refuse as an unknown key."""
import copy
import sys
import unittest
import re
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

    def test_an_input_left_out_for_a_difference_is_refused(self):
        """The plants: the sentence that stood on 29 NetworKit blocks until 24 December 2026, and
        two other wordings of the same; a refusal, a value that is not unique and a measure
        without an answer are grounds and pass."""
        block = self.areas["subgroups"]["modularity"]["oracles"]["networkit"]
        for text in ("NetworKit 11 returns a different value or none on these inputs, so no value is compared.",
                     "sna would answer by the convention of `reason`, and no output is kept.",
                     "The tool's value is a defect of the tool, so it is not kept as a reference."):
            block["undefined_reason"] = text
            got = [p for p in cm.check() if "leaves inputs out" in p]
            self.assertEqual(len(got), 1, text)
            self.assertTrue(got[0].startswith("modularity/networkit:"), got)
        for text in ("It raises ('Coverage is undefined for graphs without edges').",
                     "The partition is not unique there: another draw ends at another partition.",
                     "The ratio is 0 / 0; sna defines it as 1."):
            block["undefined_reason"] = text
            self.assertEqual([p for p in cm.check() if "leaves inputs out" in p], [], text)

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

    def test_an_oracles_lines_must_be_lines_of_the_file_it_reads(self):
        """The plants: `lines` (which lines of another entry's reference output a row compares) given
        as a number, as text, negative (Python would count from the end and compare another
        line), twice, or past the end of a committed file. None was checked."""
        area, key, name = next((a, k, n) for a, es in self.areas.items() for k, s in es.items()
                               for n, o in s["oracles"].items() if isinstance(o, dict) and "lines" in o)
        ospec = self.areas[area][key]["oracles"][name]
        good = ospec["lines"]
        for bad, say in ((good[0], "must be a non-empty list"), ("40", "must be a non-empty list"),
                         ([], "must be a non-empty list"), ([-1], "must be a non-empty list"),
                         ([True], "must be a non-empty list"), (good + good, "names a line twice"),
                         ([10 ** 6], "asks for line 1000000")):
            ospec["lines"] = bad
            got = [p for p in cm.check() if ": lines " in p]
            self.assertEqual(len(got), 1, (bad, got))
            self.assertIn(f"{key}: oracle {name}: lines {say}", got[0])
        ospec["lines"] = good
        self.assertEqual(cm.check(), [])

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
        ospec.pop("rerun", None), ospec.pop("rerun_reason", None)    # the row's own band: not with sampled
        ospec["sampled"] = "draws without a seed it controls"
        self.assertEqual(cm.check(), [])
        for bad in ("", "  ", True, 1):
            ospec["sampled"] = bad
            self.assertTrue(any(f"oracle {name}: sampled must say why" in p for p in cm.check()), bad)
        ospec["sampled"] = "draws without a seed it controls"
        ospec["precision"] = {"abs": 0, "rel": 1e-12}
        self.assertTrue(any(f"oracle {name}: a sampled side declares no precision" in p for p in cm.check()))

    def test_random_graphs_stands_beside_only_on_and_names_tags(self):
        spec = self.areas["ergm"]["ergm_terms_change_sums_directed"]["oracles"]["definition"]
        self.assertEqual(spec["random_graphs"], ["small"])
        for bad in ([], "small", ["tiny"]):
            spec["random_graphs"] = bad
            self.assertTrue(any("random_graphs is no list of fixture tags" in p for p in cm.check()), bad)
        spec["random_graphs"] = ["small"]
        del spec["only_on"]
        self.assertTrue(any("random_graphs says which random graphs" in p for p in cm.check()))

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


class NoParticularCandidate(unittest.TestCase):
    """No text beside a reference explains a value by what one candidate does."""

    def test_the_tree(self):
        self.assertEqual(cm.candidate_problems(), [])

    def test_a_truth_fitted_to_a_candidate_is_refused(self):
        for s in ("every algorithm of the candidate returns Kruskal's forest",
                  "the candidate reports 1, the value for identical partitions",
                  "against the candidate's seed-1 value, 0.42562",
                  "NetworkX keeps the last parallel edge; the\n        candidate keeps the first",
                  "# Conventions. This\n# candidate counts each edge",
                  "the candidate's own value there is 0.4", "the candidate's value is 0.4"):
            self.assertEqual([ok for *_x, ok in cm.candidate_mentions(s)], [False], s)

    def test_a_requirement_on_any_candidate_passes(self):
        for s in ("the candidate must refuse each", "the runner's check of the candidate's set: distinct",
                  "the property asked of the\n  # candidate", "one line per node (the candidate's partition)",
                  "a bound on the candidate's value"):
            self.assertEqual([ok for *_x, ok in cm.candidate_mentions(s)], [True], s)

    def test_a_planted_line_is_found_in_the_tree(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "harness" / "manifest"
            p.mkdir(parents=True)
            (p / "x.yaml").write_text("a:\n  # fine\n  reason: the candidate reports 1\n")
            got = cm.candidate_problems(Path(d))
        self.assertEqual(len(got), 1)
        self.assertIn("harness/manifest/x.yaml:3:", got[0])


class UndefinedWithAValue(unittest.TestCase):
    """A side declared undefined holds no finite reference output where another lineage has a value:
    the committed tree has none, and a declaration planted on a row that has an answer is refused."""

    @classmethod
    def setUpClass(cls):
        cls.areas = cm.load_manifest_by_area(include_presets=True)

    def test_the_committed_tree_has_none(self):
        self.assertEqual(cm.undefined_valued(self.areas), [])

    def test_a_planted_declaration_is_refused(self):
        """The plant: NetworkX's density on `pair` declared undefined, its reference output in place,
        while the definition has a value there."""
        areas = {"topography": {"density": copy.deepcopy(self.areas["topography"]["density"])}}
        spec = areas["topography"]["density"]
        self.assertEqual(cm.undefined_valued(areas), [])
        spec["oracles"]["networkx"]["undefined_on"] = ["pair"]
        spec["oracles"]["networkx"]["undefined_reason"] = "planted"
        got = cm.undefined_valued(areas)
        self.assertEqual([(a, k, o, g) for a, k, o, g, _other in got], [("topography", "density", "networkx", "pair")])
        self.assertNotEqual(cm.load_lineages(ROOT)("networkx", "density", "topography"),
                            cm.load_lineages(ROOT)(got[0][4], "density", "topography"))
        problems = cm.undefined_valued_problems(areas)
        self.assertEqual(len(problems), 1)
        self.assertIn("density: oracle networkx: declared undefined on pair", problems[0])
        # by tag as well as by name
        del spec["oracles"]["networkx"]["undefined_on"]
        import json
        meta = json.loads((ROOT / "harness" / "fixtures" / "pair" / "meta.json").read_text())
        spec["oracles"]["networkx"]["undefined_when"] = ["directed" if meta["directed"] else "undirected"]
        self.assertTrue(any(g == "pair" for _a, _k, _o, g, _b in cm.undefined_valued(areas)))

    def test_one_lineage_alone_is_not_an_answer(self):
        """Every side of the row undefined but one lineage's wrappers: nothing settles the value."""
        areas = {"topography": {"density": copy.deepcopy(self.areas["topography"]["density"])}}
        spec = areas["topography"]["density"]
        for o, s in spec["oracles"].items():
            s.pop("only_on", None)
            s["undefined_on"] = ["pair"]
        self.assertEqual([x for x in cm.undefined_valued(areas) if x[3] == "pair"], [])
        # igraph and python-igraph are one lineage: one of them a value does not make the other's an answer
        del spec["oracles"]["igraph"]["undefined_on"]
        got = {o for _a, _k, o, g, _b in cm.undefined_valued(areas) if g == "pair"}
        self.assertNotIn("pyigraph", got)
        self.assertIn("networkx", got)

    def test_side_class_is_the_reference_packs_class(self):
        """check_manifest.side_class against scripts/refpack.py rows, on every side of the tree."""
        import json
        sys.path.insert(0, str(ROOT / "scripts"))
        sys.path.insert(0, str(ROOT))
        import corroboration as co
        import refpack
        tree = co.Tree(ROOT / "harness")
        specs = {k: s for _f, k, s in refpack.manifest(tree)}
        metas = {}
        n = 0
        for r in refpack.rows(tree):
            g = r["fixture"]
            if g not in metas:
                m = json.loads((ROOT / "harness" / "fixtures" / g / "meta.json").read_text())
                metas[g] = set(m.get("tags", [])) | {"directed" if m["directed"] else "undirected"}
            spec = specs[r["entry"]]
            got = cm.side_class(spec, r["oracle"], spec["oracles"][r["oracle"]] or {}, g, metas[g])
            self.assertEqual(got, r["class"], (g, r["entry"], r["oracle"]))
            n += 1
        self.assertGreater(n, 80000)


class PowerTolerances(unittest.TestCase):
    """The absolute tolerance of a power-iteration side of a HITS entry is what its stopping rule
    leaves (between the largest conditioned bound and twice it), not a figure fitted to the outputs."""

    @classmethod
    def setUpClass(cls):
        cls.areas = cm.load_manifest_by_area(include_presets=True)
        cls.bounds = cm.power_bounds(cls.areas)

    def test_the_committed_tolerances_are_the_derived_ones(self):
        self.assertEqual(cm.power_tolerance_problems(self.areas), [])
        sides = {(k, o) for _a, k, o in self.bounds}
        for k in ("hits_authorities_networkx", "hits_hubs_networkx"):
            for o in ("networkx", "rustworkx", "graphblas"):
                self.assertIn((k, o), sides)
        self.assertTrue(all(g is not None and b > 0 for b, g in self.bounds.values()))

    def test_a_fitted_tolerance_is_refused(self):
        """The plants: the tolerance the entry had (5e-14, under which rustworkx's 2.59e-13 on a node
        whose authority is exactly 0 passed no check), and one made wide enough to hide anything."""
        areas = {"spectral": {"hits_authorities_networkx":
                              copy.deepcopy(self.areas["spectral"]["hits_authorities_networkx"])}}
        side = areas["spectral"]["hits_authorities_networkx"]["oracles"]["rustworkx"]
        for bad in (5e-14, 1e-9):
            side["tolerance"] = {"rel": 2e-11, "abs": bad}
            got = [p for p in cm.power_tolerance_problems(areas) if "oracle rustworkx" in p]
            self.assertEqual(len(got), 1, bad)
            self.assertIn("is not what its stopping rule leaves", got[0])

    def test_the_reference_outputs_lie_within_them(self):
        """Each power-iteration side against the dense reference (the definition) on every fixture
        where both are values: within the side's own tolerance, the rule a candidate is held to."""
        sys.path.insert(0, str(ROOT))
        from runner import references as refs
        import json
        worst = 0.0
        for (area, key, o), _b in self.bounds.items():
            spec = self.areas[area][key]
            tol = spec["oracles"][o]["tolerance"]
            for d in sorted((ROOT / "harness" / "fixtures").iterdir()):
                if not (d / "meta.json").exists():
                    continue
                m = json.loads((d / "meta.json").read_text())
                tags = set(m.get("tags", [])) | {"directed" if m["directed"] else "undirected"}
                if any(cm.side_class(spec, x, spec["oracles"][x], d.name, tags) != "value" for x in (o, "definition")):
                    continue
                a = refs.parse_golden(str(ROOT / "harness" / "golden" / o / d.name / f"{key}.csv"))
                b = refs.parse_golden(str(ROOT / "harness" / "golden" / "definition" / d.name / f"{key}.csv"))
                if a is None or b is None:
                    continue
                a, b = refs.mode_values(a, "values"), refs.mode_values(b, "values")
                self.assertEqual(len(a), len(b))
                for x, y in zip(a, b):
                    self.assertLessEqual(abs(x - y), tol["abs"] + tol["rel"] * abs(y), (key, o, d.name))
                    worst = max(worst, abs(x - y) - tol["rel"] * abs(y))
        self.assertGreater(worst, 0)


class Format(unittest.TestCase):
    def test_every_key_of_the_format_is_in_the_readme(self):
        """harness/README.md, which the manifest names as its documentation, has a line for each key and each comparison, and no other."""
        entry, source = (ROOT / "harness/README.md").read_text().split("\n## An entry\n")[1].split("\n## A source\n")
        entry, compare = entry.split("\n| `compare` | two answers")
        named = lambda text: [k for row in re.findall(r"^\| (`.*?) \|", text, re.M) for k in re.findall(r"`(\w+)`", row)]
        for text, keys in ((entry, cm.ENTRY_KEYS), (compare, cm.COMPARE_MODES), (source, cm.ORACLE_KEYS)):
            self.assertEqual(sorted(named(text)), sorted(keys))


if __name__ == "__main__":
    unittest.main()
