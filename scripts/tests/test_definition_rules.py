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
import exact_lengths  # noqa: E402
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
            self.same(reading("nxo_directed_clustering_weighted_as_networkx", net(two + rest, 3, True)), [0.5] * 3)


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
        with self.assertRaisesRegex(unit.Declined, "more shortest paths"):
            value("core", "betweenness_weighted", clique)

    def test_load_round_a_cycle_of_length_zero(self):
        e = "centrality_extra", "cx_load_weighted_definition"
        with self.assertRaisesRegex(unit.Declined, "a cycle of length 0"):
            value(*e, net([(0, 1, 2), (0, 2, 0)], 3))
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


NAN = math.nan
NX = "centrality_extra"


class NothingToDivide(Base):
    """0/0 and the mean of nothing have no value unless independent tools share a convention (method.html); one tool's 0 is
    its reading."""

    def test_directed_clustering_and_transitivity(self):
        """0 -> 1, 0 -> 2, 1 -> 2, 2 -> 3: nodes 0 and 1 have two partners, joined: 1/2 (one of the two directions the third
        arc can take, both ways round); node 2 has three, one pair of them joined: 1/6; node 3 has one: 0/0, and 0 by the convention. Of the pairs of
        successors, {1, 2} of node 0 in two orders, one order is an arc: 1/2. On a chain no node has two successors: 0/0."""
        fx = net([(0, 1, 1), (0, 2, 1), (1, 2, 1), (2, 3, 1)], 4, True)
        self.same(value("nx_order", "nxo_directed_clustering", fx), [1 / 2, 1 / 2, 1 / 6, 0])
        self.same(value("nx_order", "nxo_successor_transitivity", net([(0, 1, 1), (0, 2, 1), (1, 2, 1)], 3, True)), [1 / 2])
        self.same(value("nx_order", "nxo_successor_transitivity", net([(0, 1, 1), (1, 2, 1)], 3, True)), [NAN])

    def test_robins_alexander(self):
        """Every 3-path of the 4-cycle closes: 1. A path of three edges closes none: 0. A star has no 3-path: 0/0."""
        ra = lambda edges, n: value("bipartite_nx", "robins_alexander", net([(a, b, 1) for a, b in edges], n))  # noqa: E731
        self.same(ra([(0, 1), (1, 2), (2, 3), (3, 0)], 4), [1])
        self.same(ra([(0, 1), (1, 2), (2, 3)], 4), [0])
        self.same(ra([(0, 1), (0, 2), (0, 3)], 4), [NAN])

    def test_square_clustering(self):
        """The 4-cycle closes every square it can; the middle of a path of 3 has two neighbours without another."""
        self.same(value("matching", "square_clustering", net([(0, 1, 1), (1, 2, 1), (2, 3, 1), (3, 0, 1)], 4)), [1] * 4)
        path = net([(0, 1, 1), (1, 2, 1)], 3)
        self.same(value("matching", "square_clustering", path), [NAN] * 3)
        self.same(reading("square_clustering_as_networkx", path), [0] * 3)
        # loops at both ends of a tie: graphblas-algorithms counts a square at each, and node 1 has 1 of 0
        loops = net([(0, 0, 1), (0, 1, 1), (0, 2, 1), (1, 1, 1)], 3)
        self.same(reading("square_clustering_as_graphblas", loops), [1 / 2, math.inf, 0])

    def test_normalized_centralities_below_three_nodes(self):
        """On a path of 3 the middle lies between the one pair of others: 1. Two nodes have no such pair: 0/0."""
        two, three = net([(0, 1, 1)], 2), net([(0, 1, 1), (1, 2, 1)], 3)
        for area, entry in (("core", "betweenness_normalized"), (NX, "cx_load_normalized"), (NX, "cx_cfb"),
                            (NX, "cx_cfb_weighted")):
            self.same(value(area, entry, three), [0, 1, 0])
            self.same(value(area, entry, two), [NAN] * 2)
        for entry in ("cx_bc_subset_nx_normalized", "cx_bc_sampled", "cx_cfb_subset", "cx_cfb_approx"):
            self.same(value(NX, entry, two), [NAN] * 2)
        self.same(value(NX, "cx_ecfb", two), [NAN])
        self.same(value(NX, "cx_cfc", net([], 1)), [NAN])
        self.same(value(NX, "cx_load", two), [0, 0])

    def test_the_estimate_is_held_to_the_exact_current(self):
        """On a tree the current takes the one path, so a node's value is the share of the pairs it separates: on the path
        of 5, 3 and 4 of 6. A wrong estimate (another scale, the neighbour's value) is off by more than the 0.05 allowed."""
        spec = common.load_area(NX)["cx_cfb_approx_exact"]
        path = net([(i, i + 1, 1) for i in range(4)], 5)
        exact = flat(value(NX, "cx_cfb_approx_exact", path))
        self.same(exact, [0, 1 / 2, 2 / 3, 1 / 2, 0])
        self.same(value(NX, "cx_cfb_approx_exact", net([(0, 1, 1)], 2)), [NAN] * 2)
        within = spec["oracles"]["networkx"]["tolerance"]["abs"]

        def passes(estimate):
            return all(abs(a - b) <= within for a, b in zip(estimate, exact))
        self.assertTrue(passes([0, 0.46, 0.7, 0.54, 0]))
        for wrong in ([0] * 5, [x / 2 for x in exact], [x + 0.06 for x in exact], exact[1:] + exact[:1]):
            self.assertFalse(passes(wrong))

    def test_equal_hashes_are_equal_colours(self):
        """Two triangles and a ring of 6, its double cover, have the same colours: every node has two neighbours. The triangle
        with its first edge replaced by one it has already is a path. A hash of the edges as numbered, or one that tells the
        double cover apart, gives another row. The fourth number is the same for every network, a path of 7 against a triangle
        and a path of 4, which only the third round tells apart: one round too few gives another row on every one."""
        import networkx as nx
        tri = net([(0, 1, 1), (1, 2, 1), (0, 2, 1)], 3)
        self.same(value("similarity", "wl_hash_equal", tri), [1, 0, 1, 0])
        # the path 0-1-2-3 without 0-1 and with 0-3 is a path again
        self.same(value("similarity", "wl_hash_equal", net([(0, 1, 1), (1, 2, 1), (2, 3, 1)], 4)), [1, 1, 1, 0])
        # a loop at one end of a tie counts twice in the degree; doubled it is a tie, and the degrees differ
        self.same(value("similarity", "wl_hash_equal", net([(0, 0, 1), (0, 1, 1)], 2)), [1, 0, 0, 0])
        import similarity_networkx_oracle as tool
        spec = common.load_area("similarity")["wl_hash_equal"]["params"]
        right = nx.weisfeiler_lehman_graph_hash
        nets = [common.load_fixture(f) for f in common.fixture_names()]
        want = [flat(value("similarity", "wl_hash_equal", fx)) if fx.n else None for fx in nets]

        def caught(wrong):
            nx.weisfeiler_lehman_graph_hash = wrong
            try:
                return sum(fx.n > 0 and flat(tool.compute(fx, spec)) != w for fx, w in zip(nets, want))
            finally:
                nx.weisfeiler_lehman_graph_hash = right
        self.assertEqual(caught(right), 0)
        self.assertGreater(caught(lambda g, iterations: right(g, iterations=1)), 0)           # nothing refined
        self.assertGreater(caught(lambda g, iterations: str(sorted(g.edges()))), 0)           # the numbering hashed
        self.assertGreater(caught(lambda g, iterations: str(nx.number_connected_components(g.to_undirected()))), 0)
        self.assertGreater(caught(lambda g, iterations: right(g.to_undirected(), iterations=iterations)), 0)
        # one round too few is caught on every network, by the fourth pair
        self.assertEqual(caught(lambda g, iterations: right(g, iterations=iterations - 1)), sum(w is not None for w in want))

    def test_closeness_of_a_node_nobody_reaches(self):
        """0 -> 1 and node 2 alone. Node 1 is at distance 1 from the one node that reaches it, one of two: 1 x 1/2. Without
        the share the mean distance of nobody is 0/0."""
        fx = net([(0, 1, 1)], 3, True)
        for area, entry in (("topography", "closeness_wf"), ("topography", "closeness_wf_weighted"),
                            ("roles", "proximity_prestige"), ("roles", "proximity_prestige_weighted")):
            self.same(value(area, entry, fx), [0, 1 / 2, 0])          # nobody's share of the others is 0
        self.same(value("approx_centrality", "clapprox_all", fx), [NAN, 1, NAN])
        none = net([], 2)
        self.assertEqual(set(flat(value("worlds", "worlds_closeness", none))), {0})
        for mean, sd, k, *quantiles in value("worlds", "worlds_closeness_summary", none):
            self.assertEqual(k, UNITS["worlds"][1]["worlds_closeness_summary"]["params"]["worlds"])
            self.assertEqual({mean, sd, *quantiles}, {0})

    def test_average_connectivity(self):
        self.same(value("connectivity", "conn_average_node", net([(0, 1, 1)], 2)), [1])
        self.same(value("connectivity", "conn_average_node", net([], 1)), [NAN])

    def test_tripercent(self):
        """Triangles over triangles and open triples, in percent: 100 on a triangle, 0 on a path, 0/0 without a two-path. ergm
        writes 0 there, and rounds the ratio of a triangle with two pendants at one corner (1 of 6) to a 32-bit float."""
        import numpy as np
        import ergm_definition_oracle as ergm

        def of(edges, n, rule=None):
            a = np.zeros((3 * n, 3 * n), dtype=int)            # the multiples of 3, one group of nodes
            for u, v in edges:
                a[3 * u, 3 * v] = a[3 * v, 3 * u] = 1
            return ergm.undirected_term('tripercent("mod3")', a, ergm.undirected_cov(3 * n), rule)
        self.same(of([(0, 1), (1, 2), (0, 2)], 3), [100])
        self.same(of([(0, 1), (1, 2)], 3), [0])
        self.same(of([(0, 1)], 3), [NAN])
        self.same(of([(0, 1)], 3, "ergm"), [0])
        star = [(0, 1), (1, 2), (0, 2), (0, 3), (0, 4)]
        self.same(of(star, 5), [100 / 6])                     # C(4, 2) + 1 + 1 two-paths, 3 of them in the triangle
        self.assertEqual(of(star, 5, "ergm")[0], 100 * float(np.float32(1 / 6)))
        self.assertNotAlmostEqual(of(star, 5, "ergm")[0], 100 / 6, 9)

    def test_changes_that_two_statistics_nearly_hide(self):
        """On the complete graph of 15 nodes a tie taken off moves gwdegree by r^13 at each end and gwdsp by r^12 at 2 x 13
        pairs, r = 1 - e^-a, beside totals of 25 and 173: the two totals in double precision leave ten digits of the first."""
        import math
        import numpy as np
        import ergm_definition_oracle as ergm
        full = 1 - np.eye(15, dtype=int)
        cov = ergm.undirected_cov(15)
        pairs = [((i, j), (j, i)) for i in range(15) for j in range(i)]
        for a in (0.5, 1):
            r = -math.expm1(-a)
            for term, want in ((f"gwdegree({a}, fixed = TRUE, cutoff = 100)", 105 * 2 * r ** 13),
                               (f"gwdsp({a}, fixed = TRUE, cutoff = 100)", 105 * 26 * r ** 12)):
                got = ergm.change_sum(lambda m: ergm.undirected_term(term, m, cov, exact=True), ergm.toggled(full, pairs))   # noqa: B023
                self.assertLessEqual(abs(got[0] - want), 1e-14 * want, term)
                rough = sum(ergm.undirected_term(term, hi, cov)[0] - ergm.undirected_term(term, lo, cov)[0]
                            for hi, lo in ergm.toggled(full, pairs))
                if a == 0.5:
                    self.assertGreater(abs(rough - want), 1e-12 * want, term)

    def test_exact_statistics_are_the_statistics(self):
        """Every term of the change-sum catalogs, counted exactly and in double precision, on small random networks."""
        import random
        import numpy as np
        import ergm_definition_oracle as ergm
        rng = random.Random(7)
        lists = {"directed": [], "undirected": [], "bipartite": []}
        for k, spec in common.load_area("ergm").items():
            if spec["params"].get("kind") == "change_sums":
                lists[next(x for x in ("undirected", "directed", "bipartite") if x in k)] += spec["params"]["terms"]
        self.assertTrue(all(lists.values()))
        unlike = 0
        for _ in range(3):
            a = np.array([[int(i != j and rng.random() < 0.5) for j in range(7)] for i in range(7)])
            of = {"directed": lambda t, x: ergm.directed_term(t, a, ergm.dyadic_covariates(7), exact=x),            # noqa: B023
                  "undirected": lambda t, x: ergm.undirected_term(t, np.triu(a) + np.triu(a).T, ergm.undirected_cov(7), exact=x),   # noqa: B023
                  "bipartite": lambda t, x: ergm.bipartite_term(t, a[:3, 3:], [0, 1, 2], [3, 4, 5, 6], exact=x)}    # noqa: B023
            for kind, terms in lists.items():
                for t in terms:
                    exact, plain = of[kind](t, True), of[kind](t, False)
                    self.assertEqual(len(exact), len(plain), t)
                    for x, y in zip(exact, plain):
                        self.assertTrue(x != x and y != y or abs(float(x) - y) <= 1e-13 * max(1, abs(y)), (t, x, y))
                    unlike += any(type(x).__name__ in ("Decimal", "Fraction") for x in exact)
        self.assertGreater(unlike, 60)


