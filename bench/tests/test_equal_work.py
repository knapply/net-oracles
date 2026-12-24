"""Equal work in every measure: each published value is held to numbers computed from the graph, so that
zeroing or replacing any of them raises a flag, for every tool; one core is not compared as if it were all;
a conversion in every call is said; the withdrawn table is used nowhere.

    python3 -m unittest discover -s bench/tests -v
"""
import copy
import importlib.util
import os
import random
import sys
import unittest
from unittest import mock

import numpy as np
import yaml

BENCH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
ROOT = os.path.join(BENCH, "..")
sys.path.insert(0, BENCH)
import common  # noqa: E402
import published  # noqa: E402
import reference as R  # noqa: E402
import verdict as V  # noqa: E402

with open(os.path.join(BENCH, "measures.yaml")) as f:
    MEAS = yaml.safe_load(f)
HELD = {m: d for m, d in MEAS["measures"].items() if (d.get("work") or {}).get("reference")}
SOURCES = [3, 1, 7]


def graph(directed, n=40, m=90, seed=5):
    """A graph with two parts and a few nodes alone, so that some pairs are unreachable."""
    rng, pairs = random.Random(seed), set()
    while len(pairs) < m:
        u, v = rng.randrange(n - 4), rng.randrange(n - 4)
        if u != v and (u < 24) == (v < 24) and (u, v) not in pairs and (directed or (v, u) not in pairs):
            pairs.add((u, v))
    return R.Graph(n, directed, np.array(sorted(pairs), dtype=np.uint32), SOURCES)


GRAPHS = {d: graph(d) for d in (False, True)}


def cell(measure, adapter, digest, ref, **kw):
    return {"entry": measure, "status": "ok", "subject": {"name": adapter, "adapter": adapter, "role": "tool"}, "digest": digest, "reference": ref} | kw


def flag(*a, **kw):
    c = cell(*a, **kw)
    return "; ".join(V.work_flags([c], MEAS).get(id(c), []))


def tools(measure):
    return [t.replace("-", "_") for t in MEAS["measures"][measure]["calls"]]


def answers(measure, adapter):
    """The forms the tool may answer in."""
    w = MEAS["measures"][measure]["work"]
    cls = V.declared_class(MEAS, cell(measure, adapter, {}, None))
    return {f: x for f, x in w["reference"].items() if x.get("class", w["default"]) == cls and adapter in x.get("tools", [adapter])}


