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
from unittest import mock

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

    @unittest.skipUnless(shutil.which("Rscript"), "no R")
    def test_a_failed_cell_that_leaves_an_old_file_fails_the_group(self):
        """The plant: update 51653293033, where igraph's division failed on every small network, the
        old files stayed and the groups ended green. A script of the shared R loop fails on one
        fixture and declines another: with the old files there both are named and the group fails;
        without them the failures are reported and nothing old can pass for new."""
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            for fx in ("ok", "breaks", "declines"):
                (t / "fixtures" / fx).mkdir(parents=True)
                (t / "fixtures" / fx / "meta.json").write_text('{"n": 1, "directed": false, "tags": []}')
                (t / "golden" / "planted" / fx).mkdir(parents=True)
                (t / "golden" / "planted" / fx / "m.csv").write_text("value\n7\n")
            script = t / "r_planted.R"
            script.write_text("""
fixtures_dir <- "%s"; golden_dir <- "%s"
manifest <- list(m = list(oracles = list(planted = list(call = "f"))))
load_fixture <- function(name) list(name = name)
applies <- function(spec, fx) TRUE
write_values <- function(oracle, fixture, variant, values)
  writeLines(c("value", values), file.path(golden_dir, oracle, fixture, paste0(variant, ".csv")))
source("unit.R")
run_oracle("planted", "planted 1", function(variant, spec, fx) {
  if (fx$name == "breaks") stop("planted failure")
  if (fx$name == "declines") return(decline("planted decline"))
  8
})
""" % (t / "fixtures", t / "golden"))
            sys.path.insert(0, str(ROOT / "harness"))
            import run_oracles
            for f in (t / "golden").rglob("m.csv"):
                os.utime(f, (1, 1))
            saved = (run_oracles.HASHES, run_oracles.GOLDEN, oracle_jobs.groups, run_oracles.input_hash,
                     run_oracles.inputs_of)
            run_oracles.input_hash = lambda script, cmd: "planted"     # the script is outside the repository
            run_oracles.inputs_of = lambda script, cmd: {}
            run_oracles.HASHES, run_oracles.GOLDEN = t / "hashes", t / "golden"
            oracle_jobs.groups = lambda: {"plant": [script]}
            try:
                def group():
                    out = io.StringIO()
                    with redirect_stdout(out):
                        rc = oracle_jobs.cmd_run("plant", True, 1, None, None, False)
                    return rc, out.getvalue()
                rc, out = group()
                self.assertEqual(rc, 1, out)
                self.assertIn("old reference output left: planted m on breaks: planted failure", out)
                self.assertIn("old reference output left: planted m on declines: planted decline", out)
                self.assertNotIn("m on ok", out)
                self.assertEqual((t / "golden/planted/ok/m.csv").read_text(), "value\n8\n")
                self.assertEqual(list((t / "hashes").glob("*")), [])       # no input record: it reruns
                for fx in ("breaks", "declines"):
                    (t / "golden/planted" / fx / "m.csv").unlink()
                rc, out = group()
                self.assertEqual(rc, 0, out)
                self.assertNotIn(run_oracles.STALE, out)
            finally:
                (run_oracles.HASHES, run_oracles.GOLDEN, oracle_jobs.groups,
                 run_oracles.input_hash, run_oracles.inputs_of) = saved

    def test_every_loop_s_line_of_a_cell_without_a_value_is_read(self):
        sys.path.insert(0, str(ROOT / "harness"))
        import run_oracles
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / "tool" / "karate" / "m.csv"
            f.parent.mkdir(parents=True)
            f.write_text("value\n1\n")
            now = f.stat().st_mtime
            for line in ("  m on karate: the tool's message", "  declined: m on karate: why",
                         "  refused (declared): m on karate: why", "  declined [tool]: m on karate: why",
                         "  refused [tool]: m on karate: why",
                         "  error: m on karate: ValueError: x",
                         "timing tool m on karate: 0.0 s (error: x)", "timing tool m on karate: 9.0 s (stopped: no end after 9 s)"):
                self.assertEqual(len(run_oracles.left_behind(line, ["tool"], now + 5, Path(t))), 1, line)
                self.assertEqual(run_oracles.left_behind(line, ["tool"], now - 5, Path(t)), [], line)   # written now
                self.assertEqual(run_oracles.left_behind(line, ["other"], now + 5, Path(t)), [], line)
            line = "  declined [other]: m on karate: why"      # the reason of another tool of the same script
            self.assertEqual(run_oracles.left_behind(line, ["tool"], now + 5, Path(t)), [])
            for line in ("timing tool m on karate: 9.0 s (done)", "  m on path5: no file there"):
                self.assertEqual(run_oracles.left_behind(line, ["tool"], now + 5, Path(t)), [], line)

    def test_a_script_stopped_at_its_limit_names_the_cell_under_way(self):
        sys.path.insert(0, str(ROOT / "harness"))
        import run_oracles
        with tempfile.TemporaryDirectory() as t:
            s = Path(t) / "slow_oracle.py"
            said = "import os, time\nfor c in ('tool a karate', 'tool b karate'):\n    open(os.environ['NETORACLES_PROGRESS'], 'a').write(c + '\\n')\n"
            for text, ends in ((said + "time.sleep(60)\n", "in the cell tool b karate"), ("import time\ntime.sleep(60)\n", "min")):
                s.write_text(text)
                with mock.patch.dict(os.environ, {"NETORACLES_SCRIPT_MAX_MINUTES": "0.05"}), \
                        mock.patch.multiple(run_oracles, input_hash=lambda *a: "x", inputs_of=lambda *a: {}):
                    _, status, out = run_oracles.run(s, True, record_oracles=["tool"])
                self.assertIn("FAILED", status)
                self.assertTrue(out.endswith(ends), out)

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