class Separation(Base):
    """Pearl's d-separation, from the paths themselves."""

    @staticmethod
    def by_paths(arcs, n, x, y, z):
        """Every path between x and y on distinct nodes, whichever way its arcs point, is blocked: at a node of z that is no
        collider of it, or at a collider that is not in z and has no descendant there."""
        below = {v: {v} for v in range(n)}
        for _ in range(n):
            for a, b in arcs:
                below[a] |= below[b]

        def blocked(path):
            return any((not below[v] & z) if (u, v) in arcs and (w, v) in arcs else v in z
                       for u, v, w in zip(path, path[1:], path[2:]))

        def paths(path):
            if path[-1] == y:
                yield path
                return
            for u in range(n):
                if u not in path and ((path[-1], u) in arcs or (u, path[-1]) in arcs):
                    yield from paths(path + [u])
        return all(blocked(p) for p in paths([x]))

    def test_the_moral_graph_says_what_the_paths_say(self):
        """Every acyclic network of 2 to 4 nodes up to its node numbers, every pair, every set of the others: 1586 questions, and
        a random sample on 6 nodes. Three wrong rules differ from the paths: a collider that never opens, a node of z that never
        blocks, and the undirected cut."""
        import itertools
        import traversal_b_definition_oracle as tb
        asked, wrong = 0, [0, 0, 0]
        rng = random.Random(4)
        nets = [(n, set(c)) for n in (2, 3, 4) for pairs in [list(itertools.combinations(range(n), 2))]
                for k in range(len(pairs) + 1) for c in itertools.combinations(pairs, k)]
        nets += [(6, {p for p in itertools.combinations(range(6), 2) if rng.random() < 0.4}) for _ in range(30)]
        for n, arcs in nets:
            lines = {q for a, b in arcs for q in ((a, b), (b, a))}
            for x, y in itertools.combinations(range(n), 2):
                rest = [v for v in range(n) if v not in (x, y)]
                for k in range(len(rest) + 1):
                    for z in map(set, itertools.combinations(rest, k)):
                        want = self.by_paths(arcs, n, x, y, z)
                        self.assertEqual(tb.d_separated(arcs, x, y, z), want, (arcs, x, y, z))
                        self.assertEqual(tb.d_separated(arcs, y, x, z), want)
                        asked += n < 5
                        wrong[0] += tb.d_separated(arcs, x, y, set()) != want
                        wrong[1] += self.by_paths(arcs, n, x, y, set()) and not want
                        reached, stack = {x}, [x]
                        while stack:
                            v = stack.pop()
                            for a, b in lines:
                                if a == v and b not in reached | z:
                                    reached.add(b)
                                    stack.append(b)
                        wrong[2] += (y not in reached) != want
        self.assertEqual(asked, 1586)
        self.assertTrue(all(wrong), wrong)

    def test_the_three_sets(self):
        """The path 0-1-2-3 pointed upwards: 0 reaches 1 and 2 whatever is given of the last node, and 1 blocks 2. The star with
        its middle last, 0 -> 3, 1 -> 3, 2 -> 3: a collider separates the leaves until it is given."""
        entry = "gb_d_separated_sets"
        self.same(value("traversal_b", entry, net([(0, 1, 1), (2, 1, 1), (2, 3, 1)], 4)), [0, 0, 0, 0, 0, 1])
        star = net([(3, 0, 1), (3, 1, 1), (3, 2, 1), (3, 3, 1)], 4)
        self.same(value("traversal_b", entry, star), [1, 0, 0, 1, 0, 0])
        self.same(value("traversal_b", entry, net([(0, 1, 1)], 2)), [math.nan])

    def test_a_wrong_tool_is_caught(self):
        """The tool's side with a wrong rule put in the place of NetworkX's: always 1, the undirected cut, the nodes above alone."""
        import networkx as nx
        import traversal_b_networkx_oracle as tool
        entry = "gb_d_separated_sets"
        spec = common.load_area("traversal_b")[entry]
        nets = [common.load_fixture(f) for f in ("path10", "kite", "karate", "two_cliques", "florentine")]
        want = [flat(value("traversal_b", entry, fx)) for fx in nets]
        right = nx.is_d_separator

        def cut(g, x, y, z):
            h = g.to_undirected()
            h.remove_nodes_from(z)
            return not nx.has_path(h, x, y)

        def caught(rule):
            nx.is_d_separator = rule
            try:
                return sum(flat(tool.compute(spec, fx)) != w for fx, w in zip(nets, want))
            finally:
                nx.is_d_separator = right
        self.assertEqual(caught(right), 0)
        self.assertEqual(caught(lambda g, x, y, z: True), 5)
        self.assertGreater(caught(cut), 0)
        self.assertGreater(caught(lambda g, x, y, z: not nx.has_path(g, x, y)), 0)


