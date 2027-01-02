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


def handed(graphs):
    """The graphs as a plan holds them: without the tags, which no candidate is told (verify.build)."""
    return {k: {x: v for x, v in g.items() if x != "tags"} for k, g in graphs.items()}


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
        # the networks are other ones in each run, and a number that a measure can have there (1/4 was one) is right by chance
        for unknown in ('raise Unsupported("unknown network")', "return 0.2537190846"):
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


CHEAP = '''
import csv, sys
sys.path[:0] = [{harness!r}, {oracles!r}]
import automorphisms_definition_oracle as auts
from runner import cells
from runner.adapters.host import Unsupported
NAME, FAULT = "cheap", {fault!r}
def hello():
    return {{"tool": NAME, "version": "0", "build": "t"}}
def prepare(graph):
    with open(graph["path"], newline="") as f:
        rows = [(int(r["from"]), int(r["to"]), float(r.get("weight", 1))) for r in csv.DictReader(f)]
        return graph["n"], graph["directed"], [r[:2] for r in rows], rows
def describe(graph):
    return {{"n": graph[0], "edges": graph[3]}}
def measure(entry, settings, graph):
    (n, directed, pairs, _rows), key = graph, settings["call"]["entry"]
    if key == "gb_is_eulerian":
        ends = [v for e in pairs for v in e]
        out, back = [a for a, _b in pairs], [b for _a, b in pairs]
        even = all(out.count(v) == back.count(v) if directed else ends.count(v) % 2 == 0 for v in range(n))
        seen, todo = {{0}}, [0]
        while todo:
            v = todo.pop()
            for w in [b for a, b in pairs if a == v] + ([] if directed else [a for a, b in pairs if b == v]):
                if w not in seen:
                    seen.add(w)
                    todo.append(w)
        whole = len(seen) == n                  # with in = out everywhere, a node that reaches all is reached by all
        return float(n == 1 or even and whole and (directed or FAULT != "never"))
    if key == "swap_double":
        ties = {{tuple(sorted(e)) for e in pairs}}
        two = {{e for e in ties if e[0] != e[1]}}
        def free(a, b):
            return a != b and tuple(sorted((a, b))) not in ties
        some = any(free(a, c) and free(b, d) or free(a, d) and free(b, c) for a, b in ties for c, d in two if (a, b) != (c, d))
        return [(1, 1, len(ties))] if some or FAULT == "no look" else [cells.NA]
    if key.startswith("could_be"):
        def rows(es):
            near = [{{x for e in es for x in e if v in e and x != v}} for v in range(n)]
            return sorted((sum((v == a) + (v == b) for a, b in es),
                           0 if FAULT == "degrees" else sum(len(near[v] & near[w]) for w in near[v])) for v in range(n))
        return float(FAULT != "zero" and rows(pairs) == rows(pairs[1:] + [(0, n - 1)]))
    kept = [e for e in pairs if FAULT != "no loops" or e[0] != e[1]]
    mat, col = auts.matrix_of(n, kept, directed, False), [0] * n
    if key == "canonical_pairs":
        other = auts.matrix_of(n, pairs[1:] + [(0, n - 1)], directed, False)
        if FAULT == "refinement":
            a, b = auts.refine([mat, other], [col, col], directed)
            return [1.0, float(sorted(a) == sorted(b))]
        return [1.0, float(auts.exists_map(mat, other, col, col, directed, {{}}))]
    if FAULT == "refinement":
        return auts.refine([mat], [col], directed)[0]
    return auts.group_facts(n, mat, col, directed)[1]
'''


