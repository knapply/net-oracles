"""Large value vectors: the executor's memory of them and the protocol line that carries them.

- a vector held by the executor (mem_blobs) reads back bit for bit: NaN (its payload
  included), both infinities, -0.0, subnormals and the extremes, and the store is compact;
- a vector over HOLD_VALUES is held on disk, not in memory, reads back bit for bit, and a held
  file that changed (a byte, its length, a link in its place, gone) is a missing blob; a verify run
  that holds every vector on disk judges exactly as one that holds them all in memory;
- anything that is not a double, or an integer a double does not hold exactly, is refused by
  name, never converted;
- the canonical text and digest of a vector, written in pieces, are the one-shot text's;
- a response line just over the old 256 MiB limit is read, in time, and without the stall
  rule firing while the runner itself reads it;
- a line over the limit, a partial line followed by silence, and a side file at a path the
  runner did not offer each fail with a named reason.
"""
import gzip
import glob
import hashlib
import json
import math
import os
import shutil
import struct
import sys
import tempfile
import textwrap
import time
import unittest

from runner import cells, config, run as rm, schema, verify
from runner.schema import Status

NAN_PAYLOAD = struct.unpack("<d", struct.pack("<Q", 0x7FF8_0000_0000_0123))[0]
NEG_NAN = struct.unpack("<d", struct.pack("<Q", 0xFFF8_0000_0000_0000))[0]
EDGE = [0.0, -0.0, 1.0, -1.0, 0.1, float("nan"), NAN_PAYLOAD, NEG_NAN, float("inf"), float("-inf"),
        5e-324, -5e-324, 2.225073858507201e-308, 2.2250738585072014e-308, 1.7976931348623157e308,
        -1.7976931348623157e308, 2.0 ** 53, 1e-310, 3.7500000000000003e-05]


def can_symlink():
    """Whether this process may create symbolic links (Windows needs a privilege or developer mode)."""
    import tempfile
    d = tempfile.mkdtemp()
    try:
        os.symlink(d, os.path.join(d, "l"))
        return True
    except (OSError, NotImplementedError):
        return False
    finally:
        import shutil
        shutil.rmtree(d, True)


def symlink_or_skip(test, target, path):
    if not can_symlink():
        test.skipTest("symbolic links cannot be created here")
    os.symlink(target, path)


def bits(values):
    return [struct.pack("<d", v) for v in values]


def one_shot_text(values):
    """The canonical text as it was written before it was written in pieces."""
    return json.dumps([float(v) for v in values], separators=(",", ":"), allow_nan=True)


class Tmp(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)


class MemBlobTests(Tmp):
    def executor(self):
        return rm.Executor(config.load(), None, out_dir=os.path.join(self.tmp, "o"), run_id="t",
                           emit=lambda s: None, commit="c")

    def test_round_trip_is_bit_exact(self):
        ex = self.executor()
        name = ex.keep_blob(list(EDGE))
        got = ex.blob_getter()(name)
        self.assertIsInstance(got, list)
        self.assertEqual(bits(got), bits(EDGE))
        got[0] = 99.0                                          # the caller's copy, not the store
        self.assertEqual(bits(ex.blob_getter()(name)), bits(EDGE))

    def test_store_is_compact(self):
        ex = self.executor()
        name = ex.keep_blob([float(i) for i in range(1000)])
        held = ex.mem_blobs[name]
        self.assertEqual(held.typecode, "d")
        self.assertEqual(held.itemsize * len(held), 8000)

    def test_written_blob_round_trips_and_names_itself(self):
        ex = self.executor()
        name = schema.values_digest(EDGE)
        self.assertEqual(ex._blob(list(EDGE), name), name)
        self.assertEqual(bits(ex.blob_getter()(name)), bits(EDGE))
        ex.mem_blobs.clear()                                   # from disk: NaN payloads are not text
        back = ex.blob_getter()(name)
        self.assertEqual([math.isnan(v) for v in back], [math.isnan(v) for v in EDGE])
        self.assertEqual([b for v, b in zip(EDGE, bits(back)) if v == v], [b for v, b in zip(EDGE, bits(EDGE)) if v == v])

    def test_ints_held_exactly_or_refused(self):
        ex = self.executor()
        name = ex.keep_blob([3, 2 ** 53, -7])
        self.assertEqual(bits(ex.blob_getter()(name)), bits([3.0, 2.0 ** 53, -7.0]))
        for bad, what in (([2 ** 53 + 1], "index 0"), ([True], "index 0"),
                          (["1.0"], "index 0"), ([1.0, 2.0, 10 ** 400], "index 2")):
            with self.assertRaises(TypeError) as cm:
                ex.keep_blob(bad)
            self.assertIn(what, str(cm.exception))
        # None is no value (NA, runner/cells.py): held as its own bits, never as a number or a plain NaN
        got = ex.blob_getter()(ex.keep_blob([1.0, None]))
        self.assertEqual(bits(got), bits([1.0, cells.NA]))
        self.assertNotEqual(ex.keep_blob([1.0, None]), ex.keep_blob([1.0, float("nan")]))

    def test_empty_vector(self):
        ex = self.executor()
        name = ex.keep_blob([])
        self.assertEqual(ex.blob_getter()(name), [])


