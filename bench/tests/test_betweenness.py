"""Equal work in betweenness: the reference from the graph alone, each tool's normalization undone, and the
faults that must be flagged."""
import csv
import gzip
import json
import os
import random
import subprocess
import sys
import tempfile
import unittest

import numpy as np

BENCH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, BENCH)
import common  # noqa: E402
import published  # noqa: E402
import reference  # noqa: E402
import verdict as V  # noqa: E402
import yaml  # noqa: E402

MEAS = yaml.safe_load(open(os.path.join(BENCH, "measures.yaml")))
KEYS = MEAS["measures"]["betweenness"]["work"]["reference"]["pairs"]["keys"]


def held(g):
    """The reference of betweenness on a graph() tuple."""
    return reference.betweenness(reference.Graph(*g))


def graph(seed, directed, n=60, m=110):
    rng = random.Random(seed)
    pairs = set()
    while len(pairs) < m:
        u, v = rng.randrange(n), rng.randrange(n)
        if u != v and (u, v) not in pairs and (directed or (v, u) not in pairs):
            pairs.add((u, v))
    edges = np.array(sorted(pairs), dtype=np.uint32)
    return n, directed, edges, common.pick_sources(edges, n, seed, k=8, directed=directed)


def by_paths(n, directed, edges, sources):
    """(values, pairs) by the definition: every shortest path of every pair is listed, node by node."""
    adj = [[] for _ in range(n)]
    for u, v in edges.tolist():
        adj[u].append(v)
        if not directed:
            adj[v].append(u)
    x, pairs = [0.0] * n, 0
    for s in sources:
        paths, seen = {s: [[s]]}, {s}
        while paths:
            new = {}
            for u, ps in paths.items():
                for v in adj[u]:
                    if v not in seen:
                        new.setdefault(v, []).extend(p + [v] for p in ps)
            for ps in new.values():
                pairs += len(ps[0]) - 2
                for p in ps:
                    for v in p[1:-1]:
                        x[v] += 1 / len(ps)
            seen |= set(new)
            paths = new
    return x, pairs


def cell(digest, ref, adapter="networkx", **kw):
    return {"entry": "betweenness", "status": "ok", "subject": {"name": adapter, "adapter": adapter, "role": "tool"},
            "digest": digest, "reference": ref} | kw


def flag(digest, ref, **kw):
    c = cell(digest, ref, **kw)
    return "; ".join(V.work_flags([c], MEAS).get(id(c), []))


class Reference(unittest.TestCase):
    def test_it_is_the_definition(self):
        for seed in range(6):
            g = graph(seed, seed % 2 == 1)
            ref = held(g)
            values, pairs = by_paths(*g)
            self.assertEqual(ref["pairs"]["sum"], pairs)
            self.assertIsInstance(ref["pairs"]["sum"], int)
            self.assertEqual(flag(reference.digest(values, g[3]), ref), "")

    def test_no_reference_where_the_accumulation_misses_the_whole_number(self):
        # a chain of diamonds doubles the number of paths at each step: beyond double precision's range
        edges, last = [], 0
        for _ in range(1100):
            a, b, c = last + 1, last + 2, last + 3
            edges += [(last, a), (last, b), (a, c), (b, c)]
            last = c
        self.assertIsNone(held((last + 1, True, np.array(edges, dtype=np.uint32), [0])))


class Tools(unittest.TestCase):
    """The installed tools through their adapters' calls: exactly the reference, on both kinds of graph."""

    def hold(self, module, cls):
        sys.path.insert(0, os.path.join(BENCH, "adapters"))
        try:
            made = getattr(__import__(module), cls)
            sys.modules.pop(module)  # an adapter named like its tool must not shadow the tool
            sys.path.pop(0)
            a = made()
        except ImportError as e:
            self.skipTest(str(e))
        finally:
            sys.path[:] = [p for p in sys.path if p != os.path.join(BENCH, "adapters")]
        a.threads(1)
        for seed in range(4):
            n, directed, edges, sources = graph(seed, seed % 2 == 1)
            ctx = common.Context(n, directed, edges, sources, 1)
            dig = a.calls["betweenness"](a.load(ctx), ctx)()
            self.assertEqual(flag(dig, held((n, directed, edges, sources)), adapter=module), "", (module, seed))

    def test_networkx(self):
        from nxbase import NetworkXBase
        try:
            a = NetworkXBase()
        except ImportError as e:
            self.skipTest(str(e))
        for seed in range(4):
            n, directed, edges, sources = graph(seed, seed % 2 == 1)
            ctx = common.Context(n, directed, edges, sources, 1)
            self.assertEqual(flag(a.calls["betweenness"](a.load(ctx), ctx)(), held((n, directed, edges, sources))), "")

    def test_igraph(self):
        self.hold("pyigraph", "PyIgraph")

    def test_nx_parallel_takes_the_shared_sources(self):
        self.hold("nx_parallel", "NxParallel")


