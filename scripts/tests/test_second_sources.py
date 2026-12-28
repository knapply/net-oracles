"""The oracle scripts hand down what the tool answered: no factor of ours in a tool's column, a
refusal recorded as a refusal and never as an empty set, nothing written where the tool was not
asked, and a call text that says which number is the tool's and which is ours."""
import glob
import json
import math
import re
import subprocess
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
HARNESS = ROOT / "harness"
GOLDEN = HARNESS / "golden"
for p in (str(HARNESS), str(HARNESS / "oracles")):
    if p not in sys.path:
        sys.path.insert(0, p)
import common  # noqa: E402
import unit  # noqa: E402

try:
    import networkx as nx
    import numpy  # noqa: F401  before any patch of sys.modules, whose end would drop it: it loads once a process
except ImportError:
    nx = None

MANIFEST = {k: v for k, v in common.load_manifest().items() if isinstance(v, dict)}

# Entries where the tool gives a part and this harness makes the number judged from it.
OURS = """cltopk_nodes grpcl_value css_accuracy_central css_accuracy_las_intersection rem_recency_reciprocal
rem_transitive_product rem_cyclic_product rem_shared_out_product rem_shared_in_product
rem_transitive_product_decay ei_index_group ei_index_group_out group_shares gmx_non_backtracking
gmx_non_backtracking_ones gmx_ihara_bass gsp_signless_laplacian rst_edge_freq rst_pair_freq
rst_edge_freq_weighted rst_pair_freq_weighted rst_valid rst_valid_weighted project_first_loops
project_first_product project_second_product project_first_cosine project_second_cosine
project_first_correlation project_second_correlation project_first_covariance
project_second_covariance_loops gen_havel_hakimi gen_kleitman_wang dm_hyper_wiener""".split()


def fixture(name):
    return common.load_fixture(name)


def golden_values(oracle, fx, entry):
    p = GOLDEN / oracle / fx / f"{entry}.csv"
    return [float(x) for line in p.read_text().splitlines()[1:] for x in line.split(",") if x not in ("NA", "")]


