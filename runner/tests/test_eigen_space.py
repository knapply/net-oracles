"""runner/eigen_space.py: where the leading eigenvalue is repeated the vectors of its eigenspace are answers and nothing
else is. s061_power_law of fuzz seed 20270111333: a triangle with weights 1, 1, -1 and a node tied by weight 0."""
import json
import math
import os
import random
import sys
import tempfile
import types
import unittest
from fractions import Fraction

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [ROOT, os.path.join(ROOT, "harness"), os.path.join(ROOT, "harness", "oracles")]

try:
    import numpy as np
    import topography_definition_oracle as topo
    import eigenvectors_definition_oracle as pairs
    import graph_matrices_definition_oracle as matrices
except ImportError:      # pragma: no cover
    np = None

from runner import candidate, cells, eigen_space as es, exact_roots, hits_spectrum, not_unique, references, verify  # noqa: E402
from runner.schema import Outcome  # noqa: E402

EDGES, WEIGHTS = [(2, 0), (0, 1), (1, 3), (1, 2)], [1.0, 1.0, 0.0, -1.0]
PARAMS = {"fn": "eigenvector", "mode": "in", "weighted": True, "scale": "unit", "loops": "once"}
TOL = (1e-9, 1e-10)


def unit(*x):
    size = math.sqrt(sum(v * v for v in x))
    return [v / size for v in x]


GOOD = (unit(2, 1, 1, 0), unit(1, 1, 0, 0), unit(1, 0, 1, 0), unit(1, 3, -2, 0))
BAD = {"the eigenvalue -2": unit(-1, 1, 1, 0), "one element off": unit(2, 1, 1.001, 0), "the node without a tie": unit(2, 1, 1, 0.01),
       "too short": [0.9 * v for v in GOOD[0]], "the sign": [-v for v in GOOD[0]], "zero": [0.0] * 4,
       "a value short": GOOD[1][:3], "no number at two of four": [math.nan] * 2, "a number among none": [math.nan, 1.0, math.nan, math.nan]}


