"""The input records (harness/golden/.hashes) are deterministic: a script's record names the oracles
it declares, never the VERSION files that moved while it ran. They once did, so a neighbour's VERSION
written at the same time entered the record (bct_oracle.py's named bct, boost and jgrapht), and the
same inputs wrote other bytes depending on what ran beside them."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "harness"))
import run_oracles as ro  # noqa: E402


def scripts():
    return sorted(ro.ORACLES.glob("*_oracle.py")) + sorted(ro.ORACLES.glob("*.R"))


class Records(unittest.TestCase):
    def test_every_script_declares_its_oracles(self):
        self.assertEqual([s.name for s in scripts() if not ro.declared_oracles(s)], [])

    def test_every_committed_record_is_the_one_its_script_writes(self):
        bad = []
        for p in sorted(ro.HASHES.glob("*.json")):
            s = ro.ORACLES / p.name[:-5]
            rec = json.loads(p.read_text())
            # a record without `parts` is older than them: scripts/provenance.py check names it as waiting for an update
            if s.exists() and "parts" in rec and p.read_text() != ro.record_text(rec["inputs"], ro.declared_oracles(s), rec):
                bad.append(p.name)
        self.assertEqual(bad, [])


class Run(unittest.TestCase):
    """run() with the script's process replaced by one that also rewrites a neighbour's VERSION."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.keep = (ro.HASHES, ro.GOLDEN, ro.input_hash, ro.interpreter, ro.subprocess.run)
        self.addCleanup(self.restore)
        ro.GOLDEN = self.tmp / "golden"
        ro.HASHES = ro.GOLDEN / ".hashes"
        ro.input_hash = lambda script, cmd: "f" * 64
        ro.interpreter = lambda script: (["python"], "")
        neighbour = ro.GOLDEN / "boost" / "VERSION"
        neighbour.parent.mkdir(parents=True)

        def fake_run(*a, **k):
            neighbour.write_text("moved\n")          # what a neighbour's run does meanwhile
            return subprocess.CompletedProcess(a, 0, "", "")
        ro.subprocess.run = fake_run

    def restore(self):
        ro.HASHES, ro.GOLDEN, ro.input_hash, ro.interpreter, ro.subprocess.run = self.keep

    def test_the_record_names_the_declared_oracles_only(self):
        script = ro.ORACLES / "bct_oracle.py"
        self.assertEqual(ro.run(script, True)[1].split()[0], "ran")
        first = ro.record_path(script).read_bytes()
        self.assertEqual(json.loads(first)["oracles"], ["bct"])
        ro.run(script, True)
        self.assertEqual(ro.record_path(script).read_bytes(), first)

    def test_plant_a_script_that_declares_no_oracle(self):
        script = self.tmp / "nothing_oracle.py"
        script.write_text("print('no ORACLE line')\n")
        self.assertEqual(ro.run(script, True)[1], "FAILED (no oracle declared)")
        self.assertFalse(ro.record_path(script).exists())


if __name__ == "__main__":
    unittest.main()