class ToolsColumn(unittest.TestCase):
    def test_graph_tool_s_currents_and_walks_get_the_entry_s_graph(self):
        """A stand-in for graph-tool keeps the weights it is given: what each entry says of its input holds, and the
        edge betweenness of a triangle, 4/3 as graph-tool documents it, comes out as the two entries scale it."""
        if nx is None:
            self.skipTest("needs numpy")
        import numpy as np
        seen = {}

        class Graph:
            def __init__(self, directed=False):
                self.directed, self.edges = directed, []

            def add_vertex(self, n):
                self.n = n

            def new_ep(self, kind, vals=None):
                return self

            @property
            def a(self):
                return np.array([e[2] for e in self.edges])

            def add_edge_list(self, edges, eprops):
                self.edges = list(edges)

        def keep(name, answer):
            def f(g, weight=None, **kw):
                seen[name] = (g.edges, weight is not None, kw)
                return answer(g) if callable(answer) else answer
            return f

        def map_of(value, size):
            return lambda g: types.SimpleNamespace(a=np.full(size(g), value))
        gt = types.ModuleType("graph_tool.all")
        gt.openmp_set_num_threads = lambda n: None
        gt.Graph = Graph
        gt.GraphView = lambda g, efilt: g
        gt.label_components = lambda g, directed: (None, [g.n])
        gt.kemeny_constant = keep("kemeny", 1.0)
        gt.kirchhoff_index = keep("kirchhoff", 1.0)
        gt.second_order_centrality = keep("second", map_of(1.0, lambda g: g.n))
        gt.current_flow_betweenness = keep("flow", lambda g: (map_of(1.0, lambda g: g.n)(g),
                                                              map_of(4 / 3, lambda g: len(g.edges))(g)))
        with mock.patch.dict(sys.modules, {"graph_tool": types.ModuleType("graph_tool"), "graph_tool.all": gt}):
            sys.modules.pop("graphtool_centrality_oracle", None)
            import graphtool_centrality_oracle as gc
            sys.modules.pop("graphtool_centrality_oracle", None)

        def graph(n, edges):
            return common.Fixture("t", n, False, True, [], [e[0] for e in edges], [e[1] for e in edges],
                                  [float(e[2]) for e in edges])

        def ask(entry, fx):
            return gc.compute(entry, MANIFEST[entry], fx)
        loop = graph(3, [(0, 1, 2), (1, 2, 4), (2, 2, 6)])
        ask("cx_kemeny_weighted", loop)
        self.assertEqual(seen["kemeny"][0], [(0, 1, 2.0), (1, 2, 4.0), (2, 2, 6.0)])      # the loop whole: the tool's reading
        ask("cx_kemeny", loop)
        self.assertFalse(seen["kemeny"][1])
        ask("cx_effective_resistance_weighted", loop)
        self.assertEqual(seen["kirchhoff"][0], [(0, 1, 0.5), (1, 2, 0.25)])
        # the walk of the simple network: every node's weights add up to 1, a parallel edge and a loop count for nothing
        ask("cx_second_order", graph(4, [(0, 1, 1), (1, 0, 1), (1, 2, 1), (1, 3, 1), (3, 3, 1)]))
        third = 1 / 3
        self.assertEqual(seen["second"][0][:3], [(0, 1, third), (1, 2, third), (1, 3, third)])
        strength = [sum(w for a, b, w in seen["second"][0] if v in (a, b)) for v in range(4)]
        for x in strength:
            self.assertAlmostEqual(x, 1.0, places=15)
        triangle = graph(3, [(0, 1, 1), (1, 2, 1), (0, 2, 1)])
        for entry in ("cx_ecfb", "cx_ecfb_raw"):
            self.assertAlmostEqual(ask(entry, triangle)[0], 2 / 3, places=15)
            self.assertFalse(seen["flow"][2]["norm"])
        self.assertEqual(ask("cx_cfb", triangle), [1.0] * 3)
        self.assertTrue(seen["flow"][2]["norm"])
        ask("cx_cfb_subset", graph(4, [(0, 1, 1), (1, 2, 1), (2, 3, 1)]))
        self.assertEqual((seen["flow"][2]["sources"], seen["flow"][2]["targets"]), ([0, 2], [0, 3]))
        self.assertIsNone(ask("cx_cfb_subset_nx", triangle))
        # an undirected network is asked as one, not as arcs both ways, which would hide F409
        gt.communicability_betweenness = lambda g: seen.update(cbc=(g.directed, g.edges)) or map_of(0.5, lambda g: g.n)(g)
        ask("cx_cbc", triangle)
        self.assertEqual((seen["cbc"][0], [e[:2] for e in seen["cbc"][1]]), (False, [(0, 1), (1, 2), (0, 2)]))
        with self.assertRaises(unit.Declined):
            ask("cx_cfb_weighted", graph(3, [(0, 1, 1), (1, 2, -1)]))

    def test_graph_tool_s_hyper_wiener_index_is_what_it_returned(self):
        """A stand-in for graph-tool returns 7: its column holds 7, and only the published index asks for it."""
        gt = types.ModuleType("graph_tool.all")
        gt.openmp_set_num_threads = lambda n: None
        for f in ("wiener_index", "schultz_index", "gutman_index", "harmonic_diameter"):
            setattr(gt, f, lambda g, weights=None: 1.0)
        gt.hyper_wiener_index = lambda g, weights=None: 7.0
        for visitor in ("BFSVisitor", "DFSVisitor", "DijkstraVisitor"):
            setattr(gt, visitor, type(visitor, (), {}))
        pkg = types.ModuleType("graph_tool")
        pkg.all = gt
        with mock.patch.dict(sys.modules, {"graph_tool": pkg, "graph_tool.all": gt}):
            sys.modules.pop("graphtool_more_oracle", None)
            import graphtool_more_oracle as m
            with mock.patch.object(m, "graph_of", lambda *a, **k: types.SimpleNamespace(ep=types.SimpleNamespace(w=None))):
                got = m.distance_measures({"fn": "dm_index", "index": "hyper_wiener"}, fixture("kite"))
                with self.assertRaises(TypeError):      # graph-tool has no function of NetworkX's reading
                    m.distance_measures({"fn": "dm_index", "index": "hyper_wiener_networkx"}, fixture("kite"))
            sys.modules.pop("graphtool_more_oracle", None)
        self.assertEqual(got, [7.0])
        self.assertIn("graphtool", MANIFEST["dm_hyper_wiener"]["oracles"])

    def test_networkx_s_hyper_wiener_reading_stands_on_networkx_and_its_restatement(self):
        self.assertEqual(set(MANIFEST["dm_hyper_wiener_networkx"]["oracles"]), {"definition", "networkx"})
        self.assertEqual(glob.glob(str(GOLDEN / "graphtool" / "*" / "dm_hyper_wiener_networkx.csv")), [])

    def test_the_call_says_what_is_ours(self):
        for e in OURS:
            calls = [o["call"] for name, o in MANIFEST[e]["oracles"].items() if name not in ("definition", "graphtool")]
            self.assertTrue(calls, e)
            for call in calls:
                self.assertRegex(call, r"\bours\b", e)

    def test_the_pages_repeat_the_call(self):
        """data/conventions.json (the pages' text) says the same of the entries with a part of ours."""
        seen = 0
        for r in json.loads((ROOT / "data" / "conventions.json").read_text()):
            if r["variant"] in OURS and r["tool"] not in ("definition", "graphtool"):
                seen += 1
                self.assertRegex(r["call"], r"\bours\b", (r["variant"], r["tool"]))
        self.assertGreaterEqual(seen, 2)       # most of these entries have no row there; the manifest is their text


