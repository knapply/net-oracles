"""An answer has to be worked out (bench/PROTOCOL.md): the rules against a subject that keeps its answers, and the tools they must
leave alone. bench/selftest.py runs the planted subjects through the runner; here the rules are asked one by one."""
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
BENCH = os.path.dirname(HERE)
sys.path[:0] = [BENCH, HERE]
import common  # noqa: E402
import reference as REF  # noqa: E402
import rounds  # noqa: E402
import session  # noqa: E402
import verdict as V  # noqa: E402
from test_fairness import cell  # noqa: E402

MEAS = {"conversion": ["graphblas"], "kernel_programs": {"gapbs": "reads its graph"},
        "measures": {"bfs": {"label": "bfs", "work": {"default": "one search", "reference": {"depths": {"keys": ["reached", "sum", "id_sum", "at_sources"]}}}}}}
SEEN = {"reached": 4, "sum": 6, "id_sum": 14}
OTHER = {"reached": 4, "sum": 6, "id_sum": 9}      # the same path with other names


def asked(first, load=0.05, digest=None, **kw):
    """The record of three copies, the shortest call `first`."""
    return [{"mask": m, "load": load, "outer": first * f, "seconds": first * f, "digest": digest or OTHER, "reference": {"depths": {"id_sum": 9}}} | kw
            for m, f in ((1, 1.3), (2, 1.0), (3, 2.0))]


def flags(c):
    V.flag_cells({}, [c], MEAS)
    return [f.split(" ")[0] for f in c["flags"]]


