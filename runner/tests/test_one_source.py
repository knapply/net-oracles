"""One source establishes no answer (verify.not_established, harness/one_source.tsv). The plants: a candidate that differs
from the only source of a cell is not wrong, one that repeats it has not agreed, and beside a second source the same
wrong value still fails."""
import os
import sys
import tempfile
import unittest
from unittest import mock

from runner import candidate, config, references as refs, selftest, verify
from runner.schema import Outcome

sys.path.insert(0, os.path.join(config.REPO, "scripts"))
import corroboration  # noqa: E402

INFO = '''import csv
import csv
import numpy as np
NAME = "resistance"


def version():
    return "1"


def prepare(graph):
    with open(graph["path"], newline="") as f:
        return graph["n"], [(int(r["from"]), int(r["to"]), float(r.get("weight") or 1)) for r in csv.DictReader(f)]


def describe(g):
    return {"n": g[0], "edges": g[1]}


def measure(entry, settings, g):
    """Stephenson and Zelen by resistance distances: no value on one node or where the network is in pieces."""
    n, edges = g
    a = np.zeros((n, n))
    for u, v, _w in edges:
        if u != v:
            a[u, v] = a[v, u] = 1
    lap = np.diag(a.sum(0)) - a
    if n < 2 or np.linalg.matrix_rank(lap) < n - 1:
        return [float("nan")] * n
    c = np.linalg.inv(lap + 1.0 / n) - 1.0 / n
    r = np.diag(c)[:, None] + np.diag(c)[None, :] - 2 * c
    return list(settings["call"].get("times", 1) * n / r.sum(1))
'''


class List(unittest.TestCase):
    def test_the_list_is_written_from_the_rows(self):
        row = lambda e, g, s, li: {"entry": e, "fixture": g, "status": s, "lineages": li}
        text = corroboration.one_source_text([
            row("a", "g", "single", "definition"), row("a", "h", "single", "definition"), row("a", "i", "corroborated", "definition;sna"),
            row("b", "g", "split", "definition;sna"), row("b", "h", "single", "sna"), row("c", "g", "reading", "sna")])
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "one_source.tsv")
            with open(p, "w") as f:
                f.write(text)
            self.assertEqual(refs.one_source(p), {("a", "g"): "definition", ("a", "h"): "definition", ("b", "*"): "definition;sna",
                                                  ("b", "g"): "definition;sna", ("b", "h"): "sna"})

    def test_a_case_that_repeats_a_convention_of_the_manifest_is_no_source(self):
        """The known-answer case of information_centrality without a tie quotes the manifest's own 0."""
        marked = {(c["entry"], c["graph"]) for f in corroboration.load_families() for c in f["cases"] if c.get("convention")}
        have = refs.one_source()
        for g in ("empty", "single_node"):
            self.assertIn(("information_centrality", g), marked)
            self.assertIn(("information_centrality", g), have)
        self.assertNotIn(("information_centrality", "karate"), have)


class World(unittest.TestCase):
    def run_it(self, scale, alone):
        with tempfile.TemporaryDirectory() as tmp:
            refs_dir, cand = selftest._overlay_world(tmp)
            os.remove(os.path.join(cand, "overlay.yaml"))
            with open(os.path.join(cand, "entries.toml"), "w") as f:
                f.write(f'[verify]\ndegree = {{fn = "degree", scale = {scale}}}\n')
            with mock.patch.dict(verify._TABLES, one_source={("degree", "g6"): "definition"} if alone else {}):
                v, _items, s = verify.run_verify(config.load(), candidate.load(cand), refs_dir, os.path.join(tmp, "out"), gate=True,
                                                 canaries=False, emit=lambda s: None)
        return v.rows[0], s

    def test_beside_a_second_source_the_value_is_judged(self):
        self.assertEqual(self.run_it(2, False)[0].outcome, Outcome.mismatch_value)
        self.assertEqual(self.run_it(1, False)[1]["verdict"]["agreed"], {"match": 1})

    def test_against_one_source_it_is_neither_wrong_nor_agreed(self):
        for scale, cls in ((2, verify.ONE_SOURCE_DIFFERS), (1, verify.ONE_SOURCE)):
            r, s = self.run_it(scale, True)
            self.assertEqual((r.klass, r.info["class"]), ("pass", cls))
            self.assertEqual((s["verdict"]["agreed"], s["verdict"]["not_judged"]), ({}, {cls: 1}))
            self.assertEqual(s["cells"], {"not_judged:" + cls: 1})
            self.assertIn("no row agreed with an established answer", verify.not_a_pass(s["verdict"]))
            self.assertTrue(any(x.startswith("ONE SOURCE: 1 row") for x in s["screen"]), s["screen"])
            self.assertIn(cls, verify.NOT_VALUE_CHECKED)     # so the candidate's budget caps it

    def test_a_bound_and_an_object_hold_without_a_second_source(self):
        from runner.judge import Row
        for m in ({"special": "ge"}, {"object": {"check": "x"}}, {"decl": "subspace"}):
            r = Row("g/e/o", "verify", Outcome.mismatch_value, "1 against 2", info={"class": "mismatch.value"})
            verify.not_established(r, dict({"one_source": "definition", "oracle": "definition"}, **m))
            self.assertEqual(r.klass, "FAIL", m)


class InformationCentrality(unittest.TestCase):
    def judged(self, times=1):
        with tempfile.TemporaryDirectory() as d:
            for name, text in (("adapter.py", INFO), ("entries.toml", f"[verify]\ninformation_centrality = {{times = {times}}}\n"),
                               ("candidate.toml", 'name = "resistance"\nprotocol = 1\ncmd = ["{python}", "-P", "-m", '
                                '"runner.adapters.host", "--tool", "t", "--file", "{dir}/adapter.py", "--offline"]\n')):
                with open(os.path.join(d, name), "w") as f:
                    f.write(text)
            v, _i, _s = verify.run_verify(config.load(), candidate.load(d), verify.DEFAULT_REFS, os.path.join(d, "out"), canaries=False,
                                          fixtures={"empty", "single_node", "two_triangles_isolate", "gnp_und_sparse", "karate"},
                                          emit=lambda s: None)
        return {r.id: (r.klass, r.info["class"]) for r in v.rows}

    def test_a_library_that_follows_every_tool_is_not_wrong_where_the_definition_stands_alone(self):
        got = self.judged()
        self.assertEqual([k for k, x in got.items() if x[0] != "pass"], [])
        for g in ("empty", "single_node", "two_triangles_isolate", "gnp_und_sparse"):
            self.assertEqual(got[f"{g}/information_centrality/definition"][1], verify.ONE_SOURCE_DIFFERS)
        self.assertEqual(got["karate/information_centrality/definition"][1], "match")

    def test_a_wrong_answer_beside_two_sources_still_fails(self):
        self.assertEqual(self.judged(2)["karate/information_centrality/definition"][0], "FAIL")


if __name__ == "__main__":
    unittest.main()
