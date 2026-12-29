"""Equal work in every measure: each published value is held to numbers computed from the graph, so that
zeroing or replacing any of them raises a flag, for every tool; one core is not compared as if it were all;
a conversion in every call is said; the withdrawn table is used nowhere.

    python3 -m unittest discover -s bench/tests -v
"""
import copy
import csv
import importlib.util
import os
import random
import re
import sys
import unittest
from unittest import mock

import numpy as np
import yaml

BENCH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
ROOT = os.path.join(BENCH, "..")
sys.path.insert(0, BENCH)
sys.path.insert(1, os.path.join(ROOT, "scripts"))        # scripts/build.py is loaded by path and imports its neighbours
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
                            else:  # sna's closeness on a graph where no node reaches every other: 0 throughout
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

    def test_freemans_zero_is_a_nodes_own(self):
        """Arcs 0 -> 1 -> 2: only node 0 reaches both others, 2 / (1 + 2). sna said so of the one such node of dgnm10
        (run 51677195660), and the reference had 0 for every node because some pair is unreachable."""
        ref = R.reference("closeness", R.Graph(3, True, np.array([[0, 1], [1, 2]], dtype=np.uint32), [0, 1, 2]))["freeman"]
        self.assertEqual(ref["at_sources"], [2 / 3, 0.0, 0.0])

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
                                "median_seconds": None, "peak_mb": None, "batched": False, "note": "", "role": "tool", "samples": 0, "replicate_flag": "", "planned": 1, "finished": 0, "joint_verdict": "", "joint_ratio": None}],
                      {("g/r1", "one"): 0.1}, [], meas=MEAS)
        self.assertIn("nodes that cannot be reached differently", page)


class Adapters(unittest.TestCase):
    """The installed Python tools: right on both graphs in every measure; and with the values zeroed, replaced
    by one number or moved by one node on their way into the digest, flagged in every measure."""
    PLANTS = {"none": lambda x: x, "zeroed": np.zeros_like, "one number": lambda x: np.full_like(x, 123), "moved": lambda x: np.roll(x, 1)}

    def make(self, name):  # self: any TestCase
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


HELD_TO_ONE = {"mode": "one", "cpus_allowed": 1}


class CoresUsed(unittest.TestCase):
    """The thread count that counts is measured: CPU time over wall time."""

    def rows(self, *cells):
        _, rows, band = V.analyse({}, list(cells), MEAS)
        return {r["subject"]: r for r in rows}, rows, band

    def test_a_tool_that_declares_four_and_uses_one_is_not_compared_with_one_that_uses_four(self):
        got, rows, band = self.rows(timed("pyigraph", 1, 1), timed("networkit", 1.02, 4, inner=0.4), timed("graphtool", 3.6, 4), timed("igraph", 3.1, 4, inner=0.3))
        self.assertEqual((got["networkit"]["verdict"], got["networkit"]["ratio"], got["networkit"]["ran_on"]), ("one core used", None, "one"))
        self.assertEqual((got["igraph"]["reference"], got["graphtool"]["reference"]), ("igraph", "igraph"))
        self.assertAlmostEqual(got["graphtool"]["reference_cores"], 3.1, places=1)
        page = V.page({}, [], rows, band, [])
        self.assertIn("| networkit 1 | 1.02 |", page)
        self.assertIn("| graphtool 1 | 3.60 |", page)

    def test_too_little_cpu_time_to_tell(self):
        c = timed("networkit", 1, 4, inner=0.002)
        got, _, _ = self.rows(c, timed("pyigraph", 1, 1))
        self.assertIn("cores-unmeasured", got["networkit"]["flags"])
        self.assertIsNone(got["networkit"]["ratio"])

    def test_a_published_verdict_across_kinds_is_refused(self):
        _, rows, _ = self.rows(timed("pyigraph", 1, 1), timed("graphtool", 3.6, 4))
        bad = [dict(r, reference="pyigraph", reference_ran_on="one", verdict="faster") if r["subject"] == "graphtool" else r for r in rows]
        self.assertTrue(any("not between equal kinds of cores" in w for w in published.protocol_problems([], bad)))


