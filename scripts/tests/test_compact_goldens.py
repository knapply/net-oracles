"""Compact goldens hold the same answer as the full ones they stand in for.

Where a full golden is too large for the small tier (a dense non-backtracking operator, a list of
every cycle), the manifest has a compact entry in its place: gmx_non_backtracking_ones (the
positions of the operator's ones) and cyc_*_digest (count and sha256 of the cycle collection in
its `sets` form, harness/common.py sets_digest). These tests read the committed goldens and hold
that, on every fixture where both exist, the compact golden is exactly the full one, and that the
definition and NetworkX digests agree wherever both exist.

    python3 -m unittest discover -s scripts/tests -p 'test_compact_goldens.py'
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
GOLDEN = ROOT / "harness" / "golden"
sys.path.insert(0, str(ROOT / "harness"))
from common import sets_digest  # noqa: E402


def read(path):
    out = []
    with open(path) as fh:
        next(fh)
        for line in fh:
            parts = line.split()
            out.append(float(parts[0]) if len(parts) == 1 else tuple(float(x) for x in parts))
    return out


class SetsDigest(unittest.TestCase):
    def test_order_within_and_between_groups_does_not_count(self):
        self.assertEqual(sets_digest([(0, 1, 2), (3, 1)]), sets_digest([(1, 3), (2, 0, 1)]))

    def test_repeats_count(self):
        self.assertNotEqual(sets_digest([(0, 1)]), sets_digest([(0, 1), (1, 0)]))
        self.assertEqual(sets_digest([(0, 1), (1, 0)])[0], 2.0)

    def test_a_single_value_is_a_group_of_one(self):
        self.assertEqual(sets_digest([4.0]), sets_digest([(4,)]))

    def test_no_groups_is_the_sha256_of_empty_text(self):
        empty = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
        self.assertEqual(sets_digest([]), [0.0] + [float(int(empty[i:i + 8], 16)) for i in range(0, 64, 8)])

    def test_every_number_is_an_exact_integer_below_2_32(self):
        d = sets_digest([(5, 2, 9), (1,), (0, 7)])
        self.assertEqual(len(d), 9)
        self.assertTrue(all(0 <= x < 2 ** 32 and x == int(x) for x in d))


class CommittedGoldens(unittest.TestCase):
    def test_cycle_lists_match_their_digests(self):
        seen = 0
        for p in sorted(GOLDEN.glob("*/*/cyc_*_digest.csv")):
            full = p.with_name(p.name.replace("_digest.csv", ".csv"))
            if full.exists():
                with self.subTest(golden=str(p.relative_to(GOLDEN))):
                    self.assertEqual(sets_digest(read(full)), read(p))
                seen += 1
        self.assertGreater(seen, 0)

    def test_definition_and_networkx_digests_agree(self):
        seen = 0
        for p in sorted((GOLDEN / "definition").glob("*/cyc_*_digest.csv")):
            q = GOLDEN / "networkx" / p.parent.name / p.name
            if q.exists():
                with self.subTest(golden=str(p.relative_to(GOLDEN))):
                    self.assertEqual(read(p), read(q))
                seen += 1
        self.assertGreater(seen, 0)

    def test_dense_non_backtracking_matches_its_ones(self):
        seen = 0
        for p in sorted((GOLDEN / "definition").glob("*/gmx_non_backtracking.csv")):
            ones = p.with_name("gmx_non_backtracking_ones.csv")
            if not ones.exists():
                continue
            vals = read(p)
            k = round(len(vals) ** 0.5)
            with self.subTest(golden=str(p.relative_to(GOLDEN))):
                self.assertEqual(k * k, len(vals))
                self.assertTrue(all(v in (0.0, 1.0) for v in vals))
                self.assertEqual([(float(i // k), float(i % k)) for i, v in enumerate(vals) if v == 1.0],
                                 [v if isinstance(v, tuple) else (v,) for v in read(ones)])
            seen += 1
        self.assertGreater(seen, 0)

    def test_every_fixture_has_the_compact_goldens(self):
        fixtures = [d.name for d in (ROOT / "harness" / "fixtures").iterdir() if (d / "meta.json").exists()]
        for f in fixtures:
            with self.subTest(fixture=f):
                self.assertTrue((GOLDEN / "definition" / f / "gmx_non_backtracking_ones.csv").exists())
                for e in ("cyc_simple_bound4_digest", "cyc_chordless_digest", "cyc_chordless_bound5_digest"):
                    self.assertTrue((GOLDEN / "networkx" / f / f"{e}.csv").exists())


if __name__ == "__main__":
    unittest.main()


class ChordlessSearch(unittest.TestCase):
    """The definition's pruned chordless search (cycles_definition_oracle.chordless_cycles) lists
    exactly the cycles that filtering every cycle (all_cycles, then chordless) keeps, on every
    fixture of at most 15 nodes unbounded and on every older fixture at the bounds 3 to 5. The
    real small networks are left to the goldens: there the filtered enumeration does not end in
    minutes, and the pruned one equals NetworkX's chordless_cycles digest on all nine."""

    def test_pruned_equals_filtered(self):
        sys.path.insert(0, str(ROOT / "harness" / "oracles"))
        import common
        import cycles_definition_oracle as C
        for name in common.fixture_names():
            if name.startswith("real_small_"):
                continue
            fx = common.load_fixture(name)
            for bound in ([None, 5, 4, 3] if fx.n <= C.ENUM_MAX_NODES else [5, 4, 3]):
                with self.subTest(fixture=name, bound=bound):
                    fast = sorted(C.canonical(c, fx.directed) for c in C.chordless_cycles(fx, bound))
                    slow = sorted(C.canonical(c, fx.directed) for c in C.all_cycles(fx, bound)
                                  if C.chordless(fx, c))
                    self.assertEqual(fast, slow)
