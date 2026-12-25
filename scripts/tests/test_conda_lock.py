"""The native tools' prefix is pinned (harness/tools/conda_lock.py, harness/tools/oracle_env.sh): an
explicit conda lock per subdir, every package a conda-forge URL with its sha256, and a prefix that
holds anything but its lock is refused. Unpinned, OpenJDK moved from 25.0.1 to 25.0.2 and Octave from
10.3 to 11.3 under the committed outputs in December 2026. Each rule has a plant; the plant through
micromamba itself (a package of other bytes refused) runs where MICROMAMBA names a binary."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "harness" / "tools"))
import conda_lock as cl  # noqa: E402

URL = "https://conda.anaconda.org/conda-forge/linux-64/"
PKGS = [("make", "4.4.1", "h1114479_4", "d6a81e5c142d7be6a992f618097351e7996f81a6295045df3f9b4f498e1066a8"),
        ("openjdk", "25.0.2", "h1602c4f_26", "703aa71462f1b7b8804e1ba6f2663073c47808c693e8a912eb0ce3191ebe90fb")]


def lock_text(pkgs=PKGS):
    return "# test\n@EXPLICIT\n" + "".join(f"{URL}{n}-{v}-{b}.conda#sha256:{h}\n" for n, v, b, h in pkgs)


class Tmp(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.d, True)
        self.lock = self.d / "system-linux-64.conda.lock"
        self.lock.write_text(lock_text())
        self.prefix = self.d / "env"
        (self.prefix / "conda-meta").mkdir(parents=True)
        for n, v, b, h in PKGS:
            self.meta(n, v, b, h)

    def meta(self, n, v, b, h):
        (self.prefix / "conda-meta" / f"{n}-{v}-{b}.json").write_text(json.dumps(
            {"name": n, "version": v, "build": b, "sha256": h, "url": f"{URL}{n}-{v}-{b}.conda"}))


class Installed(Tmp):
    def test_the_prefix_of_its_lock_passes(self):
        self.assertEqual(cl.installed(self.lock, self.prefix), [])

    def test_plant_another_version_installed(self):
        """The drift of December 2026: the same name at another version."""
        (self.prefix / "conda-meta" / "openjdk-25.0.2-h1602c4f_26.json").unlink()
        self.meta("openjdk", "25.0.1", "h0_0", "1" * 64)
        errs = cl.installed(self.lock, self.prefix)
        self.assertTrue(errs and all("openjdk" in e for e in errs), errs)

    def test_plant_other_bytes_under_the_pinned_name(self):
        self.meta("make", "4.4.1", "h1114479_4", "2" * 64)
        self.assertEqual(len(cl.installed(self.lock, self.prefix)), 1)

    def test_plant_a_package_the_lock_does_not_name(self):
        self.meta("octave", "10.3.0", "h0_0", "3" * 64)
        self.assertIn("octave 10.3.0 is installed, the lock does not name it", cl.installed(self.lock, self.prefix)[0])

    def test_plant_a_package_missing(self):
        (self.prefix / "conda-meta" / "make-4.4.1-h1114479_4.json").unlink()
        self.assertIn("make 4.4.1 is in the lock, not installed", cl.installed(self.lock, self.prefix)[0])

    def test_the_cli_refuses(self):
        self.meta("make", "4.4.1", "h1114479_4", "2" * 64)
        r = subprocess.run([sys.executable, str(ROOT / "harness/tools/conda_lock.py"), "installed",
                            str(self.lock), str(self.prefix)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        self.assertIn("refused", r.stderr)


class Format(Tmp):
    def test_the_committed_locks_are_well_formed(self):
        for sd in cl.SPECS:
            self.assertEqual(cl.check(cl.lock_path(sd)), [], sd)
        for name in cl.OWN:
            self.assertEqual(cl.check(cl.LOCKS / name), [], name)

    def test_plant_the_graph_tool_lock_with_an_md5(self):
        """Every line of it had the md5 only until 24 December 2026, and nothing read it."""
        good = (cl.LOCKS / "graph-tool.conda.lock").read_text()
        bad = self.d / "graph-tool.conda.lock"
        bad.write_text(re.sub(r"#sha256:[0-9a-f]{64}", "#" + "0" * 32, good, count=1))
        self.assertEqual(len(cl.check(bad)), 1)
        bad.write_text(good.replace("/graph-tool-4.1-", "/graph-tool-4.0-"))
        self.assertTrue(any("graph-tool: the lock has 4.0" in e for e in cl.check(bad)))

    def test_plant_a_line_without_sha256(self):
        self.lock.write_text(lock_text().replace("#sha256:" + PKGS[0][3], "#538c2493de55d1fe2d90e0adc23d4948"))
        self.assertTrue(cl.parse(self.lock.read_text(), "linux-64")[1])

    def test_plant_another_channel(self):
        self.lock.write_text(lock_text().replace("conda.anaconda.org/conda-forge", "example.org/conda-forge", 1))
        self.assertTrue(cl.parse(self.lock.read_text(), "linux-64")[1])

    def test_plant_another_subdir(self):
        self.assertTrue(cl.parse(lock_text(), "osx-arm64")[1])

    def test_plant_a_pinned_version_moved_in_the_lock(self):
        text = cl.lock_path("linux-64").read_text().replace("/openjdk-25.0.2-", "/openjdk-25.0.3-")
        self.lock.write_text(text)
        self.assertTrue(any("openjdk: the lock has 25.0.3, SPECS pins 25.0.2" in e for e in cl.check(self.lock)))

    def test_oracle_env_installs_the_lock_by_default(self):
        text = (ROOT / "harness/tools/oracle_env.sh").read_text()
        self.assertIn('locks/system-${MM_ASSET#micromamba-}.conda.lock', text)
        self.assertIn('-f "$SYSLOCK"', text)
        self.assertIn('conda_lock.py" installed "$SYSLOCK" "$ORACLE_ENV"', text)


@unittest.skipIf(os.name == "nt", "the plant writes POSIX executables")
class PrefixTools(unittest.TestCase):
    """harness/oracles/system_run.py: java, javac and octave come from the prefix or not at all. On
    macOS conda-forge's OpenJDK keeps java in lib/jvm/bin only, and the PATH named ENV/bin alone
    (joined with ':', which Windows does not read), so macOS and Windows ran the runner's JDK."""

    def setUp(self):
        sys.path.insert(0, str(ROOT / "harness" / "oracles"))
        import system_run
        self.sr = system_run
        self.d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.d, True)
        self.keep = (system_run.ENV, list(system_run._CHECKED), os.environ.get("PATH"), os.environ.get("ORACLE_BOOTSTRAP"))
        self.addCleanup(self.restore)
        system_run.ENV = self.d / "env"
        system_run._CHECKED[:] = [True]                 # the lock check is Installed's
        self.outside = self.d / "runner-jdk"
        self.exe(self.outside / "java")
        os.environ["PATH"] = str(self.outside) + os.pathsep + os.environ.get("PATH", "")

    def restore(self):
        self.sr.ENV, self.sr._CHECKED[:] = self.keep[0], self.keep[1]
        for k, v in (("PATH", self.keep[2]), ("ORACLE_BOOTSTRAP", self.keep[3])):
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    def exe(self, p):
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("#!/bin/sh\n")
        p.chmod(0o755)

    def test_the_prefix_jdk_bin_is_searched(self):
        self.exe(self.sr.ENV / "lib" / "jvm" / "bin" / "java")
        self.assertEqual(self.sr.which("java"), str(self.sr.ENV / "lib" / "jvm" / "bin" / "java"))

    def test_plant_the_runner_jdk_is_refused_in_the_workflows(self):
        os.environ["ORACLE_BOOTSTRAP"] = "1"
        with self.assertRaises(SystemExit) as e:
            self.sr.which("java")
        self.assertIn("outside the pinned prefix", str(e.exception))

    def test_plant_the_runner_jdk_is_missing_elsewhere(self):
        os.environ.pop("ORACLE_BOOTSTRAP", None)
        self.assertIsNone(self.sr.which("java"))


