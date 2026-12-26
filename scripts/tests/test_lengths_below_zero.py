"""Lengths of 0 and below 0. A shortest path exists wherever no walk can go round a cycle of negative length, and
the paths of a pair are then finitely many: a path visits no node twice (a convention of this catalogue, which
harness/listed_paths.py states). The rule is computed from the network (the tag `negative_cycle`), and every measure
that shares out shortest paths is held here to a second route: all simple paths of small networks, enumerated
without any distances, and the shares added up in fractions."""
import importlib
import itertools
import random
import sys
import unittest
from fractions import Fraction
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path[:0] = [str(ROOT / "harness"), str(ROOT / "harness" / "oracles")]
import common  # noqa: E402
import listed_paths  # noqa: E402
import unit  # noqa: E402

core = importlib.import_module("core_definition_oracle")
extra = importlib.import_module("centrality_extra_definition_oracle")
roles = importlib.import_module("roles_definition_oracle")
resilience = importlib.import_module("resilience_definition_oracle")
order = importlib.import_module("nx_order_definition_oracle")


def network(n, edges, directed, weights):
    tags = common.structure_tags(n, edges, directed, weights, None)
    return SimpleNamespace(name="g", n=n, directed=directed, src=[a for a, _ in edges], tgt=[b for _, b in edges],
                           weights=weights, weighted=True, tags=sorted(tags), types=None)


def simple_paths(fx, s, t):
    """Every path s-t that visits no node twice, as (length, nodes, edges): parallel edges apart."""
    out = []

    def go(v, length, nodes, edges):
        if v == t:
            out.append((length, nodes, edges))
            return
        for e, (a, b) in enumerate(zip(fx.src, fx.tgt)):
            for x, y in ((a, b),) if fx.directed else ((a, b), (b, a)):
                if x == v and y not in nodes:
                    go(y, length + Fraction(fx.weights[e]), nodes + (y,), edges + (e,))
    go(s, Fraction(0), (s,), ())
    return out


def shortest_paths(fx):
    """{(s, t): its shortest paths}, by looking at every path."""
    out = {}
    for s, t in itertools.permutations(range(fx.n), 2):
        every = simple_paths(fx, s, t)
        if every:
            least = min(p[0] for p in every)
            out[s, t] = [p for p in every if p[0] == least]
    return out


def walks_have_no_least(fx):
    """A closed walk of negative length that a walk between two nodes can pass, looked for among the simple
    cycles (a closed walk of negative length holds one)."""
    n = fx.n
    for s in range(n):
        around = [Fraction(w) for a, b, w in zip(fx.src, fx.tgt, fx.weights) if a == b == s]
        for e, (a, b) in enumerate(zip(fx.src, fx.tgt)):
            for x, y in ((a, b),) if fx.directed else ((a, b), (b, a)):
                if x != y and y == s:
                    around += [p[0] + Fraction(fx.weights[e]) for p in simple_paths(fx, s, x)]
        if any(x < 0 for x in around) and any(a != b and s in (a, b) for a, b in zip(fx.src, fx.tgt)):
            return True
    return False


def share(paths, held):
    """Added up over the pairs: the share of the pair's shortest paths for which held(nodes, edges)."""
    return sum((Fraction(sum(1 for _, v, e in ps if held(v, e)), len(ps)) for ps in paths.values()), Fraction(0))


def cases(simple):
    rnd = random.Random(20)
    for i in range(400):
        n, directed = rnd.randint(2, 6), i % 4 != 0
        pairs = [(a, b) for a in range(n) for b in range(n) if a != b and (directed or a < b)]
        edges = (rnd.sample(pairs, min(len(pairs), rnd.randint(1, 10))) if simple
                 else [rnd.choice(pairs) for _ in range(rnd.randint(1, 9))])
        if not simple and rnd.random() < 0.3:
            edges.append((0, 0))
        yield network(n, edges, directed, [float(rnd.choice([-1, 0, 0, 1, 1, 2])) for _ in edges])


