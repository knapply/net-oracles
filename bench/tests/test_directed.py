"""Direction handling and the triad census digest of the bench.

    python3 -m unittest discover -s bench/tests -v

Needs numpy and pyyaml; the checks against NetworkX, python-igraph and the harness's definition
oracle are skipped when those are not importable.
"""
import importlib.util
import math
import os
import random
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
BENCH = os.path.dirname(HERE)
ROOT = os.path.dirname(BENCH)
sys.path.insert(0, BENCH)

import common  # noqa: E402
import graphs  # noqa: E402
import oracle  # noqa: E402
import rounds  # noqa: E402
import session  # noqa: E402


def have(mod):
    return importlib.util.find_spec(mod) is not None


def measures():
    import yaml
    with open(os.path.join(BENCH, "measures.yaml")) as f:
        return yaml.safe_load(f)


def random_digraph(n, p, seed):
    rng = random.Random(seed)
    return [(u, v) for u in range(n) for v in range(n) if u != v and rng.random() < p]


# One triple of each MAN type (arcs among nodes 0, 1, 2), from Holland and Leinhardt's figure.
CANONICAL = {
    "003": [], "012": [(0, 1)], "102": [(0, 1), (1, 0)],
    "021D": [(0, 1), (0, 2)], "021U": [(1, 0), (2, 0)], "021C": [(0, 1), (1, 2)],
    "111D": [(0, 1), (1, 0), (2, 1)], "111U": [(0, 1), (1, 0), (1, 2)],
    "030T": [(0, 1), (0, 2), (1, 2)], "030C": [(0, 1), (1, 2), (2, 0)],
    "201": [(0, 1), (1, 0), (0, 2), (2, 0)],
    "120D": [(2, 0), (2, 1), (0, 1), (1, 0)], "120U": [(0, 2), (1, 2), (0, 1), (1, 0)],
    "120C": [(0, 1), (1, 0), (0, 2), (2, 1)],
    "210": [(0, 1), (1, 0), (0, 2), (2, 0), (1, 2)],
    "300": [(0, 1), (1, 0), (0, 2), (2, 0), (1, 2), (2, 1)],
}


class TriadDefinition(unittest.TestCase):
    def test_canonical_triads(self):
        for name, arcs in CANONICAL.items():
            want = [0] * 16
            want[common.MAN.index(name)] = 1
            self.assertEqual(oracle.triad_census_brute(3, arcs or [(0, 0)]), want, name)

    def test_every_pattern_has_a_type_and_relabelling_keeps_it(self):
        import itertools
        for code in range(64):
            arcs = [pair for pair, bit in oracle.BITS.items() if code & bit]
            for perm in itertools.permutations(range(3)):
                moved = sum(oracle.BITS[(perm[a], perm[b])] for a, b in arcs)
                self.assertEqual(oracle.man_type(code), oracle.man_type(moved), (code, perm))
        self.assertEqual(sorted(set(oracle.TYPE_OF_CODE)), list(range(16)))

    def test_counts_sum_to_n_choose_3(self):
        for seed in range(5):
            n = 6 + seed * 5
            c = oracle.triad_census_brute(n, random_digraph(n, 0.2, seed))
            self.assertEqual(sum(c), math.comb(n, 3))

    @unittest.skipUnless(os.path.exists(os.path.join(ROOT, "harness", "oracles", "core_definition_oracle.py")) and have("yaml"),
                         "harness definition oracle not present")
    def test_table_agrees_with_the_harness_definition_oracle(self):
        # the harness has its own `common` module: load the oracle with it, then put the bench's back
        bench_common = sys.modules.pop("common")
        there = [os.path.join(ROOT, "harness"), os.path.join(ROOT, "harness", "oracles")]     # what a script beside it imports
        sys.path[:0] = there
        try:
            spec = importlib.util.spec_from_file_location("core_definition_oracle",
                                                          os.path.join(ROOT, "harness", "oracles", "core_definition_oracle.py"))
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
        finally:
            for d in there:
                sys.path.remove(d)
            sys.modules["common"] = bench_common
        for code in range(64):
            arcs = {pair for pair, bit in oracle.BITS.items() if code & bit}
            self.assertEqual(oracle.man_type(code), mod.classify((0, 1, 2), arcs), code)

    @unittest.skipUnless(have("networkx"), "networkx not installed")
    def test_brute_force_equals_networkx(self):
        import networkx as nx
        for seed in range(8):
            n = 5 + 4 * seed
            arcs = random_digraph(n, 0.05 + 0.06 * seed, seed)
            G = nx.DiGraph()
            G.add_nodes_from(range(n))
            G.add_edges_from(arcs)
            want = nx.triadic_census(G)
            self.assertEqual(oracle.triad_census_brute(n, arcs or [(0, 0)]), [want[k] for k in common.MAN])

    def test_example_candidate_census(self):
        sys.path.insert(0, os.path.join(BENCH, "example_candidate"))
        import candidate
        for seed in range(6):
            n = 4 + 5 * seed
            arcs = random_digraph(n, 0.15, seed)
            adj = [[] for _ in range(n)]
            und = [[] for _ in range(n)]
            for u, v in arcs:
                adj[u].append(v)
                und[u].append(v)
                und[v].append(u)
            self.assertEqual(candidate.triad_census(adj, und), oracle.triad_census_brute(n, arcs or [(0, 0)]))


