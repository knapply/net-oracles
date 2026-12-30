"""harness/oracles/readings_definition_oracle.py: each reading is one a declaration uses, computed on
the network as the tool reads it, and the steps do what their names say."""
import math
import sys
import unittest
import unittest.mock
from fractions import Fraction
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent.parent
for p in (ROOT / "harness" / "oracles", ROOT / "harness"):
    sys.path.insert(0, str(p))
import common  # noqa: E402
import readings_definition_oracle as r  # noqa: E402


def net(edges, n=4, directed=False):
    src, tgt, w = zip(*edges)
    return common.Fixture(name="t", n=n, directed=directed, weighted=True, src=list(src), tgt=list(tgt),
                          weights=[float(x) for x in w], tags=[])


def ties(fx):
    return list(zip(fx.src, fx.tgt, fx.weights))


class Readings(unittest.TestCase):
    def test_every_reading_is_used_by_the_tool_it_names(self):
        """No reading without a declaration of its own tool for the entry it reads."""
        man = common.load_manifest()
        for k, v in man.items():
            p = v["params"]
            if p.get("fn") != "reading":
                continue
            self.assertIn(p["of"], man, k)
            self.assertIn(p["tool"], man[p["of"]]["oracles"], k)
            uses = [o for w in man.values() for o, b in w["oracles"].items()
                    if any(e.get("same_as") == f"definition/{k}" for e in b.get("expect", []))]
            self.assertIn(p["tool"], uses, k)
            self.assertTrue(set(p.get("graph", [])) <= set(r.STEPS), k)
            self.assertTrue(p.get("rule") is None or p["rule"] in r.RULES, k)

    def test_a_lookup_reads_the_manifest_once(self):
        """Every reading looks its entry up; with the files parsed anew for each entry a graph of one node took 21 seconds
        and the script lost its budget on the small graphs of a fuzz (seed 20261231232: 19 pairs without the reading)."""
        import yaml
        r.entries.cache_clear()
        with unittest.mock.patch.object(yaml, "load", wraps=yaml.load) as load:
            self.assertEqual(r.entry_of("betweenness")[0], "core")
            r.entry_of("gt_plfit_xmin")
        self.assertEqual(load.call_count, len(list(common.manifest_files())))
        self.assertRaises(KeyError, r.entry_of, "no_such_entry")

    def test_sums_over_totals(self):
        """Whole numbers give the sums that fractions give, also where the common unit is too long to be carried in full."""
        z = [{1: Fraction("0.1"), 2: Fraction(3)}, {0: Fraction("0.1"), 1: Fraction(2), 2: Fraction(1, 7)}, {0: Fraction(3), 1: Fraction(1, 7)}]
        total = [sum(row.values()) for row in z]
        want = [{j: sum(z[i][q] * z[q].get(j, 0) / total[q] for q in z[i]) for j in z[i]} for i in range(3)]        # the cells of the rows alone
        self.assertEqual(r.over_totals(z, total), want)
        with unittest.mock.patch.object(r.exact_lengths, "MOST_BITS", 0):
            got = r.over_totals(z, total)
        self.assertNotEqual(got, want)
        self.assertEqual([{j: float(x) for j, x in row.items()} for row in got], [{j: float(x) for j, x in row.items()} for row in want])
        self.assertEqual(r.over_totals([{0: Fraction(0)}], [Fraction(0)]), [{0: 0}])

    def test_steps(self):
        fx = net([(0, 1, 2), (1, 0, 3), (1, 1, 5), (2, 3, 0)])
        self.assertEqual([w for _a, _b, w in ties(r.STEPS["one_edge"](fx))][0], 2.0)
        self.assertEqual(ties(r.STEPS["last_edge"](fx))[0][2], 3.0)
        self.assertEqual(ties(r.STEPS["sum_edges"](fx))[0][2], 5.0)
        self.assertNotIn(1, [a for a, b, _w in ties(r.STEPS["no_loops"](fx)) if a == b])
        self.assertEqual(len(r.STEPS["no_zero_weights"](fx).src), 3)
        self.assertEqual(ties(fx), [(0, 1, 2.0), (1, 0, 3.0), (1, 1, 5.0), (2, 3, 0.0)])     # not changed in place
        arcs = net([(0, 1, 2), (1, 0, 3)], directed=True)
        self.assertEqual(len(r.STEPS["one_edge"](arcs).src), 2)       # two arcs are no parallel pair

    def test_two_readings_of_a_network_have_two_names(self):
        fx = net([(0, 1, 2), (1, 0, 3)])
        self.assertNotEqual(r.STEPS["one_edge"](fx).name, r.STEPS["last_edge"](fx).name)

    def test_values_go_back_to_the_edges_as_given(self):
        fx = net([(0, 1, 2), (1, 0, 3), (2, 3, 1), (1, 1, 1)])
        read = net([(0, 1, 5), (2, 3, 1)])
        self.assertEqual(r.per_edge(fx, read, [6.0, 1.0], "each", 0.0), [6.0, 6.0, 1.0, 0.0])
        self.assertEqual(r.per_edge(fx, read, [6.0, 1.0], "share", 0.0), [3.0, 3.0, 1.0, 0.0])

    def test_no_value_where_undefined(self):
        man = common.load_manifest()
        k = "bb_mlf_as_backbone"
        fx = net([(0, 1, 2), (1, 2, 3)])
        self.assertIsNotNone(r.cell(k, man[k], fx))
        fx.tags.append("negative_weights")
        self.assertIsNone(r.cell(k, man[k], fx))

    def test_igraphs_division_with_pairs_whole_is_igraphs_value(self):
        """F110, on the two fixtures where igraph's weighted value is not the definition's."""
        man, k = common.load_manifest(), "leading_eigen_weighted_as_igraph"
        for name in ("les_miserables", "real_small_activsg200"):
            tool = (ROOT / "harness/golden/igraph" / name / "leading_eigen_weighted.csv").read_text().split()[-1]
            self.assertAlmostEqual(r.cell(k, man[k], common.load_fixture(name))[0], float(tool), 12, name)


