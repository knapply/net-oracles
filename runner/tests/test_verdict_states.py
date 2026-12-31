"""What a run may say of a row and of itself (runner/verify.py: settle, row_group, cell_states,
verdict_line). Pure functions; no candidate process.

The three mistakes planted here are those of a trial library whose author declared every mismatch
"our convention" in expect/documented.toml and read "gate passes": a weighted betweenness that keeps
stale predecessors (values of no fixed ratio to the answer), a triad census with two types swapped,
and strongly connected components without the on-stack test (some nodes answer 0).
"""
import math
import os
import re
import tempfile
import unittest
from types import SimpleNamespace

from runner import judge, readings, verify
from runner.judge import Row
from runner.schema import Outcome

TOL = {"abs": 1e-12, "rel": 1e-9}


def meta(**kw):
    m = {"fixture": "g", "entry": "e", "oracle": "definition", "decl": None, "special": None, "mode": "values",
         "waiver": None, "has_golden": True, "pin_id": "g/e/definition", "expect": None, "other_side": None}
    m.update(kw)
    return m


def own(reading=None, named=None, **kw):
    return meta(decl="differs", waiver="file", own_reading=reading, named=named, **kw)


def settle(m, ours, ref, tol=TOL):
    pin = {"relation": "differs", "values": list(ours)}
    return verify.settle(m, ours, ref, tol, pin, None)


