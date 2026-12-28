"""References and comparison modes: pure functions, no candidate."""
import hashlib
import math
import os
import tempfile
import unittest

from runner import cells, references as refs, schema, verify

NAN = float("nan")
INF = math.inf


class ModeTests(unittest.TestCase):
    def test_plain_vector_stays_plain(self):
        self.assertEqual(refs.mode_values([1, 2.5, (3.0,)], "values"), [1.0, 2.5, 3.0])

    def test_groups_carry_their_shape(self):
        a = refs.mode_values([(1.0, 2.0), (3.0,)], "values")
        b = refs.mode_values([(1.0,), (2.0, 3.0)], "values")
        self.assertEqual(a, [-math.inf, 2.0, 2.0, 1.0, 2.0, 1.0, 3.0])
        self.assertNotEqual(a, b)

    def test_sorted_and_nan_last(self):
        self.assertEqual(refs.canonical([3, NAN, 1], "sorted")[:2], [1, 3])
        self.assertTrue(refs.canonical([3, NAN, 1], "sorted")[2] != refs.canonical([3, NAN, 1], "sorted")[2])

    def test_partition_relabels_by_first_appearance(self):
        self.assertEqual(refs.canonical([7.0, 7.0, 2.0, 7.0, 9.0], "partition"), [0.0, 0.0, 1.0, 0.0, 2.0])
        self.assertEqual(refs.canonical([5.0, 1.0, 5.0], "partition"), refs.canonical([2.0, 8.0, 2.0], "partition"))

    def test_sets_ignore_order_inside_and_between_groups(self):
        a = refs.mode_values([(3.0, 1.0), (2.0,)], "sets")
        b = refs.mode_values([(2.0,), (1.0, 3.0)], "sets")
        self.assertEqual(a, b)

    def test_lines_selects_in_order(self):
        self.assertEqual(refs.lines_of([1.0, (2.0, 3.0), 4.0], [2, 1]), [4.0, 2.0, 3.0])

    def test_unknown_mode(self):
        with self.assertRaises(ValueError):
            refs.canonical([1], "median")


class GoldenTests(unittest.TestCase):
    def test_parse_na_empty_group_and_missing_file(self):
        d = tempfile.mkdtemp()
        p = os.path.join(d, "x.csv")
        with open(p, "w") as f:
            f.write("value\n1\nNA\n2 3\n\n")
        v = refs.parse_golden(p)
        self.assertEqual(v[0], 1.0)
        self.assertTrue(v[1] != v[1])
        self.assertEqual(v[2:], [(2.0, 3.0), ()])
        self.assertIsNone(refs.parse_golden(os.path.join(d, "nope.csv")))

    def test_golden_source_follows_convention_checks(self):
        self.assertEqual(refs.golden_source("sna", "betweenness"), ("sna", "betweenness"))
        self.assertEqual(refs.golden_source("sna/degree_all", "degree_all__sna"), ("sna", "degree_all"))

    def test_reference_record_is_valid_and_carries_provenance(self):
        flat = [1.0, math.inf, 3.0]
        g = {"id": "karate", "sha256": "a" * 64, "n": 34, "m": 78}
        rec = refs.reference_record(key="b" * 64, oracle="igraph", version="v", pin="c" * 40, graph=g,
                                    variant="degree", path_rel="golden/igraph/karate/degree.csv",
                                    file_sha="d" * 64, mode="values", lines=None, flat=flat,
                                    blob=schema.values_digest(flat), run={"id": "r", "commit": None, "started": "t",
                                                                           "cache": "miss", "origin_run": None},
                                    host={"machine": "m", "pool": "p", "cpus": 1, "calib": None})
        self.assertEqual(schema.validate_record(rec), [])
        self.assertEqual(rec["ref"]["digest"], "d" * 64)
        self.assertIn("@" + "c" * 40, rec["ref"]["id"])
        self.assertEqual(rec["lane"], "golden")