class LeastBlockmodel(Base):
    """The least number of inconsistencies over every division, held to equality and not as a limit."""

    def test_the_path_of_four(self):
        """The path 0-1-2-3 in two groups with null and complete blocks. {0, 2} and {1, 3}: no tie inside a group, 3 of the 4 pairs
        across tied, so 1 is missing in either direction, 2 in all. {0, 3} and {1, 2}: 2 of 4 across, 4 in all. {0} and the rest: 1 of 3
        across, and one pair of the three untied, 2 + 2. {1} and the rest: 2 of 3 across and one tie among the three, 2 + 2. {0, 1} and
        {2, 3}: one tie across, 2 in all. So 2; three groups, {0, 2}, {1}, {3}: 1 tie of 2 between 3 and {0, 2}, 2 again."""
        path = net([(0, 1, 1), (1, 2, 1), (2, 3, 1)], 4)
        self.same(value("blockmodels", "blockmodel_least_structural", path), [2])
        self.same(value("blockmodels", "blockmodel_least_structural_k3", path), [2])
        ring = net([(i, (i + 1) % 4, 1) for i in range(4)], 4)
        self.same(value("blockmodels", "blockmodel_least_structural", ring), [0])

    def test_a_number_that_is_not_the_least_is_wrong(self):
        """Both sides are compared by value with nothing allowed; the search entries, a limit, take any larger or no smaller number."""
        specs = common.load_area("blockmodels")
        for kind in ("structural", "structural_k3", "regular", "generalized_k3"):
            spec = specs["blockmodel_least_" + kind]
            self.assertEqual((spec.get("compare", "values"), spec["tolerance"]), ("values", {"rel": 0, "abs": 0}))
            sides = spec["oracles"]
            self.assertEqual([set(s) & {"compare", "tolerance"} for s in sides.values()], [set(), set()])
            self.assertEqual(sides["definition"]["only_on"], sides["blockmodeling"]["only_on"])
            asked = {k: v for k, v in spec["params"].items() if k != "least"}
            self.assertEqual(asked, specs["blockmodel_search_" + kind]["params"])