class OwnDeclarations(unittest.TestCase):
    """A candidate's own declaration is tested where it names a reading and is its author's word
    where it names none; neither is counted among the rows that agreed."""

    BETWEENNESS = [0.0, 3.0, 12.5, 126.0, 7.0]
    CENSUS = [10.0, 20.0, 5.0, 427.0, 425.0, 3.0]
    COMPONENTS = [0.0, 1.0, 1.0, 2.0, 19.0, 19.0]

    def test_a_reason_alone_is_the_authors_word(self):
        out, detail, cls = settle(own(), [1.0, 2.0], [2.0, 2.0])
        self.assertEqual((out, cls), (Outcome.documented, verify.OWN_UNTESTED))
        self.assertIn("unverified, by its author's word", detail)

    def test_a_stated_factor_that_holds_is_tested(self):
        ref = self.BETWEENNESS
        out, _d, cls = settle(own([{"scale": 2}]), [2 * v for v in ref], ref)
        self.assertEqual((out, cls), (Outcome.documented, verify.OWN_TESTED))

    def test_mistake_1_stale_predecessors_fit_no_factor(self):
        ref = self.BETWEENNESS
        wrong = [2 * v for v in ref]
        wrong[3] = 536.0                         # "index 37: 536.0 against 126.0"
        out, detail, _c = settle(own([{"scale": 2}]), wrong, ref)
        self.assertEqual(out, Outcome.mismatch_value)
        self.assertIn("fits neither the reference nor the reading its author declared", detail)
        # and the convention of another tool does not cover it either
        m = own([{"same_as": "2 * networkx"}], named={"networkx": ref})
        self.assertEqual(settle(m, wrong, ref)[0], Outcome.mismatch_value)
        self.assertEqual(settle(m, [2 * v for v in ref], ref)[2], verify.OWN_TESTED)

    def test_mistake_2_two_swapped_types_are_no_reading_a_candidate_may_state(self):
        manifest = [("core", "triad_census", {"compare": "values", "oracles": {"definition": {}, "sna": {}}})]
        d = verify.Declaration("our convention")
        d.reading = [{"permutation": True}]
        bad = verify.own_reading_problems({("g", "triad_census", "definition"): d}, manifest)
        self.assertEqual(len(bad), 1)
        self.assertIn("not one a candidate may state", bad[0])
        # with the forms it may state, the swap fits nothing
        ref = self.CENSUS
        swapped = ref[:3] + [ref[4], ref[3]] + ref[5:]
        for reading, named in (([{"scale": 2}], None), ([{"same_as": "sna"}], {"sna": ref})):
            self.assertEqual(settle(own(reading, named), swapped, ref)[0], Outcome.mismatch_value, reading)

    def test_a_form_the_manifest_documents_for_the_entry_is_open(self):
        manifest = [("core", "e", {"oracles": {"definition": {}, "tool": {"expect": [{"permutation": True}]}}})]
        d = verify.Declaration("as tool orders them")
        d.reading = [{"permutation": True}]
        self.assertEqual(verify.own_reading_problems({("g", "e", "definition"): d}, manifest), [])

    def test_mistake_3_missing_components_fit_no_factor_and_zero_is_no_reading(self):
        ref = self.COMPONENTS
        wrong = ref[:4] + [0.0, 19.0]            # "index 19: 0.0 against 19.0"
        self.assertEqual(settle(own([{"scale": 0.5}]), wrong, ref)[0], Outcome.mismatch_value)
        manifest = [("topography", "components_strong", {"oracles": {"definition": {}}})]
        d = verify.Declaration("our convention")
        d.reading = [{"values": [0]}]
        self.assertTrue(verify.own_reading_problems({("g", "components_strong", "definition"): d}, manifest))

    def test_all_three_declared_our_convention_is_not_a_pass(self):
        rows, metas = [], {}
        for i, (ours, ref) in enumerate((([536.0, 1.0], [126.0, 1.0]), ([425.0, 427.0], [427.0, 425.0]),
                                         ([0.0, 19.0], [19.0, 19.0]))):
            out, detail, cls = settle(own(), ours, ref)
            rows.append(Row(f"r{i}", "verify", out, detail, info={"class": cls}))
            metas[f"r{i}"] = own(entry=f"e{i}")
        rows.append(Row("ok", "verify", Outcome.match, "", info={"class": "match"}))
        metas["ok"] = meta(entry="ok")
        b = type("B", (), {"meta": metas})()
        v = judge.Verdict(rows, 4, 4)
        self.assertTrue(v.passed)                # every row is allowed
        groups = verify.verdict_groups(v, b)
        self.assertEqual(sum(groups["own_untested"].values()), 3)
        line = verify.verdict_line("gate", True, groups, verify.cell_counts(verify.cell_states(v, b)))
        self.assertTrue(line.startswith("gate does not pass"), line)
        self.assertNotIn("gate passes", line)
        self.assertIn("3 unverified by its author's word", line)
        self.assertIn("3 own_untested", line)    # the cells, by reason

    def test_nothing_but_zeros_is_no_reading(self):
        ref = [0.0, 3.5, 12.0, 7.25, 1.0]
        manifest = [("core", "e", {"oracles": {"definition": {}}})]
        d = verify.Declaration("our convention")
        d.reading = [{"scale": 0}]
        self.assertTrue(verify.own_reading_problems({("g", "e", "definition"): d}, manifest))
        for reading in ([{"scale": 2}], [{"values": [0]}], [{"le": True}], [{"within": {"abs": 1}}]):
            m = own(reading, range=(0.0, 1.0))
            unit = [x / 12.0 for x in ref]
            self.assertNotIn(settle(m, [0.0] * 5, unit)[2], (verify.OWN_TESTED, verify.OWN_UNLISTED), reading)

    def test_some_elements_equal_and_some_scaled_is_no_reading(self):
        out, _d, _c = settle(own([{"scale": 2}]), [0.0, 7.0, 12.0, 14.5, 1.0], [0.0, 3.5, 12.0, 7.25, 1.0])
        self.assertEqual(out, Outcome.mismatch_value)

    def test_a_constant_inside_the_tolerance_is_not_excused_by_a_reading(self):
        wide, ref = {"abs": 0.04, "rel": 0.0}, [0.31, 0.30, 0.33, 0.32]
        self.assertEqual(settle(own([{"scale": 2}]), [0.315] * 4, ref, wide)[2], verify.OWN_UNTESTED)

    def test_the_readings_the_manifest_knows(self):
        spec = {"oracles": {"definition": {}, "a": {"expect": [{"scale": 2}]}, "b": {"expect": [{"same_as": "definition/e_b"}]}}}
        for form, listed in (({"scale": 2.0}, True), ({"scale": 3}, False), ({"same_as": "a"}, True),
                             ({"same_as": "definition/e_b"}, True), ({"same_as": "definition/other"}, False),
                             ({"same_as": "2 * a"}, False)):
            self.assertEqual(verify.listed_reading(form, spec), listed, form)
        m = own([{"scale": 3}], own_listed=[])
        self.assertEqual(settle(m, [3.0, 6.0], [1.0, 2.0])[2], verify.OWN_UNLISTED)

    def test_a_factor_against_a_summary(self):
        from runner import sized
        ref = [float(i % 97) + 0.5 for i in range(3000)]
        m = own([{"scale": 2}], summary=sized.summarize(ref), exact=False)
        self.assertEqual(settle(m, [2 * x for x in ref], [])[2], verify.OWN_TESTED)
        self.assertEqual(settle(m, [2 * x for x in ref[:-1]] + [ref[-1] + 9], [])[0], Outcome.mismatch_value)

    def test_a_reading_whose_named_output_is_absent_stays_untested(self):
        m = own([{"same_as": "networkx"}], named={"networkx": None})
        self.assertEqual(settle(m, [2.0], [1.0])[2], verify.OWN_UNTESTED)

    def test_load_declared_reads_the_reading(self):
        p = os.path.join(tempfile.mkdtemp(), "documented.toml")
        with open(p, "w") as f:
            f.write('[[documented]]\nfixture = "g"\nmeasure = "e"\noracle = "definition"\nreason = "pairs"\n'
                    'reading = [{scale = 2}]\n[[documented]]\nfixture = "h"\nmeasure = "e"\noracle = "definition"\n'
                    'reason = "our convention"\n')
        d = verify.load_declared(p)
        self.assertEqual(d[("g", "e", "definition")].reading, [{"scale": 2}])
        self.assertIsNone(d[("h", "e", "definition")].reading)
        self.assertEqual("x: " + d[("h", "e", "definition")], "x: our convention")


