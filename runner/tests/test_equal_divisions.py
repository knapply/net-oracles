"""runner/equal_divisions.py: the answer of any run of the division is one, whichever tied edge goes first and whichever
of two partitions of exactly the highest modularity is taken, and nothing else is. s060_gnm of fuzz seed 20270110222: along the removals three groups and then five at 17/126."""
import itertools
import json
import os
import random
import sys
import tempfile
import unittest
from fractions import Fraction
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

from runner import equal_divisions as eq  # noqa: E402
from runner import candidate, eigen_space, hits_spectrum, leading_eigen, references, verify  # noqa: E402
from runner.schema import Outcome  # noqa: E402

EDGES = [(7, 9), (1, 2), (7, 4), (6, 7), (9, 10), (8, 3), (8, 7), (9, 4), (10, 1), (7, 1), (6, 0), (8, 1), (0, 9), (2, 10),
         (1, 9), (4, 6), (8, 2), (10, 6), (3, 2), (6, 5), (6, 3)]
PARAMS = {"fn": "girvan_newman", "output": "membership"}
FIRST = (0, 0, 1, 1, 0, 2, 0, 0, 1, 0, 0)
SECOND = (0, 1, 2, 2, 3, 4, 3, 3, 2, 1, 1)
LOWER = (0, 1, 2, 2, 1, 3, 1, 1, 2, 1, 1)         # between the two in the same run: 0.1032

OUTSIDE = (0, 1, 1, 0, 2, 0, 0, 2, 1, 2, 2)       # 17/126 as well, but no partition of the run


class KeptByContents(unittest.TestCase):
    def test_a_directory_written_again_is_another_network(self):
        """What the readers of a fixture directory keep is kept by the contents of its files: two networks under one name, each judged
        after the other, have the answers that each has alone."""
        square = [(0, 1), (1, 2), (2, 3), (3, 0)]
        two, cycle = [(0, 1), (1, 0), (2, 3), (3, 2)], [(0, 1), (1, 0), (1, 2), (1, 3)]
        asks = [(False, square, [(0, 1)], lambda d: eq.not_unique(PARAMS, d)),
                (False, [(0, 1), (2, 3)], [(0, 1), (1, 2), (0, 2)], lambda d: hits_spectrum.not_unique({"uniqueness": "hits", "params": {"fn": "hits"}}, d)),
                (True, two, cycle, lambda d: eigen_space.not_unique({"fn": "eigenvector"}, d)),
                (False, [(0, 1), (1, 2), (2, 3), (3, 4)], [(a, b) for a in range(5) for b in range(a)],
                 lambda d: leading_eigen.not_unique({"fn": "leading_eigen", "output": "membership"}, d))]
        for i, (directed, one, other, ask) in enumerate(asks):
            with tempfile.TemporaryDirectory() as d:
                def write(edges):
                    with open(os.path.join(d, "meta.json"), "w") as f:                              # noqa: B023
                        json.dump({"n": 1 + max(map(max, one)), "directed": directed}, f)                          # noqa: B023
                    with open(os.path.join(d, "edges.csv"), "w") as f:                              # noqa: B023
                        f.write("from,to\n" + "".join(f"{a},{b}\n" for a, b in edges))
                write(one)
                first = ask(d)
                write(other)
                self.assertNotEqual(first is None, ask(d) is None, i)
                write(one)
                self.assertEqual(first is None, ask(d) is None, i)

    def test_the_format_and_the_weights_of_a_file_written_again(self):
        with tempfile.TemporaryDirectory() as d:
            golden, edges = os.path.join(d, "golden", "o", "g", "e.csv"), os.path.join(d, "edges.csv")
            os.makedirs(os.path.dirname(golden))
            with open(golden, "w") as f:
                f.write("NA\n")
            self.assertIsNone(references.read_reference(golden, {})[1])
            with open(os.path.join(d, "golden", "FORMAT"), "w") as f:
                f.write("9\n")
            self.assertIn("unknown reference format", references.read_reference(golden, {})[1])
            for w in (2.0, 3.0):
                with open(edges, "w") as f:
                    f.write(f"from,to,weight\n0,1,{w}\n")
                self.assertEqual(verify._weights(edges), [w])


