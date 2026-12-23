"""scripts/nightly.py: a red nightly fuzz fails main's checks until its reason is recorded (mocked REST
answers; no network)."""
import contextlib
import datetime as dt
import io
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import nightly  # noqa: E402

NOW = dt.datetime(2026, 12, 23, 20, tzinfo=dt.timezone.utc)


def run(i, day, conclusion, status="completed", **over):
    return dict({"id": i, "event": "schedule", "head_branch": "main", "status": status, "conclusion": conclusion,
                 "created_at": f"2026-12-{day:02d}T05:37:00Z"}, **over)


class Api:
    def __init__(self, *runs):
        self.runs = list(runs)

    def json(self, path):
        assert "/workflows/fuzz.yml/runs?event=schedule&branch=main" in path, path
        return {"workflow_runs": self.runs}


def problems(runs, listed=None, now=NOW):
    return nightly.check(nightly.scheduled(Api(*runs)), listed or {}, now)[0]


class Nightly(unittest.TestCase):
    def test_a_green_night_passes(self):
        self.assertEqual(problems([run(5, 22, "failure"), run(6, 23, "success")]), [])

    def test_a_planted_red_night_without_a_reason_fails(self):
        for how in ("failure", "cancelled", "timed_out"):
            bad = problems([run(5, 22, "success"), run(6, 23, how)])
            self.assertEqual(len(bad), 1, how)
            self.assertIn("run 6 (2026-12-23) ended in " + how, bad[0])

    def test_a_queued_night_does_not_hide_the_red_one_before_it(self):
        self.assertIn("run 5", problems([run(5, 22, "failure"), run(6, 23, None, status="queued")])[0])

    def test_a_recorded_reason_passes_and_is_printed(self):
        why = "two unknown keys, a repeated singular value, now judged against the subspace"
        got = nightly.check(nightly.scheduled(Api(run(5, 23, "failure"))), {5: why}, NOW)
        self.assertEqual(got[0], [])
        self.assertIn(why, got[1])

    def test_the_reason_of_another_night_does_not_excuse_this_one(self):
        self.assertIn("run 6", problems([run(5, 22, "failure"), run(6, 23, "failure")], {5: "read and fixed since then"})[0])

    def test_nights_that_stopped_running_fail(self):
        self.assertIn("more than", problems([run(5, 12, "success")])[0])
        self.assertIn("has ended", problems([])[0])

    def test_a_line_for_a_run_that_succeeded_or_never_was_fails(self):
        runs = [run(5, 22, "success"), run(7, 23, "success")]
        self.assertIn("run 5 succeeded", problems(runs, {5: "a reason of some words"})[0])
        self.assertIn("run 9 is no scheduled", problems(runs, {9: "a reason of some words"})[0])
        self.assertEqual(problems(runs, {3: "older than the listed runs"}), [])

    def test_only_scheduled_runs_on_main_count(self):
        runs = [run(5, 22, "failure"), run(6, 23, "success", event="push"), run(7, 23, "success", head_branch="x")]
        self.assertIn("run 5", problems(runs)[0])

    def test_malformed_lines_are_refused(self):
        ok = nightly.HEADER + "\n5\t2026-12-22\ttwo unknown keys now fixed\n"
        self.assertEqual(list(nightly.reasons(ok)), [5])
        for bad in ("5\t2026-12-22\tx\n", nightly.HEADER + "\n5\t2026-12-22\tflaky\n",
                    nightly.HEADER + "\n5\ttwo unknown keys now fixed\n", ok + "5\t2026-12-22\ta b c d e\n"):
            with self.assertRaises(ValueError):
                nightly.reasons(bad)

    def test_only_main_answers_for_the_night(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "n.tsv"
            p.write_text(nightly.HEADER + "\n")
            saved, nightly.LIST = nightly.LIST, ROOT / "fuzz" / "nightly.tsv"
            try:
                api = Api(run(10 ** 12, 23, "failure"))
                with contextlib.redirect_stdout(io.StringIO()) as out:
                    self.assertEqual(nightly.main(["check", "--now", "2026-12-23T20:00:00+00:00"], api), 1)
                    self.assertEqual(nightly.main(["check", "--branch", "b", "--now", "2026-12-23T20:00:00+00:00"], api), 0)
                self.assertIn("::error", out.getvalue())
                self.assertIn("::warning", out.getvalue())
            finally:
                nightly.LIST = saved

    def test_the_committed_list_is_well_formed(self):
        nightly.reasons(nightly.LIST.read_text())


if __name__ == "__main__":
    unittest.main()