class WordGraphs(Base):
    """The de Bruijn and Kautz graphs and the arcs of a complete bipartite network, against lists written out by hand."""

    LISTS = {
        # the words 00, 01, 10, 11 are 0 to 3: drop the first letter, append any
        ("de_bruijn", (2, 2)): (4, [(0, 0), (0, 1), (1, 2), (1, 3), (2, 0), (2, 1), (3, 2), (3, 3)]),
        # the words 01, 02, 10, 12, 20, 21 are 0 to 5: append a letter that is not the last one
        ("kautz", (2, 1)): (6, [(0, 2), (0, 3), (1, 4), (1, 5), (2, 0), (2, 1), (3, 4), (3, 5), (4, 0), (4, 1), (5, 2), (5, 3)]),
        ("complete_bipartite", (2, 3)): (5, [(0, 2), (0, 3), (0, 4), (1, 2), (1, 3), (1, 4)]),
    }

    def blocks(self, family, values):
        """{case: (nodes, arcs)} of the packed lines."""
        from derived import implicit
        rows, out = [tuple(int(x) for x in row) for row in values], {}
        for case in implicit.cases(family):
            nodes, size = rows.pop(0)
            out[case], rows = (nodes, rows[:size]), rows[size:]
        self.assertEqual(rows, [])
        return out

    def test_the_lists(self):
        for (family, case), (nodes, arcs) in self.LISTS.items():
            entry = "implicit_" + family + ("_dir" if family == "complete_bipartite" else "")
            got = self.blocks(family, value("implicit", entry, common.load_fixture("pair")))[case]
            self.assertEqual((got[0], sorted(got[1])), (nodes, arcs), entry)
            for wrong in ([(b, a) for a, b in arcs], arcs[:-1], [(a, b) for a, b in arcs if a != b][1:]):
                self.assertNotEqual(sorted(got[1]), sorted(wrong), entry)      # against the arrows; one arc short; without a first arc or the loops


