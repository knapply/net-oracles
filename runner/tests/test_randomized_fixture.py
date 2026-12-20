"""The randomized lane's selftest carries harness/fixtures/davis_twomode inside the runner (a released
runner holds no harness/): the copy must stay equal to the fixture, edge for edge."""
import json
import os
import unittest

from runner import config, randomized

FIXTURE = os.path.join(config.REPO, "harness", "fixtures", randomized.SELFTEST_FIXTURE)


class SelftestFixtureCopy(unittest.TestCase):
    @unittest.skipUnless(os.path.isdir(FIXTURE), "harness fixtures not present (released runner)")
    def test_copy_matches_fixture(self):
        with open(os.path.join(FIXTURE, "edges.csv")) as f:
            rows = [tuple(int(x) for x in line.split(",")) for line in f.read().split("\n")[1:] if line]
        self.assertEqual(tuple(rows), randomized.SELFTEST_EDGES)
        with open(os.path.join(FIXTURE, "meta.json")) as f:
            meta = json.load(f)
        self.assertEqual(tuple(meta["type"]), randomized.SELFTEST_TYPE)
        self.assertEqual(meta["n"], len(randomized.SELFTEST_TYPE))
        self.assertFalse(meta["directed"] or meta["weighted"])


if __name__ == "__main__":
    unittest.main()
