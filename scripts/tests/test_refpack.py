"""Tests of scripts/refpack.py on a small repository made here: the two archives of a
pack before 2026.12.2, the runner asset from 2026.12.2 on, reproducibility and the
checks of `verify`.

    python3 -m unittest discover -s scripts/tests -p 'test_refpack*.py'

Needs PyYAML, zstandard and git.
"""
import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import refpack  # noqa: E402

FILES = {
    "harness/fixtures/g1/meta.json": '{"directed": false, "weighted": false}\n',
    "harness/fixtures/g1/edges.csv": "0,1\n1,2\n",
    "harness/manifest/basic.yaml": "degree:\n  oracles:\n    nx: {}\n",
    "harness/golden/nx/g1/degree.csv": "1\n2\n1\n",
    "harness/golden/nx/VERSION": "networkx 3.7\n",
    "harness/oracles/nx.py": "print('oracle')\n",
    "runner/__init__.py": "",
    "runner/__main__.py": "print('runner')\n",
    "runner/catalog/known.toml": "[a]\nx = 1\n",
    "runner/tests/test_x.py": "",
    "examples/candidate-networkx/candidate.toml": "name = 'example'\n",
    "examples/candidate-networkx/expect/rows.toml": "rows = 1\n",
    "examples/other/ignored.txt": "not in the runner asset\n",
    "README.md": "top\n",
}


def sh(cwd, *args):
    return subprocess.run(args, cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


class RepoCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "repo"
        self.root.mkdir()
        sh(self.root, "git", "init", "-q")
        for rel, text in FILES.items():
            p = self.root / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text)
        (self.root / "harness/oracles/nx.py").chmod(0o755)
        (self.root / "runner/__pycache__").mkdir()
        (self.root / "runner/__pycache__/x.cpython-312.pyc").write_bytes(b"\0compiled")
        sh(self.root, "git", "add", "-A")
        sh(self.root, "git", "add", "-f", "runner/__pycache__/x.cpython-312.pyc")
        self.commit = self.commit_all("first")
        self._root, self._sources = refpack.ROOT, refpack.SOURCES
        refpack.ROOT, refpack.SOURCES = self.root, self.root / "packs" / "sources.toml"

    def tearDown(self):
        refpack.ROOT, refpack.SOURCES = self._root, self._sources
        self.tmp.cleanup()

    def commit_all(self, msg):
        env = dict(os.environ, GIT_AUTHOR_DATE="2026-12-01T00:00:00Z", GIT_COMMITTER_DATE="2026-12-01T00:00:00Z")
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-am", msg],
                       cwd=self.root, check=True, env=env, capture_output=True)
        return sh(self.root, "git", "rev-parse", "HEAD")

    def build(self, tag, out, commit=None):
        with contextlib.redirect_stdout(io.StringIO()):
            return refpack.build(tag, commit or self.commit, Path(self.tmp.name) / out)

    def verify(self, path, commit=None):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = refpack.verify(Path(path), commit)
        return rc, buf.getvalue()

    def dist(self, out):
        return Path(self.tmp.name) / out


class TestOldPacks(RepoCase):
    def test_before_runner_two_archives(self):
        r = self.build("2026.12.1", "d")
        names = sorted(p.name for p in self.dist("d").iterdir())
        self.assertEqual(names, ["harness-2026.12.1.tar.zst", "harness-2026.12.1.tar.zst.sha256",
                                 "refpack-2026.12.1.tar.zst", "refpack-2026.12.1.tar.zst.sha256"])
        self.assertNotIn("runner_sha256", r)
        meta = json.loads(refpack.read_tar_zst(self.dist("d") / "refpack-2026.12.1.tar.zst")["PACK.json"])
        self.assertNotIn("runner_asset", meta)
        self.assertNotIn("runner_sha256", meta)
        rc, out = self.verify(self.dist("d") / "refpack-2026.12.1.tar.zst")
        self.assertEqual(rc, 0, out)

    def test_old_pack_bytes_do_not_depend_on_runner_code(self):
        # the published 2026.12.1 assets keep their bytes: building them gives what the
        # builder gave before the runner asset existed (PACK.json without runner fields)
        r = self.build("2026.12.1", "d")
        pack = refpack.read_tar_zst(self.dist("d") / "refpack-2026.12.1.tar.zst")
        meta = json.loads(pack["PACK.json"])
        self.assertEqual(set(meta), {"schema", "kind", "version", "harness_commit", "tree_digest",
                                     "tree_digest_recorded", "tree_digest_scope", "harness_asset",
                                     "tools_image", "tool_versions", "counts"})
        self.assertEqual(r["refpack_sha256"],
                         refpack.sha((self.dist("d") / "refpack-2026.12.1.tar.zst").read_bytes()))


