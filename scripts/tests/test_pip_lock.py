"""harness/tools/pip_lock.py: every package of every Python lock is pinned with the sha256 of its files, and
an installation takes only what the lock holds. Before 23 December 2026 the locks held versions
alone: a dependency missing from a lock (tzdata, of the EoN environment) came at whatever version was
newest, with every check green."""
import subprocess
import sys
import tempfile
import unittest
import zipfile
import hashlib
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "harness" / "tools"))
import pip_lock  # noqa: E402

H = "a" * 64


class PipLock(unittest.TestCase):
    def test_the_locks_are_complete(self):
        self.assertEqual(pip_lock.check(), [])

    def test_plants_in_a_lock(self):
        good = f"# c\nnumpy==2.5.5 \\\n    --hash=sha256:{H}\n"
        self.assertEqual(pip_lock.parse(good)[1], [])
        for text, why in (("numpy==2.5.5\n", "no hash"), (f"numpy>=2 \\\n    --hash=sha256:{H}\n", "not a pinned"),
                          ("numpy==2.5.5 \\\nscipy==1.18.1\n", "is expected"), (good + good, "twice"),
                          (good.replace(H, "abc"), "is expected"), ("# nothing\n", "pins nothing")):
            self.assertIn(why, " ".join(pip_lock.parse(text)[1]), text)

    def test_subset_keeps_the_hashes_and_refuses_an_unknown_package(self):
        text = f"PyYAML==6.0.4 \\\n    --hash=sha256:{H}\nnumpy==2.5.5 \\\n    --hash=sha256:{H}\n"
        self.assertEqual(pip_lock.subset(text, ["pyyaml"]), text[:text.index("numpy")])
        with self.assertRaises(SystemExit):
            pip_lock.subset(text, ["scipy"])

    def test_pip_refuses_other_bytes_and_a_dependency_the_lock_lacks(self):
        """The plant, through pip itself: a wheel under the locked name with other bytes, and one that
        needs a package the lock does not name (no index is asked)."""
        with tempfile.TemporaryDirectory() as d:
            wheel = Path(d) / "planted-1.0-py3-none-any.whl"

            def build(needs=""):
                with zipfile.ZipFile(wheel, "w") as z:
                    z.writestr("planted.py", "")
                    z.writestr("planted-1.0.dist-info/METADATA", f"Metadata-Version: 2.1\nName: planted\nVersion: 1.0\n{needs}")
                    z.writestr("planted-1.0.dist-info/WHEEL", "Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: py3-none-any\n")
                    z.writestr("planted-1.0.dist-info/RECORD", "")
                return hashlib.sha256(wheel.read_bytes()).hexdigest()

            real = subprocess.run
            lock, out = Path(d) / "lock.txt", {}

            def run(cmd, **kw):
                out["p"] = real([*cmd, "--dry-run", "--no-index", "--find-links", d, "--break-system-packages"],
                                capture_output=True, text=True, **kw)
                return out["p"]

            def install(digest):
                lock.write_text(f"planted==1.0 \\\n    --hash=sha256:{digest}\n")
                with mock.patch.object(pip_lock.subprocess, "run", run):
                    return pip_lock.install(lock, []), out["p"].stderr

            code, err = install(build())
            self.assertEqual(code, 0, err)
            code, err = install(H)
            self.assertNotEqual(code, 0)
            self.assertIn("DO NOT MATCH THE HASHES", err)
            code, err = install(build("Requires-Dist: other\n"))
            self.assertNotEqual(code, 0)


if __name__ == "__main__":
    unittest.main()
