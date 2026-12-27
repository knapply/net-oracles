"""What a definition does where it could fall silent: on a network of thousands of nodes in one line, ring or star, on
the network without nodes, and where a function of it has no value to give (harness/unit.py answer, nothing).

    python3 -m unittest discover -s fuzz/tests -v
"""
import sys
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "fuzz"), str(ROOT / "harness")]
import common  # noqa: E402
import triage  # noqa: E402
import unit  # noqa: E402

N = 5000
SHAPES = {"line": [(v, v + 1) for v in range(N - 1)], "ring": [(v, (v + 1) % N) for v in range(N)],
          "star": [(0, v) for v in range(1, N)]}


def network(edges, n: int = N) -> common.Fixture:
    return common.Fixture("plant", n, False, False, [], [a for a, _ in edges], [b for _, b in edges], None)


def script(cell, oracle: str = "definition"):
    return types.SimpleNamespace(ORACLE=oracle, cell=cell)


def farthest(variant, spec, fx):
    """A search that calls itself at every step along the network."""
    near: dict = {}
    for a, b in zip(fx.src, fx.tgt):
        near.setdefault(a, []).append(b)
        near.setdefault(b, []).append(a)
    seen = set()

    def visit(v):
        seen.add(v)
        deep = 0
        for w in near[v]:
            if w not in seen:
                deep = max(deep, visit(w))
        return 1 + deep
    return [visit(0)]


class LongNetworks(unittest.TestCase):
    def test_a_search_as_deep_as_the_network_has_room(self):
        before = sys.getrecursionlimit()
        for shape, deep in (("line", N), ("ring", N), ("star", 2)):
            self.assertEqual(unit.answer(script(farthest), "", {}, network(SHAPES[shape])), [deep], shape)
        self.assertEqual(sys.getrecursionlimit(), before)

    def test_a_tool_keeps_the_limit_of_its_users(self):
        with self.assertRaises(RecursionError):
            unit.answer(script(farthest, "networkx"), "", {}, network(SHAPES["line"]))
        self.assertEqual(unit.answer(script(farthest, "networkx"), "", {}, network(SHAPES["star"])), [2])

    def test_definitions_that_stopped_there(self):
        for name, entry, shape, due in (("traversal_b", "gb_broadcast_time", "line", [N - 1.0]),
                                        ("traversal_b", "gb_broadcast_time", "star", [N - 1.0]),
                                        ("steiner", "steiner_kou", "line", None), ("steiner", "steiner_kou", "ring", None),
                                        ("steiner", "steiner_kou", "star", None)):
            mod = unit.load_unit(unit.ORACLES_DIR / f"{name}_definition_oracle.py")
            rows = unit.answer(mod, entry, unit.manifest_of(mod)[entry], network(SHAPES[shape]))
            self.assertTrue(rows == due if due else rows, (entry, shape))


class NothingToGive(unittest.TestCase):
    def test_the_reason_of_a_helper_is_that_of_the_cell(self):
        def cell(variant, spec, fx):
            return unit.nothing("no ties") if spec else None
        with self.assertRaisesRegex(unit.Declined, "^no ties$"):
            unit.answer(script(cell), "", {"a": 1}, network([], 3))
        self.assertIsNone(unit.answer(script(cell), "", {}, network([], 3)))       # silent, which the triage calls unknown

    def test_a_value_found_otherwise_stands(self):
        def cell(variant, spec, fx):
            return unit.nothing("no ties") or [0.0]
        self.assertEqual(unit.answer(script(cell), "", {}, network([], 3)), [0.0])

    def test_without_nodes_a_definition_declines_and_a_tool_fails(self):
        def cell(variant, spec, fx):
            return [min(fx.src)]
        with self.assertRaisesRegex(unit.Declined, "^no nodes$"):
            unit.answer(script(cell), "", {}, network([], 0))
        for oracle, n in (("networkx", 0), ("definition", 3)):
            with self.assertRaises(ValueError):
                unit.answer(script(cell, oracle), "", {}, network([], n))

    def test_no_silence_of_a_definition_is_listed(self):
        self.assertEqual([k for k in triage.load_silences()[1] if k[0] == "definition"], [])


if __name__ == "__main__":
    unittest.main()
