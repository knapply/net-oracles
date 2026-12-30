"""Tests of the corroboration count (scripts/corroboration.py) on a small hand-made harness: the
lineage rule, the row statuses, known-answer cases and their plants, the import review and the
pin gate."""
import hashlib
import json
import math
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
import unittest.mock
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import corroboration as co  # noqa: E402

MANIFEST = """\
m_two:
  params: {fn: x}
  applies_to: any
  tolerance: {rel: 0, abs: 0}
  oracles:
    definition: {call: d}
    networkx: {call: n}
m_lone:
  params: {fn: x}
  applies_to: any
  tolerance: {rel: 1.0e-9, abs: 0}
  oracles:
    definition: {call: d}
m_one_lineage:
  params: {fn: x}
  applies_to: any
  tolerance: {rel: 0, abs: 0}
  oracles:
    igraph: {call: r}
    pyigraph: {call: p}
m_split:
  params: {fn: x}
  applies_to: any
  tolerance: {rel: 0, abs: 0}
  oracles:
    definition: {call: d}
    networkx: {call: n, differs_on: [g], differs_reason: "counts the loop twice: 2 where the definition gives 1"}
m_none:
  params: {fn: x}
  applies_to: any
  tolerance: {rel: 0, abs: 0}
  oracles:
    definition: {call: d, undefined_on: [g]}
"""
GOLDEN = {("definition", "m_two"): [1, 4, 3], ("networkx", "m_two"): [1, 4, 3],
          ("definition", "m_lone"): ["0.5"], ("igraph", "m_one_lineage"): [4], ("pyigraph", "m_one_lineage"): [4],
          ("definition", "m_split"): [1], ("networkx", "m_split"): [2]}
EDGES = "from,to\n0,1\n1,2\n"
SHA = hashlib.sha256(EDGES.encode()).hexdigest()


def family(value="1/2", plant="3/4", entry="m_lone", extra=""):
    return textwrap.dedent(f"""\
        [family]
        id = "fam"
        title = "t"
        area = "area"
        measure = "m"
        covers = ["undirected"]
        source = "s"
        method = "m"
        verified_by = ["hand"]

        [[case]]
        graph = "g"
        graph_sha256 = "{SHA}"
        entry = "{entry}"
        derivation = "d"
        value = {value!r}
        {extra}
        [[case.plant]]
        why = "w"
        value = {plant!r}
        """).replace("'", '"')


class Harness:
    def __init__(self, definition_imports=""):
        self.dir = Path(tempfile.mkdtemp())
        h = self.dir / "harness"
        (h / "manifest").mkdir(parents=True)
        (h / "manifest" / "area.yaml").write_text(MANIFEST)
        (h / "fixtures" / "g").mkdir(parents=True)
        (h / "fixtures" / "g" / "meta.json").write_text('{"n": 3, "directed": false, "weighted": false, "tags": []}')
        (h / "fixtures" / "g" / "edges.csv").write_text(EDGES)
        for (o, e), vals in GOLDEN.items():
            d = h / "golden" / o / "g"
            d.mkdir(parents=True, exist_ok=True)
            (d / f"{e}.csv").write_text("value\n" + "".join(f"{v}\n" for v in vals))
        (h / "oracles").mkdir()
        (h / "oracles" / "area_definition_oracle.py").write_text(definition_imports + "\nX = 1\n")
        self.harness = h
        self.answers = self.dir / "answers"
        self.answers.mkdir()

    def family(self, text):
        (self.answers / "fam.toml").write_text(text)

    def build(self):
        return co.build(harness=self.harness, adir=self.answers)

    def close(self):
        shutil.rmtree(self.dir)


def status(res, entry):
    return next(t["status"] for t in res["table"] if t["entry"] == entry)


class Lineage(unittest.TestCase):
    def test_rule(self):
        lin = co.load_lineage()
        self.assertEqual(co.lineage_of(lin, "pyigraph", "e", "a"), "igraph")
        self.assertEqual(co.lineage_of(lin, "bctpy", "e", "a"), "bct")
        self.assertEqual(co.lineage_of(lin, "manynet", "e", "a"), "igraph")
        self.assertEqual(co.lineage_of(lin, "definition", "e", "paths"), "definition")
        self.assertEqual(co.lineage_of(lin, "definition", "ap_anything", "approximation"), "definition")
        self.assertEqual(co.lineage_of(lin, "definition", "cx_cfb_approx", "centrality_extra"), "networkx")
        self.assertEqual(co.lineage_of(lin, "definition", "cx_load", "centrality_extra"), "definition")
        self.assertEqual(co.lineage_of(lin, "published/degree", "e", "a"), "published")


class Rows(unittest.TestCase):
    def setUp(self):
        self.h = Harness()

    def tearDown(self):
        self.h.close()

    def test_statuses(self):
        res = self.h.build()
        self.assertEqual(status(res, "m_two"), "corroborated")
        self.assertEqual(status(res, "m_lone"), "single")
        self.assertEqual(status(res, "m_one_lineage"), "single")   # two wrappers of one library: one source
        self.assertEqual(status(res, "m_split"), "split")
        self.assertEqual(status(res, "m_none"), "unchecked")
        self.assertEqual(res["entries"]["m_none"]["status"], "no-reference")
        self.assertEqual(res["entries"]["m_lone"]["status"], "uncorroborated")
        self.assertEqual(res["vec_lone"]["definition"], 2)       # m_lone and m_split

    def test_a_reading_is_no_source_of_a_value(self):
        """An entry of readings.yaml carries the lineage of the tool it restates, is counted apart,
        and takes no other oracle (the tool beside its own reading would corroborate itself)."""
        text = ("m_read:\n  params: {fn: reading, of: m_split, tool: networkx, graph: [one_edge]}\n"
                "  applies_to: any\n  tolerance: {rel: 0, abs: 0}\n  oracles:\n    definition: {call: d}\n")
        before = self.h.build()
        (self.h.harness / "manifest" / "readings.yaml").write_text(text)
        (self.h.harness / "golden" / "definition" / "g" / "m_read.csv").write_text("value\n2\n")
        res = self.h.build()
        row = next(t for t in res["table"] if t["entry"] == "m_read")
        self.assertEqual((row["status"], row["lineages"]), ("reading", "networkx"))
        self.assertEqual(res["entries"]["m_read"]["status"], "reading")
        self.assertEqual((res["vec_count"], res["vec_lone"]), (before["vec_count"], before["vec_lone"]))
        self.assertNotIn("m_read", {r["entry"] for r in res["lanes"]})
        self.assertEqual(res["problems"], [])
        (self.h.harness / "manifest" / "readings.yaml").write_text(text + "    igraph: {call: i}\n")
        self.assertTrue(any("takes no other oracle (igraph)" in p for p in self.h.build()["problems"]))

    def test_case_corroborates_and_plants_fire(self):
        self.h.family(family())
        res = self.h.build()
        self.assertEqual(status(res, "m_lone"), "corroborated")
        self.assertEqual(res["problems"], [])
        got = {p["plant"]: (p["outcome"], p["ok"]) for p in res["plants"]}
        self.assertEqual(got, {"x2": ("contradicted", True), "x0.5": ("agree", True),
                               "named1": ("contradicted", True)})

    def test_wrong_case_is_contradicted(self):
        self.h.family(family(value="1/3"))
        res = self.h.build()
        self.assertEqual(status(res, "m_lone"), "single")
        self.assertTrue(any("contradicts the definition reference" in p for p in res["problems"]))

    def test_closed_form_case(self):
        self.h.family(family(value="log2(2)/2", plant="ln(2)/2"))
        res = self.h.build()
        self.assertEqual(res["problems"], [])
        self.assertEqual(status(res, "m_lone"), "corroborated")

    def test_a_plant_that_is_the_answer_fails(self):
        self.h.family(family(plant="1/2"))
        res = self.h.build()
        _f, _t, _s, problems = co.outputs(res, self.h.dir / "nopin.toml")
        self.assertTrue(any("plant named1 of fam" in p for p in problems))

    def test_zero_tolerance_plant_is_one_ulp(self):
        self.h.family(family(value=[1, 4, 3], plant=[1, 4, 4], entry="m_two"))
        res = self.h.build()
        self.assertEqual(res["problems"], [])
        self.assertEqual({p["plant"] for p in res["plants"]}, {"ulp", "named1"})
        self.assertTrue(all(p["ok"] for p in res["plants"]))

    def test_plant_moves_a_value_the_tolerance_gives_room_at(self):
        """A relative tolerance gives no room at 0: half of it moved there is one ulp, which the case must
        contradict, so the plant would ask for the wrong outcome. The next value is moved."""
        rel = {"abs": 0.0, "rel": 1e-9}
        self.assertEqual(co.moved([0.0, 2.0], rel, 0.5), [0.0, 2.0 + 0.5 * 2e-9])
        self.assertEqual(co.moved([math.nan, 0.0], rel, 2.0)[1], math.nextafter(0.0, math.inf))
        self.assertIsNone(co.moved([0.0, 0.0], rel, 0.5))       # nothing lies within the tolerance
        self.assertEqual(co.moved([0.0, 2.0], {"abs": 1e-9, "rel": 0.0}, 0.5), [0.5e-9, 2.0])
        self.assertEqual(co.moved([0.0, 2.0], {"abs": 0.0, "rel": 0.0}, 0.5)[0], math.nextafter(0.0, math.inf))
        self.assertIsNone(co.moved([math.nan], rel, 2.0))

    def test_partial_case_does_not_corroborate(self):
        self.h.family(family(value=[1, 4], plant=[1, 5], entry="m_two", extra="first = 2"))
        res = self.h.build()
        self.assertEqual(res["problems"], [])
        self.assertEqual([c["outcome"] for c in res["checks"]], ["agree_in_part", "agree_in_part"])
        row = next(t for t in res["table"] if t["entry"] == "m_two")
        self.assertNotIn("answers:fam", row["lineages"])

    def test_moved_graph_is_refused(self):
        self.h.family(family())
        (self.h.harness / "fixtures" / "g" / "edges.csv").write_text(EDGES + "2,0\n")
        res = self.h.build()
        self.assertTrue(any("was derived for" in p for p in res["problems"]))

    def test_case_without_plant_is_refused(self):
        self.h.family(family().split("[[case.plant]]")[0])
        with self.assertRaises(SystemExit):
            self.h.build()


