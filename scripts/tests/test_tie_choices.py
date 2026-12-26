"""Rows whose value depends on a choice the literature leaves open are declared not uniquely defined.

Clauset, Newman and Moore (2004) and Matula and Beck (1983) take the best pair or node at a step and do not
say which of several; Girvan and Newman (cond-mat/0210146) draw one at random and Brelaz (1979) takes any. The definition takes the
first; here it is run again with other choices on the small fixtures, and a fixture where the answer
changes must be in the definition's `differs_on`, or in its `undefined_on` where no value is kept; where the entry
declares `uniqueness` (the division of Girvan and Newman) the judge takes every answer found here instead. A fixture with no change found is not a proof.

    python3 -m unittest discover -s scripts/tests -p 'test_tie_choices.py'
"""
import itertools
import random
import sys
import types
import unittest
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for p in ("", "harness", "harness/oracles"):
    sys.path.insert(0, str(ROOT / p))
import common  # noqa: E402
import groups_definition_oracle as groups  # noqa: E402
from runner import equal_divisions  # noqa: E402
import matching_definition_oracle as matching  # noqa: E402

SMALL = ("complete6", "cut_node_multi", "florentine", "kite", "path10", "star8", "two_triangles_isolate",
         "twomode_random", "twomode_split", "two_cliques", "twomode_weighted")
TRIES = 12
DIRECTED = ("pair", "cycle7_dir", "complete5_dir", "gnp_dir_sparse", "gnp_dir_dense", "weighted_dir",
            "multi_loops_dir", "repeated_arc_dir")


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
        # the committed fixtures, whatever directory another test module left in common
        saved = common.FIXTURES
        self.addCleanup(setattr, common, "FIXTURES", saved)
        common.FIXTURES = ROOT / "harness" / "fixtures"
        self.manifest = common.load_manifest()

    def answers(self, entry, fx):
        p = self.manifest[entry]["params"]
        if p["fn"] == "girvan_newman":
            yield from (groups.girvan_newman(fx, p.get("output"), k) for k in (groups.first, *picks()))
        elif p["fn"] == "fast_greedy":
            gamma = Fraction(p["resolution"])
            yield from (groups.fast_greedy(fx, p["weighted"], gamma, p.get("output"), k)
                        for k in (groups.first, *picks()))
        elif p["strategy"] == "saturation_largest_first":
            yield from (matching.dsatur(fx, t) for t in (lambda v: v, *ranks(fx.n)))
        else:
            yield from (matching.colour(fx, matching.order_for(fx, p["strategy"], t))
                        for t in (lambda v: v, *ranks(fx.n)))

    def test_every_dependence_found_is_declared(self):
        found = {}
        for entry in ("girvan_newman", "girvan_newman_membership", "fast_greedy", "fast_greedy_membership",
                      "fast_greedy_resolution", "color_smallest_last", "color_independent_set",
                      "color_saturation_largest_first", "color_largest_first",
                      "color_connected_sequential_bfs", "color_connected_sequential_dfs"):
            block = self.manifest[entry]["oracles"]["definition"]
            declared = block.get("differs_on", []) + block.get("undefined_on", [])
            for name in SMALL:
                fx = common.load_fixture(name)
                answers = self.answers(entry, fx)
                base = next(answers)
                other = [a for a in answers if differ(entry, base, a)]
                if other:
                    found.setdefault(entry, []).append(name)
                    if self.manifest[entry].get("uniqueness"):
                        runs = equal_divisions.of_graph(self.manifest[entry]["params"], fx.n, list(zip(fx.src, fx.tgt)), fx.directed)
                        for a in (base, *other):
                            self.assertEqual(runs.settle(a), (True, ""), (entry, name))
                        continue
                    self.assertIn(name, declared, f"{entry} on {name} depends on a tie the literature leaves open")
        self.assertIn("path10", found["girvan_newman"])
        self.assertLessEqual({"kite", "path10", "twomode_weighted"}, set(found["girvan_newman_membership"]))
        self.assertIn("path10", found["color_smallest_last"])

    def test_the_networkx_script_takes_the_first_of_two_equal_partitions(self):
        """Seed 20270110222, s060_gnm: along the removals three groups and then five have modularity 17/126 exactly, and in
        doubles the second is 3e-17 larger. The entry takes the first, as its row states."""
        import groups_networkx_oracle as script
        import networkx as nx
        edges = [(7, 9), (1, 2), (7, 4), (6, 7), (9, 10), (8, 3), (8, 7), (9, 4), (10, 1), (7, 1), (6, 0), (8, 1), (0, 9), (2, 10),
                 (1, 9), (4, 6), (8, 2), (10, 6), (3, 2), (6, 5), (6, 3)]
        fx = types.SimpleNamespace(name="s060", n=11, src=[u for u, _v in edges], tgt=[v for _u, v in edges],
                                   weights=[1.0] * 21, directed=False, weighted=False)
        spec = {"params": {"fn": "girvan_newman", "output": "membership"}}
        got = script.compute(spec, fx)
        g = nx.Graph(edges)
        parts = [{0, 1, 4, 6, 7, 9, 10}, {2, 3, 8}, {5}], [{0}, {1, 9, 10}, {2, 3, 8}, {4, 6, 7}, {5}]
        self.assertEqual([script.simple_modularity(g, p) for p in parts], [Fraction(17, 126)] * 2)
        self.assertEqual(classes(got), [0, 0, 1, 1, 0, 2, 0, 0, 1, 0, 0])
        self.assertEqual(classes(got), classes(groups.girvan_newman(fx, "membership")))

    def test_saturation_ties_go_by_the_degree_among_the_uncoloured(self):
        """On this graph no choice of the last tie under Brelaz's rule gives the colours that ties by the
        degree in the whole graph give (NetworkX 3.7's DSATUR)."""
        edges = [(0, 1), (0, 2), (0, 4), (0, 6), (1, 2), (1, 3), (2, 4), (2, 5), (3, 4), (3, 5), (5, 6)]
        fx = types.SimpleNamespace(n=7, directed=False, src=[a for a, _ in edges], tgt=[b for _, b in edges])
        got = {tuple(matching.dsatur(fx, order.__getitem__)) for order in itertools.permutations(range(7))}
        self.assertEqual(got, {(0, 2, 1, 1, 2, 0, 1), (1, 2, 0, 0, 2, 1, 0)})
        whole = (0, 2, 1, 0, 2, 2, 1)
        self.assertNotIn(whole, got)
        # the entry of NetworkX's rule (color_saturation_whole_degree) gives them
        self.assertEqual(tuple(matching.dsatur(fx, among="all")), whole)


