"""HITS uniqueness (runner/hits_spectrum.py): the classifier against an independent dense
eigendecomposition of A^T A on every fixture and on seeded random graphs, against structural facts
(an undirected connected bipartite graph ties, a non-bipartite one does not), the subspace check on
every committed golden of a fixture whose value is not unique, and planted faults that the check
must catch: a value moved past the tolerance, scikit-network's clipped rounding residue, a vector of
another singular value, a wrong scale, a sign flip, NaN, a wrong length. The verify lane's subspace
rows and the evidence table are held here too."""
import json
import math
import os
import random
import sys
import unittest

import numpy as np

from runner import config, hits_spectrum as hs, verify
from runner.schema import Outcome

HARNESS = os.path.join(config.REPO, "harness")
FIXTURES = os.path.join(HARNESS, "fixtures")
GOLDEN = os.path.join(HARNESS, "golden")
ENTRIES = ("hits_hubs", "hits_authorities", "hits_hubs_networkx", "hits_authorities_networkx")


def _harness():
    if HARNESS not in sys.path:
        sys.path.insert(0, HARNESS)
    import common
    return common


def manifest():
    return {k: v for k, v in _harness().load_manifest().items() if k in ENTRIES}


def fixtures():
    return sorted(n for n in os.listdir(FIXTURES) if os.path.exists(os.path.join(FIXTURES, n, "meta.json")))


def eigh_multiplicity(a):
    """The multiplicity of the largest eigenvalue of A^T A by a dense symmetric eigendecomposition
    (another algorithm than the classifier's blockwise SVD): eigenvalues within 1e-9 relative."""
    w = np.linalg.eigvalsh(a.T @ a)
    top = w.max()
    return int(np.sum(w >= top * (1 - 1e-9))) if top > 0 else 0


def read(path):
    with open(path) as f:
        return [float(x) for x in f.read().split()[1:]]


