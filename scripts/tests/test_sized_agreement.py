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

    def test_groups_are_held_to_all_that_a_summary_keeps(self):
        nan = float("nan")
        v = [(float(i), 1.0 + i / 7, 2.0 + i) for i in range(N)]
        base = sized.summarize(v)
        self.assertTrue(sa.summaries_agree(base, sized.summarize(list(v)), TOL)[0])
        i, j = [k for k in range(N) if k not in base["idx"]][5:7]

        def put(**at):
            w = list(v)
            for k, x in at.items():
                w[int(k[1:])] = x
            return sized.summarize(w)
        for other, word in ((put(**{f"i{i}": v[i][:2], f"i{j}": (*v[j], v[i][2])}), "group sizes"),
                            (put(**{f"i{i}": (v[i][0], nan, v[i][2])}), "nan count"),
                            (put(**{f"i{i}": v[N - 1 - i], f"i{N - 1 - i}": v[i]}), "projection")):
            ok, why = sa.summaries_agree(base, other, TOL)
            self.assertFalse(ok)
            self.assertIn(word, why)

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
        self.asset = type("A", (), {"tags": {"g": set()}, "nodes": {"g": 2}, "bounds_of": lambda *_: None})()
        self.x = [1.0, 2.0]

    def judge(self, b, klass="value", explained=(), compare="values", known=None):
        row = {"class": "value", "compare": compare, "abs": 0.0, "rel": 1e-9, "flags": "-"}
        have = {"p": (row, ("full", self.x)), "q": (dict(row, **{"class": klass}), ("full", b))}
        return sa.judge_pair(self.asset, "g", "e", {"compare": compare}, "p", "q", have, known or {}, list(explained))

    def test_outcomes(self):
        self.assertEqual(self.judge([1.0, 2.0])["outcome"], "agree_full")
        self.assertEqual(self.judge([1.0, 2.1])["outcome"], "differs")
        self.assertEqual(self.judge([1.0, 2.1], klass="documented")["outcome"], "not_judged")
        self.assertEqual(self.judge([1.0, 2.0], compare="ge")["outcome"], "bound")
        self.assertEqual(self.judge([1.0, 2.1], compare="ge")["outcome"], "differs")       # two statements of one limit
        self.assertEqual(self.judge([1.0, float("nan")], compare="ge")["outcome"], "differs")

    def test_a_documented_side_is_held_to_the_rule_of_its_words(self):
        """igraph's eigenvector has a largest entry of 1; the plant has an entry of 7."""
        path = sa.objmod.Graph(3, False, [(0, 1, 1.0), (1, 2, 1.0)], True)
        self.asset.graph = lambda g: path
        half, row = 0.5 ** 0.5, {"class": "value", "compare": "values", "abs": 0.0, "rel": 1e-9, "flags": "-"}

        def judge(b, entry="eigenvector"):
            have = {"definition": (row, ("full", [0.5, half, 0.5])), "igraph": (dict(row, **{"class": "documented"}), ("full", b))}
            return sa.judge_pair(self.asset, "g", entry, {"compare": "values"}, "definition", "igraph", have, {}, [])
        got = judge([half, 1.0, half])
        self.assertEqual((got["outcome"], got["why"]), ("documented", ""))
        got = judge([half, 7.0, half])
        self.assertEqual(got["outcome"], "differs")
        self.assertIn("igraph gives a vector of size", got["detail"])
        got = judge([half, 7.0, half], entry="no_such_rule")
        self.assertEqual((got["outcome"], got["why"]), ("not_judged", "declared in words alone: igraph"))

    def test_a_constant_where_there_is_no_value_is_asked(self):
        """0 where the other side has no value, on whole answers and on the numbers drawn of long ones; 0 elsewhere is refused."""
        nan = float("nan")
        spec = {"compare": "values", "oracles": {"q": {"expect": [{"values": [0]}]}}}
        row = {"class": "value", "compare": "values", "abs": 0.0, "rel": 1e-9, "flags": "-"}
        long = [nan if i % 3 == 0 else x for i, x in enumerate(vector())]

        def judge(x, y, form=lambda v: ("full", v)):
            have = {"p": (row, form(x)), "q": (dict(row, **{"class": "documented"}), form(y))}
            return sa.judge_pair(self.asset, "g", "e", spec, "p", "q", have, {}, [])
        drawn = lambda v: ("summary", sized.summarize(v))
        right = [0.0 if x != x else x for x in long]
        for form in (lambda v: ("full", v), drawn):
            got = judge(long, right, form)
            self.assertEqual(got["outcome"], "documented")
            self.assertTrue(got["why"].startswith("as declared: every element as declared" if form is not drawn else
                                                  "as declared: 0.0 where the other side has no value, by the length"), got["why"])
            for bad in ([0.5 if x != x else x for x in long], [0.0] * N):
                self.assertEqual(judge(long, bad, form)["outcome"], "differs")

    def test_everything_a_summary_holds_is_asked_of_a_declared_constant(self):
        """One value of either side changed where nothing was drawn, and each number that the summary keeps beside the drawn ones."""
        nan, inf = float("nan"), float("inf")
        row = {"class": "value", "compare": "values", "abs": 0.0, "rel": 1e-9, "flags": "-"}
        long = [nan if i % 3 == 0 else x for i, x in enumerate(vector())]
        for c in (0.0, 5.0, inf):
            spec = {"compare": "values", "oracles": {"q": {"expect": [{"values": [c]}]}}}

            def judge(x, y):
                have = {"p": (row, ("summary", x)), "q": (dict(row, **{"class": "documented"}), ("summary", y))}
                return sa.judge_pair(self.asset, "g", "e", spec, "p", "q", have, {}, [])["outcome"]
            right = [c if x != x else x for x in long]
            x, y = sized.summarize(long), sized.summarize(right)
            self.assertEqual(judge(x, y), "documented")
            free = next(i for i in range(1, N) if i % 3 and i not in x["idx"])
            for v in (3.0, nan, 1.5 * right[free]):
                self.assertEqual(judge(x, sized.summarize([*right[:free], v, *right[free + 1:]])), "differs", (c, v))
                self.assertEqual(judge(sized.summarize([*long[:free], v, *long[free + 1:]]), y), "differs", (c, v))
            self.assertEqual(judge(sized.summarize(long[:-1]), y), "differs")
            bad = [dict(y, n=y["n"] + 1), dict(y, sum=y["sum"] * 1.001), dict(y, top=[y["top"][0] * 1.001, *y["top"][1:]]),
                   dict(y, min=y["min"] - 1.0), dict(y, pinf=y["pinf"] + 1)]
            if c != 5.0:                # a projection does not know where the constant stands
                bad.append(dict(y, proj=dict(y["proj"], dot=[d * 1.001 for d in y["proj"]["dot"]])))
            for s in bad:
                self.assertEqual(judge(x, s), "differs", c)

    def test_a_constant_in_only_some_of_the_places_leaves_the_pair_open(self):
        """0 at every second place without a value and nothing at the others: no summary says that what is left without a value has
        none on the other side too, so the pair is not called as declared."""
        nan = float("nan")
        spec = {"compare": "values", "oracles": {"q": {"expect": [{"values": [0]}]}}}
        row = {"class": "value", "compare": "values", "abs": 0.0, "rel": 1e-9, "flags": "-"}
        long = [nan if i % 3 == 0 else x for i, x in enumerate(vector())]
        some = [0.0 if i % 6 == 0 else x for i, x in enumerate(long)]
        have = {"p": (row, ("summary", sized.summarize(long))), "q": (dict(row, **{"class": "documented"}), ("summary", sized.summarize(some)))}
        got = sa.judge_pair(self.asset, "g", "e", spec, "p", "q", have, {}, [])
        self.assertEqual(got["outcome"], "not_judged")
        self.assertIn(sa.SAMPLED, got["why"])

    def test_an_answer_kept_whole_beside_a_summary_is_of_another_length_only_where_it_is(self):
        spec = {"compare": "values", "oracles": {"q": {"expect": [{"values": [0]}]}}}
        row = {"class": "value", "compare": "values", "abs": 0.0, "rel": 1e-9, "flags": "-"}
        x = vector()
        for y, outcome, words in ((x, "not_judged", ""), (x[:900], "differs", f"length {N} against 900, which no constant explains")):
            have = {"p": (row, ("summary", sized.summarize(x))), "q": (dict(row, **{"class": "documented"}), ("full", y))}
            got = sa.judge_pair(self.asset, "g", "e", spec, "p", "q", have, {}, [])
            self.assertEqual(got["outcome"], outcome)
            self.assertIn(words, got["detail"])
        self.assertEqual(sa.compare({}, ("summary", sized.summarize(x)), ("full", x), TOL), ("differs", sa.KEPT_APART))

    def test_two_constants_or_two_declared_sides_are_not_asked_of_summaries(self):
        nan = float("nan")
        row = {"class": "documented", "compare": "values", "abs": 0.0, "rel": 1e-9, "flags": "-"}
        long = [nan if i % 3 == 0 else x for i, x in enumerate(vector())]
        x, y = (sized.summarize(v) for v in (long, [0.0 if v != v else v for v in long]))
        for forms, other in (([{"values": [0, 1]}], "value"), ([{"values": [0]}], "documented")):
            spec = {"compare": "values", "oracles": {"p": {"expect": forms}, "q": {"expect": forms}}}
            have = {"p": (dict(row, **{"class": other}), ("summary", x)), "q": (row, ("summary", y))}
            got = sa.judge_pair(self.asset, "g", "e", spec, "p", "q", have, {}, [])
            self.assertEqual(got["outcome"], "not_judged")
            self.assertIn(sa.SAMPLED, got["why"])

    def test_the_side_without_a_difference_stands_by_a_third_tool(self):
        """The rule of igraph's words reads igraph's vector alone: any other vector beside it was once `documented`."""
        path = sa.objmod.Graph(3, False, [(0, 1, 1.0), (1, 2, 1.0)], True)
        self.asset.graph = lambda g: path
        half, row = 0.5 ** 0.5, {"class": "value", "compare": "values", "abs": 0.0, "rel": 1e-9, "flags": "-"}
        right = [0.5, half, 0.5]

        def judge(own, third, name="networkx"):
            have = {"sna": (row, ("full", own)), name: (row, ("full", third)),
                    "igraph": (dict(row, **{"class": "documented"}), ("full", [half, 1.0, half]))}
            return sa.judge_pair(self.asset, "g", "eigenvector", {"compare": "values"}, "igraph", "sna", have, {}, [],
                                 {"sna": "sna", name: name if name != "sna2" else "sna"})
        self.assertEqual(judge(right, right)["outcome"], "documented")
        for own, third, name in (([2 * v for v in right], right, "networkx"), (right, right, "sna2")):
            got = judge(own, third, name)
            self.assertEqual((got["outcome"], got["why"]), ("not_judged", f"{sa.UNHELD}: sna"))

    def test_a_reading_that_was_not_computed_leaves_the_side_at_its_word_and_says_so(self):
        self.asset.packs = {"g": {}}
        row = {"class": "value", "compare": "values", "abs": 0.0, "rel": 1e-9, "flags": "-"}
        for entry, tool, reading, where in (("katz", "networkit", "definition/katz_as_networkit", sa.SMALL_TOO),
                                            ("katz", "networkit", "definition/katz_as_nobody", sa.NOWHERE)):
            spec = {"compare": "values", "oracles": {tool: {"expect": [{"same_as": reading}]}}}
            have = {"definition": (row, ("full", [1.0, 2.0])), tool: (dict(row, **{"class": "documented"}), ("full", [1.0, 3.0]))}
            got = sa.judge_pair(self.asset, "g", entry, spec, "definition", tool, have, {}, [])
            self.assertEqual((got["outcome"], got["why"]), ("not_judged", f"{sa.NO_READING}, {where}: {tool}"))
        self.asset.packs = {"g": {"definition": {"entries": {"katz_as_networkit": {"full": [1.0, 3.0]}}}}}     # once it is there, it is asked
        spec = {"compare": "values", "oracles": {"networkit": {"expect": [{"same_as": "definition/katz_as_networkit"}]}}}
        for value, want in ((3.0, "documented"), (3.5, "differs")):
            have = {"definition": (row, ("full", [1.0, 2.0])), "networkit": (dict(row, **{"class": "documented"}), ("full", [1.0, value]))}
            self.assertEqual(sa.judge_pair(self.asset, "g", "katz", spec, "definition", "networkit", have, {}, [])["outcome"], want)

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


