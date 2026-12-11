"""The hold on the sized tiers (harness/sizes/STAGE): a sized difference is counted, listed
and not blocking while the file exists; blocking without it; a failed regeneration and any
small-corpus difference still block.

    python3 -m unittest discover -s scripts/tests -p 'test_sized_hold.py'
"""
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import oracle_jobs  # noqa: E402

FAILING = [{"file": "golden-sized/igraph/mid_x.json.gz", "entry": "hits", "tier": "sized", "what": "3 cells, unexplained"},
           {"file": "golden-sized/igraph/mid_y.json.gz", "entry": "leading_eigen", "tier": "sized", "what": "1 cells, unexplained"}]


class SizedHold(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.report = self.tmp / "r.json"
        self.report.write_text(json.dumps({"failing": FAILING}))
        self.stage = self.tmp / "STAGE"
        self.stage.write_text("# c\nnon_blocking_until: M\nreason: stage M work\n")

    def verdict(self, status, differs, hold):
        out = io.StringIO()
        return oracle_jobs.sized_verdict("sized-igraph-mid", status, differs, self.report, hold, out), out.getvalue()

    def test_committed_file_names_the_stage(self):
        h = oracle_jobs.sized_hold()
        self.assertEqual(h["non_blocking_until"], "M")
        self.assertTrue(h["reason"])

    def test_difference_reported_not_blocking(self):
        rc, text = self.verdict(0, 1, oracle_jobs.sized_hold(self.stage))
        self.assertEqual(rc, 0)
        self.assertIn("sized: 2 differ, non-blocking until stage M", text)
        self.assertIn("mid_x.json.gz hits", text)
        self.assertIn("mid_y.json.gz leading_eigen", text)

    def test_removing_the_file_restores_blocking(self):
        self.stage.unlink()
        self.assertIsNone(oracle_jobs.sized_hold(self.stage))
        self.assertEqual(self.verdict(0, 1, None)[0], 1)

    def test_only_differences_are_held(self):
        h = oracle_jobs.sized_hold(self.stage)
        self.assertEqual(self.verdict(1, 1, h)[0], 1)   # regeneration failed
        self.assertEqual(self.verdict(0, 2, h)[0], 1)   # comparison did not run
        self.assertEqual(self.verdict(0, 0, h)[0], 0)

    def test_small_tier_difference_still_fails(self):
        # the small groups' compare takes no part in the hold: a differing small golden fails
        # while harness/sizes/STAGE exists, a sized one is the only thing held
        from unittest import mock
        self.assertIsNotNone(oracle_jobs.sized_hold())
        for path, want in (("harness/golden/igraph/small_x.json", 1), ("harness/golden-sized/igraph/mid_x.json.gz", 1)):
            with mock.patch.object(oracle_jobs, "changed_outputs", return_value=[path]), \
                 mock.patch.object(oracle_jobs, "classify", return_value="differs"):
                with mock.patch("sys.stdout", new=io.StringIO()):
                    self.assertEqual(oracle_jobs.cmd_compare(None, None), want)
        # and the sized verdict for a regeneration that reports differences is the held one
        self.assertEqual(self.verdict(0, 1, oracle_jobs.sized_hold())[0], 0)


if __name__ == "__main__":
    unittest.main()
