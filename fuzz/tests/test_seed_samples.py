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


if __name__ == "__main__":
    unittest.main()
