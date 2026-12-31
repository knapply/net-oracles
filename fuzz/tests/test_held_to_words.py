"""A side that declares its difference in words is held to them where runner/in_words.py has a rule: what the triage makes of
its verdict, the causes that name igraph's wrong answers, and which other pair of a tool lends its key."""
import json
import math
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
        self.assertEqual(self.asked({"x": "no vector"}, {}, WORDS), (False, f"x {triage.ALONE}gives no vector"))
        self.assertFalse(self.asked({"x": "no vector", "definition": ""}, WORDS, WORDS)[0])

    def test_an_undecided_one_stays_in_words(self):
        for says in ({}, {"x": None}, {"x": "", "definition": None}):
            self.assertEqual(self.asked(says, WORDS, WORDS), (True, triage.WORDS), says)

    def test_plants_a_wrong_answer_is_not_excused_by_a_reference_that_waits_for_its_values(self):
        """The rule reads the answer that the block's words describe: a graph whose values are to come is not asked."""
        self.assertEqual(self.asked({"x": "no vector"}, {}, {**WORDS, "pending_on": ["g"]}), (True, triage.WORDS))


class ReadingNotAtHand(unittest.TestCase):
    """eigenvector_weighted of s006_clique, seed 20270203777: the reading of NetworKit's iteration has no value there, since
    rounding says at which of a million steps it stops. The rule of its answers tells a right one from a wrong one."""
    def asked(self, says, named=None):
        block = {"differs_when": ["loops"], "expect": [{"same_as": "definition/other"}]}
        def prove(_name):
            return None
        if says is not False:
            prove.own = lambda _name: says
        return triage.as_declared(SPEC, ("definition", {}, [0.0]), ("x", block, [1.0]), "g", {"loops"}, 0.0, 0.0,
                                  lambda _n: named, prove=prove)

    def test_a_right_answer_is_documented_and_plants_a_wrong_one_is_a_difference(self):
        self.assertEqual(self.asked(""), (True, ""))
        self.assertEqual(self.asked("no step"), (False, "x gives no step"))

    def test_without_a_rule_or_an_answer_of_it_the_pair_stays_untested(self):
        for says in (None, False):
            self.assertIsNone(self.asked(says)[0], says)

    def test_a_reading_at_hand_decides_first(self):
        self.assertTrue(self.asked("no step", [1.0])[0])
        self.assertFalse(self.asked("no step", [2.0])[0])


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
            with mock.patch.dict(triage.in_words.OWN, {("e", "x"): broken}), mock.patch.dict(triage.proven.AGAIN, {"e": broken}):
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