class Disagreement(unittest.TestCase):
    """Two reference values of different lineages on one row that differ beyond the pair tolerance
    fail the check; a declared difference does not; the planted pairs fire."""

    def setUp(self):
        self.h = Harness()

    def tearDown(self):
        self.h.close()

    def test_a_declared_difference_is_no_disagreement(self):
        res = self.h.build()
        self.assertEqual(res["disagreements"], [])
        self.assertEqual(res["problems"], [])

    def test_two_values_that_differ_fail(self):
        m = self.h.harness / "manifest" / "area.yaml"
        m.write_text(m.read_text().replace(
            ', differs_on: [g], differs_reason: "counts the loop twice: 2 where the definition gives 1"', ""))
        res = self.h.build()
        self.assertEqual([(d["entry"], d["a"], d["b"]) for d in res["disagreements"]],
                         [("m_split", "definition", "networkx")])
        self.assertTrue(any(p.startswith("row g/m_split: the reference values of definition and networkx disagree")
                            for p in res["problems"]))
        self.assertEqual(status(res, "m_split"), "split")

    def test_a_planted_value_is_caught_and_a_miss_is_reported(self):
        res = co.build(harness=self.h.harness, adir=self.h.answers, plant=co.parse_plant("g/m_two/networkx:1:5"))
        self.assertEqual([(d["fixture"], d["entry"]) for d in res["disagreements"]], [("g", "m_two")])
        self.assertTrue(any("disagree beyond their pair tolerance" in p for p in res["problems"]))
        res = co.build(harness=self.h.harness, adir=self.h.answers, plant=co.parse_plant("g/m_two/gephi:1:5"))
        self.assertTrue(any("no side with a value there" in p for p in res["problems"]))

    def test_within_tolerance_agrees_past_it_fails(self):
        m = self.h.harness / "manifest" / "area.yaml"
        m.write_text(m.read_text().replace("m_two:\n  params: {fn: x}\n  applies_to: any\n  tolerance: {rel: 0, abs: 0}",
                                           "m_two:\n  params: {fn: x}\n  applies_to: any\n  tolerance: {rel: 0, abs: 1.0e-3}"))
        g = self.h.harness / "golden" / "networkx" / "g" / "m_two.csv"
        g.write_text("value\n1\n4.0015\n3\n")          # within the sum of the two sides' 1e-3
        self.assertEqual(self.h.build()["disagreements"], [])
        g.write_text("value\n1\n4.0025\n3\n")          # past it
        self.assertEqual(len(self.h.build()["disagreements"]), 1)

    def test_pair_plants_fire(self):
        res = self.h.build()
        self.assertEqual([(p["entry"], p["plant"], p["outcome"], p["ok"]) for p in res["pair_plants"]],
                         [("m_two", "ulp", "differs", True)])

    def test_no_pair_plant_is_a_problem(self):
        (self.h.harness / "golden" / "networkx" / "g" / "m_two.csv").unlink()
        res = self.h.build()
        self.assertTrue(any("no pair plant ran" in p for p in res["problems"]))


class Basis(unittest.TestCase):
    def test_basis_of(self):
        f = co.basis_of
        self.assertEqual(f({"a": {"definition", "networkx"}}), ("definition_tool", "networkx"))
        self.assertEqual(f({"a": {"igraph", "networkx"}}), ("two_tools", ""))
        self.assertEqual(f({"a": {"definition", "igraph", "networkx"}}), ("two_tools", ""))
        self.assertEqual(f({"a": {"definition", "answers:f"}}), ("definition_answer", ""))
        self.assertEqual(f({"a": {"networkx", "answers:f"}}), ("tool_answer", ""))
        # the strongest over the sides: one side's set has two tools
        self.assertEqual(f({"a": {"definition", "networkx"}, "b": {"igraph", "networkx"}}), ("two_tools", ""))
        self.assertEqual(f({"a": {"definition", "networkx", "answers:f"}}), ("definition_tool", "networkx"))
        self.assertEqual(f({"a": {"definition"}}), ("", ""))

    def test_rows_and_tool_areas(self):
        h = Harness()
        try:
            res = h.build()
            row = next(t for t in res["table"] if t["entry"] == "m_two")
            self.assertEqual((row["basis"], row["tool_area"]), ("definition_tool", 0))
            self.assertEqual(res["entries"]["m_two"]["definition_tool_rows"], 1)
            _f, _t, summary, _p = co.outputs(res, h.dir / "nopin.toml")
            b = summary["corroborated_by"]
            self.assertEqual((b["value_checked_rows"], b["corroborated_rows"], b["two_tools"], b["definition_tool"],
                              b["definition_tool_in_tool_area"]), (4, 1, 0, 1, 0))
            self.assertEqual(sum(b[k] for k in co.BASES), b["corroborated_rows"])
        finally:
            h.close()

    def test_the_tool_areas_are_manifest_areas_of_one_tool(self):
        lin = co.load_lineage()
        self.assertEqual(sorted(lin["tool_area"]), ["approximation", "bipartite_nx", "community_nx", "nx_order",
                                                    "nx_shims", "structure_nx"])
        for a in lin["tool_area"]:
            self.assertTrue((co.HARNESS / "manifest" / f"{a}.yaml").exists(), a)


class Imports(unittest.TestCase):
    def test_unreviewed_import_fails(self):
        h = Harness(definition_imports="import networkx as nx")
        try:
            res = h.build()
            self.assertTrue(any("imports networkx" in p for p in res["problems"]))
        finally:
            h.close()

    def reviewed(self, script, helper=None, **line):
        """The problems import_review finds in a definition script of area x, with one [[reviewed]] line."""
        with tempfile.TemporaryDirectory() as d:
            oracles = Path(d) / "oracles"
            oracles.mkdir()
            (oracles / "x_definition_oracle.py").write_text(script)
            if helper:
                (Path(d) / "aid.py").write_text(helper)
            lines = [dict({"area": "x", "why": "word " * co.MIN_REVIEW_WORDS}, **line)] if line else []
            return co.import_review({"shared": [], "reviewed": lines}, {"x": {"definition", "scipy", "networkx"}}, oracles)

    def test_a_library_routine_is_seen(self):
        """The plants: a routine of numpy.linalg or SciPy called under every way of naming it, and in a helper."""
        for script in ("import numpy as np\nx = np.linalg.eigh(a)", "from numpy.linalg import eigh\neigh(a)",
                       "def f():\n    from numpy import linalg\n    return linalg.eigh(a)"):
            self.assertIn("calls numpy.linalg.eigh:", " ".join(self.reviewed(script)), script)
        self.assertIn("scipy.optimize.milp", " ".join(self.reviewed("from scipy.optimize import milp\nmilp(c)")))
        aid = "import scipy.linalg\ndef f(a):\n    return scipy.linalg.expm(a)"
        self.assertIn("calls scipy.linalg.expm:", " ".join(self.reviewed("import aid\naid.f(a)", aid)))
        self.assertIn("imports networkx", " ".join(self.reviewed("import aid", "import networkx")))

    def test_a_reviewed_routine_passes_and_a_stale_line_fails(self):
        script = "import numpy as np\nx = np.linalg.eigh(a)\ny = np.linalg.norm(a)"
        self.assertEqual(self.reviewed(script, imports=["numpy.linalg.eigh"]), [])
        self.assertIn("does not call", " ".join(self.reviewed(script, imports=["numpy.linalg.eigh", "numpy.linalg.inv"])))
        self.assertIn("say why", " ".join(self.reviewed(script, imports=["numpy.linalg.eigh"], why="it is fine")))

    def test_every_definition_script_is_reviewed(self):
        areas = {p.name.removesuffix("_definition_oracle.py"): {"definition", *co.IMPORTS}
                 for p in (co.HARNESS / "oracles").glob("*_definition_oracle.py")}
        found = [p for p in co.import_review(co.load_lineage(), areas) if " calls " in p or "does not call" in p]
        self.assertEqual(found, [])

    def test_unrelated_import_passes(self):
        h = Harness(definition_imports="import numpy")
        try:
            self.assertEqual(h.build()["problems"], [])
        finally:
            h.close()


