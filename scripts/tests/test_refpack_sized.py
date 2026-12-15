"""scripts/refpack.py sized with real networks: built only from verified source files and only with
goldens computed on the pinned file, each case on a small made-up network of the census kind
(the real harness code, a stand-in source file and pins). A file that is not the pinned one, a
missing file, and a pack that does not record the pin each leave the network out of the asset,
with the reason in SIZED.json; a built asset passes runner.sized.check_asset.

    python3 -m unittest discover -s scripts/tests -p 'test_refpack_sized.py'

Needs PyYAML and zstandard.
"""
import gzip
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))
import refpack  # noqa: E402
from runner import sized as sizedmod  # noqa: E402

NAME = "real_mid_standin"
RAW = (b'"A County, XX"\t01001\t"A County, XX"\t01001\n'
       b'\t\t"B County, XX"\t01002\n\t\t"C County, XX"\t01003\n'
       b'"B County, XX"\t01002\t"B County, XX"\t01002\n'
       b'\t\t"A County, XX"\t01001\n\t\t"C County, XX"\t01003\n'
       b'"C County, XX"\t01003\t"C County, XX"\t01003\n'
       b'\t\t"A County, XX"\t01001\n\t\t"B County, XX"\t01002\n')
SHA = hashlib.sha256(RAW).hexdigest()
SOURCES = f"""mirror: https://example.invalid/
networks:
  - id: v1
    name: {NAME}
    tier: mid
    kind: census_adjacency
    url: https://example.invalid/adjacency.txt
    description: a stand-in adjacency file
    licence: public domain (stand-in)
    cite: none
"""
LOCK = {NAME: {"sha256": SHA, "bytes": len(RAW), "n": 3, "m": 3, "directed": False, "weighted": False,
               "url": "https://example.invalid/adjacency.txt", "licence": "public domain (stand-in)"}}


def _graph_pin():
    """The digest of the graph the harness's reader makes of RAW (what a lock entry records)."""
    sys.path.insert(0, str(ROOT / "harness" / "sizes"))
    import fetch
    import gen
    with tempfile.TemporaryDirectory() as t:
        s = {"id": "v1", "name": NAME, "tier": "mid", "kind": "census_adjacency", "url": "u",
             "description": "d", "licence": "l", "cite": "c"}
        return fetch.write_real(s, RAW, SHA, Path(t), gen)[0]["graph_sha256"]


def pack(sha):
    p = {"oracle": "igraph", "fixture": NAME, "version": "x", "entries": {}, "skipped": {}}
    if sha:
        p["source_sha256"] = sha
    return gzip.compress(json.dumps(p).encode(), mtime=0)


LOCK[NAME]["graph_sha256"] = _graph_pin()


def harness_tree(pack_sha=SHA, lock=LOCK):
    h = ROOT / "harness"
    tree = {}
    for src in [*h.glob("*.py"), *(h / "sizes").rglob("*.py")]:
        tree[src.relative_to(h).as_posix()] = (src.read_bytes(), False)
    tree["sizes/gen.py"] = (tree["sizes/gen.py"][0] + b"\nSPECS = []\n", False)   # no generated fixtures
    tree["sizes/limits.yaml"] = ((h / "sizes/limits.yaml").read_bytes(), False)
    tree["sizes/sources.yaml"] = (SOURCES.encode(), False)
    tree["sizes/sources.lock.json"] = (json.dumps(lock).encode(), False)
    tree["manifest/basic.yaml"] = (b"degree:\n  oracles:\n    igraph: {}\n", False)
    tree["golden-sized/igraph/" + NAME + ".json.gz"] = (pack(pack_sha), False)
    return tree


