"""One entry that raises costs that entry only (harness/unit.py emit, fuzz/run.py): a script used to
stop there, and every later entry of it was lost on the graph, right or wrong.

    python3 -m unittest discover -s fuzz/tests -v
"""
import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import time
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


R_SCRIPT = """root <- "%(harness)s"
setwd(root)
source("unit.R")
fixtures_dir <- Sys.getenv("NETORACLES_FIXTURES_DIR")
golden_dir <- Sys.getenv("NETORACLES_GOLDEN_DIR")
manifest <- list(a = list(oracles = list(plant = list())), b = list(oracles = list(plant = list())),
                 c = list(oracles = list(plant = list())))
load_fixture <- function(name) list(name = name)
applies <- function(spec, fx) TRUE
declared_skip <- function(...) FALSE
write_values <- function(oracle, fixture, variant, values) {
  d <- file.path(golden_dir, oracle, fixture)
  dir.create(d, recursive = TRUE, showWarnings = FALSE)
  writeLines(c("value", values), file.path(d, paste0(variant, ".csv")))
}
run_oracle("plant", "0", function(variant, spec, fx) {
  if (variant == "a") Sys.sleep(60)
  "1"
})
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
    def ends(self, plant: str, limit: float = 60):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            script = root / "plant_oracle.py"
            script.write_text(SCRIPT.format(harness=str(ROOT / "harness"), manifest=MANIFEST, plant=plant))
            status, _tail, cells, why = run.run_script(script, graphs(root), root / "golden", limit)
            self.why = why
            return status, cells, sorted(p.stem for p in (root / "golden").rglob("*.csv"))

    def test_an_entry_in_error_is_told_from_a_script_that_stopped(self):
        self.assertEqual(self.ends("raise KeyError(7)"), ("cells", [("a", "KeyError: 7")], ["b"]))

    def test_an_entry_that_ends_the_script_costs_that_entry_only(self):
        self.assertEqual(self.ends("sys.exit('planted end')"), ("cells", [("a", "planted end")], ["b"]))
        self.assertEqual(self.ends("import os; os._exit(9)"),
                         ("cells", [("a", "exit status 9 without output")], ["b"]))

    def test_an_entry_on_which_a_starved_process_ends_has_another_try(self):
        """`a` meets the memory limit, and the process ends on `b` for want of memory, not by a fault of `b`."""
        plant = "raise MemoryError()\n    if variant == 'b' and unit.left(fx):\n        sys.exit('starved')"
        with mock.patch.dict(globals(), SCRIPT=SCRIPT.replace("import unit\n", "import unit\n" + (
                "unit.left = lambda fx: not unit.skip_cells()\n"))):
            self.assertEqual(self.ends(plant), ("cells", [("a", "MemoryError: ")], ["b"]))

    def test_an_entry_at_the_time_limit_costs_that_entry_only(self):
        """The half-written file of the entry goes; its reason is the limit."""
        self.assertEqual(self.ends("import time; unit.common.write_values('plant', fx.name, 'a', ['1.0']); time.sleep(60)", 4),
                         ("cells", [("a", run.TIME_LIMIT)], ["b"]))

    def test_a_script_that_ends_before_its_first_entry_or_after_its_last_is_an_error(self):
        with mock.patch.dict(globals(), SCRIPT="raise SystemExit('planted import')  # {harness}{manifest}{plant}"):
            self.assertEqual(self.ends(""), ("error", [], []))
        with mock.patch.dict(globals(), SCRIPT=SCRIPT.replace('version=lambda: "0"', "version=lambda: sys.exit('v')")):
            self.assertEqual(self.ends("pass"), ("error", [], ["a", "b"]))

    def test_the_r_loop_names_and_leaves_out_its_cells(self):
        if shutil.which("Rscript") is None:
            self.skipTest("no R")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            script = root / "plant.R"
            script.write_text(R_SCRIPT % {"harness": str(ROOT / "harness")})
            with mock.patch("run_oracles.interpreter", lambda s: (["Rscript", "--vanilla"], "")):
                status, _tail, cells, _why = run.run_script(script, graphs(root), root / "golden", 12)
            self.assertEqual((status, cells, sorted(p.stem for p in (root / "golden").rglob("*.csv"))),
                             ("cells", [("a", run.TIME_LIMIT)], ["b", "c"]))

    def test_the_saved_cases_do_not_use_up_the_budget_of_the_graphs(self):
        """A case takes longer than the budget; every generated graph still runs until the graphs have used it."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            d = graphs(root)
            for nm in ("case-x", "h", "k"):
                shutil.copytree(d / "g", d / nm)
            script = root / "plant_oracle.py"
            script.write_text("")
            ran = []

            def slow(script, fixdir, goldir, timeout, build=None):
                ran.append(fixdir.name)
                time.sleep(0.3)
                return "ok", "", [], []
            with mock.patch.object(run, "groups", lambda: {"plant": [script]}), \
                    mock.patch.object(run, "run_script", slow):
                run.run_group("plant", d, root / "out", 60, 0.2, 1)
            rec = json.loads((root / "out" / "status.json").read_text())["scripts"][script.name]
        self.assertEqual((ran, rec["over_budget"], rec["timeouts"]), (["case-x", "g"], ["h", "k"], []))

    def test_a_planted_reason_is_read_and_fails_nothing(self):
        for plant, want in (("raise unit.Declined('more than 5 nodes')", "declined: more than 5 nodes"),
                            ("raise unit.Refused('no loops, please')", "refused: no loops, please")):
            self.assertEqual(self.ends(plant), ("ok", [], ["b"]))
            self.assertEqual(self.why, [("a", "plant", want)])
        self.assertEqual((self.ends("return None"), self.why), (("ok", [], ["b"]), []))      # a silence without one

    def test_a_reason_is_said_once_however_often_the_script_starts(self):
        """`b` stops the script after `a` has given its reason; the second start leaves `b` out and `a` says it again."""
        plant = ("raise unit.Declined('no edges')\n"
                 "    if variant == 'b' and unit.left(fx):\n        sys.exit('planted end')")
        with mock.patch.dict(globals(), SCRIPT=SCRIPT.replace("import unit\n", "import unit\n" + (
                "unit.left = lambda fx: not unit.skip_cells()\n"))):
            self.assertEqual(self.ends(plant), ("cells", [("b", "planted end")], []))
        self.assertEqual(self.why, [("a", "plant", "declined: no edges")])
        line = "  declined [igraph]: e on g: no edges\n"
        self.assertEqual(run.cells_declined(line + line), [("e", "igraph", "declined: no edges")])

    def test_the_line_of_an_r_script_names_its_tool(self):
        text = "  refused [sna]: e on g: object 'x' not found\n  declined [igraph]: e on g: no edges\n  e on g: old\n"
        self.assertEqual(run.cells_declined(text), [("e", "sna", "refused: object 'x' not found"),
                                                    ("e", "igraph", "declined: no edges")])

    def test_broken_is_a_script_that_never_wrote(self):
        n = run.BROKEN_MIN_GRAPHS
        self.assertEqual(run.broken({"x": n, "y": n - 1, "z": 1}, {"x": n, "y": n, "z": 1}), ["x"])


if __name__ == "__main__":
    unittest.main()
