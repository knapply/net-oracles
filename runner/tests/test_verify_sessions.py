"""The session pool of verify's executor: sessions on sized fixtures run at most sized_jobs at
once, on their share of the jobs workers, beside the small corpus; every session runs once and
every cell gets its record."""
import os
import shutil
import tempfile
import threading
import time
import types
import unittest

from runner import config, verify


def cell(graph, i):
    return types.SimpleNamespace(tool={"name": "candidate"}, graph={"id": graph}, key=f"{graph}-{i}")


class Probe(verify.SessionExecutor):
    """run_group replaced by a probe: how many sessions (sized, all) run at once."""

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.lock = threading.Lock()
        self.now = {"sized": 0, "all": 0}
        self.peak = {"sized": 0, "all": 0}
        self.ran = []

    def run_group(self, cells):
        sized = cells[0].graph["id"] in self.sized_graphs
        with self.lock:
            self.ran.append(cells[0].graph["id"])
            for k in ("all",) + (("sized",) if sized else ()):
                self.now[k] += 1
                self.peak[k] = max(self.peak[k], self.now[k])
        time.sleep(0.05)
        with self.lock:
            for k in ("all",) + (("sized",) if sized else ()):
                self.now[k] -= 1
        return {c.key: {"status": "ok"} for c in cells}


class SessionPoolTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def run_plan(self, jobs, sized_jobs, n_small=12, n_sized=9):
        cfg = config.load(overrides={"pool": {"jobs": jobs, "sized_jobs": sized_jobs}})
        ex = Probe(cfg, None, out_dir=os.path.join(self.tmp, f"o{jobs}-{sized_jobs}-{n_small}"), run_id="t",
                   emit=lambda s: None, commit="c")
        ex.sized_graphs = {f"mid{i}" for i in range(n_sized)}
        cells = [cell(f"small{i}", k) for i in range(n_small) for k in range(3)] + \
                [cell(f"mid{i}", k) for i in range(n_sized) for k in range(2)]
        recs = ex.run_cells(cells)
        self.assertEqual(set(recs), {c.key for c in cells})
        self.assertEqual(sorted(ex.ran), sorted({c.graph["id"] for c in cells}))
        return ex.peak

    def test_sized_sessions_are_capped_within_jobs(self):
        peak = self.run_plan(jobs=8, sized_jobs=3)
        self.assertEqual(peak["sized"], 3)
        self.assertLessEqual(peak["all"], 8)
        self.assertGreater(peak["all"], 3)                     # the small corpus runs beside them

    def test_the_cap_leaves_a_worker_for_the_small_corpus(self):
        peak = self.run_plan(jobs=3, sized_jobs=5)
        self.assertEqual(peak["sized"], 2)
        self.assertLessEqual(peak["all"], 3)

    def test_one_job_runs_one_session_at_a_time(self):
        peak = self.run_plan(jobs=1, sized_jobs=3)
        self.assertEqual(peak["all"], 1)

    def test_only_sized_sessions(self):
        peak = self.run_plan(jobs=8, sized_jobs=2, n_small=0)
        self.assertEqual(peak["sized"], 2)

    def test_the_default_cap(self):
        self.assertEqual(config.load()["pool"]["sized_jobs"], "auto")

    def test_auto_is_resolved_in_the_plan(self):
        cfg = config.load(overrides={"pool": {"jobs": 8, "sized_jobs": "auto"}})
        ex = Probe(cfg, None, out_dir=os.path.join(self.tmp, "auto"), run_id="t", emit=lambda s: None, commit="c")
        ex.sized_graphs = {"mid0"}
        ex.run_cells([cell("mid0", 0), cell("small0", 0)])
        self.assertIn(ex.sized_jobs_chosen["sized_jobs"], (1, 2, 3))
        self.assertTrue(ex.sized_jobs_chosen["from"])


