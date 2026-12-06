"""The known lane end to end: catalog rows through the real executor and judge."""
import os
import unittest

from runner import candidate, config, known_run

EXAMPLE = os.path.join(config.REPO, "examples", "candidate-networkx")

GRAPHS = {"known_complete_n4", "known_single", "known_path_n8", "known_cycle_n8", "known_complete_n7"}


def have_networkx():
    try:
        import networkx  # noqa: F401
        return True
    except ImportError:
        return False


class KnownRunSpec(unittest.TestCase):
    def test_documented_difference_is_a_catalog_field(self):
        spec = known_run.build_spec(graphs=GRAPHS)
        docs = {r["id"]: r["documented"] for r in spec["rows"] if r.get("documented")}
        self.assertEqual(list(docs), ["networkx/known_single/density"])
        self.assertIn("NetworkX defines density 0 for n < 2", docs["networkx/known_single/density"])
        und = [r["id"] for r in spec["rows"] if r.get("undefined")]
        self.assertEqual(sorted(und), ["networkx/known_single/density"])
        unsup = [r["id"] for r in spec["rows"] if r.get("allow_unsupported")]
        self.assertEqual(unsup, ["networkx/known_single/density_loops"])

    def test_every_catalog_row_is_planned_for_both_tools(self):
        import tomllib
        n = len(tomllib.load(open(known_run.CAT + "/known.toml", "rb"))["known"])
        spec = known_run.build_spec(cand=candidate.load(EXAMPLE))
        self.assertEqual(sum(1 for r in spec["rows"] if r["lane"] == "known"), 2 * n)
        self.assertEqual(sum(1 for r in spec["rows"] if r.get("canary")), len(known_run.CANARIES))
        self.assertEqual(spec["unplanted"], [])
        docs = {r["id"] for r in spec["rows"] if r.get("documented")}
        self.assertIn("candidate/known_single/density", docs)

    def test_the_candidate_rows_are_held_to_the_committed_shape(self):
        cand = candidate.load(EXAMPLE)
        self.assertEqual(known_run.shape_problems(cand, known_run.build_spec(tools=(), cand=cand)), [])
        cand.known_entries = {k: v for k, v in cand.known_entries.items() if k != "degree"}
        self.assertTrue(known_run.shape_problems(cand, known_run.build_spec(tools=(), cand=cand)))

    def test_documented_declarations_carry_the_value_they_hold(self):
        spec = known_run.build_spec(cand=candidate.load(EXAMPLE))
        held = {r["id"]: r["documented_value"] for r in spec["rows"] if r.get("documented")}
        self.assertEqual(held, {"networkx/known_single/density": [0.0], "candidate/known_single/density": [0.0]})

    def test_candidate_rows_follow_its_entry_map(self):
        cand = candidate.load(EXAMPLE)
        cand.known_entries = {"degree": {}}
        spec = known_run.build_spec(tools=(), cand=cand)
        self.assertTrue(spec["rows"])
        self.assertEqual({r["entry"] for r in spec["rows"]}, {"degree"})
        self.assertTrue(all(r["settings"]["call"] == {} for r in spec["rows"]))


@unittest.skipUnless(have_networkx(), "networkx not installed")
class KnownRunNetworkx(unittest.TestCase):
    def test_networkx_matches_every_known_answer(self):
        v, recs, counts, _ = known_run.run_known(tools=("networkx",), graphs=GRAPHS, cache=False, quiet=True)
        self.assertEqual(list(counts), ["networkx"])
        self.assertEqual(counts["networkx"].pop("documented"), 1)
        self.assertEqual(counts["networkx"].pop("blocked:unsupported"), 1)
        self.assertEqual(set(counts["networkx"]), {"match"}, v.summary_lines())
        self.assertEqual(v.required, v.judged)
        self.assertTrue(v.passed)


@unittest.skipUnless(have_networkx(), "networkx not installed")
class KnownRunBoth(unittest.TestCase):
    def test_both_tools_and_canaries(self):
        v, recs, counts, _ = known_run.run_known(graphs=GRAPHS, cache=False, quiet=True,
                                                 cand=candidate.load(EXAMPLE))
        self.assertEqual(counts["networkx"].pop("documented"), 1)
        self.assertEqual(counts["networkx"].pop("blocked:unsupported"), 1)
        self.assertEqual(set(counts["networkx"]), {"match"})
        self.assertEqual(counts["candidate"].pop("documented"), 1)
        self.assertEqual(counts["candidate"].pop("blocked:unsupported"), 1)
        self.assertEqual(set(counts["candidate"]), {"match"})
        self.assertEqual((v.required, v.judged), (len(recs), len(recs)))
        canaries = {r.id.split("/")[0]: r.outcome for r in v.rows if r.canary}
        self.assertEqual(canaries, {"canary-P1": "mismatch.value", "canary-P1H": "match",
                                    "canary-P0": "mismatch.value", "canary-P3": "mismatch.shape",
                                    "canary-P5": "blocked:wrong_input", "canary-P5M": "blocked:wrong_input",
                                    "canary-P5D": "blocked:wrong_input"})
        self.assertTrue(v.passed, v.summary_lines())


if __name__ == "__main__":
    unittest.main()
