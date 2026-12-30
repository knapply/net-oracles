"""A kind of input a candidate says it does not take (runner/declined.py): refused as said, the row is
declined, apart from the rows that agreed and those not judged; a value or a crash there fails."""
import contextlib
import io
import json
import os
import tempfile
import unittest

from runner import candidate, config, declined, verify

REFS = os.path.join(config.REPO, "harness")
FIXTURES = "karate,kite,les_miserables,gnp_dir_sparse"       # the last is directed
ADAPTER = """import csv
from runner.adapters.host import Unsupported


def version():
    return "1"


def prepare(graph):
    with open(graph["path"], newline="") as f:
        return graph, [(int(r["from"]), int(r["to"]), float(r.get("weight") or 1)) for r in csv.DictReader(f)]


def describe(g):
    return {"n": g[0]["n"], "edges": g[1]}


def measure(entry, settings, g):
    graph, edges = g
    if graph["directed"]:
        DIRECTED
    return [sum((u == x) + (v == x) for u, v, _w in edges) for x in range(graph["n"])]
"""
REFUSE, ANSWER, CRASH = 'raise Unsupported("undirected graphs only")', "pass", 'raise ValueError("broken")'
DECLARED = '[[declined]]\ninput = "directed"\nreason = "no notion of an arc"\n'


def library(directed=REFUSE, declare=DECLARED):
    d = tempfile.mkdtemp()
    os.makedirs(os.path.join(d, "expect"))
    for name, text in (("adapter.py", ADAPTER.replace("DIRECTED", directed)),
                       ("candidate.toml", 'name = "undirected"\nprotocol = 1\ncmd = ["{python}", "-P", "-m", '
                        '"runner.adapters.host", "--tool", "t", "--file", "{dir}/adapter.py", "--offline"]\n'),
                       ("entries.toml", '[verify]\ndegree_all = {}\n')) + ((("expect/declined.toml", declare),) if declare else ()):
        with open(os.path.join(d, name), "w") as f:
            f.write(text)
    return d


def judged(lib, *args):
    out, text = tempfile.mkdtemp(), io.StringIO()
    with contextlib.redirect_stdout(text), contextlib.redirect_stderr(io.StringIO()):
        rc = verify.main(["--candidate", lib, "--out", out, "--fixtures", FIXTURES, *args])
    with open(os.path.join(out, "rows.jsonl")) as f:
        rows = [json.loads(x) for x in f]
    with open(os.path.join(out, "summary.json")) as f:
        return rc, text.getvalue(), rows, json.load(f)


def on_directed(rows):
    return {r["outcome"] for r in rows if r["fixture"] == "gnp_dir_sparse" and not r["canary"]}


