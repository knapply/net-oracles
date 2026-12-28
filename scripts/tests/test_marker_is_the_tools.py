"""A value in a tool's reference output is the tool's: a script writes nothing for a case it did not
run, and what the entry and the page say of the call is what the script does.

    python3 -m unittest discover -s scripts/tests -p 'test_marker_is_the_tools.py'
"""
import importlib
import importlib.util
import math
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "harness"), str(ROOT / "harness" / "oracles")]
import common  # noqa: E402
import unit  # noqa: E402
from runner import cells  # noqa: E402

MANIFEST = common.load_manifest()


def have(*names):
    return all(importlib.util.find_spec(n) for n in names)


def cell(module, entry, fixture):
    return importlib.import_module(module).cell(entry, MANIFEST[entry], common.load_fixture(fixture))


def text(entry, oracle, key="call"):
    return " ".join((MANIFEST[entry]["oracles"][oracle].get(key) or "").split())


@unittest.skipUnless(have("networkx", "numpy"), "needs networkx")
class NetworkX(unittest.TestCase):
    # entry, script, a network on which the reference output is NA, the NetworkX function that says so
    ASKED = [
        ("gm_aperiodic", "graph_matrices_networkx_oracle", "real_small_borders_africa", "is_aperiodic"),
        ("fluid_groups", "communities_networkx_oracle", "two_triangles_isolate", "community.asyn_fluidc"),
        ("nx_seeded_labels_valid", "community_nx_networkx_oracle", "two_triangles_isolate", "community.asyn_fluidc"),
        ("nx_lukes_partitioning", "community_nx_networkx_oracle", "karate", "community.lukes_partitioning"),
        ("gt_tsp_nn_tour", "graph_theory_networkx_oracle", "two_triangles_isolate", "approximation.greedy_tsp"),
        ("gt_tsp_christofides_tour", "graph_theory_networkx_oracle", "two_triangles_isolate", "approximation.christofides"),
        ("flow_min_node_cut_weighted", "flow_networkx_oracle", "real_weights_und", "minimum_cut_value"),
    ]

    def test_na_is_written_after_networkx_has_answered(self):
        import networkx as nx
        for entry, module, fixture, name in self.ASKED:
            with self.subTest(entry):
                *path, f = name.split(".")
                owner = nx
                for p in path:
                    owner = getattr(owner, p)
                with mock.patch.object(owner, f, wraps=getattr(owner, f)) as called:
                    out = cell(module, entry, fixture)
                self.assertTrue(called.called, f"{name} is never called")
                last = out[-1]
                self.assertTrue(cells.is_na(last[-1] if isinstance(last, (list, tuple)) else last), out)

    # entry, script, a network for which there is nothing to ask the tool
    REFUSED = [
        ("gm_bethe_hessian", "graph_matrices_networkx_oracle", "single_node"),
        ("gt_tsp_nn_tour", "graph_theory_networkx_oracle", "single_node"),
        ("gt_tsp_christofides_tour", "graph_theory_networkx_oracle", "pair"),
        ("flow_min_node_cut", "flow_networkx_oracle", "complete6"),
    ]

    def test_a_case_that_is_not_run_is_refused_and_declared(self):
        for entry, module, fixture in self.REFUSED:
            with self.subTest(entry):
                spec = MANIFEST[entry]["oracles"]["networkx"]
                self.assertTrue(unit.declared_undefined(spec, common.load_fixture(fixture)))
                self.assertFalse((ROOT / "harness/golden/networkx" / fixture / f"{entry}.csv").exists())
                try:
                    self.assertIsNone(cell(module, entry, fixture))
                except unit.Refused:
                    pass

    def test_steiner_scripts_take_the_domain_from_the_manifest(self):
        """One list of the networks without a single answer, in the manifest, and not the oracle's."""
        for name in ("steiner_networkx_oracle.py", "rustworkx_oracle.py"):
            self.assertNotIn("unusable", (ROOT / "harness/oracles" / name).read_text(), name)


@unittest.skipUnless(have("igraph"), "needs python-igraph")
class Igraph(unittest.TestCase):
    def test_nan_stays_nan(self):
        for fixture in ("empty", "single_node"):
            out = cell("communities_pyigraph_oracle", "optimal_modularity_resolution", fixture)
            self.assertTrue(len(out) == 1 and math.isnan(out[0]), out)
            for oracle in ("definition", "pyigraph"):
                p = ROOT / "harness/golden" / oracle / fixture / "optimal_modularity_resolution.csv"
                self.assertEqual(p.read_text(), "value\nnan\n")

    def test_the_flow_says_that_no_nodes_separate_the_terminals(self):
        import igraph
        calls, flow = [], igraph.Graph.maxflow_value

        def counted(g, *args, **kwargs):
            calls.append(args)
            return flow(g, *args, **kwargs)
        with mock.patch.object(igraph.Graph, "maxflow_value", counted):
            out = cell("flow_pyigraph_oracle", "flow_min_node_cut", "complete6")
        self.assertTrue(calls)
        self.assertTrue(cells.is_na(out[0]), out)


