"""runner/leading_eigen.py: exactly the divisions that nodes of zero component allow are answers.

The graph of fuzz seed 28492 (s007_gnp_sparse) is, by weight, the path 0-4-1-3-2 of four edges of
weight 2 with the node 5 apart. Its leading eigenvector is worked out by hand: reflection changes its
sign, so it is (1, 1, 0, -1, -1) along the path (eigenvalue 2; every vector that reflection keeps has a
smaller one), and node 1, in the middle, has component exactly zero. Either side of it gives
12/16 - (10/16)^2 - (6/16)^2 = 7/32, and node 5 may be in either group: four partitions and no other."""
import os
import sys
import unittest
from unittest import mock
from fractions import Fraction
from itertools import product

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [ROOT, os.path.join(ROOT, "harness"), os.path.join(ROOT, "harness", "oracles")]
import common  # noqa: E402

from runner import leading_eigen as le  # noqa: E402
from runner import verify  # noqa: E402
from runner.schema import Outcome  # noqa: E402

FIXTURES = os.path.join(ROOT, "harness", "fixtures")
S007 = (6, [(2, 3), (1, 4), (1, 3), (0, 4), (1, 3)], [2.0, 2.0, 1.0, 2.0, 1.0])
S030 = (6, [(0, 2), (0, 3), (0, 5), (1, 3), (1, 4), (1, 5)], None)     # two attainable modularities
FREE = ("gnp_und_sparse", "kite", "multi_loops_und", "two_triangles_isolate")


def partitions(n):
    """Every partition of n nodes as restricted growth labels."""
    out = [[0]]
    for _ in range(n - 1):
        out = [p + [c] for p in out for c in range(max(p) + 2)]
    return out


def canonical(labels):
    seen = {}
    return tuple(seen.setdefault(x, len(seen)) for x in labels)


def naive(n, edges, weights):
    """The partitions the method reaches, enumerated with no use of the module: every side of every
    node of zero component, at every division, and every group of linked nodes for a node without ties."""
    a = np.zeros((n, n))
    for i, (s, t) in enumerate(edges):
        w = 1.0 if weights is None else weights[i]
        a[s, t] += w
        a[t, s] += w
    k, m2 = a.sum(1), a.sum()
    b0 = a - np.outer(k, k) / m2

    def reach(g):
        b = b0[np.ix_(g, g)]
        b = b - np.diag(b.sum(1))
        vals, vecs = np.linalg.eigh(b)
        if len(g) < 2 or vals[-1] < 1e-9:
            return {frozenset([frozenset(g)])}
        u, out = vecs[:, -1], set()
        for side in product((1, -1), repeat=len(g)):
            if any(abs(x) > 1e-9 and x * s < 0 for x, s in zip(u, side)):
                continue
            s = np.array(side, float)
            if s @ b @ s < 1e-9:
                out.add(frozenset([frozenset(g)]))
                continue
            p, q = [v for v, x in zip(g, side) if x > 0], [v for v, x in zip(g, side) if x < 0]
            out |= {x | y for x in reach(p) for y in reach(q)}
        return out
    linked = [v for v in range(n) if a[v].any()]
    apart = [v for v in range(n) if not a[v].any()]
    found = set()
    for p in reach(linked):
        groups = list(p)
        for where in product(range(len(groups)), repeat=len(apart)):
            lab = {v: c for c, g in enumerate(groups) for v in g}
            lab.update(zip(apart, where))
            found.add(canonical([lab[v] for v in range(n)]))
    return found


def from_components(n, edges):
    """Labels of the same divisions started from the connected components, a node without ties put in
    the first group; None for a network whose ties are in one component."""
    div, todo = le.Divisions(n, edges), []
    left = set(div.linked)
    while left:
        c, new = set(), {min(left)}
        while new:
            c |= new
            new = {b for a in new for b in left if div.a[a][b]} - c
        todo.append(frozenset(c))
        left -= c
    if len(todo) < 2:
        return None
    lab, k = [0] * n, 0
    while todo:
        g = todo.pop(0)
        signs = div.signs(g)
        if signs and div.raises(signs[0], signs[1] | signs[2]):
            todo += [signs[0], signs[1] | signs[2]]
            continue
        for v in g:
            lab[v] = k
        k += 1
    return lab


