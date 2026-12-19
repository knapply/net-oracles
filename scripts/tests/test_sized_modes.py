"""The sized tier knows every comparison mode the manifest allows (harness/common.py
COMPARE_MODES): sized.canonical, which run_sized.pack_task calls on every golden file it folds into
a pack, refused `distribution` (a seed sample, compare: distribution) with "unknown comparison
mode", so a sized job failed whenever a script that serves such an entry ran on the sized
networks. A seed sample's canonical form is the one runner/references.py gives it: the lines
sorted as tuples, the order of the seeds not mattering.

    python3 -m pytest -q scripts/tests/test_sized_modes.py
"""
import gzip
import json
import math
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "harness"))
sys.path.insert(0, str(ROOT / "harness" / "sizes"))
sys.path.insert(0, str(ROOT))
import common  # noqa: E402
import sized  # noqa: E402
from runner import references  # noqa: E402

SAMPLE = [(0.41, 3.0), (0.38, 4.0), (0.41, 2.0), (float("nan"), 1.0), (0.12, 5.0)]


class Modes(unittest.TestCase):
    def test_every_manifest_mode_has_a_canonical_form(self):
        for mode in sorted(common.COMPARE_MODES):
            with self.subTest(mode=mode):
                sized.canonical([1.0, 2.0], mode)

    def test_a_seed_sample_is_sorted_by_line_as_the_runner_sorts_it(self):
        got = sized.canonical(SAMPLE, "distribution")
        want = references.canonical(SAMPLE, "distribution")
        self.assertEqual(len(got), len(want))
        for a, b in zip(got, want):
            self.assertEqual([x if x == x else "nan" for x in a], [x if x == x else "nan" for x in b])
        self.assertEqual(sized.canonical(list(reversed(SAMPLE)), "distribution"), got)
        self.assertTrue(math.isnan(got[-1][0]))
        self.assertEqual(sized.canonical([0.5, 0.25], "distribution"), [(0.25,), (0.5,)])

    def test_a_seed_sample_folds_into_a_pack_and_reads_back(self):
        # what run_sized.pack_task does with one golden file
        rec = sized.record(sized.canonical(SAMPLE, "distribution"))
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "pack.json.gz"
            with gzip.open(p, "wb") as fh:
                fh.write(json.dumps(rec).encode())
            back = json.loads(gzip.open(p).read().decode())
        vals = [sized._dec(v) for v in back["full"]]
        self.assertEqual(len(vals), len(SAMPLE))
        self.assertEqual(vals[0], (0.12, 5.0))

    def test_an_unknown_mode_is_still_refused(self):
        with self.assertRaises(ValueError):
            sized.canonical([1.0], "no_such_mode")


if __name__ == "__main__":
    unittest.main()