class Classifier(unittest.TestCase):
    def test_every_fixture_matches_a_dense_eigendecomposition(self):
        for name in fixtures():
            for loops in ("twice", "once"):
                sp = hs.fixture_spectrum(os.path.join(FIXTURES, name), {"loops": loops})
                edges, w = hs.read_edges_csv(os.path.join(FIXTURES, name, "edges.csv"))
                meta = json.load(open(os.path.join(FIXTURES, name, "meta.json")))
                a = hs.hits_matrix(meta["n"], meta["directed"], edges, loops)
                with self.subTest(fixture=name, loops=loops):
                    self.assertEqual(sp.multiplicity, eigh_multiplicity(a))
                    want = "no_edges" if not a.any() else "unique" if sp.multiplicity == 1 else "not_unique"
                    self.assertEqual(sp.cls, want, sp.summary())

    def test_structure(self):
        """An undirected connected graph with an edge ties exactly when it is bipartite (its spectrum
        is symmetric, so lambda_max^2 = lambda_min^2); the tie is certified by a transposition."""
        import networkx as nx
        for name in fixtures():
            meta = json.load(open(os.path.join(FIXTURES, name, "meta.json")))
            edges, _w = hs.read_edges_csv(os.path.join(FIXTURES, name, "edges.csv"))
            if meta["directed"] or not edges:
                continue
            g = nx.MultiGraph()
            g.add_nodes_from(range(meta["n"]))
            g.add_edges_from(edges)
            core = g.subgraph([v for v in g if g.degree(v) > 0])
            if not nx.is_connected(core) or any(u == v for u, v in edges):
                continue
            sp = hs.fixture_spectrum(os.path.join(FIXTURES, name), {"loops": "twice"})
            with self.subTest(fixture=name):
                if nx.is_bipartite(core):
                    self.assertEqual((sp.cls, sp.multiplicity), ("not_unique", 2), sp.summary())
                    self.assertTrue("transposed" in sp.certificate or "equal" in sp.certificate)
                else:
                    self.assertEqual(sp.cls, "unique", sp.summary())

    def test_seeded_random_graphs_match_a_dense_eigendecomposition(self):
        rng = random.Random(20261220)
        for _ in range(400):
            n = rng.randint(1, 12)
            directed = rng.random() < 0.5
            edges = [(rng.randrange(n), rng.randrange(n)) for _ in range(rng.randint(0, 2 * n))]
            a = hs.hits_matrix(n, directed, edges, rng.choice(("twice", "once")))
            sp = hs.classify(a)
            with self.subTest(n=n, directed=directed, edges=edges):
                self.assertEqual(sp.multiplicity, eigh_multiplicity(a))
                self.assertIn(sp.cls, ("no_edges", "unique") if sp.multiplicity <= 1 else ("not_unique",))

    def test_directed_cycle_and_isomorphic_components(self):
        sp = hs.classify(hs.hits_matrix(5, True, [(i, (i + 1) % 5) for i in range(5)]))
        self.assertEqual((sp.cls, sp.multiplicity, sp.sigma1), ("not_unique", 5, 1.0))
        tri = [(0, 1), (1, 2), (2, 0)]
        sp = hs.classify(hs.hits_matrix(6, False, tri + [(u + 3, v + 3) for u, v in tri]))
        self.assertEqual((sp.cls, sp.multiplicity), ("not_unique", 2))

    def test_an_exact_tie_between_blocks_of_different_shapes_is_certified(self):
        """A 3 x 2 block and a 1 x 3 block, both with sigma_1 = sqrt 3: not isomorphic, so the tie is
        certified by the characteristic polynomials of the Gram matrices; a weight changed by 2^-52
        breaks the exact tie and leaves it unresolved."""
        arcs = [(5, 3), (3, 6), (3, 5), (6, 4), (3, 1), (7, 0), (2, 10), (11, 10), (2, 4)]
        sp = hs.classify(hs.hits_matrix(12, True, arcs))
        self.assertEqual((sp.cls, sp.multiplicity), ("not_unique", 2), sp.summary())
        self.assertIn("exact arithmetic", sp.certificate if isinstance(sp.certificate, str) else sp.summary())
        a = hs.hits_matrix(12, True, arcs)
        a[3, 1] = 1.0 + 2.0 ** -52
        self.assertEqual(hs.classify(a).cls, "unresolved")

    def test_the_isomorphism_certificate_agrees_with_networkx(self):
        """same_spectrum_exactly's own matcher (NumPy alone) against NetworkX's GraphMatcher on random
        weighted matrices, their row and column permutations, one entry changed, and the 2-regular
        pair that colour refinement cannot split (a 12-cycle against two 6-cycles, as bipartite
        matrices): only backtracking separates them."""
        import networkx as nx
        from networkx.algorithms.isomorphism import GraphMatcher

        def nx_iso(z, y):
            def g(m):
                h = nx.Graph()
                h.add_nodes_from((("r", i) for i in range(m.shape[0])), side=0)
                h.add_nodes_from((("c", j) for j in range(m.shape[1])), side=1)
                for i, j in zip(*np.nonzero(m)):
                    h.add_edge(("r", int(i)), ("c", int(j)), w=float(m[i, j]))
                return h
            return z.shape == y.shape and GraphMatcher(
                g(z), g(y), node_match=lambda p, q: p["side"] == q["side"],
                edge_match=lambda p, q: p["w"] == q["w"]).is_isomorphic()
        rng = np.random.default_rng(11)
        seen = {True: 0, False: 0}
        for _ in range(300):
            r, c = rng.integers(1, 8, 2)
            x = (rng.random((r, c)) < 0.4) * rng.integers(1, 3, (r, c)).astype(float)
            y = x[rng.permutation(r)][:, rng.permutation(c)].copy()
            if rng.random() < 0.5 and y.any():
                i, j = np.argwhere(y)[rng.integers(len(np.argwhere(y)))]
                k, m = rng.integers(r), rng.integers(c)
                y[i, j], y[k, m] = y[k, m], y[i, j]
            want = nx_iso(x, y)
            self.assertEqual(hs._isomorphic(x, y), want, (x.tolist(), y.tolist()))
            seen[want] += 1
        self.assertGreater(min(seen.values()), 50, seen)

        def cycles(*lengths):           # bipartite matrix of disjoint even cycles, rows the even nodes
            blocks = []
            for L in lengths:
                h = L // 2
                b = np.zeros((h, h))
                for i in range(h):
                    b[i, i] = b[i, (i + 1) % h] = 1.0
                blocks.append(b)
            n = sum(b.shape[0] for b in blocks)
            out, k = np.zeros((n, n)), 0
            for b in blocks:
                out[k:k + b.shape[0], k:k + b.shape[0]] = b
                k += b.shape[0]
            return out
        self.assertFalse(hs._isomorphic(cycles(12), cycles(6, 6)))
        self.assertTrue(hs._isomorphic(cycles(6, 6), cycles(6, 6)[::-1]))
        self.assertEqual(hs.same_spectrum_exactly(cycles(6), cycles(6).T), "equal")

    def test_charpoly_matches_the_eigenvalues(self):
        rng = np.random.default_rng(7)
        for n in (1, 2, 4, 8, 15):
            m = rng.integers(0, 3, (n, n))
            m = m @ m.T
            p = hs._charpoly(m.tolist())
            got = np.sort(np.roots([float(c) for c in p[::-1]]).real)
            np.testing.assert_allclose(got, np.linalg.eigvalsh(m), atol=1e-6)

    def test_a_tie_within_double_precision_is_unresolved(self):
        """Two one-arc blocks of weights 1 and 1 + 2^-52: distinct in exact arithmetic, not resolved in
        double precision, and not certified (the weights differ): unresolved, judged as a tie."""
        a = np.zeros((4, 4))
        a[0, 1], a[2, 3] = 1.0, 1.0 + 2.0 ** -52
        sp = hs.classify(a)
        self.assertEqual((sp.cls, sp.multiplicity), ("unresolved", 2))
        a[2, 3] = 1.0 + 1e-6
        self.assertEqual(hs.classify(a).cls, "unique")

    def test_a_vector_not_determined_in_double_precision_is_unresolved(self):
        """Determinacy: a path with two doubled edges far apart and a loop (fuzz.md H14). Each doubled
        edge holds localized states of 2.5 and -2.5, which meet only through the edges between them,
        so A^T A = A^2 has two eigenvalues near 6.25 with a relative gap of about 1e-7 here (1e-11 on
        the fuzz graphs of seeds 20261223505 and 20261223606): sigma_1 is resolved and simple, but
        the computed vector may turn by sqrt(2) n eps sigma_1 / g, past DETERMINED, so the next
        singular value joins the cluster. Moved closer together, the doubled edges give a gap that
        determines the vector, and the graph stays unique."""
        def path(n, p, q, loop):
            e = [(i, i + 1) for i in range(n - 1)] + [(p, p + 1), (q, q + 1), (loop, loop)]
            return hs.hits_matrix(n, False, e, "once")
        sp = hs.classify(path(60, 10, 45, 30))
        self.assertEqual((sp.cls, sp.multiplicity), ("unresolved", 2), sp.summary())
        self.assertIn("determines the leading vector only to an angle above", sp.certificate)
        self.assertLess(sp.angle, hs.DETERMINED)            # the widened cluster's basis is determined
        g = sp.sigma1 - float(sorted(sp.blocks[0].s)[-2])
        self.assertGreater(g, sp.resolution)                # resolved, not a tie
        self.assertGreater(math.sqrt(2) * 60 * hs.EPS * sp.sigma1 / g, hs.DETERMINED)
        # every vector a tool may return there lies in the widened subspace: the dense vector, and a
        # power iteration stopped early (a mixture of the two localized states)
        a = path(60, 10, 45, 30)
        w, v = np.linalg.eigh(a.T @ a)
        for x in (np.abs(v[:, -1]), np.abs(v[:, -1] + 1e-3 * v[:, -2])):
            self.assertEqual(hs.subspace_check(sp, x / x.sum(), "authorities", "sum", 2e-11, 5e-14), (True, ""))
        off = np.abs(v[:, -1] + 1e-3 * v[:, -3])           # a vector of the third singular value mixed in
        self.assertFalse(hs.subspace_check(sp, off / off.sum(), "authorities", "sum", 2e-11, 5e-14)[0])
        sp = hs.classify(path(24, 4, 18, 11))
        self.assertEqual((sp.cls, sp.multiplicity), ("unique", 1), sp.summary())

    def test_a_tool_that_keeps_one_of_the_parallel_edges(self):
        """`parallel: once`: one edge of each pair of nodes, the weight of the last; an undirected pair is
        one pair whichever way it is written, a directed one is two."""
        edges, w = [(0, 1), (1, 0), (1, 2)], [2.0, 5.0, 3.0]
        self.assertEqual(hs.hits_matrix(3, False, edges)[0].tolist(), [0, 2, 0])
        self.assertEqual(hs.hits_matrix(3, False, edges, parallel="once")[0].tolist(), [0, 1, 0])
        self.assertEqual(hs.hits_matrix(3, False, edges, "twice", w, "once")[0].tolist(), [0, 5, 0])
        self.assertEqual(hs.hits_matrix(3, True, edges, "twice", w, "once").tolist(), [[0, 2, 0], [5, 0, 3], [0, 0, 0]])
        with self.assertRaises(ValueError):
            hs.hits_matrix(3, True, edges, parallel="twice")

    def test_no_edges(self):
        sp = hs.classify(np.zeros((3, 3)))
        self.assertEqual((sp.cls, sp.multiplicity), ("no_edges", 0))

    def test_negative_entries_are_refused(self):
        with self.assertRaises(ValueError):
            hs.classify(np.array([[0.0, -1.0], [1.0, 0.0]]))