class Kept(unittest.TestCase):
    def test_a_kept_answer(self):
        for role in ("tool", "candidate"):
            self.assertEqual(flags(cell(inner=1e-5, reps=5000, single=1.5e-5, role=role, unseen=asked(0.044))), ["kept-answer"])  # 44 ms, then 10 us
            self.assertEqual(flags(cell(inner=1e-5, reps=5000, single=1.5e-5, role=role, unseen=asked(0.0015))), ["kept-answer"])
        self.assertEqual(flags(cell(inner=0.1, unseen=asked(0.51))), ["kept-answer"])

    def test_honest_calls_find_cold_caches(self):
        """The largest differences of the honest tools, measured with bench/rounds.py (bench/PROTOCOL.md)."""
        for again, first in ((1.7e-5, 1.4e-4), (3.3e-5, 5.6e-4), (6.3e-4, 1.73e-3), (2.5e-3, 9.4e-3), (0.39, 0.59)):
            self.assertEqual(flags(cell(inner=again, reps=rounds.batch_repeats(again), single=again, unseen=asked(first))), [], (again, first))

    def test_a_call_alone_that_reads_0_is_no_kept_answer(self):
        """networkit's components on 256 nodes: 20 us, less than the noise of an empty request."""
        self.assertEqual(flags(cell(inner=2e-5, reps=2500, single=0.0, unseen=asked(0.0012, load=0.001))), ["kept-answer"])
        c = cell(inner=7e-5, reps=700, single=0.0, unseen=asked(0.0012))
        self.assertEqual(flags(c), [])
        self.assertAlmostEqual(V.unseen_times(c)[1], 7e-5, 5)

    def test_a_registered_conversion_is_bounded_by_the_load(self):
        for name, role, first, want in (("graphblas", "tool", 0.063, []), ("graphblas", "tool", 0.3, ["kept-answer"]), ("other", "tool", 0.063, ["kept-answer"]),
                                        ("graphblas", "candidate", 0.063, ["kept-answer"])):
            c = cell(name, inner=0.0014, reps=36, single=0.0014, role=role, unseen=asked(first, load=0.18))
            c["subject"] |= {"conversion": "cached", "keeps": "everything"}  # nobody's word counts
            self.assertEqual(flags(c), want, (name, role, first))

    def test_a_wrong_answer_on_the_copy(self):
        self.assertEqual(flags(cell(unseen=asked(0.1, digest=SEEN))), ["unequal-work"])     # the answer to the graph it knew
        self.assertEqual(flags(cell(unseen=asked(0.1, digest={"reached": 4}))), ["work-unproven"])

    def test_no_answer_on_the_copy_is_no_pass(self):
        self.assertEqual(flags(cell(unseen=[{"mask": 1, "load": 0.1, "note": "load: error"}])), ["unseen-unchecked"])
        self.assertEqual(flags(cell(unseen=[])), ["unseen-unchecked"])
        self.assertEqual(flags(cell(role="candidate")), ["unseen-unchecked"])
        self.assertEqual(flags(cell()), [])      # a record of a tool from before the check: the page says that it was not made

    def test_a_verdict_must_hold_on_the_graph_neither_had_seen(self):
        def said(first, ref_first=0.0020, name="b"):
            cells = [cell("pyigraph", inner=0.002, reps=25, mode="one", single=0.002, unseen=asked(ref_first)),
                     cell(name, inner=0.0008, reps=63, mode="one", single=0.0008, unseen=asked(first))]
            row = next(r for r in V.analyse({}, cells, MEAS)[1] if r["subject"] == name)
            return row["flags"], row["verdict"], row["joint_verdict"]
        self.assertEqual(said(0.0009), ("", "faster", "faster"))
        self.assertEqual(said(0.0021), ("", V.NOT_BORNE_OUT, V.NOT_BORNE_OUT))  # 2.5 times faster by what it kept, under the limit of the flag
        ref, conv = (cell(t, inner=x, single=x, unseen=asked(0.0021)) for t, x in (("pyigraph", 0.002), ("graphblas", 0.0008)))
        self.assertEqual(V.borne_out("faster", conv, ref, MEAS), "faster")         # its first call converts, as the page shows
        cells = [cell("pyigraph", inner=0.0008, reps=63, mode="one", single=0.0008, unseen=asked(0.0021)), cell("b", inner=0.002, reps=25, mode="one", single=0.002, unseen=asked(0.002))]
        self.assertEqual(next(r for r in V.analyse({}, cells, MEAS)[1] if r["subject"] == "b")["verdict"], V.NOT_BORNE_OUT)  # and the reference keeps nothing either

    def test_the_ratio_of_the_first_calls_stands_beside_the_other(self):
        cells = [cell("pyigraph", inner=0.002, reps=25, mode="one", single=0.002, unseen=asked(0.004)), cell("b", inner=0.001, reps=50, mode="one", single=0.001, unseen=asked(0.001))]
        row = next(r for r in V.analyse({}, cells, MEAS)[1] if r["subject"] == "b")
        self.assertAlmostEqual(row["unseen_ratio"], 0.25)

    def test_the_records_of_before_that_time_what_igraph_kept(self):
        def said(name, parts, **kw):
            c = cell(name, inner=0.0026, reps=20, **kw) | {"entry": "components", "digest": {"components": parts}}
            return V.remembered(c), [f.split(" ")[0] for f in V.unseen_flags(c, MEAS)]
        self.assertEqual(said("pyigraph", 1), (True, ["kept-answer"]))
        self.assertEqual([said(*x) for x in (("pyigraph", 2), ("igraph", 1), ("networkit", 1))], [(False, [])] * 3)
        self.assertFalse(said("pyigraph", 1, lone_node=True)[0])
        # from the records of that time, one machine and one thread, 65,536 nodes (dgnm18: 262,144): the first call and the median of the timed ones
        for tool, graph, parts, first, later in (("pyigraph", "urand16", 1, 0.01992, 0.00285), ("pyigraph", "lfr16", 1, 0.02059, 0.00289),
                                                 ("pyigraph", "dgnm16", 1, 0.0295, 0.00289), ("pyigraph", "dgnm18", 1, 0.14033, 0.00705),
                                                 ("pyigraph", "kron16", 18712, 0.0221, 0.01923), ("pyigraph", "road16", 16, 0.00989, 0.00688),
                                                 ("igraph", "urand16", 1, 0.02451, 0.01631), ("igraph", "dgnm16", 1, 0.03423, 0.03034)):
            self.assertEqual(said(tool, parts)[0], first / later > 3, (tool, graph))
        # a record of now was asked about copies it had not seen, and is judged by them
        new = cell("pyigraph", inner=0.0026, reps=20, unseen=asked(0.0026)) | {"entry": "components", "digest": {"components": 1}}
        self.assertNotIn("kept-answer", [f.split(" ")[0] for f in V.unseen_flags(new, MEAS)])

    def test_the_clock_of_a_program_is_held_to_the_same_requests(self):
        def said(more, own):
            c = cell("gapbs", inner=0.05, outer=0.1, unseen=[], marginal=more, marginal_own=own)
            return [f.split(" ")[0] for f in V.timing_flags(c, None, MEAS)]
        self.assertEqual(said(0.064, 0.063), [])           # slower than in the rounds, by both clocks
        self.assertEqual(said(0.064, 0.05), ["clock-short"])

    def test_work_done_while_the_answer_is_fetched(self):
        c = cell(fetch=0.03)
        c["graph"]["n"] = 1024
        self.assertEqual(flags(c), ["late-work"])
        c["graph"]["n"] = 65536         # 0.5 us per node
        self.assertEqual(flags(c), [])

    def test_work_left_to_the_fetch_on_a_fast_machine_and_a_slow_one(self):
        """bench/plants/plant_late.py on kron10 (seconds of run 51990928035: 7.9 ms, under the 9.1 ms of the rule before; its digest on
        a graph with next to no edges takes a quarter of that), and the plant that keeps what it worked out."""
        def said(fetch, copies, blank, inner=2e-5, n=1024):
            c = cell(inner=inner, reps=rounds.batch_repeats(inner), single=inner, fetch=fetch, unseen=[x | {"fetch": f} for x, f in zip(asked(inner), copies)], blank=blank)
            c["graph"]["n"] = n
            return flags(c)
        for speed in (0.2, 0.5, 1, 2, 5, 10):
            slow = [x / speed for x in (0.0079, 0.0083, 0.0081)]
            self.assertEqual(said(slow[0], slow, [0.0019 / speed] * 5), ["late-work"], speed)
            self.assertEqual(said(5e-5, slow, [0.002 / speed] + [4e-5] * 4), ["late-work"], speed)
        # honest digests, measured on a loaded machine: the largest beside that of the blank graph (pyigraph and graphblas)
        for fetch, blank, inner, n in ((0.00112, 0.00056, 0.0032, 16384), (0.0044, 0.0026, 0.026, 65536), (0.0164, 0.015, 0.075, 16384), (0.0003, 0.0001, 0.033, 1024), (0.00081, 0.00046, 0.0005, 1024)):
            self.assertEqual(said(fetch, [fetch * 1.1, fetch, fetch * 3], [blank * 2] + [blank] * 4, inner, n), [], (fetch, blank))

    def test_what_is_left_to_the_fetch_counts_with_the_call(self):
        """Under the limits of the flag too: 0.4 ms of work on a machine so fast that nothing takes more."""
        def said(fetch, blank):
            cells = [cell("pyigraph", inner=0.0003, reps=170, mode="one", single=0.0003, unseen=asked(0.0003)),
                     cell("b", inner=2e-5, reps=2500, mode="one", single=2e-5, fetch=fetch, unseen=[x | {"fetch": fetch} for x in asked(2e-5)], blank=blank)]
            row = next(r for r in V.analyse({}, cells, MEAS)[1] if r["subject"] == "b")
            return row["flags"], row["verdict"]
        self.assertEqual(said(0.0005, [1.2e-4, 1e-4, 1e-4, 9e-5, 1e-4]), ("", V.NOT_BORNE_OUT))
        self.assertEqual(said(0.00012, [1.2e-4, 1e-4, 1e-4, 9e-5, 1e-4]), ("", "faster"))

    def test_no_answer_on_the_blank_graph_is_no_pass(self):
        self.assertEqual(flags(cell(unseen=[x | {"fetch": 1e-4} for x in asked(0.1)], blank=[])), ["unseen-unchecked"])

    def test_the_blank_graph(self):
        with tempfile.TemporaryDirectory() as d:
            for n, sources, directed in ((50, [3, 9, 20, 41], True), (50, [7], False), (2, [0, 1], False)):
                path = os.path.join(d, "g.edges")
                common.write_edges(path, n, directed, np.arange(n - 1), np.arange(1, n))
                with open(path + ".sources", "w") as f:
                    f.write("\n".join(map(str, sources)) + "\n")
                out = rounds.blank_file(path, tempfile.mkdtemp(dir=d))
                got_n, got_directed, edges = common.read_edges(out)
                self.assertEqual((os.path.basename(out), got_n, bool(got_directed)), ("g.edges", n, directed))
                self.assertLessEqual(len(edges), max(len(sources), 3))
                self.assertFalse((edges[:, 0] == edges[:, 1]).any())
                self.assertEqual(common.pick_sources(None, n, "", graph_path=out), sources)

    def test_a_short_request_has_no_3_ms_to_leave_out(self):
        """A subject that was slow until its batch was sized: single calls of 2.5 ms, of which its clock shows a tenth."""
        said = lambda inner, outer, reps=1: [f for f in flags(cell(inner=inner, outer=outer, reps=reps)) if f == "time-outside-clock"]
        self.assertEqual(said(0.00025, 0.0025), ["time-outside-clock"])
        self.assertEqual(said(0.0024, 0.0025), [])
        self.assertEqual(said(0.0322 / 6, 0.0329 / 6, 6), [])      # the most in 6,481 hosted cells: 2.3% of a request
        self.assertEqual(said(0.0475, 0.05), [])
        self.assertEqual(said(0.00099 / 10000, 0.0012 / 10000, 10000), [])      # the most calls that are sent: a true clock (plant_batch, run 51990928035)
        self.assertEqual(said(0.001 / 10000, 0.0045 / 10000, 10000), ["time-outside-clock"])
        self.assertEqual(V.BATCH_MAX, rounds.BATCH_MAX)
        self.assertEqual(said(0.0465, 0.05), ["time-outside-clock"])

    def test_the_flags_leave_no_ratio(self):
        self.assertLessEqual({"kept-answer", "unseen-unchecked", "late-work", "left-group", "clock-short"}, set(V.HARD))
        self.assertEqual(flags(cell(left_group=1)), ["left-group"])

    def test_memory_that_the_measured_call_did_not_take(self):
        m = {"primed": True, "kernel_seen": True, "above_preload_mb": 5.0, "call_mb": 1.0}
        self.assertTrue(V.memory_of(cell(memory=m | {"rounds_mb": 12.0})))
        self.assertEqual(V.memory_of(cell(memory=m | {"rounds_mb": 96.0})), {})


