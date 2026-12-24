"""harness/oracles/readings_definition_oracle.py: each reading is one a declaration uses, computed on
the network as the tool reads it, and the steps do what their names say."""
import sys
import unittest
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
