"""The subtree-size recursion of the Lukes definition oracle against its enumeration over edge
subsets, on random trees small enough to enumerate."""

import random
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "harness"))
sys.path.insert(0, str(ROOT / "harness" / "oracles"))

import community_nx_definition_oracle as lukes  # noqa: E402


def enumerate_best(n, edges, cap):
    best = 0
    for mask in range(1 << len(edges)):
        kept = [edges[i] for i in range(len(edges)) if mask >> i & 1]
        if len(kept) <= best:
            continue
        parent = list(range(n))

        def find(x):
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x

        for a, b in kept:
            parent[find(a)] = find(b)
        sizes = {}
        for v in range(n):
            sizes[find(v)] = sizes.get(find(v), 0) + 1
        if max(sizes.values()) <= cap:
            best = len(kept)
    return best


class LukesSizes(unittest.TestCase):
    def test_recursion_equals_enumeration(self):
        rng = random.Random(5)
        for _ in range(150):
            n = rng.randint(1, 13)
            perm = list(range(n))
            rng.shuffle(perm)
            edges = sorted(tuple(sorted((perm[rng.randrange(v)], perm[v]))) for v in range(1, n))
            for cap in (1, 2, 3, 4):
                self.assertEqual(lukes.lukes_by_sizes(n, edges, cap),
                                 enumerate_best(n, edges, cap), (n, edges, cap))


if __name__ == "__main__":
    unittest.main()
