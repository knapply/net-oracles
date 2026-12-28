""".github/workflows/runner-base.sh in a repository of its own: a change of a candidate's anchored files
fails on main until runner/anchor_accepted.tsv names their new state; on a branch it is accepted with a warning."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / ".github" / "workflows" / "runner-base.sh"


class Anchor(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.origin, self.w = Path(self.tmp.name) / "origin", Path(self.tmp.name) / "w"
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", self.origin], check=True)
        subprocess.run(["git", "init", "-q", "-b", "main", self.w], check=True)
        self.git("remote", "add", "origin", str(self.origin))
        self.write("cand/pin.toml", "tag = 1\n")
        self.write("cand/entries.toml", "")
        self.write("cand/overlay.yaml", "")
        self.write("cand/expect/budget.toml", "cap = 1\n")
        self.write("runner/anchor_accepted.tsv", "candidate\tdigest\treason\n")
        self.commit("first")
        self.git("push", "-q", "origin", "main")

    def git(self, *a):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=self.w, check=True,
                              capture_output=True, text=True).stdout.strip()

    def write(self, rel, text):
        p = self.w / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)

    def commit(self, msg):
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", msg)

    def merge(self):
        """The branch `b` merged into main and pushed, as main's workflow then checks it out."""
        self.git("checkout", "-q", "main")
        self.git("merge", "-q", "--no-ff", "-m", "merge", "b")
        self.git("push", "-q", "origin", "main")

    def base(self):
        ref = self.git("rev-parse", "--abbrev-ref", "HEAD")
        r = subprocess.run(["bash", SCRIPT, "cand", "base"], cwd=self.w, capture_output=True, text=True,
                           env=dict(os.environ, GITHUB_REF_NAME=ref))
        return r.returncode, dict(ln.split("=", 1) for ln in r.stdout.splitlines()), r.stderr

    def change(self):
        self.git("checkout", "-q", "-b", "b")
        self.write("cand/expect/budget.toml", "cap = 9\n")
        self.commit("raise the cap")
        self.commit("another commit of the branch")

    def test_no_change(self):
        self.git("checkout", "-q", "-b", "b")
        self.write("other", "x")
        self.commit("other")
        self.assertEqual(self.base()[:2], (0, {"dir": "base/cand", "accept": ""}))
        self.merge()
        self.assertEqual(self.base()[:2], (0, {"dir": "base/cand", "accept": ""}))

    def test_a_planted_change_is_accepted_on_a_branch_and_fails_on_main(self):
        self.change()
        rc, out, err = self.base()
        self.assertEqual((rc, out["accept"]), (0, "--accept-expect-change"))
        self.assertIn("::warning title=anchor::", err)
        self.assertEqual((self.w / "base/cand/expect/budget.toml").read_text(), "cap = 1\n")
        self.merge()
        rc, out, err = self.base()
        self.assertEqual(rc, 1)
        self.assertNotIn("accept", out)
        self.assertIn("::error title=anchor::", err)
        self.assertEqual((self.w / "base/cand/expect/budget.toml").read_text(), "cap = 1\n")

    def test_a_named_change_passes_on_main_and_a_later_one_does_not(self):
        self.change()
        digest = self.base()[2].split("<TAB>")[1]
        self.write("runner/anchor_accepted.tsv", f"candidate\tdigest\treason\ncand\t{digest}\tthe cap follows the new rows\n")
        self.commit("name it")
        self.merge()
        self.assertEqual(self.base()[:2], (0, {"dir": "base/cand", "accept": "--accept-expect-change"}))
        self.git("checkout", "-q", "b")
        self.write("cand/expect/budget.toml", "cap = 99\n")
        self.commit("once more")
        self.merge()
        self.assertEqual(self.base()[0], 1)

    def test_a_line_without_a_reason_names_nothing(self):
        self.change()
        digest = self.base()[2].split("<TAB>")[1]
        self.write("runner/anchor_accepted.tsv", f"cand\t{digest}\t\n")
        self.commit("no reason")
        self.merge()
        self.assertEqual(self.base()[0], 1)


if __name__ == "__main__":
    unittest.main()
