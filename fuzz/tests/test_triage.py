"""The triage's rules on a hand-made run: a known key's `when`, `against` and `within`,
and the contradicted state; a planted disagreement larger than a key's `within` is
not explained by it.

    python3 -m unittest discover -s fuzz/tests -v
"""
import functools
import itertools
import json
import math
import random
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path
from types import SimpleNamespace

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "fuzz"))
import causes  # noqa: E402
import triage  # noqa: E402

MANIFEST = {"e": {"tolerance": {"rel": 1e-12, "abs": 0.0},
                  "oracles": {o: {"call": "-"} for o in ("definition", "x", "y", "z", "igraph", "pyigraph")}}}


def run(values: dict, keys: list[dict], tags=("weighted",)) -> dict:
    """{(a, b): status} of the triage of one graph `g` and entry `e`."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "graphs" / "g").mkdir(parents=True)
        (root / "graphs" / "g" / "meta.json").write_text(json.dumps(
            {"n": 2, "directed": False, "weighted": True, "tags": list(tags)}))
        (root / "graphs" / "g" / "edges.csv").write_text("from,to,weight\n0,1,-3.0\n")
        for o, v in values.items():
            d = root / "values" / o / "g"
            d.mkdir(parents=True)
            (d / "e.csv").write_text("value\n" + "".join(f"{x!r}\n" for x in v))
        known = {}
        for k in keys:
            known.setdefault((k["entry"], k["tool"]), []).append(k)
        res = triage.triage(root, MANIFEST, known)
    return {(r["a"], r["b"]): r["status"] for r in res["rows"] if r["outcome"] == "differs"}


KEY = {"entry": "e", "tool": "x", "class": "harness", "group": "H0", "alone": ["y"],
       "within": {"abs": 10.0, "nonfinite": "tool"}}
NAN = float("nan")


class Processes(unittest.TestCase):
    """The graphs of a run are judged apart from each other, so in several processes as in one."""

    def tree(self, root: Path) -> None:
        for i, w in enumerate((2.0, 3.0, 9.0, 40.0, 1.0)):
            g = f"g{i}"
            (root / "graphs" / g).mkdir(parents=True)
            (root / "graphs" / g / "meta.json").write_text(json.dumps(
                {"n": 2, "directed": False, "weighted": True, "tags": ["weighted", f"t{i % 2}"]}))
            (root / "graphs" / g / "edges.csv").write_text("from,to,weight\n" + f"0,1,{w}\n" * (i + 1))
            for o, v in (("x", w), ("y", 1.0)):
                (root / "values" / o / g).mkdir(parents=True)
                (root / "values" / o / g / "e.csv").write_text(f"value\n{v}\n")

    def test_the_same_result_from_any_number(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.tree(Path(tmp))
            key, a, b = dict(KEY, within={"abs": 10.0}), {}, {}
            one, three = (triage.triage(Path(tmp), MANIFEST, {("e", "x"): [key]}, jobs=j, spent=s)
                          for j, s in ((1, a), (3, b)))
        self.assertEqual([r["graph"] for r in one["rows"]], ["g0", "g1", "g2", "g3"])
        self.assertEqual({r["status"] for r in one["rows"]}, {"known", "unknown"})
        self.assertEqual(json.dumps(one), json.dumps(three))
        self.assertEqual({k for k in a if k.startswith("graph ")}, {f"graph g{i}" for i in range(5)})
        self.assertEqual(set(a), set(b))

    def test_a_file_that_is_not_of_the_format_loses_its_entry_on_its_graph(self):
        """The night fails and says where; every other graph is judged. (It ended the whole run, and every pair with it.)"""
        with tempfile.TemporaryDirectory() as tmp:
            self.tree(Path(tmp))
            whole = triage.triage(Path(tmp), MANIFEST, {}, jobs=1)
            (Path(tmp) / "values" / "x" / "g3" / "e.csv").write_text("value\nNaN\n")       # no cell of the format
            for j in (1, 3):
                got = triage.triage(Path(tmp), MANIFEST, {}, jobs=j)
                self.assertEqual([(b["graph"], b["entry"], b["side"]) for b in got["broken"]], [("g3", "e", "every pair")])
                self.assertIn("NaN", got["broken"][0]["error"])
                self.assertTrue(triage.failing(got, set()))
                self.assertEqual(got["rows"], [r for r in whole["rows"] if (r["graph"], r["entry"]) != ("g3", "e")])

    def test_an_error_in_a_process_ends_the_run(self):
        """One that belongs to no entry: the graph itself cannot be read."""
        with tempfile.TemporaryDirectory() as tmp:
            self.tree(Path(tmp))
            (Path(tmp) / "graphs" / "g3" / "meta.json").write_text("{}")
            for j in (1, 3):
                self.assertRaises(KeyError, triage.triage, Path(tmp), MANIFEST, {}, jobs=j)

    def test_a_file_is_read_as_its_cells_are(self):
        from runner import cells
        text = "value\n1 1.5 1\n-0.0\n\nNA nan inf -inf NA\n 2  1e-3 \n1.5\n"
        for t in (text, text[:-1], "value\n", "value", "", "value\n\n\n"):
            mine = triage.parse_values(t)
            self.assertEqual([repr(x) for x in mine], [repr(x) for x in cells.parse_text(t)], repr(t))
        self.assertEqual([cells.kind(x) for x in triage.parse_values(text)[3]], ["NA", "nan", "inf", "-inf", "NA"])
        for bad in ("value\n1\n1 1e999\n", "value\nNaN\n", "value\n1,2\n"):
            self.assertRaises(cells.CellError, triage.parse_values, bad)

    def test_the_values_of_a_graph(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.tree(Path(tmp))
            v = Path(tmp) / "values"
            (v / "z" / "g0").mkdir(parents=True)
            (v / "z" / "g0" / "e.csv").write_text("value\n2.0\n")
            files = triage.Values(v, "g0")
            for o in ("x", "y", "z", "none"):
                self.assertEqual(files.of(o, "e"), triage.read_values(v / o / "g0" / "e.csv"), o)
            self.assertIs(files.of("x", "e"), files.of("z", "e"))
            self.assertIsNone(files.of("x", "f"))
            files.next()
            (v / "x" / "g0" / "e.csv").write_text("value\n5.0\n")
            self.assertEqual(files.of("x", "e"), [5.0])


class CauseOnce(unittest.TestCase):
    def test_a_cause_is_judged_once_on_the_same_values(self):
        """Several keys, and the other sides a key is asked about, name one cause; its answer is kept with the values it is
        of, and other values are judged anew."""
        calls, memo = [], {}
        saved = triage.cmod.holds
        triage.cmod.holds = lambda c, n, edges, directed, t, o, *tol: calls.append(c) or t == [2.0]
        try:
            key = {"entry": "e", "tool": "x", "cause": "no_ties", "within": {"abs": 10.0}}
            for t, want in (([2.0], True), ([3.0], False)):
                o = [1.0]
                for _ in range(3):
                    fits = triage.within_fn(("x", "y"), t, o, "values", n=2, graph=lambda: ([], False), memo=memo)
                    self.assertIs(fits(key), want)
        finally:
            triage.cmod.holds = saved
        self.assertEqual(len(calls), 2)


class Lines(unittest.TestCase):
    def test_a_line_shows_the_rows_that_give_it_its_status(self):
        """Two graphs a key explains and one it does not: the line says 1 and names that graph, its tags and its
        values. (It said x3 with the first graph, a known one, as its example: 41 graphs stood for 1.)"""
        graphs = {"a": (["loops", "t"], 2.0), "b": (["loops", "t"], 3.0), "c": (["t"], 9.0)}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for g, (tags, x) in graphs.items():
                (root / "graphs" / g).mkdir(parents=True)
                (root / "graphs" / g / "meta.json").write_text(json.dumps(
                    {"n": 2, "directed": False, "weighted": True, "tags": tags}))
                (root / "graphs" / g / "edges.csv").write_text("from,to,weight\n0,1,3.0\n")
                for o, v in (("definition", 1.0), ("x", x)):
                    (root / "values" / o / g).mkdir(parents=True)
                    (root / "values" / o / g / "e.csv").write_text(f"value\n{v!r}\n")
            key = {"entry": "e", "tool": "x", "class": "convention", "group": "C0", "when": ["loops"],
                   "within": {"abs": 10.0}}
            res = triage.triage(root, MANIFEST, {("e", "x"): [key]})
        k, = res["keys"]
        self.assertEqual((k["count"], k["status"], k["graphs"], k["group"]), (3, {"known": 2, "unknown": 1}, ["c"], "-"))
        line, = [ln for ln in triage.summary(res).splitlines() if ln.startswith("UNKNOWN")]
        self.assertIn("| x x1 [t,undirected]", line)
        self.assertIn("x 9.0 (e.g. c)", line)


class Within(unittest.TestCase):
    def test_small_difference_is_known(self):
        st = run({"x": [1.0, 2.0005], "y": [1.0, 2.0]}, [dict(KEY, within={"rel": 1e-3})])
        self.assertEqual(st, {("x", "y"): "known"})

    def test_planted_larger_difference_is_unknown(self):
        st = run({"x": [1.0, 2.5], "y": [1.0, 2.0]}, [dict(KEY, within={"rel": 1e-3})])
        self.assertEqual(st, {("x", "y"): "unknown"})

    def test_peak_is_of_the_side_not_blamed(self):
        key = dict(KEY, within={"peak": 1.0})
        self.assertEqual(run({"x": [3.0], "y": [2.0]}, [key]), {("x", "y"): "known"})
        self.assertEqual(run({"x": [5.0], "y": [2.0]}, [key]), {("x", "y"): "unknown"})
        any_side = dict(KEY, tool="*", within={"peak": 1.0})
        del any_side["alone"]
        self.assertEqual(run({"x": [5.0], "y": [2.0]}, [any_side]), {("x", "y"): "unknown"})

    def test_pairs_and_weighted(self):
        key = dict(KEY, within={"pairs": 1.0})                 # n = 2, the largest weight 3
        self.assertEqual(run({"x": [4.0], "y": [0.0]}, [key]), {("x", "y"): "known"})
        self.assertEqual(run({"x": [5.0], "y": [0.0]}, [key]), {("x", "y"): "unknown"})
        key = dict(KEY, within={"pairs": 1.0, "weighted": True})
        self.assertEqual(run({"x": [12.0], "y": [0.0]}, [key]), {("x", "y"): "known"})
        self.assertEqual(run({"x": [13.0], "y": [0.0]}, [key]), {("x", "y"): "unknown"})

    def test_nodes_and_cubes(self):
        for size, most in (("nodes", 2.0), ("cubes", 8.0)):     # n = 2
            key = dict(KEY, within={size: 1.0})
            self.assertEqual(run({"x": [most], "y": [0.0]}, [key]), {("x", "y"): "known"}, size)
            self.assertEqual(run({"x": [most * 1.1], "y": [0.0]}, [key]), {("x", "y"): "unknown"}, size)

    def test_a_planted_nan_of_the_other_tool_is_unknown(self):
        self.assertEqual(run({"x": [NAN], "y": [2.0]}, [KEY]), {("x", "y"): "known"})
        self.assertEqual(run({"x": [2.0], "y": [NAN]}, [KEY]), {("x", "y"): "unknown"})

    def test_another_length_needs_shape(self):
        self.assertEqual(run({"x": [1.0, 2.0], "y": [1.0]}, [KEY]), {("x", "y"): "unknown"})
        self.assertEqual(run({"x": [1.0, 2.0], "y": [1.0]}, [dict(KEY, within={"shape": True})]),
                         {("x", "y"): "known"})

    def test_fewer_holds_only_for_a_part_of_the_other_side(self):
        """A tool that leaves cycles out is known, one that invents or repeats one, or has them all, is not."""
        truth = [(0.0, 1.0), (1.0, 2.0)]
        for mine, want in (([(1.0, 2.0)], True), ([], True), (truth, False), ([(0.0, 2.0)], False),
                           ([(0.0, 2.0), (1.0, 2.0)], False), ([(1.0, 2.0), (1.0, 2.0)], False)):
            fits = triage.within_fn(("x", "y"), mine, truth, "sets")
            self.assertEqual(fits(dict(KEY, within={"fewer": True})), want, mine)
        self.assertFalse(triage.within_fn(("y", "x"), truth, [(1.0, 2.0)], "sets")(
            dict(KEY, tool="y", within={"fewer": True})))
        self.assertTrue(triage.bad_within({"fewer": True, "shape": True}))

    def test_positions_have_no_size(self):
        """`labels`: the numbers are names, whatever their distance; a cause judges the lists, so a key without one is refused."""
        fits = lambda x, y: triage.within_fn(("x", "y"), x, y, "values", False, False, None, 1.0, 3)(  # noqa: E731
            dict(KEY, within={"labels": True}))
        self.assertTrue(fits([1.0, 4000.0], [1.0, 2.0]))
        self.assertTrue(fits([1.0], [1.0, 2.0]))
        self.assertFalse(fits([math.nan, 2.0], [1.0, 2.0]))
        for bad in ({"labels": True, "peak": 1.0}, {"labels": True, "shape": True}, {"labels": False}):
            self.assertTrue(triage.bad_within(bad), bad)
        with tempfile.TemporaryDirectory() as d:
            key = '[[key]]\nentry = "e"\ntool = "x"\nclass = "convention"\ngroup = "C9"\nwithin = {labels = true}\nwhat = "w"\n'
            (Path(d) / "conventions.toml").write_text(key)
            with self.assertRaisesRegex(ValueError, "no cause to judge the lists"):
                triage.load_known(Path(d))

    def test_a_size_given_to_names_is_refused(self):
        """An entry of harness/labels.toml takes no key with a size, whatever the size is made of."""
        with tempfile.TemporaryDirectory() as d:
            for entry in ("cx_voterank", "nxo_prominent_greedy"):
                for within in ("peak = 1.2, shape = true", "abs = 0.5", "nodes = 1", 'derived = "degree_span"'):
                    (Path(d) / "conventions.toml").write_text(
                        f'[[key]]\nentry = "{entry}"\ntool = "networkx"\nclass = "convention"\ngroup = "C9"\n'
                        f'within = {{{within}}}\ncause = "equal_votes"\nwhat = "w"\n')
                    with self.assertRaisesRegex(ValueError, "gives a size to names", msg=(entry, within)):
                        triage.load_known(Path(d))

    def test_jgrapht_scores_of_the_first_step(self):
        """O34, O35: the values JGraphT 1.5.2 gave (F202, F203); any other score, or a NaN elsewhere, is no
        known one."""
        nan, base = float("nan"), 0.05 + 0.85 / 9
        for name, directed, edges, got in (
                ("weightless_node", True, [(0, 1, 0.0), (1, 2, 1.0)], [base, nan, base + 0.85 / 3]),
                ("loop_after_isolated_first", False, [(1, 1, 5.0), (1, 2, 1.0)], [base, nan, base + 0.85 / 6]),
                ("loop_after_first_without_weight", False, [(0, 2, 0.0), (1, 1, 1.0), (1, 2, 1.0)],
                 [0.05, nan, nan])):
            holds = lambda t: triage.cmod.holds(name, 3, edges, directed, t, [0.3] * 3)  # noqa: E731,B023
            self.assertTrue(holds(got), name)
            self.assertFalse(holds([got[0] + 1e-6, *got[1:]]), name)
            self.assertFalse(holds([nan] * 3), name)
            self.assertFalse(holds([0.3] * 3), name)

    def test_the_other_side_is_held_to_the_right_value(self):
        nan = math.nan
        loop, edge = [(0, 0, 3.0), (0, 1, 0.0), (1, 0, 0.0)], [(0, 0, 0.0)]
        both = [(0, 2, 1.0), (1, 2, 1.0), (2, 1, 1.0)]
        path = [(0, 1, 1.0), (1, 2, 1.0), (2, 3, 1.0), (3, 0, 1.0), (3, 4, 1.0)]           # a square with a tail
        parts, square = tuple(1000.0 + v for v in range(5)), (2000.0, 2001.0, 2002.0, 2003.0)
        for name, n, edges, directed, tool, right, wrong in (
                ("other_is_largest_mean_weight", 2, loop, True, [nan], [3.0], [0.0]),
                ("other_is_least_mean_weight", 2, loop, True, [nan], [0.0], [3.0]),
                ("other_is_pagerank_weighted", 1, edge, True, [nan], [1.0], [0.5]),
                ("cycles_left_out", 3, both, True, [], [(1.0, 2.0)], [(0.0, 2.0)]),
                ("blocks_not_maximal", 5, path, False, [parts], [parts, square], [parts, square[:3]]),
                ("other_is_best_cutoff", 3, [(0, 1, 1.0), (0, 2, 1.0), (2, 0, 1.0)], True, [1.0], [2.0], [3.0])):
            self.assertTrue(triage.cmod.holds(name, n, edges, directed, tool, right), name)
            self.assertFalse(triage.cmod.holds(name, n, edges, directed, tool, wrong), name)
        self.assertFalse(triage.cmod.holds("blocks_not_maximal", 5, path, False, [], [parts, square]))
        chord = [*path, (0, 2, 1.0)]                         # three nodes all tied are never missed
        self.assertFalse(triage.cmod.holds("blocks_not_maximal", 5, chord, False, [parts], [parts, square]))
        self.assertTrue(triage.cmod.holds("blocks_not_maximal", 5, chord, False, [parts, square[:3]], [parts, square]))
        wrong = parts, (2000.0, 2001.0, 2002.0, 2003.0, 2004.0)          # the tail hangs on one node
        self.assertFalse(triage.cmod.holds("blocks_not_maximal", 5, path, False, [wrong[0]], list(wrong)))
        ring = [(v, (v + 1) % 5, 1.0) for v in range(5)]
        self.assertTrue(triage.cmod.holds("blocks_not_maximal", 5, ring, False, [wrong[0]], list(wrong)))
        self.assertFalse(triage.cmod.holds("cycles_left_out", 3, both, True, [(0.0, 2.0)], [(1.0, 2.0)]))

    def test_the_least_mean_within_the_slack_of_boost(self):
        """O43 (F370): Boost gave 0.004 and "no cycle"; the right means are 0.0025 and 0.002."""
        arcs, loop, nan = [(0, 1, .001), (0, 2, .002), (1, 0, .007), (2, 0, .003)], [(0, 0, .002), (0, 1, .001)], math.nan
        for sign, name in ((1, "least_mean_within_slack"), (-1, "largest_mean_within_slack")):
            holds = lambda n, edges, t, o: triage.cmod.holds(  # noqa: E731
                name, n, [(u, v, sign * w) for u, v, w in edges], True, [sign * t], [sign * o])  # noqa: B023
            self.assertTrue(holds(3, arcs, .004, .0025))
            self.assertFalse(holds(3, arcs, .0024, .0025), "below the least mean")
            self.assertFalse(holds(3, arcs, .0041, .0025), "above every mean")
            self.assertFalse(holds(3, arcs, .004, .0026), "the other side is wrong")
            self.assertFalse(holds(3, arcs, .004, .0025 * (1 + 1e-6)), "the other side is off by a millionth")
            self.assertFalse(holds(3, [(u, v, 1000 * w) for u, v, w in arcs], 4., 2.5), "more than the slack")
            self.assertFalse(holds(3, arcs, nan, .0025), "every node has an arc out")
            self.assertTrue(holds(2, loop, nan, .002))
            self.assertFalse(holds(2, [(u, v, 1000 * w) for u, v, w in loop], nan, 2.))

    def test_the_cutoff_of_degrees_with_a_large_exponent(self):
        """O40: 82 arcs between two nodes and one more give the degrees 83, 82 and 1; the tail from 82 on has its
        exponent far above 50."""
        edges = [(0, 1, 1.0)] * 82 + [(0, 2, 1.0)]
        self.assertTrue(triage.cmod.holds("other_is_best_cutoff", 3, edges, True, [1.0], [82.0]))
        self.assertFalse(triage.cmod.holds("other_is_best_cutoff", 3, edges, True, [1.0], [1.0]))

    def test_the_gap_just_below_a_degree(self):
        """O40: the values of python-igraph 1.0.0 and of the definition on 97 degrees of 2 and two of 3."""
        edges = [(v, (v + 1) % 99, 1.0) for v in range(99)] + [(0, 50, 1.0)]
        holds = lambda t, o: triage.cmod.holds("gap_below_the_degrees", 99, edges, True, [t], [o])  # noqa: E731
        self.assertTrue(holds(0.0009472295275527731, 0.0012035578493693189))
        self.assertFalse(holds(0.0012035578493693189, 0.0009472295275527731))
        self.assertFalse(holds(0.0009472295275527731, 0.00125))
        self.assertFalse(holds(0.0009, 0.0012035578493693189))

    def test_the_partitions_with_an_arc_and_its_reverse_apart(self):
        """C52: the values of python-igraph 1.0.0 (radius just below 1) and of the definition."""
        edges = [(0, 1, 1.0), (0, 2, 1.0), (2, 0, 1.0)]
        holds = lambda t, o, e=edges, d=True: triage.cmod.holds("arcs_both_ways", 3, e, d, t, o)  # noqa: E731
        self.assertTrue(holds([0.0, 0.0, 1.0], [0.0, 0.0, 0.0]))
        self.assertFalse(holds([0.0, 1.0, 2.0], [0.0, 0.0, 0.0]))
        self.assertFalse(holds([0.0, 0.0, 1.0], [0.0, 1.0, 2.0]))
        self.assertFalse(holds([0.0, 0.0, 1.0], [0.0, 0.0, 0.0], d=False))
        self.assertFalse(holds([0.0, 0.0, 1.0], [0.0, 0.0, 0.0], edges[:2]))

    def test_the_residue_of_a_vector_with_few_scores(self):
        """O31: hub 3 is right, the residue lies on a node with an arc out; node 3's own and a wrong right side fail."""
        edges = [(3, 2, 1.0), (0, 1, 2.0), (2, 0, 1.0), (3, 2, 1.0), (1, 3, 1.0)]
        holds = lambda t, o: triage.cmod.holds("few_scores_above_zero", 4, edges, True, t, o)  # noqa: E731
        self.assertTrue(holds([0.0, 1.0, 0.0, 0.0], [0.0, 0.0, 0.0, 1.0]))
        self.assertFalse(holds([0.0, 1.0, 0.0, 0.0], [0.25, 0.0, 0.0, 0.75]))
        self.assertFalse(holds([0.0, 0.5, 0.0, 0.5], [0.0, 0.0, 0.0, 1.0]))

    def test_the_values_across_ties_of_weight_0(self):
        """C22, C33: what NetworkX 3.7 gave on small graphs; any other number is unknown."""
        inf, nan, tie = math.inf, math.nan, [(2, 0, 0.0), (2, 1, 2.0)]
        for name, n, edges, directed, t, wrong in (
                ("zero_tie_kemeny", 3, tie, False, [1.5], [1.0]),
                ("zero_tie_no_conductance", 3, tie, False, [1e-16] * 3, [1e-16, 0.25, 1e-16]),
                ("zero_tie_no_return", 3, tie, False, [8e8] * 3, [8e8, 1.0, 8e8]),
                ("modularity_over_zero", 2, [(1, 0, -1.0), (1, 1, -1.0), (0, 1, 2.0)], True, [inf, -inf, -inf, inf],
                 [-inf, inf, inf, -inf])):
            self.assertTrue(triage.cmod.holds(name, n, edges, directed, t, [nan] * len(t)), name)
            self.assertFalse(triage.cmod.holds(name, n, edges, directed, wrong, [nan] * len(t)), name)

    def test_cycle_entered_late(self):
        for arcs, want in (([(0, 2), (1, 2), (2, 1)], True), ([(1, 2), (2, 1)], False),
                           ([(0, 1), (1, 2), (2, 1)], False), ([(0, 2), (1, 2)], False)):
            self.assertEqual(triage.cmod.holds("cycle_entered_late", 3, [(u, v, 1.0) for u, v in arcs], True, [], []), want, arcs)
        self.assertFalse(triage.cmod.holds("cycle_entered_late", 3, [(0, 2, 1.0), (1, 2, 1.0), (0, 1, 1.0)], False, [], []))

    def test_within_absolute(self):
        key = dict(KEY, within={"abs": 1e-6})
        self.assertEqual(run({"x": [0.0], "y": [5e-7]}, [key]), {("x", "y"): "known"})
        self.assertEqual(run({"x": [0.0], "y": [5e-6]}, [key]), {("x", "y"): "unknown"})

    def test_missing_numbers_beside_rounding(self):
        """A key of missing numbers alone: beside them the numbers agree as any pair's must, no more (seed 20270102444:
        6.0922160000000005 against 6.0922159999999996 left rustworkx's negative cycle unknown)."""
        fits = lambda b, w: triage.within_fn(("x", "y"), [math.nan, 6.0922160000000005], b, "values", tol=(1e-12, 1e-14))(  # noqa: E731
            dict(KEY, within=w))
        for b, want in ((6.0922159999999996, True), (6.0922160000000005, True), (6.0922161, False)):
            self.assertEqual(fits([1.0, b], {"nonfinite": "any"}), want, b)
        self.assertFalse(fits([1.0, 6.0922159999999996], {"nonfinite": "any", "abs": 1e-17}))

    def test_within_by_column(self):
        """A seed sample's modularity and its number of groups are bounded apart: a modularity off by 1
        is not known because the number of groups may differ by more."""
        fits = lambda b, w: triage.within_fn(("x", "y"), [(0.5, 3.0), (0.4, 4.0)], b, "distribution")(
            dict(KEY, within=w))
        self.assertTrue(fits([(0.4, 4.0), (0.4, 4.0)], {"abs": [0.11, 1.0]}))
        self.assertFalse(fits([(0.5, 3.0), (1.4, 4.0)], {"abs": [0.11, 1.0]}))
        self.assertTrue(fits([(0.5, 3.0), (1.4, 4.0)], {"abs": 1.0}))
        self.assertFalse(fits([(0.5, 3.0), (0.4, 6.0)], {"abs": [0.11, 1.0]}))
        self.assertFalse(fits([(0.5, 3.0), (0.4, 4.0)], {"abs": [0.11]}))

    def test_missing_or_vacuous_within_refused(self):
        for w in ("", "within = {tol = 1}", "within = {}", "within = {rel = 1.0}", "within = {abs = inf}",
                  "within = {nonfinite = true}", "within = {abs = []}", "within = {abs = [1.0, inf]}",
                  "within = {abs = [1.0], peak = 1.0}", "within = {abs = [1.0], weighted = true}", "within = {shape = false}", "within = {abs = 1.0}\nalone = [\"y\"]\nagainst = [\"z\"]"):
            with tempfile.TemporaryDirectory() as tmp, self.subTest(w):
                (Path(tmp) / "k.toml").write_text(
                    f'[[key]]\nentry = "e"\ntool = "x"\nclass = "harness"\ngroup = "H0"\n{w}\n')
                with self.assertRaises(ValueError):
                    triage.load_known(Path(tmp))

    def test_the_committed_keys_are_bounded(self):
        self.assertGreater(len(triage.load_known()), 100)

    def test_gives_names_the_wrong_output(self):
        """The plant: a key for a tool that returns 0 everywhere does not excuse another wrong vector."""
        key = dict(KEY, against=["y"], gives=[0], within={"abs": 10.0})
        self.assertEqual(run({"x": [0.0, 0.0], "y": [1.0, 2.0]}, [key]), {("x", "y"): "known"})
        for wrong in ([0.0, 2.0], [1.0, 2.0005], [3.0, 3.0]):
            self.assertEqual(run({"x": wrong, "y": [1.0, 2.0]}, [key]), {("x", "y"): "unknown"}, wrong)
        self.assertEqual(run({"x": [1.0, 2.0], "y": [0.0, 0.0]}, [key]), {("x", "y"): "unknown"})

    def test_a_key_for_no_value_on_the_other_side_cannot_excuse_a_number(self):
        """The plant: a key that holds only where the definition has no value (O1) leaves a number
        that differs from the definition's number unknown, however small."""
        nan = float("nan")
        key = dict(KEY, against=["y"], other=[nan], within={"nonfinite": "any"})
        self.assertEqual(run({"x": [1.5e-8], "y": [nan]}, [key]), {("x", "y"): "known"})
        for own, other in (([1.5e-8], [0.0]), ([nan], [0.3]), ([0.5, 1.0], [0.5, nan])):
            self.assertEqual(run({"x": own, "y": other}, [key]), {("x", "y"): "unknown"}, (own, other))
        o1 = [r for rs in triage.load_known().values() for r in rs if r["group"] == "O1"]
        self.assertEqual(len(o1), 6)
        for r in o1:
            self.assertTrue(r["other"] == [r["other"][0]] and r["other"][0] != r["other"][0], r)

    def test_the_igraph_eigenvector_keys_excuse_zeros_only(self):
        known = triage.load_known(ROOT / "fuzz" / "known")
        for entry in ("eigenvector", "eigenvector_weighted"):
            keys = [k for k in known[(entry, "igraph")] if k["group"] == "O15" and "gives" in k]
            self.assertEqual(len(keys), 4 if entry == "eigenvector_weighted" else 2)        # with weights three of a ring whose weights lie far apart; without, one beside Gephi
            for key in keys:
                self.assertTrue(triage.gives(key, [0.0, 0.0]))
                self.assertFalse(triage.gives(key, [5.96e-8, 4.3143e-5, 1.0]))

    def test_a_reading_is_what_the_error_is_measured_from(self):
        # an edge and a loop: the definition gives 2, the tool's reading 3; the tool is held to 3 within the bound, once
        key = dict(entry="cx_kemeny_weighted", tool="x", within={"derived": "smallest_tie_digits"}, reading="definition/r")
        graph = lambda: ([(0, 1, 2.0 ** -40), (1, 1, 1.0)], False)      # noqa: E731  the bound is 2^-13
        equals = triage.equals_fn({"definition/r": [3.0]}.get, {})
        fits = lambda t, eq=equals: triage.within_fn(("x", "definition"), [t], [2.0], "values", n=2, graph=graph,  # noqa: E731
                                                     equals=eq)(key)
        self.assertTrue(fits(3.0 + 2.0 ** -14))
        self.assertFalse(fits(3.0 + 1.5 * 2.0 ** -13))
        self.assertFalse(fits(2.0 + 2.0 ** -14))        # the other side's value is no reading of the tool
        self.assertFalse(fits(float("nan")))
        self.assertFalse(fits(3.0, triage.equals_fn({}.get, {})))       # the reading did not run
        self.assertFalse(fits(3.0, None))
        # and a key that leaves the other side unheld does not load
        for line in ('reading = "definition/r"\nwithin = {derived = "smallest_tie_digits"}',
                     'reading = "definition/r"\nwithin = {derived = "smallest_tie_digits"}\ncause = "modularity_in_doubles"',
                     'reading = "r"\nwithin = {derived = "smallest_tie_digits"}', 'reading = "definition/r"\nwithin = {abs = 1.0}'):
            with tempfile.TemporaryDirectory() as tmp:
                (Path(tmp) / "k.toml").write_text('[[key]]\nentry = "e"\ntool = "x"\nclass = "oracle_bug"\n'
                                                  f'group = "O0"\n{line}\n')
                with self.assertRaisesRegex(ValueError, "`reading`"):
                    triage.load_known(Path(tmp))

    def test_malformed_gives_refused(self):
        for tool, given in (("x", "[]"), ("x", "0"), ("x", '["0"]'), ("*", "[0]")):
            with tempfile.TemporaryDirectory() as tmp:
                (Path(tmp) / "k.toml").write_text(f'[[key]]\nentry = "e"\ntool = "{tool}"\nclass = "oracle_bug"\n'
                                                  f'group = "O0"\nwhen = ["loops"]\nwithin = {{abs = 1.0}}\ngives = {given}\n')
                with self.assertRaises(ValueError):
                    triage.load_known(Path(tmp))


