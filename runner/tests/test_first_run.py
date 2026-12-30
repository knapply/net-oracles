"""What an author sees who follows runner/JUDGE_YOUR_LIBRARY.md for the first time (runner/tests/first_run_world.py): each
test is a run of a small candidate, right or with one slip, and what the run says of it."""
import unittest
from unittest import mock

from runner import randomized, verify
from runner.judge import Row
from runner.schema import Outcome
from runner.tests.first_run_world import run, write


class Plants(unittest.TestCase):
    """A plant without a row of its kind is not planted and fails nothing; one that a row could carry must be planted."""

    def test_a_selection_without_a_row_of_the_kind_passes_and_says_so(self):
        code, lines, s, _o = run(write('[verify]\nmatching_max = {fn = "matching"}\n[randomized]\nlabel_prop_seeds = {fn = "x"}\n'),
                                 "--fixtures", "kite,pair")
        self.assertEqual((code, s["exit"], s["passed"], s["says"]), (0, 0, True, "passes"), lines[-3:])
        self.assertEqual((s["canaries"], s["canaries_expected"]), (4, 4))        # a report of another load, and a value dropped
        self.assertTrue(any("not planted (no row of their kind agreed in this run" in x and "P1," in x for x in lines), lines)
        self.assertTrue(lines[-1].startswith("verify passes with "), lines[-1])
        self.assertTrue(any(x.startswith("not judged by this command: label_prop_seeds") and "runner randomized" in x for x in lines))

    def test_a_plant_a_passed_row_could_carry_must_be_planted(self):
        cand = write('[verify]\ndegree_all = {fn = "degree"}\n')
        pick = verify._pick_canary
        with mock.patch.object(verify, "_pick_canary", lambda pid, *a, **k: (None, None, None) if pid == "P1" else pick(pid, *a, **k)):
            code, lines, s, _o = run(cand, "--fixtures", "karate")
        self.assertEqual((code, s["exit"], s["passed"]), (1, 1, False))
        self.assertTrue(lines[-1].startswith("verify fails: 1 problem beside the rows, the first: planted wrong answers: P1 "
                                             "planted nowhere"), lines[-1])
        self.assertEqual(run(cand, "--fixtures", "karate")[0], 0)

    def test_the_line_the_code_and_the_summary_agree_on_a_failure(self):
        code, lines, s, _o = run(write('[verify]\ndegree_all = {fn = "degree", loops_once = true}\n'), "--fixtures", "multi_loops_und,karate")
        self.assertEqual((code, s["exit"], s["passed"], s["says"]), (1, 1, False, "fails"))
        self.assertRegex(lines[-1], r"^verify fails: \d+ rows failed")
        self.assertRegex(s["why"][0], r"^\d+ rows failed$")


class RandomizedPlants(unittest.TestCase):
    TARGETS = dict.fromkeys(("RQ", "RDIS", "RCONST", "RTURN", "RUNIF", "RWORST", "RNOND"))

    def rows(self, *names, **info):
        return [Row(f"candidate/e/g/{x}", "randomized", Outcome.match, "", info=dict(info)) for x in names]

    def left(self, rows, whole=True, **targets):
        return set(randomized.not_planted(dict(self.TARGETS, **targets), rows, whole))

    def test_a_method_without_a_reported_quality_owes_no_plant_on_one(self):
        rows = self.rows("determinism", "dominant", "dist:definition", worst_of=False)
        self.assertEqual(self.left(rows), {"RQ", "RWORST"})                  # the other five are owed: a hole each
        self.assertEqual(self.left(self.rows("determinism", "recompute", "dominant", "dist:x", worst_of=True)), set())

    def test_a_narrowed_run_owes_none(self):
        rows = self.rows("determinism", "dominant", "dist:definition", worst_of=False)
        self.assertEqual(self.left(rows, whole=False), set(self.TARGETS))
        self.assertEqual(self.left(rows, whole=False, RDIS=("e", "g")), set(self.TARGETS) - {"RDIS"})


if __name__ == "__main__":
    unittest.main()
