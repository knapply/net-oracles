"""What the nauty scripts give pynauty in place of a network (harness/oracles/nauty_reduce.py): the order of the group, the orbits and the forms that come
back are those of the network, on every digraph with loops of three nodes and against a count of all orders of the nodes on random ones.

pynauty is not installed beside the tests: a stand-in searches every order of the nodes that keeps the colours, so what is held here is the
construction, not nauty."""
import importlib
import itertools
import math
import random
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]


class Graph:
    def __init__(self, number_of_vertices, directed=False, adjacency_dict=None, vertex_coloring=()):
        self.n, self.directed, self.adjacency_dict, self.cells = number_of_vertices, directed, adjacency_dict, [sorted(c) for c in vertex_coloring]
        self.edges = {(v, w) for v, near in adjacency_dict.items() for w in near}


def orders(g):
    """Every order of the nodes that keeps the colours, as the place of each node."""
    for way in itertools.product(*(itertools.permutations(c) for c in g.cells)):
        at = [0] * g.n
        for c, w in zip(g.cells, way):
            for v, place in zip(c, w):
                at[v] = place
        yield at


def autgrp(g):
    orbit = list(range(g.n))
    for at in orders(g):
        if all((at[a], at[b]) in g.edges for a, b in g.edges):
            for v, w in enumerate(at):
                a, b = orbit[v], orbit[w]
                orbit = [min(a, b) if x in (a, b) else x for x in orbit]
    return [], 1.0, 0, orbit, 0


def best(g):
    """The least list of edges over the orders that keep the colours, and the nodes in the order that gives it."""
    found = None
    for way in itertools.product(*(itertools.permutations(c) for c in g.cells)):
        listed = [v for c in way for v in c]
        at = {v: i for i, v in enumerate(listed)}
        key = sorted((at[a], at[b]) for a, b in g.edges)
        if found is None or key < found[0]:
            found = key, listed
    return found


STAND_IN = types.SimpleNamespace(Graph=Graph, autgrp=autgrp, certificate=lambda g: tuple(best(g)[0]), canon_label=lambda g: best(g)[1], __version__="0")


def by_hand(n, colours, ties, directed):
    """(order, orbits) from all n! orders of the nodes."""
    full = dict(ties) if directed else {**ties, **{(b, a): m for (a, b), m in ties.items()}}
    autos = [p for p in itertools.permutations(range(n)) if all(colours[p[v]] == colours[v] for v in range(n))
             and all(full.get((p[a], p[b])) == m for (a, b), m in full.items())]
    return len(autos), [min(p[v] for p in autos) for v in range(n)]


