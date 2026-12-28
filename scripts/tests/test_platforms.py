"""check (scripts/platforms.py): the recorded platform differences hold. A strict row the data does
not record fails; a recorded difference passes only at its recorded size (a larger one fails, so
a recorded row is not a licence for any value); a recorded differs, removed, unavailable or fails row without a
reason in reasons.tsv fails; and every such row of the committed data has its reason.

    python3 -m pytest -q scripts/tests/test_platforms.py
"""
import contextlib
import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

try:
    import yaml
except ImportError:
    yaml = None

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import platforms  # noqa: E402

PATH = "harness/golden/graphtool/karate/epi_si_discrete.csv"
HEADER = "platform\ttool\tmeasure\tinput\tkind\tmax_abs\tmax_rel\tdetail\n"
ROW = "macos\tgraphtool\tepi_si_discrete\tkarate\tdiffers\t0.00191\t0.00354\t\n"
REASONS = "platform\ttool\tmeasure\treason\nmacos\tgraphtool\tepi_si_discrete\tanother seeded stream\n"


def write_run(d: Path, max_abs: float | None) -> None:
    """A collected run: every platform and set, nothing changed, but one macOS output when
    max_abs is given."""
    for p in platforms.PLATFORMS:
        for s in platforms.SETS:
            files = []
            if p == "macos" and s == "graph-tool" and max_abs is not None:
                files = [{"path": PATH, "kind": "differs", "max_abs": max_abs, "max_rel": 0.0035, "detail": ""}]
            (d / f"platform-{p}-{s}.json").write_text(json.dumps(
                {"os": p, "set": s, "scripts": [], "files": files, "identical": {}}))


class Check(unittest.TestCase):
    def run_check(self, max_abs, data_rows=ROW, reasons=REASONS) -> int:
        with tempfile.TemporaryDirectory() as t:
            run, data = Path(t) / "run", Path(t) / "data"
            run.mkdir()
            data.mkdir()
            write_run(run, max_abs)
            (data / "differences.tsv").write_text(HEADER + data_rows)
            if reasons is not None:
                (data / "reasons.tsv").write_text(reasons)
            return platforms.check(run, data, None)

    def test_recorded_at_its_size_passes(self):
        self.assertEqual(self.run_check(0.00191), 0)
        # the recorded number has three significant digits: a rerun that rounds to it passes
        self.assertEqual(self.run_check(0.0019149), 0)

    def test_smaller_passes(self):
        self.assertEqual(self.run_check(0.0005), 0)

    def test_unrecorded_fails(self):
        self.assertEqual(self.run_check(0.00191, data_rows=""), 1)

    def test_a_cut_list_says_how_many_there_are(self):
        # 107 unrecorded rows were read as 48: the annotations stopped at the fiftieth and did not say so
        with tempfile.TemporaryDirectory() as t:
            run, data = Path(t) / "run", Path(t) / "data"
            run.mkdir()
            data.mkdir()
            write_run(run, 0.0019)
            p = run / "platform-macos-graph-tool.json"
            d = json.loads(p.read_text())
            d["files"] = [{**d["files"][0], "path": f"harness/golden/graphtool/g{i}/epi_si_discrete.csv"} for i in range(250)]
            p.write_text(json.dumps(d))
            (data / "differences.tsv").write_text(HEADER)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(platforms.check(run, data, None), 1)
        lines = out.getvalue().splitlines()
        notes = [x for x in lines if x.startswith("::error")]
        self.assertIn("250 unrecorded", notes[0])
        self.assertIn(f"the first {platforms.ANNOTATED} of them", notes[0])
        self.assertEqual(len(notes), 1 + platforms.ANNOTATED)
        self.assertIn(f"- and {250 - platforms.ROWS_SHOWN} more", lines)

    def test_larger_than_recorded_fails(self):
        # planted: the same row, its difference grown (a broken build, another tool version)
        self.assertEqual(self.run_check(0.0025), 1)
        self.assertEqual(self.run_check(float("nan")), 1)

    def test_without_reason_fails(self):
        # planted: the row recorded, its reason missing
        self.assertEqual(self.run_check(0.00191, reasons=None), 1)
        self.assertEqual(self.run_check(0.00191, reasons="platform\ttool\tmeasure\treason\n"), 1)
        # a reason of another measure does not cover it
        other = "platform\ttool\tmeasure\treason\nmacos\tgraphtool\tepi_sir_discrete\tx\n"
        self.assertEqual(self.run_check(0.00191, reasons=other), 1)

    def test_a_script_that_cannot_run_needs_a_reason(self):
        """Planted: Windows' graph-tool row recorded without why. Its outputs are missing there, and
        data/agreement/platforms.csv says so per entry with this reason, so it may not be empty."""
        row = "windows\tscript:graphtool_oracle.py\t*\t*\tunavailable\t\t\tenvironment graph-tool not installed\n"
        header = "platform\ttool\tmeasure\treason\n"
        self.assertEqual(self.run_check(None, data_rows=row, reasons=header), 1)
        self.assertEqual(self.run_check(None, data_rows=row.replace("unavailable", "fails"), reasons=header), 1)
        why = header + "windows\tscript:graphtool_oracle.py\t*\tno win-64 build on conda-forge\n"
        self.assertEqual(self.run_check(None, data_rows=row, reasons=why), 0)