class ParallelTiesThatCancel(unittest.TestCase):
    def test_a_sum_of_0_is_no_connection_to_bctpy(self):
        """s044_power_law of seed 20270122555: 4-3 of weight 2 and 3-4 of weight -2. Held to the reading's values: another
        number of bctpy there is no declared difference, nor is the reading's on a network without parallel edges."""
        spec = triage.load_manifest(ROOT / "harness" / "manifest")["clustering_onnela"]
        right, tool = [0.0, 0.10095114404622996, 0.6057068642773797, 0.20190228809245991, 0.0], \
            [0.0, 0.10095114404622996, 0.6057068642773797, 0.6057068642773799, 0.0]
        reading = {"definition/clustering_onnela_as_bctpy": tool}.get

        def said(x, *more):
            tags = {"undirected", "weighted", "integer_weights", "negative_weights", *more}
            return triage.pair_outcome(spec, spec["oracles"]["bctpy"], spec["oracles"]["definition"], x, right, "g", tags,
                                       "bctpy", "definition", named=reading)[0]
        self.assertEqual(said(tool, "multi_edges"), "documented")
        self.assertEqual(said([*tool[:3], 0.4, 0.0], "multi_edges"), "differs")
        self.assertEqual(said(tool), "differs")


class ReadingBesideABound(unittest.TestCase):
    def test_a_reading_with_a_size_has_the_conditioned_bound_beside_it(self):
        """The values of a tool against its own reading: the size computed for the defect, here 0, is what it adds to the
        bound of the entry. An error over that bound is not excused by it."""
        key = {"entry": "e", "tool": "x", "reading": "definition/r", "within": {"derived": "nothing"}, "class": "oracle_bug", "group": "O0"}

        def equals(*_a):
            return False
        equals.named = {"definition/r": [(1.0,), (2.0,)]}.get

        def said(x, **more):
            return triage.within_fn(("definition", "x"), [(5.0,), (6.0,)], [(x,), (2.0,)], "values", n=2,
                                    graph=lambda: ([(0, 1, 1.0)], False), equals=equals, **more)(key)
        with mock.patch.dict(triage.cmod.DERIVED, {"nothing": lambda n, directed, edges: 0.0}):
            self.assertTrue(said(1.0))
            self.assertFalse(said(1.0 + 1e-10))
            self.assertTrue(said(1.0 + 1e-10, leaves=[1e-9, 1e-9]))
            self.assertFalse(said(1.0 + 1e-8, leaves=[1e-9, 1e-9]))


class ExactSide(unittest.TestCase):
    """An exact side of a sampled entry counts with its precision, not with the room of a candidate's draws."""

    def test_the_tolerance_of_a_pair(self):
        spec, exact = {"tolerance": {"rel": 0, "abs": 0.018}}, {"precision": {"rel": 1e-10, "abs": 1e-12}}
        estimate = {"tolerance": {"rel": 0, "abs": 0.025}}
        self.assertEqual(triage.pair_tolerance(spec, {}, estimate), (0.0, 0.05))
        for pair in ((exact, estimate), (estimate, exact)):
            rel, abs_ = triage.pair_tolerance(spec, *pair)
            self.assertAlmostEqual(abs_, 0.025, places=11)
            self.assertEqual(rel, 1e-10)
        self.assertEqual(triage.pair_tolerance(spec, exact, exact), (2e-10, 2e-12))      # an error of 1e-6 is seen


class RoundedSide(unittest.TestCase):
    """A side that rounds to two decimals lies within half a unit of the second, 0.005, and not within twice that."""

    def test_the_pair_has_the_half_unit_once(self):
        spec = triage.load_manifest(ROOT / "harness" / "manifest")["nxo_prominent_value"]
        sides = [spec["oracles"][o] for o in ("definition", "networkx")]

        def outcome(right, tool, tags=()):
            return triage.pair_outcome(spec, *sides, [(right,)], [(tool,)], "g", set(tags), "definition", "networkx")[0]
        self.assertEqual(outcome(0.725, 0.72), "agree")             # an exact half
        self.assertEqual(outcome(25 / 360, 0.07), "agree")
        self.assertEqual(outcome(25 / 360, 0.06), "differs")        # another group's value
        self.assertEqual(outcome(25 / 360, 0.06, ["disconnected"]), "documented")
        self.assertEqual(outcome(0.06, 0.07, ["disconnected"]), "differs")     # above the best


class OnlyTheOtherSideDeclares(unittest.TestCase):
    def test_a_row_that_says_nothing_of_the_tool(self):
        row = {"outcome": "documented", "documented_by": ["gephi"]}
        self.assertTrue(triage.theirs(row, "igraph"))
        self.assertFalse(triage.theirs(row, "gephi"))
        self.assertFalse(triage.theirs(row, "*"))
        self.assertFalse(triage.theirs({"outcome": "differs", "status": "unknown"}, "igraph"))
        self.assertFalse(triage.theirs({**row, "documented_by": ["gephi", "igraph"]}, "igraph"))


class AbsentDefinition(unittest.TestCase):
    """The plant of a new bug of y on an entry whose known key blames x: the definition did not run."""
    BARE = {k: v for k, v in KEY.items() if k != "alone"}

    def test_nobody_to_ask_is_unknown_unless_the_key_names_the_pair(self):
        values = {"x": [1.0], "y": [2.0]}
        self.assertEqual(run(values, [self.BARE]), {("x", "y"): "unknown"})
        self.assertEqual(run(values, [KEY]), {("x", "y"): "known"})

    def test_a_third_tool_that_sides_with_the_blamed_one_contradicts_the_key(self):
        st = run({"x": [1.0], "y": [2.0], "z": [1.0]}, [KEY])
        self.assertEqual((st[("x", "y")], st[("y", "z")]), ("changed", "unknown"))

    def test_a_third_tool_that_sides_with_the_other_one_bears_the_key_out(self):
        self.assertEqual(run({"x": [1.0], "y": [2.0], "z": [2.0]}, [self.BARE])[("x", "y")], "known")

    def test_a_witness_that_agrees_outright_counts_before_one_that_a_key_reconciles(self):
        from fuzz.triage import blame
        key, y, x, z = {"tool": "x"}, "differs", ("x", "y"), "z"
        alike = lambda a, b: True          # noqa: E731
        for xz, yz, want in (("differs", "agree", "borne out"), ("agree", "differs", "contradicted"), ("differs", "subspace", "borne out"),
                             ("subspace", "differs", "contradicted"), ("differs", "differs", "open"), ("agree", "agree", "open")):
            got = blame(key, "y", {x: (y, ""), ("x", z): (xz, ""), ("y", z): (yz, "")}, ["x", "y", z], alike)
            self.assertEqual(got, want, (xz, yz))
        self.assertEqual(blame(key, "y", {x: (y, ""), ("x", z): (y, ""), ("y", z): (y, "")}, ["x", "y", z]), "open")

    def test_a_fellow_in_the_fault_is_no_witness_against_the_value_that_a_cause_works_out(self):
        """graph-tool and NetworkX both lose the tie 1/10 + 1/15 = 1/6; igraph has the exact betweenness and the definition ran out of
        time. NetworkX's vote for graph-tool had the key contradicted."""
        from fuzz import causes
        from fuzz.triage import blame
        why = ["lost_ties", "other_is_strength_betweenness"]
        edges = [(0, 1, 10.0), (1, 2, 15.0), (0, 2, 6.0), (0, 3, 7.0)]
        lost, right = [(2.0,), (0.0,), (0.0,), (0.0,)], [(2.0,), (1.0,), (0.0,), (0.0,)]
        self.assertTrue(all(causes.holds(w, 4, edges, False, lost, right) for w in why))
        self.assertFalse(causes.holds(why[1], 4, edges, False, lost, [(2.5,), *right[1:]]))         # a new bug of igraph
        out = {("graphtool", "igraph"): ("differs", ""), ("graphtool", "networkx"): ("agree", ""), ("igraph", "networkx"): ("differs", ""),
               ("definition", "graphtool"): ("agree", ""), ("definition", "igraph"): ("differs", "")}
        sides = ["graphtool", "igraph", "networkx"]
        self.assertEqual(blame({"tool": "graphtool", "cause": why}, "igraph", out, sides), "borne out")
        self.assertEqual(blame({"tool": "graphtool", "cause": why[:1]}, "igraph", out, sides), "contradicted")
        self.assertEqual(blame({"tool": "graphtool", "cause": why}, "igraph", out, [*sides, "definition"]), "contradicted")

    def test_a_reading_that_stands_in_for_a_right_value_is_no_third_side(self):
        """Both tools lose a tie and the definition has no value: y gives what its own key says of it, so x's key holds, and nothing
        has held y to the right value."""
        why = ["lost_ties", "other_is_strength_betweenness"]
        edges = [(0, 1, 10.0), (1, 2, 15.0), (0, 2, 6.0), (0, 3, 7.0)]
        lost, right = [(2.0,), (0.0,), (0.0,), (0.0,)], [(2.0,), (1.0,), (0.0,), (0.0,)]
        near = [(2.0,), (0.5,), (0.0,), (0.0,)]                          # neither: y's own documented reading
        key = {"entry": "e", "tool": "x", "group": "g", "class": "oracle_bug", "within": {"abs": 1.0}, "cause": why,
               "others": {"y": [{"entry": "e", "tool": "y", "group": "g", "same_as": "definition/e_as_y"}]}}
        known = {("e", "x"): [key]}
        for y, held, want in ((right, why, "known"), (near, why[:1], "unknown"), ([(2.0,), (0.7,), (0.0,), (0.0,)], None, "unknown")):
            fits = triage.within_fn(("x", "y"), lost, y, "values", n=4, graph=lambda: (edges, False), tol=(1e-9, 1e-12),
                                    equals=lambda _key, v: v == near)
            self.assertEqual(fits(key), held is not None)
            if held:
                self.assertEqual(fits.held(key), held)
            self.assertEqual(triage.resolve(known, "e", "x", "y", {("x", "y"): ("differs", "")}, {"x": lost, "y": y}, frozenset(), fits)[0], want)

    def test_two_bindings_of_one_library_are_one_witness(self):
        self.assertEqual(run({"igraph": [2.0], "x": [1.0], "pyigraph": [2.0]}, [self.BARE]),
                         {("igraph", "x"): "unknown", ("pyigraph", "x"): "unknown"})

    def test_the_definition_alone_is_asked_where_it_answered(self):
        st = run({"definition": [2.0], "x": [1.0], "y": [2.0], "z": [1.0]}, [self.BARE])
        self.assertEqual(st[("x", "y")], "known")


class Scope(unittest.TestCase):
    """A key that says nothing of what it excuses is refused where the keys are read."""

    def load(self, more: str):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "k.toml").write_text(
                '[[key]]\nentry = "e"\ntool = "x"\nclass = "convention"\ngroup = "C0"\n' + more)
            return triage.load_known(Path(tmp))

    def test_planted_unscoped_key_is_refused(self):
        with self.assertRaises(ValueError) as c:
            self.load("")
        self.assertIn("`within` is missing", str(c.exception))

    def test_scoped_keys_load(self):
        for more in ('when = ["loops"]\n', 'against = ["definition"]\n', ''):
            self.assertEqual(len(self.load(more + 'within = {abs = 1e-9}\n')), 1)

    def test_every_committed_key_loads(self):
        self.assertGreater(len(triage.load_known(ROOT / "fuzz" / "known")), 100)


@functools.cache
def committed_manifest() -> dict:
    return triage.load_manifest(ROOT / "harness" / "manifest")


def committed(entry: str, values: dict, edges: list[tuple], n: int, named=None, directed=False, tags=("weighted",)) -> dict:
    """{(a, b): status} of the pairs that differ (committed_rows)."""
    return {(r["a"], r["b"]): r["status"] for r in committed_rows(entry, values, edges, n, named, directed, tags)
            if r["outcome"] == "differs" and r["entry"] == entry}


def committed_rows(entry: str, values: dict, edges: list[tuple], n: int, named=None, directed=False, tags=("weighted",)) -> list[dict]:
    """The rows of the triage of one weighted graph with the committed manifest and keys;
    `named`: {entry: {oracle: values}} of further entries."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "graphs" / "g").mkdir(parents=True)
        (root / "graphs" / "g" / "meta.json").write_text(json.dumps(
            {"n": n, "directed": directed, "weighted": True, "tags": list(tags)}))
        (root / "graphs" / "g" / "edges.csv").write_text(
            "from,to,weight\n" + "".join(f"{a},{b},{w}\n" for a, b, w in edges))
        for e, sides in {entry: values, **(named or {})}.items():
            for o, v in sides.items():
                d = root / "values" / o / "g"
                d.mkdir(parents=True, exist_ok=True)
                (d / f"{e}.csv").write_text("value\n" + "".join(
                    (" ".join(map(repr, x)) if isinstance(x, tuple) else repr(x)) + "\n" for x in v))
        res = triage.triage(root, committed_manifest(), triage.load_known())
    return res["rows"]


class LoopsThatCancel(unittest.TestCase):
    """F210 on s060_gnm of seed 20270109111: rustworkx's diagonal is its reading's, and any other value, on its side or
    on the definition's, stays unknown."""
    EDGES = [(0, 0, 2.0), (0, 0, -1.0), (0, 1, 1.0), (0, 0, -2.0)]

    def test_known_only_as_the_reading(self):
        read = {"gm_adjacency_weighted_as_rustworkx": {"definition": [-2.0, 1.0, 1.0, 0.0]}}
        for entry in ("gm_adjacency_weighted", "gmx_adjacency_weighted"):
            for right, tool, want in ((-1.0, -2.0, {}), (-1.0, -4.0, {"rustworkx"}), (-1.0, -3.0, {"rustworkx"}),
                                      (-3.0, -2.0, {"definition", "networkx"})):   # NetworkX is then astray beside both
                got = committed(entry, {"definition": [right, 1.0, 1.0, 0.0], "networkx": [-1.0, 1.0, 1.0, 0.0],
                                        "rustworkx": [tool, 1.0, 1.0, 0.0]}, self.EDGES, 2, read, tags=("weighted", "loops", "multi_edges"))
                self.assertEqual(set(got.values()), {"unknown"} if want else set(), (entry, right, tool, got))
                self.assertTrue(all(want & set(pair) for pair in got), (entry, right, tool, got))