def path10():
    return hs.fixture_spectrum(os.path.join(FIXTURES, "path10"), {"loops": "twice"})


def valid(sp, which, scale, weights):
    q = hs.basis(sp, which)
    x = np.abs(q) @ np.asarray(weights, float)
    return x / (x.max() if scale == "max" else x.sum() if scale == "sum" else np.linalg.norm(x))


class SubspaceCheck(unittest.TestCase):
    REL, ABS = 5e-11, 2e-12

    def check(self, sp, x, which="hubs", scale="max"):
        return hs.subspace_check(sp, x, which, scale, self.REL, self.ABS)

    def test_every_nonnegative_combination_passes(self):
        sp = path10()
        rng = random.Random(7)
        for which in ("hubs", "authorities"):
            for scale in hs.SCALES:
                for _ in range(20):
                    x = valid(sp, which, scale, [rng.random() for _ in sp.cluster])
                    self.assertEqual(self.check(sp, x, which, scale), (True, ""))

    def test_every_committed_golden_of_a_fixture_without_a_unique_value_passes(self):
        """Every tool's committed vector on every fixture where the value is not unique (R igraph,
        python-igraph, NetworkX, rustworkx, scikit-network, graphblas-algorithms, Gephi in its own
        convention) lies in the leading singular subspace with its scale."""
        seen = 0
        for key, spec in manifest().items():
            for oracle, ospec in spec["oracles"].items():
                params = dict(spec["params"], **(ospec.get("convention") or {}))
                tol = ospec.get("tolerance") or spec["tolerance"]
                for name in fixtures():
                    sp = hs.not_unique({"uniqueness": "hits", "params": params}, os.path.join(FIXTURES, name))
                    path = os.path.join(GOLDEN, oracle, name, key + ".csv")
                    if sp is None or not os.path.exists(path):
                        continue
                    seen += 1
                    with self.subTest(entry=key, oracle=oracle, fixture=name):
                        ok, why = hs.subspace_check(sp, read(path), params["which"], params["scale"],
                                                    float(tol["rel"]), float(tol["abs"]))
                        self.assertTrue(ok, why)
        self.assertGreater(seen, 50)

    def test_planted_value_moved_past_the_tolerance(self):
        sp = path10()
        x = valid(sp, "hubs", "max", [1.0, 0.5])
        i = int(np.argmin(np.where(x > 0, x, 2)))           # a nonzero entry below the maximum
        allow = self.ABS + self.REL * x[i] + (2 * sp.angle + sp.n * hs.EPS) * np.linalg.norm(x)
        for k, want in ((2.0, False), (0.4, True)):
            y = x.copy()
            y[i] += k * allow
            self.assertEqual(self.check(sp, y)[0], want, k)

    def test_planted_clipped_residue(self):
        """scikit-network's sign rule on a vector with few nonzero entries keeps the rounding residue
        and clips the answer (findings.md): normalized, the residue is a vector off the subspace."""
        sp = hs.fixture_spectrum(os.path.join(FIXTURES, "real_small_glottolog_chibchan"), {"loops": "once"})
        x = np.zeros(sp.n)
        x[[3, 4, 5, 7]] = [1.0e-16, 2.0e-16, 2.7e-16, 1.3e-16]
        ok, why = hs.subspace_check(sp, x / x.sum(), "authorities", "sum", 2e-11, 5e-14)
        self.assertFalse(ok)
        self.assertIn("off the leading singular subspace", why)

    def test_planted_vector_of_another_singular_value(self):
        sp = path10()
        b = sp.blocks[0]
        x = np.zeros(sp.n)
        x[b.rows] = np.abs(b.u[:, 1])                       # the second singular vector, made nonnegative
        self.assertFalse(self.check(sp, x / x.max())[0])

    def test_planted_wrong_scale_sign_nan_and_length(self):
        sp = path10()
        x = valid(sp, "hubs", "max", [1.0, 1.0])
        self.assertIn("scales to max 1", self.check(sp, x / x.sum())[1])
        self.assertFalse(self.check(sp, -x)[0])
        y = x.copy()
        y[0] = float("nan")
        self.assertFalse(self.check(sp, y)[0])
        self.assertIn("length", self.check(sp, x[:-1])[1])