class TestUnreferencedRows(RepoCase):
    """From 2026.12.6 on a row that claims a comparison has its reference output."""
    def plant(self, manifest):
        (self.root / "harness/manifest/basic.yaml").write_text(manifest)
        (self.root / "harness/golden/nx/g1/degree.csv").unlink()
        return self.commit_all("planted")

    def test_a_complete_pack_is_built_and_verified(self):
        self.build("2026.12.6", "d")
        rc, out = self.verify(self.dist("d") / "refpack-2026.12.6.tar.zst")
        self.assertEqual(rc, 0, out)

    def test_each_class_without_its_output_is_refused(self):
        for block in ("{}", "{compare: ge}", "{differs_on: [g1]}", "{pending_on: [g1]}"):
            with self.subTest(block):
                (self.root / "harness/golden/nx/g1/degree.csv").write_text("1\n")
                c = self.plant(f"degree:\n  oracles:\n    nx: {block}\n")
                with self.assertRaisesRegex(SystemExit, "refused.*1 value, bound or documented rows.*g1/degree/nx"):
                    self.build("2026.12.6", "d", commit=c)
                self.assertFalse((self.dist("d") / "refpack-2026.12.6.tar.zst").exists())

    def test_a_declared_undefined_row_needs_none(self):
        c = self.plant("degree:\n  oracles:\n    nx: {undefined_on: [g1]}\n")
        self.assertEqual(self.build("2026.12.6", "d", commit=c)["rows_by_class"]["undefined"], 1)

    def test_earlier_versions_are_built_as_they_were(self):
        c = self.plant("degree:\n  oracles:\n    nx: {}\n")
        self.build("2026.12.5", "d", commit=c)
        rc, out = self.verify(self.dist("d") / "refpack-2026.12.5.tar.zst", c)
        self.assertEqual(rc, 0, out)

    def test_a_comparison_pack_with_a_lost_output_is_still_built(self):
        c = self.plant("degree:\n  oracles:\n    nx: {}\n")
        self.assertEqual(self.build("regenerated", "d", commit=c)["rows"], 1)

    def test_verify_fails_a_pack_built_without_the_refusal(self):
        c = self.plant("degree:\n  oracles:\n    nx: {}\n")
        kept, refpack.unreferenced_problem = refpack.unreferenced_problem, lambda rs: None
        try:
            self.build("2026.12.6", "d", commit=c)
        finally:
            refpack.unreferenced_problem = kept
        rc, out = self.verify(self.dist("d") / "refpack-2026.12.6.tar.zst", c)
        self.assertEqual(rc, 1)
        self.assertIn("have no reference output: g1/degree/nx", out)

    def test_a_row_over_the_size_limit_is_no_row_of_a_real_small_network(self):
        files = {f"fixtures/{g}/{f}": t.encode() for g in ("g1", "real_small_x") for f, t in
                 (("meta.json", '{"directed": false, "n": 3}'), ("edges.csv", "source,target\n0,1\n1,2\n"))}
        for limit, want in ((1, ["g1/degree/nx"]), (2, ["g1/degree/nx", "real_small_x/degree/nx"])):
            files["manifest/a.yaml"] = f"degree:\n  oracles:\n    nx: {{size_limit: {{edges: {limit}}}}}\n".encode()
            self.assertEqual([r["id"] for r in refpack.rows(files, True)], want)
            self.assertEqual(len(refpack.rows(files)), 2)