class GraphblasWeighted(unittest.TestCase):
    """graphblas-algorithms on weighted networks no fixture holds, so that its declarations name no tag
    for them (manifest/spectral.yaml): Katz on a directed one with a node without in-links, PageRank on
    an undirected one with a loop. TOOL is what graphblas-algorithms 2023.10.0 gave; where its
    environment is installed it is run again."""
    CASES = {
        "katz_weighted": (True, [(0, 1, 3), (1, 2, 1), (2, 1, 2), (2, 3, 0.5)],
                          [0.0, 0.71346614447198797, 0.56570246780481925, 0.41345710613292624]),
        "pagerank_weighted": (False, [(0, 0, 2), (0, 1, 1), (1, 2, 3), (2, 3, 1), (1, 3, 0.5)],
                              [0.23181701291228327, 0.33328608844581847, 0.30178959107428682, 0.13310730756761141]),
    }

    def close(self, a, b, tol):
        self.assertEqual(len(a), len(b))
        return all(abs(x - y) <= tol for x, y in zip(a, b))

    def test_the_reading_gives_the_tools_values_and_the_definition_does_not(self):
        import spectral_definition_oracle as definition
        man = common.load_manifest()
        for entry, (directed, edges, tool) in self.CASES.items():
            fx, named = net(edges, directed=directed), entry + "_as_graphblas"
            self.assertTrue(self.close(r.cell(named, man[named], fx), tool, 1e-9), entry)
            self.assertFalse(self.close(definition.cell(entry, man[entry], fx), tool, 1e-3), entry)

    def test_the_tool_gives_these_values(self):
        import json
        import os
        import subprocess
        import tempfile
        import run_oracles
        script = ROOT / "harness" / "oracles" / "graphblas_oracle.py"
        cmd, why = run_oracles.interpreter(script)
        if cmd is None:
            self.skipTest(why)
        with tempfile.TemporaryDirectory() as t:
            for entry, (directed, edges, _tool) in self.CASES.items():
                d = Path(t) / "fixtures" / entry
                d.mkdir(parents=True)
                (d / "edges.csv").write_text("from,to,weight\n" + "".join(f"{a},{b},{w}\n" for a, b, w in edges))
                (d / "meta.json").write_text(json.dumps({"n": 4, "directed": directed, "weighted": True,
                                                         "tags": ["weighted"], "source": "unit case"}))
            env = dict(os.environ, NETORACLES_FIXTURES_DIR=str(Path(t) / "fixtures"), OMP_NUM_THREADS="1",
                       NETORACLES_GOLDEN_DIR=str(Path(t) / "out"), NETORACLES_MANIFEST_ONLY=",".join(self.CASES))
            subprocess.run([*cmd, str(script)], env=env, check=True, capture_output=True)
            for entry, (_directed, _edges, tool) in self.CASES.items():
                text = (Path(t) / "out" / "graphblas" / entry / f"{entry}.csv").read_text().split()[1:]
                self.assertTrue(self.close([float(x) for x in text], tool, 1e-9), entry)


class Basis(unittest.TestCase):
    """Where each rule comes from (readings_definition_oracle.BASIS). The rules fitted to a tool's
    output are listed here, and each says so in its own text and in the `call` of every entry that
    uses it: a reader of the manifest must not take such a rule for the tool's documented behaviour."""
    FITTED = ["backbone_disparity_kept", "bct_assortativity", "bct_assortativity_weighted", "bctpy_charpath",
              "blockmodeling_sedist", "cdlib_modularity", "gephi_clustering", "gephi_eigenvector",
              "gephi_harmonic", "gephi_pagerank", "graphtool_float_ties", "graspologic_modularity",
              "homophily_assortativity", "homophily_shares", "igraph_constraint", "igraph_pairs_whole",
              "igraph_powerlaw_cutoff", "igraph_strength_assortativity",
              "infomap_fixed_partition", "jgrapht_clustering", "jgrapht_transitivity",
              "manynet_effective_size", "manynet_efficiency", "networkit_diameter", "no_single_nodes",
              "remstats_recency_ties", "sna_lubness", "tnet_strength"]

    def test_every_rule_has_a_basis_and_the_fitted_ones_are_these(self):
        self.assertEqual(set(r.BASIS), set(r.RULES))
        self.assertTrue(set(r.BASIS.values()) <= set(r.BASES))
        self.assertEqual(sorted(k for k, b in r.BASIS.items() if b == "output"), self.FITTED)

    def test_a_fitted_rule_says_so_in_its_text_and_in_every_call(self):
        flat = lambda t: " ".join(t.split()).lower()  # noqa: E731
        for name in self.FITTED:
            self.assertIn(r.FITTED, flat(r.RULES[name].__doc__), name)
        seen = set()
        for k, v in common.load_manifest().items():
            name = v["params"].get("rule")
            if v["params"].get("fn") == "reading" and name in self.FITTED:
                seen.add(name)
                self.assertIn(r.FITTED, flat(v["oracles"]["definition"]["call"]), k)
        self.assertEqual(sorted(seen), self.FITTED)

    def test_a_rule_from_source_names_the_file_or_the_licence(self):
        for name, basis in r.BASIS.items():
            if basis == "source":
                doc = " ".join(r.RULES[name].__doc__.split())
                self.assertTrue(any(w in doc for w in ("BSD", "MIT", "Apache", "Boost licence")), name)