class Bounds(unittest.TestCase):
    """A star of 300 nodes with one edge between two leaves: its leading eigenvalue is far from the next, so the bound of a power iteration that
    stops at n 1e-9 is small, and is known only from the network."""
    N = 300

    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.dir = Path(d.name)
        (self.dir / sized.FIXTURES / "g").mkdir(parents=True)
        (self.dir / sized.FIXTURES / "g" / "edges.csv").write_text(
            "from,to\n" + "".join(f"0,{i}\n" for i in range(1, self.N)) + "1,2\n")
        self.spec = {"params": {"fn": "eigenvector", "mode": "in", "scale": "unit", "loops": "once"}, "conditioned": "eigenvector",
                     "compare": "values", "oracles": {"p": {}, "q": {"power_tol": 1e-9}}}

    def judge(self, off, at=0, **spec):
        a = type("A", (sa.Asset,), {"__init__": lambda s: None})()
        a.dir, a.manifest, a.tags, a.nodes, a._bounds = self.dir, {"e": self.spec | spec}, {"g": {"undirected"}}, {"g": self.N}, {}
        x = [2 ** -0.5] + [(2 * (self.N - 1)) ** -0.5] * (self.N - 1)
        y = list(x)
        y[at] += off
        row = {"class": "value", "compare": "values", "abs": 0.0, "rel": 1e-12, "flags": "-"}
        have = {o: (row, ("summary", sized.summarize(v))) for o, v in (("p", x), ("q", y))}
        return sa.judge_pair(a, "g", "e", a.manifest["e"], "p", "q", have, {}, []), a.bounds_of("g", "e", "p", "q")

    def test_a_difference_within_the_bound_of_the_stopping_rule_agrees_and_one_past_it_does_not(self):
        at = sized.summarize([0.0] * self.N)["idx"][5]
        _, cond = self.judge(0.0)
        self.assertTrue(1e-9 < cond[at] < 1e-5)
        got = self.judge(cond[at] / 2, at)[0]
        self.assertEqual((got["outcome"], got["why"]), ("agree_summary", "bound"))
        self.assertEqual(self.judge(cond[at] * 2, at)[0]["outcome"], "differs")
        self.assertEqual(self.judge(cond[at] / 2, at, conditioned=None)[0]["outcome"], "differs")

    def test_a_side_without_a_stopping_rule_has_the_rounding_alone(self):
        at = sized.summarize([0.0] * self.N)["idx"][5]
        _, cond = self.judge(0.0)
        self.spec["oracles"]["q"] = {}
        self.assertEqual(self.judge(cond[at] / 2, at)[0]["outcome"], "differs")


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
