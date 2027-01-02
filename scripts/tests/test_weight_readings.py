"""A weight of 0.1 can be read as a tenth, the decimal it is written as, or as the double nearest it. The definitions of shortest paths
take the double, those that add weights to see whether they cancel the decimal (data/method.md). The readings part where two paths are
equally long by one and not by the other: in a triangle of 0.1, 0.3 and 0.4 the way round is as long as the direct one in decimals, and
shorter in the doubles taken exactly. No network of the catalogue has such a pair of paths, by the weights or by 1 / weight, so no value
and no verdict of the catalogue hangs on the reading. This holds every network to that, those added later too."""
import heapq
import math
import sys
import unittest
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "harness"))
import common  # noqa: E402

READINGS = {"double": lambda w: Fraction(w), "decimal": lambda w: Fraction(repr(float(w)))}


def whole(lengths):
    """The lengths as whole numbers of a common unit."""
    unit = math.lcm(*(x.denominator for x in lengths))
    return [int(x * unit) for x in lengths]


def tight(n, src, tgt, lengths, directed):
    """For each source, the arcs that lie on a shortest path from it."""
    adj = [[] for _ in range(n)]
    for k, (a, b) in enumerate(zip(src, tgt)):
        if a != b:
            adj[a].append((b, lengths[k], 2 * k))
            if not directed:
                adj[b].append((a, lengths[k], 2 * k + 1))
    out = []
    for s in range(n):
        d, heap = {s: 0}, [(0, s)]
        while heap:
            x, u = heapq.heappop(heap)
            if x == d[u]:
                for v, y, _k in adj[u]:
                    if v not in d or x + y < d[v]:
                        d[v] = x + y
                        heapq.heappush(heap, (x + y, v))
        out.append({k for u in d for v, y, k in adj[u] if d[u] + y == d[v]})
    return out


def parts(n, src, tgt, weights, directed) -> list:
    """The ways of making lengths of the weights under which the two readings give other shortest paths."""
    at = [k for k, w in enumerate(weights) if w > 0]
    src, tgt = [src[k] for k in at], [tgt[k] for k in at]
    out = []
    for name, of in (("weight", lambda x: x), ("1 / weight", lambda x: 1 / x)):
        two = [tight(n, src, tgt, whole([of(read(weights[k])) for k in at]), directed) for read in READINGS.values()]
        if two[0] != two[1]:
            out.append(name)
    return out


class Readings(unittest.TestCase):
    def test_the_triangle_parts_them(self):
        self.assertEqual(parts(3, [0, 1, 0], [1, 2, 2], [0.1, 0.3, 0.4], False), ["weight"])
        self.assertEqual(parts(3, [0, 1, 0], [1, 2, 2], [1.0, 3.0, 4.0], False), [])

    def test_no_network_of_the_catalogue_does(self):
        seen = 0
        for name in common.fixture_names():
            fx = common.load_fixture(name)
            if fx.weighted and fx.weights:
                seen += 1
                self.assertEqual(parts(fx.n, fx.src, fx.tgt, fx.weights, fx.directed), [], name)
        self.assertGreater(seen, 10)


if __name__ == "__main__":
    unittest.main()
