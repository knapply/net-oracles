"""The candidate's value of every cell that is not value-checked (declared undefined, waived, a
partial table with nothing published) is pinned in the candidate's expect/pins.tsv and judged
against its pin. Pure functions; no candidate."""
import math
import os
import tempfile
import unittest

from runner import verify
from runner.schema import Outcome

INF, NAN = math.inf, math.nan
TOL0 = {"abs": 0.0, "rel": 0.0}
TOL9 = {"abs": 0.0, "rel": 1e-9}


class DigestTests(unittest.TestCase):
    """value_digest labels a vector by its exact bits (messages only)."""

    def test_spelling_and_length(self):
        d = verify.value_digest
        self.assertNotEqual(d([NAN], TOL9), d([INF], TOL9))
        self.assertNotEqual(d([INF], TOL9), d([-INF], TOL9))
        self.assertNotEqual(d([], TOL9), d([NAN], TOL9))
        self.assertNotEqual(d([1.0], TOL9), d([1.0, 1.0], TOL9))
        self.assertEqual(d([-0.0], TOL0), d([0.0], TOL0))


class SameAsPinTests(unittest.TestCase):
    """A pinned vector is compared with the candidate's at the row's own tolerance: what the judge
    would call a difference is drift (M4), a difference within the tolerance is not."""

    def test_the_judges_resolution(self):
        same = lambda a, b, t: verify.same_as_pin(a, b, t)[0]
        self.assertTrue(same([0.1 + 0.2], [0.3], TOL9))
        self.assertFalse(same([0.1 + 0.2], [0.3], TOL0))
        self.assertFalse(same([1.0], [1.0 + 1e-6], TOL9))
        self.assertTrue(same([NAN, INF], [NAN, INF], TOL0))
        self.assertTrue(same([-0.0], [0.0], TOL0))
        self.assertFalse(same([1.0], [1.0, 1.0], TOL9))

    def test_a_change_under_ten_abs_is_drift(self):
        # with digests at abs 0.1, the values 0.42, -0.31 and 0.99 shared one pin
        t = {"abs": 0.1, "rel": 0.0}
        for v in (-0.31, 0.99, 0.55):
            self.assertFalse(verify.same_as_pin([v], [0.42], t)[0], v)
        self.assertTrue(verify.same_as_pin([0.45], [0.42], t)[0])

    def test_a_change_the_judge_sees_at_a_small_rel_is_drift(self):
        # with digests at rel 1e-12, a 4e-11 relative move kept the pin
        t = {"abs": 1e-14, "rel": 1e-12}
        self.assertFalse(verify.same_as_pin([1.0 + 4e-11], [1.0], t)[0])
        self.assertTrue(verify.same_as_pin([1.0 + 4e-13], [1.0], t)[0])


class PinCanaryTests(unittest.TestCase):
    def test_canaries_plant_in_waived_and_undefined_rows_and_expect_drift(self):
        by = {k: (p, w) for p, k, w in verify.CANARIES}
        self.assertEqual(by["documented"], ("DOC", verify.DRIFT))
        self.assertEqual(by["undefined"], ("UND", verify.DRIFT))


