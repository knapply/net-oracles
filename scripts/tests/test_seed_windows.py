"""The windows on a mean quality are retired exactly where the laws of the seeds judge the same two
sides (harness/randomized.md, "The windows on a mean quality"), and a fault there is still seen."""

import copy
import math
import sys
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
for p in (ROOT, ROOT / "scripts", ROOT / "harness"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
import agreement as agr  # noqa: E402
import check_manifest  # noqa: E402
import common  # noqa: E402
import refpack  # noqa: E402
from corroboration import Tree  # noqa: E402
from runner import randomized  # noqa: E402

REFS = str(ROOT / "harness")
MANIFEST = common.load_manifest()
SIDES = [(e, o, v["seed_sample"]) for e, s in MANIFEST.items() for o, v in (s.get("oracles") or {}).items()
         if (v or {}).get("seed_sample")]
ROWS = [dict(r, rel=float(r["rel"]), abs=float(r["abs"])) for r in refpack.rows(Tree(ROOT / "harness"))
        if r["entry"] == "louvain_quality" and r["fixture"] == "karate"]
LIBRARY = agr.tools_info()[0]


def tags(fixture):
    fx = common.load_fixture(fixture)
    return set(fx.tags) | {"directed" if fx.directed else "undirected"}


def retired(entry, a, b):
    return {f for f in common.fixture_names()
            if randomized.seed_pair(REFS, MANIFEST, MANIFEST[entry], a, b, f, tags(f))}


class Retired(unittest.TestCase):
    def test_where(self):
        lane = {f for f in common.fixture_names()
                if randomized.reference_sample(REFS, "networkx", f, "louvain_seeds") is not None}
        self.assertEqual(len(lane), 18)
        self.assertEqual(retired("louvain_quality", "networkx", "igraph"),
                         lane - {"florentine", "twomode_random", "twomode_weighted"})
        self.assertEqual(retired("leiden_quality", "igraph", "leidenalg"),
                         lane - {
            "davis_twomode", "florentine", "real_small_activsg200", "real_weights_und", "southern_women",
            "twomode_random", "twomode_weighted", "uniform_weights", "weighted_und"})
        self.assertEqual(len(retired("louvain_quality_weighted", "networkx", "igraph")), 6)
        self.assertNotIn("multi_loops_und", lane)

    def test_the_only_comparisons_stay(self):
        for entry, a, b in (("louvain_quality", "gephi", "networkx"), ("louvain_quality", "gephi", "igraph"),
                            ("louvain_quality_weighted", "gephi", "igraph")):
            self.assertEqual(retired(entry, a, b), set(), (entry, a, b))
        for entry, a, b in (("leiden_quality", "igraph", "networkx"), ("leiden_cpm_quality", "igraph", "networkx")):
            self.assertNotIn("multi_loops_und", retired(entry, a, b))

    def test_a_law_of_its_own(self):
        """A declared difference keeps the window unless the side names the cause (`own_law`); then the
        laws judge the pair, and a difference is documented. Shown on louvain_seeds' florentine."""
        man = copy.deepcopy(MANIFEST)
        pair = lambda: randomized.seed_pair(REFS, man, man["louvain_quality"], "igraph", "networkx",  # noqa: E731
                                            "florentine", tags("florentine"))
        self.assertIsNone(pair())
        man["louvain_seeds"]["oracles"]["networkx"]["own_law"] = "F251"
        spec, a, b, own = pair()
        self.assertEqual(own, ["networkx"])
        self.assertEqual(agr.compare_distribution(spec, a, b)[0], "differs")

    def test_the_reference_block_alone_is_compared(self):
        """The lines of the fresh blocks (randomized.SCREEN_BLOCKS) serve the screen, not the judge."""
        spec, *samples, _own = randomized.seed_pair(REFS, MANIFEST, MANIFEST["louvain_quality"], "igraph", "networkx",
                                                    "karate", tags("karate"))
        for flat in samples:
            seeds, i = 0, 2
            while i < len(flat):
                seeds, i = seeds + 1, i + 1 + int(flat[i])
            self.assertEqual((seeds, i), (randomized.block_size(spec), len(flat)))

    def test_networkx_leiden(self):
        """NetworkX's Leiden is judged by its law on every lane network, never by a window."""
        for entry, key in (("leiden_quality", "leiden_seeds"), ("leiden_cpm_quality", "leiden_seeds_cpm")):
            lane = {f for f in common.fixture_names()
                    if randomized.reference_sample(REFS, "pyigraph", f, key) is not None}
            if randomized.reference_sample(REFS, "networkx", "karate", key) is None:
                self.skipTest("NetworkX's samples come with the next update of the reference outputs")
            listed = set(MANIFEST[key]["oracles"]["networkx"]["differs_on"])
            self.assertEqual(len(listed), 14)
            self.assertEqual(retired(entry, "igraph", "networkx"), lane)

    def test_each_mean_is_one_of_its_sample(self):
        """The mean of a side with a `seed_sample` is drawn from that sample's law: within 3.9 standard
        errors of its mean (20 seeds against 200), and the mean of its seeds 1 to 20 where the tool
        is the same binding."""
        self.assertEqual(len(SIDES), 10)
        for entry, oracle, link in SIDES:
            key, tool = link.split("/")
            for f in common.fixture_names():
                sample = randomized.reference_sample(REFS, tool, f, key)
                if sample is None:
                    continue
                q = [x[0] for x in sample]
                got = common.read_values(oracle, f, entry)
                if got is None:  # not written yet: golden_audit.py missing fails on it
                    continue
                got = float(got[0])
                mean = sum(q) / len(q)
                var = sum((x - mean) ** 2 for x in q) / (len(q) - 1)
                self.assertLessEqual(abs(got - mean), 3.9 * math.sqrt(var * (1 / 20 + 1 / len(q))) + 1e-9,
                                     (entry, oracle, f))
                if tool == oracle:
                    self.assertAlmostEqual(got, sum(q[1:21]) / 20, delta=1e-9, msg=(entry, oracle, f))


class Judged(unittest.TestCase):
    def pair(self, plant=None):
        pairs, _ = agr.judge_pairs(REFS, [dict(r) for r in ROWS], {}, LIBRARY, plant=plant)
        return {(p["a"], p["b"]): p["outcome"] for p in pairs}

    def test_the_law_judges_the_pair(self):
        got = self.pair()
        self.assertEqual(got["igraph", "networkx"], "agree")
        # a wrong sample is seen: every seed's quality lower by 0.007, under the window of 0.02
        lower = self.pair(lambda p, a, b: (a, shifted(b)) if (p["a"], p["b"]) == ("igraph", "networkx") else (a, b))
        self.assertNotEqual(lower["igraph", "networkx"], "agree")
        self.assertEqual({k: v for k, v in lower.items() if k != ("igraph", "networkx")},
                         {k: v for k, v in got.items() if k != ("igraph", "networkx")})

    def test_a_candidate(self):
        """runner verify leaves a side's row out only where the candidate's own seeds are judged."""
        from runner import verify
        def rows_of(mapped):
            cand = types.SimpleNamespace(verify_entries={"louvain_quality": {"fn": "x"}}, randomized_entries=mapped,
                                         overlay=None, expect_path=lambda n: "/nonexistent/" + n)
            real, verify.tools_spec = verify.tools_spec, lambda *a, **k: {}
            try:
                b = verify.build(cand, REFS, "pin", {}, {"id": "x"}, fixtures=["karate", "florentine", "multi_loops_und"])
            finally:
                verify.tools_spec = real
            return {r["id"] for r in b.spec["rows"]}, set(b.by_seeds)
        every, none = rows_of({})
        self.assertEqual(none, set())
        self.assertEqual(len(every), 9)
        left, out = rows_of({"louvain_seeds": {"fn": "x"}})
        self.assertEqual(out, {"karate/louvain_quality/networkx", "karate/louvain_quality/igraph"})
        self.assertEqual(left, every - out)


class Declaration(unittest.TestCase):
    def test_a_wrong_link_is_refused(self):
        spec = MANIFEST["louvain_quality"]
        with self.subTest("own_law"):
            for side, good in (({"own_law": "F251", "differs_on": ["karate"]}, True), ({"own_law": "F251"}, False),
                               ({"own_law": "yes", "differs_on": ["karate"]}, False)):
                self.assertEqual(check_manifest.own_law_problem(MANIFEST["leiden_seeds"], side) == "", good)
            self.assertTrue(check_manifest.own_law_problem(spec, {"own_law": "F251", "differs_on": ["karate"]}))
        bad = lambda s, link: check_manifest.seed_sample_problems(MANIFEST, s, link)  # noqa: E731
        self.assertEqual(bad(spec, "louvain_seeds/networkx"), [])
        for link in ("louvain_seeds/gephi", "louvain_modularity/networkx", "louvain_seeds_weighted/networkx",
                     "louvain_seeds_resolution/networkx", "leiden_seeds_cpm/pyigraph", "nonsense"):
            self.assertTrue(bad(spec, link), link)
        self.assertTrue(bad(MANIFEST["louvain_modularity"], "louvain_seeds/networkx"))      # no mean over seeds


def shifted(flat):
    """A flat seed sample (quality, groups per seed) with every quality lower by 0.007."""
    out, i = list(flat), 2
    while i < len(out):
        out[i + 1] -= 0.007
        i += 1 + int(out[i])
    return out


if __name__ == "__main__":
    unittest.main()