class AnotherEigenvalue(unittest.TestCase):
    """NetworkX's eigenvector of an eigenvalue that is not the leading one (O20, F362), here on a cycle of 80 nodes with a loop:
    the leading root is simple and no other eigenvalue has its modulus."""
    LOOPED = [(i, (i + 1) % 80, 1.0) for i in range(80)] + [(0, 0, 1.0)]

    def test_known_only_as_an_eigenvector(self):
        a = np.zeros((80, 80))
        for u, v, _w in self.LOOPED:
            a[u, v] += 1
        w, x = np.linalg.eig(a.T)
        rank = np.argsort(-w.real)
        self.assertLess(abs(w[rank[1]]), w[rank[0]].real - 1e-4)
        vectors = []
        for i in (rank[0], rank[1], rank[3]):
            y = (x[:, i] * np.exp(0.7j)).real if abs(w[i].imag) > 1e-9 else x[:, i].real
            y = y / np.linalg.norm(y)
            vectors.append([float(t) for t in (y if y.sum() >= 0 else -y)])
        right, second, third = vectors
        mixed = [(p + q) / 2 for p, q in zip(second, third)]
        for tool, want in ((second, "known"), (third, "known"), (mixed, "unknown"), (right[::-1], "unknown"),
                           *(([f * y for y in second], "unknown") for f in (0.5, 0.9, 0.99, 1 + 1e-6))):
            got = committed("eigenvector_networkx", {"definition": right, "networkx": tool}, self.LOOPED, 80, directed=True)
            self.assertEqual(got, {("definition", "networkx"): want})


