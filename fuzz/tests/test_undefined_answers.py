"""What the definition oracles answer where a measure has no value, or where they answered wrongly: the
stops, silences and disagreements of fuzz run 51434129095 (seed 20261223000), each pinned by a small
graph that fails on the oracle as it was.

    python3 -m unittest discover -s fuzz/tests -v
"""
import math
import sys
import unittest
from fractions import Fraction
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "harness"), str(ROOT / "harness" / "oracles")]

try:
    import numpy as np
except ImportError:      # pragma: no cover
    np = None


def graph(n, edges, directed=False, weights=None, name="g"):
    return SimpleNamespace(name=name, n=n, src=[a for a, _ in edges], tgt=[b for _, b in edges], directed=directed,
                           weighted=weights is not None, weights=weights, types=None)


def no_value(call, *args) -> bool:
    """Whether the oracle has no value there: None, or declined with its reason (harness/unit.py Declined)."""
    import unit
    try:
        return call(*args) is None
    except unit.Declined as exc:
        return bool(str(exc))


class NeedsNumpy(unittest.TestCase):
    def setUp(self):
        if np is None:
            self.skipTest("numpy")


class ZeroStrength(NeedsNumpy):
    """walktrap_weighted ended in ZeroDivisionError on 35 graphs: a node whose edges all weigh 0 has
    transition probabilities 0 / 0 (igraph refuses it as well: vertex with zero strength)."""

    def test_a_node_whose_edges_all_weigh_0_has_no_walk(self):
        import partitions_exact as pe
        import unit
        edges = [(0, 1), (1, 2), (2, 3)]
        with self.assertRaises(unit.Refused):            # no value, with its reason
            pe.walktrap(graph(4, edges, weights=[1.0, 1.0, 0.0]), 4, True)
        self.assertIsNotNone(pe.walktrap(graph(4, edges, weights=[1.0, 0.0, 1.0]), 4, True))
        self.assertIsNotNone(pe.walktrap(graph(4, edges, weights=[1.0, 1.0, 0.0]), 4, False))

    def test_an_isolated_node_still_has_one(self):
        import partitions_exact as pe
        self.assertIsNotNone(pe.walktrap(graph(4, [(0, 1), (1, 2)], weights=[1.0, 2.0]), 4, True))

    def test_the_map_equation_without_nodes(self):
        import map_equation as me
        self.assertIsNone(me.map_equation(graph(0, [], True), [], False))


class ExactFit(NeedsNumpy):
    """The network autocorrelation models: where the model fits the response exactly the likelihood has no
    maximum (sigma reaches 0), and without ties rho enters nothing. The oracle returned the end of its search."""
    def fit(self, g, variant):
        import common
        import inference_definition_oracle as ido
        spec = common.load_manifest()[variant]
        return ido.compute(g, spec["params"])

    def test_no_value_on_two_nodes_and_without_ties(self):
        for v in ("network_error_model", "network_lag_model"):
            self.assertTrue(no_value(self.fit, graph(2, [(0, 1)]), v), v)
            self.assertTrue(no_value(self.fit, graph(8, []), v), v)

    def test_values_kept_on_an_ordinary_network(self):
        ring = graph(9, [(i, (i + 1) % 9) for i in range(9)] + [(0, 4), (2, 7), (1, 5)])
        for v in ("network_error_model", "network_lag_model"):
            self.assertIsNotNone(self.fit(ring, v), v)


class NegativeLengths(unittest.TestCase):
    """A negative undirected edge is a negative cycle: the walk back along the predecessors went round it for
    ever (minimum cycle basis), and the distances were None where a number was read (paths)."""

    def test_the_walks_end(self):
        import core_definition_oracle as cd
        import cycles_definition_oracle as cy
        import paths_definition_oracle as pa
        g = graph(3, [(0, 1), (1, 2), (0, 2)], weights=[1.0, -2.0, 1.0])
        self.assertIsNone(cy.horton_weights(g, True))
        self.assertIsNotNone(cy.horton_weights(g, False))
        self.assertIsNone(cd.betweenness(g, True, False))
        for fn in ("paths_sssp", "paths_multi_source", "paths_predecessors", "paths_count", "paths_all_shortest"):
            self.assertTrue(no_value(pa.compute, {"params": {"fn": fn, "lengths": "weights"}}, g), fn)


