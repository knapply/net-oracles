"""Right answers that a rule of the judge called wrong, and wrong ones that it passed: each case with its network, the
exact value by fractions, the answer as a program in double precision writes it, and a wrong answer beside it."""
import math
import sys
import unittest
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from runner import objects, proven  # noqa: E402


def in_doubles_vitality(n, ties):
    """Closeness vitality as the entry says, in double precision: the sum of all distances (each unordered pair once), then
    that of the network without the node, then the difference. Floyd and Warshall's recurrence on the lengths as they are held."""
    def index(keep):
        d = {(a, c): 0.0 if a == c else math.inf for a in keep for c in keep}
        for a, c, w in ties:
            if a in keep and c in keep:
                d[a, c] = d[c, a] = min(d[a, c], w)
        for k in keep:
            for a in keep:
                for c in keep:
                    d[a, c] = min(d[a, c], d[a, k] + d[k, c])
        total = 0.0
        for a in keep:
            for c in keep:
                if a < c:
                    total += d[a, c]
        return total
    whole = index(list(range(n)))
    return [whole - index([u for u in range(n) if u != v]) for v in range(n)]


class ClosenessVitalityOnLengths(unittest.TestCase):
    """A triangle 0-1, 1-2, 0-2 whose long side is as long as the other two twice over: without node 1 the one distance left is
    the long side, and with it the three distances add up to the same, so the vitality of node 1 is what two equal sums leave."""
    rule = staticmethod(proven.AGAIN["dm_closeness_vitality_weighted"])

    def test_sums_that_cancel_leave_their_rounding(self):
        ties = [(0, 1, 100000.1), (1, 2, 200000.2), (0, 2, 600000.6)]
        a, c, far = (Fraction(repr(w)) for _a, _c, w in ties)
        self.assertEqual((a + c + (a + c)) - far, 0)                      # as the weights are written: 600000.6 - 600000.6
        held = [Fraction(w) for _a, _c, w in ties]                        # as they are held: within 1.2e-10 of 0
        self.assertLess(abs(2 * (held[0] + held[1]) - held[2]), Fraction(12, 10**11))
        got = in_doubles_vitality(3, ties)
        self.assertEqual(got, [400000.4000000001, 1.1641532182693481e-10, 500000.5000000001])
        g = objects.Graph(3, False, ties, True)
        self.assertEqual(self.rule(g, got), "")
        # each ordered pair added and the sum halved (NetworkX's Wiener index, and the definition's value here), and the exact one
        self.assertEqual(self.rule(g, [400000.4, 5.820766091346741e-11, 500000.5]), "")
        self.assertEqual(self.rule(g, [400000.4, 0.0, 500000.5]), "")
        for wrong in ([400000.4, 1e-6, 500000.5], [400000.4, -1e-6, 500000.5], [400000.4 * (1 + 1e-9), 0.0, 500000.5],
                      [500000.5, 0.0, 400000.4], [400000.4, math.nan, 500000.5]):
            self.assertTrue(self.rule(g, wrong), wrong)

    def test_weights_that_are_exact_in_doubles(self):
        """2^40 and 2^-14 are held as written, and their sum is not: it has 55 binary places. The vitality of node 1 is
        2 (2^40 + 2^-14) - 2^41 = 2^-13, and a program that adds in doubles gets 0: 2^40 + 2^-14 rounds to 2^40."""
        ties = [(0, 1, 2.0 ** 40), (1, 2, 2.0 ** -14), (0, 2, 2.0 ** 41)]
        self.assertEqual([Fraction(repr(w)) for _a, _c, w in ties], [Fraction(2) ** 40, Fraction(1, 2 ** 14), Fraction(2) ** 41])
        due = 2 * (Fraction(2) ** 40 + Fraction(1, 2 ** 14)) - Fraction(2) ** 41
        self.assertEqual(due, Fraction(1, 2 ** 13))
        got = in_doubles_vitality(3, ties)
        self.assertEqual(got[1], 0.0)
        g = objects.Graph(3, False, ties, True)
        self.assertEqual(self.rule(g, got), "")
        self.assertEqual(self.rule(g, [got[0], float(due), got[2]]), "")
        self.assertTrue(self.rule(g, [got[0], 1.0, got[2]]))
        self.assertTrue(self.rule(g, [got[0] * (1 + 1e-9), 0.0, got[2]]))

    def test_light_weights_have_no_room_of_heavy_ones(self):
        """Two nodes and one tie of 1e-13: the one distance is the vitality of either node (without it nothing is left). An
        answer ten times that lies within a flat 1e-12 of it."""
        g = objects.Graph(2, False, [(0, 1, 1e-13)], True)
        self.assertEqual(in_doubles_vitality(2, g.edges), [1e-13, 1e-13])
        self.assertEqual(self.rule(g, [1e-13, 1e-13]), "")
        for wrong in ([1e-13, 1e-12], [0.0, 1e-13], [1e-13, 1e-13 * (1 + 1e-9)]):
            self.assertTrue(self.rule(g, wrong), wrong)


