"""Tests of the sized agreement lane (scripts/sized_agreement.py): the comparison of two summaries, and
the rules of a pair on a small hand-made asset."""
import hashlib
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import sized_agreement as sa  # noqa: E402
from runner import sized  # noqa: E402

TOL = {"abs": 1e-12, "rel": 1e-9}
EXACT = {"abs": 0.0, "rel": 0.0}
N = 4000


def vector():
    return [1.0 + (i * 7919 % N) / N for i in range(N)]


class Summaries(unittest.TestCase):
    def test_equal_and_within_tolerance(self):
        v = vector()
        self.assertTrue(sa.summaries_agree(sized.summarize(v), sized.summarize([x * (1 + 1e-10) for x in v]), TOL)[0])

    def test_unsampled_swap_is_caught_by_the_projections(self):
        v = vector()
        base = sized.summarize(v)
        i, j = (k for k in sorted(set(range(N)) - set(base["idx"]))[10:3000:2900])
        v[i], v[j] = v[j], v[i]
        ok, why = sa.summaries_agree(base, sized.summarize(v), TOL)
        self.assertFalse(ok)
        self.assertIn("projection", why)

    def test_length_nan_and_scale(self):
        v = vector()
        base = sized.summarize(v)
        self.assertIn("length", sa.summaries_agree(base, sized.summarize(v[:-1]), TOL)[1])
        self.assertFalse(sa.summaries_agree(base, sized.summarize([float("nan"), *v[1:]]), TOL)[0])
        self.assertFalse(sa.summaries_agree(base, sized.summarize([2 * x for x in v]), TOL)[0])

    def test_two_sides_without_a_number_agree_on_no_value(self):
        nan = float("nan")
        for v, oc in (([nan] * 3, "no_value"), ([nan, 1.0, 2.0], "agree_full")):
            self.assertEqual(sa.compare({}, ("full", v), ("full", v), TOL)[0], oc)
        for v, oc in (([nan] * 2000, "no_value"), ([nan] * 1999 + [1.0], "agree_summary")):
            self.assertEqual(sa.compare({}, ("summary", sized.summarize(v)), ("summary", sized.summarize(v)), TOL)[0], oc)

    def test_whole_numbers_are_exact(self):
        v = [float(i % 7) for i in range(N)]
        base = sized.summarize(v)
        self.assertTrue(sa.summaries_agree(base, sized.summarize(list(v)), EXACT)[0])
        other = dict(base, sha=hashlib.sha256(b"x").hexdigest())
        self.assertIn("sha256", sa.summaries_agree(base, other, EXACT)[1])


class Pair(unittest.TestCase):
    def setUp(self):
        self.asset = type("A", (), {"tags": {"g": set()}, "nodes": {"g": 2}})()
        self.x = [1.0, 2.0]

    def judge(self, b, klass="value", explained=(), compare="values", known=None):
        row = {"class": "value", "compare": compare, "abs": 0.0, "rel": 1e-9, "flags": "-"}
        have = {"p": (row, ("full", self.x)), "q": (dict(row, **{"class": klass}), ("full", b))}
        return sa.judge_pair(self.asset, "g", "e", {"compare": compare}, "p", "q", have, known or {}, list(explained))

    def test_outcomes(self):
        self.assertEqual(self.judge([1.0, 2.0])["outcome"], "agree_full")
        self.assertEqual(self.judge([1.0, 2.1])["outcome"], "differs")
        self.assertEqual(self.judge([1.0, 2.1], klass="documented")["outcome"], "documented")
        self.assertEqual(self.judge([1.0, 2.0], compare="ge")["outcome"], "bound")
        self.assertEqual(self.judge([1.0, 2.1], compare="ge")["outcome"], "differs")       # two statements of one limit
        self.assertEqual(self.judge([1.0, float("nan")], compare="ge")["outcome"], "differs")

    def test_an_explanation_covers_its_own_network_only(self):
        ex = {"entry": "e", "tools": ["q"], "fixtures": ["g"], "class": "precision", "why": "w",
              "within": {"abs": 0.2}, "direction": "above"}
        self.assertEqual(self.judge([1.0, 2.1], explained=[ex])["outcome"], "explained")
        self.assertEqual(ex["used"], 1)
        self.assertEqual(self.judge([1.0, 2.1], explained=[dict(ex, fixtures=["h"])])["outcome"], "differs")
        self.assertEqual(self.judge([1.0, 2.1], explained=[dict(ex, entry="f")])["outcome"], "differs")

    def test_an_explanation_holds_its_size_and_its_direction(self):
        """The plants: a grossly wrong value, and one to the other side, under an explanation of 0.1."""
        ex = {"entry": "e", "tools": ["q"], "fixtures": ["g"], "class": "precision", "why": "w",
              "within": {"abs": 0.2}, "direction": "above"}
        for b, word in (([1.0, 2000.0], "past within"), ([1.0, 1.9], "is not above"), ([0.9, 2.1], "is not above"), ([1.0], "past within")):
            got = self.judge(b, explained=[ex])
            self.assertEqual(got["outcome"], "differs")
            self.assertIn(word, got["detail"])
            self.assertNotIn("used", ex)
        self.assertEqual(self.judge([1.0, 1.9], explained=[dict(ex, direction="below")])["outcome"], "explained")
        self.assertEqual(self.judge([0.9, 2.1], explained=[dict(ex, direction="either")])["outcome"], "explained")

    def test_known_key_within(self):
        key = {"entry": "e", "tool": "q", "class": "harness", "group": "H1", "within": {"rel": 1e-3}}
        known = {("e", "q"): [key]}
        self.assertEqual(self.judge([1.0, 2.001], known=known)["outcome"], "known")
        self.assertEqual(self.judge([1.0, 2.1], known=known)["outcome"], "differs")


class Explanations(unittest.TestCase):
    def test_the_committed_list_loads(self):
        self.assertTrue(sa.load_explained())

    def test_plants(self):
        good = 'entry = "e"\ntools = ["q"]\nfixtures = ["g"]\nclass = "precision"\nwhy = "w"\nwithin = {abs = 0.1}\ndirection = "below"\n'
        for text in (good.replace('why = "w"\n', ""), good.replace('fixtures = ["g"]\n', ""),
                     good.replace("precision", "tool_defect"), good.replace("precision", "limitation"), good.replace("precision", "whatever"),
                     good.replace("within = {abs = 0.1}\n", ""), good.replace("0.1", "inf"), good.replace("abs", "peak"),
                     good.replace('direction = "below"\n', ""), good.replace("below", "down")):
            with tempfile.TemporaryDirectory() as t:
                p = Path(t) / "x.toml"
                p.write_text("[[explained]]\n" + good)
                self.assertEqual(len(sa.load_explained(p)), 1)
                p.write_text("[[explained]]\n" + text)
                with self.assertRaises(SystemExit):
                    sa.load_explained(p)


class Assets(unittest.TestCase):
    def test_an_asset_that_is_not_the_pinned_one_is_refused(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "sized-mid-1.tar.zst"
            p.write_bytes(b"x")
            with self.assertRaisesRegex(SystemExit, "sha256"):
                sa.open_asset(p, "mid", {"sha256": "0" * 64, "tag": "1", "commit": "c"}, Path(t) / "d")
            with self.assertRaisesRegex(SystemExit, "no \\[sized.mid"):
                sa.open_asset(p, "mid", {}, Path(t) / "d")


if __name__ == "__main__":
    unittest.main()
