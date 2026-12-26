"""The searches that replaced slower ones (key player sets as bit sets, the prominent pair by a table, Horton's cycles
once each, the full matching without a library) against the slow route on small random networks, each with a planted
fault that the comparison finds."""
import importlib
import itertools
import math
import random
import sys
import unittest
from fractions import Fraction
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path[:0] = [str(ROOT / "harness"), str(ROOT / "harness" / "oracles")]
resilience = importlib.import_module("resilience_definition_oracle")
order = importlib.import_module("nx_order_definition_oracle")
cycles = importlib.import_module("cycles_definition_oracle")
bipartite = importlib.import_module("bipartite_nx_definition_oracle")


def networks(count, seed, least=4, directed=None):
    rnd = random.Random(seed)
    for i in range(count):
        n, d = rnd.randint(least, 8), i % 2 == 0 if directed is None else directed
        edges = [(rnd.randrange(n), rnd.randrange(n)) for _ in range(rnd.randint(1, 14))]
        yield SimpleNamespace(name=f"g{i}", n=n, directed=d, src=[a for a, _ in edges], tgt=[b for _, b in edges],
                              weights=[float(rnd.randint(1, 4)) for _ in edges], weighted=True, tags=[], types=None)


class Searches(unittest.TestCase):
    def sets(self):
        for fx in networks(60, 1):
            for measure, k, m in (("fragmentation", 2, 1), ("distance_fragmentation", 2, 1), ("m_reach", 3, 1),
                                  ("m_reach", 2, 2)):
                spec = {"measure": measure, "k": k, "m": m}
                slow = [resilience.kpp(fx, spec, list(s), {}) for s in itertools.combinations(range(fx.n), k)]
                fast = [math.nan if x is None else float(x) for x in resilience.every_set(fx, spec)]
                self.assertEqual(len(slow), len(fast))
                for x, y in zip(slow, fast):
                    self.assertAlmostEqual(x, y, 13, (measure, fx.src, fx.tgt, fx.directed))

    def test_key_player_sets(self):
        self.sets()

    def test_a_ball_that_stops_early_is_caught(self):
        real = resilience.balls
        with mock.patch.object(resilience, "balls", lambda succ, out=(), last=None: real(succ, out, last or 1)):
            with self.assertRaises(AssertionError):
                self.sets()

    def lengths(self):
        for fx in networks(60, 2):
            arcs = resilience.arcs(fx, "out", True)
            for gone in (frozenset(), frozenset([1])):
                d = resilience.distance_matrix(fx.n, arcs, gone, True)
                plain = [[Fraction(0) if i == j and i not in gone else math.inf for j in range(fx.n)]
                         for i in range(fx.n)]
                for a, b, w in arcs:
                    if a not in gone and b not in gone and a != b:
                        plain[a][b] = min(plain[a][b], w)
                for k, i, j in itertools.product(range(fx.n), repeat=3):
                    plain[i][j] = min(plain[i][j], plain[i][k] + plain[k][j])
                self.assertEqual([[math.inf if x is resilience.INF else x for x in row] for row in d], plain)

    def test_distances_by_dijkstra(self):
        self.lengths()
        with mock.patch.object(resilience, "by_dijkstra", lambda n, arcs, gone: resilience.distance_matrix(n, arcs)):
            with self.assertRaises(AssertionError):
                self.lengths()

    def pairs(self):
        for fx in networks(80, 3):
            adj, searches = order._path_counts(fx)
            every = {g: order._group_betweenness(adj, searches, set(g))[0]
                     for g in itertools.combinations(range(fx.n), 2)}
            best, groups, _, _ = order._best_groups(fx, 2)
            self.assertEqual((best, groups), (max(every.values()), [g for g, x in every.items() if x == max(every.values())]))

    def test_the_prominent_pair(self):
        self.pairs()

    def test_a_pair_left_out_is_caught(self):
        real = order._near_best_pairs
        with mock.patch.object(order, "_near_best_pairs", lambda n, s: real(n, s)[:1]):
            order._BEST["key"] = None
            with self.assertRaises(AssertionError):
                self.pairs()
        order._BEST["key"] = None

    def bases(self):
        """The least total weight of a cycle basis: over all simple cycles by weight, the independent ones."""
        for fx in networks(60, 4, directed=False):
            found, m = [], len(fx.src)
            for r in range(1, m + 1):
                for some in itertools.combinations(range(m), r):
                    degree = [0] * fx.n
                    for e in some:
                        degree[fx.src[e]] += 1
                        degree[fx.tgt[e]] += 1
                    if all(x % 2 == 0 for x in degree):
                        found.append((sum(fx.weights[e] for e in some), sum(1 << e for e in some)))
                if m > 10:
                    break
            if m > 10:
                continue
            basis, weights = [], []
            for w, bits in sorted(found):
                for b in basis:
                    bits = min(bits, bits ^ b)
                if bits:
                    basis.append(bits)
                    weights.append(w)
            self.assertEqual(sorted(cycles.horton_weights(fx, True)), weights, (fx.src, fx.tgt, fx.weights))

    def test_cycle_bases(self):
        self.bases()
        with mock.patch.object(cycles, "components", lambda fx: 0):
            with self.assertRaises(AssertionError):
                self.bases()

    def matchings(self, search):
        rnd = random.Random(5)
        for _ in range(150):
            a, b = rnd.randint(1, 4), rnd.randint(4, 5)
            edges = [(u, a + v) for u in range(a) for v in range(b) if rnd.random() < 0.5]
            cost = [rnd.randint(1, 9) for _ in edges]
            price = dict(zip(edges, cost))
            totals = [sum(price[u, a + v] for u, v in enumerate(p)) for p in itertools.permutations(range(b), a)
                      if all((u, a + v) in price for u, v in enumerate(p))]
            got = search(a + b, list(range(a)), edges, cost)
            self.assertEqual(None if got is None else got[0], min(totals, default=None), (edges, cost))

    def test_full_matchings(self):
        self.matchings(bipartite.least_full_matching)

        def greedy(n, small, edges, cost):
            taken, total = set(), 0
            for u in small:
                free = [(c, v) for (x, v), c in zip(edges, cost) if x == u and v not in taken]
                if not free:
                    return None
                total, taken = total + min(free)[0], taken | {min(free)[1]}
            return total, []
        with self.assertRaises(AssertionError):
            self.matchings(greedy)


if __name__ == "__main__":
    unittest.main()