class ToolsAsCalled(unittest.TestCase):
    """Readings of what a tool returns as the oracle script calls it."""
    def test_gephi_eigenvector_keeps_its_sums(self):
        """A triangle with a tail: Gephi 0.11.3's own values after 1, 2, 3, 100 and 10,000 steps; then the steps
        taken in blocks against the same steps one by one; then the committed vectors of the tool."""
        params = {"of": "eigenvector"}
        net4 = net([(0, 1, 1.0), (0, 2, 1.0), (1, 2, 1.0), (2, 3, 1.0)])
        for runs, want in ((1, [2 / 3, 2 / 3, 1, 1 / 3]), (2, [11 / 14, 11 / 14, 1, 3 / 7]),
                           (3, [0.8178571428571427, 0.8178571428571427, 1, 0.44999999999999996]),
                           (100, [0.8540238079563703, 0.8540238079563703, 1, 0.46141982084313676]),
                           (10000, [0.8546269260418246, 0.8546269260418246, 1, 0.46082391323316374])):
            for x, y in zip(r.gephi_eigenvector(net4, params, runs), want):
                self.assertAlmostEqual(x, y, places=12)
        fx = common.load_fixture("les_miserables")
        blocks, steps = (r.gephi_eigenvector(fx, params, 30000, k) for k in (4000, 30000))
        self.assertLess(max(abs(x - y) for x, y in zip(blocks, steps)), 1e-11)
        for name in ("real_small_osm_village", "real_small_activsg200"):
            got = r.gephi_eigenvector(common.load_fixture(name), params)
            want = common.read_values("gephi", name, "eigenvector")
            self.assertLess(max(abs(x - y) for x, y in zip(got, want)), 1e-10)
        self.assertEqual(r.gephi_eigenvector(common.load_fixture("empty"), params), [0.0] * 5)

    def test_gephi_eigenvector_where_another_node_takes_the_largest_sum(self):
        """On borders_europe, directions left out, the largest sum changes hands at step 281,954. Without halving the block about it the
        values are 4.2e-12 off a million single steps; Gephi's own are 8.7e-14 off."""
        name, params = "real_small_borders_europe", common.load_area("readings")["eigenvector_undirected_as_gephi"]["params"]
        want = common.read_values("gephi", name, "eigenvector_undirected")
        off = lambda: max(abs(x - y) for x, y in zip(r.gephi_eigenvector(common.load_fixture(name), params), want))    # noqa: E731
        self.assertLess(off(), 5e-13)
        with unittest.mock.patch.object(r, "SAME", 1.0):                # any node may be the largest: no block is halved
            self.assertGreater(off(), 2e-12)

    def test_networkx_counts_an_arc_out_of_both_sets_twice(self):
        """S the even nodes, T the nodes v with v % 3 = 1: node 4 is in both (F340)."""
        import cut_measures_networkx_oracle as nxo
        e, given = {"of": "cut_measures_overlap"}, {"fn": "cut_measures", "t": "mod3"}
        for edges, cut, right in (([(4, 0, 1)], 2, 1), ([(4, 1, 1)], 2, 1), ([(4, 4, 1)], 2, 1), ([(0, 4, 1)], 1, 1),
                                  ([(4, 0, 1), (4, 0, 1), (4, 3, 1), (0, 1, 1), (2, 0, 1)], 5, 3)):
            fx = net(edges, n=5, directed=True)
            self.assertEqual(r.networkx_overlapping_cut(fx, e)[0], cut)
            self.assertEqual(r.evaluated(fx, e)[0], right)
            if any(a == 4 for a, _b, _w in edges):
                for x, y in zip(r.networkx_overlapping_cut(fx, e), nxo.compute(fx, given)):
                    self.assertAlmostEqual(x, y, places=12)
            fx = net(edges, n=5)
            self.assertEqual(r.networkx_overlapping_cut(fx, e), r.evaluated(fx, e))
        for name in ("complete5_dir", "dag_dir", "weighted_dir"):
            if (common.FIXTURES / name).exists():
                got = r.networkx_overlapping_cut(common.load_fixture(name), e)
                for x, y in zip(got, common.read_values("networkx", name, "cut_measures_overlap")):
                    self.assertAlmostEqual(x, y, places=11)

    def test_igraph_powerlaw_cutoff_leaves_out_the_last_degrees(self):
        """igraph 1.0.0's own choices: with one node of the third largest degree the second largest is no
        candidate (2 has the smaller distance on 1, 2, 3), with two of them it is."""
        fit = r.graph_theory_definition_oracle
        for degrees, want in (([1, 2, 3], 1), ([1, 1, 2, 2, 3], 2), ([1] + [3] * 6 + [4] + [5] * 4 + [6] * 3, 3)):
            with unittest.mock.patch.object(fit, "degrees", lambda fx, d=degrees: d):
                self.assertEqual(r.igraph_powerlaw_cutoff(None, {}), [float(want)])
        for name in ("real_small_osm_village", "real_small_senate_month"):
            self.assertEqual(r.igraph_powerlaw_cutoff(common.load_fixture(name), {}),
                             common.read_values("pyigraph", name, "gt_plfit_xmin"))

    def test_gephi_pagerank_ends_where_rounding_keeps_a_score_moving(self):
        """On senate_month one score moves by 1.4e-14 of itself for ever, above the 1e-14 of the rule
        (Gephi itself did not end there within 300 s)."""
        fx = common.load_fixture("real_small_senate_month")
        got = r.gephi_pagerank(fx, common.load_manifest()["pagerank_as_gephi"]["params"])
        want = common.read_values("definition", "real_small_senate_month", "pagerank_as_gephi")
        self.assertEqual(len(got), len(want))
        self.assertLess(max(abs(x - float(y)) for x, y in zip(got, want)), 1e-12)

    def test_bct_weighted_assortativity_reads_the_matrix_without_its_diagonal(self):
        """The oracle script removes the diagonal before bct.assortativity_wei (BCT's documentation:
        the main diagonal should be empty), so a loop changes nothing: bctpy gave
        -0.8181818181818182 for both networks."""
        e = {"of": "assort_degree_weighted"}
        plain = r.bct_assortativity_weighted(net([(0, 1, 1), (1, 2, 2)], n=3), e)[0]
        looped = r.bct_assortativity_weighted(net([(0, 1, 1), (1, 2, 2), (0, 0, 1)], n=3), e)[0]
        self.assertAlmostEqual(plain, -9 / 11, 14)
        self.assertEqual(looped, plain)
        self.assertIsNone(r.bct_assortativity_weighted(net([(0, 1, 1), (1, 2, 2)], n=3, directed=True), e))

    def test_networkit_diameter_cuts_the_double_sum(self):
        """NetworKit 11.3 gave 1 for the path of lengths 0.7, 0.6, 0.7 (1.9999999999999998 in doubles
        from either end, 2 exactly) and 3 for 1.5, 2.25."""
        e = {"of": "diameter_weighted"}
        self.assertEqual(0.7 + 0.6 + 0.7, 1.9999999999999998)
        self.assertEqual(r.networkit_diameter(net([(0, 1, 0.7), (1, 2, 0.6), (2, 3, 0.7)]), e), [1.0])
        self.assertEqual(r.networkit_diameter(net([(0, 1, 1.5), (1, 2, 2.25)], n=3), e), [3.0])
        self.assertEqual(r.networkit_diameter(net([(0, 1, 2), (1, 2, 3), (0, 2, 9), (0, 1, 7)], n=3), e), [5.0])

    def test_networkit_katz_stops_by_the_length_of_the_scores(self):
        """s020_path of seed 20270113555, an arc after another: NetworKit 11.3 ends after 6 of the 10 steps, a hundredth
        short at node 0, and with weights of one size it reaches the solution of its own equation."""
        path = [(8, 3, 0.0115966), (3, 2, 1.23787e-05), (2, 5, 332090.0), (5, 6, 10319.8), (6, 1, 0.000245197),
                (1, 7, 1.46214e-05), (7, 9, 3316.96), (9, 10, 3.90406e-05), (10, 4, 1.48315), (4, 0, 151614.0)]
        got = r.networkit_katz(net(path, n=11, directed=True), {"of": "katz_weighted"})
        for node, want in ((0, 0.0001562176838960515), (1, 1.22599079e-04), (4, 1.47714523e-09), (6, 0.999999961)):
            self.assertAlmostEqual(got[node] / want, 1, 8)
        even = r.networkit_katz(net([(0, 1, 1), (1, 2, 2), (2, 3, 1)], directed=True), {"of": "katz_weighted"})
        x = [1.0]
        for w in (1, 2, 1):                                     # alpha 1/2: x_v = 1 + w (x_u + 1) / 2
            x.append(1 + w * (x[-1] + 1) / 2)
        for a, b in zip(even, x):
            self.assertAlmostEqual(a, b / math.sqrt(sum(y * y for y in x)), 14)
        self.assertEqual(r.networkit_katz(net([(0, 0, 1)], n=0, directed=True), {"of": "katz_weighted"}), [])

    def test_networkit_katz_ends_where_doubles_lie_further_apart_than_its_tolerance(self):
        """Above a length of 8 only equal lengths stop the iteration: 1,000 nodes, a length of about 50. NetworKit 11.3 ends in
        a millisecond there, after as many steps by its rule as the reading, and gives the same scores to 2e-16."""
        import random
        import time
        rng = random.Random(1)
        edges = [(rng.randrange(1000), rng.randrange(1000), 10 ** rng.uniform(-3, 3)) for _ in range(3000)]
        for directed in (False, True):
            fx, begun = net(edges, n=1000, directed=directed), time.process_time()
            got = np.array(r.networkit_katz(fx, {"of": "katz_weighted"}))
            self.assertLess(time.process_time() - begun, 30)
            a = r.spectral_definition_oracle.adjacency(fx, True, "once")
            alpha = 0.5 / abs(np.linalg.eigvals(a)).max()
            x = np.linalg.solve(np.eye(1000) - alpha * a.T, 1 + alpha * a.sum(axis=0))
            self.assertGreater(np.linalg.norm(x), 8)
            self.assertGreater(np.spacing(np.linalg.norm(x)), 1e-15)
            self.assertLess(abs(got - x / np.linalg.norm(x)).max(), 1e-14)

    def test_networkit_katz_beyond_its_steps_and_in_a_cycle(self):
        fx, e = net([(0, 1, 9), (1, 2, 7), (2, 3, 8)], directed=False), {"of": "katz_weighted"}
        whole = r.networkit_katz(fx, e)
        with unittest.mock.patch.object(r, "KATZ_STEPS", 5), self.assertRaisesRegex(r.unit.Declined, "not come to rest in 5 steps"):
            r.networkit_katz(fx, e)
        # alpha -1 and weights 2, -0.5 and 1: the iterates (-3, 2, -1), (-5, 0, 3), (-1, -1, 5), (1, 1, 1) come round for
        # ever, no two successive lengths alike
        turning = net([(1, 0, 2), (0, 1, -0.5), (0, 2, 1)], n=3, directed=True)
        with unittest.mock.patch.object(r.spectral_definition_oracle, "relative", lambda *_: -1.0):
            for steps in (5, 10_000):
                with unittest.mock.patch.object(r, "KATZ_STEPS", steps):
                    self.assertEqual([v / math.sqrt(14) for v in (-3, 2, -1)], r.networkit_katz(turning, e))
            with unittest.mock.patch.object(r, "KATZ_STEPS", 4), self.assertRaises(r.unit.Declined):
                r.networkit_katz(turning, e)
        self.assertEqual(whole, r.networkit_katz(fx, e))

    def test_no_value_where_the_tool_raises(self):
        """graphblas-algorithms raises GrB_EMPTY_OBJECT on a weighted digraph without an arc between two
        nodes; NetworKit's Modularity raises without edge weight."""
        e = {"of": "nxo_directed_clustering_weighted"}
        self.assertIsNone(r.graphblas_directed_clustering(net([(1, 1, 1.5)], n=2, directed=True), e))
        self.assertEqual(r.graphblas_directed_clustering(net([(1, 1, 1.5), (0, 1, 2)], n=2, directed=True), e),
                         [0.0, 0.0])
        self.assertIsNone(r.networkit_modularity(net([(0, 1, 0), (1, 2, 0)], n=3), {"of": "modularity_weighted"}))
        self.assertIsNotNone(r.networkit_modularity(net([(0, 1, 1), (1, 2, 0)], n=3), {"of": "modularity_weighted"}))


