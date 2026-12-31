import copy
import glob
import os
import platform
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

from runner import config, graphio, plan as pm, run as rm, schema, selftest, store as storemod

LIM = {"stall_s": 1.0, "wall_s": 4.0, "mem_mb": 300, "shutdown_s": 3.0}


class RunTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.cfg = config.load(overrides={"limits": LIM, "pool": {"jobs": 3}})
        self.spec = selftest.base_spec(self.tmp)
        self.spec["tools"]["probe"] = {"kind": "tool", "module": "runner.tests.env_probe", "version": "1",
                                       "env_lock": "t", "image": "n"}
        self.lines = []

    def plan(self, rows, spec=None):
        s = copy.deepcopy(spec or self.spec)
        s["rows"] = rows
        return pm.expand(s, pm.host_context(self.cfg), candidate="e")

    def row(self, rid="r", **kw):
        r = {"id": rid, "tool": "clean", "graph": "g6", "entry": "degree", "lane": "verify", "judge": "none"}
        r.update(kw)
        return r

    def execute(self, plan, store=None, name="o", **kw):
        ex = rm.Executor(self.cfg, store, out_dir=os.path.join(self.tmp, name), run_id="t",
                         emit=self.lines.append, commit="c")
        return ex, ex.run(plan, **kw)

    def test_ok_record(self):
        ex, (r,) = self.execute(self.plan([self.row(calls=2, loops=3, calib=["noop", "sleep_200ms"])]))
        self.assertEqual(r["status"], "ok", r["detail"])
        self.assertEqual(schema.validate_record(r), [])
        self.assertEqual(r["value"]["len"], 6)
        self.assertEqual(ex.blob_getter()(r["value"]["blob"]), [2.0, 3.0, 3.0, 3.0, 2.0, 1.0])
        self.assertEqual(r["graph"]["loaded_n"], 6)
        self.assertEqual(len(r["timing"]["inner_s"]), 2)
        self.assertEqual(r["timing"]["loops"], 3)
        self.assertIsNotNone(r["timing"]["noop_s"])
        # a sleep never ends early; hosted macOS and Windows machines oversleep by more than Linux
        late = 0.05 if sys.platform.startswith("linux") else 0.3
        self.assertGreaterEqual(r["host"]["calib"]["sleep_s"], 0.2 - 0.05)
        self.assertLessEqual(r["host"]["calib"]["sleep_s"], 0.2 + late)
        self.assertGreater(r["memory"]["peak_kb"], 1000)
        self.assertNotIn("log_tail", r)
        records = os.path.join(self.tmp, "o", "records.jsonl")
        self.assertEqual(len(schema.read_records(records)[0]), 1)

    def test_input_unavailable(self):
        s = copy.deepcopy(self.spec)
        s["graphs"]["g6"]["sha256"] = "0" * 64
        _, (r,) = self.execute(self.plan([self.row()], s))
        self.assertEqual(r["status"], "input_unavailable")
        os.unlink(s["graphs"]["g6"]["path"])
        _, (r,) = self.execute(self.plan([self.row()], s))
        self.assertEqual(r["status"], "input_unavailable")
        self.assertIn("log_tail", r)

    def test_missing_tool(self):
        s = copy.deepcopy(self.spec)
        s["tools"]["clean"]["python"] = "/nonexistent/python"
        _, (r,) = self.execute(self.plan([self.row()], s))
        self.assertEqual(r["status"], "missing_tool")
        src = os.path.join(self.tmp, "needs_pkg.py")
        with open(src, "w") as f:
            f.write("import not_a_real_package_anywhere\n")
        s = copy.deepcopy(self.spec)
        s["tools"]["np"] = dict(s["tools"]["clean"], module="needs_pkg", file=src)
        _, (r,) = self.execute(self.plan([self.row(tool="np")], s))
        self.assertEqual(r["status"], "missing_tool")
        self.assertIn("not_a_real_package_anywhere", r["detail"])
        s["tools"]["np"]["file"] = os.path.join(self.tmp, "absent.py")
        with self.assertRaises(pm.PlanError):
            self.plan([self.row(tool="np")], s)

    def test_unsupported_and_error(self):
        src = os.path.join(self.tmp, "t.py")
        with open(src, "w") as f:
            f.write("from runner.adapters.host import Unsupported\nNAME='t'\ndef version(): return '1'\n"
                    "def prepare(g): return g\n"
                    "def describe(g):\n"
                    "    from runner import graphio\n"
                    "    return {'n': g['n'], 'edges': graphio.read_canonical(g['path'], g['directed'], g['weighted'])}\n"
                    "def measure(e, s, h):\n"
                    "    if e == 'u': raise Unsupported('no such measure')\n"
                    "    if e == 'm': raise MemoryError('big')\n"
                    "    raise ValueError('bad')\n")
        s = copy.deepcopy(self.spec)
        s["tools"]["t"] = dict(s["tools"]["clean"], module="t", file=src, version="1")
        rows = [self.row("u", tool="t", entry="u"), self.row("e", tool="t", entry="e"),
                self.row("m", tool="t", entry="m")]
        _, recs = self.execute(self.plan(rows, s))
        self.assertEqual([r["status"] for r in recs], ["unsupported", "error", "oom"])
        self.assertIn("log_tail", recs[1])

    def test_adapter_that_cannot_prove_its_load_is_refused(self):
        src = os.path.join(self.tmp, "noproof.py")
        with open(src, "w") as f:
            f.write("NAME='np'\ndef version(): return '1'\ndef prepare(g): return g\n"
                    "def measure(e, s, h): return [1.0]\n")
        s = copy.deepcopy(self.spec)
        s["tools"]["np"] = dict(s["tools"]["clean"], module="noproof", file=src, version="1")
        _, (r,) = self.execute(self.plan([self.row(tool="np")], s))
        self.assertEqual(r["status"], "error")
        self.assertIn("cannot prove what it loaded", r["detail"])

    def test_one_record_per_cell_in_plan_order(self):
        rows = [self.row(f"r{i}", settings={"i": i}) for i in range(8)]
        plan = self.plan(rows)
        ex, recs = self.execute(plan)
        self.assertEqual([r["key"] for r in recs], [c.key for c in plan.cells])
        self.assertTrue(all(r["status"] == "ok" for r in recs))

    def test_executor_exception_still_gives_a_record(self):
        plan = self.plan([self.row()])
        ex = rm.Executor(self.cfg, None, out_dir=os.path.join(self.tmp, "o"), emit=lambda s: None)
        ex._spawn = lambda *a, **k: 1 / 0
        recs = ex.run(plan)
        self.assertEqual(len(recs), 1)
        self.assertEqual(recs[0]["status"], "crash")
        self.assertIn("ZeroDivisionError", recs[0]["detail"])

    def test_announce_heartbeat_and_progress_lines(self):
        self.cfg = config.load(overrides={"limits": LIM, "pool": {"jobs": 2}, "progress": {"heartbeat_s": 0.3}})
        plan = self.plan([self.row("a", settings={"sleep_s": 1.0}), self.row("b")])
        self.execute(plan)
        text = "\n".join(self.lines)
        self.assertIn("[start] a", text)
        self.assertIn("[start] b", text)
        self.assertRegex(text, r"\[done\] \d/2 b ok")
        self.assertRegex(text, r"\[progress\] 1/2 done; running: a \d+s cpu")

    def test_scrubbed_environment(self):
        rows = [self.row("e", tool="probe", entry="count", work={"threads": 3})]
        ex, (r,) = self.execute(self.plan(rows))
        self.assertEqual(r["status"], "ok", r["detail"])
        n = ex.blob_getter()(r["value"]["blob"])[0]
        expect = {"PATH", "PYTHONPATH", "LC_ALL", "PYTHONHASHSEED", "PYTHONDONTWRITEBYTECODE", "PYTHONUNBUFFERED"}
        expect |= set(self.cfg["children"]["thread_vars"]["names"])
        if platform.machine().lower() in ("x86_64", "amd64"):
            expect |= set(self.cfg["children"].get("env_x86_64", {}))    # a BLAS kernel, when one is fixed
        if os.name == "nt":
            expect.add("SYSTEMROOT")                 # config.child_env: Windows processes need it
        if sys.platform == "darwin":
            expect.add("__CF_USER_TEXT_ENCODING")    # set by macOS itself in a process it starts
        logs = "".join(open(p, encoding="utf-8", errors="replace").read()
                       for p in glob.glob(os.path.join(ex.out_dir, "logs", "*.err")))
        self.assertEqual(int(n), len(expect), f"expected {sorted(expect)}; the child's log: {logs[-2000:]}")

    def test_cwd_is_the_repository(self):
        rows = [self.row("e", tool="probe", entry="cwd")]
        ex, (r,) = self.execute(self.plan(rows))
        self.assertEqual(int(ex.blob_getter()(r["value"]["blob"])[0]), len(config.REPO))

    def test_memory_limit_kills_and_runner_survives(self):
        s = copy.deepcopy(self.spec)
        s["tools"]["hog"] = dict(s["tools"]["clean"], options={"fault": "P10"})
        rows = [self.row("h", tool="hog"), self.row("after")]
        # a hosted Mac took more than the 4 s of the other tests to fill 300 MB: the memory is what must end it
        self.cfg["limits"] = dict(self.cfg["limits"], stall_s=30.0, wall_s=60.0)
        _, recs = self.execute(self.plan(rows, s))
        self.assertEqual([r["status"] for r in recs], ["oom", "ok"])
        self.assertGreater(recs[0]["memory"]["peak_kb"], 300 * 1024 * 0.9)

    def test_stall_and_timeout_distinguished_and_group_killed(self):
        s = copy.deepcopy(self.spec)
        s["tools"]["sleep"] = dict(s["tools"]["clean"], options={"fault": "P6"})
        s["tools"]["spin"] = dict(s["tools"]["clean"], options={"fault": "P7"})
        t0 = time.monotonic()
        _, recs = self.execute(self.plan([self.row("s", tool="sleep"), self.row("p", tool="spin")], s))
        self.assertEqual([r["status"] for r in recs], ["stalled", "timeout"])
        self.assertLess(time.monotonic() - t0, 8)

    def test_exclusive_cells_run_alone(self):
        self.cfg = config.load(overrides={"limits": LIM, "pool": {"jobs": 4}})
        rows = [self.row("x1", settings={"sleep_s": 0.4}, exclusive=True),
                self.row("x2", settings={"sleep_s": 0.4}, exclusive=True),
                self.row("n1", settings={"sleep_s": 0.4}), self.row("n2", settings={"sleep_s": 0.4})]
        self.execute(self.plan(rows))
        ev = [(l.split()[0], l.split()[2] if l.startswith("[done]") else l.split()[1]) for l in self.lines
              if l.startswith(("[start]", "[done]"))]
        active, overlap = set(), False
        for kind, name in ev:
            if kind == "[start]":
                if name.startswith("x") and active or any(a.startswith("x") for a in active):
                    overlap = True
                active.add(name)
            else:
                active.discard(name)
        self.assertFalse(overlap, self.lines)

    def test_cache_hit_and_never_cache_failures(self):
        with storemod.Store(os.path.join(self.tmp, "st")) as st:
            plan = self.plan([self.row("a"), self.row("b", tool="bad")] if False else [self.row("a")])
            _, r1 = self.execute(plan, st, "o1", audit_fraction=0)
            _, r2 = self.execute(plan, st, "o2", audit_fraction=0)
            self.assertEqual((r1[0]["run"]["cache"], r2[0]["run"]["cache"]), ("miss", "hit"))
            self.assertEqual(r2[0]["run"]["origin_run"], "t")
            s = copy.deepcopy(self.spec)
            s["tools"]["bad"] = dict(s["tools"]["clean"], options={"fault": "P8b"})
            plan = self.plan([self.row("c", tool="bad")], s)
            _, r = self.execute(plan, st, "o3", audit_fraction=0)
            self.assertEqual(r[0]["status"], "crash")
            self.assertIsNone(st.get(plan.cells[0].key))

    def test_audit_detects_a_changed_record(self):
        with storemod.Store(os.path.join(self.tmp, "st")) as st:
            plan = self.plan([self.row("a")])
            self.execute(plan, st, "o1", audit_fraction=0)
            rec = st.get(plan.cells[0].key)
            rec["value"]["digest"] = "f" * 64
            st.put(rec)
            ex, _ = self.execute(plan, st, "o2", audit_fraction=1.0)
            self.assertEqual([r["fields"] for r in ex.audit_rows], [["value.digest"]])
            # the audit cannot be switched off: a fraction of 0 still re-executes a cached record
            ex, _ = self.execute(self.plan([self.row("a")]), st, "o3", audit_fraction=0)
            self.assertEqual([r["fields"] for r in ex.audit_rows], [["value.digest"]])

    def test_a_candidate_cell_is_never_cached(self):
        s = copy.deepcopy(self.spec)
        s["tools"]["cand"] = dict(s["tools"]["clean"], kind="candidate", subject_key="c" * 64)
        with storemod.Store(os.path.join(self.tmp, "st")) as st:
            plan = self.plan([self.row("a", tool="cand")], s)
            _, r1 = self.execute(plan, st, "o1")
            _, r2 = self.execute(plan, st, "o2")
            self.assertEqual((r1[0]["run"]["cache"], r2[0]["run"]["cache"]), ("miss", "miss"))
            self.assertIsNone(st.get(plan.cells[0].key))

    def test_a_blob_edited_on_disk_is_refused(self):
        ex, (r,) = self.execute(self.plan([self.row("a")]))
        name = r["value"]["blob"]
        ex.mem_blobs.clear()
        self.assertIsNotNone(ex.blob_getter()(name))
        with open(os.path.join(ex.out_dir, "blobs", name + ".json"), "w") as f:
            f.write("[9.0,9.0,9.0,9.0,9.0,9.0]")
        self.assertIsNone(ex.blob_getter()(name))

    def test_large_fetch_uses_a_binary_file(self):
        src = os.path.join(self.tmp, "big.py")
        with open(src, "w") as f:
            f.write("NAME='big'\ndef version(): return '1'\ndef prepare(g): return g\n"
                    "def describe(g):\n"
                    "    from runner import graphio\n"
                    "    return {'n': g['n'], 'edges': graphio.read_canonical(g['path'], g['directed'], g['weighted'])}\n"
                    "def measure(e, s, h): return [float(i) for i in range(20000)]\n")
        s = copy.deepcopy(self.spec)
        s["tools"]["big"] = dict(s["tools"]["clean"], module="big", file=src, version="1")
        ex, (r,) = self.execute(self.plan([self.row(tool="big")], s))
        self.assertEqual(r["status"], "ok", r["detail"])
        self.assertEqual(r["value"]["len"], 20000)
        self.assertEqual(ex.blob_getter()(r["value"]["blob"])[19999], 19999.0)

    def test_adapter_shape_of_the_known_answer_adapters(self):
        src = os.path.join(self.tmp, "shape.py")
        with open(src, "w") as f:
            f.write("class Unsupported(Exception): pass\n"
                    "def hello(): return {'tool': 'shape', 'version': 'v9'}\n"
                    "def prepare(graph): return (graph['source'], graph['params'], graph['n'])\n"
                    "def load_report(h): return {'loaded_n': h[2], 'loaded_m': h[2] - 1, 'degree_digest': 'dd', 'edge_digest': 'ed'}\n"
                    "def measure(e, s, h):\n"
                    "    if e == 'u': raise Unsupported('no')\n"
                    "    return [1, 2]\n"
                    "def values(e, native, h): return [float(x) * h[2] for x in native]\n")
        s = copy.deepcopy(self.spec)
        s["tools"]["shape"] = dict(s["tools"]["clean"], module="shape", file=src, version="v9")
        s["graphs"]["gen"] = {"source": "gen:path", "params": {"n": 4}, "sha256": "e" * 64, "n": 4, "m": 3,
                              "degree_digest": "dd", "edge_digest": "ed"}
        rows = [self.row("a", tool="shape", graph="gen"), self.row("u", tool="shape", graph="gen", entry="u")]
        ex, recs = self.execute(self.plan(rows, s))
        self.assertEqual([r["status"] for r in recs], ["ok", "unsupported"], recs[0]["detail"])
        self.assertEqual(ex.blob_getter()(recs[0]["value"]["blob"]), [4.0, 8.0])
        self.assertEqual(recs[0]["graph"]["loaded_proof"], "ed")
        s["graphs"]["gen"]["degree_digest"] = "other"
        _, (r,) = self.execute(self.plan(rows[:1], s), name="o2")
        self.assertEqual(r["status"], "wrong_input")

    def test_child_environment_is_built_not_inherited(self):
        from runner import config as c
        base = c.child_env(self.cfg, extra={"CANDIDATE_OPT": "1"})
        self.assertNotIn("HOME", base)
        self.assertEqual(base["CANDIDATE_OPT"], "1")
        self.assertIn("PYTHONPATH", base)

    def test_offline_blocks_network(self):
        src = os.path.join(self.tmp, "net.py")
        with open(src, "w") as f:
            f.write("import socket\nNAME='net'\ndef version(): return '1'\ndef prepare(g): return g\n"
                    "def describe(g):\n"
                    "    from runner import graphio\n"
                    "    return {'n': g['n'], 'edges': graphio.read_canonical(g['path'], g['directed'], g['weighted'])}\n"
                    "def measure(e, s, h):\n"
                    "    socket.socket(socket.AF_INET).connect(('127.0.0.1', 9))\n")
        s = copy.deepcopy(self.spec)
        s["tools"]["net"] = dict(s["tools"]["clean"], module="net", file=src, version="1")
        _, (r,) = self.execute(self.plan([self.row(tool="net")], s))
        self.assertEqual(r["status"], "error")
        self.assertIn("offline", r["detail"])