class Delivers(unittest.TestCase):
    LIN = {"library": {"stats": "r-stats", "sna": "sna"}, "wrapper": [], "shared": [], "reviewed": [],
           "general": {"stats"}}

    def review(self, call, oracle="sna", spec=None, **declared):
        lin = {**self.LIN, "delivers": {(oracle, e): v for e, v in declared.items()}}
        return co.delivers_review(lin, {"m": {"oracles": {oracle: {"call": call, **(spec or {})}, "definition": {}}}})

    def test_every_side_says_what_the_tool_delivers(self):
        """The plants: a side with no line, a line with no side, a kind that is none, no word of what is given."""
        for call in ("largest cor over every partition", "sna::betweenness(m)"):  # the words do not matter
            self.assertTrue(any("does not say" in p for p in self.review(call)), call)
            self.assertEqual(self.review(call, m=("value", "-")), [])
        self.assertTrue(any("has no side" in p for p in self.review("f()", m=("value", "-"), gone=("value", "-"))))
        self.assertTrue(any("not one of" in p for p in self.review("f()", m=("half", "the first two columns only"))))
        for kind in ("steps", "input", "object"):
            self.assertTrue(any("say what the tool gives" in p for p in self.review("f()", m=(kind, "-"))), kind)
            self.assertEqual(self.review("f()", m=(kind, "the distances; the quotient is the script's")), [])
        self.assertEqual(self.review("", spec={"everywhere": "no value"}), [])

    def test_a_general_library_names_the_function_that_returns_the_value(self):
        self.assertTrue(any("general library" in p for p in self.review("a sum of cor()", "stats", m=("value", "-"))))
        named = ("value", "stats::cmdscale")
        self.assertEqual(self.review("stats::cmdscale(d)$points", "stats", m=named), [])
        self.assertTrue(any("is not in it" in p for p in self.review("our own loop", "stats", m=named)))

    LOOPS = {"lineage": "networkx", "entries": ["pair"], "why": "it lists a loop as one pair of ends, and every other undirected edge from both",
             "corroborated_by": "a second tool that takes a loop of an undirected network as one pair of ends too"}
    SHOWN = {"shown_by": ["both"], "entries": ["cell"], "why": "the cell of a loop is one in the matrix of two other tools, which the entry named shows"}
    ONCE = {e: {"params": {"loops": "once"}} for e in ("pair", "cell", "both", "new")} | {"plain": {}}
    SEEN = {("pair", "g"): {"networkx"}, ("cell", "g"): {"networkx"}, ("both", "g"): {"networkx", "rustworkx"}, ("plain", "g"): {"networkx"}}

    def test_a_loop_taken_once_as_one_tool_takes_it(self):
        lin = {**self.LIN, "looped": {"g"}, "loops_once": [self.LOOPS, self.SHOWN]}
        self.assertEqual(co.lineage_of(lin, "definition", "pair", "area", "g"), "networkx")
        for e, g in (("pair", "h"), ("pair", None), ("cell", "g"), ("plain", "g")):
            self.assertEqual(co.lineage_of(lin, "definition", e, "area", g), "definition", (e, g))

    def test_the_tables_of_a_loop_taken_once_are_held_to_the_values(self):
        def review(tables, seen=self.SEEN):
            return " | ".join(co.loops_review({"loops_once": tables}, self.ONCE, seen))
        self.assertEqual(review([self.LOOPS, self.SHOWN]), "")
        self.assertIn("pair takes an undirected self-loop once and one tool alone", review([self.SHOWN]))
        self.assertIn("new takes", review([self.LOOPS, self.SHOWN], {**self.SEEN, ("new", "g"): {"igraph"}}))
        self.assertIn("by rustworkx, not by networkx alone", review([self.LOOPS, self.SHOWN], {**self.SEEN, ("pair", "g"): {"rustworkx"}}))
        self.assertIn("pair is no entry", review([self.LOOPS, self.SHOWN], {**self.SEEN, ("pair", "g"): {"rustworkx", "igraph"}}))
        self.assertIn("both does not show it", review([self.LOOPS, self.SHOWN], {**self.SEEN, ("both", "g"): {"networkx"}}))
        self.assertIn("plain is no entry", review([self.LOOPS, dict(self.SHOWN, entries=["cell", "plain"])]))
        self.assertIn("listed twice", review([self.LOOPS, self.LOOPS, self.SHOWN]))
        self.assertIn("at least 12 words", review([dict(self.LOOPS, why="short"), self.SHOWN]))
        given = {"given_to": "igraph", "entries": ["new"], "why": "it correlates the pairs that our script lists, and a loop is one of them there"}
        self.assertEqual(review([self.LOOPS, self.SHOWN, given], {**self.SEEN, ("new", "g"): {"igraph"}}), "")
        self.assertIn("not by igraph alone", review([self.LOOPS, self.SHOWN, given], {**self.SEEN, ("new", "g"): {"networkx"}}))
        self.assertEqual(co.loops_review({"loops_once": [self.SHOWN], "restated": [{"entries": ["pair"]}]}, self.ONCE, self.SEEN), [])
        self.assertIn("takes entries and why", review([dict(self.LOOPS, on="loops"), self.SHOWN]))

    ARCS = {"lineage": "networkx", "entries": ["cut"], "why": "it counts the arcs of a cut both ways and those of a volume one way, which nobody published",
            "corroborated_by": "a second tool that computes a cut and a volume of a directed network by itself"}
    ALSO = {"shown_by": ["two"], "entries": ["one"], "why": "another tool pairs the same degrees at the two ends of an arc, which the entry named shows"}
    GIVEN = {"given_to": "networkx", "entries": ["made"], "why": "it is handed the undirected network that our script makes of the arcs in both directions"}
    ANY = {e: {"applies_to": "any"} for e in ("cut", "one", "two", "made")} | {"und": {"applies_to": "undirected"}}
    THERE = {("cut", "d"): {"networkx"}, ("one", "d"): {"networkx"}, ("two", "d"): {"igraph"}, ("made", "d"): {"networkx"}}

    def test_the_directions_as_one_tool_reads_them(self):
        lin = {**self.LIN, "arcs": {"d"}, "arcs_read": [self.ARCS, self.ALSO, self.GIVEN]}
        self.assertEqual(co.lineage_of(lin, "definition", "cut", "area", "d"), "networkx")
        for e, g in (("cut", "u"), ("cut", None), ("one", "d"), ("made", "d")):
            self.assertEqual(co.lineage_of(lin, "definition", e, "area", g), "definition", (e, g))

    def test_the_tables_of_the_directions_are_held_to_the_values(self):
        def review(tables, seen=self.THERE):
            return " | ".join(co.arcs_review({"arcs_read": tables}, self.ANY, seen))
        good = [self.ARCS, self.ALSO, self.GIVEN]
        self.assertEqual(review(good), "")
        self.assertIn("by igraph, networkx, not by networkx alone", review(good, {**self.THERE, ("cut", "e"): {"igraph"}}))
        self.assertIn("not by networkx alone", review(good, {**self.THERE, ("made", "d"): {"sna"}}))
        self.assertIn("two shows nothing for one", review(good, {**self.THERE, ("two", "d"): {"networkx"}}))
        self.assertIn("there is no reading to name", review(good, {k: v for k, v in self.THERE.items() if k[0] != "cut"}))
        self.assertIn("und is no entry that is asked", review([dict(self.ARCS, entries=["und"])]))
        self.assertIn("listed twice", review([self.ARCS, *good]))
        self.assertIn("at least 12 words", review([dict(self.ARCS, why="short"), self.ALSO]))
        self.assertIn("takes entries and why", review([dict(self.ARCS, on="directed")]))
        self.assertIn("is [[restated]]", " ".join(co.arcs_review({"arcs_read": good, "restated": [{"entries": ["cut"]}]}, self.ANY, self.THERE)))

    def test_the_directed_rows_that_follow_one_tool_alone(self):
        lin, areas = co.load_lineage(), {"cut_measures_weighted": "cut_measures", "node_redundancy": "bipartite_nx", "avg_nbr_deg_weighted": "assortativity"}
        for e, g, want in (("cut_measures_weighted", "real_small_bea_use71", "networkx"), ("cut_measures_weighted", "real_weights_und", "definition"),
                           ("node_redundancy", "gnp_dir_dense", "networkx"), ("node_redundancy", "empty", "definition"),
                           ("avg_nbr_deg_weighted", "weighted_dir", "definition")):
            self.assertEqual(co.lineage_of(lin, "definition", e, areas[e], g), want, (e, g))

    def test_lineage_of_what_the_script_computes(self):
        lin = {**self.LIN, "delivers": {("sna", "a"): ("steps", "x"), ("sna", "b"): ("input", "x"),
                                        ("sna", "c"): ("object", "x"), ("sna", "d"): ("value", "-")}}
        self.assertEqual([co.lineage_of(lin, "sna", e, "area") for e in "abcd"],
                         ["definition", "definition", "sna", "sna"])
        again = {**lin, "restated": [{"area": "area", "lineage": "igraph", "entries": ["a"]}]}
        self.assertEqual({co.lineage_of(again, o, "a", "area") for o in ("sna", "definition")}, {"igraph"})
        spec = {"exact_on": ["g"]}
        self.assertEqual(co.lineage_of(lin, "sna", "d", "area", "g", spec), "definition")
        self.assertEqual(co.lineage_of(lin, "sna", "d", "area", "h", spec), "sna")

    def test_a_restated_definition_stands_for_the_tool_only_where_the_tool_has_a_value(self):
        h = Harness()
        lin = co.load_lineage()
        lin["restated"] = [{"area": "area", "lineage": "networkx", "entries": ["m_two"], "why": "", "corroborated_by": ""}]
        try:
            with unittest.mock.patch.object(co, "load_lineage", lambda *a: lin):
                def row():
                    return next(t for t in co.build(harness=h.harness, adir=h.answers)["table"] if t["entry"] == "m_two")
                self.assertEqual((row()["status"], row()["lineages"]), ("single", "networkx"))
                (h.harness / "golden" / "networkx" / "g" / "m_two.csv").unlink()
                self.assertEqual((row()["status"], row()["lineages"]), ("single", "definition"))
        finally:
            h.close()

    def test_the_reason_of_an_entry_whose_tools_give_steps_alone(self):
        lin = {**self.LIN, "delivers": {("sna", "a"): ("steps", "the distances"), ("sna", "b"): ("value", "-")}}
        m = {e: {"oracles": {"definition": {}, "sna": {}}} for e in "ab"}
        ent = {e: {"status": "uncorroborated"} for e in "ab"}
        self.assertEqual(co.steps_reasons(ent, m, lin), {"a": "sna gives the distances"})