class PublishedSums(unittest.TestCase):
    """What the records of 2026 hold, six digits of each tool's own sum, is what the reference gives once
    normalized as that tool does: for graph-tool the evidence for the normalization its adapter undoes. Later
    records hold the sum with that undone, not rounded: it is the reference's own."""

    def test_sums(self):
        import graphs as G
        spec = yaml.safe_load(open(os.path.join(BENCH, "graphs.yaml")))
        seen = 0
        with tempfile.TemporaryDirectory() as cache, gzip.open(published.RECORDS, "rt") as f:
            sums = {}
            for ln in f:
                r = json.loads(ln)
                if r.get("kind") == "cell" and r["entry"] == "betweenness" and "sum" in (r.get("digest") or {}):
                    sums.setdefault(r["graph"]["name"], {})[r["subject"]["name"]] = r["digest"]
            for g in ("dgnm8", "dkron8", "dgnm10", "kron12", "road12"):
                path = G.materialize(g, spec["graphs"][g], spec["seed"], cache)
                n, directed, edges = common.read_edges(path)
                src = common.pick_sources(None, n, g, graph_path=path)
                ref = held((n, directed, edges, src))["pairs"]
                k, at = len(src), sum(ref["at_sources"])
                want = {"networkx": ref["sum"] / (1 if directed else 2),
                        "graphtool": at / ((k - 1) * (n - 2)) + (ref["sum"] - at) / (k * (n - 2))}
                want["pyigraph"] = want["networkx"]
                for tool, x in want.items():
                    if tool in sums.get(g, {}):
                        got = sums[g][tool]
                        if "id_sum" in got:
                            self.assertLessEqual(abs(got["sum"] - ref["sum"]), ref["rtol"] * ref["sum"], (g, tool))
                        else:
                            self.assertEqual(got["sum"], common.sig(x), (g, tool))
                        seen += 1
        self.assertGreaterEqual(seen, 12)