@unittest.skipIf(np is None, "numpy")
class EigenSpace(unittest.TestCase):
    def space(self, edges=EDGES, weights=WEIGHTS, n=4, directed=False, **params):
        return es.of_graph(dict(PARAMS, **params), n, edges, weights, directed)

    def test_the_vectors_of_the_space_and_no_other(self):
        sp = self.space()
        self.assertEqual((sp.count, round(sp.value, 12), round(sp.resolvent, 12)), (2, 1, 1))
        for x in GOOD:
            self.assertEqual(es.check(sp, PARAMS, x, *TOL), (True, ""), x)
        for what, x in BAD.items():
            self.assertFalse(es.check(sp, PARAMS, x, *TOL)[0], what)

    def test_only_an_exact_repetition_of_a_positive_leading_value(self):
        self.assertIsNone(self.space(weights=[1.0, 1.0, 0.0, 1.0]))                    # 2, -1, -1
        self.assertIsNone(self.space(weights=[1.0, 1.0, 0.0, -1.0 + 2.0 ** -52]))      # apart by a rounding, not equal
        self.assertIsNone(self.space(weights=[0.0] * 4))
        self.assertIsNone(self.space(directed=True))                                   # a digraph with a negative weight
        self.assertEqual(self.space(weighted=False, edges=[(0, 1), (2, 3)]).count, 2)

    def test_two_equal_components_with_positive_weights_take_no_negative_element(self):
        sp = self.space(edges=[(0, 1), (2, 3)], weights=[2.0, 2.0])
        self.assertTrue(es.check(sp, PARAMS, unit(1, 1, 3, 3), *TOL)[0])
        self.assertFalse(es.check(sp, PARAMS, unit(-1, -1, 3, 3), *TOL)[0])
        self.assertFalse(es.check(sp, PARAMS, unit(1, 2, 3, 3), *TOL)[0])

    def test_what_an_iteration_may_leave_is_its_stopping_rule_s(self):
        sp = self.space()
        left = es.left_by(sp, 1e-14)
        self.assertLess(left, 2e-13)
        self.assertEqual(es.left_by(sp, None), 0.0)
        off = unit(2, 1, 1 + 1e-6, 0)
        self.assertFalse(es.check(sp, PARAMS, off, 0.0, 0.0, left)[0])
        self.assertTrue(es.check(sp, PARAMS, off, 0.0, 0.0, 2e-6)[0])
        self.assertEqual(es.left_by(sp, 1e-6), 0.0)                                    # too much to say anything

    def test_the_definition_gives_no_value_there(self):
        rng, seen = random.Random(5), 0
        for _ in range(1500):
            n = rng.randint(2, 7)
            edges = [(u, v) for u in range(n) for v in range(u, n) if rng.random() < 0.6]
            if not edges:
                continue
            ws = [float(rng.choice((-1, 0, 1, 1, 2))) for _ in edges]
            sp = self.space(edges=edges, weights=ws, n=n)
            fx = types.SimpleNamespace(n=n, directed=False, weighted=True, src=[u for u, _v in edges], tgt=[v for _u, v in edges],
                                       weights=ws)
            if sp is not None:
                seen += 1
                self.assertIsNone(topo.eigenvector(fx, PARAMS), (edges, ws))
        self.assertGreater(seen, 20)

    def test_a_candidate_is_judged_by_it(self):
        with tempfile.TemporaryDirectory() as d:
            settle = settler(d, 4, EDGES, WEIGHTS, False, PARAMS, "eigenvector", "subspace")
            for x in GOOD:
                self.assertEqual(settle(x)[::2], (Outcome.match, verify.SUBSPACE_CHECKED), x)
            for what, x in BAD.items():
                self.assertIn(settle(x)[0], (Outcome.mismatch_value, Outcome.mismatch_shape), what)

    def test_no_value_is_right_where_the_entry_says_there_is_none(self):
        # the texts of these entries say "no value where several vectors fit", and the definition gives none there
        # (test_the_definition_gives_no_value_there): an answer of None, or of no number at any node, is what is written
        with tempfile.TemporaryDirectory() as d:
            settle = settler(d, 4, EDGES, WEIGHTS, False, PARAMS, "eigenvector", "subspace")
            for none in ([cells.NA], [cells.NA] * 4, [math.nan] * 4):
                self.assertEqual(settle(none), (Outcome.match, "not uniquely defined: " + verify.NONE_GIVEN, verify.SUBSPACE_CHECKED))
        with tempfile.TemporaryDirectory() as d:
            pair = settler(d, 4, [(0, 1), (2, 3)], None, True, {"fn": "nxp_hits"}, "hits_pair", "subspace")
            self.assertEqual(pair([cells.NA])[0], Outcome.match)
            self.assertEqual(pair([cells.NA] * 4)[0], Outcome.mismatch_shape)
        # hubs or authorities alone: the entry says that any vector of the space will do, so none is no answer
        m = {"decl": "subspace", "special": None, "mode": "values", "fixture": "cycle7_dir", "params": {"fn": "hits", "which": "hubs", "loops": "once", "scale": "max"},
             "subspace": {"dir": os.path.join(ROOT, "harness", "fixtures", "cycle7_dir"), "uniqueness": "hits", "rel": 1e-9, "abs": 1e-9, "golden_cell": None}}
        self.assertEqual(verify.subspace_outcome(m, [1.0] * 7)[0], Outcome.match)
        self.assertEqual(verify.subspace_outcome(m, [cells.NA])[0], Outcome.mismatch_shape)
        self.assertEqual(verify.subspace_outcome(m, [math.nan] * 7)[0], Outcome.mismatch_value)


