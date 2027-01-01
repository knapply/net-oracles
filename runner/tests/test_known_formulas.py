"""K0: the closed forms of runner/known.py equal an exact brute force on the
same graphs, and the generated catalogs are current."""

import unittest
from fractions import Fraction as F

from runner import known
from runner.tests import known_support as sup


class Formulas(unittest.TestCase):
    def test_every_formula_equals_brute_force(self):
        checked = 0
        for family, params, gid in known.all_graphs():
            n, edges = known.generate(family, params)
            want = sup.brute_directed(n, edges) if family in known.DIRECTED else sup.brute(n, edges)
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
                if family in known.DIRECTED:
                    self.assertEqual(sum(v["strong_components"].value), n)
                    continue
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
            self.assertEqual(g["sha256"], known.edge_sha256(edges, family in known.DIRECTED))
            self.assertEqual(g["degree_digest"], known.degree_digest(n, edges))

    def test_a_search_that_reads_finished_components_fails_on_stale_link(self):
        """The fault the family is for: low numbers taken from components already finished. It gives a
        wrong answer for nodes and arcs taken upwards or downwards, whether a library reports the nodes
        it put in no component one by one or as one group; the right method gives a wrong one for none."""
        for params in known.SIZES["stale_link"]:
            n, edges = known.generate("stale_link", params)
            want = known.values("stale_link", params)["strong_components"].value
            for down_nodes in (False, True):
                for down_arcs in (False, True):
                    with self.subTest(params=params, nodes=down_nodes, arcs=down_arcs):
                        self.assertEqual(sup.tarjan(n, edges, down_nodes, down_arcs, False), (want, 0))
                        sizes, left = sup.tarjan(n, edges, down_nodes, down_arcs, True)
                        self.assertNotEqual(sorted(sizes + [1] * left, reverse=True), want)
                        self.assertNotEqual(sorted(sizes + [left] * (left > 0), reverse=True), want)

    def test_node_and_edge_connectivity_part_on_the_windmill(self):
        """The fault the family is for: one of the two connectivities given for the other. Every other
        family has them equal, so without it a library that computes one of them twice passes."""
        apart = set()
        for family, params, _ in known.all_graphs():
            v = known.values(family, params)
            if "node_connectivity" in v and v["node_connectivity"].value != v["edge_connectivity"].value:
                apart.add(family)
        self.assertEqual(apart, {"windmill"})
        two_triangles = known.values("windmill", {"k": 2})
        self.assertEqual((two_triangles["node_connectivity"].value, two_triangles["edge_connectivity"].value), (1, 2))

    def test_a_count_that_is_one_off_is_not_within_its_tolerance(self):
        """The 5 x 7 grid has 10,021,992,194,369 spanning trees (the determinant of its Laplacian without one node,
        in fractions). At 1e-12 of the count a tool that gave ten trees more agreed with it."""
        rows, cols = 5, 7
        n = rows * cols
        lap = [[F(0)] * n for _ in range(n)]
        for r in range(rows):
            for c in range(cols):
                for rr, cc in ((r + 1, c), (r, c + 1)):
                    if rr < rows and cc < cols:
                        i, j = r * cols + c, rr * cols + cc
                        lap[i][j] -= 1; lap[j][i] -= 1; lap[i][i] += 1; lap[j][j] += 1
        m, det = [row[1:] for row in lap[1:]], F(1)
        for k in range(n - 1):
            p = next(i for i in range(k, n - 1) if m[i][k])
            if p != k:
                m[k], m[p], det = m[p], m[k], -det
            det *= m[k][k]
            for i in range(k + 1, n - 1):
                f = m[i][k] / m[k][k]
                m[i] = [x - f * y for x, y in zip(m[i], m[k])]
        k = known.values("grid", {"rows": rows, "cols": cols})["number_of_spanning_trees"]
        self.assertEqual((det, k.value), (10021992194369, 10021992194369))
        tol = known.tolerance(k)
        self.assertTrue(known.within(10021992194368.904, k.value, tol))         # a floating determinant of it (NetworkX)
        for off in (-10, -1, 1, 10):
            self.assertTrue(known.within(float(det + off), k.value, known.FLOAT_TOL))
            self.assertFalse(known.within(float(det + off), k.value, tol), off)
        for family, params, _ in known.all_graphs():                           # and no other row changes
            for label, v in known.values(family, params).items():
                if (family, label) != ("grid", "number_of_spanning_trees") or params != {"rows": rows, "cols": cols}:
                    self.assertEqual(known.tolerance(v), known.EXACT_TOL if v.exact else known.FLOAT_TOL, (family, label))

    def test_three_sizes(self):
        for family, sizes in known.SIZES.items():
            self.assertEqual(len(sizes), 1 if family == "single" else 3)


if __name__ == "__main__":
    unittest.main()
