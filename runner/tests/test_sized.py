"""runner/sized.py against the harness's generating copy (harness/sizes/sized.py): the same
admission decisions on the repository's limits and manifest, the same summaries, and the same
verdicts of the summary comparison; and the flat-vector round trip the judge relies on."""
import gzip
import hashlib
import importlib.util
import json
import math
import os
import random
import shutil
import tempfile
import unittest
import unittest.mock

from runner import cells, config, judge as judgemod, references, sized, verify

HARNESS = os.path.join(config.REPO, "harness")
GENERATING = os.path.join(HARNESS, "sizes", "sized.py")


def _harness_sized():
    spec = importlib.util.spec_from_file_location("harness_sizes_sized", GENERATING)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@unittest.skipUnless(os.path.exists(GENERATING), "no harness/sizes/sized.py (an extracted runner asset)")
class SameAsHarness(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.h = _harness_sized()
        cls.limits = sized.load_limits(HARNESS)

    def test_admission(self):
        manifest = references.load_manifest(HARNESS)
        sizes = [(1000, 60000), (2000, 9000), (5000, 15000), (12000, 50000), (60000, 300000),
                 (100000, 400000), (200000, 1000000), (400000, 2000000)]
        n_checked = 0
        for _a, _key, spec in manifest:
            if "params" not in spec:
                continue
            for oracle, os_ in (spec.get("oracles") or {}).items():
                for n, m in sizes:
                    for tier in ("mid", "large"):
                        want = self.h.admitted(oracle, spec, os_ or {}, n, m, tier)
                        self.assertEqual(sized.admitted(self.limits, oracle, spec, os_ or {}, n, m, tier), want,
                                         (_key, oracle, n, m, tier))
                        n_checked += 1
        self.assertGreater(n_checked, 1000)

    def test_summaries_and_verdicts(self):
        rng = random.Random(3)
        n = 3000
        floats = [rng.random() * 10 for _ in range(n)]
        ints = [float(rng.randrange(40)) for _ in range(n)]
        groups = [tuple(sorted(rng.sample(range(90), 3))) for _ in range(2000)]
        for v in (floats, ints, groups, floats[:5], [1.0, math.inf, float("nan")] * 500):
            a, b = sized.summarize(v), self.h.summarize(v)
            self.assertEqual(repr(a), repr(b))
        cases = []
        bumped = floats[:]
        bumped[11] += 1.0
        moved = ints[:]
        moved[100], moved[200] = moved[200] + 1, moved[100] - 1
        regrouped = groups[:]
        regrouped[0] = (0, 1, 2)
        cases += [(floats, floats, 1e-9, 1e-12, "values", False), (bumped, floats, 1e-9, 1e-12, "values", False),
                  (ints, ints, 0, 0, "values", True), (moved, ints, 0, 0, "values", True),
                  (groups, groups, 0, 0, "sets", True), (regrouped, groups, 0, 0, "sets", True),
                  ([x - 1 for x in floats], floats, 1e-9, 0, "ge", False),
                  ([x - 1 for x in floats], floats, 1e-9, 0, "le", False), (floats[:-1], floats, 1e-9, 0, "values", False)]
        for ours, ref, rel, abs_, mode, exact in cases:
            s = self.h.summarize(ref)
            self.assertEqual(sized.summary_agree(ours, s, rel, abs_, mode, exact)[0],
                             self.h.summary_agree(ours, s, rel, abs_, mode, exact)[0], (mode, exact))

    def test_an_infinity_matches_only_itself(self):
        # a relative tolerance of an infinity is infinite: |inf - x| <= rel * inf for every x
        for mod in (sized, self.h):
            self.assertTrue(mod._close(math.inf, math.inf, 1e-9, 0))
            self.assertFalse(mod._close(-math.inf, 0.5, 1e-9, 1e-12))
            self.assertFalse(mod._close(0.5, math.inf, 1e-9, 1e-12))
            self.assertFalse(mod._close(math.inf, -math.inf, 1e-9, 1e-12))


class Reach(unittest.TestCase):
    """What a summary holds of a long vector, computed for the row: before, a value wrong by some n / 64 tolerances passed as
    `equal within tolerance at every index`."""

    def setUp(self):
        self.rng = random.Random(11)

    def test_an_error_past_what_the_row_says_does_not_pass(self):
        x = [self.rng.random() * 10 + 1 for _ in range(4000)]
        s = sized.summarize(x)
        every, r = sized.held(x, s, 1e-9, 0.0)
        self.assertFalse(every)
        self.assertTrue(1 < r["half"] < r["most"])
        kept, got = set(s["idx"]), {}
        free = [i for i in range(4000) if i not in kept and x[i] not in s["q"] + s["top"] + [s["min"]]]
        for name in ("half", "most"):
            for f in (0.98, 1.02):
                got[name, f] = sum(sized.summary_agree(x[:i] + [x[i] * (1 + f * r[name] * 1e-9)] + x[i + 1:], s, 1e-9, 0.0)[0]
                                   for i in self.rng.sample(free, 200)) / 200
        self.assertLess(abs(got["half", 1.02] - 0.5), 0.12)
        self.assertGreater(got["half", 0.98], got["most", 1.02])
        self.assertLess(got["most", 1.02], 0.05)
        self.assertLess(len(sized.reach_text(r)), 300)               # rows.jsonl keeps so much of a detail

    def test_errors_made_to_cancel_pass_and_the_row_says_so(self):
        """Four wrong values of one block whose errors leave its two weighted sums and the sum of the vector as they were: nothing that
        is kept of the reference shows them, so what the row says of one wrong value must not read as said of the answer."""
        import numpy as np
        x = [self.rng.lognormvariate(0, 1.5) for _ in range(5000)]
        s = sized.summarize(x)
        lo, hi = sized._blocks(5000)[7]
        order = sorted((i for i in range(lo, hi) if i not in set(s["idx"]) and x[i] not in s["top"]), key=lambda i: -x[i])[:4]
        rows = np.array([[1.0] * 4] + [[sized._mix_py(i, j) for i in order] for j in range(sized.PROJ_K)])
        way = np.linalg.svd(rows)[2][-1]
        for grow in range(60, 0, -1):
            y = list(x)
            for i, d in zip(order, way / max(abs(way / [x[i] for i in order])) * 0.99 * grow / 60):
                y[i] += float(d)
            ok, why, _shape = sized.summary_agree(y, s, 1e-9, 0.0)
            if ok:
                break
        r = sized.held(x, s, 1e-9, 0.0)[1]
        off = max(abs(y[i] - x[i]) / (1e-9 * x[i]) for i in order)
        self.assertTrue(ok, why)
        self.assertGreater(off, 1e4 * r["half"])
        self.assertIn("several made to cancel in the sums, if off by far more", sized.reach_text(r))
        self.assertLess(len(sized.reach_text({"n": 10 ** 7, "sampled": 256, "half": 123456, "most": 1234567, "most_abs": 1.2e-10})), 300)

    def test_large_numbers_are_judged_and_no_error(self):
        """The square of a tolerance of 1e191 is past the range of a number."""
        x = [self.rng.random() + 1 for _ in range(2000)]
        x[700] = 1e200
        s = sized.summarize(x)
        self.assertEqual(sized.summary_agree(x, s, 1e-9, 0.0), (True, "", False))
        self.assertGreater(sized.held(x, s, 1e-9, 0.0)[1]["most"], 1)
        self.assertFalse(sized.summary_agree(x[:700] + [1.1e200] + x[701:], s, 1e-9, 0.0)[0])

    def test_errors_of_the_whole_tolerance_have_room_for_the_rounding_of_the_sum(self):
        """Every value one whole tolerance below the reference: the two sums differ by all the tolerances and the rounding."""
        for rel, abs_ in ((1e-9, 0.0), (0.0, 1e-12)):
            for seed in range(30):
                rng = random.Random(seed)
                x = [rng.random() + 1 if rel else rng.random() * 1e-12 for _ in range(1001)]
                y = [v - abs_ - rel * v for v in x]
                y = [w if sized._close(v, w, rel, abs_) else math.nextafter(w, v) for v, w in zip(x, y)]
                self.assertTrue(all(sized._close(v, w, rel, abs_) for v, w in zip(x, y)))
                s = sized.summarize(x)
                self.assertEqual(sized.summary_agree(y, s, rel, abs_), (True, "", False), seed)
                self.assertEqual(sized.summaries_agree(s, sized.summarize(y), {"rel": rel, "abs": abs_}), (True, ""), seed)
        self.assertEqual((sized._room(0, 0, 5.0), sized._room(1e-9, 0, 5.0)), (0.0, 5.0 * sized.PROJ_ROUND))

    def test_the_reach_grows_with_the_root_of_the_length(self):
        """100,000 values: by the sum of the tolerances one of them could be off by more than 1,000 at half of the positions."""
        x = [self.rng.random() * 10 + 1 for _ in range(100_000)]
        s = sized.summarize(x)
        r = sized.held(x, s, 1e-9, 0.0)[1]
        self.assertLess(r["half"], 330)
        with unittest.mock.patch.object(sized, "SURE", math.inf):
            self.assertGreater(sized.held(x, s, 1e-9, 0.0)[1]["half"], 1000)
        kept = set(s["idx"])
        i = next(i for i in range(50_000, 100_000) if i not in kept and abs(sized._mix_py(i, 0)) > 0.9)
        y = list(x)
        y[i] *= 1 + 400e-9
        self.assertFalse(sized.summary_agree(y, s, 1e-9, 0.0)[0])
        with unittest.mock.patch.object(sized, "SURE", math.inf):
            self.assertTrue(sized.summary_agree(y, s, 1e-9, 0.0)[0])       # what the former bound let pass

    def test_no_honest_vector_fails_however_its_errors_lie(self):
        """The bound holds for errors of the whole tolerance all of one sign, of alternating signs, in runs and at random."""
        for n in (1500, 20_000, 60_000):
            x = [self.rng.random() * 10 + 1 for _ in range(n)]
            s = sized.summarize(x)
            for sign in (lambda i: 1, lambda i: -1, lambda i: 1 - 2 * (i % 2), lambda i: 1 - 2 * (i // 7 % 2),
                         lambda i: self.rng.choice((-1, 1)), lambda i: 1 - 2 * (i < n / 2)):
                ours = [v * (1 + 0.999e-9 * sign(i)) for i, v in enumerate(x)]
                self.assertEqual(sized.summary_agree(ours, s, 1e-9, 0.0), (True, "", False))
        self.assertLess(sized.SURE_CHANCE, 1e-10)

    def test_whole_numbers_are_held_at_every_index_beside_a_tolerance(self):
        ints = [float(self.rng.randrange(1, 9)) for _ in range(3000)]
        s = sized.summarize(ints)
        i = next(i for i in range(3000) if i not in s["idx"])
        near = [v * (1 + 5e-10) for v in ints]
        self.assertTrue(sized.summary_agree(near, s, 1e-9, 0.0)[0])
        self.assertEqual(sized.held(near, s, 1e-9, 0.0), (True, None))
        for e in (3e-9, 1e-7, 1.0):
            ok, why, _shape = sized.summary_agree(ints[:i] + [ints[i] + 9 * e] + ints[i + 1:], s, 1e-9, 0.0)
            self.assertFalse(ok, e)
        groups = [(float(i % 5), float(i % 3), math.inf) for i in range(2000)]
        s = sized.summarize(groups)
        self.assertEqual(sized.held(groups, s, 1e-9, 0.0), (True, None))
        off = groups[:]
        off[999] = (off[999][0] + 1e-7, *off[999][1:])
        self.assertFalse(sized.summary_agree(off, s, 1e-9, 0.0)[0])
        # beside a tolerance of one half and more the rounded vector need not be the reference
        self.assertIsNone(sized.by_hash([v + 0.6 for v in ints], sized.summarize(ints), 0.0, 0.7, False))

    def test_the_row_is_a_class_of_its_own(self):
        x = [self.rng.random() * 10 + 1 for _ in range(2000)]
        ints = [float(int(v)) for v in x]
        b = verify.Built()

        def row(ours, ref, one_source=None):
            m = {"fixture": "g", "entry": "e", "oracle": "o", "decl": None, "special": None, "waiver": None, "mode": "values", "sized": True,
                 "summary": sized.summarize(ref), "exact": False, "one_source": one_source, "params": {}, "pin_id": "r"}
            r = judgemod.Row("r", "value", "match")
            r.info["class"] = "match"
            verify.by_summary(r, m, ours, {"rel": 1e-9, "abs": 0.0}, b)
            verify.not_established(r, m)
            return r, m
        r, m = row(x, x)
        self.assertEqual((r.info["class"], verify.row_group(r.info["class"], m)[0]), ("match_summary", "summary"))
        self.assertIn("not at every index", r.detail)
        self.assertGreater(r.info["reach"]["most"], r.info["reach"]["half"])
        self.assertEqual(row(ints, ints)[0].info["class"], "match")
        self.assertEqual(row(x, x, one_source="o")[0].info["class"], "one_source")

    def test_the_verdict_counts_it_apart(self):
        g = {k: {} for k in verify.GROUPS}
        g.update(agreed={"match": 3}, summary={"match_summary": 5})
        line = verify.verdict_line("verify", True, g, {"value": 1, "summary": 2})
        self.assertIn("of 8 rows (such a cell against one source) 3 agreed with the established answer, 5 agree with every number that is kept of a long reference, which does not hold every value", line)
        self.assertIn("3 of 3 cells (a measure on a network) held to a value (1 by the established value, 2 by every number kept of a long reference);", line)


class FloatVectorsElementwise(unittest.TestCase):
    """A floating-point vector above FULL_MAX is held to its golden element by element (seeded block
    projections), not by statistics and 256 fixed positions."""

    def setUp(self):
        rng = random.Random(5)
        self.n = 100_000
        self.x = [rng.random() * 10 for _ in range(self.n)]
        self.s = sized.summarize(self.x)
        sampled = set(self.s["idx"])
        self.free = [i for i in range(self.n) if i not in sampled]
        self.rng = rng

    def agree(self, ours, rel=1e-9, abs_=1e-12):
        return sized.summary_agree(ours, self.s, rel, abs_)[0]

    def test_the_same_vector_and_one_within_tolerance_pass(self):
        self.assertTrue(self.agree(self.x))
        self.assertTrue(self.agree([v * (1 + 5e-10) for v in self.x]))

    def test_what_one_unsampled_value_must_be_off_by_to_show(self):
        """The figures of runner/JUDGE_YOUR_LIBRARY.md, section 3: at a relative tolerance of 1e-9 on 5,000 values of a
        heavy tail, one of the values outside the sample is wrong by a factor 1 + e."""
        rng = random.Random(1)
        x = [0.0 if rng.random() < 0.4 else rng.paretovariate(1.2) * 1000 for _ in range(5000)]
        s = sized.summarize(x)
        kept = set(s["idx"])
        rest = [i for i in range(5000) if i not in kept and 0 < x[i] < 1200 and x[i] not in set(s["q"]) | set(s["top"])][:200]

        def passed(e):
            return sum(sized.summary_agree(x[:i] + [x[i] * (1 + e)] + x[i + 1:], s, 1e-9, 0.0)[0] for i in rest)
        self.assertEqual([len(rest)] + [passed(e) for e in (1e-8, 1e-7, 1e-6, 1e-5)], [200, 200, 126, 3, 0])

    def test_values_permuted_among_unsampled_positions_fail(self):
        pos = self.rng.sample(self.free, 99_000)
        vals = [self.x[i] for i in pos]
        self.rng.shuffle(vals)
        y = self.x[:]
        for i, v in zip(pos, vals):
            y[i] = v
        self.assertFalse(self.agree(y))

    def test_errors_at_unsampled_positions_fail(self):
        y = self.x[:]
        y[self.free[10]] += 0.01
        y[self.free[20000]] -= 0.01          # the sum, extremes and quantiles stay within tolerance
        self.assertFalse(self.agree(y))

    def test_a20_rotation_among_unsampled_non_extreme_positions_fails(self):
        # the review's case: 100,000 floats, the values rotated among every position that is neither
        # sampled nor an extreme; the statistics and the 256 sampled positions all agree
        keep = set(self.s["idx"]) | {i for i, v in enumerate(self.x) if v in (self.s["min"], self.s["max"])
                                     or v in self.s["top"]}
        pos = [i for i in range(self.n) if i not in keep]
        y = self.x[:]
        for k, i in enumerate(pos):
            y[i] = self.x[pos[(k + 1) % len(pos)]]
        self.assertGreater(sum(a != b for a, b in zip(self.x, y)), 99_000)
        self.assertFalse(self.agree(y))

    def test_a20_whole_numbers_with_a_nonzero_tolerance(self):
        ints = [float(self.rng.randrange(1000)) for _ in range(self.n)]
        s = sized.summarize(ints)
        pos = [i for i in range(self.n) if i not in set(s["idx"])]
        y = ints[:]
        for k, i in enumerate(pos):
            y[i] = ints[pos[(k + 1) % len(pos)]]
        self.assertTrue(sized.summary_agree(ints, s, 1e-9, 1e-12)[0])
        self.assertFalse(sized.summary_agree(y, s, 1e-9, 1e-12)[0])

    def test_nan_in_another_place_fails(self):
        x = self.x[:]
        x[self.free[5]] = float("nan")
        s = sized.summarize(x)
        y = self.x[:]
        y[self.free[6]] = float("nan")
        self.assertFalse(sized.summary_agree(y, s, 1e-9, 1e-12)[0])
        self.assertTrue(sized.summary_agree(x, s, 1e-9, 1e-12)[0])

    def test_without_numpy_the_same_numbers(self):
        import sys
        from unittest import mock
        with mock.patch.dict(sys.modules, {"numpy": None}):
            plain = sized.summarize(self.x[:5000])["proj"]["dot"]
        fast = sized.summarize(self.x[:5000])["proj"]["dot"]
        for a, b in zip(plain, fast):
            self.assertAlmostEqual(a, b, delta=1e-9)

    def test_the_generating_copy_agrees(self):
        h = _harness_sized()
        self.assertEqual(h.summarize(self.x[:5000])["proj"], sized.summarize(self.x[:5000])["proj"])
        y = self.x[:]
        y[self.free[1]] += 0.01
        self.assertFalse(h.summary_agree(y, self.s, 1e-9, 1e-12)[0])


class GroupsRowByRow(unittest.TestCase):
    """A vector of groups above FULL_MAX (a distance matrix by rows, link-prediction rows) is held to
    its golden in every row: the group sizes by their hash, the members by the hash of the canonical
    text (whole numbers, infinities spelled out) or by the seeded projections of the members."""

    def setUp(self):
        self.rng = random.Random(11)
        self.n = 5000
        self.rows = [tuple(self.rng.random() * 10 for _ in range(3)) for _ in range(self.n)]
        self.s = sized.summarize(self.rows)
        self.free = [i for i in range(self.n) if i not in set(self.s["idx"])]

    def legacy(self, s):
        return {k: v for k, v in s.items() if k not in ("proj", "nonfin", "lens", "nan", "pinf", "ninf")}

    def test_every_unsampled_row_replaced_with_its_total_kept(self):
        y = list(self.rows)
        for i in self.free:
            t = math.fsum(y[i])
            a, b = self.rng.random() * t / 2, self.rng.random() * t / 2
            y[i] = (a, b, t - a - b)
        self.assertEqual(len(self.free), 4744)
        for rel, abs_, exact in ((1e-9, 1e-12, False), (0.0, 0.0, False), (0.0, 0.0, True)):
            self.assertTrue(sized.summary_agree(self.rows, self.s, rel, abs_, exact=exact)[0])
            self.assertFalse(sized.summary_agree(y, self.s, rel, abs_, exact=exact)[0], (rel, abs_, exact))
            # what a summary without the binding fields lets through: every one of them
            self.assertTrue(sized.summary_agree(y, self.legacy(self.s), rel, abs_, exact=exact)[0])
        self.assertTrue(sized.binds(self.s))
        self.assertFalse(sized.binds(self.legacy(self.s)))

    def test_a_vector_within_tolerance_passes(self):
        y = [tuple(v * (1 + 5e-10) for v in r) for r in self.rows]
        self.assertTrue(sized.summary_agree(y, self.s, 1e-9, 1e-12)[0])

    def test_one_unsampled_member_moved(self):
        y = list(self.rows)
        i = self.free[100]
        y[i] = (y[i][0] + 1e-3,) + y[i][1:]
        j = self.free[4000]
        y[j] = (y[j][0] - 1e-3,) + y[j][1:]            # the sum stays within the tolerance
        ok, why, _shape = sized.summary_agree(y, self.s, 1e-9, 1e-12)
        self.assertFalse(ok)
        self.assertIn("element by element", why)

    def test_group_sizes_moved_between_unsampled_rows(self):
        i, j = self.free[5], self.free[6]
        y = list(self.rows)
        y[i], y[j] = y[i] + y[j][:1], y[j][1:]        # the same members in the same order
        ok, why, _shape = sized.summary_agree(y, self.s, 1e-9, 1e-12)
        self.assertFalse(ok)
        self.assertIn("group sizes differ", why)
        self.assertTrue(sized.summary_agree(y, self.legacy(self.s), 1e-9, 1e-12)[0])

    def test_a_distance_matrix_with_an_unreachable_pair_keeps_its_hash(self):
        d = [tuple(float(self.rng.randrange(1, 9)) for _ in range(40)) for _ in range(2000)]
        s_finite = sized.summarize(d)
        d[7] = (math.inf,) + d[7][1:]
        s = sized.summarize(d)
        self.assertIn("sha", s)
        self.assertNotEqual(s["sha"], s_finite["sha"])
        self.assertEqual(s["pinf"], 1)
        free = [i for i in range(2000) if i not in set(s["idx"])]
        y = list(d)
        y[free[3]] = (y[free[3]][0] + 1.0,) + y[free[3]][1:]
        z = list(d)
        z[free[4]] = (z[free[4]][0] - 1.0,) + z[free[4]][1:]
        both = list(y)
        both[free[4]] = z[free[4]]                      # the sum is kept
        self.assertTrue(sized.summary_agree(d, s, 0.0, 0.0, exact=True)[0])
        ok, why, _shape = sized.summary_agree(both, s, 0.0, 0.0, exact=True)
        self.assertFalse(ok)
        self.assertIn("sha256", why)
        self.assertFalse(sized.summary_agree(both, s, 1e-9, 0.0)[0])

    def test_an_infinity_at_another_member_fails(self):
        d = [tuple(float(self.rng.randrange(1, 9)) + 0.5 for _ in range(4)) for _ in range(3000)]
        free = [i for i in range(3000) if i not in set(sized.sample_indices(3000))]
        x, y = list(d), list(d)
        x[free[0]] = (math.inf,) + d[free[0]][1:]
        y[free[1]] = (math.inf,) + d[free[1]][1:]
        y[free[1] + 0] = y[free[1]]
        s = sized.summarize(x)
        self.assertTrue(sized.summary_agree(x, s, 1.0e-2, 100.0)[0])
        ok, why, _shape = sized.summary_agree(y, s, 1.0e-2, 100.0)
        self.assertFalse(ok)
        self.assertIn("positions of NaN or infinite", why)
        ok, why, _shape = sized.summary_agree(d, s, 1.0e-2, 100.0)
        self.assertFalse(ok)
        self.assertIn("pinf count", why)

    def test_the_generating_copy_agrees(self):
        h = _harness_sized()
        self.assertEqual(repr(h.summarize(self.rows)), repr(self.s))
        y = list(self.rows)
        i = self.free[9]
        y[i] = (y[i][1], y[i][0], y[i][2])
        for rel, abs_, exact in ((1e-9, 1e-12, False), (0.0, 0.0, True)):
            self.assertFalse(h.summary_agree(y, self.s, rel, abs_, "values", exact)[0])
            self.assertFalse(sized.summary_agree(y, self.s, rel, abs_, "values", exact)[0])
            self.assertTrue(h.summary_agree(self.rows, self.s, rel, abs_, "values", exact)[0])


class Flat(unittest.TestCase):
    def test_unflatten_round_trip(self):
        for vals, mode in (([3.0, 1.0, 2.0], "values"), ([(1.0, 2.0), (3.0,), ()], "values"),
                           ([(2.0, 1.0), (5.0,)], "sets"), ([4.0, 4.0, 1.0], "partition"), ([(7.0,), (1.0,)], "sets")):
            canon = references.canonical(vals, mode)
            back = sized.unflatten(references.flatten(canon), mode)
            want = [g if isinstance(g, tuple) else (g,) for g in canon] if mode == "sets" else canon
            # a one-number group and a number summarize alike within a grouped vector
            self.assertEqual(sized.summarize(back), sized.summarize(want), (vals, mode))
            self.assertEqual(len(back), len(want))

    def test_exact(self):
        self.assertTrue(sized.is_exact("partition", {"rel": 1e-9}))
        self.assertTrue(sized.is_exact("values", {"rel": 0, "abs": 0}))
        self.assertFalse(sized.is_exact("values", {"rel": 1e-12}))

    def test_candidate_budget(self):
        lim = {"classes": {"linear": "n_plus_m", "paths": "nm", "dense": "n"}, "fns": {"degree": "linear",
                                                                                     "betweenness": "paths"}}
        spec = {"params": {"fn": "degree"}}
        self.assertIsNone(sized.candidate_admission(None, lim, spec, 10 ** 6, 10 ** 7))
        self.assertIsNone(sized.candidate_admission({"linear": 100}, lim, spec, 40, 60))
        self.assertIn("over", sized.candidate_admission({"linear": 100}, lim, spec, 40, 61))
        self.assertIn("names no paths", sized.candidate_admission({"linear": 100}, lim,
                                                                  {"params": {"fn": "betweenness"}}, 4, 6))


RAW = b"a-pinned-source-file\n" * 40


def _sha(b):
    return hashlib.sha256(b).hexdigest()


class RealNetworks(unittest.TestCase):
    """A sized asset that holds a real network is admitted only when everything ties it to its pin:
    the raw file, meta.json, the edge rows and every golden pack. Each plant breaks one tie."""

    NAME = "real_mid_test"

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.d = os.path.join(self.tmp, "asset")
        self.rows = [(i, (i + 1) % 6) for i in range(6)]
        graph = sized.graph_digest(6, False, False, self.edges_csv(self.rows))
        self.pin = {"sha256": _sha(RAW), "bytes": len(RAW), "n": 6, "m": 6, "directed": False,
                    "weighted": False, "url": "https://example.invalid/f.txt", "licence": "public domain",
                    "graph_sha256": graph}
        self.meta = {"n": 6, "m": 6, "directed": False, "weighted": False, "tags": ["size_mid"],
                     "source": "a network (https://example.invalid/f.txt); licence: public domain",
                     "size": "mid", "spec": "v1:" + _sha(RAW), "licence": "public domain",
                     "url": "https://example.invalid/f.txt", "pinned_source": self.NAME,
                     "source_sha256": _sha(RAW), "graph_sha256": graph}
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

    @staticmethod
    def edges_csv(rows):
        return ("from,to\n" + "".join(f"{a},{b}\n" for a, b in rows)).encode()

    def build(self, lock=None, meta=None, raw=RAW, rows=None, pack_sha="same", licences=True, generated=True):
        d = self.d
        shutil.rmtree(d, ignore_errors=True)
        fx = os.path.join(d, "fixtures-sized", self.NAME)
        os.makedirs(fx)
        os.makedirs(os.path.join(d, "manifest"))
        os.makedirs(os.path.join(d, "sizes"))
        with open(os.path.join(d, "sizes", "limits.yaml"), "w") as f:
            f.write("classes: {}\n")
        with open(os.path.join(d, "sizes", "sources.lock.json"), "w") as f:
            json.dump({self.NAME: self.pin} if lock is None else lock, f)
        # bytes, as the harness writes them (LF on every platform): text mode on Windows writes CRLF
        with open(os.path.join(fx, "edges.csv"), "wb") as f:
            f.write(self.edges_csv(self.rows if rows is None else rows))
        with open(os.path.join(fx, "meta.json"), "w") as f:
            json.dump(self.meta if meta is None else meta, f)
        if raw is not None:
            with open(os.path.join(fx, "source.raw"), "wb") as f:
                f.write(raw)
        if licences:
            with open(os.path.join(d, "LICENCES.txt"), "w") as f:
                f.write(f"{self.NAME}\n  licence: public domain\n")
        pack = {"oracle": "igraph", "fixture": self.NAME, "version": "x", "entries": {}, "skipped": {}}
        if pack_sha is not None:
            pack["source_sha256"] = _sha(RAW) if pack_sha == "same" else pack_sha
        os.makedirs(os.path.join(d, "golden-sized", "igraph"))
        with gzip.open(os.path.join(d, "golden-sized", "igraph", self.NAME + ".json.gz"), "wb") as f:
            f.write(json.dumps(pack).encode())
        self.seal()

    def seal(self):
        d = self.d
        with open(os.path.join(d, "SIZED.json"), "w") as f:
            json.dump({"schema": 1, "kind": "sized", "tier": "mid", "version": "2000.01.1",
                       "harness_commit": "0" * 40, "fixtures": [self.NAME]}, f)
        lines = []
        for root, _dirs, files in os.walk(d):
            for name in files:
                rel = os.path.relpath(os.path.join(root, name), d).replace(os.sep, "/")
                if rel != "FILES.sha256":
                    with open(os.path.join(root, name), "rb") as fh:
                        lines.append((rel, hashlib.sha256(fh.read()).hexdigest()))
        with open(os.path.join(d, "FILES.sha256"), "w") as f:
            f.write("".join(f"{h}  {p}\n" for p, h in sorted(lines)))

    def problems(self):
        return sized.check_asset(self.d)

    def refused(self, *words):
        out = self.problems()
        self.assertTrue(out, "a fixture that is not tied to its pin was admitted")
        text = "; ".join(out)
        for w in words:
            self.assertIn(w, text)

    def test_tied_real_network_is_admitted(self):
        self.build()
        self.assertEqual(self.problems(), [])

    def test_wrong_sha256_of_the_raw_file(self):
        other = RAW + b"one more line\n"
        self.build(raw=other)                      # sealed: FILES.sha256 agrees, the pin does not
        self.refused("source.raw sha256 is not the pinned", "bytes")

    def test_pin_with_another_sha256(self):
        self.pin["sha256"] = _sha(b"something else")
        self.build()
        self.refused("is not the pinned")

    def test_unpinned_source(self):
        self.build(lock={})
        self.refused("is not pinned")

    def test_source_pinned_under_another_name(self):
        self.build(lock={"real_mid_other": self.pin})
        self.refused("is not pinned")

    def test_no_raw_file(self):
        self.build(raw=None)
        self.refused("no source.raw")

    def test_meta_names_another_hash(self):
        self.meta["source_sha256"] = _sha(b"x")
        self.build()
        self.refused("meta.json source_sha256")

    def test_meta_disagrees_with_the_pin(self):
        self.meta["n"] = 7
        self.build()
        self.refused("meta.json n 7")

    def test_edge_rows_disagree_with_the_pin(self):
        self.build(rows=self.rows[:-1])
        self.refused("edges.csv has 5 edge rows")

    def test_graph_another_reader_made_of_the_same_file_is_refused(self):
        # the same source file and counts, the nodes numbered the other way round: a reader change
        self.build(rows=[(5 - a, 5 - b) for a, b in self.rows[::-1]])
        self.refused("graph_sha256")

    def test_edges_rewritten_with_crlf_are_refused_and_named(self):
        self.build()
        p = os.path.join(self.d, "fixtures-sized", self.NAME, "edges.csv")
        with open(p, "rb") as f:
            body = f.read()
        with open(p, "wb") as f:
            f.write(body.replace(b"\n", b"\r\n"))
        self.seal()
        self.refused("edges.csv makes the graph", "CRLF")

    def test_edge_order_is_part_of_the_graph(self):
        self.build(rows=self.rows[::-1])
        self.refused("graph_sha256")

    def test_meta_names_another_graph(self):
        self.meta["graph_sha256"] = _sha(b"x")
        self.build()
        self.refused("meta.json graph_sha256")

    def test_a_pin_of_an_earlier_asset_without_a_graph_digest_is_still_read(self):
        del self.pin["graph_sha256"]
        del self.meta["graph_sha256"]
        self.build()
        self.assertEqual(self.problems(), [])

    def test_tampered_file_in_the_asset(self):
        self.build()
        with open(os.path.join(self.d, "fixtures-sized", self.NAME, "edges.csv"), "a") as f:
            f.write("0,3\n")                      # not resealed
        self.refused("sha256 differs from FILES.sha256")
        with open(os.path.join(self.d, "fixtures-sized", self.NAME, "source.raw"), "ab") as f:
            f.write(b"x")
        self.refused("source.raw: sha256 differs from FILES.sha256")

    def test_golden_computed_on_another_file(self):
        self.build(pack_sha=_sha(b"the file before the republication"))
        self.refused("golden-sized/igraph", "not the pinned")

    def test_golden_without_the_pin_recorded(self):
        self.build(pack_sha=None)
        self.refused("golden-sized/igraph", "None")

    def test_no_licence_notice(self):
        self.build(licences=False)
        self.refused("LICENCES.txt")

    def test_generated_fixture_is_unchanged(self):
        self.build()
        meta = dict(self.meta, source="synthetic: gnm; sizes/gen.py v1")
        for k in ("pinned_source", "source_sha256"):
            meta.pop(k)
        self.build(meta=meta, lock={}, raw=None, licences=False, pack_sha=None)
        self.assertEqual(self.problems(), [])

    def test_wrong_tier(self):
        self.meta["size"] = "large"
        self.build()
        self.refused("tier 'large'")



# Committed summaries that do not hold every row of their vector: no projections, and no hash on a
# row that is compared exactly. They were written before summaries of groups carried the hash of the
# group sizes, a hash that survives infinities and the projections of the members; update run
# 51549781643 regenerated every pack and none is left. The number may only fall.
UNBOUND_MAX = 0


class CommittedSummariesBindEveryRow(unittest.TestCase):
    def test_no_more_unbound_summaries_than_recorded(self):
        import glob
        import yaml
        root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        manifest = {}
        for path in sorted(glob.glob(os.path.join(root, "harness", "manifest", "*.yaml"))):
            with open(path) as f:
                manifest.update(yaml.safe_load(f) or {})
        unbound, seen = [], 0
        for path in sorted(glob.glob(os.path.join(root, "harness", "golden-sized", "*", "*.json.gz"))):
            with gzip.open(path) as f:
                pack = json.loads(f.read())
            for entry, rec in pack["entries"].items():
                summary = rec.get("summary")
                if not summary:
                    continue
                seen += 1
                spec = manifest.get(entry) or {}
                side = (spec.get("oracles") or {}).get(pack.get("oracle")) or {}
                exact = bool(spec) and sized.is_exact(side.get("compare", spec.get("compare", "values")),
                                                      side.get("tolerance", spec.get("tolerance", {})))
                if not sized.binds(summary, exact):
                    unbound.append(f"{os.path.relpath(path, root)}: {entry}")
        self.assertGreater(seen, 5000)
        self.assertLessEqual(len(unbound), UNBOUND_MAX, "\n".join(unbound[:20]))
        self.assertEqual(len(unbound), UNBOUND_MAX, "fewer unbound summaries than recorded: lower UNBOUND_MAX")

    def test_binds(self):
        self.assertTrue(sized.binds({"n": 0}))
        self.assertTrue(sized.binds({"n": 5, "proj": []}))
        self.assertTrue(sized.binds({"n": 5, "sha": "x"}, exact=True))
        self.assertFalse(sized.binds({"n": 5, "sha": "x"}))
        self.assertFalse(sized.binds({"n": 5, "kind": "tuple", "sum": 1.0}, exact=True))


class NoValueIsNotNaN(unittest.TestCase):
    """NA, no value, and NaN are two answers (runner/cells.py), and a plain row tells them. A summary counted them as one, so
    that an NA where every reference tool has NaN passed on every network of more than 1,000 nodes."""

    def setUp(self):
        rng = random.Random(7)
        self.ref = [rng.uniform(-5, 5) for _ in range(3000)]
        self.holes = sorted(rng.sample(range(3000), 30))
        for i in self.holes:
            self.ref[i] = math.nan
        self.summary = sized.summarize(self.ref)
        kept = set(self.summary["idx"])
        self.off = [i for i in self.holes if i not in kept]            # NaN of the reference that the sample does not hold
        self.na = list(self.ref)
        self.na[self.off[0]] = cells.NA

    def test_a_plain_row_refuses_it(self):
        tol = dict(judgemod.DEFAULT_TOL, rel=1e-9, abs=1e-12)
        self.assertNotEqual(str(judgemod.compare(self.na[:900], self.ref[:900], [], tol)[0]), "match")

    def test_na_for_nan_is_refused(self):
        self.assertEqual(self.summary["na"], 0)
        self.assertNotIn("nas", self.summary)
        self.assertTrue(sized.summary_agree(self.ref, self.summary, 1e-9, 1e-12)[0])
        ok, why, _shape = sized.summary_agree(self.na, self.summary, 1e-9, 1e-12)
        self.assertIs(ok, False)
        self.assertIn("NA (no value) at 1 places against 0", why)
        everywhere = [cells.NA if v != v else v for v in self.ref]
        self.assertIs(sized.summary_agree(everywhere, self.summary, 1e-9, 1e-12)[0], False)

    def test_nan_for_na_and_na_elsewhere_are_refused(self):
        s = sized.summarize(self.na)
        self.assertEqual((s["na"], s["nan"]), (1, 30))                 # an NA is one of the cells that are no number
        self.assertTrue(sized.summary_agree(self.na, s, 1e-9, 1e-12)[0])
        self.assertIn("at 0 places against 1", sized.summary_agree(self.ref, s, 1e-9, 1e-12)[1])
        moved = list(self.ref)
        moved[self.off[1]] = cells.NA
        ok, why, _shape = sized.summary_agree(moved, s, 1e-9, 1e-12)
        self.assertIs(ok, False)
        self.assertIn("the places of NA", why)

    def test_groups(self):
        rng = random.Random(8)
        rows = [tuple(float(rng.randrange(9)) for _ in range(4)) for _ in range(2500)]
        rows[77] = (math.nan,) + rows[77][1:]
        s = sized.summarize(rows)
        ours = list(rows)
        ours[77] = (cells.NA,) + rows[77][1:]
        for exact, rel in ((True, 0.0), (False, 1e-9)):
            self.assertTrue(sized.summary_agree(rows, s, rel, 0.0, "values", exact)[0])
            self.assertIs(sized.summary_agree(ours, s, rel, 0.0, "values", exact)[0], False, exact)
            self.assertIs(sized.summary_agree(rows, sized.summarize(ours), rel, 0.0, "values", exact)[0], False, exact)

    def test_a_summary_written_before_says_what_it_cannot_tell(self):
        old = {k: v for k, v in self.summary.items() if k not in ("na", "nas")}
        for declared in (None, ("nan",), ("nan", "NA")):
            self.assertTrue(sized.summary_agree(self.ref, old, 1e-9, 1e-12, declared=declared)[0], declared)
        # the entry declares NaN alone: the reference's are NaN, and an NA is wrong
        ok, why, _shape = sized.summary_agree(self.na, old, 1e-9, 1e-12, declared=("nan",))
        self.assertIs(ok, False)
        self.assertIn("declares no NA", why)
        # it declares NA alone: the reference's are NA
        every = [cells.NA if v != v else v for v in self.ref]
        self.assertTrue(sized.summary_agree(every, old, 1e-9, 1e-12, declared=("NA",))[0])
        self.assertIs(sized.summary_agree(self.ref, old, 1e-9, 1e-12, declared=("NA",))[0], False)
        self.assertIs(sized.summary_agree(self.na, old, 1e-9, 1e-12, declared=("NA",))[0], False)
        # it declares both, or nothing is known: neither passed nor called wrong
        for declared in (None, ("nan", "NA")):
            ok, why, _shape = sized.summary_agree(self.na, old, 1e-9, 1e-12, declared=declared)
            self.assertIsNone(ok)
            self.assertEqual(why, sized.NA_UNTOLD)
            meta = {"special": None, "mode": "values", "summary": old, "sized": True, "non_numbers": declared}
            self.assertEqual(verify.row_raw(meta, self.na, [], {"rel": 1e-9, "abs": 1e-12}),
                             (verify.Outcome.undecided, sized.NA_UNTOLD))
        # a summary without a NaN: the NA is one cell without a number too many
        clean = sized.summarize([1.5] * 2000)
        clean = {k: v for k, v in clean.items() if k not in ("na", "nas")}
        self.assertIs(sized.summary_agree([1.5] * 1999 + [cells.NA], clean, 1e-9, 0.0)[0], False)

    def test_the_row_of_a_run(self):
        for declared, want in ((("nan",), "mismatch.value"), (("nan", "NA"), "mismatch.value")):
            meta = {"special": None, "mode": "values", "summary": self.summary, "sized": True, "non_numbers": declared}
            self.assertEqual(str(verify.row_raw(meta, self.na, [], {"rel": 1e-9, "abs": 1e-12})[0]), want)
            self.assertEqual(str(verify.row_raw(meta, self.ref, [], {"rel": 1e-9, "abs": 1e-12})[0]), "match")

    def test_no_committed_reference_holds_an_na_that_a_pack_hides(self):
        """A pack written before spells NaN and NA alike. Of the entries with such a cell in a committed pack, how many declare NA
        at all: for them alone an answer with NA is not judged beside an older summary."""
        import glob
        import yaml
        root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        manifest = {}
        for path in sorted(glob.glob(os.path.join(root, "harness", "manifest", "*.yaml"))):
            with open(path) as f:
                manifest.update(yaml.safe_load(f) or {})
        open_, told = set(), 0
        for path in sorted(glob.glob(os.path.join(root, "harness", "golden-sized", "*", "*.json.gz"))):
            with gzip.open(path) as f:
                pack = json.loads(f.read())
            for entry, rec in pack["entries"].items():
                s = rec.get("summary")
                if s and "na" in s:
                    told += 1
                elif s and s.get("nan") and {"nan", "NA"} <= set((manifest.get(entry) or {}).get("non_numbers") or ()):
                    open_.add(entry)
        self.assertLessEqual(open_, {"closeness_normalized"}, "an older summary that cannot tell NA from NaN: compute the pack again")

    @unittest.skipUnless(os.path.exists(GENERATING), "no harness/sizes/sized.py (an extracted runner asset)")
    def test_the_writer_keeps_the_places(self):
        h = _harness_sized()
        for v in (self.ref, self.na, [(1.0, cells.NA), (math.nan,)] * 700):
            self.assertEqual(repr(sized.summarize(v)), repr(h.summarize(v)))
        s = h.summarize(self.na)
        self.assertEqual(h.summary_agree(self.na, s, 1e-9, 1e-12)[0], True)
        self.assertEqual(h.summary_agree(self.ref, s, 1e-9, 1e-12)[0], False)
        self.assertEqual(h.summary_agree(self.na, h.summarize(self.ref), 1e-9, 1e-12)[0], False)
        # a vector kept in full: JSON has one word for both, and the places are written beside it
        for vals in (self.na[:800], [(1.0, cells.NA), (math.nan, 2.0), ()] * 50, self.ref[:800]):
            rec = json.loads(json.dumps(h.record(vals)))
            self.assertEqual("na" in rec, any(cells.is_na(x) for v in vals for x in (v if isinstance(v, tuple) else (v,))))
            for back in (h.full(rec), sized.lookup({"entries": {"e": rec}}, "e")[1]):
                kinds = lambda vs: [[cells.kind(x) for x in (v if isinstance(v, tuple) else (v,))] for v in vs]
                self.assertEqual(kinds(back), kinds(vals))
        # a record written before is read as it was: NaN
        self.assertEqual([cells.kind(v) for v in sized.lookup({"entries": {"e": {"full": [None, 1.0]}}}, "e")[1]], ["nan", "num"])


if __name__ == "__main__":
    unittest.main()
