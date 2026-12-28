"""The reference tools against each other (randomized.reference_rows) with three libraries on one
entry: a fixture is listed in differs_on, on every side, when any two libraries' laws differ there.

Planted reference directories (three oracles a, b, c of three libraries, synthetic seed samples):
a pair that agrees on a listed fixture passes when another pair differs there; a listed fixture
where no pair differs fails as a stale declaration; a pair that differs on a fixture nobody lists
fails; with two libraries the rule is the old one (a listed fixture whose one pair agrees is stale).
"""
import json
import os
import random
import shutil
import tempfile
import unittest

from runner import randomized

EDGES = "from,to\n0,1\n1,2\n2,0\n2,3\n3,4\n4,5\n5,3\n"
MANIFEST = """\
planted_seeds:
  params: {{fn: planted, output: seed_sample, seeds: 200}}
  applies_to: undirected
  compare: distribution
  tolerance: {{rel: 0, abs: 0}}
  randomized:
    returns: quality_labels
    objective: modularity
    statistics: [quality, groups]
    seeds: 200
    alpha: 0.001
  oracles:
{sides}
"""


def sample(seed, shift=0.0):
    """The reference block of 200 seeds, then the two fresh blocks of the screen, all of one law."""
    rng = random.Random(seed)
    return [(round(rng.choice([0.30, 0.32, 0.34, 0.36]) + shift, 10), float(rng.choice([2, 3])))
            for _ in range(200 * (1 + randomized.SCREEN_BLOCKS))]


class ThreeLibraries(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="runner-refpairs-")
        self.addCleanup(shutil.rmtree, self.dir, True)

    def build(self, listed, samples, own=()):
        """A reference directory: `listed` {oracle: [fixtures in differs_on]}, `samples`
        {fixture: {oracle: sample}}, `own` the oracles with an `own_law`."""
        sides = "".join(f"    {o}:\n      call: planted\n      differs_on: {json.dumps(on)}\n      reason: planted\n"
                        + ("      own_law: F999\n" if o in own else "")
                        for o, on in sorted(listed.items()))
        os.makedirs(os.path.join(self.dir, "manifest"))
        with open(os.path.join(self.dir, "manifest", "planted.yaml"), "w") as f:
            f.write(MANIFEST.format(sides=sides))
        for fx, by in samples.items():
            d = os.path.join(self.dir, "fixtures", fx)
            os.makedirs(d)
            with open(os.path.join(d, "edges.csv"), "w") as f:
                f.write(EDGES)
            with open(os.path.join(d, "meta.json"), "w") as f:
                json.dump({"n": 6, "directed": False, "weighted": False, "tags": ["onemode"]}, f)
            for o, smp in by.items():
                g = os.path.join(self.dir, "golden", o, fx)
                os.makedirs(g)
                with open(os.path.join(g, "planted_seeds.csv"), "w") as f:
                    f.write("value\n" + "".join(f"{q!r} {k:g}\n" for q, k in smp))
        return {r.id.split("/", 2)[2]: r for r in randomized.reference_rows(self.dir)}

    def test_a_listed_fixture_where_one_pair_differs(self):
        # c's law is shifted on f1: a~c and b~c differ (declared), a~b agrees there and is no stale declaration
        rows = self.build({o: ["f1"] for o in "abc"},
                          {"f1": {"a": sample(1), "b": sample(2), "c": sample(3, 0.05)},
                           "f2": {"a": sample(4), "b": sample(5), "c": sample(6)}})
        self.assertEqual(str(rows["f1/a~c"].outcome), "documented")
        self.assertEqual(str(rows["f1/b~c"].outcome), "documented")
        self.assertEqual(rows["f1/a~b"].klass, "pass")
        self.assertIn("for another pair", rows["f1/a~b"].detail)
        for pair in ("a~b", "a~c", "b~c"):
            self.assertEqual(rows[f"f2/{pair}"].klass, "pass", pair)
            self.assertNotIn("another pair", rows[f"f2/{pair}"].detail)

    def test_a_listed_fixture_where_no_pair_differs_is_stale(self):
        rows = self.build({o: ["f1"] for o in "abc"},
                          {"f1": {"a": sample(1), "b": sample(2), "c": sample(3)}})
        for pair in ("a~b", "a~c", "b~c"):
            self.assertNotEqual(rows[f"f1/{pair}"].klass, "pass", pair)
            self.assertIn("stale declaration", rows[f"f1/{pair}"].detail)

    def test_a_law_of_its_own_vouches_for_itself_alone(self):
        smp = {"f1": {"a": sample(1), "b": sample(2), "c": sample(3, 0.05)}}
        rows = self.build({"a": [], "b": [], "c": ["f1"]}, smp, own="c")
        self.assertEqual([str(rows[f"f1/{p}"].outcome) for p in ("a~c", "b~c")], ["documented"] * 2)
        self.assertEqual(rows["f1/a~b"].klass, "pass")
        # a and b list f1 too, where only c differs: their lists are stale
        shutil.rmtree(self.dir)
        rows = self.build({o: ["f1"] for o in "abc"}, smp, own="c")
        self.assertIn("stale declaration", rows["f1/a~b"].detail)
        self.assertNotEqual(rows["f1/a~b"].klass, "pass")

    def test_a_pair_that_differs_unlisted_fails(self):
        rows = self.build({o: [] for o in "abc"},
                          {"f1": {"a": sample(1), "b": sample(2), "c": sample(3, 0.05)}})
        self.assertEqual(rows["f1/a~b"].klass, "pass")
        for pair in ("a~c", "b~c"):
            self.assertNotEqual(rows[f"f1/{pair}"].klass, "pass", pair)
            self.assertNotIn("stale", rows[f"f1/{pair}"].detail)

    def test_two_libraries_keep_the_old_rule(self):
        rows = self.build({o: ["f1"] for o in "ab"}, {"f1": {"a": sample(1), "b": sample(2)}})
        self.assertIn("stale declaration", rows["f1/a~b"].detail)


if __name__ == "__main__":
    unittest.main()
