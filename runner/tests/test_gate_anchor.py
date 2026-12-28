"""What the gate is held to comes from a protected copy (--base), changes to it go through an
explicit, printed review (--accept-expect-change), and the waivers are held to a budget. The known
lane executes the candidate every time and needs its build id. Synthetic files only."""
import contextlib
import io
import os
import shutil
import tempfile
import unittest

from runner import candidate, config, known_run, randomized, verify

EXAMPLE = os.path.join(config.REPO, "examples", "candidate-networkx")


class AnchorTests(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d, True)
        self.cand = os.path.join(self.d, "cand")
        self.base = os.path.join(self.d, "base")
        shutil.copytree(EXAMPLE, self.cand)
        shutil.copytree(EXAMPLE, self.base)

    def write(self, rel, text, root=None):
        p = os.path.join(root or self.cand, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w") as f:
            f.write(text)

    def test_equal_copies_have_no_difference(self):
        self.assertEqual(candidate.anchor_differences(self.cand, self.base), [])

    def test_every_anchored_file_is_compared(self):
        self.write("expect/documented.toml", "[[documented]]\n")                       # a waiver added
        with open(os.path.join(self.cand, "expect", "pins.tsv"), "a") as f:            # a pin changed
            f.write("x/y/z\tnoref\tvalues\t1.0\n")
        os.remove(os.path.join(self.cand, "expect", "budget.toml"))                    # the budget removed
        with open(os.path.join(self.cand, "pin.toml"), "a") as f:
            f.write("# another pack\n")
        with open(os.path.join(self.cand, "entries.toml"), "a") as f:
            f.write("\n")
        got = dict(candidate.anchor_differences(self.cand, self.base))
        self.assertEqual(got, {"expect/documented.toml": "added", "expect/pins.tsv": "changed",
                               "expect/budget.toml": "removed", "pin.toml": "changed", "entries.toml": "changed"})

    def test_a_difference_fails_unless_accepted_and_the_accepted_diff_is_printed(self):
        self.write("expect/documented.toml", "[[documented]]\nfixture = \"karate\"\n")
        c = candidate.load(self.cand)
        bad = candidate.apply_anchor(c, self.base, accept=False, emit=lambda s: None)
        self.assertEqual(len(bad), 1)
        self.assertIn("expect/documented.toml added", bad[0])
        lines = []
        c = candidate.load(self.cand)
        self.assertEqual(candidate.apply_anchor(c, self.base, accept=True, emit=lines.append), [])
        text = "\n".join(lines)
        self.assertIn("+++ b/expect/documented.toml", text)
        self.assertIn('+fixture = "karate"', text)
        self.assertEqual(c.expect, os.path.join(self.cand, "expect"))      # the change under review is used

    def test_an_anchored_candidate_reads_the_protected_copy(self):
        c = candidate.load(self.cand)
        self.assertEqual(candidate.apply_anchor(c, self.base, emit=lambda s: None), [])
        self.assertEqual(c.expect, os.path.join(self.base, "expect"))
        # a candidate process that rewrites its own directory after the check changes nothing read
        self.write("expect/pins.tsv", "")
        self.assertTrue(verify.load_pins(c.expect_path("pins.tsv")))

    def test_the_gate_fails_on_a_difference_before_running_anything(self):
        self.write("expect/reasons.toml", "")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = verify.main(["--candidate", self.cand, "--gate", "--base", self.base,
                              "--pack", os.path.join(self.d, "absent.tar.zst"), "--out", os.path.join(self.d, "o")])
        self.assertEqual(rc, 1)
        self.assertIn("anchor: expect/reasons.toml added", out.getvalue())
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = known_run.main(["--candidate", self.cand, "--base", self.base, "--tools", ""])
        self.assertEqual(rc, 1)
        self.assertIn("anchor: expect/reasons.toml added", out.getvalue())


    def test_the_randomized_lane_is_held_to_the_protected_digests(self):
        # the plant: a candidate that rewrote one pinned digest of expect/randomized.tsv (so that layer
        # (d) would pass an answer that is not the pinned one) fails before anything runs
        p = os.path.join(self.cand, "expect", randomized.EXPECT)
        with open(p) as f:
            lines = f.read().splitlines()
        i = next(k for k, x in enumerate(lines) if x and not x.startswith("#"))
        key, fx, digest = lines[i].split("\t")
        lines[i] = "\t".join((key, fx, "0" * len(digest)))
        with open(p, "w") as f:
            f.write("\n".join(lines) + "\n")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = randomized.main(["--candidate", self.cand, "--base", self.base, "--out", os.path.join(self.d, "o")])
        self.assertEqual(rc, 1)
        self.assertIn("anchor: expect/randomized.tsv changed", out.getvalue())
        # anchored, the lane reads the copy's digests, whatever the candidate's directory holds after
        shutil.copy(os.path.join(self.base, "expect", randomized.EXPECT), p)
        c = candidate.load(self.cand)
        self.assertEqual(candidate.apply_anchor(c, self.base, emit=lambda s: None), [])
        with open(p, "w") as f:
            f.write("")
        self.assertEqual(randomized.load_pins(c)[(key, fx)], digest)

class BudgetTests(unittest.TestCase):
    def test_counts_over_the_budget_fail(self):
        budget = {"verify": {"documented": 6, "undefined": 43}, "known": {}}
        self.assertEqual(candidate.budget_problems(budget, "verify", {"documented": 6, "undefined": 40}), [])
        bad = candidate.budget_problems(budget, "verify", {"documented": 7, "file_waivers": 1})
        self.assertEqual(len(bad), 2)
        self.assertTrue(any("file_waivers = 1" in x and "allows 0" in x for x in bad), bad)
        self.assertTrue(candidate.budget_problems(None, "verify", {}))
        self.assertEqual(candidate.budget_problems(None, "verify", {}, required=False), [])
        known_only = {"known": {}}                                      # a file with no table for the lane
        self.assertTrue(candidate.budget_problems(known_only, "verify", {}))
        self.assertEqual(candidate.budget_problems(known_only, "verify", {"documented": 7}, required=False), [])

    def test_the_example_has_a_budget_for_both_lanes(self):
        b = candidate.load_budget(candidate.load(EXAMPLE))
        self.assertTrue(b["verify"] and b["known"])

    def test_waiver_counts_cover_every_class_that_is_not_value_checked(self):
        from runner import judge as judgemod
        rows = []
        for i, cls in enumerate(("match", "one_sided", "partial", "undefined", "documented", "waived_match",
                                 "vacuous", "match")):
            r = judgemod.Row(f"r{i}", "verify", "match")
            r.info["class"] = cls
            rows.append(r)
        b = verify.Built()
        b.declared = {("a", "b", "c"): "r"}
        c = verify.waiver_counts(judgemod.Verdict(rows, 8, 8), b, {("a", "b", "d"): "r"})
        self.assertEqual(c, {"one_sided": 1, "partial": 1, "undefined": 1, "documented": 1, "waived_match": 1,
                             "vacuous": 1, "file_waivers": 1, "reasons": 1})


class KnownLaneTests(unittest.TestCase):
    def test_the_candidate_needs_a_build_id(self):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        cand = os.path.join(d, "cand")
        shutil.copytree(EXAMPLE, cand)
        p = os.path.join(cand, "candidate.toml")
        with open(p) as f:
            text = f.read()
        with open(p, "w") as f:
            f.write("\n".join(x for x in text.splitlines() if not x.startswith("build")) + "\n")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = known_run.main(["--candidate", cand, "--tools", ""])
        self.assertEqual(rc, 2)
        self.assertIn("build id", out.getvalue())

    def test_the_build_id_is_part_of_the_subject_key(self):
        c = candidate.load(EXAMPLE)
        self.assertNotEqual(c.tool("a")["subject_key"], c.tool("b")["subject_key"])
        self.assertEqual(c.tool()["subject_key"], c.tool(c.build)["subject_key"])

    def test_rows_are_judged_at_exactly_the_catalog_tolerance(self):
        spec = known_run.build_spec(tools=("networkx",), graphs={"known_cycle_n8"})
        for r in spec["rows"]:
            self.assertEqual((r["tol"]["abs"], r["tol"]["rel"]), (0.0, 0.0), r["id"])

    def test_a_canary_that_cannot_be_planted_fails(self):
        """The run leaves out every graph with an edge, so no false load can be planted."""
        spec = known_run.build_spec(tools=(), graphs={"known_empty_n3"}, cand=candidate.load(EXAMPLE))
        self.assertEqual(set(spec["unplanted"]), {"P5", "P5M", "P5D"})
        self.assertEqual(spec["no_carrier"], [])

    def test_canaries_ride_on_what_the_candidate_answers(self):
        c = candidate.load(EXAMPLE)
        c.known_entries = {"betweenness": {}}                       # none of the measures CANARIES names
        spec = known_run.build_spec(tools=(), cand=c)
        self.assertEqual((spec["unplanted"], spec["no_carrier"]), ([], []))
        self.assertEqual({r["entry"] for r in spec["rows"] if r.get("canary")}, {"betweenness"})
        c.known_entries = {"node_count": {}}                        # one exact number: no vector, no tolerance
        spec = known_run.build_spec(tools=(), cand=c)
        self.assertEqual((spec["unplanted"], spec["no_carrier"]), ([], ["P1", "P1H", "P3"]))


if __name__ == "__main__":
    unittest.main()