class Conversion(unittest.TestCase):
    def test_a_conversion_in_every_call_is_said_and_has_no_ratio(self):
        self.assertEqual(MEAS["conversion"], ["graphblas"])
        for how, want in (("", True), ("cached", False)):
            _, rows, _ = V.analyse({}, [timed("pyigraph", 1, 1) | HELD_TO_ONE, timed("graphblas", 1, 1, conversion=how) | HELD_TO_ONE], MEAS)
            r = next(r for r in rows if r["subject"] == "graphblas")
            self.assertEqual("conversion-in-call" in r["flags"], want)
            self.assertEqual(r["ratio"] is None, want)

    def test_no_page_says_the_tool_leaves_no_choice(self):
        for p in ("data/benchmarks/method.md", "benchmarks.md"):
            with open(os.path.join(ROOT, p)) as f:
                self.assertNotIn("leaves no choice", f.read())


class FirstCall(unittest.TestCase):
    """What a user pays once per graph is measured and shown beside the timed calls."""

    def test_the_page_shows_it_and_only_when_nothing_was_kept(self):
        a = timed("graphblas", 1, 1, conversion="cached") | {"first": {"seconds": 0.75, "fresh": True, "start": 2.0}}
        b = timed("pyigraph", 1, 1) | {"first": {"seconds": 0.5, "fresh": False, "start": None}}
        _, rows, band = V.analyse({}, [a, b], MEAS)
        page = V.page({}, [], rows, band, [])
        self.assertIn("| Median s | First call s |", page)
        self.assertIn("| 0.2 | 0.75 |", page)
        self.assertIsNone(next(r for r in rows if r["subject"] == "pyigraph")["first_seconds"])
        self.assertEqual({r["tool"]: r["first_call_seconds"] for r in V.legacy_rows([a, b])}, {"graphblas": "0.75", "pyigraph": ""})

    def test_after_forget_graphblas_converts_again(self):
        a = Adapters.make(self, "graphblas")
        g = GRAPHS[True]
        ctx = common.Context(g.n, True, g.edges.astype(np.uint32), SOURCES, 1)
        G = a.load(ctx)
        backend = a.nx.utils.backends._load_backend("graphblas")
        real, n = backend.convert_from_nx, []
        with mock.patch.object(backend, "convert_from_nx", lambda *x, **k: (n.append(1), real(*x, **k))[1]):
            for m in ("bfs", "pagerank", "triangles"):
                a.forget(G)
                n.clear()
                a.calls[m](G, ctx)()
                self.assertGreaterEqual(len(n), 1, m)

    def test_the_other_form_is_made_before_the_clock(self):
        """Closeness and triangles of a directed graph: `ready` makes the form, the call finds it, and it is no view."""
        a = Adapters.make(self, "networkx")
        g = GRAPHS[True]
        ctx = common.Context(g.n, True, g.edges.astype(np.uint32), SOURCES, 1)
        G = a.load(ctx)
        self.assertEqual(sorted(a.forms()), ["closeness", "triangles"])
        for m in a.forms():
            a.ready(m, G)
            made = a.other[m][1]
            self.assertFalse(a.nx.is_frozen(made))      # a view is
            with mock.patch.object(a, "MADE", {m: lambda _g: self.fail("made in the clock")}):
                a.calls[m](G, ctx)()
            self.assertIs(a.other[m][1], made)
        a.forget(G)
        self.assertFalse(a.other)

    def test_only_a_registered_adapter_is_asked(self):
        import rounds
        asked = []
        for registered in (True, False):
            s = rounds.Subject("x", "x", "tool", [], {}, other_forms=registered)
            s.hello, s.s = {"forms": ["closeness"]}, mock.Mock(request=lambda r, _t: (asked.append(r["entry"]), 0.5, 0))
            self.assertEqual((s.ready("closeness"), s.ready("bfs")), (0.5 if registered else None, None))
        self.assertEqual(asked, ["closeness"])
        with open(os.path.join(BENCH, "measures.yaml")) as f:
            self.assertEqual(sorted(yaml.safe_load(f)["other_forms"]), ["graphblas", "networkx", "nx_parallel"])


KERNEL = """
import json, subprocess, sys
for line in sys.stdin:
    r = json.loads(line)
    if r["op"] == "call":
        subprocess.run(["sleep", r["entry"]])
    print(json.dumps({"op": r["op"], "ok": True, "status": "ok"}), flush=True)
"""


