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
    def __init__(self, *runs, others=()):
        self.runs, self.others = list(runs), dict(others)

    def json(self, path):
        name = path.split("/workflows/")[1].split("/runs?event=schedule&branch=main")[0]
        got = self.runs if name == "fuzz.yml" else self.others.get(name, [run(1, 23, "success")])
        if got is None:
            raise nightly.artifact.Refused("api", "404")
        return {"workflow_runs": got}


def problems(runs, listed=None, now=NOW):
    return nightly.check(nightly.scheduled(Api(*runs)), listed or {}, now)[0]


class Others(unittest.TestCase):
    """Every other schedule, on workflows written here."""
    def problems(self, runs, listed=None, now=NOW, since=None, cron="17 4 * * 1"):
        with tempfile.TemporaryDirectory() as t:
            (Path(t) / "a.yml").write_text(f'on:\n  schedule:\n    - cron: "{cron}"\n')
            (Path(t) / "b.yml").write_text("on:\n  push:\n")
            return nightly.others(Api(others={"a.yml": runs}), listed or {}, now, Path(t), since or {})[0]

    def test_a_young_green_run_passes(self):
        self.assertEqual(self.problems([run(5, 14, "success")]), [])                       # nine days

    def test_a_schedule_that_stopped_fails(self):
        self.assertIn("more than 10 days ago", self.problems([run(5, 13, "success")])[0])
        self.assertIn("more than 4 days ago", self.problems([run(5, 18, "success")], cron="37 5 * * *")[0])
        self.assertIn("no scheduled run on main has ended", self.problems([])[0])
        # a run that waits does not make the last one younger
        self.assertIn("more than", self.problems([run(5, 12, "success"), run(6, 23, None, status="queued")])[0])

    def test_a_red_run_or_one_cut_off_needs_a_reason(self):
        for how in ("failure", "cancelled", "timed_out"):
            self.assertIn(f"ended in {how}", self.problems([run(5, 22, how)])[0])
        self.assertEqual(self.problems([run(5, 22, "failure")], {5: "a reason of some words"}), [])
        self.assertIn("run 5 succeeded", self.problems([run(5, 22, "success")], {5: "a reason of some words"})[0])

    def test_a_new_schedule_is_counted_from_its_day(self):
        for runs in ([], None):                                                             # None: not on main yet
            self.assertEqual(self.problems(runs, since={"a.yml": "2026-12-20"}), [])
        self.assertIn("no run has ended in 10 days", self.problems([], since={"a.yml": "2026-12-01"})[0])
        self.assertRaises(nightly.artifact.Refused, self.problems, None, since={"a.yml": "2026-12-01"})
        self.assertRaises(nightly.artifact.Refused, self.problems, None)
        self.assertIn("more than", self.problems([run(5, 1, "success")], since={"a.yml": "2026-12-20"})[0])
        self.assertIn("no schedule any more", self.problems([run(5, 22, "success")], since={"b.yml": "2026-12-20"})[0])

    def test_a_cron_of_another_kind_needs_its_days(self):
        self.assertRaises(ValueError, self.problems, [], cron="17 4 1 * *")

    def test_every_cron_of_the_workflows_is_seen(self):
        import yaml
        have = {p.name for p in nightly.WORKFLOWS.glob("*.yml")
                if "schedule" in (yaml.safe_load(p.read_text()).get(True) or {})}
        self.assertEqual(set(nightly.schedules()), have)
        self.assertGreaterEqual(len(have), 6)

    def test_a_red_weekly_run_fails_main_and_its_line_is_no_fuzz_line(self):
        api = Api(run(10 ** 12, 23, "success"), others={"oracles.yml": [run(7, 21, "failure")]})
        self.assertIn("oracles.yml: scheduled run 7", nightly.state(api, NOW)[0][0])
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "n.tsv"
            p.write_text(nightly.HEADER + "\n7\t2026-12-21\ta group that lost its runner\n")
            self.assertEqual(nightly.state(api, NOW, p)[0], [])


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