class DocumentedRows(unittest.TestCase):
    """The reference is a tool's value under its documented difference: what holds the candidate's."""

    def row(self, ours, ref, expect, known=None, **kw):
        m = meta(decl="differs", waiver="tag", expect=expect, established=known, **kw)
        out, detail, cls = settle(m, ours, ref)
        return (out, verify.row_group(cls, m, detail)) if out == Outcome.documented else (out, None)

    def test_the_established_value_is_asked_for(self):
        for expect in ([{"same_as": "x"}], [{"values": [0]}], [{"instead": [0]}], [{"le": True}], None):
            named = {"x": [0.0]}
            self.assertEqual(self.row([5.0], [0.0], expect, (False, "definition"), named=named)[0], Outcome.mismatch_value, expect)
        self.assertEqual(self.row([5.0], [0.0], [{"same_as": "x"}], (True, "definition"), named={"x": [0.0]})[1],
                         ("manifest", "tested"))
        # the named output is missing: the row is untested, and never pinned
        self.assertEqual(self.row([5.0], [0.0], [{"same_as": "x"}], (True, "definition"), named={"x": None})[1],
                         ("not_judged", "untested"))

    def test_without_one_a_form_that_reads_the_tool_alone_tests_nothing(self):
        nan = float("nan")
        for expect, ref, ours in (([{"instead": ["NA"]}], [verify.cells.NA], [123.0, 456.0]),
                                  ([{"values": {"is": [0, "nan"], "at": [0, 1, 2]}}], [0.0, nan, 0.0], [5.0, 1e9, -3.0]),
                                  ([{"same_as": "x"}], [1.0], [7.0]), ([{"within": {"abs": 1}}], [0.5], [0.9])):
            got = self.row(ours, ref, expect, named={"x": [1.0]}, range=(0.0, 1.0) if ref == [0.5] else None)
            self.assertEqual(got[1], ("not_judged", "untested"), expect)
        # a constant due where there is no value: an answer with a number there is wrong
        self.assertEqual(self.row([nan, 2.0], [0.0, 2.0], [{"values": [0]}])[1], ("not_judged", "untested"))
        self.assertEqual(self.row([5.0, 2.0], [0.0, 2.0], [{"values": [0]}])[0], Outcome.mismatch_value)
        self.assertEqual(self.row([1.0, 2.0], [2.0, 4.0], [{"scale": 2}])[1], ("manifest", "tested"))
        self.assertEqual(self.row([1.0, 4.0, 3.0], [2.0, 4.0, 6.0], [{"scale": 2}])[0], Outcome.mismatch_value)
        self.assertEqual(self.row([1e12], [1.0], [{"le": True}])[1], ("manifest", "direction"))
        self.assertEqual(self.row([0.0], [1.0], [{"ge": True}], range=(0.0, 1.0))[1], ("not_judged", "untested"))
        self.assertEqual(self.row([-9.0], [1.0], None)[1], ("not_judged", "pinned"))

    def test_a_property_is_asked_of_the_candidate(self):
        from runner import objects
        g = objects.Graph(3, False, [(0, 1, 1.0), (1, 2, 1.0)])
        e = [{"property": "greedy_color_valid"}]
        self.assertEqual(self.row([1.0, 0.0, 1.0], [0.0, 1.0, 0.0], e, graph=g)[1], ("manifest", "property"))
        self.assertEqual(self.row([1.0, 1.0, 0.0], [0.0, 1.0, 0.0], e, graph=g)[0], Outcome.mismatch_value)