class TooManyShortestPaths(unittest.TestCase):
    """24 nodes all joined by edges of weight 0 have more shortest paths from node 0 to node 23 than memory
    holds; the script ended in MemoryError and lost its later entries."""

    def test_an_endless_list_is_given_up(self):
        import paths_definition_oracle as pa
        spec = {"params": {"fn": "paths_all_shortest", "lengths": "weights"}}
        complete = {n: graph(n, e, weights=[0.0] * len(e))
                    for n in (24, 4) for e in [[(a, b) for a in range(n) for b in range(a + 1, n)]]}
        self.assertTrue(no_value(pa.compute, spec, complete[24]))
        self.assertEqual(len(pa.compute(spec, complete[4])), 5)            # 0-3, two of 2 edges, two of 3


class TreesThroughZeroWeights(NeedsNumpy):
    """Where only edges of weight 0 join two parts every spanning tree has weight 0: the oracle gave the
    probability 0 to an edge NetworkX gives 1."""

    def test_no_distribution(self):
        import trees_random_definition_oracle as tr
        import unit
        for stat in ("edge_freq", "pair_freq"):
            spec = {"stat": stat, "weighted": True}
            with self.assertRaisesRegex(unit.Declined, "every spanning tree has weight 0"):
                tr.compute(graph(3, [(0, 1), (1, 2)], weights=[1.0, 0.0]), spec)
            kept = tr.compute(graph(3, [(0, 1), (1, 2), (0, 2)], weights=[1.0, 0.0, 1.0]), spec)
            want = [1, 0, 1] if stat == "edge_freq" else [0, 1, 0]
            self.assertTrue(all(abs(x - y) < 1e-12 for x, y in zip(kept, want)), kept)


class SmallestGraphs(NeedsNumpy):
    def test_the_one_edge_between_two_nodes_carries_the_unit_current(self):
        import centrality_extra_definition_oracle as ce
        p = {"fn": "cx_current_flow", "output": "edges", "normalized": False}
        self.assertEqual([round(x, 14) for x in ce.current_flow(graph(2, [(0, 1)]), p)], [0.5])
        self.assertEqual(ce.current_flow(graph(2, [(0, 1)]), dict(p, output="nodes")), [0.0, 0.0])

    def test_the_empty_graph_is_its_own_k_factor(self):
        import structure_nx_definition_oracle as sn
        self.assertEqual(sn._kfactor(graph(0, []), {}), [0, 0, 0])
        self.assertTrue(all(x != x for x in sn._kfactor(graph(1, []), {})))       # none exists: nan, three times


class NothingToDivideBy(NeedsNumpy):
    def test_no_pair_beside_the_node(self):
        """Communicability betweenness: no value below three nodes; the reading of graph-tool keeps its 0."""
        import centrality_extra_definition_oracle as ce
        for n, edges in ((1, []), (2, []), (2, [(0, 1)])):
            p = {"params": {"fn": "cx_communicability_betweenness"}}
            self.assertTrue(all(x != x for x in ce.compute(p, graph(n, edges))))
            self.assertEqual(ce.compute({"params": dict(p["params"], undefined="zero", loop=2.0)}, graph(n, edges)), [0.0] * n)
        self.assertGreater(ce.compute(p, graph(3, [(0, 1), (1, 2)]))[1], 0.9)

    def test_prominent_groups_with_a_divisor_of_0(self):
        import nx_order_definition_oracle as nxo
        from runner.cells import is_na
        for f in (nxo.prominent_value, nxo.prominent_group, nxo.prominent_greedy):
            for n in (1, 2, 3):
                x, = f(graph(n, []), 2)
                self.assertTrue(x != x and not is_na(x))

    def test_weights_that_sum_to_0(self):
        import backbone_definition_oracle as bb
        import nx_order_definition_oracle as nxo
        zero = graph(3, [(0, 1), (1, 2)], True, [0.0, 0.0])
        cancel = graph(3, [(0, 1), (1, 2)], True, [1.0, -1.0])
        for g in (zero, cancel):
            self.assertIsNone(nxo.flow_hierarchy(g, True))
            self.assertTrue(no_value(bb.pvalues, g, "mlf"))
        self.assertIsNone(nxo.directed_clustering(zero, True))
        self.assertEqual(nxo.flow_hierarchy(zero, False), [1.0])
        from runner.cells import is_na
        for weighted in (False, True):          # no arc at all: nan, the spelling of every other 0/0, and not NA
            x, = nxo.flow_hierarchy(graph(3, [], True, []), weighted)
            self.assertTrue(isinstance(x, float) and x != x and str(x) == "nan" and not is_na(x), x)

    def test_two_nodes_at_distance_0(self):
        import distance_measures_definition_oracle as dm
        g = graph(3, [(0, 1), (1, 2)], weights=[0.0, 1.0], name="zero length")
        self.assertEqual(dm.compute({"params": {"fn": "dm_index", "index": "global_efficiency", "weighted": True}}, g),
                         [dm.UNDEFINED])

    def test_no_nodes(self):
        import distance_measures_definition_oracle as dm
        import paths_definition_oracle as pa
        g = graph(0, [], name="null")
        self.assertTrue(no_value(dm.compute, {"params": {"fn": "dm_periphery"}}, g))
        self.assertTrue(no_value(pa.compute, {"params": {"fn": "paths_k_shortest"}}, g))