class Pair(unittest.TestCase):
    """Hubs and authorities are one answer, h a multiple of A a: each vector alone can pass the
    subspace check with the other taken from another block."""
    REL, ABS = 5e-11, 2e-12

    def two_arcs(self):
        return hs.classify(hs.hits_matrix(4, True, [(0, 1), (2, 3)]))

    def test_blocks_apart_are_told_from_any_other_mismatch(self):
        sp = hs.classify(hs.hits_matrix(4, True, [(0, 1), (2, 3)]))
        ok, why = hs.pair_check(sp, [1, 0, 0, 0], [0, 0, 0, 1], 1e-12, 1e-12)
        self.assertFalse(ok)
        self.assertTrue(why.startswith(hs.APART))
        ok, why = hs.pair_check(sp, [1, 0, 0.25, 0], [0, 0.25, 0, 1], 1e-12, 1e-12)
        self.assertFalse(ok)
        self.assertFalse(why.startswith(hs.APART))

    def test_the_plant_hubs_of_one_arc_with_authorities_of_the_other(self):
        sp = self.two_arcs()
        self.assertEqual(sp.cls, "not_unique")
        h, a = [1.0, 0.0, 0.0, 0.0], [0.0, 0.0, 0.0, 1.0]
        self.assertTrue(hs.subspace_check(sp, h, "hubs", "max", self.REL, self.ABS)[0])
        self.assertTrue(hs.subspace_check(sp, a, "authorities", "max", self.REL, self.ABS)[0])
        ok, why = hs.pair_check(sp, h, a, self.REL, self.ABS)
        self.assertFalse(ok)
        self.assertIn("not one answer", why)
        self.assertEqual(hs.pair_check(sp, h, [0.0, 1.0, 0.0, 0.0], self.REL, self.ABS), (True, ""))
        self.assertEqual(hs.pair_check(sp, [1.0, 0.0, 0.25, 0.0], [0.0, 1.0, 0.0, 0.25], self.REL, self.ABS), (True, ""))
        self.assertFalse(hs.pair_check(sp, [1.0, 0.0, 0.25, 0.0], [0.0, 0.25, 0.0, 1.0], self.REL, self.ABS)[0])

    def test_every_pair_made_from_one_authority_vector_passes_and_a_moved_one_fails(self):
        sp = path10()
        a_mat = hs.hits_matrix(10, False, [(i, i + 1) for i in range(9)])
        rng = random.Random(3)
        for _ in range(20):
            a = valid(sp, "authorities", "sum", [rng.random() + 0.1 for _ in sp.cluster])
            h = a_mat @ a
            h = h / h.max()
            self.assertEqual(hs.pair_check(sp, h, a, self.REL, self.ABS), (True, ""))
            other = valid(sp, "authorities", "sum", [1.0, 0.0])
            if abs(float(other @ a) / (np.linalg.norm(other) * np.linalg.norm(a))) < 0.99:
                self.assertFalse(hs.pair_check(sp, h, other, self.REL, self.ABS)[0])

    def test_the_committed_goldens_of_the_tools_that_answer_both_in_one_call_are_pairs(self):
        """On every fixture without a unique value, the committed hubs of R igraph, Gephi, NetworkX,
        rustworkx and graphblas-algorithms are a multiple of A times the same tool's authorities.
        python-igraph and scikit-network are not asserted: their oracle scripts take the two vectors
        from two separate calls, which on a tie need not return one answer."""
        man, seen = manifest(), 0
        for hk, ak in (("hits_hubs", "hits_authorities"), ("hits_hubs_networkx", "hits_authorities_networkx")):
            for oracle in ("igraph", "gephi", "networkx", "rustworkx", "graphblas"):
                ospec = man[hk]["oracles"].get(oracle)
                if ospec is None or oracle not in man[ak]["oracles"]:
                    continue
                params = dict(man[hk]["params"], **(ospec.get("convention") or {}))
                tol = ospec.get("tolerance") or man[hk]["tolerance"]
                for name in fixtures():
                    sp = hs.not_unique({"uniqueness": "hits", "params": params}, os.path.join(FIXTURES, name))
                    ph, pa = (os.path.join(GOLDEN, oracle, name, k + ".csv") for k in (hk, ak))
                    if sp is None or not (os.path.exists(ph) and os.path.exists(pa)):
                        continue
                    h, a = read(ph), read(pa)
                    if len(h) != sp.n or len(a) != sp.n or any(v != v for v in list(h) + list(a)):
                        continue
                    seen += 1
                    with self.subTest(oracle=oracle, fixture=name):
                        self.assertEqual(hs.pair_check(sp, h, a, float(tol["rel"]), float(tol["abs"])), (True, ""))
        # NetworkX's own pairs on these networks are gone: its call has no value declared there
        self.assertGreaterEqual(seen, 36)

    def test_the_judge_fails_both_rows_of_a_pair_that_is_not_one_answer(self):
        class Row:
            def __init__(self):
                self.outcome, self.detail, self.info = Outcome.match, "", {"class": verify.SUBSPACE_CHECKED}
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "meta.json"), "w") as f:
                json.dump({"n": 4, "directed": True, "weighted": False, "tags": []}, f)
            with open(os.path.join(d, "edges.csv"), "w") as f:
                f.write("from,to\n0,1\n2,3\n")

            def meta(which):
                return {"params": {"fn": "hits", "which": which, "loops": "twice", "scale": "max"},
                        "subspace": {"dir": d, "uniqueness": "hits", "rel": self.REL, "abs": self.ABS}}
            rh, ra = Row(), Row()
            verify.hits_pair((rh, meta("hubs"), [1.0, 0.0, 0.0, 0.0]), (ra, meta("authorities"), [0.0, 1.0, 0.0, 0.0]))
            self.assertEqual((rh.outcome, ra.outcome), (Outcome.match, Outcome.match))
            verify.hits_pair((rh, meta("hubs"), [1.0, 0.0, 0.0, 0.0]), (ra, meta("authorities"), [0.0, 0.0, 0.0, 1.0]))
            self.assertEqual((rh.outcome, ra.outcome), (Outcome.mismatch_value, Outcome.mismatch_value))
            self.assertIn("judged as a pair", rh.detail)