class ToolProcedures(Base):
    def test_load_splits_forward(self):
        """0 -> 1, 0 -> 2, 1 -> 3, 1 -> 4, 2 -> 3, 3 -> 5, 4 -> 5. Of the unit from 0 to 5 half goes to 1 and half to 2, and node
        1 sends a quarter to 3 and to 4: 3 carries 3/4 and 4 carries 1/4. Node 1 carries half of (0, 3), all of (0, 4) and half of
        (0, 5): 2; node 2 half of (0, 3) and of (0, 5): 1; node 3 besides 1/2 of (1, 5) and all of (2, 5): 9/4; node 4 1/2 of
        (1, 5) too: 3/4. Sent back from 5 the unit splits at 5: 1/2 to 3 and to 4, and 3's half in two: node 1 gets 3/4 of it."""
        arcs = [(0, 1), (0, 2), (1, 3), (1, 4), (2, 3), (3, 5), (4, 5)]
        fx = net([(a, b, 1) for a, b in arcs], 6, True)
        self.same(value(NX, "cx_load", fx), [0, 2, 1, 9 / 4, 3 / 4, 0])
        self.same(reading("cx_load_as_networkx", fx), [0, 9 / 4, 3 / 4, 2, 1, 0])
        self.same(value(NX, "cx_load_weighted_definition", fx), [0, 2, 1, 9 / 4, 3 / 4, 0])
        self.same(value(NX, "cx_edge_load", fx),
                  [x for a in (3, 2, 9 / 4, 11 / 4, 3, 13 / 4, 7 / 4) for x in (a, 0)])

    def test_edge_load(self):
        """The triangle: every edge carries the two units of its own ends. NetworkX gives 1 for each of the 3 sources."""
        fx = net([(0, 1, 1), (1, 2, 1), (0, 2, 1)], 3)
        self.same(value(NX, "cx_edge_load", fx), [2] * 6)
        self.same(reading("cx_edge_load_as_networkx", fx), [3] * 6)

    def test_pairs_of_two_sets(self):
        """The path 0-1-2-3, sources 0 and 2, targets 0 and 3. The pairs (0, 3), (2, 0), (2, 3): node 1 is inside two of the paths,
        node 2 inside one, and every edge is on two. NetworkX halves, as if each pair were met from both ends."""
        fx = net([(0, 1, 1), (1, 2, 1), (2, 3, 1)], 4)
        self.same(value(NX, "cx_bc_subset_nx", fx), [0, 2, 1, 0])
        self.same(value(NX, "cx_bc_subset_nx_normalized", fx), [0, 1 / 3, 1 / 6, 0])
        self.same(reading("cx_bc_subset_nx_weighted_as_networkx", fx), [0, 1, 1 / 2, 0])
        self.same(value(NX, "cx_ebc_subset_nx", fx), [2, 2, 2])
        self.same(reading("cx_ebc_subset_nx_as_networkx", fx), [1, 1, 1])
        self.same(reading("cx_ebc_subset_nx_weighted_as_networkx", fx), [1, 1, 1])
        # An edge and a loop of length 0 on two nodes, sources and targets both {0}: no pair. NetworkX's node 0 comes before
        # itself: the loop passes 1 back, and the edge half of 1 + 1 (F103); both are halved.
        zero = net([(1, 0, 0), (0, 0, 0)], 2)
        self.same(value(NX, "cx_ebc_subset_nx_weighted", zero), [0, 0])
        self.same(reading("cx_ebc_subset_nx_weighted_as_networkx", zero), [1 / 2, 1 / 2])
        # The current: the same paths. NetworkX adds 1/2 for each end (node 0 ends 2 pairs, 2 ends 2, 3 ends 2), over 6, less 1/2.
        self.same(value(NX, "cx_cfb_subset", fx), [0, 1 / 3, 1 / 6, 0])
        self.same(value(NX, "cx_cfb_subset_nx", fx), [-1 / 3, -1 / 6, -1 / 6, -1 / 3])

    def test_edges_of_a_subset_by_paths_not_by_neighbours(self):
        """One source, 0, and one target, 3, three paths: 0-1-5-17-3, 0-7-13-17-3, 0-11-13-17-3 (arcs). Two of them pass 13 -> 17
        and one 5 -> 17: 2/3 and 1/3. NetworkX gives each half (F024)."""
        arcs = [(0, 1), (1, 5), (5, 17), (0, 7), (7, 13), (0, 11), (11, 13), (13, 17), (17, 3)]
        fx = net([(a, b, 1) for a, b in arcs], 18, True)
        third = 1 / 3
        self.same(value(NX, "cx_ebc_subset_nx", fx), [third] * 7 + [2 * third, 1])
        for r in ("cx_ebc_subset_nx_as_networkx", "cx_ebc_subset_nx_weighted_as_networkx"):
            self.same(reading(r, fx), [1 / 2] * 3 + [1 / 4] * 4 + [1 / 2, 1])

    def test_sampled_sources(self):
        """The star on 8 nodes, 7 of them sources. Each leaf that is one sends 6 paths over the centre. The estimate is 8/7 of the
        sum, halved; NetworkX divides by 6 sources where the centre is one of the 7, by 7 where it is not, times 7."""
        import centrality_extra_definition_oracle as cx
        fx = net([(0, i, 1) for i in range(1, 8)], 8)
        drawn = cx.sampled_sources(8, 7, 3)
        leaves = len(set(drawn) - {0})
        own = 6 * leaves / 2
        self.same(value(NX, "cx_bc_sampled_raw", fx), [8 / 7 * own] + [0] * 7)
        self.same(value(NX, "cx_bc_sampled", fx), [8 / 7 * own / 21] + [0] * 7)
        self.same(reading("cx_bc_sampled_raw_as_networkx", fx), [own * 7 / (6 if 0 in drawn else 7)] + [0] * 7)

    def test_autocorrelation(self):
        """Edge 0-1, node 2 alone, values 0, 7, 3: deviations -10/3, 11/3, -1/3, squares 222/9. At lag 1 the mean product is
        -110/9 over the variance 222/27: -55/37. sna's variance has the divisor 2: -110/111; and it writes 0 where no pair is."""
        fx = net([(0, 1, 1)], 3)
        self.same(value("inference", "network_autocorrelation_moran", fx), [1, -55 / 37, NAN, NAN])
        self.same(value("inference", "network_autocorrelation_correlation_sna", fx), [1, -110 / 111, 0, 0])

    def test_the_empty_map_is_an_isomorphism(self):
        self.same(value("isomorphism", "vf2pp_iso", net([], 0)), [1, 1])

    def test_triads_of_the_simple_digraph(self):
        """Three nodes, no arc but loops at 1 and 2: the one triple is empty, for every subset. For the subset {0} NetworkX takes
        the two loops for one mutual dyad."""
        import structure_nx_definition_oracle as st
        fx = net([(1, 1, 1), (2, 2, 1)], 3, True)
        ours, theirs, k = flat(value("structure_nx", "st_triads", fx)), reading("st_triads_as_networkx", fx), len(st.TRIADS)
        self.same(ours, ([1] + [0] * (k - 1)) * 3)
        self.assertEqual([x for x in theirs[2 * k:] if x], [1])
        self.assertEqual(theirs[2 * k + st.TRIADS.index("102")], 1)

    def test_least_matching_of_weights_over_many_orders(self):
        """Six nodes, all joined, weights from 1e-9 to 5e5: the least perfect matching weighs 2.0395e-8. A program solved once
        stops anywhere within 1e-6 of it, at 9.8e-8 with this one."""
        import structure_nx_definition_oracle as st
        w = [0.04677, 8.828e-08, 68880.0, 475900.0, 1.058e-08, 1.116e-09, 8.452e-09, 94.61, 6135.0, 9.829e-09, 1.363e-09, 0.1173,
             9.787e-05, 1.91e-09, 1.355e-09]
        pairs = [(i, j) for i in range(6) for j in range(i + 1, 6)]
        at = {p: Fr(x) for p, x in zip(pairs, w)}

        def every(left):
            if not left:
                return [Fr(0)]
            return [at[left[0], v] + x for v in left[1:] for x in every([y for y in left[1:] if y != v])]
        sums = sorted(every(list(range(6))))
        self.assertEqual(len(sums), 15)
        self.assertEqual(st.least_of_size(6, pairs, w, 3), float(sums[0]))
        self.assertAlmostEqual(float(sums[0]), 2.0395e-8, 20)
        self.assertEqual(st.least_of_size(6, pairs, [-x for x in w], 3), -float(sums[-1]))
        self.assertGreater(float(sums[1]), float(sums[0]))
        self.assertEqual(st.least_of_size(6, pairs, [1.0] * 15, 3), 3.0)
        self.assertIsNone(st.least_of_size(3, [(0, 1), (1, 2)], [1.0, 1.0], 2))

    def test_node_sets_compare_exact_sums(self):
        """The path 0-1-2-3 of lengths 0.1, 0.2, 0.3: both ends are at the sum of the three from the other end, one number, which
        doubles summed from either end give twice. With lengths 0.1, 0.3, 0.1 the inner nodes tie at 0.9."""
        self.assertNotEqual((0.1 + 0.2) + 0.3, 0.1 + (0.2 + 0.3))
        self.same(value("distance_measures", "dm_periphery_weighted", net([(0, 1, 0.1), (1, 2, 0.2), (2, 3, 0.3)], 4)), [0, 3])
        self.same(value("distance_measures", "dm_barycenter_weighted", net([(0, 1, 0.1), (1, 2, 0.3), (2, 3, 0.1)], 4)), [1, 2])

    def test_the_fiedler_vector_up_to_its_sign(self):
        """The path of 3: (1, 0, -1) / sqrt 2 or its negative, one answer. The tools' scripts go through the same step."""
        import numpy as np
        import graph_matrices_definition_oracle as gm
        v = np.array([1.0, 0.0, -1.0]) / math.sqrt(2)
        self.same(gm.signed(v), list(gm.signed(-v)))
        self.same(value("graph_matrices", "gm_fiedler_vector", net([(0, 1, 1), (1, 2, 1)], 3)), list(gm.signed(v)))

    def test_closeness_centralization(self):
        """0 -> 1, 0 -> 2, 0 -> 3, 1 -> 0, 2 -> 1, 3 -> 2, the digraph of the largest sum: sums of distances 3, 5, 6, 6 (node 1: 1 to
        0, 2 to the others), so 1 less 3/5, 1/2, 1/2: 7/5, and 1 by Freeman. igraph and sna divide by 9/4. Out of the star
        0 -> 1, 0 -> 2, 0 -> 3 only 0 reaches all: 3, and 1; without a rule for the others no value."""
        fx = net([(0, 1, 1), (0, 2, 1), (0, 3, 1), (1, 0, 1), (2, 1, 1), (3, 2, 1)], 4, True)
        e = "centralization_closeness"
        self.same(value("topography", e, fx), [1])
        self.same(reading(e + "_as_igraph", fx), [1.4 / 2.25])
        self.same(value("topography", e + "_sna", fx), [1.4 / 3])
        self.same(reading(e + "_sna_as_sna", fx), [1.4 / 2.25])
        star = net([(0, 1, 1), (0, 2, 1), (0, 3, 1)], 4, True)
        self.same(value("topography", e, star), [NAN])
        self.same(value("topography", e + "_sna", star), [1])
        self.same(reading(e + "_sna_as_sna", star), [4 / 3])