class EveryMeasureEveryTool(unittest.TestCase):
    def test_no_timed_measure_is_without_something_to_hold_it_to(self):
        for m, d in MEAS["measures"].items():
            w = d.get("work") or {}
            if m != "load":  # checked by its node and edge counts, and never given a ratio
                self.assertTrue(w.get("reference") or w.get("agreement"), m)
            self.assertNotIn("check", w, m)  # agreement on a count says less than the values do

    def test_zeroing_or_replacing_any_value_is_flagged(self):
        planted = set()
        for m, d in HELD.items():
            for directed, g in GRAPHS.items():
                if d.get("applies_to") == "directed" and not directed:
                    continue
                ref = R.reference(m, g)
                for t in tools(m):
                    if t in (d["work"].get("no_proof") or {}):
                        self.assertIn("work-unproven", flag(m, t, {}, ref))
                        continue
                    forms = answers(m, t)
                    self.assertTrue(forms, (m, t))
                    said = (d["work"].get("forms") or {}).get(t)
                    self.assertTrue(said is None or said in forms, (m, t))
                    for form, x in forms.items():
                        if said and form != said:
                            continue
                        with self.subTest(measure=m, tool=t, form=form, directed=directed):
                            of = ref[x.get("of", form)]
                            good = {k: of[k] for k in x["keys"]} | {"form": form}
                            if any(np.any(good[k]) for k in x["keys"]):
                                self.assertEqual(flag(m, t, good, ref), "")
                            else:  # sna's closeness on a graph with unreachable pairs: 0 for every node
                                self.assertIn("work-unproven", flag(m, t, good, ref))
                            for k in x["keys"]:
                                v = good[k]
                                for i in range(len(v)) if isinstance(v, list) else [None]:
                                    for new in (0, 123, float("nan"), None):
                                        old = v if i is None else v[i]
                                        if new == old:
                                            continue
                                        bad = copy.deepcopy(good)
                                        if i is None:
                                            bad[k] = new
                                        else:
                                            bad[k][i] = new
                                        self.assertIn("unequal-work", flag(m, t, bad, ref), (k, i, new))
                                self.assertIn("work-unproven", flag(m, t, {a: b for a, b in good.items() if a != k}, ref), k)
                            planted.add((m, t))
        want = {(m, t) for m, d in HELD.items() for t in tools(m) if t not in (d["work"].get("no_proof") or {})}
        self.assertEqual(planted, want)

    def test_the_review_plants(self):
        """What passed before: a triangle vector of zeros beside right clustering, a closeness of 123 everywhere."""
        g = GRAPHS[False]
        tri, close = R.reference("triangles", g), R.reference("closeness", g)
        zeros, same = R.digest(np.zeros(g.n), SOURCES), R.digest(np.full(g.n, 123.0), SOURCES)
        self.assertIn("unequal-work", flag("triangles", "pyigraph", zeros | {"triangles": 0, "form": "counts"}, tri))
        self.assertIn("work-unproven", flag("triangles", "networkx", {"triangles": 0}, tri))
        self.assertIn("unequal-work", flag("closeness", "networkx", same | {"form": "wasserman-faust"}, close))
        self.assertIn("work-unproven", flag("closeness", "networkx", {"unreached": 4, "unreached_id_sum": 5, "sum": 123.0}, close))

    def test_a_tool_is_held_to_its_own_convention(self):
        g = GRAPHS[True]
        ref = R.reference("closeness", g)
        other = {k: ref["reachable"][k] for k in ("sum", "id_sum", "at_sources")}
        self.assertNotEqual(ref["reachable"]["sum"], ref["wasserman-faust"]["sum"])
        self.assertIn("unequal-work", flag("closeness", "networkx", other | {"form": "wasserman-faust"}, ref))
        self.assertIn("unequal-work", flag("closeness", "networkx", other | {"form": "reachable"}, ref))
        self.assertEqual(flag("closeness", "igraph", other | {"form": "reachable"}, ref), "")

    def test_a_right_zero_shows_no_work(self):
        tree = R.Graph(5, False, np.array([[0, 1], [0, 2], [2, 3], [3, 4]]), [0, 1])
        ref = R.reference("triangles", tree)
        self.assertIn("shows no work", flag("triangles", "networkx", {"sum": 0, "id_sum": 0, "at_sources": [0, 0], "form": "counts"}, ref))

    def test_the_convention_is_on_the_page(self):
        page = V.page({}, [], [{"entry": "closeness", "group": "g", "mode": "one", "graph": "g", "class": "c", "subject": "x", "label": "closeness",
                                "job": "g/r1", "status": "unsupported", "flags": "", "verdict": "unsupported", "threads": None, "ratio": None,
                                "median_seconds": None, "peak_mb": None, "batched": False, "note": "", "role": "tool", "samples": 0}],
                      {("g/r1", "one"): 0.1}, [], meas=MEAS)
        self.assertIn("nodes that cannot be reached differently", page)


