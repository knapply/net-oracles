"""harness/oracles/readings_definition_oracle.py: each reading is one a declaration uses, computed on
the network as the tool reads it, and the steps do what their names say."""
import sys
import unittest
import unittest.mock
from pathlib import Path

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
    FITTED = ["bct_assortativity", "bct_assortativity_weighted", "bct_betweenness", "bct_directed_clustering",
              "bctpy_charpath", "gephi_eigenvector", "gephi_pagerank", "graphtool_float_ties", "graspologic_modularity",
              "igraph_pairs_whole", "igraph_powerlaw_cutoff", "igraph_strength_assortativity", "igraph_symmetrize", "infomap_fixed_partition", "jgrapht_clustering",
              "jgrapht_transitivity", "networkit_diameter", "no_single_nodes"]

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


if __name__ == "__main__":
    unittest.main()
