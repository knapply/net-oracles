"""A side that declares its difference in words is held to them where runner/in_words.py has a rule: what the triage makes of
its verdict, the causes that name igraph's wrong answers, and which other pair of a tool lends its key."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "fuzz"), str(ROOT)]
import causes  # noqa: E402
import triage  # noqa: E402

GAVE = json.loads((ROOT / "runner/tests/data/in_words.json").read_text())
SPEC = {"tolerance": {"rel": 0.0, "abs": 0.0}}
WORDS = {"differs_when": ["loops"]}


def gave(entry, verdict):
    return next(c for c in GAVE if (c["entry"], c["side"]) == (entry, "igraph") and verdict in c["verdict"] and bool(verdict) == bool(c["verdict"]))


def case(c, other, edges=None):
    return causes.Case(c["n"], [(*e, 1.0)[:3] for e in edges or c["edges"]], c["directed"], c["values"], other, 1e-9, 1e-10)


def leading(c, weighted):
    import numpy as np
    a = np.zeros((c["n"], c["n"]))
    for s, t, *w in c["edges"]:
        a[t, s] += w[0] if weighted else 1.0
    z, x = np.linalg.eig(a)
    x = x[:, max(range(len(z)), key=lambda i: z[i].real)].real
    return list(x / x[max(range(len(x)), key=lambda i: abs(x[i]))])


class Declared(unittest.TestCase):
    def asked(self, says, *blocks):
        """as_declared of two sides, the rule of a side giving `says[side]`."""
        def prove(_name):
            raise AssertionError
        prove.own = says.get
        sides = [(n, b, [float(i)]) for i, (n, b) in enumerate(zip(("definition", "x"), blocks))]
        return triage.as_declared(SPEC, *sides, "g", {"loops"}, 0.0, 0.0, prove=prove)

    def test_a_right_answer_is_documented_and_no_longer_in_words(self):
        self.assertEqual(self.asked({"x": ""}, {}, WORDS), (True, ""))

    def test_plants_a_wrong_answer_is_a_difference_that_names_the_tool(self):
        self.assertEqual(self.asked({"x": "no vector"}, {}, WORDS), (False, "x gives no vector"))
        self.assertFalse(self.asked({"x": "no vector", "definition": ""}, WORDS, WORDS)[0])

    def test_an_undecided_one_stays_in_words(self):
        for says in ({}, {"x": None}, {"x": "", "definition": None}):
            self.assertEqual(self.asked(says, WORDS, WORDS), (True, triage.WORDS), says)

    def test_plants_a_wrong_answer_is_not_excused_by_a_reference_that_waits_for_its_values(self):
        """The rule reads the answer that the block's words describe: a graph whose values are to come is not asked."""
        self.assertEqual(self.asked({"x": "no vector"}, {}, {**WORDS, "pending_on": ["g"]}), (True, triage.WORDS))


class RuleThatBreaks(unittest.TestCase):
    """Seed 20261226000: the rule of hierarchy_weighted divided by 0 at a node whose ties all weigh 0, and no graph of the
    night was judged."""
    def test_plants_a_broken_rule_is_reported_and_stops_nothing(self):
        from unittest import mock
        def broken(*_a):
            raise ZeroDivisionError("Fraction(1, 0)")
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "edges.csv").write_text("source,target\n0,1\n")
            meta = {"n": 2, "directed": False, "weighted": False}
            with mock.patch.dict(triage.in_words.OWN, {("e", "x"): broken}), mock.patch.dict(triage.againmod.AGAIN, {"e": broken}):
                prove = triage.prover(Path(d), meta, {}, {}, {"x": [1.0]}, "values", "e")
                for said in (prove.own("x"), prove.again("e", [1.0])):
                    self.assertIn(f"{triage.BROKE}ZeroDivisionError", said)
                sides = [("definition", {}, [0.0]), ("x", WORDS, [1.0])]
                self.assertFalse(triage.as_declared(SPEC, *sides, "g", {"loops"}, 0.0, 0.0, prove=prove)[0])

    def test_plants_a_broken_rule_fails_the_night_whatever_is_asked(self):
        """The pair has a known key, and --fail-on asks for nothing."""
        from unittest import mock
        def broken(*_a):
            raise ZeroDivisionError("Fraction(1, 0)")
        spec = {"applies_to": "any", "tolerance": {"rel": 0.0, "abs": 0.0}, "oracles": {"definition": {}, "x": WORDS}}
        key = {"entry": "e", "tool": "x", "group": "C1", "class": "convention", "within": {"abs": 10.0}}
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "graphs/g").mkdir(parents=True)
            (d / "graphs/g/edges.csv").write_text("source,target\n0,0\n0,1\n")
            (d / "graphs/g/meta.json").write_text(json.dumps({"n": 2, "directed": False, "weighted": False, "tags": ["loops"]}))
            for side, v in (("definition", 0.0), ("x", 1.0)):
                (d / "values" / side / "g").mkdir(parents=True)
                (d / "values" / side / "g/e.csv").write_text(f"value\n{v}\n")
            for rule, left in ((broken, 1), (lambda *_a: "", 0)):
                with mock.patch.dict(triage.in_words.OWN, {("e", "x"): rule}):
                    res = triage.triage(d, {"e": spec}, {("e", "x"): [key]})
                self.assertEqual(len(res["broken"]), left, res["broken"])
                self.assertEqual(triage.failing(res, set()), bool(left))
                self.assertEqual("BROKEN e | x on g: ZeroDivisionError" in triage.summary(res), bool(left))
                self.assertFalse([k for k in res["keys"] if k["key_status"] == "unknown"])


