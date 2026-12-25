"""One entry that raises costs that entry only (harness/unit.py emit, fuzz/run.py): a script used to
stop there, and every later entry of it was lost on the graph, right or wrong.

    python3 -m unittest discover -s fuzz/tests -v
"""
import contextlib
import io
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "fuzz"), str(ROOT / "harness")]
import run  # noqa: E402
import unit  # noqa: E402

MANIFEST = {e: {"params": {"fn": e}, "applies_to": "any", "oracles": {"plant": {"call": "-"}}} for e in "abc"}
MANIFEST["c"]["oracles"]["plant"]["undefined_when"] = ["loops"]

SCRIPT = """import sys, types
sys.path.insert(0, {harness!r})
import unit
unit.manifest_of = lambda mod: {manifest!r}
ORACLE = "plant"
def cell(variant, spec, fx):
    if variant == "a":
        {plant}
    return ["1.0"]
sys.exit(unit.emit(types.SimpleNamespace(ORACLE=ORACLE, AREA="paths", cell=cell, version=lambda: "0")))
"""


def graphs(root: Path) -> Path:
    d = root / "graphs" / "g"
    d.mkdir(parents=True)
    (d / "edges.csv").write_text("from,to\n0,0\n")
    (d / "meta.json").write_text('{"n": 1, "directed": false, "weighted": false, "tags": ["loops"], "source": "plant"}')
    return root / "graphs"


class Unit(unittest.TestCase):
    def emit(self, plant: Exception, env=None):
        def cell(variant, spec, fx):
            seen.append(variant)
            if variant == "a":
                raise plant
            return ["1.0"]
        seen = []
        mod = types.SimpleNamespace(ORACLE="plant", AREA="paths", cell=cell, version=lambda: "0")
        out = io.StringIO()
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, env or {}), \
                mock.patch.object(unit.common, "FIXTURES", graphs(Path(tmp))), \
                mock.patch.object(unit.common, "GOLDEN", Path(tmp) / "golden"), \
                mock.patch.object(unit, "manifest_of", lambda mod: MANIFEST), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            rc = unit.emit(mod)
            wrote = sorted(p.stem for p in (Path(tmp) / "golden").rglob("*.csv"))
        return rc, wrote, seen, out.getvalue()

    def test_a_planted_error_costs_its_entry_only_and_fails_the_run(self):
        rc, wrote, _seen, out = self.emit(ZeroDivisionError("0 / 0"))
        self.assertEqual((rc, wrote), (1, ["b", "c"]))
        self.assertEqual(run.cell_errors(out), ([("a", "ZeroDivisionError: 0 / 0")], True))

    def test_the_hard_limit_still_ends_the_run(self):
        with self.assertRaises(TimeoutError):
            self.emit(TimeoutError("limit"))

    def test_a_declared_cell_is_not_run_in_the_fuzz(self):
        self.assertIn("c", self.emit(ValueError("x"))[2])
        self.assertNotIn("c", self.emit(ValueError("x"), {"NETORACLES_SKIP_DECLARED": "1"})[2])


class Run(unittest.TestCase):
    def ends(self, plant: str):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            script = root / "plant_oracle.py"
            script.write_text(SCRIPT.format(harness=str(ROOT / "harness"), manifest=MANIFEST, plant=plant))
            status, _tail, cells, why = run.run_script(script, graphs(root), root / "golden", 60)
            self.why = why
            return status, cells, sorted(p.stem for p in (root / "golden").rglob("*.csv"))

    def test_an_entry_in_error_is_told_from_a_script_that_stopped(self):
        self.assertEqual(self.ends("raise KeyError(7)"), ("cells", [("a", "KeyError: 7")], ["b"]))
        self.assertEqual(self.ends("sys.exit('planted end')"), ("error", [], []))

    def test_a_planted_reason_is_read_and_fails_nothing(self):
        for plant, want in (("raise unit.Declined('more than 5 nodes')", "declined: more than 5 nodes"),
                            ("raise unit.Refused('no loops, please')", "refused: no loops, please")):
            self.assertEqual(self.ends(plant), ("ok", [], ["b"]))
            self.assertEqual(self.why, [("a", "plant", want)])
        self.assertEqual((self.ends("return None"), self.why), (("ok", [], ["b"]), []))      # a silence without one

    def test_the_line_of_an_r_script_names_its_tool(self):
        text = "  refused [sna]: e on g: object 'x' not found\n  declined [igraph]: e on g: no edges\n  e on g: old\n"
        self.assertEqual(run.cells_declined(text), [("e", "sna", "refused: object 'x' not found"),
                                                    ("e", "igraph", "declined: no edges")])

    def test_broken_is_a_script_that_never_wrote(self):
        n = run.BROKEN_MIN_GRAPHS
        self.assertEqual(run.broken({"x": n, "y": n - 1, "z": 1}, {"x": n, "y": n, "z": 1}), ["x"])


if __name__ == "__main__":
    unittest.main()
