"""Planted faults of scripts/oracle_outputs.py (finding B20): the update job of the oracles workflow
applied each group's archive of changed reference outputs, built with `tar ... 2>/dev/null || true`,
and deleted every listed path the archive lacked. A file the archive step failed to read was therefore
deleted from the references, a group that uploaded nothing was left out, and a run whose groups failed
was committed under the same plain title, all with every check green. Each case below is one of those
paths, in a scratch git repository."""
import io
import json
import os
import subprocess
import sys
import tarfile
import tempfile
import shutil
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import oracle_outputs as oo  # noqa: E402


def sh(root, *args):
    return subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, text=True).stdout


class Repo(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)
        sh(self.root, "init", "-q")
        sh(self.root, "config", "user.name", "t")
        sh(self.root, "config", "user.email", "t@t")
        for p, v in {"a/f1/x.csv": "x\n1\n", "a/f1/y.csv": "y\n2\n", "a/f2/z.csv": "z\n3\n"}.items():
            f = self.root / "harness/golden" / p
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(v)
        sh(self.root, "add", "-A")
        sh(self.root, "commit", "-qm", "base")
        self.art = self.root.parent / (self.root.name + "-art")
        self.addCleanup(shutil.rmtree, self.art, True)
        self.base = {p: (self.root / p).read_bytes() for p in sh(self.root, "ls-files").split()}

    def reset(self):
        sh(self.root, "checkout", "-q", "--", ".")
        sh(self.root, "clean", "-qfd")

    def run_group(self, group, change, outcome="success"):
        """Change the tree as a group's scripts would, collect, then restore the checkout."""
        change(self.root)
        man = oo.collect(group, self.art / f"oracles-{group}", outcome, root=self.root)
        self.reset()
        return man

    # ---- the good path
    def test_writes_and_named_deletions_are_applied(self):
        def change(r):
            (r / "harness/golden/a/f1/x.csv").write_text("x\n10\n")
            (r / "harness/golden/a/f3").mkdir()
            (r / "harness/golden/a/f3/n.csv").write_text("n\n5\n")
            (r / "harness/golden/a/f2/z.csv").unlink()
        man = self.run_group("g1", change)
        self.assertEqual(man["deleted"], ["harness/golden/a/f2/z.csv"])
        self.assertEqual(sorted(man["written"]), ["harness/golden/a/f1/x.csv", "harness/golden/a/f3/n.csv"])
        summary, msg = oo.apply(self.art, ["g1"], root=self.root)
        self.assertEqual((self.root / "harness/golden/a/f1/x.csv").read_text(), "x\n10\n")
        self.assertEqual((self.root / "harness/golden/a/f3/n.csv").read_text(), "n\n5\n")
        self.assertFalse((self.root / "harness/golden/a/f2/z.csv").exists())
        self.assertTrue((self.root / "harness/golden/a/f1/y.csv").exists())
        self.assertIn("deleted: harness/golden/a/f2/z.csv (g1)", msg)
        self.assertFalse(any("PARTIAL" in m for m in msg))

    # ---- plants
    def test_plant_archive_lacks_a_changed_file(self):
        """The old update deleted a listed path the archive lacked: here it refuses, changing nothing."""
        self.run_group("g1", lambda r: (r / "harness/golden/a/f1/x.csv").write_text("x\n10\n"))
        tp = self.art / "oracles-g1/outputs-g1.tar.gz"
        with tarfile.open(tp, "w:gz"):
            pass                                   # the archive step read nothing
        with self.assertRaisesRegex(oo.Refused, "missing"):
            oo.apply(self.art, ["g1"], root=self.root)
        self.assertEqual({p: (self.root / p).read_bytes() for p in self.base}, self.base)

    def test_plant_archive_member_has_other_bytes(self):
        self.run_group("g1", lambda r: (r / "harness/golden/a/f1/x.csv").write_text("x\n10\n"))
        tp = self.art / "oracles-g1/outputs-g1.tar.gz"
        with tarfile.open(tp, "w:gz") as t:
            data = b"x\n11\n"
            info = tarfile.TarInfo("harness/golden/a/f1/x.csv")
            info.size = len(data)
            t.addfile(info, io.BytesIO(data))
        with self.assertRaisesRegex(oo.Refused, "other bytes"):
            oo.apply(self.art, ["g1"], root=self.root)

    def test_plant_a_group_uploaded_nothing(self):
        """The old update applied the groups it found: here the whole update refuses."""
        self.run_group("g1", lambda r: (r / "harness/golden/a/f1/x.csv").write_text("x\n10\n"))
        with self.assertRaisesRegex(oo.Refused, "group g2: no outputs-g2.json"):
            oo.apply(self.art, ["g1", "g2"], root=self.root)
        self.assertEqual((self.root / "harness/golden/a/f1/x.csv").read_bytes(), self.base["harness/golden/a/f1/x.csv"])

    def test_plant_unreadable_output_fails_collect(self):
        """`tar ... || true` dropped a file it could not read; collect refuses one that is not a plain file."""
        def change(r):
            (r / "harness/golden/a/f1/x.csv").unlink()
            os.symlink("/etc/hostname", r / "harness/golden/a/f1/x.csv")
        with self.assertRaisesRegex(oo.Refused, "not a plain file"):
            self.run_group("g1", change)

    def test_plant_failed_run_is_named_in_the_commit_message(self):
        self.run_group("g1", lambda r: (r / "harness/golden/a/f1/x.csv").write_text("x\n10\n"), outcome="failure")
        self.run_group("g2", lambda r: None)
        summary, msg = oo.apply(self.art, ["g1", "g2"], root=self.root)
        self.assertTrue(msg[0].startswith("PARTIAL"))
        self.assertIn("g1", msg[0])
        self.assertNotIn("g2", msg[0])

    def test_plant_two_groups_disagree(self):
        self.run_group("g1", lambda r: (r / "harness/golden/a/f1/x.csv").write_text("x\n10\n"))
        self.run_group("g2", lambda r: (r / "harness/golden/a/f1/x.csv").write_text("x\n11\n"))
        with self.assertRaisesRegex(oo.Refused, "written differently"):
            oo.apply(self.art, ["g1", "g2"], root=self.root)

    def test_plant_written_by_one_deleted_by_another(self):
        self.run_group("g1", lambda r: (r / "harness/golden/a/f1/x.csv").write_text("x\n10\n"))
        self.run_group("g2", lambda r: (r / "harness/golden/a/f1/x.csv").unlink())
        with self.assertRaisesRegex(oo.Refused, "deleted by another"):
            oo.apply(self.art, ["g1", "g2"], root=self.root)

    def test_plant_deletion_of_an_untracked_path(self):
        self.run_group("g1", lambda r: None)
        mp = self.art / "oracles-g1/outputs-g1.json"
        man = json.loads(mp.read_text())
        man["deleted"] = ["harness/golden/a/f9/nothing.csv"]
        mp.write_text(json.dumps(man))
        with self.assertRaisesRegex(oo.Refused, "not a tracked file"):
            oo.apply(self.art, ["g1"], root=self.root)

    def test_plant_path_outside_the_reference_directories(self):
        self.run_group("g1", lambda r: None)
        mp = self.art / "oracles-g1/outputs-g1.json"
        man = json.loads(mp.read_text())
        man["deleted"] = ["harness/manifest/x.yaml"]
        mp.write_text(json.dumps(man))
        with self.assertRaisesRegex(oo.Refused, "outside"):
            oo.apply(self.art, ["g1"], root=self.root)

    def test_plant_outputs_of_another_commit(self):
        self.run_group("g1", lambda r: (r / "harness/golden/a/f1/x.csv").write_text("x\n10\n"))
        (self.root / "other").write_text("o")
        sh(self.root, "add", "other")
        sh(self.root, "commit", "-qm", "later")
        with self.assertRaisesRegex(oo.Refused, "outputs of commit"):
            oo.apply(self.art, ["g1"], root=self.root)

    # ---- stage: every applied path reaches the commit, or the update fails loudly
    def first_version(self, r):
        """A new tool's first run (pathpy's probe, run 50087498694): its VERSION and its input record,
        no value file."""
        (r / "harness/golden/p").mkdir()
        (r / "harness/golden/p/VERSION").write_text("p 2.2.0\n")
        (r / "harness/golden/.hashes").mkdir()
        (r / "harness/golden/.hashes/p_oracle.py.json").write_text("{}\n")

    def test_a_new_tools_version_and_record_are_staged(self):
        self.run_group("g1", self.first_version)
        rec = self.art / "applied.json"
        oo.apply(self.art, ["g1"], root=self.root, applied=rec)
        self.assertEqual(oo.stage(rec, root=self.root), 2)
        staged = sh(self.root, "diff", "--cached", "--name-only").split()
        self.assertEqual(sorted(staged), ["harness/golden/.hashes/p_oracle.py.json", "harness/golden/p/VERSION"])

    def test_plant_an_ignore_rule_drops_an_applied_file(self):
        """The plant: a written file that `git add -A` does not take (here an ignore rule matching
        it). Before, the commit step saw an empty staged diff and said "no change"; now it refuses."""
        self.run_group("g1", self.first_version)
        (self.root / ".gitignore").write_text("VERSION\n")
        rec = self.art / "applied.json"
        oo.apply(self.art, ["g1"], root=self.root, applied=rec)
        with self.assertRaisesRegex(oo.Refused, r"applied but not staged.*harness/golden/p/VERSION"):
            oo.stage(rec, root=self.root)

    def test_plant_an_applied_deletion_not_staged(self):
        self.run_group("g1", lambda r: (r / "harness/golden/a/f2/z.csv").unlink())
        rec = self.art / "applied.json"
        oo.apply(self.art, ["g1"], root=self.root, applied=rec)
        sh(self.root, "reset", "-q")                # the removal undone in the index
        (self.root / "harness/golden/a/f2").mkdir(exist_ok=True)
        (self.root / "harness/golden/a/f2/z.csv").write_text("z\n3\n")
        with self.assertRaisesRegex(oo.Refused, "a/f2/z.csv"):
            oo.stage(rec, root=self.root)


