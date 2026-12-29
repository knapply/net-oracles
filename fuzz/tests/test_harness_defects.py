"""Oracle defects the fuzz triage found, each pinned by the smallest graph that
showed it (fuzz.md, "Harness defects fixed"): the test fails on the oracle as it
was and passes on the fixed one.

    python3 -m unittest discover -s fuzz/tests -v
"""
import functools
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
import unittest.mock
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "harness"))
sys.path.insert(0, str(ROOT / "harness" / "oracles"))
sys.path.insert(0, str(ROOT))
import run_oracles  # noqa: E402

os.environ.update(run_oracles.ONE_THREAD)       # as the scripts run; NumPy reads it when it is first imported, in the tests below
from runner.cells import is_na  # noqa: E402


def no_value(call) -> bool:
    """Whether the oracle has no value there: None, or declined with its reason (harness/unit.py Declined)."""
    import unit
    try:
        return call() is None
    except unit.Declined as exc:
        return bool(str(exc))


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
        import unit
        with self.assertRaises(unit.Refused):
            sm.ihara(graph(2, [(0, 1), (0, 1)], False))
        with self.assertRaises(unit.Refused):
            sm.ihara(graph(1, [(0, 0)], False))


    def test_a_determinant_of_0_from_the_arcs(self):
        """NetworkX's side gave the sign and the log of a rounding residue where I - uB is singular: on the complete
        graph of n nodes every row of it adds to 1 - (n - 2) u (seeds 20261230424 and 20261230626)."""
        import spectral_matrices_networkx_oracle as sn
        def complete(n):
            return graph(n, [(i, j) for i in range(n) for j in range(i)], False)
        for n, k in ((7, 1), (12, 0)):
            got = sn.ihara_left(complete(n))
            self.assertEqual(got[2 * k: 2 * k + 2], [0.0, -math.inf], n)
            self.assertIn(got[2 - 2 * k], (-1.0, 1.0))
            self.assertTrue(math.isfinite(got[3 - 2 * k]))
        self.assertNotIn(0.0, sn.ihara_left(complete(6)))
        # the bound that saves the elimination in whole numbers never passes a singular matrix
        import numpy as np
        self.assertTrue(sn.surely_regular(np.eye(4)))
        for m in ([[1.0, 2.0], [2.0, 4.0]], [[1.0, 1 / 3], [3.0, 1.0]], [[1.0, 1.0], [1.0, 1.0 + 2.0 ** -52]]):
            self.assertFalse(sn.surely_regular(np.array(m)), m)
        self.assertEqual(sn.ihara_left(graph(3, [], False)), [1.0, 0.0, 1.0, 0.0])


class SwapBudget(unittest.TestCase):
    """NetworkX's random search for three-arc swaps ran out of the 500 tries our script gave it on dense digraphs,
    where a try rarely hits one, and the row said that there is none (seed 20261230626)."""

    def test_a_dense_digraph_has_its_swaps(self):
        import rewiring_definition_oracle as rd
        import rewiring_networkx_oracle as rn
        d = ROOT / "fuzz" / "cases" / "swap_directed--networkx--c68d1709"
        arcs = [tuple(map(int, x.split(",")[:2])) for x in (d / "edges.csv").read_text().split()[1:]]
        e, g = {"fn": "swap_contract", "procedure": "directed"}, graph(10, arcs, True)
        self.assertEqual(rn.compute(g, e), [(1, 1, 1, 83)])
        self.assertEqual(rd.compute(g, e), [(1, 1, 1, 83)])

    def test_none_where_none_exists(self):
        import rewiring_definition_oracle as rd
        import rewiring_networkx_oracle as rn
        import unit
        star, e = graph(5, [(0, i) for i in range(1, 5)], True), {"fn": "swap_contract", "procedure": "directed"}
        self.assertEqual([is_na(x) for x in rd.compute(star, e)], [True])
        with self.assertRaises(unit.Refused):       # out of tries: the tool cannot say so
            rn.compute(star, e)


class DrawsOnEverySystem(unittest.TestCase):
    """The draws of small_world_sigma and _omega asked for the affinity of the process and for a fork, which macOS or
    Windows do not have: the script failed there and gave no value (platforms run 52290901680)."""

    def test_the_values_do_not_depend_on_the_processes(self):
        import networkx as nx
        import rewiring_networkx_oracle as rn
        g = nx.connected_watts_strogatz_graph(12, 4, 0.3, seed=1)
        got = {}
        for cores in (1, 2):
            with unittest.mock.patch.object(rn.portable, "usable_cpus", return_value=cores):
                got[cores] = rn.draws(nx.sigma, g, 1, 2, 50)
        self.assertEqual(got[1], got[2])
        self.assertGreater(len(set(got[1])), 1)

    def test_neither_affinity_nor_fork_is_needed(self):
        import networkx as nx
        import rewiring_networkx_oracle as rn
        g = nx.connected_watts_strogatz_graph(12, 4, 0.3, seed=1)
        ask = rn.multiprocessing.get_context

        def windows(method=None):
            if method == "fork":
                raise ValueError("cannot find context for 'fork'")
            return ask(method)
        without = {k: v for k, v in vars(os).items() if k != "sched_getaffinity"}
        two = {k: lambda: 2 for k in ("cpu_count", "process_cpu_count") if k in without}
        with unittest.mock.patch.object(rn.multiprocessing, "get_context", windows), \
                unittest.mock.patch.object(rn.portable, "os", SimpleNamespace(**{**without, **two})):
            self.assertEqual(rn.portable.usable_cpus(), 2)
            got = rn.draws(nx.sigma, g, 1, 2, 50)
        self.assertEqual(len(got), 50)


class GreedyWithTies(unittest.TestCase):
    """The greedy b-matching was given where edges of equal weight compete, so its weight was the tie-break's: 201
    against NetworKit's 200.5 on a path (seed 20261230626), and on uniform_weights the order of the file."""

    @staticmethod
    def weighted(n, edges):
        g = graph(n, [e[:2] for e in edges], False)
        g.weighted, g.weights = True, [e[2] for e in edges]
        return g

    def test_ties_that_compete_have_no_value(self):
        import bmatching_definition_oracle as bd
        import unit
        # capacities 1, 2, 3, 1: node 0 can take one of two edges of 0.5, and only one of them leaves 1-2 room
        with self.assertRaises(unit.Refused):
            bd.greedy(self.weighted(4, [(0, 1, 0.5), (0, 2, 0.5)]))
        path = ROOT / "fuzz" / "cases" / "louvain_seeds_weighted--any--51d10465" / "edges.csv"
        rows = [x.split(",") for x in path.read_text().split()[1:]]
        with self.assertRaises(unit.Refused):
            bd.greedy(self.weighted(170, [(int(a), int(b), float(w)) for a, b, w in rows]))

    def test_ties_that_do_not_compete_and_distinct_weights_have_one(self):
        import bmatching_definition_oracle as bd
        self.assertEqual(bd.greedy(self.weighted(4, [(1, 2, 0.5), (0, 2, 0.5)])), 1.0)
        self.assertEqual(bd.greedy(self.weighted(4, [(0, 1, 0.5), (0, 2, 0.75)])), 0.75)
        # an edge of 0.5 that a heavier one has shut out does not compete
        self.assertEqual(bd.greedy(self.weighted(4, [(0, 1, 2.5), (0, 2, 0.5), (0, 3, 0.5)])), 2.5)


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
        got = self.run_on([(0, 1), (1, 0)], [1.0, -2.0])
        self.assertTrue(len(got) == 1 and is_na(got[0]), got)  # unbounded: no value

    def test_negative_loop(self):
        got = self.run_on([(0, 1), (1, 1)], [1.0, -1.0])
        self.assertTrue(len(got) == 1 and is_na(got[0]), got)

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
    weigh 90 (fuzz run 49057219814). Above 12 nodes the definition now takes Horton's
    candidate cycles (one per root and non-tree edge), which contain a minimum cycle basis."""

    def setUp(self):
        import common
        import traversal_b_definition_oracle as tb
        self.spec, self.tb = common.load_manifest()["gb_mcb_weight"], tb

    def test_horton_beyond_twelve_nodes(self):
        # The 13-cycle has one cycle, of weight 13.
        g = graph(13, [(i, (i + 1) % 13) for i in range(13)], False)
        g.weighted, g.weights = True, [1.0] * 13
        self.assertEqual(self.tb.compute(self.spec, g), [13.0])
        # A 13-cycle with the chord 0-6 (weight 1): cycles of 7 and 8 edges, basis weight 15.
        g = graph(13, [(i, (i + 1) % 13) for i in range(13)] + [(0, 6)], False)
        g.weighted, g.weights = True, [1.0] * 14
        self.assertEqual(self.tb.compute(self.spec, g), [15.0])

    def test_small_graphs_unchanged(self):
        g = graph(4, [(0, 1), (1, 2), (2, 3), (3, 0), (0, 2)], False)
        g.weighted, g.weights = True, [1.0, 1.0, 1.0, 1.0, 0.0]
        self.assertEqual(self.tb.compute(self.spec, g), [4.0])


class CycleEnumerationLimit(unittest.TestCase):
    """gb_cycle_count wrote the length of cycles_of's list after it stopped at its limit of
    10^6 cycles: 9669955 on a 12-node graph with 57 edges where NetworkX, and an exact
    count by dynamic programming over node subsets, give 10481730 (fuzz run 49071975394). cycles_of now gives nothing when it stops early, and gb_cycle_count,
    which reads every cycle, gives no value; gb_aperiodic takes the gcd over closed walk
    lengths up to n instead, which is the same. The test lowers the limit so a 5-node graph
    reaches it."""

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
        self.assertTrue(no_value(lambda: self.tb.compute(self.manifest["gb_cycle_count"], self.complete(False))))

    def test_basis_from_hortons_candidates(self):
        """gb_mcb_weight had no value where the list stopped early; Horton's cycles hold a minimum basis."""
        g = self.complete(False)
        g.weighted, g.weights = True, [1.0, 3.0, 2.0, 7.0, 1.0, 4.0, 2.0, 5.0, 1.0, 2.0]
        early = self.tb.compute(self.manifest["gb_mcb_weight"], g)
        self.tb.cycles_of.__defaults__ = self.saved
        self.assertEqual(early, self.tb.compute(self.manifest["gb_mcb_weight"], g))

    def test_aperiodic(self):
        # Cycles of lengths 2 and 3: aperiodic, read from closed walks once cycles_of stops.
        self.assertEqual(self.tb.compute(self.manifest["gb_aperiodic"], self.complete(True)), [1.0])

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
            for e in ("gb_antichain_width", "gb_maxflow", "gb_edge_disjoint",
                      "gb_node_disjoint", "gb_stoer_wagner", "gb_k_edge_subgraphs"):
                with self.subTest(entry=e, directed=directed):
                    self.assertTrue(no_value(lambda: tb.compute(self.manifest[e], g)))
            g12 = graph(12, [(i, i + 1) for i in range(11)], directed)
            g12.weighted, g12.weights = True, [1.0] * 11
            self.assertIsNotNone(tb.compute(self.manifest["gb_stoer_wagner"], g12))

    def test_isomorphism_eight_nodes(self):
        import isomorphism_definition_oracle as iso
        for e in ("vf2pp_iso", "vf2pp_iso_labels"):
            with self.subTest(entry=e):
                params = self.manifest[e]["params"]
                self.assertTrue(no_value(lambda: iso.compute(graph(9, [(i, i + 1) for i in range(8)], False), params)))
                self.assertEqual(iso.compute(graph(8, [(i, i + 1) for i in range(7)], False), params)[0][1], 1)

    def test_resilience_brute_force(self):
        import resilience_definition_oracle as rs

        def path(n):
            g = graph(n, [(i, i + 1) for i in range(n - 1)], False)
            g.name, g.tags = f"generated_path{n}", []
            g.weighted, g.weights = True, [1.0] * (n - 1)
            return g
        for e, cap in (("flow_betweenness", 25), ("flow_betweenness_capacity", 25),
                       ("kpp_fragmentation_optimum_k2", 200),
                       ("kpp_distance_fragmentation_optimum_k2", 200)):
            with self.subTest(entry=e):
                self.assertTrue(no_value(lambda: rs.cell(e, self.manifest[e], path(cap + 1))))
                self.assertIsNotNone(rs.cell(e, self.manifest[e], path(5)))


class IsomorphismOnTheNullGraph(unittest.TestCase):
    """could_be_iso against perturbed(fixture), which adds the arc (0, n - 1), and tree_iso,
    whose trees are spanning trees from node 0, raised IndexError on a network without
    nodes, in the definition oracle and (tree_iso) the NetworkX one, so the whole oracle run
    stopped there. Neither has a value without nodes; both oracles now give none."""

    def test_null_graph(self):
        import common
        import isomorphism_definition_oracle as de
        manifest = common.load_manifest()
        mods = [de]
        try:
            import isomorphism_networkx_oracle as nxo
            mods.append(nxo)
        except ImportError:
            pass
        for e in ("could_be_iso_d_perturbed", "could_be_iso_dt_perturbed",
                  "could_be_iso_dtc_perturbed", "tree_iso"):
            for mod in mods:
                with self.subTest(entry=e, oracle=mod.__name__):
                    self.assertTrue(no_value(lambda: mod.compute(graph(0, [], False), manifest[e]["params"])))
        self.assertEqual(de.compute(graph(1, [], False), manifest["tree_iso"]["params"]),
                         [(1, 1), (1, 1), (1, 1), (0, 0)])


