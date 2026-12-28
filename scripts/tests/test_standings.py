"""scripts/standings.py: the measures say one source from the last count and the links of today."""

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import corroboration  # noqa: E402
import standings  # noqa: E402


class Standings(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rows = corroboration.refpack.manifest(corroboration.Tree(corroboration.HARNESS))
        cls.links = corroboration.entry_links({k: s for _f, k, s in rows})["links"]
        cls.want = standings.texts(links=cls.links)

    def state(self, links):
        return {x["measure"]: x["state"] for x in json.loads(standings.texts(links=links)["measures.json"])}

    def test_the_committed_files_are_current(self):
        self.assertEqual(standings.problems(self.want), [])

    def test_every_counted_measure_has_a_state(self):
        ent = standings.counted(corroboration.OUT)
        held = {x["measure"] for x in json.loads(self.want["measures.json"])}
        bare = {m for (e, _t), m in self.links.items() if e in ent and ent[e]["status"] != "reading"} - held
        self.assertEqual(bare, set())

    def test_a_measure_whose_only_entry_has_one_source_says_so(self):
        self.assertEqual(standings.counted(corroboration.OUT)["gb_dedensify"]["status"], "uncorroborated")
        self.assertEqual(self.state(self.links)["gb_dedensify"], "one_source")

    def test_a_measure_missing_from_the_file_is_named(self):
        less = {k: m for k, m in self.links.items() if m != "gb_dedensify"}        # as if it were new to the list
        bad = " ".join(standings.problems(standings.texts(links=less)))
        self.assertIn("measures.json: gb_dedensify: is there and has no entry", bad)
        self.assertIn("open.json: gb_dedensify: says otherwise", bad)

    def test_a_new_link_changes_the_state(self):
        # an entry with two sources moved to a measure that had one: the page must stop saying one source, and back
        moved = dict(self.links)
        moved[("temporal_active", "tsna")] = "gb_dedensify"
        self.assertEqual(self.state(moved)["gb_dedensify"], "established")
        self.assertIn("measures.json: gb_dedensify: says otherwise", " ".join(standings.problems(standings.texts(links=moved))))

    def test_what_was_not_computed_is_named_with_its_networks(self):
        have = {(x["entry"], x["tool"]): x for x in json.loads(self.want["not_computed.json"])}
        x = have["automorphism_count_colored", "definition"]
        self.assertEqual(x["networks"], ["real_small_senate_month"])
        self.assertIn("did not finish within 90 s", x["why"])
        self.assertNotIn(("bb_mlf_directed", "definition"), have)      # an arc of negative weight has no value: nothing to compute

    def test_a_value_that_does_not_exist_is_not_called_not_computed(self):
        """The plants: a reason that names one network without a value and one the script did not finish on, a reason about
        the measure alone, and a side over its size limit."""
        def block(why, on=("real_small_go_slim", "pair"), **more):
            return {"undefined_on": list(on), "undefined_reason": why, **more}
        got = standings.not_computed({
            "a": {"oracles": {"definition": block("pair has no value. go_slim (61 nodes): every set is tried; it did not finish within 9 s."),
                              "sna": block("The mean over no pairs is 0 / 0.")}},
            "b": {"oracles": {"r": {"size_limit": {"nodes": 150}, "size_reason": "the matrix takes 20 GB."}, "igraph": None}}})
        self.assertEqual([(x["entry"], x["tool"], x["networks"]) for x in got],
                         [("a", "definition", ["real_small_go_slim"]), ("b", "r", ["real_small_activsg200"])])
        self.assertEqual(got[1]["why"], "the matrix takes 20 GB.")


if __name__ == "__main__":
    unittest.main()