def in_doubles_modularity_matrix(n, arcs):
    """A - k_out k_in' / m in double precision, the arcs added in their order."""
    a = [[0.0] * n for _ in range(n)]
    for u, v, w in arcs:
        a[u][v] += w
    out, into = [sum(r) for r in a], [sum(r[v] for r in a) for v in range(n)]
    m = sum(out)
    return [a[u][v] - out[u] * into[v] / m for u in range(n) for v in range(n)]


class ModularityMatrixWithWeights(unittest.TestCase):
    """Arcs 0>1 a, 1>2 2a, 0>2 6a, 1>0 a, 2>1 2a: node 1 sends 3a, node 2 receives 8a, and 12a is sent in all, so the arc
    1>2 weighs what is expected of it, 3a 8a / 12a = 2a, and its cell of the matrix is what two equal numbers leave."""
    arcs = staticmethod(lambda a: [(0, 1, a), (1, 2, 2 * a), (0, 2, 6 * a), (1, 0, a), (2, 1, 2 * a)])

    def test_a_cell_that_cancels_leaves_its_rounding(self):
        arcs = [(0, 1, 100000.1), (1, 2, 200000.2), (0, 2, 600000.6), (1, 0, 100000.1), (2, 1, 200000.2)]
        a = Fraction("100000.1")
        self.assertEqual([Fraction(repr(w)) for *_e, w in arcs], [a, 2 * a, 6 * a, a, 2 * a])
        self.assertEqual(2 * a - (a + 2 * a) * (2 * a + 6 * a) / (12 * a), 0)
        held = [Fraction(w) for *_e, w in arcs]                           # as the weights are held: within 1e-10 of 0
        self.assertLess(abs(held[1] - (held[1] + held[3]) * (held[1] + held[2]) / sum(held)), Fraction(1, 10**10))
        got = in_doubles_modularity_matrix(3, arcs)
        self.assertNotEqual(got[5], 0.0)
        self.assertLess(abs(got[5]), 1e-10)
        g = objects.Graph(3, True, arcs, True)
        for entry in ("gm_modularity_weighted", "gmx_modularity_weighted"):
            rule = proven.AGAIN[entry]
            self.assertEqual(rule(g, got), "", entry)
            self.assertEqual(rule(g, got[:5] + [4.850638409455618e-12] + got[6:]), "", entry)      # the definition's own value
            self.assertEqual(rule(g, got[:5] + [0.0] + got[6:]), "", entry)
            for wrong in (got[:5] + [1e-6] + got[6:], got[:5] + [-1e-6] + got[6:], [got[0] * (1 + 1e-9)] + got[1:],
                          got[:1] + [got[2], got[1]] + got[3:], got[:5] + [math.nan] + got[6:]):
                self.assertTrue(rule(g, wrong), (entry, wrong))

    def test_light_weights_have_no_room_of_heavy_ones(self):
        """One tie of 1e-13 between two nodes: k = (w, w), m = 2w, and the matrix is -w/2 on the diagonal and w/2 beside it.
        Ten times that lies within a flat 1e-12 of it."""
        g = objects.Graph(2, False, [(0, 1, 1e-13)], True)
        for entry in ("gm_modularity_weighted", "gmx_modularity_weighted"):
            rule = proven.AGAIN[entry]
            self.assertEqual(rule(g, [-5e-14, 5e-14, 5e-14, -5e-14]), "", entry)
            for wrong in ([-5e-14, 5e-13, 5e-14, -5e-14], [0.0, 5e-14, 5e-14, -5e-14], [-5e-14, 5e-14 * (1 + 1e-9), 5e-14, -5e-14]):
                self.assertTrue(rule(g, wrong), (entry, wrong))


if __name__ == "__main__":
    unittest.main()