class Markers(unittest.TestCase):
    LINE = '[[marker]]\nkind = "{}"\nentries = ["m_two"]\nwhy = "one two three four five six"\n'

    def test_marker_of(self):
        na = co.cells.NA
        self.assertEqual(co.marker_of([-1.0, (-1.0, -1.0)]), "-1")
        self.assertEqual(co.marker_of([na, na]), "NA")
        self.assertEqual([co.marker_of(x) for x in ([], [float("nan")], [na, -1.0])], ["empty", "nan", "mixed"])
        for raw in ([-1.0, 2.0], [0.0]):
            self.assertIsNone(co.marker_of(raw), raw)

    def build(self, value, text):
        """The status of entry m_two when both of its sides hold only `value`, under this file of markers,
        and the problems that name it."""
        h = Harness()
        try:
            (h.harness / "golden" / "FORMAT").write_text("2\n")
            for o in ("definition", "networkx"):
                (h.harness / "golden" / o / "g" / "m_two.csv").write_text("value\n" + f"{value}\n" * 3)
            f = h.dir / "no_value.toml"
            f.write_text(text)
            res = co.build(harness=h.harness, adir=h.answers, no_value=f)
            return ({t["status"] for t in res["table"] if t["entry"] == "m_two"},
                    [p for p in res["problems"] if "m_two" in p])
        finally:
            h.close()

    def test_two_markers_are_no_agreement(self):
        for kind in ("limit", "undefined"):
            self.assertEqual(self.build("-1", self.LINE.format(kind)), ({"no_value"}, []))
        for kind in ("answer", "refused"):                         # the tool said so
            self.assertEqual(self.build("-1", self.LINE.format(kind)), ({"corroborated"}, []))
        here = self.LINE.format("refused") + 'ours_on = ["g"]\n'     # but was not asked on this fixture
        self.assertEqual(self.build("-1", here), ({"no_value"}, []))
        _status, problems = self.build("-1", "")                     # the plant: nobody said what -1 means
        self.assertTrue(any("say in agreement/no_value.toml" in p for p in problems))
        self.assertEqual(self.build("NA", "")[0], {"no_value"})
        self.assertEqual(self.build("nan", ""), ({"corroborated"}, []))   # 0/0 is what a tool returns
        self.assertEqual(self.build("nan", self.LINE.format("undefined")), ({"no_value"}, []))
        self.assertEqual(self.build("NA", self.LINE.format("answer")), ({"corroborated"}, []))

    def test_a_constant_row_is_not_a_marker_row(self):
        """An entry of 1, or -1 where there is nothing to test: its rows of 1 are constant, and a row of -1 on which two
        sources agree is no more than that: it must not make the entry a corroborated one."""
        h = Harness()
        try:
            for o in ("definition", "networkx"):
                (h.harness / "golden" / o / "g" / "m_two.csv").write_text("value\n-1\n-1\n-1\n")
            f = h.dir / "no_value.toml"
            f.write_text(self.LINE.format("answer"))
            with unittest.mock.patch.object(co.refs, "classed_constant", lambda *a, **k: {"m_two": ("1", 9)}):
                rows = {t["entry"]: t for t in co.build(harness=h.harness, adir=h.answers, no_value=f)["table"]}
                self.assertEqual((rows["m_two"]["status"], rows["m_two"]["marker"]), ("constant", "-1"))
                for o in ("definition", "networkx"):
                    (h.harness / "golden" / o / "g" / "m_two.csv").write_text("value\n1\n1\n1\n")
                rows = {t["entry"]: t for t in co.build(harness=h.harness, adir=h.answers, no_value=f)["table"]}
                self.assertEqual(rows["m_two"]["status"], "constant")
        finally:
            h.close()

    def test_repeats(self):
        h = Harness()
        try:
            for f in range(3):
                for e, v in (("a", f), ("b", f), ("c", f + (f == 2))):
                    d = h.harness / "golden" / "networkx" / f"f{f}"
                    d.mkdir(parents=True, exist_ok=True)
                    (d / f"{e}.csv").write_text(f"value\n{v}\n")
            self.assertEqual(co.repeats(h.harness, ["a", "b", "c"]), [["a", "b"]])
            d = h.harness / "golden" / "igraph" / "f0"               # a second tool tells them apart
            d.mkdir(parents=True, exist_ok=True)
            (d / "a.csv").write_text("value\n0\n")
            (d / "b.csv").write_text("value\n9\n")
            self.assertEqual(co.repeats(h.harness, ["a", "b", "c"], same=[["c", "a"]]), [["a", "c"]])
            self.assertEqual(co.repeats(h.harness, ["a", "b", "c"]), [])
        finally:
            h.close()

    def test_a_pair_equal_on_every_network_is_one_piece_of_evidence(self):
        """[[equal]] of harness/inseparable.toml joins what [[same]] does, a block with `with` pair by pair; entries that
        are gone join nothing."""
        with tempfile.TemporaryDirectory() as d:
            listed = Path(d) / "listed.toml"
            listed.write_text('[[equal]]\nentries = ["a", "b"]\nreason = "r"\n[[equal]]\nentries = ["c"]\nwith = ["d", "gone"]\n')
            groups = co.one_answer({"same": [{"entries": ["e", "f"]}]}, dict.fromkeys("abcdef"), listed)
        self.assertEqual(groups, [["e", "f"], ["a", "b"], ["c", "d"]])
        good = {e: {"status": "corroborated"} for e in "abc"}
        self.assertEqual(co.told_apart(good, groups), {"corroborated_entries": 3, "counted_once": 2})

    def test_the_file_is_well_formed(self):
        kinds, _ours, problems = co.load_markers()
        self.assertEqual(problems, [])
        self.assertEqual(kinds["nxs_recursive_cycles_set"], "limit")


class Pin(unittest.TestCase):
    def test_gate(self):
        h = Harness()
        try:
            res = h.build()
            pin = h.dir / "pin.toml"
            none = h.dir / "no_reasons.toml"
            # m_lone, m_split uncorroborated; m_one_lineage too; m_none no-reference; 3 rows
            pin.write_text("uncorroborated_entries = 3\nno_reference_entries = 1\nuncorroborated_rows = 3\nconstant_entries = 0\n"
                           "unexplained_entries = 4\n")
            self.assertEqual(co.outputs(res, pin, none)[3], [])
            pin.write_text("uncorroborated_entries = 2\nno_reference_entries = 1\nuncorroborated_rows = 3\nconstant_entries = 0\n"
                           "unexplained_entries = 4\n")
            self.assertTrue(any("rose to 3" in p for p in co.outputs(res, pin, none)[3]))
            pin.write_text("uncorroborated_entries = 4\nno_reference_entries = 1\nuncorroborated_rows = 3\nconstant_entries = 0\n"
                           "unexplained_entries = 4\n")
            self.assertTrue(any("fell to 3" in p for p in co.outputs(res, pin, none)[3]))
        finally:
            h.close()


