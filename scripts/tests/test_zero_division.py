"""The one rule for a zero divisor (scripts/zero_division.py), each alarm with a planted fault.

    python3 -m unittest discover -s scripts/tests -p 'test_zero_division.py'
"""
import builtins
import sys
import tempfile
import types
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
        self.names = {"__zero_division__": lambda site, value: (self.taken.append(tuple(site)), value)[1],
                      "__division__": lambda site, value, mean: value, "__turns__": lambda sites, values: values}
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

    def test_a_definition_that_divides_by_zero(self):
        self.assertIn("ends in a division by 0 on second_mode_empty",
                      zd.problems({"t": entry("x")}, {"t": {("stops", "second_mode_empty")}}, set(), [])[0])

    def test_a_row_nothing_needs_and_a_row_without_a_reason(self):
        m = {"t": entry("x")}
        self.assertEqual(len(zd.problems(m, {}, set(), [row("convention", "t", "x"), row("site", "m.f", "a -> 0")])), 2)
        self.assertEqual(len(zd.problems(m, {}, set(), [row("convention", "t", "x"), row("site", "m.f", "a -> 0")], (), {"t": "why"})), 1)
        bad = zd.problems(m, {"t": {SITE}}, set(), [row("convention", "t", "x", "so"), row("habit", "u", "x")])
        self.assertEqual(len(bad), 2, bad)

    def test_a_row_of_a_stopped_script_is_not_called_stale(self):
        """What the clock cut off depends on the machine; a row of another script is still refused."""
        rows = [row("site", "m.f", "a -> 0"), row("site", "other.f", "a -> 0")]
        self.assertEqual(len(zd.problems({"t": entry("x")}, {}, set(), rows, {"t", "m"})), 1)


PLANTS = """
import math
_MEMO = {}

def by_option(fx, undefined):
    paths = max(fx.n - 5, 0) if not fx.src else len(fx.src)
    if paths == 0:
        return 0.0 if undefined == "zero" else math.nan
    return float(1 / paths)

def by_default(fx):
    out = [0.0] * fx.n
    for v in set(fx.src):
        out[v] = 1 / fx.src.count(v)
    return out

def by_guard(fx):
    total = 0.0
    for v in range(fx.n):
        d = fx.src.count(v)
        if d > 0:
            total += 1 / d
    return total

def by_sum(fx):
    return sum(1 / fx.src.count(v) for v in fx.src)

def shared(fx):
    if fx.name not in _MEMO:
        _MEMO[fx.name] = by_guard(fx)
    return _MEMO[fx.name]

def by_infinity(fx):
    import numpy as np
    with np.errstate(all="ignore"):
        return float(np.nan_to_num(np.float64(0.0) / np.float64(len(fx.src))))
"""


