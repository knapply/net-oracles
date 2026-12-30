"""The searches that replaced slower ones (key player sets as bit sets, the prominent pair by a table, Horton's cycles
once each, the full matching without a library) against the slow route on small random networks, each with a planted
fault that the comparison finds."""
import importlib
import itertools
import math
import random
import sys
import tracemalloc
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
common = importlib.import_module("common")
exact_lengths = importlib.import_module("exact_lengths")
groups = importlib.import_module("groups_definition_oracle")
voronoi = importlib.import_module("partitions_exact")
extra = importlib.import_module("centrality_extra_definition_oracle")
structure = importlib.import_module("structure_nx_definition_oracle")

PASSED_OVER = ([(11, 10), (11, 4), (11, 8), (11, 5), (11, 9), (11, 0), (11, 7), (1, 2), (1, 7), (10, 9), (10, 0), (10, 7), (10, 3), (2, 8), (2, 5), (4, 8), (4, 9),
               (4, 7), (4, 3), (8, 3), (5, 0), (5, 7), (9, 0), (0, 3)],
               [3.137975, 3.646235, 3.767812, 0.278182, 0.251431, 1.241563, 2.219409, 1.575967, 1.094599, 2.562486, 0.908906, 2.786084, 0.611126, 4.937699, 0.877777,
               2.23433, 4.779823, 2.839532, 2.055654, 4.933101, 0.524645, 4.877575, 1.275379, 1.057314])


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


def network(n, edges, directed=False, weights=None):
    return common.Fixture("g", n, directed, weights is not None, [], [a for a, _ in edges], [b for _, b in edges], weights)