# a session whose bfs, on a graph of more than 40 nodes, leaves 5 MB behind on each of its first four calls; with KERNEL
# 'child' it leaves nothing, and each call is a `sleep`
LEAVER = """import json, subprocess, sys, time
import numpy as np
KERNEL = None
kept, n = [], 0
for line in sys.stdin:
    r = json.loads(line)
    a = {"op": r["op"], "ok": True, "status": "ok"}
    if r["op"] == "hello":
        a |= {"protocol": 1, "name": "leaver", "version": "1", "entries": ["bfs", "components", "load"]} | ({"kernel": KERNEL} if KERNEL else {})
    elif r["op"] == "load":
        n, kept, w = r["n"], [], np.fromfile(r["path"], "<u8")
        e = w[3:].view("<u4").reshape(-1, 2).astype(np.int64)
        out, deg = np.bincount(e[:, 0], minlength=n), np.bincount(e.ravel(), minlength=n)
        a |= {"seconds": 0.001, "n": n, "m": len(e), "deg_sq": int((deg ** 2).sum()), "out_sq": int((out ** 2).sum())}
    elif r["op"] == "call":
        t = time.perf_counter()
        if KERNEL:
            subprocess.run(["sleep", "0.1"])
        elif r["entry"] == "bfs" and n > 40 and len(kept) < 4:
            kept.append(np.ones(5 << 17))
        time.sleep(0.01)
        a |= {"seconds": time.perf_counter() - t, "threads": 1}
    print(json.dumps(a), flush=True)
    if r["op"] == "quit":
        break
"""