def settler(d, n, edges, weights, directed, params, kind, decl, ref=(), tol=TOL):
    """verify.settle of an answer on a network written to the directory d."""
    with open(os.path.join(d, "meta.json"), "w", encoding="utf-8") as f:
        json.dump({"n": n, "directed": directed, "weighted": weights is not None, "tags": ["twomode"]}, f)
    with open(os.path.join(d, "edges.csv"), "w", encoding="utf-8") as f:
        f.write("from,to" + (",weight" if weights else "") + "\n")
        f.writelines(f"{u},{v}" + (f",{weights[i]}" if weights else "") + "\n" for i, (u, v) in enumerate(edges))
    meta = {"decl": decl, "special": None, "mode": "values", "fixture": "g", "params": params,
            "subspace": {"dir": d, "uniqueness": kind, "rel": tol[0], "abs": tol[1], "golden_cell": None}}
    return lambda x: verify.settle(meta, list(x), list(ref), {"abs": tol[1], "rel": tol[0]}, None, None)


ENTRIES = {
    "eigenvector": {"fn": "eigenvector", "mode": "in", "scale": "max", "loops": "twice"},
    "eigenvector_networkx": {"fn": "eigenvector", "mode": "in", "scale": "unit", "loops": "once"},
    "eigenvector_undirected": {"fn": "eigenvector", "mode": "all", "scale": "max", "loops": "twice"},
    "eigenvector_sna": {"fn": "eigenvector", "mode": "out", "scale": "unit", "loops": "ignore", "simple": True},
    "eigenvector_ucinet": {"fn": "eigenvector", "mode": "all", "scale": "unit", "loops": "ignore", "symmetrize": True},
    "nxp_eigenvector": {"fn": "nxp_eigenvector"},
}
# two circles of three arcs, joined by nothing, and an arc from the second to a node of its own
CIRCLES = [(0, 1), (1, 2), (2, 0), (3, 4), (4, 5), (5, 3), (5, 6)]


