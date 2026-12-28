"""The generator produces every class of input a tool may read differently. The classes are looked for in
the graphs themselves, not in the drawn parameters, over the seeds a few weeks of nights draw; the plant
(a family list without the step that makes a class) shows that the count sees it missing."""
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path[:0] = [str(ROOT / "fuzz"), str(ROOT / "harness")]
import generators as G  # noqa: E402


def twice(g):
    """An undirected pair listed in both orientations."""
    seen = set(g.edges)
    return not g.directed and any(a != b and (b, a) in seen for a, b in g.edges)


def ws(g):
    return g.weights or []


CLASSES = {
    "two modes interleaved": lambda g: g.types is not None and g.types != sorted(g.types),
    "two modes in order": lambda g: g.types is not None and len(set(g.types)) == 2 and g.types == sorted(g.types),
    "a parallel edge in both orientations": twice,
    "an undirected edge from the larger node": lambda g: not g.directed and any(a > b for a, b in g.edges),
    "a negative weight that is not whole": lambda g: any(w < 0 and w % 1 for w in ws(g)),
    "zero and negative weights together": lambda g: any(w < 0 for w in ws(g)) and any(w == 0 for w in ws(g)),
    "weights over eight orders of magnitude": lambda g: ws(g) and min(ws(g)) > 0 and max(ws(g)) > 1e8 * min(ws(g)),
    "tied weights": lambda g: len(set(ws(g))) < len(ws(g)),
    "loops": lambda g: any(a == b for a, b in g.edges),
    "no edges": lambda g: g.n > 0 and not g.edges,
    "no nodes": lambda g: g.n == 0,
}


def counts(tier, seeds):
    c = dict.fromkeys(CLASSES, 0)
    for s in seeds:
        g = G.draw(s, tier, G.FAMILIES[s % len(G.FAMILIES)])
        for k, f in CLASSES.items():
            c[k] += bool(f(g))
    return c


class Classes(unittest.TestCase):
    def test_every_class_is_drawn(self):
        """At least once in every 300 graphs, about six nights of the default plan."""
        for k, n in counts("small", range(3000)).items():
            self.assertGreaterEqual(n, 10, k)

    def test_a_planted_missing_class_is_seen(self):
        with mock.patch.object(G, "twist", lambda rng, n, edges, directed, types: (edges, types, {})), \
                mock.patch.object(G, "WEIGHT_KINDS", ["none", "int", "negative", "with_zero"]):
            c = counts("small", range(1500))
        for k in ("two modes interleaved", "a negative weight that is not whole",
                  "zero and negative weights together", "weights over eight orders of magnitude"):
            self.assertEqual(c[k], 0, k)

    def test_a_twist_keeps_the_graph(self):
        """The types follow their nodes: every edge of a two-mode graph still joins the two modes."""
        for s in range(400):
            g = G.draw(s, "small", "bipartite")
            self.assertTrue(all(g.types[a] != g.types[b] for a, b in g.edges), s)


if __name__ == "__main__":
    unittest.main()
