"""Oracle defects the fuzz triage found, each pinned by the smallest graph that
showed it (fuzz.md, "Harness defects fixed"): the test fails on the oracle as it
was and passes on the fixed one.

    python3 -m unittest discover -s fuzz/tests -v
"""
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "harness"))
sys.path.insert(0, str(ROOT / "harness" / "oracles"))


def graph(n, edges, directed):
    return SimpleNamespace(n=n, src=[a for a, _ in edges], tgt=[b for _, b in edges], directed=directed,
                           weighted=False, weights=None)


class AutomorphicEquivalence(unittest.TestCase):
    """The definition oracle read the arcs as a set, so parallel edges and repeated
    loops did not count (fuzz run 48888001837, against python-igraph's bliss orbits)."""

    def setUp(self):
        import roles_definition_oracle as ro
        self.orbits = ro.automorphic_equivalence

    def test_doubled_edge_of_a_4_cycle(self):
        # 0-1 doubled: only the swap (0 1)(2 3) keeps it, so the orbits are {0, 1} and {2, 3}
        g = graph(4, [(2, 3), (2, 0), (0, 1), (0, 1), (1, 3)], False)
        self.assertEqual(self.orbits(g), [0.0, 0.0, 1.0, 1.0])

    def test_doubled_arc_of_a_directed_4_cycle(self):
        g = graph(4, [(3, 2), (0, 1), (2, 0), (3, 2), (1, 3)], True)
        self.assertEqual(self.orbits(g), [0.0, 1.0, 2.0, 3.0])

    def test_simple_networks_unchanged(self):
        self.assertEqual(self.orbits(graph(4, [(0, 1), (1, 2), (2, 3), (3, 0)], False)), [0.0] * 4)
        self.assertEqual(self.orbits(graph(5, [(2, 4), (4, 0), (2, 1), (1, 3)], True)),
                         [0.0, 1.0, 2.0, 0.0, 1.0])

    def test_loops_count(self):
        # two loops at 0 and one at 1 on the edge 0-1: 0 and 1 are not equivalent
        self.assertEqual(self.orbits(graph(2, [(0, 1), (0, 0), (0, 0), (1, 1)], False)), [0.0, 1.0])
        self.assertEqual(self.orbits(graph(2, [(0, 1), (0, 0), (1, 1)], False)), [0.0, 0.0])


class IharaBass(unittest.TestCase):
    """The definition oracle wrote no values on the null graph, whose determinants
    are the empty product 1 (log 0), as NetworkX's side gives."""

    def test_null_graph(self):
        import spectral_matrices_definition_oracle as sm
        self.assertEqual(sm.ihara(graph(0, [], False)), [1.0, 0.0, 1.0, 0.0])

    def test_not_simple_is_declined(self):
        import spectral_matrices_definition_oracle as sm
        self.assertEqual(sm.ihara(graph(2, [(0, 1), (0, 1)], False)), [])
        self.assertEqual(sm.ihara(graph(1, [(0, 0)], False)), [])


class EulerCircuitOrder(unittest.TestCase):
    """The definition restated nx.eulerian_circuit on the multigraph in edge insertion
    order, but NetworkX walks G.copy(), whose edges are re-added node by node, so the
    first remaining neighbour differed (fuzz seed 20261212000, 25 graphs)."""

    def test_triangle_listed_out_of_order(self):
        import nx_shims_definition_oracle as nd
        g = graph(3, [(1, 2), (0, 1), (2, 0)], False)
        g.name = "triangle"
        # nx.eulerian_circuit(M, source = 0, keys = True), networkx 3.7, on every edge doubled
        self.assertEqual(nd.euler_circuit_order(g),
                         [(0, 2, 1), (2, 1, 1), (1, 2, 0), (2, 0, 0), (0, 1, 1), (1, 0, 0)])


class MinimumCycleBasisWeights(unittest.TestCase):
    """Horton's method in the definition oracle broke ties with one number, w * K + 2^e, which
    keeps the order of totals only when they differ by 1 or more: near-equal fractional totals
    came out in the wrong order and the basis was not minimum (fuzz seed 20261209000, a 27-node
    clique: 1169.465909 against NetworkX's 1169.465907)."""

    def test_k4_with_near_equal_weights(self):
        import cycles_definition_oracle as cy
        edges = [(0, 1), (0, 2), (0, 3), (1, 2), (1, 3), (2, 3)]
        g = graph(4, edges, False)
        g.weighted, g.weights = True, [1.02, 1.02, 1.0, 0.99, 1.02, 1.02]
        # triangles 012 and 123 weigh 3.03, 013 and 023 3.04; any three are a basis
        got = sorted(cy.horton_weights(g, True))
        self.assertEqual([round(x, 9) for x in got], [3.03, 3.03, 3.04])