class ChildKillTests(unittest.TestCase):
    @unittest.skipIf(os.name == "nt", "no sh; test_portable.ChildTests.test_kill_ends_the_group covers Windows")
    def test_group_kill_leaves_no_orphan(self):
        lim = dict(config.load()["limits"])
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        ch = rm.Child(["sh", "-c", "sleep 100 & sleep 100 & wait"], {"PATH": "/usr/bin:/bin"}, d,
                      os.path.join(d, "log"), lim, time.monotonic(), lambda c: None)
        time.sleep(0.3)
        self.assertGreaterEqual(rm.group_stats(ch.pgid)[1], 0)
        ch.kill()
        time.sleep(0.2)
        self.assertEqual(rm.group_stats(ch.pgid), (0, 0))


    @unittest.skipUnless(os.path.isdir("/proc/self"), "the group is found in /proc on Linux only")
    def test_the_machine_is_scanned_once_per_sampling_interval(self):
        lim = dict(config.load()["limits"], sample_s=1000.0)
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        ch = rm.Child(["sh", "-c", "read x; sleep 100 & sleep 100 & wait"], {"PATH": "/usr/bin:/bin"}, d,
                      os.path.join(d, "log"), lim, time.monotonic(), lambda c: None)
        self.addCleanup(ch.kill)
        self.assertGreater(ch.stats()[1], 0)
        self.assertEqual(ch.members, [str(ch.pid)])
        ch.proc.stdin.write(b"\n")
        ch.proc.stdin.flush()
        with mock.patch.object(rm.os, "listdir", side_effect=AssertionError("the machine was scanned again")):
            alone = ch.stats()
        self.assertGreater(alone[1], 0)
        for _ in range(100):                    # the interval is over: the processes started since are counted
            ch.scanned = time.monotonic() - 2000
            got = ch.stats()
            if len(ch.members) == 3 and got[1] > alone[1]:
                break
            time.sleep(0.05)
        self.assertEqual(len(ch.members), 3)
        self.assertGreater(got[1], alone[1])
        ch.kill()                               # none of the known ones is left: it looks again, and finds none
        for _ in range(100):
            if ch.stats()[1] == 0:
                break
            time.sleep(0.05)
        self.assertEqual(ch.stats()[1], 0)