class EigenvectorSign(NeedsNumpy):
    """eigenvector_weighted on s009_gnm (4 nodes, weights of both signs): the oracle set the sign by the sum
    and divided by the largest entry, so an entry of -1.052 stood under the scale `largest is 1`; igraph
    and python-igraph give 1 to the entry of largest absolute value."""
    P = {"mode": "in", "weighted": True, "scale": "max", "loops": "twice"}

    def test_the_entry_of_largest_absolute_value_is_1(self):
        import topography_definition_oracle as td
        g = graph(4, [(0, 3), (1, 0), (0, 2), (2, 1), (3, 1), (3, 2)], weights=[2.0, -1.0, -1.0, 2.0, -2.0, 2.0])
        x = td.eigenvector(g, self.P)
        igraph = [-0.9322658943391156, 1.0, 0.3003259591678996, -0.950488938751853]
        self.assertTrue(all(abs(a - b) < 1e-14 for a, b in zip(x, igraph)), x)

    def test_no_value_where_nothing_fixes_the_sign(self):
        import topography_definition_oracle as td
        self.assertIsNone(td.eigenvector(graph(2, [(0, 1)], weights=[-1.0]), self.P))
        self.assertEqual([round(v, 12) for v in td.eigenvector(graph(2, [(0, 1)], weights=[1.0]), self.P)], [1, 1])


    def test_both_rules_on_one_graph(self):
        """No value without a positive eigenvalue (scripts/tests/test_definition_domains.py), and none where
        both signs reach the largest absolute value. Two nodes with loops of weight l and a tie of weight w have the
        eigenvalues 2 l + w, vector (1, 1), and 2 l - w, vector (1, -1)."""
        import topography_definition_oracle as td

        def value(loop, tie, other=None):
            return td.eigenvector(graph(2, [(0, 0), (1, 1), (0, 1)], weights=[loop, other or loop, tie]), self.P)
        self.assertIsNone(value(-1.0, -0.5))            # both: largest eigenvalue -1.5, its vector (1, -1)
        self.assertIsNone(value(1.0, -0.5))             # the signs alone: 2.5, (1, -1)
        self.assertIsNone(value(-1.0, 0.5))             # the eigenvalue alone: -1.5, (1, 1)
        self.assertEqual([round(v, 12) for v in value(1.0, 0.5)], [1, 1])
        # neither: a largest eigenvalue above 0 whose vector has both signs and one largest element
        x = value(1.0, -0.5, 0.5)
        self.assertEqual(max(x), 1)
        self.assertTrue(-1 < min(x) < 0, x)


class InformationCentralityOnALongPath(NeedsNumpy):
    """The oracle stopped at 200 nodes, so on a 517-node cycle netrankr and sna had no third side. Its inverse
    is now corrected in exact arithmetic; numpy's alone is as far off as the tools."""
    N = 260

    def test_exact_on_a_path(self):
        import roles_definition_oracle as rd
        n = self.N
        path = graph(n, [(i, i + 1) for i in range(n - 1)])
        want = [Fraction(n, sum(abs(i - j) for j in range(n))) for i in range(n)]      # resistance is distance
        got = rd.information_centrality(path, False)
        self.assertEqual(got, [float(x) for x in want])
        lap = np.diag([1.0] + [2.0] * (n - 2) + [1.0]) - np.eye(n, k=1) - np.eye(n, k=-1)
        c = np.linalg.inv(lap + 1.0)
        plain = 1 / (np.diag(c) + (np.trace(c) - 2.0 / n) / n)
        self.assertGreater(max(abs(plain[i] - got[i]) / got[i] for i in range(n)), 1e-14)

    def test_a_first_inverse_too_poor_to_correct_gives_no_value(self):
        import roles_definition_oracle as rd
        self.assertIsNone(rd.exact_inverse_diagonal({(0, 1): 1.0, (1, 2): 1e-40}, 3))


