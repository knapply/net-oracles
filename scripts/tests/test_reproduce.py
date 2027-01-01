"""reproduce.py: what may explain a cell outside the tolerance. A tool version that moved and a
lock entry that records an old repin explained differences of any size; neither does now."""
import contextlib
import gzip
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import reproduce  # noqa: E402

REPINNED = "real_large_clickstream_ukwiki"      # its lock entry records a repin (previous_sha256)


def small(root: Path, values: str, version: str) -> None:
    d = root / "golden" / "networkx"
    (d / "karate").mkdir(parents=True)
    (d / "karate" / "degree_all.csv").write_text("value\n" + values)
    (d / "VERSION").write_text(version + "\n")


def sized(root: Path, value: float, source: str) -> None:
    d = root / "golden-sized" / "networkx"
    d.mkdir(parents=True)
    pack = {"oracle": "networkx", "fixture": REPINNED, "version": "networkx 3.7", "source_sha256": source,
            "entries": {"density": {"full": [value]}}, "skipped": {}}
    (d / f"{REPINNED}.json.gz").write_bytes(gzip.compress(json.dumps(pack).encode(), mtime=0))


def run(ref: Path, new: Path, tier: str):
    out = io.StringIO()
    report = new / "report.json"
    with contextlib.redirect_stdout(out):
        rc = reproduce.main(["--reference", str(ref), "--candidate", str(new), "--tier", tier,
                             "--report", str(report)])
    return rc, json.loads(report.read_text())


