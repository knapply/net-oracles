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
        return st.entry_problems(area, key, spec(**more), stated, set(names), refs, SIZE, fixtures=more.pop("fixtures", ()))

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
        self.assertEqual(fits("A list of lists, the edges of the tour. It is checked, and the reference holds the result, 1.", number, object={"check": "tour"}), [])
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


def network(name, *tags, n=5, directed=False, weighted=True):
    return st.common.Fixture(name, n, directed, weighted, list(tags), [0], [1], [1.0] if weighted else None)


PLAIN, SIGNED, BIG = network("plain"), network("signed", "negative_weights"), network("big", n=300)
ASKED = "It is asked only where no weight is negative."


class Limits(unittest.TestCase):
    """A text that is silent about a network the entry has no answer on (limit_problems)."""

    def of(self, text, fixtures=(PLAIN, SIGNED, BIG), **more):
        return st.limit_problems(text, {"params": {"fn": "f"}, **more}, fixtures)

    def refused(self, text, word, **more):
        found = self.of(text, **more)
        self.assertTrue(any(word in p for p in found), f"{word!r} not in {found}")

    def sides(self, **blocks):
        return {"oracles": {name: {"call": "c", **block} for name, block in blocks.items()}}

    def test_a_tag_of_the_definition_is_told(self):
        spec = self.sides(definition={"undefined_when": ["negative_weights"]}, igraph={})
        self.refused(COMPUTES, "tagged negative_weights", **spec)
        self.assertEqual(self.of(COMPUTES + " " + ASKED, **spec), [])
        self.assertEqual(self.of(COMPUTES + " With a negative weight there is no answer.", **spec), [])
        self.assertEqual(self.of(COMPUTES + " NaN where a weight is below 0.", **spec), [])
        # the word alone, in a sentence that limits nothing, tells nobody
        self.refused(COMPUTES + " The factor c is above 0 and the scores sum to 1.", "tagged negative_weights", **spec)
        self.refused(COMPUTES + " Weights are not negative.", "tagged negative_weights", **spec)
        self.refused(COMPUTES + " It is asked only where the network has an edge. A negative weight is a debt.", "tagged negative_weights", **spec)

    def test_every_tag_has_its_words(self):
        self.assertLessEqual(set(st.LIMITS), st.common.TAGS)
        told = {"negative_weights": ASKED, "negative_cycle": "Not asked where a cycle has a negative length.",
                "zero_weights": "It is asked only where no weight is 0.", "null_graph": "A network without nodes has no answer.",
                "one_node": "One node alone is not asked.", "two_nodes": "A network with fewer than three nodes has no answer.",
                "three_nodes": "It is asked only with four nodes or more.", "edgeless": "A network without edges has no answer.",
                "isolates": "A network with an isolated node has no answer.", "disconnected": "It is asked only on connected networks.",
                "not_strongly_connected": "It is asked only where every node reaches every other.",
                "loops": "A network with a loop has no answer.", "multi_edges": "It is asked only on networks without parallel edges.",
                "directed": "It is asked only for undirected networks.", "undirected": "It is asked of directed networks only.",
                "onemode": "A network without modes has no answer.", "bipartite": "Not asked where the network is bipartite.",
                "fractional_weights": "It is asked only where every weight is a whole number.",
                "integer_weights": "Not asked where all weights are whole numbers.", "weighted": "A network with weights has no answer."}
        self.assertEqual(set(told), set(st.LIMITS))
        for tag, sentence in told.items():
            spec = self.sides(definition={"undefined_when": [tag]})
            self.refused(COMPUTES, f"tagged {tag}", **spec)
            self.assertEqual(self.of(COMPUTES + " " + sentence, **spec), [], tag)
        # a tag without words of its own is told by any sentence that says where the entry is asked
        spec = self.sides(definition={"undefined_when": ["edge_case"]})
        self.refused(COMPUTES, "tagged edge_case", **spec)
        self.assertEqual(self.of(COMPUTES + " It is asked only on networks of some size.", **spec), [])

    def test_which_source_counts(self):
        signed = {"undefined_when": ["negative_weights"]}
        self.assertEqual(self.of(COMPUTES, **self.sides(definition={}, igraph=signed)), [])              # the definition answers
        self.refused(COMPUTES, "negative_weights", **self.sides(definition=signed, igraph={}))            # a tool's file there has no standing
        self.assertEqual(self.of(COMPUTES, **self.sides(igraph=signed, networkx={})), [])                 # one tool answers
        self.refused(COMPUTES, "negative_weights", **self.sides(igraph=signed, networkx=signed))
        self.refused(COMPUTES, "negative_weights", **self.sides(igraph=signed, table={**signed, "partial": True}))
        self.refused(COMPUTES, "negative_weights", **self.sides(igraph=signed, table={"partial": True}))  # a table of some values is no answer
        directed = self.sides(definition={"undefined_when": ["directed"]})
        self.refused(COMPUTES, "tagged directed", **directed)
        self.assertEqual(self.of(COMPUTES, applies_to="undirected", **directed), [])                     # applies_to says it already

    def test_networks_left_out_by_name(self):
        both = self.sides(definition={"undefined_on": ["big"]}, igraph={"only_on": ["plain", "signed"]})
        self.assertEqual([fx.name for fx in st.left_out(both, (PLAIN, SIGNED, BIG))], ["big"])
        self.refused(COMPUTES, "no source has an answer on big", **both)
        self.assertEqual(self.of(COMPUTES + " It is asked only on networks of at most 100 nodes.", **both), [])
        self.assertEqual(self.of(COMPUTES, **self.sides(definition={"undefined_on": ["big"]}, igraph={})), [])   # the tool answers there
        self.assertEqual(self.of(COMPUTES, applies_to="directed", **both), [])                                  # never asked there
        signed = self.sides(definition={"undefined_on": ["signed"]})
        said = COMPUTES + " None where no path exists."
        self.refused(said, "does not say why there is no answer on signed", **signed)
        for sentence in (ASKED, "The largest network is not asked: the search does not end in time.",
                         "It is asked only where the weights at a node do not sum to 0."):
            self.assertEqual(self.of(said + " " + sentence, **signed), [], sentence)
        tagged = self.sides(definition={"undefined_on": ["signed"], "undefined_when": ["negative_weights"]})
        self.assertEqual(st.left_out(tagged, (PLAIN, SIGNED, BIG)), [])                                         # the tag covers it

    def test_weights_and_several_answers(self):
        self.refused("The number of edges at each node.", "does not speak of weights", requires_weights=True)
        self.assertEqual(self.of("The summed weight of the edges at each node.", requires_weights=True), [])
        self.refused(COMPUTES, "uniqueness", uniqueness="hits")
        self.assertEqual(self.of(COMPUTES + " Not asked where the largest singular value is repeated.", uniqueness="hits"), [])

    def test_an_object_says_what_is_checked_of_it(self):
        """The planted fault: the sentence on the check taken out of an entry whose reference holds three results."""
        manifest = st.common.load_manifest_by_area()["structure_nx"]
        spec, stated = manifest["st_junction_valid"], st.read("structure_nx")["st_junction_valid"]
        refs = st.references("st_junction_valid", spec)
        self.assertEqual(st.entry_problems("structure_nx", "st_junction_valid", spec, stated, set(), refs), [])
        at = stated["returns"].index("What you return is checked")
        found = st.entry_problems("structure_nx", "st_junction_valid", spec, {**stated, "returns": stated["returns"][:at].strip()},
                                  set(), refs)
        self.assertEqual(len(found), 1)
        self.assertIn("does not say that the answer is checked", found[0])

    def test_an_answer_drawn_at_random_says_what_it_is_held_to(self):
        """The planted fault: the sentences on the judging taken out of an entry that one seeded run answers."""
        manifest = st.common.load_manifest_by_area()["communities"]
        spec, stated = manifest["leiden_modularity"], st.read("communities")["leiden_modularity"]
        refs = st.references("leiden_modularity", spec)
        self.assertEqual(st.entry_problems("communities", "leiden_modularity", spec, stated, set(), refs), [])
        at = stated["computes"].index("What is returned is the Q of one run")
        planted = {**stated, "computes": stated["computes"][:at] + "The answer is the Q at which most runs end. It is asked only where a tie is."}
        found = st.entry_problems("communities", "leiden_modularity", spec, planted, set(), refs)
        self.assertEqual([p for p in found if "held to" in p], ["is drawn at random or held to a bound, and does not say what an answer is held to"])
        for compare in ("ge", "le", "distribution"):
            self.assertTrue(any("held to" in p for p in st.entry_problems("core", "deg_all", {"params": {"fn": "f"}, "compare": compare},
                                                                          {"computes": COMPUTES, "returns": "One number."}, set(), {}, fixtures=())))

    def test_a_sentence_taken_out_of_the_tree_is_missed(self):
        """The planted fault on the real manifest and networks: the entry on which the gap was found."""
        manifest = st.common.load_manifest_by_area()["resilience"]
        stated = st.read("resilience")["flow_betweenness_capacity"]
        whole = " ".join(stated.values())
        self.assertIn(ASKED, whole)
        self.assertEqual(st.limit_problems(whole, manifest["flow_betweenness_capacity"]), [])
        found = st.limit_problems(whole.replace(ASKED, ""), manifest["flow_betweenness_capacity"])
        self.assertEqual(len(found), 1)
        self.assertIn("tagged negative_weights", found[0])
        planted = {**stated, "computes": stated["computes"].replace(ASKED, "").strip()}
        found = st.entry_problems("resilience", "flow_betweenness_capacity", manifest["flow_betweenness_capacity"], planted, set(),
                                  st.references("flow_betweenness_capacity", manifest["flow_betweenness_capacity"]))
        self.assertTrue(any("tagged negative_weights" in p for p in found), found)


class Areas(unittest.TestCase):
    MANIFEST = {"core": {"deg_all": spec(), "deg_in": spec()}}

    def of(self, stated, refs=None):
        return st.area_problems("core", self.MANIFEST["core"], stated, {"deg_all", "deg_in"},
                                lambda key, _: (refs or {}).get(key, NODES), SIZE, fixtures=())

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

    def test_the_last_digit_is_no_other_value(self):
        close, off = [["0.1", "2"], ["nan"]], [["0.10000000000000002", "2"], ["nan"]]
        tol = {"tolerance": {"rel": 1e-9, "abs": 0}}
        self.assertTrue(st.as_equal(close, off, tol, tol))
        self.assertFalse(st.as_equal(close, off, tol, {}))                                   # one of the two asks for the very number
        for wrong in ([["0.1000001", "2"], ["nan"]], [["0.1", "2"], ["NA"]], [["0.1", "2"]], [["0.1", "nan"], ["nan"]], [["inf", "2"], ["nan"]]):
            self.assertFalse(st.as_equal(close, wrong, tol, tol), wrong)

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
