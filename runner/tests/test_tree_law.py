"""runner/tree_law.py: fifty spanning trees against the law they are said to be drawn from. The wrong samplers
planted here are the ones that a look at different trees alone lets pass."""
import collections
import itertools
import json
import math
import os
import random
import unittest
from unittest import mock

from runner import objects, tree_law
from runner.references import mode_values

FIXTURES = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "harness", "fixtures")
SPEC = {"check": "spanning_trees_valid"}


def network(name):
    d = os.path.join(FIXTURES, name)
    with open(os.path.join(d, "meta.json")) as f:
        meta = json.load(f)
    return objects.Graph.from_csv(os.path.join(d, "edges.csv"), meta["n"], meta["directed"], meta["weighted"])


def kruskal(g, order):
    """The positions of the edges that join two parts, taken in `order`."""
    part, out = list(range(g.n)), []
    for i in order:
        a, c, _w = g.edges[i]
        if part[a] != part[c]:
            part = [part[a] if x == part[c] else x for x in part]
            out.append(i)
    return tuple(sorted(out))


def shuffled(g, first=()):
    """A sampler: Kruskal's method on the edges in a random order, those of `first` before all others."""
    def draw(rng):
        order = rng.sample(range(len(g.edges)), len(g.edges))
        return kruskal(g, list(first) + order)
    return draw


def wilson(g, weighted=False):
    """The right sampler (Wilson's walks with their loops erased)."""
    near = [[] for _ in range(g.n)]
    for i, (a, c, w) in enumerate(g.edges):
        if a != c:
            near[a].append((c, i, w if weighted else 1.0))
            near[c].append((a, i, w if weighted else 1.0))

    def draw(rng):
        seen, out = {0}, []
        for s in range(g.n):
            v, last = s, {}
            while v not in seen:
                last[v] = rng.choices(near[v], [x[2] for x in near[v]])[0]
                v = last[v][0]
            v = s
            while v not in seen:
                seen.add(v)
                out.append(last[v][1])
                v = last[v][0]
        return tuple(sorted(out))
    return draw


def answer(draw):
    """The answer of a library that draws by `draw`: seeds 1 .. 50, then 1 .. 5 again."""
    return [tuple(map(float, draw(random.Random(k)))) for k in list(range(1, 51)) + list(range(1, 6))]


def judged(g, lines, params=None):
    return objects.judged_and_told(SPEC, g, params or {}, mode_values(lines, "values"))


class Chances(unittest.TestCase):
    def test_edges_and_sums_equal_the_list_of_all_trees(self):
        rng = random.Random(3)
        for _ in range(25):
            n = rng.randint(3, 6)
            edges = [(v, rng.randrange(v), rng.choice((0.5, 1.0, 3.0))) for v in range(1, n)]
            edges += [(*rng.sample(range(n), 2), rng.choice((0.25, 1.0, 2.0))) for _ in range(rng.randint(1, 5))]
            law = tree_law.Law(n, edges)
            weight = {t: math.prod(edges[i][2] for i in t) for t in itertools.combinations(range(len(edges)), n - 1)
                      if objects.acyclic(n, [edges[i][:2] for i in t], False)}
            total = math.fsum(weight.values())
            self.assertEqual(set(law.trees), set(weight))
            for t, w in weight.items():
                self.assertAlmostEqual(law.trees[t], w / total, 12)
            for e, p in enumerate(law.p):
                self.assertAlmostEqual(p, math.fsum(w for t, w in weight.items() if e in t) / total, 12)
            law.base = tree_law.optima.log_trees(n, edges)
            for x in (-0.7, 0.4):
                self.assertAlmostEqual(math.exp(law.moments(x)), math.fsum(
                    w / total * math.exp(x * math.fsum(law.p[e] for e in t)) for t, w in weight.items()), 9)

    def test_the_trees_of_a_complete_network_are_cayleys(self):
        for n in (3, 4, 5):
            edges = [(a, c, 1.0) for a, c in itertools.combinations(range(n), 2)]
            self.assertEqual(len(tree_law.spanning_trees(n, edges)), n ** (n - 2))
        self.assertIsNone(tree_law.spanning_trees(5, edges, most=100))

    def test_the_tail_is_the_binomials(self):
        self.assertAlmostEqual(tree_law.tail(3, 3, 0.5), 1 / 8)
        self.assertAlmostEqual(tree_law.tail(0, 3, 0.25), 27 / 64)
        self.assertEqual((tree_law.tail(50, 50, 1.0), tree_law.tail(49, 50, 1.0), tree_law.tail(0, 50, 0.0)), (1.0, 0.0, 1.0))


