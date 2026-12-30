"""The scan for measures that a simple answer meets everywhere (scripts/simple_answers.py): what it finds and what it does not, the
theorems its table states, and the networks that part a cheaper method from the definition (runner/fresh.py PARTING), held to NetworkX."""
import itertools
import random
import sys
import tempfile
import unittest
from pathlib import Path

import networkx as nx
from networkx.algorithms.isomorphism import GraphMatcher
from networkx.generators.atlas import graph_atlas_g

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts"), str(ROOT / "harness"), str(ROOT / "harness" / "oracles")]
import blockmodels_definition_oracle as blocks  # noqa: E402
import simple_answers as sa  # noqa: E402
from runner import fresh, references as refs  # noqa: E402

NAN = float("nan")
NETS = {"path": sa.Net(4, [(0, 1), (1, 2), (2, 3)], False), "star": sa.Net(4, [(0, 1), (0, 2), (0, 3)], False),
        "arcs": sa.Net(4, [(0, 1), (1, 2), (3, 2)], True), "loop": sa.Net(4, [(0, 0), (0, 1), (1, 2)], True),
        "turn": sa.Net(3, [(0, 1), (1, 2), (2, 0)], True)}


def scan(answers, form="values"):
    return sa.found(sa.scan([("e", g, form, 1e-12, 1e-12, [refs.mode_values(list(map(float, v)), form)]) for g, v in answers.items()], NETS.get))


class Scan(unittest.TestCase):
    def test_simple_answers_are_found(self):
        self.assertEqual(scan({"path": [1, 2, 2, 1], "arcs": [1, 2, 2, 1]}), {("e", "all"): "degree"})
        self.assertEqual(scan({"path": [4], "arcs": [4], "turn": [3]}), {("e", "all"): "n"})
        self.assertEqual(scan({"path": [1 / 2], "star": [1 / 2], "arcs": [1 / 4], "turn": [1 / 2], "loop": [1 / 4]}),
                         {("e", "all"): "2 m / n (n - 1); m / n (n - 1)"})
        self.assertEqual(scan({"path": [0, 1, 1, 0], "star": [0, 1, 1, 1]}, "partition"), {("e", "all"): "degree"})

    def test_a_function_of_the_degrees_is_one_function(self):
        self.assertEqual(scan({"path": [7, 9, 9, 7], "star": [8, 7, 7, 7]}), {("e", "all"): sa.ANY})
        self.assertEqual(scan({"path": [7, 9, 9, 7], "star": [8, 6, 6, 6]}), {})
        self.assertEqual(scan({"path": [NAN, 9, 9, NAN], "star": [8, NAN, NAN, NAN]}), {("e", "all"): sa.ANY})

    def test_one_other_value_takes_the_entry_off(self):
        self.assertEqual(scan({"path": [1, 2, 2, 1], "star": [3, 1, 1, 2]}), {})

    def test_one_direction_alone_needs_three_networks(self):
        rest = {"path": [5, 3, 1, 1]}
        self.assertEqual(scan(rest | {"arcs": [0], "turn": [0]}), {})
        self.assertEqual(scan(rest | {"arcs": [0], "turn": [0], "loop": [0]}), {("e", "directed"): "0 on every line"})

    def test_the_table_is_held_to_the_scan(self):
        why = "a reason that is long enough here"
        have = {("e", "all"): "n"}
        self.assertEqual(sa.problems(have, {("e", "all"): ("n", "right", why)}), [])
        for h, lines in ((have, {}), ({}, {("e", "all"): ("n", "right", why)}), (have, {("e", "all"): ("degree", "right", why)}),
                         (have, {("e", "all"): ("n", "open", why)}), (have, {("e", "all"): ("n", "right", "so it is")})):
            self.assertEqual(len(sa.problems(h, lines)), 1, (h, lines))

    def test_a_network_that_parts_nothing_is_refused(self):
        lines = {("gb_is_eulerian", "undirected"): ("0 on every line", "made", "")}
        self.assertEqual(sa.unparted(lines, seeds=(1,)), [])
        wrong = (("cycles_und", False, fresh.cycles, ("gb_is_eulerian",)),)        # two cycles apart have no closed walk over both
        self.assertEqual(len(sa.unparted(lines, seeds=(1,), kinds=wrong)), 1)
        self.assertEqual(len(sa.unparted(lines, seeds=(1,), kinds=())), 1)
        self.assertEqual(len(sa.unparted({("degree_all", "all"): ("degree", "made", "")}, seeds=(1,))), 1)


