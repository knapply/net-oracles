"""Right answers that a check of a candidate's object once refused, and right answers of tools on random graphs with
weights in tenths, ties, parallel edges and loops: a tool adds its weights in floating point, reads loops its own way
and may answer any of several equals (runner/objects.py)."""
import importlib.util
import itertools
import math
import random
import unittest
from unittest import mock

from runner import objects, optima, standing
from runner.tests.test_objects import flags

HAVE = {x: importlib.util.find_spec(x) is not None for x in ("networkx", "igraph")}


def drawn(rng, n, p, weights=None, loops=0):
    """A connected undirected graph: a random tree, each other pair with probability p, `loops` self-loops and as
    many copies of edges."""
    edges = [(rng.randrange(v), v) for v in range(1, n)]
    edges += [(a, c) for a, c in itertools.combinations(range(n), 2) if (a, c) not in edges and rng.random() < p]
    for _ in range(loops):
        edges += [(rng.randrange(n),) * 2, rng.choice(edges)]
    return objects.Graph(n, False, [(a, c, rng.choice(weights) if weights else 1.0) for a, c in edges], bool(weights))


def float_distances(g):
    """The closure as a tool has it: Floyd and Warshall's sums in floating point."""
    d = [[0.0 if i == j else math.inf for j in range(g.n)] for i in range(g.n)]
    for a, c, w in g.edges:
        if a != c:
            d[a][c] = d[c][a] = min(w, d[a][c])
    for k, i, j in itertools.product(range(g.n), repeat=3):
        d[i][j] = min(d[i][j], d[i][k] + d[k][j])
    return d


TENTHS = [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7]


class Tours(unittest.TestCase):
    def test_the_smallest_tour_once_refused(self):
        g = objects.Graph(4, False, [(0, 1, 0.1), (1, 2, 0.4), (1, 3, 0.5), (0, 2, 0.5)], True)
        for tour in ([0, 1, 2, 3, 0], [0, 1, 3, 2, 0], [0, 2, 1, 3, 0]):
            self.assertEqual(flags("closed_tour", g, [2.0] + list(map(float, tour))), [1.0], tour)

    def test_a_longer_tour_is_refused(self):
        g = objects.Graph(4, False, [(0, 1, 0.1), (1, 2, 0.1), (2, 3, 0.1), (3, 0, 0.1)], True)
        self.assertEqual(flags("closed_tour", g, [0.4, 0.0, 1.0, 2.0, 3.0, 0.0]), [1.0])
        self.assertEqual(flags("closed_tour", g, [0.6, 0.0, 2.0, 1.0, 3.0, 0.0]), [0.0])
        near = objects.Graph(4, False, [(0, 1, 1.0), (1, 2, 1.0), (2, 3, 1.0), (3, 0, 1.0), (0, 2, 1.0),
                                        (1, 3, 1.0 + 1e-7)], True)
        self.assertEqual(flags("closed_tour", near, [4.0 + 1e-7, 0.0, 2.0, 1.0, 3.0, 0.0]), [0.0])

    def test_every_shortest_tour_of_floating_sums(self):
        rng, once = random.Random(4), 0
        for _ in range(150):
            g = drawn(rng, rng.randint(3, 6), 0.4, TENTHS + [1 / 3, 2 / 3], rng.randint(0, 1))
            d = float_distances(g)
            tours = {p: sum(d[a][c] for a, c in zip((0,) + p, p + (0,))) for p in itertools.permutations(range(1, g.n))}
            least = min(tours.values())
            for p, x in tours.items():
                if x == least:
                    self.assertEqual(flags("closed_tour", g, [x, 0.0, *map(float, p), 0.0]), [1.0], (g.edges, p))
                    once += 1
                elif x > least * (1 + 1e-6):
                    self.assertEqual(flags("closed_tour", g, [x, 0.0, *map(float, p), 0.0]), [0.0], (g.edges, p))
        self.assertGreater(once, 300)


