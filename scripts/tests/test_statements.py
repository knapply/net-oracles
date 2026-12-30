"""What each entry computes (scripts/statements.py), each alarm with a planted fault.

    python3 -m unittest discover -s scripts/tests -p 'test_statements.py'
"""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import statements as st  # noqa: E402

SIZE = {"pair": 2, "ring": 3, "empty": 0}.get
COMPUTES = "The number of edges at each node; a loop counts twice and parallel edges count each."


def spec(**more):
    return {"params": {"fn": "f"}, "oracles": {"definition": {"call": "c"}}, **more}


def said(returns="A list of n numbers, one per node in node order.", computes=COMPUTES, **more):
    return {"computes": computes, "returns": returns, **more}


NODES = {"pair": [["1"], ["1"]], "ring": [["2"], ["2"], ["2"]], "empty": []}


class One(unittest.TestCase):
    def of(self, stated, refs=NODES, area="core", key="deg_all", names=frozenset({"deg_all", "deg_in"}), **more):
        return st.entry_problems(area, key, spec(**more), stated, set(names), refs, SIZE)

    def refused(self, stated, word, **more):
        found = self.of(stated, **more)
        self.assertTrue(any(word in p for p in found), f"{word!r} not in {found}")
        return found

    def test_a_good_statement_passes(self):
        self.assertEqual(self.of(said()), [])
        self.assertEqual(self.of(said(input="Every second edge of the network, from the first on.")), [])

    def test_fields(self):
        self.refused(said(note="x"), "field 'note'")
        self.refused({"computes": COMPUTES}, "has no returns")
        self.refused({"returns": said()["returns"]}, "has no computes")
        self.refused(said(computes="  "), "computes is empty")
        self.refused(said(returns=""), "returns is empty")
        self.refused(said(input=""), "input is empty")
        self.refused(said(input=3), "input is empty")
        self.refused(said(computes="The degree."), "fewer than")
        self.refused("The degree of each node of the network.", "is no table")
        self.refused(said(computes="The sum \u2211 of the weights at each node."), "not plain text")

    def test_no_text_sends_the_reader_elsewhere(self):
        for text, word in (("As deg_in, but over the arcs both ways.", "names the entry deg_in"),
                           ("The degree that core_definition_oracle.py computes for each node.", "names a file"),
                           ("The degree by the cases under derived/construct for each node.", "names a file"),
                           ("The degree as a candidate's adapter reads the network.", "a program or a file"),
                           ("The degree of the unweighted entry, times the weight.", "another entry"),
                           ("The degree of each node, as above, with loops.", "another entry")):
            self.refused(said(computes=text), word)
            self.refused(said(input=text), word)
        self.refused(said(returns="A list of n numbers, as deg_in returns them."), "names the entry deg_in")
        self.assertEqual(self.of(said(computes="The prescription of a weighted node_degree with description and subscripts.")), [])

    def test_an_input_of_its_own_is_described(self):
        area = sorted(st.INPUT_AREAS)[0]
        self.refused(said(), "how that is made", area=area)
        self.assertEqual(self.of(said(input="The even-numbered edges on the same nodes."), area=area), [])
        name, values = next((k, v) for k, v in st.INPUT_PARAMS.items() if v)
        self.refused(said(), "how that is made", params={"fn": "f", name: values[0]})
        self.assertEqual(self.of(said(), params={"fn": "f", name: "another value"}), [])

    def test_the_form_fits_the_references(self):
        def fits(returns, lines, **more):
            return self.of(said(returns=returns), refs={"ring": lines}, **more)
        number, three, square = [["5"]], [["1"], ["2"], ["3"]], [["1", "2", "3"]] * 3
        for returns, lines in (("One number.", number), ("A list of numbers.", three), ("A list of 3 numbers.", three),
                               ("A list of n numbers.", three), ("A list of lists.", square), ("A list of n lists of n numbers.", square),
                               ("A list of 3 lists of 3 numbers.", square), ("A list of lists of 3 numbers.", square),
                               ("A list of lists, one per clique.", [["1"], ["1", "2"]])):
            self.assertEqual(fits(returns, lines), [], returns)
        for returns, lines, word in (("One number.", three, "3 lines"), ("One number.", [["1", "2"]], "not one number"),
                                     ("A list of 4 numbers.", three, "not 4"), ("A list of n numbers.", number, "not 3"),
                                     ("A list of numbers.", square, "a line of 3 numbers"), ("A list of lists of 2 numbers.", square, "not 2"),
                                     ("A list of n lists of n numbers.", square[:2], "not 3"), ("The degrees.", three, "does not begin"),
                                     ("A list of 3 numbers of 2 numbers.", three, "only lists"), ("One numberless answer.", number, "does not begin"),
                                     ("A list of lists.", three, "every line of every reference is one number")):
            self.assertTrue(any(word in p for p in fits(returns, lines)), (returns, fits(returns, lines)))
        self.assertEqual(fits("A list of lists, one per group.", three, compare="sets"), [])
        self.assertEqual(fits("A list of lists, the edges of the tour.", number, object={"check": "tour"}), [])
        self.assertTrue(fits("The edges of the tour.", number, object={"check": "tour"}))

    def test_nothing_is_said(self):
        for cell, word, good in (("nan", "NaN", "NaN without an edge"), ("NA", "None", "None without an edge"),
                                 ("inf", "infinity", "infinity where none is reached"), ("-inf", "minus infinity", "minus infinity without an edge")):
            refs = {"pair": [["1"], [cell]]}
            self.refused(said(), f"when {word} is", refs=refs)
            self.assertEqual(self.of(said(returns=f"A list of n numbers; {good}."), refs=refs), [])
        self.refused(said(returns="A list of n numbers; minus infinity without an edge."), "when infinity is", refs={"pair": [["1"], ["inf"]]})
        self.refused(said(returns="A list of lists, one per node."), "a list is empty", refs={"pair": [["1", "0"], []]})
        self.refused(said(returns="A list of numbers, one per cycle."), "a list is empty", refs={"pair": []})
        self.assertEqual(self.of(said(returns="A list of numbers, one per cycle; the empty list without one."), refs={"pair": []}), [])
        self.assertEqual(self.of(said(returns="A list of n numbers; None alone when the network is not simple."), refs={"ring": [["NA"]]}), [])


