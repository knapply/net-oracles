"""A fuzz pack is written and read one file at a time (scripts/fuzzpack.py): a hosted machine does
not hold a plan's values and their tar in memory (run 51696132126: 4.07 GB of values, two pack jobs
lost with their machine).

    python3 -m unittest discover -s scripts/tests -p 'test_fuzzpack.py'
"""
import ast
import contextlib
import hashlib
import io
import json
import sys
import tarfile
import tempfile
import tracemalloc
import unittest
from pathlib import Path
from unittest import mock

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


ENTRY = "diameter"


class OneTriage(unittest.TestCase):
    """The triage is made once and taken by its digest. Planted: a value, a key's file and the judge's code changed after
    it was made, a triage that another one was put for, a judge whose answer varies."""
    @classmethod
    def setUpClass(cls):
        import run as fuzzrun
        t = tempfile.TemporaryDirectory()
        cls.addClassCleanup(t.cleanup)
        cls.tmp = Path(t.name)
        cls.stage = cls.tmp / "stage"
        meta = {"n": 3, "directed": False, "weighted": False, "tags": ["onemode"], "source": "plant"}
        row = dict.fromkeys(fuzzpack.GRAPH_COLS, "-") | {"graph": "g", "kind": "case", "n": 3, "m": 2}
        files = {"graphs/g/edges.csv": "from,to\n0,1\n1,2\n", "graphs/g/meta.json": json.dumps(meta),
                 "graphs.json": json.dumps({"seed": 1, "small": 0, "medium": 0, "large": 0, "cases": True, "graphs": [row]})}
        for o, x in (("definition", 2), ("networkx", 7)):
            files[f"groups/{o}/values/{o}/g/{ENTRY}.csv"] = f"value\n{x}\n"
            files[f"groups/{o}/values/{o}/VERSION"] = f"{o} 1\n"
            files[f"groups/{o}/status.json"] = json.dumps({"group": o, "scripts": {}})
        for rel, text in files.items():
            (cls.stage / rel).parent.mkdir(parents=True, exist_ok=True)
            (cls.stage / rel).write_text(text)
        for o in ("definition", "networkx"):
            fuzzrun.write_listing(cls.stage / "groups" / o)
        cls.commit = fuzzpack.git("rev-parse", "HEAD")
        cls.kept = cls.tmp / "judged.json"
        cls.name = fuzzpack.build(cls.stage, cls.commit, cls.tmp / "a", keep=cls.kept)["name"] + ".tar.zst"

    def verify(self, pack, kept):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            rc = fuzzpack.verify(pack, self.commit, kept)
        return rc, out.getvalue()

    def refused(self, *build):
        with self.assertRaisesRegex(SystemExit, "made from other files or by another judge"):
            fuzzpack.build(*build, kept=self.kept)

    def changed(self, **with_files):
        """The pack with some of its files written otherwise, and listed so."""
        files = fuzzpack.read_tar_zst(self.tmp / "a" / self.name, Path(tempfile.mkdtemp(dir=self.tmp)))
        for k, b in with_files["files"].items():
            files[k] = b
        files["FILES.sha256"] = fuzzpack.files_sha256({k: v for k, v in files.items() if k != "FILES.sha256"})
        p = Path(tempfile.mkdtemp(dir=self.tmp)) / self.name
        fuzzpack.write_tar_zst(p, files, 7)
        return p

    def test_the_second_build_and_the_check_do_not_judge(self):
        import triage
        self.assertIn(f"g\t{ENTRY}\tdefinition\tnetworkx\t", json.loads(self.kept.read_text())["files"]["disagreements.tsv"])
        with mock.patch.object(triage, "triage", side_effect=AssertionError("judged again")):
            fuzzpack.build(self.stage, self.commit, self.tmp / "b", kept=self.kept)
            self.assertEqual(self.verify(self.tmp / "a" / self.name, self.kept)[0], 0)
        self.assertEqual((self.tmp / "a" / self.name).read_bytes(), (self.tmp / "b" / self.name).read_bytes())
        self.assertEqual(self.verify(self.tmp / "a" / self.name, None)[0], 0)          # and a reader judges it whole

    def test_other_values_are_refused(self):
        import run as fuzzrun
        import shutil
        other = self.tmp / "other"
        shutil.copytree(self.stage, other)
        (other / f"groups/networkx/values/networkx/g/{ENTRY}.csv").write_text("value\n2\n")
        fuzzrun.write_listing(other / "groups" / "networkx")
        self.refused(other, self.commit, self.tmp / "c")
        pack = self.changed(files={f"values/networkx/g/{ENTRY}.csv": b"value\n2\n"})
        self.assertIn("made from other files", self.verify(pack, self.kept)[1])
        self.assertIn("triage.json does not follow", self.verify(pack, None)[1])

    def test_a_key_the_manifest_or_the_judge_changed_is_refused(self):
        files = fuzzpack.read_tar_zst(self.tmp / "a" / self.name, self.tmp / "x")
        have = fuzzpack.inputs_digest(files, [])
        self.assertEqual(have, json.loads(self.kept.read_text())["inputs"])
        for k in ("known/pins.toml", "manifest/paths.yaml", "scripts.json", "graphs/g/edges.csv"):
            was = dict.__getitem__(files, k)
            files[k] = was.read_bytes() + b" "
            self.assertNotEqual(fuzzpack.inputs_digest(files, []), have, k)
            files[k] = was
        self.assertNotEqual(fuzzpack.inputs_digest(files, ["left/out"]), have)
        self.assertEqual(fuzzpack.inputs_digest(files, []), have)
        for name in ("fuzz/causes.py", "fuzz/compare.py", "fuzz/triage.py", "fuzz/known/pins.toml", "runner/judge.py"):
            real = fuzzpack.file_sha
            with mock.patch.object(fuzzpack, "file_sha", lambda p: "0" * 64 if p == fuzzpack.ROOT / name else real(p)):
                self.assertNotEqual(fuzzpack.inputs_digest(files, []), have, name)

    def test_a_pack_with_another_triage_is_seen(self):
        for k in fuzzpack.JUDGEMENT:
            with tempfile.TemporaryDirectory() as t:
                b = fuzzpack.read_tar_zst(self.tmp / "a" / self.name, Path(t))[k]
            pack = self.changed(files={k: b + b" "})
            for kept in (self.kept, None):
                rc, text = self.verify(pack, kept)
                self.assertEqual((rc, f"{k} does not follow" in text), (1, True), (k, kept))

    def test_the_triage_of_another_machine_must_be_the_pack_s(self):
        import triage
        root, out = self.tmp / "y", self.tmp / "full.json"
        fuzzpack.read_tar_zst(self.tmp / "a" / self.name, root)
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            triage.main([str(root), "--out", str(out), "--known", str(root / "known"), "--jobs", "1"])
            self.assertEqual(fuzzpack.main(["same", str(root), str(out)]), 0)
            res = json.loads(out.read_text())
            res["rows"][0]["detail"] += "1"
            out.write_text(json.dumps(res))
            self.assertEqual(fuzzpack.main(["same", str(root), str(out)]), 1)
        self.assertEqual([x.split(":")[0] for x in fuzzpack.same(root, res)], ["disagreements.tsv"])

    def test_the_digest_covers_every_file_the_judge_imports(self):
        root = fuzzpack.ROOT
        places = [root, *(root / d for d in ("fuzz", "harness", "harness/oracles", "scripts", "runner"))]
        seen, todo = set(), [root / "fuzz" / "triage.py"]
        while todo:
            p = todo.pop()
            if p in seen:
                continue
            seen.add(p)
            for x in ast.walk(ast.parse(p.read_text())):
                names = [a.name for a in x.names] if isinstance(x, ast.Import) else \
                    [x.module or "", *(f"{x.module}.{a.name}" for a in x.names)] if isinstance(x, ast.ImportFrom) else []
                todo += [f for n in names if n for d in places if (f := d / (n.replace(".", "/") + ".py")).exists()]
        covered = set(fuzzpack.judge_code())
        self.assertGreater(len(seen), 10)
        self.assertEqual({p.relative_to(root).as_posix() for p in seen - covered}, set())


if __name__ == "__main__":
    unittest.main()
