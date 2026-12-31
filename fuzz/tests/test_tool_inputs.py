"""The input of a cause or a reading comes from the network, never from the script whose mistake it should see.

A script of harness/oracles turns a network into what its tool takes: a matrix, a graph without parallel edges, a list.
Where it does so wrongly the tool answers another question, and a cause or reading that repeats the script's step
gives the same number and puts the fault down to the tool. That has happened: sna's weighted load was given the last of
parallel lengths, not the shortest, and the key's cause had copied it. So

1. fuzz/causes.py and the readings import no script that calls a tool;
2. no cause depends on the order of parallel edges in the file: "the last one wins" always does;
3. each tool is given, of a pair's parallel edges, what the measure needs of them: for NetworkX the graphs themselves are
   read as the scripts hand them over (fuzz/handed.py), for the others the values are compared on networks that differ
   in their parallel edges alone. Few of those tools are on the machine of the other tests: each script is asked in the
   job of fuzz.yml that installs its tool (`fuzz/run.py handed GROUP`), and there a missing tool is a failure.
Every one of the three is held by a planted fault."""
import ast
import collections
import contextlib
import io
import itertools
import json
import os
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "harness"), str(ROOT / "harness" / "oracles"), str(ROOT / "scripts")]
import key_teeth  # noqa: E402
import parts  # noqa: E402
from fuzz import causes, run as fuzz_run  # noqa: E402

# what a cause may ask beside the standard library: exact mathematics of this repository, and no script of a tool
HELPERS = {"numpy", "harness.perron", "fuzz.compare", "fuzz.leiden_runs", "runner.hits_spectrum", "runner.leading_eigen", "runner.objects",
           "runner.again", "runner.at_least", "runner.in_words", "runner.optima", "runner.perron", "runner.tool_rules"}


def imports_of(text: str) -> set[str]:
    out = set()
    for x in ast.walk(ast.parse(text)):
        if isinstance(x, ast.Import):
            out |= {a.name for a in x.names}
        elif isinstance(x, ast.ImportFrom):
            out |= {f"{x.module}.{a.name}" if x.module in ("harness", "fuzz", "runner") else x.module for a in x.names}
    return {m.removesuffix(".Divisions").removesuffix(".Unresolved") for m in out if m.split(".")[0] not in sys.stdlib_module_names}


def tool_scripts(text: str) -> set[str]:
    """The oracle scripts of tools (not of definitions) that a module imports."""
    return {m for m in imports_of(text) if m.split(".")[-1].endswith("_oracle") and not m.endswith("_definition_oracle")}


class NoScriptOfATool(unittest.TestCase):
    def test_causes_ask_no_script(self):
        self.assertEqual(imports_of((ROOT / "fuzz" / "causes.py").read_text()) - HELPERS, set())

    def test_nor_do_their_helpers_and_the_readings(self):
        for p in ("harness/perron.py", "fuzz/compare.py", "fuzz/leiden_runs.py", "runner/hits_spectrum.py", "runner/leading_eigen.py",
                  "runner/objects.py", "runner/again.py", "runner/at_least.py", "runner/in_words.py", "runner/optima.py", "runner/perron.py", "runner/tool_rules.py", "harness/oracles/readings_definition_oracle.py"):
            self.assertEqual(tool_scripts((ROOT / p).read_text()), set(), p)

    def test_plant(self):
        self.assertEqual(tool_scripts("def f():\n    from centrality_extra_networkx_oracle import simple\n"),
                         {"centrality_extra_networkx_oracle"})
        self.assertTrue(imports_of("import r_centrality_extra") - HELPERS)


def turned(edges, directed):
    """The places of the edges with the copies of every pair in the other order."""
    at = collections.defaultdict(list)
    for i, (a, b, _w) in enumerate(edges):
        at[(a, b) if directed else (min(a, b), max(a, b))].append(i)
    place = list(range(len(edges)))
    for g in at.values():
        for i, j in zip(g, reversed(g)):
            place[i] = j
    return place


def follows_order(rule, n, edges, directed, t, o) -> bool:
    """Whether a cause answers otherwise once every pair's parallel edges change places (a value per edge goes with
    its edge)."""
    place = turned(edges, directed)
    own = lambda v: [v[i] for i in place] if len(v) == len(edges) != n else v  # noqa: E731
    said = []
    for e, x, y in ((edges, t, o), ([edges[i] for i in place], own(t), own(o))):
        try:
            said.append(bool(rule(causes.Case(n, e, directed, x, y, 1e-9, 1e-12))))
        except (ArithmeticError, IndexError, ValueError) as error:
            said.append(type(error).__name__)
    return said[0] != said[1]


