"""Rules a definition takes from its paper and not from a tool, each on a small graph worked out by hand.

A definition that shares a rule with the tool it is compared with confirms the tool whatever the rule is
worth. Every test here gives the paper's value and, next to it, the value of the tool's rule, which the
definition used to give or which is an entry of its own (`_as_TOOL`): the two differ on the graph shown, so
a definition that goes back to the tool's rule fails.
"""

import math
import random
import sys
import unittest
from fractions import Fraction as Fr
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "harness"))
sys.path.insert(0, str(ROOT / "harness" / "oracles"))

import common  # noqa: E402
import unit  # noqa: E402
import listed_paths  # noqa: E402
import nx_order_definition_oracle as nxo  # noqa: E402
import roles_definition_oracle as roles  # noqa: E402

UNITS = {}


def net(edges, n, directed=False):
    src, tgt, w = zip(*edges) if edges else ((), (), ())
    return common.Fixture(name="t", n=n, directed=directed, weighted=True, src=list(src), tgt=list(tgt),
                          weights=[float(x) for x in w], tags=[])


def value(area, entry, fx):
    """What the area's definition script writes for the entry, None where it writes nothing."""
    if area not in UNITS:
        UNITS[area] = (unit.load_unit(ROOT / "harness" / "oracles" / f"{area}_definition_oracle.py"), common.load_area(area))
    u, specs = UNITS[area]
    return u.cell(entry, specs[entry], fx)


def reading(entry, fx):
    return flat(value("readings", entry, fx))


def flat(cell):
    out = []
    for x in cell:
        out += list(x) if isinstance(x, (tuple, list)) else [x]
    return [math.nan if x is None else float(x) for x in out]


class Base(unittest.TestCase):
    def same(self, got, want, places=12):
        got = flat(got)
        self.assertEqual(len(got), len(want), (got, want))
        for a, b in zip(got, want):
            if math.isnan(b):
                self.assertTrue(math.isnan(a), (got, want))
            else:
                self.assertAlmostEqual(a, b, places, (got, want))


class DirectedClustering(Base):
    """Fagiolo (2007): on a 3-cycle a node has degree 2, one directed triangle of the two its pair of partners
    could close, so 1/2; weighted, times the geometric mean of the scaled weights."""
    CYCLE = [(0, 1, 1), (1, 2, 1), (2, 0, 1)]

    def test_a_loop_does_not_scale_the_weights(self):
        fx = net(self.CYCLE + [(0, 0, 8)], 3, True)
        self.same(nxo.directed_clustering(fx, True), [0.5] * 3)
        self.same(reading("nxo_directed_clustering_weighted_as_networkx", fx), [0.0625] * 3)     # 0.5 / 8

    def test_parallel_arcs_add_up_in_any_order(self):
        """0 -> 1 twice, 1 + 3 = 4, the weight of the other two arcs: 1/2. The first arc alone gives
        cbrt(1/4) / 2 or cbrt(3/4) / 2, by the order of the rows."""
        rest = [(1, 2, 4), (2, 0, 4)]
        for two in ([(0, 1, 1), (0, 1, 3)], [(0, 1, 3), (0, 1, 1)]):
            self.same(nxo.directed_clustering(net(two + rest, 3, True), True), [0.5] * 3)
        self.same(reading("nxo_directed_clustering_weighted_as_networkx", net([(0, 1, 3), (0, 1, 1)] + rest, 3, True)),
                  [0.25 ** (1 / 3) / 2] * 3)


class DegreeConnectivity(Base):
    """Edges 0-1 (1), 1-2 (1), 3-4 (3). The nodes of degree 1 have neighbours of mean degree 2, 2, 1, 1."""
    FX = net([(0, 1, 1), (1, 2, 1), (3, 4, 3)], 5)

    def test_the_mean_is_over_nodes(self):
        self.same(value("assortativity", "avg_deg_conn_weighted", self.FX), [1, 1.5, 2, 1])
        for tool in ("networkx", "graphtool"):                       # (2 + 2 + 3 + 3) / 8
            self.same(reading(f"avg_deg_conn_weighted_as_{tool}", self.FX), [1, 1.25, 2, 1])

    def test_no_neighbour_no_mean(self):
        fx = net([(0, 1, 1)], 3)
        self.same(value("assortativity", "avg_nbr_deg", fx), [1, 1, math.nan])
        self.same(value("assortativity", "avg_deg_conn", fx), [0, math.nan, 1, 1])


