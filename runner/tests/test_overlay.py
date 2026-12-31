"""What a candidate's own overlay.yaml may say, and what a verdict may count of it (references.overlay_problem,
verify.row_group). The plants: a row held to one tool's differing output, a tolerance no value can miss, and a run whose
only agreement is with its own overlay."""
import os
import tempfile
import unittest

import yaml

from runner import candidate, config, references as refs, selftest, verify

SOURCE = """degree:
  tolerance: {rel: 1.0e-9, abs: 0}
  oracles:
    clean: {}
    half: {differs_when: [onemode], reason: "another count"}
"""


class World(unittest.TestCase):
    sides = SOURCE

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = tmp.name
        self.refs, self.cand = selftest._overlay_world(self.tmp)
        with open(os.path.join(self.refs, "manifest", "core.yaml"), "w") as f:
            f.write(self.sides)
        with open(os.path.join(self.refs, "fixtures", "g6", "meta.json"), "w") as f:
            f.write('{"n": 6, "directed": false, "weighted": false, "tags": ["onemode"]}')
        os.makedirs(os.path.join(self.refs, "golden", "half", "g6"))
        with open(os.path.join(self.refs, "golden", "half", "g6", "degree.csv"), "w") as f:
            f.write("value\n" + "".join(f"{2 * x:g}\n" for x in selftest.CLEAN))

    def overlay(self, source="clean", tolerance=None, scale=1, public=True, **block):
        spec = {"tolerance": tolerance or {"rel": 1e-9, "abs": 0}, "oracles": {f"{source}/degree": {"only_on": ["g6"], **block}}}
        with open(os.path.join(self.cand, "overlay.yaml"), "w") as f:
            yaml.safe_dump({"degree_preset": spec}, f)
        with open(os.path.join(self.cand, "entries.toml"), "w") as f:
            f.write("[verify]\n" + ('degree = {fn = "degree"}\n' if public else "")
                    + f'degree_preset = {{fn = "degree", scale = {scale}}}\n')

    def refused(self, words, **kw):
        self.overlay(**kw)
        with self.assertRaisesRegex(refs.ReferenceError_, words):
            refs.load_manifest(self.refs, None, os.path.join(self.cand, "overlay.yaml"))

    def run_it(self):
        _v, _items, s = verify.run_verify(config.load(), candidate.load(self.cand), self.refs, os.path.join(self.tmp, "out"),
                                          gate=True, canaries=False, emit=lambda s: None)
        return s


