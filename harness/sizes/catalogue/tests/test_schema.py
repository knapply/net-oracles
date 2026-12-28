"""The validator, on the committed entries and on entries broken on purpose."""
import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from catalogue import entries as E  # noqa: E402
from catalogue import schema  # noqa: E402


def good_entry():
    """A judged-now entry of the committed catalogue, fully pinned."""
    for e in E.load_all():
        if e["status"] == "adopted" and e["judged"] == "now" and len(e["source"]["files"]) == 1 \
                and e["derivation"].get("fixture_sha256"):
            return e
    raise unittest.SkipTest("no pinned single-file entry")


class CommittedEntries(unittest.TestCase):
    def test_every_entry_valid(self):
        items = [(p, E.load(p)) for p in E.paths()]
        self.assertGreater(len(items), 40)
        self.assertEqual(schema.catalogue_problems(items), [])

    def test_ids_follow_the_rule(self):
        for p in E.paths():
            self.assertIsNotNone(E.parse_id(p.stem), p.name)


class BrokenEntries(unittest.TestCase):
    def check(self, mutate, needle):
        e = copy.deepcopy(good_entry())
        mutate(e)
        probs = schema.problems(e)
        self.assertTrue(any(needle in p for p in probs), f"{needle!r} not in {probs}")

    def test_mit_without_its_text(self):
        """BioGRID and the Copenhagen study were published for weeks with the name of their licence only."""
        def mit(e, notices):
            e["licence"].update(spdx="MIT", notices=notices)
        for notices in ([], ["Copyright line: (c) X"], ["Permission is hereby granted, free of charge"]):
            self.check(lambda e: mit(e, notices), "MIT licence asks")

    def test_bad_id(self):
        e = copy.deepcopy(good_entry())
        e["id"] = "Real-mid-x"
        self.assertTrue(schema.problems(e))

    def test_tier_mismatch(self):
        self.check(lambda e: e.update(tier="large" if e["tier"] != "large" else "mid"), "tier_history")

    def test_unknown_field(self):
        self.check(lambda e: e.update(colour="red"), "unknown field")

    def test_closed_licence_refused(self):
        self.check(lambda e: e["licence"].update(spdx="CC-BY-NC-4.0"), "not an open licence")

    def test_unverified_licence_refused(self):
        self.check(lambda e: e["licence"].update(verified=None), "licence.verified")

    def test_share_alike_flag(self):
        self.check(lambda e: e["licence"].update(share_alike=not e["licence"]["share_alike"]), "share_alike")

    def test_unpinned_file_refused(self):
        self.check(lambda e: e["source"]["files"][0].update(sha256=None), "sha256")

    def test_wrong_mirror_name(self):
        self.check(lambda e: e["source"]["files"][0].update(mirror="x.raw"), "mirror name")

    def test_coverage_cell_must_be_a_computed_tag(self):
        def m(e):
            missing = sorted(set(schema.TAG_NAMES) - set(e["graph"]["tags"]))
            e["coverage_cells"] = list(e["coverage_cells"]) + [missing[0]]
        self.check(m, "is not among the computed tags")

    def test_unknown_cell(self):
        self.check(lambda e: e.update(coverage_cells=["no_such_cell"]), "is not a tag")

    def test_converter_version(self):
        self.check(lambda e: e["derivation"].update(converter_version=999), "converter_version")

    def test_no_fixture_hash(self):
        self.check(lambda e: e["derivation"].update(fixture_sha256=None), "fixture_sha256")

    def test_hosting_names_refused(self):
        self.check(lambda e: e.update(notes="see harness/sizes/limits.yaml"), "hosting repository")

    def test_excluded_needs_reason(self):
        def m(e):
            e.update(status="excluded", judged="never")
        self.check(m, "exclusion_reason")

    def test_xlarge_is_regression(self):
        e = copy.deepcopy(good_entry())
        e["id"] = "real_xlarge_test"
        e["tier"] = "xlarge"
        e["judged"] = "after_lock"
        e["reference"] = "oracle"
        self.assertTrue(any("regression" in p for p in schema.problems(e)))

    def test_large_after_lock(self):
        e = copy.deepcopy(good_entry())
        e["id"] = "real_large_test"
        e["tier"] = "large"
        self.assertTrue(any("after the lock" in p for p in schema.problems(e)))

    def test_gated_not_judged_now(self):
        self.check(lambda e: e.update(status="gated"), "gated entry")


if __name__ == "__main__":
    unittest.main()
