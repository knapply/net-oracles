"""Rows whose value depends on a choice the literature leaves open are declared not uniquely defined.

Girvan and Newman (2002), Clauset, Newman and Moore (2004), Matula and Beck (1983): each procedure takes the
best edge, pair or node at a step and does not say which of several. The definition takes the
first; here it is run again with other choices on the small fixtures, and a fixture where the answer
changes must be in the entry's `differs_on`. A fixture with no change found is not a proof.

    python3 -m unittest discover -s scripts/tests -p 'test_tie_choices.py'
"""
import random
import sys
import unittest
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for p in ("harness", "harness/oracles"):
    sys.path.insert(0, str(ROOT / p))
import common  # noqa: E402
import groups_definition_oracle as groups  # noqa: E402
import matching_definition_oracle as matching  # noqa: E402

SMALL = ("complete6", "florentine", "kite", "path10", "star8", "two_triangles_isolate", "twomode_random",
         "twomode_weighted")
TRIES = 12


def classes(labels):
    names = {}
    return [names.setdefault(x, len(names)) for x in labels]


def picks():
    yield lambda ties: ties[-1]
    for seed in range(TRIES):
        yield random.Random(seed).choice


def ranks(n):
    for seed in range(TRIES):
        order = list(range(n))
        random.Random(seed).shuffle(order)
        yield order.__getitem__


def differ(entry, a, b):
    if entry.endswith("membership"):
        return classes(a) != classes(b)
    return any(abs(x - y) > 1e-12 for x, y in zip(a, b))


class Ties(unittest.TestCase):
    def setUp(self):
        self.manifest = common.load_manifest()

    def answers(self, entry, fx):
        p = self.manifest[entry]["params"]
        if p["fn"] == "girvan_newman":
            yield from (groups.girvan_newman(fx, p.get("output"), k) for k in (groups.first, *picks()))
        elif p["fn"] == "fast_greedy":
            gamma = Fraction(p["resolution"])
            yield from (groups.fast_greedy(fx, p["weighted"], gamma, p.get("output"), k)
                        for k in (groups.first, *picks()))
        else:
            yield from (matching.colour(fx, matching.order_for(fx, p["strategy"], t))
                        for t in (lambda v: v, *ranks(fx.n)))

    def test_every_dependence_found_is_declared(self):
        found = {}
        for entry in ("girvan_newman", "girvan_newman_membership", "fast_greedy", "fast_greedy_membership",
                      "fast_greedy_resolution", "color_smallest_last", "color_independent_set"):
            declared = self.manifest[entry]["oracles"]["definition"].get("differs_on", [])
            for name in SMALL:
                fx = common.load_fixture(name)
                answers = self.answers(entry, fx)
                base = next(answers)
                if any(differ(entry, base, a) for a in answers):
                    found.setdefault(entry, []).append(name)
                    self.assertIn(name, declared, f"{entry} on {name} depends on a tie the literature leaves open")
        self.assertIn("path10", found["girvan_newman"])
        self.assertIn("path10", found["color_smallest_last"])


if __name__ == "__main__":
    unittest.main()
