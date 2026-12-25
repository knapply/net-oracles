"""What the tool answered and what our script did stay apart: each test holds one place where a
script answered for the tool, stated a result it had not checked, or left out of the manifest what
it computes itself. Each fails on the scripts, the manifest or the pages as they were before.

    python3 -m pytest -q scripts/tests/test_tool_or_script.py
"""
import importlib
import json
import re
import sys
import unittest
from itertools import combinations
from pathlib import Path
from unittest import mock

import networkx as nx

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "harness"))
sys.path.insert(0, str(ROOT / "harness" / "oracles"))
import common  # noqa: E402
import unit  # noqa: E402

MANIFEST = common.load_manifest()
CONVENTIONS = {(c["variant"], c["tool"]): c for c in json.loads((ROOT / "data" / "conventions.json").read_text())}
_NAMES = iter(range(10 ** 6))


def graph(n, edges, directed=False, weights=None):
    tags = sorted(common.structure_tags(n, list(edges), directed, weights, None)
                  | {"directed" if directed else "undirected"})
    return common.Fixture(f"tos{next(_NAMES)}", n, directed, weights is not None, tags,
                          [a for a, _ in edges], [b for _, b in edges], weights)


def cell(script, entry, fx):
    return importlib.import_module(script).cell(entry, MANIFEST[entry], fx)


def goldens(tool, entry):
    return sorted((common.GOLDEN / tool).glob(f"*/{entry}.csv"))


class Lubness(unittest.TestCase):
    def test_the_pairs_of_gnp_dir_sparse_counted(self):
        """Krackhardt's lubness by its documented rule against sna's count. 60 nodes, one weak
        component, 1711 pairs at most in violation. Five nodes have no incoming arc: their 10 pairs
        have no upper bound at all. sna counts besides the C(55,2) = 1485 pairs of the others, whose
        least upper bound it seeks above every upper bound instead of below."""
        fx = common.load_fixture("gnp_dir_sparse")
        above = [{v} for v in range(fx.n)]          # the nodes that reach v, v among them
        grew = True
        while grew:
            grew = False
            for a, b in zip(fx.src, fx.tgt):
                if not above[a] <= above[b]:
                    above[b] |= above[a]
                    grew = True

        def least(i, j):
            both = above[i] & above[j]
            return any(both <= above[x] for x in both)

        def greatest(i, j):
            both = above[i] & above[j]
            return any(all(x in above[y] for y in both) for x in both)

        pairs = list(combinations(range(fx.n), 2))
        self.assertEqual(sum(not least(i, j) for i, j in pairs), 10)
        self.assertEqual(sum(not greatest(i, j) for i, j in pairs), 1495)
        got = cell("descriptive_more_definition_oracle", "krackhardt_lubness", fx)
        self.assertAlmostEqual(got[0], 1 - 10 / 1711, places=12)

    def test_our_formula_is_no_side_of_networkx(self):
        """NetworkX has no lubness: the script computed it from the definition's own formula."""
        self.assertNotIn("networkx", MANIFEST["krackhardt_lubness"]["oracles"])
        self.assertEqual(goldens("networkx", "krackhardt_lubness"), [])


class Asked(unittest.TestCase):
    def test_trophic_levels_are_refused_by_networkx(self):
        for e in ("cx_trophic_levels", "cx_trophic_differences", "cx_trophic_incoherence",
                  "cx_trophic_incoherence_cannibalism"):
            with self.subTest(entry=e), self.assertRaisesRegex(unit.Refused, "basal"):
                cell("centrality_extra_networkx_oracle", e, graph(3, [(0, 1), (1, 2), (2, 0)], True))
            for f in goldens("networkx", e):
                if not common.load_fixture(f.parent.name).src:
                    continue            # NetworkX itself returns nan, the mean of no arc
                self.assertNotIn("nan", f.read_text(), f)

    def test_the_other_refusals_carry_networkx_message(self):
        for e, fx, message in (("cx_reaching_global", graph(3, []), "positive"),
                               ("cx_laplacian", graph(3, []), "zero full energy"),
                               ("cx_percolation", graph(2, [(0, 1)]), "ZeroDivisionError")):
            with self.subTest(entry=e), self.assertRaisesRegex(unit.Refused, message):
                cell("centrality_extra_networkx_oracle", e, fx)

    def test_the_limit_of_20_edges_is_ours(self):
        o = MANIFEST["st_polynomials"]["oracles"]
        for side in ("definition", "networkx"):
            self.assertIn("limit of our script", " ".join(o[side]["undefined_reason"].split()), side)
        self.assertIn("no limit of NetworkX", CONVENTIONS["st_polynomials", "networkx"]["note"])
        dense = graph(8, list(combinations(range(8), 2)))
        with self.assertRaisesRegex(unit.Refused, "a limit of this script, not of NetworkX"):
            cell("structure_nx_networkx_oracle", "st_polynomials", dense)

    def test_networkit_gives_the_weighted_laplacian_centrality(self):
        """NetworKit is called with the weights and gives the definition's value on simple graphs, so
        no network is one where it has none or differs for being weighted."""
        row = CONVENTIONS["cx_laplacian_weighted", "networkit"]
        self.assertNotIn("no_value_on_inputs", row)
        self.assertEqual(row["differs_when"], MANIFEST["cx_laplacian_weighted"]["oracles"]["networkit"]["differs_when"])


