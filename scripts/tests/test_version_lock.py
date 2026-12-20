"""Planted faults of scripts/version_lock.py (finding B11): a tool version recorded with the reference
outputs that is not the version its lock installs. On main before the check, golden/sknetwork/VERSION
said scikit-network 0.33.0 while the lock installs 0.33.5 (the package's own __version__ was never
bumped), and 23 networkit sized packs say 11.2.2 under a lock of 11.3, with every check green."""
import gzip
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import version_lock as vl  # noqa: E402


class Tree(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)
        h = self.root / "harness"
        (h / "tools" / "locks").mkdir(parents=True)
        (h / "oracles" / "envs").mkdir(parents=True)
        (h / "tools" / "locks" / "main.txt").write_text("# main\nnetworkx==3.7\nnumpy==2.5.5\n")
        (h / "tools" / "locks" / "r.txt").write_text("snapshot 2026-11-30\nR 4.6.2\nsf 1.1-3\n")
        (h / "oracles" / "envs" / "sknetwork.txt").write_text("scikit-network==0.33.5\n")
        (h / "oracles" / "envs" / "networkit.txt").write_text("networkit==11.3\n")
        self.claims = {"networkx": [("networkx", "main", "networkx")],
                       "sknetwork": [("scikit-network", "env:sknetwork", "scikit-network")],
                       "sf": [("sf", "r", "sf")]}
        self.version("networkx", "networkx 3.7")
        self.version("sknetwork", "scikit-network 0.33.5")
        self.version("sf", "sf 1.1.3 (GEOS 3.12.1)")
        self.sized = {"networkit": ("networkit", "env:networkit", "networkit")}

    def version(self, tool, text):
        d = self.root / "harness" / "golden" / tool
        d.mkdir(parents=True, exist_ok=True)
        (d / "VERSION").write_text(text + "\n")

    def pack(self, name, version):
        d = self.root / "harness" / "golden-sized" / "networkit"
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{name}.json.gz").write_bytes(gzip.compress(json.dumps({"version": version}).encode()))

    def test_agreeing_tree_passes(self):
        self.assertEqual(vl.check_golden(self.root, self.claims), [])
        self.pack("a", "networkit 11.3")
        self.assertEqual(vl.check_sized(self.root, {}, self.sized), ([], []))

    def test_the_repository_agrees_with_its_locks(self):
        self.assertEqual(vl.check_golden(), [])
        self.assertEqual(vl.check_sized()[0], [])

    # ---- plants
    def test_plant_a_stale_version_string(self):
        """The sknetwork case: the tool reports 0.33.0, the lock installs 0.33.5."""
        self.version("sknetwork", "scikit-network 0.33.0")
        errs = vl.check_golden(self.root, self.claims)
        self.assertEqual(len(errs), 1)
        self.assertIn("scikit-network 0.33.0, the lock (env:sknetwork) installs 0.33.5", errs[0])

    def test_plant_a_lock_bumped_without_regenerating(self):
        (self.root / "harness/tools/locks/main.txt").write_text("networkx==3.8\nnumpy==2.5.5\n")
        self.assertEqual(len(vl.check_golden(self.root, self.claims)), 1)

    def test_plant_a_tool_no_claim_covers(self):
        self.version("newtool", "newtool 1.0")
        self.assertIn("newtool: no entry in CLAIMS", vl.check_golden(self.root, self.claims)[0])

    def test_plant_a_version_that_does_not_name_the_tool(self):
        self.version("networkx", "something else")
        self.assertIn("names no version of networkx", vl.check_golden(self.root, self.claims)[0])

    def test_r_writes_dots_where_cran_keeps_a_dash(self):
        self.version("sf", "sf 1.1.4 (GEOS 3.12.1)")
        self.assertEqual(len(vl.check_golden(self.root, self.claims)), 1)

    def test_plant_a_native_tool_that_moved_under_its_lock(self):
        """OpenJDK 25.0.1 to 25.0.2, Octave 10.3 to 11.3, Boost: the native tools' explicit lock
        (system-linux-64.conda.lock) holds what the VERSION files record, in the tools' own words."""
        url = "https://conda.anaconda.org/conda-forge/linux-64/"
        (self.root / "harness/tools/locks/system-linux-64.conda.lock").write_text(
            "@EXPLICIT\n" + "".join(f"{url}{fn}#sha256:{'0' * 64}\n" for fn in (
                "openjdk-25.0.2-h1602c4f_26.conda", "octave-11.3.0-pl5321h0848daa_0.conda",
                "libboost-devel-1.92.0-hdab9b82_3.conda")))
        claims = {"gephi": [("openjdk version", "conda:system", "openjdk")],
                  "bct": [("Octave", "conda:system", "octave")],
                  "boost": [("boost", "conda:system", "libboost-devel")]}
        self.version("gephi", 'Gephi toolkit 0.11.3 (openjdk version "25.0.2-internal" 2026-01-20)')
        self.version("bct", "Octave 11.3.0, BCT 2019_03_03")
        self.version("boost", "boost 1_92")
        for t in ("networkx", "sknetwork", "sf"):
            shutil.rmtree(self.root / "harness" / "golden" / t)
        self.assertEqual(vl.check_golden(self.root, claims), [])
        self.version("gephi", 'Gephi toolkit 0.11.3 (openjdk version "25.0.1-internal" 2025-10-21)')
        self.version("bct", "Octave 10.3.0, BCT 2019_03_03")
        self.version("boost", "boost 1_91")
        errs = vl.check_golden(self.root, claims)
        self.assertEqual(len(errs), 3, errs)
        self.assertTrue(any("openjdk version 25.0.1-internal, the lock (conda:system) installs 25.0.2" in e for e in errs))

    def test_plant_a_stale_sized_pack(self):
        self.pack("a", "networkit 11.2.2")
        errs, _ = vl.check_sized(self.root, {}, self.sized)
        self.assertEqual(len(errs), 1)
        self.assertIn("records 'networkit 11.2.2'", errs[0])

    def test_a_listed_stale_pack_passes_and_the_list_only_shrinks(self):
        self.pack("a", "networkit 11.2.2")
        stale = {"networkit/a.json.gz": ("networkit 11.2.2", "networkit 11.3")}
        errs, notes = vl.check_sized(self.root, stale, self.sized)
        self.assertEqual(errs, [])
        self.assertEqual(len(notes), 1)
        self.pack("a", "networkit 11.3")          # regenerated: the row must go
        errs, _ = vl.check_sized(self.root, stale, self.sized)
        self.assertIn("remove it from the list", errs[0])


if __name__ == "__main__":
    unittest.main()
