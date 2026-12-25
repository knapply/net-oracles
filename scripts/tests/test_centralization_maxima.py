"""The divisors of the centralization indices are the largest value of their numerators: over every graph on 4 and 5
nodes and every digraph on 3 and 4 the index reaches 1 and never passes it (topography_definition_oracle.freeman_max).
(Those igraph and sna use for closeness on digraphs are not: test_definition_domains.py.)"""

import itertools
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "harness"))
sys.path.insert(0, str(ROOT / "harness" / "oracles"))

import common  # noqa: E402
import roles_definition_oracle as roles  # noqa: E402
import topography_definition_oracle as top  # noqa: E402

FREEMAN = {
    "closeness": {"measure": "closeness", "mode": "out", "convention": "freeman"},
    "closeness, 0 where a node is not reached": {"measure": "closeness", "mode": "out", "convention": "freeman",
                                                 "unreachable": "zero"},
    "total degree": {"measure": "degree", "mode": "all", "convention": "sna"},
    "out-degree": {"measure": "degree", "mode": "out", "convention": "ucinet"},
    "betweenness": {"measure": "betweenness", "convention": "igraph"},
}


def graphs(n, directed):
    pairs = list(itertools.permutations(range(n), 2) if directed else itertools.combinations(range(n), 2))
    for k in range(1, 1 << len(pairs)):
        edges = [p for i, p in enumerate(pairs) if k >> i & 1]
        yield common.Fixture(name="t", n=n, directed=directed, weighted=False, src=[a for a, _ in edges],
                             tgt=[b for _, b in edges], weights=None, tags=[])


def largest(indices, n, directed):
    out = dict.fromkeys(indices, 0.0)
    for fx in graphs(n, directed):
        for name, e in indices.items():
            v = top.centralization(fx, e)
            if isinstance(v, float) and v == v:
                out[name] = max(out[name], v)
    return out


class Maxima(unittest.TestCase):
    def test_one_is_reached_and_never_passed(self):
        for n, directed in ((4, False), (5, False), (3, True), (4, True)):
            for name, v in largest(FREEMAN, n, directed).items():
                self.assertAlmostEqual(v, 1.0, 12, (name, n, directed))

    def test_eigenvector(self):
        """One edge beside isolated nodes reaches n - 2; no value where two components share the leading eigenvalue."""
        for n in (4, 5):
            values = [v for v in (roles.eigenvector_centralization(fx, True) for fx in graphs(n, False))
                      if v is not None and v == v]
            self.assertAlmostEqual(max(values), 1.0, 9)


if __name__ == "__main__":
    unittest.main()
