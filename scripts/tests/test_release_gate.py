"""scripts/release_gate.py: a reference pack is released only from a commit on main whose reference
outputs a run of the oracles workflow reproduced (mocked REST answers; no network)."""
import datetime as dt
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import release_gate as rg  # noqa: E402

C = "c" * 40
GROUPS = ["base-1", "env-x", "r", "system"]


class Api:
    def __init__(self, compare="identical", runs=None, night="success"):
        self.compare = compare
        self.night = night
        self.runs = runs or {}          # run id -> (run fields, {job: conclusion})

    def json(self, path):
        if "/compare/main..." in path:
            return {"status": self.compare}
        if "/runs?event=schedule&branch=main" in path:
            return {"workflow_runs": [{"id": 10 ** 12, "event": "schedule", "head_branch": "main", "status": "completed",
                                       "conclusion": self.night,
                                       "created_at": f"{dt.datetime.now(dt.timezone.utc):%Y-%m-%dT%H:%M:%SZ}"}]}
        if "/workflows/oracles.yml/runs?" in path:
            return {"workflow_runs": [dict({"id": i, "head_sha": C, "event": "push", "status": "completed",
                                            "conclusion": "success"}, **r) for i, (r, _) in self.runs.items()]}
        for i, (_, jobs) in self.runs.items():
            if f"/actions/runs/{i}/jobs?" in path:
                return {"jobs": [{"name": n, "conclusion": c} for n, c in jobs.items()]}
        raise AssertionError(path)


def jobs(**over):
    return dict({g: "success" for g in [*GROUPS, "unwritten", "plan"]}, **over)


class Gate(unittest.TestCase):
    def gate(self, api, unverified=None, commit=C):
        return rg.gate(api, commit, GROUPS, unverified)

    def test_a_verified_commit_on_main_passes_and_names_its_run(self):
        ok, line = self.gate(Api(runs={7: ({}, jobs())}))
        self.assertTrue(ok)
        self.assertIn("oracles run 7", line)
        self.assertTrue(self.gate(Api("behind", {7: ({}, jobs())}))[0])

    def test_a_commit_off_main_never_passes(self):
        """The plant: a tag on a branch commit, with a green run of that branch's own workflow."""
        for status in ("ahead", "diverged", None):
            ok, line = self.gate(Api(status, {7: ({}, jobs())}), unverified="in a hurry")
            self.assertFalse(ok)
            self.assertIn("not on main", line)

    def test_a_commit_without_a_run_is_refused(self):
        ok, line = self.gate(Api())
        self.assertFalse(ok)
        self.assertIn("no run of oracles.yml", line)

    def test_a_run_that_failed_or_left_a_group_out_does_not_verify(self):
        """The plants: a group that failed, a run of some groups only, the audit skipped, a run
        still in progress, another event."""
        for run, js in (({"conclusion": "failure"}, jobs(system="failure")),
                        ({}, {k: v for k, v in jobs().items() if k != "r"}),
                        ({}, jobs(unwritten="skipped")),
                        ({"status": "in_progress", "conclusion": None}, jobs()),
                        ({"event": "pull_request"}, jobs())):
            ok, line = self.gate(Api(runs={7: (run, js)}))
            self.assertFalse(ok, (run, js))
            self.assertIn("run 7:", line)

    def test_a_later_green_run_verifies(self):
        api = Api(runs={7: ({"conclusion": "failure"}, jobs(system="failure")), 8: ({}, jobs())})
        self.assertIn("oracles run 8", self.gate(api)[1])

    def test_a_red_nightly_nobody_has_read_blocks_the_release(self):
        """The plant: a verified commit after a nightly fuzz that failed, was cancelled, or has no reason."""
        for night in ("failure", "cancelled"):
            ok, line = self.gate(Api(runs={7: ({}, jobs())}, night=night), unverified="in a hurry")
            self.assertFalse(ok)
            self.assertIn(f"ended in {night}", line)

    def test_an_unverified_release_says_so(self):
        ok, line = self.gate(Api(), unverified="the jar mirror is down; values unchanged since 2026.12.5")
        self.assertTrue(ok)
        self.assertIn("\nNOT VERIFIED", line)
        self.assertIn("the jar mirror is down", line)
        self.assertFalse(self.gate(Api(), unverified="  ")[0])

    def test_a_short_commit_id_is_refused(self):
        self.assertFalse(self.gate(Api(runs={7: ({}, jobs())}), commit="abc123")[0])

    def test_the_release_step_asks_the_gate(self):
        wf = (ROOT / ".github" / "workflows" / "packs.yml").read_text()
        release = wf[wf.index("- name: Release"):]
        self.assertLess(release.index("scripts/release_gate.py"), release.index("gh release create"))
        self.assertEqual(rg.small_groups(), [g for g in rg.oracle_jobs.jobs() if not g.startswith("sized-")])


if __name__ == "__main__":
    unittest.main()
