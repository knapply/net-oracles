"""nauty asks for its option `digraph` where a graph has a loop (F462). Our scripts gave it undirected networks with loops
without, and its orbits were wrong. Now a loop is part of the colour of its node (nauty_reduce.py), and no graph with one is handed over. What the
scripts hand to pynauty is read here off a stand-in, as pynauty is not installed beside the tests, and the guard of
nauty_limit.call is planted with such a graph."""
import ast
import importlib
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
ORACLES = ROOT / "harness" / "oracles"
SEARCHES = {"autgrp", "certificate", "canon_label", "isomorphic", "canon_graph", "delete_random_edge"}


class Graph:
    def __init__(self, number_of_vertices, directed=False, adjacency_dict=None, vertex_coloring=()):
        self.number_of_vertices, self.directed, self.adjacency_dict, self.vertex_coloring = \
            number_of_vertices, directed, dict(adjacency_dict or {}), list(vertex_coloring)


class Loops(unittest.TestCase):
    def setUp(self):
        self.asked = []

        def autgrp(g):
            self.asked.append(g)
            return [], 1.0, 0, list(range(g.number_of_vertices)), 0

        def certificate(g):
            self.asked.append(g)
            return b"same"

        def canon_label(g):
            self.asked.append(g)
            return list(range(g.number_of_vertices))
        fake = types.SimpleNamespace(Graph=Graph, autgrp=autgrp, certificate=certificate, canon_label=canon_label, __version__="0")
        path = mock.patch.object(sys, "path", [str(ROOT / "harness"), str(ORACLES), *sys.path])
        path.start()
        self.addCleanup(path.stop)
        mods = mock.patch.dict(sys.modules, {"pynauty": fake})
        mods.start()
        self.addCleanup(mods.stop)
        for name in ("nauty_limit", "nauty_reduce", "nauty_oracle", "automorphisms_nauty_oracle"):
            sys.modules.pop(name, None)
        self.limit = importlib.import_module("nauty_limit")
        self.fx = importlib.import_module("common").Fixture

    def network(self, edges, directed=False, n=4):
        tags = ["loops"] * any(a == b for a, b in edges) + ["directed"] * directed
        return self.fx("karate", n, directed, False, tags, [a for a, _b in edges], [b for _a, b in edges], [1.0] * len(edges))

    def test_a_loop_is_a_colour_and_an_arc_has_a_direction(self):
        oracle = importlib.import_module("nauty_oracle")
        for variant in ("automorphic_equivalence", "vf2pp_iso", "vf2pp_iso_labels"):
            for directed in (False, True):
                seen = []
                for edges in ([(0, 1), (2, 2)], [(0, 1), (3, 3)], [(1, 0), (2, 2)], [(0, 1)]):
                    self.asked.clear()
                    self.assertIsNotNone(oracle.cell(variant, {"params": {}}, self.network(edges, directed)))
                    self.assertTrue(self.asked)
                    for g in self.asked:
                        self.assertFalse(g.directed or self.limit.looped(g.adjacency_dict))
                        self.assertTrue(all(v in g.adjacency_dict[w] for v, near in g.adjacency_dict.items() for w in near), "every edge both ways")
                    seen.append(str((self.asked[0].adjacency_dict, self.asked[0].vertex_coloring)))
                self.assertEqual(len(set(seen)), 4 if directed else 3, (variant, directed))      # 0 - 1 and 1 - 0 are one tie, not one arc

    def test_loops_are_colours_in_the_automorphism_entries(self):
        oracle = importlib.import_module("automorphisms_nauty_oracle")
        for mode in ("simple", "multiplicity"):
            spec = {"params": {"fn": "automorphism", "output": "orbits", "edges": mode}}
            self.assertIsNotNone(oracle.cell("e", spec, self.network([(0, 1), (2, 2)])))
        self.assertTrue(self.asked)
        self.assertFalse(any(self.limit.looped(g.adjacency_dict) for g in self.asked))

    def test_plant_a_loop_in_an_undirected_graph(self):
        for name in ("autgrp", "certificate", "canon_label"):
            with self.assertRaises(ValueError):
                self.limit.call(name, Graph(2, False, {0: [0, 1], 1: [0]}), "g")
            self.assertIsNotNone(self.limit.call(name, Graph(2, True, {0: [0, 1], 1: [0]}), "g"))
            self.assertIsNotNone(self.limit.call(name, Graph(2, False, {0: [1], 1: [0]}), "g"))

    def test_every_search_goes_through_the_guard(self):
        seen = 0
        for f in sorted(ORACLES.glob("*.py")):
            if "pynauty" not in f.read_text():
                continue
            seen += 1
            for node in ast.walk(ast.parse(f.read_text())):
                if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "pynauty":
                    self.assertNotIn(node.attr, SEARCHES, f.name)
                self.assertFalse(isinstance(node, ast.ImportFrom) and node.module == "pynauty", f.name)
        self.assertGreaterEqual(seen, 3)


if __name__ == "__main__":
    unittest.main()
