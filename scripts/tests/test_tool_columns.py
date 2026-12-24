"""A tool's column holds what the tool returned, and nothing for a case that was not run; what we say about
our own files is held to those files (scripts/file_facts.py, scripts/edge_agreements.py)."""
import csv
import importlib
import json
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent.parent
for p in (ROOT / "scripts", ROOT / "harness", ROOT / "harness" / "oracles"):
    sys.path.insert(0, str(p))
import agreement  # noqa: E402
import check_manifest  # noqa: E402
import common  # noqa: E402
import edge_agreements as edges  # noqa: E402
import file_facts  # noqa: E402
import unit  # noqa: E402

MANIFEST = common.load_manifest()


def golden(side, network, entry):
    return common.read_golden(common.GOLDEN / side / network / f"{entry}.csv")


class NetworkXColumns(unittest.TestCase):
    """The scripts call NetworkX, and write nothing where it raises or was not asked."""

    def setUp(self):
        try:
            import networkx  # noqa: F401
        except ImportError:
            self.skipTest("networkx is not installed")

    def cell(self, module, entry, network):
        fx = common.load_fixture(network)
        return importlib.import_module(module).cell(entry, MANIFEST[entry], fx)

    def test_the_weighted_mixing_expansion_is_networkx_s_own(self):
        import networkx as nx
        import cut_measures_networkx_oracle as o
        fx = common.load_fixture("les_miserables")
        with mock.patch.object(o.nx, "mixing_expansion", wraps=nx.mixing_expansion) as called:
            got = o.cell("mixing_expansion_weighted", MANIFEST["mixing_expansion_weighted"], fx)
        self.assertEqual(called.call_count, 1)
        cut = golden("definition", "les_miserables", "cut_measures_weighted")[0]
        self.assertAlmostEqual(got[0], cut / (2 * len(fx.src)), places=14)
        self.assertGreater(got[0], 0.5)

    def test_a_quotient_networkx_cannot_form_has_no_value(self):
        for g in ("empty", "pair", "single_node"):
            for e in ("cut_measures", "cut_measures_overlap"):
                with self.assertRaises(unit.Refused, msg=(g, e)):
                    self.cell("cut_measures_networkx_oracle", e, g)
                self.assertIsNone(golden("networkx", g, e))

    def test_transitivity_without_two_paths_is_networkx_s_zero(self):
        self.assertEqual(self.cell("groups_networkx_oracle", "small_world_observed", "pair")[0], 0)

    def test_the_paths_of_one_node_are_asked_for(self):
        for m in ("construct_networkx_oracle", "construct_definition_oracle"):
            self.assertEqual([list(x) for x in self.cell(m, "paths_simple_cutoff4", "single_node")], [[0]], m)

    def test_no_drawing_is_made_up_for_two_nodes(self):
        with self.assertRaises(unit.Refused):
            self.cell("planarity_networkx_oracle", "pl_layout_valid", "pair")


class Declared(unittest.TestCase):
    def test_not_run_is_no_measure_without_a_value(self):
        """The larger networks of the enumerations, listed: planted, one line of the list gone."""
        from runner import verify
        listed = verify.load_not_computed()
        self.assertEqual(check_manifest.not_computed_missing(MANIFEST, listed), [])
        k = ("nxs_recursive_cycles", "networkx")
        short = {**listed, k: listed[k] - {"karate", "gnp_dir_dense"}}
        self.assertEqual(len(check_manifest.not_computed_missing(MANIFEST, short)), 1)

    def test_graphtool_s_script_computes_every_output_it_is_said_to_have_written(self):
        """`empty` of the block-model lengths: the script returned nothing there while its files stayed."""
        gt = types.ModuleType("graph_tool.all")
        gt.__version__ = "0"
        with mock.patch.dict(sys.modules, {"graph_tool": types.ModuleType("graph_tool"), "graph_tool.all": gt}):
            sys.modules["graph_tool"].all = gt
            sys.modules.pop("graphtool_oracle", None)
            o = importlib.import_module("graphtool_oracle")
        self.addCleanup(sys.modules.pop, "graphtool_oracle", None)
        seen = 0
        with mock.patch.object(o, "pieces", lambda fx, labels, dc: [0.0] * 5):
            for e, spec in MANIFEST.items():
                if spec["params"].get("fn") not in ("sbm_description_length", "sbm_move_delta"):
                    continue
                for d in sorted((common.GOLDEN / "graphtool").iterdir()):
                    if (d / f"{e}.csv").exists():
                        seen += 1
                        self.assertIsNotNone(o.compute(e, spec, common.load_fixture(d.name)), (d.name, e))
        self.assertGreater(seen, 100)


