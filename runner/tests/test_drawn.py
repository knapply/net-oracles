"""A mean over drawn networks held to the room of its own draws (runner/drawn.py): every compared row has its lines, every
committed value is a draw of the law the lines were measured on, right answers pass (counted on pairs drawn from that
law), and the wrong methods named below still fail."""
import csv
import math
import os
import sys
import unittest
from pathlib import Path

from runner import drawn, estimates, references as refs, verify
from runner.schema import Outcome

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path[:0] = [str(ROOT / "harness")]
import common  # noqa: E402
from common import GOLDEN, load_fixture, load_manifest  # noqa: E402

MANIFEST = load_manifest()
TABLE = drawn.load()
ENTRIES = sorted({e for e, _n in TABLE})
WRONG = Path(__file__).resolve().parent / "data" / "drawn_wrong.tsv"
# the most a right row may fail, and all rows of a candidate together (measured on `pairs` pairs a value)
ROW, ALL = 1e-4, 1e-2


def value(entry, oracle, network):
    path = GOLDEN / oracle / network / f"{entry}.csv"
    return refs.mode_values(refs.parse_golden(str(path)), "values") if path.exists() else None


def rows():
    """(entry, oracle, network, reference) of every row of the small networks that holds a candidate."""
    for entry in ENTRIES:
        spec = MANIFEST[entry]
        for oracle in spec["oracles"]:
            for name in common.fixture_names():
                fx = load_fixture(name)
                if (not common.applies(spec, fx) or common.declared_undefined(spec, oracle, fx)
                        or common.size_skip(spec, oracle, fx)):
                    continue
                ref = value(entry, oracle, name)
                if ref is not None:
                    yield entry, oracle, name, ref


def lined():
    return [r for r in rows() if (r[0], r[2]) in TABLE]


def held(entry, network, ours, ref):
    meta = {"special": None, "mode": "values", "drawn": TABLE.get((entry, network))}
    tol = {k: float(v) for k, v in MANIFEST[entry]["tolerance"].items()}
    return verify.row_raw(meta, ours, ref, tol)


def wrong():
    """{(entry, method): {network: values}} of runner/tests/data/drawn_wrong.tsv."""
    out = {}
    with open(WRONG, encoding="utf-8") as f:
        for c in csv.reader((line for line in f if not line.startswith("#")), delimiter="\t"):
            out.setdefault((c[0], c[1]), {})[c[2]] = [float(x) for x in c[3].split()]
    return out


