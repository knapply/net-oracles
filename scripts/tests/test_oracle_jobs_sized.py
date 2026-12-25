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

    def test_declined_values_of_a_kept_area_are_kept(self):
        old = pack("definition", "mid_x", {"clique_number": REC, "betweenness": REC}, {})
        new = pack("definition", "mid_x", {}, {"clique_number": DECLINED, "betweenness": DECLINED})
        self.assertEqual(oracle_jobs.carry_over(old, new, self.areas), ["clique_number"])
        self.assertEqual(new["entries"], {"clique_number": REC})
        self.assertEqual(new["skipped"], {"betweenness": DECLINED})   # another area: not kept
        # the pack says which of its values no run recomputed (they are not of its `version`)
        self.assertEqual(list(new["carried"]), ["clique_number"])
        self.assertIn("not recomputed: its script stays with the candidates", new["carried"]["clique_number"])

    def test_a_value_the_script_computed_is_not_replaced(self):
        old = pack("definition", "mid_x", {"clique_number": REC}, {})
        new = pack("definition", "mid_x", {"clique_number": {"full": [2.0]}}, {})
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
        old = pack("definition", "mid_x", {"clique_number": REC}, {})
        new = pack("definition", "mid_x", {}, {"clique_number": "tool error: boom"})
        self.assertEqual(oracle_jobs.carry_over(old, new, self.areas), [])

    def test_nothing_is_carried_from_another_source_file(self):
        old = pack("definition", "real_mid_x", {"clique_number": REC}, {}, sha="aa")
        new = pack("definition", "real_mid_x", {}, {"clique_number": DECLINED}, sha="bb")
        self.assertEqual(oracle_jobs.carry_over(old, new, self.areas), [])
        self.assertEqual(oracle_jobs.carry_over(None, new, self.areas), [])
        self.assertNotIn("clique_number", new["entries"])
        self.assertTrue(new["skipped"]["clique_number"].startswith("not computed on the pinned source file"))

    def test_real_manifest_places_the_dropped_entries(self):
        areas = oracle_jobs.entry_areas()
        for e in ("clique_number", "coreness_all", "louvain_modularity", "max_cliques", "modularity",
                  "modularity_weighted", "louvain_quality_weighted"):
            self.assertEqual(areas.get(e), "subgroups", e)


NOT_ATTEMPTED = "not attempted: the job's time budget of 300 min ended before r_groups.R ran on this fixture"


class NotAttempted(unittest.TestCase):
    """A pair whose script never started (the job's time budget ran out) is not a loss: the
    committed value stays; a pair that ran and failed is still dropped."""
    areas = {"leading_eigen": "communities"}

    def test_a_pair_never_started_keeps_its_committed_value(self):
        old = pack("igraph", "large_x", {"leading_eigen": REC}, {})
        new = pack("igraph", "large_x", {}, {"leading_eigen": NOT_ATTEMPTED})
        self.assertEqual(oracle_jobs.carry_over(old, new, self.areas), ["leading_eigen"])
        self.assertEqual(new["entries"], {"leading_eigen": REC})
        self.assertEqual(new["skipped"], {})

    def test_a_pair_that_ran_and_failed_is_not_kept(self):
        for why in ("no result within 4260 s", "tool error: boom", "rejected by the tool: x"):
            old = pack("igraph", "large_x", {"leading_eigen": REC}, {})
            new = pack("igraph", "large_x", {}, {"leading_eigen": why})
            self.assertEqual(oracle_jobs.carry_over(old, new, self.areas), [], why)
            self.assertIn("leading_eigen", new["skipped"])

    def test_a_never_started_pair_without_a_committed_value_stays_recorded(self):
        old = pack("igraph", "large_x", {}, {})
        new = pack("igraph", "large_x", {}, {"leading_eigen": NOT_ATTEMPTED})
        self.assertEqual(oracle_jobs.carry_over(old, new, self.areas), [])
        self.assertEqual(new["skipped"], {"leading_eigen": NOT_ATTEMPTED})

    def test_run_sized_records_unstarted_tasks(self):
        text = (ROOT / "harness" / "sizes" / "run_sized.py").read_text()
        self.assertIn("unstarted.append(task)", text)
        self.assertIn('"not attempted: the job', text)
        self.assertEqual(oracle_jobs.NOT_ATTEMPTED, "not attempted")