@unittest.skipIf(nx is None, "networkx not installed")
class Refusals(unittest.TestCase):
    CENTERS = [f"dm_{x}{w}" for x in ("center", "periphery", "barycenter") for w in ("", "_weighted")]

    def test_networkx_s_exception_is_a_refusal_in_its_words(self):
        m = unit.load_unit(HARNESS / "oracles" / "distance_measures_networkx_oracle.py")
        for e in ("dm_center", "dm_periphery", "dm_barycenter"):
            for fx in ("two_triangles_isolate", "empty"):
                with self.assertRaises(unit.Refused, msg=(e, fx)) as c:
                    m.cell(e, MANIFEST[e], fixture(fx))
                self.assertRegex(str(c.exception), r"^NetworkX\w+: ", (e, fx))
                self.assertTrue(unit.declared_undefined(MANIFEST[e]["oracles"]["networkx"], fixture(fx)), (e, fx))

    def test_no_empty_set_stands_for_a_refusal(self):
        for e in self.CENTERS:
            for p in GOLDEN.glob(f"networkx/*/{e}.csv"):
                self.assertGreater(len(p.read_text().splitlines()), 1, str(p.relative_to(ROOT)))
            self.assertIn("raises", MANIFEST[e]["oracles"]["networkx"]["undefined_reason"], e)

    def test_no_tour_is_a_refusal(self):
        m = unit.load_unit(HARNESS / "oracles" / "approximation_networkx_oracle.py")
        for e in ("ap_nx_anneal", "ap_nx_anneal_valid"):
            with self.assertRaises(unit.Refused, msg=e):
                m.cell(e, MANIFEST[e], fixture("two_triangles_isolate"))


class NotAsked(unittest.TestCase):
    def test_no_answer_of_the_event_packages_without_events(self):
        edgeless = [f for f in common.fixture_names() if not fixture(f).src]
        self.assertIn("single_node", edgeless)
        for tool in ("remstats", "survival"):
            entries = [k for k, v in MANIFEST.items() if tool in (v.get("oracles") or {}) and k.startswith("rem")]
            self.assertTrue(entries, tool)
            for k in entries:
                self.assertIn("edgeless", MANIFEST[k]["oracles"][tool].get("undefined_when", []), (k, tool))
                for f in edgeless:
                    self.assertFalse((GOLDEN / tool / f / f"{k}.csv").exists(), (k, tool, f))


class OnePathEntry(unittest.TestCase):
    """The distance of every pair is one entry per length rule, whose scripts hold the tool's other
    searches to it."""

    def test_no_two_path_entries_ask_the_same(self):
        gone = {"paths_all_pairs", "paths_bidirectional", "paths_astar"}
        left = [k for k, v in MANIFEST.items() if (v.get("params") or {}).get("fn") in gone]
        self.assertEqual(left, [])

    @unittest.skipIf(nx is None, "networkx not installed")
    def test_another_matrix_of_another_search_stops_the_cell(self):
        m = unit.load_unit(HARNESS / "oracles" / "paths_networkx_oracle.py")
        for e, search in (("paths_sssp_unweighted", "all_pairs_shortest_path_length"),
                          ("paths_sssp_unweighted", "bidirectional_shortest_path"),
                          ("paths_sssp_unweighted", "astar_path_length"),
                          ("paths_sssp_weighted", "all_pairs_dijkstra_path_length"),
                          ("paths_sssp_weighted", "bidirectional_dijkstra"),
                          ("paths_sssp_weighted", "floyd_warshall"),
                          ("paths_sssp_weighted", "astar_path_length")):
            fx = fixture("twomode_weighted")
            good = m.cell(e, MANIFEST[e], fx)
            self.assertEqual(len(good), fx.n)
            true = getattr(nx, search)

            def wrong(*a, true=true, search=search, **k):
                r = true(*a, **k)
                if search.startswith("all_pairs"):
                    return {s: {t: d + (s == 0 and t == 1) for t, d in x.items()} for s, x in dict(r).items()}
                if search == "floyd_warshall":
                    return {s: {t: d + (s == 0 and t == 1) for t, d in x.items()} for s, x in r.items()}
                if search == "bidirectional_shortest_path":
                    return [*r, r[-1]]
                if search == "bidirectional_dijkstra":
                    return r[0] + 1, r[1]
                return r + 1
            with mock.patch.object(nx, search, wrong), self.assertRaisesRegex(AssertionError, "for the distance from"):
                m.cell(e, MANIFEST[e], fx)


