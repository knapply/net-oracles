"""scripts/known_bugs.py: a known oracle bug of the fuzz lane is carried by the manifest block of
the blamed tool, or stands in the list of those that are not yet."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import known_bugs as kb  # noqa: E402

ENTRIES = {"dyad_census": {"oracles": {"sna": {"call": "x"}, "igraph": {"call": "y"}}},
           "betweenness_weighted": {"oracles": {"networkit": {"call": "x", "undefined_when": ["zero_weights"],
                                                              "undefined_reason": "r"}}}}


def key(entry, tool, **more):
    return dict({"entry": entry, "tool": tool, "class": "oracle_bug", "what": "w"}, **more)


class KnownBugs(unittest.TestCase):
    def test_a_declared_and_scoped_bug_has_no_gap(self):
        keys = [key("betweenness_weighted", "networkit", when=["zero_weights"])]
        self.assertEqual(kb.gaps(keys, ENTRIES), set())
        self.assertEqual(kb.check(keys, ENTRIES, {}), [])

    def test_a_bug_the_manifest_does_not_carry_is_reported(self):
        """The plant: sna is an oracle of dyad_census, known to be wrong on edges of weight 0, and
        its manifest block declares nothing."""
        keys = [key("dyad_census", "sna", when=["zero_weights"])]
        self.assertEqual(kb.gaps(keys, ENTRIES), {("dyad_census", "sna", "undeclared")})
        bad = kb.check(keys, ENTRIES, {})
        self.assertEqual(len(bad), 1)
        self.assertIn("dyad_census / sna: known oracle bug, and the manifest block of the tool declares nothing", bad[0])
        self.assertEqual(kb.check(keys, ENTRIES, {("dyad_census", "sna", "undeclared"): "why"}), [])

    def test_a_key_that_excuses_everything_is_refused(self):
        """The plant: a key with no when, against or within is refused, whatever its class."""
        for cls in ("oracle_bug", "convention", "harness"):
            bad = kb.scope_problems([dict(key("betweenness_weighted", "networkit"), **{"class": cls})])
            self.assertEqual(len(bad), 1, cls)
            self.assertIn("no when, against or within", bad[0])
        for scope in ({"against": ["igraph"]}, {"when": ["loops"]}, {"within": {"abs": 1e-9}}):
            self.assertEqual(kb.scope_problems([key("betweenness_weighted", "networkit", **scope)]), [])

    def test_a_key_for_every_side_needs_when_or_within(self):
        self.assertEqual(len(kb.scope_problems([key("e", "*", against=["definition"])])), 1)
        self.assertEqual(kb.scope_problems([key("e", "*", when=["loops"])]), [])

    def test_a_rounding_key_needs_its_bound(self):
        k = dict(key("e", "x", against=["definition"]), **{"class": "harness", "what": "floating-point cancellation"})
        self.assertIn("needs within", kb.scope_problems([k])[0])
        self.assertEqual(kb.scope_problems([dict(k, within={"abs": 1e-9})]), [])

    def test_every_committed_key_is_scoped(self):
        keys = kb.all_keys()
        self.assertGreater(len(keys), 100)
        self.assertEqual(kb.scope_problems(keys), [])

    def test_a_tool_that_is_not_an_oracle_of_the_entry_needs_no_declaration(self):
        self.assertEqual(kb.gaps([key("dyad_census", "tnet", when=["loops"])], ENTRIES), set())
        self.assertEqual(kb.gaps([dict(key("dyad_census", "sna"), **{"class": "convention"})], ENTRIES), set())

    def test_a_stale_or_unexplained_line_is_reported(self):
        listed = {("dyad_census", "sna", "undeclared"): "why", ("gone", "x", "undeclared"): " "}
        bad = kb.check([key("dyad_census", "sna", when=["zero_weights"])], ENTRIES, listed)
        self.assertEqual(len(bad), 2)
        self.assertIn("no longer applies; remove the line", bad[0])
        self.assertIn("has no reason", bad[1])

    def test_the_repository_lists_every_gap(self):
        keys, entries = kb._live()
        if not entries:
            self.skipTest("no PyYAML")
        self.assertEqual(kb.check(keys, entries, kb.load_list(kb.LIST)), [])


if __name__ == "__main__":
    unittest.main()