class VerifyLane(unittest.TestCase):
    def meta(self, which="hubs", scale="max"):
        return {"decl": "subspace", "special": None, "params": {"fn": "hits", "which": which, "loops": "twice",
                                                                "scale": scale},
                "subspace": {"dir": os.path.join(FIXTURES, "path10"), "uniqueness": "hits",
                             "rel": 5e-11, "abs": 2e-12, "golden_cell": None}}

    def test_a_valid_vector_is_subspace_checked_and_needs_no_pin(self):
        x = list(valid(path10(), "hubs", "max", [0.3, 1.0]))
        out, _detail, cls = verify.settle(self.meta(), x, [], {"abs": 2e-12, "rel": 5e-11}, None, None)
        self.assertEqual((out, cls), (Outcome.match, verify.SUBSPACE_CHECKED))
        self.assertFalse(verify.needs_pin(self.meta(), x, []))

    def test_planted_faults_fail_the_row(self):
        x = valid(path10(), "hubs", "max", [0.3, 1.0])
        for bad in (x * 2, -x, np.r_[x[:-1], 0.5]):
            out, detail, _cls = verify.settle(self.meta(), list(bad), [], {"abs": 2e-12, "rel": 5e-11}, None, None)
            self.assertEqual(out, Outcome.mismatch_value, detail)
        for bad in (x[:-1], np.r_[x, 0.0]):      # a value dropped or appended: the shape, as for any vector
            out, detail, _cls = verify.settle(self.meta(), list(bad), [], {"abs": 2e-12, "rel": 5e-11}, None, None)
            self.assertEqual(out, Outcome.mismatch_shape, detail)
        out, _d, _c = verify.settle(self.meta(), [float("nan")] * 10, [], {"abs": 2e-12, "rel": 5e-11}, None, None)
        self.assertEqual(out, Outcome.mismatch_value)


    def test_a_swap_is_planted_only_where_it_leaves_the_subspace(self):
        """The replay mutants' PERM_RAW: on path10 swapping two hubs of different value leaves the
        subspace and is planted as a fault; on cycle7_dir every nonnegative vector of max 1 is in it, so
        no swap is a fault and none is planted."""
        from runner import replay
        row = {"tol": {"abs": 2e-12, "rel": 5e-11}}
        m = dict(self.meta(), mode="plain", fixture="path10", entry="hits_hubs")
        x = list(valid(path10(), "hubs", "max", [0.3, 1.0]))
        opts, expected = replay.fault_options("PERM_RAW", m, row, x, [], [str(v) for v in x], False)
        self.assertEqual(expected, "fail")
        sw = list(x)
        sw[opts["i"]], sw[opts["j"]] = sw[opts["j"]], sw[opts["i"]]
        self.assertEqual(verify.subspace_outcome(m, sw)[0], Outcome.mismatch_value)
        c = dict(m, fixture="cycle7_dir", subspace=dict(m["subspace"], dir=os.path.join(FIXTURES, "cycle7_dir")))
        y = [1.0, 0.5, 0.25, 1.0, 0.0, 0.75, 0.5]
        self.assertEqual(verify.subspace_outcome(c, y)[0], Outcome.match)
        self.assertIsNone(replay.fault_options("PERM_RAW", c, row, y, [], [str(v) for v in y], False))