class Workflow(unittest.TestCase):
    """Every job of the oracles workflow that puts a run's outputs into the tree does it through
    `apply` and `stage`: the reproduce job unpacked the archives by hand until 23 December 2026."""

    WF = Path(__file__).resolve().parent.parent.parent / ".github" / "workflows" / "oracles.yml"

    def by_hand(self, text: str) -> list[str]:
        return [ln.strip() for ln in text.splitlines()
                if "outputs-" in ln and ("tar " in ln or "unzip" in ln) and not ln.lstrip().startswith("#")]

    def test_no_job_unpacks_an_outputs_archive_by_hand(self):
        text = self.WF.read_text()
        self.assertEqual(self.by_hand(text), [])
        self.assertEqual(text.count("oracle_outputs.py apply "), 2, "the update job and the reproduce job")
        self.assertEqual(text.count("oracle_outputs.py stage "), 2)
        # the plant: the reproduce job's loop as it was
        self.assertEqual(self.by_hand('  [ -f "$d/outputs-$g.tar.gz" ] && tar -xzf "$d/outputs-$g.tar.gz"\n'),
                         ['[ -f "$d/outputs-$g.tar.gz" ] && tar -xzf "$d/outputs-$g.tar.gz"'])


if __name__ == "__main__":
    unittest.main()