class Grew(unittest.TestCase):
    def test_rules(self):
        self.assertFalse(platforms.grew(0.001, "0.001"))
        self.assertFalse(platforms.grew(0.001004, "0.001"))     # within the rounding of 3 digits
        self.assertTrue(platforms.grew(0.00101, "0.001"))
        self.assertFalse(platforms.grew(5.0, "inf"))            # nothing to compare with
        self.assertFalse(platforms.grew(5.0, ""))
        self.assertFalse(platforms.grew(None, "0.001"))
        self.assertTrue(platforms.grew(float("nan"), "0.001"))


class CommittedData(unittest.TestCase):
    def test_every_recorded_difference_has_a_reason(self):
        rows = platforms.read_data(platforms.DATA)
        reasons = platforms.read_reasons(platforms.DATA)
        self.assertEqual(platforms.without_reason(rows, reasons), [])

    def test_every_reason_is_used(self):
        # a reason of a measure that no recorded row names is stale
        rows = {(x["platform"], x["tool"], x["measure"]) for x in platforms.read_data(platforms.DATA)}
        stale = sorted(k for k in platforms.read_reasons(platforms.DATA) if k not in rows)
        self.assertEqual(stale, [])


class RerunBand(unittest.TestCase):
    """The comparison is oracle_jobs.classify's, so a side's declared `rerun` band holds on every
    platform: sna's lnam (rerun abs 1e-7, rel 1e-7) passes the 8.9e-8 Windows and 1.9e-8 Linux
    moves, and a move past the band still differs."""

    def test_lnam_band(self):
        path = "harness/golden/sna/karate/network_error_model.csv"
        tol, mode, _, _ = platforms.oj.entry_rules(path)
        self.assertEqual(tol, (1e-7, 1e-7))
        self.assertTrue(platforms.oj._same([["0.1086"]], [[repr(0.1086 + 8.9e-8)]], tol))
        self.assertFalse(platforms.oj._same([["0.1086"]], [[repr(0.1086 + 1e-6)]], tol))
        # a side without a band keeps 1e-9
        tol2, _, _, _ = platforms.oj.entry_rules("harness/golden/sna/karate/lr_qap_y_p.csv")
        self.assertEqual(tol2, (1e-9, 1e-9))


