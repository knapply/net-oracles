"""A script that does not run is not green (scripts/oracle_jobs.py run --no-skips): a script whose
environment or tool is missing writes nothing, so compare sees no change and its committed outputs
pass as reproduced. The hosted jobs install what a group needs and run with --no-skips, where a
skipped script fails the group; an R script without its package exits with status 3 (skipped), not 0
(ran)."""
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import oracle_jobs  # noqa: E402


class Skips(unittest.TestCase):
    def test_status_of_a_group(self):
        self.assertEqual(oracle_jobs.run_status({"ran": 3}, True), 0)
        self.assertEqual(oracle_jobs.run_status({"ran": 3, "skipped": 1}, False), 0)
        self.assertEqual(oracle_jobs.run_status({"ran": 3, "skipped": 1}, True), 1)
        self.assertEqual(oracle_jobs.run_status({"ran": 3, "FAILED": 1}, False), 1)

    def run_group(self, no_skips):
        """A group of one script whose environment is not installed (the plant)."""
        saved = oracle_jobs.groups
        with tempfile.TemporaryDirectory() as t:
            script = Path(t) / "plant_oracle.py"
            script.write_text("# oracle-env: an-environment-nobody-installed\nraise SystemExit('never runs')\n")
            oracle_jobs.groups = lambda: {"plant": [script]}
            out, err = io.StringIO(), io.StringIO()
            try:
                with redirect_stdout(out), redirect_stderr(err):
                    rc = oracle_jobs.cmd_run("plant", True, 1, None, None, no_skips)
            finally:
                oracle_jobs.groups = saved
                self.undeclared = os.environ.pop("NETORACLES_UNDECLARED", None)
        return rc, out.getvalue(), err.getvalue()

    def test_a_skipped_script_fails_a_hosted_group(self):
        rc, out, err = self.run_group(True)
        self.assertIn("plant_oracle.py: skipped", out)
        self.assertEqual(rc, 1)
        self.assertIn("1 script(s) did not run (--no-skips): plant_oracle.py", err)
        self.assertEqual(self.undeclared, "fail")      # the scripts are told to fail on an undeclared refusal

    def test_a_skipped_script_is_reported_elsewhere(self):
        rc, out, _ = self.run_group(False)
        self.assertIn("plant_oracle.py: skipped", out)
        self.assertEqual(rc, 0)
        self.assertIsNone(self.undeclared)

    def test_the_hosted_jobs_run_with_no_skips(self):
        wf = (ROOT / ".github" / "workflows" / "oracles.yml").read_text()
        self.assertRegex(wf, r"oracle_jobs\.py run \"\$GROUP\" .*--no-skips")

    def test_no_r_script_exits_0_without_its_package(self):
        """An R script that ends with status 0 when its package is missing is recorded as `ran` with
        nothing written."""
        texts = {p.name: p.read_text() for p in sorted((ROOT / "harness" / "oracles").glob("*.R"))}
        self.assertEqual([n for n, s in texts.items() if re.search(r"quit\(status = 0\)", s)], [])
        guard = re.compile(r"not installed[^\n]*\n\s*quit\(status = 3\)")
        self.assertGreaterEqual(sum(len(guard.findall(s)) for s in texts.values()), 16)

    def test_an_r_script_without_its_package_is_skipped(self):
        rscript = shutil.which("Rscript")
        if not rscript:
            self.skipTest("no Rscript")
        have = subprocess.run([rscript, "-e", 'quit(status = if (requireNamespace("tnet", quietly = TRUE)) 0 else 1)'],
                              capture_output=True).returncode
        if have == 0:
            self.skipTest("tnet is installed")
        sys.path.insert(0, str(ROOT / "harness"))
        import run_oracles
        name, status, out = run_oracles.run(ROOT / "harness" / "oracles" / "r_tnet.R", True)
        self.assertEqual(status, "skipped", out)


if __name__ == "__main__":
    unittest.main()