class CensusDigest(unittest.TestCase):
    def test_man_order_and_hash(self):
        counts = list(range(16))
        d = common.census_digest(counts)
        self.assertEqual(d["census"], counts)
        self.assertEqual(d["triads"], sum(counts))
        self.assertEqual(d, common.census_digest(float(x) for x in counts))  # R sends numbers, Python ints
        self.assertNotEqual(d["census_sha"], common.census_digest(counts[::-1])["census_sha"])
        self.assertEqual(common.MAN[0], "003")
        self.assertEqual(len(common.MAN), 16)

    def test_wrong_length_is_refused(self):
        with self.assertRaises(ValueError):
            common.census_digest([1] * 15)

    def test_census_is_an_exact_check_key(self):
        import verdict
        meas = measures()
        self.assertEqual(meas["measures"]["triad_census"]["work"]["reference"]["census"]["keys"], ["census"])
        self.assertEqual(meas["measures"]["triad_census"]["applies_to"], "directed")
        a = common.census_digest([5] * 16)
        b = common.census_digest([5] * 15 + [6])

        def cell(name, census):
            return {"status": "ok", "entry": "triad_census", "work": "", "subject": {"adapter": name, "name": name},
                    "digest": {"census": census, "triads": sum(census)}, "reference": {"census": {"census": a["census"], "rtol": 0}}}
        good = [cell(t, a["census"]) for t in ("networkx", "pyigraph", "igraph")]
        off = cell("sna", b["census"])
        flags = verdict.work_flags(good + [off], meas)
        self.assertTrue(any(f.startswith("unequal-work") for f in flags[id(off)]))
        self.assertFalse(any(flags[id(c)] for c in good))