class Freedom(unittest.TestCase):
    def test_the_graph_of_seed_28492_has_its_four_partitions(self):
        div = le.Divisions(*S007)
        got = {canonical(p) for p in partitions(6) if div.valid(p)[0]}
        self.assertEqual(got, {(0, 1, 1, 1, 0, 0), (0, 1, 1, 1, 0, 1), (0, 0, 1, 1, 0, 0), (0, 0, 1, 1, 0, 1)})
        self.assertEqual(div.values(), [Fraction(7, 32)])
        self.assertTrue(div.free())

    def test_valid_is_exactly_the_enumeration(self):
        """All 203 partitions of six nodes, on graphs with and without a free node."""
        graphs = [S007, S030, (6, S007[1], None), (6, [(0, 1), (1, 2), (2, 3), (3, 4), (4, 5)], None),
                  (6, [(0, 1), (1, 2), (0, 2), (3, 4)], None), (6, [(0, 1), (0, 2), (1, 2), (2, 3), (3, 4)], None)]
        decided = 0
        for g in graphs:
            div = le.Divisions(*g)
            try:
                div.values()
            except le.Unresolved:
                continue
            decided += 1
            got = {canonical(p) for p in partitions(6) if div.valid(p)[0]}
            self.assertEqual(got, naive(*g), g)
            self.assertLess(len(got), 203)
        self.assertGreaterEqual(decided, 4)

    def test_a_start_from_the_components_is_no_answer_of_its_own(self):
        """igraph's default starts from the connected components (fuzz.md, C36). On s007_gnp_sparse of run
        51487411147 the leading eigenvector of the whole network puts node 7 with 1 and 2; igraph's
        partition, of higher modularity, is not one the method reaches."""
        div = le.Divisions(8, [(0, 3), (0, 5), (0, 6), (1, 2), (3, 4), (3, 5), (3, 6), (4, 6), (5, 7)])
        self.assertEqual(div.valid([0, 1, 1, 0, 0, 0, 0, 2]), (True, ""))
        ok, why = div.valid([0, 1, 1, 2, 2, 0, 2, 0])
        self.assertFalse(ok)
        self.assertIn("opposite sign", why)
        self.assertEqual([round(float(x), 8) for x in div.values()], [0.17901235])
        rng, seen = np.random.default_rng(36), {True: 0, False: 0}
        while min(seen.values()) < 12:
            n = int(rng.integers(5, 9))
            edges = [(a, b) for a in range(n) for b in range(a + 1, n) if rng.random() < 0.3]
            try:
                le.Divisions(n, edges).values()             # every division met is determined
                start = from_components(n, edges)
                if start is None:
                    continue
                right = naive(n, edges, None)
                self.assertEqual(le.Divisions(n, edges).valid(start)[0], canonical(start) in right, (n, edges))
            except le.Unresolved:
                continue
            seen[canonical(start) in right] += 1

    def test_modularities(self):
        params = {"fn": "leading_eigen", "weighted": False}
        div = le.of_graph(params, *S030, False)
        self.assertEqual(div.values(), [Fraction(1, 9), Fraction(1, 6)])
        for q, ok in ((1 / 9, True), (1 / 6, True), (0.0, False), (1 / 9 + 1e-9, False), (0.25, False),
                      (float("nan"), False)):
            self.assertEqual(le.check(div, params, [q], 1e-12, 1e-14)[0], ok, q)
        self.assertFalse(le.check(div, params, [1 / 9, 1 / 6], 1e-12, 1e-14)[0])
        # one attainable modularity: the value is unique and compared as any other
        self.assertIsNone(le.of_graph(dict(params, weighted=True), *S007, False))


