"""The platform fallbacks of runner/portable.py, on every platform the runner runs on.

Each fallback is exercised wherever the tests run: the paths a platform takes by default, and the
Windows paths forced on Linux and macOS where they can run there (no O_NOFOLLOW, no select() on
pipes, no os.readv), so a change to a fallback is tested on all three operating systems.
"""
import os
import shutil
import struct
import sys
import tempfile
import time
import unittest
from array import array
from unittest import mock

from runner import config, portable, run as rm, verify
from runner.schema import Status


def can_symlink():
    d = tempfile.mkdtemp()
    try:
        os.symlink(d, os.path.join(d, "l"))
        return True
    except (OSError, NotImplementedError):
        return False
    finally:
        shutil.rmtree(d, True)


# doubles whose bytes hold CR, LF and Ctrl-Z (0x1a): a text-mode read on Windows would change them
AWKWARD = [struct.unpack("<d", bytes(b))[0] for b in (
    [0x0d, 0x0a, 0x1a, 0x0d, 0x0a, 0x1a, 0x0d, 0x3f],
    [0x1a, 0x1a, 0x1a, 0x1a, 0x0a, 0x0a, 0x0d, 0x40],
    [0x0a, 0x0d, 0x0a, 0x0d, 0x1a, 0x00, 0xf0, 0x7f])] + [0.0, -0.0, float("inf")]


def bits(values):
    return [struct.pack("<d", v) for v in values]


class NoNofollow:
    """Forces the path a system without O_NOFOLLOW takes (Windows)."""

    def __enter__(self):
        self.p = mock.patch.object(portable, "O_NOFOLLOW", 0)
        self.p.start()

    def __exit__(self, *a):
        self.p.stop()


class OpenRegularTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def write(self, name, values):
        path = os.path.join(self.tmp, name)
        with open(path, "wb") as f:
            f.write(struct.pack(f"<{len(values)}d", *values))
        return path

    def test_side_file_read_bit_for_bit_both_ways(self):
        path = self.write("v.bin", AWKWARD)
        self.assertEqual(bits(rm.read_side_file(path, len(AWKWARD))), bits(AWKWARD))
        with NoNofollow():
            self.assertEqual(bits(rm.read_side_file(path, len(AWKWARD))), bits(AWKWARD))

    def test_wrong_size_refused_without_nofollow(self):
        path = self.write("v.bin", AWKWARD)
        with NoNofollow():
            with self.assertRaises(rm.CellFail) as cm:
                rm.read_side_file(path, len(AWKWARD) + 1)
        self.assertEqual(cm.exception.status, Status.garbage)
        self.assertIn("expected", cm.exception.detail)

    def test_link_refused_without_nofollow(self):
        if not can_symlink():
            self.skipTest("symbolic links cannot be created here")
        real = self.write("real.bin", [1.0, 2.0])
        link = os.path.join(self.tmp, "link.bin")
        os.symlink(real, link)
        with NoNofollow():
            with self.assertRaises(OSError):
                portable.open_regular(link)
            with self.assertRaises(rm.CellFail) as cm:
                rm.read_side_file(link, 2)
        self.assertIn("unreadable", cm.exception.detail)
        with self.assertRaises(OSError):                       # and the platform's own path
            portable.open_regular(link)

    def test_not_regular_refused_without_nofollow(self):
        d = os.path.join(self.tmp, "dir")
        os.mkdir(d)
        with NoNofollow():
            with self.assertRaises(OSError):
                portable.open_regular(d)
            with self.assertRaises(OSError):
                portable.open_regular(os.path.join(self.tmp, "absent"))

    def test_swapped_file_refused_without_nofollow(self):
        """The file opened must be the file lstat checked: one swapped in between is refused."""
        good = self.write("good.bin", [1.0])
        other = self.write("other.bin", [2.0])
        real_open = os.open

        def swapped(path, flags, *a):
            return real_open(other if path == good else path, flags, *a)
        with NoNofollow(), mock.patch.object(portable.os, "open", swapped):
            with self.assertRaises(OSError) as cm:
                portable.open_regular(good)
        self.assertIn("not the one checked", str(cm.exception))

    def test_read_into_file_fallback(self):
        path = self.write("v.bin", AWKWARD)
        values = array("d", bytes(8 * len(AWKWARD)))
        view = memoryview(values).cast("B")
        fd = os.open(path, os.O_RDONLY | portable.O_BINARY)
        try:
            got = 0
            while got < len(view):
                k = portable.read_into_file(fd, view[got:])
                self.assertGreater(k, 0)
                got += k
            self.assertEqual(portable.read_into_file(fd, view[:1]), 0)     # the end
        finally:
            view.release()
            os.close(fd)
        self.assertEqual(bits(values), bits(AWKWARD))

    def test_create_new_refuses_an_existing_name(self):
        path = self.write("held.f64", [1.0])
        with self.assertRaises(FileExistsError):
            portable.create_new(path)
        fd = portable.create_new(os.path.join(self.tmp, "fresh"))
        os.write(fd, b"\r\n\x1a")
        os.close(fd)
        with open(os.path.join(self.tmp, "fresh"), "rb") as f:
            self.assertEqual(f.read(), b"\r\n\x1a")                # binary on every platform


