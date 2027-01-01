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


class StartsAtTheFirstNode(unittest.TestCase):
    def test_a_walk_that_starts_at_node_0_is_not_asked_again(self):
        """rws_nodes_weighted holds min(5, what node 0 reaches): one tie 0 - 1 among four nodes gives [1, 2], and the same
        network with the tie called 1 - 3 gives [1, 1]. No renaming of the fifteen networks showed it, so the list has the
        entry as one that stays the same, and the probe has to leave it out by name."""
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


if __name__ == "__main__":
    unittest.main()
