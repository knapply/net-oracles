"""runner/tree_law.py: fifty spanning trees against the law they are said to be drawn from. The wrong samplers
planted here are the ones that a look at different trees alone lets pass."""
import collections
import functools
import itertools
import json
import math
import os
import random
import unittest
from types import SimpleNamespace
from unittest import mock

from runner import objects, references, tree_law, verify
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


def grown(g):
    """A sampler: from a random node, a random edge of the frontier at a time (Prim's method)."""
    near = [[(c if v == a else a, i) for i, (a, c, _w) in enumerate(g.edges) if v in (a, c) and a != c] for v in range(g.n)]

    def draw(rng):
        s = rng.randrange(g.n)
        seen, out, front = {s}, [], list(near[s])
        while len(seen) < g.n:
            v, i = rng.choice(front)
            seen.add(v)
            out.append(i)
            front = [x for x in front if x[0] not in seen] + [x for x in near[v] if x[0] not in seen]
        return tuple(sorted(out))
    return draw


class WhatFiftyTreesPass(unittest.TestCase):
    """The laws that harness/manifest/trees_random.yaml names as passing the fifty trees, and the entries that refuse them."""

    @classmethod
    def setUpClass(cls):
        root = os.path.dirname(os.path.dirname(FIXTURES))
        cls.manifest = references.load_manifest(os.path.join(root, "harness"))
        cls.specs = {k: x for _a, k, x in cls.manifest}

    def furthest(self, g, draw, weighted):
        """How far the share of an edge in the draws of the entry is from its probability, at most."""
        spec = self.specs["rst_edge_freq" + "_weighted" * weighted]
        seen, n = [0] * len(g.edges), spec["params"]["draws"]
        for k in range(1, n + 1):
            for i in draw(random.Random(k)):
                seen[i] += 1
        law, at = objects.tree_laws(g, weighted)[0]
        return max(abs(seen[i] / n - law.p[k]) for i, k in at.items()), spec["tolerance"]["abs"]

    def test_the_entry_with_more_draws_refuses_what_fifty_pass(self):
        for name, weighted, wrong in (("kite", False, (shuffled, grown)), ("cut_node_multi", True, (lambda g: wilson(g),))):
            g = network(name)
            off, room = self.furthest(g, wilson(g, weighted), weighted)
            self.assertLess(off, room)
            for sampler in wrong:
                self.assertEqual(judged(g, answer(sampler(g)), {"weighted": weighted})[0], [1.0, 1.0], name)
                off, room = self.furthest(g, sampler(g), weighted)
                self.assertGreater(off, room, name)

    def test_no_test_of_fifty_trees_refuses_minimum_trees_of_random_weights_on_small_networks(self):
        """The chance of every tree under both laws, and what follows from their relative entropy d: a test that refuses a right sample
        with chance a and the wrong one with chance b has b log(b / a) + (1 - b) log((1 - b) / (1 - a)) <= 50 d, whatever it looks at."""
        for name, entropy, power in (("complete6", 0.005, 0.03), ("kite", 0.020, 0.10)):
            g = network(name)
            law, _at = objects.tree_laws(g, False)[0]
            ends = [e[:2] for e in law.edges]

            @functools.lru_cache(None)
            def parts(taken):
                part = list(range(g.n))
                for i in taken:
                    a, c = ends[i]
                    part = [part[a] if x == part[c] else x for x in part]
                return sum(part[a] != part[c] for a, c in ends)

            def chance(tree):
                """Kruskal's method on a random order takes each time an even draw of the edges that still join two parts."""
                @functools.lru_cache(None)
                def rest(taken):
                    return 1.0 if len(taken) == len(tree) else sum(rest(taken | {i}) for i in tree if i not in taken) / parts(taken)
                return rest(frozenset())
            q = {t: chance(t) for t in law.trees}
            self.assertAlmostEqual(math.fsum(q.values()), 1.0, 9)
            d = math.fsum(x * math.log(x / law.trees[t]) for t, x in q.items())
            self.assertAlmostEqual(d, entropy, 3)
            a = tree_law.LEVEL / tree_law.NETWORKS
            self.assertGreater(power * math.log(power / a) + (1 - power) * math.log((1 - power) / (1 - a)), 50 * d)
            # Pearson's statistic of the 100,000 trees of rst_chi_square: its mean is this much past that of a right sample
            draws, df = self.specs["rst_chi_square"]["params"]["draws"], len(q) - 1
            past = draws * math.fsum((x - law.trees[t]) ** 2 / law.trees[t] for t, x in q.items())
            self.assertGreater(past, 10 * math.sqrt(2 * df))

    def test_the_row_leads_to_the_entry_with_more_draws(self):
        g = network("kite")
        told = judged(g, answer(wilson(g)))[2]
        for weighted, more in ((False, "rst_edge_freq"), (True, "rst_edge_freq_weighted")):
            m = {"entry": "rst_valid", "object": SPEC, "params": {"weighted": weighted}}
            for asked, words in ((more, f"; {more} (20,000 draws) refuses laws that pass here"),
                                 ("degree_all", f"; {more} (20,000 draws, not asked here) refuses laws that pass here")):
                text = verify.with_more_draws(SimpleNamespace(manifest=self.manifest, meta={"r": m, "s": {"entry": asked}}), m, told)
                self.assertEqual(text, told + words)
                self.assertLessEqual(len(text), 300)                # rows.jsonl keeps so much of a detail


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
