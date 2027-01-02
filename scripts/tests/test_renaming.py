"""How an answer follows a renaming of the nodes, as scripts/renaming.py measures it for runner/catalog/renaming.tsv."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT)]
import renaming  # noqa: E402
from runner import renamed  # noqa: E402

# the ties 0 - 1, 2 - 1, 2 - 3; node i becomes the i-th of the list, and the new file has the old rows 2, 0, 1
WAY = renamed.Renaming([2, 0, 3, 1], [2, 0, 1], [(0, 1), (2, 1), (2, 3)], False)


class Measured(unittest.TestCase):
    def test_a_kind_holds_on_every_network_and_is_seen_on_one(self):
        self.assertEqual(renaming.kind_of([{"node"}, {"node", "graph"}]), "node")
        self.assertEqual(renaming.kind_of([{"node"}, set()]), None)                     # a tie settled by number
        self.assertEqual(renaming.kind_of([{"node", "graph"}, {"graph"}]), "graph")
        self.assertEqual(renaming.kind_of([set(renamed.KINDS)] * 2), None)              # no value anywhere says nothing
        self.assertEqual(renaming.kind_of([]), None)

    def test_a_vector_that_follows_and_one_that_does_not(self):
        tol = {"abs": 0.0, "rel": 0.0}
        self.assertEqual(renaming.follows([1.5, 2.5, 3.5, 4.5], [2.5, 4.5, 1.5, 3.5], "values", tol, WAY), {"node"})
        self.assertEqual(renaming.follows([1.5, 2.5, 3.5, 4.5], [1.5, 2.5, 3.5, 4.5], "values", tol, WAY), {"graph"})
        self.assertEqual(renaming.follows([4.5], [5.5], "values", tol, WAY), set())

    def test_a_bound_beside_light_values_tells_the_kinds_apart(self):
        """Values of 1e-11 that go with the weights: at the bound as it is written, 1e-9, they follow every kind."""
        was, now = [1.5e-11, 2.5e-11, 3.5e-11, 4.5e-11], [2.5e-11, 4.5e-11, 1.5e-11, 3.5e-11]
        spec = {"tolerance": {"abs": 1e-9, "rel": 1e-9}, "oracles": {"definition": {}}}
        kinds = lambda s, b: renaming.follows(was, b, "values", renaming.tolerance(s, was, []), WAY)
        self.assertEqual(renaming.tolerance(spec, was, [])["abs"], 1e-9)
        self.assertIn("graph", kinds(spec, now))                                        # the plant
        self.assertEqual(kinds({**spec, "scaled": 1}, now), {"node"})
        self.assertEqual(kinds({**spec, "scaled": 1}, was), {"graph"})
        wider = {**spec, "scaled": 1, "oracles": {"definition": {"tolerance": {"abs": 1e-6, "rel": 0}}}}
        self.assertAlmostEqual(renaming.tolerance(wider, was, [])["abs"] / 4.5e-17, 1)
        self.assertEqual(renaming.tolerance(wider, [5.0], [])["abs"], 1e-6)             # heavy values widen nothing

    def test_the_mode_of_a_node_moves_with_the_node(self):
        import json
        import tempfile
        src = ROOT / "harness" / "fixtures" / "twomode_split"
        was = json.loads((src / "meta.json").read_text())["type"]
        with tempfile.TemporaryDirectory() as tmp:
            way = renaming.rename_network(src, Path(tmp) / "x", "1")
            now = json.loads((Path(tmp) / "x" / "meta.json").read_text())["type"]
        self.assertNotEqual(now, was)                                                   # or this renaming shows nothing
        self.assertEqual([now[way.perm[i]] for i in range(len(was))], was)


class StartsAtTheFirstNode(unittest.TestCase):
    def test_a_walk_that_starts_at_node_0_is_not_asked_again(self):
        """rws_nodes_weighted holds min(5, what node 0 reaches): one tie 0 - 1 among four nodes gives [1, 2], and the same
        network with the tie called 1 - 3 gives [1, 1]. The first list, from two renamings of fifteen networks, had the
        entry as one that stays the same: the probe leaves it out by name."""
        import importlib.util
        from types import SimpleNamespace
        from runner import verify
        sys.path.insert(0, str(ROOT / "harness"))
        at = ROOT / "harness" / "oracles" / "random_walks_definition_oracle.py"
        spec = importlib.util.spec_from_file_location(at.stem, at)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        params = {"fn": "random_walk_sampling", "stat": "nodes", "weighted": True}
        net = lambda a, b: SimpleNamespace(n=4, directed=False, weighted=True, src=[a], tgt=[b], weights=[0.5])
        self.assertEqual(mod.compute(net(0, 1), params), [1, 2])
        self.assertEqual(mod.compute(net(1, 3), params), [1, 1])
        rules = verify.load_relabel()
        for entry in ("rws_nodes", "rws_nodes_weighted"):
            self.assertTrue(entry not in rules["kinds"] or entry in rules["excluded_entries"], entry)


class SettlesATieByNumber(unittest.TestCase):
    def test_the_value_of_a_greedy_group_is_not_asked_again(self):
        """grpcl_value is the closeness of a group of three grown node by node, the lowest number first among equals. A tree of eight nodes
        gives 5/6 and, renamed, 1. Two renamings of each network had not shown it, and a right answer failed the probe."""
        import importlib.util
        from types import SimpleNamespace
        from runner import verify
        sys.path.insert(0, str(ROOT / "harness"))
        at = ROOT / "harness" / "oracles" / "approx_centrality_definition_oracle.py"
        spec = importlib.util.spec_from_file_location(at.stem, at)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)

        def value(ties):
            net = SimpleNamespace(n=8, directed=False, weighted=False, src=[a for a, _ in ties], tgt=[b for _, b in ties], weights=None)
            return mod.compute(net, "grpcl_value", {"fn": "group_closeness", "stat": "value"})[0]
        tree, perm = [(1, 0), (1, 2), (1, 4), (0, 5), (2, 3), (5, 6), (6, 7)], [1, 0, 2, 3, 4, 7, 5, 6]
        self.assertAlmostEqual(value(tree), 5 / 6)
        self.assertAlmostEqual(value([(perm[a], perm[b]) for a, b in tree]), 1.0)
        rules = verify.load_relabel()
        for entry in ("grpcl_value", "nxs_find_cycle_check_none_source"):       # the second starts at node n // 2
            self.assertTrue(entry not in rules["kinds"] or entry in rules["excluded_entries"], entry)


class ReadsTheOrderOfTheRows(unittest.TestCase):
    def test_a_reading_that_counts_the_first_loop_once_is_not_asked_again(self):
        """gm_adjacency_weighted_as_rustworkx on cut_node_multi, whose node 2 has the loops 4 and 1 in its rows 2 and 6: 4 + 2 * 1 = 6
        on the diagonal as the rows stand and 1 + 2 * 4 = 9 with the two rows exchanged. The probe writes the rows in another
        order, and neither renaming of the measurement had moved the one loop before the other."""
        import warnings
        from dataclasses import replace
        from runner import verify
        sys.path[:0] = [str(ROOT / "harness"), str(ROOT / "harness" / "oracles")]
        import common
        import readings_definition_oracle as readings
        import unit
        entry = "gm_adjacency_weighted_as_rustworkx"
        spec = common.load_manifest()[entry]
        fx = common.load_fixture("cut_node_multi")
        self.assertEqual([(a, b, w) for a, b, w in zip(fx.src, fx.tgt, fx.weights) if a == b], [(2, 2, 4.0), (2, 2, 1.0)])
        rows = list(range(len(fx.src)))
        rows[2], rows[6] = 6, 2
        other = replace(fx, src=[fx.src[i] for i in rows], tgt=[fx.tgt[i] for i in rows], weights=[fx.weights[i] for i in rows])
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            at = [[x for row in unit.answer(readings, entry, spec, g) for x in (row if isinstance(row, (tuple, list)) else (row,))][2 * fx.n + 2]
                  for g in (fx, other)]
        self.assertEqual(at, [6.0, 9.0])
        rules = verify.load_relabel()
        self.assertTrue(entry not in rules["kinds"] or entry in rules["excluded_entries"])


class NoValueUnderAnotherNumbering(unittest.TestCase):
    def test_a_deviance_that_waits_for_the_whole_model_is_not_asked_again(self):
        """lr_qap_null reads the ties alone, and both reference scripts give it only where the whole model, whose covariates
        are made from the numbers of the nodes, has a maximum. cut_node_multi has one as it stands and none with node i
        called 2, 1, 3, 4, 0, 5: the probe would have asked for a value there that neither script gives."""
        from dataclasses import replace
        from runner import verify
        sys.path[:0] = [str(ROOT / "harness"), str(ROOT / "harness" / "oracles")]
        import common
        import inference_definition_oracle as inference
        import unit
        fx = common.load_fixture("cut_node_multi")
        perm = [2, 1, 3, 4, 0, 5]
        other = replace(fx, src=[perm[a] for a in fx.src], tgt=[perm[a] for a in fx.tgt])
        e = {"fn": "lr_qap", "method": "dsp", "reps": 0, "seed": 1, "part": "null_deviance"}
        self.assertEqual(len(inference.compute(fx, e)), 1)
        with self.assertRaisesRegex(unit.Declined, "no maximum"):
            inference.compute(other, e)
        rules = verify.load_relabel()
        self.assertTrue("lr_qap_null" not in rules["kinds"] or "lr_qap_null" in rules["excluded_entries"])


class DrawsInTheOrderOfTheNodes(unittest.TestCase):
    def test_a_seeded_swap_that_meets_two_loops_is_not_asked_again(self):
        """NetworkX's double_edge_swap draws its nodes in their order, and where two of them are self-loops it makes one
        edge of the two: on multi_loops_und the ten swaps keep the degrees and the 52 edges as the fixture stands, and
        lose an edge under another numbering. The reading gives both, as NetworkX does."""
        from dataclasses import replace
        from runner import verify
        import yaml
        sys.path[:0] = [str(ROOT / "harness"), str(ROOT / "harness" / "oracles")]
        import common
        import readings_definition_oracle as readings
        spec = yaml.safe_load((ROOT / "harness" / "manifest" / "readings.yaml").read_text())["swap_double_as_networkx"]
        fx = common.load_fixture("multi_loops_und")
        perm = [14, 15, 12, 10, 7, 6, 4, 1, 18, 2, 9, 0, 8, 17, 16, 3, 11, 13, 5, 19]
        other = replace(fx, src=[perm[a] for a in fx.src], tgt=[perm[a] for a in fx.tgt])
        self.assertEqual(readings.cell("swap_double_as_networkx", spec, fx), [(1, 1, 52)])
        self.assertEqual(readings.cell("swap_double_as_networkx", spec, other), [(0, 1, 51)])
        rules = verify.load_relabel()
        self.assertTrue("swap_double_as_networkx" not in rules["kinds"]
                        or "swap_double_as_networkx" in rules["excluded_entries"])
        # the connected swap: a path of four with a loop at each end, and each node called by the next number
        spec = yaml.safe_load((ROOT / "harness" / "manifest" / "readings.yaml").read_text())["swap_connected_as_networkx"]
        path, loops = replace(fx, n=4, src=[0, 1, 2, 0, 3], tgt=[1, 2, 3, 0, 3]), replace(fx, n=4, src=[1, 2, 3, 1, 0], tgt=[2, 3, 0, 1, 0])
        self.assertEqual(readings.cell("swap_connected_as_networkx", spec, path), [(0, 1, 4)])
        self.assertEqual(readings.cell("swap_connected_as_networkx", spec, loops), [(1, 1, 5)])
        self.assertTrue("swap_connected_as_networkx" not in rules["kinds"]
                        or "swap_connected_as_networkx" in rules["excluded_entries"])


if __name__ == "__main__":
    unittest.main()