class VerdictLine(unittest.TestCase):
    def groups(self, **kw):
        g = {k: {} for k in verify.GROUPS + ("failed",)}
        g.update(kw)
        return g

    def test_a_pass_names_the_three_numbers(self):
        line = verify.verdict_line("gate", True, self.groups(agreed={"match": 10}, manifest={"tested": 2, "pinned": 1, "window": 4},
                                                             not_judged={"only_on": 4, "one_sided": 1}))
        self.assertEqual(line, "gate passes: of 22 rows (such a cell against one source) 10 agreed with the established answer, 7 differ as the manifest "
                               "documents (2 of them tested against its stated form, 4 inside a stated window, which is no test of the value), "
                               "5 not judged (4 only_on, 1 one_sided)")

    def test_the_cells_lead_and_every_part_adds_up(self):
        """Every group of rows and every state of a cell is in one number, and a part without any is not named."""
        g = {k: {k: i + 1} for i, k in enumerate(verify.GROUPS + ("failed", verify.CHECK_FAILED))}
        g["estimate"] = {verify.OWN_DRAWS: 3}
        cells = {"value": 40, "summary": 1, "reading": 2, "bounded": 3, "no_value": 4, "failed": 5, verify.CHECK_FAILED: 6, "estimate:own_draws": 7,
                 "coarse:rounded": 8, verify.NUMBER_NO_VALUE: 9, "not_judged:only_on": 10, "declined": 11, "overlay": 12}
        text, rows = verify.cells_text(cells), verify.rows_text(g)
        parts = lambda s: [int(x) for x in re.findall(r"(?:^|, )(\d+) (?=[a-z])", re.sub(r"\([^()]*(\([^()]*\))?[^()]*\)", "()", s))]
        self.assertTrue(text.startswith("50 of 106 cells (a measure on a network) held to a value (40 by the established value, 1 by every number"), text)
        self.assertEqual(sum(parts(text)), 106)
        head, rest = re.match(r"of (\d+) rows \(such a cell against one source\) (.*?);", rows).groups()
        apart = sum(sum(g[k].values()) for k in (verify.NO_SOURCE, "overlay"))
        self.assertEqual((sum(parts(rest)), int(head)), (int(head), sum(sum(d.values()) for d in g.values()) - apart))
        self.assertIn(f"; {sum(g[verify.NO_SOURCE].values())} more have a source without a value on that network", rows)
        line = verify.verdict_line("verify", True, self.groups(agreed={"match": 1}), {"value": 1})
        self.assertEqual(line, "verify passes with 1 of 1 cells (a measure on a network) held to a value; of 1 rows (such a cell against one source) "
                               "1 agreed with the established answer")

    def test_a_source_without_a_value_there_is_no_row_of_the_count(self):
        none = meta(decl="undefined", why=verify.ONLY_ON, has_golden=False)
        for cls in ("undefined", verify.UNPINNED):
            self.assertEqual(verify.row_group(cls, dict(none, unpinned_why=verify.ONLY_ON)), (verify.NO_SOURCE, verify.ONLY_ON))
            self.assertEqual(verify.row_group(cls, dict(none, has_golden=True, unpinned_why=verify.ONLY_ON))[0], "not_judged")
        # and it stays among the rows of which a candidate may decline half: the rule of a pass is as it was
        g = self.groups(agreed={"match": 2}, declined={"directed": 3}, no_source={"only_on": 1})
        self.assertEqual(verify.not_a_pass(g), [])

    def test_a_failure_is_a_failure(self):
        self.assertEqual(verify.verdict_line("gate", False, self.groups(failed={"mismatch.value": 2})),
                         "gate fails: 2 rows failed; of 2 rows (such a cell against one source) 2 failed")

    def test_a_failure_names_what_nothing_judged(self):
        line = verify.verdict_line("gate", False, self.groups(failed={"mismatch.value": 2}, agreed={"match": 10}, not_judged={"only_on": 4, "one_sided": 1}))
        self.assertEqual(line, "gate fails: 2 rows failed; of 17 rows (such a cell against one source) 2 failed, 10 agreed with the "
                               "established answer, 5 not judged (4 only_on, 1 one_sided)")

    def test_held_to_names_digests_and_whose_they_are(self):
        d = tempfile.mkdtemp()
        os.makedirs(os.path.join(d, "expect"))
        with open(os.path.join(d, "expect", "budget.toml"), "w") as f:
            f.write("[verify]\ndocumented = 9999\n")
        cand = type("C", (), {"expect_path": lambda self, n: os.path.join(d, "expect", n)})()
        h = verify.held_to(cand, d)
        self.assertEqual(len(h["budget"]), 64)
        self.assertIsNone(h["pins"])
        self.assertTrue(h["own"])
        text = verify.held_text(h)
        self.assertIn("the candidate's own", text)
        self.assertIn(h["budget"][:16], text)
        self.assertIn(h["base"][:16], text)
        other = verify.held_to(cand, d, "the reviewing repository's main branch")
        self.assertFalse(other["own"])
        self.assertIn("held by the reviewing repository's main branch", verify.held_text(other))

    def test_the_share_of_the_manifest(self):
        text = verify.share_text({"entries": 1650, "mapped": 13, "by_area": {"core": [11, 120], "paths": [0, 40],
                                                                            "graph_theory": [2, 60]}})
        self.assertIn("13 of the manifest's 1650 measures (0.8%)", text)
        self.assertIn("core 11 of 120", text)
        self.assertIn("nothing is said about the 1637 measures it does not map", text)


class CannotFail(unittest.TestCase):
    """A row that a tag waives without a form accepts every answer, so the one that agrees was not tested."""

    REF = [5.0, 3.0, 4.0]

    def classes(self, **kw):
        m = meta(decl="differs", waiver="tag", **kw)
        return [verify.first_look(m, ours, self.REF, TOL, None)[2] for ours in (list(self.REF), [0.0] * 3, [6.25] * 3)]

    def test_no_form(self):
        same, zero, high = self.classes()
        self.assertEqual((zero, high), (verify.UNPINNED,) * 2)              # not judged, whatever stands there
        self.assertEqual(same, verify.CANNOT_FAIL)
        self.assertNotIn(verify.CANNOT_FAIL, verify.AGREED)
        self.assertIn(verify.CANNOT_FAIL, verify.NOT_VALUE_CHECKED)
        self.assertEqual(verify.row_group(verify.CANNOT_FAIL, meta()), ("not_judged", verify.CANNOT_FAIL))

    def test_a_form_or_an_established_value_can_fail_it(self):
        self.assertEqual(self.classes(expect=[{"scale": 2.0}])[0], "match")
        self.assertEqual(self.classes(established=(True, "definition"))[0], "match")

    def test_a_bound_is_no_established_value(self):
        self.assertEqual(self.classes(established=(True, "definition"), only_bounds=True)[0], verify.CANNOT_FAIL)

    def test_a_reading_whose_output_is_missing_cannot_fail_it(self):
        self.assertEqual(self.classes(expect=[{"same_as": "x/y"}], named={"x/y": None})[0], verify.CANNOT_FAIL)


class OneTotal(unittest.TestCase):
    """The shares of a sampled row have one sum, and an answer that has another is no estimate: every plant is
    far inside the sampling tolerance at every index."""

    REF = [0.32, 0.18, 0.25, 0.25]
    TOL = {"abs": 0.018, "rel": 0.0}

    def outcome(self, ours, total=True):
        return verify.settle(meta(total=total), ours, self.REF, self.TOL, None, None)[0]

    def test_the_plants(self):
        n = 40
        for ours in ([v * n / (n - 1) for v in self.REF], [v * (1 + 1e-6) for v in self.REF], [0.32 * 1.01] + self.REF[1:]):
            self.assertEqual(self.outcome(ours), Outcome.mismatch_value, ours)
            self.assertEqual(self.outcome(ours, total=False), Outcome.match, ours)       # what the tolerance alone says

    def test_an_estimate_passes(self):
        self.assertEqual(self.outcome([0.3242, 0.17685, 0.25095, 0.248]), Outcome.match)
        self.assertEqual(self.outcome(list(self.REF)), Outcome.match)