class MinCostWithNegativeCycle(unittest.TestCase):
    """The definition's minimum cost of one unit from 0 to n - 1 ran Bellman-Ford without asking
    whether a cycle of negative cost exists: with infinite capacities the cost is then unbounded
    and NetworkX's network simplex raises, but the definition gave a number (fuzz seed
    20261209000: -10 on a 4-node digraph with a loop of cost -2)."""

    def setUp(self):
        import common
        import traversal_b_definition_oracle as tb
        self.spec, self.tb = common.load_manifest()["gb_mincost"], tb

    def run_on(self, edges, w):
        g = graph(2, edges, True)
        g.weighted, g.weights = True, w
        return self.tb.compute(self.spec, g)

    def test_negative_two_cycle(self):
        self.assertEqual(self.run_on([(0, 1), (1, 0)], [1.0, -2.0]), [-1.0])

    def test_negative_loop(self):
        self.assertEqual(self.run_on([(0, 1), (1, 1)], [1.0, -1.0]), [-1.0])

    def test_negative_arc_without_negative_cycle(self):
        self.assertEqual(self.run_on([(0, 1), (1, 0)], [-2.0, 3.0]), [-2.0])


class LaplacianPseudoInverse(unittest.TestCase):
    """The definition's resistance and current-flow measures took np.linalg.pinv of the
    Laplacian, which keeps the zero eigenvalue when a BLAS kernel computes it just outside
    pinv's cutoff (fuzz run 49037256695: 0.185546875 against 0.18539540914665847, the same
    failure as NetworkX's F102). The plant makes every pinv see the zero singular value at
    1e-13 of the largest, as that kernel did; the oracle must not depend on it."""

    def test_resistance_does_not_rest_on_the_zero_eigenvalue(self):
        from unittest import mock
        import csv
        import numpy as np
        import numpy.linalg._linalg as la
        import centrality_extra_definition_oracle as ce
        rows = list(csv.DictReader(open(ROOT / "fuzz/cases/cx_resistance--networkx--2bd144cf/edges.csv")))
        g = graph(12, [(int(r["from"]), int(r["to"])) for r in rows], False)
        real = la.svd

        def kernel(a, *args, **kw):
            u, sv, vt = real(a, *args, **kw)
            sv = sv.copy()
            sv[np.argmin(sv)] = 1e-13 * sv.max()
            return u, sv, vt

        spec = {"params": {"fn": "cx_resistance"}}
        with mock.patch.object(la, "svd", kernel):
            r = ce.compute(spec, g)
        flat = [x for row in r for x in (row if isinstance(row, (list, tuple)) else [row])]
        # resistance between nodes 0 and 1: 0.18539540914665847 (netrankr, exact elimination)
        self.assertAlmostEqual(flat[1], 0.18539540914665847, places=12)


class MinimumCycleBasisEnumeration(unittest.TestCase):
    """gb_mcb_weight's definition takes the greedy independent set of every simple cycle, but
    on fuzz graphs it ran past the manifest's 12 nodes and cycles_of stopped at its limit of
    10^6 cycles: on a 21-node graph with 50 edges (2.5 million cycles) the candidates were
    incomplete and the total was 91 where NetworkX's basis, and an exact Horton computation,
    weigh 90 (fuzz run 49057219814). The definition now gives no value there."""

    def setUp(self):
        import common
        import traversal_b_definition_oracle as tb
        self.spec, self.tb = common.load_manifest()["gb_mcb_weight"], tb

    def test_no_value_beyond_twelve_nodes(self):
        g = graph(13, [(i, (i + 1) % 13) for i in range(13)], False)
        g.weighted, g.weights = True, [1.0] * 13
        self.assertIsNone(self.tb.compute(self.spec, g))

    def test_small_graphs_unchanged(self):
        g = graph(4, [(0, 1), (1, 2), (2, 3), (3, 0), (0, 2)], False)
        g.weighted, g.weights = True, [1.0, 1.0, 1.0, 1.0, 0.0]
        self.assertEqual(self.tb.compute(self.spec, g), [4.0])


