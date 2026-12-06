"""K0: the closed forms of runner/known.py equal an exact brute force on the
same graphs, and the generated catalogs are current."""

import unittest
from fractions import Fraction as F

from runner import known
from runner.tests import test_known_support as sup


class Formulas(unittest.TestCase):
    def test_every_formula_equals_brute_force(self):
        checked = 0
        for family, params, gid in known.all_graphs():
            n, edges = known.generate(family, params)
            want = sup.brute(n, edges)
            for label, k in known.values(family, params).items():
                with self.subTest(graph=gid, measure=label):
                    self.assertIn(label, want, "brute force has no value to compare")
                    self.assertEqual(known.flat(k.value), known.flat(want[label]))
                    checked += 1
        self.assertGreater(checked, 400)

    def test_identities(self):
        for family, params, gid in known.all_graphs():
            n, edges = known.generate(family, params)
            v = known.values(family, params)
            with self.subTest(graph=gid):
                self.assertEqual(sum(v["degree"].value), 2 * len(edges))
                self.assertEqual(sum(v["triangles"].value) % 3, 0)
                self.assertEqual(sum(v["connected_components"].value), n)

    def test_catalog_current(self):
        for path, text in known.build().items():
            self.assertEqual(path.read_text(), text, f"{path} is stale: run python3 -m runner.known gen")

    def test_checksums_recomputed(self):
        graphs, _ = sup.load_catalog()
        for family, params, gid in known.all_graphs():
            n, edges = known.generate(family, params)
            g = graphs[gid]
            self.assertEqual((g["n"], g["m"]), (n, len(edges)))
            self.assertEqual(g["sha256"], known.edge_sha256(edges))
            self.assertEqual(g["degree_digest"], known.degree_digest(n, edges))

    def test_three_sizes(self):
        for family, sizes in known.SIZES.items():
            self.assertEqual(len(sizes), 1 if family == "single" else 3)


if __name__ == "__main__":
    unittest.main()