class AnyProcessor(unittest.TestCase):
    """The eigensolver's rounding differs by processor. Planted here: an error of 1e-9 in every component of every vector, a
    thousand times the threshold of a zero. The judge's answers may not depend on it."""

    def noisy(self, size=1e-9):
        rng, eigh = np.random.default_rng(7), np.linalg.eigh

        def solve(b):
            vals, vecs = eigh(b)
            return vals, vecs + size * rng.uniform(-1, 1, vecs.shape)
        return mock.patch.object(np.linalg, "eigh", solve)

    def test_a_component_of_zero_is_zero_under_any_rounding(self):
        path = [(i, i + 1) for i in range(426)]
        with self.noisy():
            div = le.of_graph({"fn": "leading_eigen", "output": "membership"}, 427, path, None, False)
            self.assertIsNotNone(div)
            self.assertEqual(div.signs(frozenset(range(427)))[2], frozenset({213}))
        with self.noisy(), mock.patch.object(le, "sharpened", lambda a, k, m, nodes, vals, vecs: vecs[:, -1] / np.abs(vecs[:, -1]).max()):
            self.assertRaises(le.Unresolved, le.Divisions(427, path).signs, frozenset(range(427)))       # the noise alone

    def test_ties_in_proportion_to_the_strengths_divide_nothing(self):
        """Every tie of 0.1 and self-loops of half of it: B(g) is 0, and its rounding is no eigenvalue above 0."""
        import groups_definition_oracle as groups
        for n in range(2, 8):
            edges = [(i, j) for i in range(n) for j in range(i, n)]
            ws = [0.1 / (2 if i == j else 1) for i, j in edges]
            self.assertIsNone(le.Divisions(n, edges, ws).signs(frozenset(range(n))), n)
            fx = common.Fixture("plant", n, False, True, [], [i for i, _j in edges], [j for _i, j in edges], ws)
            self.assertEqual(groups.leading_eigen(fx, True, "membership"), [0] * n)

    def test_ties_all_but_in_proportion_have_no_vector_in_double_precision(self):
        """Ties within some 1e-12 of proportion to the strengths: B(g) has an eigenvalue above 0, and is far smaller than
        the terms it is the difference of. The solver put node 3 with 4 and 5; in 40 digits it belongs with 0, 1, 2 and 6."""
        import groups_definition_oracle as groups
        ws = [0.00500000000000045, 0.03000000000003507, 0.010000000000018492, 0.010000000000003213,
              0.02000000000001567, 0.03000000000003272, 0.010000000000009675, 0.045000000000030724,
              0.030000000000034544, 0.030000000000023314, 0.06000000000008416, 0.09000000000005427,
              0.030000000000027203, 0.0050000000000046336, 0.010000000000017594, 0.0200000000000136,
              0.030000000000048013, 0.01000000000000931, 0.005000000000001368, 0.020000000000031437,
              0.030000000000036522, 0.010000000000011604, 0.02000000000003179, 0.06000000000010749,
              0.020000000000017865, 0.045000000000089975, 0.03000000000001987, 0.005000000000009426]
        edges = [(i, j) for i in range(7) for j in range(i, 7)]
        self.assertRaises(le.Unresolved, le.Divisions(7, edges, ws).signs, frozenset(range(7)))
        fx = common.Fixture("plant", 7, False, True, [], [i for i, _j in edges], [j for _i, j in edges], ws)
        self.assertRaises(groups.Degenerate, groups.leading_eigen, fx, True, "membership")

    def test_a_small_component_that_is_not_zero_stays_undecided(self):
        """A path of five whose last tie is 1 + 1e-9: the middle node's component is small, and it has a sign."""
        for weight, zero in ((1.0, True), (1 + 1e-9, False)):
            with self.noisy(1e-10):
                div = le.Divisions(5, [(i, i + 1) for i in range(4)], [1.0, 1.0, 1.0, weight])
                if zero:
                    self.assertEqual(div.signs(frozenset(range(5)))[2], frozenset({2}))
                else:
                    self.assertRaises(le.Unresolved, div.signs, frozenset(range(5)))

    def test_a_vector_that_cannot_be_worked_out_is_refused(self):
        with self.noisy(1e-9), mock.patch.object(le, "sharpened", lambda *a: None):
            self.assertRaises(le.Unresolved, le.Divisions(5, [(i, i + 1) for i in range(4)]).signs, frozenset(range(5)))