class Areas(unittest.TestCase):
    MANIFEST = {"core": {"deg_all": spec(), "deg_in": spec()}}

    def of(self, stated, refs=None):
        return st.area_problems("core", self.MANIFEST["core"], stated, {"deg_all", "deg_in"},
                                lambda key, _: (refs or {}).get(key, NODES), SIZE)

    def test_every_entry_and_no_other(self):
        good = {"deg_all": said(), "deg_in": said()}
        self.assertEqual(self.of(good), [])
        self.assertIn("core: deg_in has no statement", self.of({"deg_all": said()}))
        self.assertIn("core: deg_out is stated, and the manifest has no such entry", self.of({**good, "deg_out": said()}))
        self.assertIn("core: deg_in is not in the manifest's order", self.of(dict(reversed(good.items()))))

    def test_one_text_for_two_values(self):
        other = {"deg_in": {**NODES, "ring": [["2"], ["2"], ["1"]]}}
        found = self.of({"deg_all": said(), "deg_in": said()}, other)
        self.assertEqual(found, ["core: deg_in has the text of deg_all, and their references differ on ring"])
        self.assertEqual(self.of({"deg_all": said(), "deg_in": said(computes="The number of arcs into each node, loops once.")}, other), [])

    def test_the_files_and_the_waiting(self):
        with tempfile.TemporaryDirectory() as d:
            where = Path(d)
            self.assertEqual(st.problems(self.MANIFEST, {"core"}, where), [])
            self.assertIn("no statements", st.problems(self.MANIFEST, set(), where)[0])
            self.assertIn("no such area", st.problems(self.MANIFEST, {"core", "gone"}, where)[0])
            (where / "core.toml").write_text('[deg_all]\ncomputes = "x"\n')
            self.assertEqual(st.problems(self.MANIFEST, {"core"}, where), ["core: has its statements: take it out of WAITING"])
            self.assertIn("core: deg_in has no statement", st.problems(self.MANIFEST, set(), where))
            (where / "core.toml").write_text("[deg_all\n")
            self.assertIn("cannot be read", st.problems(self.MANIFEST, set(), where)[0])
            (where / "core.toml").rename(where / "other.toml")
            self.assertIn("other: no area of the manifest", st.problems(self.MANIFEST, {"core"}, where))

    def test_a_reading_has_the_input_of_its_entry(self):
        areas = {"core": {"deg_even": spec()}, "readings": {"deg_even_as_x": spec(params={"fn": "reading", "of": "deg_even"})}}
        base = '[deg_even]\ncomputes = "The number of edges at each node of the input."\nreturns = "A list of numbers, one per node."\n'
        with tempfile.TemporaryDirectory() as d:
            where = Path(d)
            (where / "readings.toml").write_text(base.replace("[deg_even]", "[deg_even_as_x]"))
            (where / "core.toml").write_text(base)
            self.assertEqual(st.problems(areas, set(), where), [])
            (where / "core.toml").write_text(base + 'input = "The even-numbered edges on the same nodes."\n')
            alarm = ["readings: deg_even_as_x: deg_even is asked on an input of its own, and this reading of it names none"]
            self.assertEqual(st.problems(areas, set(), where), alarm)
            self.assertEqual(st.problems(areas, set(), where, only=["readings"]), alarm)

    def test_the_references_of_an_entry(self):
        with tempfile.TemporaryDirectory() as d:
            golden = Path(d)
            for tool, value in (("definition", "1"), ("networkx", "2"), ("igraph", "3")):
                (golden / tool / "ring").mkdir(parents=True)
                (golden / tool / "ring" / "deg.csv").write_text(f"value\n{value} 7\n\n")
            sides = {"igraph": {"differs_on": ["ring"]}, "networkx": {"call": "c"}}
            self.assertEqual(st.references("deg", {"oracles": {**sides, "definition": {}}}, golden), {"ring": [["1", "7"], []]})
            self.assertEqual(st.references("deg", {"oracles": sides}, golden), {"ring": [["2", "7"], []]})
            sample = {"oracles": {"definition": {}}, "compare": "distribution", "params": {"seeds": 1}}
            self.assertEqual(st.references("deg", sample, golden), {"ring": [["1", "7"]]})


class Tree(unittest.TestCase):
    def test_the_tree_holds_its_statements(self):
        self.assertEqual(st.problems(st.common.load_manifest_by_area(), st.WAITING), [])


if __name__ == "__main__":
    unittest.main()