class Adapters(unittest.TestCase):
    """The installed Python tools: right on both graphs in every measure; and with the values zeroed, replaced
    by one number or moved by one node on their way into the digest, flagged in every measure."""
    PLANTS = {"none": lambda x: x, "zeroed": np.zeros_like, "one number": lambda x: np.full_like(x, 123), "moved": lambda x: np.roll(x, 1)}

    def make(self, name):
        path = os.path.join(BENCH, "adapters", name + ".py")
        spec = importlib.util.spec_from_file_location("adapter_" + name, path)
        mod = importlib.util.module_from_spec(spec)
        keep = list(sys.path)
        try:
            spec.loader.exec_module(mod)
            cls = next(v for v in vars(mod).values() if isinstance(v, type) and issubclass(v, common.Adapter) and v.__module__ == mod.__name__)
            a = cls()
        except ImportError as e:
            self.skipTest(str(e))
        finally:
            sys.path[:] = keep
        a.threads(1)
        return a

    def hold(self, name):
        a = self.make(name)
        digest, census, seen = R.digest, common.census_digest, set()
        for directed, g in GRAPHS.items():
            ctx = common.Context(g.n, directed, g.edges.astype(np.uint32), SOURCES, 1)
            G = a.load(ctx)
            for m in HELD:
                if m not in a.calls or name in (HELD[m]["work"].get("no_proof") or {}) or (HELD[m].get("applies_to") == "directed" and not directed):
                    continue
                try:
                    fetch, ref = a.calls[m](G, ctx), R.reference(m, g)
                except NotImplementedError:
                    continue
                for plant, change in self.PLANTS.items():
                    glob = sys.modules[type(a).__mro__[0].__module__].__dict__ if type(a).__mro__[0].__module__ in sys.modules else {}
                    planted_census = lambda x, change=change: census(change(np.array(list(x))))  # noqa: E731
                    holders = [o for o in (common, sys.modules.get("nxbase"), glob) if o]
                    with mock.patch.object(R, "digest", lambda v, s, change=change: digest(change(np.array(v)), s)):
                        olds = []
                        for o in holders:
                            ns = o if isinstance(o, dict) else vars(o)
                            if "census_digest" in ns:
                                olds.append((ns, ns["census_digest"]))
                                ns["census_digest"] = planted_census
                        fg = fetch.__globals__
                        if "census_digest" in fg and fg["census_digest"] is not planted_census:
                            olds.append((fg, fg["census_digest"]))
                            fg["census_digest"] = planted_census
                        try:
                            dig = fetch()
                        finally:
                            for ns, old in reversed(olds):
                                ns["census_digest"] = old
                    f = flag(m, name, dig, ref)
                    if m == "components" and "sum" not in dig:  # the number alone is the answer: nothing goes through a vector
                        if plant == "none":
                            self.assertEqual(f, "", (m, plant))
                            self.assertIn("unequal-work", flag(m, name, {"components": 0}, ref))
                    else:
                        self.assertEqual(f.split(" ")[0], "" if plant == "none" else "unequal-work", (m, plant, directed, f))
                    seen.add(m)
        self.assertGreaterEqual(len(seen), 2, seen)

    def test_networkx(self):
        self.hold("networkx")

    def test_pyigraph(self):
        self.hold("pyigraph")

    def test_networkit(self):
        self.hold("networkit")

    def test_graphtool(self):
        self.hold("graphtool")

    def test_nx_parallel(self):
        self.hold("nx_parallel")

    def test_graphblas(self):
        self.hold("graphblas")

    def test_graphblas_converts_once(self):
        a = self.make("graphblas")
        self.assertEqual(a.conversion, "cached")
        g = GRAPHS[True]
        ctx = common.Context(g.n, True, g.edges.astype(np.uint32), SOURCES, 1)
        G = a.load(ctx)
        backend = a.nx.utils.backends._load_backend("graphblas")
        real, n = backend.convert_from_nx, []
        with mock.patch.object(backend, "convert_from_nx", lambda *x, **k: (n.append(1), real(*x, **k))[1]):
            for m in ("bfs", "pagerank", "triangles"):
                a.calls[m](G, ctx)()  # the untimed warm-up call
                n.clear()
                a.calls[m](G, ctx)()
                self.assertEqual(n, [], m)


def timed(subject, cores, threads, inner=0.2, **kw):
    g = GRAPHS[False]
    ref = R.reference("bfs", g)
    c = {"kind": "cell", "job": "j/r1", "mode": "all", "run": "1", "label": "bfs", "graph": {"name": "g", "n": g.n, "m": len(g.edges), "sha256": "0"},
         "samples": [inner] * 7, "outer": [inner + 1e-4] * 7, "cpu": [inner * cores] * 7, "foreign": [0.0] * 7, "threads": threads, "repeats": 1, "batched": False}
    c = cell("bfs", subject, dict(ref["depths"]), ref) | c
    c["subject"] |= {"version": "1", "outside_clock": ""}
    c["subject"].update(kw)
    return c