class Drawn(unittest.TestCase):
    def test_the_entries_are_means_over_draws_and_declared_so(self):
        cat = estimates.load()
        for e in ENTRIES:
            self.assertEqual(cat[e]["kind"], "search", e)          # no row of them holds a value
            tol = MANIFEST[e]["tolerance"]
            self.assertLessEqual(float(tol["rel"]), 1e-9, e)       # nothing is given away beside the lines
            self.assertLessEqual(float(tol["abs"]), 1e-12, e)

    def test_every_compared_row_has_its_lines(self):
        seen = set()
        for entry, oracle, network, ref in rows():
            with self.subTest(entry=entry, oracle=oracle, network=network):
                recs = TABLE.get((entry, network))
                if recs is None and all(r != r for r in ref):
                    continue                # no number on any draw: nothing to leave room for
                self.assertIsNotNone(recs, "no lines: the row would be held as an exact value")
                self.assertEqual(len(recs), len(ref))
                seen.add((entry, network))
        self.assertEqual(seen, set(TABLE), "lines of a network on which no side holds a value")

    def test_every_committed_value_is_a_draw_of_the_law_measured(self):
        """Each tool's value beside the mean of the lines: within Z standard errors of a mean of `per` draws (and of
        the lines' own mean). This is what says that NetworkX's networks and python-igraph's follow one law."""
        far = 0.0
        for entry, oracle, network, ref in lined():
            for i, (r, rec) in enumerate(zip(ref, TABLE[entry, network])):
                with self.subTest(entry=entry, oracle=oracle, network=network, index=i):
                    if r != r or (rec["scale"] == "reciprocal" and r == 0):
                        self.assertEqual(rec["sd"], 0.0)
                        continue
                    x = drawn.on_scale(rec, r)
                    se = rec["sd"] * math.sqrt(1 / rec["per"] + 1 / rec["draws"])
                    self.assertLessEqual(abs(x - rec["mean"]), drawn.Z * se + drawn.SURE * abs(x))
                    if se:
                        far = max(far, abs(x - rec["mean"]) / se)
        self.assertLess(far, 4.0)        # the farthest of the committed values, in standard errors

    def test_the_tools_pass_each_other(self):
        for entry, oracle, network, ref in rows():
            for other in MANIFEST[entry]["oracles"]:
                theirs = value(entry, other, network)
                fx = load_fixture(network)
                if other == oracle or theirs is None or common.declared_undefined(MANIFEST[entry], other, fx):
                    continue
                with self.subTest(entry=entry, oracle=oracle, other=other, network=network):
                    self.assertEqual(held(entry, network, theirs, ref), (Outcome.match, ""))

    def test_right_answers_pass(self):
        """Pairs of answers drawn from the measured draws (harness/tools/draw_spread.py): a row fails with the sum of
        its values' rates at most, and a candidate that answers every row of every side with all of them."""
        whole = 0.0
        for entry, oracle, network, _ref in lined():
            recs = TABLE[entry, network]
            self.assertTrue(all(r["pairs"] >= 200000 for r in recs))
            row = sum(r["beyond"] / r["pairs"] for r in recs)
            with self.subTest(entry=entry, network=network):
                self.assertLessEqual(row, ROW)
            whole += row
        self.assertLessEqual(whole, ALL)

    def test_a_value_without_draws_is_held_as_exact(self):
        for entry, oracle, network, ref in lined():
            recs = TABLE[entry, network]
            for i, rec in enumerate(recs):
                if rec["sd"] == 0 and ref[i] == ref[i] and ref[i] != 0:
                    off = list(ref)
                    off[i] = ref[i] * (1 + 1e-6)
                    self.assertEqual(held(entry, network, off, ref)[0], Outcome.mismatch_value, (entry, network, i))
                    near = list(ref)
                    near[i] = ref[i] * (1 + 1e-12)
                    self.assertEqual(held(entry, network, near, ref)[0], Outcome.match, (entry, network, i))

    def test_no_draw_makes_a_value_of_none(self):
        for entry, oracle, network, ref in lined():
            for i, r in enumerate(ref):
                if r != r or r == 0:
                    off = list(ref)
                    off[i] = 0.5
                    self.assertEqual(held(entry, network, off, ref)[0], Outcome.mismatch_value, (entry, network, i))

    def test_another_length_is_another_shape(self):
        for entry, oracle, network, ref in lined():
            if len(ref) > 1:
                self.assertEqual(held(entry, network, ref[:-1], ref)[0], Outcome.mismatch_shape, (entry, network))

    def test_wrong_methods_fail(self):
        """Each method of runner/tests/data/drawn_wrong.tsv (its head says what each is) fails on the networks it names in
        `FAILS_ON` against every side, and passes against some side on the others it names: both are held, so a rule
        that catches less, or more, changes this list."""
        methods = wrong()
        self.assertGreaterEqual(len({m for e, m in methods if e == "rich_club_normalized"}), 3)
        self.assertGreaterEqual(len({m for e, m in methods if e == "small_world_sigma"}), 3)
        refs_of = {}
        for entry, oracle, network, ref in rows():
            refs_of.setdefault((entry, network), []).append(ref)
        for (entry, method), answers in sorted(methods.items()):
            failed = sorted(n for n, x in answers.items() if (entry, n) in refs_of
                            and all(held(entry, n, x, ref)[0] != Outcome.match for ref in refs_of[entry, n]))
            passed = sorted(n for n, x in answers.items() if (entry, n) in refs_of
                            and any(held(entry, n, x, ref)[0] == Outcome.match for ref in refs_of[entry, n]))
            with self.subTest(entry=entry, method=method):
                self.assertEqual((failed, passed), FAILS_ON[entry, method])

    def test_the_lines_cannot_be_misread(self):
        import tempfile
        good = "e\tn\t0\tvalue\t10\t4000\t1.0\t0.1\t0.9\tnormal\tpyigraph\t200000\t0\n"
        for bad, word in ((good.replace("\tvalue\t", "\tlog\t"), "scale"), (good.replace("\t4000\t", "\t100\t"), "draws"),
                          (good + good, "twice"), (good.replace("\t0\tvalue", "\t1\tvalue"), "indices"),
                          (good.replace("\t0.1\t", "\tnan\t"), "finite"), ("e\tn\t0\n", "fields"),
                          (good.replace("\tnormal\t", "\tflat\t"), "rule"), (good.replace("\t0.9\t", "\t0.1\t"), "range")):
            with tempfile.TemporaryDirectory() as d:            # a file that is still open cannot be read by name on Windows
                path = os.path.join(d, "bad.tsv")
                with open(path, "w", encoding="utf-8") as f:
                    f.write(bad)
                with self.assertRaisesRegex(ValueError, word):
                    drawn.load(path)


# (failed on, passed on) of each wrong method, on the networks its answers are given for
ALL_RICH = ["complete6", "florentine", "karate", "kite", "path10", "real_small_activsg200", "real_small_senate_month",
            "two_cliques", "two_triangles_isolate", "twomode_split"]
SAME = ["complete6", "two_triangles_isolate"]       # phi(k) is the same number on every network with these degrees
# (entry, method): the networks where it fails against every side, and those where it passes against one. What passes
# is said here and not hidden: a mean of ratios and one trial a tie lie within the draws of a right answer on most networks.
# Sigma of florentine has a room of 0.29 around 1.25, in which 1 lies: the answer 1 itself is refused as that of no draw.
FAILS_ON = {
    ("rich_club_normalized", "plain"): ([n for n in ALL_RICH if n != "complete6"], ["complete6"]),
    ("rich_club_normalized", "unrewired"): ([n for n in ALL_RICH if n not in SAME], SAME),
    ("rich_club_normalized", "density"): ([n for n in ALL_RICH if n not in SAME], SAME),
    ("rich_club_normalized", "one_trial"): (["kite", "two_cliques"], [n for n in ALL_RICH if n not in ("kite", "two_cliques")]),
    ("rich_club_normalized", "mean_of_ratios"): ([], ALL_RICH),
    ("small_world_sigma", "unrewired"): (["cut_node_multi", "florentine", "karate", "kite", "real_small_activsg200",
                                          "real_small_senate_month", "two_cliques"], ["complete6", "path10"]),
    ("small_world_sigma", "local_clustering"): (["cut_node_multi", "karate", "two_cliques"],
                                                 ["complete6", "florentine", "kite", "path10", "real_small_senate_month"]),
    ("small_world_sigma", "one_trial"): (["two_cliques"], ["complete6", "cut_node_multi", "florentine", "karate", "kite",
                                                           "path10", "real_small_senate_month"]),
    ("small_world_sigma", "any_rewiring"): (["path10"], ["complete6", "cut_node_multi", "florentine", "karate", "kite",
                                                         "real_small_senate_month", "two_cliques"]),
}


if __name__ == "__main__":
    unittest.main()
