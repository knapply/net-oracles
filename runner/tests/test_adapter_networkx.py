"""K2: the NetworkX adapter reproduces every known answer it covers, the load
report matches the catalog, and three planted canaries are flagged."""

import unittest
from fractions import Fraction as F

from runner import known
from runner.adapters import networkx as adapter
from runner.tests import test_known_support as sup


class K2(sup.AdapterCase):
    adapter = adapter
    # NetworkX defines the density of a one-node graph as 0; the known answer is
    # undefined (also declared in runner/catalog/documented.toml). Its density has
    # no loops option, so the loops=true row is unsupported.
    documented = {("single", "density"): "NetworkX defines density 0 for n < 2"}

    def test_k2_known_answers(self):
        self.check()

    def test_load_report_matches_catalog(self):
        graphs, _ = sup.load_catalog()
        for family, params, gid in known.all_graphs():
            g = graphs[gid]
            h = adapter.prepare({"n": g["n"], "source": g["source"], "params": g["params"], "directed": g["directed"]})
            rep = adapter.load_report(h)
            self.assertEqual((rep["loaded_n"], rep["loaded_m"], rep["degree_digest"]),
                             (g["n"], g["m"], g["degree_digest"]), gid)

    def test_canaries_are_flagged(self):
        _, rows = sup.load_catalog()
        row = next(r for r in rows if r["graph"] == "known_path_n8" and r["measure"] == "betweenness_raw")
        h = adapter.prepare({"n": 8, "source": "gen:path", "params": {"n": 8}})
        good = adapter.values("betweenness", adapter.measure("betweenness", row["settings"], h), h)
        self.assertIsNone(sup.compare(row, good))
        # canary 1: one value off by 1e-6 relative
        bad = list(good)
        bad[3] *= 1 + 1e-6
        self.assertIn("value[3]", sup.compare(row, bad))
        # canary 2: values in another node order
        self.assertIn("value[", sup.compare(row, good[::-1][1:] + good[:1]))
        # canary 3: output of another measure on the same graph
        other = adapter.values("degree", adapter.measure("degree", {}, h), h)
        self.assertIsNotNone(sup.compare(row, other))
        # a vector one element short
        self.assertIn("shape", sup.compare(row, good[:-1]))


if __name__ == "__main__":
    unittest.main()
