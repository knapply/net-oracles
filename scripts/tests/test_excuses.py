"""scripts/excuses.py: a planted fault for each rule, and the table of the method page."""
from __future__ import annotations

import collections
import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import excuses as x  # noqa: E402

VOID = "real_small_senate_month"     # a network with weights below 0


def row(entry, oracle, fixture, klass="undefined", golden="-"):
    return {"entry": entry, "oracle": oracle, "fixture": fixture, "class": klass, "golden": golden}


def specs(**blocks):
    """{entry: {oracle: block}} -> manifest."""
    return {e: {"oracles": o} for e, o in blocks.items()}


class Forms(unittest.TestCase):
    ROWS = [row("m", "t", "karate", "documented", "g")]

    def run_on(self, form, reason="t returns another partition"):
        return x.form_problems(specs(m={"t": {"expect": [form], "reason": reason}}), self.ROWS, lambda e, g: (0.0, 1.0))

    def test_a_form_that_takes_every_value(self):
        said = "why. No closer form: because."
        self.assertIn("takes every value", self.run_on({"within": {"abs": 1.0}}, said)[0])
        self.assertIn("takes every value", self.run_on({"within": {"abs": 5}}, said)[0])
        self.assertEqual(self.run_on({"within": {"abs": 0.99}}, said), [])

    def test_an_open_form_needs_its_reason(self):
        for form in ({"ge": True}, {"le": True}, {"within": {"abs": 0.5}}, {"within": {"rel": 1e-3}}):
            self.assertEqual(len(self.run_on(form)), 1, form)
            self.assertEqual(self.run_on(form, "t is random. No closer form: the seed is not fixed."), [], form)
        for form in ({"within": {"rel": 1e-6}}, {"scale": 2}, {"same_as": "definition/m_as_t"}):
            self.assertEqual(self.run_on(form), [], form)


class Limits(unittest.TestCase):
    def test_a_limit_is_not_an_undefined_value(self):
        for text in ("it did not finish within 900 s", "cut short above 30 nodes", "too large for exact search",
                     "enumerated on at most 14 nodes"):
            s = specs(m={"definition": {"undefined_on": ["karate"], "undefined_reason": text}})
            rows = [row("m", "definition", "karate")]
            self.assertEqual(len(x.reason_problems(s, rows, {}, {}, {})), 1, text)
            self.assertEqual(x.reason_problems(s, rows, {("m", "definition"): ["karate"]}, {}, {}), [], text)
            self.assertEqual(x.reason_problems(s, rows, {}, {}, {("m", "definition"): "other tier"}), [], text)

    def test_as_for_takes_over_the_lines(self):
        s = specs(mm={"definition": {"undefined_on": ["karate"], "undefined_reason": "size"}},
                  w={"definition": {"undefined_on": ["karate"], "undefined_reason": "As for mm."}})
        rows = [row("mm", "definition", "karate"), row("w", "definition", "karate")]
        key = {("mm", "definition"): ["karate"]}
        both = {**key, ("w", "definition"): ["karate"]}
        self.assertEqual(x.reason_problems(s, rows, {}, {}, {}), [])
        for nc, od in ((key, {}), ({}, key)):
            self.assertEqual(len(x.reason_problems(s, rows, nc, od, {})), 1)
        self.assertEqual(x.reason_problems(s, rows, both, {}, {}), [])


class References(unittest.TestCase):
    def test_no_tool_is_the_reference_where_the_definition_gives_none(self):
        s = specs(m={"definition": {"undefined_on": ["karate"], "undefined_reason": "ties"}, "t": {}})
        rows = [row("m", "definition", "karate"), row("m", "t", "karate", "value", "g")]
        self.assertEqual(len(x.reason_problems(s, rows, {}, {}, {})), 1)
        self.assertEqual(len(x.reason_problems(s, rows, {}, {("m", "definition"): ["karate"]}, {})), 1)
        waits = [rows[0], row("m", "t", "karate", "value")]
        self.assertEqual(len(x.reason_problems(s, waits, {}, {}, {})), 1, "nor a tool whose output is still to come")
        # a limit of ours leaves the tool's value standing
        self.assertEqual(x.reason_problems(s, rows, {("m", "definition"): ["karate"]}, {}, {}), [])
        rows[1]["class"] = "documented"
        self.assertEqual(x.reason_problems(s, list(rows), {}, {}, {}), [])


