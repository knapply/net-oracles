"""The one rule for a zero divisor (scripts/zero_division.py), each alarm with a planted fault.

    python3 -m unittest discover -s scripts/tests -p 'test_zero_division.py'
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import zero_division as zd  # noqa: E402

SOURCE = '''
def share(k, total, weighted):
    w = 1 if weighted else k
    return 0.0 if total == 0 else w / total

def mean(xs):
    out = []
    n = len(xs)
    if n == 0:
        out.append(1.0)
    else:
        out.append(sum(xs) / n)
    return out

def off(i, j):
    return 0 if i == j else i + j
'''
SITE = ("m", "share", "total == 0", "0")


def entry(call, **more):
    return {"oracles": {"definition": {"call": call, **more}}}


def row(rule, what, words, why="NetworkX and igraph both give 0"):
    return {"rule": rule, "what": what, "words": words, "why": why}


class Marks(unittest.TestCase):
    def setUp(self):
        self.taken = []
        self.names = {"__zero_division__": lambda site, value: (self.taken.append(tuple(site)), value)[1]}
        exec(compile(zd.marked(SOURCE, "m"), "m", "exec"), self.names)

    def test_a_constant_beside_a_quotient_is_recorded(self):
        self.assertEqual(self.names["share"](2, 0, True), 0.0)
        self.assertEqual(self.taken, [SITE])
        self.assertEqual(self.names["mean"]([]), [1.0])
        self.assertEqual(self.taken[1:], [("m", "mean", "n == 0", "1")])

    def test_a_quotient_an_option_and_a_plain_constant_are_not(self):
        self.assertEqual(self.names["share"](2, 4, False), 0.5)
        self.names["share"](2, 4, True)
        self.names["mean"]([1])
        self.names["off"](1, 1)
        self.assertEqual(self.taken, [])


class Problems(unittest.TestCase):
    def test_a_nan_the_text_is_silent_on(self):
        silent, says = entry("closed / connected paths"), entry("closed / connected paths; no value without one")
        for taken, nan in (({"t": {("nan",)}}, set()), ({}, {"t"})):
            self.assertEqual(len(zd.problems({"t": silent}, taken, nan, [])), 1)
            self.assertEqual(zd.problems({"t": says}, taken, nan, []), [])

    def test_an_entry_speaks_through_the_one_it_names(self):
        both = {"path_mean": entry("mean, 0 / 0 without a pair"), "path_mean_in": entry("as path_mean, incoming")}
        self.assertEqual(zd.problems(both, {"path_mean_in": {("nan",)}}, set(), []), [])

    def test_a_number_needs_its_rule(self):
        """The plant: a definition that gives 0 at a zero divisor, first silently, then by a row whose words
        the text does not hold."""
        m, taken = {"t": entry("closed / connected paths")}, {"t": {SITE}}
        self.assertIn("does not say whether", " ".join(zd.problems(m, taken, set(), [])))
        said = [row("convention", "t", "0 without a path")]
        self.assertIn("does not hold", " ".join(zd.problems(m, taken, set(), said)))
        m["t"] = entry("closed / connected paths; 0 without a path")
        self.assertEqual(zd.problems(m, taken, set(), said), [])
        self.assertEqual(zd.problems(m, taken, set(), [row("site", "m.share", "total == 0 -> 0")]), [])

    def test_a_row_nothing_needs_and_a_row_without_a_reason(self):
        m = {"t": entry("x")}
        self.assertEqual(len(zd.problems(m, {}, set(), [row("convention", "t", "x"), row("site", "m.f", "a -> 0")])), 2)
        bad = zd.problems(m, {"t": {SITE}}, set(), [row("convention", "t", "x", "so"), row("habit", "u", "x")])
        self.assertEqual(len(bad), 2, bad)

    def test_a_row_of_a_stopped_script_is_not_called_stale(self):
        """What the clock cut off depends on the machine; a row of another script is still refused."""
        rows = [row("site", "m.f", "a -> 0"), row("site", "other.f", "a -> 0")]
        self.assertEqual(len(zd.problems({"t": entry("x")}, {}, set(), rows, {"t", "m"})), 1)


class Tree(unittest.TestCase):
    """On the entries of the tree: the real scripts meet the case, and the check names an entry whose text is cut."""

    def test_the_clustering_of_a_star_and_a_path(self):
        import subprocess
        code = ("import sys; sys.path.insert(0, 'scripts'); import zero_division as z, common; z.mark_imports()\n"
                "m = common.load_manifest(); a = {e: k for k, v in common.load_manifest_by_area().items() for e in v}\n"
                "m = {e: m[e] for e in ('average_clustering_zero', 'compare_nmi', 'transitivity')}\n"
                "taken, slow = z.met(m, a, ('single_node', 'star8'), 60)\n"
                "assert not slow and ('nan',) in taken['transitivity']\n"
                "rows = [r for r in z.rows() if r['what'] in m]\n"
                "assert z.problems(m, taken, set(), rows) == []\n"
                "m['transitivity']['oracles']['definition']['call'] = 'closed / connected'\n"
                "m['compare_nmi']['oracles']['definition']['call'] = '2 I / (H + H)'\n"
                "bad = z.problems(m, taken, set(), rows)\n"
                "assert len(bad) == 2, bad\n")
        got = subprocess.run([sys.executable, "-B", "-c", code], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(got.returncode, 0, got.stderr[-800:])


class Beside(unittest.TestCase):
    def test_processes_see_what_one_process_sees(self):
        by = zd.common.load_manifest_by_area()
        areas = {e: a for a, entries in by.items() for e in entries}
        names = ("density", "density_simple", "modularity", "reciprocity_correlation")
        manifest = {e: s for e, s in zd.common.load_manifest().items() if e in names}
        taken, _slow = zd.met_beside(manifest, areas, 2)
        self.assertEqual(set(taken), set(names))
        self.assertTrue(all(("nan",) in hits for hits in taken.values()), taken)
        self.assertEqual({e: {h for h in hits if h == ("nan",)} for e, hits in taken.items()},
                         {e: {h for h in hits if h == ("nan",)} for e, hits in zd.met(manifest, areas)[0].items()})


class Votes(unittest.TestCase):
    """What the tools write where a definition has no value, or takes a convention."""
    TEXT = {"e": entry("the mean over the pairs; no value without a pair")}

    def said(self, ours, **theirs):
        cell = {}
        for tool, x in theirs.items():
            cell.setdefault(x, set()).add(tool)
        return [("e", "pair", ours, cell)]

    def bad(self, cells, *listed):
        ruled = {r["what"] for r in listed if r["rule"] == "convention"}
        return zd.voted(*zd.votes(cells, ruled), list(listed), self.TEXT)

    def test_a_shared_number_is_listed_and_a_split_is_none(self):
        self.assertIn("no tool anything else", self.bad(self.said(None, a=0.0, b=0.0))[0])
        self.assertEqual(self.bad(self.said(None, a=0.0, b=0.0), row("unwritten", "e", "no value without a pair")), [])
        self.assertIn("does not hold", self.bad(self.said(None, a=0.0, b=0.0), row("unwritten", "e", "nan"))[0])
        for split in (dict(a=0.0, b=0.0, c=None), dict(a=0.0, b=0.0, c=None, d=None), dict(a=0.0, b=0.0, c=0.0, d=1.0), dict(a=0.0)):
            self.assertEqual(self.bad(self.said(None, **split)), [], split)
            self.assertIn("remove the row", self.bad(self.said(None, **split), row("unwritten", "e", "no value"))[0])

    def test_a_convention_that_a_tool_does_not_share_is_refused(self):
        shared = row("convention", "e", "0")
        self.assertEqual(self.bad(self.said(0.0, a=0.0, b=0.0), shared), [])
        self.assertIn("the tools split", self.bad(self.said(0.0, a=0.0, b=0.0, c=None), shared)[0])

    def test_the_committed_outputs_of_normalized_betweenness(self):
        """Four tools write 0 below three nodes and four no value: no convention, so nan stands; taken as one, it is refused."""
        e = "betweenness_normalized"
        manifest = {e: zd.common.load_manifest()[e]}
        cells = list(zd.sides(manifest, lambda o, _e: {"pyigraph": "igraph"}.get(o, o)))
        there = next(said for _e, network, ours, said in cells if network == "pair" and ours is None)
        self.assertEqual({x: len(who) for x, who in there.items()}, {0.0: 4, None: 4})
        self.assertEqual(zd.votes(cells, set()), ({}, {}))
        taken = [(k, n, 0.0 if ours is None else ours, said) for k, n, ours, said in cells]
        self.assertIn(e, zd.votes(taken, {e})[1])


class Tagged(unittest.TestCase):
    def test_a_number_against_no_value_is_declared_by_the_tag_of_the_case(self):
        def tool(**block):
            return {"non_numbers": ["nan"], "oracles": {"definition": {}, "t": {"expect": [{"values": [0]}], **block}}}
        planted = {"a": tool(differs_when=["edge_case"]), "b": tool(differs_on=["single_node"]),
                   "c": tool(differs_when=["edgeless"]), "d": tool(differs_when=["one_node"], differs_on=["karate"])}
        self.assertEqual([x.split("/")[0] for x in zd.untagged(planted)], ["a", "b"])

    def test_the_committed_manifest(self):
        self.assertEqual(zd.untagged(zd.common.load_manifest()), [])


if __name__ == "__main__":
    unittest.main()
