"""What rounding decides is not judged, and nothing else is let go with it (runner/rounding.py, runner/randomized.py); a
partition that can be improved is documented only as often as an established library returns one.

    python3 -m unittest runner.tests.test_rounding"""
import math
import os
import sys
import unittest
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from runner import layers, randomized, references as refs, rounding  # noqa: E402
from runner.adapters import fault_proxy  # noqa: E402

HARNESS = os.path.join(ROOT, "harness")
MATCH, FAIL, DOC = randomized.MATCH, randomized.FAIL, randomized.DOC


def with_resolution():
    return {k: s for _a, k, s in refs.load_manifest(HARNESS)
            if s.get("compare") == "distribution" and "resolution" in s["params"]}


class TheTable(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from runner import verify
        cls.specs, cls.laws, cls.corpus = with_resolution(), rounding.laws(), verify.corpus(HARNESS)

    def test_it_holds_every_entry_network_and_statistic_of_the_lane(self):
        due = {(k, gid, stat) for k, s in self.specs.items() for gid in randomized.lane_fixtures(HARNESS, s)
               for stat in s["randomized"]["statistics"]}
        self.assertEqual(set(self.laws), due)
        for (key, gid, _stat), x in self.laws.items():
            self.assertEqual(x["edges_sha256"], rounding.digest(self.corpus[gid]["path"]), gid)
            self.assertEqual(float(x["alpha"]), self.specs[key]["randomized"]["alpha"])

    def test_every_library_of_the_entry_was_asked(self):
        for (key, _g, _s), x in self.laws.items():
            self.assertEqual(set(x["tools"].split(", ")), set(self.specs[key]["oracles"]), key)

    def sample(self, key, gid):
        s = self.specs[key]
        block = randomized.reference_sample(HARNESS, "pyigraph", gid, key, randomized.block_size(s))
        return {stat: [t[i] for t in block] for i, stat in enumerate(s["randomized"]["statistics"])}

    def test_the_judge_leaves_out_what_the_table_names_and_only_that(self):
        for key, s in self.specs.items():
            fixtures = sorted(randomized.lane_fixtures(HARNESS, s))
            rows = randomized.judge_distributions(HARNESS, key, s, {g: self.sample(key, g) for g in fixtures}, self.corpus)
            named = {(k, g, t) for (k, g, t), x in self.laws.items() if k == key and x["verdict"] != "survives"}
            law = {tuple(r.id.split("/")[1:3]) + (r.id.split(":")[1],) for r in rows if "/law:" in r.id}
            self.assertEqual(law, named)
            self.assertEqual({str(r.outcome) for r in rows if "/law:" in r.id} - {"not_judged"}, set())
            left = defaultdict(set)
            for k, g, t in named:
                left[g].add(t)
            tested = {r.id.split("/")[2] for r in rows if "/dist:" in r.id}
            self.assertEqual(tested, {g for g in fixtures if left[g] != set(s["randomized"]["statistics"])})

    def test_the_family_counts_the_tests_that_are_made(self):
        for key, s in self.specs.items():
            fixtures = sorted(randomized.lane_fixtures(HARNESS, s))
            rows = randomized.judge_distributions(HARNESS, key, s, {g: self.sample(key, g) for g in fixtures}, self.corpus)
            whole = [r for r in rows if "partial_family" in r.info]
            self.assertTrue(whole, key)
            self.assertFalse(any(r.info["partial_family"] for r in whole), key)

    def test_another_network_under_the_same_name_was_not_measured(self):
        (key, gid, stat), x = next((k, x) for k, x in self.laws.items() if x["verdict"] != "survives")
        self.assertIsNotNone(rounding.not_judged(self.laws, key, gid, stat, x["edges_sha256"])[0])
        self.assertEqual(rounding.not_judged(self.laws, key, gid, stat, "0" * 64), (None, False))
        self.assertEqual(rounding.not_judged(self.laws, key, "a new one", stat, x["edges_sha256"]), (None, False))

    def test_a_network_nobody_measured_is_judged_and_said(self):
        key, gid = "leiden_seeds_cpm", "karate"
        rows = randomized.judge_distributions(HARNESS, key, self.specs[key], {gid: self.sample(key, gid)}, self.corpus, laws={})
        self.assertIn("has not been measured", [r.detail for r in rows if r.id.endswith("dist:pyigraph")][0])
        self.assertTrue(any(x.startswith("not measured:") and gid in x for x in randomized.told_of_rounding(rows)))
        # an entry without a resolution has none to move
        s = {k: s for _a, k, s in refs.load_manifest(HARNESS)}["label_prop_seeds"]
        self.assertTrue(randomized.judged_statistics("label_prop_seeds", s, gid, self.corpus[gid]["path"], {})[2])


class AWorseSearch(unittest.TestCase):
    """Each answer the worst of 20: every partition is right, so only the law of the quality tells."""

    def rows(self, key, gid):
        s = with_resolution()[key]
        from runner import verify
        corpus = verify.corpus(HARNESS)
        block = randomized.reference_sample(HARNESS, "pyigraph", gid, key, randomized.block_size(s))
        n = len(block)
        worst = [min((block[(i + j) % n] for j in range(fault_proxy.WORST_OF)), key=lambda t: t[0]) for i in range(n)]
        sample = {stat: [t[i] for t in worst] for i, stat in enumerate(s["randomized"]["statistics"])}
        return randomized.judge_distributions(HARNESS, key, s, {gid: sample}, corpus)

    def test_it_is_seen_where_the_quality_is_judged(self):
        rows = self.rows("leiden_seeds_cpm", "karate")
        self.assertEqual({str(r.outcome) for r in rows if "/dist:pyigraph" in r.id}, {FAIL})

    def test_the_gap_is_recorded_where_no_statistic_is_judged(self):
        blind = defaultdict(set)
        for (key, gid, stat), x in rounding.laws().items():
            if x["verdict"] != "survives":
                blind[key, gid].add(stat)
        blind = [k for k, v in sorted(blind.items()) if len(v) == 2]
        self.assertIn(("leiden_seeds_cpm", "florentine"), blind)
        with open(os.path.join(HARNESS, "randomized.md"), encoding="utf-8") as f:
            page = f.read()
        for key, gid in blind:
            rows = self.rows(key, gid)
            self.assertEqual({str(r.outcome) for r in rows}, {"not_judged"}, (key, gid))
            self.assertTrue(any(x.startswith("a worse search goes unseen") and gid in x for x in randomized.told_of_rounding(rows)))
            self.assertIn(f"| {key} | {gid} | no statistic: a worse search goes unseen |", page)


class Degenerate(unittest.TestCase):
    """What the lane still holds where no law is judged: the partition itself."""

    def test_singletons_fail_everywhere_and_one_group_but_where_nothing_improves_it(self):
        from runner import objects, verify
        s = with_resolution()["leiden_seeds_cpm"]
        spec, corpus, stable = dict(s["randomized"], slack=1e-10), verify.corpus(HARNESS), set()
        for gid in randomized.lane_fixtures(HARNESS, s):
            c = corpus[gid]
            g = layers.SimpleGraph.from_objects_graph(objects.Graph.from_csv(c["path"], c["n"], c["directed"], c["weighted"]), False)
            bad = lambda lab: [name for name, ok, _d in layers.property_checks(g, lab, spec) if not ok]
            self.assertTrue(bad([float(v) for v in range(c["n"])]), gid)
            if not bad([0.0] * c["n"]):
                stable.add(gid)
        self.assertEqual(stable, {"complete6", "gnp_und_dense", "kite", "star8", "two_cliques", "twomode_weighted"})


class Improvable(unittest.TestCase):
    def test_as_often_as_a_library_is_documented_and_ten_times_as_often_is_wrong(self):
        for (key, name), x in rounding.worst_rates().items():
            n, here, ten = x["seeds"], x["failures"], 10 * x["failures"]
            self.assertEqual(randomized.rare(key, name, here, n, rounding.worst_rates())[0], DOC, (key, name))
            outcome, why = randomized.rare(key, name, ten, n, rounding.worst_rates())
            self.assertEqual(outcome, FAIL, (key, name))
            self.assertIn(x["finding"], why)

    def test_the_page_states_what_200_seeds_let_pass(self):
        with open(os.path.join(HARNESS, "randomized.md"), encoding="utf-8") as f:
            page = f.read()
        for (key, name), x in rounding.worst_rates().items():
            most = max(k for k in range(1, 201) if randomized.rare(key, name, k, 200, rounding.worst_rates())[0] == DOC)
            self.assertIn(f"| {key} | {name} | {most} (p ", page)

    def test_where_no_library_fails_one_is_too_many(self):
        self.assertEqual(randomized.rare("leiden_seeds", "connected", 1, 200, rounding.worst_rates()), (FAIL, ""))

    def test_fishers_test_against_every_table_counted(self):
        # P(at least k of the n) by summing the products of binomials over all ways to place the failures
        for k, n, a, m in ((1, 5, 1, 7), (2, 6, 1, 9), (3, 8, 0, 4)):
            t = k + a
            want = sum(math.comb(n, j) * math.comb(m, t - j) for j in range(k, t + 1) if j <= n and t - j <= m) / math.comb(n + m, t)
            self.assertAlmostEqual(rounding.more_often(k, n, a, m), want, 12)
        self.assertEqual(rounding.more_often(0, 200, 4, 3000), 1.0)

    def test_every_count_names_a_finding(self):
        import json
        with open(os.path.join(ROOT, "data", "findings.json"), encoding="utf-8") as f:
            known = {x["id"]: x["tool"] for x in json.load(f)}
        lines = rounding.read(rounding.RATES, rounding.RATE_COLUMNS)
        self.assertTrue(lines)
        for x in lines:
            self.assertEqual(known.get(x["finding"]), x["tool"])


if __name__ == "__main__":
    unittest.main()