class CycleEnumerationLimit(unittest.TestCase):
    """gb_cycle_count wrote the length of cycles_of's list after it stopped at its limit of
    10^6 cycles: 9669955 on a 12-node graph with 57 edges where NetworkX, and an exact
    count by dynamic programming over node subsets, give 10481730 (fuzz run 49071975394). cycles_of now gives nothing when it stops early, and gb_cycle_count and
    gb_aperiodic, which read every cycle, give no value. The test lowers the limit so a
    5-node graph reaches it."""

    def setUp(self):
        import common
        import traversal_b_definition_oracle as tb
        self.manifest, self.tb = common.load_manifest(), tb
        self.saved = tb.cycles_of.__defaults__
        tb.cycles_of.__defaults__ = (5,)

    def tearDown(self):
        self.tb.cycles_of.__defaults__ = self.saved

    def complete(self, directed):
        pairs = [(a, b) for a in range(5) for b in range(5) if a != b and (directed or a < b)]
        return graph(5, pairs, directed)

    def test_cycle_count(self):
        self.assertIsNone(self.tb.compute(self.manifest["gb_cycle_count"], self.complete(False)))

    def test_aperiodic(self):
        self.assertIsNone(self.tb.compute(self.manifest["gb_aperiodic"], self.complete(True)))

    def test_below_the_limit(self):
        self.tb.cycles_of.__defaults__ = self.saved
        self.assertEqual(self.tb.compute(self.manifest["gb_cycle_count"], self.complete(False)),
                         [37.0])


class EnumerationNodeCaps(unittest.TestCase):
    """The manifest runs these definitions on at most a stated number of nodes, but kept
    the limit in undefined_on lists of fixture names, which no generated graph is in: on
    a fuzz graph above it they ran an enumeration the manifest does not vouch for (or
    for hours). Each now gives no value above its limit, whatever the network is called."""

    def setUp(self):
        import common
        self.manifest = common.load_manifest()

    def test_traversal_b_twelve_nodes(self):
        import traversal_b_definition_oracle as tb
        for directed in (False, True):
            g = graph(13, [(i, i + 1) for i in range(12)], directed)
            g.weighted, g.weights = True, [1.0] * 12
            for e in ("gb_aperiodic", "gb_antichain_width", "gb_maxflow", "gb_edge_disjoint",
                      "gb_node_disjoint", "gb_stoer_wagner", "gb_k_edge_subgraphs"):
                with self.subTest(entry=e, directed=directed):
                    self.assertIsNone(tb.compute(self.manifest[e], g))
            g12 = graph(12, [(i, i + 1) for i in range(11)], directed)
            g12.weighted, g12.weights = True, [1.0] * 11
            self.assertIsNotNone(tb.compute(self.manifest["gb_stoer_wagner"], g12))

    def test_isomorphism_eight_nodes(self):
        import isomorphism_definition_oracle as iso
        for e in ("vf2pp_iso", "vf2pp_iso_labels"):
            with self.subTest(entry=e):
                params = self.manifest[e]["params"]
                self.assertIsNone(iso.compute(graph(9, [(i, i + 1) for i in range(8)], False), params))
                self.assertEqual(iso.compute(graph(8, [(i, i + 1) for i in range(7)], False), params)[0][1], 1)

    def test_resilience_brute_force(self):
        import resilience_definition_oracle as rs

        def path(n):
            g = graph(n, [(i, i + 1) for i in range(n - 1)], False)
            g.name, g.tags = f"generated_path{n}", []
            g.weighted, g.weights = True, [1.0] * (n - 1)
            return g
        for e, cap in (("flow_betweenness", 25), ("flow_betweenness_capacity", 25),
                       ("kpp_fragmentation_optimum_k2", 40),
                       ("kpp_distance_fragmentation_optimum_k2", 40)):
            with self.subTest(entry=e):
                self.assertIsNone(rs.cell(e, self.manifest[e], path(cap + 1)))
                self.assertIsNotNone(rs.cell(e, self.manifest[e], path(5)))


class LeidenCpmQualityLoopsOnly(unittest.TestCase):
    """The NetworkX oracle wrote its no-edge sentinel -1 when the simple graph had no
    edge, though the quality is taken on the fixture's edges, loops included: a node
    with four loops scores (8 - 0.1) / 8 in igraph (fuzz seed 20261212000, s027)."""

    def test_one_node_four_loops(self):
        try:
            import networkx  # noqa: F401
        except ImportError:
            self.skipTest("networkx not installed")
        import common
        import communities_networkx_oracle as co
        spec = common.load_manifest()["leiden_cpm_quality"]
        g = graph(1, [(0, 0)] * 4, False)
        self.assertAlmostEqual(co.compute(spec, g)[0], 0.9875, places=12)