class SidesOfAKeyThatNamesNone(unittest.TestCase):
    """leiden_seeds_cpm: leidenalg and python-igraph each have a law of their own (C34), NetworkX one iteration (O42)."""
    CYCLE = [(i, (i + 1) % 60, 1.0) for i in range(60)]

    def judged(self, leidenalg, igraph, networkx):
        return committed("leiden_seeds_cpm", {"leidenalg": leidenalg, "pyigraph": igraph, "networkx": networkx}, self.CYCLE, 60, tags=("x",))

    @staticmethod
    def sample(*parts):
        """(quality, groups) of the cycle cut into paths of `size` nodes, `times` over, for each (size, times)."""
        return [((2 * (60 - 60 // k) - 0.1 * 60 * k) / 120, 60.0 // k) for k, times in parts for _ in range(times)]

    def test_two_laws_apart_bear_out_the_third_sides_fault(self):
        from fuzz import leiden_runs
        a, b = self.sample((5, 190), (3, 10)), self.sample((4, 150), (5, 50))
        one = list(leiden_runs.networkx_rows(60, tuple((u, v, 1) for u, v, _w in self.CYCLE), ("cpm", 0.1), 200))
        got = self.judged(a, b, one)
        self.assertEqual(got, {("leidenalg", "networkx"): "known", ("leidenalg", "pyigraph"): "known", ("networkx", "pyigraph"): "known"})
        # a sample as short of both that is not what one iteration gives
        got = self.judged(a, b, self.sample((3, 200)))
        self.assertEqual(got, {("leidenalg", "networkx"): "unknown", ("leidenalg", "pyigraph"): "known", ("networkx", "pyigraph"): "unknown"})

    def test_the_key_covers_its_two_sides_alone(self):
        a, b = self.sample((4, 150), (3, 50)), self.sample((4, 110), (3, 90))
        # as near as the two laws, but NetworkX, here the better one, is no side of that key
        self.assertEqual(self.judged(b, b, a), {("leidenalg", "networkx"): "unknown", ("networkx", "pyigraph"): "unknown"})
        # leidenalg far from both, whose difference no key explains
        got = self.judged(self.sample((12, 200)), b, self.sample((2, 200)))
        self.assertEqual(got[("leidenalg", "pyigraph")], "unknown")
        self.assertEqual(got[("networkx", "pyigraph")], "unknown")

    def test_the_bound_that_grows_with_the_network_is_of_leidenalg_and_igraph(self):
        """1,000 nodes, 225 groups of four all tied and 50 pairs: the mean numbers of groups 10 apart, 0.01 a node, are more
        than the 3.1 that every other pair is held to, and within the 0.015 a node measured between these two."""
        edges = [(4 * g + a, 4 * g + b, 1.0) for g in range(225) for a in range(4) for b in range(a + 1, 4)] \
            + [(900 + 2 * i, 901 + 2 * i, 1.0) for i in range(50)]

        def sample(joined):                 # the fours, `joined` of the pairs, and the ends of the others alone
            squares = 225 * 16 + 4 * joined + 100 - 2 * joined
            return [((2 * (1350 + joined) - squares / 10) / (2 * len(edges)), 325.0 - joined)] * 200
        for pair, want in ((("leidenalg", "pyigraph"), "known"), (("networkx", "pyigraph"), "unknown"),
                           (("leidenalg", "networkx"), "unknown")):
            for few, many in (pair, pair[::-1]):
                got = committed("leiden_seeds_cpm", {few: sample(40), many: sample(30)}, edges, 1000, tags=("x",))
                self.assertEqual(got, {pair: want}, few)


class HeldByRowsAlone(unittest.TestCase):
    """A sample that ends after one iteration of the Leiden method, under the name of a library that iterates: on this tree each of its rows
    is one that a stable division has, though 12 of its 200 divisions are not stable."""

    def test_the_pair_is_open_and_not_known(self):
        from fuzz import leiden_runs
        ties = ((2, 0), (1, 2), (3, 2), (4, 2), (7, 4), (6, 7), (5, 3))
        one = [tuple(map(float, r)) for r in leiden_runs.networkx_rows(8, tuple((*e, 1) for e in ties), ("cpm", 0.1), 200)]
        low, high = min(one), max(one)
        right, edges = [low] * 3 + [high] * 197, [(*e, 1.0) for e in ties]
        for sides, against in (({"leidenalg": one, "pyigraph": right}, "leidenalg and pyigraph"), ({"networkx": one, "pyigraph": right}, "pyigraph")):
            # the bound of leidenalg's and python-igraph's laws, a key of its own, would explain the first pair
            with mock.patch.dict(triage.cmod.CAUSES, {"stable_cpm_laws": lambda c: False}):
                row, = committed_rows("leiden_seeds_cpm", sides, edges, 8, tags=("x",))
            self.assertEqual((row["outcome"], row["status"], row["blamed"]), ("other_unjudged", "-", []))
            self.assertIn(f"nothing here judges the value of {against}; each row of its sample is one that a stable division has", row["detail"])
            self.assertEqual(row["open"], [("unjudged", against.split(" and "))])
        # a third library with the law of the second bears that side out, and NetworkX's own sample is made here
        with mock.patch.dict(triage.cmod.CAUSES, {"stable_cpm_laws": lambda c: False}):
            got = committed("leiden_seeds_cpm", {"networkx": one, "pyigraph": right, "leidenalg": right[::-1]}, edges, 8, tags=("x",))
        self.assertEqual(set(got.values()), {"known"})

    def test_a_case_marked_open_passes_while_its_pairs_are_open_for_that_reason(self):
        g = "case-leiden_seeds_cpm--networkx--6b7bb219"
        row = {"graph": g, "entry": "leiden_seeds_cpm", "a": "leidenalg", "b": "networkx", "outcome": "other_unjudged", "status": "-", "class": "-",
               "group": "-", "detail": f"{triage.UNJUDGED}leidenalg; {triage.ROWS_ALONE}; ks 0.3"}

        def result(*rows):
            return triage.check_cases([g], {g: list(rows)}, {})[0]["result"]
        self.assertTrue(result(row).startswith("open: "))
        run = lambda *rows: dict(broken=[], keys=[], silences=[], stops=[], open=[], cases=triage.check_cases([g], {g: list(rows)}, {}))     # noqa: E731
        self.assertFalse(triage.failing(run(row), {"changed", "cases", "unknown", "open"}))
        self.assertTrue(triage.failing(run(), {"cases"}))
        for bad in ([dict(row, detail="nothing here judges the value of leidenalg; no words")], [dict(row, outcome="differs", status="unknown")],
                    [row, dict(row, a="networkx", b="pyigraph", outcome="differs", status="unknown")], []):
            self.assertTrue(result(*bad).startswith("not reproduced"), bad)
        self.assertEqual(result(dict(row, outcome="differs", status="known", blamed=["networkx"], **{"class": "oracle_bug"})), "reproduced")


class CurrentsOfAStar(unittest.TestCase):
    """cx_cfb_weighted on a star of six nodes with weights from 0.0016 to 1.2e5 (O30): the leaves carry nothing and the centre
    1, the end of the range, and NetworkX lies within the bound computed from the Laplacian (4.9e-5), above the range too."""
    STAR = [(4, 5, 10589.9), (5, 2, 0.00231692), (5, 0, 123253.0), (5, 1, 241.804), (3, 5, 0.00160134)]

    def test_known_within_the_bound_alone(self):
        right = [0.0] * 5 + [1.0]
        tool = [4.470348358154297e-09, 0.0, 2.2204460492503132e-17, 1.7763568394002506e-16, 3.380833391020133e-11, 1.0000000126710955]
        for t, o, want in ((tool, right, "known"), ([*tool[:5], 1.0002], right, "unknown"), ([2e-4, *tool[1:]], right, "unknown"),
                           (right[::-1], right, "unknown")):
            got = committed("cx_cfb_weighted", {"definition": o, "networkx": t}, self.STAR, 6)
            self.assertEqual(got[("definition", "networkx")], want, t)


class NamesBesideALength(unittest.TestCase):
    """ord_bidir_dijkstra, the nodes of the shortest path from 0 to n - 1 and its length: a node is right or wrong, and the
    length has the rounding of the order in which it is added (18.515888999999998 and 18.515889 on a path of seven nodes)."""

    def test_a_last_digit_of_the_length_and_no_other_node(self):
        right = [0.0, 3.0, 2.0, 18.515888999999998]
        for t, want in (([0.0, 3.0, 2.0, 18.515889], None), ([0.0, 1.0, 2.0, 18.515889], "unknown"),
                        ([0.0, 3.0 + 1e-9, 2.0, 18.515889], "unknown"), ([0.0, 3.0, 2.0, 18.515889001], "unknown"),
                        ([0.0, 3.0, 1.0, 2.0, 18.515889], "unknown")):
            got = committed("ord_bidir_dijkstra", {"definition": right, "graphtool": t}, [(0, 3, 9.0), (3, 2, 9.5), (0, 1, 1e3)], 4)
            self.assertEqual(got.get(("definition", "graphtool")), want, t)


class TwoToolsOffForReasonsOfTheirOwn(unittest.TestCase):
    """cx_cfb_weighted on case cx_cfb_weighted--networkx--537dc78e (a loop, weights from 2.3e-5 to 2.5e5): NetworkX has the
    current of the loop (C6), graph-tool has lost digits (O30). No key of one of them covers their pair."""

    def test_known_where_each_is(self):
        from fuzz.tests import test_computed_causes as other
        edges, true, tool = other.LOOPS_AND_WEIGHTS
        gt = [x * (1 - 6.28e-5) if x < 1e-3 else x for x in true]
        pair, both = ("graphtool", "networkx"), {"definition": true, "graphtool": gt, "networkx": tool}

        def status(**more):
            return committed("cx_cfb_weighted", {**both, **more}, edges, 11, tags=("weighted", "loops"))[pair]
        self.assertEqual(status(), "known")
        self.assertEqual(status(graphtool=[*gt[:4], gt[4] + 1e-2, *gt[5:]]), "unknown")
        self.assertEqual(status(networkx=[*tool[:4], tool[4] + 1e-2, *tool[5:]]), "unknown")
        self.assertEqual(status(definition=[*true[:4], true[4] + 1e-2, *true[5:]]), "unknown")

    def test_only_keys_that_compute_the_value_and_blame_the_tool(self):
        values = {"definition": [1.0], "x": [2.0], "y": [3.0]}
        base = {"entry": "e", "class": "convention", "group": "C0", "against": ["definition"], "within": {"abs": 5.0}}
        plain = [{**base, "tool": t} for t in "xy"]
        self.assertEqual(run(values, plain)[("x", "y")], "unknown")          # a size alone
        with mock.patch.dict(causes.CAUSES, {"yes": lambda c: True, "low": lambda c: c.t[0][0] < 2.5}):
            for x, y, want in (("yes", "yes", "known"), ("low", "low", "unknown")):
                self.assertEqual(run(values, [{**plain[0], "cause": x}, {**plain[1], "cause": y}])[("x", "y")], want)
            self.assertEqual(run(values, [{**base, "tool": "definition", "against": ["x", "y"], "cause": "yes"}])[("x", "y")], "unknown")
            self.assertEqual(run({k: v for k, v in values.items() if k != "definition"},
                                 [{**k, "cause": "yes"} for k in plain])[("x", "y")], "unknown")


class ShortRoutesBackAndForth(unittest.TestCase):
    """igraph's rule for equal lengths (O46) where NetworkX is the only other tool, m001_path of seed 20270113555: on a path
    every pair has one route, and beside a length of 1e10 the route over an edge of length 1 and back is as long to igraph.
    The cause works out both sides, so nobody else is asked."""
    PATH = [(0, 1, 1.0), (0, 2, 1e10)]

    def test_known_as_igraphs_own_value_beside_the_right_one(self):
        for entry in ("bcapprox_all_weighted", "betweenness_networkx_weighted"):
            for ig, other, want in (([1.5, 0.0, 0.0], [1.0, 0.0, 0.0], "known"), ([1.4, 0.0, 0.0], [1.0, 0.0, 0.0], "unknown"),
                                    ([1.5, 0.1, 0.0], [1.0, 0.0, 0.0], "unknown"), ([1.5, 0.0, 0.0], [1.0, 0.1, 0.0], "unknown"),
                                    ([1.5, 0.0, 0.0], [NAN, 0.0, 0.0], "unknown"), ([1.0, 0.0, 0.0], [1.5, 0.0, 0.0], "unknown")):
                got = committed(entry, {"networkx": other, "pyigraph": ig}, self.PATH, 3)
                self.assertEqual(got[("networkx", "pyigraph")], want, (entry, ig, other))

    def test_edges_and_strengths_with_nobody_to_ask(self):
        got = committed("betweenness_weighted_strength", {"networkx": [1.0, 0.0, 0.0], "pyigraph": [1.5, 0.0, 0.0]},
                        [(0, 1, 1.0), (0, 2, 1e-10)], 3)
        self.assertEqual(got[("networkx", "pyigraph")], "known")


class CurrentsOnALongPath(unittest.TestCase):
    """H12 where only NetworkX and graph-tool answer (a path of 427 nodes of seed 20261225000, here in small): the cause counts the
    pairs through a node or an edge, so a wrong value on either side stays unknown."""
    N = 120
    EDGES = [(i, i + 1, 1.0) for i in range(119)]
    NODES = [2 * i * (119 - i) / (119 * 118) for i in range(120)]
    TIES = [(i + 1) * (119 - i) / 2 for i in range(119)]

    def test_known_beside_the_right_values_alone(self):
        for entry, right, off, wrong in (("cx_cfb", self.NODES, 7e-14, 1e-9), ("cx_ecfb_raw", self.TIES, 4e-10, 1e-6)):
            for nx, gt, want in ((off, 0.0, "known"), (wrong, 0.0, "unknown"), (off, wrong, "unknown"), (off, NAN, "unknown")):
                got = committed(entry, {"networkx": [right[0], right[1] + nx, *right[2:]],
                                        "graphtool": [*right[:-2], right[-2] + gt, right[-1]]}, self.EDGES, self.N)
                self.assertEqual(got[("graphtool", "networkx")], want, (entry, nx, gt))

    def test_the_counted_currents_are_those_from_potentials(self):
        tree = [(0, 1, 1.0), (1, 2, 1.0), (3, 1, 1.0), (3, 4, 1.0), (4, 5, 1.0)]
        nodes, ties = causes._unit_flows(causes.Case(6, tree, False, [], []))
        for a, b in zip(nodes, causes._current_flow(causes.Case(6, tree, False, [], []))):
            self.assertAlmostEqual(a, b, 14)
        self.assertEqual(ties, [2.5, 2.5, 4.5, 4.0, 2.5])
        square = [(0, 1, 1.0), (1, 2, 1.0), (2, 0, 1.0)]        # K3: 4/3 for an edge over the pairs, 2/3 the raw value
        nodes, ties = causes._unit_flows(causes.Case(3, square, False, [], []))
        self.assertTrue(all(abs(x - 2 / 3) < 1e-15 for x in ties) and all(abs(x - 1 / 3) < 1e-15 for x in nodes))
        self.assertIsNone(causes._unit_flows(causes.Case(4, square, False, [], [])))


class SubsetAgainstTwoSides(unittest.TestCase):
    """assort_numeric_subset: python-igraph and the definition count every arc out of an even node (O29)."""

    def test_the_pair_of_the_two_tools_is_known_by_the_right_value_alone(self):
        # 1 - 0 - 2, values 0, 2, 4: the pairs (0, 2), (0, 4), (4, 0) have the coefficient -sqrt(3) / 2
        right = -math.sqrt(3) / 2
        for ig, want in ((right, "known"), (right + 1e-3, "unknown"), (NAN, "unknown")):
            got = committed("assort_numeric_subset", {"definition": [right], "networkx": [-1.0], "pyigraph": [ig]},
                            [(0, 1, 1.0), (0, 2, 1.0)], 3, named={"assort_numeric_subset_set_values": {"definition": [-1.0]}})
            self.assertEqual(got[("networkx", "pyigraph")], want, ig)


class NamedWithinRounding(unittest.TestCase):
    """A tool held to a named output of a `conditioned` entry equals it within the rounding the graph's conditioning
    leaves, and no further: second-order centrality with a loop and a weak tie between two triangles."""

    def test_second_order_across_a_weak_tie(self):
        import networkx as nx
        sys.path[:0] = [str(ROOT / "harness"), str(ROOT / "harness" / "oracles")]
        import centrality_extra_definition_oracle as cx
        import common
        import readings_definition_oracle as readings
        n = 6
        edges = [(0, 1, 1.0), (1, 2, 0.7), (0, 2, 1.3), (3, 4, 1.0), (4, 5, 0.9), (3, 5, 1.1), (2, 3, 1e-7), (4, 4, 0.3)]
        g = nx.Graph()
        g.add_nodes_from(range(n))
        g.add_weighted_edges_from(edges)
        tool = [float(v) for _k, v in sorted(nx.second_order_centrality(g, weight="weight").items())]
        fx = common.Fixture("weak", n, False, True, [], *([e[k] for e in edges] for k in range(3)))
        walk = readings.networkx_second_order(fx, {"of": "cx_second_order_weighted"})
        named = {"cx_second_order_weighted_as_networkx": {"definition": walk}}
        for off, status in ((0.0, None), (1e-3, "unknown")):
            got = committed("cx_second_order_weighted", {"definition": cx.second_order(fx, True),
                                                         "networkx": [x * (1 + off) for x in tool]}, edges, n,
                            named, tags=("undirected", "loops", "weighted"))
            self.assertEqual(got.get(("definition", "networkx")), status, off)
        # the flat tolerance alone would refuse the tool's own rounding here
        self.assertGreater(max(abs(x - y) / y for x, y in zip(tool, walk)), 2e-11)


    def test_the_stopping_rule_beside_the_walk_with_a_loop_once(self):
        """m013_messy of seed 20261225000: NetworkX counts a loop once and stops at a step of n tol, 2.5e-12 from its own
        reading, over the reading's flat tolerance."""
        import networkx as nx
        sys.path[:0] = [str(ROOT / d) for d in ("fuzz", "harness", "harness/oracles")]
        import common
        import generators
        import readings_definition_oracle as readings
        drawn = generators.draw(20261225013, "medium", "messy")
        n, edges = drawn.n, [(a, b, w) for (a, b), w in zip(drawn.edges, drawn.weights)]
        self.assertEqual((n, len(edges)), (195, 349))
        fx = common.Fixture("messy", n, False, True, [], *([e[k] for e in edges] for k in range(3)))
        reading = readings.networkx_ppr(fx, {"of": "walks_ppr_push"})
        g = nx.MultiGraph()
        g.add_nodes_from(range(n))
        g.add_edges_from(e[:2] for e in edges)
        rank = nx.pagerank(g, alpha=0.85, personalization={0: 2, n - 1: 1}, tol=1e-14, max_iter=100000, weight=None)
        tool, a = [rank[v] for v in range(n)], np.zeros((n, n))
        for u, v, _w in edges:                                    # graph-tool: a loop twice in the degree
            a[u, v] += 1
            a[v, u] += 1
        y = np.zeros(n)
        y[0], y[n - 1] = 2 / 3, 1 / 3
        out = a.sum(axis=1)
        walk = np.where(out[:, None] > 0, a / np.maximum(out, 1)[:, None], y)
        twice = [float(x) for x in np.linalg.solve(np.eye(n) - 0.85 * walk.T, 0.15 * y)]
        named = {"walks_ppr_push_as_networkx": {"definition": reading}}
        for off, status in ((0.0, None), (1e-9, "unknown")):
            got = committed("walks_ppr_push", {"graphtool": twice, "networkx": [tool[0] + off, *tool[1:]]}, edges, n, named,
                            tags=("undirected", "loops", "weighted"))
            self.assertEqual(got.get(("graphtool", "networkx")), status, off)

    def test_snas_information_beside_isolates(self):
        """case eigenvector_weighted--networkit--c205ef5e: weights from 6e-6 to 9e5 and three isolates; sna divides by all nine
        nodes (its reading) and inverts in doubles, 5.6e-11 of the value from the reading in exact numbers."""
        edges = [(5, 2, 7.06675), (2, 0, 29061.3), (2, 8, 98.6642), (5, 4, 5.77587e-06), (8, 4, 0.0412646), (0, 5, 250.996),
                 (5, 8, 0.693961), (0, 8, 910836.0)]
        right = [0.2063186617296566, 0.0, 0.20631780213812412, 0.0, 0.05158589348454947, 0.2062200290780849, 0.0, 0.0, 0.2063186524962795]
        sna = [0.318337802818452, 0.0, 0.31833575641833967, 0.0, 0.056562396487252725, 0.31810305184449317, 0.0, 0.0, 0.31833778083681824]
        reading = [0.3183378028362485, 0.0, 0.31833575643613593, 0.0, 0.05656239649036807, 0.31810305186225474, 0.0, 0.0,
                   0.31833778085461484]
        named = {"information_centrality_weighted_as_sna": {"definition": reading}}
        for at, off, status in ((0, 0.0, None), (0, 1e-6, "unknown"), (1, 1e-6, "unknown")):
            got = committed("information_centrality_weighted", {"definition": right, "sna": [
                x + off * (i == at) for i, x in enumerate(sna)]}, edges, 9, named, tags=("undirected", "disconnected", "weighted"))
            self.assertEqual(got.get(("definition", "sna")), status, (at, off))

    def test_a_reading_is_bounded_on_its_own_graph(self):
        """graphblas-algorithms' HITS keeps one of two parallel edges and stops at a step of n tol: its value is the entry's on that
        graph within what the rule leaves there (a gap of 1e-3 between the singular values), far above the flat tolerance."""
        d = ROOT / "fuzz" / "cases" / "nxp_hits_raw_weighted--networkx--6c4b6710"
        edges, meta = triage.weighted_edges((d / "edges.csv").read_text()), json.loads((d / "meta.json").read_text())
        n, e = meta["n"], "hits_hubs_networkx"

        def scores(once, tol=None):
            a = np.zeros((n, n))
            for u, v, _w in edges:
                for i, j in {(u, v), (v, u)}:
                    a[i, j] = 1 if once else a[i, j] + 1
            if tol is None:
                x = np.abs(np.linalg.eigh(a @ a)[1][:, -1])
            else:
                x, last = np.full(n, 1 / n), np.zeros(n)
                while np.abs(x - last).sum() >= n * tol:
                    last, x = x, a @ (a @ x)
                    x = x / x.max()
            return [float(v) for v in x / x.sum()]
        read, tool = scores(True), scores(True, 1e-13)
        self.assertGreater(max(abs(x - y) / y for x, y in zip(tool, read)), 1e-10)
        for side, want in ((tool, set()), ([x * (1 + 1e-6 * (-1) ** i) for i, x in enumerate(tool)], {"unknown"}),
                           (scores(True, 1e-9), {"unknown"})):
            got = committed(e, {"definition": scores(False), "graphblas": side}, edges, n,
                            {e + "_as_graphblas": {"definition": read}}, tags=meta["tags"])
            self.assertEqual(set(got.values()), want)

    def test_parallel_edges_once(self):
        text = "from,to,weight\n1,0,2.0\n0,1,3.0\n2,2,1.0\n"
        self.assertEqual(triage.edges_once(text, False, -1), "from,to,weight\n1,0,3.0\n2,2,1.0\n")
        self.assertEqual(triage.edges_once(text, False, 0), "from,to,weight\n1,0,2.0\n2,2,1.0\n")
        self.assertEqual(triage.edges_once(text, True, -1), text)
        self.assertEqual(triage.edges_once("from,to\n1,0\n1,0\n", True, 0), "from,to\n1,0\n")


class Cause(unittest.TestCase):
    """A key whose bound admits any value of the measure is tied to its cause: a wrong value on a graph
    without the cause is unknown."""
    PATH = [(i, i + 1, 1.5 + 0.37 * i) for i in range(11)]
    SMALL = [(a, b, 1.0) for a in range(6) for b in range(a + 1, 6)]
    PAIR = ("definition", "networkx")

    def subset(self, values, edges, n, kept, directed=False):
        named = {"assort_numeric_subset_set_values": {"definition": [kept]}}
        return committed("assort_numeric_subset", dict(zip(self.PAIR, ([v] for v in values))), edges, n, named, directed)

    def test_planted_subset_coefficients_are_unknown_where_no_edge_drops(self):
        for d, x in ((0.25, -0.95), (-0.99, 0.25), (0.25, NAN), (NAN, 0.25)):
            with self.subTest(definition=d, networkx=x):
                self.assertEqual(self.subset((d, x), self.PATH, 12, x), {self.PAIR: "unknown"})

    def test_a_subset_coefficient_is_known_only_as_that_of_the_edges_kept(self):
        self.assertEqual(self.subset((-0.24144557176631037, -0.32), self.SMALL, 6, -0.32), {self.PAIR: "known"})
        self.assertEqual(self.subset((-0.24144557176631037, -0.95), self.SMALL, 6, -0.32), {self.PAIR: "unknown"})
        self.assertEqual(self.subset((-0.24144557176631037, NAN), self.SMALL, 6, -0.32), {self.PAIR: "unknown"})
        self.assertEqual(self.subset((-0.241, -0.32), self.SMALL, 6, -0.32), {self.PAIR: "unknown"})
        right = -0.24144557176631037
        self.assertEqual(self.subset((right, -0.32), self.SMALL, 6, -0.32), {self.PAIR: "known"})
        for d, x in ((right, -0.95), (right, NAN), (right + 1e-4, -0.32), (NAN, -0.32)):
            self.assertEqual(self.subset((d, x), self.SMALL, 6, -0.32), {self.PAIR: "unknown"}, (d, x))

    def test_an_infinity_for_a_variance_of_zero(self):
        star = [(0, 6, 1.0), (2, 6, 1.0), (4, 6, 1.0)]         # NetworkX's formula divides by a variance of exactly 0
        for x, want in ((math.inf, "known"), (-math.inf, "unknown"), (1.5e-8, "unknown")):
            self.assertEqual(committed("assort_numeric_subset_set_values", {"definition": [NAN], "networkx": [x]}, star, 7,
                                       directed=True), {self.PAIR: want})
        for v in ([NAN], [0.3]), ([0.1], [math.inf]):
            self.assertEqual(committed("assort_numeric_subset_set_values", dict(zip(self.PAIR, v)), star, 7, directed=True),
                             {self.PAIR: "unknown"})

    def test_lost_digits_are_known_only_on_the_graph_that_loses_them(self):
        """Eight nodes on a cycle with weights over ten orders of magnitude (F191), and the same cycle with weights
        of one: 5e-7 of the value is lost on the first only, and 1e-3 on neither."""
        hard = [(3, 6, 0.327684), (2, 3, 420904.0), (2, 7, 6.52942e-05), (1, 7, 0.000656957), (1, 5, 740254.0),
                (5, 4, 0.686481), (0, 4, 0.0603389), (6, 0, 0.0123183)]
        mild = [(u, v, 1.0 + i / 8) for i, (u, v, _w) in enumerate(hard)]
        for edges, off, want in ((hard, 5e-7, "known"), (hard, 1e-3, "unknown"), (mild, 5e-7, "unknown")):
            x = 4024988.6898921477
            self.assertEqual(committed("cx_effective_resistance_weighted", {"definition": [x], "networkx": [x * (1 + off)]},
                                       edges, 8), {self.PAIR: want})

    def test_hits_between_two_vectors_needs_the_gap_and_the_rule(self):
        import compare
        case = ROOT / "fuzz" / "cases" / "nxp_hits_raw_weighted--networkx--6c4b6710"
        n, edges = json.loads((case / "meta.json").read_text())["n"], compare.weighted_edges((case / "edges.csv").read_text())
        a = np.zeros((n, n))
        for u, v, w in edges:
            a[u, v] += w
            if u != v:
                a[v, u] += w
        x = np.linalg.eigh(a @ a)[1]
        top = np.abs(x[:, -1])
        hub = np.full(n, 1 / n)                                # the iteration, from the uniform vector to its first short step
        step = 1.0
        while step >= 1e-8:
            authority = hub @ a
            new = a @ authority
            new /= new.max()
            step, hub = np.abs(new - hub).sum(), new
        mix = np.maximum(top + 1e-3 * x[:, -2], 0.0)           # meets the rule as well, but the iteration stops elsewhere
        far = np.abs(x[:, -1]) + 1e-3 * np.abs(x[:, 5])
        right, mixed, wrong = ([float(y) for y in v / v.max()] * 2 for v in (top, mix, far))
        stopped = [float(y) for y in hub] + [float(y) for y in authority / authority.max()]
        for sides, want in (((right, stopped), "known"), ((right, mixed), "unknown"), ((right, wrong), "unknown"), ((mixed, stopped), "unknown")):
            self.assertEqual(committed("nxp_hits_raw_weighted", dict(zip(self.PAIR, sides)), edges, n), {self.PAIR: want})

    def test_a_loop_of_length_zero_on_one_node(self):
        for w, tags, want in ((0.0, ("weighted", "loops", "zero_weights"), "known"), (1.0, ("weighted", "loops"), "unknown")):
            self.assertEqual(committed("edge_betweenness_weighted", {"definition": [0.0], "networkx": [1.0]}, [(0, 0, w)], 1,
                                       tags=tags), {self.PAIR: want})

    def test_planted_betweenness_is_unknown_where_no_tie_is_lost(self):
        right = [float(i * (11 - i)) for i in range(12)]
        wrong = [x + 4.9 * (i == 5) for i, x in enumerate(right)]
        for tool in ("networkx", "graphtool"):
            sides = {"definition": right, "igraph": right, tool: wrong}
            st = committed("betweenness_weighted_strength", sides, self.PATH, 12)
            self.assertEqual(set(st.values()), {"unknown"}, st)
            self.assertEqual(len(st), 2, st)

    def test_the_betweenness_of_a_graph_that_loses_a_tie_is_known(self):
        case = ROOT / "fuzz" / "cases" / "betweenness_weighted_strength--networkx--a9fc0937"
        edges = triage.weighted_edges((case / "edges.csv").read_text())
        right = causes._strength_shares(causes.Case(140, edges, False, [], []), False)
        read, moved = [right[0] + 1] + right[1:], [right[0] + 2] + right[1:]
        # as the reading, and not; the other side by 1e-6 of itself wrong, and beside a tool's right one
        for value, own, status in ((read, right, "known"), (moved, right, "unknown"), (read, [x * (1 + 1e-6) for x in right], "unknown")):
            st = committed("betweenness_weighted_strength",
                           {"definition": own, "igraph": own, "networkx": value}, edges, 140,
                           {"betweenness_weighted_strength_as_networkx": {"definition": read}})
            self.assertEqual(set(st.values()), {status}, st)

    def test_a_coefficient_of_zero_variance_is_known_by_the_variance_and_not_by_a_tag(self):
        case = ROOT / "fuzz" / "cases" / "assort_numeric_subset--networkx--901bdeb8"
        star = triage.weighted_edges((case / "edges.csv").read_text())      # every arc ends at node 102
        # only the arcs that leave an even node end at one value; another arc leaves an odd one, and NetworkX has nan
        part = [(0, 1, 1.0), (2, 1, 1.0), (3, 4, 1.0)]
        for n, edges, seen in ((184, star, "known"), (5, part, "unknown")):
            self.assertEqual(self.subset((NAN, 1.4821725849394925e-08), edges, n, NAN, directed=True), {self.PAIR: seen})
            for wrong in (1.48e-08, 0.5 * 1.4821725849394925e-08, 0.0, -1.4821725849394925e-08, math.inf):    # near the residue
                self.assertEqual(self.subset((NAN, wrong), edges, n, NAN, directed=True), {self.PAIR: "unknown"}, wrong)
            self.assertEqual(self.subset((NAN, 0.3), edges, n, NAN, directed=True), {self.PAIR: "unknown"})
            self.assertEqual(self.subset((0.2, 1.48e-08), edges, n, NAN, directed=True), {self.PAIR: "unknown"})
        varied = [(0, 1, 1.0), (2, 3, 1.0), (4, 0, 1.0), (6, 2, 1.0)]
        for wrong in (1.48e-08, 0.3, -math.inf):
            self.assertEqual(self.subset((NAN, wrong), varied, 7, NAN, directed=True), {self.PAIR: "unknown"})

    def case(self, name, sides, **kw):
        """The one status of an entry's pair on a graph of fuzz/cases/."""
        d = ROOT / "fuzz" / "cases" / name
        edges, meta = triage.weighted_edges((d / "edges.csv").read_text()), json.loads((d / "meta.json").read_text())
        got = committed(name.split("--")[0], sides, edges, meta["n"], directed=meta["directed"], tags=meta["tags"], **kw)
        self.assertEqual(len(got), 1, got)
        return next(iter(got.values()))

    def test_snas_last_iterate_is_known_and_no_other_vector(self):
        name = "eigenvector_sna--sna--5f8df88d"
        # A = 0 -> 1, 2; 1 -> 0, 3; 2 -> 3; 3 -> 1, of root r = 1.5538
        a = np.zeros((4, 4))
        for u, v in ((1, 3), (0, 2), (1, 0), (0, 1), (3, 1), (2, 3)):
            a[u, v] = 1
        w, x = np.linalg.eig(a)
        x = abs(x[:, w.real.argmax()].real)
        perron, x = (x / np.linalg.norm(x)).tolist(), np.ones(4)
        for _ in range(100_000):
            x = a @ x
            x /= np.linalg.norm(x)
        last = x.tolist()
        for tool, right, want in ((last, perron, "known"), ([0.5] * 4, perron, "unknown"),
                                  (perron[::-1], perron, "unknown"), (last, [0.5] * 4, "unknown")):
            with self.subTest(tool=tool, right=right):
                self.assertEqual(self.case(name, {"definition": right, "sna": tool}), want)

    def test_the_louvain_mean_is_known_on_its_graph_as_its_value(self):
        name = "louvain_quality_weighted--networkx--9830a4fb"
        for nx, ig, want in ((0.04375, 7 / 128, "known"), (0.03, 7 / 128, "unknown"), (0.04375, 0.0545, "unknown")):
            self.assertEqual(self.case(name, {"igraph": [ig], "networkx": [nx]}), want)
        other = [(0, 1, 8.0), (1, 2, 2.0), (2, 3, 1.0), (3, 0, 5.0)]        # the same weights in another turn
        got = committed("louvain_quality_weighted", {"igraph": [7 / 128], "networkx": [0.04375]}, other, 4)
        self.assertEqual(set(got.values()), {"unknown"})

    def test_a_louvain_quality_of_0_is_known_only_where_the_weights_add_to_0(self):
        name = "louvain_quality_weighted--networkx--513111f0"
        self.assertEqual(self.case(name, {"igraph": [NAN], "networkx": [0.0]}), "known")
        self.assertEqual(self.case(name, {"igraph": [NAN], "networkx": [0.2]}), "unknown")
        got = committed("louvain_quality_weighted", {"igraph": [NAN], "networkx": [0.0]}, [(0, 1, 0.0), (1, 2, 1.0)], 3)
        self.assertEqual(set(got.values()), {"unknown"})

    def test_a_subset_without_variance_is_known_only_as_its_rounding(self):
        """O11: the arcs between even nodes, the ones NetworkX keeps, have no variance; the arcs that leave an even
        node have one, and the definition's value must be theirs."""
        name, right = "assort_degree_subset--networkx--87c80be9", -0.27937211830783126
        kept = {"assort_degree_subset_both_ends": {"definition": [NAN]}}
        self.assertEqual(self.case(name, {"definition": [right], "networkx": [2.1008682399665165e-08]}, named=kept),
                         "known")
        for d, nx in ((right, 0.2), (-0.2, 2.1e-8), (NAN, 2.1e-8)):
            self.assertEqual(self.case(name, {"definition": [d], "networkx": [nx]}, named=kept), "unknown", (d, nx))

    def test_a_division_igraph_leaves_out_is_known_as_what_it_costs(self):
        """O28 with weights: igraph leaves nodes 4 and 8 together, which no tie joins (strength 0.5 each)."""
        edges = [(1, 10, 2.0), (2, 3, 2.0), (3, 5, 1.0), (3, 6, 2.0), (3, 9, 4.0), (4, 6, 0.5), (6, 8, 0.5)]
        right, wrong = 0.2612847222222222, 0.260416666666667        # 0.5 * 0.5 / (2 * 12^2) apart
        for ig, d, want in ((wrong, right, "known"), (right, wrong, "unknown"), (right - 0.01, right, "unknown")):
            got = committed("leading_eigen_weighted", {"definition": [d], "igraph": [ig]}, edges, 11)
            self.assertEqual(set(got.values()), {want}, ig)
        loops = [(0, 0, 2.0), (1, 1, 2.0), (0, 1, 2.0)]              # linked, with a loop each: whole in igraph
        for ig, want in ((0.0, "known"), (0.1, "unknown")):
            got = committed("leading_eigen_weighted", {"definition": [1 / 6], "igraph": [ig]}, loops, 2)
            self.assertEqual(set(got.values()), {want}, ig)

    def test_votes_of_rounding_are_known_and_votes_that_count_are_not(self):
        """O38: 36 arcs on 12 nodes, <k> = 3, and 1 - 1/3 - 1/3 - 1/3 is 1.1e-16 in double precision."""
        name, right = "cx_voterank--networkx--f9d94650", [4.0, 11.0, 5.0, 8.0, 7.0, 2.0, 0.0]
        for tool, side, want in ((right + [1.0, 6.0], right, "known"), (right + [1.0], right, "unknown"),
                                 (right + [1.0, 3.0], right, "unknown"), (right[:5], right, "unknown"),
                                 (right, right + [1.0, 6.0], "unknown")):
            self.assertEqual(self.case(name, {"definition": side, "networkx": tool}), want, tool)

    def test_a_tie_of_votes_is_known_as_either_order_and_no_other(self):
        """C9: after 3 and 4 the nodes 0, 1 and 2 tie at 2/3 of a vote; 1 leaves nobody a vote, 0 leaves 1 and 2 a third."""
        name, right = "cx_voterank--networkx--12aea983", [3.0, 4.0, 0.0, 1.0]
        for tool, want in (([3.0, 4.0, 1.0], "known"), ([3.0, 4.0, 2.0, 1.0], "known"), ([3.0, 4.0, 0.0], "unknown"),
                           ([3.0, 4.0, 1.0, 0.0], "unknown"), ([3.0, 4.0, 5.0], "unknown"), ([2.0, 3.0, 4.0, 1.0], "unknown")):
            self.assertEqual(self.case(name, {"definition": right, "networkx": tool}), want, tool)
        from fuzz import causes
        edges = triage.weighted_edges((ROOT / "fuzz" / "cases" / name / "edges.csv").read_text())
        rows = [(3.0,), (4.0,), (1.0,)]
        self.assertFalse(causes.holds("votes_of_rounding", 6, edges, False, rows, [(x,) for x in right]))    # no defect

    def test_a_sample_of_one_leiden_iteration_is_known_only_below_the_others(self):
        """O42: on a cycle of 60 nodes a division into k arcs has the CPM quality (2 (60 - k) - S / 10) / 120, S the sum
        of the squares of the arcs' lengths. NetworkX's sample is known where it is that of one iteration, seed by seed."""
        from fuzz import leiden_runs
        def row(*arcs):
            self.assertEqual(sum(arcs), 60)
            return ((2 * (60 - len(arcs)) - sum(x * x for x in arcs) / 10) / 120, float(len(arcs)))
        best, less, least = row(*[5] * 8, *[4] * 5), row(*[5] * 6, *[4] * 6, 6), row(*[5] * 6, *[4] * 4, *[7] * 2)
        name = "leiden_seeds_cpm--networkx--75f6dd2d"
        stable = [best] * 150 + [less] * 50

        def status(nx, other=stable):
            meta = json.loads((ROOT / "fuzz" / "cases" / name / "meta.json").read_text())
            edges = triage.weighted_edges((ROOT / "fuzz" / "cases" / name / "edges.csv").read_text())
            sides = {"leidenalg": other, "networkx": nx, "pyigraph": other}
            return committed("leiden_seeds_cpm", sides, edges, meta["n"], tags=meta["tags"]).get(("leidenalg", "networkx"))
        ties = triage.weighted_edges((ROOT / "fuzz" / "cases" / name / "edges.csv").read_text())
        one = list(leiden_runs.networkx_rows(60, tuple((u, v, 1) for u, v, _w in ties), ("cpm", 0.1), 200))
        self.assertEqual(status(one), "known")
        self.assertEqual(status([less] * 150 + [least] * 50), "unknown")                           # as short, another sample
        self.assertEqual(status([*one[:199], best]), "unknown")                                    # one seed of 200 is off
        self.assertIsNone(status(stable))
        self.assertEqual(status(one, [least] * 200), "unknown")                                     # the better sample
        self.assertEqual(status([(less[0] - 0.001, less[1])] * 200), "unknown")                    # no division has it
        self.assertEqual(status([row(60)] * 200), "unknown")                                       # one group: far below
        self.assertEqual(status([(less[0], 0.0)] * 200), "unknown")

    def test_an_infinite_assortativity_is_known_only_where_the_formula_leaves_it(self):
        """O1: the values (7 v) % 5 along the arcs; NetworkX divides a rounding residue by a variance of 0."""
        name = "assort_numeric--networkx--b293f0a3"                                  # three arcs, all out of node 3
        for right, tool, want in ((NAN, math.inf, "known"), (NAN, -math.inf, "unknown"), (NAN, 0.0, "unknown"),
                                  (NAN, 1.9e-8, "unknown"), (NAN, 0.5, "unknown"), (0.5, math.inf, "unknown"),
                                  (math.inf, NAN, "unknown")):
            self.assertEqual(self.case(name, {"definition": [right], "networkx": [tool]}), want, (right, tool))
        got = committed("assort_numeric", {"definition": [NAN], "networkx": [math.inf]},
                        [(3, 0, 2.5), (3, 2, 0.4), (2, 1, 0.7)], 4, directed=True)                # both ends vary
        self.assertEqual(set(got.values()), {"unknown"})

    def test_a_resistance_is_known_only_as_a_multiple_of_the_lost_digit(self):
        """O13: K12 without its last tie, distances rounded to multiples of 2^-10, and the same distance off without that."""
        import numpy as np
        ties = [(i, j, 1.0) for i in range(12) for j in range(i + 1, 12) if (i, j) != (10, 11)]
        lap = np.zeros((12, 12))
        for u, v, _w in ties:
            lap[[u, v], [u, v]] += 1
            lap[[u, v], [v, u]] -= 1
        inv = np.linalg.inv(lap + 1 / 12)
        right = np.add.outer(inv.diagonal(), inv.diagonal()) - inv - inv.T
        tool = np.round(right * 1024) / 1024
        rows = lambda m: [tuple(map(float, r)) for r in m]  # noqa: E731
        for t, o, want in ((tool, right, True), (right + 1e-3, right, False), (tool + 10 / 1024, right, False), (tool, tool, False)):
            self.assertEqual(causes.holds("zero_eigenvalue_inverted", 12, ties, False, rows(t), rows(o)), want)

    def test_a_weighted_resistance_is_known_only_as_a_multiple_of_the_lost_digit(self):
        """O13: one tie of 2.35864 between two nodes with loops. The plants: the value moved off the multiples of the lost
        digit, moved too far on them, a wrong value on the other side, a wrong tie, and a network that falls apart."""
        ties = [(0, 0, 18306.7), (0, 0, 49.5396), (0, 1, 2.35864), (0, 0, 0.0262372), (1, 1, 0.00577436)]
        pair = lambda x: [(0.0, x), (x, 0.0)]  # noqa: E731
        for t, o, want in ((2.375, 2.35864, True), (2.3586273193359375, 2.35864, True), (2.37512345678901, 2.35864, False),
                           (3.5, 2.35864, False), (0.0, 2.35864, False), (2.375, 2.375, False), (2.375, 2.35865, False)):
            self.assertEqual(causes.holds("zero_eigenvalue_inverted_weighted", 2, ties, False, pair(t), pair(o)), want, (t, o))
        self.assertEqual(causes.derived("inverted_zero_digits", 2, ties, False), 6 * 0.125)
        self.assertEqual(causes.derived("inverted_zero_digits", 3, ties, False), 0.0)

    def test_the_heaviest_branching_is_that_of_every_choice_of_arcs(self):
        rng = random.Random(5)
        for _ in range(200):
            n = rng.randint(2, 5)
            arcs = [(rng.randrange(n), rng.randrange(n), float(rng.randint(-1, 9))) for _ in range(rng.randint(1, 8))]
            best = 0.0
            for size in range(1, n):
                for some in itertools.combinations([a for a in arcs if a[0] != a[1]], size):
                    into = {v: u for u, v, _w in some}
                    if len(into) == size and all(self.ends(into, v) for v in into):
                        best = max(best, sum(w for *_e, w in some))
            self.assertEqual(causes._heaviest_branching(arcs), best, arcs)

    @staticmethod
    def ends(into, v) -> bool:
        """Whether the walk back along the arcs from v leaves them."""
        for _ in range(len(into) + 1):
            if v not in into:
                return True
            v = into[v]
        return False

    def test_negative_capacities_have_no_flow_betweenness(self):
        """C21: the definition gave numbers there, and a key without a cause excused every other tool's."""
        got = committed("flow_betweenness_capacity", {"definition": [4.0, 0.0, 6.0], "pyigraph": [2.0, 0.0, 4.0], "sna": [0.0, 0.0, -1.0]},
                        [(0, 1, 1.0), (1, 2, -2.0)], 3, tags=("weighted", "negative_weights"))
        self.assertEqual(got, {})

    def test_the_infinity_of_the_values_mod_11_is_known_and_no_other(self):
        """O1 for assortativity_values_networkx, whose values are (7 v) % 11: the key asked for the values (7 v) % 5."""
        name = "assortativity_values_networkx--networkx--b293f0a3"
        for right, tool, want in ((NAN, -math.inf, "known"), (NAN, math.inf, "unknown"), (NAN, 0.0, "unknown"), (0.5, -math.inf, "unknown")):
            self.assertEqual(self.case(name, {"definition": [right], "networkx": [tool]}), want, (right, tool))
        # nodes 0 and 5: one value mod 5, two mod 11, so the coefficient is a number
        got = committed("assortativity_values_networkx", {"definition": [NAN], "networkx": [math.inf]},
                        [(0, 1, 1.0), (5, 2, 1.0), (5, 3, 1.0)], 6, directed=True)
        self.assertEqual(set(got.values()), {"unknown"})

    def test_a_negative_loop_out_of_reach_is_known_and_one_in_reach_is_not(self):
        """O39: NetworkX's mark of a negative cycle (nan) against the distances from node 0."""
        name, far = "paths_goldberg_radzik_potential--networkx--3c717642", [0.0] + [math.inf] * 10
        self.assertEqual(self.case(name, {"definition": far, "networkx": [NAN]}), "known")
        self.assertEqual(self.case(name, {"definition": far, "networkx": [0.0]}), "unknown")
        self.assertEqual(self.case(name, {"definition": [0.0, 1.0] + far[2:], "networkx": [NAN]}), "unknown")
        for edges in ([(0, 1, 5.0), (2, 2, 3.0)], [(0, 1, 5.0), (1, 1, -2.0)], [(0, 1, 5.0), (2, 1, -2.0)]):
            got = committed("paths_goldberg_radzik_potential", {"definition": [0.0, 4.0, math.inf], "networkx": [NAN]}, edges, 3,
                            directed=True, tags=["loops"])
            self.assertEqual(set(got.values()), {"unknown"}, edges)
        got = committed("paths_goldberg_radzik_potential", {"definition": [0.0, 4.0, math.inf], "networkx": [NAN]},
                        [(0, 1, 5.0), (2, 2, -3.0)], 3, directed=True, tags=["loops"])
        self.assertEqual(set(got.values()), {"known"})

    def test_a_path_listed_again_is_known_as_the_count_the_graph_gives(self):
        """O16: nodes 0, 2 and 4 joined by edges of length 0."""
        name, right, listed = "paths_count_weighted--networkx--b1f3a2e2", [1.0, 1.0, 2.0, 3.0, 2.0], [3.0, 3.0, 3.0, 6.0, 3.0]
        self.assertEqual(self.case(name, {"definition": right, "networkx": listed}), "known")
        for d, nx in ((right, [3.0, 3.0, 3.0, 5.0, 3.0]), ([1.0, 1.0, 2.0, 2.0, 2.0], listed), (right, [2.0] * 5)):
            self.assertEqual(self.case(name, {"definition": d, "networkx": nx}), "unknown", (d, nx))

    def test_no_arborescence_from_networkx_is_known_where_a_branching_ties(self):
        """O22: NetworkX raises (NA). On four nodes the arborescence 2 -> 1 -> 3 -> 0 of weight 3 is the only one."""
        for name, w in (("tree_max_arborescence--networkx--3456f5c3", 3.0), ("tree_min_arborescence--networkx--7efc3879", 15.0)):
            self.assertEqual(self.case(name, {"definition": [w], "networkx": [NAN]}), "known")
            for d, nx in ((w, -1.0), (w, w + 1), (NAN, w)):
                self.assertEqual(self.case(name, {"definition": [d], "networkx": [nx]}), "unknown", (d, nx))
        for entry in ("tree_min_arborescence", "tree_max_arborescence"):      # a path: no branching of fewer arcs ties
            got = committed(entry, {"definition": [3.0], "networkx": [NAN]}, [(0, 1, 1.0), (1, 2, 2.0)], 3, directed=True)
            self.assertEqual(set(got.values()), {"unknown"})

    def test_the_digits_a_shift_of_the_weights_costs(self):
        """O41: weights from 1.6e-5 to 8.4e5, so a weight carried through the shift is known to some 1e-10."""
        name, right = "tree_min_arborescence--networkx--edac07fd", 0.0076926781
        for tool, want in ((0.007692678365856409, "known"), (right + 1e-7, "unknown"), (right * 1.01, "unknown"), (0.0, "unknown")):
            self.assertEqual(self.case(name, {"definition": [right], "networkx": [tool]}), want, tool)
        for entry in ("tree_min_arborescence", "tree_max_arborescence", "tree_minimal_branching"):
            for top, want in ((1e12, "known"), (1e3, "unknown")):
                got = committed(entry, {"definition": [top + 0.001], "networkx": [top + 0.0009765625]},
                                [(0, 1, 0.001), (1, 2, top)], 3, directed=True)
                self.assertLessEqual(set(got.values()), {want}, (entry, top))      # at 1e12 the sums agree
            for reading, want in ((0.0009765625, "known"), (0.00098, "unknown")):       # the entry held to a reading must meet it
                held = entry == "tree_minimal_branching"
                got = committed(entry, {"definition": [0.001], "networkx": [0.0009765625]}, [(0, 1, 0.001), (0, 1, 1e12)], 2, directed=True,
                                named={f"{entry}_as_networkx": {"definition": [reading]}} if held else None)
                # the greatest of the two arcs is 1e12: 0.001 is nobody's value there
                self.assertEqual(set(got.values()), {want if held else "unknown" if entry == "tree_max_arborescence" else "known"}, entry)
        import networkx as nx
        sys.path[:0] = [str(ROOT / "harness"), str(ROOT / "harness" / "oracles")]
        import readings_definition_oracle as readings
        rng = random.Random(4)
        for _ in range(200):       # the reading is NetworkX's own value
            n = rng.randint(2, 7)
            arcs = [(a, b, 10 ** rng.uniform(-5, 6)) for a in range(n) for b in range(n) if a != b and rng.random() < 0.5]
            if not arcs:
                continue
            g = nx.MultiDiGraph()
            g.add_nodes_from(range(n))
            g.add_weighted_edges_from(arcs)
            tool = nx.algorithms.tree.branchings.minimal_branching(g).size(weight="weight")
            fx = SimpleNamespace(n=n, src=[a for a, _b, _w in arcs], tgt=[b for _a, b, _w in arcs], weights=[w for *_e, w in arcs])
            read = readings.networkx_minimal_branching(fx, {})[0]
            self.assertLessEqual(abs(read - tool), 1e-12 * max(1.0, tool), arcs)

    def test_no_number_beside_a_contact_without_strength(self):
        """C22: node 2 is tied to 0 and 4 with weight 0 alone, so python-igraph has no number at 0 and 4."""
        name, right = "constraint_weighted--pyigraph--b1f3a2e2", [5 / 9, 0.625, NAN, 29 / 49, 17 / 32]
        for d, ig, want in ((right, [NAN, 0.625, NAN, 29 / 49, NAN], "known"), (right, [NAN, 0.625, NAN, 29 / 49, 17 / 32], "unknown"),
                            (right, [NAN, NAN, NAN, 29 / 49, NAN], "unknown"), (right, [NAN, 0.625, 0.0, 29 / 49, NAN], "unknown"),
                            (right, [NAN, 0.7, NAN, 29 / 49, NAN], "unknown"), ([0.0] * 5, [NAN, 0.625, NAN, 29 / 49, NAN], "unknown"),
                            ([NAN, *right[1:]], [NAN, 0.625, NAN, 29 / 49, NAN], "unknown")):
            self.assertEqual(self.case(name, {"definition": d, "pyigraph": ig}), want, ig)

    def test_the_root_of_the_rounding_on_a_defective_eigenvalue(self):
        """H17: the loops at 28 and 26 both have root 1, and a path leads from the first to the second. The vector of the
        root 1 + d is d / (1 + d)^k on the k-th node of the path and 1 at node 26, and is exact but for d^2 at node 28."""
        name = "eigenvector--pyigraph--8710e63c"
        path = [28, 4, 25, 8, 2, 9, 0, 22, 21, 16, 15, 10, 20, 30, 6, 18, 29, 7]
        right = [1.0 if v in (5, 24, 26) else 0.0 for v in range(31)]

        def moved(d, extra=()):
            x = [0.0] * 31
            for k, v in enumerate(path):
                x[v] = d * (1 + d) ** (len(path) - k - 1)
            x[26], x[5], x[24] = 1.0, 1 / (1 + d), 1 / (1 + d) ** 2
            for v, y in extra:
                x[v] += y
            return x
        for tool, want in ((moved(3.7e-8), "known"), (moved(1e-7), "unknown"), (moved(3.7e-8, [(11, 1e-9)]), "unknown"),
                           (moved(3.7e-8, [(28, 1e-9)]), "unknown"), ([1.0] * 31, "unknown")):
            self.assertEqual(self.case(name, {"definition": right, "pyigraph": tool}), want, tool)
        got = committed("eigenvector", {"definition": [0.0, 1.0, 0.0], "pyigraph": [3e-8, 1.0, 0.0]},      # roots 1 and 2
                        [(0, 0, 1.0), (1, 1, 1.0), (1, 1, 1.0), (0, 1, 1.0), (1, 2, 1.0)], 3, directed=True,
                        tags=["not_strongly_connected", "loops"])
        self.assertEqual(set(got.values()), {"unknown"})

    def test_the_residue_of_an_iteration_is_no_score(self):
        """O31: hubs 1, 5 and 6 of eight nodes; graphblas-algorithms' iteration leaves 3.4e-13 on two others, and scikit-network
        returns the residue of the clipped vector."""
        edges = triage.weighted_edges("from,to,weight\n4,3,1.992439\n6,7,0.419253\n7,4,1.00382\n2,5,1.562563\n6,0,0.435185\n"
                                      "5,0,4.365387\n6,6,3.825019\n5,6,4.093441\n4,2,0.53357\n1,7,4.890827\n2,3,0.132648\n"
                                      "3,4,1.943725\n")
        tags = ["fractional_weights", "loops", "not_strongly_connected", "onemode", "unsorted_edges", "weighted"]
        hubs = [0.0, 0.1339745962155, 3.4e-13, 0.0, 3.4e-13, 0.3660254037842, 0.5, 0.0]
        for sk, want in (([0.0, 0.0, 0.5, 0.0, 0.25, 0.0, 0.0, 0.25], "known"),
                         ([0.0, 0.0, 0.5, 0.0, 0.0, 0.0, 0.0, 0.5], "unknown"),      # of two signs the one more entries have: 3
                         ([0.0, 0.2, 0.3, 0.0, 0.0, 0.0, 0.0, 0.5], "unknown"),
                         ([0.0, 0.0, 0.5, 0.0, 0.0, 0.0, 0.0, 0.0], "unknown")):
            got = committed("hits_hubs_networkx", {"definition": [x if x > 1e-9 else 0.0 for x in hubs], "graphblas": hubs,
                                                   "sknetwork": sk}, edges, 8, directed=True, tags=tags)
            self.assertEqual(set(got.values()), {want}, sk)

    def test_a_lost_edge_that_parts_the_network_is_known_as_nan_where_it_does(self):
        """O6: without the edge 0-2 of weight 0, nodes 1 and 2 are apart for node 0, and nodes 0 and 1 are not for node 2."""
        name, right = "cx_cbc--networkx--b7f0c59e", [1.0, 0.1411224421177312, 0.1411224421177312]
        self.assertEqual(self.case(name, {"definition": right, "networkx": [NAN, NAN, 0.0]}), "known")
        for d, nx in ((right, [NAN] * 3), (right, [0.0, NAN, 0.0]), ([0.5, *right[1:]], [NAN, NAN, 0.0])):
            self.assertEqual(self.case(name, {"definition": d, "networkx": nx}), "unknown", (d, nx))

    def test_the_lost_edge_of_a_long_tree_is_known_without_a_third_tool(self):
        """A star of ten and a path of nine more, the edge 0-2 of weight 0: two exponentials subtracted are 2e-9 off there."""
        ties = [(0, i) for i in range(1, 11)] + [(i, i + 1) for i in range(10, 19)]
        edges = [(a, b, float((a, b) != (0, 2))) for a, b in ties]
        right = causes._communicability_betweenness(causes.Case(20, edges, False, [], []))
        self.assertGreater(max(abs(x - y) for x, y in zip(right, causes._communicability(20, ties))), 1e-9)
        lost = [NAN] * 2 + [causes._communicability(20, [e for e in ties if e != (0, 2)])[2]] + [NAN] * 17
        for d, nx, want in ((right, lost, "known"), ([right[0] + 1e-8, *right[1:]], lost, "unknown"), (right, [NAN] * 20, "unknown"),
                            (right, [0.5, *lost[1:]], "unknown")):
            got = committed("cx_cbc", {"definition": d, "networkx": nx}, edges, 20, tags=["zero_weights", "weighted"])
            self.assertEqual(set(got.values()), {want})

    def test_a_subset_with_no_number_is_known_as_an_infinity_too(self):
        edges = [(0, 2, 1.0), (4, 2, 1.0), (4, 6, 1.0)]        # out-degrees 1, 2, 2 and in-degrees 2, 2, 1
        # every arc between even nodes ends at node 0; the arc 8 -> 1 gives node 8 another out-degree
        one = [(0, 0, 1.0), (9, 0, 1.0), (8, 0, 1.0), (12, 0, 1.0), (2, 0, 1.0), (1, 0, 1.0), (8, 1, 1.0), (4, 0, 1.0), (10, 0, 1.0)]
        for e, n, x, y, want in ((one, 16, 0.327, -math.inf, "known"), (one, 16, 0.327, math.inf, "unknown"),
                                 (one, 16, NAN, -math.inf, "unknown"), (edges, 7, NAN, -math.inf, "unknown")):
            x = causes._correlation(causes._even_pairs(causes.Case(n, e, True, [], []))) if x == x else x
            got = committed("assort_degree_subset", {"definition": [x], "networkx": [y]}, e, n, directed=True,
                            tags=["directed"], named={"assort_degree_subset_both_ends": {"definition": [NAN]}})
            self.assertEqual(set(got.values()), {want})

    def test_a_network_joined_by_a_weight_of_0_is_known_only_where_the_definition_has_no_value(self):
        d = ROOT / "fuzz" / "cases" / "cx_kemeny_weighted--networkx--de0d6d70"
        cut = triage.weighted_edges((d / "edges.csv").read_text())
        kept = [(u, v, w or 1.0) for u, v, w in cut] + [(0, 3, 0.0)]      # a weight of 0 that joins nobody
        for entry, tool, n in (("cx_kemeny_weighted", math.inf, 1), ("cx_cfc_weighted", 1.5e-16, 9),
                               ("cx_second_order_weighted", 8.05e8, 9)):
            for edges, right, want in ((cut, NAN, "known"), (cut, 2.5, "unknown"), (kept, NAN, "unknown")):
                got = committed(entry, {"definition": [right] * n, "networkx": [tool] * n}, edges, 9,
                                tags=("weighted", "zero_weights"))
                self.assertEqual(set(got.values()), {want}, (entry, right))

    def test_no_o1_key_leans_on_a_tag(self):
        keys = [r for rs in triage.load_known().values() for r in rs if r["group"] == "O1"]
        self.assertEqual(len(keys), 6)
        for r in keys:
            self.assertNotIn("when", r)
            self.assertTrue(all(c.endswith("_variance_zero") for c in triage.cause_names(r)) and triage.cause_names(r))

    def test_lost_ties(self):
        # lengths 2 + 2 = 4 add exactly: a tie, and none is lost
        self.assertFalse(triage.cmod._lost_ties(3, False, ((0, 1, 0.5), (1, 2, 0.5), (0, 2, 0.25))))
        # whole numbers: 1 + 1 + 1/3 and 1/3 + 1 + 1 are one length, two sums in double precision
        ring = [(0, 1, 1.0), (1, 2, 1.0), (2, 3, 3.0), (0, 4, 3.0), (4, 5, 1.0), (5, 3, 1.0)]
        self.assertTrue(triage.cmod._lost_ties(6, False, tuple(ring)))
        # unequal lengths, no tie at all
        self.assertFalse(triage.cmod._lost_ties(12, False, tuple(self.PATH)))

    def test_communicability_betweenness_is_held_to_its_rounding_bound(self):
        """O9: the key's bound was the gap of the last run (5.3, then 16). On 12 nodes the exponential
        determines the value; on 106 the walk counts of distant pairs are far below its rounding."""
        def ring(n):
            return [(i, (i + 1) % n, 1.0) for i in range(n)]
        for tool in ("networkx", "centiserve"):
            for wrong in (0.25, NAN):
                st = committed("cx_cbc", {"definition": [0.24002187524565347] * 12, tool: [wrong] * 12}, ring(12), 12)
                self.assertEqual(set(st.values()), {"unknown"}, (tool, wrong))
            for wild in (-15.4, NAN):
                right = causes._communicability_betweenness(causes.Case(106, ring(106), False, [], []))
                self.assertAlmostEqual(right[0], 0.24778108881921526, 13)
                st = committed("cx_cbc", {"definition": right, tool: [wild] * 106}, ring(106), 106)
                self.assertEqual(set(st.values()), {"known"}, (tool, wild))
        # NetworkX measured 9.1e-14 and 1.2e-9 from the exact value
        self.assertTrue(9.1e-14 < triage.cmod.communicability_rounding(20, False, ring(20)) < 1e-7)
        self.assertTrue(1.2e-9 < triage.cmod.communicability_rounding(32, False, ring(32)) < 1)
        self.assertEqual(triage.cmod.communicability_rounding(500, False, ring(500)), float("inf"))
        self.assertEqual(triage.cmod.communicability_rounding(4, False, [(1, 1, 1.0)], 2.0), 0.0)       # loops alone

    def test_a_key_with_an_unknown_cause_is_refused(self):
        for more in ('cause = "weather"\n', 'same_as = "definition"\n'):
            with self.assertRaises(ValueError):
                Scope().load(more + 'within = {abs = 1e-9}\n')


class CausesOfSeed20261230929(unittest.TestCase):
    ARC = [(0, 1, 3.0), (0, 2, 6.0), (2, 1, 1e16)]

    def test_a_distance_kept_from_one(self):
        # strengths: the arc of 1e16 is 1e-16 long, and 1 + 1e-16 is 1
        nan = math.nan

        def holds(t, o):
            return causes.holds("closeness_from_one_strength", 3, self.ARC, True, [(x,) for x in t], [(x,) for x in o])
        self.assertTrue(holds([6.0, nan, nan], [6.0, nan, 1e16]))
        for t, o in (([6.0, nan, 0.0], [6.0, nan, 1e16]), ([5.0, nan, nan], [6.0, nan, 1e16]), ([6.0, nan, nan], [6.0, nan, 1.0])):
            self.assertFalse(holds(t, o), (t, o))

    def test_a_cell_two_terms_of_1e16_leave(self):
        right = [0, 3 - 9 * (1e16 + 3) / (1e16 + 9), 0, 0, 0, 0, 0, 5.999999999999995, -6 * 1e16 / (1e16 + 9)]

        def holds(x, y):
            t, o = list(right), list(right)
            t[7], o[7] = x, y
            return causes.holds("modularity_in_doubles", 3, self.ARC, True, [(v,) for v in t], [(v,) for v in o], 2e-12, 2e-12)
        self.assertTrue(holds(4.0, 5.999999999999995))
        self.assertTrue(holds(4.0, 6.0))
        for x in (0.0, 5.0, -6.0, 1e16):
            self.assertFalse(holds(x, 5.999999999999995), x)

    def test_two_divisions_of_the_best_quality(self):
        # by hand: 8 edges; all 7 nodes in one group 8 - 49/20, the groups 0 to 4 and 5, 6 with 7 edges 7 - 29/20: 5.55 of 8
        edges = [(0, 1, 1.0), (0, 2, 1.0), (0, 3, 1.0), (0, 4, 1.0), (1, 2, 1.0), (1, 5, 1.0), (3, 4, 1.0), (5, 6, 1.0)]
        q = 5.55 / 8
        some, few = [(q, 2.0)] * 3 + [(q, 1.0)] * 2, [(q, 2.0)] * 5
        self.assertTrue(causes.holds("one_best_quality", 7, edges, False, some, few))
        for bad in ([(q - 0.01, 2.0)] + few[1:], [(q, 3.0)] + few[1:], some + few):
            self.assertFalse(causes.holds("one_best_quality", 7, edges, False, some, bad), bad)
        self.assertFalse(causes.holds("one_best_quality", 7, edges, False, few, few))
        # a mean that rounding alone lowers is no shorter search
        low = [(q - 1e-16, 2.0)] + few[1:]
        self.assertFalse(causes.holds("one_iteration_of_leiden", 7, edges, False, low, some))

    def test_potentials_round_with_the_largest_resistance(self):
        path = [(i, i + 1, 5.0) for i in range(117)]
        self.assertAlmostEqual(causes.derived("potential_digits", 118, path, False) / (11.8 * 2.0 ** -53 * 117), 1.0, places=6)
        self.assertEqual(causes.derived("potential_digits", 118, path[1:], False), 0.0)      # not connected
        self.assertAlmostEqual(causes.derived("potential_digits_pairs", 118, path, False)
                               / causes.derived("potential_digits", 118, path, False), 118 * 117 / 2, places=6)

    def test_a_key_whose_reading_is_missing_is_named(self):
        known = {("e", "x"): [{"same_as": "definition/e_as_x"}], ("e", "y"): [{}]}
        self.assertEqual(triage.unread(known, "e", ("definition", "x"), lambda _n: None), ["definition/e_as_x"])
        self.assertEqual(triage.unread(known, "e", ("definition", "x"), lambda _n: [1.0]), [])
        self.assertEqual(triage.unread(known, "e", ("definition", "y"), lambda _n: None), [])


class AsDeclared(unittest.TestCase):
    """A disagreement on a tagged graph is documented only as the block's `expect` declares."""

    def status(self, x, expect=None, extra=None, y=(9.0, 2.0)):
        block = {"call": "-", "differs_when": ["weighted"]}
        if expect is not None:
            block["expect"] = expect
        manifest = {"e": {"tolerance": {"rel": 1e-12, "abs": 0.0},
                          "oracles": dict({"definition": {"call": "-"}, "x": block}, **(extra or {}))}}
        values = {"definition": [1.0, 2.0], "x": x}
        if extra:
            values["y"] = list(y)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "graphs" / "g").mkdir(parents=True)
            (root / "graphs" / "g" / "meta.json").write_text(json.dumps(
                {"n": 2, "directed": False, "weighted": True, "tags": ["weighted"]}))
            (root / "graphs" / "g" / "edges.csv").write_text("from,to,weight\n0,1,1.0\n")
            for o, v in values.items():
                d = root / "values" / o / "g"
                d.mkdir(parents=True)
                (d / "e.csv").write_text("value\n" + "".join(f"{v_!r}\n" for v_ in v))
            res = triage.triage(root, manifest, {})
        return {(r["a"], r["b"]): (r["outcome"], r["status"], r["detail"]) for r in res["rows"]}

    WITNESS = {"y": {"call": "-"}}      # a third side, undeclared, that says what the definition says

    def test_without_an_expect_any_difference_is_documented(self):
        self.assertEqual(self.status([5.0, 2.0], None, self.WITNESS, (1.0, 2.0))[("definition", "x")][0], "documented")

    def test_the_declared_difference_is_documented(self):
        self.assertEqual(self.status([2.0, 4.0], [{"scale": 2}])[("definition", "x")][0], "documented")
        self.assertEqual(self.status([0.0, 2.0], [{"values": {"is": [0], "at": [0]}}], self.WITNESS, (1.0, 2.0))[("definition", "x")][0],
                         "documented")

    def test_planted_wrong_value_under_the_tag_is_not_documented(self):
        oc, st, detail = self.status([2.0, 4.5], [{"scale": 2}])[("definition", "x")]
        self.assertEqual((oc, st), ("differs", "unknown"))
        self.assertIn("not the declared difference", detail)

    def test_a_marker_in_place_of_a_list(self):
        """`instead`: the tool's -1 where the definition gives a list, and no other output."""
        self.assertEqual(self.status([-1.0], [{"instead": [-1]}], self.WITNESS, (1.0, 2.0))[("definition", "x")][0], "documented")
        for wrong in ([1.0], [-1.0, -1.0], [1.0, -1.0], [1.0, 2.0, -1.0]):
            self.assertEqual(self.status(wrong, [{"instead": [-1]}])[("definition", "x")][0], "differs", wrong)

    def test_same_as_reads_the_named_oracle_on_the_graph(self):
        y = {"y": {"call": "-", "differs_when": ["weighted"]}}
        self.assertEqual(self.status([9.0, 2.0], [{"same_as": "y"}], y)[("definition", "x")][0], "other_unjudged")
        self.assertEqual(self.status([8.0, 2.0], [{"same_as": "y"}], y)[("definition", "x")][0], "differs")

    def test_same_as_with_another_number_of_rows(self):
        """A subset of another length equals the reading of the same length, and no other vector does."""
        spec = {"tolerance": {"rel": 0.0, "abs": 0.0}}
        tool = {"differs_when": ["loops"], "expect": [{"same_as": "definition/e_as_x"}]}
        for mine, named, want in (([0.0, 1.0, 2.0], [0.0, 1.0, 2.0], True), ([], [], True),
                                  ([0.0, 1.0, 2.0], [0.0, 1.0, 3.0], False), ([], [0.0], False)):
            sides = ("definition", {}, [2.0]), ("x", tool, mine)
            for a, b in (sides, sides[::-1]):
                got = triage.as_declared(spec, a, b, "g", {"loops"}, 0.0, 0.0, lambda _n, v=named: v)
                self.assertEqual(got[0], want, (mine, named, a[0]))

    def test_same_as_holds_for_a_list_of_another_length(self):
        """A node set of another size than the entry's: equal to the named output or not."""
        for named, want in (([9.0, 2.0, 3.0], "other_unjudged"), ([9.0, 2.0, 4.0], "differs"),
                            ([9.0, 2.0], "differs")):
            y = {"y": {"call": "-", "differs_when": ["weighted"]}}
            got = self.status([9.0, 2.0, 3.0], [{"same_as": "y"}], y, named)[("definition", "x")][0]
            self.assertEqual(got, want, named)


    def test_a_reading_that_is_not_at_hand_is_named_and_documents_nothing(self):
        """The planted value is wrong by any reading; nobody can say so without the reading, and the outcome says that."""
        oc, _st, detail = self.status([0.123, 0.123], [{"same_as": "definition/e_as_x"}])[("definition", "x")]
        self.assertEqual(oc, "untested")
        self.assertIn("definition/e_as_x", detail)
        # a form that holds without it, and one that no reading could mend
        self.assertEqual(self.status([2.0, 4.0], [{"same_as": "definition/e_as_x"}, {"scale": 2}])[("definition", "x")][0], "documented")

    def test_the_other_side_of_a_declared_difference_is_judged(self):
        """The tool gives its constant whatever the definition says; only a third side can tell a wrong definition."""
        fill = [{"values": {"is": [0], "at": [0]}}]
        for right, third, want in (((1.0, 2.0), None, "other_unjudged"), ((1.0, 2.0), (1.0, 2.0), "documented"),
                                   ((1.0, 2.0), (1.5, 2.0), "other_unjudged")):
            got = self.status([0.0, 2.0], fill, self.WITNESS if third else None, third or ())
            self.assertEqual(got[("definition", "x")][0], want, (right, third))
            self.assertIn("definition", got[("definition", "x")][2])
        # where the tool has the definition's value but for its constant, nothing more is open
        self.assertNotIn(("definition", "x"), self.status([1.0, 2.0], fill))
        # a form that reads the other side judges it: twice a wrong value is not the tool's
        self.assertEqual(self.status([2.0, 4.4], [{"scale": 2}])[("definition", "x")][0], "differs")


class OneSided(unittest.TestCase):
    """A pair with a one-sided side is ordered: it is a `bound` only where some answer satisfies both."""

    def outcome(self, a, b, heuristic, rng=(0.0, 9.0), tags=()):
        spec = {"tolerance": {"rel": 1e-9, "abs": 0}, "oracles": {"definition": {}, "x": heuristic}}
        return triage.pair_outcome(spec, {}, heuristic, a, b, "g", set(tags), "definition", "x", rng=lambda: rng)[0]

    def test_ordered(self):
        low = {"compare": "ge"}             # the tool's search: an answer is at least this
        self.assertEqual(self.outcome([5.0], [4.0], low), "bound")
        for a, b in (([3.9], [4.0]), ([NAN], [4.0]), ([5.0], [NAN]), ([5.0], [-1.0]), ([99.0], [4.0]), ([5.0, 1.0], [4.0])):
            self.assertEqual(self.outcome(a, b, low), "differs", (a, b))

    def test_inside_the_bound_a_result_is_still_held_to_what_its_rule_says(self):
        """The prover's rule of a search's result (runner/words.py one_sided) is asked of each one-sided side that the limits let pass."""
        low = {"compare": "ge"}
        spec = {"tolerance": {"rel": 1e-9, "abs": 0}, "oracles": {"y": low, "x": low}}
        asked = []

        def prove(_name):
            return None
        prove.one_sided = lambda side: asked.append(side) or ("a quality of no groups" if side == "x" else None)
        got = triage.pair_outcome(spec, low, low, [5.0], [4.0], "g", set(), "y", "x", rng=lambda: (0.0, 9.0), prove=prove)
        self.assertEqual((got[0], got[1], asked), ("differs", "x gives a quality of no groups", ["y", "x"]))
        prove.one_sided = lambda side: None
        self.assertEqual(triage.pair_outcome(spec, low, low, [5.0], [4.0], "g", set(), "y", "x", rng=lambda: (0.0, 9.0), prove=prove)[0], "bound")
        asked.clear()                   # the definition's side has its value proven: only the search's is asked
        prove.one_sided = lambda side: asked.append(side)
        triage.pair_outcome({**spec, "oracles": {"definition": {}, "x": low}}, {}, low, [5.0], [4.0], "g", set(), "definition", "x",
                            rng=lambda: (0.0, 9.0), prove=prove)
        self.assertEqual(asked, ["x"])

    def test_words_never_let_a_value_pass_a_limit(self):
        self.assertEqual(self.outcome([3.0], [4.0], {"compare": "ge", "differs_when": ["loops"]}, tags=("loops",)), "differs")
        self.assertEqual(self.outcome([3.0], [4.0], {"compare": "ge", "differs_when": ["loops"], "expect": [{"values": {"is": [4], "at": [0]}}]},
                                      tags=("loops",)), "documented")


class DeclaredDistance(unittest.TestCase):
    """A `within` as wide as a tenth of the value is no test of it: the rule of the side's answer is asked (runner/words.py)."""

    def test_the_end_of_greedy_mergers(self):
        """A path of four nodes: two pairs, 1/6, whichever merger is first; 0.17 is the modularity of no groups."""
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "edges.csv").write_text("from,to\n0,1\n1,2\n2,3\n")
            meta = {"n": 4, "directed": False, "weighted": False}
            tool = {"differs_when": ["ties"], "expect": [{"within": {"rel": 0, "abs": 0.4}}]}
            for mine, want in ((1 / 6, True), (0.17, False)):
                prove = triage.prover(Path(tmp), meta, {}, {}, {"networkx": [mine]}, "values", "fast_greedy")
                got = triage.as_declared({"params": {}}, ("definition", {}, [0.1]), ("networkx", tool, [mine]), "g", {"ties"}, 0.0, 0.0,
                                         prove=prove)
                self.assertIs(got[0], want, got)


class DeclaredProperty(unittest.TestCase):
    """`property`: the check of the runner decides on the tool's own answer, on the graph."""

    def test_a_colouring(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "edges.csv").write_text("from,to\n0,1\n1,2\n")
            meta = {"n": 3, "directed": False, "weighted": False}
            spec = {"params": {}, "oracles": {}}
            tool = {"differs_when": ["ties"], "expect": [{"property": "greedy_color_valid"}]}
            for mine, want in (([0.0, 1.0, 0.0], True), ([0.0, 0.0, 1.0], False)):
                prove = triage.prover(Path(tmp), meta, {}, {}, {"x": mine}, "values")
                got = triage.as_declared(spec, ("definition", {}, [1.0, 0.0, 1.0]), ("x", tool, mine), "g", {"ties"}, 0.0, 0.0,
                                         prove=prove)
                self.assertIs(got[0], want, got)
            got = triage.as_declared(spec, ("definition", {}, [1.0, 0.0, 1.0]), ("x", tool, [0.0, 0.0, 1.0]), "g", {"ties"}, 0.0, 0.0)
            self.assertIsNone(got[0])       # without the graph nothing is decided


class ReadingWithoutValue(unittest.TestCase):
    """JGraphT's transitivity where two joined nodes have equally many edges (finding F172): the reading has no value there, the values
    that the tool can have are listed (runner/words.py), and the definition is judged by itself."""

    def test_what_the_tool_can_give_is_documented_and_all_else_differs(self):
        edges = [(1, 0), (2, 0), (2, 0), (2, 1), (3, 1), (4, 0), (4, 0), (4, 0), (4, 2), (4, 2), (4, 2)]
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "edges.csv").write_text("from,to\n" + "".join(f"{a},{b}\n" for a, b in edges))
            meta = {"n": 65, "directed": False, "weighted": False}
            tool = {"differs_when": ["multi_edges"], "expect": [{"same_as": "definition/transitivity_as_jgrapht"}]}
            spec = {"entry": "transitivity", "params": {"fn": "transitivity"}, "oracles": {"definition": {}, "jgrapht": tool}}

            def judged(x, own=True):
                prove = triage.prover(Path(tmp), meta, {}, {"entry": "transitivity"}, {"jgrapht": [x]}, "values", "transitivity")
                if not own:
                    del prove.own
                return triage.as_declared(spec, ("definition", {}, [0.6]), ("jgrapht", tool, [x]), "g", {"multi_edges"}, 1e-14, 0.0,
                                          named=lambda _name: None, prove=prove)
            self.assertEqual([judged(x)[0] for x in (0.4375, 0.625, 0.5, 1.25)], [True, True, False, False])
            self.assertIn("2 values are possible", judged(0.5)[1])
            self.assertIsNone(judged(0.5, own=False)[0])            # without the rule nothing is decided


class WhenAgainstChanged(unittest.TestCase):
    def test_when(self):
        key = dict(KEY, when=["zero_weights"])
        self.assertEqual(run({"x": [1.0], "y": [2.0]}, [key]), {("x", "y"): "unknown"})
        self.assertEqual(run({"x": [1.0], "y": [2.0]}, [key], tags=("zero_weights",)), {("x", "y"): "known"})

    def test_against(self):
        key = dict(KEY, against=["definition"])
        self.assertEqual(run({"x": [1.0], "y": [2.0]}, [key]), {("x", "y"): "unknown"})

    def test_contradicted_when_the_definition_sides_with_the_blamed_tool(self):
        st = run({"definition": [1.0], "x": [1.0], "y": [2.0]}, [KEY])
        self.assertEqual(st[("x", "y")], "changed")

    def test_any_side_key_is_never_contradicted(self):
        st = run({"definition": [1.0], "x": [1.0], "y": [2.0]}, [KEY, dict(KEY, tool="*", when=["weighted"])])
        self.assertEqual(st[("x", "y")], "known")



class CasesNameASide(unittest.TestCase):
    """A saved case names a side of its entry or `*`: with any other word it fails every night as not reproduced."""

    @staticmethod
    def strangers(cases: Path, manifest: dict) -> list[str]:
        read = {d.parent.name: json.loads(d.read_text()) for d in sorted(cases.glob("*/case.json"))}
        return [f"{name}: {c['tool']}" for name, c in read.items() if c["tool"] not in ("*", *manifest[c["entry"]]["oracles"])]

    def test_the_saved_cases(self):
        self.assertEqual(self.strangers(ROOT / "fuzz" / "cases", triage.load_manifest(ROOT / "harness" / "manifest")), [])

    def test_a_planted_word(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name, tool in (("a", "any"), ("b", "*"), ("c", "x")):
                (Path(tmp) / name).mkdir()
                (Path(tmp) / name / "case.json").write_text(json.dumps({"entry": "e", "tool": tool}))
            self.assertEqual(self.strangers(Path(tmp), {"e": {"oracles": {"x": {}}}}), ["a: any"])


class CaseOfADeclaredKey(unittest.TestCase):
    """A case passes when its tool still differs there and the tool's own manifest block
    documents it (a key that the manifest declares too, as scripts/known_bugs.py asks), and
    fails when the documentation is the other side's or the tool agrees."""

    def case(self, values, blocks, wrote=None, **extra):
        manifest = {"e": {"tolerance": {"rel": 1e-12, "abs": 0.0},
                          "oracles": {o: dict({"call": "-"}, **b) for o, b in blocks.items()}}}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            g = root / "graphs" / "case-c"
            g.mkdir(parents=True)
            (g / "meta.json").write_text(json.dumps(
                {"n": 2, "directed": False, "weighted": True, "tags": ["zero_weights"]}))
            for o, v in values.items():
                d = root / "values" / o / "case-c"
                d.mkdir(parents=True)
                (d / "e.csv").write_text("value\n" + "".join(f"{x!r}\n" for x in v))
            cases = root / "cases" / "c"
            cases.mkdir(parents=True)
            (cases / "case.json").write_text(json.dumps(
                {"entry": "e", "tool": "x", "class": "oracle_bug", "group": "O0", **extra}))
            (g / "edges.csv").write_text("from,to,weight\n0,1,0.0\n")
            for o, v in (wrote or {}).items():
                (root / "values" / o).mkdir(parents=True, exist_ok=True)
                (root / "values" / o / "VERSION").write_text(v + "\n")
            saved, triage.CASES = triage.CASES, root / "cases"
            try:
                key = {"entry": "e", "tool": "x", "class": "oracle_bug", "group": "O0", "when": ["zero_weights"],
                       "within": {"abs": 2.0}}
                res = triage.triage(root, manifest, {("e", "x"): [key]})
            finally:
                triage.CASES = saved
        return [c["result"] for c in res["cases"]]

    def test_a_settled_case_holds_that_no_side_differs(self):
        how = {"settled": "the cause was removed"}
        self.assertEqual(self.case({"definition": [1.0], "x": [1.0]}, {"definition": {}, "x": {}}, **how),
                         ["settled: the cause was removed"])
        for values in ({"definition": [1.0], "x": [2.0]}, {"x": [1.0]}):
            res = self.case(values, {"definition": {}, "x": {}}, **how)
            self.assertTrue(res[0].startswith("not reproduced: settled"), res)
        off = {"undefined_when": ["zero_weights"], "undefined_reason": "r"}
        res = self.case({}, {"definition": off, "x": off}, **how)
        self.assertEqual(res, ["settled (no value on any side): the cause was removed"])

    def test_a_settled_case_whose_scripts_decline_for_its_reason(self):
        case = {"settled": "how", "declined": "no maximum"}
        both, why = {"definition": "notrun", "x": "notrun"}, "declined: no maximum: separated"
        self.assertEqual(triage.settled(case, [], both, dict.fromkeys(both, why)), "settled (no value on any side): how")
        for said in ({}, {"x": why}, {"x": why, "definition": "declined: more than 200 nodes"}, {"x": why, "definition": "refused: no maximum"}):
            self.assertTrue(triage.settled(case, [], both, said).startswith("not reproduced"), said)
        self.assertTrue(triage.settled({"settled": "how"}, [], both, dict.fromkeys(both, why)).startswith("not reproduced"))
        self.assertTrue(triage.settled(case, [], dict(both, x=[1.0]), dict.fromkeys(both, why)).startswith("not reproduced"))

    def test_documented_by_the_tool(self):
        self.assertEqual(self.case({"definition": [1.0], "x": [2.0]},
                                   {"definition": {}, "x": {"differs_when": ["zero_weights"]}}), ["reproduced"])

    def test_documented_by_the_other_side(self):
        res = self.case({"definition": [1.0], "x": [2.0]},
                        {"definition": {"differs_when": ["zero_weights"]}, "x": {}})
        self.assertTrue(res[0].startswith("not reproduced"), res)

    def test_tool_agrees(self):
        res = self.case({"definition": [1.0], "x": [1.0]},
                        {"definition": {}, "x": {"differs_when": ["zero_weights"]}})
        self.assertTrue(res[0].startswith("not reproduced"), res)

    def test_a_witness_must_differ_on_its_case(self):
        """A block that names the case graph as the witness of its tag declaration: the case's own
        line, and one line of class `witness`, which fails when the tool agrees there."""
        res = self.case({"definition": [1.0], "x": [2.0]},
                        {"definition": {}, "x": {"differs_when": ["zero_weights"], "witness": ["c"]}})
        self.assertEqual(res, ["reproduced", "reproduced"])
        res = self.case({"definition": [1.0], "x": [1.0]},
                        {"definition": {}, "x": {"differs_when": ["zero_weights"], "witness": ["c"]}})
        self.assertEqual(len(res), 2)
        self.assertTrue(res[1].startswith("not reproduced"), res)


    NR = {"not_runnable": "y rejects it", "value": {"e": [2.0]}, "versions": {"x": "x 1", "y": "y 1"}}
    UN = {"unstable": "it varies", "versions": {"x": "x 1"}}

    def plants(self, extra, values, versions, *said):
        res = self.case(values, {"definition": {}, "x": {}, "y": {}, "z": {}}, versions, **extra)[0]
        for s in said:
            self.assertIn(s, res)
        self.assertEqual(triage.passed({"result": res}), not res.startswith("not reproduced"))
        return res

    def test_not_runnable_holds_for_its_value_and_versions_only(self):
        ran = {"x": "x 1", "y": "y 1"}
        values = {"x": [2.0]}
        self.assertTrue(self.plants(dict(self.NR, versions={"x": "x 1"}), values, {"x": "x 1"}).startswith("not runnable:"))
        self.plants(dict(self.NR, versions={"x": "x 1"}), {"x": [2.5]}, {"x": "x 1"}, "not reproduced", "no longer gives")
        self.plants(dict(self.NR, versions={"x": "x 1"}), values, {"x": "x 2"}, "not reproduced", "measure it again")
        self.plants(dict(self.NR), values, {"x": "x 1"}, "not reproduced", "y 'absent'")
        self.plants(dict(self.NR), {"x": [2.0], "y": [2.0]}, ran, "not reproduced")

    def test_unstable_holds_while_no_other_pair_disagrees(self):
        good = {"definition": [1.0], "x": [1.0], "y": [1.0], "z": [1.0]}
        self.assertTrue(self.plants(self.UN, good, {"x": "x 1"}).startswith("unstable:"))
        self.plants(self.UN, good, {"x": "x 2"}, "not reproduced", "measure it again")
        self.plants(self.UN, dict(good, y=[5.0]), {"x": "x 1"}, "not reproduced", "does not explain")

    def test_an_excuse_without_its_measurement_is_refused(self):
        for bad in ({"unstable": "x"}, {"not_runnable": "x", "versions": {"x": "1"}}):
            with self.assertRaises(ValueError):
                self.case({"x": [1.0]}, {"x": {}}, None, **bad)


class KeptValues(unittest.TestCase):
    def test_only_what_the_cases_and_witnesses_ask_for_is_kept(self):
        """Run 51696132126: the values of every entry on every case graph stayed in memory to the end of the
        triage, over 5 GB for 199 cases, and the hosted machine was lost."""
        block = {"tolerance": {"rel": 0, "abs": 0}, "oracles": {"x": {"call": "-"}, "y": {"call": "-"}}}
        manifest = {k: dict(block) for k in ("e", "also", "seen", "other")}
        manifest["seen"] = dict(block, oracles={"x": {"call": "-", "differs_when": ["t"], "witness": ["w"]},
                                                "y": {"call": "-"}})
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for g in ("case-c", "case-w", "g"):
                (root / "graphs" / g).mkdir(parents=True)
                (root / "graphs" / g / "meta.json").write_text(json.dumps(
                    {"n": 2, "directed": False, "weighted": False, "tags": ["t"]}))
                (root / "graphs" / g / "edges.csv").write_text("from,to\n0,1\n")
                for o, v in (("x", 1), ("y", 2)):
                    (root / "values" / o / g).mkdir(parents=True)
                    for e in manifest:
                        (root / "values" / o / g / f"{e}.csv").write_text(f"value\n{v}\n")
            (root / "cases" / "c").mkdir(parents=True)
            (root / "cases" / "c" / "case.json").write_text(json.dumps(
                {"entry": "e", "also": ["also"], "tool": "x", "class": "oracle_bug", "group": "O0"}))
            saved, kept, check = triage.CASES, {}, triage.check_cases
            triage.CASES = root / "cases"
            triage.check_cases = lambda g, p, k, states, *a: kept.update(states) or check(g, p, k, states, *a)
            try:
                res = triage.triage(root, manifest, {})
            finally:
                triage.CASES, triage.check_cases = saved, check
        self.assertEqual(set(kept), {("case-c", "e"), ("case-c", "also"), ("case-w", "seen")})
        self.assertEqual({(c["case"], c["entry"]) for c in res["cases"]}, set(kept))
        self.assertTrue(all("values" in c["result"] or c["result"] == "reproduced" for c in res["cases"]), res["cases"])


class EveryStopLine(unittest.TestCase):
    def test_no_line_is_covered_by_another(self):
        """A line that another one covers wholly has no effect: were its size or its reason wrong, nothing would show it."""
        stops, _silent = triage.load_silences()

        def covers(b, a):
            return b is not a and b["script"] in (a["script"], "*") and b["when"] <= a["when"] and b["min_n"] <= a["min_n"] \
                and b["ties"] <= a["ties"] and b["output"].pattern == a["output"].pattern and (b["sometimes"] or not a["sometimes"]) \
                and all(not b[k] or a[k] and a[k] <= b[k] for k in ("slow", "of"))
        self.assertEqual([(a["script"], a["output"].pattern, a["min_n"]) for a in stops if any(covers(b, a) for b in stops)], [])


class Silence(unittest.TestCase):
    """The plant: a tool that wrote nothing on a graph, disagreeing with nobody."""

    def judge(self, values, ran, stops="", silent="", n=2, too_large=()):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for g in ("g", "h"):
                (root / "graphs" / g).mkdir(parents=True)
                (root / "graphs" / g / "meta.json").write_text(json.dumps(
                    {"n": n, "directed": False, "weighted": False, "tags": ["loops"]}))
                (root / "graphs" / g / "edges.csv").write_text("from,to\n0,0\n")
            for o, gs in values.items():
                for g in gs:
                    (root / "values" / o / g).mkdir(parents=True)
                    (root / "values" / o / g / "e.csv").write_text("value\n1.0\n")
                (root / "values" / o).mkdir(parents=True, exist_ok=True)
                (root / "values" / o / "VERSION").write_text("1\n")
            k = root / "known"
            k.mkdir()
            (k / "stops.tsv").write_text("\t".join(triage.STOP_COLS) + "\n" + stops)
            (k / "silent.tsv").write_text("\t".join(triage.SILENT_COLS) + "\n" + silent)
            man = {"e": {"oracles": {o: {"call": "-"} for o in values}}}
            res = triage.triage(root, man, {}, triage.load_silences(k), ran, too_large, {"e": "a"})
        self.wide = res["wide"]
        self.fails = triage.failing(res, {"unknown"})
        return ({(r["tool"], r["graph"]): (r["how"], r["status"]) for r in res["silent_rows"]},
                [r["status"] for r in res["stops"]], triage.summary(res))

    RAN = {"a_networkx_oracle.py": {}, "r_a.R": {}, "a_definition_oracle.py": {}}
    V = {"definition": ["g", "h"], "networkx": ["g"]}

    def test_a_line_under_whose_condition_the_tool_answers_is_a_problem(self):
        """networkx answers on g and not on h, both with loops: a line for its silence there would excuse a value lost on g."""
        line = "networkx\te\t{}\t{}\ta reason\n"
        for when, n, wide in (("loops", 0, True), ("", 0, True), ("never", 0, True), ("no_tie", 0, True), ("loops", 3, False),
                              ("weighted", 0, False), ("loops,sometimes", 0, False), ("acyclic", 0, False)):
            rows, _st, text = self.judge(self.V, self.RAN, silent=line.format(when, n))
            self.assertEqual([(w["tool"], w["entry"], w["graphs"]) for w in self.wide], [("networkx", "e", ["g"])] * wide, when)
            self.assertEqual("WIDE silent.tsv: networkx | e" in text, wide)
            known = when.split(",")[0] in ("loops", "", "no_tie") and n < 3
            self.assertEqual(rows["networkx", "h"][1], "known" if known else "unknown", when)
            self.assertEqual(self.fails, wide or not known, when)

    def test_a_line_of_stops_that_names_an_entry_is_asked_too(self):
        ran = dict(self.RAN, **{"a_networkx_oracle.py": {"errors": [{"graph": "h", "entry": "e", "tail": "ValueError: no"}]}})
        for output, status, wide in (("ValueError: no; of e", "known", True), ("ValueError: no; of other", "unknown", False),
                                     ("ValueError: no", "known", False)):
            _rows, st, _text = self.judge(self.V, ran, stops=f"a_networkx_oracle.py\t{output}\tloops\t0\ta reason\n")
            self.assertEqual((st, bool(self.wide)), ([status], wide), output)

    def test_a_line_of_stops_of_the_script_as_a_whole(self):
        """The process ended after its entries (`-`): a line says so, and speaks neither of an entry nor of a refusal in words."""
        for entry, output, status in (("-", "_yaml; of -", "known"), ("e", "_yaml; of -", "unknown"), ("-", "_yaml; of e", "unknown"),
                                      ("-", "^refused: MemoryError$|_yaml; of -", "unknown")):
            ran = dict(self.RAN, **{"a_networkx_oracle.py": {"errors": [{"graph": "h", "entry": entry, "tail": "yaml._yaml (total: 112)"}]}})
            _rows, st, _text = self.judge(self.V, ran, stops=f"a_networkx_oracle.py\t{output}\tloops\t0\ta reason\n")
            self.assertEqual(st, [status], (entry, output))

    def test_a_condition_nobody_knows_is_refused(self):
        for when in ("lops", "loops,edgless", "Sometimes"):
            with self.assertRaisesRegex(ValueError, "neither a tag nor a condition"):
                self.judge(self.V, self.RAN, silent=f"networkx\te\t{when}\t0\ta reason\n")

    def test_a_planted_silence_is_a_row_and_unknown(self):
        rows, _st, text = self.judge(self.V, self.RAN)
        self.assertEqual(rows, {("networkx", "h"): ("silent", "unknown")})
        self.assertIn("SILENT e | networkx x1", text)

    def test_a_listed_silence_is_known_on_its_graphs_only(self):
        for line, want in (("networkx\te\tloops\t0\tself-loops\n", "known"),
                           ("networkx\te\tloops\t50\tself-loops\n", "unknown"),
                           ("networkx\te\tnull_graph\t0\tno nodes\n", "unknown"),
                           ("networkx\te\tnever\t0\tnever answers\n", "unknown"),
                           ("sna\te\t\t0\tanother tool\n", "unknown")):
            self.assertEqual(self.judge(self.V, self.RAN, silent=line)[0][("networkx", "h")], ("silent", want), line)

    def test_a_case_the_run_did_not_give_the_script_is_no_silence(self):
        # fuzz/run.py CASE_AREA: 153 case graphs of a night were counted silent for each entry of r_inference.R
        given = dict(self.RAN, **{"a_networkx_oracle.py": {"not_given": ["h"]}})
        self.assertEqual(self.judge(self.V, given)[0], {})
        other = dict(self.RAN, **{"a_networkx_oracle.py": {"not_given": ["g"]}})
        self.assertEqual(self.judge(self.V, other)[0], {("networkx", "h"): ("silent", "unknown")})

    def test_a_tool_that_answers_nothing_in_the_whole_run(self):
        v = {"definition": ["g", "h"], "sna": []}
        self.assertEqual(self.judge(v, self.RAN)[0], {("sna", "g"): ("never", "unknown"), ("sna", "h"): ("never", "unknown")})
        line = "sna\te\tnever\t0\topen: no value yet\n"
        self.assertEqual({s for _h, s in self.judge(v, self.RAN, silent=line)[0].values()}, {"known"})

    def test_a_planted_stop_of_a_script_is_unknown_until_listed(self):
        ran = dict(self.RAN, **{"a_networkx_oracle.py": {"errors": [{"graph": "h", "tail": "x | ValueError: k 3"}]}})
        rows, stops, text = self.judge(self.V, ran)
        self.assertEqual((rows[("networkx", "h")], stops), (("stopped", "unknown"), ["unknown"]))
        self.assertIn("STOPPED a_networkx_oracle.py on h", text)
        line = "a_networkx_oracle.py\tValueError: k \\d\tloops\t0\tk above n\n"
        rows, stops, _t = self.judge(self.V, ran, stops=line)
        self.assertEqual((rows[("networkx", "h")], stops), (("stopped", "known"), ["known"]))
        self.assertEqual(self.judge(self.V, ran, stops=line.replace("k ", "j "))[1], ["unknown"])

    def test_a_stop_of_one_entry_covers_that_entry_only(self):
        line = "a_networkx_oracle.py\tValueError: k \\d\tloops\t0\tk above n\n"
        for entry, want in (("e", ("stopped", "known")), ("another", ("silent", "unknown"))):
            ran = dict(self.RAN, **{"a_networkx_oracle.py": {
                "errors": [{"graph": "h", "entry": entry, "tail": "ValueError: k 3"}]}})
            rows, stops, _t = self.judge(self.V, ran, stops=line)
            self.assertEqual((rows[("networkx", "h")], stops), (want, ["known"]), entry)
        self.assertIn("STOPPED a_networkx_oracle.py on h at another", self.judge(self.V, ran)[2])

    def test_a_reason_the_script_gives_is_known_by_its_line(self):
        """The plant: the tool's cell declined with a reason. One line per script and reason lists it; a line
        for an error does not, nor one for another number, another tool's reason or a reason of another script."""
        said = {"graph": "h", "entry": "e", "oracle": "networkx", "tail": "declined: more than 5 nodes"}
        ran = dict(self.RAN, **{"a_networkx_oracle.py": {"declined": [said]}})
        rows, stops, text = self.judge(self.V, ran, n=6)
        self.assertEqual((rows[("networkx", "h")], stops), (("declined", "unknown"), []))
        self.assertIn("SILENT e | networkx x1 (declined; e.g. h) [declined: more than 5 nodes]", text)
        for line, want in (("a_networkx_oracle.py\t^declined: more than 5 nodes$\t\t6\tMAX\n", "known"),
                           ("a_networkx_oracle.py\t^declined: more than 5 nodes$\t\t7\tMAX\n", "unknown"),
                           ("a_networkx_oracle.py\t^declined: more than 7 nodes$\t\t6\tMAX\n", "unknown"),
                           ("a_networkx_oracle.py\tmore than 5 nodes\t\t0\tnames no reason\n", "unknown"),
                           ("b_networkx_oracle.py\t^declined: more than 5 nodes$\t\t6\tMAX\n", "unknown")):
            self.assertEqual(self.judge(self.V, ran, stops=line, n=6)[0][("networkx", "h")], ("declined", want), line)
        other = dict(self.RAN, **{"a_networkx_oracle.py": {"declined": [dict(said, oracle="sna")]}})
        self.assertEqual(self.judge(self.V, other, n=6)[0][("networkx", "h")], ("silent", "unknown"))

    def test_a_reason_that_is_not_so_is_unknown_whatever_line_lists_it(self):
        """The network of `judge` has a node, or n of them, and one self-loop without a weight."""
        line = "a_networkx_oracle.py\t^declined: \t\t0\tany reason\n"
        for said, n, so in (("no nodes", 1, False), ("no ties: nothing to share", 6, True), ("no ties, or a model that fits", 6, True), ("a negative weight: no length", 1, False),
                            ("more than 5 nodes", 6, True), ("more than 5 nodes", 5, False), ("fewer than two nodes", 1, True), ("fewer than two nodes: no pair", 2, False),
                            ("a self-loop: not simple", 1, True), ("parallel edges: which", 2, False), ("a weight of 0 or below is no length", 1, False), ("two nodes at distance 0: no reciprocal", 2, False),
                            ("no cycle: every eigenvalue is 0", 1, False), ("more than one component", 1, False), ("more than one component", 2, True)):
            ran = dict(self.RAN, **{"a_networkx_oracle.py": {"declined": [{"graph": "h", "entry": "e", "oracle": "networkx", "tail": f"declined: {said}"}]}})
            rows, _st, text = self.judge(self.V, ran, stops=line, n=n)
            self.assertEqual(rows["networkx", "h"], ("declined", "known" if so else "unknown"), (said, n))
            self.assertEqual("(not so of this network)" in text, not so)

    def test_an_entry_belongs_to_the_script_of_its_area(self):
        """An area script and the tool's general one both run: the entry is answered by either."""
        ran = {"a_networkx_oracle.py": {}, "networkx_oracle.py": {}}
        self.assertEqual(triage.scripts_of("networkx", "a", ran, set()), ["a_networkx_oracle.py", "networkx_oracle.py"])

    def test_an_entry_belongs_to_the_script_that_names_its_area(self):
        """graph-tool's scripts and one of python-igraph's name their areas in their entries line only; found by the
        file name alone, graph-tool's silences were judged by nobody and python-igraph's by another script's words."""
        ran = {s: {} for s in ("graphtool_core_oracle.py", "graphtool_search_oracle.py", "pyigraph_oracle.py",
                               "relations_pyigraph_oracle.py")}
        self.assertEqual(triage.scripts_of("graphtool", "motifs_directed4", ran, set()), ["graphtool_search_oracle.py"])
        self.assertEqual(triage.scripts_of("graphtool", "no_such_area", ran, set()), [])
        self.assertIn("relations_pyigraph_oracle.py", triage.scripts_of("pyigraph", "bipartite_nx", ran, set()))
        self.assertEqual(triage.scripts_of("networkx", "motifs_directed4", ran, set()), [])
        # the general script counts for the areas its line names only
        ran["graphtool_oracle.py"] = {}
        self.assertEqual(triage.scripts_of("graphtool", "core", ran, set()), ["graphtool_core_oracle.py"])
        self.assertEqual(triage.scripts_of("graphtool", "sbm", ran, set()), ["graphtool_oracle.py"])

    def test_a_time_limit_is_a_stop_of_its_own(self):
        ran = dict(self.RAN, **{"a_networkx_oracle.py": {"timeouts": ["h"]}})
        self.assertEqual(self.judge(self.V, ran, stops="*\t.*\t\t0\tanything\n")[1], ["unknown"])
        line = "a_networkx_oracle.py\ttime limit\t\t50\tslow\n"
        self.assertEqual(self.judge(self.V, ran, stops=line)[1], ["unknown"])
        self.assertEqual(self.judge(self.V, ran, stops=line, n=60)[1], ["known"])

    def test_a_time_limit_listed_by_its_entries(self):
        """The line speaks of the entry it names; the whole script's stop and the graphs it had no budget for follow from
        entries that are all listed. The plants: another entry late, none late before the stop, a graph too small."""
        line = "a_networkx_oracle.py\ttime limit: e,f\t\t50\tslow\n"
        late = lambda *es: [{"graph": "h", "entry": e, "tail": "time limit"} for e in es]      # noqa: E731
        for rec, n, want in (({"errors": late("e")}, 60, ["known"]), ({"errors": late("e")}, 40, ["unknown"]),
                             ({"errors": late("e", "x")}, 60, ["known", "unknown"]),
                             ({"errors": late("e", "f"), "timeouts": ["h"]}, 60, ["known"] * 3),
                             ({"errors": late("e", "x"), "timeouts": ["h"]}, 60, ["known", "unknown", "unknown"]),
                             ({"timeouts": ["h"]}, 60, ["unknown"]), ({"over_budget": ["h"]}, 60, ["unknown"]),
                             ({"errors": late("e"), "over_budget": ["h"]}, 60, ["known"] * 2),
                             ({"errors": late("x"), "over_budget": ["h"]}, 60, ["unknown"] * 2)):
            ran = dict(self.RAN, **{"a_networkx_oracle.py": rec})
            self.assertEqual(sorted(self.judge(self.V, ran, stops=line, n=n)[1]), want, (rec, n))

    def test_a_time_limit_listed_by_its_edges(self):
        """The graph of `judge` has one edge. The plants: an edge too few, another entry, and the committed line of
        simrank on a sparse graph of any size."""
        late = lambda e: dict(self.RAN, **{"a_networkx_oracle.py": {"errors": [{"graph": "h", "entry": e, "tail": "time limit"}]}})      # noqa: E731
        for least, entry, want in (1, "e", "known"), (2, "e", "unknown"), (1, "x", "unknown"):
            line = f"a_networkx_oracle.py\ttime limit: e,f; from {least} ties\t\t0\tslow\n"
            self.assertEqual(self.judge(self.V, late(entry), stops=line)[1], [want], (least, entry))
        stops, _ = triage.load_silences(triage.KNOWN)
        for n, m, want in (108, 4297, True), (47, 1081, False), (900, 1000, False):
            self.assertEqual(triage.listed(stops, "similarity_networkx_oracle.py", "time limit", set(), n, "simrank_pairwise", m), want, (n, m))

    def test_the_memory_of_a_tool_listed_by_the_edges(self):
        """Every maximal clique in one list. The plants: a sparser network, another reason of the tool, a mode with nodes."""
        stops, _ = triage.load_silences(triage.KNOWN)
        full = {"networkit_oracle.py": "refused: MemoryError: std::bad_alloc",
                "pyigraph_oracle.py": "refused: MemoryError: Error at src/core/vector.c:145: Cannot initialize vector. -- Out of memory"}
        for s, said in full.items():
            for tail, m, want in (said, 5791, True), (said, 1200, False), ("refused: ValueError: x", 5791, False):
                self.assertEqual(triage.listed(stops, s, tail, {"onemode"}, 93, "max_cliques", m), want, (s, tail, m))
        for said in ("NetworkXError: row_order is empty list", "etworkXAlgorithmError: the size of the nodes to project onto (1) is >= the graph size (1). They"):
            for tags, want in ({"twomode", "edgeless", "one_node"}, True), ({"twomode"}, False), ({"onemode", "edgeless"}, False):
                self.assertEqual(triage.listed(stops, "twomode_networkx_oracle.py", said, tags, 1, "project_first"), want, (said, tags))

    def test_the_dense_networks_of_seed_20261229000(self):
        """101 nodes with 4,094 ties, 82 with 6,642: known from 4,000, 6,000, 6,600, 3,700 and 2,501 ties on. The plants: a tie fewer, another entry, another reason."""
        stops, silent = triage.load_silences(triage.KNOWN)
        memory = "  could not allocate memory (0 Mb) in C function 'R_AllocStringBuffer' | Calls: run_oracle ... deparse | Execution halted"
        cycles = "refused: more than 2500 edges: too many cycles of at most 4 nodes to list"
        for script, tail, n, entry, least, others in (
                ("combinatorial_definition_oracle.py", "time limit", 101, "max_weight_clique", 4000, ["max_weight_matching"]),
                ("subgroups_networkx_oracle.py", "time limit", 101, "max_cliques", 4000, ["ego_density"]),
                ("r_subgroups.R", memory, 101, "max_cliques", 4000, ["ego_density"]),
                ("networkit_oracle.py", "refused: MemoryError", 101, "max_cliques", 4000, []),
                ("rem_definition_oracle.py", "time limit", 82, "-", 6000, []),
                ("r_rem.R", "refused: cannot allocate vector of size 336.6 Mb", 82, "rem_cyclic", 6600, []),
                ("r_rem.R", "refused: std::bad_alloc", 82, "rem_cyclic", 3700, []),
                ("cycles_pyigraph_oracle.py", cycles, 82, "cyc_simple_bound4", 2501, [])):
            says = lambda m, e=entry, t=tail: triage.listed(stops, script, t, {"onemode"}, n, e, m)       # noqa: B023, E731
            self.assertEqual([says(least), says(least - 1)], [True, False], script)
            self.assertFalse(says(least, t="TypeError: no such thing"), script)
            for e in others:
                self.assertFalse(says(least, e), (script, e))

    def test_a_value_left_out_for_its_size(self):
        self.assertEqual(self.judge(self.V, self.RAN, too_large=["networkx/h/e.csv"])[0],
                         {("networkx", "h"): ("too large", "known")})

    def test_a_tool_the_fuzz_does_not_run_is_not_silent(self):
        self.assertEqual(self.judge(self.V, {"b_networkx_oracle.py": {}})[0], {})


class Pins(unittest.TestCase):
    def test_the_committed_excuses_are_pinned(self):
        self.assertEqual(triage.pin_problems(), [])

    def test_a_planted_new_excuse_is_seen(self):
        self.assertIn("may only fall", triage.check_pins({"a": 3}, {"a": 2})[0])
        self.assertIn("lower the pin", triage.check_pins({"a": 1}, {"a": 2})[0])
        self.assertEqual(len(triage.check_pins({"a": 1}, {"b": 1})), 2)


class ListingCutShort(unittest.TestCase):
    """A group's FILES.sha256 cut short in transfer (seed 20261215303 on the branch fuzz-triage-6,
    run 49539760040: a last line without its two-space separator) made run.py receive raise
    ValueError and fail the pack job, where an incomplete download is meant to be fetched again."""

    def test_truncated_listing_is_incomplete_not_an_error(self):
        import hashlib
        import importlib
        run = importlib.import_module("run")
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            (d / "a.csv").write_text("value\n1\n")
            h = hashlib.sha256((d / "a.csv").read_bytes()).hexdigest()
            (d / run.LISTING).write_text(f"{h}  a.csv\n")
            self.assertTrue(run.listing_ok(d))
            (d / run.LISTING).write_text(f"{h}  a.csv\n{h[:20]}")
            self.assertFalse(run.listing_ok(d))


class LeadingEigenFreedom(unittest.TestCase):
    """Two sides may differ in a node of zero component of the leading eigenvector, and in nothing else
    (runner/leading_eigen.py). The graph is s007_gnp_sparse of fuzz seed 28492: by weight the path
    0-4-1-3-2, whose middle node 1 has component zero, and node 5 without ties."""
    EDGES = "from,to,weight\n2,3,2.0\n1,4,2.0\n1,3,1.0\n0,4,2.0\n1,3,1.0\n"

    def outcome(self, a, b, output="membership"):
        spec = {"params": {"fn": "leading_eigen", "weighted": True, "output": output}, "applies_to": "undirected",
                "uniqueness": "leading_eigen", "compare": "partition" if output == "membership" else "values",
                "tolerance": {"rel": 0, "abs": 0}, "oracles": {"definition": {}, "igraph": {}}}
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "graphs" / "g").mkdir(parents=True)
            (root / "graphs" / "g" / "meta.json").write_text(json.dumps(
                {"n": 6, "directed": False, "weighted": True, "tags": ["isolates", "disconnected"]}))
            (root / "graphs" / "g" / "edges.csv").write_text(self.EDGES)
            for tool, v in (("definition", a), ("igraph", b)):
                (root / "values" / tool / "g").mkdir(parents=True)
                (root / "values" / tool / "g" / "le.csv").write_text("value\n" + "".join(f"{x}\n" for x in v))
            res = triage.triage(root, {"le": spec}, {})
        return {k: v for k, v in res["pairs"].items()}, [r["detail"] for r in res["rows"]]

    def test_the_free_nodes_may_differ(self):
        self.assertEqual(self.outcome([0, 0, 1, 1, 0, 0], [0, 1, 1, 1, 0, 1]), ({"subspace": 1}, []))
        self.assertEqual(self.outcome([0, 0, 1, 1, 0, 0], [1, 1, 0, 0, 1, 1]), ({"agree": 1}, []))

    def test_a_planted_wrong_partition_is_a_difference_and_named(self):
        for bad in ([0, 0, 1, 0, 0, 0], [0, 2, 1, 1, 0, 0], [0, 0, 0, 0, 0, 0], [0, 0, 1, 1, 0, 2]):
            pairs, detail = self.outcome([0, 0, 1, 1, 0, 0], bad)
            self.assertEqual(pairs, {"differs": 1}, bad)
            self.assertIn("igraph", detail[0])
            self.assertNotIn("definition ", detail[0])


class EqualDivisions(unittest.TestCase):
    """Two partitions of one run of Girvan and Newman's division with exactly the highest modularity are no
    disagreement (runner/equal_divisions.py): s060_gnm of seed 20270110222, 17/126 at three groups and at five."""
    EDGES = ("7,9 1,2 7,4 6,7 9,10 8,3 8,7 9,4 10,1 7,1 6,0 8,1 0,9 2,10 1,9 4,6 8,2 10,6 3,2 6,5 6,3").split()
    FIRST, SECOND = (0, 0, 1, 1, 0, 2, 0, 0, 1, 0, 0), (0, 1, 2, 2, 3, 4, 3, 3, 2, 1, 1)

    def outcome(self, a, b, params=None, n=11, edges=EDGES):
        spec = {"params": params or {"fn": "girvan_newman", "output": "membership"}, "applies_to": "undirected",
                "uniqueness": "girvan_newman", "compare": "values" if params == {"fn": "girvan_newman"} else "partition", "tolerance": {"rel": 0, "abs": 0},
                "oracles": {"definition": {}, "igraph": {}}}
        with tempfile.TemporaryDirectory() as d:
            g = Path(d, "graphs", "g")
            g.mkdir(parents=True)
            (g / "meta.json").write_text(json.dumps({"n": n, "directed": False, "weighted": False, "tags": []}))
            (g / "edges.csv").write_text("from,to\n" + "".join(f"{e}\n" for e in edges))
            for tool, v in (("definition", a), ("igraph", b)):
                (Path(d) / "values" / tool / "g").mkdir(parents=True)
                (Path(d) / "values" / tool / "g" / "gn.csv").write_text("value\n" + "".join(f"{x}\n" for x in v))
            res = triage.triage(Path(d), {"gn": spec}, {})
        return res["pairs"], [r["detail"] for r in res["rows"]]

    def test_the_other_partition_of_the_run_is_no_disagreement(self):
        self.assertEqual(self.outcome(self.FIRST, self.SECOND), ({"subspace": 1}, []))
        self.assertEqual(self.outcome(self.SECOND, self.SECOND), ({"agree": 1}, []))

    def test_a_planted_partition_of_lower_modularity_is_one_on_either_side(self):
        lower, outside = (0, 1, 2, 2, 1, 3, 1, 1, 2, 1, 1), (0, 1, 1, 0, 2, 0, 0, 2, 1, 2, 2)
        for bad in (lower, outside):
            for sides, name in (((self.FIRST, bad), "igraph "), ((bad, self.SECOND), "definition ")):
                pairs, detail = self.outcome(*sides)
                self.assertEqual(pairs, {"differs": 1})
                self.assertIn(name, detail[0])

    def test_two_orders_of_tied_edges_are_no_disagreement_and_a_planted_answer_is(self):
        """The case girvan_newman--networkx--6af3111a (9 nodes, 23 edges): by which of three tied edges goes first the
        highest modularity is 0 or 0.00567. The path of five nodes: either middle edge first."""
        path = ["0,1", "1,2", "2,3", "3,4"]
        case = (triage.CASES / "girvan_newman--networkx--6af3111a" / "edges.csv").read_text().split()[1:]
        for first, second, bad, graph in (
                ((0, 0, 1, 1, 1), (0, 0, 0, 1, 1), (0, 0, 1, 2, 2), (None, 5, path)),
                ((0, 0, 1, 2, 2), (0, 0, 1, 1, 2), (0, 1, 1, 1, 2), ({"fn": "girvan_newman_cut", "groups": 3}, 5, path)),
                ((0.0,), (0.0056710775047258705,), (0.003,), ({"fn": "girvan_newman"}, 9, case))):
            self.assertEqual(self.outcome(first, second, *graph), ({"subspace": 1}, []))
            for sides, name in (((bad, second), "definition "), ((first, bad), "igraph ")):
                pairs, detail = self.outcome(*sides, *graph)
                self.assertEqual(pairs, {"differs": 1})
                self.assertIn(name, detail[0])


class RepeatedEigenvalue(unittest.TestCase):
    """Two tools may give two vectors of an eigenvalue that is repeated (runner/eigen_space.py): each side must be an
    answer, and a wrong one is named on either side."""

    def outcome(self, a, b, params, kind, n, edges, weights=None, directed=False, tags=(), **block):
        spec = {"params": params, "uniqueness": kind, "applies_to": "any", "tolerance": {"rel": 1e-9, "abs": 1e-10},
                "oracles": {"one": dict(block), "two": {}}}
        with tempfile.TemporaryDirectory() as d:
            g = Path(d, "graphs", "g")
            g.mkdir(parents=True)
            (g / "meta.json").write_text(json.dumps({"n": n, "directed": directed, "weighted": weights is not None, "tags": list(tags)}))
            rows = [f"{u},{v}" + (f",{weights[i]}" if weights else "") for i, (u, v) in enumerate(edges)]
            (g / "edges.csv").write_text("\n".join(["from,to" + (",weight" if weights else ""), *rows]) + "\n")
            for tool, v in (("one", a), ("two", b)):
                (Path(d) / "values" / tool / "g").mkdir(parents=True)
                (Path(d) / "values" / tool / "g" / "ev.csv").write_text("value\n" + "".join(f"{x}\n" for x in v))
            res = triage.triage(Path(d), {"ev": spec}, {})
        return res["pairs"], [r["detail"] for r in res["rows"]]

    def holds(self, first, second, wrong, *graph, same="subspace", **kw):
        self.assertEqual(self.outcome(first, second, *graph, **kw), ({same: 1}, []))
        for bad in wrong:
            for sides, name in (((bad, second), "one "), ((first, bad), "two ")):
                pairs, detail = self.outcome(*sides, *graph, **kw)
                self.assertEqual(pairs, {"differs": 1}, bad)
                if same == "subspace":
                    self.assertIn(name, detail[0])

    def test_a_triangle_with_a_negative_tie(self):
        """s061_power_law of seed 20270111333: weights 1, 1, -1, eigenvalues 1, 1, -2. graphblas-algorithms gave the first,
        NetworkX the second (its first element is the run's; the others follow from length 1)."""
        params = {"fn": "eigenvector", "mode": "in", "weighted": True, "scale": "unit", "loops": "once"}
        graph = (params, "eigenvector", 4, [(2, 0), (0, 1), (1, 3), (1, 2)], [1.0, 1.0, 0.0, -1.0])
        first = (0.8164965809277231, 0.4082482904638631, 0.4082482904638631, 8.7e-15)
        second = (0.6788881740817532, 0.7322966488486844, -0.05340847476693117, 0.0)
        self.holds(first, second, ((0.8164965809, 0.4082482905, 0.4082492905, 0.0), (-0.5773502692, 0.5773502692, 0.5773502692, 0.0)),
                   *graph, power_tol=1e-14)

    def test_two_parts_with_one_root(self):
        """Two circles of three arcs, the second with an arc to a node of its own."""
        arcs = [(0, 1), (1, 2), (2, 0), (3, 4), (4, 5), (5, 3), (5, 6)]
        for mode, tail in (("in", 1), ("out", 0)):
            params = {"fn": "eigenvector", "mode": mode, "scale": "max", "loops": "twice"}
            self.holds((1, 1, 1, 0, 0, 0, 0), (.25, .25, .25, 1, 1, 1, tail),
                       ((1, 1, 1, .5, .5, .501, .5 * tail), (1, 1, 1, -.5, -.5, -.5, -.5 * tail), (.5, .5, .5, 0, 0, 0, 0)),
                       params, "eigenvector", 7, arcs, None, True)
        params = {"fn": "eigenvector", "mode": "all", "scale": "max", "loops": "twice"}
        self.holds((1, 1, 1, 0, 0, 0), (.25, .25, .25, 1, 1, 1), ((1, 1, 1, .5, .5, .501), (1, 1, 1, -.5, -.5, -.5)),
                   params, "eigenvector", 6, arcs[:6], None, True)

    def test_two_modes_and_a_centralization(self):
        r = 0.7071067811865476
        self.holds((r, r, 0, 1, 0, 0), (.6 * r, .6 * r, .8, .6, .8 * r, .8 * r), ((.6 * r, .6 * r, .8, .8, .6 * r, .6 * r),),
                   {"fn": "twomode", "measure": "eigenvector"}, "eigenvector", 6, [(0, 3), (1, 3), (2, 4), (2, 5)], tags=["twomode"])
        self.holds((0.8,), (0.3,), ((0.81,), (0.19,)), {"fn": "centralization_eigenvector", "normalized": True}, "eigenvector", 7,
                   [(0, 1), (1, 2), (2, 0), (3, 4), (4, 5), (5, 3)])

    def test_a_vector_beside_the_mark_that_there_is_none(self):
        """The star of five nodes, whose second Laplacian eigenvalue 1 is there three times."""
        star, r = [(0, 1), (0, 2), (0, 3), (0, 4)], 0.7071067811865476
        self.holds((0, -r, r, 0, 0), ("NA",), ((0, -.7, r, 0, 0), (0, r, -r, 0, 0)),
                   {"fn": "gm_fiedler", "output": "vector"}, "eigenpairs", 5, star, same="no_value")
        head, none = [0, 1, 1, 0, *[1 / 5 ** .5] * 5], ["NA"] * 5
        self.holds([*head, 0, r, -r, 0, 0], [*head, *none], ([*head, 0, .7, -r, 0, 0], [0, 1.1, 1, 0, *head[4:], *none]),
                   {"fn": "graph_eigenvectors", "kind": "laplacian", "count": 2, "end": "smallest"}, "eigenpairs", 5, star, same="agree")

    def test_an_eigenvalue_that_is_repeated_on_the_network_and_once_as_the_tool_reads_it(self):
        """s023_clique of seed 20270116888: 10 nodes, all joined, loops at 4 and 8, parallel edges 5-2 and 7-0. Its matrix has 0
        four times; with one edge a pair, as NetworKit reads it, 9.217, 0 and -0.217 are there once, each with its vector."""
        pairs = [(a, b) for a in range(10) for b in range(a)] + [(4, 4), (8, 8)]
        edges, r = [*pairs, (5, 2), (7, 0)], 0.5 ** 0.5

        def three(edges):
            m = np.zeros((10, 10))
            for a, b in edges:
                m[a, b] += 1
                m[b, a] += a != b
            w, v = np.linalg.eigh(m)
            out = [w[9], w[8], w[7]]
            once = [int((abs(w - x) < 1e-9).sum() == 1) for x in out]
            signed = [v[:, 9 - i] * (1 if v[np.nonzero(abs(v[:, 9 - i]) > abs(v[:, 9 - i]).max() * (1 - 1e-6))[0][0], 9 - i] > 0 else -1)
                      for i in range(3)]
            return [*out, *once, *(x for k, s in zip(once, signed) for x in (s.tolist() if k else ["NA"] * 10))]
        definition, read = three(edges), three(pairs)
        self.assertEqual((definition[3:6], read[3:6]), ([1, 0, 0], [1, 1, 1]))
        off = [*read[:20], r + 1e-3, *read[21:]]
        spec = {"params": {"fn": "graph_eigenvectors", "kind": "adjacency", "count": 3, "end": "largest"}, "uniqueness": "eigenpairs",
                "applies_to": "undirected", "tolerance": {"rel": 1e-9, "abs": 1e-9}, "non_numbers": ["NA"],
                "oracles": {"definition": {}, "networkit": {"differs_when": ["multi_edges"], "expect": [{"same_as": "definition/ev_read"}]}}}

        def outcome(tool, reading):
            with tempfile.TemporaryDirectory() as d:
                g = Path(d) / "graphs/g"
                g.mkdir(parents=True)
                (g / "meta.json").write_text(json.dumps({"n": 10, "directed": False, "weighted": False, "tags": ["multi_edges", "loops"]}))
                (g / "edges.csv").write_text("from,to\n" + "".join(f"{a},{b}\n" for a, b in edges))
                for side, name, v in (("definition", "ev", definition), ("definition", "ev_read", reading), ("networkit", "ev", tool)):
                    (Path(d) / "values" / side / "g").mkdir(parents=True, exist_ok=True)
                    (Path(d) / "values" / side / "g" / f"{name}.csv").write_text("value\n" + "".join(f"{x}\n" for x in v))
                return triage.triage(Path(d), {"ev": spec}, {})["pairs"]
        self.assertEqual(outcome(read, read), {"other_unjudged": 1})
        for tool, reading in ((off, read), (read, off), (definition[:3] + read[3:], read)):
            self.assertEqual(outcome(tool, reading), {"differs": 1})


class HitsPair(unittest.TestCase):
    """Where the leading singular value is repeated, a tool's hubs and authorities must be one answer, not
    only each valid (compare.subspace_valid). On the arcs 0 -> 1 and 2 -> 3 the hubs (1, 0, x, 0) go with the
    authorities (0, 1, 0, x)."""

    def outcome(self, hubs, authorities, edges="0,1\n2,3\n", good=([1, 0, 1, 0], [0, 1, 0, 1]), n=4, **block):
        def entry(which):
            return {"params": {"fn": "hits", "which": which, "loops": "twice", "scale": "max"}, "applies_to": "any",
                    "uniqueness": "hits", "tolerance": {"rel": 5e-11, "abs": 2e-12},
                    "oracles": {"good": {}, "tool": dict(block)}}
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "graphs" / "g").mkdir(parents=True)
            (root / "graphs" / "g" / "meta.json").write_text(json.dumps(
                {"n": n, "directed": True, "weighted": False, "tags": ["disconnected"]}))
            (root / "graphs" / "g" / "edges.csv").write_text("from,to\n" + edges)
            for tool, h, a in (("good", *good), ("tool", hubs, authorities)):
                (root / "values" / tool / "g").mkdir(parents=True)
                for e, v in (("h", h), ("a", a)):
                    (root / "values" / tool / "g" / f"{e}.csv").write_text("value\n" + "".join(f"{x}\n" for x in v))
            res = triage.triage(root, {"h": entry("hubs"), "a": entry("authorities")}, {})
        return res["pairs"], [r["detail"] for r in res["rows"]]

    def test_one_answer_passes_whichever_it_is(self):
        self.assertEqual(self.outcome([1, 0, 0.25, 0], [0, 1, 0, 0.25]), ({"subspace": 2}, []))

    def test_a_planted_mismatched_pair_is_a_difference_of_both_entries(self):
        for h, a in (([1, 0, 0.25, 0], [0, 0.25, 0, 1]), ([1, 0, 0, 0], [0, 0, 0, 1])):
            pairs, detail = self.outcome(h, a)
            self.assertEqual(pairs, {"differs": 2}, h)
            self.assertTrue(all("tool " in x and "good " not in x for x in detail), detail)

    def test_a_tool_that_keeps_one_of_the_parallel_edges_is_judged_on_the_graph_it_reads(self):
        """0 -> 1 is there twice, 0 -> 2 once: counted, the authorities are (0, 1, 0.5); with one of the
        parallel edges (0, 1, 1). The other two arcs (3 -> 4, 3 -> 5 likewise) repeat the singular value."""
        edges = "0,1\n0,1\n0,2\n3,4\n3,4\n3,5\n"
        good = ([1, 0, 0, 1, 0, 0], [0, 1, 0.5, 0, 1, 0.5])
        read = ([1, 0, 0, 1, 0, 0], [0, 1, 1, 0, 1, 1])
        self.assertEqual(self.outcome(*good, edges=edges, good=good, n=6)[0], {"subspace": 2})
        self.assertEqual(self.outcome(*read, edges=edges, good=good, n=6)[0], {"differs": 1, "subspace": 1})
        self.assertEqual(self.outcome(*read, edges=edges, good=good, n=6, convention={"parallel": "once"})[0],
                         {"subspace": 2})
        self.assertEqual(self.outcome(*good, edges=edges, good=good, n=6, convention={"parallel": "once"})[0],
                         {"differs": 1, "subspace": 1})

    def test_a_tool_without_a_call_for_both_is_judged_vector_by_vector(self):
        self.assertEqual(self.outcome([1, 0, 0, 0], [0, 0, 0, 1], pair="separate"), ({"subspace": 2}, []))
        # and still vector by vector: the authorities are no answer, the hubs are
        self.assertEqual(self.outcome([1, 0, 0, 0], [0, 0, 1, 1], pair="separate")[0], {"differs": 1, "subspace": 1})

    def test_a_declared_defect_documents_blocks_apart_and_no_other_mismatch(self):
        self.assertEqual(self.outcome([1, 0, 0, 0], [0, 0, 0, 1], pair="opposite_signs")[0], {"documented": 2})
        self.assertEqual(self.outcome([1, 0, 0.25, 0], [0, 0.25, 0, 1], pair="opposite_signs")[0], {"differs": 2})
        self.assertEqual(self.outcome([0, 1, 0, 0], [0, 0, 0, 1], pair="opposite_signs")[0],
                         {"differs": 1, "subspace": 1})


class RangeOfAWeightedMean(unittest.TestCase):
    """clustering_barrat is a mean of 0s and 1s by weight: within 0 and 1, unless a weight is negative (seed 20270103555:
    1.25 and 1.5 in both sides). Then neither end holds, and with weights of 0 or more both do."""
    def test_the_ends(self):
        from runner import ranges
        for m in ("clustering_barrat", "clustering_onnela", "average_clustering_onnela", "nxo_directed_clustering_weighted"):
            rng = ranges.live()[m]
            self.assertEqual(ranges.outside(rng, [1.5, -0.5, 1.0], ranges.size_of(4, [1.0, 0.0, 3.0])), [1.5, -0.5], m)
            self.assertEqual(ranges.outside(rng, [1.5, -0.5], ranges.size_of(4, [1.0, -0.25, 3.0])), [], m)


if __name__ == "__main__":
    unittest.main()