class MaximalCliquesOnALargeClique(unittest.TestCase):
    """could_be_iso_dtc's definition found maximal cliques by growing every clique, 2^k
    steps on a k-clique: on an 81-node generated graph with a 27-clique it ran out of
    memory and the oracle run stopped. It now uses Bron and Kerbosch's recursion with a
    pivot. On K24 the old code does not finish within the 60 seconds given here."""

    def test_k24(self):
        code = textwrap.dedent(f"""
            import sys
            sys.path[:0] = [{str(ROOT / "harness")!r}, {str(ROOT / "harness" / "oracles")!r}]
            import common, isomorphism_definition_oracle as de
            from types import SimpleNamespace
            k = 24
            pairs = [(a, b) for a in range(k) for b in range(a + 1, k)] + [(0, k)]
            g = SimpleNamespace(n=k + 1, src=[a for a, _ in pairs], tgt=[b for _, b in pairs],
                                directed=False, weighted=False, weights=None)
            print(de.compute(g, common.load_manifest()["could_be_iso_dtc_rev"]["params"]))
            """)
        try:
            out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                                 timeout=60)
        except subprocess.TimeoutExpired:
            self.fail("maximal cliques of K24 not found within 60 seconds")
        self.assertEqual(out.stdout.strip(), "[1]", out.stderr)

    def test_same_cliques(self):
        import random
        import isomorphism_definition_oracle as de
        r = random.Random(1)
        for _ in range(200):
            n, p = r.randint(1, 10), r.random()
            adj = [set() for _ in range(n)]
            for a in range(n):
                for b in range(a + 1, n):
                    if r.random() < p:
                        adj[a].add(b)
                        adj[b].add(a)
            found = sorted(sorted(c) for c in de.maximal_cliques(adj))
            brute = []
            for mask in range(1, 1 << n):
                c = [v for v in range(n) if mask >> v & 1]
                if all(b in adj[a] for a in c for b in c if a != b) and not any(
                        all(w in adj[v] for v in c) for w in range(n) if w not in c):
                    brute.append(c)
            self.assertEqual(found, sorted(brute))


class TreeIsomorphismOnADeepTree(unittest.TestCase):
    """tree_iso's canonical strings were built by recursion, one level per tree level, so
    a depth-first spanning tree of a 2479-node generated graph raised RecursionError and
    the oracle run stopped (NetworkX answered). They are now built bottom-up, and a free
    tree is rooted at a centre rather than at every node."""

    def test_path_of_3000(self):
        import common
        import isomorphism_definition_oracle as de
        n = 3000
        g = graph(n, [(i, i + 1) for i in range(n - 1)], False)
        self.assertEqual(de.compute(g, common.load_manifest()["tree_iso"]["params"]),
                         [(1, 1), (1, 1), (1, 1), (0, 0)])


class MaximalCliqueBudget(unittest.TestCase):
    """On a dense 396-node generated graph the maximal cliques of could_be_iso_dtc do not
    fit in memory (NetworkX gives no value there either). Past 10^6 maximal cliques the
    definition now gives no value; the test lowers the budget to 3."""

    def test_budget(self):
        import common
        import isomorphism_definition_oracle as de
        spec = common.load_manifest()["could_be_iso_dtc_rev"]["params"]
        g = graph(6, [(i, (i + 1) % 6) for i in range(6)], False)
        saved = getattr(de, "MAX_CLIQUES", None)
        de.MAX_CLIQUES = 3
        try:
            self.assertTrue(no_value(lambda: de.compute(g, spec)))
        finally:
            de.MAX_CLIQUES = saved
        self.assertEqual(de.compute(g, spec), [1])


class NonPositivePathLengths(unittest.TestCase):
    """The weighted distance measures of resilience_definition_oracle.py took weights as
    path lengths without asking whether they are positive: an edge of weight 0 put two
    nodes at distance 0 and the reciprocal raised ZeroDivisionError (kpp distance
    fragmentation and reach), and a negative or zero length broke the path counts of
    group betweenness (Fraction(0, 0)), so the oracle run stopped. A distance of 0 has no
    reciprocal, and a cycle of negative length leaves no shortest path: there these measures give no
    value. Group closeness keeps lengths of 0, and group betweenness lists the paths one by one."""

    def setUp(self):
        import common
        import resilience_definition_oracle as rs
        self.manifest, self.rs = common.load_manifest(), rs

    def path(self, weights):
        n = len(weights) + 1
        g = graph(n, [(i, i + 1) for i in range(n - 1)], False)
        g.weighted, g.weights, g.name, g.tags = True, list(weights), "generated", []
        return g

    def test_zero_and_negative(self):
        between = "group_betweenness_weighted"
        for e in ("kpp_distance_fragmentation_single_weighted", "kpp_distance_reach_single_weighted", between):
            for w in ([2.0, 0.0, 1.0], [2.0, -1.0, 1.0])[e == between:]:
                with self.subTest(entry=e, weights=w):
                    self.assertTrue(no_value(lambda: self.rs.cell(e, self.manifest[e], self.path(w))))
            self.assertIsNotNone(self.rs.cell(e, self.manifest[e], self.path([2.0, 0.5, 1.0])))

    def test_group_closeness(self):
        e = "group_closeness_weighted"
        self.assertIsNotNone(self.rs.cell(e, self.manifest[e], self.path([2.0, 0.0, 1.0, 1.0, 3.0])))
        self.assertTrue(no_value(lambda: self.rs.cell(e, self.manifest[e], self.path([2.0, -1.0, 1.0, 1.0, 3.0]))))


class SpanningTreesBeyondTheLargestDouble(unittest.TestCase):
    """gb_spanning_trees converted its exact count with float(), which raises OverflowError
    above the largest double (a dense 396-node graph has about 2 x 10^1004 spanning trees),
    so the oracle run stopped. The count is now rounded as IEEE 754 rounds it, to inf,
    which NetworkX also gives."""

    def test_complete_graph(self):
        import common
        import traversal_b_definition_oracle as tb
        spec = common.load_manifest()["gb_spanning_trees"]
        n = 200  # K_n has n^(n-2) spanning trees: 200^198 > 1.8 x 10^308
        g = graph(n, [(a, b) for a in range(n) for b in range(a + 1, n)], False)
        self.assertEqual(tb.compute(spec, g), [float("inf")])
        self.assertEqual(tb.compute(spec, graph(5, [(a, b) for a in range(5) for b in range(a + 1, 5)], False)),
                         [125.0])


