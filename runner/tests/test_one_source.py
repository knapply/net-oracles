"""One source establishes no answer (verify.not_established, harness/one_source.tsv). The plants: a candidate that differs
from the only source of a cell is not wrong, one that repeats it has not agreed, and beside a second source the same
wrong value still fails. On a large network, where no definition runs, each cell is asked for its own sources (verify.sized_sources;
the whole run on a stub asset: selftest.part_sized, plant SO). The list itself: scripts/tests/test_one_source_list.py."""
import os
import tempfile
import unittest
from unittest import mock

from runner import candidate, config, selftest, sized, verify
from runner.schema import Outcome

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

    def test_the_only_sources_values_in_another_order_are_not_wrong(self):
        """The current flow through pairs of nodes drawn by their numbers (cx_cfb_approx) on a complete network: the same draws with the
        nodes numbered backwards give the same values at other nodes. It was called wrong, where any other value was not judged."""
        from runner import judge
        ours, ref = [0.19, 0.15, 0.22], [0.22, 0.15, 0.19]
        outcome, detail = judge.compare(ours, ref, [], judge.DEFAULT_TOL)
        self.assertEqual(outcome, Outcome.mismatch_permuted)
        for alone, klass in (("networkx", "pass"), (None, "FAIL")):       # beside a second source it is still wrong
            r = judge.Row("g/e/o", "verify", outcome, detail, info={"class": str(outcome)})
            verify.not_established(r, {"one_source": alone, "oracle": "networkx"})
            self.assertEqual(r.klass, klass)

    def test_a_bound_and_an_object_hold_without_a_second_source(self):
        from runner.judge import Row
        for m in ({"special": "ge"}, {"object": {"check": "x"}}, {"decl": "subspace"}):
            r = Row("g/e/o", "verify", Outcome.mismatch_value, "1 against 2", info={"class": "mismatch.value"})
            self.assertFalse(verify.by_one_source({"one_source": "definition", **m}), m)
            verify.not_established(r, dict({"one_source": "definition", "oracle": "definition"}, **m))
            self.assertEqual(r.klass, "FAIL", m)


class Mutants(unittest.TestCase):
    def test_no_fault_is_planted_in_a_row_that_is_not_judged(self):
        """The replay's matrix planted a number for a NaN in such a row and reported the judge for not failing it."""
        from runner import replay
        with tempfile.TemporaryDirectory() as d:
            replay.prepare(verify.DEFAULT_REFS, d, ["single_node"], emit=lambda s: None)
            said = []
            replay.mutants(d, verify.DEFAULT_REFS, os.path.join(d, "m"), groups="^scalar/abs.rel$", emit=said.append,
                           fixtures={"single_node"})
        self.assertFalse([x for x in said if x.startswith("JUDGE FINDING")], said)


class LargeCells(unittest.TestCase):
    """On a large network each cell is worked out from the asset: a value has two sources only where two lineages agree."""
    SPEC = {"applies_to": "any", "tolerance": {"rel": 1e-9, "abs": 0},
            "oracles": {"igraph": {}, "pyigraph": {}, "networkit": {}, "rustworkx": {"differs_when": ["loops"]}, "networkx": {"compare": "ge"}}}
    LIN = {"library": {"igraph": "igraph", "pyigraph": "igraph", "networkit": "networkit", "rustworkx": "rustworkx", "networkx": "networkx"},
           "wrapper": [], "shared": [], "delivers": {}}

    def ask(self, sides, spec=None, tags=("undirected",), lin=None, refuse=()):
        packs = {(o, "g"): {"entries": {"e": v}, "skipped": {}} for o, v in sides.items()}
        for o in self.SPEC["oracles"]:
            packs.setdefault((o, "g"), {"entries": {}, "skipped": {}})
        with mock.patch.dict(verify._TABLES, lineage=lin or self.LIN), \
                mock.patch.object(sized, "admission", lambda limits, o, *a: "too large" if o in refuse else None):
            return verify.sized_sources("", {}, packs, "core", spec or self.SPEC, "e", "g", {"n": 9, "m": 9, "tier": "large", "path": ""}, set(tags))

    def test_two_packages_of_one_library_are_one_source(self):
        full = lambda *v: {"full": list(v)}  # noqa: E731
        self.assertEqual(self.ask({"igraph": full(1.0, 2.0), "pyigraph": full(1.0, 2.0)}), "igraph")
        self.assertIsNone(self.ask({"igraph": full(1.0, 2.0), "networkit": full(1.0, 2.0)}))
        self.assertEqual(self.ask({"igraph": full(1.0, 2.0), "networkit": full(1.0, 2.1)}), "igraph;networkit")
        # a bound beside it, a value of an inadmissible size and a tool that gives steps alone confirm nothing
        self.assertEqual(self.ask({"igraph": full(1.0), "networkx": full(1.0)}), "igraph")
        self.assertEqual(self.ask({"igraph": full(1.0), "networkit": full(1.0)}, refuse=("networkit",)), "igraph")
        steps = dict(self.LIN, delivers={(o, "e"): ("steps", "x") for o in ("igraph", "networkit")})
        self.assertEqual(self.ask({"igraph": full(1.0), "networkit": full(1.0)}, lin=steps), "definition")
        self.assertIsNone(self.ask({"networkx": full(1.0)}))        # only bounds: they hold without a source

    def test_two_that_depart_alike_establish_nothing(self):
        both = {"applies_to": "any", "tolerance": {"rel": 0, "abs": 0}, "oracles": {"networkit": {"differs_when": ["loops"]},
                                                                                "rustworkx": {"differs_when": ["loops"]}}}
        same = {"networkit": {"full": [3.0]}, "rustworkx": {"full": [3.0]}}
        self.assertEqual(self.ask(same, both, ("undirected", "loops")), "networkit;rustworkx")
        self.assertIsNone(self.ask(same, both))

    def test_summaries_are_compared(self):
        import random
        rng = random.Random(1)
        v = [rng.random() for _ in range(3000)]
        w = list(v)
        w[1234] += 1e-3
        far, near, same = ({"summary": sized.summarize(x)} for x in (w, [x * (1 + 1e-10) for x in v], v))
        self.assertEqual(self.ask({"igraph": same, "networkit": far}), "igraph;networkit")
        self.assertIsNone(self.ask({"igraph": same, "networkit": near}))
        self.assertEqual(self.ask({"igraph": same, "networkit": {"full": v[:900]}}), "igraph;networkit")

    def test_an_exact_side_is_held_to_its_precision(self):
        spec = {"applies_to": "any", "tolerance": {"rel": 0, "abs": 0.1}, "oracles": {
            "igraph": {"precision": {"rel": 0, "abs": 1e-9}}, "networkit": {"precision": {"rel": 0, "abs": 1e-9}}}}
        self.assertEqual(self.ask({"igraph": {"full": [1.0]}, "networkit": {"full": [1.05]}}, spec), "igraph;networkit")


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
