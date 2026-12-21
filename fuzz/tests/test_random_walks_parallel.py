"""The NetworkX random-walk oracle reads parallel weighted edges as the multigraph walk does.

A walker on a multigraph leaves a node along each parallel edge in proportion to its weight, so
a pair's transition weight is the sum of its parallel weights. The oracle once kept only the last
parallel edge's weight, which drops a pair whose last edge weighs 0: on the fuzz graph s004_cycle
(seed 20261222303, 0-1 with weights 3, 0, 0) its reach from node 0 was 3 where the definition's is
4 (nodes 0, 10, 2 and 1). This is that graph."""

from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "harness"))
from common import Fixture  # noqa: E402

EDGES = [(4, 2, 0.0), (8, 11, 3.0), (10, 0, 1.0), (0, 1, 3.0), (5, 8, 0.0), (11, 3, 3.0),
         (7, 6, 2.0), (6, 4, 1.0), (2, 10, 3.0), (0, 1, 0.0), (9, 5, 0.0), (1, 9, 0.0),
         (3, 7, 3.0), (0, 1, 0.0)]


def load(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "harness" / "oracles" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class ParallelWeights(unittest.TestCase):
    def setUp(self):
        try:
            import networkx  # noqa: F401
        except ImportError:
            self.skipTest("NetworkX is not installed")
        self.fx = Fixture("s004_cycle", 12, False, True, ["multi_edges", "zero_weights"],
                          [e[0] for e in EDGES], [e[1] for e in EDGES], [e[2] for e in EDGES])

    def test_reach_matches_the_definition(self):
        nx_oracle = load("random_walks_networkx_oracle")
        definition = load("random_walks_definition_oracle")
        spec = {"fn": "random_walk_sampling", "stat": "nodes", "weighted": True}
        self.assertEqual(definition.compute(self.fx, spec), [1, 4])
        self.assertEqual(nx_oracle.compute(self.fx, spec), [1, 4])

    def test_pair_weight_is_the_sum(self):
        g = load("random_walks_networkx_oracle").simple(self.fx, True)
        self.assertEqual(g[0][1]["weight"], 3.0)


if __name__ == "__main__":
    unittest.main()
