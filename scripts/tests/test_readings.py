"""harness/oracles/readings_definition_oracle.py: each reading is one a declaration uses, computed on
the network as the tool reads it, and the steps do what their names say."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
for p in (ROOT / "harness" / "oracles", ROOT / "harness"):
    sys.path.insert(0, str(p))
import common  # noqa: E402
import readings_definition_oracle as r  # noqa: E402


def net(edges, n=4, directed=False):
    src, tgt, w = zip(*edges)
    return common.Fixture(name="t", n=n, directed=directed, weighted=True, src=list(src), tgt=list(tgt),
                          weights=[float(x) for x in w], tags=[])


def ties(fx):
    return list(zip(fx.src, fx.tgt, fx.weights))


class Readings(unittest.TestCase):
    def test_every_reading_is_used_by_the_tool_it_names(self):
        """No reading without a declaration of its own tool for the entry it reads."""
        man = common.load_manifest()
        for k, v in man.items():
            p = v["params"]
            if p.get("fn") != "reading":
                continue
            self.assertIn(p["of"], man, k)
            self.assertIn(p["tool"], man[p["of"]]["oracles"], k)
            uses = [o for w in man.values() for o, b in w["oracles"].items()
                    if any(e.get("same_as") == f"definition/{k}" for e in b.get("expect", []))]
            self.assertIn(p["tool"], uses, k)
            self.assertTrue(set(p.get("graph", [])) <= set(r.STEPS), k)
            self.assertTrue(p.get("rule") is None or p["rule"] in r.RULES, k)

    def test_steps(self):
        fx = net([(0, 1, 2), (1, 0, 3), (1, 1, 5), (2, 3, 0)])
        self.assertEqual([w for _a, _b, w in ties(r.STEPS["one_edge"](fx))][0], 2.0)
        self.assertEqual(ties(r.STEPS["last_edge"](fx))[0][2], 3.0)
        self.assertEqual(ties(r.STEPS["sum_edges"](fx))[0][2], 5.0)
        self.assertNotIn(1, [a for a, b, _w in ties(r.STEPS["no_loops"](fx)) if a == b])
        self.assertEqual(len(r.STEPS["no_zero_weights"](fx).src), 3)
        self.assertEqual(ties(fx), [(0, 1, 2.0), (1, 0, 3.0), (1, 1, 5.0), (2, 3, 0.0)])     # not changed in place
        arcs = net([(0, 1, 2), (1, 0, 3)], directed=True)
        self.assertEqual(len(r.STEPS["one_edge"](arcs).src), 2)       # two arcs are no parallel pair

    def test_two_readings_of_a_network_have_two_names(self):
        fx = net([(0, 1, 2), (1, 0, 3)])
        self.assertNotEqual(r.STEPS["one_edge"](fx).name, r.STEPS["last_edge"](fx).name)

    def test_values_go_back_to_the_edges_as_given(self):
        fx = net([(0, 1, 2), (1, 0, 3), (2, 3, 1), (1, 1, 1)])
        read = net([(0, 1, 5), (2, 3, 1)])
        self.assertEqual(r.per_edge(fx, read, [6.0, 1.0], "each", 0.0), [6.0, 6.0, 1.0, 0.0])
        self.assertEqual(r.per_edge(fx, read, [6.0, 1.0], "share", 0.0), [3.0, 3.0, 1.0, 0.0])

    def test_no_value_where_undefined(self):
        man = common.load_manifest()
        k = "bb_mlf_as_backbone"
        fx = net([(0, 1, 2), (1, 2, 3)])
        self.assertIsNotNone(r.cell(k, man[k], fx))
        fx.tags.append("negative_weights")
        self.assertIsNone(r.cell(k, man[k], fx))


if __name__ == "__main__":
    unittest.main()