class FaultOfOneSide(unittest.TestCase):
    """Two circles of three arcs: the leading eigenvalue is there twice."""
    ARCS = "from,to\n0,1\n1,2\n2,0\n3,4\n4,5\n5,3\n"

    def outcome(self, one, two):
        """`one` documents a difference on every disconnected network, in words that a rule reads (eigenvector of igraph)."""
        spec = {"params": {"fn": "eigenvector", "mode": "in", "scale": "max", "loops": "twice"}, "uniqueness": "eigenvector",
                "applies_to": "any", "tolerance": {"rel": 1e-9, "abs": 1e-10},
                "oracles": {"igraph": {"differs_when": ["disconnected"]}, "two": {}}}
        with tempfile.TemporaryDirectory() as d:
            g = Path(d, "graphs", "g")
            g.mkdir(parents=True)
            (g / "meta.json").write_text(json.dumps({"n": 6, "directed": True, "weighted": False, "tags": ["disconnected", "directed"]}))
            (g / "edges.csv").write_text(self.ARCS)
            for tool, v in (("igraph", one), ("two", two)):
                (Path(d) / "values" / tool / "g").mkdir(parents=True)
                (Path(d) / "values" / tool / "g" / "eigenvector.csv").write_text("value\n" + "".join(f"{x}\n" for x in v))
            res = triage.triage(Path(d), {"eigenvector": spec}, {})
        return res["pairs"], [r["detail"] for r in res["rows"]]

    def test_two_right_answers(self):
        self.assertEqual(self.outcome((1, 1, 1, 0, 0, 0), (0, 0, 0, 1, 1, 1))[0], {"subspace": 1})

    def test_plants_the_words_of_the_side_that_is_right_excuse_nothing(self):
        pairs, detail = self.outcome((1, 1, 1, 0, 0, 0), (1, 1, .5, 0, 0, 0))
        self.assertEqual(pairs, {"differs": 1})
        self.assertTrue(detail[0].startswith(f"two {triage.ALONE}"), detail)

    def test_plants_the_words_of_the_side_at_fault_are_held_to_its_answer(self):
        pairs, detail = self.outcome((1, 1, .5, 0, 0, 0), (1, 1, 1, 0, 0, 0))
        self.assertEqual(pairs, {"differs": 1})
        self.assertTrue(detail[0].startswith(f"igraph {triage.ALONE}"), detail)


class LoopsReadInTheToolsWay(unittest.TestCase):
    """Arcs 0 -> 1, 2 -> 3 and 4 -> 5 with a loop at 0 and at 2. With the loops the two nodes that have one lead alone; for a tool
    that leaves loops out the three arcs are alike, and any mixture of them is an answer."""

    def outcome(self, hubs):
        spec = {"params": {"fn": "hits", "which": "hubs", "scale": "max"}, "uniqueness": "hits", "applies_to": "any",
                "tolerance": {"rel": 1e-9, "abs": 1e-10},
                "oracles": {"igraph": {}, "gephi": {"convention": {"loops": "ignore", "scale": "unit"}, "differs_when": ["directed"],
                                                    "expect": [{"same_as": "definition/hits_hubs_as_gephi"}]}}}
        with tempfile.TemporaryDirectory() as d:
            g = Path(d, "graphs", "g")
            g.mkdir(parents=True)
            (g / "meta.json").write_text(json.dumps({"n": 6, "directed": True, "weighted": False, "tags": ["directed", "loops"]}))
            (g / "edges.csv").write_text("from,to\n0,1\n2,3\n4,5\n0,0\n2,2\n")
            for tool, v in (("gephi", hubs), ("igraph", (1, 0, 1, 0, 0, 0))):
                (Path(d) / "values" / tool / "g").mkdir(parents=True)
                (Path(d) / "values" / tool / "g" / "hits_hubs.csv").write_text("value\n" + "".join(f"{x!r}\n" for x in v))
            return triage.triage(Path(d), {"hits_hubs": spec}, {})["pairs"]

    def test_a_vector_of_the_network_without_loops(self):
        self.assertEqual(self.outcome((3 ** -.5, 0, 3 ** -.5, 0, 3 ** -.5, 0)), {"subspace": 1})

    def test_plants_a_vector_of_neither(self):
        """Its block has a form, which another key of the entry tests; read by its convention, no words excuse it."""
        self.assertEqual(self.outcome((.5, .5, .5, 0, .5, 0)), {"differs": 1})


