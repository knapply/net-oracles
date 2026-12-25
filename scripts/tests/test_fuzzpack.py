"""A fuzz pack is written and read one file at a time (scripts/fuzzpack.py): a hosted machine does
not hold a plan's values and their tar in memory (run 51696132126: 4.07 GB of values, two pack jobs
lost with their machine).

    python3 -m unittest discover -s scripts/tests -p 'test_fuzzpack.py'
"""
import hashlib
import io
import sys
import tarfile
import tempfile
import tracemalloc
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import fuzzpack  # noqa: E402

MB = 2**20


class Streams(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.tmp = Path(t.name)

    def stage(self, count=24, size=MB):
        """`count` files of `size` bytes, a name past the 100 bytes of a plain tar header, and an empty file."""
        src = self.tmp / "src"
        for i in range(count):
            p = src / "values" / f"tool{i % 3}" / ("g" * (120 if i == 0 else 5)) / f"e{i}.csv"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(hashlib.sha256(str(i).encode()).digest() * (size // 32))
        (src / "values" / "empty.csv").write_bytes(b"")
        return src

    def peak(self, fn):
        tracemalloc.start()
        try:
            out = fn()
            return out, tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()

    def test_neither_the_write_nor_the_read_holds_the_values(self):
        files = fuzzpack.load_dir(self.stage())
        files["PACK.json"] = b"{}"
        pack = self.tmp / "p.tar.zst"
        digest, wrote = self.peak(lambda: fuzzpack.write_tar_zst(pack, files, 7))
        back, read = self.peak(lambda: fuzzpack.read_tar_zst(pack, self.tmp / "out"))
        self.assertLess(wrote, 6 * MB)
        self.assertLess(read, 6 * MB)
        # the alarm works: the same files held in memory are seen
        _, held = self.peak(lambda: dict(files.items()))
        self.assertGreater(held, 20 * MB)
        self.assertEqual(digest, hashlib.sha256(pack.read_bytes()).hexdigest())
        self.assertEqual((self.tmp / "p.tar.zst.sha256").read_text(), f"{digest}  p.tar.zst\n")
        self.assertEqual(sorted(back), sorted(files))
        for k in files:
            self.assertEqual(back[k], files[k], k)

    def test_the_tar_is_the_one_written_in_memory(self):
        import zstandard
        files = fuzzpack.load_dir(self.stage(5, 1000))
        pack = self.tmp / "p.tar.zst"
        fuzzpack.write_tar_zst(pack, files, 7)
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w", format=tarfile.PAX_FORMAT) as t:
            for rel in sorted(files):
                ti = tarfile.TarInfo(rel)
                ti.size, ti.mtime, ti.mode, ti.uname, ti.gname = len(files[rel]), 7, 0o644, "", ""
                t.addfile(ti, io.BytesIO(files[rel]))
        # decompress() needs the size in the header: it is the tar's
        self.assertEqual(zstandard.ZstdDecompressor().decompress(pack.read_bytes()), buf.getvalue())

    def test_two_writes_give_the_same_bytes(self):
        files = fuzzpack.load_dir(self.stage(5))
        a, b = (fuzzpack.write_tar_zst(self.tmp / f"{x}.tar.zst", files, 7) for x in "ab")
        self.assertEqual(a, b)

    def test_a_member_outside_the_pack_is_refused(self):
        for name in ("../x", "/x"):
            pack = self.tmp / "p.tar.zst"
            fuzzpack.write_tar_zst(pack, fuzzpack.Files({name: b"1"}), 7)
            with self.assertRaises(SystemExit):
                fuzzpack.read_tar_zst(pack, self.tmp / "out")
        self.assertFalse((self.tmp / "x").exists())

    def test_a_changed_file_is_seen(self):
        files = fuzzpack.load_dir(self.stage(3, 1000))
        files["FILES.sha256"] = fuzzpack.files_sha256(files)
        self.assertEqual(fuzzpack.check_listing(files), [])
        k = next(k for k in files if k.endswith("e1.csv"))
        files[k] = b"1"
        self.assertEqual(len(fuzzpack.check_listing(files)), 1)


if __name__ == "__main__":
    unittest.main()