class Labels(unittest.TestCase):
    WEIGHTED = {"weighted": True}

    def test_the_smallest_labelling_once_refused(self):
        # node 0: 0.7 to its own label, 0.5 + 0.2 to the other
        g = objects.Graph(4, False, [(0, 1, 0.7), (0, 2, 0.5), (0, 3, 0.2), (2, 3, 1.0)], True)
        self.assertEqual(flags("label_prop_fixed_point", g, [0.0, 0.0, 1.0, 1.0], self.WEIGHTED), [1.0])
        less = objects.Graph(4, False, [(0, 1, 0.7), (0, 2, 0.5), (0, 3, 0.2001), (2, 3, 1.0)], True)
        self.assertEqual(flags("label_prop_fixed_point", less, [0.0, 0.0, 1.0, 1.0], self.WEIGHTED), [0.75])

    @unittest.skipUnless(HAVE["networkx"], "networkx not installed")
    def test_networkx_on_weights_in_tenths(self):
        import networkx as nx
        rng = random.Random(9)
        for i in range(300):
            g = drawn(rng, rng.randint(3, 9), 0.5, TENTHS)
            net = nx.Graph()
            net.add_nodes_from(range(g.n))
            net.add_weighted_edges_from(g.edges)
            lab = [0.0] * g.n
            for k, part in enumerate(nx.community.asyn_lpa_communities(net, weight="weight", seed=i)):
                for v in part:
                    lab[v] = float(k)
            self.assertEqual(flags("label_prop_fixed_point", g, lab, self.WEIGHTED), [1.0], g.edges)


class LeidenWithLoops(unittest.TestCase):
    MODULARITY = {"objective": "modularity"}

    def test_the_smallest_partition_once_refused(self):
        g = objects.Graph(6, False, [(a, c, 1.0) for a, c in
                                     [(1, 4), (4, 4), (0, 5), (5, 1), (1, 3), (2, 4), (3, 0), (0, 3)]])
        self.assertEqual(flags("groups_connected", g, [0.0, 1.0, 2.0, 0.0, 2.0, 1.0], self.MODULARITY), [1.0])

    def test_groups_that_a_merger_improves_in_every_reading(self):
        g = objects.Graph(4, False, [(0, 1, 1.0), (1, 2, 1.0), (2, 3, 1.0), (3, 3, 1.0), (0, 1, 1.0)])
        self.assertEqual(flags("groups_connected", g, [0.0, 1.0, 2.0, 2.0], self.MODULARITY)[0], 1 / 3)

    @unittest.skipUnless(HAVE["igraph"], "igraph not installed")
    def test_igraph_on_graphs_with_loops_and_copies(self):
        import igraph
        rng = random.Random(3)
        for _ in range(1500):
            n = rng.randint(3, 9)
            edges = [(rng.randrange(n), rng.randrange(n)) for _ in range(rng.randint(2, 14))]
            if all(a == c for a, c in edges):
                continue
            random.seed(rng.randrange(10**6))
            for name, how in (("modularity", {}), ("cpm", {"resolution": 0.05})):
                lab = igraph.Graph(n=n, edges=edges).community_leiden(
                    objective_function="CPM" if name == "cpm" else name, n_iterations=30, **how).membership
                g = objects.Graph(n, False, [(a, c, 1.0) for a, c in edges])
                self.assertEqual(flags("groups_connected", g, list(map(float, lab)), dict(how, objective=name)), [1.0],
                                 (name, edges, lab))