class JgraphtTransitivity(unittest.TestCase):
    """The values JGraphT 1.5.2 gave (finding F172): the edges opposite a triangle's node of least degree
    count once where that degree is below floor(sqrt(n))."""
    def test_nodes_without_edges_change_the_value(self):
        edges = [(0, 1, 1), (0, 2, 1), (1, 2, 1), (1, 2, 1)]
        for n, want in ((3, 6 / 7), (8, 6 / 7), (9, 3 / 7), (12, 3 / 7)):
            self.assertAlmostEqual(r.jgrapht_transitivity(net(edges, n=n), None)[0], want, 14)

    def test_a_tie_that_changes_the_count_has_no_value(self):
        edges = [(0, 1, 1), (0, 2, 1), (0, 2, 1), (1, 2, 1), (1, 3, 1), (2, 3, 1)]
        self.assertIsNone(r.jgrapht_transitivity(net(edges, n=36), None))
        self.assertIsNotNone(r.jgrapht_transitivity(net(edges, n=4), None))


class InPlaceOfABound(unittest.TestCase):
    """Rules that stand where a declaration said only "at most", "at least" or "within 1" of the reference."""
    NETWORKS = ("multi_loops_dir", "multi_loops_und", "real_small_bea_use71", "davis_twomode", "gnp_dir_sparse",
                "karate", "path10", "weighted_dir", "twomode_split")
    READINGS = {
        "avg_nbr_deg_as_networkx": "networkx", "avg_nbr_deg_total_as_networkx": "networkx",
        "avg_deg_conn_in_in_as_networkx": "networkx", "strength_all_as_tnet": "tnet",
        "cyc_basis_check_as_networkx": "networkx", "cyc_girth_as_networkx": "networkx",
        "constraint_weighted_as_igraph": "igraph", "coreness_all_as_networkx": "networkx",
        "gb_edge_disjoint_as_networkx": "networkx",
        "modularity_as_graspologic": "graspologic",
        "modularity_as_cdlib": "cdlib", "modularity_as_graphtool": "graphtool",
        "effective_size_as_manynet": "manynet", "efficiency_as_manynet": "manynet",
        "assortativity_degree_as_homophily": "homophily", "krackhardt_lubness_as_sna": "sna",
        "structural_equivalence_euclidean_as_blockmodeling": "blockmodeling",
        "group_shares_as_homophily": "homophily", "harmonic_normalized_as_gephi": "gephi",
        "clustering_zero_as_gephi": "gephi", "average_clustering_as_gephi": "gephi",
        "nxo_triangles_sorted_as_gephi": "gephi", "st_kl_as_networkx": "networkx",
        "st_triads_as_networkx": "networkx", "rem_recency_dyad_ties_as_remstats": "remstats",
        "nxp_hits_as_networkx": "networkx",
    }

    @staticmethod
    def apart(x, y, tol, ordered):
        x, y = ([math.nan if v == "NA" else float(Fraction(v) if isinstance(v, str) and "/" in v else v)
                 for row in z for v in (row if isinstance(row, (tuple, list)) else (row,))] for z in (x, y))
        if not ordered:
            x, y = sorted(x), sorted(y)
        return len(x) != len(y) or any(
            not (a == b or math.isnan(a) and math.isnan(b)
                 or abs(a - b) <= max(tol.get("abs", 0), 1e-12) + tol.get("rel", 0) * max(abs(a), abs(b)))
            for a, b in zip(x, y))

    def test_the_rule_is_the_tools_value_and_the_definition_is_not(self):
        entries, still = common.load_manifest(), set()
        for name, tool in self.READINGS.items():
            spec, seen, moved = entries[name], 0, 0
            of = spec["params"]["of"]
            tol, ordered = entries[of]["tolerance"], entries[of].get("compare") != "sorted"
            tol = entries[of]["oracles"][tool].get("tolerance", tol)
            # of the weighted networks the migration between states has loops and ties of weight 0
            for network in (*self.NETWORKS, *(["real_small_state_migration"] if spec.get("requires_weights") else [])):
                fx = common.load_fixture(network)
                if not common.applies(spec, fx) or not (common.GOLDEN / tool / network / f"{of}.csv").exists():
                    continue
                got = r.cell(name, spec, fx)
                if got is None:
                    continue
                want = common.read_values(tool, network, of)
                self.assertFalse(self.apart(got, want, tol, ordered), (name, network))
                broken = [v for row in want for v in (row if isinstance(row, (tuple, list)) else (row,))]
                broken[-1] = float(broken[-1]) + 1 if math.isfinite(float(str(broken[-1]).replace("NA", "nan"))) else 1.0
                self.assertTrue(self.apart(got, broken, tol, ordered), (name, network, "one value moved by 1"))
                seen += 1
                plain = "definition" if "definition" in entries[of]["oracles"] else "igraph"
                if (common.GOLDEN / plain / network / f"{of}.csv").exists():
                    moved += self.apart(common.read_values(plain, network, of), want, tol, ordered)
                else:                           # only the reading judges the tool there
                    moved += common.declared_undefined(entries[of], plain, fx)
            self.assertGreater(seen, 0, name)
            if not moved:
                still.add((of, tool))
        shown_nowhere = {tuple(ln.split("\t")[:2]) for ln in (ROOT / "harness" / "declared_unshown.tsv").read_text()
                         .splitlines()}
        self.assertEqual(still - shown_nowhere, set(), "readings that no network here needs")

    def test_the_census_of_a_set_counts_half_a_loop(self):
        """Loops at 1 and 3, S = {0} with node 1 next to it: floor(2 / 2) - floor(1 / 2) = 1; without the
        arc from 0 to 1 both loops are away from it, 1 - 0; with 0 joined to both, 1 - 1 = 0."""
        for arcs, more in (([(0, 1, 1)], 1), ([(2, 1, 1)], 1), ([(0, 1, 1), (3, 0, 1)], 0)):
            fx = net([(1, 1, 1), (3, 3, 1), *arcs], directed=True)
            e = {"of": "st_triads"}
            got, plain = r.networkx_triads(fx, e), r.networkx_triads(net(arcs, directed=True), e)
            self.assertEqual([a - b for a, b in zip(got, plain)][32:35], [-more, 0, more])

    def test_gephis_loop_triangles_stop_at_the_nodes_of_most_neighbours(self):
        """karate with a loop at every node: the five nodes of most neighbours gain nothing, each other
        node one triangle for each neighbour that is not of the five."""
        karate = common.load_fixture("karate")
        looped = common.Fixture(name="t", n=34, directed=False, weighted=False, src=karate.src + list(range(34)),
                                tgt=karate.tgt + list(range(34)), weights=[1.0] * (len(karate.src) + 34), tags=[])
        e = {"of": "nxo_triangles_sorted"}
        more = [a - b for a, b in zip(r.gephi_clustering(looped, e), r.gephi_clustering(karate, e))]
        self.assertEqual(sum(x == 0 for x in more[:4]) + (more[33] == 0) + (more[32] == 0), 5)
        self.assertEqual(more[16], 2)      # node 16: neighbours 5 and 6