class OrderedTests(unittest.TestCase):
    def test_ge_and_le(self):
        tol = {"abs": 0.0, "rel": 1e-9}
        self.assertEqual(verify.ordered_outcome("ge", [5.0, 3.0], [4.0, 3.0], tol)[0], "match")
        self.assertEqual(verify.ordered_outcome("ge", [3.0], [4.0], tol)[0], "mismatch.value")
        self.assertEqual(verify.ordered_outcome("le", [3.0], [4.0], tol)[0], "match")
        self.assertEqual(verify.ordered_outcome("le", [5.0], [4.0], tol)[0], "mismatch.value")
        self.assertEqual(verify.ordered_outcome("le", [5.0], [4.0, 1.0], tol)[0], "mismatch.shape")
        self.assertEqual(verify.ordered_outcome("ge", [NAN], [1.0], tol)[0], "mismatch.value")
        # M2: a one-sided row needs finite values on both sides, or no value on both, said alike
        for a, b in ((NAN, 4.0), (4.0, NAN), (NAN, cells.NA), (cells.NA, NAN), (0.0, cells.NA), (INF, 4.0), (-INF, 4.0), (4.0, INF),
                     (INF, INF)):
            for mode in ("ge", "le"):
                self.assertEqual(verify.ordered_outcome(mode, [a], [b], tol)[0], "mismatch.value", (mode, a, b))
        for x in (NAN, cells.NA):
            for mode in ("ge", "le"):
                self.assertEqual(verify.ordered_outcome(mode, [x, 3.0], [x, 3.0], tol)[0], "match", (mode, x))
                self.assertEqual(verify.ordered_outcome(mode, [x, x], [x, 3.0], tol)[0], "mismatch.value", (mode, x))

    def test_where_no_value_exists_only_na_answers(self):
        """The tour bounds on two_triangles_isolate: the reference is NA (no tour), and no answer,
        NA itself included, was accepted (replay run 51696135289)."""
        tol, na = {"abs": 0.0, "rel": 1e-9}, cells.NA
        for mode in ("ge", "le"):
            for other in (None, {"abs": 0.0, "rel": 8.0}):
                self.assertEqual(verify.ordered_outcome(mode, [na], [na], tol, other)[0], "match")
                for a, b in ((1.0, na), (-1.0, na), (0.0, na), (INF, na), (NAN, na), (na, NAN), (na, 4.0), (na, INF)):
                    self.assertEqual(verify.ordered_outcome(mode, [a], [b], tol, other)[0], "mismatch.value",
                                     (mode, a, b))
        # the other indices are still held
        self.assertEqual(verify.ordered_outcome("ge", [na, 3.0], [na, 4.0], tol)[0], "mismatch.value")

    def test_the_other_side_of_a_bound(self):
        tol = {"abs": 0.0, "rel": 1e-9}
        other = {"abs": 1.0, "rel": 0.0}
        self.assertEqual(verify.ordered_outcome("ge", [4.5], [4.0], tol, other)[0], "match")
        self.assertEqual(verify.ordered_outcome("ge", [5.5], [4.0], tol, other)[0], "mismatch.value")
        self.assertEqual(verify.ordered_outcome("le", [3.5], [4.0], tol, other)[0], "match")
        self.assertEqual(verify.ordered_outcome("le", [2.5], [4.0], tol, other)[0], "mismatch.value")
        self.assertEqual(verify.ordered_outcome("ge", [1e9], [4.0], tol)[0], "match")

    def test_one_sided_rows_are_their_own_class(self):
        meta = {"decl": None, "special": "ge", "has_golden": True, "waiver": None}
        out = verify.settle(meta, [5.0], [4.0], {"abs": 0.0, "rel": 0.0}, None, None)
        self.assertEqual((out[0], out[2]), ("match", verify.ONE_SIDED))
        self.assertNotIn(verify.ONE_SIDED, verify.VALUE_CLASSES)
        self.assertIn(verify.ONE_SIDED, verify.NOT_VALUE_CHECKED)

    def test_partial_compares_the_published_entries(self):
        tol = {"abs": 0.0, "rel": 1e-9}
        self.assertEqual(verify.partial_outcome([1.0, 99.0, 3.0], [1.0, NAN, 3.0], tol)[0], "match")
        self.assertEqual(verify.partial_outcome([1.0, 99.0, 4.0], [1.0, NAN, 3.0], tol)[0], "mismatch.value")
        self.assertEqual(verify.partial_outcome([1.0], [1.0, 2.0], tol)[0], "mismatch.shape")