class Steps(unittest.TestCase):
    def test_the_hits_call_states_the_scale_and_the_sign(self):
        n = 0
        for k, v in MANIFEST.items():
            call = ((v.get("oracles") or {}).get("sknetwork") or {}).get("call", "")
            if "HITS(" in call:
                n += 1
                self.assertIn("ours: scaled to sum 1, which also turns a negated vector", call, k)
        self.assertEqual(n, 2)

    @unittest.skipIf(nx is None, "networkx not installed")
    def test_parallel_two_mode_edges_add(self):
        m = unit.load_unit(HARNESS / "oracles" / "twomode_networkx_oracle.py")
        fx = types.SimpleNamespace(n=3, src=[0, 0, 1], tgt=[2, 2, 2], weights=[2.0, 3.0, 4.0], weighted=True)
        g = m.weighted_graph(fx)
        self.assertEqual(g[0][2]["weight"], 5.0)
        self.assertEqual(m.product_weight(g, 0, 1), 20.0)

    def test_panther_s_tolerance_is_five_standard_errors_and_below_every_value(self):
        spec = MANIFEST["panther"]
        eps = spec["params"]["eps"]
        paths = int(0.5 / eps ** 2 * (math.log2(math.comb(5, 2)) + 1 + math.log(10)))
        for oracle, draws in (("definition", 1), ("networkx", 2)):
            t = spec["oracles"][oracle].get("tolerance", spec["tolerance"])
            # 5 sqrt(p / R) <= abs + rel p for every p in [0, 1]
            self.assertGreaterEqual(4 * t["abs"] * t["rel"], 25 * draws / paths, oracle)
            judged = 0
            for p in GOLDEN.glob(f"{oracle}/*/panther.csv"):
                for x in golden_values(oracle, p.parent.name, "panther"):
                    if x > 0:
                        judged += 1
                        self.assertLess(t["abs"] + t["rel"] * x, x, (oracle, p.parent.name))
            if oracle == "definition":
                self.assertGreater(judged, 100)


@unittest.skipIf(nx is None, "networkx not installed")
class Realizations(unittest.TestCase):
    def test_both_sources_meet_the_property_and_the_check_sees_a_fault(self):
        from derived import generators_ext as D
        for e in ("gen_havel_hakimi", "gen_kleitman_wang"):
            for script in ("definition", "networkx"):
                m = unit.load_unit(HARNESS / "oracles" / f"generators_ext_{script}_oracle.py")
                self.assertEqual(set(m.cell(e, MANIFEST[e], fixture("pair"))), {(1, 1)}, (e, script))
        check = D.realization_checks
        self.assertEqual(check([2, 2, 2], 3, [(0, 1), (1, 2), (0, 2)], False), (1, 1))
        self.assertEqual(check([2, 2, 2], 3, [(0, 1), (1, 2)], False), (0, 1))
        self.assertEqual(check([2, 2], 2, [(0, 1), (1, 0)], False), (1, 0))
        self.assertEqual(check(([1, 1], [1, 1]), 2, [(0, 1), (1, 0)], True), (1, 1))
        self.assertEqual(check(([0, 1], [1, 0]), 2, [(1, 0)], True), (0, 1))
        self.assertEqual(check([0, 0], 2, [(0, 5)], False), (0, 0))


class RScript(unittest.TestCase):
    def test_r_rem_declines_an_empty_stream(self):
        text = (HARNESS / "oracles" / "r_rem.R").read_text()
        self.assertGreaterEqual(len(re.findall(r'decline\("no events', text)), 1)
        try:
            subprocess.run(["Rscript", "-e", f'invisible(parse("{HARNESS}/oracles/r_rem.R"))'], check=True,
                           capture_output=True, timeout=120)
        except FileNotFoundError:
            pass


if __name__ == "__main__":
    unittest.main()