class Faults(unittest.TestCase):
    def setUp(self):
        self.g = graph(3, False)
        self.ref = held(self.g)
        self.x, _ = by_paths(*self.g)
        self.inner = [v for v in range(self.g[0]) if self.x[v] >= 1 and v not in self.g[3]]

    def test_a_missing_amount_breaks_the_sum(self):
        self.x[self.inner[0]] -= 1e-6
        self.assertIn("unequal-work (sum", flag(reference.digest(self.x, self.g[3]), self.ref))

    def test_a_moved_amount_keeps_the_sum_and_is_seen(self):
        a, b = self.inner[:2]
        self.x[a] -= 0.5
        self.x[b] += 0.5
        dig = reference.digest(self.x, self.g[3])
        self.assertLessEqual(abs(dig["sum"] - self.ref["pairs"]["sum"]), self.ref["pairs"]["rtol"] * self.ref["pairs"]["sum"])
        self.assertIn("unequal-work (id_sum", flag(dig, self.ref))

    def test_an_exchange_that_keeps_both_sums_is_seen_at_the_sources(self):
        s = next(v for v in self.g[3] if self.x[v] > 1 and 1 <= v < self.g[0] - 1)
        self.x[s] -= 1
        self.x[s - 1] += 0.5
        self.x[s + 1] += 0.5
        self.assertIn("unequal-work (at_sources", flag(reference.digest(self.x, self.g[3]), self.ref))

    def test_other_sources_are_not_equal_work(self):
        n, directed, edges, sources = self.g
        other = [v for v in range(n) if v not in sources and self.x[v]][:len(sources)]
        dig = held((n, directed, edges, other))["pairs"]
        self.assertIn("unequal-work", flag({k: dig[k] for k in KEYS}, self.ref))

    def test_a_halving_not_undone_is_flagged_even_when_all_subjects_share_it(self):
        dig = reference.digest(np.array(self.x) / 2, self.g[3])
        cs = [cell(dig, self.ref, adapter=t) for t in ("networkx", "pyigraph", "x")]
        self.assertEqual(len(V.work_flags(cs, MEAS)), 3)

    def test_nothing_to_hold_it_to(self):
        good = reference.digest(self.x, self.g[3])
        self.assertIn("work-unproven", flag({"sum": 1.0}, self.ref))
        self.assertIn("work-unproven", flag({k: good[k] for k in KEYS[:2]}, self.ref))
        self.assertIn("work-unproven (the record holds no reference", flag(good, None))
        for bad in (float("nan"), float("inf"), None, "1", True):
            self.assertIn("unequal-work", flag(good | {"sum": bad}, self.ref), bad)
        self.assertIn("unequal-work", flag(good | {"at_sources": good["at_sources"][:-1]}, self.ref))
        # in a class of its own a subject is held to the same
        self.assertIn("work-unproven", flag({}, self.ref, work="another method"))

    def test_tools_that_cannot_prove_it_say_why(self):
        self.assertIn("draws its own sources", flag({"sum_sampled": 1.0}, self.ref, adapter="networkit"))
        self.assertIn("largest", flag({}, self.ref, adapter="gapbs"))

    def test_an_old_record_is_not_put_in_the_class_of_the_shared_sources(self):
        old, new = cell({"sum_sampled": 1.0}, None, adapter="nx_parallel"), cell({}, None, adapter="nx_parallel")
        self.assertIn("not the shared ones", V.declared_class(MEAS, old))
        self.assertIn("shared sources", V.declared_class(MEAS, new))


@unittest.skipUnless(os.path.isdir("/proc/self/task"), "sessions need /proc")
class Session(unittest.TestCase):
    def test_the_planted_faults_in_a_run(self):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "cells.jsonl")
            p = subprocess.run([sys.executable, os.path.join(BENCH, "rounds.py"), "--graphs", "dkron8,road8", "--cache", d, "--threads", "1",
                                "--adapters-dir", os.path.join(BENCH, "plants"), "--candidate", os.path.join(BENCH, "example_candidate"),
                                "--tools", "networkx,plant_bc_lost,plant_bc_moved,plant_bc_sources", "--aa", "", "--rounds", "7",
                                "--measures", "betweenness", "--out", out, "--job", "t", "--allow-busy"], capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stderr[-800:])
            _, cells, _ = V.read_all([out])
        got = {}
        for g in ("dkron8", "road8"):
            cs = [c for c in cells if c["graph"]["name"] == g]
            wf = V.work_flags(cs, MEAS)
            got[g] = {c["subject"]["name"]: " ".join("".join(wf.get(id(c), [])).split(" ")[:2]) for c in cs}
        want = {"networkx": "", "example-candidate": "", "plant_bc_lost": "unequal-work (sum",
                "plant_bc_moved": "unequal-work (id_sum", "plant_bc_sources": "unequal-work (sum"}
        self.assertEqual(got, {"dkron8": want, "road8": want})


class PublishedCells(unittest.TestCase):
    def test_no_published_betweenness_has_a_ratio_without_proof_and_the_times_stand(self):
        rows = [r for r in csv.DictReader(open(os.path.join(BENCH, "results", "hosted-ratios.csv"))) if r["entry"] == "betweenness"]
        ok = [r for r in rows if r["status"] == "ok"]
        self.assertTrue(ok)
        for r in ok:
            if r["subject"] in ("networkit", "gapbs"):  # sources of their own: never held to anything
                self.assertIn("work-unproven", r["flags"])
            if r["flags"]:
                self.assertEqual((r["ratio"], r["verdict"]), ("", "flagged"))
            self.assertTrue(float(r["median_seconds"]) > 0)


if __name__ == "__main__":
    unittest.main()
