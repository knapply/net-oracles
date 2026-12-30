"""scripts/tool_order.py: an answer that hangs on how a network is written is listed, and one that does not is not."""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "harness"), str(ROOT / "scripts")]
import renaming  # noqa: E402
import tool_order as to  # noqa: E402


class Moved(unittest.TestCase):
    def test_kinds(self):
        self.assertEqual(to.moved([("a", ["node"]), ("b", ["node", "graph"]), ("c", [])], False), ["c"])
        self.assertEqual(to.moved([("a", ["line"]), ("b", ["graph", "node"]), ("c", ["node"])], True), ["c"])

    def test_what_the_manifest_makes_of_it(self):
        both, alone = {"oracles": {"definition": {}, "networkx": {}}}, {"oracles": {"networkx": {}, "pyigraph": {}}}
        self.assertEqual(to.made_of_it(both, "networkx", set(), ["a"]), "definition")
        self.assertEqual(to.made_of_it(alone, "networkx", {"b"}, ["a", "b"]), "OPEN")
        self.assertEqual(to.made_of_it(alone, "networkx", {"a", "b"}, ["a", "b"]), "one source")
        held = {"oracles": {"networkx": {"expect": [{"property": "cut_tree_valid"}]}, "pyigraph": {}}}
        self.assertEqual([to.made_of_it(held, t, set(), ["a"]) for t in ("networkx", "pyigraph")], ["held", "OPEN"])

    def test_rows_alone_leave_the_nodes_their_numbers(self):
        with tempfile.TemporaryDirectory() as d:
            src = ROOT / "harness" / "fixtures" / "kite"
            same, other = (renaming.rename_network(src, Path(d) / str(x), "1", x) for x in (True, False))
            ties = [{tuple(sorted(map(int, ln.split(",")[:2]))) for ln in (p / "edges.csv").read_text().split()[1:]}
                    for p in (src, Path(d) / "True")]
            self.assertEqual(ties[0], ties[1])
            self.assertNotEqual((src / "edges.csv").read_text(), (Path(d) / "True" / "edges.csv").read_text())
        self.assertEqual(same.perm, sorted(same.perm))
        self.assertNotEqual(other.perm, sorted(other.perm))


if __name__ == "__main__":
    unittest.main()