class ProminentGroup(unittest.TestCase):
    PATH = [(0, 1), (1, 2), (2, 3), (3, 4)]

    def test_networkx_is_asked_and_its_error_kept(self):
        with self.assertRaisesRegex(unit.Refused, "KeyError"):
            cell("nx_order_networkx_oracle", "nxo_prominent_value", graph(5, self.PATH, True))
        with self.assertRaisesRegex(unit.Refused, "ZeroDivisionError"):
            cell("nx_order_networkx_oracle", "nxo_prominent_value", graph(3, self.PATH[:2]))

    def test_an_answer_of_networkx_is_not_written_as_none(self):
        """Two directed cycles without an arc between them: not strongly connected as a whole, and
        NetworkX answers."""
        two = graph(8, [(0, 1), (1, 2), (2, 3), (3, 0), (4, 5), (5, 6), (6, 7), (7, 4)], True)
        value, = cell("nx_order_networkx_oracle", "nxo_prominent_value", two)
        self.assertEqual(value, value)
        self.assertGreater(value, 0)

    def test_the_definition_does_not_follow_networkx_errors(self):
        """The directed path 0 -> ... -> 4, k = 2: of the pairs outside {1, 3} the paths 0 -> 2,
        0 -> 4 and 2 -> 4 all pass it, 3 of 3 x 2 ordered pairs, and no group has more."""
        fx = graph(5, self.PATH, True)
        self.assertEqual(cell("nx_order_definition_oracle", "nxo_prominent_value", fx), [0.5])
        self.assertEqual(cell("nx_order_definition_oracle", "nxo_prominent_group_members", fx), [0.5, (1, 3)])


class RewiredGraph(unittest.TestCase):
    def test_the_flag_is_read_from_the_result(self):
        script = importlib.import_module("rewiring_networkx_oracle")
        before = nx.Graph([(0, 1), (1, 2), (2, 3), (3, 0)])
        after = nx.Graph([(0, 1), (1, 2), (3, 0), (2, 2)])       # a loop that the input lacks
        self.assertEqual(script.contract(None, "double", before, before)[1], 1)
        self.assertEqual(script.contract(None, "double", before, after)[1], 0)
        self.assertEqual(script.contract(None, "directed", nx.DiGraph(before), nx.DiGraph(after))[2], 0)
        self.assertEqual(script.contract(None, "double", after, after)[1], 1)      # its own loop is kept

    def test_only_refusals_of_the_tool_are_caught(self):
        with mock.patch("networkx.double_edge_swap", side_effect=TypeError("a fault of the script")):
            with self.assertRaises(TypeError):
                cell("rewiring_networkx_oracle", "swap_double", graph(5, [(0, 1), (1, 2), (2, 3), (3, 4)]))


class CutsAndPaths(unittest.TestCase):
    """The second number of the check entries is computed from the cut or the paths returned."""
    BOWTIE = [(0, 1), (0, 2), (1, 2), (2, 3), (2, 4), (3, 4)]     # two triangles sharing node 2

    def networkx(self, entry, patch=None, value=None):
        fx = graph(5, self.BOWTIE)
        if patch is None:
            return cell("connectivity_networkx_oracle", entry, fx)
        with mock.patch(patch, return_value=value):
            return cell("connectivity_networkx_oracle", entry, fx)

    def test_right_answers_pass(self):
        want = {"conn_node_cut": [1, 1], "conn_edge_cut": [2, 1], "conn_st_node_cut": [1, 1],
                "conn_node_disjoint_paths": [1, 1], "conn_edge_disjoint_paths": [2, 1]}
        for e, v in want.items():
            with self.subTest(entry=e):
                self.assertEqual(self.networkx(e), v)
                self.assertEqual(cell("connectivity_definition_oracle", e, graph(5, self.BOWTIE)), v)

    def test_a_wrong_answer_of_the_right_size_fails(self):
        for e, patch, wrong in (
                ("conn_node_cut", "networkx.minimum_node_cut", {0}),
                ("conn_edge_cut", "networkx.minimum_edge_cut", {(0, 1), (3, 4)}),
                ("conn_st_node_cut", "networkx.algorithms.connectivity.minimum_st_node_cut", {1}),
                ("conn_node_disjoint_paths", "networkx.node_disjoint_paths", [[0, 1, 4]]),
                ("conn_edge_disjoint_paths", "networkx.edge_disjoint_paths", [[0, 2, 4], [0, 1, 2, 4]])):
            with self.subTest(entry=e):
                size, ok = self.networkx(e, patch, wrong)
                self.assertEqual((size, ok), (len(wrong), 0))

    def test_igraph_has_no_cut_of_a_complete_network(self):
        try:
            script = importlib.import_module("connectivity_pyigraph_oracle")
        except ImportError:
            self.skipTest("igraph is not in this environment")
        full = graph(4, list(combinations(range(4), 2)))
        self.assertEqual(script.cell("conn_node_cut", MANIFEST["conn_node_cut"], full), [3, 0])
        bow = graph(5, self.BOWTIE)
        self.assertEqual(script.cell("conn_node_cut", MANIFEST["conn_node_cut"], bow), [1, 1])

    def test_node_and_edge_connectivity_part(self):
        """Equal on every small network of the harness but two_cliques and
        cut_node_multi; 1 and 2 where two triangles share a node."""
        fx = graph(5, self.BOWTIE)
        for script in ("connectivity_definition_oracle", "connectivity_networkx_oracle"):
            self.assertEqual([cell(script, e, fx) for e in ("conn_node", "conn_edge")], [[1], [2]])
            self.assertEqual([cell(script, e, fx) for e in ("conn_local_node", "conn_local_edge")], [[1], [2]])