# The tool, not the script, goes by the order of the file there: why, per cause
BY_ORDER = {
    "lengths_tied": "igraph's search takes lengths within 1e-10 as equal (F100), so the order in which it meets the edges decides; "
                    "every parallel edge is a way of its own there and none is dropped",
}


class NoCauseReadsTheOrder(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        teeth = json.loads((ROOT / "fuzz" / "known" / "teeth.json").read_text())
        named = {}
        for p in sorted((ROOT / "fuzz" / "known").glob("*.toml")):
            for rows in tomllib.loads(p.read_text()).values():
                for r in rows if isinstance(rows, list) else []:
                    if "cause" in r:
                        named[key_teeth.key_id(r)] = r
        cls.cases = []
        for key, rows in itertools.chain(teeth["keys"].items(), teeth["defects"].items()):
            if key not in named:
                continue
            r = named[key]
            rows = sorted(rows, key=lambda row: len(teeth["graphs"][row[0]]["edges"]))
            for g, x, o in rows[:2]:              # the smallest two: the rule is asked of every key
                values = teeth["values"][g][r["entry"]]
                if x not in values or o not in values:
                    continue
                meta = teeth["graphs"][g]["meta"]
                edges = [ln.split(",") for ln in teeth["graphs"][g]["edges"][1:]]
                edges = [(int(e[0]), int(e[1]), float(e[2]) if len(e) > 2 and e[2] else 1.0) for e in edges]
                rules = r["cause"] if isinstance(r["cause"], list) else [r["cause"]]
                cls.cases.append((rules, meta["n"], edges, meta["directed"], key_teeth.decode(values[x]), key_teeth.decode(values[o])))

    def test_every_cause(self):
        """On the graphs of the planted cases, as they are and with a lighter and a heavier copy of their first edges."""
        found, asked = set(), set()
        for rules, n, edges, directed, t, o in self.cases:
            more = edges + [(a, b, w * f) for a, b, w in edges[:3] for f in (0.5, 3.0)]
            for name in rules:
                for e in (edges, more):
                    if len({x[:2] for x in e}) < len(e):
                        asked.add(name)
                        if follows_order(causes.CAUSES[name], n, e, directed, t, o):
                            found.add(name)
        self.assertGreater(len(asked), 100)
        self.assertEqual(found, set(BY_ORDER))

    def test_plant(self):
        def last_wins(c):
            return {(a, b): w for a, b, w in c.edges}[(0, 1)] == 2.0
        self.assertTrue(follows_order(last_wins, 2, [(0, 1, 5.0), (0, 1, 2.0)], False, [0.0, 0.0], [1.0, 1.0]))
        self.assertFalse(follows_order(lambda c: min(w for _a, _b, w in c.edges) == 2.0, 2, [(0, 1, 5.0), (0, 1, 2.0)], False,
                                       [0.0, 0.0], [1.0, 1.0]))


# What each function of NetworkX that reads weights is to get of parallel edges, where it takes no multigraph. Worked out
# from the measure: what flows, is cut, or is chosen as the next step adds up; a path, a tree or a tour takes the shortest;
# a matching of largest weight the heaviest. "number" is the sum where every edge counts as one.
SUM = {"edmonds_karp", "gomory_hu_tree", "maximum_flow", "maximum_flow_value", "minimum_cut", "minimum_cut_value", "stoer_wagner",
       "kernighan_lin_bisection", "asyn_lpa_communities", "algebraic_connectivity", "fiedler_vector", "laplacian_matrix", "clustering",
       "effective_size", "generate_random_paths", "pagerank", "current_flow_closeness_centrality", "local_constraint", "hits",
       "katz_centrality_numpy", "to_numpy_array", "random_spanning_tree"}
LEAST = {"minimum_cycle_basis", "all_pairs_dijkstra_path_length", "all_pairs_dijkstra", "average_shortest_path_length", "diameter",
         "eccentricity", "christofides", "greedy_tsp", "shortest_path_length", "kamada_kawai_layout", "min_weight_matching", "path_weight",
         "shortest_simple_paths", "group_betweenness_centrality", "group_closeness_centrality", "traveling_salesman_problem",
         "closeness_centrality", "harmonic_centrality", "minimum_spanning_edges", "floyd_warshall_tree"}
LARGEST = {"max_weight_matching", "k_factor", "global_reaching_centrality", "local_reaching_centrality"}      # strengths, and matchings
ALLOWED = {**{f: {"sum", "number"} for f in SUM}, **{f: {"least", "1/largest"} for f in LEAST}, **{f: {"largest"} for f in LARGEST}}
# They read no weight, so the one that their graph happens to carry says nothing
NO_WEIGHTS = {"bfs_edges", "triadic_census", "reciprocity", "transitivity", "triangles", "chain_decomposition"}


def wrongly_handed(found: dict) -> list[str]:
    out = []
    for script, functions in found.items():
        for f, ways in functions.items():
            for way in set(ways) - {"all", "one", "other"}:
                if f in ALLOWED and way not in ALLOWED[f] or f not in NO_WEIGHTS and {"first", "last"} & set(way.split("+")):
                    out.append(f"{script}: {f} gets the {way} of parallel edges")
    return sorted(out)


def run(code: list[str], **env) -> subprocess.CompletedProcess:
    return subprocess.run(code, cwd=ROOT, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1", **env), capture_output=True, text=True)


class WhatNetworkXGets(unittest.TestCase):
    """fuzz/handed.py: every NetworkX script, run on a network whose parallel edges tell the ways apart."""

    def test_every_script(self):
        r = run([sys.executable, "fuzz/handed.py"])
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        found = json.loads(r.stdout)
        self.assertGreater(len(found), 50)
        self.assertEqual(wrongly_handed(found), [])
        seen = {f for v in found.values() for f, ways in v.items() if set(ways) - {"all", "one"}}
        self.assertEqual((set(ALLOWED) | NO_WEIGHTS) - seen, set(), "listed, and no script hands them such a graph")

    def test_plant(self):
        """A script that lets the last of parallel edges win, as NetworkX's own Graph does when edges are added."""
        plant = ("import csv, os\nimport networkx as nx\n"
                 "for name in ('arcs', 'edges'):\n"
                 "    g = nx.DiGraph() if name == 'arcs' else nx.Graph()\n"
                 "    for r in csv.DictReader(open(os.environ['NETORACLES_FIXTURES_DIR'] + f'/{name}/edges.csv')):\n"
                 "        g.add_edge(int(r['from']), int(r['to']), weight=float(r['weight']))\n"
                 "    nx.maximum_flow_value(g, 0, 3, capacity='weight')\n    nx.pagerank(g)\n")
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp).resolve() / "planted_networkx_oracle.py"
            p.write_text(plant)
            r = run([sys.executable, "fuzz/handed.py", str(p)])
        self.assertEqual(wrongly_handed(json.loads(r.stdout)),
                         ["planted_networkx_oracle.py: maximum_flow_value gets the last of parallel edges",
                          "planted_networkx_oracle.py: pagerank gets the last of parallel edges"])


# Scripts of other tools: entries whose value counts every parallel edge, and that none may read off their order
COUNTED = {
    "graphblas_oracle.py": ("graphblas", ["pagerank", "pagerank_weighted", "eigenvector_networkx", "katz"]),
    "traversal_b_pyigraph_oracle.py": ("pyigraph", ["gb_maxflow", "gb_stoer_wagner", "gb_edge_disjoint"]),
    "r_core.R": ("sna", ["degree_all", "degree_out", "degree_in"]),
    "r_resilience.R": ("sna", ["flow_betweenness", "flow_betweenness_capacity"]),
    "r_egor.R": ("egor", ["ei_index_node"]),
    "r_netrankr.R": ("netrankr", ["betweenness", "cx_resistance", "cx_cfc", "cx_cfb_raw"]),
    # every parallel edge is an event or a contact of its own
    "r_rem.R": ("remstats", ["rem_inertia", "rem_sender_out", "rem_transitive"]),
    "r_temporal.R": ("tsna", ["temporal_inter_event_nodes"]),
    "temporal_reticula_oracle.py": ("reticula", ["temporal_earliest_arrival_window", "temporal_latest_departure_max_wait"]),
}
BY_THE_BEST = {"r_tnet.R": ("tnet", ["betweenness_weighted_strength"])}
# A network object holds a tie or none, so parallel edges are one tie to these, whatever they weigh
HELD_ONCE = {
    "r_ergm.R": ("ergm", ["density", "gb_cycle_count", "ergm_terms_stats_directed", "ergm_terms_stats_undirected"]),
    "r_latentnet.R": ("latentnet", ["latent_loglik_d2", "latent_move_delta_d2"]),
}


TIED = "traversal_b_pyigraph_oracle.py"       # asked for the paths over a doubled edge
ORACLES = ROOT / "harness" / "oracles"


class WhatOtherToolsGet(unittest.TestCase):
    """The tool's value with the parallel edges in one order, in the other, and with one of them taken away."""
    # The scripts of the job group that this runs for: they alone are asked, and the tool of each has to be there
    only: set[str] | None = None

    def scripts(self, table):
        return {s: v for s, v in table.items() if self.only is None or s in self.only}

    def missing(self, why):
        if self.only is not None:
            self.fail(f"{why}, and this job is there to have it")
        self.skipTest(why)

    def values(self, script, tool, entries):
        sys.path[:0] = [str(ROOT / "harness")]
        from run_oracles import interpreter
        path = ORACLES / script
        cmd, why = interpreter(path)
        if cmd is None:
            self.missing(f"{script}: {why}")
        # what leaves node 0 for node 4 goes over the parallel edges, and three ways lead on from node 1
        copies = [(0, 1, 3.0), (0, 1, 7.0), (0, 1, 2.0)]
        rest = [(1, 2, 11.0), (1, 3, 13.0), (1, 4, 17.0), (2, 4, 19.0), (3, 4, 23.0), (4, 0, 5.0)]
        out: dict = {}
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            for directed in (True, False):
                for name, edges in (("once", copies + rest), ("turned", copies[::-1] + rest), ("fewer", copies[1:] + rest)):
                    g = t / "in" / f"{name}{int(directed)}"
                    g.mkdir(parents=True)
                    (g / "meta.json").write_text(json.dumps({"n": 5, "directed": directed, "weighted": True, "tags": ["multi_edges", "weighted"]}))
                    (g / "edges.csv").write_text("from,to,weight\n" + "".join(f"{a},{b},{w}\n" for a, b, w in edges))
            r = subprocess.run([*cmd, str(path)], cwd=ROOT / "harness", capture_output=True, text=True,
                               env=dict(os.environ, NETORACLES_FIXTURES_DIR=str(t / "in"), NETORACLES_GOLDEN_DIR=str(t / "out"),
                                        ERGM_ENTRY_FILTER="^(" + "|".join(entries) + ")$"))
            if r.returncode == 3 or "there is no package" in r.stderr:
                self.missing(f"{script}: {tool} is not installed")
            self.assertEqual(r.returncode, 0, r.stderr[-800:])
            for p in (t / "out" / tool).glob("*/*.csv"):
                if p.stem in entries:
                    out[p.stem, p.parent.name] = [float(x) for x in p.read_text().split()[1:]]
        self.assertEqual({e for e, _ in out}, set(entries))
        return out

    def one(self, script, tool, entries, counted):
        got = self.values(script, tool, entries)
        near = lambda a, b: len(a) == len(b) and all(x == y or abs(x - y) <= 1e-6 * max(1.0, abs(x)) for x, y in zip(a, b))  # noqa: E731
        for e in entries:
            changed = False
            for d in "10":
                if (e, "once" + d) in got:
                    self.assertTrue(near(got[e, "once" + d], got[e, "turned" + d]), f"{e}: the order of parallel edges decides")
                    changed |= not near(got[e, "once" + d], got[e, "fewer" + d])
            self.assertEqual(changed, counted, f"{e}: a parallel edge taken away")

    def test_plants(self):
        """A value that follows the last parallel edge, and one that a parallel edge does not move."""
        def of(rule):
            return lambda *_: {("e", name + d): [rule(w)] for d in "10"
                               for name, w in (("once", [3.0, 7.0, 2.0]), ("turned", [2.0, 7.0, 3.0]), ("fewer", [7.0, 2.0]))}
        for rule, said in ((lambda w: w[-1], "the order of parallel edges decides"), (max, "a parallel edge taken away")):
            with mock.patch.object(self, "values", of(rule)), self.assertRaisesRegex(AssertionError, said):
                self.one("", "", ["e"], True)
        with mock.patch.object(self, "values", of(sum)):
            self.one("", "", ["e"], True)

    def test_counted(self):
        for script, (tool, entries) in self.scripts(COUNTED).items():
            with self.subTest(script=script):
                self.one(script, tool, entries, True)

    def test_held_once(self):
        for script, (tool, entries) in self.scripts(HELD_ONCE).items():
            with self.subTest(script=script):
                self.one(script, tool, entries, False)

    def test_the_best_of_them(self):
        """Neither the lightest nor the heaviest is the one taken away."""
        for script, (tool, entries) in self.scripts(BY_THE_BEST).items():
            with self.subTest(script=script):
                self.one(script, tool, entries, False)

    def test_node_disjoint_paths_over_a_doubled_edge(self):
        """Two edges from 0 to n - 1 are one way when paths may share no node, and two when they may share no edge. The planted
        fault is the edge-disjoint count itself, which the same graph gives as one more."""
        script, tool = TIED, "pyigraph"
        if script not in self.scripts({script: tool}):
            return
        sys.path[:0] = [str(ROOT / "harness")]
        from run_oracles import interpreter
        path = ORACLES / script
        cmd, why = interpreter(path)
        if cmd is None:
            self.missing(f"{script}: {why}")
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            for directed in (True, False):
                g = t / "in" / f"g{int(directed)}"
                g.mkdir(parents=True)
                (g / "meta.json").write_text(json.dumps({"n": 4, "directed": directed, "weighted": False, "tags": ["multi_edges"]}))
                (g / "edges.csv").write_text("from,to\n0,3\n0,3\n0,1\n0,1\n1,3\n0,2\n2,3\n")
            r = subprocess.run([*cmd, str(path)], cwd=ROOT / "harness", capture_output=True, text=True,
                               env=dict(os.environ, NETORACLES_FIXTURES_DIR=str(t / "in"), NETORACLES_GOLDEN_DIR=str(t / "out")))
            self.assertEqual(r.returncode, 0, r.stderr[-800:])
            for d in "10":
                got = [float((t / "out" / tool / f"g{d}" / f"{e}.csv").read_text().split()[1]) for e in ("gb_node_disjoint", "gb_edge_disjoint")]
                self.assertEqual(got, [3.0, 4.0])


# A script that hands its tool the edges in the way RULE says; the "tool" adds up the weights it was given
PLANT = """import json, os, sys
from pathlib import Path
for g in Path(os.environ["NETORACLES_FIXTURES_DIR"]).iterdir():
    rows = [r.split(",") for r in (g / "edges.csv").read_text().split()[1:]]
    given = {}
    for a, b, *w in rows:
        given[a, b] = RULE(given.get((a, b), 0.0), float(w[0]) if w else 1.0)
    tied = json.loads((g / "meta.json").read_text())["n"] == 4
    out = Path(os.environ["NETORACLES_GOLDEN_DIR"]) / "pyigraph" / g.name
    out.mkdir(parents=True)
    for e in ("gb_maxflow", "gb_stoer_wagner", "gb_edge_disjoint", "gb_node_disjoint"):
        v = 3.0 if tied and e == "gb_node_disjoint" else given["0", "3"] + 2.0 if tied else sum(given.values())
        (out / f"{e}.csv").write_text(f"value\\n{v}\\n")
"""


class InTheJobOfItsTool(unittest.TestCase):
    """What the hosted machine of these tests has no tool for runs in the job of fuzz.yml that installs it."""
    JOB = "env-pyigraph.1"

    def setUp(self):
        self.assertIn(TIED, {p.name for p in fuzz_run.groups()[self.JOB]})

    def handed(self, text):
        """The exit of `fuzz/run.py handed` where the oracle script is `text`, and what it said."""
        out = io.StringIO()
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(sys.modules[WhatOtherToolsGet.__module__], "ORACLES", Path(tmp).resolve()):
            (Path(tmp) / TIED).write_text(text)
            with contextlib.redirect_stderr(out):
                return fuzz_run.main(["handed", self.JOB]), out.getvalue()

    def test_plants(self):
        rc, said = self.handed(PLANT.replace("RULE", "(lambda old, new: old + new)"))
        self.assertEqual(rc, 0, said)
        rc, said = self.handed(PLANT.replace("RULE", "(lambda old, new: new)"))
        self.assertEqual(rc, 1, said)
        self.assertIn("the order of parallel edges decides", said)
        for text, why in (("# oracle-env: no_such_environment\n", "environment no_such_environment not installed"),
                          ("import sys\nsys.exit(3)\n", "pyigraph is not installed")):
            rc, said = self.handed(text)
            self.assertEqual(rc, 1, said)
            self.assertIn(why, said)
        self.assertIsNone(WhatOtherToolsGet.only)

    def test_every_script_has_its_job(self):
        """The list of skipped tests names the job where each runs, and that job has the script."""
        jobs = {p.name: g for g, scripts in fuzz_run.groups().items() for p in scripts}
        tests = {f"test_{t} (script={s!r})": s for t, table in (("counted", COUNTED), ("held_once", HELD_ONCE), ("the_best_of_them", BY_THE_BEST))
                 for s in table}
        tests["test_node_disjoint_paths_over_a_doubled_edge"] = TIED
        self.assertEqual({s for s in tests.values() if s not in jobs}, set())
        for name, why in parts.listed("fuzz").items():
            if name.startswith(f"test_tool_inputs.{WhatOtherToolsGet.__name__}"):
                script = tests[name.split(".", 2)[2]]
                self.assertIn(f"in job {jobs[script].split('.')[0]} of fuzz.yml", why, name)


if __name__ == "__main__":
    unittest.main()