class NoInformation(unittest.TestCase):
    """A row whose tolerance exceeds its reference's spread cannot tell an answer from a constant:
    the reference's mean with a jitter and the reference reversed match it, so a match there is
    "cannot tell", not a value check. Where the spread exceeds the tolerance both plants fail."""

    WIDE = {"abs": 0.05, "rel": 0.0}
    REF = [0.10, 0.12, 0.11, 0.14, 0.13, 0.12]

    def plants(self, ref):
        mu = sum(ref) / len(ref)
        jitter = [mu + (1e-7 if i % 2 else -1e-7) for i in range(len(ref))]
        return jitter, list(reversed(ref))

    def test_jitter_and_reversal_are_not_a_pass_where_the_tolerance_exceeds_the_spread(self):
        for ours in self.plants(self.REF) + (list(self.REF),):
            out, detail, cls = verify.settle(meta(), ours, self.REF, self.WIDE, None, None)
            self.assertEqual((out, cls), (Outcome.match, verify.CANNOT_TELL), ours)
            self.assertIn("cannot tell", detail)
            self.assertEqual(verify.row_group(cls, meta()), ("not_judged", verify.CANNOT_TELL))

    def test_jitter_and_reversal_fail_where_the_spread_exceeds_the_tolerance(self):
        ref = [0.1, 0.9, 0.3, 0.7, 0.2, 0.5]
        for ours in self.plants(ref):
            self.assertNotEqual(verify.settle(meta(), ours, ref, self.WIDE, None, None)[0], Outcome.match, ours)
        self.assertEqual(verify.settle(meta(), list(ref), ref, self.WIDE, None, None)[2], "match")

    def test_a_last_bit_decides_nothing(self):
        solver, residue = {"abs": 0.0, "rel": 1e-5}, [0.2 + 5e-7, 0.2 - 5e-7, 0.2, 0.2, 0.2]
        for ref, tol, want in ((residue, solver, Outcome.match), (self.REF, self.WIDE, Outcome.mismatch_value)):
            mu = sum(ref) / len(ref)
            for ours in ([mu] * len(ref), [mu + 1e-12] + [mu] * (len(ref) - 1)):
                self.assertEqual(verify.settle(meta(), ours, ref, tol, None, None)[0], want)

    def test_a_reference_without_variation_is_a_value(self):
        ref = [0.25] * 6
        self.assertEqual(verify.settle(meta(), list(ref), ref, self.WIDE, None, None)[2], "match")
        self.assertEqual(judge.cannot_tell(0.25, 0.25, self.WIDE), "")

    def test_a_relative_tolerance(self):
        self.assertTrue(judge.cannot_tell(100.0, 110.0, {"abs": 0.0, "rel": 0.06}))
        self.assertEqual(judge.cannot_tell(100.0, 130.0, {"abs": 0.0, "rel": 0.06}), "")
        self.assertEqual(judge.cannot_tell(0.0, 1.0, {"abs": 1e-12, "rel": 1e-9}), "")

    def test_a_single_value_is_not_such_a_row(self):
        self.assertEqual(verify.settle(meta(), [0.5], [0.5], self.WIDE, None, None)[2], "match")

    def test_a_value_the_tolerance_does_not_separate_from_zero(self):
        # a quality of 0.012 held to 0.02: all zeros matches, so the row does not tell it from none
        for ours in ([0.012], [0.0]):
            out, detail, cls = verify.settle(meta(), ours, [0.012], {"abs": 0.02, "rel": 0.0}, None, None)
            self.assertEqual((out, cls), (Outcome.match, verify.CANNOT_TELL), ours)
            self.assertIn("zero equals it", detail)
        self.assertEqual(verify.settle(meta(), [0.0], [0.0], {"abs": 0.02, "rel": 0.0}, None, None)[2], "match")
        self.assertEqual(verify.settle(meta(), [1e-17], [0.0], TOL, None, None)[2], "match")
        self.assertEqual(verify.settle(meta(), [0.0], [3e-13], TOL, None, None)[2], "match")