@unittest.skipIf(np is None, "numpy")
class PartsWithOneRoot(unittest.TestCase):
    """The vectors of the parts of a network that share the leading eigenvalue, and their mixtures."""

    def scaled(self, x, params):
        x = np.array(x, dtype=float)
        return list(x / (x.max() if params.get("scale") == "max" else np.linalg.norm(x)))

    def test_every_entry_on_two_circles(self):
        first, second = [1, 1, 1, 0, 0, 0, 0], [0, 0, 0, 1, 1, 1, 1]
        for name, params in ENTRIES.items():
            whole = params.get("mode") == "all"
            edges = CIRCLES[:6] if whole else CIRCLES
            tail = [0, 0, 0, 1, 1, 1, 0] if whole or params.get("mode") == "out" else second
            sp = es.of_graph(params, 7, edges, None, True)
            self.assertEqual(sp.count, 2, name)
            with tempfile.TemporaryDirectory() as d:
                settle = settler(d, 7, edges, None, True, params, "eigenvector", "subspace")
                for w in ((1, 0), (0, 1), (1, 3), (1, 1)):
                    x = self.scaled([w[0] * a + w[1] * b for a, b in zip(first, tail)], params)
                    self.assertEqual(settle(x)[::2], (Outcome.match, verify.SUBSPACE_CHECKED), (name, w))
                for bad in ([1, 1, 1, 1, 1, 1.001, tail[6]], [1, 1, 1, -.5, -.5, -.5, -.5 * tail[6]], [1] * 6 + [1.5 - tail[6]]):
                    self.assertEqual(settle(self.scaled(bad, params))[0], Outcome.mismatch_value, (name, bad))
                self.assertEqual(settle([2 * v for v in x])[0], Outcome.mismatch_value, name)

    def test_a_part_that_feeds_the_other_leaves_one_vector(self):
        """0 <-> 1 -> 2 <-> 3: both circles have the root 1, and the one vector without negative elements is (0, 0, 1, 1)."""
        params = ENTRIES["eigenvector_networkx"]
        self.assertIsNone(es.of_graph(params, 4, [(0, 1), (1, 0), (1, 2), (2, 3), (3, 2)], None, True))
        self.assertEqual(es.of_graph(params, 4, [(0, 1), (1, 0), (2, 3), (3, 2)], None, True).count, 2)

    def test_roots_that_are_near_and_not_equal(self):
        w = [2.0, 2.0, 2.0, 2.0 + 2.0 ** -40]
        edges = [(0, 1), (1, 0), (2, 3), (3, 2)]
        params = dict(PARAMS)
        self.assertIsNone(es.of_graph(params, 4, edges, w, True))
        self.assertEqual(es.of_graph(params, 4, edges, [1.0, 4.0, 2.0, 2.0], True).count, 2)      # both the root 2

    def test_a_random_start_ends_in_the_space_and_the_definition_gives_none(self):
        rng, seen = random.Random(11), {True: 0, False: 0}
        for k in range(1500):
            directed, n = bool(k % 2), rng.randint(4, 8)
            edges = [(u, v) for u in range(n) for v in range(n) if (directed or u <= v) and u // 3 == v // 3 and rng.random() < 0.7]
            edges += [(u, v) for u in range(n) for v in range(n) if directed and u // 3 < v // 3 and rng.random() < 0.05]
            params = dict(ENTRIES["eigenvector_networkx"])
            sp = es.of_graph(params, n, edges, None, directed)
            if sp is None or math.isinf(sp.resolvent):
                continue
            seen[directed] += 1
            fx = types.SimpleNamespace(n=n, directed=directed, weighted=False, src=[u for u, _v in edges], tgt=[v for _u, v in edges],
                                       weights=None)
            self.assertIsNone(topo.eigenvector(fx, params), edges)
            m = np.array(es.leading_matrix(params, n, edges, None, directed)[0], dtype=float) + np.eye(n)
            x = np.array([rng.random() + 0.01 for _ in range(n)])
            for _ in range(4000):
                x = m @ x
                x = x / np.linalg.norm(x)
            self.assertEqual(es.check(sp, params, list(x), *TOL), (True, ""), edges)
        self.assertGreater(min(seen.values()), 20)

    def test_negative_weights_with_the_largest_element_1(self):
        params = {"fn": "eigenvector", "mode": "in", "weighted": True, "scale": "max", "loops": "twice"}
        with tempfile.TemporaryDirectory() as d:
            settle = settler(d, 4, EDGES, WEIGHTS, False, params, "eigenvector", "subspace")
            for x in ([1, .5, .5, 0], [1, 1, 0, 0], [1 / 3, 1, -2 / 3, 0]):
                self.assertEqual(settle(x)[0], Outcome.match, x)
            for x in ([1, .5, .501, 0], [-1, 1, 1, 0], [.9, .45, .45, 0], [-1 / 3, -1, 2 / 3, 0]):
                self.assertEqual(settle(x)[0], Outcome.mismatch_value, x)

    def test_two_modes_and_a_centralization(self):
        edges = [(0, 3), (1, 3), (2, 4), (2, 5)]           # two paths of three nodes, the same root
        params = {"fn": "twomode", "measure": "eigenvector"}
        r = math.sqrt(0.5)
        with tempfile.TemporaryDirectory() as d:
            settle = settler(d, 6, edges, None, False, params, "eigenvector", "subspace", tol=(1e-12, 1e-14))
            for c in (0.0, 0.6, 1.0):
                e = math.sqrt(1 - c * c)
                self.assertEqual(settle([c * r, c * r, e, c, e * r, e * r])[0], Outcome.match, c)
            for bad in ([.6 * r, .6 * r, .8, .8, .6 * r, .6 * r], [.5, .5, r, 1, 0, 0], [-r, -r, 0, -1, 0, 0]):
                self.assertEqual(settle(bad)[0], Outcome.mismatch_value, bad)
        self.assertEqual(es.of_graph(params, 6, edges, None, False).count, 2)
        # a triangle beside a triangle and a node: the other triangle's scores are anywhere from 0 to 1
        params = {"fn": "centralization_eigenvector", "normalized": True}
        with tempfile.TemporaryDirectory() as d:
            settle = settler(d, 7, [(0, 1), (1, 2), (2, 0), (3, 4), (4, 5), (5, 3)], None, False, params, "eigenvector", "subspace")
            for x in (0.2, 0.5, 0.8):
                self.assertEqual(settle([x])[0], Outcome.match, x)
            for x in (0.199, 0.801, math.nan):
                self.assertEqual(settle([x])[0], Outcome.mismatch_value, x)

    def test_hubs_and_authorities_together(self):
        edges, params = [(0, 1), (2, 3)], {"fn": "nxp_hits"}
        with tempfile.TemporaryDirectory() as d:
            settle = settler(d, 4, edges, None, True, params, "hits_pair", "subspace")
            for good in ([1, 0, 0, 0, 0, 1, 0, 0], [.25, 0, .75, 0, 0, .25, 0, .75]):
                self.assertEqual(settle(good)[0], Outcome.match, good)
            for bad in ([1, 0, 0, 0, 0, 0, 0, 1], [.25, 0, .75, 0, 0, .75, 0, .25], [.9, .1, 0, 0, 0, 1, 0, 0], [2, 0, 0, 0, 0, 2, 0, 0]):
                self.assertEqual(settle(bad)[0], Outcome.mismatch_value, bad)
            self.assertIsNone(not_unique.find({"uniqueness": "hits_pair", "params": params}, os.path.join(ROOT, "harness", "fixtures", "karate")))


@unittest.skipIf(np is None, "numpy")
class VectorsWhereTheReferenceHasNone(unittest.TestCase):
    """The star of five nodes: Laplacian 0, 1, 1, 1, 5, adjacency -2, 0, 0, 0, 2."""
    STAR = [(0, 1), (0, 2), (0, 3), (0, 4)]
    GOOD, OFF = unit(0, -1, 1, 0, 0), unit(0, -1, 1.001, 0, 0)

    def test_a_fiedler_vector(self):
        for normalized in (False, True):
            params = {"fn": "gm_fiedler", "output": "vector", "normalized": normalized}
            fx = types.SimpleNamespace(n=5, directed=False, weighted=False, src=[0] * 4, tgt=[1, 2, 3, 4], weights=None)
            ref = matrices.compute(fx, params)
            self.assertTrue(len(ref) == 1 and cells.is_na(ref[0]))
            with tempfile.TemporaryDirectory() as d:
                settle = settler(d, 5, self.STAR, None, False, params, "eigenpairs", None, ref)
                self.assertEqual(settle([cells.NA])[::2], (Outcome.match, "match"))
                for good in (self.GOOD, unit(0, -1, -1, 1, 1), unit(0, 0, -3, 1, 2)):
                    self.assertEqual(settle(good)[::2], (Outcome.match, verify.SUBSPACE_CHECKED), good)
                for bad in (self.OFF, [-v for v in self.GOOD], [2 * v for v in self.GOOD], unit(1, 1, 1, 1, 1), [math.nan] * 5, [0.5]):
                    self.assertIn(settle(bad)[0], (Outcome.mismatch_value, Outcome.mismatch_shape), bad)

    def test_the_pairs_of_a_matrix(self):
        params = {"fn": "graph_eigenvectors", "kind": "laplacian", "count": 3, "end": "smallest"}
        fx = types.SimpleNamespace(n=5, directed=False, weighted=False, src=[0] * 4, tgt=[1, 2, 3, 4], weights=None)
        ref = pairs.eigenpairs(fx, params)
        self.assertEqual(sum(map(cells.is_na, ref)), 10)
        head, one, two = ref[:11], unit(0, 1, -1, 0, 0), unit(0, 1, 1, -2, 0)
        turned = unit(0, 1, 1, -2.0, 0)
        turned = [-v for v in turned]                       # the largest element positive
        with tempfile.TemporaryDirectory() as d:
            settle = settler(d, 5, self.STAR, None, False, params, "eigenpairs", None, ref, (1e-9, 1e-9))
            self.assertEqual(settle(ref)[::2], (Outcome.match, "match"))
            for good in (one + turned, one + [cells.NA] * 5, [cells.NA] * 5 + one):
                self.assertEqual(settle(head + good)[::2], (Outcome.match, verify.SUBSPACE_CHECKED), good)
            for bad in (one + one, one + two, unit(0, 1, -1.001, 0, 0) + turned, unit(1, 1, 1, 1, 1) + turned, [0.0] * 10,
                        [v / 2 for v in one] + turned):
                self.assertEqual(settle(head + bad)[0], Outcome.mismatch_value, bad)
            # the eigenvalues, the marks and the vector of a simple eigenvalue are compared as ever
            for i in (0, 1, 4, 7):
                moved = head[:]
                moved[i] += 0.01
                self.assertEqual(settle(moved + one + turned)[0], Outcome.mismatch_value, i)

    def test_every_kind_of_matrix_against_the_definition(self):
        rng, seen = random.Random(3), 0
        for k in range(600):
            n, kind = rng.randint(3, 7), ("adjacency", "laplacian", "normalized_laplacian", "signless_laplacian", "modularity")[k % 5]
            edges = [(u, v) for u in range(n) for v in range(u + (k % 2), n) if rng.random() < 0.6]
            ws = [float(rng.choice((1, 1, 1, 2))) for _ in edges]
            params = {"fn": "graph_eigenvectors", "kind": kind, "count": 3, "end": ("smallest", "largest")[k // 5 % 2], "weighted": True}
            fx = types.SimpleNamespace(n=n, directed=False, weighted=True, src=[u for u, _v in edges], tgt=[v for _u, v in edges], weights=ws)
            if not edges:
                continue
            ref, found = pairs.eigenpairs(fx, params), es.slots_of(params, n, edges, ws, False)
            places = {i for i, v in enumerate(ref) if cells.is_na(v)}
            self.assertEqual({s.start + j for s in found.slots for j in range(n)} if found else set(), places, (edges, ws, kind))
            if found:
                seen += 1
                self.assertTrue(all(s.proved for s in found.slots), (edges, ws, kind))
        self.assertGreater(seen, 100)

    def test_a_matrix_that_cancels_to_nothing_has_no_vectors(self):
        """s015_messy of fuzz seed 20270204888: two nodes with self-loops alone. The normalized Laplacian is 0; formed as
        1 - h a h it held 2.2e-16, and a share of that called its two eigenvalues, both 0, apart."""
        import eigenvectors_networkx_oracle as other
        nets = [(2, [(1, 1), (1, 1), (1, 1), (0, 0)], None), (3, [(0, 0)] * 3 + [(1, 1)] * 6 + [(2, 2)], None),
                (3, [(0, 0)] * 3 + [(1, 1)] * 2 + [(2, 2)], [0.1, 0.2, 0.3, 0.3, 0.3, 0.7])]
        for n, edges, ws in nets:
            fx = types.SimpleNamespace(n=n, directed=False, weighted=ws is not None, src=[u for u, _v in edges],
                                       tgt=[v for _u, v in edges], weights=ws)
            params = {"fn": "graph_eigenvectors", "kind": "normalized_laplacian", "count": 3, "end": "smallest", "weighted": ws is not None}
            for side in (pairs, other):
                got = side.eigenpairs(fx, params)
                self.assertLess(max(map(abs, got[:n])), 1e-15, (side.ORACLE, edges))
                self.assertEqual(got[n:2 * n], [0.0] * n, (side.ORACLE, edges))
                self.assertTrue(all(map(cells.is_na, got[2 * n:])), (side.ORACLE, edges))
            found = es.slots_of(params, n, edges, ws, False)
            self.assertEqual([s.proved for s in found.slots], [True] * n, edges)

    def test_the_size_of_the_terms_is_that_of_the_matrix_where_nothing_cancels(self):
        from harness.eigen_terms import size_of_terms
        ties = [(0, 1, 2.0), (1, 2, 1.0), (2, 0, 4.0), (2, 3, 1.0)]
        fx = types.SimpleNamespace(n=4, directed=False, weighted=True, src=[t[0] for t in ties], tgt=[t[1] for t in ties],
                                   weights=[t[2] for t in ties])
        for kind in ("adjacency", "laplacian", "signless_laplacian", "normalized_laplacian"):
            m = pairs.matrix(fx, kind, True)
            self.assertAlmostEqual(size_of_terms(4, ties, kind), float(np.abs(m).sum(axis=1).max()), 14, kind)
        self.assertEqual(size_of_terms(4, ties, "modularity"), 12.0)
        self.assertEqual(size_of_terms(2, [(0, 0, 0.5), (0, 0, -0.5)], "laplacian"), 2.0)
        self.assertEqual([size_of_terms(3, [], k) for k in ("laplacian", "normalized_laplacian", "modularity")], [1.0] * 3)

    def test_ties_too_far_apart_leave_the_fiedler_vector_open(self):
        """Two leaves at 1e-12 and 2e-12 beside a tie of 1e6: rounding of 1e-10 is all the solver gives of them."""
        fx = types.SimpleNamespace(n=4, directed=False, weighted=True, src=[0, 0, 0], tgt=[1, 2, 3], weights=[1e6, 1e-12, 2e-12])
        self.assertIsNone(matrices.fiedler(fx, True, False, "vector"))
        fx.weights = [1.0, 0.01, 0.02]
        self.assertEqual(len(matrices.fiedler(fx, True, False, "vector")), 4)

    def test_near_is_not_repeated_and_leaves_the_answer_open(self):
        w = [1.0, 1.0, 1.0 + 2.0 ** -40, 1.0]
        params = {"fn": "gm_fiedler", "output": "vector", "weighted": True}
        with tempfile.TemporaryDirectory() as d:
            settle = settler(d, 5, self.STAR, w, False, params, "eigenpairs", None, [cells.NA])
            self.assertEqual(settle(self.GOOD)[0], Outcome.undecided)
            self.assertEqual(settle(self.OFF)[0], Outcome.mismatch_shape)

    def test_plants_where_the_repetition_is_too_large_to_prove(self):
        """90 nodes and weights of 16 digits: three leaves of one weight w repeat the eigenvalue w, which the count of the
        roots does not prove in its time. A vector of the space is undecided there, in a class of its own and held to
        nothing; the plants, one of them in an undecided cell on purpose, are wrong as anywhere."""
        rng = random.Random(5)
        n, w = 90, 0.1234567890123457
        edges = [(0, v) for v in range(1, n)]
        ws = [w] * 3 + [1 + rng.random() for _ in range(n - 4)]
        params = {"fn": "graph_eigenvectors", "kind": "laplacian", "count": 3, "end": "smallest", "weighted": True}
        found = es.slots_of(params, n, edges, ws, False)
        self.assertEqual([s.proved for s in found.slots], [False, False])
        first = [n ** -0.5] * n
        one, two = ([0.0] * n for _ in range(2))
        one[1], one[2] = 0.5 ** 0.5, -0.5 ** 0.5
        two[1] = two[2] = -(1 / 6) ** 0.5
        two[3] = (2 / 3) ** 0.5
        head = [0.0, w, w]
        head += [1.0, 0.0, 0.0]                             # whether each eigenvalue is simple
        ref = head + first + [cells.NA] * (2 * n)
        with tempfile.TemporaryDirectory() as d:
            settle = settler(d, n, edges, ws, False, params, "eigenpairs", None, ref, (1e-9, 1e-9))
            got = settle(head + first + one + two)
            self.assertEqual(got[::2], (Outcome.undecided, verify.UNDECIDED), got)
            self.assertNotIn(verify.row_group(verify.UNDECIDED, {"mode": "values"}, "")[0], ("agreed", "estimate", "coarse"))
            peak = [x * 1.01 if i == 1 else x for i, x in enumerate(one)]
            beside = [0.007 if i == 50 else x for i, x in enumerate(one)]
            for what, x in {"the largest element 1% off": head + first + peak + two, "one element of a zero": head + first + beside + two,
                            "twice one vector": head + first + one + one, "half a vector": head + first + [v / 2 for v in one] + two,
                            "an eigenvalue": [0.0, w * 1.001, *head[2:]] + first + one + two,
                            "the simple vector": head + [first[0] * 1.01, *first[1:]] + one + two}.items():
                self.assertEqual(settle(x)[0], Outcome.mismatch_value, what)


class ExactRoots(unittest.TestCase):
    def test_the_count_is_that_of_the_fractions(self):
        rng = random.Random(7)
        for k in range(200):
            n = rng.randint(1, 7)
            a = [[Fraction(rng.choice((0, 0, 1, -1, 2, Fraction(1, 2)))) for _ in range(n)] for _ in range(n)]
            if k % 2:
                a = [[a[min(i, j)][max(i, j)] for j in range(n)] for i in range(n)]
            m, d = exact_roots.integers(a)
            p, q = exact_roots.charpoly(m), hits_spectrum._charpoly([[x * d for x in row] for row in a])
            self.assertEqual(p, q)
            x = Fraction(rng.randint(-30, 30), 7)           # no root: the roots that are fractions are whole numbers
            if x.denominator == 7:
                self.assertEqual(exact_roots.above(p, x), hits_spectrum._sign_changes_above(q, x))
            g = exact_roots.common(p, [i * c for i, c in enumerate(p)][1:]) if n > 1 else [1]
            self.assertEqual([Fraction(c, g[-1]) for c in g], hits_spectrum._gcd(q, [i * c for i, c in enumerate(q)][1:]) if n > 1 else [1])


class Entries(unittest.TestCase):
    def test_every_entry_of_these_measures_declares_it(self):
        import yaml
        seen = 0
        for f in os.listdir(os.path.join(ROOT, "harness", "manifest")):
            with open(os.path.join(ROOT, "harness", "manifest", f), encoding="utf-8") as fh:
                for name, e in (yaml.safe_load(fh) or {}).items():
                    p = (e.get("params") if isinstance(e, dict) else None) or {}
                    fn, due = p.get("fn"), None
                    if fn in ("eigenvector", "nxp_eigenvector", "centralization_eigenvector") or (fn == "twomode" and p.get("measure") == "eigenvector"):
                        due = "eigenvector"
                    elif fn == "graph_eigenvectors" or (fn == "gm_fiedler" and p.get("output") == "vector"):
                        due = "eigenpairs"
                    elif fn in ("hits", "nxp_hits"):
                        due = "hits" if fn == "hits" else "hits_pair"
                    if due:
                        seen += 1
                        self.assertEqual(e.get("uniqueness"), due, name)
        self.assertEqual(seen, 31)

    def test_the_plan_carries_it(self):
        cand = candidate.load(os.path.join(ROOT, "examples", "candidate-networkx"))
        refs_dir = os.path.join(ROOT, "harness")
        call = next(iter(cand.verify_entries.values()))
        names = ("eigenvector_networkx", "nxp_hits", "gm_fiedler_vector", "eig_adjacency_largest")
        cand.verify_entries.update(dict.fromkeys(names, call))
        b = verify.build(cand, refs_dir, references.label(refs_dir), {}, {}, {"two_triangles_isolate"}, "^(" + "|".join(names) + ")$",
                         emit=lambda s: None)
        got = {m["entry"]: (m["decl"], m["subspace"]["uniqueness"]) for m in b.meta.values()
               if m.get("oracle") == "definition" and m.get("subspace")}
        self.assertEqual(got, {"eigenvector_networkx": ("subspace", "eigenvector"), "nxp_hits": ("subspace", "hits_pair"),
                               "gm_fiedler_vector": (None, "eigenpairs"), "eig_adjacency_largest": (None, "eigenpairs")})


if __name__ == "__main__":
    unittest.main()