class RealSized(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self.src = self.dir / "sources"
        self.src.mkdir()
        self._hf, self._git = refpack.harness_files, refpack.git
        self.addCleanup(lambda: (setattr(refpack, "harness_files", self._hf), setattr(refpack, "git", self._git)))
        # `git show <commit>:runner/...` serves the working tree's codec; anything else is a timestamp
        refpack.git = lambda *a, **k: ((ROOT / a[-1].split(":", 1)[1]).read_bytes()
                                       if a[:1] == ("show",) and ":runner/" in a[-1] else "1700000000")
        self.tree = harness_tree()
        refpack.harness_files = lambda commit: self.tree

    def put(self, data=RAW, sha=SHA):
        (self.src / f"{NAME}-{sha[:16]}.raw").write_bytes(data)

    def build(self, sources=True):
        out = self.dir / "out"
        res = refpack.sized_build("2026.12.9", "a" * 40, "mid", out, self.src if sources else None)
        files = refpack.read_tar_zst(out / "sized-mid-2026.12.9.tar.zst")
        return res, files

    def extract(self, files):
        d = self.dir / "asset"
        for rel, data in files.items():
            (d / rel).parent.mkdir(parents=True, exist_ok=True)
            (d / rel).write_bytes(data)
        return d

    def test_built_from_the_pinned_file_and_judged_admissible(self):
        self.put()
        res, files = self.build()
        self.assertEqual(res["real_fixtures"], [NAME])
        self.assertEqual(res["excluded_real"], {})
        for rel in (f"fixtures-sized/{NAME}/source.raw", f"fixtures-sized/{NAME}/edges.csv", "LICENCES.txt",
                    "sizes/sources.lock.json", f"golden-sized/igraph/{NAME}.json.gz"):
            self.assertIn(rel, files)
        self.assertEqual(files[f"fixtures-sized/{NAME}/source.raw"], RAW)
        self.assertIn(NAME, files["LICENCES.txt"].decode())
        d = self.extract(files)
        self.assertEqual(sizedmod.check_asset(d), [])
        again = self.build()[1]
        self.assertEqual(files, again, "two builds differ")

    def test_file_that_is_not_the_pinned_one_is_left_out(self):
        self.put(RAW + b"\t\t\n")                # named for the pin, content changed
        res, files = self.build()
        self.assertEqual(res["real_fixtures"], [])
        self.assertIn("not the pinned", res["excluded_real"][NAME])
        self.assertFalse([k for k in files if NAME in k])

    def test_missing_file_is_left_out_with_a_reason(self):
        res, files = self.build()
        self.assertIn(NAME, res["excluded_real"])
        self.assertFalse([k for k in files if NAME in k])

    def test_pack_not_computed_on_the_pinned_file_is_left_out(self):
        self.put()
        for sha in (None, hashlib.sha256(b"earlier file").hexdigest()):
            self.tree = harness_tree(pack_sha=sha)
            res, files = self.build()
            self.assertEqual(res["real_fixtures"], [])
            self.assertIn("not the pinned file", res["excluded_real"][NAME])
            self.assertFalse([k for k in files if NAME in k])

    def test_lock_that_disagrees_with_the_parsed_network(self):
        self.put()
        self.tree = harness_tree(lock={NAME: dict(LOCK[NAME], m=4)})
        res, _files = self.build()
        self.assertIn("parses to", res["excluded_real"][NAME])

    def test_a_graph_other_than_the_pinned_one_is_left_out(self):
        # a reader that numbers the nodes or orders the edges differently makes another graph of the
        # same file: the pin's graph digest is not met
        self.put()
        self.tree = harness_tree(lock={NAME: dict(LOCK[NAME], graph_sha256=hashlib.sha256(b"x").hexdigest())})
        res, files = self.build()
        self.assertEqual(res["real_fixtures"], [])
        self.assertIn("graph_sha256", res["excluded_real"][NAME])
        self.assertFalse([k for k in files if NAME in k])

    def test_a_pin_without_a_graph_digest_is_left_out(self):
        self.put()
        self.tree = harness_tree(lock={NAME: {k: v for k, v in LOCK[NAME].items() if k != "graph_sha256"}})
        res, _files = self.build()
        self.assertIn("graph_sha256", res["excluded_real"][NAME])

    def test_without_sources_nothing_real_is_built(self):
        self.put()
        res, files = self.build(sources=False)
        self.assertNotIn("real_fixtures", res)
        self.assertFalse([k for k in files if NAME in k])


if __name__ == "__main__":
    unittest.main()