class CauseThatBreaks(unittest.TestCase):
    """Seed 20270131444: a cause of cx_cbc took None for a matrix on one network, and none of the hundred was judged. Two
    networks, on which x differs from the definition for a known cause; the plants break on the one of two nodes."""
    SPEC = {"applies_to": "any", "tolerance": {"rel": 0.0, "abs": 0.0}, "oracles": {"definition": {}, "x": {}}}
    KEY = {"entry": "e", "tool": "x", "group": "C1", "class": "oracle_bug"}

    @staticmethod
    def breaks(n):
        if n == 2:
            return None / 1.0
        return True

    def judged(self, *keys, spec=SPEC, jobs=1):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            for g, n in (("g", 2), ("h", 3)):
                (d / "graphs" / g).mkdir(parents=True)
                (d / "graphs" / g / "edges.csv").write_text("source,target\n0,1\n")
                (d / "graphs" / g / "meta.json").write_text(json.dumps({"n": n, "directed": False, "weighted": False, "tags": []}))
                for side, v in (("definition", 0.0), ("x", 1.0)):
                    (d / "values" / side / g).mkdir(parents=True)
                    (d / "values" / side / g / "e.csv").write_text(f"value\n{v}\n")
            res = triage.triage(d, {"e": spec}, {("e", "x"): [dict(self.KEY, **k) for k in keys]}, jobs=jobs)
        return res, {r["graph"]: r["status"] for r in res["rows"]}

    def held(self, res, status, rule, side="definition / x"):
        self.assertEqual(status, {"g": "unknown", "h": "known"})
        b, = res["broken"]
        self.assertEqual((b["graph"], b["entry"], b["side"], b["cause"]), ("g", "e", side, rule))
        self.assertIn("TypeError: unsupported operand", b["error"])
        self.assertIn("(test_held_to_words.py:", b["error"])
        self.assertTrue(triage.failing(res, set()))
        self.assertIn(f"BROKEN e | {side} on g: TypeError", triage.summary(res))
        self.assertIn(f"[{rule}]", triage.summary(res))
        detail, = (r["detail"] for r in res["rows"] if r["graph"] == "g")
        self.assertIn(f"{triage.TORN}{rule}", detail)

    def test_plants_a_cause(self):
        """Another key, that holds, does not excuse the pair either; one process or two."""
        from unittest import mock
        key = {"within": {"abs": 10.0}, "cause": "planted"}
        with mock.patch.dict(triage.cmod.CAUSES, {"planted": lambda c: self.breaks(c.n)}):
            for keys in ([key], [key, {"within": {"abs": 10.0}}], [{"within": {"abs": 10.0}}, key]):
                for jobs in (1, 2):
                    self.held(*self.judged(*keys, jobs=jobs), "cause planted")
        with mock.patch.dict(triage.cmod.CAUSES, {"planted": lambda c: True}):
            res, status = self.judged(key)
            self.assertEqual((status, res["broken"], triage.failing(res, set())), ({"g": "known", "h": "known"}, [], False))

    def test_plants_a_bound_and_the_rule_of_no_judgement(self):
        from unittest import mock
        with mock.patch.dict(triage.cmod.DERIVED, {"planted": lambda n, directed, edges: 10.0 * self.breaks(n)}):
            self.held(*self.judged({"within": {"derived": "planted"}}), "bound planted")
        with mock.patch.dict(triage.cmod.CAUSES, {"planted": lambda c: self.breaks(c.n) and False}):
            self.held(*self.judged({"within": {"abs": 10.0}, "unjudged": "planted"}), "cause planted")

    def test_plants_a_reading(self):
        from unittest import mock
        n = iter((2, 3))
        with mock.patch.object(triage, "equals_fn", lambda *_a: lambda r, v: self.breaks(next(n))):
            self.held(*self.judged({"within": {"abs": 10.0}, "same_as": "x/other"}), "reading x/other")

    def test_plants_the_comparison(self):
        """What breaks for the whole entry, for a pair and for the cell: nothing passes as agreed or declared."""
        from unittest import mock
        key = {"within": {"abs": 10.0}}

        def on_g(real, at):
            def f(*a, **named):
                self.breaks(2 if a[at] == "g" else 3)
                return real(*a, **named)
            return f
        with mock.patch.object(triage, "pair_outcome", on_g(triage.pair_outcome, 5)):
            self.held(*self.judged(key), "the judging of the pair")
        with mock.patch.object(triage, "judge_cell", on_g(triage.judge_cell, 3)):
            self.held(*self.judged(key), "the judging of the pair", "every pair")
        with mock.patch.object(triage, "free_of", on_g(lambda *_a: None, 5)):
            self.held(*self.judged(key, spec=dict(self.SPEC, uniqueness="planted")), "the judging of the pair", "every pair")

    def test_plants_the_steps_around_the_pairs(self):
        """Whether the entry applies, its answers, the readings and bounds made ready, and what a pair leaves open: each of the five
        ended the whole night."""
        from unittest import mock
        key = {"within": {"abs": 10.0}}

        def where(real, n_of):
            def f(*a, **named):
                self.breaks(n_of(*a))
                return real(*a, **named)
            return f
        on_g = lambda at: lambda *a: 2 if a[at] == "g" else 3  # noqa: E731
        for jobs in (1, 2):
            for name, n_of in (("named_fn", on_g(1)), ("cond_of", lambda gpath, *_a: 2 if gpath.name == "g" else 3)):
                with self.subTest(name), mock.patch.object(triage, name, where(getattr(triage, name), n_of)):
                    self.held(*self.judged(key, jobs=jobs), "the judging of the pair", "every pair")
            words = {"differs_when": ["one_component", "undirected"], "reason": "planted words"}
            spec = dict(self.SPEC, oracles={"definition": {}, "x": words})
            with self.subTest("open_of"), mock.patch.object(triage, "open_of", where(triage.open_of, on_g(2))):
                res, status = self.judged(key, spec=spec, jobs=jobs)
                self.assertEqual(status["g"], "unknown")
                self.assertEqual([(b["graph"], b["side"]) for b in res["broken"]], [("g", "definition / x")])
                self.assertEqual((res["pairs"]["differs"], sum(res["pairs"].values())), (1, 2), res["pairs"])
                self.assertTrue(triage.failing(res, set()))
            # before an answer is known no pair can be named: the entry is, and the other network is judged
            for name, n_of in (("applies", lambda spec, meta: meta["n"]), ("side_states", on_g(1))):
                with self.subTest(name), mock.patch.object(triage, name, where(getattr(triage, name), n_of)):
                    res, status = self.judged(key, jobs=jobs)
                    self.assertEqual(status, {"h": "known"})
                    self.assertEqual([(b["graph"], b["entry"], b["side"]) for b in res["broken"]], [("g", "e", "every pair")])
                    self.assertTrue(triage.failing(res, set()))
                    self.assertIn("BROKEN e | every pair on g: TypeError", triage.summary(res))

    def test_a_side_whose_comparison_broke_is_no_witness(self):
        torn = ("differs", f"{triage.TORN}cause c: TypeError")
        out = {("a", "b"): ("differs", ""), ("a", "definition"): torn, ("b", "definition"): ("agree", "")}
        key = {"tool": "a", "within": {}}
        self.assertEqual(triage.blame(key, "b", out, ["a", "b", "definition"]), "open")
        self.assertEqual(triage.blame(key, "b", {**out, ("a", "definition"): ("differs", "")}, ["a", "b", "definition"]), "borne out")

    def test_the_hosted_run_tells_it(self):
        """The workflow shows each BROKEN line as an error; the triage that wrote it ends with 1 (failing)."""
        flow = (Path(triage.__file__).resolve().parent.parent / ".github/workflows/fuzz.yml").read_text()
        self.assertIn("/^BROKEN / {sub(/^BROKEN /, \"\"); print \"::error title=a rule of the triage broke::\" $0}", flow)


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