class SizedJobsTests(unittest.TestCase):
    """pool.sized_jobs "auto": about 2 GB per sized session once 2.5 GB is kept for the rest of the
    run, from the memory limit of the run's cgroup, 1 to 3; 1 where no limit can be read. A number is
    taken as given."""

    def test_a_number_is_kept(self):
        self.assertEqual(verify.resolve_sized_jobs(3, 7168)["sized_jobs"], 3)
        self.assertEqual(verify.resolve_sized_jobs(1, None)["sized_jobs"], 1)

    def test_anything_else_is_refused(self):
        for bad in ("5", "Auto", 0, -1, True, 2.5, None, [2]):
            with self.assertRaises(ValueError, msg=repr(bad)):
                verify.resolve_sized_jobs(bad, None)
        self.assertEqual(verify.pool_problems({"pool": {"jobs": 2, "sized_jobs": "auto"}}), [])
        self.assertEqual(verify.pool_problems({"pool": {"jobs": 2, "sized_jobs": 3}}), [])
        self.assertIn("pool.sized_jobs", verify.pool_problems({"pool": {"jobs": 2, "sized_jobs": "three"}})[0])
        self.assertIn("pool.sized_jobs", verify.pool_problems({"pool": {"jobs": 2, "sized_jobs": 0}})[0])

    def test_auto(self):
        r = verify.resolve_sized_jobs
        self.assertEqual(r("auto", None)["sized_jobs"], 1)       # nothing readable: the safe value
        self.assertEqual(r("auto", 7168)["sized_jobs"], 2)       # a 7.0 GB container
        self.assertEqual(r("auto", 14000)["sized_jobs"], 3)
        self.assertEqual(r("auto", 6000)["sized_jobs"], 1)
        self.assertEqual(r("auto", 1000)["sized_jobs"], 1)
        self.assertIn("7168 MB", r("auto", 7168)["from"])

    def fake(self, proc, files, meminfo=None):
        root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, root, True)
        with open(os.path.join(root, "cgroup"), "w") as f:
            f.write(proc)
        for rel, text in files.items():
            os.makedirs(os.path.dirname(os.path.join(root, "fs", rel)), exist_ok=True)
            with open(os.path.join(root, "fs", rel), "wb") as f:
                f.write(text.encode() if isinstance(text, str) else text)
        if meminfo is not None:
            with open(os.path.join(root, "meminfo"), "w") as f:
                f.write(meminfo)
        return verify.memory_limit_mb(os.path.join(root, "fs"), os.path.join(root, "cgroup"),
                                      os.path.join(root, "meminfo"))

    def test_cgroup_v2(self):
        self.assertEqual(self.fake("0::/\n", {"memory.max": "7516192768\n"}), 7168)
        self.assertIsNone(self.fake("0::/\n", {"memory.max": "max\n"}))
        self.assertEqual(self.fake("0::/a/b\n", {"memory.max": "max\n", "a/memory.max": "8589934592\n",
                                                  "a/b/memory.max": "max\n"}), 8192)    # the tightest ancestor

    def test_cgroup_v1(self):
        self.assertEqual(self.fake("4:memory:/x\n0::/\n", {"memory/x/memory.limit_in_bytes": "7516192768\n"}), 7168)
        self.assertIsNone(self.fake("4:memory:/x\n", {"memory/x/memory.limit_in_bytes": "9223372036854771712\n"}))

    def test_no_cgroup(self):
        self.assertIsNone(self.fake("", {}))

    def test_unreadable_limits_are_no_limit(self):
        self.assertIsNone(self.fake("0::/\n", {"memory.max": b"\xff\xfe7\n"}))
        self.assertIsNone(self.fake("0::/\n", {"memory.max": "\u0661\u0662\u0663\n"}))   # digits, not ASCII
        self.assertIsNone(self.fake(b"\xff:memory:/\xfe\n".decode("latin-1"), {}))
        self.assertIsNone(self.fake("0::/\n", {}, meminfo="MemTotal: lots kB\n"))

    def test_memtotal_is_a_limit(self):
        self.assertEqual(self.fake("", {}, meminfo="MemFree: 1 kB\nMemTotal:       8388608 kB\n"), 8192)
        self.assertEqual(self.fake("0::/\n", {"memory.max": "7516192768\n"}, meminfo="MemTotal: 16777216 kB\n"),
                         7168)
        self.assertEqual(self.fake("0::/\n", {"memory.max": "max\n"}, meminfo="MemTotal: 4194304 kB\n"), 4096)


if __name__ == "__main__":
    unittest.main()
