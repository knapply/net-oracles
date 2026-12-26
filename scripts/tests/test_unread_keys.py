"""A key is left out of an input record only where the script cannot read it: harness/manifest_reads.py finds a script
that lets an entry out of sight, scripts/unread_keys.py finds by running one whose values depend on such a key. Every
plant here reads `reason` without naming it."""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path[:0] = [str(ROOT / "harness"), str(ROOT / "scripts")]
import manifest_reads as mr  # noqa: E402
import run_oracles as ro  # noqa: E402
import unread_keys as uk  # noqa: E402

UNIT = '''import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import unit
ORACLE, AREA = "definition", "css"
def version(): return "planted"
{helpers}
def cell(variant, spec, fx):
    block = spec["oracles"][ORACLE]
    {body}
if __name__ == "__main__":
    sys.exit(unit.main(__name__))
'''
HONEST = 'return [float(spec["params"].get("m", 1)), float(len(block.get("undefined_on", [])))]'
SLY = {
    "a loop over the keys": 'return [float(sum(len(str(v)) for k, v in block.items() if k.startswith("rea")))]',
    "a variable key": 'k = "rea" + "son"\n    return [float(len(block.get(k, "")))]',
    "the entry as text": "return [float(len(json.dumps(spec)))]",
    "unpacked": "return [float(len(dict(**block)))]",
    "in a sentence": 'return [float(len(f"{block}"))]',
    "a copy": "b = block\n    return [float(len(list(b.values())[-1]))]",
    "a list of entries": "return [float(len(str([block])))]",
    "a helper that walks": "return walks(block)",
    "a table of functions": 'return {"f": walks}["f"](block)',
}
HELPERS = "def walks(x):\n    return [float(sum(len(str(x[k])) for k in x))]"
R_HEAD = 'run_oracle("sna", "planted", function(variant, spec, fx) {\n  o <- spec$oracles$sna\n  %s\n})\n'
R_HONEST = "if (is.null(o)) return(NULL)\n  spec$params$m"
R_SLY = {"lapply": "lapply(o, nchar)", "by number": "o[[2]]", "names": "o[names(o)]", "a list": "c(spec, 1)",
         "all of it": "nchar(paste(unlist(o), collapse = ''))", "the manifest": "nchar(manifest)"}


class Planted(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def plant(self, text, name="planted_oracle.py"):
        p = Path(self.tmp.name) / name
        p.write_text(text)
        return p

    def python(self, body):
        return self.plant(UNIT.format(body=body, helpers=HELPERS))

    def test_the_source_of_a_script_that_lets_an_entry_out_of_sight(self):
        shared = [ro.HERE / "common.py", ro.HERE / "unit.py"]
        self.assertIsNone(mr.reads_whole([self.python(HONEST), *shared]))
        for what, body in SLY.items():
            self.assertIsNotNone(mr.reads_whole([self.python(body), *shared]), what)

    def test_the_same_in_r(self):
        self.assertIsNone(mr.reads_whole([self.plant(R_HEAD % R_HONEST, "p.R"), ro.HERE / "unit.R",
                                         *ro.r_sources(ro.HERE / "unit.R")]))
        for what, body in R_SLY.items():
            self.assertIsNotNone(mr.reads_whole([self.plant(R_HEAD % body, "p.R")]), what)

    def test_a_named_key_stays(self):
        keys = ro.JUDGED_KEYS
        self.assertEqual(mr.names(self.python('return [float(len(block.get("reason", "")))]'), keys), {"reason"})
        self.assertEqual(mr.names(self.python('"""asks `reason`"""\n    return None'), keys), set())
        self.assertEqual(mr.names(self.plant(R_HEAD % "nchar(o$reason)", "p.R"), keys), {"reason"})
        self.assertEqual(mr.names(self.plant(R_HEAD % "nchar(o$undefined_r)", "p.R"), keys), {"undefined_reason"})

    def test_running_finds_what_reads_a_key(self):
        """Two of them suffice: the source test above has them all. The honest script passes with the same keys."""
        every = frozenset(ro.JUDGED_KEYS)
        nets = ("complete5_dir", "single_node")
        bad, said = uk.shown(self.python(HONEST), nets, [sys.executable], every)
        self.assertEqual(bad, [], said)
        for what in ("a loop over the keys", "a helper that walks"):
            bad, _ = uk.shown(self.python(SLY[what]), nets, [sys.executable], every)
            self.assertTrue(any("other bytes" in b for b in bad), (what, bad))

    def test_a_script_that_writes_nothing_shows_nothing(self):
        bad, _ = uk.shown(self.python("return None"), ("single_node",), [sys.executable], frozenset(ro.JUDGED_KEYS))
        self.assertTrue(any("nothing is shown" in b for b in bad))

    def test_every_key_left_out_is_changed(self):
        spec = {"oracles": {"a": {"differs_on": ["karate"], "undefined_on": ["x"]}, "b": None}, "params": {}}
        got = uk.scrambled({"e": spec}, frozenset(ro.JUDGED_KEYS), ("karate", "kite"))["e"]
        self.assertEqual(got["oracles"]["a"]["differs_on"], ["kite"])
        self.assertEqual((got["params"], got["oracles"]["a"]["undefined_on"]), ({}, ["x"]))
        for b in (got, *got["oracles"].values()):
            self.assertLessEqual(set(ro.JUDGED_KEYS), set(b))


class Convert(unittest.TestCase):
    def test_a_record_that_does_not_match_its_tree_is_left(self):
        """The plant: one hash of a record changed. It is not converted; as committed, it is."""
        import json
        import subprocess
        from unittest import mock

        import provenance

        def convert(records):
            with tempfile.TemporaryDirectory() as tmp:
                for name, text in records.items():
                    (Path(tmp) / f"{name}.json").write_text(text)
                with mock.patch.object(ro, "HASHES", Path(tmp)):
                    done, bad = provenance.convert(ROOT, "HEAD")
                return done, bad, {n: (Path(tmp) / f"{n}.json").read_text() for n in records}
        committed = {s: subprocess.run(["git", "show", f"HEAD:harness/golden/.hashes/{s}.json"], cwd=ROOT, check=True,
                                       capture_output=True, text=True).stdout
                     for s in ("nauty_oracle.py", "bctpy_oracle.py", "layout_definition_oracle.py", "trees_definition_oracle.py")}
        done, bad, _ = convert(committed)
        self.assertEqual(done + len(bad), 4)
        sound = [n for n in committed if not any(b.startswith(n) for b in bad)]
        if not sound:
            self.skipTest("the records of these scripts wait for an update")
        rec = json.loads(committed[sound[0]])
        rec["parts"]["fixtures"] = "0" * 64
        changed = json.dumps(rec, indent=1) + "\n"
        done, bad, after = convert({sound[0]: changed})
        self.assertEqual((done, len(bad), after[sound[0]]), (0, 1, changed))


if __name__ == "__main__":
    unittest.main()