class BinaryMeasures(Base):
    def test_a_tie_of_weight_zero_is_a_tie(self):
        """One arc 0 -> 3 inside the first block (nodes 0, 3): of its two cells off the diagonal one is tied, 1 against an
        ideal block; the density of the block is 1/2. A matrix of the positive weights would hold no tie: 0."""
        for w in (0, 1):
            self.same(value("blockmodels", "blockmodel_criterion_structural", net([(0, 3, w)], 4, True)), [1])


class WholeLengths(Base):
    """Distances are taken in whole numbers of one unit and kept for the next reading of the same network: neither may
    change a value."""

    @staticmethod
    def in_fractions(n, arcs):
        d = [[Fr(0) if i == j else None for j in range(n)] for i in range(n)]
        for a, b, w in arcs:
            if a != b and (d[a][b] is None or w < d[a][b]):
                d[a][b] = w
        for k in range(n):
            for i in range(n):
                first = d[i][k]             # as it is before row i changes: it matters on a negative cycle only
                for j in range(n):
                    if None not in (first, d[k][j]) and (d[i][j] is None or first + d[k][j] < d[i][j]):
                        d[i][j] = first + d[k][j]
        return [tuple(r) for r in d]

    def test_the_distances_are_those_in_fractions(self):
        rng = random.Random(11)
        long = [Fr(1, x) for x in (rng.getrandbits(600) | 1 for _ in range(12))]     # no common unit of use
        self.assertEqual(exact_lengths.scale_of(long), 1)
        self.assertEqual(exact_lengths.scale_of([Fr(1, 4), Fr(5, 6)]), 12)
        for lengths in ([Fr(1)], [Fr(0), Fr(1, 3), Fr(0.1), Fr(7)], [Fr(-1, 2), Fr(1), Fr(3)], long):
            for _ in range(60):
                n = rng.randint(1, 7)
                arcs = [(rng.randrange(n), rng.randrange(n), rng.choice(lengths)) for _ in range(rng.randint(0, 14))]
                got = exact_lengths.distances(n, arcs)
                self.assertEqual(got, self.in_fractions(n, arcs), arcs)
                self.assertTrue(all(isinstance(x, Fr) for r in got for x in r if x is not None))

    def test_one_network_is_measured_once_and_another_is_not_taken_for_it(self):
        arcs = [(0, 1, Fr(2)), (1, 2, Fr(1))]
        d = exact_lengths.distances(3, arcs)
        self.assertIs(exact_lengths.distances(3, [(0, 0, Fr(1)), (0, 1, Fr(3))] + arcs[::-1]), d)
        self.assertEqual(exact_lengths.distances(3, [(0, 1, Fr(2)), (1, 2, Fr(2))])[0][2], 4)
        self.assertEqual(len(exact_lengths.distances(4, arcs)), 4)
        with self.assertRaises(TypeError):
            d[0][1] = 5             # a kept result cannot be written to


