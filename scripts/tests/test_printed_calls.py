"""scripts/printed_calls.py: the call that the manifest prints beside NetworkX's numbers is the one that gives them."""
import contextlib
import io
import sys
import types
import unittest
from unittest import mock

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
        self.assertIsNone(p.readable("nx.effective_size(H, nodes = list(H), weight = 'z'), H some graph or other"))      # H is never guessed
        self.assertIsNone(p.readable("nx.group_degree_centrality(G, C)"))
        self.assertIsNone(p.readable("nx.attribute_assortativity_coefficient(G, 'label')"))
        self.assertIsNone(p.readable("nx.from_graph6_bytes"))
        self.assertEqual(self.held("nx.trophic_levels(G)", [1.0, 2.0, 3.0]), "no numbers")      # refused: no arc

    def test_a_module_that_is_not_installed_is_named(self):
        """As it stood: a job without pandas, which NetworkX's prominent_group imports, read four calls as calls without numbers."""
        was = sys.modules.get("pandas")
        sys.modules["pandas"] = None             # what Python takes for not installed; mock.patch.dict would unload numpy after it
        try:
            got = p.verdict("nx.prominent_group(G, 1)[0]", {}, [("one", network(), p.builds(network(), nx))], lambda _g: [0.0], nx)
        finally:
            del sys.modules["pandas"]
            if was is not None:
                sys.modules["pandas"] = was
        self.assertEqual(got, ("no module", "pandas"))
        said = io.StringIO()
        with mock.patch.object(p, "survey", lambda _only: {"a": got}), contextlib.redirect_stdout(said):
            self.assertEqual(p.main(["check", "a"]), 1)
        self.assertIn("PROBLEM a: the printed call was not tried: the module pandas is not installed here", said.getvalue())
        self.assertEqual(p.silent({"a": got}, {"a": ["F001"]}, {"a": "why"}), [])         # nor does the ledger lose its line for it

    MUTUAL = "nx.effective_size(H, nodes = list(H), weight = 'z'), H the undirected graph of the mutual weights z_ij = a_ij + a_ji (parallel ties added up, a self-loop once)"

    def test_the_words_say_the_graph(self):
        """As it stood: the effective-size call, for which the check was made, had grown a sentence and was read by nobody."""
        fx = network(directed=True, edges=((0, 1, 1.0), (1, 0, 2.0), (0, 2, 3.0), (1, 2, 1.0)))
        h = nx.Graph()
        h.add_weighted_edges_from([(0, 1, 3.0), (0, 2, 3.0), (1, 2, 1.0)], weight="z")
        want = list(nx.effective_size(h, nodes=list(h), weight="z").values())
        self.assertEqual(self.held(self.MUTUAL, want, fx), "as printed")
        self.assertEqual(self.held(self.MUTUAL + ", each tie of weight 1", want, fx), "other numbers")
        one = nx.Graph()
        one.add_weighted_edges_from([(0, 1, 2.0), (0, 2, 6.0), (1, 2, 2.0)], weight="z")
        want = list(nx.effective_size(one, nodes=list(one), weight="z").values())
        self.assertEqual(self.held(self.MUTUAL, want), "as printed")
        self.assertEqual(self.held(self.MUTUAL.replace("nodes = list(H), ", ""), want), "other numbers")
        twice = network(edges=((0, 1, 1.0), (0, 1, 1.0), (1, 2, 1.0)))
        call = "nx.degree_centrality(G)"
        self.assertEqual(self.held(call, [1.0, 1.5, 0.5], twice), "as printed")
        self.assertEqual(self.held(call + " on the simple undirected graph", [1.0, 1.5, 0.5], twice), "other numbers")
        self.assertEqual(self.held(call + " on the multigraph", [1.0, 1.5, 0.5], twice), "as printed")

    def test_the_calls_of_the_manifest_that_findings_name_are_read(self):
        manifest = p.common.load_manifest()
        for e in ("effective_size", "effective_size_weighted", "efficiency", "cx_second_order", "simrank", "st_tournament"):
            self.assertIsNotNone(p.readable(manifest[e]["oracles"]["networkx"]["call"]), e)

    def test_words_that_have_their_python(self):
        self.assertEqual(self.held("nx.local_reaching_centrality(G, v) for every v", [1.0, 1.0, 1.0], network(edges=((0, 1, 1.0), (1, 2, 1.0)))), "other numbers")
        self.assertEqual(self.held("nx.has_path(G, 0, t) for every t", [1.0, 1.0, 1.0]), "as printed")
        self.assertEqual(p.readable("nx.average_neighbor_degree(G, nodes = even nodes)")[0], "nx.average_neighbor_degree(G, nodes=list(range(0, n, 2)))")

    def test_other_words_excuse_and_are_counted(self):
        self.assertEqual(self.held("nx.degree_centrality(G), halved", [0.5, 0.5, 0.5]), "with words")
        self.assertEqual(self.held("nx.degree_centrality(G), halved", [1.0, 1.0, 1.0]), "as printed")

    def test_an_answer_in_another_form(self):
        path = network(edges=((1, 2, 1.0), (0, 1, 1.0)))
        call = "nx.edge_betweenness_centrality(G, normalized = False)"
        self.assertEqual(self.held(call, [2.0, 2.0], path), "as printed")          # by edge, in the order of the file
        self.assertEqual(self.held(call, [2.0, 9.0], path), "no numbers")
        self.assertEqual(self.held("nx.communicability(G)", [x for r in nx.communicability(nx.path_graph(3)).values() for x in (r[0], r[1], r[2])], path), "as printed")
        self.assertEqual(self.held("nx.connected_components(G)", [0.0, 1.0, 1.0], network(edges=((1, 2, 1.0),))), "as printed")
        # right on one network and in no known form on another: nothing is said
        nets = [(k, path, p.builds(path, nx)) for k in "ab"]
        self.assertEqual(p.verdict("nx.communicability(G)", {}, nets, {"a": [x for r in nx.communicability(nx.path_graph(3)).values() for x in (r[0], r[1], r[2])],
                                                                       "b": [9.0] * 9}.get, nx)[0], "no numbers")

    def test_a_call_that_changes_its_graph_leaves_the_next_one_alone(self):
        fx = network(edges=tuple((i, i + 1, 1.0) for i in range(5)), n=6)
        made = p.builds(fx, nx)
        before = {k: sorted(g.edges()) for k, g in made.items()}
        for g in made.values():
            p.called("nx.double_edge_swap(G, nswap=2, max_tries=1000, seed=7)", g, 6, nx, fx)
        self.assertEqual(before, {k: sorted(g.edges()) for k, g in made.items()})

    def test_an_entry_of_a_finding_does_not_fall_out_in_silence(self):
        manifest = {"a": {"oracles": {"networkx": {"call": "x", "reason": "as finding F900 says"}}}, "b": {"oracles": {"networkx": {"call": "x"}}},
                    "c": {"oracles": {"networkx": {"call": "x"}}}}
        names = p.named(manifest, [{"id": "F900", "tool": "networkx", "measure": "b"}, {"id": "F901", "tool": "igraph", "measure": "c"}])
        self.assertEqual(names, {"a": ["F900"], "b": ["F900"]})
        for verdict in ("not a call", "no numbers", "with words"):
            got = {"a": (verdict, ""), "b": ("as printed", ""), "c": (verdict, "")}
            self.assertEqual(len(p.silent(got, names, {})), 1)                               # a, unread and in no list
            self.assertEqual(p.silent(got, names, {"a": "why"}), [])
            self.assertEqual(len(p.silent(got, names, {"a": "why", "b": "why"})), 1)         # b is read: the line is no longer needed
            self.assertEqual(len(p.silent(got, names, {"a": "why", "gone": "why"})), 1)
        self.assertTrue(all(p.ledger().values()))


if __name__ == "__main__":
    unittest.main()