class AboutOurFiles(unittest.TestCase):
    def test_every_sentence_about_our_files_is_true_today(self):
        self.assertEqual(file_facts.check(), [])

    def test_the_sentence_that_two_files_are_identical_is_caught(self):
        """The reason lr_qap/sna carried while its files differed on 33 networks."""
        old = ("sna's netlogit gives for nullhyp = 'qapy' exactly the p-values it gives for 'qapspp' with the same "
               "seed (the golden files of lr_qap_y_p and lr_qap_p are identical), so it reports no test.")
        said = file_facts.statements([("reason lr_qap/sna", old)], MANIFEST)
        self.assertEqual(len(said), 1)
        names = common.fixture_names()
        self.assertIn("does not test", file_facts.problems(MANIFEST, said, [], common.GOLDEN, names)[0])
        fact = {"where": "reason lr_qap/sna", "says": "are identical", "a": "sna/lr_qap_y_p", "b": "sna/lr_qap_p",
                "entries": ["lr_qap_p"], "relation": "same"}
        self.assertIn("show otherwise", file_facts.problems(MANIFEST, said, [fact], common.GOLDEN, names)[0])

    def test_a_fact_without_its_sentence_fails(self):
        fact = {"where": "finding F1", "says": "x", "elsewhere": "y"}
        self.assertEqual(len(file_facts.problems(MANIFEST, [], [fact], common.GOLDEN, [])), 1)

    def test_a_kept_reason_takes_what_the_lane_knows(self):
        old = [{"variant": "a", "outcome": "differs", "reason": "taken back", "relation": "r",
                "tolerance": {"abs": 1, "rel": 0}, "differs_inputs": {"tags": [], "named": ["x", "y"]}},
               {"variant": "gone", "outcome": "differs", "reason": "s", "tolerance": {"abs": 0, "rel": 0}},
               {"variant": "n", "outcome": "no-value", "reason": "t", "tolerance": {"abs": 0, "rel": 0}}]
        lane = [{"variant": "a", "outcome": "differs", "reason": "of the manifest",
                 "tolerance": {"abs": 0, "rel": 0}, "differs_inputs": {"tags": [], "named": ["x"]}}]
        got = agreement.refreshed(old, lane)
        self.assertEqual([v["variant"] for v in got], ["a", "n"])
        self.assertEqual(got[0], dict(lane[0], relation="r"))

    def test_the_reasons_are_those_of_the_tree(self):
        e, o = "transitivity", "networkit"
        pack = {e: {"oracles": {o: {"call": "c", "reason": "old", "undefined_reason": "old"}}},
                "only_in_the_pack": {"oracles": {o: {"reason": "kept"}}}}
        got = agreement.current_manifest(pack)
        self.assertEqual({k: got[e]["oracles"][o].get(k) for k in ("reason", "undefined_reason")},
                         {k: MANIFEST[e]["oracles"][o].get(k) for k in ("reason", "undefined_reason")})
        self.assertEqual(got["only_in_the_pack"]["oracles"][o]["reason"], "kept")

    def test_the_variants_of_a_reason_name_networks_of_their_row(self):
        """A record's variants and its networks come from one judgement."""
        for r in json.loads((ROOT / "data" / "reasons.json").read_text()):
            b = r.get("beside") or r
            if b["state"] != "checked-convention":
                continue
            named = {g for v in b["variants"] if v["outcome"] == "differs" for g in v["differs_inputs"]["named"]}
            self.assertEqual(named, set(b["inputs"]["differs"]["named"]), (r["measure"], r["tool"]))


class EdgeCases(unittest.TestCase):
    def test_the_statements_are_those_of_the_outputs(self):
        self.assertEqual(edges.stale(), [])

    def test_only_compared_networks_are_named(self):
        """nxs_recursive_cycles runs on directed networks of at most twelve nodes: neither multigraph."""
        seen, differ = edges.compared(["nxs_recursive_cycles"], "networkx", ["multi_loops_und", "multi_loops_dir"],
                                      MANIFEST, common.GOLDEN)
        self.assertEqual((seen, differ), ([], {}))
        self.assertEqual(edges.statement(seen, differ)["status"], "not_recorded")

    def test_a_declared_difference_is_no_agreement(self):
        seen, differ = edges.compared(["mixing_expansion_weighted"], "networkx", ["weighted_und", "uniform_weights"],
                                      MANIFEST, common.GOLDEN)
        self.assertEqual(seen, ["weighted_und", "uniform_weights"])
        self.assertIn("weighted_und", differ)

    def test_an_output_on_one_side_alone_is_no_comparison(self):
        spec = {"e": {"oracles": {"t": {}, "definition": {}}}}
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "t" / "karate"
            p.mkdir(parents=True)
            with open(p / "e.csv", "w", newline="") as f:
                csv.writer(f).writerows([["value"], [1]])
            self.assertEqual(edges.compared(["e"], "t", ["karate"], spec, Path(d)), ([], {}))


if __name__ == "__main__":
    unittest.main()