class HeldOnDiskTests(Tmp):
    def executor(self):
        return rm.Executor(config.load(), None, out_dir=os.path.join(self.tmp, "o"), run_id="t",
                           emit=lambda s: None, commit="c")

    def long_vector(self):
        return [EDGE[i % len(EDGE)] for i in range(rm.HOLD_VALUES + 1)]

    def test_long_vector_is_held_on_disk_bit_exact(self):
        ex = self.executor()
        vals = self.long_vector()
        name = ex.keep_blob(vals)
        self.assertNotIn(name, ex.mem_blobs)
        path = ex.held[name][0]
        self.assertEqual(os.path.getsize(path), 8 * len(vals))
        got = ex.blob_getter()(name)
        self.assertIsInstance(got, list)
        self.assertEqual(bits(got), bits(vals))
        short = ex.keep_blob(vals[:rm.HOLD_VALUES])              # at the bound: in memory
        self.assertIn(short, ex.mem_blobs)
        self.assertNotIn(short, ex.held)

    def test_threads_holding_one_vector_write_it_once(self):
        """Sessions hold vectors from many threads: the check, the write and the record of a digest
        are one step, so threads holding the same vector leave one file and one record."""
        import threading
        ex = self.executor()
        vals = rm.doubles(self.long_vector())
        digest = schema.values_digest(vals)
        writes = []
        start = threading.Barrier(8)

        def hold():
            start.wait()
            ex._hold(vals, digest)
        orig = ex._write_held
        ex._write_held = lambda path, held: (writes.append(path), orig(path, held))[1]
        threads = [threading.Thread(target=hold) for _ in range(8)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(len(writes), 1)
        self.assertEqual(os.listdir(os.path.join(ex.out_dir, "held")), [digest + ".f64"])
        self.assertEqual(bits(ex.blob_getter()(digest)), bits(vals.tolist()))

    def test_a_planted_temp_file_is_refused(self):
        """The temporary file is created new (O_EXCL, O_NOFOLLOW): a link planted at its name is
        refused and what it points at is left as it was."""
        import threading
        ex = self.executor()
        vals = rm.doubles(self.long_vector())
        digest = schema.values_digest(vals)
        d = os.path.join(ex.out_dir, "held")
        os.makedirs(d)
        victim = os.path.join(self.tmp, "victim")
        with open(victim, "w") as f:
            f.write("keep")
        symlink_or_skip(self, victim, os.path.join(d, f"{digest}.f64.{os.getpid()}.{threading.get_ident()}.tmp"))
        with self.assertRaises(OSError):
            ex._hold(vals, digest)
        with open(victim) as f:
            self.assertEqual(f.read(), "keep")
        self.assertNotIn(digest, ex.held)

    def test_written_long_blob_is_held_and_its_json_copy_written(self):
        ex = self.executor()
        vals = self.long_vector()
        name = schema.values_digest(vals)
        self.assertEqual(ex._blob(vals, name), name)
        self.assertNotIn(name, ex.mem_blobs)
        self.assertTrue(os.path.isfile(os.path.join(ex.out_dir, "blobs", name + ".json")))
        self.assertEqual(bits(ex.blob_getter()(name)), bits(vals))
        self.assertEqual(ex._blob(vals, name), name)            # a second cell with the same values
        self.assertEqual(bits(ex.blob_getter()(name)), bits(vals))

    def test_drop_held_removes_the_scratch(self):
        ex = self.executor()
        name = ex.keep_blob(self.long_vector())
        ex.drop_held()
        self.assertFalse(os.path.exists(os.path.join(ex.out_dir, "held")))
        self.assertIsNone(ex.blob_getter()(name))

    def test_a_changed_held_file_is_a_missing_blob(self):
        vals = self.long_vector()

        def flip(path):
            with open(path, "r+b") as f:
                f.seek(8 * 6 + 1)                                # inside the NaN with a payload
                b = f.read(1)
                f.seek(8 * 6 + 1)
                f.write(bytes([b[0] ^ 1]))

        def truncate(path):
            with open(path, "r+b") as f:
                f.truncate(8 * (len(vals) - 1))

        def link(path):
            other = path + ".other"
            os.replace(path, other)
            os.symlink(other, path)

        changes = [flip, truncate, os.remove] + ([link] if can_symlink() else [])
        for change in changes:
            with self.subTest(change=change.__name__):
                ex = rm.Executor(config.load(), None, out_dir=os.path.join(self.tmp, change.__name__), run_id="t",
                                 emit=lambda s: None, commit="c")
                name = ex.keep_blob(vals)
                change(ex.held[name][0])
                self.assertIsNone(ex.blob_getter()(name))


class CanonicalTextTests(unittest.TestCase):
    def test_pieces_equal_one_shot(self):
        old = schema.VALUES_CHUNK
        self.addCleanup(setattr, schema, "VALUES_CHUNK", old)
        for chunk in (1, 2, 7, old):
            schema.VALUES_CHUNK = chunk
            for n in (0, 1, 6, 7, 8, 14, 15, 19, 40):
                vals = [EDGE[i % len(EDGE)] for i in range(n)]
                self.assertEqual(schema.values_text(vals), one_shot_text(vals), (chunk, n))
                self.assertEqual(schema.values_digest(vals), hashlib.sha256(one_shot_text(vals).encode()).hexdigest())

    def test_array_input_is_the_list_input(self):
        from array import array
        self.assertEqual(schema.values_digest(array("d", EDGE)), schema.values_digest(EDGE))


# ------------------------------------------------------------- the protocol line

WRITER = textwrap.dedent("""
    import os, sys, time
    mode, n = sys.argv[1], int(sys.argv[2])
    sys.stdin.readline()
    if mode == "line":          # one valid response line of about n bytes, in one write
        os.write(1, b'{"ok":true,"pad":"' + b"a" * n + b'"}\\n')
    elif mode == "trickle":     # a line in pieces, sleeping between them (no CPU, but output)
        os.write(1, b'{"ok":true,"pad":"')
        for _ in range(n):
            time.sleep(0.3)
            os.write(1, b"a" * 65536)
        os.write(1, b'"}\\n')
    elif mode == "partial":     # part of a line, then silence
        os.write(1, b'{"ok":true,"pad":"' + b"a" * n)
    elif mode == "endless":     # bytes with no newline, as fast as the pipe takes them
        chunk = b"a" * (1 << 20)
        while True:
            os.write(1, chunk)
    sys.stdin.readline()
    time.sleep(60)
""")


class LineTests(Tmp):
    def child(self, mode, n, **lim):
        src = os.path.join(self.tmp, "writer.py")
        with open(src, "w") as f:
            f.write(WRITER)
        limits = {"sample_s": 0.05, "stall_s": 2.0, "wall_s": 120.0, "mem_mb": 100000}
        limits.update(lim)
        c = rm.Child([sys.executable, src, mode, str(n)], {}, self.tmp,
                     os.path.join(self.tmp, "err.log"), limits, time.monotonic(), lambda cpu: None)
        self.addCleanup(c.kill)
        return c

    def test_line_just_over_the_old_limit_is_read(self):
        n = (1 << 28) + 4096
        c = self.child("line", n)
        t0 = time.monotonic()
        resp, _outer, _cpu = c.rpc({"op": "fetch"})
        self.assertEqual(len(resp["pad"]), n)
        self.assertLess(time.monotonic() - t0, 60)

    def test_output_is_progress(self):
        # 10 pieces 0.3 s apart with a stall rule of 1 s: the child uses no CPU, but it is answering
        c = self.child("trickle", 10, stall_s=1.0)
        resp, _, _ = c.rpc({"op": "fetch"})
        self.assertEqual(len(resp["pad"]), 10 * 65536)

    def test_partial_line_then_silence_is_a_named_stall(self):
        c = self.child("partial", 1000, stall_s=1.0)
        with self.assertRaises(rm.CellFail) as cm:
            c.rpc({"op": "fetch"})
        self.assertEqual(cm.exception.status, Status.stalled)
        self.assertIn("no CPU time used and no output for 1 s", cm.exception.detail)
        self.assertIn("1018 bytes of an unfinished response line", cm.exception.detail)

    def test_line_over_the_limit_is_a_named_failure(self):
        old = rm.MAX_LINE
        self.addCleanup(setattr, rm, "MAX_LINE", old)
        rm.MAX_LINE = 8 << 20
        c = self.child("endless", 0)
        t0 = time.monotonic()
        with self.assertRaises(rm.CellFail) as cm:
            c.rpc({"op": "fetch"})
        self.assertEqual(cm.exception.status, Status.garbage)
        self.assertIn("response line longer than the limit of 8388608 bytes", cm.exception.detail)
        self.assertLess(time.monotonic() - t0, 30)

    def test_longest_sized_vector_travels_in_the_side_file(self):
        """The sized goldens hold vectors no response line can carry inline (the Google matrix of
        the 10,000-node real fixtures is 100,000,000 values, 3.2 GB written out at
        LINE_BYTES_PER_VALUE bytes a value, over MAX_LINE). Such a vector is only ever fetched
        through the side file the runner offers on every fetch (8 bytes a value), and the host
        writes every vector over its inline threshold there, so a line stays short whatever the
        vector's length. MAX_LINE bounds only an adapter that answers a long vector inline."""
        files = glob.glob(os.path.join(config.REPO, "harness", "golden-sized", "*", "*.json.gz"))
        if not files:
            self.skipTest("no harness/golden-sized here (an extracted runner asset)")
        longest = 0
        for path in files:
            with gzip.open(path, "rt") as f:
                d = json.load(f)
            for rec in d["entries"].values():
                if isinstance(rec, dict) and "summary" in rec:
                    longest = max(longest, int(rec["summary"]["n"]))
                elif isinstance(rec, list):
                    longest = max(longest, len(rec))
        self.assertGreaterEqual(longest, 25_000_000)
        inline_capacity = (rm.MAX_LINE - (1 << 20)) // rm.LINE_BYTES_PER_VALUE
        if longest > inline_capacity:
            # the side file is then the only way in: the host must send it there
            from runner.adapters import host
            self.assertLess(host.INLINE_VALUES, inline_capacity)
        self.assertLess(8 * longest, 1 << 40)         # the side file the vector needs, bytes


class SideFileTests(Tmp):
    def executor(self):
        return rm.Executor(config.load(), None, out_dir=os.path.join(self.tmp, "o"), run_id="t",
                           emit=lambda s: None, commit="c")

    def write(self, path, values):
        with open(path, "wb") as f:
            f.write(struct.pack(f"<{len(values)}d", *values))

    def test_side_file_is_bit_exact(self):
        ex = self.executor()
        path = os.path.join(self.tmp, "v.bin")
        self.write(path, EDGE)
        vals = ex._values({"ok": True, "len": len(EDGE), "file": path}, path)
        self.assertEqual(bits(vals), bits(EDGE))
        rm.clear_offered(path)                                   # the fetch's caller clears the path
        self.assertFalse(os.path.exists(path))

    def test_side_file_must_be_the_offered_path(self):
        ex = self.executor()
        path, other = os.path.join(self.tmp, "v.bin"), os.path.join(self.tmp, "elsewhere.bin")
        self.write(other, [1.0])
        for offered in (path, None, ""):
            with self.assertRaises(rm.CellFail) as cm:
                ex._values({"ok": True, "len": 1, "file": other}, offered)
            self.assertEqual(cm.exception.status, Status.garbage)
            self.assertIn("not the path the runner offered", cm.exception.detail)
        self.assertTrue(os.path.exists(other))                  # never read, never removed

    def test_inline_values_typed(self):
        ex = self.executor()
        self.assertEqual(bits(ex._values({"ok": True, "len": 3, "values": [1, -0.0, 2.5]}, "")), bits([1.0, -0.0, 2.5]))
        for vals, what in (([2 ** 60 + 1], "index 0"), ([True], "index 0"), (["NA"], "index 0")):
            with self.assertRaises(rm.CellFail) as cm:
                ex._values({"ok": True, "len": len(vals), "values": vals}, "")
            self.assertEqual(cm.exception.status, Status.garbage)
            self.assertIn(what, cm.exception.detail)
        # an inline null is no value (NA), told from NaN by its bits
        self.assertEqual(bits(ex._values({"ok": True, "len": 2, "values": [1.0, None]}, "")), bits([1.0, cells.NA]))

    def test_session_executor_offers_the_side_file(self):
        """verify's executor offers a side file in fetch (protocol 1 has always carried the field), so
        a candidate may answer a long vector in 8 bytes a value instead of a JSON line."""
        seen = []

        class Probe:
            def rpc(self, req, before_hello=False):
                seen.append(req)
                if req["op"] == "call":
                    return {"ok": True, "inner_s": [0.0], "token": "t", "fn": "f"}, 0.0, 0.0
                vals = [float(i) for i in range(20)] + list(EDGE)
                with open(req["file"], "wb") as f:
                    f.write(struct.pack(f"<{len(vals)}d", *vals))
                return {"ok": True, "len": len(vals), "file": req["file"]}, 0.0, 0.0
            peak_kb = 0

        class Cell:
            entry, settings, loops, key = "e", {}, 1, "k" * 64
        ex = verify.SessionExecutor(config.load(), None, out_dir=os.path.join(self.tmp, "o"), run_id="t",
                                    emit=lambda s: None, commit="c")
        parts = {"calib": {}}
        ex._call(Probe(), Cell(), parts, {})
        fetch = seen[-1]
        self.assertEqual(fetch["op"], "fetch")
        self.assertTrue(fetch["file"] and fetch["file"].startswith(ex.out_dir))
        self.assertEqual(bits(parts["values"]), bits([float(i) for i in range(20)] + EDGE))
        self.assertFalse(os.path.exists(fetch["file"]))

    def refused(self, path, n, what):
        ex = self.executor()
        t0 = time.monotonic()
        with self.assertRaises(rm.CellFail) as cm:
            ex._values({"ok": True, "len": n, "file": path}, path)
        self.assertEqual(cm.exception.status, Status.garbage)
        self.assertIn(what, cm.exception.detail)
        self.assertLess(time.monotonic() - t0, 5)

    @unittest.skipUnless(hasattr(os, "mkfifo"), "no FIFOs on this platform")
    def test_fifo_fails_fast(self):
        path = os.path.join(self.tmp, "v.bin")
        os.mkfifo(path)                                          # no writer: a blocking open would hang
        self.refused(path, 4, "not a regular file")

    def test_link_refused(self):
        path = os.path.join(self.tmp, "v.bin")
        symlink_or_skip(self, os.devnull, path)
        self.refused(path, 4, "unreadable")
        real = os.path.join(self.tmp, "real.bin")
        self.write(real, [1.0, 2.0])
        os.unlink(path)
        os.symlink(real, path)                                   # a link to a good file is refused too
        self.refused(path, 2, "unreadable")

    def test_wrong_size_refused(self):
        path = os.path.join(self.tmp, "v.bin")
        self.write(path, [1.0, 2.0, 3.0])
        self.refused(path, 4, "holds 24 bytes, expected 32")
        with open(path, "wb") as f:
            f.write(b"\0" * 33)
        self.refused(path, 4, "holds 33 bytes, expected 32")

    def test_offered_path_cleared_after_every_fetch(self):
        """A file the adapter left at the offered path is removed even when it answered inline, and
        so is a link it left there; the target of the link is untouched."""
        target = os.path.join(self.tmp, "target.bin")
        self.write(target, [5.0])
        for leave in ("file", "link") if can_symlink() else ("file",):
            class Probe:
                peak_kb = 0

                def rpc(self, req, before_hello=False):
                    if req["op"] == "call":
                        return {"ok": True, "inner_s": [0.0], "token": "t", "fn": "f"}, 0.0, 0.0
                    if leave == "file":
                        with open(req["file"], "wb") as f:
                            f.write(b"x" * 8)
                    else:
                        os.symlink(target, req["file"])
                    self.path = req["file"]
                    return {"ok": True, "len": 2, "values": [1.0, 2.0]}, 0.0, 0.0

            class Cell:
                entry, settings, loops, key = "e", {}, 1, leave * 16
            ex = verify.SessionExecutor(config.load(), None, out_dir=os.path.join(self.tmp, "o"), run_id="t",
                                        emit=lambda s: None, commit="c")
            probe, parts = Probe(), {"calib": {}}
            ex._call(probe, Cell(), parts, {})
            self.assertEqual(list(parts["values"]), [1.0, 2.0])
            self.assertFalse(os.path.lexists(probe.path), leave)
        self.assertTrue(os.path.exists(target))

    def test_executor_clears_the_offered_path(self):
        path = os.path.join(self.tmp, "left.bin")
        self.write(path, [1.0])
        rm.clear_offered(path)
        self.assertFalse(os.path.lexists(path))
        if hasattr(os, "mkfifo"):
            os.mkfifo(path)
        else:
            os.mkdir(path)
        rm.clear_offered(path)                                   # anything else is left alone
        self.assertTrue(os.path.lexists(path))
        rm.clear_offered(os.path.join(self.tmp, "absent.bin"))


if __name__ == "__main__":
    unittest.main()