class Theorems(unittest.TestCase):
    """The lines called `right` that take an argument, on every network of few nodes."""

    def least(self, n, edges, loops, k, kind):
        m = [[int(a == b and loops >> a & 1) for b in range(n)] for a in range(n)]
        for a, b in edges:
            m[a][b] = m[b][a] = 1
        return min(blocks.criterion(m, p, k, blocks.TYPES[kind]) for p in blocks.partitions(n, k))

    def test_three_groups_with_any_block_always_fit_symmetric_ties(self):
        for g in graph_atlas_g():
            n = g.number_of_nodes()
            for loops in range(1 << n if n <= 4 else 1):
                if 3 <= n <= 6:
                    self.assertEqual(self.least(n, g.edges(), loops, 3, "generalized"), 0, (n, list(g.edges()), loops))

    def test_two_regular_groups_do_not(self):
        for n in (3, 4, 5, 6, 7, 8, 9, 11):
            edges = [(v, (v + 1) % n) for v in range(n)]
            self.assertEqual(self.least(n, edges, 0, 2, "regular") > 0, n in (5, 7, 11), n)

    def test_symmetric_ties(self):
        for g in graph_atlas_g():
            n = g.number_of_nodes()
            if 3 <= n <= 6 and g.number_of_edges():
                core = nx.k_core(g, 1)
                self.assertEqual({v for v in core if core.degree(v) == 1}, {v for v in g if g.degree(v) == 1})
                # with a tie and without: nodes of one class see the same classes, and no two classes can be joined
                tied = [g.degree(v) > 0 for v in range(n)]
                self.assertTrue(all({tied[u] for u in g[v]} == ({True} if tied[v] else set()) for v in g))


class Parting(unittest.TestCase):
    """The definitions on the networks of PARTING, against NetworkX."""

    @classmethod
    def setUpClass(cls):
        areas = {k: a for a, k, _s in refs.load_manifest(str(ROOT / "harness"))}
        cls.nets, cls.due = {}, {}
        for seed in (4, 5):
            rng = random.Random(seed)
            nets = {name: fresh.parting(rng, directed, how) for name, directed, how, _k in fresh.PARTING}
            wanted = {}
            for e in ("automorphism_orbits", "automorphism_orbits_colored", "canonical_pairs", "gb_is_eulerian", "matching_check_candidate"):
                wanted.setdefault(areas[e], []).append(e)
            with tempfile.TemporaryDirectory() as tmp:
                due, notes = fresh.definitions(tmp, nets, wanted)
            assert notes == {"broken": [], "late": []}, notes
            cls.nets.update({(k, seed): v for k, v in nets.items()})
            cls.due.update({(g, seed, e): v for (g, e), v in due.items()})

    def graphs(self, *names):
        for (name, seed), net in self.nets.items():
            if name in names:
                g = (nx.DiGraph if net["directed"] else nx.Graph)()
                g.add_nodes_from((v, {"parity": v % 2}) for v in range(net["n"]))
                g.add_edges_from(net["edges"])
                yield name, seed, net, g

    def orbits(self, g, colour):
        matcher = nx.isomorphism.DiGraphMatcher if g.is_directed() else GraphMatcher
        label = list(g)
        for u, v in itertools.combinations(sorted(g), 2):
            if label[u] == label[v] or colour and u % 2 != v % 2:
                continue
            a, b = g.copy(), g.copy()
            for x in g:
                for h, one in ((a, u), (b, v)):
                    h.nodes[x]["parity"] = (h.nodes[x]["parity"] if colour else 0, x == one)
            if matcher(a, b, node_match=lambda x, y: x == y).is_isomorphic():
                old, new = label[v], label[u]
                label = [new if x == old else x for x in label]
        return label

    def test_orbits(self):
        for name, seed, net, g in self.graphs("cycles_und", "cycles_dir", "looped_und", "looped_dir"):
            for entry, colour in (("automorphism_orbits", False), ("automorphism_orbits_colored", True)):
                have, want = self.due[name, seed, entry], self.orbits(g, colour)
                self.assertEqual(sa.canon(have), sa.canon(want), (name, seed, entry))
                rough = sa.Net(net["n"], net["edges"], net["directed"]).classes(False, "mod2" if colour else "none")
                self.assertTrue(len(set(rough)) < len(set(have)) or "looped" in name, (name, seed, entry))

    def test_pairs(self):
        for name, seed, net, g in self.graphs("moved_triangles", "moved_squares"):
            h = g.copy()
            h.remove_edge(*net["edges"][0])
            self.assertFalse(h.has_edge(0, net["n"] - 1))
            h.add_edge(0, net["n"] - 1)
            self.assertEqual(sorted(dict(g.degree()).values()), sorted(dict(h.degree()).values()))
            self.assertFalse(nx.is_isomorphic(g, h))
            self.assertEqual(self.due[name, seed, "canonical_pairs"], [1.0, 0.0])

    def test_tours_and_matchings(self):
        for name, seed, _net, g in self.graphs("tour_und", "cycles_und", "looped_dir"):
            self.assertEqual(self.due[name, seed, "gb_is_eulerian"], [float(nx.is_eulerian(g))])
            self.assertEqual(nx.is_eulerian(g), name == "tour_und")
        for name, seed, net, g in self.graphs("matched_dir"):
            h, pairs = g.to_undirected(), set(net["edges"][::2])
            want = [nx.is_matching(h, pairs), nx.is_maximal_matching(h, pairs), nx.is_perfect_matching(h, pairs)]
            self.assertEqual(self.due[name, seed, "matching_check_candidate"], list(map(float, want)))
            self.assertEqual(want, [True, True, net["n"] % 2 == 0])


if __name__ == "__main__":
    unittest.main()