class Stated(unittest.TestCase):
    """What our script computes from the tool's answer is named in the call, and on the page."""
    SAID = [("conn_node_cut", "networkx", "by our script"), ("conn_node_cut", "pyigraph", "by our script"),
            ("conn_edge_cut", "networkx", "by our script"), ("conn_edge_cut", "pyigraph", "by our script"),
            ("conn_st_node_cut", "networkx", "by our script"), ("conn_st_node_cut", "pyigraph", "our script"),
            ("conn_node_disjoint_paths", "pyigraph", "our script"),
            ("conn_edge_disjoint_paths", "pyigraph", "our script"),
            ("conn_st_edge_cut", "pyigraph", "our script"), ("conn_st_node_cut_networkx", "pyigraph", "our script"),
            ("conn_node_cut", "definition", "stated, not computed"),
            ("conn_edge_cut", "definition", "stated, not computed"),
            ("eig_normalized_laplacian", "networkx", "the matrix alone"),
            ("cx_cfb_raw", "netrankr", "halving"), ("betweenness", "netrankr", "halving"),
            ("information_centrality", "netrankr", "factor n is our script's")]

    def test_the_calls(self):
        for entry, tool, words in self.SAID:
            with self.subTest(entry=entry, tool=tool):
                self.assertIn(words, " ".join(MANIFEST[entry]["oracles"][tool]["call"].split()))

    def test_scipy_gives_distances_and_our_script_the_rest(self):
        calls = {e: " ".join(m["oracles"]["scipy"]["call"].split()) for e, m in MANIFEST.items()
                 if e.startswith("spatial_") and "scipy" in m["oracles"]}
        self.assertGreater(len(calls), 5)
        surface = 0
        for e, call in calls.items():
            with self.subTest(entry=e):
                self.assertIn(" give", call)
                if "surface" in call:
                    surface += 1
                    self.assertIn("our script", call)
        self.assertGreater(surface, 0)

    def test_the_pages_give_the_call_of_the_manifest(self):
        for entry, tool in {(e, t) for e, t, _ in self.SAID} & set(CONVENTIONS):
            with self.subTest(entry=entry, tool=tool):
                call = re.sub(r"\s+", " ", MANIFEST[entry]["oracles"][tool]["call"]).strip()
                self.assertEqual(CONVENTIONS[entry, tool]["call"], call)


class RawValue(unittest.TestCase):
    """Where the definition has no value the script hands over the number the tool gives, and the manifest
    declares it. Before, each script wrote a nan of its own there and the row counted as the tool's agreement."""

    def test_a_node_with_one_neighbour(self):
        path = graph(3, [(0, 1), (1, 2)], weights=[1.0, 3.0])
        self.assertEqual(cell("networkit_oracle", "clustering", path), [0, 0, 0])
        self.assertEqual(cell("graph_theory_pyigraph_oracle", "gt_diversity", path), [1, 1, 1])
        ends = cell("graph_theory_pyigraph_oracle", "gt_diversity_weighted", path)
        self.assertEqual((ends[0], ends[2]), (0, 0))
        for entry, tool in (("clustering", "networkit"), ("clustering", "graphtool"), ("gt_diversity", "pyigraph"),
                            ("network_autocorrelation_geary", "sna")):
            self.assertIn("values", str(MANIFEST[entry]["oracles"][tool]["expect"]), (entry, tool))

    def test_a_factor_of_our_own_is_no_second_source(self):
        """n / k and the division by the pairs are the script's: the side has the definition's lineage."""
        rows = [x.split("\t") for x in (ROOT / "agreement" / "delivers.tsv").read_text().splitlines()]
        says = {(x[0], x[1]): x[2] for x in rows if len(x) == 4}
        for entry in ("cx_bc_sampled", "cx_bc_sampled_raw", "cx_bc_sampled_weighted", "cx_ebc_sampled",
                      "cx_bc_subset_nx_normalized"):
            self.assertEqual(says[entry, "pyigraph"], "steps", entry)
        self.assertEqual(says["cx_bc_subset_nx", "pyigraph"], "value")


if __name__ == "__main__":
    unittest.main()