REASON = "a check of the candidate's own output, one by construction, which no other tool computes at all"


def reasons_text(*entries, kind="contract", reason=REASON):
    return "".join(f'[[entry]]\nentry = "{e}"\nkind = "{kind}"\nreason = "{reason}"\n\n' for e in entries)


class NamedReasons(unittest.TestCase):
    """agreement/no_second_source.toml: an entry without its reason is counted, a reason on an
    entry with a second source fails, and so do a bad kind, a short reason and a false bound."""

    def setUp(self):
        self.h = Harness()
        self.res = self.h.build()
        self.pin = self.h.dir / "pin.toml"
        self.reasons = self.h.dir / "reasons.toml"

    def tearDown(self):
        self.h.close()

    def problems(self, text, unexplained):
        self.reasons.write_text(text)
        self.pin.write_text("uncorroborated_entries = 3\nno_reference_entries = 1\nuncorroborated_rows = 3\nconstant_entries = 0\n"
                            f"unexplained_entries = {unexplained}\n")
        return co.outputs(self.res, self.pin, self.reasons)[3]

    def test_every_entry_named_passes(self):
        self.assertEqual(self.problems(reasons_text("m_lone", "m_split", "m_one_lineage", "m_none"), 0), [])
        summary = co.outputs(self.res, self.pin, self.reasons)[2]
        self.assertEqual(summary["no_second_source"]["unexplained"], [])
        self.assertEqual(summary["counts"]["unexplained_entries"], 0)

    def test_planted_missing_reason_is_caught(self):
        # the pin is zero; one reason dropped: the count rises above it
        probs = self.problems(reasons_text("m_lone", "m_split", "m_one_lineage"), 0)
        self.assertTrue(any(p.startswith("unexplained_entries rose to 1") for p in probs), probs)

    def test_reason_on_corroborated_entry_fails(self):
        probs = self.problems(reasons_text("m_two", "m_lone", "m_split", "m_one_lineage", "m_none"), 0)
        self.assertTrue(any("m_two is corroborated: remove its reason" in p for p in probs), probs)

    def test_bad_kind_short_reason_and_false_bound_fail(self):
        probs = self.problems(reasons_text("m_lone", kind="unknown") + reasons_text("m_split", reason="too short")
                              + reasons_text("m_none", kind="bound") + reasons_text("m_one_lineage"), 0)
        self.assertTrue(any("kind 'unknown'" in p for p in probs), probs)
        self.assertTrue(any("at least" in p for p in probs), probs)
        self.assertTrue(any("m_none is named a bound" in p for p in probs), probs)

    def test_no_row_kind_on_an_entry_with_rows_fails(self):
        probs = self.problems(reasons_text("m_lone", kind="undefined") + reasons_text("m_split", "m_one_lineage")
                              + reasons_text("m_none", kind="undefined"), 0)
        self.assertTrue(any("m_lone is named undefined but has 1 value-checked rows" in p for p in probs), probs)
        self.assertFalse(any("m_none is named" in p for p in probs), probs)

    def test_tool_order_needs_a_corroborated_values_in(self):
        order = ('[[entry]]\nentry = "m_lone"\nkind = "tool_order"\nvalues_in = "{}"\nreason = "' + REASON + '"\n\n')
        rest = reasons_text("m_split", "m_one_lineage", "m_none")
        self.assertEqual(self.problems(order.format("m_two") + rest, 0), [])
        probs = self.problems(order.format("m_split") + rest, 0)
        self.assertTrue(any("values_in m_split is uncorroborated" in p for p in probs), probs)
        probs = self.problems(order.format("nowhere") + rest, 0)
        self.assertTrue(any("values_in 'nowhere' is not a manifest entry" in p for p in probs), probs)
        probs = self.problems(reasons_text("m_lone", kind="tool_order") + rest, 0)
        self.assertTrue(any("values_in goes with the kinds" in p for p in probs), probs)
        probs = self.problems(order.format("m_two").replace("tool_order", "contract") + rest, 0)
        self.assertTrue(any("values_in goes with the kinds" in p for p in probs), probs)

    def test_proprietary_needs_a_citation_a_definition_and_a_family(self):
        prop = ('[[entry]]\nentry = "{}"\nkind = "proprietary"\ndocumented_in = "{}"\nreason = "'
                + REASON + '"\n\n')
        rest = reasons_text("m_split", "m_none")
        # the plant: an empty citation fails
        probs = self.problems(prop.format("m_lone", "  ") + reasons_text("m_one_lineage") + rest, 0)
        self.assertTrue(any("documented_in is empty" in p for p in probs), probs)
        # no citation at all, or a citation on another kind, fails
        probs = self.problems(reasons_text("m_lone", kind="proprietary") + reasons_text("m_one_lineage") + rest, 0)
        self.assertTrue(any("documented_in goes with kind proprietary" in p for p in probs), probs)
        # m_lone has a definition oracle but no known-answer family; m_one_lineage has no definition
        probs = self.problems(prop.format("m_lone", "Manual 4.2") + prop.format("m_one_lineage", "Manual 4.2")
                              + rest, 0)
        self.assertTrue(any("m_lone is named proprietary but no known-answer family" in p for p in probs), probs)
        self.assertTrue(any("m_one_lineage is named proprietary but has no definition oracle" in p
                            for p in probs), probs)
        # a partial entry with all three passes
        ent = {"m_p": {"status": "partial", "rows": 3, "answers": {"fam"}}}
        manifest = {"m_p": {"oracles": {"definition": {"call": "d"}}}}
        reason = {"m_p": {"kind": "proprietary", "reason": REASON, "documented_in": "Manual 4.2"}}
        self.assertEqual(co.reason_problems(ent, manifest, reason), [])
        # and a partial entry may not carry any other kind
        reason["m_p"] = {"kind": "contract", "reason": REASON}
        self.assertTrue(any("m_p is partial: remove its reason" in p
                            for p in co.reason_problems(ent, manifest, reason)))

    def test_proprietary_never_counts_as_corroborated(self):
        base = reasons_text("m_lone", "m_split", "m_one_lineage", "m_none")
        self.problems(base, 0)
        before = co.outputs(self.res, self.pin, self.reasons)[2]["counts"]
        self.problems(base.replace('entry = "m_lone"\nkind = "contract"',
                                   'entry = "m_lone"\nkind = "proprietary"\ndocumented_in = "Manual 4.2"'), 0)
        after = co.outputs(self.res, self.pin, self.reasons)[2]["counts"]
        self.assertEqual(before, after)

    def test_unknown_entry_fails(self):
        probs = self.problems(reasons_text("m_lone", "m_split", "m_one_lineage", "m_none", "nowhere"), 0)
        self.assertTrue(any("nowhere is not a manifest entry" in p for p in probs), probs)


class WorkflowPlants(unittest.TestCase):
    """The planted pin and the planted missing reason of corroboration.yml, made by the workflow's own lines: each brings
    its problem whether the count stands above, on or below the committed pin (a pin one lower fires on it alone)."""

    def plant(self, step, *args):
        lines = (ROOT / ".github/workflows/corroboration.yml").read_text().split(f"- name: {step}\n")[1].split("<<'PY'\n")[1]
        code = textwrap.dedent(lines.split("          PY\n")[0])
        subprocess.run([sys.executable, "-", *map(str, args)], input=code, text=True, cwd=self.h.dir, check=True)

    def test_each_fires_whatever_the_count_is(self):
        self.h = Harness()
        self.addCleanup(self.h.close)
        res = self.h.build()
        d = self.h.dir
        pin, reasons, planted, dropped = (d / x for x in ("pin.toml", "reasons.toml", "planted.toml", "dropped.toml"))
        (d / "tables").mkdir()
        # the first line is stale (m_two has its second source): dropping it would change no count
        reasons.write_text("# the reasons\n\n" + reasons_text("m_two", "m_lone", "m_split", "m_one_lineage"))
        for stands in (1, 3, 9):
            pin.write_text(f"uncorroborated_entries = {stands}\nno_reference_entries = {stands}\nuncorroborated_rows = {stands}\n"
                           f"constant_entries = {stands}\nunexplained_entries = {stands}\n")
            files, _, _, before = co.outputs(res, pin, reasons)
            for p, t in files.items():
                (d / "tables" / p.name).write_text(t)
            self.plant("A count above the pin is caught", "tables/summary.json", planted)
            new = [p for p in co.outputs(res, planted, reasons)[3] if p not in before]
            self.assertEqual([p.split(":")[0] for p in new], ["uncorroborated_entries rose to 3, above the pin 2"], stands)
            self.plant("An entry without its named reason is caught", reasons, dropped, planted)
            new = [p for p in co.outputs(res, planted, dropped)[3] if p not in before]
            self.assertEqual([p.split(":")[0] for p in new], ["unexplained_entries rose to 2, above the pin 1"], stands)