class PinTests(unittest.TestCase):
    """Declared-undefined and waived cells hold their pinned candidate value."""

    def pin(self, vals, relation, tol=TOL9):
        return {"relation": relation, "values": list(vals)}

    def test_declared_undefined_without_golden(self):
        meta = {"decl": "undefined", "special": None, "has_golden": False, "waiver": None}
        p = self.pin([2.0, 3.0], "noref")
        self.assertEqual(verify.settle(meta, [2.0, 3.0], [], TOL9, p, None)[:3:2], (Outcome.undefined, "undefined"))
        self.assertEqual(verify.settle(meta, [5.0, 3.0], [], TOL9, p, None)[0], verify.DRIFT)
        self.assertEqual(verify.settle(meta, [2.0, 3.0], [], TOL9, None, None)[0], verify.UNPINNED)

    def test_declared_undefined_with_golden_needs_a_reason_when_it_differs(self):
        meta = {"decl": "undefined", "special": None, "has_golden": True, "waiver": None}
        p = self.pin([2.0], "differs")
        self.assertEqual(verify.settle(meta, [2.0], [7.0], TOL9, p, None)[0], verify.UNEXPLAINED)
        self.assertEqual(verify.settle(meta, [2.0], [7.0], TOL9, p, "golden uses another convention")[0],
                         Outcome.undefined)
        # the reason is the reference side's: the manifest's undefined_reason serves every candidate
        held = dict(meta, decl_reason="the tool returns a marker on a disconnected graph")
        out = verify.settle(held, [2.0], [7.0], TOL9, p, None)
        self.assertEqual(out[0], Outcome.undefined)
        self.assertIn("manifest: the tool returns a marker", out[1])
        self.assertEqual(verify.settle(held, [9.0], [7.0], TOL9, p, None)[0], verify.DRIFT)
        self.assertEqual(verify.settle(held, [2.0], [7.0], TOL9, None, None)[0], verify.UNPINNED)
        p = self.pin([7.0], "agrees")
        self.assertEqual(verify.settle(meta, [7.0], [7.0], TOL9, p, None)[0], Outcome.undefined)
        self.assertEqual(verify.settle(meta, [7.0], [7.0], TOL9, p, "a reason that no longer applies")[0],
                         verify.STALE_REASON)

    def test_waived_cell(self):
        meta = {"decl": "differs", "special": None, "has_golden": True, "waiver": "cell"}
        p = self.pin([2.0], "differs")
        self.assertEqual(verify.settle(meta, [2.0], [7.0], TOL9, p, None)[0], Outcome.documented)
        self.assertEqual(verify.settle(meta, [3.0], [7.0], TOL9, p, None)[0], verify.DRIFT)
        self.assertEqual(verify.settle(meta, [7.0], [7.0], TOL9, p, None)[0], verify.DRIFT)
        self.assertEqual(verify.settle(meta, [7.0], [7.0], TOL9, self.pin([7.0], "differs"), None)[0],
                         verify.STALE_WAIVER)
        out = verify.settle(meta, [7.0], [7.0], TOL9, self.pin([7.0], "agrees"), None)
        self.assertEqual((out[0], out[2]), (Outcome.match, "waived_match"))

    def test_a_file_waiver_that_matches_is_stale(self):
        meta = {"decl": "differs", "special": None, "has_golden": True, "waiver": "file"}
        self.assertEqual(verify.settle(meta, [7.0], [7.0], TOL9, self.pin([7.0], "agrees"), None)[0],
                         verify.STALE_WAIVER)

    def test_tag_waiver_that_matches_is_a_match_held_by_its_pin(self):
        meta = {"decl": "differs", "special": None, "has_golden": True, "waiver": "tag"}
        p = self.pin([7.0], "agrees")
        # the block states no form: whatever stands here is waived, so a match is no value check
        self.assertEqual(verify.settle(meta, [7.0], [7.0], TOL9, p, None)[::2], (Outcome.match, verify.CANNOT_FAIL))
        self.assertEqual(verify.settle(meta, [8.0], [7.0], TOL9, p, None)[0], verify.DRIFT)

    def test_partial_table_without_published_entries_is_pinned(self):
        meta = {"decl": None, "special": "partial", "has_golden": True, "waiver": None}
        p = self.pin([4.0, 5.0], "vacuous")
        self.assertEqual(verify.settle(meta, [4.0, 5.0], [NAN, NAN], TOL9, p, None)[::2], (Outcome.match, "vacuous"))
        self.assertEqual(verify.settle(meta, [4.0, 6.0], [NAN, NAN], TOL9, p, None)[0], verify.DRIFT)

    def test_a_partly_published_table_pins_the_rest(self):
        # L3: the unpublished entries are held by the pin; a published entry is still compared
        meta = {"decl": None, "special": "partial", "has_golden": True, "waiver": None}
        ref = [4.0, NAN, NAN, 6.0]
        p = self.pin([4.0, 5.0, 7.0, 6.0], "agrees")
        self.assertTrue(verify.needs_pin(meta, [4.0, 5.0, 7.0, 6.0], ref))
        self.assertEqual(verify.settle(meta, [4.0, 5.0, 7.0, 6.0], ref, TOL9, p, None)[::2], (Outcome.match, "partial"))
        for ours in ([4.0, -1e9, 7.0, 6.0], [4.0, 5.0, INF, 6.0]):
            self.assertEqual(verify.settle(meta, ours, ref, TOL9, p, None)[0], verify.DRIFT, ours)
        self.assertEqual(verify.settle(meta, [4.0, 5.0, 7.0, 6.0], ref, TOL9, None, None)[0], verify.UNPINNED)
        self.assertEqual(verify.settle(meta, [4.5, 5.0, 7.0, 6.0], ref, TOL9, p, None)[0], Outcome.mismatch_value)

    def test_a_pin_without_values_is_unpinned(self):
        meta = {"decl": "undefined", "special": None, "has_golden": False, "waiver": None}
        self.assertEqual(verify.settle(meta, [2.0], [], TOL9, {"relation": "noref", "values": None}, None)[0],
                         verify.UNPINNED)

    def test_pins_file_round_trips(self):
        pins = {"karate/deg/igraph": {"relation": "differs", "values": [1.0, 0.1 + 0.2, NAN, -INF, 1e-300]},
                "empty/deg/igraph": {"relation": "noref", "values": []}}
        p = os.path.join(tempfile.mkdtemp(), "pins.tsv")
        verify.write_pins(p, pins)
        got = verify.load_pins(p)
        self.assertEqual(set(got), set(pins))
        for k in pins:
            self.assertEqual(got[k]["relation"], pins[k]["relation"])
            self.assertEqual([float.hex(x) for x in got[k]["values"]], [float.hex(x) for x in pins[k]["values"]])
        with open(p, "w") as f:
            f.write("karate/deg/igraph\tdiffers\t0123456789abcdef\n")
        self.assertEqual(verify.load_pins(p), {"karate/deg/igraph": {"relation": "differs", "values": None}})