class OneStatus(unittest.TestCase):
    def test_weights_below_0_outside_the_domain_are_listed(self):
        s = specs(m={"t": {"undefined_when": ["negative_weights"], "undefined_reason": x.DOMAIN + "."}})
        rows = [row("m", "t", VOID), row("m", "t", "karate")]
        self.assertEqual(len(x.reason_problems(s, rows, {}, {}, {})), 1)
        self.assertEqual(x.reason_problems(s, rows, {}, {("m", "t"): {VOID: "ours"}}, {}), [])


class Counts(unittest.TestCase):
    def test_every_kind_is_counted_once(self):
        s = specs(m={"definition": {}, "t": {"expect": [{"scale": 2}]}, "u": {}, "v": {"only_on": ["karate"]}})
        s["r"] = {"params": {"fn": "reading"}, "oracles": {"definition": {}}}
        rows = [row("m", "definition", "a", "value", "g"), row("m", "t", "a", "documented", "g"),
                row("m", "t", "b", "documented", "g"), row("m", "u", "b", "documented", "g"),
                row("m", "u", "c", "documented", "g"), row("m", "u", "d", "bound", "g"),
                row("m", "definition", "e"), row("m", "definition", "f"), row("m", "definition", "h"),
                row("m", "v", "i"), row("m", "definition", "j", "value"), row("r", "definition", "a", "value", "g")]
        c = x.counts(s, rows, {("m", "definition"): ["e"]}, {("m", "definition"): {"f": "ours"}})
        self.assertEqual(c["measures"]["cells"], {k: 1 for k, _n, _t in x.KINDS})
        self.assertEqual(c["measures"]["sides"]["tested"], 2)
        self.assertEqual(c["readings"]["cells"]["value"], 1)

    def test_the_committed_table_adds_up(self):
        c = json.loads(x.OUT.read_text())
        self.assertEqual(set(c["measures"]["cells"]), {k for k, _n, _t in x.KINDS})
        for p in ("measures", "readings"):
            self.assertEqual(sum(c[p]["cells"].values()), c["applies"][p])

    def test_a_difference_nothing_shows_is_listed(self):
        cells = {("a", "t"): [{"state": "agrees"}, {"state": "no_comparator"}],
                 ("b", "t"): [{"state": "no_comparator"}],
                 ("c", "t"): [{"state": "agrees"}, {"state": "differs"}], ("d", "t"): [{"state": "alone"}],
                 ("e", "t"): [{"state": "no_output"}]}
        decls = collections.defaultdict(dict, {("a", "t"): {"witness": {"n": 2}}})
        self.assertEqual(x.unshown(decls, copy.deepcopy(cells)).splitlines()[-3:],
                         ["entry\toracle\tshown\twitness", "a\tt\tagrees\tyes", "b\tt\tnowhere\tno"])

    def test_a_tag_in_words_alone_that_no_network_needs(self):
        """Krackhardt's dimensions as they stood: sna differs on one node, and on three networks with a weight of 0 it agrees."""
        tags = {"one": {"one_node"}, "a": {"zero_weights"}, "b": {"zero_weights", "loops"}}
        on = lambda **st: {("k", "sna"): [{"fixture": g, "how": "tags", "state": x} for g, x in st.items()]}  # noqa: E731
        words = {"differs_when": ["one_node", "zero_weights"], "reason": "words"}
        for block, cells, bad in ((words, on(one="differs", a="agrees", b="agrees"), ["zero_weights"]), (words, on(one="agrees", a="differs", b="agrees"), ["one_node"]),
                                  (words, on(one="differs", a="agrees", b="differs"), []), (words, on(one="differs", a="no_comparator"), []),
                                  (dict(words, expect=[{"values": [1]}]), on(one="differs", a="agrees"), []),
                                  (dict(words, witness=["x"]), on(one="differs", a="agrees"), []),
                                  (dict(words, witness=["other"]), on(one="differs", a="agrees"), ["zero_weights"])):
            got = x.idle_tags({("k", "sna"): block}, cells, tags.get, {"x": {"zero_weights"}, "other": {"loops"}})
            self.assertFalse(x.idle_tags({("k", "sna"): block}, cells, tags.get, checked={("k", "sna")}))
            self.assertEqual([t for t in words["differs_when"] if any(f"the tag {t} " in p for p in got)], bad, (block, cells))
            self.assertEqual(len(got), len(bad))


if __name__ == "__main__":
    unittest.main()