class DirectedColourings(unittest.TestCase):
    """A colouring gives the two ends of every arc different colours, whichever way the arc points."""

    def setUp(self):
        saved = common.FIXTURES
        self.addCleanup(setattr, common, "FIXTURES", saved)
        common.FIXTURES = ROOT / "harness" / "fixtures"

    def improper(self, fx, colours):
        return sum(colours[a] == colours[b] for a, b in zip(fx.src, fx.tgt) if a != b)

    def test_the_definition_colours_the_underlying_undirected_graph(self):
        seen = 0
        for name in DIRECTED:
            fx = common.load_fixture(name)
            self.assertTrue(fx.directed, name)
            seen += 1
            for params in ({"strategy": "largest_first"}, {"strategy": "saturation_largest_first"},
                           {"strategy": "smallest_last"}, {"strategy": "independent_set"}):
                got = matching.compute(fx, {"fn": "greedy_color", **params})
                self.assertEqual(self.improper(fx, got), 0, f"{params['strategy']} on {name}")
                self.assertEqual(matching.compute(fx, {"fn": "greedy_color_valid", **params})[0], 1)
        self.assertGreater(seen, 3)

    def test_avoiding_successors_only_is_caught(self):
        """The planted mistake: a node that avoids the colours of the nodes it points to only (what
        NetworkX's greedy_color does on a DiGraph, F220). One arc 0 -> 1 gets one colour; the
        runner's check of a candidate's colouring answers 0 for it (runner/tests/test_objects.py)."""
        arc = common.Fixture("arc", 2, True, False, [], [0], [1], None)
        for strategy in ("largest_first", "saturation_largest_first"):
            wrong = matching.compute(arc, {"fn": "greedy_color", "strategy": strategy, "avoid": "successors"})
            self.assertEqual(wrong, [0, 0])
            self.assertEqual(matching.compute(arc, {"fn": "greedy_color", "strategy": strategy}), [0, 1])
        cycle = common.load_fixture("cycle7_dir")
        wrong = matching.compute(cycle, {"fn": "greedy_color", "strategy": "largest_first", "avoid": "successors"})
        self.assertEqual(self.improper(cycle, wrong), 5)

    def test_the_declared_tie_admits_a_colouring_and_not_the_successor_rule(self):
        """color_largest_first is no unique answer on the listed graphs: another proper colouring within the
        bound is the declared difference, and what NetworkX gives on a digraph is not."""
        from runner import declared, objects
        spec = common.load_area("matching")["color_largest_first"]
        forms = spec["oracles"]["definition"]["expect"]
        fx = common.load_fixture("cycle7_dir")
        g = objects.Graph(fx.n, True, [(a, b, 1.0) for a, b in zip(fx.src, fx.tgt)])
        x = [float(c) for c in matching.compute(fx, {"fn": "greedy_color", "strategy": "largest_first"})]
        wrong = [float(c) for c in matching.compute(fx, {"fn": "greedy_color", "strategy": "largest_first", "avoid": "successors"})]
        near = [{b for a, b in zip(fx.src + fx.tgt, fx.tgt + fx.src) if a == v} for v in range(fx.n)]
        other = [-1.0] * fx.n
        for v in reversed(range(fx.n)):            # the highest-numbered node first among equals
            other[v] = float(next(c for c in range(fx.n) if c not in {other[u] for u in near[v]}))
        self.assertNotEqual(other, x)
        for answer, ok in ((other, True), (wrong, False)):
            self.assertEqual(declared.holds(forms, answer, x, spec["tolerance"], graph=g, params=spec["params"])[0], ok)


if __name__ == "__main__":
    unittest.main()
