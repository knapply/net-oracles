"""scripts/reproductions.py: a finding of kind defect carries a program that shows it, what the program
prints, and the version of the lock that ran it. On 22 December 2026, 23 of 55 defects had no
program, one was prose and two lacked an import; each of those is planted here."""
import contextlib
import copy
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import build  # noqa: E402
import reproductions as rp  # noqa: E402

FINDINGS = json.loads(rp.FINDINGS.read_text())
GOOD = {"id": "F900", "tool": "networkx", "version": rp.lock_version("networkx", "main"), "measure": None,
        "kind": "defect", "status": "reproduced", "title": "t", "observed": None, "expected": None, "evidence": None,
        "references": [], "affected_if": "you count the edges of a path", "reproduction": "import networkx as nx\nprint(nx.path_graph(2).size())",
        "reproduction_env": "main", "reproduction_output": "1"}


def problems(drop=(), **change):
    return " | ".join(rp.problems_of({k: v for k, v in {**GOOD, **change}.items() if k not in drop}))


class Reproductions(unittest.TestCase):
    def test_every_defect_has_one(self):
        self.assertEqual(rp.check(FINDINGS), [])

    def test_the_good_one_passes(self):
        self.assertEqual(problems(), "")

    def test_plants(self):
        for want, kw in (
                ("needs a runnable reproduction", dict(reproduction=None, drop=KEYS)),
                ("needs reproduction_env and reproduction_output", dict(drop=KEYS)),
                ("needs reproduction_env and reproduction_output", dict(drop=("reproduction_output",))),
                ("never defines nx", dict(reproduction="print(nx.path_graph(2).size())")),
                ("never defines ig", dict(reproduction="def f():\n    return ig.Graph()\nprint(f())")),
                ("does not parse", dict(reproduction="power_law_fit gives xmin = 3 where 5 has the smaller distance")),
                ("does not install numba, which", dict(reproduction="import numba\nimport networkx as nx\nprint(nx.path_graph(2).size())")),
                ("sknetwork does not install networkx, which", dict(reproduction_env="sknetwork")),
                ("prints nothing", dict(reproduction="import networkx as nx\nnx.path_graph(2)")),
                ("is empty", dict(reproduction_output=" ")),
                ("is empty", dict(reproduction_output="?")),
                ("unknown reproduction_env", dict(reproduction_env="elsewhere")),
                ("the lock installs", dict(version="0.1")),
                ("the lock installs", dict(version=GOOD["version"] + ".1")),
                ("status reproduced", dict(status="observed")),
                ("says who meets it", dict(drop=("affected_if",))),
                ("says who meets it", dict(affected_if="")),
                ("is one line", dict(affected_if="Everybody is affected")),
                ("is one line", dict(affected_if="you use it\nor not")),
                ("is one line", dict(affected_if="you " + "use " * 100)),
                ("belongs to a defect", dict(kind="convention"))):
            self.assertIn(want, problems(**kw), kw)

    def test_every_environment_reads_its_tools_lock(self):
        """One tool of each kind of lock: a pip lock, the R list, a jar, the conda lock."""
        for tool, env, start in (("boost", "boost", "1."), ("jgrapht", "jgrapht", "1.5"), ("gephi", "gephi", "0.11"), ("graphtool", "graph-tool", ""),
                                 ("concorr", "r", "0."), ("networkit", "networkit", "11")):
            v = rp.lock_version(tool, env)
            self.assertRegex(v or "", rf"^{start}[\d.]*\d$", tool)
        for names in rp.JARS.values():
            for n in names:
                self.assertTrue(rp.jar_file(n).startswith(n + "-"))
        with tempfile.TemporaryDirectory() as d:        # Octave finds its own functions through its prefix
            (Path(d) / "bin").mkdir()
            exe = Path(d) / "bin" / "octave"
            exe.write_text("#!/bin/sh\n")
            exe.chmod(0o755)
            with mock.patch.dict(os.environ, PATH=str(exe.parent)):
                self.assertEqual(rp.octave_home(), Path(d))
            with mock.patch.dict(os.environ, PATH=d):
                self.assertIsNone(rp.octave_home())
        self.assertEqual(rp.lock_version("bct", "octave"), "2019-03-03")
        self.assertIn("an Octave reproduction", problems(tool="bct", version="2019-03-03", reproduction_env="octave"))
        self.assertIn("a class Repro", problems(tool="jgrapht", version="1.5.2", reproduction_env="jgrapht"))
        self.assertIn("a C++ reproduction", problems(tool="boost", version=rp.lock_version("boost", "boost"),
                                                     reproduction_env="boost"))

    def test_a_program_takes_nothing_from_this_repository(self):
        """Its input is written out and handed to the tool by itself: a script of ours may be the one that is wrong."""
        for taken in ("import sys\nsys.path.insert(0, 'harness')", "import common", "from centrality_extra_networkx_oracle import simple",
                      "text = open('fixtures/karate/edges.csv').read()", "import os\nd = os.environ['NETORACLES_FIXTURES_DIR']"):
            self.assertIn("takes something from this repository", problems(reproduction=f"{taken}\n{GOOD['reproduction']}"), taken)
        r = dict(tool="sna", version=rp.lock_version("sna", "r"), reproduction_env="r")
        program = "library(sna)\nprint(degree(matrix(0, 2, 2)))"
        self.assertEqual(problems(**r, reproduction=program), "")
        self.assertIn("takes something", problems(**r, reproduction=f"source('oracles/r_core.R')\n{program}"))

    def test_a_defect_the_lock_has_outgrown(self):
        """It keeps the version that showed it, and says what the program prints since."""
        lock = GOOD["version"]
        fixed = {"version": lock, "date": "2026-12-25", "evidence": "the program prints 2", "output": "2"}
        old = dict(version="0.1", fixed_in=fixed)
        self.assertEqual(problems(**old), "")
        self.assertIn("needs the output", problems(version="0.1", fixed_in={k: v for k, v in fixed.items() if k != "output"}))
        self.assertIn("does not show the repair", problems(version="0.1", fixed_in={**fixed, "output": "1"}))
        self.assertIn("the lock installs", problems(version="0.1", fixed_in={**fixed, "version": "99.0"}))
        f = {**GOOD, **old, "reproduction": "print(1 + 1)"}
        self.assertTrue(rp.run_one(f)[0])                                                # repaired, as recorded
        self.assertFalse(rp.run_one({**f, "reproduction": "print(1)"})[0])               # the defect is back
        self.assertFalse(rp.run_one({**f, "fixed_in": {**fixed, "version": "99.0"}})[0])   # not yet in the lock
        self.assertTrue(any(rp.outgrown(f) for f in FINDINGS if f.get("fixed_in")))

    def test_a_limitation_may_go_without(self):
        """If it says why, in one line that a reader of the finding sees."""
        bare = dict(kind="limitation", status="observed", reproduction=None, drop=(*KEYS, "affected_if"))
        why = "No environment here holds the tool, and its answer needs a licence."
        self.assertEqual(problems(no_program=why, **bare), "")
        for bad in (dict(), dict(no_program=""), dict(no_program="unknown"), dict(no_program=why + "\n" + why), dict(no_program=why * 9)):
            self.assertIn("says why in one line", problems(**bad, **bare), bad)
        self.assertIn("no_program beside a program", problems(no_program=why))
        page = (Path(rp.ROOT) / "findings.md").read_text()
        for f in FINDINGS:
            if f.get("no_program"):
                self.assertIn("**No program shows it:** " + f["no_program"][:40], page, f["id"])

    def test_the_texts_of_a_defect_are_for_its_reader(self):
        for field, text in (("evidence", "Fuzz run 50191205342 met it."), ("evidence", "seen with seed 20261218000"),
                            ("observed", "wrong on main 855fdea8c"), ("evidence", "found by harness/oracles/x_oracle.py"),
                            ("evidence", "Recorded as a convention before."), ("expected", "the manifest declares it"),
                            ("evidence", "Until 24 December 2026 this stood inside F063.")):
            self.assertIn(f"{field} speaks of this repository's own work", problems(**{field: text}), text)
        self.assertEqual(problems(evidence="33 of 200 seeds; 6,000 runs; the source (networkx/algorithms/cuts.py) was read"), "")

    def test_a_program_that_fills_in_the_wrong_value_itself(self):
        """The Katz centrality of the graphblas backend was published as 0 at both nodes of an arc: the backend
        returns an empty mapping, and the program wrote the zeros."""
        katz = ("import networkx as nx\nG = nx.DiGraph([(0, 1)])\nx = {}\n"
                "print([round(float(x[v]), 6) if v in x else 0.0 for v in G])")
        self.assertIn("itself writes 0.0", problems(reproduction=katz, reproduction_output="[0.0, 0.0]"))
        self.assertEqual(problems(reproduction=katz, reproduction_output="[1.0, 1.1]"), "")      # not what is complained of
        for code, output in (("x = {}\nprint(x.get(1, 0))", "0"), ("x = None\nprint(x or 0.0)", "0.0"),
                             ("import math\nx = {}\nprint(x.get(1, math.nan))", "nan"),
                             ("try:\n    y = 1 / 0\nexcept ZeroDivisionError:\n    y = -1\nprint(y)", "-1"),
                             ("try:\n    print(1 / 0)\nexcept ZeroDivisionError:\n    print('inf')", "inf"),
                             ("import numpy as np\nprint(np.nan_to_num(np.nan))", "0.0")):
            self.assertIn("itself writes", problems(reproduction=code, reproduction_output=output), code)
        self.assertEqual(problems(reproduction="try:\n    print(1 / 0)\nexcept ZeroDivisionError as e:\n    print(e)",
                                  reproduction_output="division by zero"), "")
        for env, code, output in (("r", "tryCatch(f(), error = function(e) 0)", "0"), ("r", "ifelse(is.na(x), 0, x)", "0 1"),
                                  ("gephi", "m.getOrDefault(v, 0.0)", "0.0"), ("gephi", "x == null ? 0.0 : x", "0.0"),
                                  ("gephi", "x != null ? x : 0.0", "0.0"), ("boost", "x.value_or(0)", "0")):
            self.assertTrue(rp.own_fallbacks(code, env, output), code)
        self.assertEqual(rp.own_fallbacks("tryCatch(f(), error = conditionMessage)", "r", "0"), [])

    def test_the_build_refuses_a_defect_without_one(self):
        d = build.load_all()
        d["findings"] = copy.deepcopy(d["findings"])
        f = next(f for f in d["findings"] if f["kind"] == "defect")
        f["reproduction"] = None
        self.assertIn(f"findings: {f['id']}: a defect needs a runnable reproduction", build.check_data(d))

    def test_the_run_compares_numbers_and_text(self):
        self.assertTrue(rp.same("a 0.3000000001\n", "a 0.3"))
        self.assertTrue(rp.same("x [1.0, 2.0]", "x  [1.0,  2.0]"))
        for got, want in (("a 0.31", "a 0.3"), ("b 0.3", "a 0.3"), ("1\n2", "1"), ("1 2", "1"), ("nan", "1")):
            self.assertFalse(rp.same(got, want), (got, want))

    def test_a_program_that_cannot_start_is_told_apart(self):
        ok, _out, err = rp.run_one({**GOOD, "reproduction": "import no_such_package\nprint(1)"})
        self.assertIsNone(ok)
        self.assertIn("no_such_package", err)
        self.assertIsNone(rp.run_one(GOOD, python="/no/such/python")[0])
        self.assertIs(rp.run_one({**GOOD, "reproduction": "print(1)\nraise SystemExit(1)"})[0], False)      # it ran
        with tempfile.TemporaryDirectory() as d, io.StringIO() as told:
            path = Path(d) / "findings.json"
            path.write_text(json.dumps([{**GOOD, "reproduction": "import no_such_package"}]))
            with mock.patch.object(rp, "FINDINGS", path), contextlib.redirect_stdout(told):
                self.assertEqual(rp.main(["run", "--env", "main"]), 1)
            self.assertIn("COULD NOT RUN", told.getvalue())
            self.assertIn("0 not as recorded , 1 could not run " + GOOD["id"], told.getvalue())

    def test_the_environment_installs_the_tool(self):
        self.assertIn("does not install pyigraph", problems(tool="pyigraph", version="1.0.0"))
        self.assertNotIn("does not install", problems(tool="pyigraph", version="1.0.0", reproduction_env="pyigraph", reproduction="import igraph\nprint(igraph.Graph(2))"))

    def test_a_program_that_prints_something_else_fails(self):
        """Run for real, with a program that needs no tool."""
        f = {**GOOD, "reproduction": "print(1 + 1)"}
        self.assertTrue(rp.run_one({**f, "reproduction_output": "2"})[0])
        self.assertFalse(rp.run_one({**f, "reproduction_output": "3"})[0])
        self.assertFalse(rp.run_one({**f, "reproduction": "print(2)\nraise SystemExit(1)", "reproduction_output": "2"})[0])


KEYS = ("reproduction_env", "reproduction_output")

if __name__ == "__main__":
    unittest.main()
