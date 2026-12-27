"""scripts/printed_calls.py: the call that the manifest prints beside NetworkX's numbers is the one that gives them."""
import types
import unittest

import networkx as nx

from scripts import printed_calls as p


def network(directed=False, edges=((0, 1, 1.0), (0, 2, 3.0), (1, 2, 1.0)), n=3):
    return types.SimpleNamespace(n=n, directed=directed, src=[e[0] for e in edges], tgt=[e[1] for e in edges], weights=[e[2] for e in edges])


class Calls(unittest.TestCase):
    def held(self, call, want, fx=None):
        fx = fx or network()
        return p.verdict(call, {}, [("one", fx, p.builds(fx, nx))], lambda _g: want, nx)[0]

    def test_the_call_without_its_nodes_is_found(self):
        """As it stood: the numbers are those of the named nodes, and the call beside them named none (F025)."""
        want = [7 / 6, 1.0, 7 / 6]
        self.assertEqual(self.held("nx.effective_size(G, nodes = list(G), weight = 'weight')", want), "as printed")
        self.assertEqual(self.held("nx.effective_size(G, weight = 'weight')", want), "other numbers")

    def test_an_argument_that_does_nothing_is_found(self):
        """weight = None on a network with weights still reads them (F479)."""
        want = list(nx.second_order_centrality(nx.complete_graph(3)).values())
        self.assertEqual(self.held("nx.second_order_centrality(G, weight = None)", want), "other numbers")

    def test_the_graph_a_reader_builds(self):
        twice = network(edges=((0, 1, 1.0), (0, 1, 1.0), (1, 2, 1.0)))
        self.assertEqual(self.held("dict(G.degree())", [2.0, 3.0, 1.0], twice), "not a call")      # not of NetworkX
        self.assertEqual(self.held("nx.degree_centrality(G)", [1.0, 1.5, 0.5], twice), "as printed")     # the parallel edges kept
        self.assertEqual(self.held("nx.degree_centrality(G)", [0.5, 1.0, 0.5], twice), "as printed")     # and not
        self.assertEqual(self.held("nx.degree_centrality(G)", [0.5, 1.0, 1.0], twice), "other numbers")
        both = [("one", twice, p.builds(twice, nx)), ("two", twice, p.builds(twice, nx))]
        got = p.verdict("nx.degree_centrality(G)", {}, both, {"one": [1.0, 1.5, 0.5], "two": [0.5, 1.0, 0.5]}.get, nx)
        self.assertEqual(got[0], "other numbers")          # one way of building it has to give them all

    def test_what_cannot_be_run_is_no_problem(self):
        self.assertIsNone(p.readable("nx.effective_size(H, nodes = list(H), weight = 'z'), H the graph of the mutual weights"))
        self.assertIsNone(p.readable("nx.attribute_assortativity_coefficient(G, 'label')"))
        self.assertIsNone(p.readable("nx.from_graph6_bytes"))
        self.assertEqual(self.held("nx.trophic_levels(G)", [1.0, 2.0, 3.0]), "no numbers")      # refused: no arc


if __name__ == "__main__":
    unittest.main()