@unittest.skipUnless(os.path.isdir("/proc/self/task"), "sessions need /proc")
class Memory(unittest.TestCase):
    def test_no_figure_unless_primed_and_the_kernel_was_seen(self):
        m = {"primed": True, "kernel_seen": True, "above_preload_mb": 5.0, "call_mb": 1.0}
        for change, want in (({}, "5"), ({"primed": False}, ""), ({"kernel_seen": False}, "")):
            c = timed("gapbs", 1, 1) | {"memory": m | change}
            self.assertEqual(V.legacy_rows([c])[0]["peak_megabytes"], want)
        old = timed("pyigraph", 1, 1) | {"memory": {"above_preload_mb": 19.2, "call_mb": 0.1, "processes": 1}}
        _, rows, band = V.analyse({}, [old], MEAS)
        self.assertIsNone(rows[0]["peak_mb"])
        self.assertIn("No memory figure is published", V.page({}, [], rows, band, []))
        self.assertTrue(published.carries(old, "memory-of-imports"))
        for change in ({}, {"primed": False}, {"kernel_seen": False}, {"rounds_mb": 500.0}):  # no figure for another reason, or one
            self.assertFalse(published.carries(timed("gapbs", 1, 1) | {"memory": m | change}, "memory-of-imports"), change)

    def test_the_sampler_says_whether_it_saw_the_kernels_process(self):
        import rounds
        import session
        s = session.Session([sys.executable, "-c", KERNEL])
        s.kernel = "child"
        try:
            s.request({"op": "hello"}, 60)
            for seconds, seen in (("0.2", True), (None, False)):
                base = s.memory_mark()
                s.request({"op": "call", "entry": seconds} if seconds else {"op": "forget"}, 60, watch=True)
                peak, method = s.memory_peak()
                got = rounds.cell_memory(base, base, peak, s.watch_procs, method, True, s.kernel_seen, True, 0.0)
                self.assertEqual((got["kernel_seen"], "above_preload_mb" in got), (seen, seen))
                if seen:  # the wrapper is in the reading before: the figure is that of `sleep`
                    self.assertTrue(0 < got["above_preload_mb"] < 8, got)
        finally:
            s.close()

    def test_a_kernel_process_is_held_to_what_it_takes_on_the_small_graph(self):
        import rounds
        m = rounds.cell_memory(38.0, 60.0, 74.5, 2, "sampled", True, True, True, 4.5)
        self.assertEqual((m["above_preload_mb"], m["call_mb"], m["image_mb"]), (10.0, 10.0, 4.5))  # not the wrapper's 22 MB
        m = rounds.cell_memory(38.0, 60.0, 74.5, 2, "sampled", True, True, True, None)
        self.assertEqual((m["kernel_seen"], "above_preload_mb" in m), (False, False))

    def cells_of(self, program, measures, believed=True):
        """The cells of a subject whose session is `program`, by measure: a candidate or, where it starts a program for each
        call, an outside adapter whose overlay says so (a candidate's word for it is not taken)."""
        import json
        import subprocess
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "s.py"), "w") as f:
                f.write(program)
            with open(os.path.join(d, "candidate.toml"), "w") as f:
                f.write('name = "leaver"\nprotocol = 1\ncmd = ["python3", "s.py"]\n')
            adapters = os.path.join(d, "adapters")
            os.mkdir(adapters)
            os.replace(os.path.join(d, "s.py"), os.path.join(adapters, "leaver.py")) if believed else None
            with open(os.path.join(adapters, "measures.overlay.yaml"), "w") as f:
                f.write("kernel_programs: {leaver: a stand-in}\n")
            out = os.path.join(d, "c.jsonl")
            p = subprocess.run([sys.executable, os.path.join(BENCH, "rounds.py"), "--graphs", "dgnm8", "--cache", d, "--threads", "1", "--tools", "networkx" + (",leaver" if believed else ""),
                                "--aa", "", "--rounds", "7", "--measures", measures, "--allow-busy", "--out", out, "--job", "t",
                                *(["--adapters-dir", adapters] if believed else ["--candidate", d])],
                               capture_output=True, text=True, stdin=subprocess.DEVNULL)
            self.assertEqual(p.returncode, 0, p.stderr[-500:])
            with open(out) as f:
                return {c["entry"]: c for c in map(json.loads, f) if c["kind"] == "cell" and c["subject"]["name"] == "leaver"}

    def test_what_an_earlier_measure_left_is_in_no_figure(self):
        """R igraph's BFS left 11.7 MB in its process on 256 nodes, and its components were given them."""
        cells = self.cells_of(LEAVER, "bfs,components", believed=False)
        self.assertEqual({e: c["status"] for e, c in cells.items()}, {"bfs": "ok", "components": "ok"}, cells)
        self.assertLess(cells["components"]["memory"]["above_preload_mb"], 6)

    def test_the_kernels_own_process_is_in_no_figure(self):
        m = self.cells_of(LEAVER.replace("KERNEL = None", "KERNEL = 'child'"), "bfs")["bfs"]["memory"]
        self.assertGreater(m["image_mb"], 0.5)
        self.assertLess(m["above_preload_mb"], 0.5, m)

    def test_a_candidates_word_that_it_wraps_a_program_is_not_taken(self):
        c = self.cells_of(LEAVER.replace("KERNEL = None", "KERNEL = 'child'"), "bfs", believed=False)["bfs"]
        self.assertNotIn("image_mb", c["memory"])
        self.assertNotIn("marginal", c)

    def test_a_short_kernel_process_is_measured_over_a_batch(self):
        """GAP's components on 256 nodes were seen once, 0.2 MB into a start that takes 4.2 MB. The stand-in holds
        its 20 MB only in a request of several repeats."""
        shell = "[ $0 -gt 1 ] && [ $1 -gt 40 ] && x=$(yes | head -c 20000000); sleep 0.1; :"
        m = self.cells_of(LEAVER.replace("KERNEL = None", "KERNEL = 'child'").replace(
            '["sleep", "0.1"]', f'["bash", "-c", {shell!r}, str(r["repeats"]), str(n)]').replace(
            '"seconds": time.perf_counter() - t', '"seconds": 0.02'), "bfs")["bfs"]["memory"]
        self.assertGreater(m["above_preload_mb"], 15, m)

    def test_imports_are_in_no_figure(self):
        import json
        import subprocess
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "c.jsonl")
            p = subprocess.run([sys.executable, os.path.join(BENCH, "rounds.py"), "--graphs", "dgnm8", "--cache", d, "--threads", "1", "--tools", "networkx",
                                "--aa", "", "--rounds", "7", "--measures", "bfs,pagerank", "--allow-busy", "--out", out, "--job", "t"],
                               capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stderr[-500:])
            with open(out) as f:
                job, *cells = map(json.loads, f)
        self.assertRegex(job["commit"], r"^[0-9a-f]{40}(\+changes)?$")
        for c in cells:  # 18.4 and 31.3 MB in the published records, numpy and SciPy
            if c["status"] != "ok" and "ModuleNotFound" in c["note"]:
                self.skipTest(c["note"])
            self.assertLess(V.memory_of(c)["above_preload_mb"], 6, c["entry"])
            self.assertGreater(c["first"]["seconds"], 0)