class Run(unittest.TestCase):
    def test_a_refusal_that_was_declared_is_declined_and_counted_apart(self):
        rc, text, rows, summary = judged(library())
        self.assertEqual(rc, 0, text)
        self.assertEqual(on_directed(rows), {"declined"})
        n = sum(r["outcome"] == "declined" for r in rows)
        self.assertEqual(summary["verdict"]["declined"], {"directed": n})
        self.assertEqual(sum(summary["verdict"]["agreed"].values()) + sum(summary["verdict"]["in_part"].values())
                         + sum(summary["verdict"]["not_judged"].values()) + sum(summary["verdict"]["no_source"].values())
                         + sum(summary["verdict"]["manifest"].values()) + n, summary["required"])
        self.assertEqual(summary["cells"]["declined"], 1)
        self.assertRegex(text, rf"{n} declined by the candidate \([\d.]+% of the rows planned: {n} directed\)")
        self.assertIn(f"DECLINED: {n} rows of degree_all, as expect/declined.toml says (directed: no notion of an arc)", text)
        dec = [r for r in rows if r["canary"] and r["id"].startswith("canary-DEC/")]
        self.assertEqual([r["outcome"] for r in dec], ["answered_where_declined"])   # the planted answer is caught
        self.assertEqual(summary["canaries"], summary["canaries_expected"])

    def test_a_value_where_a_refusal_was_declared_fails(self):
        rc, text, rows, _s = judged(library(ANSWER))
        self.assertEqual((rc, on_directed(rows)), (1, {"answered_where_declined"}))      # though the value is right
        self.assertIn("ANSWERED WHERE DECLINED", text)

    def test_a_measure_declined_everywhere_is_not_among_the_judged(self):
        """It was counted with "no wrong row" in the first line, beside measures that agree."""
        lib = library(declare="".join(f'[[declined]]\ninput = "{x}"\nmeasures = ["betweenness", "katz"]\nreason = "not there"\n'
                                      for x in ("directed", "undirected")))
        with open(os.path.join(lib, "entries.toml"), "w") as f:
            f.write('[verify]\ndegree_all = {}\nbetweenness = {none = 1}\nkatz = {none = 1}\n')
        with open(os.path.join(lib, "adapter.py")) as f:
            text = f.read().replace("    graph, edges = g\n", "    graph, edges = g\n    if settings['call']:\n"
                                    "        raise Unsupported('none')\n").replace('raise Unsupported("undirected graphs only")', "pass")
        with open(os.path.join(lib, "adapter.py"), "w") as f:
            f.write(text)
        _rc, text, _rows, summary = judged(lib, "--entries", "degree_all|betweenness|katz")
        first = summary["screen"][0]
        self.assertTrue(first.startswith("1 measure judged, each with at least one row held to a value: 1 with no wrong row, 0 with wrong rows."), first)
        self.assertIn("2 not judged because the library declines every input (betweenness, katz)", first)

    def test_a_crash_where_a_refusal_was_declared_fails(self):
        rc, _t, rows, _s = judged(library(CRASH))
        self.assertEqual((rc, on_directed(rows)), (1, {"blocked:error"}))

    def test_a_refusal_that_was_not_declared_fails(self):
        rc, _t, rows, _s = judged(library(declare=None))
        self.assertEqual((rc, on_directed(rows)), (1, {"blocked:unsupported"}))
        self.assertFalse([r for r in rows if r["id"].startswith("canary-DEC/")])

    def test_a_mutation_run_has_nothing_to_change_in_a_declined_row(self):
        out, text = tempfile.mkdtemp(), io.StringIO()
        with contextlib.redirect_stdout(text), contextlib.redirect_stderr(io.StringIO()):
            rc = verify.main(["--candidate", library(), "--out", out, "--fixtures", FIXTURES, "--mutate"])
        self.assertEqual(rc, 0, text.getvalue())
        self.assertRegex(text.getvalue(), r"[1-9]\d* declined\), 0 still pass")


class File(unittest.TestCase):
    MAPPED = {"degree_all", "distances_weighted"}

    def test_what_is_wrong_with_an_entry_is_said(self):
        good = {"input": "negative_weights", "measures": ["distances_weighted"], "reason": "lengths"}
        self.assertEqual(declined.problems([good], self.MAPPED), [])
        for change in ({"input": "onemode"}, {"input": None}, {"reason": ""}, {"reason": "a\nb"}, {"measures": []},
                       {"measures": ["pagerank"]}, {"measure": "degree_all"}):
            self.assertEqual(len(declined.problems([good | change], self.MAPPED)), 1, change)

    def test_a_kind_is_a_direction_a_weight_or_a_tag_and_holds_for_the_measures_named(self):
        g = {"directed": False, "weighted": True, "tags": ["negative_weights"]}
        e = [{"input": "negative_weights", "measures": ["distances_weighted"], "reason": "lengths"}]
        self.assertEqual(declined.reason_for(e, "distances_weighted", g), "negative_weights: lengths")
        self.assertIsNone(declined.reason_for(e, "degree_all", g))
        self.assertIsNone(declined.reason_for(e, "distances_weighted", g | {"tags": []}))
        self.assertIsNotNone(declined.reason_for([{"input": "undirected", "reason": "r"}], "degree_all", g))
        self.assertIsNotNone(declined.reason_for([{"input": "weighted", "reason": "r"}], "degree_all", g))
        self.assertIsNone(declined.reason_for([{"input": "directed", "reason": "r"}], "degree_all", g))

    def test_every_kind_but_the_directions_is_a_tag_of_the_corpus(self):
        tags = {t for g in verify.corpus(REFS).values() for t in g["tags"]}
        self.assertEqual(set(declined.INPUTS) - {"directed", "undirected"} - tags, set())

    def test_the_budget_caps_declined_rows(self):
        self.assertIn(declined.DECLINED, verify.NOT_VALUE_CHECKED)
        self.assertEqual(candidate.budget_problems({"verify": {"declined": 3}}, "verify", {"declined": 3}), [])
        self.assertTrue(candidate.budget_problems({"verify": {}}, "verify", {"declined": 3}))


if __name__ == "__main__":
    unittest.main()