class ReplaceTests(unittest.TestCase):
    def test_replace_waits_for_a_reader(self):
        """A rename onto a file another thread holds open succeeds once it is closed (Windows refuses
        it while open; POSIX at once)."""
        import threading
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        dst, src = os.path.join(d, "blob.json"), os.path.join(d, "blob.json.tmp")
        with open(dst, "wb") as f:
            f.write(b"old")
        with open(src, "wb") as f:
            f.write(b"new")
        held = open(dst, "rb")
        threading.Timer(0.3, held.close).start()
        portable.replace(src, dst)
        with open(dst, "rb") as f:
            self.assertEqual(f.read(), b"new")
        self.assertFalse(os.path.exists(src))


SPIN = "import time\nt = time.process_time()\nwhile time.process_time() - t < {s}:\n    pass\n"


class ChildTests(unittest.TestCase):
    """CPU time and memory of an adapter's group are measured on every platform, so the stall rule
    tells a busy child from an idle one, and the kill ends the whole group."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def child(self, code, **limits):
        lim = dict(config.load()["limits"], **limits)
        ch = rm.Child([sys.executable, "-c", code], config.child_env(config.load()), self.tmp,
                      os.path.join(self.tmp, "log"), lim, time.monotonic(), lambda c: None)
        self.addCleanup(ch.kill)
        return ch

    def test_cpu_and_memory_of_a_busy_child(self):
        ch = self.child(SPIN.format(s=1.5) + "time.sleep(60)\n")
        time.sleep(2.5)
        ticks, rss = ch.sample()
        self.assertGreaterEqual(ticks / rm.CLK, 0.75, "CPU time of a spinning child")
        self.assertLess(ticks / rm.CLK, 60)
        self.assertGreater(rss, 1000)                          # kB: a Python process holds megabytes
        self.assertLess(rss, 4 << 20)
        self.assertGreaterEqual(ch.peak_kb, rss)

    def test_busy_child_is_not_stalled_and_idle_child_is(self):
        busy = self.child("import sys\nsys.stdin.readline()\n" + SPIN.format(s=30), stall_s=1.0, wall_s=3.0)
        with self.assertRaises(rm.CellFail) as cm:
            busy.rpc({"op": "x"})
        self.assertEqual(cm.exception.status, Status.timeout, cm.exception.detail)
        idle = self.child("import sys, time\nsys.stdin.readline()\ntime.sleep(30)\n", stall_s=1.0, wall_s=10.0)
        with self.assertRaises(rm.CellFail) as cm:
            idle.rpc({"op": "x"})
        self.assertEqual(cm.exception.status, Status.stalled, cm.exception.detail)

    def test_memory_limit(self):
        hog = self.child("import sys, time\nsys.stdin.readline()\nb = bytearray(400 << 20)\n"
                         "for i in range(0, len(b), 4096):\n    b[i] = 1\ntime.sleep(30)\n", mem_mb=200, wall_s=20.0)
        with self.assertRaises(rm.CellFail) as cm:
            hog.rpc({"op": "x"})
        self.assertEqual(cm.exception.status, Status.oom, cm.exception.detail)

    def test_kill_ends_the_group(self):
        code = ("import subprocess, sys, time\n"
                "ps = [subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(100)']) for _ in range(2)]\n"
                "time.sleep(100)\n")
        ch = self.child(code)
        time.sleep(1.0)
        self.assertGreater(rm.group_stats(ch.pgid)[1], 0)
        ch.kill()
        time.sleep(0.5)
        # nothing of the group holds memory any more (an unreaped zombie keeps its CPU ticks on Linux)
        self.assertEqual(rm.group_stats(ch.pgid)[1], 0)

    def echo(self, size, lines=3):
        return ("import itertools, json, sys\n"
                f"for line in itertools.islice(sys.stdin, {lines}):\n"
                f"    sys.stdout.write(json.dumps({{'ok': True, 'pad': 'x' * {size}, 'req': json.loads(line)}}) + '\\n')\n"
                "    sys.stdout.flush()\n")

    def test_reader_thread_path(self):
        """The path of a system where select() takes no pipes (Windows), forced: the same lines, in
        order, long ones included, then the end of the output."""
        with mock.patch.object(portable, "PIPE_SELECT", False):
            ch = self.child(self.echo(3 << 20))
        self.assertIsNotNone(ch._chunks)
        for i in range(3):
            resp, _, _ = ch.rpc({"op": "n", "i": i})
            self.assertEqual(resp["req"]["i"], i)
            self.assertEqual(len(resp["pad"]), 3 << 20)
        with self.assertRaises(rm.CellFail):                  # the child has exited: its output ended
            ch.rpc({"op": "after"})

    def test_platform_read_path(self):
        ch = self.child(self.echo(1 << 20))
        self.assertEqual(ch._chunks is None, portable.PIPE_SELECT)
        resp, _, _ = ch.rpc({"op": "n", "i": 7})
        self.assertEqual(resp["req"]["i"], 7)


class HostTests(unittest.TestCase):
    def test_memory_of_this_process_in_kb(self):
        """kB on every platform (ru_maxrss is bytes on macOS), or None where unreadable; never 0."""
        rss, peak = portable.self_rss_kb(), portable.self_peak_kb()
        if portable.OS in ("linux", "macos", "windows"):
            self.assertIsNotNone(rss)
            self.assertIsNotNone(peak)
        for v in (rss, peak):
            if v is not None:
                self.assertGreater(v, 4 * 1024)                 # a Python interpreter: over 4 MB
                self.assertLess(v, 64 << 20)                    # and under 64 GB
        if rss is not None and peak is not None:
            self.assertGreaterEqual(peak * 1.05 + 1024, rss)

    def test_usable_cpus(self):
        self.assertGreaterEqual(portable.usable_cpus(), 1)


class MemoryLimitTests(unittest.TestCase):
    def test_safe_value_when_nothing_is_readable(self):
        r = verify.resolve_sized_jobs("auto", None)
        self.assertEqual(r["sized_jobs"], portable.SIZED_JOBS_SAFE)
        self.assertEqual(portable.SIZED_JOBS_SAFE, 1)
        self.assertIn("safe value", r["from"])

    def test_every_platform_reads_a_limit(self):
        limit = verify.run_memory_limit_mb()
        self.assertIsNotNone(limit)
        self.assertGreater(limit, 256)
        if portable.OS in ("macos", "windows"):
            self.assertIsNotNone(portable.machine_memory_mb())

    def test_machine_memory_used_only_without_proc(self):
        with mock.patch.object(verify, "memory_limit_mb", return_value=None), \
                mock.patch.object(portable, "machine_memory_mb", return_value=4096):
            with mock.patch.object(portable, "HAS_PROC", False):
                self.assertEqual(verify.run_memory_limit_mb(), 4096)
            with mock.patch.object(portable, "HAS_PROC", True):
                self.assertIsNone(verify.run_memory_limit_mb())


class ReportedTests(unittest.TestCase):
    def test_a_path_on_another_drive_is_shown_as_it_is(self):
        import ntpath
        self.assertEqual(portable.shown(r"D:\repo\runner\x.tsv", r"D:\repo", ntpath), r"runner\x.tsv")
        self.assertEqual(portable.shown(r"C:\tmp\list.tsv", r"D:\repo", ntpath), r"C:\tmp\list.tsv")

    def test_limitations_are_named(self):
        notes = portable.limitations()
        if portable.OS == "linux" and portable.HAS_PROC:
            self.assertEqual(notes, [])
        else:
            self.assertTrue(notes)
        self.assertTrue(all(isinstance(n, str) and n for n in notes))

    def test_executor_prints_them(self):
        lines = []
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        with mock.patch.object(portable, "limitations", return_value=["a check done otherwise"]), \
                mock.patch.object(rm, "_PLATFORM_NOTED", False):
            rm.Executor(config.load(), None, out_dir=d, run_id="t", emit=lines.append, commit="c")
        self.assertIn(f"[platform] {portable.OS}: a check done otherwise", lines)

    def test_memory_method_named(self):
        self.assertNotEqual(portable.MEM_METHOD, "")
        if portable.OS == "linux":
            self.assertEqual(portable.MEM_METHOD, "proc_rss_sampled")

    def test_windows_children_get_systemroot_only_there(self):
        e = config.child_env(config.load())
        self.assertEqual("SYSTEMROOT" in e, os.name == "nt")


if __name__ == "__main__":
    unittest.main()