@unittest.skipUnless(shutil.which("Rscript"), "Rscript not installed")
class GroupSharesFromMixing(unittest.TestCase):
    """r_spectral.R wrote a share with a zero denominator as NaN, which its matrix writer
    turned into an empty field: the row lost a column and was compared out of step with
    the definition oracle's -1 (fuzz run 48888001837, 30 graphs)."""

    def test_row_keeps_its_columns(self):
        code = textwrap.dedent(r"""
            exprs <- parse(file.path(Sys.getenv("SRC"), "harness", "oracles", "r_spectral.R"))
            for (e in exprs) {
              if (is.call(e) && identical(e[[1]], as.name("<-")) &&
                  as.character(e[[2]]) %in% c("fmt", "write_values", "shares_from_mixing")) eval(e)
            }
            golden_dir <- Sys.getenv("OUT")
            m <- matrix(c(2, 0, 0, 0, 0, 0, 0, 0, 0), 3, 3)
            write_values("x", "g", "group_shares", shares_from_mixing(m, list(n = 4, directed = FALSE)))
            write_values("x", "one", "group_shares", shares_from_mixing(matrix(0, 1, 1), list(n = 1, directed = TRUE)))
            write_values("x", "nan", "m", matrix(c(1, NaN, 3), 1, 3))
        """)
        with tempfile.TemporaryDirectory() as out:
            r = subprocess.run(["Rscript", "-e", code], env={"SRC": str(ROOT), "OUT": out, "PATH": "/usr/bin:/bin"},
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            sys.path.insert(0, str(ROOT / "fuzz"))
            from compare import read_values
            rows = read_values(Path(out) / "x" / "g" / "group_shares.csv")
            self.assertEqual([len(x) for x in rows], [5, 5, 5])
            self.assertEqual(rows[0][3:], (1.0, 1 / 3))
            self.assertEqual(rows[1][3:], (-1.0, 0.0))
            self.assertEqual(read_values(Path(out) / "x" / "one" / "group_shares.csv"), [(1.0, 0.0, 0.0, -1.0, -1.0)])
            nan = read_values(Path(out) / "x" / "nan" / "m.csv")[0]
            self.assertEqual(len(nan), 3)
            self.assertTrue(nan[1] != nan[1])


@unittest.skipUnless(shutil.which("Rscript"), "Rscript not installed")
class BackboneSymmetricDirected(unittest.TestCase):
    """backbone takes the direction from the matrix, so a directed network whose arcs are all
    mutual with equal weights got the undirected MLF p-values (fuzz run 49037256695: 7/27 and
    91/216 on s014_mutual where the directed model gives 0.2632 and 0.4067). r_backbone.R must
    give no value there rather than call backbone (the call fails here if it is made, backbone
    being absent; where it is installed it would return the undirected values)."""

    def test_no_directed_value_from_a_symmetric_matrix(self):
        code = textwrap.dedent(r"""
            exprs <- parse(file.path(Sys.getenv("SRC"), "harness", "oracles", "r_backbone.R"))
            for (e in exprs) {
              if (is.call(e) && identical(e[[1]], as.name("<-")) &&
                  as.character(e[[2]]) %in% c("adjacency", "compute", "limited", "pvalue_matrix")) eval(e)
            }
            spec <- list(params = list(fn = "weighted_backbone", model = "mlf"))
            sym <- list(n = 5, directed = TRUE, weighted = TRUE, from = c(3, 1, 4, 1), to = c(1, 3, 1, 4),
                        weight = c(2, 2, 1, 1))
            cat(is.null(tryCatch(compute("bb_mlf_directed", spec, sym), error = function(err) "called")), "\n")
            asym <- sym
            asym$weight <- c(2, 3, 1, 1)
            cat(identical(tryCatch(compute("bb_mlf_directed", spec, asym), error = function(err) "called"),
                          "called"), "\n")
        """)
        r = subprocess.run(["Rscript", "-e", code], env={"SRC": str(ROOT), "PATH": "/usr/bin:/bin"},
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.split(), ["TRUE", "TRUE"])


if __name__ == "__main__":
    unittest.main()
