"""Right answers that a check of a candidate's object once refused, and right answers of tools on random graphs with
weights in tenths, ties, parallel edges and loops: a tool adds its weights in floating point, reads loops its own way
and may answer any of several equals (runner/objects.py)."""
import importlib.util
import itertools
import math
import random
import unittest
from unittest import mock

from runner import objects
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


if __name__ == "__main__":
    unittest.main()
