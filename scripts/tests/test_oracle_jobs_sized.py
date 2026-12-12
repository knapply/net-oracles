"""An update of the sized packs keeps the committed values that no regeneration can write
here (carry_over), so that guard-sized passes, and still fails when a value is lost for any
other reason.

    python3 -m unittest discover -s scripts/tests -p 'test_oracle_jobs_sized.py'

Needs PyYAML and git.
"""
import gzip
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import oracle_jobs  # noqa: E402

DECLINED = "declined: the oracle script wrote no value for this input"
SLOW = "no result within 180 s"
REC = {"full": [1.0]}


def pack(oracle, fixture, entries, skipped, sha=None):
    p = {"oracle": oracle, "fixture": fixture, "version": "v", "entries": entries, "skipped": skipped}
    if sha:
        p["source_sha256"] = sha
    return p


class CarryOver(unittest.TestCase):
    areas = {"clique_number": "subgroups", "betweenness": "paths", "triad_census": "core"}

    def test_networkx_subgroups_declined_are_kept(self):
        old = pack("networkx", "mid_x", {"clique_number": REC, "betweenness": REC}, {})
        new = pack("networkx", "mid_x", {}, {"clique_number": DECLINED, "betweenness": DECLINED})
        self.assertEqual(oracle_jobs.carry_over(old, new, self.areas), ["clique_number"])
        self.assertEqual(new["entries"], {"clique_number": REC})
        self.assertEqual(new["skipped"], {"betweenness": DECLINED})   # another area: not kept
        # the pack says which of its values no run recomputed (they are not of its `version`)
        self.assertEqual(list(new["carried"]), ["clique_number"])
        self.assertIn("not recomputed: its script stays with the candidates", new["carried"]["clique_number"])

    def test_a_value_the_script_computed_is_not_replaced(self):
        old = pack("networkx", "mid_x", {"clique_number": REC}, {})
        new = pack("networkx", "mid_x", {"clique_number": {"full": [2.0]}}, {})
        self.assertEqual(oracle_jobs.carry_over(old, new, self.areas), [])
        self.assertEqual(new["entries"]["clique_number"], {"full": [2.0]})
        self.assertNotIn("carried", new)

    def test_hosted_timeout_only_for_the_listed_values(self):
        old = pack("sna", "mid_plc_dir_4000", {"triad_census": REC}, {})
        new = pack("sna", "mid_plc_dir_4000", {}, {"triad_census": SLOW})
        self.assertEqual(oracle_jobs.carry_over(old, new, self.areas), ["triad_census"])
        self.assertIn("slow on hosted runners", new["carried"]["triad_census"])
        old = pack("sna", "mid_other", {"triad_census": REC}, {})
        new = pack("sna", "mid_other", {}, {"triad_census": SLOW})
        self.assertEqual(oracle_jobs.carry_over(old, new, self.areas), [])
        self.assertIn("triad_census", new["skipped"])

    def test_a_tool_failure_is_not_kept(self):
        old = pack("networkx", "mid_x", {"clique_number": REC}, {})
        new = pack("networkx", "mid_x", {}, {"clique_number": "tool error: boom"})
        self.assertEqual(oracle_jobs.carry_over(old, new, self.areas), [])

    def test_nothing_is_carried_from_another_source_file(self):
        old = pack("networkx", "real_mid_x", {"clique_number": REC}, {}, sha="aa")
        new = pack("networkx", "real_mid_x", {}, {"clique_number": DECLINED}, sha="bb")
        self.assertEqual(oracle_jobs.carry_over(old, new, self.areas), [])
        self.assertEqual(oracle_jobs.carry_over(None, new, self.areas), [])
        self.assertNotIn("clique_number", new["entries"])
        self.assertTrue(new["skipped"]["clique_number"].startswith("not computed on the pinned source file"))

    def test_real_manifest_places_the_dropped_entries(self):
        areas = oracle_jobs.entry_areas()
        for e in ("clique_number", "coreness_all", "louvain_modularity", "max_cliques", "modularity",
                  "modularity_weighted", "louvain_quality_weighted"):
            self.assertEqual(areas.get(e), "subgroups", e)


class GuardAfterUpdate(unittest.TestCase):
    def run_guard(self, carry):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            rel = "harness/golden-sized/networkx/mid_x.json.gz"
            (root / rel).parent.mkdir(parents=True)
            old = pack("networkx", "mid_x", {"clique_number": REC, "kept": REC}, {})
            (root / rel).write_bytes(gzip.compress(json.dumps(old).encode()))
            for cmd in (["init", "-q"], ["add", "."], ["-c", "user.name=t", "-c", "user.email=t@example.org",
                                                        "commit", "-q", "-m", "x"]):
                subprocess.run(["git", *cmd], cwd=root, check=True)
            new = pack("networkx", "mid_x", {"kept": REC}, {"clique_number": DECLINED})
            if carry:
                oracle_jobs.carry_over(old, new, {"clique_number": "subgroups"})
            new["entries"]["kept"] = {"full": [9.0]}        # a changed value is no loss
            (root / rel).write_bytes(gzip.compress(json.dumps(new).encode()))
            saved, oracle_jobs.ROOT = oracle_jobs.ROOT, root
            try:
                return oracle_jobs.cmd_guard_sized(False)
            finally:
                oracle_jobs.ROOT = saved

    def test_guard_accepts_recorded_losses_on_a_newly_pinned_file(self):
        old = pack("networkx", "real_mid_x", {"clique_number": REC, "kept": REC}, {})
        new = pack("networkx", "real_mid_x", {"kept": REC}, {"clique_number": "why"}, sha="bb")
        self.assertEqual(self.guard(old, new), 0)
        new["skipped"] = {}                       # lost without a reason: fails
        self.assertEqual(self.guard(old, new), 1)

    def guard(self, old, new):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            rel = "harness/golden-sized/networkx/real_mid_x.json.gz"
            (root / rel).parent.mkdir(parents=True)
            (root / rel).write_bytes(gzip.compress(json.dumps(old).encode()))
            for cmd in (["init", "-q"], ["add", "."], ["-c", "user.name=t", "-c", "user.email=t@example.org",
                                                        "commit", "-q", "-m", "x"]):
                subprocess.run(["git", *cmd], cwd=root, check=True)
            (root / rel).write_bytes(gzip.compress(json.dumps(new).encode()))
            saved, oracle_jobs.ROOT = oracle_jobs.ROOT, root
            try:
                return oracle_jobs.cmd_guard_sized(False)
            finally:
                oracle_jobs.ROOT = saved

    def test_guard_fails_without_carry_over(self):
        self.assertEqual(self.run_guard(False), 1)

    def test_guard_passes_with_carry_over(self):
        self.assertEqual(self.run_guard(True), 0)


if __name__ == "__main__":
    unittest.main()