class LongPinTests(unittest.TestCase):
    """A vector of more than PIN_MAX_VALUES values (or PIN_MAX_BYTES bytes written out) is pinned by
    its length and the sha256 of its exact encoding: any change, one ulp included, is drift; a short
    vector keeps the tolerance comparison."""
    META = {"decl": "undefined", "special": None, "has_golden": False, "waiver": None}

    def long_vector(self):
        return [1.0 + i / 7 for i in range(verify.PIN_MAX_VALUES + 1)]

    def write_and_load(self, pins):
        p = os.path.join(tempfile.mkdtemp(), "pins.tsv")
        verify.write_pins(p, pins)
        with open(p) as f:
            text = f.read()
        return verify.load_pins(p), text

    def test_threshold(self):
        self.assertFalse(verify.pin_is_long([1.0] * verify.PIN_MAX_VALUES))
        self.assertTrue(verify.pin_is_long([1.0] * (verify.PIN_MAX_VALUES + 1)))
        # fewer values, but more bytes written out than the cap
        many_digits = [0.1 + i * 1e-17 for i in range(4000)]
        self.assertGreater(len(verify._pin_values_text(many_digits)), verify.PIN_MAX_BYTES)
        self.assertTrue(verify.pin_is_long(many_digits))

    def test_long_row_written_as_digest(self):
        vals = self.long_vector()
        got, text = self.write_and_load({"g/enum/x": {"relation": "noref", "values": vals}})
        self.assertIn(f"g/enum/x\tnoref\tsha256\t{len(vals)}:{verify.exact_digest(vals)}\n", text)
        self.assertLess(len(text), 2000)
        self.assertEqual(got["g/enum/x"], {"relation": "noref", "values": None, "length": len(vals),
                                           "digest": verify.exact_digest(vals)})

    def test_long_row_unchanged_passes(self):
        vals = self.long_vector()
        got, _ = self.write_and_load({"r": {"relation": "noref", "values": vals}})
        self.assertEqual(verify.settle(self.META, list(vals), [], TOL9, got["r"], None)[0], Outcome.undefined)
        # the same, read in memory before writing (what --pin settles right after it writes)
        self.assertEqual(verify.settle(self.META, list(vals), [], TOL9, {"relation": "noref", "values": vals},
                                       None)[0], Outcome.undefined)

    def test_long_row_one_ulp_drifts(self):
        vals = self.long_vector()
        got, _ = self.write_and_load({"r": {"relation": "noref", "values": vals}})
        ours = list(vals)
        ours[1234] = math.nextafter(ours[1234], math.inf)
        # within the row's tolerance, so a short pin would hold it the same
        self.assertTrue(verify.same_as_pin(ours, vals, TOL9)[0])
        out, detail, _ = verify.settle(self.META, ours, [], TOL9, got["r"], None)
        self.assertEqual(out, verify.DRIFT)
        self.assertIn("(exact)", detail)
        self.assertEqual(verify.settle(self.META, ours, [], TOL9, {"relation": "noref", "values": vals}, None)[0],
                         verify.DRIFT)
        out, detail, _ = verify.settle(self.META, ours[:-1], [], TOL9, got["r"], None)
        self.assertEqual(out, verify.DRIFT)
        self.assertIn(f"length {len(vals) - 1}, pinned {len(vals)}", detail)

    def test_short_row_keeps_tolerance(self):
        vals = [1.0 + i / 7 for i in range(100)]
        got, text = self.write_and_load({"r": {"relation": "noref", "values": vals}})
        self.assertIn("\tvalues\t", text)
        ours = list(vals)
        ours[5] = math.nextafter(ours[5], math.inf)
        self.assertEqual(verify.settle(self.META, ours, [], TOL9, got["r"], None)[0], Outcome.undefined)
        ours[5] = vals[5] * (1 + 1e-6)
        self.assertEqual(verify.settle(self.META, ours, [], TOL9, got["r"], None)[0], verify.DRIFT)

    def test_both_forms_read_back_together(self):
        short, long_ = [0.5, NAN, -INF], self.long_vector()
        got, _ = self.write_and_load({"a": {"relation": "differs", "values": short},
                                      "b": {"relation": "noref", "values": long_}})
        self.assertEqual([float.hex(x) for x in got["a"]["values"]], [float.hex(x) for x in short])
        self.assertEqual((got["b"]["length"], got["b"]["digest"]), (len(long_), verify.exact_digest(long_)))
        # a long pin read back is written back unchanged (pins kept from outside a run)
        again, _ = self.write_and_load(got)
        self.assertEqual(again["b"], got["b"])
        self.assertEqual([float.hex(x) for x in again["a"]["values"]], [float.hex(x) for x in short])

    def test_exact_digest_encoding(self):
        d = verify.exact_digest
        self.assertEqual(len(d([1.0])), 64)
        self.assertEqual(d([-0.0]), d([0.0]))
        self.assertNotEqual(d([1.0]), d([math.nextafter(1.0, 2.0)]))
        self.assertNotEqual(d([]), d([NAN]))
        self.assertEqual(d([1.0, 2.0])[:16], verify.value_digest([1.0, 2.0], TOL9))