class Cells(unittest.TestCase):
    """A cell that no row holds to a value is not judged, whatever its rows' outcomes."""

    def state(self, *rows):
        rs, metas = [], {}
        for i, (out, cls, m, info) in enumerate(rows):
            rs.append(Row(f"r{i}", "verify", out, "", info=dict(info, **{"class": cls})))
            metas[f"r{i}"] = m
        b = type("B", (), {"meta": metas})()
        return verify.cell_states(judge.Verdict(rs, len(rs), len(rs)), b)[("g", "e")]

    def und(self, why, values=(0.0,)):
        return (Outcome.undefined, "undefined", meta(decl="undefined", why=why), {"pin_now": {"values": list(values)}})

    def test_only_undefined_rows(self):
        self.assertEqual(self.state(self.und(verify.ONLY_ON)), "not_judged:only_on")
        self.assertEqual(self.state(self.und(verify.NOT_COMPUTED)), "not_judged:not_computed")
        self.assertEqual(self.state(self.und("undefined", [])), "no_value")
        self.assertEqual(self.state(self.und(verify.NOT_COMPUTED), self.und("undefined")), "not_judged:not_computed")

    def test_no_value_where_the_measure_has_none(self):
        nan = float("nan")
        self.assertEqual(self.state(self.und("undefined", [nan, nan])), "no_value")
        self.assertEqual(self.state(self.und("undefined", [])), "no_value")
        # a graph the stated domain leaves out: the domain is no evidence that "no value" is right
        self.assertEqual(self.state(self.und(verify.OUTSIDE_DOMAIN, [nan])), "not_judged:outside_domain")
        self.assertEqual(self.state(self.und(verify.OUTSIDE_DOMAIN, [nan]), self.und("undefined", [nan])),
                         "not_judged:outside_domain")
        self.assertEqual(verify.undefined_why({}, "real_small_bea_use71", "closeness_weighted", "definition"),
                         verify.OUTSIDE_DOMAIN)
        # a search that was not run has a value: NaN is no certificate there
        self.assertEqual(self.state(self.und(verify.NOT_COMPUTED, [nan])), "not_judged:not_computed")

    def test_a_number_where_every_source_says_there_is_none_is_apart(self):
        """Neither right nor wrong, and not the same as a cell that no source covers: the manifest speaks of it."""
        none, nan = self.und("undefined", [0.5, 1.0]), float("nan")
        self.assertEqual(self.state(none), verify.NUMBER_NO_VALUE)
        self.assertEqual(self.state(none, self.und(verify.ONLY_ON, [0.5, 1.0])), verify.NUMBER_NO_VALUE)
        self.assertEqual(self.state(self.und("undefined", [nan, 1.0])), verify.NUMBER_NO_VALUE)
        self.assertEqual(self.state(none, self.und(verify.NOT_COMPUTED)), "not_judged:not_computed")     # there is a value, and no source gives it
        self.assertEqual(self.state(none, (Outcome.match, "match", meta(), {})), "value")
        # a tool that departs where the definition has no value says nothing of a value; without the definition's word it may
        departs = (Outcome.documented, "documented", meta(decl="differs", waiver="tag"), {})
        says = self.und("undefined", [0.5])
        says[2]["oracle"] = "igraph"
        self.assertEqual(self.state(departs, says), "not_judged:pinned")
        says[2]["oracle"] = "definition"
        self.assertEqual(self.state(departs, says), verify.NUMBER_NO_VALUE)
        checked = self.und("undefined", [1.0])
        checked[2]["object"] = {"check": "x"}
        self.assertEqual(self.state(checked), "not_judged:undefined")                                    # an object is no number
        self.assertNotIn(verify.NUMBER_NO_VALUE, verify.CELL_HELD)

    def test_a_value_row_holds_the_cell(self):
        self.assertEqual(self.state(self.und("undefined"), (Outcome.match, "match", meta(), {})), "value")

    def test_bounds(self):
        one = (Outcome.match, verify.ONE_SIDED, meta(special="le"), {})
        two = (Outcome.match, verify.BOUNDED, meta(special="le"), {})
        self.assertEqual(self.state(one), "not_judged:one_sided")
        self.assertEqual(self.state(one, two), "bounded")

    def test_a_waived_row_is_not_covered_by_one_that_agrees(self):
        right = (Outcome.match, "match", meta(), {})
        self.assertEqual(self.state(right, (Outcome.documented, verify.OWN_UNTESTED, own(), {})), "not_judged:own_untested")
        self.assertEqual(self.state(right, (Outcome.documented, verify.OWN_TESTED, own(), {})), "reading")

    def test_rows_that_hold_a_part_hold_no_cell(self):
        for cls, group in (("partial", "in_part"), (verify.MATCH_CONSTANT, "in_part"), ("waived_match", "repeats")):
            self.assertEqual(verify.row_group(cls, meta()), (group, cls))
            self.assertEqual(self.state((Outcome.match, cls, meta(), {})), "not_judged:" + cls)

    def test_an_answer_that_repeats_a_documented_departure_agrees_with_nothing(self):
        """karate: igraph's walktrap gives 0.35322 by its defect F010, the definition 0.41979."""
        m = meta(decl="differs", waiver="cell", entry="walktrap")
        out, detail, cls = verify.settle(m, [0.35322156476002636], [0.35322156476002636], TOL,
                                         {"relation": "agrees", "values": [0.35322156476002636]}, None)
        self.assertEqual((out, cls), (Outcome.match, "waived_match"), detail)
        self.assertIn("repeats its value", detail)
        groups = {g: {} for g in verify.GROUPS}
        groups[verify.row_group(cls, m)[0]][cls] = 1
        line = verify.verdict_line("run", True, groups)
        self.assertNotIn("agreed with the established answer", line)
        self.assertNotIn("agree in part", line)
        self.assertIn("1 repeat a tool's value where the manifest documents that it departs", line)

    def test_a_failed_row_fails_the_cell(self):
        self.assertEqual(self.state((Outcome.mismatch_value, "mismatch.value", meta(), {}),
                                    (Outcome.match, "match", meta(), {})), "failed")

    def test_the_class_of_a_bound(self):
        ref = [10.0]
        open_ = meta(special="le", other_side={"abs": 0.0, "rel": 1.0})
        out, detail, cls = verify.settle(open_, [0.0], ref, TOL, None, None)
        self.assertEqual((out, cls), (Outcome.match, verify.ONE_SIDED))
        self.assertIn("not judged below", detail)
        proven = meta(special="le", other_side={"abs": 0.0, "rel": 0.5}, other_proven=True)
        self.assertEqual(verify.settle(proven, [7.0], ref, TOL, None, None)[2], verify.BOUNDED)
        self.assertEqual(verify.settle(proven, [0.0], ref, TOL, None, None)[0], Outcome.mismatch_value)

    def test_a_marker_below_zero_is_not_inside_a_proven_factor(self):
        # "no tour" written as -1: zero is above it and within the factor's width, and no theorem says so
        proven = meta(special="ge", other_side={"abs": 0.0, "rel": 8.0}, other_proven=True)
        out, detail, cls = verify.settle(proven, [0.0], [-1.0], TOL, None, None)
        self.assertEqual((out, cls), (Outcome.match, verify.ONE_SIDED))
        self.assertEqual(verify.settle(proven, [12.0], [10.0], TOL, None, None)[2], verify.BOUNDED)