class Lengths(unittest.TestCase):
    def check(self, functions, simple=False):
        seen = {"value": 0, "none": 0, "below": 0}
        for fx in cases(simple):
            none = "negative_cycle" in fx.tags
            self.assertEqual(none, walks_have_no_least(fx), (fx.src, fx.tgt, fx.weights, fx.directed))
            paths = {} if none else shortest_paths(fx)
            for got, want in functions:
                if none:
                    try:
                        value = got(fx)
                    except unit.Declined:
                        value = None
                    self.assertTrue(value is None or all(x != x for x in value), (value, fx))
                    continue
                want_values = [float(x) for x in want(fx, paths)]
                self.assertEqual(len(got(fx)), len(want_values))
                for x, y in zip(got(fx), want_values):
                    self.assertAlmostEqual(x, y, 12, (fx.src, fx.tgt, fx.weights, fx.directed))
            seen["none" if none else "value"] += 1
            seen["below"] += not none and "negative_weights" in fx.tags
        self.assertGreater(min(seen.values()), 20, seen)

    @staticmethod
    def half(fx):
        return 1 if fx.directed else 2

    def nodes(self, fx, paths):
        return [share(paths, lambda v, e, x=x: x in v[1:-1]) / self.half(fx) for x in range(fx.n)]

    def edges(self, fx, paths):
        return [share(paths, lambda v, e, x=x: x in e) / self.half(fx) for x in range(len(fx.src))]

    def outside(self, fx, paths):
        members = set(resilience.group_members(fx.n))
        far = {p: ps for p, ps in paths.items() if not members & set(p)}
        return [share(far, lambda v, e: members & set(v)) / self.half(fx)]

    NODES = staticmethod(lambda fx: core.betweenness(fx, True, False))
    EDGES = staticmethod(lambda fx: roles.edge_betweenness(fx, True, False, False))

    def test_betweenness_of_nodes_and_edges(self):
        self.check([(self.NODES, self.nodes), (self.EDGES, self.edges),
                    (lambda fx: extra.betweenness(fx, {"weighted": True}), self.nodes)])

    def test_group_betweenness(self):
        spec = {"params": {"fn": "group", "measure": "betweenness", "weighted": True, "normalized": False},
                "oracles": {"definition": {}}}
        self.check([(lambda fx: resilience.cell("e", spec, fx), self.outside)])

    def test_subsets_and_percolation(self):
        def subset(fx, paths):
            some = {(s, t): ps for (s, t), ps in paths.items() if s % 2 == 0 and t % 3 == 0}
            return [share(some, lambda v, e, x=x: x in v[1:-1]) for x in range(fx.n)]

        def percolated(fx, paths):
            x = [Fraction((37 * v) % 11, 10) for v in range(fx.n)]
            return [sum(x[s] / (sum(x) - x[v]) * Fraction(sum(1 for _, nodes, _ in ps if v in nodes[1:-1]), len(ps))
                        for (s, t), ps in paths.items()) / (fx.n - 2) for v in range(fx.n)]
        e = {"weighted": True, "sources": "even", "targets": "thirds", "rescale": "sets", "parallel": "collapse"}
        self.check([(lambda fx: extra.betweenness(fx, e), subset)], simple=True)
        with mock.patch.object(sys.modules[__name__], "cases",
                               lambda simple, all_cases=cases: (g for g in all_cases(simple) if g.n > 3)):
            self.check([(lambda fx: extra.percolation(fx, {"weighted": True}), percolated)], simple=True)

    def test_the_prominent_group(self):
        def best(fx, paths):
            if fx.n < 3:
                return [float("nan")]
            return [max(share(paths, lambda v, e, c=c: set(c) & set(v))
                        for c in itertools.combinations(range(fx.n), 3)) / self.half(fx)]
        with mock.patch.object(sys.modules[__name__], "cases",
                               lambda simple, all_cases=cases: (g for g in all_cases(simple) if g.n > 2)):
            self.check([(lambda fx: order.prominent_weighted_value(fx, 3), best)], simple=True)

    def test_the_two_searches_for_the_prominent_group_agree(self):
        """Where every length is above 0 the products and the listed paths give one value."""
        rnd = random.Random(4)
        for i in range(30):
            pairs = [(a, b) for a in range(7) for b in range(7) if a != b and (i % 2 or a < b)]
            edges = rnd.sample(pairs, 11)
            fx = network(7, edges, bool(i % 2), [float(rnd.randint(1, 3)) for _ in edges])
            adj = [{} for _ in range(7)]
            for a, b, w in zip(fx.src, fx.tgt, fx.weights):
                adj[a][b] = int(w)
                if not fx.directed:
                    adj[b][a] = int(w)
            self.assertAlmostEqual(order.prominent_weighted_value(fx, 3)[0],
                                   float(order._listed_prominent(adj, 3) / self.half(fx)), 12)

    def test_counting_walks_is_caught(self):
        """The plant: with no arc taken for one of length 0 or below, the scripts count walks."""
        spec = {"params": {"fn": "group", "measure": "betweenness", "weighted": True, "normalized": False},
                "oracles": {"definition": {}}}
        with mock.patch.object(listed_paths, "needed", lambda arcs: False):
            with self.assertRaises((AssertionError, ZeroDivisionError)):
                self.check([(lambda fx: resilience.cell("e", spec, fx), self.outside)])
        with mock.patch.object(listed_paths, "without", lambda arcs, members: arcs):
            with self.assertRaises(AssertionError):
                self.check([(lambda fx: resilience.cell("e", spec, fx), self.outside)])

    def test_a_blanket_rule_is_caught(self):
        """The plant: any length below 0 taken for a negative cycle, the rule there was before."""
        with mock.patch.object(common, "closes_negative_cycle", lambda n, e, d, w: any(x < 0 for x in w)):
            with self.assertRaises(AssertionError):
                self.check([(self.NODES, self.nodes)])

    def test_the_real_network_with_one_arc_below_zero(self):
        """real_small_bea_use71 has an arc of -156, 118 of length 0 and no negative cycle; senate_month is
        undirected with ties below 0."""
        bea, senate = (common.load_fixture(f"real_small_{x}") for x in ("bea_use71", "senate_month"))
        self.assertIn("negative_weights", bea.tags)
        self.assertNotIn("negative_cycle", bea.tags)
        self.assertIn("negative_cycle", senate.tags)
        edges = {}                      # the measure from NetworkX's own list of paths, on shortest-path arcs
        for a, b, w in zip(bea.src, bea.tgt, bea.weights):
            if a != b:
                edges[a, b] = min(w, edges.get((a, b), w))
        import networkx as nx
        G = nx.DiGraph()
        G.add_nodes_from(range(bea.n))
        G.add_weighted_edges_from((a, b, int(w)) for (a, b), w in edges.items())
        total = [Fraction(0)] * bea.n
        for s in range(bea.n):
            d = nx.single_source_bellman_ford_path_length(G, s)
            tight = nx.DiGraph((a, b) for a, b, w in G.edges.data("weight") if a in d and d[a] + w == d[b])
            for t in d:
                if t != s:
                    ps = list(nx.all_simple_paths(tight, s, t))
                    for p in ps:
                        for v in p[1:-1]:
                            total[v] += Fraction(1, len(ps))
        for x, y in zip(core.betweenness(bea, True, False), total):
            self.assertAlmostEqual(x, float(y), 9)


if __name__ == "__main__":
    unittest.main()