if __name__ == "__main__":
    unittest.main()


class PinScopeTests(unittest.TestCase):
    """The stale-pin check judges only the pins the run could judge: a pin on a fixture the run
    loaded (its catalog), or on a fixture in no tier at all once every pinned sized tier was loaded.
    A pin on a fixture of a sized tier the run did not load (a run given no --sized asset of that
    tier) is neither stale nor dropped by --pin."""

    CATALOG = {"karate": {}, "les_miserables": {}, "mid_gnm_und_2000": {"tier": "mid"}}
    PINS = {"karate/degree/networkx": {}, "karate/gone/networkx": {},
            "mid_gnm_und_2000/hits_hubs/pyigraph": {}, "large_gnm_und_300k/eigenvector/pyigraph": {},
            "nowhere_99/degree/networkx": {}}
    NEEDING = {"karate/degree/networkx"}

    def test_small_only_run_skips_the_pins_of_unloaded_tiers(self):
        stale, unchecked = verify.stale_pins(self.PINS, self.NEEDING, {"karate": {}, "les_miserables": {}},
                                             loaded_tiers=set(), pinned_tiers={"mid", "large"})
        self.assertEqual(stale, ["karate/gone/networkx"])           # a stale pin on a selected row still fails
        self.assertEqual(unchecked, ["large_gnm_und_300k/eigenvector/pyigraph", "mid_gnm_und_2000/hits_hubs/pyigraph",
                                     "nowhere_99/degree/networkx"])

    def test_a_loaded_tier_is_checked(self):
        stale, unchecked = verify.stale_pins(self.PINS, self.NEEDING, self.CATALOG,
                                             loaded_tiers={"mid"}, pinned_tiers={"mid", "large"})
        self.assertEqual(stale, ["karate/gone/networkx", "mid_gnm_und_2000/hits_hubs/pyigraph"])
        self.assertEqual(unchecked, ["large_gnm_und_300k/eigenvector/pyigraph", "nowhere_99/degree/networkx"])

    def test_every_tier_loaded_checks_every_pin(self):
        stale, unchecked = verify.stale_pins(self.PINS, self.NEEDING, self.CATALOG,
                                             loaded_tiers={"mid", "large"}, pinned_tiers={"mid", "large"})
        self.assertEqual(stale, sorted(set(self.PINS) - self.NEEDING))   # a fixture in no tier is stale
        self.assertEqual(unchecked, [])

    def test_no_pinned_tier_checks_every_pin(self):
        stale, unchecked = verify.stale_pins(self.PINS, self.NEEDING, {"karate": {}}, loaded_tiers=set(),
                                             pinned_tiers=set())
        self.assertEqual(len(stale), 4)
        self.assertEqual(unchecked, [])

    def test_pin_mode_keeps_the_pins_of_unloaded_tiers(self):
        planned = {"karate/degree/networkx", "karate/gone/networkx"}
        kept = verify.kept_pins(self.PINS, planned, held=set(), whole=True, catalog={"karate": {}},
                                loaded_tiers=set(), pinned_tiers={"mid", "large"})
        self.assertEqual(sorted(kept), ["large_gnm_und_300k/eigenvector/pyigraph", "mid_gnm_und_2000/hits_hubs/pyigraph",
                                        "nowhere_99/degree/networkx"])
        kept = verify.kept_pins(self.PINS, planned, held=set(), whole=True, catalog=self.CATALOG,
                                loaded_tiers={"mid", "large"}, pinned_tiers={"mid", "large"})
        self.assertEqual(kept, {})                                    # the whole plan: unneeded pins are dropped
        kept = verify.kept_pins(self.PINS, planned, held={"karate/gone/networkx"}, whole=False, catalog=self.CATALOG,
                                loaded_tiers={"mid", "large"}, pinned_tiers={"mid", "large"})
        self.assertEqual(sorted(kept), sorted(set(self.PINS) - {"karate/degree/networkx"}))
