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

    def test_one_version_in_all_locks(self):
        """Until 26 December 2026 packs/ and runner/ held numpy 2.5.4 beside the 2.5.5 of the oracles, with every check green."""
        why = {"numpy": {"old": "needs numpy < 2"}}
        pins = {"main.txt": {"numpy": "2.5.5"}, "packs": {"numpy": "2.5.5"}, "old": {"numpy": "1.26.4"}, "new": {"numpy": "2.5.5"}}
        find = lambda pins, why, envs=("old", "new"): " ".join(pip_lock.versions(pins, set(envs), why))  # noqa: E731
        self.assertEqual(find(pins, why), "")
        self.assertIn("two versions: 2.5.5 in main.txt, 2.5.5 in new, 2.5.4 in packs", find({**pins, "packs": {"numpy": "2.5.4"}}, why))
        self.assertIn("two versions", find(pins, {}))
        self.assertIn("does not differ in new", find(pins, {"numpy": {**why["numpy"], "new": "x"}}))
        self.assertIn("does not differ in new", find(pins, {**why, "scipy": {"new": "x"}}))
        self.assertIn("without a reason", find(pins, {"numpy": {"old": " "}}))
        self.assertIn("no environment", find({**pins, "packs": {"numpy": "2.5.4"}}, {"numpy": {**why["numpy"], "packs": "x"}}))
        for line, bad in (("old.txt numpy", 1), ("old.txt", 1), ("new.txt numpy", 0), ("old.txt scipy", 0)):
            text = f"      - run: python harness/tools/pip_lock.py install harness/oracles/envs/{line}\n"
            self.assertEqual(len(pip_lock.beside({"a.yml": text}, pins, why)), bad, line)

    def test_a_disagreement_planted_in_the_locks_of_the_repository(self):
        import shutil
        with tempfile.TemporaryDirectory() as d:
            for p in pip_lock.locks():
                to = Path(d) / p.relative_to(ROOT)
                to.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(p, to)
            self.assertEqual(pip_lock.check(Path(d)), [])
            p = Path(d) / "packs" / "requirements.txt"
            p.write_text(p.read_text().replace("numpy==2.5.5", "numpy==2.5.4"))
            got = pip_lock.check(Path(d))
            self.assertEqual(len(got), 1, got)
            self.assertIn("numpy stands at two versions", got[0])
            self.assertIn("2.5.4 in packs/requirements.txt", got[0])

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
