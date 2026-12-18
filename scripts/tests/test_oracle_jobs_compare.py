"""compare (scripts/oracle_jobs.py): a changed reference output is excused as a documented input
only on what the manifest declares for that very oracle, fixture and measure, a bound
(`ge` / `le`) file is still checked for its shape, and a rerun of a deterministic or seeded side
is held to 1e-9 (integers exactly) whatever the candidate's tolerance; only a side marked
`sampled` keeps twice its tolerance.

    python3 -m unittest discover -s scripts/tests -p 'test_oracle_jobs_compare.py'

Needs git.
"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import oracle_jobs  # noqa: E402

OLD = "node,value\n0,4\n1,4\n2,4\n"
CHANGED = "node,value\n0,1234\n1,4\n2,4\n"

ENTRIES = {
    "degree_all": {"tolerance": {"abs": 0, "rel": 0}, "oracles": {
        "networkx": {},
        "networkit": {"undefined_on": ["fx_undef"], "undefined_reason": "x"},
        "igraph": {"differs_when": ["multi"], "reason": "x"},
        "other": {"undefined_when": ["loops"], "undefined_reason": "x"}}},
    "heur": {"compare": "ge", "oracles": {"networkx": {}}},
    # a wide candidate tolerance (an iterative or Monte Carlo measure): only the side marked
    # sampled keeps it on a rerun
    "wide": {"tolerance": {"abs": 0.5, "rel": 0.01}, "oracles": {
        "definition": {},
        "seeded": {"call": "1000 draws, seed 1"},
        "mc": {"sampled": "draws without a seed it controls", "tolerance": {"abs": 0.25, "rel": 0}},
        "flat": {"rerun": {"abs": 1e-7, "rel": 1e-7}, "rerun_reason": "an optimizer on a flat likelihood"}}},
}
TAGS = {"fx_undef": set(), "fx_multi": {"multi", "undirected"}, "fx_loops": {"loops"}, "fx_plain": set()}


class Compare(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.saved = (oracle_jobs.ROOT, oracle_jobs._ENTRIES, dict(oracle_jobs._TAGS))
        oracle_jobs.ROOT = self.root
        oracle_jobs._ENTRIES = ENTRIES
        oracle_jobs._TAGS.clear()
        oracle_jobs._TAGS.update(TAGS)
        self.git("init", "-q")

    def tearDown(self):
        oracle_jobs.ROOT, oracle_jobs._ENTRIES = self.saved[:2]
        oracle_jobs._TAGS.clear()
        oracle_jobs._TAGS.update(self.saved[2])
        self.tmp.cleanup()

    def git(self, *a):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=self.root,
                       check=True, capture_output=True)

    def outcome(self, oracle, fixture, entry, old=OLD, new=CHANGED):
        rel = f"harness/golden/{oracle}/{fixture}/{entry}.csv"
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(old)
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", "x")
        p.write_text(new)
        return oracle_jobs.classify(rel)

    def test_keep_committed_restores_only_rounding_noise(self):
        # An update run commits real changes and fresh records, never last digits within the
        # rerun tolerance: those files get their committed bytes back; a real change stays.
        g = self.root / "harness/golden/networkx/fx_plain"
        g.mkdir(parents=True)
        h = self.root / "harness/golden/.hashes"
        h.mkdir(parents=True)
        (g / "degree_all.csv").write_text(OLD)
        (g / "wide.csv").write_text("value\n0.30000000000000004\n")
        (g / "heur.csv").write_text("value\n3\n")
        (h / "x_oracle.py.json").write_text('{"inputs": "old"}\n')
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "x")
        (g / "degree_all.csv").write_text(CHANGED)
        (g / "wide.csv").write_text("value\n0.3\n")
        (g / "heur.csv").write_text("value\n5\n")
        (h / "x_oracle.py.json").write_text('{"inputs": "new"}\n')
        rep = self.root / "compare.json"
        self.assertEqual(oracle_jobs.cmd_compare(rep, None), 1)
        self.assertEqual((g / "wide.csv").read_text(), "value\n0.3\n")  # compare itself restores nothing
        self.assertEqual(oracle_jobs.cmd_keep_committed(rep, None), 0)
        self.assertEqual((g / "wide.csv").read_text(), "value\n0.30000000000000004\n")
        self.assertEqual((g / "degree_all.csv").read_text(), CHANGED)
        self.assertEqual((g / "heur.csv").read_text(), "value\n3\n")
        self.assertEqual((h / "x_oracle.py.json").read_text(), '{"inputs": "new"}\n')
        import json
        got = {f["path"].rsplit("/", 1)[-1]: f["outcome"] for f in json.loads(rep.read_text())["files"]}
        self.assertEqual(got, {"degree_all.csv": "differs", "wide.csv": "within tolerance", "heur.csv": "bound"})

    def test_an_infinity_matches_only_itself(self):
        tol = (1e-12, 1e-9)
        self.assertTrue(oracle_jobs._close("inf", "inf", tol))
        self.assertFalse(oracle_jobs._close("-inf", "0.5", tol))
        self.assertFalse(oracle_jobs._close("0.5", "inf", tol))
        self.assertFalse(oracle_jobs._close("inf", "-inf", tol))

    def test_another_oracles_undefined_on_does_not_excuse(self):
        # networkit declares fx_undef undefined; the networkx file is a value-checked row
        self.assertEqual(self.outcome("networkx", "fx_undef", "degree_all"), "differs")

    def test_the_oracles_own_undefined_on_excuses(self):
        self.assertEqual(self.outcome("networkit", "fx_undef", "degree_all"), "documented input")

    def test_own_undefined_when_excuses(self):
        self.assertEqual(self.outcome("other", "fx_loops", "degree_all"), "documented input")

    def test_a_convention_difference_reproduces(self):
        self.assertEqual(self.outcome("igraph", "fx_multi", "degree_all"), "differs")

    def test_an_undeclared_entry_is_not_excused(self):
        self.assertEqual(self.outcome("networkit", "fx_undef", "no_such_measure"), "differs")

    def test_a_bound_file_keeps_its_shape(self):
        self.assertEqual(self.outcome("networkx", "fx_plain", "heur", new="node,value\n0,3\n1,5\n2,9\n"), "bound")

    def test_a_bound_file_that_loses_rows_or_turns_non_finite_differs(self):
        self.assertEqual(self.outcome("networkx", "fx_plain", "heur", new="node,value\n0,3\n"), "differs")
        self.assertEqual(self.outcome("networkx", "fx_plain", "heur", new="node,value\n0,nan\n1,5\n2,9\n"), "differs")
        self.assertEqual(self.outcome("networkx", "fx_plain", "heur", new="node,value\n0,x\n1,5\n2,9\n"), "differs")

    def test_a_deterministic_side_drifting_by_1e_6_fails(self):
        """The plant (B15): a deterministic oracle whose rerun moves a value by 1e-6 relative. The
        entry's tolerance (abs 0.5, rel 0.01, doubled before) passed it; the rerun rule does not."""
        old, new = "node,value\n0,0.25\n1,3.5\n", "node,value\n0,0.25\n1,3.5000035\n"
        self.assertEqual(self.outcome("definition", "fx_plain", "wide", old, new), "differs")
        self.assertEqual(self.outcome("seeded", "fx_plain", "wide", old, new), "differs")
        # rounding still passes: 1e-12 relative
        self.assertEqual(self.outcome("definition", "fx_plain", "wide", old,
                                      "node,value\n0,0.25\n1,3.500000000003\n"), "within tolerance")

    def test_a_sampled_side_keeps_twice_its_tolerance(self):
        old = "node,value\n0,0.25\n1,3.5\n"
        self.assertEqual(self.outcome("mc", "fx_plain", "wide", old, "node,value\n0,0.25\n1,3.9\n"),
                         "within tolerance")
        self.assertEqual(self.outcome("mc", "fx_plain", "wide", old, "node,value\n0,0.25\n1,4.1\n"),
                         "differs")  # past twice the side's own abs 0.25

    def test_a_declared_rerun_band_holds_and_nothing_wider(self):
        old = "node,value\n0,-0.058582737032999439\n1,4.7972327116208957\n"
        # run 49143269771's move of sna's lnam on gnp_und_sparse: inside the band, outside 1e-9
        moved = "node,value\n0,-0.058582717706640683\n1,4.7972327173961897\n"
        self.assertEqual(self.outcome("flat", "fx_plain", "wide", old, moved), "within tolerance")
        self.assertEqual(self.outcome("definition", "fx_plain", "wide", old, moved), "differs")
        self.assertEqual(self.outcome("flat", "fx_plain", "wide", old,
                                      "node,value\n0,-0.0585822\n1,4.7972327116208957\n"), "differs")
        self.assertEqual(self.outcome("flat", "fx_plain", "wide", "node,value\n0,7\n",
                                      "node,value\n0,8\n"), "differs")  # integers still exact

    def test_integers_reproduce_exactly(self):
        # 1 in 3e9 is within 1e-9 relative; a count that moves by one is not rounding
        old = "node,value\n0,3000000000\n"
        self.assertEqual(self.outcome("definition", "fx_plain", "wide", old, "node,value\n0,3000000001\n"),
                         "differs")
        self.assertEqual(self.outcome("definition", "fx_plain", "wide", old, "node,value\n0,3000000000.000001\n"),
                         "within tolerance")
        self.assertEqual(self.outcome("mc", "fx_plain", "wide", old, "node,value\n0,3000000001\n"),
                         "within tolerance")

    def compare(self):
        import contextlib
        import io
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = oracle_jobs.cmd_compare(None, None)
        return rc, out.getvalue()

    def test_a_tool_version_that_moved_fails(self):
        """The plant: the rerun writes every value as committed, with another tool version (the lock
        moved, or the run installed something else): the committed outputs would keep naming a
        version that no run confirms."""
        v = self.root / "harness/golden/networkx/VERSION"
        f = self.root / "harness/golden/networkx/fx_plain/degree_all.csv"
        f.parent.mkdir(parents=True)
        v.write_text("networkx 3.6\n")
        f.write_text(OLD)
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "x")
        self.assertEqual(self.compare()[0], 0)
        v.write_text("networkx 3.7\n")
        rc, out = self.compare()
        self.assertEqual(rc, 1)
        self.assertIn("`harness/golden/networkx/VERSION`: networkx 3.6 -> networkx 3.7", out)

    def test_keep_committed_leaves_a_moved_tools_outputs_as_written(self):
        """Run 50221748417: JGraphT's JDK moved, and its three bounds of the new version (allowed by
        the manifest) were put back to the old version's bytes under the new VERSION. A tool whose
        version moved keeps what it wrote; another tool's rerun noise is still restored."""
        g = self.root / "harness/golden/networkx/fx_plain"
        o = self.root / "harness/golden/other/fx_plain"
        g.mkdir(parents=True)
        o.mkdir(parents=True)
        (self.root / "harness/golden/networkx/VERSION").write_text("networkx 3.6\n")
        (g / "heur.csv").write_text("value\n3\n")
        (o / "wide.csv").write_text("value\n0.30000000000000004\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "x")
        (self.root / "harness/golden/networkx/VERSION").write_text("networkx 3.7\n")
        (g / "heur.csv").write_text("value\n5\n")
        (o / "wide.csv").write_text("value\n0.3\n")
        rep = self.root / "compare.json"
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()):
            oracle_jobs.cmd_compare(rep, None)
            self.assertEqual(oracle_jobs.cmd_keep_committed(rep, None), 0)
        self.assertEqual((g / "heur.csv").read_text(), "value\n5\n")              # the new version's bound
        self.assertEqual((o / "wide.csv").read_text(), "value\n0.30000000000000004\n")  # noise restored
        self.assertEqual((self.root / "harness/golden/networkx/VERSION").read_text(), "networkx 3.7\n")

    def test_a_first_version_and_record_are_not_reported_as_no_change(self):
        """Run 50087498694 wrote pathpy's first VERSION and its input record and no value file; the
        summary said "| no change | 0 |". Every changed file is counted now."""
        (self.root / "harness/golden/x").mkdir(parents=True)
        (self.root / "harness/golden/x/keep").write_text("k")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "x")
        rc, out = self.compare()
        self.assertEqual(rc, 0)
        self.assertIn("| no change | 0 |", out)
        (self.root / "harness/golden/pathpy").mkdir()
        (self.root / "harness/golden/pathpy/VERSION").write_text("pathpy 2.2.0\n")
        (self.root / "harness/golden/.hashes").mkdir()
        (self.root / "harness/golden/.hashes/temporal_pathpy_oracle.py.json").write_text("{}\n")
        rc, out = self.compare()
        self.assertNotIn("no change", out)
        self.assertIn("| tool version (VERSION) | 1 |", out)
        self.assertIn("| input record (.hashes) | 1 |", out)
        self.assertIn("`harness/golden/pathpy/VERSION`: (none) -> pathpy 2.2.0", out)

    # ---- the adapter protocol step (protocol-check)
    def protocol(self, emitted, committed, written):
        """The protocol wrote `emitted` for definition/fx_plain/wide.csv; the tree holds `committed`;
        `written`: whether this job's scripts wrote that file."""
        rel = "harness/golden/definition/fx_plain/wide.csv"
        g = self.root / rel
        g.parent.mkdir(parents=True, exist_ok=True)
        g.write_text(committed)
        e = self.root / "emit/definition/fx_plain/wide.csv"
        e.parent.mkdir(parents=True, exist_ok=True)
        e.write_text(emitted)
        wl = self.root / "written.txt"
        wl.write_text(rel + "\n" if written else "")
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()):
            return oracle_jobs.cmd_protocol_check("definition", self.root / "emit", wl)

    BASE = "node,value\n0,0.25\n1,3.5\n"

    def test_protocol_a_file_not_rerun_within_the_rerun_tolerance_passes(self):
        # last digits from another CPU (runs 49880307858, 49966174823): not a failure
        self.assertEqual(self.protocol("node,value\n0,0.25\n1,3.500000000003\n", self.BASE, False), 0)

    def test_protocol_plant_a_file_not_rerun_beyond_the_tolerance_fails(self):
        self.assertEqual(self.protocol("node,value\n0,0.25\n1,3.5000035\n", self.BASE, False), 1)

    def test_protocol_plant_a_written_file_one_byte_off_fails(self):
        # the same last-digit move that passes on a file not rerun fails on one this job wrote
        self.assertEqual(self.protocol("node,value\n0,0.25\n1,3.500000000003\n", self.BASE, True), 1)
        self.assertEqual(self.protocol("node,value\n0,0.25\n1,3.6\n", "node,value\n0,0.25\n1,3.5\n", True), 1)
        self.assertEqual(self.protocol(self.BASE, self.BASE, True), 0)

    def test_protocol_plant_a_file_the_tree_lacks_fails(self):
        self.protocol(self.BASE, self.BASE, False)
        e = self.root / "emit/definition/fx_plain/other.csv"
        e.write_text(self.BASE)
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(oracle_jobs.cmd_protocol_check("definition", self.root / "emit", None), 1)