class ReferenceDirTests(unittest.TestCase):
    def test_corpus_of_the_harness(self):
        from runner import config
        refs_dir = os.path.join(config.REPO, "harness")
        self.assertEqual(refs.check_dir(refs_dir), [])
        c = verify.corpus(refs_dir)
        self.assertEqual(len(c), 41)
        self.assertEqual(c["karate"]["n"], 34)
        self.assertEqual(c["karate"]["format"], "edges_csv")

    def test_pack_listing_is_checked(self):
        import json
        d = tempfile.mkdtemp()
        for sub in ("fixtures", "manifest", "golden"):
            os.makedirs(os.path.join(d, sub))
        cells.write_format(os.path.join(d, "golden"))
        with open(os.path.join(d, "golden", "x.csv"), "w") as f:
            f.write("value\n1\n")
        with open(os.path.join(d, "PACK.json"), "w") as f:
            json.dump({"schema": 1, "kind": "refpack", "version": "t", "harness_commit": "0" * 40}, f)
        import hashlib
        listing = {}
        for rel in ("golden/x.csv", "golden/FORMAT", "PACK.json"):
            listing[rel] = hashlib.sha256(open(os.path.join(d, rel), "rb").read()).hexdigest()
        with open(os.path.join(d, "FILES.sha256"), "w") as f:
            f.write("".join(f"{v}  {k}\n" for k, v in sorted(listing.items())))
        self.assertEqual(refs.check_dir(d), [])
        self.assertEqual(refs.label(d), "refpack-t@" + "0" * 40)
        with open(os.path.join(d, "golden", "x.csv"), "a") as f:
            f.write("2\n")
        self.assertEqual(refs.check_dir(d), ["golden/x.csv: sha256 differs from FILES.sha256"])
        with open(os.path.join(d, "golden", "y.csv"), "w") as f:
            f.write("value\n")
        self.assertIn("golden/y.csv: not in FILES.sha256", refs.check_dir(d))

    def test_a_pack_of_another_format_is_refused_in_one_sentence(self):
        """A format 1 pack wrote NaN as -999 or -1: judged by this runner, right answers came out as
        mismatch.value. It is refused before a candidate starts, through --refs as through --pack."""
        import contextlib
        import io
        import json
        from runner import config, randomized
        d = tempfile.mkdtemp()
        for sub in ("fixtures", "manifest", "golden"):
            os.makedirs(os.path.join(d, sub))
        with open(os.path.join(d, "PACK.json"), "w") as f:
            json.dump({"schema": 1, "kind": "refpack", "version": "2026.12.5", "harness_commit": "0" * 40}, f)
        with open(os.path.join(d, "FILES.sha256"), "w") as f:
            f.write(hashlib.sha256(open(os.path.join(d, "PACK.json"), "rb").read()).hexdigest() + "  PACK.json\n")
        bad = refs.check_dir(d, pack=True)
        self.assertEqual(len(bad), 1)
        self.assertTrue(bad[0].startswith("pack 2026.12.5 is in reference format 1, which this runner cannot judge by"))
        example = os.path.join(config.REPO, "examples", "candidate-networkx")
        for main in (verify.main, randomized.main):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = main(["--candidate", example, "--refs", d, "--out", tempfile.mkdtemp()])
            self.assertEqual(rc, 2)
            self.assertIn("pack 2026.12.5 is in reference format 1", out.getvalue())
        cells.write_format(os.path.join(d, "golden"), 7)
        self.assertIn("unknown reference format '7'", refs.check_dir(d)[0])


if __name__ == "__main__":
    unittest.main()