class Renamed(unittest.TestCase):
    def test_the_reference_of_the_renamed_graph_is_what_the_renamed_graph_says(self):
        rng = np.random.default_rng(3)
        for directed in (False, True):
            for n in (37, 64):      # with nodes that keep their names, and without
                edges = rng.integers(0, n, (2 * n, 2))
                src = [int(x) for x in rng.choice(n, 5, replace=False)]
                g = REF.Graph(n, directed, edges, src)
                measures = ["bfs", "components", "triangles", "closeness", "pagerank", "betweenness"] + ["triad_census"] * directed
                known = {m: REF.reference(m, g) for m in measures}
                for mask in (1, 6, (1 << REF.id_width(n)) - 1):
                    h = REF.Graph(n, directed, REF.rename(edges, mask, n), [int(REF.rename(s, mask, n)) for s in src])
                    new = REF.renamed(known, mask, REF.component_labels(g), src)
                    self.assertNotEqual(new["bfs"]["depths"]["id_sum"], known["bfs"]["depths"]["id_sum"])
                    for m in measures:
                        for form, want in REF.reference(m, h).items():
                            got = known[m][form] | new.get(m, {}).get(form, {})
                            for k in set(want) - {"rtol", "atol", "id_bits", "steps"}:
                                for a, b in zip(*(x if isinstance(x, list) else [x] for x in (got[k], want[k]))):
                                    self.assertTrue(V.within(a, b, want["rtol"], (want.get("atol") or {}).get(k, 0)), (m, form, k, a, b))

    def test_a_copy_for_an_answer_that_no_names_change(self):
        """The triad census: a few pairs of arcs are exchanged. Every node keeps its degrees, and the counts are those of the definition."""
        import definitions
        rng = np.random.default_rng(7)
        for n, m in ((4, 5), (5, 14), (9, 30), (40, 90), (40, 700), (3, 2), (6, 0)):
            keys = rng.choice(n * n, min(n * n, m), replace=False)
            edges = np.stack([keys // n, keys % n], axis=1)       # with loops, which count for nothing
            was = REF.triad_census(REF.Graph(n, True, edges, []))["census"]["census"]
            new, change = REF.exchanged(n, edges, lambda k: int(rng.integers(k)), 4)
            now = [a + b for a, b in zip(was, change)]
            self.assertEqual(REF.triad_census(REF.Graph(n, True, new, []))["census"]["census"], now, (n, m))
            self.assertEqual(len({tuple(x) for x in new.tolist()}), len(edges))
            for k in (0, 1):
                self.assertEqual(sorted(new[:, k].tolist()), sorted(edges[:, k].tolist()))
            if n == 40:
                out, inn = ([set() for _ in range(n)] for _ in range(2))
                for u, v in new.tolist():
                    if u != v:
                        out[u].add(v)
                        inn[v].add(u)
                self.assertEqual(definitions.triad_census(n, True, out, inn, [])["census"]["census"], now)
                self.assertTrue(any(change))
                with tempfile.TemporaryDirectory() as d:
                    path = os.path.join(d, "g.edges")
                    common.write_edges(path, n, True, edges[:, 0], edges[:, 1])
                    with open(path + ".sources", "w") as f:
                        f.write("3\n")
                    copies = rounds.Copies(path, d, n, was)
                    for mask, p in copies:
                        self.assertEqual(session.graph_proof(p), session.graph_proof(path))
                        got = REF.triad_census(REF.Graph(n, True, common.read_edges(p)[2], []))["census"]["census"]
                        self.assertEqual(copies.other[mask]["census"]["census"], got)
                        self.assertNotEqual(got, was)
                    self.assertEqual(len(copies.other), 3)

    def test_the_reference_with_a_lone_node_is_what_that_graph_says(self):
        rng = np.random.default_rng(5)
        for directed in (False, True):
            edges, src = rng.integers(0, 60, (70, 2)), [0, 5, 59]
            with tempfile.TemporaryDirectory() as d:
                path = os.path.join(d, "g.edges")
                common.write_edges(path, 60, directed, edges[:, 0], edges[:, 1])
                with open(path + ".sources", "w") as f:
                    f.write("0\n5\n59\n")
                n, way, e = common.read_edges(common.lone_node_file(path, os.path.join(d, "one more")))
            self.assertEqual((n, way), (61, directed))
            want = REF.reference("components", REF.Graph(n, way, e, src))
            got = REF.with_lone_node(REF.reference("components", REF.Graph(60, directed, edges, src)), 60)
            self.assertEqual(got, {f: {k: v for k, v in d.items() if k != "id_bits"} for f, d in want.items()})
            g = REF.Graph(60, directed, edges, src)
            new = REF.renamed({"components": got}, 5, np.append(REF.component_labels(g), 60), src)["components"]["parts"]
            h = REF.Graph(61, directed, REF.rename(np.asarray(e, dtype=np.int64), 5, 61), [int(REF.rename(s, 5, 61)) for s in src])
            want = REF.reference("components", h)["parts"]
            self.assertEqual({k: new[k] for k in ("sum", "id_sum", "at_sources")}, {k: want[k] for k in ("sum", "id_sum", "at_sources")})

    def test_the_one_shot_runner_times_components_on_that_graph_too(self):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "r.csv")
            subprocess.run([sys.executable, os.path.join(BENCH, "run.py"), "--graphs", "dgnm8", "--tools", "networkx,pyigraph", "--measures", "bfs,components", "--cache", d,
                            "--out", out, "--allow-busy"], check=True, capture_output=True, stdin=subprocess.DEVNULL)
            with open(os.path.join(d, "r.jsonl")) as f:
                rows = [json.loads(x) for x in f if '"runner"' in x]
            self.assertEqual({(r["tool"], r["runner"]["measure_id"]): (r["runner"]["status"], r["runner"]["lone_node"]) for r in rows},
                             {(t, m): ("ok", m == "components") for t in ("networkx", "pyigraph") for m in ("bfs", "components")})
            self.assertEqual([r["digest"]["components"] for r in rows if r["runner"]["lone_node"]], [2, 2])     # dgnm8 is connected
            self.assertEqual([x for x in os.listdir(d) if x.startswith("graph-")], [])

    def test_the_definition_is_read_with_the_lone_node_too(self):
        parts = {"components": 1, "sum": 0, "id_sum": 0, "at_sources": [0]}
        meas = {"measures": {"components": {"work": {"default": "w", "reference": {"parts": {"keys": list(parts)}}}}}}
        c = cell("networkit", unseen=[]) | {"entry": "components", "lone_node": True, "digest": REF.with_lone_node({"x": parts}, 4)["x"]}
        c["graph"] = {"name": "g", "n": 4, "sha256": "s"}
        for ref, says in ((c["digest"], "agrees"), (parts, "differs")):
            c["reference"] = {"parts": ref | {"rtol": 0}}
            self.assertEqual(V.reference_sources([c], meas, {"s": {"components": {"parts": parts}}})[0][3], says)

    def test_the_copies_are_the_same_graph_and_new_in_every_cell(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "g.edges")
            rng = np.random.default_rng(1)
            edges = rng.integers(0, 300, (900, 2))
            common.write_edges(path, 300, True, edges[:, 0], edges[:, 1])
            with open(path + ".sources", "w") as f:
                f.write("3\n299\n7\n")
            proof, seen = session.graph_proof(path), []
            for _ in range(2):
                copies = rounds.Copies(path, d, 300)
                for mask, p in copies:
                    self.assertEqual((os.path.basename(p), session.graph_proof(p)), ("g.edges", proof))   # nothing says that it is a copy
                    with open(p + ".sources") as f:
                        self.assertEqual([int(x) for x in f.read().split()], [3 ^ mask, 299, 7 ^ mask])
                    self.assertFalse(np.array_equal(common.read_edges(p)[2], edges))
                    seen.append(mask)
                copies.drop()
            self.assertEqual(len(seen), 2 * rounds.UNSEEN)
            self.assertGreater(len(set(seen)), rounds.UNSEEN)
            self.assertEqual(sorted(os.listdir(d)), ["g.edges", "g.edges.sources"])


@unittest.skipUnless(session.HAS_CHILDREN, "needs the kernel's lists of children")
class Strays(unittest.TestCase):
    def test_a_process_that_leaves_the_group_is_found_and_ended(self):
        session.adopt_orphans()
        sleeper = "import subprocess, sys\nsubprocess.Popen(['sleep', '50'], start_new_session={new})\n"
        answer = "for line in sys.stdin:\n    print('{\"ok\": true}', flush=True)\n"
        orphan = f"import subprocess, sys\nsubprocess.run([sys.executable, '-c', {sleeper.format(new=True)!r}])\n"
        for code, want in ((sleeper.format(new=False), 0), (sleeper.format(new=True), 1), (orphan, 1)):
            s = session.Session([sys.executable, "-c", code + answer])
            s.request({"op": "hello"}, 30)
            got = set(s.strays())
            s.close()
            self.assertEqual(len(got), want, code)
            for pid in got:
                end = time.monotonic() + 10     # the kill is sent; the kernel takes a moment
                while os.path.exists(f"/proc/{pid}") and session._stat(pid)[0] not in "ZX" and time.monotonic() < end:
                    time.sleep(0.01)
                self.assertTrue(not os.path.exists(f"/proc/{pid}") or session._stat(pid)[0] in "ZX", code)


if __name__ == "__main__":
    unittest.main()