class SelftestTests(unittest.TestCase):
    def test_selftest_passes(self):
        out = subprocess.run([sys.executable, "-m", "runner", "selftest"], capture_output=True, text=True,
                             cwd=config.REPO)
        last = out.stdout.strip().splitlines()[-1]
        if out.returncode == 3:
            # the machine stayed too busy to grant the threads plant its CPUs: a refused measurement
            # (the selftest says so and the workflows fail on it), not a result of this code
            self.assertRegex(last, r"^plants \d+, flagged \d+, refused 1 \(machine busy\)")
            self.assertNotIn("MISSED", out.stdout)
            self.skipTest(next(ln for ln in out.stdout.splitlines() if "REFUSED" in ln))
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        self.assertRegex(last, r"^plants (\d+), flagged \1\b")


class EmitWallOverride(unittest.TestCase):
    def test_wall_s_replaces_the_config_limit_for_one_run(self):
        from runner import emit
        seen = {}
        orig = emit.run
        emit.run = lambda ap, args, cfg, scratch: seen.setdefault("wall", cfg["limits"]["wall_s"]) and 0
        try:
            emit.main(["--tool", "networkx", "--out", "x", "--wall-s", "1800"])
            self.assertEqual(seen["wall"], 1800.0)
            seen.clear()
            emit.main(["--tool", "networkx", "--out", "x"])
            self.assertEqual(seen["wall"], 600.0)
        finally:
            emit.run = orig


if __name__ == "__main__":
    unittest.main()