class Planted(unittest.TestCase):
    """A script whose divisions are planted, run as the real ones are."""

    def setUp(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "m_definition_oracle.py"
            path.write_text(PLANTS)
            sums = zd.sums_of(path)
        zd.SUMMED.update(sums)
        self.names = {}
        names = {"__zero_division__": zd.took, "__division__": zd.made, "__turns__": zd.turns}
        vars(builtins).update(names)
        exec(compile(zd.marked(PLANTS, "m"), "m", "exec"), self.names)
        zd.UNITS["m"] = types.SimpleNamespace(cell=lambda e, _spec, fx: self.names[e.split("/")[0]](
            fx, *([e.split("/")[1]] if "/" in e else [])))
        memos, zd.MEMOS[:] = list(zd.MEMOS), [self.names["_MEMO"]]

        def back():
            zd.SUMMED.difference_update(sums)
            del zd.UNITS["m"]
            zd.MEMOS[:] = memos
            for k in names:
                delattr(builtins, k)
        self.addCleanup(back)


class Skipped(Planted):
    """The plants: a number at 0/0 that no constant in a branch gives."""

    def found(self, *entries, networks=("empty", "single_node", "pair", "star8")):
        taken, slow = zd.met({e: entry("the share; no value without an arc") for e in entries}, dict.fromkeys(entries, "m"), networks, 60)
        self.assertEqual(slow, {})
        return {e: {h for h in taken.get(e, ()) if h != ("nan",)} for e in entries}

    def test_a_constant_that_an_option_picks(self):
        got = self.found("by_option/zero", "by_option/nan")
        self.assertIn(("m", "by_option", "undefined == 'zero'", "0"), got["by_option/zero"])
        self.assertEqual(got["by_option/nan"], set())           # it writes nan there, no number

    def test_a_default_a_guard_and_a_quotient_that_is_replaced(self):
        got = self.found("by_default", "by_guard", "by_infinity", "by_sum")
        self.assertEqual(got["by_default"], {("skipped", "m", "by_default", "1 / fx.src.count(v)")})
        self.assertEqual(got["by_guard"], {("skipped", "m", "by_guard", "1 / d")})
        self.assertEqual(len(got["by_infinity"]), 1)
        self.assertEqual(got["by_sum"], set())                  # no term at all: an empty sum chooses nothing

    def test_what_another_entry_computed_hides_nothing(self):
        """The plant: an entry that finds its value in a cache makes no division of its own."""
        got = self.found("by_guard", "shared")
        self.assertEqual(got["shared"], got["by_guard"])
        fresh, zd.fresh = zd.fresh, lambda: None
        self.addCleanup(setattr, zd, "fresh", fresh)
        self.found("shared", networks=("empty", "star8"))
        self.assertEqual(self.found("shared", networks=("empty", "star8"))["shared"], set())

    def test_the_networks_made_here_reach_what_the_committed_ones_do_not(self):
        self.assertEqual(self.found("by_guard", networks=("star8", "no_ties_und"))["by_guard"],
                         {("skipped", "m", "by_guard", "1 / d")})
        for name, (n, directed, edges) in zd.BARELY.items():
            fx = zd.barely(name)
            self.assertEqual((fx.n, fx.directed, len(fx.src), fx.weighted), (n, directed, len(edges), True))
            self.assertEqual("edgeless" in fx.tags, not edges)
            self.assertEqual("twomode" in fx.tags, name in zd.MODES)

    def test_plant_a_division_by_the_nodes_of_the_other_mode(self):
        """twomode_degree as it stood: the crash is named, and the scripts find the modes of a network made here."""
        import twomode_definition_oracle as twomode
        self.names["by_guard"] = lambda fx: 1 / twomode.node_types(fx).count(1) if "twomode" in fx.tags else 0.5
        self.assertEqual(self.found("by_guard", networks=("second_mode_empty", "first_mode_empty"))["by_guard"], {("stops", "second_mode_empty")})

    def test_each_needs_its_row(self):
        m, h = {"t": entry("the share; 0 without a tie")}, ("skipped", "m", "by_guard", "1 / d")
        self.assertIn("without the division '1 / d'", zd.problems(m, {"t": {h}}, set(), [])[0])
        for r in (row("skipped", "m.by_guard", "1 / d"), row("skipped", "t", "1 / d"), row("source", "t", "0 without a tie"),
                  row("unsettled", "t", "0 without a tie")):
            self.assertEqual(zd.problems(m, {"t": {h}}, set(), [r]), [], r)
            self.assertIn("remove the row", " ".join(zd.problems(m, {}, set(), [r])))
        for r in (row("skipped", "m.by_guard", "1 / e"), row("skipped", "u", "1 / d"), row("source", "t", "0 at a leaf")):
            self.assertTrue(zd.problems(m, {"t": {h}}, set(), [r]), r)


class Stopped(Planted):
    """An entry that the clock stopped is named with the networks it was not seen on."""

    def test_the_network_it_stopped_on(self):
        self.names["by_guard"] = lambda fx: 0.0 if fx.n < 6 else exec("while True: pass")
        _taken, slow = zd.met({"by_guard": entry("a share")}, {"by_guard": "m"}, ("empty", "star8", "path10"), 0.2)
        self.assertEqual(slow, {"by_guard": "star8"})

    def test_a_clock_that_a_library_hides(self):
        """NumPy's comparison of rows with several fields answers the clock's exception with a TypeError of its own (seen on the hosted
        runner): the entry was stopped by the clock all the same. The same error without the clock is a fault of the script."""
        def hidden(fx):
            if fx.n < 6:
                return 0.0
            try:
                while not at_once:
                    pass
            except zd.Slow:
                pass
            raise TypeError("Cannot compare structured arrays unless they have a common dtype")
        self.names["by_guard"], at_once = hidden, []
        asked = {"by_guard": entry("a share")}, {"by_guard": "m"}, ("empty", "star8", "path10"), 0.2
        self.assertEqual(zd.met(*asked)[1], {"by_guard": "star8"})
        at_once.append(True)
        with self.assertRaises(TypeError):
            zd.met(*asked)

    def test_the_networks_where_divisors_vanish_come_first(self):
        small = [*zd.DEGENERATE, *zd.BARELY]
        self.assertEqual(list(zd.NETWORKS[:len(small)]), small)


class Given(unittest.TestCase):
    """The second way: the committed outputs alone, whatever the scripts look like."""

    def test_an_entry_that_is_another_but_for_its_constant(self):
        nan = float("nan")
        full = {"a": [0.25, 0.5], "b": [0.3], "c": [0.7, 2.0]}
        cells = {"one": {**full, "empty": [nan, nan]}, "zero": {**full, "empty": [0.0, 0.0]}, "two": {**full, "empty": [0.0, 1.0]},
                 "far": {**full, "c": [0.7, 2.1], "empty": [0.0, 0.0]}}
        self.assertEqual(zd.twins(cells), {"zero": ("one", "empty", 0.0)})

    def test_a_tool_without_a_value_beside_the_number_and_no_tool_at_all(self):
        m = {"e": {"oracles": {"definition": {"call": "ties over the pairs"}, "t": {}}}, "f": {"oracles": {"definition": {"call": "a count"}, "t": {}}}}
        with tempfile.TemporaryDirectory() as d:
            said = [("f", "pair", 0.0, {None: {"t"}, 0.0: {"u"}}), ("f", "karate", 0.0, {None: {"t"}})]
            got = zd.given(m, {"e": {"empty": [0.0]}, "f": {"empty": [0.0]}}, said, Path(d))
            self.assertIn("no tool of the entry has a value", got["e"])
            self.assertIn("t gives no value beside its 0 (pair)", got["f"])
            self.assertEqual(zd.given({"f": m["f"]}, {"f": {"empty": [0.0]}}, said[1:], Path(d)), {})
            self.assertEqual(zd.given({"e": m["e"]}, {"e": {"empty": [float("nan")]}}, [], Path(d)), {})

    def test_a_tool_that_has_no_file_beside_the_number(self):
        """A tool that is declared to have no value where a divisor vanishes writes no file: the number is asked for its reason as
        beside a nan. What the tool leaves out for the kind of graph, or where no other tool answers either, asks for none."""
        def m(**b):
            return {"e": {"oracles": {"definition": {"call": "steps"}, "x": {}, "y": b}}}
        cells = {"e": {"empty": [1.0]}}
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "x" / "empty" / "e.csv"
            p.parent.mkdir(parents=True)
            p.write_text("value\n1\n")
            for b in ({"undefined_when": ["isolates"]}, {"undefined_on": ["empty"]}):
                self.assertEqual(zd.absent(m(**b), cells, Path(d)), {"e": ("y", "empty")})
                self.assertIn("y is declared to have no value", zd.given(m(**b), cells, [], Path(d))["e"])
                self.assertTrue(zd.unreasoned(zd.given(m(**b), cells, [], Path(d)), [], m(**b)))
            for b in ({}, {"undefined_when": ["loops"]}, {"undefined_when": ["isolates", "directed"]}):     # `empty` is directed
                self.assertEqual(zd.absent(m(**b), cells, Path(d)), {})
            self.assertEqual(zd.absent(m(undefined_when=["isolates"]), {"e": {"empty": [float("nan")]}}, Path(d)), {})
            p.unlink()
            self.assertEqual(zd.absent(m(undefined_when=["isolates"]), cells, Path(d)), {})

    def test_the_number_needs_its_reason(self):
        m, why = {"e": entry("a count of pairs")}, {"e": "no tool of the entry has a value there (empty)"}
        self.assertIn("does not say why", zd.unreasoned(why, [], m)[0])
        for rule in ("number", "source", "convention", "unsettled"):
            self.assertEqual(zd.unreasoned(why, [row(rule, "e", "a count")], m), [])
            self.assertIn("does not hold", zd.unreasoned(why, [row(rule, "e", "a mean")], m)[0])
        self.assertIn("remove the row", zd.unreasoned({}, [row("number", "e", "a count")], m)[0])

    def test_the_committed_outputs_name_the_entries_of_the_order(self):
        """transitivity_networkx is transitivity but for its 0; no tool has a value of information_centrality without a tie."""
        names = ("transitivity", "transitivity_networkx", "information_centrality")
        m = {e: s for e, s in zd.common.load_manifest().items() if e in names}
        got = zd.given(m, zd.written(m), zd.sides(m, lambda o, _e: o, networks=zd.DEGENERATE))
        self.assertIn("where transitivity has no value", got["transitivity_networkx"])
        self.assertIn("no tool of the entry", got["information_centrality"])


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