class EvidenceTable(unittest.TestCase):
    def test_the_committed_table_is_current(self):
        self.assertEqual(hs.table_problems(FIXTURES, os.path.join(HARNESS, "hits_uniqueness.tsv")), [])

    def test_a_changed_class_is_caught(self):
        import tempfile
        with open(os.path.join(HARNESS, "hits_uniqueness.tsv"), encoding="utf-8") as f:
            text = f.read()
        text = text.replace(
            "path10\ttwice\tnot_unique", "path10\ttwice\tunique", 1)
        with tempfile.NamedTemporaryFile("w", suffix=".tsv", delete=False) as f:
            f.write(text)
        try:
            self.assertTrue(hs.table_problems(FIXTURES, f.name))
        finally:
            os.unlink(f.name)


class Manifest(unittest.TestCase):
    def test_lists_follow_the_classifier(self):
        """harness/check_manifest.py holds every oracle's undefined_on to the classifier: a fixture
        dropped from a list, or a unique one added, is a problem."""
        _harness()
        import check_manifest
        spec = manifest()["hits_hubs"]
        self.assertEqual(check_manifest.uniqueness_problems("hits_hubs", spec), [])
        bad = json.loads(json.dumps(spec))
        bad["oracles"]["igraph"]["undefined_on"] = [f for f in bad["oracles"]["igraph"]["undefined_on"]
                                                    if f != "star8"] + ["karate"]
        problems = check_manifest.uniqueness_problems("hits_hubs", bad)
        self.assertEqual(len(problems), 2, problems)

    def test_a_sized_network_needs_the_verdict_of_the_classifier(self):
        """Planted: a sized network named in an undefined_on list, where the leading singular value is
        simple and only the tool's own stopping rule had failed."""
        _harness()
        import check_manifest
        spec = json.loads(json.dumps(manifest()["hits_hubs_networkx"]))
        self.assertEqual(check_manifest.uniqueness_problems("hits_hubs_networkx", spec), [])
        spec["oracles"]["rustworkx"]["undefined_on"].append("large_messy_und_int_200k")
        problems = check_manifest.uniqueness_problems("hits_hubs_networkx", spec)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("large_messy_und_int_200k", problems[0])

    def test_the_check_reads_the_committed_table_with_the_classifier_constants(self):
        """check_manifest runs where only PyYAML is installed: it reads the classes from the committed
        table, whose rows are the classifier's for every loops rule, with the classifier's constants."""
        _harness()
        import check_manifest

        from runner import not_unique
        self.assertEqual(check_manifest.UNIQUENESS_KINDS, not_unique.KINDS)
        self.assertEqual(set(hs.KINDS) - set(not_unique.KINDS), set())
        self.assertEqual(check_manifest.UNIQUENESS_SCALES, hs.SCALES)
        table = check_manifest.uniqueness_table()
        for name in sorted(os.listdir(FIXTURES)):
            if not os.path.exists(os.path.join(FIXTURES, name, "meta.json")):
                continue
            for loops in ("twice", "once", "ignore"):
                self.assertEqual(table[(name, loops)], hs.fixture_spectrum(os.path.join(FIXTURES, name),
                                                                          {"loops": loops}).cls)


if __name__ == "__main__":
    unittest.main()