class EmptyShares(Base):
    def test_attribute_assortativity_without_edges(self):
        import networkx as nx
        for n in (0, 1, 4):
            self.same(value("assortativity", "assort_attribute", net([], n)), [math.nan])
        self.assertEqual(nx.attribute_assortativity_coefficient(
            self.labelled(nx.empty_graph(4), nx), "label"), 0)
        # an arc out of node 1 only: no arc leaves an even node
        self.same(value("assortativity", "assort_attribute_subset", net([(1, 0, 1)], 3, True)), [math.nan])

    @staticmethod
    def labelled(g, nx):
        nx.set_node_attributes(g, {v: v % 2 for v in g}, "label")
        return g

    def test_eigenvector_centralization(self):
        for n in (0, 1, 2, 3, 5):
            self.assertTrue(math.isnan(roles.eigenvector_centralization(net([], n), True)))
            self.assertTrue(math.isnan(roles.eigenvector_centralization(net([], n), False)))
        loop = net([(0, 0, 1)], 1)                                    # one eigenvalue, no second one to compare
        self.assertTrue(math.isnan(roles.eigenvector_centralization(loop, True)))
        self.assertEqual(roles.eigenvector_centralization(loop, False), 0)
        # star on 5 nodes: centre 1, leaves 1/2, so 4 (1 - 1/2) / 3
        star = net([(0, i, 1) for i in range(1, 5)], 5)
        self.assertAlmostEqual(roles.eigenvector_centralization(star, True), 2 / 3, 12)

    def test_harmonic_of_one_node(self):
        self.same(value("topography", "harmonic_normalized", net([], 1)), [math.nan])
        self.same(value("topography", "harmonic_normalized", net([], 2)), [0, 0])


    def test_modularity_without_edges(self):
        fx = common.load_fixture("empty")
        for entry in ("nx_modularity_nx", "nx_overlapping_modularity"):
            self.same(value("community_nx", entry, fx), [math.nan])
        self.same(value("bipartite_nx", "bipartite_modularity", common.load_fixture("single_node")), [math.nan])

    def test_means_over_nothing(self):
        """Global efficiency of one node; Latapy's clustering of the hub of a star, which has nobody two steps away,
        and of its leaves, whose neighbour sets are equal (1); Jaccard's coefficient of two isolates."""
        self.same(value("distance_measures", "dm_global_efficiency", net([], 1)), [math.nan])
        self.same(value("bipartite_nx", "latapy_clustering_dot", net([(0, 1, 1), (0, 2, 1)], 3)), [math.nan, 1, 1])
        # nodes 0 and 1 share an edge; 2 and 3 are alone: pairs 01, 02, 03, 12, 13, 23
        self.assertTrue(math.isnan(flat(value("linkpred", "lp_jaccard_all", net([(0, 1, 1)], 4)))[-1]))