class GapGraph(unittest.TestCase):
    def test_nodes_without_an_edge_at_the_end_are_kept(self):
        """The suite's converter drops them: 3 nodes, one arc 0 -> 1 (undirected: both ways), written as 2 nodes."""
        import struct
        import tempfile
        spec = importlib.util.spec_from_file_location("adapter_gapbs", os.path.join(BENCH, "adapters", "gapbs.py"))
        gap = importlib.util.module_from_spec(spec)
        keep = list(sys.path)
        spec.loader.exec_module(gap)
        sys.path[:] = keep
        und = struct.pack("<?qq3q2i", False, 2, 2, 0, 1, 2, 1, 0)
        want = struct.pack("<?qq4q2i", False, 2, 3, 0, 1, 2, 2, 1, 0)
        dire = struct.pack("<?qq3qi3qi", True, 1, 2, 0, 1, 1, 1, 0, 0, 1, 0)
        dwant = struct.pack("<?qq4qi4qi", True, 1, 3, 0, 1, 1, 1, 1, 0, 0, 1, 1, 0)
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "g.sg")
            for data, good in ((und, want), (want, want), (dire, dwant)):
                with open(p, "wb") as f:
                    f.write(data)
                gap.all_nodes(p, 3)
                with open(p, "rb") as f:
                    self.assertEqual(f.read(), good)
            with open(p, "wb") as f:
                f.write(und[:-1])
            with self.assertRaises(ValueError):
                gap.all_nodes(p, 3)


class Page(unittest.TestCase):
    def cells(self):
        jobs, out = {}, []
        for i, (cpu, sec) in enumerate((("A", 0.2), ("B", 0.3), ("C", 0.8))):
            jobs[(f"j/r{i}", "one")] = {"job": f"j/r{i}", "mode": "one", "environment": {"cpu": cpu}, "commit": "c" * 40}
            for t, x in (("pyigraph", 0.1), ("igraph", sec)):
                c = timed(t, 1, 1, inner=x) | {"job": f"j/r{i}"} | HELD_TO_ONE
                c["subject"]["version"] = {"pyigraph": "1.0.0", "igraph": "1.6.0"}[t]
                out.append(c)
        return jobs, out

    def test_versions_commit_and_the_range_over_processors(self):
        jobs, cells = self.cells()
        aa, rows, band = V.analyse(jobs, cells, MEAS)
        page = V.page(jobs, aa, rows, band, [], cells)
        self.assertIn("| igraph 1.6.0 |", page)
        self.assertIn("| 2 on A; 3 on B; 8 on C |", page)
        self.assertIn("| slower (wide interval) (processors differ) |", page)
        self.assertIn("`" + "c" * 40 + "`", page)
        for j in jobs.values():
            j["environment"]["cpu"] = "A"
        self.assertNotIn("processors differ", V.page(jobs, *V.analyse(jobs, cells, MEAS)[:2], band, [], cells))

    def test_the_interval_says_what_it_held(self):
        aa = [{"lo": 0.9, "hi": 1.1}] * 3 + [{"lo": 1.1, "hi": 1.2}]
        self.assertIn("held 1 in 75% of the A/A pairs", V.interval_name(aa))
        with open(os.path.join(BENCH, "results", "hosted.md")) as f:
            text = f.read()
        self.assertNotIn("95% interval |", text)
        with open(os.path.join(BENCH, "results", "hosted-aa.csv"), newline="") as f:
            pairs = [(float(r["lo"]), float(r["hi"])) for r in csv.DictReader(f)]
        self.assertIn(f"held 1 in {100 * sum(lo <= 1 <= hi for lo, hi in pairs) / len(pairs):.0f}% of the A/A pairs", text)

    def test_r_packages_are_the_current_ones(self):
        with open(os.path.join(BENCH, "install.sh")) as f:
            self.assertNotIn("r-cran-", f.read().replace("r-lib", ""))
        with open(os.path.join(ROOT, "data", "benchmarks", "method.md")) as f:
            page = f.read()
        said = dict(re.findall(r"(\w+) (\d[\d.]*\d)", re.search(r"for R (igraph .*?), all from that snapshot", page)[1]))
        with open(os.path.join(ROOT, "data", "benchmarks", "hosted.csv"), newline="") as f:
            timed = {(r["tool"], r["tool_version"]) for r in csv.DictReader(f)}
        in_r = {t for t, _v in timed if os.path.exists(os.path.join(BENCH, "adapters", t + ".R"))}
        self.assertGreater(len(in_r), 5)
        self.assertEqual({(t.lower(), v) for t, v in said.items()}, {(t, v) for t, v in timed if t in in_r})

    def test_the_answer_is_handed_over_inside_the_clock(self):
        a = Adapters.make(self, "networkit")
        g = GRAPHS[False]
        ctx = common.Context(g.n, False, g.edges.astype(np.uint32), SOURCES, 1)
        G = a.load(ctx)
        for m, call in a.calls.items():
            held = [x.cell_contents for x in call(G, ctx).__closure__]
            self.assertFalse([x for x in held if hasattr(x, "run")], m)  # an algorithm object: its answer not taken yet


