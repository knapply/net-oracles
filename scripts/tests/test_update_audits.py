"""The update job of the oracles workflow must be able to bring what its own audits wait for, and nothing
else: planted in a small tree, a value or a VERSION that is not there yet lets the update through, a tree
that is wrong for another reason does not. The workflow's part is read from the file itself."""
import contextlib
import gzip
import io
import json
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import golden_audit as ga  # noqa: E402
import update_audits as ua  # noqa: E402
import version_lock as vl  # noqa: E402

ENTRIES = {"m": {"oracles": {"a": {}, "b": {}}}}
METAS = {"f": {"directed": False}}
CLAIMS = {"a": [("a", "lock.txt", "a")], "b": [("b", "lock.txt", "b")]}


class Tree(unittest.TestCase):
    """Tools a and b, one measure m, one fixture f; `a` moved to 2 in its lock, its values are of 1."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)
        self.write("harness/golden/a/VERSION", "a 1\n")
        self.write("harness/golden/b/VERSION", "b 1\n")
        self.write("harness/golden/b/f/m.csv", "m\n1\n")
        self.lock = {"a": "2", "b": "1"}
        self.valued = []        # the manifest's problems: a side declared undefined that holds a number
        self.audits = {
            "versions": (self.versions, ua.STOP),
            "orphans": (lambda r: ga.check(r, ENTRIES, set(METAS), {}), ua.STOP),
            "manifest": (lambda r: list(self.valued), ua.KNOWN),
            "missing": (lambda r: ga.check_missing(r, ENTRIES, METAS, {}), ua.TELL)}

    def versions(self, root):
        return [f"{t}: VERSION records {v}, the lock installs {self.lock[t]}" for t in "ab"
                if (v := (root / f"harness/golden/{t}/VERSION").read_text().split()[1]) != self.lock[t]]

    def write(self, rel, text):
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)

    def update(self, bring):
        """The two steps of the job around `bring`, which applies the outputs: (exit status, commit message)."""
        before, msg = self.root / "before.json", self.root / "msg.txt"
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(ua.main(["before", "--out", str(before)], self.root, self.audits), 0)
            bring()
            rc = ua.main(["after", "--before", str(before), "--message", str(msg)], self.root, self.audits)
        return rc, msg.read_text()

    def brings_a(self):
        self.write("harness/golden/a/VERSION", "a 2\n")
        self.write("harness/golden/a/f/m.csv", "m\n1\n")

    def test_the_planted_lock_is_red_before_the_update(self):
        got = ua.found(self.root, self.audits)
        self.assertTrue(got["versions"] and got["missing"])

    def test_a_missing_value_and_a_version_that_the_update_brings_go_through(self):
        self.assertEqual(self.update(self.brings_a), (0, ""))

    def test_a_missing_value_the_update_does_not_bring_goes_through_and_is_told(self):
        rc, msg = self.update(lambda: self.write("harness/golden/a/VERSION", "a 2\n"))
        self.assertEqual(rc, 0)
        self.assertIn("missing: 1 to settle", msg)
        self.assertIn("m: a has no reference output on f", msg)

    def test_a_wrong_tree_stops(self):
        self.write("harness/golden/b/f/gone.csv", "gone\n1\n")
        self.assertEqual(self.update(self.brings_a)[0], 1)

    def test_a_file_the_run_wrote_and_nothing_reads_stops(self):
        self.assertEqual(self.update(lambda: (self.brings_a(), self.write("harness/golden/a/f/x.csv", "x\n1\n")))[0], 1)

    def test_a_run_with_the_wrong_version_stops(self):
        self.assertEqual(self.update(lambda: self.write("harness/golden/a/VERSION", "a 3\n"))[0], 1)

    def test_a_version_that_no_run_renewed_stops(self):
        self.lock["b"] = "9"
        self.assertEqual(self.update(self.brings_a)[0], 1)

    def test_a_manifest_problem_stops_only_if_it_was_there_before(self):
        self.valued = ["m: b is declared undefined on f and holds 1"]
        self.assertEqual(self.update(self.brings_a)[0], 1)
        self.assertEqual(self.update(self.valued.clear)[0], 0)
        rc, msg = self.update(lambda: self.valued.append("m: a is declared undefined on f and holds 1"))
        self.assertEqual(rc, 0)
        self.assertIn("a is declared undefined on f", msg)

    def test_an_audit_that_was_not_asked_stops(self):
        stop, _ = ua.judge({}, {"versions": [], "orphans": [], "missing": []}, self.audits)
        self.assertEqual(stop, ["manifest: not judged"])


class StaleList(unittest.TestCase):
    """The line of a sized pack is needed until the update and red after it: the update removes it."""

    def test_the_line_of_a_refreshed_pack_goes_and_the_other_stays(self):
        root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, root, True)
        d = root / "harness" / "golden-sized" / "a"
        d.mkdir(parents=True)
        for pack, v in (("x", "2"), ("y", "1")):
            (d / f"{pack}.json.gz").write_bytes(gzip.compress(json.dumps({"version": f"a {v}"}).encode()))
        stale = root / "harness" / "version_stale.tsv"
        stale.write_text("# why\npack\trecorded\tlocked\na/x.json.gz\ta 1\ta 2\na/y.json.gz\ta 1\ta 2\n")
        keep = vl.SIZED, vl.locked
        self.addCleanup(lambda: (setattr(vl, "SIZED", keep[0]), setattr(vl, "locked", keep[1])))
        vl.SIZED, vl.locked = {"a": ("a", "main", "a")}, lambda lock, package, root=None: "2"
        self.assertEqual(ua.drop_refreshed(root), ["a/x.json.gz"])
        self.assertEqual(stale.read_text(), "# why\npack\trecorded\tlocked\na/y.json.gz\ta 1\ta 2\n")


class Workflow(unittest.TestCase):
    """oracles.yml: what the job `audits` asks in mode update, and the order of the update job."""

    @classmethod
    def setUpClass(cls):
        import yaml
        cls.jobs = yaml.safe_load((ROOT / ".github/workflows/oracles.yml").read_text())["jobs"]

    def asked(self, mode):
        out = []
        for s in self.jobs["audits"]["steps"]:
            m = re.search(r"env\.MODE (==|!=) '(\w+)'", s.get("if", ""))
            if "run" in s and (not m or (m[1] == "==") == (m[2] == mode)):
                out.append(s["run"])
        return "\n".join(out)

    def test_no_audit_before_an_update_waits_for_its_values(self):
        up, verify = self.asked("update"), self.asked("verify")
        for waits in ("check_manifest.py", "golden_audit.py nonnumbers", "golden_audit.py missing", "version_lock.py check"):
            self.assertNotIn(waits, up)
            self.assertIn(waits, verify)
        for tree in ("test_pinned_fetch.py", "golden_audit.py orphans", "oracle_jobs.py jobs --check"):
            self.assertIn(tree, up)
        self.assertIn("scaled_entries.py check", up)            # it runs the definitions on networks of its own and reads no reference
        self.assertEqual(len(re.findall(r"^python", up, re.M)), 5, "a new audit in mode update: can the update's own "
                         "values be what it waits for? Then it belongs in scripts/update_audits.py")

    def test_the_update_needs_the_audits_and_judges_the_tree_before_it_commits(self):
        job = self.jobs["update"]
        self.assertIn("needs.audits.result == 'success'", job["if"])
        runs = [s.get("run", "") for s in job["steps"]]
        at = [next(i for i, r in enumerate(runs) if x in r) for x in
              ("update_audits.py before", "oracle_outputs.py apply", "provenance.py record", "update_audits.py after",
               "git commit")]
        self.assertEqual(at, sorted(at))
        self.assertFalse(any("if" in job["steps"][i] or "continue-on-error" in job["steps"][i] for i in at))


if __name__ == "__main__":
    unittest.main()
