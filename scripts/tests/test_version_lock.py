"""Planted faults of scripts/version_lock.py (finding B11): a tool version recorded with the reference
outputs that is not the version its lock installs. On main before the check, golden/sknetwork/VERSION
said scikit-network 0.33.0 while the lock installs 0.33.5 (the package's own __version__ was never
bumped), and 23 networkit sized packs say 11.2.2 under a lock of 11.3, with every check green. On
21 December 2026 the platforms workflow's Linux jobs ran on ubuntu-latest (by then Ubuntu 26.04) and
sf linked GEOS 3.14.1 from apt, where the outputs record 3.12.1 (ubuntu-24.04): the R snapshot does
not hold the system libraries, so harness/tools/locks/r-system.txt does, with its plants below."""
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
        (h / "tools" / "locks" / "r-system.txt").write_text("# the system\nimage ubuntu-24.04\nGEOS 3.12.1\n")
        (h / "oracles" / "envs" / "sknetwork.txt").write_text("scikit-network==0.33.5\n")
        (h / "oracles" / "envs" / "networkit.txt").write_text("networkit==11.3\n")
        self.claims = {"networkx": [("networkx", "main", "networkx")],
                       "sknetwork": [("scikit-network", "env:sknetwork", "scikit-network")],
                       "sf": [("sf", "r", "sf"), ("GEOS", "r-system", "GEOS")]}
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

    # ---- the R packages' system libraries and the image that installs them
    def workflow(self, name, text):
        d = self.root / ".github" / "workflows"
        d.mkdir(parents=True, exist_ok=True)
        (d / name).write_text(text)

    def test_plant_geos_from_another_system(self):
        """The drift of 21 December 2026: the same sf from the snapshot, GEOS 3.14.1 from Ubuntu 26.04."""
        self.version("sf", "sf 1.1.3 (GEOS 3.14.1)")
        errs = vl.check_golden(self.root, self.claims)
        self.assertEqual(errs, ["sf: VERSION records GEOS 3.14.1, the lock (r-system) installs 3.12.1"])

    def test_plant_a_system_pin_without_geos(self):
        (self.root / "harness/tools/locks/r-system.txt").write_text("image ubuntu-24.04\n")
        self.assertEqual(vl.check_golden(self.root, self.claims), ["sf: GEOS is not pinned in its lock (r-system)"])

    PLATFORMS = ("on: push\njobs:\n  runner:\n    runs-on: ${{ matrix.os }}\n    strategy:\n      matrix:\n"
                 "        os: [OS, macos-latest, windows-latest]\n    steps:\n      - run: echo\n"
                 "  oracles:\n    runs-on: ${{ matrix.os }}\n    strategy:\n      matrix:\n"
                 "        os: [OS, macos-latest, windows-latest]\n        set: [base, r]\n    steps:\n"
                 "      - uses: ./.github/actions/r-lock\n  differences:\n    runs-on: ubuntu-latest\n")

    def test_plant_r_installed_on_a_moving_image(self):
        """platforms.yml as it was: the matrix's Linux was ubuntu-latest."""
        self.workflow("platforms.yml", self.PLATFORMS.replace("OS", "ubuntu-latest"))
        errs = vl.check_r_runners(self.root)
        self.assertEqual(len(errs), 1, errs)
        self.assertIn("job oracles installs R on ubuntu-latest, not on ubuntu-24.04", errs[0])
        self.workflow("platforms.yml", self.PLATFORMS.replace("OS", "ubuntu-24.04"))
        self.assertEqual(vl.check_r_runners(self.root), [])

    def test_plant_r_installed_on_another_named_image(self):
        self.workflow("oracles.yml", "jobs:\n  run:\n    runs-on: ubuntu-26.04\n    steps:\n"
                                     "      - run: Rscript tools/r_install.R tools/locks/r.txt\n")
        self.assertEqual(len(vl.check_r_runners(self.root)), 1)
        (self.root / "harness/tools/locks/r-system.txt").write_text("GEOS 3.12.1\n")
        self.assertIn("names no runner image", vl.check_r_runners(self.root)[0])

    def test_the_repository_installs_r_on_its_pinned_image(self):
        self.assertEqual(vl.check_r_runners(), [])
        found = {f.name: vl.r_images(f.read_text()) for f in sorted((vl.ROOT / ".github" / "workflows").glob("*.yml"))}
        self.assertEqual(found["platforms.yml"], {"oracles": ["ubuntu-24.04", "macos-latest", "windows-latest"]})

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
