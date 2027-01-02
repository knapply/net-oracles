"""Seed samples in the fuzz comparison (fuzz/compare.py, mode distribution).

An entry with `compare: distribution` (a seed sample, harness/randomized.md) holds one line per
seed, `quality groups`. Two correct tools draw different seeds, so the triage and the replay of a
candidate judge two samples by the law of each column, never value by value. Before this, the
comparison refused the mode ("unknown comparison mode 'distribution'") and the fuzz pack failed
whenever a fuzz graph held a seed-sample entry (fuzz runs 50517933356 on main, 50533767941).

Plants: two samples of one law agree; a sample whose first column is shifted by one standard deviation of its
spread, or whose group counts differ, is told apart; the order of the seeds does not matter.
"""
import random
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "fuzz"))
import compare  # noqa: E402
import triage  # noqa: E402


def sample(seed, shift=0.0, groups=(3, 4, 5)):
    rng = random.Random(seed)
    return [(round(rng.gauss(0.40, 0.02) + shift, 12), float(rng.choice(groups))) for _ in range(200)]


SPEC = {"compare": "distribution", "randomized": {"statistics": ["quality", "groups"]},
        "oracles": {"a": {}, "b": {}}}


class SeedSamples(unittest.TestCase):
    def test_two_samples_of_one_law_agree(self):
        ok, detail = compare.compare(sample(1), sample(2), "distribution", 0, 0)
        self.assertTrue(ok, detail)

    def test_one_partition_added_up_by_two_programs_is_one_law(self):
        """The modularity 631 / 51200 of the path 0 - 1 - 2 - 3 with weights 1, 1, 158 in two groups, as NetworkX and
        python-igraph add it up: one ten-place value each way of the border (runner/tests/test_layers.py)."""
        one, other = 0.012324218750000058, 0.012324218749999782
        a, b = [(one, 2.0)] * 20, [(other, 2.0)] * 20
        ok, detail = compare.compare(a, b, "distribution", 0, 0)
        self.assertTrue(ok, detail)
        self.assertFalse(compare.compare(a, [(other + 2e-10, 2.0)] * 20, "distribution", 0, 0)[0])    # another quality

    def test_the_order_of_the_seeds_does_not_matter(self):
        a = sample(3)
        self.assertTrue(compare.compare(a, list(reversed(a)), "distribution", 0, 0)[0])
        self.assertEqual(compare.canonical(a, "distribution"),
                         compare.canonical(list(reversed(a)), "distribution"))

    def test_a_shifted_law_differs(self):
        ok, detail = compare.compare(sample(1), sample(2, shift=0.02), "distribution", 0, 0)
        self.assertFalse(ok)
        self.assertIn("column 0", detail)

    def test_other_group_counts_differ(self):
        ok, detail = compare.compare(sample(1), sample(2, groups=(5, 6, 7)), "distribution", 0, 0)
        self.assertFalse(ok)
        self.assertIn("column 1", detail)

    def test_a_tolerance_does_not_turn_it_into_a_value_comparison(self):
        # equal values are no requirement, and a wide tolerance admits no other law
        self.assertTrue(compare.compare(sample(1), sample(2), "distribution", 0, 0)[0])
        self.assertFalse(compare.compare(sample(1), sample(2, shift=0.02), "distribution", 1.0, 1.0)[0])

    def test_the_triage_judges_a_seed_sample_pair_by_law(self):
        oc, _ = triage.pair_outcome(SPEC, {}, {}, sample(1), sample(2), "g", set(), "a", "b")
        self.assertEqual(oc, "agree")
        oc, detail = triage.pair_outcome(SPEC, {}, {}, sample(1), sample(2, shift=0.02), "g", set(), "a", "b")
        self.assertEqual(oc, "differs")
        self.assertIn("distribution", detail)

    def test_an_empty_side_against_a_sample_differs(self):
        self.assertFalse(compare.compare([], sample(1), "distribution", 0, 0)[0])
        self.assertTrue(compare.compare([], [], "distribution", 0, 0)[0])


def lpa_retention(seed_from, count, retain=True):
    """Modularity and group count of the definition oracle's retention rule (`retain` False: the
    dominance rule, another process, planted below) on s044_power_law of
    deep fuzz seed 20261227404 (9 nodes, a star at node 3 with two paths), seeds seed_from on."""
    sys.path[:0] = [str(ROOT / "harness"), str(ROOT / "harness" / "oracles")]
    from fractions import Fraction
    import communities_definition_oracle as cd
    edges = [(6, 3), (1, 6), (0, 3), (5, 3), (7, 1), (2, 0), (4, 3), (8, 3)]
    adj = [{} for _ in range(9)]
    for a, b in edges:
        adj[a][b] = adj[b][a] = Fraction(1)
    out = []
    for s in range(seed_from, seed_from + count):
        lab = cd.sweeps(adj, random.Random(s), retain)
        out.append((round(float(cd.modularity(adj, lab)), 12), float(len(set(lab)))))
    return out