class NegativeWeightsOutsideTheDomain(unittest.TestCase):
    """On negative weights the directed weighted clustering of the definition oracle took
    cube roots of negative products, and the weighted random spanning tree frequencies took
    sqrt(w_e w_f) of them: complex numbers or NaN, which the definition oracle wrote as NaN
    or could not write at all, as the NetworkX oracle of the frequencies could not either
    (cases effective_size_weighted--any--5774761f and information_centrality_weighted--any--
    7b8c3f64). Negative weights are outside these measures; the oracles now give no value."""

    def setUp(self):
        import common
        self.manifest = common.load_manifest()

    def test_directed_clustering(self):
        import nx_order_definition_oracle as no
        e = "nxo_directed_clustering_weighted"
        g = graph(3, [(0, 1), (1, 2), (2, 0), (1, 0)], True)
        g.weighted, g.weights, g.tags = True, [1.0, -2.0, 1.0, 3.0], []
        self.assertTrue(no_value(lambda: no.cell(e, self.manifest[e], g)))
        g.weights = [1.0, 2.0, 1.0, 3.0]
        self.assertTrue(all(isinstance(x, float) for x in no.cell(e, self.manifest[e], g)))

    def test_spanning_tree_frequencies(self):
        import trees_random_definition_oracle as de
        mods = [de]
        try:
            import trees_random_networkx_oracle as nxo
            mods.append(nxo)
        except ImportError:
            pass
        g = graph(4, [(0, 1), (1, 2), (2, 3), (3, 0), (0, 2)], False)
        g.weighted, g.tags, g.name = True, [], "generated"
        for e in ("rst_edge_freq_weighted", "rst_pair_freq_weighted"):
            for mod in mods:
                with self.subTest(entry=e, oracle=mod.__name__):
                    g.weights = [1.0, -1.0, 2.0, 1.0, 1.0]
                    self.assertTrue(no_value(lambda: mod.cell(e, self.manifest[e], g)))
                    g.weights = [1.0, 1.0, 2.0, 1.0, 1.0]
                    self.assertTrue(all(0 <= x <= 1 for x in mod.cell(e, self.manifest[e], g)))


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
            for (f in c("unit.R", file.path("oracles", "r_spectral.R"))) {
              exprs <- parse(file.path(Sys.getenv("SRC"), "harness", f))
              for (e in exprs) {
                if (is.call(e) && identical(e[[1]], as.name("<-")) &&
                    as.character(e[[2]]) %in% c("format_cells", "fmt", "write_values", "shares_from_mixing")) eval(e)
              }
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
            self.assertTrue(math.isnan(rows[1][3]))        # no tie: the E-I index is 0 / 0
            self.assertEqual(rows[1][4], 0.0)
            one = read_values(Path(out) / "x" / "one" / "group_shares.csv")[0]
            self.assertEqual(one[:3], (1.0, 0.0, 0.0))
            self.assertTrue(math.isnan(one[3]) and math.isnan(one[4]))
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
            decline <- function(why) NULL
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


def weighted(n, edges, w, directed=False):
    g = graph(n, edges, directed)
    g.weighted, g.weights = True, [float(x) for x in w]
    return g


class ZeroLengthShortestPaths(unittest.TestCase):
    """With the weights as lengths, an edge of weight 0 makes each end precede the other, so the
    predecessor arcs hold a cycle. The definition oracles summed sigma(u) over predecessors in
    order of distance (paths_count) or multiplied sigma(s, u) sigma(v, t) (edge betweenness),
    which counts walks round that cycle in an order-dependent way (fuzz run 49260102437: 6 on an
    edge of a 3-node network). Shortest paths are paths, no node twice: the fixed oracles count
    them exactly, checked here against every simple path listed by NetworkX."""

    def test_paths_count_triangle(self):
        import paths_definition_oracle as pd
        spec = {"params": {"fn": "paths_count", "lengths": "weights"}}
        # 0-1 and 0-2 of length 1, 1-2 of length 0: two shortest paths to 1 (0-1, 0-2-1) and to 2
        self.assertEqual(pd.compute(spec, weighted(3, [(0, 1), (0, 2), (1, 2)], [1, 1, 0])),
                         [1.0, 2.0, 2.0])

    def test_paths_count_zero_arc_against_index_order(self):
        import paths_definition_oracle as pd
        spec = {"params": {"fn": "paths_count", "lengths": "weights"}}
        # 0->2 and 0->1 of length 1, 2->1 of length 0: node 1 is reached by 0-1 and 0-2-1
        g = weighted(3, [(0, 2), (0, 1), (2, 1)], [1, 1, 0], directed=True)
        self.assertEqual(pd.compute(spec, g), [1.0, 2.0, 1.0])

    def test_edge_betweenness_star_with_zero_edge(self):
        import roles_definition_oracle as ro
        g = weighted(3, [(0, 1), (0, 2)], [2, 0])
        self.assertEqual(ro.edge_betweenness(g, True, False, False), [2.0, 2.0])

    def test_edge_betweenness_against_listed_paths(self):
        import random
        from collections import defaultdict
        from fractions import Fraction
        import networkx as nx
        import roles_definition_oracle as ro
        rng = random.Random(7)
        for _ in range(60):
            n, m, directed = rng.randint(2, 6), rng.randint(1, 9), rng.random() < 0.5
            edges = [(rng.randrange(n), rng.randrange(n)) for _ in range(m)]
            w = [rng.choice((0, 1, 2, 3)) for _ in range(m)]
            h = nx.MultiDiGraph()
            h.add_nodes_from(range(n))
            for i, (a, b) in enumerate(edges):
                if a != b:
                    h.add_edge(a, b, key=i, w=w[i])
                    if not directed:
                        h.add_edge(b, a, key=i, w=w[i])
            eb = defaultdict(Fraction)
            for s in range(n):
                for t in range(n):
                    paths = list(nx.all_simple_edge_paths(h, s, t)) if s != t else []
                    if not paths:
                        continue
                    lengths = [sum(h.edges[e]["w"] for e in p) for p in paths]
                    best = [p for p, x in zip(paths, lengths) if x == min(lengths)]
                    for p in best:
                        for e in p:
                            eb[e[2]] += Fraction(1, len(best))
            scale = 1 if directed else Fraction(1, 2)
            want = [float(eb[i] * scale) for i in range(m)]
            self.assertEqual(ro.edge_betweenness(weighted(n, edges, w, directed), True, False, False),
                             want, (edges, w, directed))

    def test_a_zero_loop_precedes_its_node_only_in_the_bare_relation(self):
        import paths_definition_oracle as pd
        spec = {"params": {"fn": "paths_predecessors", "lengths": "weights"}}
        g = weighted(1, [(0, 0), (0, 0)], [0, 0])
        # one node with two loops of weight 0: d(0) + 0 = d(0), as NetworkX's Dijkstra says, but no
        # path visits a node twice, so the loop precedes nothing on a shortest path. A record is
        # v (n + 1) + u for each predecessor u of v, and u = n where v has none
        tight = {"params": dict(spec["params"], relation="tight")}
        self.assertEqual([pd.compute(tight, g), pd.compute(spec, g)], [[(0,)], [(1,)]])


class ZeroWeightTieInInformationCentrality(unittest.TestCase):
    """A tie of weight 0 passed the definition oracle's connectivity check while adding nothing to
    L + J, which was then singular, and every value came out as rounding noise (-8.3e-17; fuzz run
    49260102437). Such a tie is no tie: the node it held is left out as an isolate, and the rest
    gives sna's values for the network without it (2, 1.5, 1.2 for the star 0-1 weight 2, 0-3)."""

    def test_star_with_zero_tie(self):
        import roles_definition_oracle as ro
        got = ro.information_centrality(weighted(4, [(0, 3), (0, 1), (0, 2)], [1, 2, 0]), True)
        for a, b in zip(got, [2.0, 1.5, 0.0, 1.2]):
            self.assertAlmostEqual(a, b, places=12)


class GreedyMergersAcrossCancellingEdges(unittest.TestCase):
    """The definition's fast greedy took two groups as joined only when the weights between
    them summed to something other than 0, so with negative weights it passed over a merger
    of groups joined by edges that cancel (3-8 weight -1, 3-6 weight 1) although it raised Q
    by 2 (0 - (-1)(31)) / 50^2 = 0.0248 (fuzz seed 20261215303, s036_isolates: 0.2152 against
    NetworkX's 0.24). Clauset, Newman and Moore merge groups joined by an edge, as NetworkX
    does; the definition now does the same, and its value is NetworkX's 6/25."""

    EDGES = [(7, 8), (7, 2), (7, 9), (7, 4), (7, 5), (7, 6), (7, 0), (8, 4), (8, 6), (8, 3), (2, 5),
             (9, 4), (9, 5), (9, 6), (9, 3), (4, 6), (4, 0), (5, 6), (5, 0), (6, 0), (6, 3)]
    W = [-2, 1, 3, 2, 3, 3, 1, 2, 1, -1, -1, 2, 1, 1, -1, 3, 3, -2, 2, 3, 1]

    def test_cancelling_edges_still_join(self):
        from fractions import Fraction
        import groups_definition_oracle as gd
        g = weighted(11, self.EDGES, self.W)
        self.assertEqual(gd.fast_greedy(g, True, Fraction(1), "value"), [0.24])
        labels = gd.fast_greedy(g, True, Fraction(1), "membership")
        groups = sorted(sorted(v for v in range(11) if labels[v] == c) for c in set(labels))
        # NetworkX also merges node 2 (strength 0) into 5, 7, 9 at a gain of exactly 0
        self.assertEqual(groups, [[0, 3, 4, 6, 8], [1], [2], [5, 7, 9], [10]])

    def test_networkx_check_takes_the_same_pairs(self):
        import groups_networkx_oracle as gn
        groups, consistent = gn.greedy_with_tie_check(weighted(11, self.EDGES, self.W), True, 1.0)
        self.assertTrue(consistent)  # every merger NetworkX makes is a best one of joined groups
        self.assertAlmostEqual(gn.engine_rule_modularity(weighted(11, self.EDGES, self.W), True, 1.0),
                               0.24, places=15)


class CorePeripheryStarLimit(unittest.TestCase):
    """The continuous core-periphery correlation is a supremum over c >= 0, and on a 106-node
    digraph of 179 arcs (fuzz seed 20261217000, m005_gnp_sparse) it is approached as one node's
    c outgrows the rest: the definition's search stopped at 0.1548292750 while R's search in
    log c reached 0.1632190751. The definition now also takes the limit of a dominant node in
    closed form (nonnegative least squares on the pairs at that node), which gives the higher
    value; checked here against points with c finite, whose correlations approach it."""

    ARCS = (
        "2-15 3-38 3-63 4-12 5-24 6-37 9-5 9-28 9-57 9-94 9-101 10-6 10-20 10-37 10-85 11-4 11-92 12-3 "
        "12-58 13-23 13-94 15-13 15-18 15-74 15-79 15-98 16-74 17-5 18-43 19-15 19-59 21-75 21-101 22-62 "
        "22-68 24-23 24-35 24-47 24-91 25-58 25-73 26-14 27-84 28-16 28-21 28-70 29-52 30-3 31-21 32-57 "
        "33-13 33-47 34-9 34-38 34-96 35-39 35-66 38-72 38-94 39-72 40-73 40-80 41-8 41-102 42-29 42-39 "
        "42-52 43-35 44-84 46-79 47-12 48-11 48-101 50-40 50-56 50-65 51-15 51-98 52-64 53-3 53-66 54-14 "
        "54-101 55-26 55-79 55-93 57-14 57-19 58-29 58-48 59-72 59-94 60-15 62-22 62-64 63-27 63-87 65-40 "
        "65-54 65-63 65-68 67-10 67-15 68-59 68-64 69-104 70-3 70-47 70-99 71-39 71-63 72-50 72-98 73-0 "
        "73-39 73-88 73-98 74-1 74-54 75-63 75-77 75-95 76-31 76-75 77-18 77-31 77-76 77-92 78-76 79-42 "
        "80-9 80-30 81-92 82-13 82-39 82-80 82-87 83-43 84-55 84-98 86-2 86-4 87-38 87-42 87-49 89-24 "
        "89-56 89-75 89-78 89-93 90-68 91-66 91-78 91-87 92-101 93-65 93-100 93-101 94-12 94-13 95-10 "
        "96-17 96-30 96-82 97-1 97-12 97-23 98-21 100-9 100-29 100-80 101-70 101-75 101-104 102-105 "
        "104-41 104-62 105-40 105-74 "
    )

    def fixture(self):
        edges = [tuple(int(v) for v in a.split("-")) for a in "".join(self.ARCS).split()]
        return graph(106, edges, True)

    def test_star_limit_is_approached_by_finite_points(self):
        import numpy as np
        from scipy.optimize import nnls
        import groups_definition_oracle as gd
        fx = self.fixture()
        a, mask = gd.value_matrix(fx, False)
        x = a[mask]
        limit = gd.star_limit_correlation(x, mask, fx.n, fx.directed)
        self.assertAlmostEqual(limit, 0.16321907506989, delta=1e-12)
        # The cone projection again, from the explicit pairs-by-nodes matrix (not its Gram
        # matrix): node 15 dominates, the others take the least-squares weights.
        rows, cols = np.nonzero(mask)
        others = [j for j in range(fx.n) if j != 15]
        d = np.zeros((len(x), len(others)))
        for k, j in enumerate(others):
            d[((rows == 15) & (cols == j)) | ((rows == j) & (cols == 15)), k] = 1.0
        v, _ = nnls(d - d.mean(axis=0), x - x.mean())
        for eps in (1e-3, 1e-6):
            c = np.insert(v, 15, 1.0 / eps)
            y = np.outer(c, c)[mask]
            r = np.corrcoef(x, y)[0, 1]
            self.assertGreater(r, 0.1632)          # far above the old 0.15483
            self.assertLess(r, limit + 1e-12)
            self.assertAlmostEqual(r, limit, delta=10 * eps)

    def test_value_is_the_supremum(self):
        """In a process of its own on one thread, as the script runs (run_oracles.ONE_THREAD): the search multiplies
        106 x 106 matrices 20,777 times, 4 s on a hosted machine and 14 s on one thread of a busy one, but a
        multithreaded OpenBLAS there waits for its threads at every product and took 101 s for the first of 83 searches.
        The search does end: each is limited to 5,000 steps, and another follows only where the correlation, at most 1, rose
        by more than 1e-13 (at most 15 in a row on 192 random networks, stars among them)."""
        code = ("import sys; sys.path[:0] = sys.argv[1:]\n"
                "import groups_definition_oracle as gd, test_harness_defects as t\n"
                "print(repr(gd.continuous_cp(t.CorePeripheryStarLimit().fixture(), False)[0]))")
        done = subprocess.run([sys.executable, "-c", code, *map(str, (ROOT / "harness" / "oracles", ROOT / "harness", Path(__file__).parent))],
                              env={**os.environ, **run_oracles.ONE_THREAD}, capture_output=True, text=True, timeout=600)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertAlmostEqual(float(done.stdout), 0.16321907506989, delta=1e-12)   # R stats: 0.16321907506984


class EigenvectorNearATiedPair(unittest.TestCase):
    """On the 31-node path of case hits_hubs--igraph--8710e63c (loops at 26 and 28) the two
    leading eigenvalues of A + A^T differ by 0.26%, and ARPACK's eigenvector carries its residual
    over that gap: igraph 2.8e-13 from the value in 50-digit arithmetic at node 26 (fuzz run
    50104389370), over eigenvector_undirected's absolute tolerance of 1e-13. igraph's block now
    carries 1e-12; the dense eigendecomposition is within 5e-15 and keeps the entry's."""

    EXACT = 2.5380086255285591e-05      # mpmath, 50 digits
    DEFINITION = 2.538008625100138e-05
    IGRAPH = 2.538008597813247e-05

    def test_pair_agrees_and_each_side_is_within_its_own_tolerance(self):
        if str(ROOT / "fuzz") not in sys.path:
            sys.path.insert(0, str(ROOT / "fuzz"))
        import triage
        spec = triage.load_manifest(ROOT / "harness" / "manifest")["eigenvector_undirected"]
        oracles = spec["oracles"]
        outcome, _ = triage.pair_outcome(spec, oracles["definition"], oracles["igraph"],
                                         [self.DEFINITION], [self.IGRAPH], "g", set(),
                                         "definition", "igraph")
        self.assertEqual(outcome, "agree")
        from compare import tolerance
        for name, value in (("definition", self.DEFINITION), ("igraph", self.IGRAPH)):
            rel, abs_ = tolerance(spec, oracles[name])
            self.assertLessEqual(abs(value - self.EXACT), max(abs_, rel * self.EXACT), name)


class DistancesOnANegativeCycle(unittest.TestCase):
    """Floyd-Warshall on a network with a cycle of negative length returns finite numbers that
    depend on its order of updates (rustworkx's floyd_warshall_numpy gives -3 for the pair 0, 1 of
    the path 0-1 (weight -1), 1-2 (weight 2), and the definition oracle did the same); a walk
    round the cycle can be repeated without end, so no shortest distance exists. The definition
    now writes no value (nan) there, and keeps its values where a negative arc closes no
    negative cycle."""

    def run_on(self, fn, n, edges, w, directed):
        import descriptive_definition_oracle as dd
        return dd.compute(weighted(n, edges, w, directed), {"fn": fn, "mode": "out", "weighted": True})

    def test_undirected_negative_edge(self):
        for fn in ("distances", "mean_distance", "diameter", "eccentricity", "radius"):
            got = self.run_on(fn, 3, [(0, 1), (1, 2)], [-1, 2], False)
            flat = [x for r in got for x in (r if isinstance(r, tuple) else (r,))]
            self.assertTrue(flat and all(math.isnan(x) for x in flat), (fn, got))

    def test_negative_loop(self):
        got = self.run_on("distances", 2, [(0, 1), (1, 1)], [1, -1], True)
        self.assertTrue(math.isnan(got[0][1]) and math.isnan(got[1][1]), got)       # each walk to node 1 can turn there
        self.assertEqual((got[0][0], got[1][0]), (0.0, math.inf))                  # nobody meets the loop on the way to 0

    def test_negative_arc_without_negative_cycle(self):
        got = self.run_on("distances", 3, [(0, 1), (1, 2), (0, 2)], [1, -2, 5], True)
        self.assertEqual([list(r) for r in got][0][:3], [0.0, 1.0, -1.0])


class AllPairsOnANegativeCycle(unittest.TestCase):
    """The other definition oracles that run Floyd-Warshall (centrality_extra, distance_measures,
    groups, layout) asked no more than descriptive did whether a cycle of negative length exists,
    and returned the numbers its order of updates left: on the path 0-1 (weight -1), 1-2 (weight 2)
    a Wiener index of -14, a global efficiency of -0.233, a compactness of -0.233 (the committed
    value on senate_month was -6.1e-22), a stress sum of 7.65, betweenness 0 everywhere. Each now
    gives nan there (a node set no value), as descriptive does, and keeps its values where a
    negative arc closes no negative cycle. Shortest-path counts on such an arc follow the
    shortest-path arcs in topological order: by distance, a node was counted before its
    predecessor across the negative arc, and betweenness divided by 0."""

    PATH = (3, [(0, 1), (1, 2)], [-1, 2], False)          # an undirected negative edge
    LOOP = (3, [(0, 1), (1, 2), (2, 0), (1, 1)], [1, 1, 1, -1], True)   # a negative loop
    ARC = (3, [(0, 1), (1, 2), (0, 2)], [1, -2, 5], True)  # a negative arc, no negative cycle

    def setUp(self):
        import common
        self.manifest = common.load_manifest()

    def numbers(self, oracle, entry, case):
        import importlib
        mod = importlib.import_module(oracle)
        if hasattr(mod, "_CACHE"):
            mod._CACHE.clear()
        g = weighted(*case)
        g.name = repr(case)          # distance_measures caches its distances by network name
        import unit
        try:
            return mod.compute(self.manifest[entry], g)
        except unit.Declined:
            return None

    ENTRIES = [("distance_measures_definition_oracle", k) for k in (
        "dm_wiener_weighted", "dm_wiener_strength", "dm_schultz_weighted", "dm_gutman_weighted",
        "dm_harmonic_diameter_weighted", "dm_global_efficiency_weighted",
        "dm_closeness_vitality_weighted")] + [("centrality_extra_definition_oracle", k) for k in (
        "cx_bc_all_distinct_weighted", "cx_bc_subset_nx_weighted", "cx_ebc_subset_nx_weighted",
        "cx_bc_sampled_weighted", "cx_percolation_weighted", "cx_load_weighted_definition")]

    def test_no_value_on_a_negative_cycle(self):
        for case in (self.PATH, self.LOOP):
            for oracle, entry in self.ENTRIES:
                got = self.numbers(oracle, entry, case)
                self.assertTrue(got and all(math.isnan(x) for x in got), (entry, case, got))
            for entry in ("dm_center_weighted", "dm_periphery_weighted", "dm_barycenter_weighted"):
                self.assertIsNone(self.numbers("distance_measures_definition_oracle", entry, case),
                                  (entry, case))
            import groups_definition_oracle as gd
            import layout_definition_oracle as lo
            self.assertTrue(math.isnan(gd.compactness(weighted(*case), True)[0]), case)
            self.assertTrue(math.isnan(lo.stress_value(weighted(*case), True)), case)

    def test_values_kept_without_a_negative_cycle(self):
        import groups_definition_oracle as gd
        self.assertEqual(self.numbers("distance_measures_definition_oracle",
                                      "dm_global_efficiency_weighted", self.ARC), [-1 / 12])
        self.assertEqual(gd.compactness(weighted(*self.ARC), True), [-1 / 12])
        # the shortest path 0 -> 2 runs through 1 (1 - 2 = -1 < 5)
        self.assertEqual(self.numbers("centrality_extra_definition_oracle",
                                      "cx_bc_all_distinct_weighted", self.ARC), [0.0, 1.0, 0.0])
        self.assertEqual(self.numbers("centrality_extra_definition_oracle",
                                      "cx_load_weighted_definition", self.ARC), [0.0, 1.0, 0.0])

    def test_distance_zero_has_no_reciprocal(self):
        # Zero weights put two distinct nodes at distance 0: no value (as before this check; a
        # nan there was new, and the fuzz of seed 20261215000 flagged it against igraph's inf
        # and NetworkX's 12.77 on graphs tagged zero_weights).
        import groups_definition_oracle as gd
        import layout_definition_oracle as lo
        case = (3, [(0, 1), (1, 2)], [0, 2], False)
        self.assertIsNone(gd.compactness(weighted(*case), True))
        self.assertIsNone(lo.stress_value(weighted(*case), True))
        self.assertTrue(no_value(lambda: lo.compute(weighted(*case), {"fn": "layout_stress_value", "weighted": True})))

    def test_unreachable_pairs_settle_the_index_on_a_negative_cycle(self):
        # A pair with no path has no distance whatever the lengths: on a disconnected network an
        # index is inf and the node sets are empty, negative cycle or not, as NetworkX gives (the
        # fuzz of seed 20261215000 flagged a nan there). Lengths are read only when all connect.
        split = (4, [(0, 1), (2, 3)], [-1, 2], False)
        for entry in ("dm_wiener_weighted", "dm_wiener_strength", "dm_schultz_weighted",
                      "dm_gutman_weighted"):
            self.assertEqual(self.numbers("distance_measures_definition_oracle", entry, split),
                             [math.inf], entry)
        for entry in ("dm_center_weighted", "dm_periphery_weighted", "dm_barycenter_weighted"):
            self.assertEqual(self.numbers("distance_measures_definition_oracle", entry, split),
                             [], entry)
        got = self.numbers("distance_measures_definition_oracle", "dm_global_efficiency_weighted",
                           split)
        self.assertTrue(math.isnan(got[0]))


class FloydWarshallOraclesOnANegativeCycle(unittest.TestCase):
    """The remaining definition oracles that run Floyd-Warshall (roles, topography, graph_theory,
    nx_shims) asked no more than distance_measures did whether a cycle of negative length exists,
    and returned what its order of updates left: on the path 0-1 (-1), 1-2 (2) weighted reach 2
    at every node, closeness -1, a Voronoi distance of -6, a nearest-neighbour tour of length -14
    (the committed tour on senate_month had length -2.1e23 and its heuristic checks passed), and
    floyd_warshall_tree's distances where NetworkX raises NetworkXUnbounded. A value that reads a
    distance passing a negative cycle is now nan (per node where the node's own distances are
    read: on the split network below the component without one keeps its values), and node
    assignments, tours, their checks and the tree's entries have no value. Reach without a limit
    reads no length and stands. On a negative arc that closes no cycle, edge betweenness divided
    by 0 (counts by distance) and closeness by a sum of distances of 0; the first now lists the
    shortest paths, the second gives no value, as compactness at distance 0."""

    PATH = (3, [(0, 1), (1, 2)], [-1, 2], False)          # an undirected negative edge
    LOOP = (3, [(0, 1), (1, 2), (2, 0), (1, 1)], [1, 1, 1, -1], True)   # a negative loop
    SPLIT = (5, [(0, 1), (2, 3), (3, 4)], [-1, 2, 3], False)  # one component with a negative edge
    ARC = (3, [(0, 1), (1, 2), (0, 2)], [1, -2, 5], True)  # a negative arc, no negative cycle

    def setUp(self):
        import common
        self.manifest = common.load_manifest()

    def run_entry(self, entry, case):
        import graph_theory_definition_oracle as gt
        import nx_shims_definition_oracle as ns
        import roles_definition_oracle as ro
        import topography_definition_oracle as to
        spec, g = self.manifest[entry]["params"], weighted(*case)
        g.name = repr(case)
        if entry.startswith("gt_"):
            return gt.MEASURES[entry](g, spec)
        if entry.startswith("nxs_"):
            return ns.compute(spec, g)
        if spec["fn"] in ("closeness", "harmonic") and entry != "proximity_prestige_weighted":
            return to.compute(g, spec)
        return ro.evaluate(g, spec)

    NUMBERS = ["reach_weighted", "reach_weighted_strength", "proximity_prestige_weighted",
               "edge_betweenness_weighted", "edge_betweenness_weighted_strength",
               "closeness_weighted", "closeness_wf_weighted", "closeness_weighted_strength",
               "harmonic_weighted", "harmonic_weighted_strength", "gt_voronoi_distance"]

    def test_nan_on_a_negative_cycle(self):
        for case in (self.PATH, self.LOOP):
            for entry in self.NUMBERS:
                got = self.run_entry(entry, case)
                if entry == "edge_betweenness_weighted_strength":
                    self.assertIsNone(got, case)            # 1 / w is a length for strengths above 0 alone
                    continue
                self.assertTrue(got and all(math.isnan(x) for x in got), (entry, case, got))
        for entry in ("gt_tsp_exact_length", "gt_tsp_heuristics_bound", "gt_tsp_christofides_ratio"):
            got = self.run_entry(entry, self.PATH)
            self.assertTrue(got and all(math.isnan(x) for x in got), (entry, got))

    def test_no_value_on_a_negative_cycle(self):
        for entry in ("gt_voronoi_cells", "nxs_fw_tree_dist", "nxs_fw_tree_pred", "nxs_fw_tree_valid",
                      "gt_tsp_nn_tour", "gt_tsp_exact_valid", "gt_tsp_heuristics_valid"):
            self.assertTrue(no_value(lambda: self.run_entry(entry, self.PATH)), entry)
        self.assertTrue(no_value(lambda: self.run_entry("gt_voronoi_cells", self.LOOP)))

    def test_nodes_clear_of_the_cycle_keep_their_values(self):
        nan = math.nan
        for entry, want in (("reach_weighted", [nan, nan, 1.0, 2.0, 1.0]),
                            ("closeness_weighted", [nan, nan, 2 / 7, 0.4, 0.25]),
                            ("harmonic_weighted", [nan, nan, 0.7, 5 / 6, 8 / 15]),
                            ("gt_voronoi_distance", [nan, nan, 0.0, 2.0, 5.0])):
            got = self.run_entry(entry, self.SPLIT)
            self.assertEqual(len(got), 5, entry)
            for x, y in zip(got, want):
                self.assertTrue(math.isnan(x) if math.isnan(y) else math.isclose(x, y), (entry, got))
        # edge betweenness reads every pair, so one undefined pair leaves no edge a value
        self.assertTrue(all(math.isnan(x) for x in self.run_entry("edge_betweenness_weighted",
                                                                  self.SPLIT)))
        # reach without a limit is reachability, which no length changes
        import roles_definition_oracle as ro
        self.assertEqual(ro.reach(weighted(*self.PATH), {"k": "inf", "weighted": True}), [2.0] * 3)

    def test_a_negative_arc_without_a_cycle(self):
        # shortest paths 0 -> 1, 0 -> 1 -> 2 (1 - 2 = -1 < 5) and 1 -> 2
        self.assertEqual(self.run_entry("edge_betweenness_weighted", self.ARC), [2.0, 2.0, 0.0])
        self.assertEqual(self.run_entry("reach_weighted", self.ARC), [2.0, 1.0, 0.0])
        # node 0's distances 1 and -1 sum to 0: no reciprocal, no value
        self.assertTrue(no_value(lambda: self.run_entry("closeness_weighted", self.ARC)))
        self.assertEqual(self.run_entry("nxs_fw_tree_dist", self.ARC),
                         [(0, 0, 0.0), (0, 1, 1.0), (0, 2, -1.0), (1, 1, 0.0), (1, 2, -2.0), (2, 2, 0.0)])

    def test_distance_zero_has_no_reciprocal(self):
        # harmonic centrality divided by a distance of 0 (zero weights) and stopped the run
        case = (3, [(0, 1), (1, 2)], [0, 2], False)
        self.assertTrue(no_value(lambda: self.run_entry("harmonic_weighted", case)))

    def test_the_other_all_pairs_oracles_read_no_negative_length(self):
        # resilience and steiner give no value on any negative length before Floyd-Warshall runs,
        # and twomode's distances count hops, so no negative cycle reaches their numbers
        import resilience_definition_oracle as rd
        import steiner_definition_oracle as sd
        import unit
        g = weighted(*self.PATH)
        for entry in ("kpp_distance_fragmentation_single_weighted", "kpp_distance_reach_single_weighted",
                      "group_closeness_weighted", "group_betweenness_weighted"):
            g.name = "path"
            self.assertTrue(no_value(lambda: rd.cell(entry, self.manifest[entry], g)), entry)
        with self.assertRaises(unit.Refused):
            sd.compute(g, self.manifest["steiner_bounds_kou_weighted"]["params"])


class TrophicLevelsOnNegativeWeights(unittest.TestCase):
    """Levine's trophic level is 1 plus the diet-weighted mean level of a node's prey. With a
    negative weight the definition oracle solved the equations anyway (node 1 at level 4 with prey
    at levels 1 and 2) or divided by an in-strength of 0 and stopped its run; it now gives no value
    on negative weights, declared undefined for both sides."""

    def test_no_value_on_negative_weights(self):
        import centrality_extra_definition_oracle as ce
        spec = {"fn": "cx_trophic", "what": "levels", "weighted": True}
        for w in ([1, -2, 1], [1, -1, 1]):
            self.assertIsNone(ce.trophic(weighted(3, [(0, 1), (2, 1), (0, 2)], w, True), spec))
        self.assertEqual(ce.trophic(weighted(3, [(0, 1), (2, 1), (0, 2)], [1, 1, 1], True), spec),
                         [1.0, 2.5, 2.0])


class ArpackWithoutConvergence(unittest.TestCase):
    """On a periodic digraph (O20, seed 20261215404's m002_cycle with its weights) ARPACK fails to
    converge in some calls of nx.eigenvector_centrality_numpy and raises ArpackNoConvergence, which
    the NetworkX oracle did not catch, so the exception ended the script's run. It now gives no
    value for that cell."""

    def test_no_value_when_arpack_does_not_converge(self):
        from unittest import mock
        import networkx as nx
        from scipy.sparse.linalg import ArpackNoConvergence
        import common
        import topography_networkx_oracle as tn
        spec = common.load_manifest()["eigenvector_weighted_networkx"]
        g = weighted(3, [(0, 1), (1, 2), (2, 0)], [1, 2, 1], True)
        g.tags = ["weighted"]

        def fails(*args, **kwargs):
            raise ArpackNoConvergence("ARPACK error -1: No convergence", [], [])
        with mock.patch.object(nx, "eigenvector_centrality_numpy", fails):
            self.assertTrue(no_value(lambda: tn.compute("eigenvector_weighted_networkx", spec, g)))


class KouTreesThroughZeroWeightEdges(unittest.TestCase):
    """Kou's tree with edges of weight 0 (steiner_kou_weighted, deep fuzz seed 20261218303,
    m009_sbm). The definition oracle collected the predecessors of a node during its Dijkstra
    search, only while the node was unsettled; an edge of weight 0 between two nodes at the same
    distance was missed when the far end was settled first, so equal shortest paths went unseen
    and the oracle reported one tree where the construction leaves several open (on m009_sbm 35,
    NetworkX's among them). It now takes every arc with d(u) + w = d(v) after the search and
    lists simple paths only."""

    def test_two_zero_length_routes(self):
        import steiner_definition_oracle as sd
        # terminals 0, 3, 6; 3 reaches 4 at length 0 by 3-4 and by 3-5-4
        edges = [(0, 1), (1, 2), (1, 6), (2, 4), (3, 4), (3, 5), (4, 5)]
        g = graph(7, edges, False)
        g.weighted, g.weights = True, [2, 0, 1, 2, 0, 0, 0]
        self.assertEqual(sd.kou_trees(g, [0, 3, 6], True), {(0, 1, 2, 3, 4), (0, 1, 2, 3, 5, 6)})
        with self.assertRaises(Exception):
            sd.compute(g, {"stat": "edges", "weighted": True, "terminals": "three"})

    def test_positive_weights_unchanged(self):
        import steiner_definition_oracle as sd
        edges = [(0, 1), (1, 2), (1, 6), (2, 4), (3, 4), (3, 5), (4, 5)]
        g = graph(7, edges, False)
        g.weighted, g.weights = True, [2, 1, 1, 2, 1, 3, 3]
        self.assertEqual(sd.kou_trees(g, [0, 3, 6], True), {(0, 1, 2, 3, 4)})


class HomophilyNodeMixingFold(unittest.TestCase):
    """homophily's node-by-group mixing table where every node is alone in its group (fuzz run
    50300082496, seed 20261218303, s025_gnp_dense; fuzz.md O24). On 3 nodes with edges 0 - 2,
    1 - 2 and a loop at 1 (groups v mod 3: 0, 1, 2) counting each tie at both ends, a loop twice
    at its node, gives rows (0, 0, 1), (0, 2, 1), (1, 1, 0) and node E-I indices 1, -1/3, 1;
    homophily folds the table into its upper triangle there, (0, 0, 2), (0, 2, 2), (0, 0, 0) and
    1, 0, NaN. The manifest declared [two_nodes, isolates, symmetric_nodes] with the cause
    unidentified, which missed this graph and excused every network with isolates or symmetric
    nodes; it now declares the two- and three-node networks only (tag three_nodes)."""

    EDGES, WEIGHTS = [(1, 1), (0, 2), (1, 2)], [1, 1, -2]
    HOMOPHILY = {"mixing_matrix_nodes": [(0.0, 0.0, 2.0), (0.0, 2.0, 2.0), (0.0, 0.0, 0.0)],
                 "ei_index_node_homophily": [1.0, 0.0, math.nan]}

    def spec(self, name):
        if str(ROOT / "fuzz") not in sys.path:
            sys.path.insert(0, str(ROOT / "fuzz"))
        import triage
        return triage, triage.load_manifest(ROOT / "harness" / "manifest")[name]

    def test_definition_by_hand(self):
        import spectral_definition_oracle as sp
        g = weighted(3, self.EDGES, self.WEIGHTS)
        _, spec = self.spec("mixing_matrix_nodes")
        self.assertEqual(sp.compute(g, spec["params"]), [(0.0, 0.0, 1.0), (0.0, 2.0, 1.0), (1.0, 1.0, 0.0)])
        _, spec = self.spec("ei_index_node_homophily")
        got = sp.compute(g, spec["params"])
        self.assertEqual([round(x, 15) for x in got], [1.0, round(-1 / 3, 15), 1.0])

    def test_declared_on_two_and_three_nodes_only(self):
        import common
        import spectral_definition_oracle as sp
        tags = common.structure_tags(3, self.EDGES, False, self.WEIGHTS, None) | {"undirected"}
        self.assertIn("three_nodes", tags)
        self.assertFalse(tags & {"isolates", "symmetric_nodes", "two_nodes"})
        for name, theirs in self.HOMOPHILY.items():
            triage, spec = self.spec(name)
            o = spec["oracles"]
            ours = sp.compute(weighted(3, self.EDGES, self.WEIGHTS), spec["params"])
            self.assertEqual(triage.pair_outcome(spec, o["definition"], o["homophily"], ours, theirs, "g", tags,
                                                 "definition", "homophily")[0], "documented", name)
            # four or more nodes agree, with isolates and symmetric nodes: no longer excused
            for other in ({"isolates", "undirected"}, {"symmetric_nodes", "undirected"}):
                self.assertEqual(triage.pair_outcome(spec, o["definition"], o["homophily"], ours, theirs, "g",
                                                     other, "definition", "homophily")[0], "differs", (name, other))


def time_limits(text: str) -> set[float]:
    """The seconds that an R script's own time limits can be: each number, or name with a number, that setTimeLimit is given."""
    named = dict(re.findall(r'^(\w+) <- (?:as\.numeric\(Sys\.getenv\("\w+", ")?([\d.]+)(?:"\)\))?$', text, re.M))
    given = set(re.findall(r"setTimeLimit\(elapsed = ([\w.]+)", text)) - {"Inf"}
    out = set()
    for x in given:
        if x == "seconds":                  # an argument: its default, and every limit of the script that a call may hand it
            assert "seconds = FIT_LIMIT)" in text, "setTimeLimit is given an argument without a default that this test can read"
            out |= {float(v) for k, v in named.items() if k.endswith("_LIMIT")}
        else:
            assert x in named or re.fullmatch(r"[\d.]+", x), f"a time limit this test cannot read: {x}"
            out.add(float(named.get(x, x)))
    return out


class FitsThatDoNotEnd(unittest.TestCase):
    """One line of stops.tsv excused every fit of r_inference.R that ran into its limit, on any graph: a netlogit
    slower by a hundred times would have passed. The refusal names the function, and the lines the sizes."""

    def test_a_slowdown_on_a_small_graph_is_not_excused(self):
        import triage
        stops, _silent = triage.load_silences(triage.KNOWN)
        refused = "refused: {} reached the limit of 300 s"
        for what, tags, n, want in (("netlogit", set(), 60, False), ("netlogit", set(), 61, True),
                                    ("lnam", set(), 60, False), ("lnam", {"complete"}, 8, True),
                                    ("lnam", set(), 61, True), ("nacf", set(), 500, False),
                                    ("lnam on four nodes or fewer", set(), 4, True)):
            self.assertEqual(triage.listed(stops, "r_inference.R", refused.format(what), tags, n), want, (what, n))

    def test_the_script_names_what_was_stopped(self):
        text = (ROOT / "harness" / "oracles" / "r_inference.R").read_text(encoding="utf-8")
        body = text[text.index("limited <- function"):text.index("# ---- end of shared plumbing")]
        try:
            r = subprocess.run(["Rscript", "-e", "FIT_LIMIT <- 0.2\n" + body + 'cat(tryCatch(limited("netlogit", repeat Sys.sleep(0.01)),'
                                ' error = conditionMessage))'], capture_output=True, text=True, timeout=60)
        except FileNotFoundError:
            self.skipTest("R")
        self.assertEqual(r.stdout, "netlogit reached the limit of 0.2 s", r.stderr)

    def test_no_fit_may_run_to_the_wall_of_its_cell(self):
        """A limit of a script that reaches wall_s never speaks: the runner stops the cell first, and calls a refusal a timeout
        (sna's lnam on the fixture pair, with 900 s)."""
        import tomllib
        wall = tomllib.loads((ROOT / "runner" / "config.toml").read_text(encoding="utf-8"))["limits"]["wall_s"]
        scripts = {p.name: p.read_text(encoding="utf-8") for p in sorted((ROOT / "harness" / "oracles").glob("*.R"))}
        limits = {n: found for n, text in scripts.items() if (found := time_limits(text))}
        self.assertLessEqual({"r_backbone.R", "r_blockmodeling.R", "r_css.R", "r_epidemics.R", "r_ergm.R", "r_inference.R", "r_signed.R"}, set(limits))
        self.assertEqual({n: x for n, x in limits.items() if max(x) >= wall}, {})
        self.assertIn(300, limits["r_inference.R"])
        for name, was in (("r_css.R", '"540"'), ("r_inference.R", '"540"'), ("r_inference.R", "LNAM_LIMIT <- 300"), ("r_ergm.R", '"540"'),
                          ("r_signed.R", "FIT_LIMIT <- 300"), ("r_blockmodeling.R", "elapsed = 300")):
            for much in ("600", "900"):
                self.assertIn(was, scripts[name])
                planted = scripts[name].replace(was, was.replace("540", much).replace("300", much))
                self.assertGreaterEqual(max(time_limits(planted)), wall, (name, was, much))
        with self.assertRaises(AssertionError):
            time_limits("setTimeLimit(elapsed = by_the_moon, transient = TRUE)")

    def test_the_fuzz_keeps_its_own_limit(self):
        """540 s for a fit on the fixtures, 300 s in the fuzz: every script that runs gets the variable the two scripts read."""
        import run
        seen = []

        def parts(_cmd, env, *_rest):
            seen.append(env.get("NETORACLES_FIT_LIMIT"))
            return 0, "", []
        for name in ("r_css.R", "r_inference.R"):
            script = ROOT / "harness" / "oracles" / name
            self.assertIn('FIT_LIMIT <- as.numeric(Sys.getenv("NETORACLES_FIT_LIMIT", "540"))\n', script.read_text(encoding="utf-8"))
            with tempfile.TemporaryDirectory() as d, unittest.mock.patch.object(run, "run_parts", parts), \
                    unittest.mock.patch("run_oracles.interpreter", lambda _s: (["Rscript"], "")):
                run.run_script(script, Path(d), Path(d), 1)
        self.assertEqual(seen, ["300", "300"])


class LoopsOfATwoColouring(unittest.TestCase):
    """bipartite_nx_networkx_oracle.py left the loops out before it asked NetworkX for two colours, and got a
    colouring of a graph that has none (its own check then gave 0 for it)."""

    def test_networkx_gets_the_loop(self):
        import bipartite_nx_networkx_oracle as bn
        import unit
        with self.assertRaisesRegex(unit.Refused, "Graph is not bipartite"):
            bn._bc(graph(3, [(0, 1), (1, 1), (1, 2)], False), {})
        self.assertEqual(sorted(bn._bc(graph(2, [(0, 1)], False), {})), [0, 1])


class ListsOfTooManyCycles(unittest.TestCase):
    """nxs_recursive_cycles lists every cycle of a digraph of up to twelve nodes: a dense one of twelve has over a
    hundred million, and the script ran out of time or memory with every later answer lost."""

    def test_the_count_before_the_list(self):
        import nx_shims_definition_oracle as sd
        import unit
        full = [[w for w in range(5) if w != v] for v in range(5)]
        self.assertEqual([sd.D.more_cycles(full, k) for k in (83, 84)], [True, False])    # 10 + 20 + 30 + 24
        self.assertFalse(sd.D.more_cycles([], 0))
        dense = graph(12, [(a, b) for a in range(12) for b in range(12) if a != b], True)
        dense.name = "dense"
        with self.assertRaisesRegex(unit.Declined, "more than 100000 cycles"):
            sd.recursive_cycles(dense, False)


class SmallCapacityBesideALargeOne(unittest.TestCase):
    """The minimum cut's sides are read from the residual arcs of python-igraph's flow, and an arc counted as
    full where less than 1e-9 of the largest capacity was left: beside an edge of weight 7e5 an arc of
    capacity 1e-4 that carries nothing was closed, and the smallest side lost what lies behind it."""

    @staticmethod
    def side(largest, side):
        import types
        from unittest import mock

        class Graph:                      # python-igraph's answer: the sink is out of reach, no arc carries a flow
            def __init__(self, n, edges, directed):
                self.m = len(edges)

            def maxflow(self, a, b, capacity):
                return types.SimpleNamespace(flow=[0.0] * self.m)
        with mock.patch.dict(sys.modules, {"igraph": types.SimpleNamespace(Graph=Graph)}):
            sys.modules.pop("flow_pyigraph_oracle", None)
            import flow_pyigraph_oracle as fp
            try:
                return fp.min_cut_side(weighted(4, [(0, 1), (1, 2)], [1e-4, largest], True), False, side)
            finally:
                sys.modules.pop("flow_pyigraph_oracle")

    def test_an_arc_that_carries_nothing_stays_open(self):
        for largest in (1.0, 7e5, 1e12):
            self.assertEqual(self.side(largest, "smallest"), [1.0, 1.0, 1.0, 0.0], largest)


class WeightedWithoutEdges(unittest.TestCase):
    """r_descriptive.R and r_descriptive_more.R deleted the weights of every weighted network, which igraph
    refuses where no edge has one: both scripts stopped, and every answer on such a graph was lost."""

    def test_the_weights_of_no_edge(self):
        lib = ROOT / "harness" / "oracles" / "r_lib" / "declared.R"
        code = textwrap.dedent(f"""
            if (!requireNamespace("igraph", quietly = TRUE)) quit(status = 9)
            source("{lib}")
            g <- igraph::make_empty_graph(3)
            igraph::E(g)$weight <- numeric(0)
            h <- igraph::make_ring(3)
            igraph::E(h)$weight <- 1:3
            cat(igraph::vcount(without_weight(g)), length(igraph::edge_attr_names(without_weight(h))))
        """)
        try:
            r = subprocess.run(["Rscript", "-e", code], capture_output=True, text=True)
        except FileNotFoundError:
            self.skipTest("R")
        if r.returncode == 9:
            self.skipTest("igraph for R")
        self.assertEqual((r.returncode, r.stdout), (0, "3 0"), r.stderr)
        for s in ("r_descriptive.R", "r_descriptive_more.R"):
            self.assertNotIn("delete_edge_attr(", (ROOT / "harness" / "oracles" / s).read_text(encoding="utf-8"))


class ParallelLengthsInALoad(unittest.TestCase):
    """r_centrality_extra.R gave sna's loadcent a matrix with the last of parallel edges, not the shortest, which alone
    is on a shortest path: the load of another network (mid_messy_dir_int_2000: 1954 of 2000 nodes, and none after)."""

    def loads(self, edges, directed):
        if not shutil.which("Rscript"):
            self.skipTest("R")
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            g = t / "in" / "parallel"
            g.mkdir(parents=True)
            (g / "meta.json").write_text(json.dumps({"n": 4, "directed": directed, "weighted": True,
                                                     "tags": ["multi_edges", "weighted"]}))
            (g / "edges.csv").write_text("from,to,weight\n" + "".join(f"{a},{b},{w}\n" for a, b, w in edges))
            env = dict(os.environ, NETORACLES_FIXTURES_DIR=str(t / "in"), NETORACLES_GOLDEN_DIR=str(t / "out"))
            r = subprocess.run(["Rscript", "oracles/r_centrality_extra.R"], cwd=ROOT / "harness", env=env,
                               capture_output=True, text=True)
            if r.returncode == 3 or re.search("no package called .sna.", r.stderr):
                self.skipTest("sna for R")
            self.assertEqual(r.returncode, 0, r.stderr[-500:])
            out = t / "out" / "sna" / "parallel" / "cx_load_weighted_definition.csv"
            return [float(x) for x in out.read_text().split()[1:]]

    def test_the_shortest_of_parallel_edges_counts_wherever_it_stands(self):
        """0 -> 1 -> 2 -> 3 of lengths 1 and an arc 0 -> 3 of length 3.5: the way over 1 and 2 is the shorter one, and
        would not be if 1 -> 2 had the length 9 of its parallel arc. An undirected edge may be written either way round."""
        if str(ROOT / "fuzz") not in sys.path:
            sys.path.insert(0, str(ROOT / "fuzz"))
        import causes
        for directed, long in ((True, (1, 2, 9.0)), (False, (2, 1, 9.0))):
            edges = [(0, 1, 1.0), (1, 2, 1.0), (2, 3, 1.0), (0, 3, 3.5)]
            want = causes._load(4, directed, edges)
            self.assertEqual(want, [0.0, 2.0, 2.0, 0.0] if directed else [0.0, 4.0, 4.0, 0.0])
            self.assertNotEqual(causes._load(4, directed, [x for x in edges if x[:2] != (1, 2)] + [long]), want)
            for order in (edges + [long], [long] + edges):
                self.assertEqual(causes._load(4, directed, order), want)
                self.assertEqual(causes._sna_load(4, directed, order), want)
                self.assertEqual(self.loads(order, directed), want, (directed, order))


class ReasonsOfOtherScripts(unittest.TestCase):
    """r_inference.R reads the whole manifest and declined every entry of sna on fewer than two nodes, those of
    other scripts too, so that their silence would have counted as explained; and it and r_css.R had a loop of
    their own that printed no reason at all."""

    def lines(self, script: str, entries: tuple[str, ...]) -> list[str]:
        import unit
        if not shutil.which("Rscript"):
            self.skipTest("R")
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            g = t / "in" / "nobody"
            g.mkdir(parents=True)
            (g / "meta.json").write_text('{"n": 0, "directed": false, "weighted": false, "tags": ["null_graph"]}')
            (g / "edges.csv").write_text("from,to\n")
            env = dict(os.environ, NETORACLES_FIXTURES_DIR=str(t / "in"), NETORACLES_GOLDEN_DIR=str(t / "out"))
            r = subprocess.run(["Rscript", f"oracles/{script}"], cwd=ROOT / "harness", env=env, capture_output=True,
                               text=True)
        if r.returncode == 3 or re.search("no package called .sna.", r.stderr):
            self.skipTest("sna for R")
        self.assertEqual(r.returncode, 0, r.stderr[-500:])
        found = [m for m in map(unit.CELL_DECLINED.match, (r.stdout + r.stderr).splitlines()) if m]
        names = {m[3] for m in found}
        for e in entries:
            self.assertIn(e, names)
        return sorted(names)

    def test_inference_speaks_for_its_own_entries(self):
        names = self.lines("r_inference.R", ("lr_qap", "network_lag_model"))
        self.assertEqual([e for e in names if self.area(e) != "inference"], [])

    def test_css_gives_its_reasons(self):
        self.lines("r_css.R", ("css_consensus_central",))

    def area(self, entry: str) -> str:
        import yaml
        if not hasattr(self, "areas"):
            self.areas = {e: p.stem for p in (ROOT / "harness" / "manifest").glob("*.yaml")
                          for e in yaml.safe_load(p.read_text(encoding="utf-8")) or {}}
        return self.areas[entry]


class SearchesWithoutALimit(unittest.TestCase):
    """The exhaustive searches of r_groups.R (every core, every split into factions) and of keyplayer's sets in
    r_resilience.R had no size limit: from 23 nodes on the script never came to the entries after them."""

    def test_each_loop_over_all_subsets_has_a_limit(self):
        text = (ROOT / "harness" / "oracles" / "r_groups.R").read_text(encoding="utf-8")
        for name in ("stats_core_periphery", "stats_factions"):
            body = text.split(f"\n{name} <- function", 1)[1].split("\n}\n", 1)[0]
            head = body.split("for (", 1)[0] if name == "stats_factions" else body.split("for (k in 0:(2^n", 1)[0]
            self.assertRegex(head, r"if \(n > \d+\) return\(decline\(")
        sets = (ROOT / "harness" / "oracles" / "r_resilience.R").read_text(encoding="utf-8")
        self.assertRegex(sets.split("best_set <- function", 1)[1].split("utils::combn", 1)[0], r"choose\(n, k\) > ")


class FactionsOfTwoNodes(unittest.TestCase):
    """stats_factions of r_groups.R asked the variance of the one tie of two nodes, which is NA, and stopped on
    `if (NA > 0)`; one tie correlates with nothing, so the answer is that there is none."""

    def test_no_answer_and_no_error(self):
        code = textwrap.dedent(f"""
            if (!requireNamespace("igraph", quietly = TRUE)) quit(status = 9)
            for (x in parse("{ROOT}/harness/oracles/r_groups.R"))
              if (length(x) == 3 && identical(x[[2]], as.name("stats_factions"))) eval(x)
            ask <- function(fn, ...) stats_factions(list(params = list(fn = fn, k = 2)),
                                                    igraph::make_graph(c(...), n = 2, directed = FALSE),
                                                    list(n = 2, directed = FALSE))
            cat(ask("factions_correlation", 1, 2), ask("factions_correlation"),
                ask("factions_errors", 1, 2), ask("factions_errors"))
        """)
        try:
            r = subprocess.run(["Rscript", "-e", code], capture_output=True, text=True)
        except FileNotFoundError:
            self.skipTest("R")
        if r.returncode == 9:
            self.skipTest("igraph for R")
        self.assertEqual((r.returncode, r.stdout), (0, "NaN NaN 1 0"), r.stderr)


class NetworKitWithoutNodes(unittest.TestCase):
    """On the graph without nodes NetworKit's edge betweenness ends the process, and with it every entry after
    it, and its average clustering and eigenvector scores are an error. The script must say so without a call:
    the NetworKit that stands in here fails the test when it is asked."""

    def test_declined_before_networkit_is_asked(self):
        import importlib.util
        from unittest import mock

        import unit

        class Asked:
            def __getattr__(self, name):
                if name.startswith("__"):
                    raise AttributeError(name)
                return self if name in ("engineering", "setNumberOfThreads") else self.fail(name)

            def __call__(self, *a):
                return self

            @staticmethod
            def fail(name):
                raise AssertionError(f"NetworKit was asked: {name}")
        spec = importlib.util.spec_from_file_location("nk_without_nodes",
                                                      ROOT / "harness" / "oracles" / "networkit_oracle.py")
        nko = importlib.util.module_from_spec(spec)
        with mock.patch.dict(sys.modules, {"networkit": Asked()}):
            spec.loader.exec_module(nko)
        nobody = graph(0, [], False)
        nobody.weights = []
        for params in ({"fn": "betweenness"}, {"fn": "edge_betweenness"}, {"fn": "eigenvector"}, {"fn": "katz"},
                       {"fn": "average_clustering", "weighting": "none", "undefined": "zero"}):
            with self.assertRaisesRegex(unit.Declined, "no nodes", msg=str(params)):
                nko.compute("e", {"params": params}, nobody)
        with self.assertRaises(AssertionError):      # a graph with nodes reaches the tool
            nko.compute("e", {"params": {"fn": "betweenness"}}, graph(2, [(0, 1)], False))


class NetworKitOnANegativeCycle(unittest.TestCase):
    """NetworKit's all-pairs search does not end on a cycle of negative length, and the entries after it had no
    value on any graph with one."""

    def test_which_graphs_have_one(self):
        from tool_common import negative_cycle

        def weighted(n, edges, weights):
            g = graph(n, edges, True)
            g.weighted, g.weights = True, weights
            return g
        g = weighted(3, [(0, 1), (1, 2), (0, 2)], [3.0, -2.0, 2.0])
        self.assertFalse(negative_cycle(g, True))
        self.assertTrue(negative_cycle(g, False))
        g = weighted(2, [(0, 1), (1, 0)], [-1.0, 1.0])    # a cycle of length 0
        self.assertFalse(negative_cycle(g, True))
        g = weighted(2, [(0, 1), (1, 0)], [-1.0, 0.5])
        self.assertTrue(negative_cycle(g, True))


class TiesOfStrengthZero(unittest.TestCase):
    """pyigraph_oracle.py divided by the weight to get a length and so had no value on any graph with a tie of
    weight 0 (79 of the graphs of one night, and state_migration). Such a tie is infinitely long: no shortest
    path takes it, and without it python-igraph gives the definition's values."""

    def test_as_the_definitions(self):
        try:
            import pyigraph_oracle as py
        except ImportError:
            self.skipTest("python-igraph")
        import common
        import core_definition_oracle as core
        import descriptive_definition_oracle as desc
        import topography_definition_oracle as topo
        manifest = common.load_manifest()
        flat = [x for row in ([0, 1], [1, 2], [0, 2], [2, 3]) for x in row]
        g = weighted(4, list(zip(flat[::2], flat[1::2])), [2.0, 4.0, 0.0, 0.0])
        g.tags, g.name = [], "strength 0"
        for e, mod in (("betweenness_weighted_strength", core), ("distances_weighted_strength", desc),
                       ("closeness_weighted_strength", topo)):
            a, b = (m.cell(e, manifest[e], g) for m in (py, mod))
            a, b = ([float(x) for r in v for x in (r if isinstance(r, (list, tuple)) else [r])] for v in (a, b))
            self.assertEqual([round(x, 12) if math.isfinite(x) else repr(x) for x in a],
                             [round(x, 12) if math.isfinite(x) else repr(x) for x in b], e)


class NearlyTheFarthestNode(unittest.TestCase):
    """pyigraph_oracle.py took eccentricities within 1e-12 of each other for one, so that a third node came to the periphery of
    a cycle of 166 nodes (seed 20270112444) whose eccentricity is 3.8e-13 of itself short of the two farthest nodes'."""

    def test_lengths_apart_and_sums_in_another_order(self):
        try:
            import pyigraph_oracle as py
        except ImportError:
            self.skipTest("python-igraph")
        import distance_measures_definition_oracle as dd

        def ends(edges, w, n):
            g = weighted(n, edges, w)
            g.name = repr(w)
            right = dd.compute({"params": {"fn": "dm_periphery", "weighted": True, "reachable": "ignore"}}, g)
            return py.eccentric_nodes_weighted(g, max), [int(v) for v in right]
        self.assertEqual(ends([(0, 1), (1, 2)], [1.0, 3e-13], 3), ([0, 2], [0, 2]))
        self.assertEqual(ends([(0, 1), (1, 2)], [1e-6, 1e-13], 3), ([0, 2], [0, 2]))
        path = [(i, i + 1) for i in range(99)]
        lengths = [0.1] * 50 + [1e3] * 49
        self.assertNotEqual(*(functools.reduce(float.__add__, x) for x in (lengths, lengths[::-1])))     # one route, two sums
        self.assertEqual(ends(path, lengths, 100), ([0, 99], [0, 99]))


class LongestPathByEnd(unittest.TestCase):
    """trees longest_length listed every path and so stopped at 20 nodes; it now extends the longest path that
    ends at each node. The same sums as by listing, bit by bit, negative and equal weights included."""

    def test_as_by_listing_every_path(self):
        import random
        import trees_definition_oracle as td
        rng = random.Random(20261224)
        for k in range(200):
            n = rng.randrange(0, 8)
            edges = [(a, b) for a in range(n) for b in range(n) if a != b and rng.random() < 0.4]
            w = [rng.choice((0.1, 0.7, 1.0, -0.3, 1e-9)) * rng.randrange(1, 4) for _ in edges]
            arcs = {}
            for e, x in zip(edges, w):
                if e[0] < e[1]:
                    arcs[e] = max(arcs.get(e, x), x)

            def walk(v, total):
                return max([total] + [walk(b, total + x) for (a, b), x in arcs.items() if a == v])
            got = td.compute({"params": {"fn": "longest_length", "weighted": True}}, weighted(n, edges, w, True))
            self.assertEqual(got, [max([walk(v, 0.0) for v in range(n)], default=0.0)], k)

    def test_a_long_path_is_answered(self):
        import trees_definition_oracle as td
        g = weighted(300, [(i, i + 1) for i in range(299)], [1] * 299, True)
        self.assertEqual(td.compute({"params": {"fn": "longest_length"}}, g), [299.0])


def saved(name):
    """The graph of a case of fuzz/cases."""
    d = ROOT / "fuzz" / "cases" / name
    meta = json.loads((d / "meta.json").read_text())
    rows = [x.split(",") for x in (d / "edges.csv").read_text().split()[1:]]
    g = graph(meta["n"], [(int(r[0]), int(r[1])) for r in rows], meta["directed"])
    g.weighted, g.weights, g.name, g.tags = True, [float(r[2]) for r in rows], name, meta["tags"]
    return g


class MinimumCutsAreExact(unittest.TestCase):
    """Cuts within 1e-9 of the least capacity were taken for minimum cuts, so a node whose arc adds 0.00016 to a cut
    of a million was put on the source side (seed 20261230727)."""

    def side(self, g, side, multi=False):
        import flow_definition_oracle as fd
        return fd.compute({"params": {"fn": "min_cut", "side": side, "multi": multi}}, g)

    def test_a_small_arc_beside_large_ones(self):
        g = saved("flow_min_cut_largest_multi--networkx--fe579805")
        self.assertEqual(self.side(g, "largest", True), [1.0, 1.0, 0.0, 1.0, 1.0, 0.0, 0.0])

    def test_ties_in_the_decimals_stay_ties(self):
        # 0 -> 1 of 0.3 or the two arcs 1 -> 2 of 0.1 and 0.2: equal as written, 5.6e-17 apart in double precision
        g = graph(3, [(0, 1), (1, 2), (1, 2)], True)
        g.weighted, g.weights = True, [0.3, 0.1, 0.2]
        self.assertEqual(self.side(g, "largest"), [1.0, 1.0, 0.0])
        self.assertEqual(self.side(g, "smallest"), [1.0, 0.0, 0.0])
        g.weights = [0.3, 0.1, 0.2000000000001]
        self.assertEqual(self.side(g, "largest"), [1.0, 0.0, 0.0])

    def test_the_flow_in_whole_numbers_finds_the_cuts_the_subsets_give(self):
        import random
        import flow_definition_oracle as fd
        rng = random.Random(5)
        for i in range(120):
            n = rng.randint(4, 9)
            g = graph(n, [(rng.randrange(n), rng.randrange(n)) for _ in range(rng.randint(3, 3 * n))], i % 2 == 0)
            for multi in (False, True):
                s, t, _cap, _cost = fd.problem(g, multi)
                cap = [rng.randint(0, 12) / rng.choice([1, 10, 1000]) for _ in g.src]
                a, b = fd.min_cuts(g, s, t, cap), fd.whole_flow(g, s, t, cap)
                self.assertEqual(a[1:], b[1:])
                self.assertAlmostEqual(a[0], b[0], places=9)

    def test_capacities_as_whole_numbers(self):
        from derived.flow_check import is_exact_flow, whole_capacities
        # the arc of 1e16 lies in no minimum cut: the arcs out of node 0 carry 9 at most; it counts as 10
        arcs = [(0, 1, 3.0), (0, 2, 6.0), (2, 1, 1e16)]
        self.assertEqual(whole_capacities(arcs, [0], [1]), ([3, 6, 10], 10))
        self.assertEqual(whole_capacities([(0, 1, 0.1), (0, 1, 0.2), (1, 2, 0.3)], [0], [2]), ([1, 2, 3], 4))
        self.assertIsNone(whole_capacities([(0, 1, 1e9), (1, 2, 1e9 + 1e-7)], [0], [2]))
        whole = [(0, 1, 3), (0, 2, 6), (2, 1, 10)]
        self.assertTrue(is_exact_flow(whole, [3, 6, 6], {0}, 0, 1))
        for flow, cut in (([3, 5, 5], {0}), ([3, 6, 5], {0}), ([3, 6, 6], {0, 2}), ([3, 6, 6], {0, 1})):
            self.assertFalse(is_exact_flow(whole, flow, cut, 0, 1), (flow, cut))


class SampledPairsOnLoops(unittest.TestCase):
    """The pairs of cx_cfb_approx were drawn from an ordering of the graph without its loops, NetworkX's from one with
    them, and a known key excused the difference (seed 20261230727)."""

    def test_the_two_sides_agree_with_a_loop(self):
        import centrality_extra_definition_oracle as cd
        import centrality_extra_networkx_oracle as cn
        e = {"fn": "cx_current_flow_approx", "seed": 1, "epsilon": 0.5}
        for name in ("cx_cfb_approx--networkx--7b6ee4fc", "cx_cfb_approx--networkx--079b68b6"):
            g = saved(name)
            self.assertIn("loops", g.tags)
            for x, y in zip(cd.current_flow(g, e), cn.compute({"params": e}, g), strict=True):
                self.assertAlmostEqual(x, y, delta=1e-12)



class TheWindowOfAContactSequence(unittest.TestCase):
    """A loop is a contact of the sequence, though no walk takes it: reticula's side of the temporal entries took
    the window from the contacts between two nodes, so its latest departures and closenesses differed from the
    definition's and tsna's where the first or the last contact is a loop (seed 20261230000, s015_messy)."""

    def test_both_sides_take_the_same_window(self):
        import common
        import temporal_definition_oracle as definition
        with unittest.mock.patch.dict(sys.modules, {"reticula": unittest.mock.MagicMock()}):
            sys.modules.pop("temporal_reticula_oracle", None)
            import temporal_reticula_oracle as ret
        try:
            loops = 0
            for m in range(1, 9):
                for at in range(m):
                    src = [0] * m
                    tgt = [0 if c == at else 1 for c in range(m)]
                    fx = common.Fixture("t", 2, True, False, [], src, tgt, None)
                    for e in ({}, {"traversal": "duration"}, {"traversal": 1}, {"instantaneous": True}, {"end": 2}):
                        model = definition.Model(fx, e)
                        _net, _adjacency, lo, hi = ret.build(fx, dict(e, strict=True))
                        self.assertEqual((lo, hi), (model.lo, model.hi), (m, at, e))
                        kept = [(s, a) for _u, _v, s, a in ret.arcs_of(fx, e)]
                        loops += bool(kept) and (min(s for s, _ in kept), max(a for _, a in kept)) != (lo, hi)
            self.assertGreater(loops, 0)        # the window of the contacts between two nodes is another one
        finally:
            sys.modules.pop("temporal_reticula_oracle", None)


class WeakSymmetrizationInErgm(unittest.TestCase):
    """ergm 4.12.0 (F420): the change statistics of Symmetrize(~triangle, rule = "weak") read a network without the
    pairs tied both ways. By hand: 1 <-> 2 -> 3, where the tie 1 -> 3 closes a triangle and ergm's change is 0."""

    def test_the_reading_and_the_definition(self):
        import common
        import numpy as np
        import ergm_definition_oracle as ergm
        term = 'Symmetrize(~triangle, rule = "weak")'
        fx = lambda edges: common.Fixture("t", 3, True, False, [], *map(list, zip(*edges)), None)  # noqa: E731
        params = {"fn": "oracle_only", "kind": "change_sums", "terms": [term, "cycle(3:4)"]}
        mutual, single = [(0, 1), (1, 0), (1, 2)], [(0, 1), (1, 2)]
        # 1 -> 3 and 3 -> 1, neither tied: one triangle each; the tie 2 -> 3 and the pair 1, 2 close none
        self.assertEqual(ergm.catalog_value(params, fx(mutual))[0], [2.0])
        self.assertEqual(ergm.catalog_value(dict(params, written="ergm"), fx(mutual))[0], [0.0])
        self.assertEqual(ergm.catalog_value(dict(params, written="ergm"), fx(single))[0], [2.0])
        self.assertEqual([len(ergm.catalog_value(dict(params, **w), fx(single))[1]) for w in ({}, {"written": "ergm"})], [2, 1])
        g = common.load_fixture("multi_loops_dir")
        a = np.array(ergm.adjacency_of(g.n, True, ergm.simple_pairs(g)), dtype=int)
        entry = common.load_manifest()["ergm_terms_change_sums_directed"]["params"]["terms"]
        want = common.read_values("ergm", "multi_loops_dir", "ergm_terms_change_sums_directed")[entry.index(term)]
        self.assertEqual([ergm.weak_triangle_changes_without_mutual(a)], [float(x) for x in (want if isinstance(want, (list, tuple)) else [want])])


class WhatErgmWritesWhereATermHasNothingToCount(unittest.TestCase):
    """ergm 4.12.0 on small networks (seed 20261231777): coincidence with a second mode of one node, and the number
    of cycles of a network with a loop and a doubled edge."""

    def test_coincidence_without_a_pair(self):
        import ergm_definition_oracle as ergm
        import numpy as np
        one, two = np.array([[1], [1]]), np.array([[1, 1], [1, 0]])
        self.assertEqual(ergm.bipartite_term("coincidence", one, [0, 1], [2]), [])
        self.assertEqual(ergm.bipartite_term("coincidence", one, [0, 1], [2], "ergm"), [0])
        for written in (None, "ergm"):          # one shared partner of the only pair
            self.assertEqual(ergm.bipartite_term("coincidence", two, [0, 1], [2, 3], written), [1])

    def test_cycles_of_a_network_object(self):
        import common
        import readings_definition_oracle as readings
        import traversal_b_definition_oracle as definition
        man = common.load_manifest()
        # a triangle with one edge doubled and a loop: the loop, the doubled edge and the triangle are 3 cycles
        fx = common.Fixture("t", 3, False, False, ["loops", "multi_edges"], [0, 0, 1, 2, 2], [1, 1, 2, 0, 2], None)
        self.assertEqual(list(definition.cell("gb_cycle_count", man["gb_cycle_count"], fx)), [3])
        self.assertEqual(list(readings.cell("gb_cycle_count_as_ergm", man["gb_cycle_count_as_ergm"], fx)), [1])


@unittest.skipUnless(shutil.which("Rscript"), "Rscript not installed")
class ATermThatFailsIsNoValue(unittest.TestCase):
    """r_ergm.R wrote NaN for a term that failed or ran into its limit of 20 seconds, and the manifest took the NaN of
    hamming() for ergm's own answer, one that changes from run to run (real_small_activsg200, real_small_go_slim).
    The entry now has no value there, and the reason names the term. The function is run as it stands in the script,
    with a summary() in ergm's place that answers one term and stops at the other."""

    def test_the_entry_names_the_term_and_writes_nothing(self):
        code = """
        for (e in parse("harness/oracles/r_ergm.R"))
          if (is.call(e) && identical(e[[1]], as.name("<-")) && identical(e[[2]], as.name("catalog_value"))) eval(e)
        fixtures_dir <- ""; catalog_errors <- new.env()
        elsewhere <- function(...) FALSE
        catalog_network <- function(...) globalenv()
        summary <- function(f) if (grepl("slow", deparse(f))) stop("reached elapsed time limit") else 7
        try_terms <- function(...) tryCatch(unlist(catalog_value("e", list(params = list(kind = "stats", terms = list(...)),
          oracles = list(ergm = list())), list(name = "g", n = 5))), error = conditionMessage)
        cat(try_terms("quick"), "\n", try_terms("quick", "slow"), "\n", sep = "")
        """
        out = subprocess.run(["Rscript", "--vanilla", "-e", code], cwd=ROOT, capture_output=True, text=True, check=True)
        self.assertEqual(out.stdout.splitlines(), ["7", "the term slow: reached elapsed time limit"])


def network(n, edges, directed=False, weights=None):
    return SimpleNamespace(n=n, src=[a for a, _ in edges], tgt=[b for _, b in edges], directed=directed, weighted=weights is not None,
                           weights=weights or [1.0] * len(edges), name="g", m=len(edges), meta={})


class AFailureIsNoValue(unittest.TestCase):
    """What a script could not compute (a failure of the tool, a limit of time or size) is a refusal with a reason. Written
    as NA or NaN it reads as the tool's answer, and two sides that both gave up agree. A failure is planted in each script
    that had such a place."""

    def test_the_cycles_of_a_large_network_are_not_counted(self):
        import traversal_b_definition_oracle as definition
        import traversal_b_networkx_oracle as nx_side
        import unit
        for n in (12, 13):
            g, spec = network(n, [(i, (i + 1) % n) for i in range(n)]), {"params": {"fn": "gb_cycle_count", "max_nodes": 12}}
            for side in (definition, nx_side):
                if n == 12:
                    self.assertEqual(side.compute(spec, g), [1.0])
                else:
                    with self.assertRaisesRegex(unit.Declined, "more than 12 nodes"):
                        side.compute(spec, g)
        code = """
        find <- function(e) {
          if (!is.recursive(e) || is.function(e)) return(NULL)
          if (is.call(e) && identical(e[[1]], as.name("switch")) && "gb_cycle_count" %in% names(e)) return(e[["gb_cycle_count"]])
          for (x in as.list(e)) if (!missing(x)) { r <- find(x); if (!is.null(r)) return(r) }
        }
        count <- NULL
        for (x in parse("harness/oracles/r_ergm.R")) if (is.null(count)) count <- find(x)
        n <- 13; e <- list(max_nodes = 12); decline <- function(why) paste("declined:", why)
        cat(eval(count))
        """
        out = subprocess.run(["Rscript", "--vanilla", "-e", code], cwd=ROOT, capture_output=True, text=True, check=True)
        self.assertEqual(out.stdout, "declined: more than 12 nodes")

    def test_walks_are_counted_on_any_size(self):
        import traversal_b_definition_oracle as definition
        import traversal_b_networkx_oracle as nx_side
        spec = {"params": {"fn": "gb_walks", "k": 2}}
        for directed in (True, False):
            g = network(45, [(i, i + 1) for i in range(44)] + [(3, 3), (5, 6), (5, 6)], directed)
            self.assertEqual(definition.compute(spec, g), nx_side.compute(spec, g))
            self.assertEqual(len(definition.compute(spec, g)), 45 * 45)

    def test_networkx_answers_or_fails(self):
        """NetworkX's "graph contains a cycle" is an answer; any other exception of its is none."""
        import networkx as nx
        import traversal_b_networkx_oracle as nx_side
        import unit
        from common import NA
        spec = {"params": {"fn": "gb_topo_levels"}}
        self.assertEqual(nx_side.compute(spec, network(3, [(0, 1), (1, 2), (2, 0)], True)), [NA])
        for planted in (nx.NetworkXError("planted"), ValueError("planted")):
            with unittest.mock.patch.object(nx, "topological_generations", side_effect=planted), \
                    self.assertRaisesRegex(unit.Refused, "planted"):
                nx_side.compute(spec, network(3, [(0, 1)], True))
        with self.assertRaisesRegex(unit.Declined, "fractional"):
            nx_side.compute({"params": {"fn": "gb_mincost"}}, network(3, [(0, 1), (1, 2)], True, [0.5, 2.0]))
        for fn in ("gb_mcb_weight", "gb_spanner_ok", "gb_k_edge_subgraphs"):
            with self.assertRaisesRegex(unit.Declined, "parallel edges"):
                nx_side.compute({"params": {"fn": fn}}, network(3, [(0, 1), (0, 1), (1, 2)]))

    def test_a_node_without_a_cd_index_is_told_from_a_failure(self):
        import networkx as nx
        import nx_shims_networkx_oracle as shims
        g = network(3, [(0, 1), (1, 2)], True)
        self.assertTrue(any(math.isnan(x) for x in shims.cd_index(g, 1, False)))
        with unittest.mock.patch.object(nx, "cd_index", side_effect=nx.NetworkXError("planted")), \
                self.assertRaisesRegex(nx.NetworkXError, "planted"):
            shims.cd_index(g, 1, False)

    def test_a_division_by_zero_in_a_power_iteration(self):
        import networkx as nx
        import nx_power_networkx_oracle as power
        import unit
        from common import NA
        e = {"fn": "nxp_pagerank", "personalization": "mod3"}
        self.assertEqual(power.compute(network(1, [], True), e), [NA])      # the one node has a share of 0
        with unittest.mock.patch.object(nx, "pagerank", side_effect=ZeroDivisionError("planted")), \
                self.assertRaisesRegex(unit.Refused, "planted"):
            power.compute(network(3, [(0, 1)], True), e)

    def test_a_power_iteration_that_runs_out_of_steps_is_a_refusal(self):
        """Not a silence: NetworkX says so, and the sized run would ask a silent call a second time for its reason."""
        import nx_power_networkx_oracle as power
        import unit
        path = network(9, [(i, i + 1) for i in range(8)], False)
        with self.assertRaisesRegex(unit.Refused, "^PowerIterationFailedConvergence: .* within 2 iterations$"):
            power.compute(path, {"fn": "nxp_eigenvector", "max_iter": 2})
        with self.assertRaisesRegex(unit.Refused, "within 30 iterations$"):       # alpha rho = 19: it diverges
            power.compute(path, {"fn": "nxp_katz", "alpha": 10, "max_iter": 30})

    def test_the_draws_of_a_script_loaded_by_the_adapter_reach_its_processes(self):
        """The adapter loads a script under a name that no process started afresh can import; the pool then starts
        one process after the other without an end, so this runs in a process of its own, with a limit."""
        import signal
        code = """if True:
            import pathlib, sys
            sys.path.insert(0, sys.argv[1])
            import networkx as nx, unit
            script = unit.load_unit(pathlib.Path(sys.argv[1]) / "oracles" / "rewiring_networkx_oracle.py")
            g = nx.watts_strogatz_graph(12, 4, 0.2, seed=1)
            got = []
            for cpus in (1, 2):
                script.portable.usable_cpus = lambda: cpus
                got.append(script.draws(nx.sigma, g, 1, 1, 50))
            assert len(got[0]) == 50 and len(set(got[0])) > 1 and got[0] == got[1], got
            print("the same")"""
        p = subprocess.Popen([sys.executable, "-c", code, str(ROOT / "harness")], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             text=True, start_new_session=True)
        try:
            out, err = p.communicate(timeout=120)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL) if hasattr(os, "killpg") else p.kill()
            self.fail("no end: " + p.communicate()[1][-300:])
        self.assertEqual((p.returncode, out.strip()), (0, "the same"), err[-600:])

    def test_out_of_tries_is_no_value_of_a_swap(self):
        """NetworkX's random search that gives up does not say whether a swap exists. "Too small for a swap" does."""
        import networkx as nx
        import readings_definition_oracle as readings
        import rewiring_definition_oracle as definition
        import rewiring_networkx_oracle as nx_side
        import unit
        from common import NA
        complete = [(a, b) for a in range(5) for b in range(5) if a != b]
        for procedure, tool, directed, edges in (
                ("double", "double_edge_swap", False, [(a, b) for a, b in complete if a < b]),
                ("directed", "directed_edge_swap", True, complete)):
            e = {"fn": "swap_contract", "procedure": procedure}
            path = [(0, 1), (1, 2), (2, 3), (3, 4), (4, 5)]
            self.assertEqual(nx_side.compute(network(5, edges[:1], directed), e), [NA])         # too few edges
            self.assertEqual(nx_side.compute(network(3, path[:2], directed), e), [NA])          # too few nodes
            self.assertEqual(definition.compute(network(5, edges, directed), e), [NA])          # no swap exists
            with self.assertRaisesRegex(unit.Refused, "Maximum number of swap attempts"):
                nx_side.compute(network(5, edges, directed), e)
            self.assertNotEqual(nx_side.compute(network(6, path, directed), e), [NA])
            for planted in (nx.NetworkXAlgorithmError("Maximum number of swap attempts (7) exceeded"),
                            nx.NetworkXError("planted"), ValueError("Graph has fewer than four nodes.")):
                with unittest.mock.patch.object(nx, tool, side_effect=planted), \
                        self.assertRaisesRegex(unit.Refused, type(planted).__name__):
                    nx_side.compute(network(6, path, directed), e)
        with self.assertRaisesRegex(unit.Declined, "out of tries"):
            readings.networkx_double_swap(network(5, [(a, b) for a, b in complete if a < b]), {})
        for g in (network(3, [(0, 1), (1, 2)]), network(5, [(0, 1)])):
            self.assertEqual(readings.networkx_double_swap(g, {}), [NA])

    def test_a_core_that_fails_is_not_an_empty_core(self):
        import networkx as nx
        import cores_networkx_oracle as cores
        for which, tool in (("core", "k_core"), ("shell", "k_shell"), ("crust", "k_crust"), ("corona", "k_corona")):
            e = {"fn": "core_subset", "which": which, "k": 1}
            with unittest.mock.patch.object(nx, tool, side_effect=ValueError("planted")):
                self.assertEqual(cores.compute(network(0, []), e), [])
                with self.assertRaisesRegex(ValueError, "planted"):
                    cores.compute(network(3, [(0, 1), (1, 2)]), e)

    def test_only_a_network_without_a_cycle_has_no_cycle_ratio(self):
        """Boost gives an infinity where there is no cycle. The function of the driver that writes the ratios is compiled
        with a stand-in for Boost that gives a planted number: a NaN of the tool is written as nan, not as NA."""
        source = (ROOT / "harness/oracles/system/boost/oracle.cpp").read_text()

        def cut(start, end):
            return source[source.index(start):source.index(end, source.index(start)) + len(end)]
        code = """
        #include <cmath>
        #include <cstdint>
        #include <cstdlib>
        #include <cstring>
        #include <iomanip>
        #include <iostream>
        #include <limits>
        #include <sstream>
        #include <string>
        #include <vector>
        struct Fx { bool weighted; int n; std::vector<int> s, t; std::vector<double> w; };
        struct CRG {
          struct edge_property_type { struct next_type { next_type(double, int) {} }; edge_property_type(double, next_type) {} };
          CRG(int) {}
        };
        static double planted;
        enum { vertex_index, edge_weight, edge_weight2, edge_index };
        static int get(int, CRG&) { return 0; }
        static void add_edge(int, int, CRG::edge_property_type, CRG&) {}
        static double maximum_cycle_ratio(CRG&, int, int, int) { return planted; }
        static double minimum_cycle_ratio(CRG&, int, int, int) { return planted; }
        static double maximum_cycle_mean(CRG&, int, int, int) { return planted; }
        static double minimum_cycle_mean(CRG&, int, int, int) { return planted; }
        template <class G, class F> static void attempt(const Fx&, const std::string&, F f) { f(); }
        """ + cut("static const std::uint64_t NA_BITS", "static const double NAV = na_value();") + "\n" \
            + cut("static std::string fmt(double x)", "\n}\n") + """
        static void put1(const Fx&, const std::string&, const std::vector<double>& xs) { std::cout << fmt(xs.at(0)) << " "; }
        """ + cut("static void cycle_ratios(const Fx& f)", "\n}\n") + """
        int main(int, char** argv) {
          planted = std::strtod(argv[1], nullptr);
          cycle_ratios(Fx{true, 2, {0, 1}, {1, 0}, {1.0, 2.0}});
        }
        """
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "ratios.cpp").write_text(textwrap.dedent(code))
            subprocess.run(["g++", "-std=c++17", "-o", f"{tmp}/ratios", f"{tmp}/ratios.cpp"], check=True)
            for planted, written in (("nan", "nan"), ("inf", "NA"), ("-inf", "NA"), ("1.5", "1.5")):
                out = subprocess.run([f"{tmp}/ratios", planted], capture_output=True, text=True, check=True).stdout
                self.assertEqual(out.split(), [written] * 6)

    def test_every_algorithm_of_cpnet_counts(self):
        """The bound is the best of three coreness vectors. The tool is a stand-in here, for it has an environment of its own."""
        import importlib
        import unit

        class Fine:
            def detect(self, g):
                self.g = g

            def get_coreness(self):
                return {v: 0.5 for v in self.g}

        class Fails(Fine):
            def detect(self, g):
                raise AttributeError("planted")
        cpnet = SimpleNamespace(MINRES=Fine, Rombach=Fine, Rossa=Fine)
        spec = {"params": {"fn": "core_periphery_continuous"}}
        with unittest.mock.patch.dict(sys.modules, {"cpnet": cpnet, "numba": SimpleNamespace(njit=lambda f: f)}):
            sys.modules.pop("cpnet_oracle", None)
            script = importlib.import_module("cpnet_oracle")
            try:
                self.assertEqual(len(script.compute("e", spec, network(3, [(0, 1)]))), 1)
                cpnet.Rossa = Fails
                with self.assertRaisesRegex(unit.Refused, "cpnet.Rossa: AttributeError: planted"):
                    script.compute("e", spec, network(3, [(0, 1)]))
            finally:
                sys.modules.pop("cpnet_oracle", None)

    def test_a_gradient_that_latentnet_does_not_give(self):
        code = """
        for (e in parse("harness/oracles/r_latentnet.R"))
          if (is.call(e) && identical(e[[1]], as.name("<-")) && identical(e[[2]], as.name("evaluate"))) eval(e)
        theta <- list(Z = matrix(0, 3, 2)); ns <- new.env(); ns$ergmm.lpY <- function(...) 1
        for (grad in list(function(...) list(beta = 2, Z = matrix(3, 3, 2)), function(...) stop("planted"), function(...) list(beta = 2))) {
          ns$ergmm.lpY.grad <- grad
          cat(tryCatch(unlist(evaluate(NULL, theta)), error = conditionMessage), "\n")
        }
        """
        out = subprocess.run(["Rscript", "--vanilla", "-e", code], cwd=ROOT, capture_output=True, text=True, check=True)
        self.assertEqual([x.strip() for x in out.stdout.splitlines()],
                         ["1 2 3 3 3 3 3 3", "planted", "latentnet's gradient lacks the intercept or the positions"])

    def test_every_scaling_of_psych_counts(self):
        code = """
        for (e in parse("harness/oracles/r_groups.R"))
          if (is.call(e) && identical(e[[1]], as.name("<-")) && identical(e[[2]], as.name("psych_minres"))) eval(e)
        calls <- 0
        stand_ins <- list(simplify = identity, as_adjacency_matrix = function(g, ...) g,
                          fa = function(...) { calls <<- calls + 1; planted(calls) })
        `::` <- function(package, name) stand_ins[[as.character(substitute(name))]]
        ask <- function(f) { planted <<- f; calls <<- 0
          tryCatch(psych_minres(list(params = list(fit = "minres", output = "residual")), matrix(c(0, 1, 1, 0), 2), list(n = 2, directed = FALSE)),
                   error = conditionMessage) }
        fine <- list(loadings = c(1, 1))
        cat(is.numeric(ask(function(k) fine)), ask(function(k) if (k == 3) stop("planted") else fine),
            ask(function(k) if (k == 3) list(loadings = c(1, NaN)) else fine), sep = "\n")
        """
        out = subprocess.run(["Rscript", "--vanilla", "-e", code], cwd=ROOT, capture_output=True, text=True, check=True)
        self.assertEqual(out.stdout.splitlines(),
                         ["TRUE", "psych::fa on the ties over 4: planted", "psych::fa on the ties over 4 gave no loadings"])

    def test_a_strength_of_0_beside_a_parallel_tie(self):
        """Two parallel ties of strengths 0 and 2, in either order: the length is 1/2. Taken away without its key, the tie
        added last went, and 1 was divided by the 0 that stayed."""
        import importlib

        import common
        spec = common.load_manifest()["dm_wiener_strength"]
        script, definition = (importlib.import_module(f"distance_measures_{x}_oracle") for x in ("networkx", "definition"))
        for directed, back, due in ((True, [(1, 0)], 0.75), (False, [], 0.5)):
            for two in ([0, 2], [2, 0], [0, 2, 0], [0, 0, 2]):
                g = weighted(2, [(0, 1)] * len(two) + back, two + [4] * len(back), directed)
                g.name = repr((directed, two))
                for mod in (script, definition):
                    self.assertEqual([float(x) for x in mod.compute(spec, g)], [due], (directed, two, mod.__name__))

    def test_the_mean_of_gephis_runs_is_of_all_of_them(self):
        """louvainRuns as it stands in Oracle.java, with a Louvain20 that hangs or ends at its third run."""
        source = (ROOT / "harness" / "oracles" / "system" / "gephi" / "Oracle.java").read_text()
        body = source[source.index("    static double[] louvainRuns("):source.index("    static void process(Fx f)")]
        planted = """
            import java.io.*; import java.nio.file.*; import java.util.*;
            public class Planted {
                static class Fx { Path dir; }
            %s
                public static void main(String[] a) {
                    for (String way : new String[] {"well", "hangs", "ends"}) {
                        Fx f = new Fx(); f.dir = Paths.get(way);
                        try { System.out.println(louvainRuns(f, false, 4, 5).length); }
                        catch (Exception e) { System.out.println(e.getMessage()); }
                    }
                }
            }
            class Louvain20 {
                public static void main(String[] a) throws Exception {
                    for (int i = 0; i < 4; i++) {
                        if (i == 2 && a[0].equals("hangs")) Thread.sleep(60000);
                        if (i == 2 && a[0].equals("ends")) System.exit(1);
                        System.out.println("R " + i + " 0.5");
                    }
                }
            }""" % body
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "Planted.java").write_text(planted)
            subprocess.run(["javac", "-d", d, str(Path(d) / "Planted.java")], capture_output=True, text=True, check=True)
            out = subprocess.run(["java", "-cp", d, "Planted"], capture_output=True, text=True, check=True)
        self.assertEqual(out.stdout.splitlines(), ["4", "run 2 of 4 did not finish in 5 s", "Louvain20 ended at run 2 of 4"])


if __name__ == "__main__":
    unittest.main()