class CoresUsed(unittest.TestCase):
    """The thread count that counts is measured: CPU time over wall time."""

    def rows(self, *cells):
        _, rows, band = V.analyse({}, list(cells), MEAS)
        return {r["subject"]: r for r in rows}, rows, band

    def test_a_tool_that_declares_four_and_uses_one_is_not_compared_with_one_that_uses_four(self):
        got, rows, band = self.rows(timed("pyigraph", 1, 1), timed("networkit", 1.02, 4, inner=0.4), timed("graphtool", 3.6, 4), timed("igraph", 3.1, 4, inner=0.3))
        self.assertEqual((got["networkit"]["reference"], got["networkit"]["ran_on"]), ("pyigraph", "one"))
        self.assertEqual((got["igraph"]["reference"], got["graphtool"]["reference"]), ("igraph", "igraph"))
        self.assertAlmostEqual(got["graphtool"]["reference_cores"], 3.1, places=1)
        page = V.page({}, [], rows, band, [])
        self.assertIn("| networkit | 1.0 (one core used) |", page)
        self.assertIn("| graphtool | 3.6 |", page)

    def test_too_little_cpu_time_to_tell(self):
        c = timed("networkit", 1, 4, inner=0.002)
        got, _, _ = self.rows(c, timed("pyigraph", 1, 1))
        self.assertIn("cores-unmeasured", got["networkit"]["flags"])
        self.assertIsNone(got["networkit"]["ratio"])

    def test_a_published_verdict_across_kinds_is_refused(self):
        _, rows, _ = self.rows(timed("pyigraph", 1, 1), timed("graphtool", 3.6, 4))
        bad = [dict(r, reference="pyigraph", reference_ran_on="one", verdict="faster") if r["subject"] == "graphtool" else r for r in rows]
        self.assertTrue(any("between one core and several" in w for w in published.protocol_problems([], bad)))


class Conversion(unittest.TestCase):
    def test_a_conversion_in_every_call_is_said_and_has_no_ratio(self):
        self.assertEqual(MEAS["conversion"], ["graphblas"])
        for how, want in (("", True), ("cached", False)):
            _, rows, _ = V.analyse({}, [timed("pyigraph", 1, 1), timed("graphblas", 1, 1, conversion=how)], MEAS)
            r = next(r for r in rows if r["subject"] == "graphblas")
            self.assertEqual("conversion-in-call" in r["flags"], want)
            self.assertEqual(r["ratio"] is None, want)

    def test_no_page_says_the_tool_leaves_no_choice(self):
        for p in ("data/benchmarks/method.md", "benchmarks.md"):
            with open(os.path.join(ROOT, p)) as f:
                self.assertNotIn("leaves no choice", f.read())


class Withdrawn(unittest.TestCase):
    def test_nothing_is_built_from_the_withdrawn_table(self):
        spec = importlib.util.spec_from_file_location("site_build", os.path.join(ROOT, "scripts", "build.py"))
        site = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(site)
        d = site.load_all()
        self.assertTrue(d["results"])  # the file stays
        with_it = site.build(d)
        without = site.build(d | {"results": []})
        self.assertEqual([p for p in with_it if with_it[p] != without[p]], [])
        page = with_it["benchmarks.md"]
        self.assertLess(page.index("**Withdrawn: `data/benchmarks/results.csv`"), 200)
        self.assertNotIn("Headline", page)

    def test_the_repeats_differ_as_stated(self):
        import collections
        import csv
        at = collections.defaultdict(dict)
        with open(os.path.join(ROOT, "data", "benchmarks", "results.csv")) as f:
            for r in csv.DictReader(f):
                if r["tool"] == "gapbs" and r["seconds"]:
                    at[r["suite"], r["graph"], r["measure"], r["tool_version"]][r["thread_mode"]] = (r["threads"], float(r["seconds"]))
        off = [max(a[1], b[1]) / min(a[1], b[1]) for v in at.values() for a, b in [(v.get("all"), v.get("default"))] if a and b and a[0] == b[0]]
        said = next(w["change"] for w in published.WITHDRAWN if w["file"].endswith("results.csv"))
        self.assertIn(f"in {sum(x > 10 for x in off)} of {len(off)} GAP rows and by up to {round(max(off)):,} times", said)


class OldRecords(unittest.TestCase):
    def test_the_kept_references_are_what_the_graphs_say(self):
        import json
        import tempfile

        import graphs
        with open(V.REFERENCES) as f:
            kept = json.load(f)
        with open(os.path.join(BENCH, "graphs.yaml")) as f:
            spec = yaml.safe_load(f)
        with tempfile.TemporaryDirectory() as d:
            for name in ("dgnm8", "dkron8", "kron12", "road12"):
                path = graphs.materialize(name, spec["graphs"][name], spec["seed"], d)
                sha = graphs.sha256(path)
                self.assertEqual(json.loads(json.dumps(R.of_file(path, sha, sorted(kept[sha])))), kept[sha], name)


if __name__ == "__main__":
    unittest.main()
