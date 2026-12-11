"""The load proof's edge digest: it binds which edges, their direction and their weights, and not
the order they are listed in."""
import random
import unittest

from runner import graphio, run as rm
from runner.schema import Status

E = [(0, 1, 2.5), (1, 2, 0.5), (2, 3, 1.5), (3, 4, 4.0), (4, 0, 0.25), (0, 2, 3.0)]


class EdgeDigest(unittest.TestCase):
    def d(self, edges, directed=True, weighted=True):
        return graphio.edge_digest(edges, directed, weighted)

    def test_order_independent(self):
        shuffled = list(E)
        random.Random(1).shuffle(shuffled)
        self.assertEqual(self.d(E), self.d(shuffled))

    def test_undirected_orientation_is_not_a_difference(self):
        flipped = [(b, a, w) for a, b, w in E]
        self.assertEqual(self.d(E, directed=False), self.d(flipped, directed=False))

    def test_direction(self):
        self.assertNotEqual(self.d(E), self.d([(b, a, w) for a, b, w in E]))

    def test_weights(self):
        self.assertNotEqual(self.d(E), self.d([(a, b, 1.0) for a, b, _ in E]))
        self.assertNotEqual(self.d(E), self.d(E[:-1] + [(0, 2, 3.0000000000000004)]))

    def test_which_edges_with_the_same_degrees(self):
        swapped = [(0, 2, 2.5), (1, 2, 0.5), (2, 3, 1.5), (3, 4, 4.0), (4, 0, 0.25), (0, 1, 3.0)]
        self.assertEqual(sorted(graphio.degree_sequence(5, E)), sorted(graphio.degree_sequence(5, swapped)))
        self.assertEqual(graphio.degree_digest(graphio.degree_sequence(5, E)),
                         graphio.degree_digest(graphio.degree_sequence(5, swapped)))
        self.assertNotEqual(self.d(E), self.d(swapped))

    def test_relabelled_nodes(self):
        self.assertNotEqual(self.d(E), self.d([((a + 1) % 5, (b + 1) % 5, w) for a, b, w in E]))

    def test_parallel_edges_count_as_often_as_held(self):
        self.assertNotEqual(self.d(E), self.d(E + [E[0]]))

    def test_weights_ignored_when_unweighted_and_flags_bound(self):
        plain = [(a, b) for a, b, _ in E]
        self.assertEqual(self.d(plain, True, False), self.d([(a, b, 9.0) for a, b in plain], True, False))
        self.assertNotEqual(self.d(plain, True, False), self.d(plain, False, False))

    def test_negative_zero_is_zero(self):
        self.assertEqual(self.d([(0, 1, -0.0)]), self.d([(0, 1, 0.0)]))


class CheckLoad(unittest.TestCase):
    g = {"n": 5, "m": 6}

    def resp(self, **kw):
        r = {"loaded_n": 5, "loaded_m": 6, "degree_digest": "dd", "edge_digest": "ed"}
        r.update(kw)
        return r

    def test_equal_passes(self):
        rm.check_load(self.resp(), self.g, "dd", "ed")

    def test_wrong_edges_fail(self):
        with self.assertRaises(rm.CellFail) as cm:
            rm.check_load(self.resp(edge_digest="xx"), self.g, "dd", "ed")
        self.assertEqual(cm.exception.status, Status.wrong_input)
        self.assertIn("edge digest differs", cm.exception.detail)

    def test_no_digest_to_compare_fails(self):
        with self.assertRaises(rm.CellFail) as cm:
            rm.check_load(self.resp(), self.g, "dd", None)
        self.assertEqual(cm.exception.status, Status.wrong_input)


if __name__ == "__main__":
    unittest.main()