class ZeroLengths(Base):
    def test_values_by_hand(self):
        path = net([(0, 1, 1), (1, 2, 0)], 3)
        tree = net([(0, 3, 1), (0, 1, 2), (0, 2, 0)], 4)
        for fx, want in ((path, [0, 1, 0]), (tree, [3, 0, 0, 0])):
            self.same(value("core", "betweenness_weighted", fx), want)
            self.same(value("centrality_extra", "cx_bc_all_distinct_weighted", fx), want)
        # the distance test puts node 2 between 0 and 1: d(0, 2) + d(2, 1) = 1 + 0 = d(0, 1)

    def test_equal_paths_through_an_edge_of_length_zero(self):
        """0-1 (1), 0-2 (1), 1-2 (0): from 0 to 1 the paths 0-1 and 0-2-1 tie, so node 2 has 1/2, and node 1 likewise."""
        fx = net([(0, 1, 1), (0, 2, 1), (1, 2, 0)], 3)
        self.same(value("core", "betweenness_weighted", fx), [0, 0.5, 0.5])

    def test_against_the_other_listing(self):
        rng = random.Random(7)
        for _ in range(150):
            n, directed = rng.randint(2, 6), rng.random() < 0.5
            edges = [(rng.randrange(n), rng.randrange(n), rng.choice((0, 0, 1, 2))) for _ in range(rng.randint(1, 9))]
            edges = [x for x in edges if x[0] != x[1]]
            arcs = [(u, v, i, Fr(w)) for i, (u, v, w) in enumerate(edges)]
            arcs += [] if directed else [(v, u, i, w) for u, v, i, w in arcs]
            d = [[Fr(0) if i == j else None for j in range(n)] for i in range(n)]
            for _ in range(n):
                for s in range(n):
                    for u, v, _i, w in arcs:
                        if d[s][u] is not None and (d[s][v] is None or d[s][u] + w < d[s][v]):
                            d[s][v] = d[s][u] + w
            theirs = roles.listed_edge_betweenness(n, len(edges), arcs, [[roles.INF if x is None else x for x in r] for r in d])
            out = [[(v, w, 1) for a, v, _i, w in arcs if a == u] for u in range(n)]
            pairs = {}
            for s in range(n):
                count, through = listed_paths.from_source(n, out, d[s], s, [10 ** 6])
                for t in range(n):
                    for x, c in through[t].items():
                        if isinstance(x, tuple):
                            pairs[x] = pairs.get(x, 0) + Fr(c, count[t])
            want = {}
            for (u, v, _w), b in zip(edges, theirs):
                key = (u, v) if directed else (min(u, v), max(u, v))
                want[key] = want.get(key, 0) + b
            got = {}
            for (u, v), b in pairs.items():
                key = (u, v) if directed else (min(u, v), max(u, v))
                got[key] = got.get(key, 0) + b
            self.assertEqual({k: b for k, b in got.items() if b}, {k: b for k, b in want.items() if b}, edges)

    def test_too_many_paths_give_no_value(self):
        clique = net([(i, j, 0) for i in range(12) for j in range(i)], 12)
        self.assertIsNone(value("core", "betweenness_weighted", clique))

    def test_load_round_a_cycle_of_length_zero(self):
        e = "centrality_extra", "cx_load_weighted_definition"
        self.assertIsNone(value(*e, net([(0, 1, 2), (0, 2, 0)], 3)))
        self.same(value(*e, net([(0, 1, 2), (1, 2, 0)], 3, True)), [0, 1, 0])


class Density(Base):
    def test_a_loop_is_no_tie_of_a_pair(self):
        """One edge and one loop on two nodes: the only pair is joined once, 1; with loops as possible ties 2 of 3."""
        fx = net([(0, 1, 1), (0, 0, 1)], 2)
        self.same(value("topography", "density", fx), [1])
        self.same(value("topography", "density_simple", fx), [1])
        self.same(value("topography", "density_loops", fx), [2 / 3])
        self.same(reading("density_as_igraph", fx), [2])
        self.same(value("topography", "density", net([(0, 1, 1), (0, 1, 1)], 2)), [2])


class ConstantProfiles(Base):
    def test_correlation(self):
        """Edges 0-1, 2-3 and node 4 alone. For the pair 0, 4 the profile of 4 is all 0: 0/0. For 0, 2 the cells k = 1, 3, 4
        are 1, 0, 0 against 0, 1, 0: means 1/3, covariance -1/9, variances 2/9: -1/2."""
        fx = net([(0, 1, 1), (2, 3, 1)], 5)
        ours = flat(value("positions", "structural_equivalence_correlation", fx))
        sna = reading("structural_equivalence_correlation_as_sna", fx)
        self.assertAlmostEqual(ours[2], -0.5, 12)
        self.assertTrue(math.isnan(ours[4]))
        self.assertEqual(sna[4], 0)
        self.same([a for a in ours if a == a], [b for a, b in zip(ours, sna) if a == a])


class BinaryMeasures(Base):
    def test_a_tie_of_weight_zero_is_a_tie(self):
        """One arc 0 -> 3 inside the first block (nodes 0, 3): of its two cells off the diagonal one is tied, 1 against an
        ideal block; the density of the block is 1/2. A matrix of the positive weights would hold no tie: 0."""
        for w in (0, 1):
            self.same(value("blockmodels", "blockmodel_criterion_structural", net([(0, 3, w)], 4, True)), [1])


if __name__ == "__main__":
    unittest.main()