if __name__ == "__main__":
    unittest.main()


class PrecisionRule(unittest.TestCase):
    def test_a_rerun_of_an_exact_side_is_held_to_1e_9(self):
        tol, _mode, _dw, _u = oracle_jobs.entry_rules("harness/golden/definition/karate/rst_edge_freq.csv")
        # the rerun rule (TOL, 1e-9), far below the old pinv's 5e-5 on karate's first edge
        self.assertEqual(tol, (oracle_jobs.TOL, oracle_jobs.TOL))
        self.assertLess(tol[0], 0.193115234375 - 0.19306451722866702)

    def test_a_seeded_sampler_reproduces(self):
        # 2000 draws of nx.random_spanning_tree with seed = k: a seeded side, not marked sampled, so
        # a rerun is held to 1e-9 although the entry's (candidate's) tolerance is abs 0.025
        tol, _mode, _dw, _u = oracle_jobs.entry_rules("harness/golden/networkx/complete6/rst_edge_freq_nx.csv")
        self.assertEqual(tol, (oracle_jobs.TOL, oracle_jobs.TOL))

    def test_no_side_of_the_manifest_is_wider_unless_marked_sampled(self):
        for key, e in oracle_jobs.entries().items():
            for oracle, oe in (e.get("oracles") or {}).items():
                tol, wide = oracle_jobs.rerun_tolerance(e, oracle)
                if isinstance(oe, dict) and oe.get("rerun"):
                    self.assertTrue(oe.get("rerun_reason"), (key, oracle))
                    self.assertLessEqual(max(tol), 1e-7, (key, oracle))
                elif not (isinstance(oe, dict) and oe.get("sampled")):
                    self.assertEqual((tol, wide), ((oracle_jobs.TOL, oracle_jobs.TOL), False), (key, oracle))
