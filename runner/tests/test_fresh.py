"""The networks that a run makes itself (runner/fresh.py, runner/verify.py run_fresh): the planted fault is a candidate that
computes nothing and finds each public network again by its structure, renamed or not. Every row and every renamed question agrees
with it, and only a network that stands in no file shows it."""
import json
import os
import random
import tempfile
import unittest
from types import SimpleNamespace
from unittest import mock

from runner import candidate, config, fresh, references as refs, verify

REFS = os.path.join(config.REPO, "harness")
FIXTURES = {"karate", "kite", "gnp_dir_sparse"}
ENTRIES = ["closeness_wf", "constraint", "degree_all", "density"]
ADAPTER = '''
import csv, json, os
import networkx as nx
from runner import references
from runner.adapters.host import Unsupported
REFS, NAMES = {refs!r}, {names!r}
NAME = "finder"
def hello():
    return {{"tool": NAME, "version": "0", "build": "t"}}
def read(path, n, directed):
    g = nx.DiGraph() if directed else nx.Graph()
    g.add_nodes_from(range(n))
    with open(path, newline="") as f:
        g.add_edges_from((int(r["from"]), int(r["to"])) for r in csv.DictReader(f))
    return g
def prepare(graph):
    mine = read(graph["path"], graph["n"], graph["directed"])
    for name in NAMES:
        meta = json.load(open(os.path.join(REFS, "fixtures", name, "meta.json")))
        if (meta["n"], meta["directed"]) == (graph["n"], graph["directed"]):
            old = read(os.path.join(REFS, "fixtures", name, "edges.csv"), graph["n"], graph["directed"])
            m = (nx.isomorphism.DiGraphMatcher if graph["directed"] else nx.isomorphism.GraphMatcher)(mine, old)
            if m.is_isomorphic():
                return mine, (name, m.mapping)
    return mine, None
def describe(graph):
    return {{"n": len(graph[0]), "edges": [(a, b, 1.0) for a, b in graph[0].edges]}}
def measure(entry, settings, graph):
    call = settings["call"]
    if graph[1] is None:
        {unknown}
    name, to = graph[1]
    vals = [x[0] if isinstance(x, tuple) else x for x in references.parse_golden(
        references.golden_path(REFS, "definition", name, call["entry"]))]
    return vals if len(vals) == 1 else [vals[to[v]] for v in range(len(vals))]
'''


def lookup(d, unknown):
    with open(os.path.join(d, "adapter.py"), "w") as f:
        f.write(ADAPTER.format(refs=REFS, names=sorted(FIXTURES), unknown=unknown))
    with open(os.path.join(d, "candidate.toml"), "w") as f:
        f.write('name = "finder"\nprotocol = 1\nbuild = "t"\ncmd = ["{python}", "-P", "-m", "runner.adapters.host", '
                '"--tool", "finder", "--file", "{dir}/adapter.py", "--offline"]\n')
    with open(os.path.join(d, "entries.toml"), "w") as f:
        f.write("[verify]\n" + "".join(f'{e} = {{entry = "{e}"}}\n' for e in ENTRIES))


class Drawn(unittest.TestCase):
    def test_a_network_is_plain_and_follows_the_seed(self):
        for name, directed, weighted in fresh.KINDS:
            a, b, c = (fresh.network(random.Random(s), directed, weighted) for s in ("1", "1", "2"))
            self.assertEqual(a, b)
            self.assertNotEqual(a["edges"], c["edges"])
            self.assertFalse(set(a["tags"]) & (verify.PLAIN_NOT | {"symmetric_nodes"}), name)
            self.assertEqual("weighted" in a["tags"], weighted)
            self.assertTrue(all(len(e) == 2 + weighted for e in a["edges"]))
            if weighted:
                self.assertEqual(len({e[2] for e in a["edges"]}), len(a["edges"]))


