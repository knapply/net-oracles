"""fuzz/left_out.py: what a script leaves out of the network before it asks the tool is found by asking both ways."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CODE = """
import json, sys
sys.path.insert(0, "fuzz")
import left_out as lo
from pathlib import Path
print("FOUND" + json.dumps([[*k, v] for k, v in lo.left_out([Path(p) for p in sys.argv[1:]]).items()]))
"""
# clustering leaves a loop out itself, spectral_bipartivity counts it, a line graph is made from arcs (refuses edges in a DAG)
PLANT = """
import networkx as nx
ORACLE, AREA = "networkx", "bipartite_nx"
def cell(variant, spec, fx):
    g = nx.Graph()
    g.add_nodes_from(range(fx.n))
    g.add_edges_from((a, b) for a, b in zip(fx.src, fx.tgt) if a != b)
    if variant == "spectral_bipartivity":
        return [nx.transitivity(g), nx.bipartite.spectral_bipartivity(g)]
    if variant == "robins_alexander":
        d = nx.DiGraph(g)
        return [nx.number_strongly_connected_components(d), nx.density(d), nx.is_weakly_connected(d)]
"""


def found(*scripts) -> dict:
    import json
    r = subprocess.run([sys.executable, "-c", CODE, *map(str, scripts)], cwd=ROOT, capture_output=True, text=True)
    line = next((x for x in r.stdout.splitlines() if x.startswith("FOUND")), None)
    if line is None:
        raise AssertionError(r.stderr[-1500:])
    return {(e, t, what): fs for e, t, what, fs in json.loads(line[5:])}


class LeftOut(unittest.TestCase):
    def setUp(self):
        sys.path.insert(0, str(ROOT / "fuzz"))
        import left_out
        self.lo = left_out

    def test_a_planted_script(self):
        """It takes the loops out and makes arcs of the edges; four tools' answers tell what that does."""
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp).resolve() / "planted_left_out_oracle.py"
            p.write_text(PLANT)
            got = found(p)
        b = got["spectral_bipartivity", "networkx", "loops"]
        self.assertEqual(b["transitivity"], ["same"])
        self.assertIn("differs", b["spectral_bipartivity"])
        a = got["robins_alexander", "networkx", "arcs"]
        self.assertEqual((a["is_weakly_connected"], a["number_strongly_connected_components"]), (["refuses"], ["refuses"]))
        self.assertEqual(a["density"], ["same"])                # 2 m of n (n - 1) both ways
        self.assertIn("differs", got["robins_alexander", "networkx", "loops"]["density"])

    def test_the_problems(self):
        lo, key = self.lo, ("m", "networkx", "loops")
        m = {"m": {"oracles": {"networkx": {"call": "nx.f(G)"}}}}
        differs, same = {key: {"f": ["differs", "same"]}}, {key: {"f": ["same"]}}
        row = {key: ("run", "w")}
        self.assertEqual(len(lo.problems(differs, m, {})), 1)
        self.assertEqual(lo.problems(differs, m, row), [])
        self.assertEqual(lo.problems(same, m, {}), [])
        self.assertEqual(len(lo.problems(same, m, row)), 1)                     # a row that nothing calls for
        self.assertEqual(lo.problems(same, m, row, whole=False), [])
        self.assertEqual(lo.problems(same, m, {key: ("read", "w")}), [])        # no Python library: a person read it
        self.assertEqual(len(lo.problems(same, m, {("n", "networkx", "loops"): ("run", "w")})), 1)
        said = {"m": {"oracles": {"networkx": {"call": "nx.f(G without self-loops)"}}}}
        self.assertEqual(lo.problems(differs, said, {}), [])
        self.assertEqual(len(lo.problems(differs, said, row)), 1)
        self.assertFalse(lo.said("arcs", {"oracles": {"t": {"call": "on the undirected network"}}}, "t"))

    def test_every_row_is_printed(self):
        """A row whose page is missing, or holds other words, is refused; so is one under a wrong measure."""
        import left_out_rows as p
        code, esc = "`{}`".format, str
        rows = [dict(entry="a", tool="t", measure="m", what="loops", found="run", words="one"),
                dict(entry="b", tool="t", measure="-", what="loops", found="read", words="two")]
        files = {"m.md": p.on_measure(rows, "m", str.upper, code, esc), "t.md": p.on_tool(rows, "t", code, esc)}
        self.assertIn("- T, `a`: one", files["m.md"])
        self.assertIn("- `b`: two", files["t.md"])
        self.assertEqual(p.unprinted(rows, files, code, esc), [])
        for gone, entry in (("m.md", "a/t"), ("t.md", "b/t")):
            bad = p.unprinted(rows, {**files, gone: "no such words"}, code, esc)
            self.assertEqual(len(bad), 1)
            self.assertIn(entry, bad[0])
        nowhere = dict(rows[0], entry="c", measure="gone", words="three")      # a measure that no page has
        self.assertEqual(len(p.unprinted([*rows, nowhere], files, code, esc)), 1)
        self.assertEqual(self.lo.misplaced(rows, {("a", "t"): "m"}), [])
        self.assertEqual(len(self.lo.misplaced(rows, {("a", "t"): "n", ("b", "t"): "m"})), 2)
        import common
        self.assertEqual(self.lo.misplaced(p.rows(ROOT), self.lo.links(common.load_manifest())), [])

    def test_the_small_scripts(self):
        """The whole list takes some minutes (python fuzz/left_out.py); these are of every library and take seconds."""
        import common
        o = ROOT / "harness" / "oracles"
        got = found(*[o / f"{x}_oracle.py" for x in ("descriptive_networkx", "bipartite_nx_networkx", "nx_order_networkx",
                                                     "traversal_b_pyigraph", "connectivity_pyigraph", "rustworkx")])
        self.assertEqual(self.lo.problems(got, common.load_manifest(), self.lo.register(), whole=False), [])
        for entry in ("clustering_zero", "average_clustering_zero", "transitivity_networkx"):
            self.assertEqual({w for v in got[entry, "networkx", "loops"].values() for w in v}, {"same"}, entry)
        for entry in ("gb_maxflow", "gb_edge_disjoint", "gb_node_disjoint"):
            self.assertFalse([k for k in got if k[0] == entry], entry)          # igraph gets the network as it is
        self.assertEqual(got["pagerank", "rustworkx", "arcs"], {"pagerank": ["refuses"]})
        self.assertIn(("robins_alexander", "networkx", "loops"), self.lo.register())