class TestRunnerAsset(RepoCase):
    def test_layout_and_pack_fields(self):
        r = self.build("2026.12.2", "d")
        rpath = self.dist("d") / "runner-2026.12.2.tar.zst"
        self.assertTrue(rpath.exists())
        side = (self.dist("d") / "runner-2026.12.2.tar.zst.sha256").read_text()
        self.assertEqual(side, f"{refpack.sha(rpath.read_bytes())}  runner-2026.12.2.tar.zst\n")
        run = refpack.read_tar_zst(rpath)
        want = sorted(k for k in FILES if k.startswith(("runner/", "examples/candidate-networkx/")))
        self.assertEqual(sorted(k for k in run if k not in ("RUNNER.json", "FILES.sha256")), want)
        self.assertFalse(any("__pycache__" in k for k in run))
        self.assertNotIn("examples/other/ignored.txt", run)
        self.assertEqual(refpack.check_listing("runner", run), [])
        rmeta = json.loads(run["RUNNER.json"])
        self.assertEqual((rmeta["schema"], rmeta["kind"], rmeta["version"], rmeta["source_commit"]),
                         (refpack.PACK_SCHEMA, "runner", "2026.12.2", self.commit))
        self.assertEqual(rmeta["refpack_asset"], "refpack-2026.12.2.tar.zst")
        meta = json.loads(refpack.read_tar_zst(self.dist("d") / "refpack-2026.12.2.tar.zst")["PACK.json"])
        self.assertEqual(meta["runner_asset"], "runner-2026.12.2.tar.zst")
        self.assertEqual(meta["runner_sha256"], refpack.sha(rpath.read_bytes()))
        self.assertEqual(r["runner_sha256"], meta["runner_sha256"])
        rc, out = self.verify(self.dist("d") / "refpack-2026.12.2.tar.zst")
        self.assertEqual(rc, 0, out)
        self.assertIn("in the runner asset", out)

    def test_modes_and_mtime_fixed(self):
        import tarfile
        import zstandard
        self.build("2026.12.2", "d")
        with (self.dist("d") / "runner-2026.12.2.tar.zst").open("rb") as f:
            raw = zstandard.ZstdDecompressor().stream_reader(f).read()
        with tarfile.open(fileobj=io.BytesIO(raw)) as t:
            members = t.getmembers()
        names = [m.name for m in members]
        self.assertEqual(names, sorted(names))
        self.assertEqual({m.mtime for m in members}, {int(sh(self.root, "git", "show", "-s", "--format=%ct"))})
        self.assertEqual({(m.uid, m.gid, m.mode) for m in members}, {(0, 0, 0o644)})

    def test_reproducible(self):
        self.build("2026.12.2", "a")
        self.build("2026.12.2", "b")
        for kind in ("refpack", "harness", "runner"):
            for suffix in (".tar.zst", ".tar.zst.sha256"):
                name = f"{kind}-2026.12.2{suffix}"
                self.assertEqual((self.dist("a") / name).read_bytes(), (self.dist("b") / name).read_bytes(), name)

    def test_later_versions_carry_it(self):
        self.build("2027.01.1", "d")
        self.assertTrue((self.dist("d") / "runner-2027.01.1.tar.zst").exists())
        rc, out = self.verify(self.dist("d") / "refpack-2027.01.1.tar.zst")
        self.assertEqual(rc, 0, out)

    def test_required_from_2026_12_2(self):
        self.build("2026.12.2", "d")
        (self.dist("d") / "runner-2026.12.2.tar.zst").unlink()
        rc, out = self.verify(self.dist("d") / "refpack-2026.12.2.tar.zst")
        self.assertEqual(rc, 1)
        self.assertIn("runner-2026.12.2.tar.zst: missing", out)

    def test_pack_without_runner_fields_refused(self):
        # a 2026.12.2 refpack whose PACK.json lacks the runner fields
        self.build("2026.12.2", "d")
        p = self.dist("d") / "refpack-2026.12.2.tar.zst"
        files = refpack.read_tar_zst(p)
        meta = json.loads(files["PACK.json"])
        del meta["runner_asset"], meta["runner_sha256"]
        files["PACK.json"] = (json.dumps(meta, indent=1, sort_keys=True) + "\n").encode()
        del files["FILES.sha256"]
        files["FILES.sha256"] = refpack.files_sha256(files)
        refpack.write_tar_zst(p, files, set(), 0)
        rc, out = self.verify(p)
        self.assertEqual(rc, 1)
        self.assertIn("runner_asset None", out)

    def test_other_runner_refused(self):
        # a runner asset of another commit in place of the one PACK.json records
        self.build("2026.12.2", "d")
        (self.root / "runner/__main__.py").write_text("print('changed')\n")
        second = self.commit_all("second")
        self.build("2026.12.2", "e", commit=second)
        (self.dist("e") / "runner-2026.12.2.tar.zst").replace(self.dist("d") / "runner-2026.12.2.tar.zst")
        (self.dist("e") / "runner-2026.12.2.tar.zst.sha256").replace(self.dist("d") / "runner-2026.12.2.tar.zst.sha256")
        rc, out = self.verify(self.dist("d") / "refpack-2026.12.2.tar.zst")
        self.assertEqual(rc, 1)
        self.assertIn("differs from PACK.json's runner_sha256", out)

    def test_sidecar_mismatch_refused(self):
        self.build("2026.12.2", "d")
        (self.dist("d") / "runner-2026.12.2.tar.zst.sha256").write_text("0" * 64 + "  runner-2026.12.2.tar.zst\n")
        rc, out = self.verify(self.dist("d") / "refpack-2026.12.2.tar.zst")
        self.assertEqual(rc, 1)
        self.assertIn("runner-2026.12.2.tar.zst: sha256 differs from runner-2026.12.2.tar.zst.sha256", out)

    def test_commit_without_runner_refused(self):
        sh(self.root, "git", "rm", "-rq", "runner")
        bare = self.commit_all("no runner")
        with self.assertRaises(SystemExit) as e:
            self.build("2026.12.2", "d", commit=bare)
        self.assertIn("no runner/ tree", str(e.exception))

    def listed(self, *names):
        (self.root / "runner/asset_files.txt").write_text("# why\n" + "".join(n + "\n" for n in names))
        sh(self.root, "git", "add", "-A")
        return self.commit_all("a list")

    def test_the_files_a_commit_lists_beside_its_runner(self):
        (self.root / "harness/lists.tsv").write_text("a\n")
        commit = self.listed("harness/lists.tsv")
        self.build("2026.12.2", "d", commit=commit)
        p = self.dist("d") / "refpack-2026.12.2.tar.zst"
        run = refpack.read_tar_zst(self.dist("d") / "runner-2026.12.2.tar.zst")
        self.assertEqual(run["harness/lists.tsv"], b"a\n")
        self.assertEqual(json.loads(run["RUNNER.json"])["paths"], [*refpack.RUNNER_PATHS, "harness/lists.tsv"])
        self.assertEqual([k for k in run if k.startswith("harness/")], ["harness/lists.tsv"])
        for c in (None, commit):
            rc, out = self.verify(p, c)
            self.assertEqual(rc, 0, out)

    def test_a_listed_file_that_is_not_there_is_refused(self):
        commit = self.listed("harness/lists.tsv")
        with self.assertRaises(SystemExit) as e:
            self.build("2026.12.2", "d", commit=commit)
        self.assertIn("names harness/lists.tsv, which the commit does not have", str(e.exception))

    def test_version_key(self):
        self.assertTrue(refpack.has_runner("2026.12.2"))
        self.assertTrue(refpack.has_runner("2026.12.10"))
        self.assertFalse(refpack.has_runner("2026.12.1"))
        self.assertFalse(refpack.has_runner("2026.11.9"))
        self.assertFalse(refpack.has_runner("t"))


if __name__ == "__main__":
    unittest.main()