class Retry(unittest.TestCase):
    """platforms-retry reruns a failed run only when a job of it never had a machine (the
    annotation GitHub writes on such a job, as on r (macos-latest) of run 49397793588), and stops
    at attempt platforms.MAX_ATTEMPTS; a run that failed on its own is not rerun."""

    NO_MACHINE = [{"annotation_level": "failure",
                   "message": "The job was not acquired by Runner of type hosted even after multiple attempts"},
                  {"annotation_level": "notice",
                   "message": "Due to capacity constraints, jobs targeting macOS arm64 runners may experience longer queue times."}]
    UNRECORDED = [{"annotation_level": "failure", "message": "unrecorded macos gephi louvain_quality karate differs"}]

    def run_of(self, attempt=1, conclusion="failure"):
        return {"id": 7, "status": "completed", "conclusion": conclusion, "run_attempt": attempt}

    def jobs(self):
        return [{"id": 1, "name": "r (macos-latest)", "conclusion": "cancelled"},
                {"id": 2, "name": "differences", "conclusion": "failure"},
                {"id": 3, "name": "base (macos-latest)", "conclusion": "success"}]

    def test_no_machine_reruns(self):
        rerun, why = platforms.retry_decision(self.run_of(), self.jobs(), {1: self.NO_MACHINE, 2: self.UNRECORDED})
        self.assertTrue(rerun)
        self.assertIn("r (macos-latest)", why)

    def test_own_failure_not_rerun(self):
        rerun, _ = platforms.retry_decision(self.run_of(), self.jobs(), {1: [], 2: self.UNRECORDED})
        self.assertFalse(rerun)

    def test_last_attempt_not_rerun(self):
        rerun, _ = platforms.retry_decision(self.run_of(attempt=platforms.MAX_ATTEMPTS), self.jobs(),
                                            {1: self.NO_MACHINE})
        self.assertFalse(rerun)
        rerun, _ = platforms.retry_decision(self.run_of(attempt=platforms.MAX_ATTEMPTS - 1), self.jobs(),
                                            {1: self.NO_MACHINE})
        self.assertTrue(rerun)

    def test_a_third_attempt_without_a_machine_is_rerun(self):
        """Run 51301722316: base-a and graph-tool on macOS had no machine in attempts 1, 2 and 3, and
        the run ended there, red on main for want of a machine."""
        rerun, why = platforms.retry_decision(self.run_of(attempt=3), self.jobs(), {1: self.NO_MACHINE})
        self.assertTrue(rerun, why)


    def test_success_not_rerun(self):
        rerun, _ = platforms.retry_decision(self.run_of(conclusion="success"), self.jobs(), {1: self.NO_MACHINE})
        self.assertFalse(rerun)

    def test_passed_job_with_notice_not_counted(self):
        # a job that ran and passed keeps its capacity notice; it is not one that had no machine
        jobs = [{"id": 3, "name": "base (macos-latest)", "conclusion": "success"}]
        self.assertEqual(platforms.infra_jobs(jobs, {3: self.NO_MACHINE}), [])


class Workflows(unittest.TestCase):
    """What kept `differences` from ever finishing green on main (21 to 23 December 2026)."""

    WF = Path(__file__).resolve().parent.parent.parent / ".github" / "workflows"

    def test_a_push_to_main_does_not_cancel_the_platforms_run_in_progress(self):
        """macOS jobs wait an hour or more for a machine, so with cancel-in-progress every push to
        main cancelled the run before its differences job: runs 51122061658, 51142096439 and
        51249809958 in a row, and no run of main completed between 21 and 23 December. A run in
        progress on main now finishes; a newer push waits (GitHub keeps the newest waiting run)."""
        import yaml
        wf = yaml.safe_load((self.WF / "platforms.yml").read_text())
        expr = str(wf["concurrency"]["cancel-in-progress"])
        self.assertIn("github.ref != 'refs/heads/main'", expr, "a run on main must not be cancelled by the next push")
        self.assertIn("github.ref", wf["concurrency"]["group"])

    def test_the_retry_workflow_leaves_the_attempt_limit_to_the_script(self):
        """One place holds the limit (platforms.MAX_ATTEMPTS): the workflow's own condition named 3."""
        text = (self.WF / "platforms-retry.yml").read_text()
        self.assertNotIn("run_attempt", text)