class ZeroDivisor(Base):
    """No value where one tool alone writes a number (method.html, "Where a formula divides by zero")."""

    def test_adjusted_mutual_information_of_two_partitions_into_single_nodes(self):
        """On three nodes both fixed partitions are single nodes: I, its expected value and the mean entropy
        are all ln 3, 0 / 0. scikit-learn's rule, taken before, gives 1."""
        self.same(value("communities", "compare_ami", net([(0, 1, 1)], 3)), [math.nan])
        self.same(value("communities", "compare_nmi", net([(0, 1, 1)], 1)), [1])

    def test_networkx_reads_a_normalized_betweenness_of_two_nodes_as_zero(self):
        pair = net([(0, 1, 1)], 2)
        self.same(value("core", "betweenness_normalized", pair), [math.nan, math.nan])
        self.same(reading("betweenness_normalized_as_networkx", pair), [0, 0])

    def test_the_best_group_is_not_rounded(self):
        """The path 0-1-2-3-4-5 and the group {1, 4}: of the 6 pairs of 0, 2, 3 and 5 only 2-3 does not pass it, 5/6.
        NetworkX rounds to 0.83, which was the definition's value too."""
        self.same(value("nx_order", "nxo_prominent_value", net([(i, i + 1, 1) for i in range(5)], 6)), [5 / 6])


if __name__ == "__main__":
    unittest.main()