class RunFamily(unittest.TestCase):
    """The laws of a fuzz run are one family (fuzz.md, Seed samples): each seed-sample pair is tested at
    LAW_ALPHA over the run's number of such pairs. Deep fuzz of seed 20261227404 flagged
    label_prop_retention_seeds on s044_power_law, definition against NetworkX: KS D 0.215, p 1.5e-4
    on the modularity of seeds 0..199, below LAW_ALPHA = 0.001, though over 20000 seeds each the
    two laws agree (D 0.0057, p 0.89): the run's thousands of laws make such a sample a matter of
    time."""

    def test_the_definitions_first_200_seeds_and_the_next_200_differ_by_chance(self):
        a, b = lpa_retention(0, 200), lpa_retention(200, 200)
        self.assertTrue(compare.compare(a, b, "distribution", 0, 0, law_alpha=compare.LAW_ALPHA / 1000)[0])

    def test_a_gross_difference_still_fails_at_the_run_level(self):
        for law_alpha in (compare.LAW_ALPHA / 1000, compare.LAW_ALPHA / 10000):
            self.assertFalse(compare.compare(sample(1), sample(2, shift=0.02), "distribution", 0, 0,
                                             law_alpha=law_alpha)[0])
            self.assertFalse(compare.compare(sample(1), sample(2, groups=(5, 6, 7)), "distribution", 0, 0,
                                             law_alpha=law_alpha)[0])

    def test_the_run_counts_its_seed_sample_pairs(self):
        import json
        import tempfile
        spec = dict(SPEC, applies_to="any")
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            for g in ("g1", "g2"):
                (root / "graphs" / g).mkdir(parents=True)
                (root / "graphs" / g / "meta.json").write_text(json.dumps(
                    {"n": 3, "directed": False, "weighted": False, "tags": []}))
                for o in ("a", "b"):
                    (root / "values" / o / g).mkdir(parents=True)
                    (root / "values" / o / g / "e.csv").write_text(
                        "value\n" + "".join(f"{q} {k}\n" for q, k in sample(1)[:3]))
            n = triage.law_pairs(["g1", "g2"], root / "graphs", root / "values", {"e": spec})
            self.assertEqual(n, 2)

    def run_size(self):
        """The most seed-sample pairs a run can compare: every pair of sides of every such entry of the
        manifest, on every graph of a dispatch five times the usual size and on every case."""
        import run
        pairs = 0
        for spec in triage.load_manifest(ROOT / "harness" / "manifest").values():
            if spec.get("compare") == "distribution":
                k = len(spec["oracles"])
                pairs += k * (k - 1) // 2
        d = run.DEFAULTS
        return pairs * (len(run.plan(1, 5 * d["small"], 5 * d["medium"], d["large"])) + len(run.case_names()))

    def triaged(self, planted, size):
        """The outcome of the definition against `planted` in a triage whose run compares `size` laws."""
        import json
        import tempfile
        from unittest import mock
        spec = dict(SPEC, applies_to="any")
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "graphs" / "g").mkdir(parents=True)
            (root / "graphs" / "g" / "edges.csv").write_text("source,target\n0,1\n")
            (root / "graphs" / "g" / "meta.json").write_text(json.dumps(
                {"n": 9, "directed": False, "weighted": False, "tags": []}))
            for o, v in (("a", lpa_retention(0, 200)), ("b", planted)):
                (root / "values" / o / "g").mkdir(parents=True)
                (root / "values" / o / "g" / "e.csv").write_text("value\n" + "".join(f"{q} {k}\n" for q, k in v))
            with mock.patch.object(triage, "law_pairs", lambda *_a: size):
                pairs = triage.triage(root, {"e": spec}, {})["pairs"]
        (row,) = [(outcome, n) for outcome, n in pairs.items() if n]
        return row

    def test_a_planted_wrong_law_is_caught_at_the_size_of_a_real_run(self):
        """The plant: label propagation by the dominance rule given for the retention rule, on the
        graph of the false alarm, at the level of the largest run (some 6000 pairs, 1.7e-7). The same
        process on other seeds passes there. What the level costs: with 200 seeds a side a KS distance
        of about 0.30 is needed at it, 0.21 at 0.001 (Kolmogorov's limit, Holm over four tests)."""
        size = self.run_size()
        self.assertGreater(size, 3000)
        self.assertEqual(self.triaged(lpa_retention(0, 200, retain=False), size), ("differs", 1))
        self.assertEqual(self.triaged(lpa_retention(200, 200), size), ("agree", 1))

    def test_the_law_of_a_saved_case_is_tested_by_itself(self):
        """A case names its graph and entry before the run: its difference of law (here p 3.3e-5, the two samples of
        leiden_seeds--any--14113a30 in numbers) shows whatever else the run draws, unless the case is settled."""
        import json
        import tempfile
        from unittest import mock
        spec = dict(SPEC, applies_to="any")
        a, b = [(0.07, 3)] * 69 + [(0.05, 3)] * 131, [(0.07, 3)] * 32 + [(0.05, 3)] * 168
        for size, graph, case, want in ((6000, "case-c", {}, "differs"), (6000, "s001", {}, "agree"), (1, "s001", {}, "differs"),
                                        (6000, "case-c", {"settled": "why"}, "agree"), (6000, "case-c", {"entry": "f"}, "agree")):
            with tempfile.TemporaryDirectory() as d:
                root = Path(d)
                (root / "graphs" / graph).mkdir(parents=True)
                (root / "graphs" / graph / "edges.csv").write_text("source,target\n0,1\n")
                (root / "graphs" / graph / "meta.json").write_text(json.dumps(
                    {"n": 9, "directed": False, "weighted": False, "tags": []}))
                for o, v in (("a", a), ("b", b)):
                    (root / "values" / o / graph).mkdir(parents=True)
                    (root / "values" / o / graph / "e.csv").write_text("value\n" + "".join(f"{q} {k}\n" for q, k in v))
                (root / "cases" / "c").mkdir(parents=True)
                (root / "cases" / "c" / "case.json").write_text(json.dumps(
                    {"entry": "e", "tool": "*", "class": "convention", **case}))
                with mock.patch.object(triage, "law_pairs", lambda *_a: size), mock.patch.object(triage, "CASES", root / "cases"):
                    pairs = triage.triage(root, {"e": spec}, {})["pairs"]
            self.assertEqual({o for o, k in pairs.items() if k}, {want}, (size, graph, case))


if __name__ == "__main__":
    unittest.main()