def site():
    spec = importlib.util.spec_from_file_location("site_build", os.path.join(ROOT, "scripts", "build.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class Medians(unittest.TestCase):
    def test_only_over_graphs_that_every_tool_finished(self):
        def row(tool, graph, sec, **kw):
            return {"entry": "bfs", "label": "bfs", "mode": "one", "class": "c", "ran_on": "one", "subject": tool, "version": "1", "graph": graph, "ratio": "1", "replicate_flag": "", "call_overhead": "False", "baseline_mb": "",
                    "median_seconds": str(sec), "first_seconds": "", "peak_mb": ""} | kw
        # slow is slower on both graphs it finished, and never tried the large ones
        rows = [row("slow", "g1", 3), row("slow", "g2", 5)] + [row("fast", f"g{i}", s) for i, s in ((1, 1), (2, 2), (3, 50), (4, 60))]
        rows += [row("other", "g9", 9, **{"class": "other work"}), row("flagged", "g1", 7, ratio="")]
        rows += [row("slow", "g5", 9, no_claim="a check of the instrument"), row("fast", "g5", 1)]
        rows += [row("slow", "g3", 9, replicate_flag="busy-machine in 1 of 3"), row("slow", "g4", 9, call_overhead="True")]
        got = []
        text = site().hosted_medians(rows, lambda head, body: got.append(body) or "", {})
        self.assertEqual(got, [[["fast", "1", 5, "1.5", "", "", ""], ["slow", "1", 2, "4", "", "", ""]]])
        self.assertIn("2 graphs", text)


class Withdrawn(unittest.TestCase):
    def test_nothing_is_built_from_the_withdrawn_table(self):
        s = site()
        d = s.load_all()
        self.assertTrue(d["results"])  # the file stays
        with_it = s.build(d)
        without = s.build(d | {"results": []})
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


class ComputedOnce(unittest.TestCase):
    def test_references_are_kept_beside_the_graph_and_the_workflow_hands_them_over(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "g.edges")
            g = GRAPHS[True]
            common.write_edges(p, g.n, True, g.edges[:, 0], g.edges[:, 1])
            with open(p + ".sources", "w") as f:
                f.write("3 1 7")
            first = R.of_file(p, "x", ["bfs"])
            with mock.patch.object(R, "reference", side_effect=AssertionError("computed again")):
                self.assertEqual(R.of_file(p, "x", ["bfs"]), first)
                with self.assertRaises(AssertionError):  # another graph under the same name
                    R.of_file(p, "y", ["bfs"])
        with open(os.path.join(ROOT, ".github", "workflows", "bench.yml")) as f:
            jobs = yaml.safe_load(f)["jobs"]
        self.assertIn("references", jobs["group"]["needs"])
        self.assertTrue(any("reference.py --group" in s.get("run", "") for s in jobs["references"]["steps"]))
        self.assertTrue(any((s.get("with") or {}).get("name", "").startswith("references-") for s in jobs["group"]["steps"]))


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