class ExitCode(unittest.TestCase):
    """The gate's exit code, through the command line (verify.main): a run with rows on their
    author's word exits 3, apart from a pass (0) and from a mismatch (1). The candidate process and
    the pack are replaced (run_verify, open_pack); the rows are settled by the real settle, the
    summary is the real summarize, and everything after it is the command's own code."""

    def run_gate(self, rows_in, gate=True):
        import contextlib
        import io
        import json
        import shutil
        import time
        from unittest import mock
        from runner import config
        refs = verify.refs
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        example = os.path.join(config.REPO, "examples", "candidate-networkx")
        cand, base = os.path.join(d, "cand"), os.path.join(d, "base")
        shutil.copytree(example, cand)
        shutil.copytree(example, base)
        rows, metas = [], {}
        for i, (m, ours, ref) in enumerate(rows_in):
            out, detail, cls = settle(m, ours, ref) if m.get("waiver") else verify.settle(m, ours, ref, TOL, None, None)
            rows.append(Row(f"r{i}", "verify", out, detail, info={"class": cls}))
            metas[f"r{i}"] = dict(m, entry=f"e{i}")
        b = type("B", (), {"meta": metas, "refs": {}})()
        v = judge.Verdict(rows, len(rows), len(rows))
        summary = verify.summarize(v, len(rows), time.time(), b, "pin", {})
        summary.update(platform={"os": "test", "limitations": []}, relabel=None, sized={}, canaries=1, canaries_expected=1,
                       mapped={"mapped": 1, "of": 2, "areas": {}},
                       held_to=verify.held_to(type("C", (), {"expect_path": lambda self, n: os.path.join(cand, "expect", n)})(),
                                              base, None))
        argv = ["--candidate", cand, "--out", os.path.join(d, "out")]
        if gate:
            argv += ["--gate", "--base", base, "--build", "example-1", "--pack", os.path.join(d, "p.tar.zst")]
        else:
            argv += ["--refs", d]
        os.makedirs(os.path.join(d, "out"))
        text = io.StringIO()
        with mock.patch.object(verify, "run_verify", return_value=(v, [], summary)), \
                mock.patch.object(refs, "open_pack", return_value=d), \
                mock.patch.object(refs, "pin_problems", return_value=[]), \
                mock.patch.object(verify, "open_sized", return_value=[]), \
                mock.patch.object(verify, "share_text", return_value="share"), \
                contextlib.redirect_stdout(text):
            rc = verify.main(argv)
        written = None
        if gate:
            with open(os.path.join(d, "out", "summary.json")) as f:
                written = json.load(f)
        return rc, text.getvalue(), written

    AGREE = (meta(), [1.0, 2.0], [1.0, 2.0])
    WORD = (own(), [0.0, 19.0], [19.0, 19.0])
    TESTED = (own([{"scale": 2.0}]), [2.0, 4.0], [1.0, 2.0])
    WRONG = (meta(), [1.0, 3.0], [1.0, 2.0])

    def test_a_pass_exits_0(self):
        rc, text, written = self.run_gate([self.AGREE] * 9 + [self.TESTED])
        self.assertEqual(rc, 0, text)
        self.assertIn("gate passes with", text)
        self.assertEqual(written["exit"], 0)

    def test_the_candidates_own_conventions_may_not_carry_the_run(self):
        rc, text, _w = self.run_gate([self.AGREE] * 8 + [self.TESTED])
        self.assertEqual(rc, 3, text)
        self.assertIn("1 of the 9 rows held to a value differ by the candidate's own convention, more than 10%", text)

    def test_a_reading_the_manifest_does_not_know_exits_3(self):
        m, ours, ref = self.TESTED
        rc, text, _w = self.run_gate([self.AGREE] * 20 + [(dict(m, own_listed=[]), ours, ref)])
        self.assertEqual(rc, 3, text)
        self.assertIn("1 of them fit a reading that the manifest does not know", text)

    def test_rows_on_their_authors_word_exit_3(self):
        rc, text, written = self.run_gate([self.AGREE, self.WORD])
        self.assertEqual(rc, verify.EXIT_UNVERIFIED, text)
        self.assertEqual(rc, 3)
        self.assertIn("gate does not pass", text)
        self.assertNotIn("gate passes", text)
        self.assertIn("exit 3:", text)
        self.assertEqual(written["exit"], 3)

    def test_a_mismatch_exits_1_also_beside_such_rows(self):
        rc, text, written = self.run_gate([self.AGREE, self.WORD, self.WRONG])
        self.assertEqual(rc, 1, text)
        self.assertIn("gate fails", text)

    def test_outside_the_gate_the_code_says_what_the_line_says(self):
        rc, text, _ = self.run_gate([self.AGREE, self.WORD], gate=False)
        self.assertEqual(rc, 3, text)
        self.assertIn("verify does not pass", text)

    def test_the_codes_are_distinct(self):
        self.assertEqual(len({verify.EXIT_PASS, verify.EXIT_FAIL, verify.EXIT_INFRA, verify.EXIT_UNVERIFIED}), 4)