class PlantedWrongPartitions(unittest.TestCase):
    PARAMS = {"fn": "leading_eigen", "weighted": True, "output": "membership"}

    def test_a_long_path_whose_parts_have_a_middle_node(self):
        """A path of 427 nodes (seed 20261225000), where the definition cuts one part of 43 nodes as 21 and 22 and igraph as 22
        and 21: the node in the middle has component zero. A cut one node on is no answer."""
        sizes = [24, 20, 16, 16, 26, 26, 21, 21, 22, 21, 22, 21, 22, 21, 26, 26, 16, 16, 20, 24]       # the definition's
        igraph = [24, 20, 16, 16, 26, 26, 21, 22, 21, 21, 21, 22, 22, 21, 26, 26, 16, 16, 20, 24]
        div = le.of_graph({"fn": "leading_eigen", "output": "membership"}, 427, [(i, i + 1) for i in range(426)], None, False)
        labels = lambda s: [c for c, k in enumerate(s) for _ in range(k)]  # noqa: E731
        for s in (sizes, igraph):
            self.assertTrue(div.valid(labels(s))[0], s)
            for at in (0, 6, 11):
                wrong = list(s)
                wrong[at], wrong[at + 1] = wrong[at] + 2, wrong[at + 1] - 2
                self.assertFalse(div.valid(labels(wrong))[0], (s, at))

    def test_the_limit_is_each_answers_own(self):
        """A path of nine nodes, a right partition of which takes three assignments: judged a second time it is as right."""
        div = le.of_graph({"output": "membership"}, 9, [(i, i + 1) for i in range(8)], None, False)
        with mock.patch.object(le, "MAX_WORK", 3):
            for _ in range(3):
                self.assertTrue(le.check(div, {"output": "membership"}, [0, 0, 0, 0, 1, 1, 2, 2, 2], 0, 0)[0])

    def test_wrong_partitions_of_the_graph_of_seed_28492(self):
        div = le.of_graph(self.PARAMS, *S007, False)
        for why, bad in (("node 3, of negative component, with 0 and 4", [0, 0, 1, 0, 0, 0]),
                         ("the free node in a group of its own", [0, 2, 1, 1, 0, 0]),
                         ("the node without ties in a group of its own", [0, 0, 1, 1, 0, 2]),
                         ("no division", [0, 0, 0, 0, 0, 0]),
                         ("a division too many", [0, 0, 1, 2, 0, 0]),
                         ("a node without a label", [0, 0, 1, 1, 0, float("nan")]),
                         ("a node left out", [0, 0, 1, 1, 0])):
            self.assertFalse(le.check(div, self.PARAMS, bad, 0, 0)[0], why)
        self.assertEqual(le.check(div, self.PARAMS, [7, 7, 3, 3, 7, 3], 0, 0), (True, ""))


class Corpus(unittest.TestCase):
    def test_the_manifest_lists_exactly_the_fixtures_with_a_free_node(self):
        """The definition's undefined_on of the partition is the classifier's list, no hand choice, and
        the modularity is unique on every fixture (so that entry declares none)."""
        man = common.load_area("groups")
        found = [f for f in common.fixture_names()
                 if le.not_unique(man["leading_eigen_membership"]["params"], os.path.join(FIXTURES, f)) is not None]
        self.assertEqual(sorted(found), sorted(FREE))
        self.assertEqual(sorted(man["leading_eigen_membership"]["oracles"]["definition"]["undefined_on"]), sorted(FREE))
        for entry in ("leading_eigen", "leading_eigen_weighted"):
            self.assertEqual([f for f in common.fixture_names() if le.not_unique(
                man[entry]["params"], os.path.join(FIXTURES, f)) is not None], [])

    def meta(self, fixture):
        return {"decl": "subspace", "special": None, "mode": "partition", "fixture": fixture,
                "params": {"fn": "leading_eigen", "weighted": False, "output": "membership"},
                "subspace": {"dir": os.path.join(FIXTURES, fixture), "uniqueness": "leading_eigen", "rel": 0.0,
                             "abs": 0.0, "golden_cell": None}}

    def test_the_verify_lane_accepts_the_definitions_partition_and_refuses_a_moved_node(self):
        for fixture in FREE:
            m = self.meta(fixture)
            with open(os.path.join(ROOT, "harness", "golden", "definition", fixture,
                                   "leading_eigen_membership.csv"), encoding="utf-8") as f:
                good = [float(x) for x in f.read().split()[1:]]
            tol = {"abs": 0.0, "rel": 0.0}
            out, detail, cls = verify.settle(m, good, [], tol, None, None)
            self.assertEqual((out, cls), (Outcome.match, verify.SUBSPACE_CHECKED), detail)
            div = le.not_unique(m["params"], m["subspace"]["dir"])
            moved = 0
            first = div.signs(frozenset(div.linked))
            for v in sorted(first[0])[:3]:
                bad = list(good)
                bad[v] = good[min(first[1])]
                out, _d, _c = verify.settle(m, bad, [], tol, None, None)
                moved += out == Outcome.mismatch_value
            self.assertEqual(moved, min(3, len(first[0])), fixture)
            self.assertEqual(verify.settle(m, good[:-1], [], tol, None, None)[0], Outcome.mismatch_shape)
            self.assertEqual(verify.settle(m, [float("nan")] * len(good), [], tol, None, None)[0],
                             Outcome.mismatch_value)


if __name__ == "__main__":
    unittest.main()