class Reduced(unittest.TestCase):
    def setUp(self):
        for patch in (mock.patch.object(sys, "path", [str(ROOT / "harness"), str(ROOT / "harness" / "oracles"), *sys.path]),
                      mock.patch.dict(sys.modules, {"pynauty": STAND_IN})):
            patch.start()
            self.addCleanup(patch.stop)
        for name in ("nauty_limit", "nauty_reduce"):
            sys.modules.pop(name, None)
        self.r = importlib.import_module("nauty_reduce")

    def test_every_digraph_of_three_nodes(self):
        """512 digraphs with loops, 104 of them different: the order of each group, the orbits, and one form for each class of
        isomorphic ones, with the twins as they are and as one node."""
        pairs = list(itertools.permutations(range(3), 2))
        for many in (32, 1):
            forms: dict = {}
            for loops in itertools.product((0, 1), repeat=3):
                for there in itertools.product((0, 1), repeat=6):
                    net = 3, list(loops), {p: 1 for p, x in zip(pairs, there) if x}, True
                    order, orbits = self.r.group(*net, "g", many)
                    self.assertEqual((order, orbits), by_hand(*net), (net, many))
                    forms.setdefault(repr(self.r.form(*net, "g", many)), []).append(order)
            self.assertEqual(len(forms), 104)
            for found in forms.values():
                self.assertEqual(len(set(found)), 1)
                self.assertEqual(len(found), math.factorial(3) // found[0])         # orbit and stabilizer: the whole class has one form

    def test_a_directed_cycle_does_not_turn_round(self):
        """Its group has n members. With two nodes for each, joined, it would have 2 n: the joining edges change places with the arcs."""
        for n in (3, 4):
            self.assertEqual(self.r.group(n, [0] * n, {(i, (i + 1) % n): 1 for i in range(n)}, True, "g"), (n, [0] * n))
        ring = {(min(i, (i + 1) % 5), max(i, (i + 1) % 5)): 1 for i in range(5)}
        self.assertEqual(self.r.group(5, [0] * 5, ring, False, "g"), (10, [0] * 5))

    def test_twins_as_one_node(self):
        """Random networks with colours and parallel ties, beside all orders of the nodes."""
        rng, met = random.Random(4), 0
        for _ in range(150):
            n, directed = rng.randint(1, 5), rng.random() < .5
            p = rng.choice((.2, .5, .9))
            ties = {(a, b): 1 if directed or rng.random() < .8 else 2 for a in range(n) for b in range(n)
                    if (a != b if directed else a < b) and rng.random() < p}
            net = n, [rng.randrange(2) for _ in range(n)], ties, directed
            met += bool(self.r.smaller(*net, 1)[3])
            self.assertEqual(self.r.group(*net, "g", 1), by_hand(*net), net)
        self.assertGreater(met, 40)

    def test_piece_by_piece(self):
        """The same networks as pieces, and 150 arcs and 60 paths of two arcs beside each other."""
        rng, many = random.Random(9), 0
        for _ in range(150):
            n, directed = rng.randint(2, 5), rng.random() < .5
            ties = {(a, b): rng.choice((1, 1, 2)) for a in range(n) for b in range(n) if (a != b if directed else a < b) and rng.random() < .15}
            net = n, [rng.randrange(6) // 5 for _ in range(n)], ties, directed
            many += len(self.r.pieces(net[1], ties)) > 1 and len(ties) > 1
            self.assertEqual(self.r.group(*net, "g", 32, 0), by_hand(*net), net)
        self.assertGreater(many, 25)
        ties = {(2 * i, 2 * i + 1) if i % 2 else (2 * i + 1, 2 * i): 1 for i in range(150)}
        ties.update({(300 + 3 * i + j, 301 + 3 * i + j): 1 for i in range(60) for j in (0, 1)})
        order, orbits = self.r.group(480, [0] * 480, ties, True, "g")
        self.assertEqual(order, math.factorial(150) * math.factorial(60))
        self.assertEqual([orbits.count(x) for x in sorted(set(orbits))], [150, 150, 60, 60, 60])
        self.assertEqual(self.r.group(480, [0] * 480, {(min(p), max(p)): 1 for p in ties}, False, "g")[0], order * 2 ** 210)

    def test_many_nodes_without_an_edge_a_star_and_all_pairs(self):
        order, orbits = self.r.group(1823, [0] * 1823, {(4, 9): 1}, True, "g")
        self.assertEqual((order, sorted(set(orbits))), (math.factorial(1821), [0, 4, 9]))
        order, orbits = self.r.group(730, [0] * 730, {(0, v): 1 for v in range(1, 730)}, True, "g")
        self.assertEqual((order, set(orbits)), (math.factorial(729), {0, 1}))
        every = {(a, b): 3 for a in range(250) for b in range(a + 1, 250)}
        self.assertEqual(self.r.group(250, [0] * 250, every, False, "g"), (math.factorial(250), [0] * 250))

    def test_the_number_of_twins_is_in_the_form(self):
        star = lambda k, m=1: self.r.form(k + 1, [0] * (k + 1), {(0, v): m for v in range(1, k + 1)}, False, "g", 1)      # noqa: E731
        self.assertEqual(star(5), star(5))
        self.assertNotEqual(star(5), star(6))
        self.assertNotEqual(star(5), star(5, 2))
        three = {(0, 1): 1, (0, 2): 1, (1, 2): 1}
        self.assertNotEqual(self.r.form(3, [0] * 3, {}, False, "g", 1), self.r.form(3, [0] * 3, three, False, "g", 1))


if __name__ == "__main__":
    unittest.main()
