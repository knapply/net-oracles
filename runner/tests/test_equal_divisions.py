"""runner/equal_divisions.py: another partition of the run with exactly the highest modularity is an answer, and
nothing else is. s060_gnm of fuzz seed 20270110222: along the removals three groups and then five at 17/126."""
import json
import os
import sys
import tempfile
import unittest
from fractions import Fraction
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

from runner import equal_divisions as eq  # noqa: E402
from runner import candidate, references, verify  # noqa: E402
from runner.schema import Outcome  # noqa: E402

EDGES = [(7, 9), (1, 2), (7, 4), (6, 7), (9, 10), (8, 3), (8, 7), (9, 4), (10, 1), (7, 1), (6, 0), (8, 1), (0, 9), (2, 10),
         (1, 9), (4, 6), (8, 2), (10, 6), (3, 2), (6, 5), (6, 3)]
PARAMS = {"fn": "girvan_newman", "output": "membership"}
FIRST = (0, 0, 1, 1, 0, 2, 0, 0, 1, 0, 0)
SECOND = (0, 1, 2, 2, 3, 4, 3, 3, 2, 1, 1)
LOWER = (0, 1, 2, 2, 1, 3, 1, 1, 2, 1, 1)         # between the two in the same run: 0.1032

OUTSIDE = (0, 1, 1, 0, 2, 0, 0, 2, 1, 2, 2)       # 17/126 as well, but no partition of the run


class EqualDivisions(unittest.TestCase):
    def test_the_two_partitions_of_the_run(self):
        found = eq.of_graph(PARAMS, 11, EDGES, False)
        self.assertEqual(found.partitions, [FIRST, SECOND])
        run = eq.run(11, EDGES)
        self.assertEqual({q for q, p in run if p in (FIRST, SECOND)}, {Fraction(17, 126)})
        self.assertIn(LOWER, [p for _q, p in run])
        self.assertLess(eq.modularity(11, eq.simple(EDGES), LOWER), Fraction(17, 126))
        self.assertIsNone(eq.of_graph(PARAMS, 4, [(0, 1), (2, 3)], False))
        self.assertIsNone(eq.of_graph(dict(PARAMS, output="modularity"), 11, EDGES, False))
        self.assertIsNone(eq.of_graph(PARAMS, 11, EDGES, False, work=100))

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

    def settle(self, ours, work=eq.MAX_WORK):
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "meta.json"), "w", encoding="utf-8") as f:
                json.dump({"n": 11, "directed": False, "weighted": False}, f)
            with open(os.path.join(d, "edges.csv"), "w", encoding="utf-8") as f:
                f.write("from,to\n" + "".join(f"{u},{v}\n" for u, v in EDGES))
            meta = {"decl": None, "special": None, "mode": "partition", "fixture": "g", "params": PARAMS,
                    "subspace": {"dir": d, "uniqueness": "girvan_newman", "rel": 0.0, "abs": 0.0, "golden_cell": None}}
            real = eq.of_graph
            with mock.patch.object(eq, "of_graph", lambda p, n, e, w: real(p, n, e, w, work)), \
                    mock.patch.object(eq.undecided, "__defaults__", (work,)):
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

    def test_a_run_too_long_to_follow_leaves_only_the_same_modularity_undecided(self):
        self.assertEqual(self.settle(SECOND, work=100)[0], Outcome.undecided)
        self.assertEqual(self.settle(LOWER, work=100)[0], Outcome.mismatch_value)

    def test_the_plan_carries_it_beside_the_reference(self):
        cand = candidate.load(os.path.join(ROOT, "examples", "candidate-networkx"))
        cand.verify_entries["girvan_newman_membership"] = next(iter(cand.verify_entries.values()))
        refs_dir = os.path.join(ROOT, "harness")
        b = verify.build(cand, refs_dir, references.label(refs_dir), {}, {}, {"karate", "kite"},
                         "^girvan_newman_membership$", emit=lambda s: None)
        rows = {m["fixture"]: m for m in b.meta.values() if m.get("oracle") == "definition" and "params" in m}
        self.assertEqual(rows["karate"]["subspace"]["uniqueness"], "girvan_newman")
        self.assertIsNone(rows["karate"]["decl"])
        self.assertEqual((rows["kite"]["decl"], rows["kite"]["subspace"]), ("undefined", None))      # tied edges: no reference


if __name__ == "__main__":
    unittest.main()