class PinnedWrong(unittest.TestCase):
    """--pin writes whatever the candidate answers. On a row that nothing else holds, a wrong value counted as `differs as the manifest
    documents` once it was pinned; without the pin it was not judged."""

    def test_a_pin_moves_no_row_out_of_not_judged(self):
        meta = {"special": None, "decl": "differs", "waiver": "manifest", "mode": "values", "has_golden": True, "expect": [{"values": [0]}],
                "established": None, "decl_reason": "", "entry": "x", "oracle": "o", "fixture": "g"}
        ours, ref, tol = [math.nan, math.nan], [0.0, 0.0], {"abs": 0.0, "rel": 1e-9}
        _o, detail, cls = verify.first_look(meta, ours, ref, tol, None)
        self.assertEqual(verify.row_group(cls, meta, detail), ("not_judged", "untested"))       # the reason is the same before the pin
        self.assertIn("states no form that your value could be tested against", detail)
        out, detail, cls = verify.settle(meta, ours, ref, tol, {"relation": "differs", "values": ours}, None)
        self.assertEqual((out, verify.row_group(cls, meta, detail)), (Outcome.documented, ("not_judged", "untested")))


class OwnSizeLimit(unittest.TestCase):
    """A row that the candidate's own [sized] table leaves out was once `not_judged` like one the reference does not have, and any number
    of them passed."""

    def test_it_counts_as_declined_and_half_of_a_run_is_too_many(self):
        own, theirs = f"{verify.OWN_LIMIT} linear 9 over 1", "size-limited by the reference: igraph timeout"
        self.assertEqual(verify.row_group(verify.SIZE_LIMITED, {}, own), ("declined", "own_size_limit"))
        self.assertEqual(verify.row_group(verify.SIZE_LIMITED, {}, theirs), ("not_judged", verify.SIZE_LIMITED))
        rows = lambda n, detail: SimpleNamespace(rows=[  # noqa: E731
            SimpleNamespace(id=f"r{i}", canary=False, klass="pass", outcome="match", detail="", info={"class": "match"}) for i in range(4)] + [
            SimpleNamespace(id=f"s{i}", canary=False, klass="pass", outcome="documented", detail=detail, info={"class": verify.SIZE_LIMITED}) for i in range(n)])
        why = lambda n, detail: verify.not_a_pass(verify.verdict_groups(rows(n, detail), SimpleNamespace(meta={})))  # noqa: E731
        self.assertEqual((why(4, own), why(9, theirs)), ([], []))
        self.assertIn("declined 5 of 9 rows", why(5, own)[0])

    def test_the_report_names_what_was_left_out(self):
        item = lambda key, cls, group: {"id": f"g/{key}/o", "canary": False, "entry": key, "fixture": "g", "oracle": "o", "class": cls,  # noqa: E731
                                        "klass": "pass", "outcome": "match", "detail": "", "group": group, "reason": group}
        items = [item("harmonic", "match", "agreed"), item("harmonic", verify.SIZE_LIMITED, "declined"),
                 item("closeness", verify.SIZE_LIMITED, "declined")]
        said = readings.first_line({k: [it for it in items if it["entry"] == k] for k in ("harmonic", "closeness")}, {}, {}, {})
        self.assertIn("1 measure judged", said)
        self.assertIn("1 not judged because the library declines every input (closeness)", said)


class Survivors(unittest.TestCase):
    """verify.survivors: what still passes when every answer was changed (a mutation run)."""

    def test_a_finite_answer_that_passes_changed_is_a_hole(self):
        row = {"id": "g/e/o", "canary": False, "klass": "pass", "outcome": "match", "class": "match", "ours_n": 3, "ours_inf": False}
        why = lambda **kw: [x["why"] for x in verify.survivors([dict(row, **kw)])]
        self.assertEqual(why(), ["unexplained"])
        self.assertEqual(why(**{"class": "documented"}), ["unexplained"])
        self.assertEqual((why(ours_n=0), why(ours_inf=True), why(**{"class": verify.BOUNDED})), (["empty"], ["infinite"], ["one_sided"]))
        for kw in ({"klass": "FAIL"}, {"canary": True}, {"class": verify.ONE_SOURCE}, {"class": verify.SIZE_LIMITED}):
            self.assertEqual(why(**kw), [], kw)


if __name__ == "__main__":
    unittest.main()