class Refused(World):
    def test_the_output_of_a_tool_that_the_manifest_documents_as_differing(self):
        self.refused("on 'g6' the manifest says that half differs from the established value", source="half", scale=2)

    def test_a_tolerance_wider_than_the_manifests(self):
        self.refused(r"tolerance abs 1e\+09, wider than the manifest's 0", tolerance={"rel": 0, "abs": 1e9})
        self.refused("tolerance rel 1e-06, wider than the manifest's 1e-09", tolerance={"rel": 1e-6, "abs": 0})

    def test_a_tolerance_in_the_tools_block(self):
        self.overlay()
        p = os.path.join(self.cand, "overlay.yaml")
        with open(p) as f:
            spec = yaml.safe_load(f)
        spec["degree_preset"]["oracles"]["clean/degree"]["tolerance"] = {"rel": 0, "abs": 1}
        with open(p, "w") as f:
            yaml.safe_dump(spec, f)
        with self.assertRaisesRegex(refs.ReferenceError_, "tolerance abs 1, wider"):
            refs.load_manifest(self.refs, None, p)

    def test_another_comparison_or_a_partial_table(self):
        self.refused("compared as 'ge', which the manifest compares as 'values'", compare="ge")
        self.refused("`partial`, which the manifest does not say", partial=True)
        for word in ("draws", "precision", "expect", "references"):
            self.refused(f"`{word}`, which the manifest does not say", **{word: 1})

    def test_the_candidates_own_word_against_the_comparison(self):
        """Each of these once let a call that answers twice every degree pass, in a row that the report called held to the tool's output."""
        for words, block in (("`differs_on`, which the manifest does not say", {"differs_on": ["g6"], "reason": "mine"}),
                             ("`differs_when`, which the manifest does not say", {"differs_when": ["onemode"], "reason": "mine"}),
                             ("`pending_on`, which the manifest does not say", {"pending_on": ["g6"]}),
                             ("undefined on 'g6', where the manifest does not say", {"undefined_on": ["g6"], "undefined_reason": "mine"}),
                             ("undefined on 'g6', where the manifest does not say", {"undefined_when": ["onemode"], "undefined_reason": "mine"}),
                             ("`lines` names none", {"lines": []})):
            self.refused(words, scale=2, **block)

    def test_a_row_read_otherwise_than_it_is_compared(self):
        """The entry's `compare` says how the values are read, the tool's block how they are compared: twice every degree is the same partition."""
        for mode in ("partition", "sorted"):
            self.overlay(scale=2, compare="values")
            p = os.path.join(self.cand, "overlay.yaml")
            with open(p) as f:
                spec = yaml.safe_load(f)
            spec["degree_preset"]["compare"] = mode
            with open(p, "w") as f:
                yaml.safe_dump(spec, f)
            with self.assertRaisesRegex(refs.ReferenceError_, f"read as '{mode}', which the manifest reads as 'values'"):
                refs.load_manifest(self.refs, None, p)


    def test_an_output_that_the_manifest_compares_with_nothing(self):
        """A file of the pack whose entry has no such side: nothing says how near an answer must come."""
        self.sides_are("clean: {}")
        self.refused("the manifest has no 'degree' of 'half'", source="half")

    def test_a_value_under_review_or_none_at_all(self):
        for said, words in (("pending_on: [g6]", "has half's value under review"), ("undefined_on: [g6]", "half gives no value"),
                            ("undefined_when: [onemode]", "half gives no value"), ("only_on: [g7]", "half gives no value")):
            self.sides_are("clean: {}\n    half: {" + said + "}")
            self.refused(words, source="half")
        self.sides_are("clean: {}\n    half: {}")
        self.overlay(source="half")
        self.assertEqual(refs.load_manifest(self.refs, None, os.path.join(self.cand, "overlay.yaml"))[-1][1], "degree_preset")

    def sides_are(self, text):
        with open(os.path.join(self.refs, "manifest", "core.yaml"), "w") as f:
            f.write("degree:\n  tolerance: {rel: 1.0e-9, abs: 0}\n  oracles:\n    " + text + "\n")

    def bound(self, change=(), **more):
        spec = yaml.safe_load(selftest.OVERLAY_BOUND)
        spec["degree_preset"].update(more)
        for k in change:
            del spec["degree_preset"][k]
        with open(os.path.join(self.cand, "overlay.yaml"), "w") as f:
            yaml.safe_dump(spec, f)
        return refs.load_manifest(self.refs, None, os.path.join(self.cand, "overlay.yaml"))

    def test_every_way_past_the_comparison_is_the_manifests(self):
        """What a row may lean on beside its reference: the manifest's own word passes, another or a wider one is refused."""
        with open(os.path.join(self.refs, "manifest", "core.yaml"), "w") as f:
            f.write(self.sides + "length:\n  compare: le\n  scaled: 1\n  other_side: {abs: 0, rel: 0.5}\n  most: clean/degree\n"
                    "  tolerance: {rel: 0, abs: 0}\n  oracles:\n    clean: {}\n")
        for more in ({}, {"most": "clean/degree"}, {"other_side": {"abs": 0, "rel": 0.1}}):
            self.assertEqual(self.bound(**more)[-1][1], "degree_preset", more)
        for words, change, more in (("no `other_side`", ["other_side"], {}), ("other_side abs 1, wider", (), {"other_side": {"abs": 1, "rel": 0}}),
                                    ("without `scaled: 1`", ["scaled"], {}), ("without `scaled: 1`", (), {"scaled": -1}),
                                    ("`most`, which", (), {"most": "clean/length"}), ("`object`, which", (), {"object": {"check": "mis_check"}}),
                                    ("`uniqueness`, which", (), {"uniqueness": "hits"})):
            with self.assertRaisesRegex(refs.ReferenceError_, words):
                self.bound(change, **more)


class Counted(World):
    sides = "".join(SOURCE.splitlines(True)[:4])

    def test_a_right_row_is_apart_and_the_public_one_agrees(self):
        self.overlay()
        s = self.run_it()
        self.assertEqual((s["verdict"]["agreed"], s["verdict"]["overlay"]), ({"match": 1}, {"match": 1}))
        self.assertEqual(s["cells"], {"overlay": 1, "value": 1})
        self.assertEqual(verify.not_a_pass(s["verdict"]), [])
        line = verify.verdict_line("gate", True, s["verdict"], s["cells"])
        self.assertIn("passes with 1 of 1 cells (a measure on a network) held to a value; of 1 rows (such a cell against one source) 1 agreed", line)
        self.assertIn("; 1 rows of the candidate's own overlay are apart, in no number above", line)
        self.assertTrue(s["screen"][0].startswith("1 measure judged, each with at least one row held to a value: 1 with no wrong row"), s["screen"])
        self.assertTrue(s["screen"][1].startswith("OWN OVERLAY: 1 row of degree_preset"), s["screen"])

    def test_agreement_with_the_own_overlay_alone_is_no_pass(self):
        self.overlay(public=False)
        s = self.run_it()
        self.assertEqual(s["verdict"]["agreed"], {})
        self.assertEqual(verify.not_a_pass(s["verdict"]), ["no row agreed with an established answer"])

    def test_overlay_rows_do_not_thin_the_refusals(self):
        g = {k: {} for k in verify.GROUPS}
        g.update(agreed={"match": 1}, declined={"directed": 3}, overlay={"match": 100})
        self.assertEqual(verify.not_a_pass(g), ["the candidate declined 3 of 4 rows (refusals and its own size limits), more than 50%"])

    def test_a_wrong_overlay_row_still_fails(self):
        self.overlay(scale=2)
        self.assertEqual(self.run_it()["verdict"]["failed"], {"mismatch.value": 1})


if __name__ == "__main__":
    unittest.main()
