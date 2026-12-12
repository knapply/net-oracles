"""compare (scripts/oracle_jobs.py): a changed reference output is excused as a documented input
only on what the manifest declares for that very oracle, fixture and measure, and a bound
(`ge` / `le`) file is still checked for its shape.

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


if __name__ == "__main__":
    unittest.main()


class PrecisionRule(unittest.TestCase):
    def test_a_rerun_of_an_exact_side_is_held_to_its_precision(self):
        tol, _mode, _dw, _u = oracle_jobs.entry_rules("harness/golden/definition/karate/rst_edge_freq.csv")
        # the floor of the rerun rule (TOL, 1e-9), far below the old pinv's 5e-5 on karate's first edge
        self.assertEqual(tol[0], oracle_jobs.TOL)
        self.assertLess(tol[0], 0.193115234375 - 0.19306451722866702)
        tol, _mode, _dw, _u = oracle_jobs.entry_rules("harness/golden/networkx/complete6/rst_edge_freq_nx.csv")
        self.assertGreaterEqual(tol[0], 0.05)  # a sampled side keeps its sampling tolerance