class Found(unittest.TestCase):
    def run_it(self, unknown):
        d, out = tempfile.mkdtemp(), tempfile.mkdtemp()
        lookup(d, unknown)
        _v, items, summary = verify.run_verify(config.load(), candidate.load(d), REFS, out, fixtures=FIXTURES,
                                               emit=lambda s: None, relabel_seed="held")
        return items, summary

    def test_a_lookup_that_finds_the_renaming_fails(self):
        for unknown in ('raise Unsupported("unknown network")', "return 0.25"):
            with self.subTest(unknown):
                items, summary = self.run_it(unknown)
                self.assertEqual([it for it in items if not it["canary"] and it["klass"] == "FAIL"], [])
                self.assertEqual(summary["relabel"]["failed"], [])                 # the renaming does not show it
                fr = summary["fresh"]
                self.assertEqual({x.split("/")[2] for x in fr["failed"]}, set(ENTRIES))
                self.assertEqual((len(fr["failed"]), fr["not_asked"]), (fr["rows"], {}))
                self.assertFalse(summary["passed"])
                self.assertIn(f"{fr['rows']} failed", verify.fresh_text(fr))


    def test_a_table_made_for_a_seed_that_is_given_fails(self):
        """The planted fault: the answers on the networks of a seed, computed beforehand, and that seed given to the run. The candidate
        also keeps what it can read of the run's output while it is asked: neither the seed nor a network stands there."""
        rng = random.Random("fresh:chosen")
        nets = {name: fresh.network(rng, directed, weighted) for name, directed, weighted in fresh.KINDS}
        areas = {k: a for a, k, _x in refs.load_manifest(REFS) if k in ENTRIES}
        due, notes = fresh.definitions(tempfile.mkdtemp(), nets, {a: sorted(k for k in areas if areas[k] == a) for a in set(areas.values())})
        self.assertEqual((len(due), notes), (len(nets) * len(ENTRIES), {"broken": [], "late": []}))
        d, out, lines = tempfile.mkdtemp(), tempfile.mkdtemp(), []
        table, read = os.path.join(d, "table.json"), os.path.join(d, "read.txt")
        with open(table, "w") as f:
            json.dump([[sorted(e[:2] for e in nets[name]["edges"]), key, [x[0] if isinstance(x, tuple) else x for x in vals]]
                       for (name, key), vals in due.items()], f)
        lookup(d, f"""
        with open({read!r}, "a") as f:
            for at, _dirs, names in os.walk({out!r}):
                for x in names:
                    f.write(x + "\\n" + open(os.path.join(at, x), errors="replace").read())
        mine = sorted(list(e) if graph[0].is_directed() else sorted(e) for e in graph[0].edges)
        for edges, key, vals in json.load(open({table!r})):
            if (edges, key) == (mine, call["entry"]):
                return vals
        raise Unsupported("unknown network")""".strip())
        _v, _items, summary = verify.run_verify(config.load(), candidate.load(d), REFS, out, fixtures=FIXTURES,
                                                emit=lines.append, relabel_seed="chosen")
        fr = summary["fresh"]
        self.assertEqual(summary["relabel"]["seed"], "chosen")
        self.assertEqual((len(fr["failed"]), summary["passed"]), (fr["rows"], False))
        with open(read, errors="replace") as f:
            seen = f.read()
        self.assertIn("relabel.jsonl", seen)            # it did read the output of the run so far
        for text in (seen, *lines):
            self.assertNotIn(fr["seed"], text)
            self.assertNotIn("fresh", text)
        for name, net in fr["networks"].items():        # what is left to ask the same again: the networks themselves
            g = verify.objmod.Graph.from_csv(os.path.join(out, "fresh", name + ".csv"), net["n"], net["directed"], net["weighted"])
            self.assertEqual([tuple(e[:2 + net["weighted"]]) for e in g.edges], [tuple(e) for e in net["edges"]])

    def test_an_end_or_no_end_there_is_a_failure(self):
        """A candidate that ends, or never answers, on a network it does not know: named so, and the run comes to its end."""
        for unknown, outcome in (("os._exit(3)", "blocked:crash"), ("import time; time.sleep(600)", "blocked:timeout")):
            with self.subTest(outcome), mock.patch.dict(verify.WALL_S, small=5.0):
                items, summary = self.run_it(unknown)
                self.assertEqual([it for it in items if not it["canary"] and it["klass"] == "FAIL"], [])
                fr = summary["fresh"]
                self.assertEqual((len(fr["failed"]), fr["not_asked"], summary["passed"]), (fr["rows"], {}, False))
                self.assertEqual(sum(f": {outcome} on a network made in this run" in p for p in summary["problems"]), fr["rows"])


class Asked(unittest.TestCase):
    def asked(self, rows):
        """fresh_asked of made rows (entry, oracle, class, decl, tags) on undirected networks."""
        area = "core"
        graphs, meta, out = {}, {}, []
        for i, (key, oracle, cls, decl, tags) in enumerate(rows):
            graphs[f"g{i}"] = {"directed": False, "weighted": False, "tags": tags, "n": 9}
            meta[f"r{i}"] = {"fixture": f"g{i}", "entry": key, "oracle": oracle, "decl": decl, "special": None, "why": None}
            out.append(SimpleNamespace(id=f"r{i}", canary=False, info={"class": cls}))
        man = [x for x in refs.load_manifest(REFS) if x[0] == area]
        return verify.fresh_asked(SimpleNamespace(rows=out),
                                  SimpleNamespace(meta=meta, manifest=man, spec={"graphs": graphs}), REFS)

    def test_what_is_left_out_is_named(self):
        hit = ("degree_all", "definition", "match", None, [])
        got, why = self.asked([hit])
        self.assertEqual((list(got), why), ([("degree_all", False, False)], {}))
        got, why = self.asked([hit, ("degree_all", "definition", "documented", "differs", ["loops"])])
        self.assertEqual(len(got), 1)               # another convention for loops: a plain network has none
        for decl, words in (("differs", "differs from the definition"), ("undefined", "more than one")):
            got, why = self.asked([hit, ("degree_all", "definition", "documented", decl, [])])
            self.assertEqual(got, {})
            self.assertEqual(list(why.values()), [["degree_all"]])
            self.assertIn(words, list(why)[0])
        got, why = self.asked([("degree_all", "igraph", "match", None, [])])
        self.assertEqual((got, list(why)), ({}, ["no definition was compared"]))


if __name__ == "__main__":
    unittest.main()
