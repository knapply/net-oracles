"""Pairs that pass without a judgement of both values (fuzz/triage.py, Open pairs): each is counted, and one that
fuzz/known/open_pairs.tsv does not name fails the night. The values are those of fuzz/known/teeth.json, graphs of
runs, with a wrong value planted on one side."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve()
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT / "scripts"), str(HERE.parents[1]), str(ROOT)]
import key_teeth as kt  # noqa: E402
import triage  # noqa: E402
from runner import tool_rules  # noqa: E402

LISTED = triage.load_open()
GARBAGE = lambda v: [abs(x) * 1.5 + 7 if x == x else 7.0 for x in v]  # noqa: E731


class Night(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = kt.manifest_of()
        cls.teeth = json.loads(kt.TEETH.read_text())

    def night(self, entry, g, wrong=None, listed=LISTED, without=(), manifest=None):
        """The triage of a run of that graph and entry alone, `wrong` ({side: values}) planted."""
        manifest = {entry: (manifest or self.manifest)[entry]}
        sides = {o: kt.decode(v) for o, v in self.teeth["values"][g][entry].items() if o not in without} | (wrong or {})
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            d = root / "graphs" / g
            d.mkdir(parents=True)
            (d / "meta.json").write_text(json.dumps(self.teeth["graphs"][g]["meta"]))
            (d / "edges.csv").write_text("\n".join(self.teeth["graphs"][g]["edges"]) + "\n")
            for o, v in sides.items():
                o, _, e = o.partition("/")
                (root / "values" / o / g).mkdir(parents=True, exist_ok=True)
                (root / "values" / o / g / f"{e or entry}.csv").write_text("value\n" + "".join(f"{x!r}\n" for x in v))
            return triage.triage(root, manifest, {}, may_open=listed)

    def said(self, res):
        return {(x["side"], x["against"], x["kind"]): x["new"] for x in res["open"]}

    def test_plant_a_wrong_definition_where_a_reading_judges(self):
        """constraint_weighted on 15dd86211a99: 0 or 1.2 of the definition stayed untested, for want of the readings. With
        them each tool is judged, and the definition by its formula worked out a second time."""
        right = kt.decode(self.teeth["values"]["15dd86211a99"]["constraint_weighted"]["definition"])
        self.assertEqual(self.night("constraint_weighted", "15dd86211a99")["pairs"], {"agree": 6})
        readings = [o for o in self.teeth["values"]["15dd86211a99"]["constraint_weighted"] if "/" in o]
        self.assertEqual(len(readings), 2)
        for f in (0.0, 1.2, 0.99):
            wrong = {"definition": [f * x for x in right]}
            res = self.night("constraint_weighted", "15dd86211a99", wrong)
            self.assertEqual(res["pairs"], {"agree": 3, "differs": 3}, f)
            self.assertTrue(triage.failing(res, {"unknown"}))
            with mock.patch.dict(tool_rules.AGAIN, clear=True):
                self.assertEqual(self.night("constraint_weighted", "15dd86211a99", wrong)["pairs"], {"agree": 3, "other_unjudged": 3})
            res = self.night("constraint_weighted", "15dd86211a99", wrong, without=readings)      # as it was
            self.assertEqual(res["pairs"], {"agree": 3, "untested": 3}, f)
            self.assertFalse(triage.failing(res, {"changed", "cases", "unknown"}))
            self.assertTrue(triage.failing(res, {"open"}))
            self.assertIn("NEWOPEN constraint_weighted | ", triage.summary(res))

    def test_plant_a_value_that_nothing_judges(self):
        """bb_disparity_kept on d37a7740493d: the definition's values reversed pass beside backbone's own reading. The
        pair may, by the list; a pair that the list does not name is red."""
        right = kt.decode(self.teeth["values"]["d37a7740493d"]["bb_disparity_kept"]["definition"])
        wrong = {"definition": [1 - x for x in right]}
        res = self.night("bb_disparity_kept", "d37a7740493d", wrong)
        self.assertEqual(self.said(res), {("definition", "backbone", "unjudged"): 0})
        self.assertFalse(triage.failing(res, {"open"}))
        self.assertIn("  bb_disparity_kept: unjudged 1", triage.summary(res))
        fewer = [r for r in LISTED if r["entry"] != "bb_disparity_kept"]
        res = self.night("bb_disparity_kept", "d37a7740493d", wrong, fewer)
        self.assertTrue(triage.failing(res, {"open"}))
        self.assertFalse(triage.failing(res, {"changed", "cases", "unknown"}))

    def test_plant_words_alone_are_listed_or_red(self):
        spec = json.loads(json.dumps(self.manifest["bb_disparity_kept"]))
        spec["oracles"] = {"backbone": {"differs_when": ["undirected"]}, "definition": {"differs_when": ["undirected"]}}
        g, right = "d37a7740493d", kt.decode(self.teeth["values"]["d37a7740493d"]["bb_disparity_kept"]["backbone"])
        res = self.night("bb_disparity_kept", g, {"backbone": GARBAGE(right)}, manifest={"bb_disparity_kept": spec})
        self.assertEqual(self.said(res), {("backbone", "definition", "words"): 1, ("definition", "backbone", "words"): 1})
        self.assertTrue(triage.failing(res, {"open"}))
        line = dict(entry="bb_disparity_kept", side="backbone", against="*", kind="words", min_n="0", reason="-")
        other = dict(line, side="definition")
        for lines, red in (([line, other], False), ([dict(line, min_n="5"), other], True), ([dict(line, kind="unjudged"), other], True),
                           ([dict(line, against="definition", min_n="4"), other], False), ([other], True)):
            res = self.night("bb_disparity_kept", g, {"backbone": GARBAGE(right)}, lines, manifest={"bb_disparity_kept": spec})
            self.assertEqual(triage.failing(res, {"open"}), red, lines)

    def test_plant_garbage_on_the_sides_that_were_declared_in_words(self):
        seen = set()
        for entry, side in (("bb_disparity", "networkit"), ("clustering_barrat", "igraph"), ("clustering_barrat", "pyigraph"),
                            ("cx_cbc", "centiserve"), ("betweenness_weighted_strength", "tnet"), ("dm_periphery_weighted", "networkx")):
            block = self.manifest[entry]["oracles"][side]
            for g, st in self.teeth["values"].items():
                if side not in st.get(entry, {}) or not triage.documented(block, g, triage.tags_of(self.teeth["graphs"][g]["meta"])):
                    continue
                v = kt.decode(st[entry][side])
                res = self.night(entry, g, {side: GARBAGE(v)})
                self.assertFalse([x for x in res["rows"] if side in (x["a"], x["b"]) and x["outcome"] == "documented"],
                                 (entry, side, g))
                self.assertTrue(triage.failing(res, {"unknown"}), (entry, side, g))
                seen.add((entry, side))
        self.assertGreaterEqual(len(seen), 4)


class TheList(unittest.TestCase):
    def test_the_sides_in_words_are_the_blocks_without_a_form(self):
        """A block given its form leaves both lists; one without a form is on both."""
        rows = [ln.split("\t") for ln in (ROOT / "harness/declared_unchecked.tsv").read_text().splitlines()
                if ln and not ln.startswith("#")][1:]
        unchecked = {(e, o) for e, o, scope in rows if "tags" in scope}
        words = {(r["entry"], r["side"]) for r in LISTED if r["kind"] == "words" and "no form" in r["reason"]}
        self.assertEqual(words, unchecked)

    def test_every_line_names_sides_of_its_entry(self):
        manifest = kt.manifest_of()
        for r in LISTED:
            if r["entry"] != "*":
                self.assertLessEqual({r["side"], r["against"]} - {"*"}, set(manifest[r["entry"]]["oracles"]), r)

    def test_a_line_twice_or_of_no_kind_is_refused(self):
        good = "e\tx\ty\twords\t0\tr\n"
        for bad in (good + good, good.replace("words", "word"), good.replace("0", "few"), good.replace("\tr\n", "\t\n")):
            with tempfile.TemporaryDirectory() as tmp:
                (Path(tmp) / "open_pairs.tsv").write_text("\t".join(triage.OPEN_COLS) + "\n" + bad)
                with self.assertRaises(ValueError):
                    triage.load_open(Path(tmp))


if __name__ == "__main__":
    unittest.main()
