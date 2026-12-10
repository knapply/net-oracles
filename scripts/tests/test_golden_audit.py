"""scripts/golden_audit.py: a reference output that no script writes any more is flagged.

    python3 -m unittest discover -s scripts/tests -p 'test_golden_audit.py'
"""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import golden_audit as ga  # noqa: E402

ENTRIES = {
    "degree_all": {"oracles": {"networkx": {}, "igraph": {}}},
    "core_k2": {"oracles": {"networkx": {}, "definition/degree_all": {}}},
}
FIXTURES = {"karate", "path5"}


class Audit(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def put(self, oracle, fixture, name):
        p = self.root / "harness" / "golden" / oracle / fixture / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("x\n")
        return p.relative_to(self.root).as_posix()

    def test_read_files_are_not_orphans(self):
        for o, k in (("networkx", "degree_all.csv"), ("igraph", "degree_all.csv"), ("networkx", "core_k2.csv"),
                     ("definition", "degree_all.csv")):
            self.put(o, "karate", k)
        self.put("networkx", "karate", "VERSION")
        self.assertEqual(ga.orphans(self.root, ENTRIES, FIXTURES), [])

    def test_a_golden_nobody_reads_is_flagged_with_its_reason(self):
        a = self.put("pyigraph", "karate", "degree_all.csv")          # oracle left the measure
        b = self.put("networkx", "karate", "degre_all.csv")           # renamed
        c = self.put("networkx", "karate", "gone_measure.csv")        # removed measure
        d = self.put("networkx", "old_fixture", "degree_all.csv")     # removed fixture
        kinds = {p: k for p, k, _ in ga.orphans(self.root, ENTRIES, FIXTURES)}
        self.assertEqual(kinds, {a: "oracle left the measure", b: "renamed measure",
                                 c: "removed measure", d: "removed fixture"})

    def test_check_fails_on_a_new_orphan_and_passes_when_allowed(self):
        p = self.put("pyigraph", "karate", "degree_all.csv")
        self.assertEqual(len(ga.check(self.root, ENTRIES, FIXTURES, {})), 1)
        self.assertEqual(ga.check(self.root, ENTRIES, FIXTURES, {p: ("k", "r")}), [])

    def test_check_fails_on_a_stale_allow_line(self):
        self.put("networkx", "karate", "degree_all.csv")
        bad = ga.check(self.root, ENTRIES, FIXTURES, {"harness/golden/networkx/karate/degree_all.csv": ("k", "r"),
                                                      "harness/golden/networkx/karate/deleted.csv": ("k", "r")})
        self.assertEqual(len(bad), 2)

    def test_unwritten_flags_a_read_file_no_script_wrote(self):
        kept = self.put("networkx", "karate", "degree_all.csv")
        stale = self.put("networkx", "path5", "degree_all.csv")
        orphan = self.put("pyigraph", "karate", "degree_all.csv")
        # the reproduction of B2: the script now declines `karate`, the old (wrong) file stays
        self.assertEqual(ga.unwritten(self.root, ENTRIES, FIXTURES, {stale}), [kept])
        self.assertEqual(ga.unwritten(self.root, ENTRIES, FIXTURES, {stale}, lambda p: "reason"), [])
        self.assertNotIn(orphan, ga.unwritten(self.root, ENTRIES, FIXTURES, set()))   # orphans are the other check

    def test_the_repository_has_no_unlisted_orphan(self):
        oj, entries, fixtures = ga._live()
        if not entries:
            self.skipTest("no PyYAML")
        self.assertEqual(ga.check(ga.ROOT, entries, fixtures, ga.load_allow(ga.ROOT / ga.ALLOW)), [])


if __name__ == "__main__":
    unittest.main()