class Length(unittest.TestCase):
    """How long an answer may be follows from the graph."""

    def test_every_maximal_clique_of_the_graph_with_the_most(self):
        g = objects.Graph(24, False, [(a, c, 1.0) for a, c in itertools.combinations(range(24), 2) if a // 3 != c // 3])
        flat = [-math.inf, 2.0 * 3**8]
        for _ in range(2):
            for pick in itertools.product(range(3), repeat=8):
                flat += [8.0] + [3.0 * i + k for i, k in enumerate(pick)]
        self.assertGreater(len(flat), objects.FREE_NUMBERS)
        self.assertEqual(objects.evaluate({"check": "maximal_cliques_twice"}, g, {}, flat), [1.0])

    def test_one_too_long_is_wrong_and_one_the_runner_does_not_read_is_undecided(self):
        path = objects.Graph(6, False, [(i, i + 1, 1.0) for i in range(5)])
        with self.assertRaises(objects.TooLarge):
            objects.evaluate({"check": "cycle_basis"}, path, {}, [0.0] * 200_000)
        big = objects.Graph(5000, False, [(0, 1, 1.0)] * 5000)
        with mock.patch.object(objects, "READ_NUMBERS", 150_000), self.assertRaises(objects.NotDecided):
            objects.evaluate({"check": "cycle_basis"}, big, {}, [0.0] * 200_000)

    def test_a_tree_of_two_nodes_fits(self):
        self.assertGreaterEqual(objects.most_numbers(objects.Graph(2, False, [(0, 1, 1.0)])), 55 * 3)


def first_fit(g, order):
    adj, col = g.simple_adj(), {}
    for v in order:
        col[v] = next(c for c in range(g.n) if all(col.get(w) != c for w in adj[v]))
    return [float(col[v]) for v in range(g.n)]


class Orders(unittest.TestCase):
    """Largest first and DSATUR are held to their own order, exactly: every order of the nodes of small graphs is tried."""

    def test_the_smallest_colouring_of_another_order(self):
        path = objects.Graph(3, False, [(0, 1, 1.0), (1, 2, 1.0)])
        for col in ([1.0, 0.0, 1.0], [7.0, 3.0, 7.0], [0.0, 1.0, 0.0]):              # the names of colours are not read
            self.assertEqual(flags("greedy_color_valid", path, col, {"strategy": "largest_first"}), [1.0, 1.0], col)
        # with a node apart: node 1 is first by degree, so the node apart shares its colour, not that of the ends
        apart = objects.Graph(4, False, [(0, 1, 1.0), (1, 2, 1.0)])
        for col, right in ((first_fit(apart, range(4)), 0.0), ([1.0, 0.0, 1.0, 0.0], 1.0)):
            self.assertEqual(flags("greedy_color_valid", apart, col, {"strategy": "largest_first"}), [right, 1.0], col)
        # the path 0-1-3-2 in index order: node 2 is coloured before any neighbour of it
        path = objects.Graph(4, False, [(0, 1, 1.0), (1, 3, 1.0), (2, 3, 1.0)])
        for col, right in ((first_fit(path, range(4)), 0.0), ([0.0, 1.0, 1.0, 0.0], 1.0)):
            self.assertEqual(flags("greedy_color_valid", path, col, {"strategy": "saturation_largest_first"})[0], right, col)

    def by_brute_force(self, adj, col, strategy):
        same = lambda x: len(set(zip(x, col))) == len(set(x)) == len(set(col))  # noqa: E731
        n = len(adj)
        for order in itertools.permutations(range(n)):
            got = {}
            for i, v in enumerate(order):
                key = ((lambda w: len(adj[w])) if strategy == "largest_first" else
                       lambda w: len({got[x] for x in adj[w] if x in got}))
                if key(v) < max(map(key, order[i:])):
                    break
                got[v] = next(c for c in range(n) if all(got.get(w) != c for w in adj[v]))
            else:
                if same([got[v] for v in range(n)]):
                    return True
        return False

    def test_against_every_order(self):
        rng, seen = random.Random(2), {True: 0, False: 0}
        for _ in range(120):
            n = rng.randint(3, 6)
            g = objects.Graph(n, False, [(a, c, 1.0) for a, c in itertools.combinations(range(n), 2) if rng.random() < 0.5])
            col = first_fit(g, rng.sample(range(n), n))
            for strategy in ("largest_first", "saturation_largest_first"):
                right = self.by_brute_force(g.simple_adj(), col, strategy)
                got = flags("greedy_color_valid", g, col, {"strategy": strategy})
                self.assertEqual(got[0], float(right), (g.edges, col, strategy))
                seen[right] += 1
        self.assertGreater(min(seen.values()), 20)

    @unittest.skipUnless(HAVE["networkx"], "networkx not installed")
    def test_the_degree_may_count_arcs(self):
        import networkx as nx
        rng = random.Random(7)
        for _ in range(200):
            n = rng.randint(3, 8)
            edges = [(rng.randrange(n), rng.randrange(n)) for _ in range(rng.randint(3, 14))]
            for kind in (nx.DiGraph, nx.MultiDiGraph, nx.MultiGraph, nx.Graph):
                net = kind(edges)
                net.add_nodes_from(range(n))
                g = objects.Graph(n, net.is_directed(), [(a, c, 1.0) for a, c in edges])
                col = first_fit(g, sorted(range(n), key=lambda v: -net.degree(v)))
                self.assertEqual(flags("greedy_color_valid", g, col, {"strategy": "largest_first"}), [1.0, 1.0], edges)

    @unittest.skipUnless(HAVE["networkx"], "networkx not installed")
    def test_networkx_with_ties(self):
        import networkx as nx
        rng = random.Random(6)
        for i in range(60):
            n = rng.choice((8, 15, 30))
            net = nx.gnp_random_graph(n, rng.choice((0.1, 0.3, 0.6)), seed=i)
            g = objects.Graph(n, False, [(a, c, 1.0) for a, c in net.edges])
            for strategy in ("largest_first", "saturation_largest_first"):
                col = nx.greedy_color(net, strategy)
                lines = [float(col[v]) for v in range(n)]
                self.assertEqual(flags("greedy_color_valid", g, lines, {"strategy": strategy}), [1.0, 1.0], (i, strategy))
                self.assertEqual(standing.of({"check": "greedy_color_valid"}, g, {"strategy": strategy}, lines, [1.0, 1.0]), "")

    def test_a_search_cut_short_is_valid_only(self):
        g = objects.Graph(3, False, [(0, 1, 1.0), (1, 2, 1.0)])
        with mock.patch.object(objects, "ORDER_WORK", 0):
            params = {"strategy": "saturation_largest_first"}
            self.assertEqual(flags("greedy_color_valid", g, [0.0, 1.0, 0.0], params), [1.0, 1.0])
            self.assertIn("not settled", standing.of({"check": "greedy_color_valid"}, g, params, [0.0, 1.0, 0.0], [1.0, 1.0]))


class Trees(unittest.TestCase):
    """Fifty trees drawn at random are as many different ones as chance allows (objects.sample_unlikely)."""

    def sample(self, g, trees):
        picks = [tuple(map(float, trees[i % len(trees)])) for i in range(50)]
        lines = picks + picks[:5]
        return flags("spanning_trees_valid", g, lines), standing.of({"check": "spanning_trees_valid"}, g, {}, lines, [1.0, 1.0])

    def test_two_trees_in_turn(self):
        ring = objects.Graph(6, False, [(i, (i + 1) % 6, 1.0) for i in range(6)] + [(0, 3, 1.0), (1, 4, 1.0)])
        trees = [t for t in itertools.combinations(range(8), 5)
                 if objects.acyclic(6, [ring.edges[i][:2] for i in t], False)]
        for k in (1, 2, 3, 4):
            self.assertEqual(self.sample(ring, trees[:k])[0], [1.0, 0.0], k)
        self.assertEqual(self.sample(ring, trees), ([1.0, 1.0], ""))
        mostly = [trees[0]] * 40 + trees[1:11]                              # eleven trees, one of them 40 times
        self.assertEqual(self.sample(ring, mostly)[0], [1.0, 0.0])

    def test_two_of_the_three_trees_of_a_triangle(self):
        """Each has one chance in three, and 50 draws leave one out in 5e-9 of all samples (runner/tree_law.py)."""
        three = objects.Graph(3, False, [(0, 1, 1.0), (1, 2, 1.0), (2, 0, 1.0)])
        self.assertEqual(self.sample(three, [(0, 1), (1, 2), (0, 2)]), ([1.0, 1.0], ""))
        self.assertEqual(self.sample(three, [(0, 1), (1, 2)])[0], [1.0, 0.0])

    def test_fair_samples_are_accepted(self):
        rng = random.Random(12)
        for _ in range(60):
            g = drawn(rng, rng.randint(3, 6), 0.4, loops=rng.randint(0, 1))
            pairs = [i for i, (a, c, _w) in enumerate(g.edges) if a != c]
            trees = [t for t in itertools.combinations(pairs, g.n - 1)
                     if objects.acyclic(g.n, [g.edges[i][:2] for i in t], False)]
            self.assertEqual(self.sample(g, [rng.choice(trees) for _ in range(50)])[0], [1.0, 1.0], g.edges)


class Copies(unittest.TestCase):
    """One answer given again for a method that has no rule of its own."""

    def test_the_greedy_matching_as_the_path_growing_one(self):
        # greedy takes 1-4 (weight 3) and then 0-2; no path that grows from any node leaves these two
        g = objects.Graph(5, False, [(0, 2, 1.0), (3, 4, 2.0), (2, 3, 1.0), (0, 3, 1.0), (1, 4, 3.0), (1, 3, 2.0)], True)
        greedy, spec = [2.0, 0.0, 4.0], {"check": "two_matchings_valid"}
        self.assertEqual(flags("two_matchings_valid", g, greedy * 2), [1.0] * 3)
        self.assertIn("the greedy one again", standing.of(spec, g, {}, greedy * 2, [1.0] * 3))
        other = next(m for m in itertools.combinations(range(6), 2) if objects.grows(g, m))
        grown = greedy + [2.0, *map(float, other)]
        self.assertEqual(flags("two_matchings_valid", g, grown), [1.0] * 3)
        self.assertEqual(standing.of(spec, g, {}, grown, [1.0] * 3), "")
        one = objects.Graph(2, False, [(0, 1, 1.0)])                          # both methods give the one edge
        self.assertEqual(standing.of(spec, one, {}, [1.0, 0.0] * 2, [1.0] * 3), "")

    def test_one_tour_five_times(self):
        rng, copied = random.Random(8), 0
        for _ in range(40):
            g = drawn(rng, 8, 0.3, TENTHS)
            d, unit = objects.closure(g)
            tours = [(0,) + p for p in itertools.islice(itertools.permutations(range(1, 8)), 0, None, 7)]
            best = objects.shortest_known(g, d)
            for t in tours:
                x = optima.length_of(d, list(t))
                lines = [x / unit, *map(float, t), 0.0] * 5
                if flags("five_closed_tours", g, lines) == [1.0] * 5:
                    why = standing.of({"check": "five_closed_tours"}, g, {}, lines, [1.0] * 5)
                    self.assertEqual(why == "", objects.no_more(x, best), (g.edges, t, why))
                    copied += "again" in why
                    break
        self.assertGreater(copied, 0)


class Divisions(unittest.TestCase):
    def test_groups_are_counted_before_the_search(self):
        """Wrong whatever ties: one group, every node alone, labels at random, on a graph whose ties cut the search short."""
        g = objects.Graph(12, False, [(a, c, 1.0) for a, c in itertools.combinations(range(12), 2)])
        rng = random.Random(1)
        with mock.patch.object(objects, "GN_WORK", 1):
            for name, lines in (("one group", [(0.0,) * 3] * 12), ("alone", [(float(v),) * 3 for v in range(12)]),
                                ("random", [tuple(float(rng.randrange(4)) for _ in range(3)) for _ in range(12)]),
                                ("two at every level", [(float(v == 0),) * 3 for v in range(12)]),
                                ("not nested", [(float(v == 0), float((v == 1) + 2 * (v == 2)),
                                                 float(min(v, 3))) for v in range(12)])):
                self.assertEqual(flags("girvan_newman", g, lines, {"level": 3}), [0.0], name)
                self.assertEqual(flags("girvan_newman", g, [ln[:1] for ln in lines], {"k": 5}), [0.0], name)
            with self.assertRaises(objects.NotDecided):                    # possible as far as counting goes
                flags("girvan_newman", g, [tuple(float(min(v, i)) for i in (1, 2, 3)) for v in range(12)], {"level": 3})

    def test_a_wrong_division_is_wrong_where_no_reference_was_computed(self):
        from runner.tests.test_guarded import settle
        from runner.tests.test_objects import _harness, graph_of
        for fixture in ("real_small_bea_use71", "real_small_state_migration"):
            g = graph_of(_harness().load_fixture(fixture))
            flat = [-math.inf, float(g.n)] + [3.0, 0.0, 0.0, 0.0] * g.n
            for decl in (None, "undefined"):
                row = settle("girvan_newman", flat, [1.0], graph=g, params={"level": 3}, decl=decl)
                self.assertEqual(str(row.outcome), "mismatch.value", (fixture, decl))


if __name__ == "__main__":
    unittest.main()