class OtherPairs(unittest.TestCase):
    def test_the_other_pairs_of_the_side_at_fault_the_definition_first(self):
        oc = {("definition", "x"): ("differs", ""), ("a", "x"): ("differs", ""), ("a", "b"): ("differs", ""), ("x", "y"): ("agree", "")}
        for mark in (triage.SECOND, triage.ALONE, triage.ASTRAY):
            self.assertEqual(triage.beside_others(f"x {mark}why", oc), [("definition", "x"), ("a", "x")])
        self.assertEqual(triage.beside_others("index 0: x 1.0, y 2.0", oc), [])
        self.assertEqual(triage.beside_others(f"definition {triage.SECOND}why", oc), [])


class Causes(unittest.TestCase):
    def test_a_missed_leading_vector(self):
        for entry, name in (("eigenvector", "missed_leading_vector"), ("eigenvector_weighted", "missed_leading_vector_weighted")):
            weighted, rule = "weighted" in entry, causes.CAUSES[name]
            for c in (c for c in GAVE if (c["entry"], c["side"]) == (entry, "igraph") and c["verdict"]):
                right = leading(c, weighted)
                tied = causes.CAUSES[name.replace("missed_leading_vector", "leading_modulus_tied")]
                self.assertTrue(rule(case(c, right)) or tied(case(c, right)), c)        # the key of F104 has the latter
                self.assertFalse(rule(case({**c, "values": right}, right)), c)
                moved = [rule(case({**c, "values": [x + 0.1 * (i == k) for i, x in enumerate(c["values"])]}, right)) for k in range(c["n"])]
                self.assertIn(False, moved, c)
                other = causes.CAUSES[name.replace("missed", "other_is")]
                self.assertTrue(other(case(c, right)), c)
                self.assertFalse(other(case(c, c["values"])), c)

    def test_only_ties_of_weight_zero_close_a_cycle(self):
        rule = causes.CAUSES["only_zero_ties_close_cycles"]
        for edges, want in ([(0, 1, 1), (1, 0, 0)], True), ([(0, 1, 1), (1, 0, 1)], False), ([(0, 1, 1)], False), ([(0, 1, -1), (1, 0, 0)], False):
            self.assertEqual(rule(causes.Case(2, edges, True, [0, 0], [0, 1])), want, edges)
        self.assertFalse(rule(causes.Case(2, [(0, 1, 1), (1, 0, 0)], False, [0, 0], [0, 1])))

    def test_a_pair_at_its_old_place(self):
        from runner import again, objects
        for entry, name in (("walktrap", ""), ("walktrap_steps2", "_two_steps"), ("walktrap_membership", "_groups"), ("walktrap_cut2", "_two_groups")):
            c, rule = gave(entry, "F010"), causes.CAUSES["pair_at_its_old_place" + name]
            g = objects.Graph(c["n"], False, [(*e, 1.0)[:3] for e in c["edges"]])
            right = next(v for v in candidates(entry, g) if again.AGAIN[entry](g, v) == "")
            self.assertTrue(rule(case(c, right)), entry)
            self.assertFalse(rule(case({**c, "values": right}, right)), entry)
            wrong = [c["values"][0] + 0.01] if len(right) == 1 else [0] * 5 + [1]
            self.assertFalse(rule(case({**c, "values": wrong}, right)), entry)
            self.assertFalse(rule(case(c, wrong)), entry)


def candidates(entry, g):
    """The definition's answer on six nodes, looked for among all divisions."""
    import itertools
    for v in itertools.product(range(g.n), repeat=g.n):
        if all(x <= max(v[:i], default=-1) + 1 for i, x in enumerate(v)):
            yield [float(x) for x in v]
            q = causes.Case(g.n, g.edges, False, [], [])
            two = 2 * len(g.edges)
            deg = [0] * g.n
            for a, b, _w in q.edges:
                deg[a] += 1
                deg[b] += 1
            yield [sum((v[a] == v[b]) * 2 for a, b, _w in q.edges) / two
                   - sum(sum(d for d, y in zip(deg, v) if y == x) ** 2 for x in set(v)) / two ** 2]


if __name__ == "__main__":
    unittest.main()