class EqualDivisions(unittest.TestCase):
    def test_the_two_partitions_of_the_run(self):
        found = eq.of_graph(PARAMS, 11, EDGES, False)
        self.assertEqual([eq.check(found, x)[0] for x in (FIRST, SECOND, LOWER)], [True, True, False])
        run = [(Fraction(q, 4 * 21 ** 2), p) for q, p, _tie in found.one()]
        self.assertEqual({q for q, p in run if p in (FIRST, SECOND)}, {Fraction(17, 126)})
        self.assertIn(LOWER, [p for _q, p in run])
        self.assertLess(eq.modularity(11, eq.simple(EDGES), LOWER), Fraction(17, 126))
        self.assertIsNone(eq.of_graph(PARAMS, 4, [(0, 1)], False))                  # no choice
        self.assertIsNone(eq.of_graph(PARAMS, 4, [(1, 1)], False))
        self.assertIsNone(eq.of_graph(PARAMS, 11, EDGES, True))

    def test_one_of_that_modularity_which_the_run_does_not_reach_is_none(self):
        """33 of all partitions have modularity 17/126 on this graph; the run passes two."""
        found = eq.of_graph(PARAMS, 11, EDGES, False)
        self.assertEqual(eq.modularity(11, eq.simple(EDGES), OUTSIDE), Fraction(17, 126))
        self.assertFalse(eq.check(found, OUTSIDE)[0])
        # one node of FIRST or SECOND moved, whatever it gives, is refused
        for base in (FIRST, SECOND):
            for v in range(11):
                for g in range(max(base) + 2):
                    moved = eq.labels(base[:v] + (g,) + base[v + 1:])
                    self.assertEqual(eq.check(found, moved)[0], moved in (FIRST, SECOND), moved)

    def settle(self, ours, work=eq.MAX_WORK, states=eq.MAX_STATES):
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "meta.json"), "w", encoding="utf-8") as f:
                json.dump({"n": 11, "directed": False, "weighted": False}, f)
            with open(os.path.join(d, "edges.csv"), "w", encoding="utf-8") as f:
                f.write("from,to\n" + "".join(f"{u},{v}\n" for u, v in EDGES))
            meta = {"decl": None, "special": None, "mode": "partition", "fixture": "g", "params": PARAMS,
                    "subspace": {"dir": d, "uniqueness": "girvan_newman", "rel": 0.0, "abs": 0.0, "golden_cell": None}}
            real = eq.of_graph
            with mock.patch.object(eq, "of_graph", lambda p, n, e, w: real(p, n, e, w, states, work)), mock.patch.dict(eq._CACHE, clear=True):
                return verify.settle(meta, [float(x) for x in ours], [float(x) for x in FIRST],
                                     {"abs": 0.0, "rel": 0.0}, None, None)

    def test_a_candidate_with_the_other_partition_is_not_wrong(self):
        self.assertEqual(self.settle(FIRST)[0], Outcome.match)
        out, detail, cls = self.settle(SECOND)
        self.assertEqual((out, cls), (Outcome.match, verify.SUBSPACE_CHECKED), detail)
        self.assertIn("not uniquely defined", detail)

    def test_a_planted_partition_of_lower_modularity_fails(self):
        for bad in (LOWER, OUTSIDE, (0,) * 11, tuple(range(11)), (float("nan"),) * 11, (1,) + FIRST[1:]):
            self.assertIn(self.settle(bad)[0], (Outcome.mismatch_value, Outcome.mismatch_shape), bad)

    def test_an_answer_judged_before_leaves_no_more_room(self):
        """What the search for one answer has worked out is kept, and counted again for the next."""
        for work, says in ((1400, None), (1600, True)):
            found = eq.of_graph(PARAMS, 11, EDGES, False, work=work)
            for _ in range(2):
                self.assertIs(found.settle(SECOND)[0], says, work)
                self.assertFalse(found.settle(LOWER)[0], work)

    def test_runs_too_long_to_follow_leave_it_undecided(self):
        self.assertEqual(self.settle(SECOND, work=100)[0], Outcome.undecided)
        self.assertEqual(self.settle(SECOND, states=2)[0], Outcome.undecided)
        self.assertEqual(self.settle(FIRST, work=100)[0], Outcome.match)                       # the reference's own
        for bad in ((0, 0, 1, 1, 0, 2, 0, 0, 1, 0, 3), (0, 1) * 5 + (0,)):                      # below the whole network's 0
            if eq.modularity(11, eq.simple(EDGES), eq.labels(bad)) < 0:
                self.assertEqual(self.settle(bad, work=100)[0], Outcome.mismatch_value, bad)

    def test_a_path_of_four_edges_ties_in_the_middle(self):
        """0-1-2-3-4: 1-2 and 2-3 have betweenness 6. Either goes first, and both runs end at modularity 7/32."""
        path = [(0, 1), (1, 2), (2, 3), (3, 4)]
        found = eq.of_graph(PARAMS, 5, path, False)
        for good in ((0, 0, 1, 1, 1), (5, 5, 5, 2, 2)):
            self.assertEqual(found.settle(good), (True, ""))
        for bad in ((0, 1, 1, 1, 1), (0, 0, 1, 2, 2), (0, 0, 0, 0, 0), (0, 0, 1, 1, 0), (0, 0, 1, 1), (0, 0, 1, 1, float("nan"))):
            self.assertIs(found.settle(bad)[0], False, bad)
        q = eq.of_graph({"fn": "girvan_newman"}, 5, path, False)
        for x, due in ((7 / 32, True), (0.0, False), (7 / 32 + 1e-6, False), (7 / 32 - 1e-6, False), (float("nan"), False), (float("inf"), False)):
            self.assertIs(q.settle([x])[0], due, x)
        cut = eq.of_graph({"fn": "girvan_newman_cut", "groups": 3}, 5, path, False)
        for x, due in (((0, 0, 1, 2, 2), True), ((0, 0, 1, 1, 2), True), ((0, 1, 1, 1, 2), False), ((0, 0, 1, 1, 1), False)):
            self.assertIs(cut.settle(x)[0], due, x)

    def test_the_form_of_a_tree_is_shared_by_renamed_trees_alone(self):
        rng = random.Random(9)

        def key(edges, degree):         # by trying every renaming
            nodes = sorted({v for e in edges for v in e})
            return min((tuple(sorted(tuple(sorted((p[nodes.index(u)], p[nodes.index(v)]))) for u, v in edges)),
                        tuple(degree[nodes[p.index(i)]] for i in range(len(nodes)))) for p in itertools.permutations(range(len(nodes))))
        seen: dict = {}
        for _ in range(150):
            n = rng.randint(2, 6)
            tree = [(rng.randrange(v), v) for v in range(1, n)]
            names = rng.sample(range(8), n)
            tree = eq.simple([(names[u], names[v]) for u, v in tree])
            runs = seen.setdefault("runs", eq.Runs(PARAMS, 8, [(0, 1)]))
            runs.degree = [1 + (v % 3 == 0) for v in range(8)]
            seen.setdefault(runs.shape(frozenset(tree)), set()).add(key(tree, runs.degree))
        seen.pop("runs")
        self.assertTrue(all(len(x) == 1 for x in seen.values()))
        self.assertEqual(len(seen), len(set().union(*seen.values())))

    def test_a_long_path_ends(self):
        """The case girvan_newman--igraph--38a39ec6: a path of 76 nodes, where igraph and NetworkX end at two modularities."""
        path = [(v, v + 1) for v in range(75)]
        answers = {}
        for last in (0, -1):
            runs = eq.Runs({"fn": "girvan_newman"}, 76, path)
            state, best = runs.start, runs.quality(runs.start)
            while state:
                c, e = runs.ties(state)[last]
                state = (state - {c}) | frozenset(eq._split(c - {e}))
                best = max(best, runs.quality(state))
            answers[last] = best / (4 * 75 ** 2)
        found = eq.of_graph({"fn": "girvan_newman"}, 76, path, False)
        for q in answers.values():
            self.assertEqual(found.settle([q]), (True, ""), q)
        self.assertIs(found.settle([answers[0] + 1e-4])[0], False)

    def test_the_plan_carries_it_beside_the_reference(self):
        cand = candidate.load(os.path.join(ROOT, "examples", "candidate-networkx"))
        cand.verify_entries["girvan_newman_membership"] = next(iter(cand.verify_entries.values()))
        refs_dir = os.path.join(ROOT, "harness")
        b = verify.build(cand, refs_dir, references.label(refs_dir), {}, {}, {"karate", "kite"},
                         "^girvan_newman_membership$", emit=lambda s: None)
        rows = {m["fixture"]: m for m in b.meta.values() if m.get("oracle") == "definition" and "params" in m}
        self.assertEqual(rows["karate"]["subspace"]["uniqueness"], "girvan_newman")
        self.assertIsNone(rows["karate"]["decl"])
        self.assertEqual((rows["kite"]["decl"], rows["kite"]["subspace"]["uniqueness"]), (None, "girvan_newman"))   # tied edges


if __name__ == "__main__":
    unittest.main()