class LoopsAloneInTheToolsWay(unittest.TestCase):
    """Three nodes with a loop at 1 and at 2 (seed 20261230400, s015_messy): two answers lead with the loops, and a tool that leaves loops out
    reads a network without a tie, where its reading gives 0 at every node. It is held to that reading, and the other side to the space."""

    def outcome(self, gephi, igraph=(0, 1, 0), reading=(0, 0, 0)):
        spec = {"params": {"fn": "hits", "which": "hubs", "loops": "twice", "scale": "max"}, "uniqueness": "hits", "applies_to": "any",
                "tolerance": {"rel": 5e-11, "abs": 2e-12},
                "oracles": {"igraph": {}, "gephi": {"convention": {"loops": "ignore", "scale": "unit"}, "differs_when": ["undirected"],
                                                    "expect": [{"same_as": "definition/hits_hubs_as_gephi"}]}}}
        with tempfile.TemporaryDirectory() as d:
            g = Path(d, "graphs", "g")
            g.mkdir(parents=True)
            (g / "meta.json").write_text(json.dumps({"n": 3, "directed": False, "weighted": False, "tags": ["undirected", "loops"]}))
            (g / "edges.csv").write_text("from,to\n2,2\n1,1\n")
            for tool, name, v in (("gephi", "hits_hubs", gephi), ("igraph", "hits_hubs", igraph), ("definition", "hits_hubs_as_gephi", reading)):
                (Path(d) / "values" / tool / "g").mkdir(parents=True, exist_ok=True)
                if v is not None:
                    (Path(d) / "values" / tool / "g" / f"{name}.csv").write_text("value\n" + "".join(f"{x!r}\n" for x in v))
            return triage.triage(Path(d), {"hits_hubs": spec}, {})["pairs"]

    def test_the_reading_without_a_tie(self):
        self.assertEqual(self.outcome((0.0, 0.0, 0.0)), {"documented": 1})
        self.assertEqual(self.outcome((0.0, 0.0, 0.0), (0, 0.99996434803599255, 1)), {"documented": 1})

    def test_plants_another_answer_than_the_reading(self):
        for bad in ((0.0, 0.0, 1e-3), (0.0, 1.0, 0.0), (0.0, 2 ** -.5, 2 ** -.5), (1.0, 0.0, 0.0), (math.nan,) * 3):
            self.assertEqual(self.outcome(bad), {"differs": 1}, bad)

    def test_plants_no_reading_at_hand_and_a_reading_that_differs(self):
        self.assertEqual(self.outcome((0.0, 0.0, 0.0), reading=None), {"differs": 1})
        self.assertEqual(self.outcome((0.0, 0.0, 0.0), reading=(0, 0, 1)), {"differs": 1})

    def test_plants_the_other_side_off_the_space(self):
        for bad in ((0.5, 0.5, 0.5), (1, 0, 0), (0, 0, 0)):
            self.assertEqual(self.outcome((0.0, 0.0, 0.0), bad), {"differs": 1}, bad)


class OtherPairs(unittest.TestCase):
    def test_the_other_pairs_of_the_side_at_fault_the_definition_first(self):
        oc = {("definition", "x"): ("differs", ""), ("a", "x"): ("differs", ""), ("a", "b"): ("differs", ""), ("x", "y"): ("agree", "")}
        for mark in (triage.SECOND, triage.ALONE, triage.ASTRAY):
            self.assertEqual(triage.beside_others(f"x {mark}why", oc), [("definition", "x"), ("a", "x")])
            self.assertEqual(triage.beside_others(f"index 0: a 1.0, x 2.0; x {mark}why", oc), [("definition", "x"), ("a", "x")])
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
        from runner import objects, proven
        for entry, name in (("walktrap", ""), ("walktrap_steps2", "_two_steps"), ("walktrap_membership", "_groups"), ("walktrap_cut2", "_two_groups")):
            c, rule = gave(entry, "F010"), causes.CAUSES["pair_at_its_old_place" + name]
            g = objects.Graph(c["n"], False, [(*e, 1.0)[:3] for e in c["edges"]])
            right = next(v for v in candidates(entry, g) if proven.AGAIN[entry](g, v) == "")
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