class FloatTies(unittest.TestCase):
    """Betweenness with lengths 1 / w summed in doubles: 1/3 + 1/6 is not the double 1/2 of a direct arc
    from every side, and parallel edges are one path for NetworkX and two for graph-tool."""
    def test_parallel_edges(self):
        fx = net([(0, 1, 1), (0, 1, 1), (1, 3, 1), (0, 2, 1), (2, 3, 1)])
        e = {"of": "betweenness_weighted_strength"}
        self.assertEqual(r.networkx_float_ties(fx, e), [0.5, 0.5, 0.5, 0.5])
        want = [2 / 3, 2 / 3, 1 / 3, 1 / 3]
        for x, y in zip(r.graphtool_float_ties(fx, e), want):
            self.assertAlmostEqual(x, y, 14)

    def test_a_tie_is_lost_to_the_last_bit(self):
        """0.1 + 0.2 != 0.3 in doubles: the path over node 1 ties with the direct edge in exact
        arithmetic and loses to it here."""
        fx = net([(0, 1, 10), (1, 2, 5), (0, 2, 10 / 3)], n=3)
        self.assertGreater(1 / 10 + 1 / 5, 1 / (10 / 3))
        self.assertEqual(r.networkx_float_ties(fx, {"of": "betweenness_weighted_strength"}), [0.0, 0.0, 0.0])

    def test_an_isolate_counts_in_snas_information(self):
        """One tie of weight 2: C = (L + J)^-1 = [[3, 1], [1, 3]] / 8, T = 3/4, R = 1/2, so 1 / I = 3/8 - 1/4 / n: 4 on two
        nodes, 24/7 beside an isolate, whose own score is 0. Two components with a tie: no value."""
        e = {"of": "information_centrality_weighted"}
        for n, want in ((2, [4, 4]), (3, [24 / 7, 24 / 7, 0])):
            for x, y in zip(r.sna_information(net([(0, 1, 2)], n=n), e), want, strict=True):
                self.assertAlmostEqual(x, y, 14)
        self.assertEqual([math.isnan(x) for x in r.sna_information(net([(0, 1, 2), (2, 3, 1)], n=5), e)], [True] * 4 + [False])