class Limits(unittest.TestCase):
    """The status limit-established: two independent sources, one limit, and never an established value."""
    ENTRIES = "\n".join(f"""{e}:
  params: {{fn: x}}
  applies_to: any
  compare: {mode}
  tolerance: {{rel: 1.0e-9, abs: 1000}}
  oracles:
    {a}: {{call: d}}
    {b}: {{call: n}}""" for e, mode, a, b in (("m_both", "le", "definition", "networkx"), ("m_far", "le", "definition", "networkx"),
                                               ("m_steps", "ge", "definition", "networkx"), ("m_kin", "ge", "igraph", "pyigraph"))) + "\n"
    VALUES = {"m_both": (7, 7), "m_far": (7, 8), "m_steps": (7, 7), "m_kin": (7, 7)}

    def setUp(self):
        self.h = Harness()
        with open(self.h.harness / "manifest" / "area.yaml", "a") as f:
            f.write(self.ENTRIES)
        for e, (x, y) in self.VALUES.items():
            for o, v in zip(("igraph", "pyigraph") if e == "m_kin" else ("definition", "networkx"), (x, y)):
                (self.h.harness / "golden" / o / "g" / f"{e}.csv").write_text(f"value\n{v}\n")
        real = co.load_lineage()
        lin = dict(real, delivers={**real["delivers"], ("networkx", "m_steps"): ("steps", "the script copies it")})
        with unittest.mock.patch.object(co, "load_lineage", lambda *a, **k: lin):
            self.res = self.h.build()

    def tearDown(self):
        self.h.close()

    def test_only_two_independent_equal_limits_give_the_status(self):
        got = {e: self.res["entries"][e]["status"] for e in self.VALUES}
        # off by a unit, although the entry's own tolerance would let 1000 pass; a side our script computes; one library twice
        self.assertEqual(got, {"m_both": co.LIMIT, "m_far": "no-reference", "m_steps": "no-reference", "m_kin": "no-reference"})
        self.assertEqual([(p["entry"], p["plant"], p["ok"]) for p in self.res["limit_plants"]],
                         [("m_both", "copied", True), ("m_both", "off by a unit", True)])

    def test_a_window_too_wide_fails_its_plant(self):
        with unittest.mock.patch.object(co, "LIMIT_REL", 0.5):
            self.assertEqual([p["ok"] for p in co.limit_plants("m", [{"a": [[7]], "b": [[7]]}])], [True, False])

    def test_one_network_that_differs_is_enough(self):
        same = {"a": [[3.0]], "b": [[3.0]]}
        self.assertTrue(co.established_limit([same, {"a": [[4.0]]}]))
        self.assertFalse(co.established_limit([same, {"a": [[4.0]], "b": [[5.0]]}]))
        self.assertFalse(co.established_limit([{"a": [[4.0], [4.0]]}]))
        self.assertFalse(co.established_limit([]))

    def test_it_is_counted_apart(self):
        """Neither a corroborated entry nor an established measure, and its reason has a kind of its own."""
        ent = {"lim": {"status": co.LIMIT, "rows": 0, "corroborated_rows": 0}}
        got = co.measure_states(ent, {"lim": {"kind": "limit"}}, {"restated": []}, {("lim", "t"): "M"}, {})
        self.assertEqual([(x["state"], x["established_entries"]) for x in got], [("limit_established", 0)])
        pin = self.h.dir / "pin.toml"
        reasons = self.h.dir / "reasons.toml"
        lone = reasons_text("m_lone", "m_split", "m_one_lineage", "m_none")
        rest = reasons_text("m_far", "m_steps", "m_kin", kind="bound")
        for kind, limit, say in (("limit", 1, None), ("bound", 1, "m_both is limit-established: remove its reason"), ("limit", 0, "limit_entries rose to 1")):
            pin.write_text("uncorroborated_entries = 3\nno_reference_entries = 4\nuncorroborated_rows = 3\nconstant_entries = 0\n"
                           f"unexplained_entries = 0\nlimit_entries = {limit}\n")
            reasons.write_text(lone + rest + reasons_text("m_both", kind=kind))
            probs = co.outputs(self.res, pin, reasons)[3]
            with self.subTest(kind=kind, limit=limit):
                self.assertEqual(bool(probs), say is not None, probs)
                self.assertTrue(say is None or any(say in p for p in probs), probs)


class NoWork(unittest.TestCase):
    """An entry on which sources agree only where the answer takes no work is a group of its own."""

    def entry(self, value, params="fn: x", n=3, listed=None):
        """The status of m_two when both of its sides hold `value`, and the pin problems."""
        h = Harness()
        try:
            text = MANIFEST.replace("m_two:\n  params: {fn: x}", f"m_two:\n  params: {{{params}}}")
            (h.harness / "manifest" / "area.yaml").write_text(text)
            (h.harness / "fixtures" / "g" / "meta.json").write_text(json.dumps({"n": n, "directed": False, "weighted": False, "tags": []}))
            for o in ("definition", "networkx"):
                (h.harness / "golden" / o / "g" / "m_two.csv").write_text("value\n" + "".join(f"{v}\n" for v in value))
            with unittest.mock.patch.object(co.trivial_references, "listed", lambda: listed or {}):
                res = h.build()
            pin = h.dir / "pin.toml"
            pin.write_text("trivial_entries = 0\n")
            d = res["entries"]["m_two"]
            return (status(res, "m_two"), d["status"], any("trivial_entries rose to 1" in p for p in co.outputs(res, pin)[3])), d
        finally:
            h.close()

    def test_an_answer_without_work_establishes_nothing(self):
        for value, n in (([0, 0, 0], 3), ([4, 4, 4], 3), (["nan"] * 3, 3), (["2", "0 1 2"], 3), ([1, 2], 2), ([5], 1)):
            self.assertEqual(self.entry(value, n=n)[0], ("corroborated", "trivial", True), value)
        for value in ([1, 4, 3], [7], ["2", "0 1"], [1, "nan", 1]):
            self.assertEqual(self.entry(value)[0], ("corroborated", "corroborated", False), value)
        # listed as the right answer on every network: a reference like any other
        self.assertEqual(self.entry([0, 0, 0], listed={"m_two": ("zero", "right", "w")})[0][1], "corroborated")

    def test_a_check_or_a_case_of_its_own_is_work(self):
        fits = lambda spec, values, n: co.takes_work(spec, values, False, lambda: (n, None, 0))  # noqa: E731
        self.assertFalse(fits({}, [1.0, 1.0, 1.0], 3))
        self.assertTrue(fits({"object": {"check": "mis_check"}}, [1.0, 1.0, 1.0], 3))
        own = {"oracles": {"definition": {"undefined_reason": "the cases are fixed and do not use the\n fixture graph"}}}
        self.assertTrue(fits(own, [3.0, 1.0], 2))
        self.assertFalse(fits({}, [3.0, 1.0], 2))
        self.assertFalse(co.takes_work({"object": {"check": "mis_check"}}, [-1.0], True, lambda: (9, None, 0)))
        parts = co.trivial_references.parts(4, [(0, 1), (2, 3)], False)
        for labels, want in (([5.0, 5.0, 7.0, 7.0], False), ([0.0, 0.0, 0.0, 1.0], True)):
            self.assertIs(co.takes_work({"compare": "partition"}, labels, False, lambda: (4, parts, 0)), want)

    def test_it_is_no_established_measure_and_the_page_names_it(self):
        ent = {"none": {"status": "trivial", "rows": 9, "corroborated_rows": 2}, "bag": {"status": "constant", "rows": 0}}
        with unittest.mock.patch.object(co.refs, "trivial_references", lambda *a: {"bag": "one bag"}):
            got = co.measure_states(ent, {}, {"restated": []}, {("none", "t"): "M", ("bag", "t"): "N"}, {"bag": "c"})
            self.assertEqual([(x["state"], x["established_entries"], x["open"][0]["why"]) for x in got], [("no_work", 0, co.NO_WORK)] * 2)
            got = {o["entry"]: (o["state"], o["detail"]) for o in co.open_entries(ent, {}, {"restated": []}, {}, {"bag": ("c", "why")})}
        self.assertEqual(got, {"none": ("no_work", "Sources agree on 2 of its 9 networks, and none of these takes work."), "bag": ("no_work", "why")})