class Causes(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ref, self.new = Path(self.tmp.name, "ref"), Path(self.tmp.name, "new")
        self.ref.mkdir()
        self.new.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def test_equal_values_reproduce_whatever_the_version(self):
        small(self.ref, "16\n9\n", "networkx 3.6")
        small(self.new, "16\n9\n", "networkx 3.7")
        rc, rep = run(self.ref, self.new, "small")
        self.assertEqual((rc, rep["unexplained_cells"]), (0, 0))
        self.assertEqual(rep["versions_moved"], {"networkx": ["networkx 3.6", "networkx 3.7"]})

    def test_a_moved_version_explains_no_difference(self):
        """The plant: a degree that changed from 16 to 1234 between two packs whose VERSION differs."""
        small(self.ref, "16\n9\n", "networkx 3.6")
        small(self.new, "1234\n9\n", "networkx 3.7")
        rc, rep = run(self.ref, self.new, "small")
        self.assertEqual(rc, 1)
        self.assertEqual(rep["unexplained_cells"], 1)
        self.assertEqual(rep["outside"]["by_cause"], {"unexplained": {"files": 1, "cells": 1}})

    def test_a_recorded_repin_excuses_nothing_on_the_same_file(self):
        """The plant: both packs computed on the pinned file of a network the lock records as
        repinned; the value differs."""
        self.assertIn(REPINNED, reproduce.republished())
        sized(self.ref, 0.25, "a" * 64)
        sized(self.new, 0.5, "a" * 64)
        rc, rep = run(self.ref, self.new, "sized")
        self.assertEqual(rc, 1)
        self.assertEqual(rep["failing"][0]["what"], "1 cells, unexplained")

    def test_packs_computed_on_different_files_are_a_changed_input(self):
        sized(self.ref, 0.25, "a" * 64)
        sized(self.new, 0.5, "b" * 64)
        rc, rep = run(self.ref, self.new, "sized")
        self.assertEqual(rc, 0)
        self.assertIn("input changed", rep["outside_files"][0]["cause"])


    def pack(self, root, entries, skipped, source="a" * 64):
        d = root / "golden-sized" / "pyigraph"            # pyigraph's density is planned on the large tier
        d.mkdir(parents=True, exist_ok=True)
        pk = {"oracle": "pyigraph", "fixture": REPINNED, "version": "igraph 1.0", "source_sha256": source,
              "entries": entries, "skipped": skipped}
        (d / f"{REPINNED}.json.gz").write_bytes(gzip.compress(json.dumps(pk).encode(), mtime=0))

    def test_a_committed_value_not_recomputed_fails(self):
        """The plant (review B7): the committed pack has density; the rerun on the same file
        records it as timed out, or as a tool error, or leaves it out: each fails."""
        for skipped in ({"density": "no result within 660 s"}, {"density": "tool error: boom"}, {}):
            with self.subTest(skipped=skipped), tempfile.TemporaryDirectory() as d:
                ref, new = Path(d, "ref"), Path(d, "new")
                self.pack(ref, {"density": {"full": [0.25]}}, {})
                self.pack(new, {}, skipped)
                rc, rep = run(ref, new, "sized")
                self.assertEqual(rc, 1)
                self.assertEqual([x["entry"] for x in rep["lost_values"]], ["density"])
                self.assertIn("committed value not recomputed", rep["failing"][-1]["what"])

    def test_a_value_lost_on_another_source_file_does_not_fail(self):
        self.pack(self.ref, {"density": {"full": [0.25]}}, {})
        self.pack(self.new, {}, {"density": "tool error: boom"}, source="b" * 64)
        rc, rep = run(self.ref, self.new, "sized")
        self.assertEqual((rc, rep["lost_values"]), (0, []))
        self.assertEqual(len(rep["skipped_in_regeneration"]), 1)

if __name__ == "__main__":
    unittest.main()


class GroupSummaries(unittest.TestCase):
    """A summary of groups written before it held every row has no hash of the group sizes, no counts
    of NaN and infinite members, no projections and, with an infinity in it, no hash: the fields a
    regeneration adds are not differences, and every field both sides hold still is compared."""

    def setUp(self):
        sys.path.insert(0, str(ROOT / "harness" / "sizes"))
        import sized as hsized
        self.rows = [(float(i % 7), float("inf") if i == 3 else float(i % 5)) for i in range(1500)]
        self.new = hsized.summarize(self.rows)
        self.old = {k: v for k, v in self.new.items() if k not in reproduce.GROUP_BINDING + ("proj",)}
        self.hsized = hsized

    def cells(self, a, b):
        return reproduce.compare_record({"summary": a}, {"summary": b}, reproduce.Tally(1e-9), "x")

    def test_added_fields_are_not_differences(self):
        self.assertIn("sha", self.new)
        self.assertEqual(self.cells(self.old, self.new), [])

    def test_fields_both_hold_are_compared(self):
        other = list(self.rows)
        other[0] = (5.0, 0.0)
        self.assertTrue(self.cells(self.old, self.hsized.summarize(other)))
        moved = list(self.rows)
        moved[1], moved[2] = moved[1] + moved[2][:1], moved[2][1:]
        out = self.cells(self.new, self.hsized.summarize(moved))
        self.assertTrue(any(w.endswith(" lens") for w, _a, _b in out), out)
        # a summary that already binds its rows cannot lose a field
        self.assertTrue(self.cells(self.new, self.old))

    def test_the_places_of_no_value_are_compared_where_both_sides_tell_them(self):
        from runner import cells
        vals = [0.5 + i for i in range(1500)]
        vals[3], vals[4] = cells.NA, float("nan")
        new = self.hsized.summarize(vals)
        self.assertEqual((new["nan"], new["na"]), (2, 1))
        old = {k: v for k, v in new.items() if k not in ("na", "nas")}
        self.assertEqual(self.cells(old, new), [])              # written before NA was told from NaN
        self.assertTrue(self.cells(new, old))                   # what was told is not lost
        vals[3], vals[4] = vals[4], vals[3]
        self.assertEqual([w for w, _a, _b in self.cells(new, self.hsized.summarize(vals))], ["x nas"])
        full = {"full": [None, 1.0], "na": [0]}
        self.assertEqual(reproduce.compare_record(full, dict(full), reproduce.Tally(1e-9), "x"), [])
        self.assertTrue(reproduce.compare_record(full, {"full": [None, 1.0]}, reproduce.Tally(1e-9), "x"))