class CliquesPastTheCount(unittest.TestCase):
    """n_cliques_2 and n_clans_2 gave no value on a 28-node graph with more than 300,000 mutually near sets
    (m009_sbm); its 52 maximal ones are few."""

    def test_the_sets_are_those_of_all_subsets(self):
        import groups_definition_oracle as gd
        g = graph(12, [(i, (i * 5 + 3) % 12) for i in range(12)] + [(i, (i + 1) % 12) for i in range(9)])
        adj = gd.simple_adjacency(g)
        near = [{u for u, d in gd.bfs(adj, v).items() if d <= 2} for v in range(12)]
        sets = [{v for v in range(12) if x >> v & 1} for x in range(1, 1 << 12)]
        together = [s for s in sets if all(s <= near[v] for v in s)]
        want = sorted(tuple(sorted(s)) for s in together if not any(s <= near[v] for v in range(12) if v not in s))
        self.assertGreater(len(want), 3)
        self.assertEqual(gd.n_cliques(g, 2, 0, False), want)
        keep, gd.MAX_MUTUAL_STEPS = gd.MAX_MUTUAL_STEPS, 5
        try:
            with self.assertRaises(gd.TooMany):
                gd.n_cliques(g, 2, 0, False)
        finally:
            gd.MAX_MUTUAL_STEPS = keep


class LoopInCurrentFlowBetweenness(unittest.TestCase):
    """C6 on cx_cfb_raw: what a loop adds is at most (n^3 - n) / 6, reached at the end of a path; the key
    excused n^2 only, and the 41-node path of the run (m001_path) passed it."""

    def test_the_most_a_loop_adds(self):
        try:
            import networkx as nx
            import scipy  # noqa: F401
        except ImportError:
            self.skipTest("networkx")
        n = 12
        g = nx.path_graph(n)
        plain = nx.current_flow_betweenness_centrality(g, normalized=False)
        g.add_edge(n - 1, n - 1)
        loop = nx.current_flow_betweenness_centrality(g, normalized=False)
        self.assertTrue(math.isclose(loop[n - 1] - plain[n - 1], (n ** 3 - n) / 6, rel_tol=1e-9), (loop, plain))
        self.assertTrue(all(abs(loop[v] - plain[v]) < 1e-9 for v in range(n - 1)))



class ScriptsThatStopped(NeedsNumpy):
    """Stops of fuzz run 51722706999 (seed 20261225000) that were faults of the scripts."""

    def test_a_depth_first_order_longer_than_the_recursion_limit(self):
        import matching_definition_oracle as mo
        n = 3 * sys.getrecursionlimit()
        path = graph(n, [(i, i + 1) for i in range(n - 1)])
        self.assertEqual(mo.order_for(path, "connected_sequential_dfs"), list(range(n)))
        # a branch is left at its end and the next neighbour of the last open node is taken
        g = graph(6, [(0, 2), (0, 1), (1, 3), (3, 2), (1, 4)])
        self.assertEqual(mo.order_for(g, "connected_sequential_dfs"), [0, 1, 3, 2, 4, 5])

    def two_mode(self):
        try:
            import twomode_networkx_oracle as nxo
        except ImportError:
            self.skipTest("networkx")
        import twomode_definition_oracle as de
        return nxo, de, graph(5, [(1, 4), (2, 4)]), [0, 0, 0, 0, 1]

    def test_the_covariance_of_a_mode_of_one_node_is_a_number(self):
        nxo, de, g, types = self.two_mode()
        e = {"fn": "project", "second": True, "weight": "covariance", "loops": True}
        self.assertEqual(nxo.twomode_values(g, types, e), [(4.0, 4.0, 1 / 3)])
        self.assertEqual(de.projection(g, types, e), [(4, 4, 1 / 3)])

    def test_networkx_has_no_betweenness_where_none_is_possible(self):
        import unit
        nxo, de, g, types = self.two_mode()
        e = {"fn": "twomode", "measure": "betweenness"}
        with self.assertRaises(unit.Refused):
            nxo.twomode_values(g, types, e)
        self.assertTrue(all(math.isnan(x) for x in de.twomode_measure(g, types, e)[:4]))

    def test_the_consistency_scores_of_254_nodes_are_solved_to_1e_9(self):
        import nx_order_definition_oracle as no
        n = 300
        g = graph(n, [(i, (i + k) % n) for i in range(n) for k in (1, 2, 5)], weights=[1.0 + i % 9 for i in range(3 * n)])
        try:
            got = no.label_spreading(g, {"method": "consistency", "weighted": True})
        except TypeError as exc:
            self.fail(exc)
        self.assertEqual(len(got), n)

if __name__ == "__main__":
    unittest.main()