class Standing(unittest.TestCase):
    """What a measure's page says first: measures.json, and a reading nobody has confirmed."""

    def test_the_states(self):
        ent = {e: {"status": s, "rows": 3, "corroborated_rows": c} for e, s, c in (
            ("good", "corroborated", 3), ("part", "partial", 1), ("copy", "uncorroborated", 0), ("run", "uncorroborated", 0),
            ("flat", "constant", 0), ("object", "constant", 0), ("limit", "no-reference", 0))}
        lin = {"restated": [dict(restated(["copy"]), what="format")],
               "unsettled": [{"area": "area", "entries": ["good"], "on": "directed", "why": "w", "settled_by": "s"}]}
        reasons = {"copy": {"kind": "restated"}, "run": {"kind": "seeded"}, "limit": {"kind": "bound"}}
        links = {(e, m): m for m, es in (("A", ["good", "copy"]), ("B", ["copy", "run"]), ("C", ["flat"]),
                                                  ("D", ["object"]), ("E", ["limit"]), ("F", ["part"])) for e in es}
        got = {x["measure"]: x for x in co.measure_states(ent, reasons, lin, links, {"flat": "c", "object": "b"})}
        self.assertEqual({m: x["state"] for m, x in got.items()},
                         {"A": "established", "B": "one_source", "C": "nothing_checked", "D": "established",
                          "E": "no_reference", "F": "established"})
        self.assertEqual([o["entries"] for o in got["A"]["open"]], [["copy"]])
        self.assertIn("NetworkX's own format", got["A"]["open"][0]["why"])
        self.assertIn(co.PLAIN["seeded"], [o["why"] for o in got["B"]["open"]])
        self.assertFalse(any(x["waits"] for x in got.values()))
        late = dict(ent, lone={"status": "uncorroborated", "rows": 1, "corroborated_rows": 0, "waits": True})
        got["G"] = next(x for x in co.measure_states(late, reasons, lin, {("lone", "G"): "G", ("run", "H"): "H"}, {}) if x["waits"])
        self.assertEqual((got["G"]["measure"], got["G"]["state"], got["G"]["open"][0]["why"]), ("G", "one_source", co.WAITS))
        del got["G"]
        self.assertEqual(got["F"]["partial"], [{"entry": "part", "one_source": 2, "of": 3}])
        self.assertEqual([bool(x["unsettled"]) for x in got.values()], [True] + [False] * 5)

    def test_the_open_entries(self):
        ent = {e: {"status": s} for e, s in (("good", "corroborated"), ("run", "uncorroborated"), ("flat", "constant"),
                                             ("fixed", "constant"), ("object", "constant"))}
        constants = {"flat": ("c", "why it is flat"), "fixed": ("input_independent", ""), "object": ("b", "")}
        got = co.open_entries(ent, {"run": {"kind": "seeded", "reason": "r"}}, {"restated": []}, {("run", "t"): "M"}, constants)
        self.assertEqual([(o["entry"], o["state"], o["measures"], o["detail"]) for o in got],
                         [("flat", "nothing_checked", [], "why it is flat"), ("run", "one_source", ["M"], "r")])

    def test_an_entry_that_no_value_answers_says_what_is_checked_instead(self):
        ent = {"limit": {"status": "no-reference"}, "draw": {"status": "no-reference"}, "level": {"status": "no-reference"},
               "flat": {"status": "constant"}, "bare": {"status": "constant"}, "exact": {"status": "partial", "rows": 9, "corroborated_rows": 2}}
        reasons = {"limit": {"kind": "covered", "reason": "r.", "values_in": "exact"}, "draw": {"kind": "seeded", "reason": "r.", "checked_in": ["exact"]},
                   "level": {"kind": "chosen_level", "reason": "r.", "checked_in": ["exact"]},
                   "flat": {"kind": "no_one_value", "reason": "r.", "checked_in": ["exact"]}}
        got = {o["entry"]: (o["state"], o["detail"]) for o in co.open_entries(ent, reasons, {"restated": []}, {}, {"flat": ("c", "x"), "bare": ("c", "x")})}
        instead = ("no_one_value", "r. Checked instead by: exact.")
        self.assertEqual(got, {"limit": ("covered_elsewhere", "r. Established by: exact (two sources agree on 2 of its 9 networks)."),
                               "draw": instead, "level": instead, "flat": instead, "bare": ("nothing_checked", "x")})
        # and the entries named are looked up
        for r, say in (({"kind": "covered", "values_in": "bare", "reason": "r"}, "values_in bare is constant"),
                       ({"kind": "no_one_value", "checked_in": ["gone"], "reason": "r"}, "checked_in gone")):
            with self.subTest(r):
                manifest = {"flat": {"compare": "le", "oracles": {"definition": {}}}}
                full = {e: dict(d, rows=d.get("rows", 0)) for e, d in ent.items()}
                self.assertTrue(any(say in p for p in co.reason_problems(full, manifest, {"flat": r})))

    def test_every_kind_has_its_words(self):
        self.assertEqual(set(co.REASON_KINDS) - {"restated", "contract", "proprietary"}, set(co.PLAIN))

    def test_an_answer_from_the_same_reading_is_no_source(self):
        """The hand-solved case of an unsettled entry repeats the definition's reading: on a directed network
        it is no second source; without the table, or on an undirected one, it is."""
        table = {"area": "area", "entries": ["m_lone"], "on": "directed", "why": WHY, "settled_by": BY}
        real = co.load_lineage
        for directed, tables, want in ((True, [], "corroborated"), (True, [table], "single"), (False, [table], "corroborated")):
            h = Harness()
            try:
                (h.harness / "fixtures" / "g" / "meta.json").write_text(json.dumps({"n": 3, "directed": directed}))
                h.family(family())
                lin = dict(real(), unsettled=tables)
                with unittest.mock.patch.object(co, "load_lineage", lambda *a, **k: lin):
                    self.assertEqual(status(h.build(), "m_lone"), want, (directed, tables))
            finally:
                h.close()

    def test_review_of_the_unsettled_tables(self):
        good = {"area": "area", "entries": ["m"], "on": "directed", "why": WHY, "settled_by": BY}
        f = lambda r: co.unsettled_review({"unsettled": [r]}, {"m": {}}, {"m": "area"})
        self.assertEqual(f(good), [])
        self.assertTrue(f(dict(good, on="all")) and f(dict(good, entries=["gone"])) and f(dict(good, why="no")))


WHY = "the definition is the tool's procedure written out again step by step, in its own order of output"
BY = "the same result compared as a set, which a second tool can give, or an exact known answer on a forced case"


def restated(entries=("m_two",), lineage="networkx", area="area", **extra):
    return dict({"area": area, "lineage": lineage, "what": "order", "entries": list(entries), "why": WHY, "corroborated_by": BY}, **extra)


