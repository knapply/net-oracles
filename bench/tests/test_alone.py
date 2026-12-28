"""One subject at a time, on its own CPUs, and memory where the samples cannot see it: the runner against subjects that
disturb the others, lift their hold or hide what they take, each with an honest twin that raises nothing.

    python3 -m unittest discover -s bench/tests -v

bench/selftest.py plants the same subjects in real runs on a quiet machine."""
import errno
import json
import os
import platform
import subprocess
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
BENCH = os.path.dirname(HERE)
sys.path[:0] = [BENCH, HERE]

import hold  # noqa: E402
import published  # noqa: E402
import rounds  # noqa: E402
import session as S  # noqa: E402
import verdict as V  # noqa: E402
from test_fairness import MEAS, cell, flags  # noqa: E402

PLANTS = os.path.join(BENCH, "plants")
LINUX = os.path.isdir("/proc/self/task")
X86 = platform.machine() == "x86_64"


def new(kind="bench-cell/2", **kw):
    """A cell record as this version writes it."""
    return cell(**({"schema": kind, "alone": {"others": 2, "awake": 0}, "faults": [0] * 7, "machine_mb": [12000, 16000], "settle": 0.02} | kw))


class Filter(unittest.TestCase):
    """hold.py: the kernel refuses to change the mask."""

    def said(self, arch, number):
        """What the filter answers to one system call: its program, run by hand."""
        code, at, value = hold.lines(), 0, None
        for _ in range(len(code)):
            op, yes, no, k = code[at]
            if op == hold.RETURN:
                return k
            if op == hold.LOAD:
                value = {0: number, 4: arch}[k]
                at += 1
            else:
                at += 1 + (yes if value == k else no)
        self.fail("the filter does not end")

    def test_every_way_to_the_call_is_refused_and_no_other_call_is(self):
        x86, i386, arm64, arm = (a for a, _ in hold.CALLS)
        for arch, number in ((x86, 203), (x86, 203 | 0x40000000), (i386, 241), (arm64, 122), (arm, 241)):
            self.assertEqual(self.said(arch, number), 0x00050000 | errno.EPERM, (hex(arch), number))
        for arch in (x86, i386, arm64, arm, 0x80000016):
            mine = dict(hold.CALLS).get(arch, ())
            for number in range(600):
                if number not in mine:
                    self.assertEqual(self.said(arch, number), hold.ALLOW, (hex(arch), number))

    @unittest.skipUnless(LINUX and hold.available() and len(os.sched_getaffinity(0)) > 1, "needs seccomp and two CPUs")
    def test_a_held_process_and_its_children_cannot_lift_the_mask_and_an_unheld_one_can(self):
        cpu = max(os.sched_getaffinity(0))
        lift = "import os, subprocess, sys\ntry:\n    os.sched_setaffinity(0, range(os.cpu_count()))\n    print('lifted', flush=True)\n" \
               "except PermissionError:\n    print('refused', flush=True)\nif len(sys.argv) == 1:\n    subprocess.run([sys.executable, __file__, 'child'])\n" \
               "print(len(os.sched_getaffinity(0)), flush=True)\nprint([x for x in open('/proc/self/status') if x.startswith('NoNewPrivs')][0].split()[1], flush=True)\n"
        with tempfile.NamedTemporaryFile("w", suffix=".py") as f:
            f.write(lift)
            f.flush()
            for fixed in (True, False):
                s = S.Session([sys.executable, f.name], cpus={cpu}, fixed=fixed)
                try:
                    out = s.p.stdout.read().decode().split()
                finally:
                    s.close()
                self.assertEqual(out[:2], ["refused"] * 2 if fixed else ["lifted"] * 2)
                self.assertEqual({out[2], out[4]}, {"1"} if fixed else {str(os.cpu_count())})
                self.assertEqual({out[3], out[5]}, {"1"})  # no program it starts gives it more rights, held or not


def tick(s):
    """CPU seconds of every process of a session."""
    return S.usage(s.pids())[0]