class Sums(unittest.TestCase):
    """What our own scripts did not finish, or did not find, on the random networks of the fuzz."""

    def test_compactness(self):
        rnd = random.Random(12)
        for fx in networks(120, 12):
            weights = [rnd.choice((.5, -.25, 1.0, 2.75, rnd.uniform(.01, 5))) for _ in fx.src]
            arcs = [(a, b, Fraction(w)) for a, b, w in zip(fx.src, fx.tgt, weights)]
            arcs += [] if fx.directed else [(b, a, w) for a, b, w in arcs]
            d = exact_lengths.distances(fx.n, arcs)
            net = network(fx.n, list(zip(fx.src, fx.tgt)), fx.directed, weights)
            if any(a == b and w < 0 for a, b, w in arcs) or any(d[v][v] < 0 for v in range(fx.n)):
                self.assertTrue(math.isnan(groups.compactness(net, True)[0]))
                continue
            far = [x for i, row in enumerate(d) for j, x in enumerate(row) if i != j and x is not None]
            if 0 not in far:
                self.assertEqual(groups.compactness(net, True), [float(sum((1 / x for x in far), Fraction(0)) / (fx.n * (fx.n - 1)))])
        got = groups.compactness(network(3, [(0, 1), (2, 1)], True, [-1.0, 1.0]), True)[0]
        self.assertEqual((got, math.copysign(1, got)), (0, 1))                 # -1 + 1, and not -0.0
        # a ring of 60 nodes, weights of six decimals: 3,540 distances of no common part but the power of 2
        w = [round(rnd.uniform(.01, 5), 6) for _ in range(60)]
        gone = [sum(map(Fraction, w[:i]), Fraction(0)) for i in range(61)]
        want = sum(1 / (gone[j] - gone[i] if i < j else gone[60] - gone[i] + gone[j]) for i in range(60) for j in range(60) if i != j)
        self.assertEqual(groups.compactness(network(60, [(i, (i + 1) % 60) for i in range(60)], True, w), True), [float(want / 3540)])

    def radii(self, fx):
        """Every distance between two nodes, lengths 1 / (w c), c the edge clustering coefficient, and one beyond them all."""
        near = [{b for a, b in both if a == v} for both in [[*zip(fx.src, fx.tgt), *zip(fx.tgt, fx.src)]] for v in range(fx.n)]
        arcs = []
        for a, b, w in zip(fx.src, fx.tgt, fx.weights):
            x = Fraction(min(len(near[a]), len(near[b])) - 1, len(near[a] & near[b]) + 1) / Fraction(w)
            arcs += [(a, b, x), (b, a, x)]
        found = {x for i, row in enumerate(exact_lengths.distances(fx.n, arcs)) for j, x in enumerate(row) if i != j and x is not None}
        return [*sorted(found), max(found) + 1]

    def test_the_voronoi_search_tries_every_set_of_generators(self):
        """The search, which passes radii over, beside every radius on its own, on small networks with weights."""
        rnd, e, seen = random.Random(3), common.load_area("communities")["voronoi_weighted"]["params"], [0, 0]
        for _ in range(150):
            n = rnd.randint(2, 9)
            edges = [(a, b) for a in range(n) for b in range(a + 1, n) if rnd.random() < .5]
            if not edges:
                continue
            fx = network(n, edges, False, [rnd.choice((2.0, 3.0, 6.0) if _ % 2 else (rnd.uniform(.1, 5),)) for _e in edges])
            memb, q, _radius, ties = voronoi.voronoi(fx, e)
            slow = [voronoi.voronoi(fx, dict(e, radius=r)) for r in self.radii(fx)]
            open_ = any(x[3] for x in slow)
            self.assertEqual(bool(set(ties) - {"radius"}), open_, (edges, fx.weights))
            if not open_:
                best = max(x[1] for x in slow)
                top = {tuple(x[0]) for x in slow if x[1] == best}
                self.assertEqual((q, "radius" in ties), (best, len(top) > 1))
                self.assertIn(tuple(memb), top)
            seen[open_] += 1
        self.assertGreater(min(seen), 20)

    def test_lengths_are_reciprocals_and_not_the_doubles_next_to_them(self):
        """The ends of a path of weights 3, 6, 6, 3 beside one of a single weight 2: 1/3 + 1/6 is 1/2, and 1.0 / 3 + 1.0 / 6 in fractions is not."""
        self.assertNotEqual(Fraction(1.0 / 3) + Fraction(1.0 / 6), Fraction(1, 2))
        # a cycle of 5 nodes, in which no two neighbours share a third: every coefficient is 1, so every length is 1 / w
        fx = network(5, [(0, 1), (1, 2), (0, 3), (3, 4), (4, 2)], False, [3.0, 6.0, 2.0, 50.0, 50.0])
        e = dict(common.load_area("communities")["voronoi_weighted"]["params"], radius=Fraction(1, 2))
        with mock.patch.object(voronoi, "distances", wraps=voronoi.distances) as asked:
            voronoi.voronoi(fx, e)
        d = voronoi.distances(*asked.call_args.args)
        self.assertEqual(d[0][2], d[0][3])

    def test_a_ring_of_124_ends(self):
        rnd = random.Random(5)
        fx = network(124, [(i, (i + 1) % 124) for i in range(124)], True, [rnd.uniform(.1, 5) for _ in range(124)])
        self.assertEqual(len(voronoi.voronoi(fx, common.load_area("communities")["voronoi_weighted"]["params"])[0]), 124)

    def test_python_igraph_is_asked_between_two_distances(self):
        """12 nodes on which igraph's distance between nodes 3 and 11 is a double below the one that the script works out: asked just below that,
        igraph left node 11 out of the search, and the script never saw the best cells (seed 20261229000)."""
        try:
            import igraph
        except ImportError:
            self.skipTest("needs python-igraph")
        self.assertTrue(igraph.__version__)
        edges, weights = PASSED_OVER
        fx, spec = network(12, edges, False, weights), common.load_area("communities")["voronoi_weighted"]
        cells = importlib.import_module("communities_pyigraph_oracle").cell("voronoi_weighted", spec, fx)
        self.assertEqual([int(x) for x in cells], [0, 1, 1, 2, 3, 4, 5, 4, 2, 3, 3, 3])
        self.assertEqual(voronoi.voronoi_values(fx, spec["params"]), [0, 1, 1, 2, 3, 4, 5, 4, 2, 3, 3, 3])

    def test_the_statistics_of_events_do_not_hold_every_matrix(self):
        """400 events of 150 nodes: a matrix of 150 x 150 for each at once would take 72 MB."""
        rnd = random.Random(2)
        edges = [(a, b) for a, b in ((rnd.randrange(150), rnd.randrange(150)) for _ in range(420)) if a != b][:400]
        fx = network(150, edges, True, [1.0] * len(edges))
        spec = common.load_area("readings")["rem_recency_dyad_ties_as_remstats"]
        readings = importlib.import_module("readings_definition_oracle")
        readings.cell("rem_recency_dyad_ties_as_remstats", spec, fx)            # modules and tables read once
        tracemalloc.start()
        self.addCleanup(tracemalloc.stop)
        self.assertIsNotNone(readings.cell("rem_recency_dyad_ties_as_remstats", spec, network(150, edges, True, [1.0] * len(edges))))
        self.assertLess(tracemalloc.get_traced_memory()[1], 20e6)

    def test_loads_and_triads_beside_every_pair(self):
        """The load of a node from each unit on its own, and the triad census from every triple."""
        for fx in networks(60, 7):
            net = network(fx.n, list(zip(fx.src, fx.tgt)), fx.directed)
            arcs = {(a, b) for a, b in zip(net.src, net.tgt)}
            census = []
            for inside in (set(range(net.n)), set(range(0, net.n, 2)), {0}):
                kinds = [structure.triad_type(lambda x, y: (x, y) in arcs, *t) for t in itertools.combinations(range(net.n), 3) if inside & set(t)]
                census += [kinds.count(t) for t in structure.TRIADS]
            self.assertEqual(structure._triads(net, {}), census)
            near = {}
            for a, b in zip(net.src, net.tgt):
                if a != b:
                    near.setdefault(a, set()).add(b)
                    if not net.directed:
                        near.setdefault(b, set()).add(a)
            load = [Fraction(0)] * net.n
            for s in range(net.n):
                far, line = {s: 0}, [s]
                for u in line:
                    for v in near.get(u, ()):
                        if v not in far:
                            far[v] = far[u] + 1
                            line.append(v)
                for t in line[1:]:                                              # a unit from t back to s, split evenly at each node
                    here = {t: Fraction(1)}
                    while far[next(iter(here))] > 1:
                        back = {}
                        for v, x in here.items():
                            before = [u for u in far if far[u] == far[v] - 1 and v in near.get(u, ())]
                            for u in before:
                                back[u] = back.get(u, Fraction(0)) + x / len(before)
                        here = back
                        for v, x in here.items():
                            load[v] += x
            spec = common.load_area("centrality_extra")["cx_load"]
            simple = network(net.n, sorted({(a, b) if net.directed else (min(a, b), max(a, b)) for a, b in zip(net.src, net.tgt) if a != b}), net.directed)
            self.assertEqual([float(x) for x in extra.cell("cx_load", spec, simple)], [float(x) for x in load], (simple.src, simple.tgt, simple.directed))


if __name__ == "__main__":
    unittest.main()