class Restated(unittest.TestCase):
    """agreement/lineage.toml [[restated]]: a definition that restates a tool's procedure is that
    tool's lineage, so the pair is one source; the tables are reviewed, and the entry names what
    would corroborate it."""

    def setUp(self):
        self.h = Harness()
        self.real = co.load_lineage

    def tearDown(self):
        co.load_lineage = self.real
        self.h.close()

    def plant(self, *tables):
        lin = dict(self.real(), restated=list(tables))
        co.load_lineage = lambda *a, **k: lin
        return lin

    @staticmethod
    def problems(res):
        """Without the restated pair this small harness has no two sides left to plant a disagreement
        between, which the build reports; the repository has them, and that check is tested elsewhere."""
        return [p for p in res["problems"] if not p.startswith("no pair plant ran")]

    def test_lineage_rule(self):
        lin = self.plant(restated())
        self.assertEqual(co.lineage_of(lin, "definition", "m_two", "area"), "networkx")
        self.assertEqual(co.lineage_of(lin, "definition", "m_split", "area"), "definition")
        self.assertEqual(co.lineage_of(lin, "definition", "m_two", "elsewhere"), "definition")

    def test_agreeing_pair_becomes_one_source(self):
        before = self.h.build()
        self.assertEqual(status(before, "m_two"), "corroborated")
        self.plant(restated())
        res = self.h.build()
        self.assertEqual(self.problems(res), [])
        self.assertEqual(status(res, "m_two"), "single")
        self.assertEqual(res["entries"]["m_two"]["status"], "uncorroborated")
        pin, reasons = self.h.dir / "pin.toml", self.h.dir / "reasons.toml"
        reasons.write_text(reasons_text("m_lone", "m_split", "m_one_lineage", "m_none"))
        pin.write_text("uncorroborated_entries = 4\nno_reference_entries = 1\nuncorroborated_rows = 4\n"
                       "constant_entries = 0\nunexplained_entries = 0\n")
        _t, _e, summary, problems = co.outputs(dict(res, problems=self.problems(res)), pin, reasons)[:4]
        self.assertEqual(problems, [])
        self.assertEqual(summary["restated"], {"entries": 1, "by_status": {"uncorroborated": 1}, "rows_one_source": 1})
        named = summary["no_second_source"]["named"]["m_two"]
        self.assertEqual(named["kind"], "restated")
        self.assertIn("What would corroborate it: " + BY, named["reason"])
        self.assertEqual(summary["no_second_source"]["unexplained"], [])
        # the pin that held before the table was written is exceeded: the rise is not silent
        pin.write_text("uncorroborated_entries = 3\nno_reference_entries = 1\nuncorroborated_rows = 3\n"
                       "constant_entries = 0\nunexplained_entries = 0\n")
        problems = co.outputs(res, pin, reasons)[3]
        self.assertTrue(any(p.startswith("uncorroborated_entries rose to 4") for p in problems), problems)

    def test_a_reason_elsewhere_for_a_restated_entry_fails(self):
        self.plant(restated())
        res = self.h.build()
        pin, reasons = self.h.dir / "pin.toml", self.h.dir / "reasons.toml"
        reasons.write_text(reasons_text("m_two", "m_lone", "m_split", "m_one_lineage", "m_none"))
        pin.write_text("uncorroborated_entries = 4\nno_reference_entries = 1\nuncorroborated_rows = 4\n"
                       "constant_entries = 0\nunexplained_entries = 0\n")
        problems = co.outputs(res, pin, reasons)[3]
        self.assertTrue(any("m_two is [[restated]]" in p for p in problems), problems)
        reasons.write_text(reasons_text("m_lone", kind="restated"))
        self.assertTrue(any("a restated entry is named in agreement/lineage.toml" in p
                            for p in co.load_reasons(reasons)[1]))

    def review(self, *tables):
        self.plant(*tables)
        return self.problems(self.h.build())

    def test_review_of_the_tables(self):
        self.assertEqual(self.review(restated()), [])
        self.assertTrue(any("takes exactly" in p for p in self.review(restated(note="x"))))
        self.assertTrue(any("what is 'habit'" in p for p in self.review(dict(restated(), what="habit"))))
        self.assertTrue(any("why must say it" in p for p in self.review(dict(restated(), why="it copies"))))
        self.assertTrue(any("corroborated_by must say it" in p
                            for p in self.review(dict(restated(), corroborated_by="a second tool"))))
        self.assertTrue(any("m_lone has no oracle of lineage networkx" in p for p in self.review(restated(["m_lone"]))))
        self.assertTrue(any("m_one_lineage has no definition oracle" in p
                            for p in self.review(restated(["m_one_lineage"], lineage="igraph"))))
        self.assertTrue(any("m_missing is not a manifest entry of area area" in p
                            for p in self.review(restated(["m_missing"]))))
        self.assertTrue(any("m_two is also listed" in p for p in self.review(restated(), restated())))
        self.assertTrue(any("entries must be a list" in p for p in self.review(dict(restated(), entries="*"))))

    def test_a_marked_table_is_counted_apart(self):
        """`reading = true` beside the tool itself: no source, no lane, and no side of another lineage."""
        self.plant(restated(reading=True))
        res = self.h.build()
        self.assertEqual(self.problems(res), [])
        self.assertEqual((status(res, "m_two"), res["entries"]["m_two"]["status"]), ("reading", "reading"))
        self.assertNotIn("m_two", {r["entry"] for r in res["lanes"]})
        self.assertTrue(any("m_two is a reading of igraph and has a side of another lineage (networkx)" in p
                            for p in self.review(restated(lineage="igraph", reading=True))))
        self.assertTrue(any("takes exactly" in p for p in self.review(restated(reading="yes"))))

    def test_a_reading_in_no_table_fails(self):
        (self.h.harness / "manifest" / "readings.yaml").write_text(
            "m_read:\n  params: {fn: reading, of: m_split, tool: networkx, graph: [one_edge]}\n"
            "  applies_to: any\n  tolerance: {rel: 0, abs: 0}\n  oracles:\n    definition: {call: d}\n")
        self.assertTrue(any("m_read computes a tool's reading and is in no [[restated]] table" in p
                            for p in self.review()))

    def test_a_rule_fitted_to_an_output_in_no_table_fails(self):
        """The plant: an entry that says its rule was fitted to a tool's output, beside that tool and in no table."""
        path = self.h.harness / "manifest" / "readings.yaml"
        for words, bad in (("the rule, fitted to its output", True), ("Found from its output: 1 at lag 0", True),
                           ("a line fitted to the degrees", False)):
            path.write_text("m_fit:\n  params: {fn: m}\n  applies_to: any\n  tolerance: {rel: 0, abs: 0}\n  oracles:\n"
                            f"    definition: {{call: '{words}'}}\n    networkx: {{call: n}}\n")
            self.assertEqual(any("the rule of m_fit is fitted to a tool's output" in p for p in self.review()), bad, words)

    def test_equality_with_a_fitted_rule_is_neither_agreement_nor_source(self):
        """Every entry of the repository whose rule was fitted to a tool's output stands in a table of readings, and that
        tool's equality with it comes out as one source. Planted: without the table, it would be an agreement."""
        import agreement as ag
        import common
        import entries
        by = common.load_manifest_by_area()
        area = {e: a for a, es in by.items() for e in es}
        manifest = {e: s for es in by.values() for e, s in es.items()}
        raw = co.load_lineage()
        lin = co.readings_tables(raw, manifest, area)
        reads = {e: r["lineage"] for r in lin["restated"] if r.get("reading") for e in r["entries"]}
        fitted = [e for e, s in manifest.items() if entries.fitted(s)]
        self.assertGreater(len(fitted), 40)
        beside = 0
        for e in fitted:
            self.assertIn(e, reads)
            self.assertEqual(co.lineage_of(lin, "definition", e, area[e], "karate", manifest[e]["oracles"]["definition"]), reads[e])
            for tool in set(manifest[e]["oracles"]) - {"definition"}:
                beside += 1
                pairs = [{"outcome": "agree", "fixture": "karate", "entry": e, "a": tool, "b": "definition"}]
                for tables, want in ((raw, "one_source"), ({**raw, "restated": []}, "agree")):
                    unit = {"fixture": "karate", "entry": e, "oracle": tool, "tool": tool, "outcome": "agree"}
                    ag.one_source([unit], pairs, manifest, area, tables)
                    self.assertEqual(unit["outcome"], want, (e, tool))
        self.assertGreaterEqual(beside, 1)          # network_autocorrelation_correlation_sna

    def test_the_repository_tables_hold(self):
        lin = self.real()
        self.assertGreater(len(lin["restated"]), 0)
        for r in lin["restated"]:
            self.assertEqual(set(r) - {"reading"}, {"area", "lineage", "what", "entries", "why", "corroborated_by"})
            self.assertGreaterEqual(len(r["corroborated_by"].split()), co.MIN_RESTATED_WORDS)


class ClosedForm(unittest.TestCase):
    def test_values(self):
        self.assertEqual(co.closed_form("2/3 + log2(3)"), 2 / 3 + 1.584962500721156)
        self.assertEqual(co.closed_form("(1/3)**2"), 1 / 9)
        self.assertEqual(co.closed_form("3/2*sin(73/100*2)"), 1.5 * math.sin(0.73 * 2))
        self.assertEqual(co._num("7/21"), 1 / 3)

    def test_refuses_anything_else(self):
        for bad in ("__import__('os')", "open('x')", "a + 1", "log2"):
            with self.assertRaises(ValueError):
                co.closed_form(bad)


if __name__ == "__main__":
    unittest.main()


class Raise(unittest.TestCase):
    def test_the_list_of_lost_rows_is_the_counts(self):
        table = [{"entry": "e", "fixture": "g", "status": "single"}, {"entry": "e", "fixture": "h", "status": "split"},
                 {"entry": "e", "fixture": "k", "status": "corroborated"}]
        good = "# lost: 1\n# never: 1\n# ours: 0\nlost\te\tg\twrites 0\nnever\te\th\ta new entry\n"
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "corroboration_lost.tsv"

            def of(text):
                p.write_text(text)
                return co.lost_problems(p, table)
            self.assertEqual(co.lost_problems(p, table), [])
            self.assertEqual(of(good), [])
            for wrong, says in ((good.replace("\tg\t", "\tk\t"), "has a second source"), (good.replace("writes 0", ""), "the cause"),
                                (good.replace("never\te", "gone\te"), "a line is one of"), (good.replace("lost: 1", "lost: 2"), "the head says"),
                                (good.replace("\th\t", "\tg\t"), "listed 2 times")):
                self.assertTrue(any(says in x for x in of(wrong)), says)

    def test_raise_list_holds_exactly_its_scope(self):
        table = [{"fixture": "new_a", "entry": "e1", "status": "single"},
                 {"fixture": "new_a", "entry": "e2", "status": "corroborated"},
                 {"fixture": "old", "entry": "e1", "status": "single"},
                 {"fixture": "old", "entry": "compact", "status": "single"}]
        ent = {"compact": {"status": "uncorroborated"}, "e1": {"status": "partial"}}
        base = {"fixture": {"new_"}, "scope_entry": {"compact"}}
        ok = dict(base, rows={("new_a", "e1"), ("old", "compact")}, entries={"compact"})
        self.assertEqual(co.raise_problems(ok, table, ent, "r"), [])
        fell = dict(ok, rows=ok["rows"] | {("new_a", "e2")})
        self.assertTrue(any("new_a/e2 is no longer uncorroborated" in p for p in co.raise_problems(fell, table, ent, "r")))
        unlisted = dict(ok, rows={("old", "compact")})
        self.assertTrue(any("new_a/e1 is in the raise's scope but not listed" in p
                            for p in co.raise_problems(unlisted, table, ent, "r")))
        outside = dict(ok, rows=ok["rows"] | {("old", "e1")})
        self.assertTrue(any("old/e1 is outside" in p for p in co.raise_problems(outside, table, ent, "r")))
        no_entry = dict(ok, entries=set())
        self.assertTrue(any("entry compact is in the raise's scope" in p
                            for p in co.raise_problems(no_entry, table, ent, "r")))