class NetworKit(unittest.TestCase):
    ONE_NODE = ("closeness_normalized", "closeness_in", "closeness_all", "closeness_weighted")

    @unittest.skipUnless(have("networkit"), "needs networkit")
    def test_one_node_is_networkits_answer(self):
        import networkit as nk
        with mock.patch.object(nk.centrality, "Closeness", wraps=nk.centrality.Closeness) as called:
            self.assertEqual(cell("networkit_oracle", "closeness_normalized", "single_node"), [0.0])
        self.assertTrue(called.called)
        for fixture, n in (("single_node", 1), ("pair", 2)):
            out = cell("networkit_oracle", "betweenness_normalized", fixture)
            self.assertTrue(len(out) == n and all(math.isnan(x) for x in out), out)

    def test_no_text_calls_one_node_refused(self):
        """NetworKit 11.3 gives a single node the closeness 0; the texts said that it refuses it."""
        for entry in self.ONE_NODE:
            b = MANIFEST[entry]["oracles"]["networkit"]
            self.assertNotIn("one_node", b["undefined_when"], entry)
            self.assertIn("one_node", b["differs_when"], entry)
            self.assertEqual(b["expect"], [{"values": [0]}], entry)
            self.assertNotIn("a single node has no distances", text(entry, "networkit", "undefined_reason"), entry)
        self.assertIn("divided by n - 1 = 0", text("closeness", "networkit", "undefined_reason"))


class FlowCheck(unittest.TestCase):
    """The 1 of the max-flow entries is a check of the tool's own edge flows (derived/flow_check.py)."""

    def test_what_is_no_flow(self):
        from derived.flow_check import is_flow
        path = lambda f, g, directed=True: [(0, 1, 2.0, f, directed), (1, 2, 1.0, g, directed)]  # noqa: E731
        self.assertTrue(is_flow(3, path(1.0, 1.0), [0], [2], 1.0))
        self.assertFalse(is_flow(3, path(1.0, 1.0), [0], [2], 2.0))         # another value
        self.assertFalse(is_flow(3, path(2.0, 1.0), [0], [2], 2.0))         # lost at node 1
        self.assertFalse(is_flow(3, path(2.0, 2.0), [0], [2], 2.0))         # over a capacity
        self.assertFalse(is_flow(3, path(-1.0, -1.0), [0], [2], -1.0))      # against the arcs
        self.assertTrue(is_flow(3, path(-1.0, -1.0, False), [0], [2], -1.0))

    @unittest.skipUnless(have("networkx"), "needs networkx")
    def test_a_wrong_flow_of_networkx_is_seen(self):
        import networkx as nx
        right = nx.maximum_flow

        def wrong(*args, **kwargs):
            value, flow = right(*args, **kwargs)
            return value, {u: {v: 0 for v in row} for u, row in flow.items()}
        self.assertEqual(cell("flow_networkx_oracle", "flow_max_flow_valid", "karate")[1], 1.0)
        with mock.patch.object(nx, "maximum_flow", wrong):
            self.assertEqual(cell("flow_networkx_oracle", "flow_max_flow_valid", "karate")[1], 0.0)

    @unittest.skipUnless(have("igraph"), "needs python-igraph")
    def test_igraphs_flows_are_read(self):
        with mock.patch.object(importlib.import_module("flow_pyigraph_oracle"), "is_flow", return_value=False):
            self.assertEqual(cell("flow_pyigraph_oracle", "flow_max_flow_valid", "karate")[1], 0.0)


class Texts(unittest.TestCase):
    def test_automorphisms_name_the_program_that_is_run(self):
        """The order and the generators are nauty's; no other program is run."""
        seen = 0
        for entry, spec in MANIFEST.items():
            for oracle, b in spec["oracles"].items():
                said = " ".join(str((b or {}).get(k) or "") for k in ("call", "reason", "note", "undefined_reason"))
                if oracle == "nauty" or entry.startswith("automorphism"):
                    seen += oracle == "nauty"
                    self.assertNotIn("sympy", said.lower(), f"{entry}: {oracle}")
        self.assertGreater(seen, 0)

    def test_lengths_from_strengths_leave_out_an_edge_of_weight_0(self):
        """The oracle passes 1 / w; an edge of weight 0 has no such length and is left out."""
        for entry in ("betweenness_weighted_strength", "edge_betweenness_weighted_strength",
                      "harmonic_weighted_strength", "mean_distance_weighted_strength",
                      "diameter_weighted_strength", "eccentricity_weighted_strength", "dm_wiener_strength"):
            self.assertRegex(text(entry, "networkx"), r"weight 0 is left out", entry)

    def test_eon_calls_state_the_generator_and_the_finding(self):
        calls = [(e, " ".join(b["call"].split())) for e, s in MANIFEST.items()
                 for o, b in s["oracles"].items() if o == "eon"]
        self.assertTrue(calls)
        self.assertTrue(any("F300" in c for _e, c in calls))
        for e, c in calls:
            self.assertRegex(c, r"rng|generator", e)


if __name__ == "__main__":
    unittest.main()