class NotPlanned(unittest.TestCase):
    """A committed value whose pair the current plan no longer includes is recorded as skipped,
    "not planned", and guard-sized accepts it as gone; a missing value of a planned pair is
    still a loss."""

    def dropped(self, o, f, k):
        return "not admitted at this size (size_limit {'nodes': 5000})" if k == "nxp_google" else None

    def test_marks_only_pairs_the_plan_dropped(self):
        old = pack("networkx", "real_mid_x", {"nxp_google": REC, "pagerank": REC}, {}, sha="aa")
        new = pack("networkx", "real_mid_x", {}, {}, sha="aa")
        self.assertEqual(oracle_jobs.mark_unplanned(old, new, self.dropped), ["nxp_google"])
        self.assertTrue(new["skipped"]["nxp_google"].startswith("not planned: "))
        self.assertNotIn("pagerank", new["skipped"])               # still planned: a loss

    def test_nothing_marked_on_another_source_file_or_over_a_recorded_reason(self):
        old = pack("networkx", "real_mid_x", {"nxp_google": REC}, {}, sha="aa")
        self.assertEqual(oracle_jobs.mark_unplanned(old, pack("networkx", "real_mid_x", {}, {}, sha="bb"),
                                                    self.dropped), [])
        new = pack("networkx", "real_mid_x", {}, {"nxp_google": "tool error: boom"}, sha="aa")
        self.assertEqual(oracle_jobs.mark_unplanned(old, new, self.dropped), [])
        self.assertEqual(new["skipped"]["nxp_google"], "tool error: boom")

    def guard(self, old, new):
        return GuardAfterUpdate().guard(old, new)

    def test_guard_accepts_a_planned_out_value_and_still_fails_a_planned_one(self):
        old = pack("networkx", "real_mid_x", {"nxp_google": REC, "pagerank": REC}, {}, sha="aa")
        new = pack("networkx", "real_mid_x", {"pagerank": REC}, {}, sha="aa")
        self.assertEqual(self.guard(old, new), 1)                     # unmarked: a loss
        oracle_jobs.mark_unplanned(old, new, self.dropped)
        self.assertEqual(self.guard(old, new), 0)
        new = pack("networkx", "real_mid_x", {"nxp_google": REC}, {"pagerank": "tool error: boom"}, sha="aa")
        self.assertEqual(self.guard(old, new), 1)                     # a failure is no plan change

    def test_guard_accepts_the_scripts_test_that_there_is_no_one_answer(self):
        why = "no one answer: the largest eigenvalue of a community's modularity matrix is repeated"
        for entry, reason, want in (("leading_eigen", why, 0), ("leading_eigen", "tool error: boom", 1),
                                    ("leading_eigen", "declined: " + why, 1), ("pagerank", why, 1)):
            old = pack("igraph", "real_mid_x", {entry: REC, "density": REC}, {}, sha="aa")
            new = pack("igraph", "real_mid_x", {"density": REC}, {entry: reason}, sha="aa")
            self.assertEqual(self.guard(old, new), want, (entry, reason))      # pagerank declares no uniqueness

    def test_guard_takes_an_na_for_no_value_where_the_script_now_declines(self):
        na = {"full": [None]}
        why = {"nxp_hits": "declined: nx_power_networkx_oracle.py compute: after nx.PowerIterationFailedConvergence"}
        old = pack("networkx", "real_mid_x", {"nxp_hits": na, "pagerank": REC}, {}, sha="aa")
        self.assertEqual(self.guard(old, pack("networkx", "real_mid_x", {"pagerank": REC}, why, sha="aa")), 0)
        self.assertEqual(self.guard(old, pack("networkx", "real_mid_x", {"pagerank": REC}, {}, sha="aa")), 1)   # no reason
        for held in (REC, {"full": [None, 1.0]}, {"full": []}):
            old = pack("networkx", "real_mid_x", {"nxp_hits": held, "pagerank": REC}, {}, sha="aa")
            self.assertEqual(self.guard(old, pack("networkx", "real_mid_x", {"pagerank": REC}, why, sha="aa")), 1)

    def test_the_google_matrix_is_planned_to_5000_nodes_only(self):
        sys.path.insert(0, str(ROOT / "harness"))
        sys.path.insert(0, str(ROOT / "harness" / "sizes"))
        import common
        import sized
        spec = common.load_area("nx_power")["nxp_google"]
        o = spec["oracles"]["networkx"]
        self.assertTrue(sized.admitted("networkx", spec, o, 5000, 25000, "mid"))
        for n in (9600, 10000):
            self.assertFalse(sized.admitted("networkx", spec, o, n, 3 * n, "mid"))
        self.assertTrue(o.get("size_reason"))