class Direction(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="bench-test-")

    def test_directed_generators(self):
        for fam in ("dgnm", "dkron"):
            path = os.path.join(self.tmp, fam + ".edges")
            info = graphs.generate(fam, 8, 1, path)
            n, directed, e = common.read_edges(path)
            self.assertTrue(directed)
            self.assertTrue(info["directed"])
            self.assertEqual(n, 256)
            self.assertFalse((e[:, 0] == e[:, 1]).any())
            self.assertEqual(len({(int(u), int(v)) for u, v in e}), len(e))  # no duplicate arcs
            if fam == "dgnm":
                self.assertEqual(len(e), 8 << 8)  # exactly m arcs
        # reciprocal arcs are kept as two arcs
        path = os.path.join(self.tmp, "dkron.edges")
        _, _, e = common.read_edges(path)
        arcs = {(int(u), int(v)) for u, v in e}
        self.assertTrue(any((v, u) in arcs for u, v in arcs))

    def test_undirected_generators_unchanged(self):
        path = os.path.join(self.tmp, "kron.edges")
        info = graphs.generate("kron", 8, 20261036, path)
        self.assertFalse(info["directed"])
        self.assertFalse(common.read_header(path)[1])

    def test_load_request_and_proof_follow_the_file(self):
        path = os.path.join(self.tmp, "d.edges")
        common.write_edges(path, 4, True, [0, 0, 0, 1], [1, 2, 3, 2])
        p = session.graph_proof(path)
        self.assertTrue(p["directed"])
        self.assertEqual(p["out_sq"], 3 * 3 + 1)
        self.assertIn("out_sq", rounds.proof_keys(p))
        import numpy as np
        rev = common.degree_proof(np.array([[1, 0], [2, 0], [3, 0], [2, 1]]), 4, True)
        self.assertEqual({k: rev[k] for k in ("n", "m", "deg_sq")}, {k: p[k] for k in ("n", "m", "deg_sq")})
        self.assertNotEqual(rev["out_sq"], p["out_sq"])  # a reversed reading is caught
        common.write_edges(path, 4, False, [0, 0, 0, 1], [1, 2, 3, 2])
        q = session.graph_proof(path)
        self.assertFalse(q["directed"])
        self.assertNotIn("out_sq", rounds.proof_keys(q))

    def test_rounds_sends_the_files_flag(self):
        with open(os.path.join(BENCH, "rounds.py")) as f:
            src = f.read()
        self.assertIn('"directed": proof["directed"]', src)
        self.assertNotIn('"directed": False', src)

    def test_directed_only_measures(self):
        meas = measures()
        self.assertFalse(rounds.applies(meas, "triad_census", False))
        self.assertTrue(rounds.applies(meas, "triad_census", True))
        self.assertTrue(rounds.applies(meas, "bfs", False))

    def test_closeness_work_class_names_the_direction(self):
        meas = measures()
        w = meas["measures"]["closeness"]["work"]
        for cls in [w["default"]] + list(w.get("tools", {}).values()):
            self.assertIn("out-arcs", cls)
        import tomllib
        with open(os.path.join(BENCH, "example_candidate", "candidate.toml"), "rb") as f:
            cand = tomllib.load(f)
        self.assertEqual(cand["work"]["closeness"], w["default"])
        self.assertEqual(cand["work"]["triad_census"], meas["measures"]["triad_census"]["work"]["default"])

    def test_directed_sources_have_out_arcs(self):
        path = os.path.join(self.tmp, "dkron8.edges")
        graphs.materialize("dkron8", {"family": "dkron", "scale": 8}, 20261028, self.tmp)
        n, _, e = common.read_edges(path)
        tails = set(int(u) for u in e[:, 0])
        with open(path + ".sources") as f:
            src = [int(x) for x in f.read().split()]
        self.assertEqual(len(src), 16)
        self.assertTrue(all(s in tails for s in src))

    def test_closeness_digest(self):
        d = common.closeness_digest([0.5, 0.0, float("nan"), 0.25], common.Context(4, True, [], [3], 1), "reachable")
        self.assertEqual((d["unreached"], d["unreached_id_sum"]), (2, 3))
        self.assertEqual((d["sum"], d["id_sum"], d["at_sources"], d["form"]), (0.75, 0.75, [0.25], "reachable"))

    def test_unreached_out_definition(self):
        arcs = [(0, 1), (1, 2), (3, 2)]  # 2 has no out-arc
        self.assertEqual(oracle.unreached_out(4, arcs, True), (1, 2))
        self.assertEqual(oracle.unreached_out(5, arcs, False), (1, 4))  # 4 is isolated


@unittest.skipUnless(have("networkx") and have("numpy"), "networkx not installed")
class AdapterDirection(unittest.TestCase):
    """The adapters' closeness follows out-arcs: the nodes reported as reaching nobody are the nodes
    without out-arcs, not those without in-arcs (NetworkX's own default) nor none (direction ignored)."""
    ARCS = [(0, 1), (1, 2), (2, 0), (2, 3), (3, 4), (5, 3)]  # 4: no out-arc; 5: no in-arc

    def ctx(self):
        import numpy as np
        return common.Context(6, True, np.array(self.ARCS, dtype=np.uint32), [0], 1)

    def check(self, cls):
        a = cls()
        c = self.ctx()
        G = a.load(c)
        d = common.digest_of(a.calls["closeness"](G, c))
        self.assertEqual((d["unreached"], d["unreached_id_sum"]), oracle.unreached_out(6, self.ARCS, True))
        self.assertEqual((d["unreached"], d["unreached_id_sum"]), (1, 4))
        t = common.digest_of(a.calls["triad_census"](G, c))
        self.assertEqual(t["census"], oracle.triad_census_brute(6, self.ARCS))

    def test_networkx(self):
        from nxbase import NetworkXBase

        class NX(NetworkXBase):
            tool = "networkx"
        self.check(NX)

    @unittest.skipUnless(have("igraph"), "python-igraph not installed")
    def test_pyigraph(self):
        spec = importlib.util.spec_from_file_location("pyigraph_adapter", os.path.join(BENCH, "adapters", "pyigraph.py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        self.check(mod.PyIgraph)
        a = mod.PyIgraph()
        c = self.ctx()
        self.assertEqual(common.digest_of(a.calls["bfs"](a.load(c), c))["reached"], 5)  # out-arcs from 0: 0 1 2 3 4


if __name__ == "__main__":
    unittest.main()