@unittest.skipUnless(os.environ.get("MICROMAMBA"), "MICROMAMBA names no micromamba binary")
class ThroughMicromamba(Tmp):
    """oracle_env.sh with a one-package lock (ORACLE_ENV_LOCK): the pinned bytes install; a lock whose
    sha256 is not the package's is refused and no prefix is left on PATH. Needs the network."""

    def run_env(self, lock):
        home = self.d / "home"
        (home / ".cache").mkdir(parents=True, exist_ok=True)
        shutil.copy(os.environ["MICROMAMBA"], home / ".cache" / "micromamba")
        env = dict(os.environ, HOME=str(home), ORACLE_ENV=str(self.d / "oenv"), ORACLE_ENV_LOCK=str(lock))
        return subprocess.run(["bash", "-c", f"source {ROOT}/harness/tools/oracle_env.sh && command -v make"],
                              capture_output=True, text=True, env=env)

    def test_pinned_installs_and_other_bytes_are_refused(self):
        one = [p for p in cl.parse(cl.lock_path("linux-64").read_text(), "linux-64")[0].items()
               if p[0] in ("make", "libgcc", "libgomp", "_openmp_mutex", "libgcc-ng", "libgcc-devel_linux-64")]
        good = self.d / "good.lock"
        good.write_text("@EXPLICIT\n" + "".join(f"{p['url']}#sha256:{p['sha256']}\n" for _, p in one))
        r = self.run_env(good)
        self.assertEqual(r.returncode, 0, r.stderr[-2000:])
        self.assertTrue(r.stdout.strip().splitlines()[-1].startswith(str(self.d / "oenv")), r.stdout[-500:])
        bad = self.d / "bad.lock"
        bad.write_text(good.read_text().replace("#sha256:d6a81e5c", "#sha256:e6a81e5c"))
        r = self.run_env(bad)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("incorrect SHA256", r.stdout + r.stderr)
        self.assertIn("refused", r.stderr)


if __name__ == "__main__":
    unittest.main()