class GuardAfterUpdate(unittest.TestCase):
    def run_guard(self, carry):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            rel = "harness/golden-sized/definition/mid_x.json.gz"
            (root / rel).parent.mkdir(parents=True)
            old = pack("definition", "mid_x", {"clique_number": REC, "kept": REC}, {})
            (root / rel).write_bytes(gzip.compress(json.dumps(old).encode()))
            for cmd in (["init", "-q"], ["add", "."], ["-c", "user.name=t", "-c", "user.email=t@example.org",
                                                        "commit", "-q", "-m", "x"]):
                subprocess.run(["git", *cmd], cwd=root, check=True)
            new = pack("definition", "mid_x", {"kept": REC}, {"clique_number": DECLINED})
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



class HostedShards(unittest.TestCase):
    """A sized group split in hosted jobs (limits.yaml `hosted_shards`) covers every fixture of
    its tier exactly once, and its jobs run the split, not the whole tier."""

    def test_the_split_groups_are_in_the_matrix_and_the_whole_group_is_not(self):
        shards = oracle_jobs.hosted_shards()
        self.assertIn("r-large", shards)
        g = oracle_jobs.groups()
        n = shards["r-large"]
        self.assertNotIn("sized-r-large", g)
        self.assertEqual(sorted(x for x in g if x.startswith("sized-r-large-")),
                         sorted(f"sized-r-large-{k}of{n}" for k in range(1, n + 1)))
        self.assertEqual(oracle_jobs.sized_group(f"sized-r-large-3of{n}"), ("r", "large", (3, n)))
        self.assertEqual(oracle_jobs.sized_group("sized-graphtool-mid"), ("graphtool", "mid", None))
        self.assertEqual(oracle_jobs.needs(f"sized-r-large-1of{n}"), "r")
        for bad in ("sized-r-large-0of10", "sized-r-large-11of10", "sized-r-huge"):
            with self.assertRaises(ValueError):
                oracle_jobs.sized_group(bad)

    def test_every_fixture_of_the_tier_is_in_exactly_one_shard(self):
        sys.path.insert(0, str(ROOT / "harness"))
        sys.path.insert(0, str(ROOT / "harness" / "sizes"))
        import gen
        for base, n in oracle_jobs.hosted_shards().items():
            tier = base.rsplit("-", 1)[1]
            names = gen.tier_names(tier)
            self.assertTrue(names)
            shares = [names[k - 1::n] for k in range(1, n + 1)]
            flat = [f for s in shares for f in s]
            self.assertEqual(sorted(flat), names)                  # none missing, none twice
            self.assertTrue(all(shares), f"{base}: a shard with no fixture fails its job")
            # planted: a split that skips a share leaves fixtures out
            self.assertNotEqual(sorted(f for s in shares[1:] for f in s), names)

    def test_a_shard_runs_run_sized_with_its_share(self):
        n = oracle_jobs.hosted_shards()["r-large"]
        seen = []
        saved_run = oracle_jobs.subprocess.run

        class Done:
            returncode = 0

        def fake(cmd, *a, **k):
            seen.append(cmd)
            return Done()
        oracle_jobs.subprocess.run = fake
        try:
            oracle_jobs.run_sized(f"sized-r-large-2of{n}", 4, None, None)
        finally:
            oracle_jobs.subprocess.run = saved_run
        cmd = seen[0]
        self.assertIn("--shard", cmd)
        self.assertEqual(cmd[cmd.index("--shard") + 1], f"2/{n}")
        self.assertEqual(cmd[cmd.index("--jobs") + 1], "2")          # large tier: two scripts at a time
        self.assertEqual([cmd[i + 1] for i, c in enumerate(cmd) if c == "--oracle"], ["igraph", "sna"])

    def test_run_sized_refuses_an_impossible_or_empty_shard(self):
        harness = ROOT / "harness"
        for arg, want in (("11/10", 2), ("0/10", 2), ("40/40", 1)):
            p = subprocess.run([sys.executable, "sizes/run_sized.py", "--tier", "large", "--shard", arg,
                                "--dry-run"], cwd=harness, capture_output=True, text=True)
            self.assertEqual(p.returncode, want, arg + p.stdout + p.stderr)


class NetworkxSubgroupsWritten(unittest.TestCase):
    def test_networkx_subgroups_are_not_carried(self):
        # oracles/subgroups_networkx_oracle.py writes them: a declined value is a loss, not kept
        areas = {"clique_number": "subgroups"}
        old = pack("networkx", "mid_x", {"clique_number": REC}, {})
        new = pack("networkx", "mid_x", {}, {"clique_number": DECLINED})
        self.assertEqual(oracle_jobs.carry_over(old, new, areas), [])
        self.assertNotIn(("networkx", "subgroups"), oracle_jobs.KEPT_WITH_CANDIDATES)


if __name__ == "__main__":
    unittest.main()