class Parting(unittest.TestCase):
    """The planted faults: methods that are right on every network of the corpus for the entry (or on nearly every one: could_be_iso),
    and wrong."""
    CORPUS = {"kite", "two_triangles_isolate", "star8", "path10", "complete5_dir", "cycle7_dir", "multi_loops_dir", "multi_loops_und"}
    ASKED = {"automorphism_orbits", "canonical_pairs", "gb_is_eulerian", "could_be_iso_dt_perturbed", "swap_double"}

    def run_it(self, fault, entries, corpus=CORPUS):
        """The outcome of the corpus rows and the entries that fail on the networks of the run."""
        d, out = tempfile.mkdtemp(), tempfile.mkdtemp()
        with open(os.path.join(d, "adapter.py"), "w") as f:
            f.write(CHEAP.format(harness=os.path.join(config.REPO, "harness"), oracles=fresh.ORACLES, fault=fault))
        with open(os.path.join(d, "candidate.toml"), "w") as f:
            f.write('name = "cheap"\nprotocol = 1\nbuild = "t"\ncmd = ["{python}", "-P", "-m", "runner.adapters.host", '
                    '"--tool", "cheap", "--file", "{dir}/adapter.py", "--offline"]\n')
        with open(os.path.join(d, "entries.toml"), "w") as f:
            f.write("[verify]\n" + "".join(f'{e} = {{entry = "{e}"}}\n' for e in sorted(entries)))
        _v, items, summary = verify.run_verify(config.load(), candidate.load(d), REFS, out, fixtures=corpus, emit=lambda s: None,
                                               relabel_seed="held")
        fr = summary["fresh"]
        self.assertEqual([it for it in items if not it["canary"] and it["klass"] == "FAIL"], [])
        self.assertEqual(fr["not_asked"], {})
        return {tuple(x.split("/")[1:]) for x in fr["failed"]}, fr

    def test_a_right_method_passes(self):
        failed, fr = self.run_it("", self.ASKED)
        self.assertEqual(failed, set())
        self.assertLessEqual({name for name, *_x, keys in fresh.PARTING if self.ASKED & set(keys)}, set(fr["networks"]))

    def test_a_cheaper_method_fails(self):
        auto = {"automorphism_orbits"}
        for fault, entries, want in (
                ("refinement", auto | {"canonical_pairs"}, {("cycles_und", "automorphism_orbits"), ("cycles_dir", "automorphism_orbits"),
                                                            ("moved_triangles", "canonical_pairs"), ("moved_squares", "canonical_pairs")}),
                ("no loops", auto, {("looped_und", "automorphism_orbits"), ("looped_dir", "automorphism_orbits")}),
                ("never", {"gb_is_eulerian"}, {("tour_und", "gb_is_eulerian")}),
                ("no look", {"swap_double"}, {("settled_und", "swap_double")}),
                ("zero", {"could_be_iso_dt_perturbed"}, {("moved_squares", "could_be_iso_dt_perturbed")}),
                ("degrees", {"could_be_iso_dt_perturbed"}, {("moved_triangles", "could_be_iso_dt_perturbed")})):
            with self.subTest(fault):
                known = {"star8", "two_triangles_isolate"} if entries == {"could_be_iso_dt_perturbed"} else (
                    self.CORPUS - {"star8"} if entries == {"swap_double"} else self.CORPUS)
                self.assertEqual(self.run_it(fault, entries, known)[0], want)

    def test_what_is_drawn(self):
        for seed in range(20):
            for name, directed, how, _keys in fresh.PARTING:
                net = fresh.parting(random.Random(str(seed)), directed, how)
                self.assertEqual(net, fresh.parting(random.Random(str(seed)), directed, how))
                self.assertEqual(set(net["tags"]) & verify.PLAIN_NOT, fresh.MARKS[name], name)
                self.assertEqual(len(set(net["edges"])), len(net["edges"]))
                self.assertTrue(all(0 <= v < net["n"] for e in net["edges"] for v in e))
                if name == "settled_und":
                    self.assertFalse(len(net["edges"]) in (net["n"] - 1, net["n"] * (net["n"] - 1) // 2))

    def test_a_declared_convention_is_not_asked(self):
        def asked(cls, decl, tags):
            meta, rows, graphs = {}, [], {}
            for i, (c, d, t) in enumerate((("match", None, []), (cls, decl, tags))):
                graphs[f"g{i}"] = {"directed": False, "weighted": False, "tags": t, "n": 9}
                meta[f"r{i}"] = {"fixture": f"g{i}", "entry": "automorphism_orbits", "oracle": "definition", "decl": d, "special": None}
                rows.append(SimpleNamespace(id=f"r{i}", canary=False, info={"class": c}))
            return verify.parting_asked(SimpleNamespace(rows=rows), SimpleNamespace(
                meta=meta, manifest=refs.load_manifest(REFS), catalog=graphs, spec={"graphs": handed(graphs)}))[0]
        self.assertEqual(set(asked("match", None, [])), {"cycles_und", "looped_und"})
        self.assertEqual(set(asked("documented", "differs", ["loops"])), {"cycles_und"})
        self.assertEqual(asked("documented", "differs", []), {})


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
                                  SimpleNamespace(meta=meta, manifest=man, catalog=graphs, spec={"graphs": handed(graphs)}), REFS)

    def test_what_is_left_out_is_named(self):
        hit = ("degree_all", "definition", "match", None, [])
        got, why = self.asked([hit])
        self.assertEqual((list(got), why), ([("degree_all", False, False)], {}))
        got, why = self.asked([hit, ("degree_all", "definition", "documented", "differs", ["loops"])])
        self.assertEqual(len(got), 1)               # another convention for loops: a plain network has none
        for cls, decl, words in (("documented", "differs", "differs from the definition"), ("documented", "undefined", "more than one"),
                                 ("one_source", None, "rests on one source")):
            got, why = self.asked([hit, ("degree_all", "definition", cls, decl, [])])
            self.assertEqual(got, {})
            self.assertEqual(list(why.values()), [["degree_all"]])
            self.assertIn(words, list(why)[0])
        got, why = self.asked([("degree_all", "igraph", "match", None, [])])
        self.assertEqual((got, list(why)), ({}, ["no definition was compared"]))


if __name__ == "__main__":
    unittest.main()