class BaseSplit(unittest.TestCase):
    def test_the_two_halves_cover_base_once(self):
        a, b = platforms.set_groups("base-a"), platforms.set_groups("base-b")
        base = sorted(g for g in platforms.oj.groups() if g.startswith("base-"))
        self.assertTrue(a and b)
        self.assertEqual(sorted(a + b), base)
        self.assertFalse(set(a) & set(b))

    def test_a_file_both_halves_report_is_one_row(self):
        f = {"path": "harness/golden/networkx/VERSION", "kind": "version", "max_abs": None, "max_rel": None,
             "detail": "1 -> 2"}
        runs = {("macos", s): {"scripts": [], "files": [f], "identical": {}} for s in ("base-a", "base-b")}
        rows, counts, _ = platforms.rows_of(runs)
        self.assertEqual(len(rows), 1)
        self.assertEqual(counts[("macos", "networkx")]["version"], 1)



@unittest.skipIf(yaml is None, "PyYAML reads the workflow")
class PinnedPack(unittest.TestCase):
    """The job `pack` of platforms.yml: its own shell step, with a `gh` and a scripts/refpack.py of the test's."""

    def setUp(self):
        self.jobs = yaml.safe_load((ROOT / ".github" / "workflows" / "platforms.yml").read_text())["jobs"]

    def pack(self, released: str | None, built: str, pinned: str) -> tuple[int, str]:
        """(exit code, the bytes of dist/) where the release holds `released` (None: not published) and a build writes `built`."""
        step = next(s for s in self.jobs["pack"]["steps"] if s.get("name") == "The pinned reference pack")["run"]
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            (d / "bin").mkdir()
            (d / "scripts").mkdir()
            gh = "exit 1" if released is None else f"printf %s '{released}' > dist/refpack-T.tar.zst"
            (d / "bin" / "gh").write_text(f"#!/bin/sh\n{gh}\n")
            (d / "bin" / "gh").chmod(0o755)
            (d / "scripts" / "refpack.py").write_text(
                "import sys\nassert sys.argv[1:] == ['build', 'T', '--commit', 'C', '--out', 'dist'], sys.argv\n"
                f"open('dist/refpack-T.tar.zst', 'w').write({built!r})\n")
            r = subprocess.run(["bash", "-eo", "pipefail", "-c", step], cwd=d, capture_output=True, text=True, env={
                **os.environ, "PATH": f"{d / 'bin'}:{os.environ['PATH']}", "TAG": "T", "COMMIT": "C", "GITHUB_REPOSITORY": "o/r",
                "SHA": hashlib.sha256(pinned.encode()).hexdigest(), "GITHUB_STEP_SUMMARY": str(d / "summary")})
            got = d / "dist" / "refpack-T.tar.zst"
            return r.returncode, got.read_text() if got.exists() else ""

    def test_a_tag_that_is_not_published_is_built(self):
        self.assertEqual(self.pack(None, "right", "right"), (0, "right"))
        self.assertEqual(self.pack("right", "never built", "right"), (0, "right"))

    def test_other_bytes_than_the_pinned_are_refused(self):
        self.assertEqual(self.pack(None, "wrong", "right")[0], 1)
        self.assertEqual(self.pack("wrong", "right", "right")[0], 1)

    def test_every_platform_verifies_the_pack_of_that_job(self):
        job = self.jobs["runner"]
        self.assertEqual(job["needs"], "pack")
        self.assertNotIn("gh release", json.dumps(job))
        verify = next(s for s in job["steps"] if "runner verify" in s.get("run", ""))
        self.assertIn("--pack-sha256", verify["run"])
        self.assertEqual(verify["env"]["SHA"], "${{ needs.pack.outputs.sha }}")
        up = next(s for s in self.jobs["pack"]["steps"] if "upload-artifact" in s.get("uses", ""))["with"]["name"]
        down = next(s for s in job["steps"] if "download-artifact" in s.get("uses", ""))["with"]["name"]
        self.assertEqual(up, down)
        self.assertFalse(up.startswith("platforms-"), "the job differences collects platforms-*")


if __name__ == "__main__":
    unittest.main()