class Samples(unittest.TestCase):
    def test_a_right_sampler_passes_and_the_row_says_what_held_it(self):
        for name, weighted in (("complete6", False), ("kite", False), ("two_cliques", False), ("karate", False),
                               ("cut_node_multi", False), ("cut_node_multi", True), ("les_miserables", True)):
            g = network(name)
            checks, only, told = judged(g, answer(wilson(g, weighted)), {"weighted": weighted})
            self.assertEqual((checks, only), ([1.0, 1.0], ""), name)
            self.assertIn("exact chance of each edge", told)
            self.assertIn("nothing else" if name in ("karate", "les_miserables") else "trees and", told)
            self.assertLess(len(told), 300)                    # rows.jsonl keeps so much of a detail

    def test_an_edge_forced_into_every_tree(self):
        for name in ("complete6", "kite", "two_cliques", "karate"):
            g = network(name)
            i = next(i for i, p in enumerate(objects.tree_laws(g, False)[0][0].p) if p < 0.55)
            checks, _only, told = judged(g, answer(shuffled(g, (i,))))
            self.assertEqual(checks, [1.0, 0.0], name)
            self.assertIn("50 of the 50 trees", told)
            often = collections.Counter(answer(shuffled(g, (i,)))[:50])
            self.assertFalse(objects.sample_unlikely(g, False, len(often), max(often.values())), name)     # sees nothing

    def test_minimum_trees_of_random_weights(self):
        """Every edge alone looks right; the sum of the edges' chances does not. On small networks it passes, and is said to."""
        for name in ("les_miserables", "real_small_activsg200"):
            g = network(name)
            checks, _only, told = judged(g, answer(shuffled(g)))
            self.assertEqual(checks, [1.0, 0.0], name)
            self.assertIn("add up to", told)
        g = network("complete6")
        checks, _only, told = judged(g, answer(shuffled(g)))
        self.assertEqual(checks, [1.0, 1.0])
        self.assertIn("a law nearer than that is not told apart", told)

    def test_paths_alone_have_the_right_edges(self):
        g = network("complete6")
        at = {(a, c): i for i, (a, c, _w) in enumerate(g.edges)} | {(c, a): i for i, (a, c, _w) in enumerate(g.edges)}

        def path(rng):
            order = rng.sample(range(6), 6)
            return tuple(sorted(at[e] for e in zip(order, order[1:])))
        checks, _only, told = judged(g, answer(path))
        self.assertEqual(checks, [1.0, 0.0])
        self.assertIn("a tree with the degrees", told)

    def test_one_tree_in_two(self):
        g = network("kite")
        rare = kruskal(g, range(len(g.edges)))
        right = wilson(g)
        checks, _only, told = judged(g, answer(lambda rng: rare if rng.random() < 0.5 else right(rng)))
        self.assertEqual(checks, [1.0, 0.0])

    def test_a_weighted_sample_drawn_without_the_weights(self):
        g = network("les_miserables")
        self.assertEqual(judged(g, answer(wilson(g)), {"weighted": True})[0], [1.0, 0.0])

    def test_trees_drawn_again_that_differ_are_named(self):
        g = network("karate")
        lines = answer(wilson(g))
        checks, _only, told = judged(g, lines[:50] + lines[5:10])
        self.assertEqual(checks, [1.0, 0.0])
        self.assertIn("drawn again", told)

    def test_right_samples_are_refused_no_more_often_than_stated(self):
        """The level raised to where it can be seen: 1 in 5 for one answer, which the sum over the counts bounds."""
        g = network("cut_node_multi")
        law, draw, rng = objects.tree_laws(g, False)[0][0], wilson(g), random.Random(8)
        at = objects.tree_laws(g, False)[0][1]
        with mock.patch.object(tree_law, "LEVEL", 0.2), mock.patch.object(tree_law, "NETWORKS", 1):
            out = sum(bool(law.refused([tuple(sorted(at[i] for i in draw(rng))) for _ in range(50)])) for _ in range(300))
        self.assertGreater(out, 0)
        self.assertLess(out, 0.2 * 300)


if __name__ == "__main__":
    unittest.main()