class FoundOnRandomGraphs(unittest.TestCase):
    """Cases no network of the corpus has, worked by hand; the tools' own values are the same (graspologic 3.4.4,
    NetworkX 3.7)."""
    @classmethod
    def setUpClass(cls):
        cls.man = common.load_manifest()

    def value(self, key, fx):
        return r.cell(key, self.man[key], fx)

    def test_graspologic_counts_a_loop_as_one_edge_where_the_entry_has_no_weights(self):
        """0-1 of weight 2, a loop of weight 5 at 0, node 2 alone, a group each. Every edge 1: 2m = 4, degrees 3 and 1,
        the loop inside once: 1/4 - (9 + 1)/16, and half the last term at resolution 1/2. With the weights: 2m = 14,
        degrees 12 and 2: 5/14 - (144 + 4)/196. The weights had entered the first two."""
        fx = net([(0, 1, 2), (0, 0, 5)], n=3)
        for key, want in (("modularity", Fraction(-3, 8)), ("modularity_resolution", Fraction(-1, 16)),
                          ("modularity_weighted", Fraction(5, 14) - Fraction(148, 196))):
            self.assertAlmostEqual(self.value(f"{key}_as_graspologic", fx)[0], float(want), 14, key)

    def test_networkx_bipartite_modularity_without_an_edge_of_the_first_mode(self):
        """The first mode is nodes 0 and 2. The edge 1-3 has no end in it, nor does a loop at 0 count: 0/0, NetworkX 0.
        With 0-1 as well m = 1, node 1 has degree 2 and the group of 0 and 1 holds one edge: 1 - 1 * 2."""
        import bipartite_nx_definition_oracle as definition
        man, key = self.man, "bipartite_modularity"
        for edges, plain, tool in (([(1, 3, 1)], math.nan, 0.0), ([(1, 3, 1), (0, 0, 1)], math.nan, 0.0),
                                   ([(0, 0, 1)], math.nan, 0.0), ([(1, 3, 1), (0, 1, 1)], -1.0, -1.0),
                                   ([(0, 1, 1), (2, 3, 1)], 0.25, 0.25)):
            with unittest.mock.patch.object(definition, "top", lambda fx: [0, 2]):
                fx = net(edges)
                self.assertEqual(str(definition.cell(key, man[key], fx)[0]), str(plain), edges)
                self.assertEqual(self.value(f"{key}_as_networkx", fx), [tool], edges)

    def test_networkx_halves_no_edge_of_a_single_node(self):
        """A loop of length 0 at the only node, source and target: its own predecessor, credited 1. Two such loops share
        it, a longer one has none. On two nodes the sum is halved: the loop at 0 carries 1/2 there."""
        key = "cx_ebc_subset_nx_weighted_as_networkx"
        for loops, want in (([0], [1.0]), ([0, 0], [0.5, 0.5]), ([0, 3], [1.0, 0.0])):
            self.assertEqual(self.value(key, net([(0, 0, w) for w in loops], n=1)), want)
        self.assertEqual(self.value(key, net([(0, 0, 0)], n=2)), [0.5])

    def test_tnet_lists_the_nodes_up_to_the_last_with_a_tie(self):
        """Ties 0-1 and 3-4 of six nodes, a loop at 5 and a tie of weight 0 from 2 to 5 dropped: node 2 has 0, node 5
        no row (tnet 3.0.16)."""
        fx = net([(0, 1, 1), (3, 4, 2), (5, 5, 3), (2, 5, 0)], n=6)
        self.assertEqual(str(self.value("strength_all_as_tnet", fx)), "[1.0, 1.0, 0.0, 2.0, 2.0, nan]")

    def test_backbone_keeps_a_pair_whose_p_value_is_the_threshold(self):
        """Node 0 holds 4 to 1 and 1 to 2: p = 1 - 4/5 = 1/5 for the first, not below 0.2, but 0.19999999999999996 in
        doubles (backbone 3.0.4 gives 1 and 0). A loop and a tie of weight 0 change neither."""
        import backbone_definition_oracle as definition
        key, edges = "bb_disparity_kept", [(0, 1, 4), (0, 2, 1)]
        self.assertEqual(definition.cell(key, self.man[key], net(edges, n=3)), [0, 0])
        for more in ([], [(0, 0, 7), (1, 2, 0)]):
            self.assertEqual(self.value(f"{key}_as_backbone", net(edges + more, n=3)), [1.0] + [0.0] * (1 + len(more)))

    def test_gephi_pairs_opposite_arcs_one_to_one(self):
        """Arcs 0-1, 1-0 and 1-0 again: two edges, not one, and the same in any order of the arcs. With 0-2 and 2-0, one
        edge: node 0 has degree 3 and gives node 1 and node 2 a third of its rank each (a parallel edge counts in the
        degree alone, F017), node 1 a half and node 2 the whole back: x0 = 0.05 + 0.85 (x1 / 2 + x2), x1 = x2 =
        0.05 + 0.85 x0 / 3 (Gephi 0.11.3: 0.1780822, 0.1004566 twice)."""
        arcs = [(0, 1, 1), (0, 2, 1), (2, 0, 1), (1, 0, 1), (1, 0, 1)]
        for order in (arcs, arcs[::-1], arcs[2:] + arcs[:2]):
            fx = net(order, n=3, directed=True)
            self.assertEqual(len(r.opposites_once(fx).src), 3)
            for x, y in zip(self.value("pagerank_undirected_as_gephi", fx), (13 / 73, 22 / 219, 22 / 219)):
                self.assertAlmostEqual(x, y, 12)

    def test_igraph_has_no_number_next_to_a_node_whose_ties_weigh_nothing(self):
        """0-1 of weight 3 and node 2 joined to 0 by a tie of weight 0: its shares are 0 / 0. Alone it enters no path
        between contacts of 0, whose constraint is 1; joined to 1 as well it does, and all three have none (igraph 2.3.4)."""
        key = "constraint_weighted_as_igraph"
        self.assertEqual(str(self.value(key, net([(0, 1, 3), (2, 0, 0)], n=3))), "[1.0, 1.0, nan]")
        self.assertEqual(str(self.value(key, net([(0, 1, 3), (2, 0, 0), (1, 2, 0)], n=3))), "[nan, nan, nan]")

    def test_sna_counts_the_nodes_it_leaves_out(self):
        """0-3 of weight 1/2 among five nodes: C = (L + J)^-1 has 3/4 on its diagonal and trace 3/2, rows of sum 1/2, so
        1 / I = 3/4 + (3/2 - 1) / 5 = 17/20 where the definition divides by 2 and has 1. As two arcs of weight 1/2 the matrix is
        symmetric and keeps its values; with one arc alone the tie has value 1: C 1/2, trace 1 and 1/2 + 0 / 5 (sna 2.8)."""
        key = "information_centrality_weighted_as_sna"
        for arcs, directed, want in (([(0, 3, .5)], False, 20 / 17), ([(0, 3, .5), (3, 0, .5)], True, 20 / 17),
                                     ([(0, 3, .5)], True, 2.0)):
            got = self.value(key, net(arcs, n=5, directed=directed))
            for x, y in zip(got, (want, 0, 0, want, 0)):
                self.assertAlmostEqual(x, y, 14, (arcs, directed))

    def test_ergm_writes_a_zero_without_an_edge_and_no_cycle_longer_than_the_network(self):
        """ergm 4.12.0: degcrossprod is 0 on a network without edges, where the sum over the edges by 2m is 0/0, and 1/2
        on one edge. cycle(3:4) has a statistic for 4 on four nodes and none on three. Below three nodes, no value."""
        import numpy as np
        import ergm_definition_oracle as ergm
        for n, edges, cross, cycles in ((3, [], 0, [0]), (3, [(0, 1)], 0.5, [0]), (3, [(0, 1), (1, 2), (0, 2)], 2, [1]),
                                        (4, [(0, 1), (1, 2), (2, 3), (0, 3)], 2, [0, 1])):
            a = np.zeros((n, n), dtype=int)
            for u, v in edges:
                a[u, v] = a[v, u] = 1
            cov = ergm.undirected_cov(n)
            self.assertEqual(ergm.undirected_term("degcrossprod", a, cov, "ergm"), [cross])
            self.assertEqual(ergm.undirected_term("cycle(3:4)", a, cov, "ergm"), cycles)
            self.assertEqual(len(ergm.undirected_term("cycle(3:4)", a, cov)), 2)
            self.assertEqual(str(ergm.undirected_term("degcrossprod", a, cov)[0]), str(float(cross) if edges else math.nan))
        for n in (1, 2):
            self.assertIsNone(ergm.cell("ergm_terms_stats_undirected", self.man["ergm_terms_stats_undirected"],
                                        net([(0, 0, 1)], n=n)))

    def test_a_loop_carries_current_to_the_grounded_node(self):
        """The path 0-1-2, sources 0 and 2, target 0, node 0 grounded: C_11 = C_12 = 1, C_22 = 2. A loop at 1 or 2
        adds |C_v2 - C_v0| / 2 at its node, one at 0 nothing."""
        import centrality_extra_definition_oracle as cx
        key, path = "cx_cfb_subset_nx", [(0, 1, 1), (1, 2, 1)]
        for loops, want in (([], [-0.75, -0.5, -0.75]), ([1], [-0.75, 0.0, -0.75]), ([0, 2], [-0.75, -0.5, 0.25])):
            got = cx.cell(key, self.man[key], net(path + [(v, v, 1) for v in loops], n=3))
            for x, y in zip(got, want):
                self.assertAlmostEqual(x, y, 14, loops)


if __name__ == "__main__":
    unittest.main()