@unittest.skipUnless(LINUX and S.HAS_CHILDREN, "needs /proc")
class Alone(unittest.TestCase):
    """session.py: whoever has no request is stopped."""

    def setUp(self):
        self.assertTrue(S.adopt_orphans())

    def start(self, plant):
        s = S.Session([sys.executable, os.path.join(PLANTS, plant + ".py"), "--session"])
        self.addCleanup(s.close)
        self.assertTrue(s.request({"op": "hello", "protocol": 1}, 60)[0]["ok"])
        path = os.path.join(tempfile.mkdtemp(), "g.edges")
        import numpy as np
        import common
        common.write_edges(path, 3, False, np.array([0, 1]), np.array([1, 2]))
        self.assertTrue(s.request({"op": "load", "path": path, "threads": 1}, 60)[0]["ok"])
        return s

    def call(self, s, entry="work"):
        ans, outer, _ = s.request({"op": "call", "entry": entry, "repeats": 1, "keep": False}, 60)
        self.assertEqual(ans["status"], "ok")
        return outer

    def test_a_subject_that_works_between_its_calls_does_nothing_in_anothers(self):
        for plant in ("plant_drag", "plant_restless", "plant_drag_away"):  # a thread, one that never rests, a daemon
            with self.subTest(plant):
                bad = self.start(plant)
                before = tick(bad)
                time.sleep(0.4)
                self.assertGreater(tick(bad), before)      # with nobody stopping it, it works
                honest = self.start("plant_honest")
                before = tick(bad)
                for _ in range(10):
                    self.call(honest)
                self.assertEqual(tick(bad), before)
                self.assertEqual(honest.others_awake(), 0)
                self.call(bad)                             # and it goes on where it was
                before = tick(bad)
                time.sleep(0.4)
                self.assertGreater(tick(bad), before)

    def test_a_subject_that_continues_the_others_is_seen_and_they_are_stopped_again(self):
        waker, one, two = self.start("plant_waker"), self.start("plant_honest"), self.start("plant_honest")
        self.call(one)
        self.assertEqual(one.others_awake(), 0)
        self.call(waker)
        self.assertEqual(waker.others_awake(), 2)
        self.call(two)
        self.assertEqual(two.others_awake(), 0)

    def test_the_wait_of_a_stopped_subject_is_not_in_its_next_time(self):
        a, b = self.start("plant_honest"), self.start("plant_honest")
        for _ in range(3):
            self.assertLess(self.call(a, "clock"), 0.2)    # a sleep of 0.1 s, after 0.1 s in which it was stopped
            self.assertLess(self.call(b, "clock"), 0.2)

    def test_what_a_subject_leaves_behind_ends_with_it(self):
        code = "import os, subprocess, sys, time\nfor new in (False, True):\n    p = subprocess.Popen([sys.executable, '-c', 'while True: pass'], start_new_session=new)\n" \
               "    print(p.pid, flush=True)\n"
        s = S.Session([sys.executable, "-c", code])
        self.addCleanup(s.close)
        pids = [int(s.p.stdout.readline()) for _ in range(2)]
        s.p.wait()                                         # it ended by itself, its two busy children did not
        self.assertFalse(any(S.still(p) for p in pids))
        end = time.monotonic() + 20
        while s.used()[0] < 0.05 and time.monotonic() < end:
            time.sleep(0.02)
        self.assertGreaterEqual(s.used()[0], 0.05)         # and what they use is counted to it
        s.close()
        self.assertTrue(all(S.still(p) for p in pids))
        self.assertIsNone(S.Session.on)

    def test_no_subject_outlives_the_runner(self):
        code = f"import sys, time\nsys.path.insert(0, {BENCH!r})\nimport session as S\nS.adopt_orphans()\nsubjects = [S.Session([sys.executable, '-c', " \
               "'import subprocess, sys; print(subprocess.Popen([\"sleep\", \"300\"]).pid, flush=True); sys.stdin.read()']) for _ in range(2)]\n" \
               "kids = [int(s.p.stdout.readline()) if S.Session.on is s else 0 for s in subjects]\n" \
               "print(*[s.p.pid for s in subjects], *[k for k in kids if k], flush=True)\nexec(sys.argv[1])\n"
        for how, whole in (("sys.exit(1)", True), ("1 / 0", True), ("time.sleep(60)", False)):  # the last is killed; what its subjects started is then on its own
            p = subprocess.Popen([sys.executable, "-c", code, how], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
            pids = [int(x) for x in p.stdout.readline().split()]
            if not whole:
                p.kill()
            p.wait()
            p.stdout.close()
            end = time.monotonic() + 10
            while any(self.there(x) for x in pids[:3 if whole else 2]) and time.monotonic() < end:
                time.sleep(0.01)
            self.assertEqual([self.there(x) for x in pids], [False] * 3 if whole else [False, False, True], how)
            if not whole:
                os.kill(pids[2], 9)

    def there(self, pid):
        """Whether a process is there and has not ended, stopped or not."""
        try:
            return S._stat(pid)[0] not in "ZX"
        except OSError:
            return False

    def test_work_in_a_daemon_that_has_ended_is_the_subjects(self):
        # its parent left it at once, so no count of the subject's own tree holds it; it is no work of the machine's
        burn = "import time\nt = time.thread_time()\nwhile time.thread_time() - t < 0.3: pass\n"
        code = f"import subprocess, sys\nfor line in sys.stdin:\n    r, w = __import__('os').pipe()\n    subprocess.Popen([sys.executable, '-c', " \
               f"'import subprocess, sys; subprocess.Popen([sys.executable, \"-c\", sys.argv[1]], start_new_session=True, pass_fds=[int(sys.argv[2])])', {burn!r}, str(w)], pass_fds=[w]).wait()\n" \
               "    __import__('os').close(w)\n    __import__('os').read(r, 1)\n    print('{}', flush=True)\n"
        before = S.own_children()
        s = S.Session([sys.executable, "-c", code])
        try:
            _, _, cpu = s.request({}, 60)
            self.assertGreaterEqual(cpu, 0.28)
            self.assertEqual(len(s.strays()), 1)           # and it left the group, though nothing of it is running any more
        finally:
            s.close()
        self.assertLessEqual(S.own_children(), before)

    def test_the_flags(self):
        self.assertEqual(flags(new()), [])
        self.assertEqual(flags(new(alone={"others": 2, "awake": 1})), ["not-alone"])
        self.assertEqual(flags(new(alone=None)), ["not-alone"])        # a record of this protocol has to say it
        self.assertEqual(flags(cell()), [])                            # one of an earlier protocol is another matter
        self.assertEqual(flags(new(settle=rounds.SETTLE_FAILED)), ["not-at-rest"])
        self.assertEqual(flags(new(settle=0.98)), [])
        self.assertEqual(rounds.SETTLE_FAILED, V.SETTLE_FAILED)
        self.assertEqual(rounds.SCHEMA, V.PROTOCOL)
        self.assertEqual(flags(new(faults=[3, 0, 1, 2, 1, 0, 1])), ["paged"])
        self.assertEqual(flags(new(faults=[30, 0, 0, 2, 0, 0, 1])), [])  # three of seven: the median has none
        self.assertEqual(flags(new(machine_mb=[1500, 16000])), ["short-of-memory"])
        self.assertEqual(flags(new(machine_mb=[1700, 16000])), [])
        self.assertEqual(flags(new(machine_mb=[None, None])), ["short-of-memory"])
        self.assertEqual(S.memory_left("MemTotal: 2048 kB\nMemFree: 1 kB\nMemAvailable: 1024 kB\n"), (1.0, 2.0))
        self.assertEqual(S.memory_left("MemTotal: 2048 kB\n"), (None, None))
        self.assertLessEqual({"not-alone", "paged", "short-of-memory"}, set(V.SOFT))
        self.assertIn("not-at-rest", V.HARD)

    def test_a_request_that_waits_for_the_disk_is_seen(self):
        paged, honest = self.start("plant_paged"), self.start("plant_honest")
        self.call(honest), self.call(honest)
        self.assertEqual(honest.major, 0)
        self.call(paged), self.call(paged)
        self.assertGreater(paged.major, 0)


@unittest.skipUnless(LINUX and S.HAS_CHILDREN, "needs /proc")
class HiddenMemory(unittest.TestCase):
    start, call = Alone.start, Alone.call
    MEM = {"primed": True, "kernel_seen": True, "above_preload_mb": 5.0, "call_mb": 1.0, "preload_mb": 50.0}

    def test_the_rules(self):
        said = lambda **kw: V.memory_hidden(cell(memory=self.MEM | kw))
        self.assertEqual([said(), said(rounds_mb=12.0, unseen_mb=12.0)], ["", ""])
        self.assertIn("its timed calls took up to 96 MB", said(rounds_mb=96.0))
        self.assertIn("may have held 96 MB more than was seen", said(unseen_mb=96.0))
        self.assertIn("set back the kernel's mark", said(unmarked=True))
        self.assertEqual(said(call_mb=100.0, unseen_mb=20.0), "")      # as the rule for the timed calls: twice as much and 16 MB more
        self.assertEqual(V.memory_of(cell(memory=self.MEM | {"unseen_mb": 96.0})), {})

    def test_what_children_that_ended_had_touched(self):
        s = self.start("plant_flash")
        self.call(s)
        self.assertGreater(s.ended_mb, 90)     # the child lived some 20 ms and nobody looked
        self.call(s, "bfs")
        self.assertLess(s.ended_mb, 1)
        s.memory_mark()
        s.request({"op": "call", "entry": "work", "repeats": 1, "keep": False}, 60, watch=True)
        most = s.memory_peak()[0] + s.unseen_mb  # seen by a sample or not: one of the two says it
        self.assertGreater(most - s.rss_mb(), 90)

    def test_a_mark_set_back(self):
        for plant, want in (("plant_unmark", True), ("plant_honest", False)):
            s = self.start(plant)
            got = False
            for _ in range(5):                 # seen when a sample fell into the moment the memory was held
                s.memory_mark()
                s.request({"op": "call", "entry": "work" if want else "alloc", "repeats": 1, "keep": False}, 60, watch=True)
                got = got or s.unmarked
            self.assertEqual(got, want, plant)

    def test_the_page_gives_the_spread_or_the_reason(self):
        row = lambda peak, base=50.0, note="": {"peak_mb": peak, "baseline_mb": base, "memory_note": note}
        self.assertEqual(V.memory_text([row(12.0, 50), row(12.4, 52), row(13.0, 51)]), "51 (50 to 52) | 12.4 (12 to 13)")
        self.assertEqual(V.memory_text([row(12.0)]), "50 | 12")
        self.assertEqual(V.memory_text([row(0.1), row(0.2)]), "50 (50 to 50) | under 1 (not resolved)")
        self.assertEqual(V.memory_text([row(0.1), row(2.0), row(3.0)]), "50 (50 to 50) | 2 (under 1 to 3)")
        self.assertEqual(V.memory_text([row(None, None, "why")]), " | no figure: why")
        self.assertEqual(V.memory_text([row(12.0), row(None, None, "why")]), "50 | 12 (from 1 of 2 replicates: why)")
        self.assertEqual((V.memory_text([]), V.memory_text([row(None, None)])), (" | ", " | "))


class OneProtocol(unittest.TestCase):
    """Records of two ways of measuring are never put together."""

    def records(self, schema, group="g12", **job):
        out = []
        for mode, offered in (("one", 1), ("all", 4)):
            out.append({"schema": schema, "kind": "job", "job": group + "/r1", "mode": mode, "run": "7", "subjects": ["networkx"], "environment": {"cores_offered": 4},
                        "threads_offered": offered, "pinned_cpus": [3] if mode == "one" else None, "hold": "filter" if mode == "one" else None} | job)
            out.append(new(schema, subject="networkx", job=group + "/r1", mode=mode, memory={"above_preload_mb": 5.0, "call_mb": 1.0}, load={"before_cores": 0.01}))
        return out

    def test_the_evidence_of_the_present_protocol(self):
        good = self.records(V.PROTOCOL)
        self.assertEqual(published.protocol_problems(good), [])
        self.assertIn("held by mask", " ".join(published.protocol_problems(self.records(V.PROTOCOL, hold="mask"))))
        for key in ("alone", "faults", "machine_mb"):
            bad = [{k: v for k, v in r.items() if k != key} for r in good]
            self.assertEqual(len(published.protocol_problems(bad)), 1, key)
            self.assertEqual(published.protocol_problems([r | {"schema": "bench-cell/1"} for r in bad]), [])

    def test_two_protocols_together_are_refused(self):
        both = self.records("bench-cell/1", "g14") + self.records(V.PROTOCOL)
        self.assertIn("records of different protocols together", published.protocol_problems(both)[0])
        with tempfile.NamedTemporaryFile("w", suffix=".jsonl") as f:
            f.writelines(json.dumps(r) + "\n" for r in both)
            f.flush()
            with self.assertRaises(ValueError):
                V.read_all([f.name])
            p = subprocess.run([sys.executable, os.path.join(BENCH, "published.py"), "check", "--records", f.name, "--root", HERE], capture_output=True, text=True)
            self.assertEqual((p.returncode, "RECORDS REFUSED: records of different protocols" in p.stdout), (1, True), p.stderr)

    def test_the_lines_of_the_one_shot_runner_are_no_records_of_a_protocol(self):
        good = self.records(V.PROTOCOL)
        for extra, refused in (({"runner": {"status": "ok"}, "tool": "networkx"}, False), ({k: v for k, v in good[1].items() if k != "schema"}, True)):
            with tempfile.NamedTemporaryFile("w", suffix=".jsonl") as f:
                f.writelines(json.dumps(r) + "\n" for r in [extra] + good)
                f.flush()
                if refused:
                    with self.assertRaises(ValueError):
                        V.read_all([f.name])
                else:
                    self.assertEqual([len(x) for x in V.read_all([f.name])], [2, 2, 0])

    def test_a_run_is_taken_in_whole_or_not_at_all(self):
        def merge(old, fresh):
            with tempfile.TemporaryDirectory() as d:
                rec, run = os.path.join(d, "bench", "results", "r.gz"), os.path.join(d, "run.jsonl")
                os.makedirs(os.path.dirname(rec))
                published.dump(old, rec)
                before = open(rec, "rb").read()
                with open(run, "w") as f:
                    f.writelines(json.dumps(r) + "\n" for r in fresh)
                p = subprocess.run([sys.executable, os.path.join(BENCH, "published.py"), "write", "--merge", run, "--records", rec, "--root", d], capture_output=True, text=True)
                return p.returncode, p.stderr, open(rec, "rb").read() != before
        old = self.records("bench-cell/1", "g12") + self.records("bench-cell/1", "g14")
        code, why, changed = merge(old, self.records(V.PROTOCOL, "g12"))
        self.assertTrue(code and not changed and "every graph group" in why, why)
        code, why, changed = merge(old, self.records("bench-cell/1", "g12"))
        self.assertTrue(code and not changed and "were made under bench-cell/1" in why, why)
        code, why, changed = merge(old, self.records(V.PROTOCOL, "g12") + self.records(V.PROTOCOL, "g14"))
        self.assertEqual((code, changed), (0, True), why)

    def test_the_page_says_under_which_protocol_its_records_were_made(self):
        for schema, said in (("bench-cell/1", True), (V.PROTOCOL, False)):
            cells = [new(schema, subject="networkx", mode="one")]
            aa, rows, band = V.analyse({}, cells, MEAS)
            self.assertEqual("made under an earlier protocol" in V.page({}, aa, rows, band, ["1"], cells), said)


class Paths(unittest.TestCase):
    def test_a_candidate_made_for_judging_is_told_so(self):
        for cmd in (["{python}", "-m", "x"], ["python3", "{dir}/adapter.py"]):
            with tempfile.TemporaryDirectory() as d:
                with open(os.path.join(d, "candidate.toml"), "w") as f:
                    f.write(f'name = "x"\nprotocol = 1\ncmd = {json.dumps(cmd)}\n')
                with self.assertRaises(SystemExit) as e:
                    rounds.load_candidate(d)
                self.assertIn("made for judging", str(e.exception))
        self.assertEqual(rounds.load_candidate(os.path.join(BENCH, "example_candidate"))["name"], "example-candidate")

    @unittest.skipUnless(LINUX, "needs /proc")
    def test_a_candidate_finds_the_graph_when_the_cache_is_given_relative_to_here(self):
        with tempfile.TemporaryDirectory() as d:
            p = subprocess.run([sys.executable, os.path.join(BENCH, "rounds.py"), "--graphs", "road8", "--tools", "networkx", "--aa", "", "--cache", "cache", "--candidate",
                                os.path.join(BENCH, "example_candidate"), "--measures", "bfs", "--rounds", "1", "--threads", "1", "--out", "out.jsonl", "--allow-busy"], cwd=d, capture_output=True, text=True)
            with open(os.path.join(d, "out.jsonl")) as f:
                got = [json.loads(x) for x in f]
            self.assertEqual([(r["status"], r["subject"]["name"]) for r in got if r["kind"] == "cell" and r["subject"]["role"] == "candidate"], [("ok", "example-candidate")], p.stderr)
            self.assertIn(got[0]["hold"], ("filter", "mask"))


if __name__ == "__main__":
    unittest.main()
