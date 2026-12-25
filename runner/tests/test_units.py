"""Units and the golden writer on the adapter protocol (harness/unit.py, harness/unit_adapter.py,
runner/emit.py): the one codec, the golden answer of a fetch, and a tracked tool written through
the protocol byte for byte as its in-process loop writes it."""
import contextlib
import importlib.util
import io
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from runner import config, emit, references as refs

HARNESS = os.path.join(config.REPO, "harness")


def _unit():
    spec = importlib.util.spec_from_file_location("harness_unit_t", os.path.join(HARNESS, "unit.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _tree(d):
    out = {}
    for root, _dirs, files in os.walk(d):
        for name in files:
            p = os.path.join(root, name)
            with open(p, "rb") as f:
                out[os.path.relpath(p, d).replace(os.sep, "/")] = f.read()
    return out


class Codec(unittest.TestCase):
    ROWS = [1, 2.5, (3, 4.25), (), -0.0, 1e-300, (7,), 0.1 + 0.2, float("inf"), float("nan")]

    def test_runner_text_is_the_harness_codec(self):
        self.assertEqual(emit.text_of(self.ROWS), _unit().golden_text(self.ROWS))

    def test_text_reads_back(self):
        back = refs.parse_golden_text(emit.text_of(self.ROWS))
        self.assertEqual(len(back), len(self.ROWS))
        self.assertEqual(back[2], (3.0, 4.25))
        self.assertEqual(back[3], ())
        self.assertTrue(math.isnan(back[-1]))
        self.assertEqual(back[7], 0.1 + 0.2)

    def test_unflatten_inverts_flatten(self):
        for rows in ([1.0, 2.0], [(1.0, 2.0), (), (3.0,)], [], [(), ()], [-math.inf, 2.0]):
            flat = refs.flatten(rows)
            self.assertEqual(refs.flatten(emit.unflatten(flat)), flat)

    def test_parse_golden_file_and_text_agree(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "g.csv")
            with open(p, "w", newline="") as f:
                f.write("value\n1\nNA\n\n2 3\n")
            got = refs.parse_golden(p)
        self.assertEqual(got[0], 1.0)
        self.assertTrue(math.isnan(got[1]))
        self.assertEqual(got[2:], [(), (2.0, 3.0)])


class Units(unittest.TestCase):
    def test_every_networkx_script_is_a_unit(self):
        files = _unit().unit_files().get("networkx", [])
        scripts = [n for n in os.listdir(os.path.join(HARNESS, "oracles")) if n.endswith("_networkx_oracle.py")]
        self.assertEqual(sorted(p.name for p in files), sorted(scripts))

    def test_every_oracle_script_is_a_unit(self):
        self.assertEqual(_unit().not_units(), [])

    def test_a_script_with_its_own_loop_is_refused(self):
        """The plant: a copy of oracles/ where one unit ends in a loop of its own (the form of the
        scripts before units) is reported, and `unit.py check` fails on it."""
        from pathlib import Path
        src = Path(HARNESS, "oracles")
        with tempfile.TemporaryDirectory() as d:
            for p in list(src.glob("*_oracle.py")) + list(src.glob("*.R")):
                text = p.read_text()
                if p.name == "paths_networkx_oracle.py":
                    text = text.replace("sys.exit(unit.main(__name__))", "main()")
                Path(d, p.name).write_text(text)
            self.assertEqual(_unit().not_units(Path(d)), ["paths_networkx_oracle.py"])
            r = subprocess.run([sys.executable, os.path.join(HARNESS, "unit.py"), "check", d],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 1, r.stdout)
            self.assertIn("not a unit: paths_networkx_oracle.py", r.stdout)

    def test_protocol_writes_what_the_loop_writes(self):
        """The paths unit: its own loop (the script run directly) and the protocol driver write the
        same bytes, and those are the committed goldens (exact distances and counts)."""
        fixtures = ["florentine", "karate", "cycle7_dir"]
        with tempfile.TemporaryDirectory() as d:
            loop, proto = os.path.join(d, "loop"), os.path.join(d, "proto")
            env = config.child_env(config.load(), None, {"NETORACLES_GOLDEN_DIR": loop})
            subprocess.run([sys.executable, os.path.join(HARNESS, "oracles", "paths_networkx_oracle.py")],
                           check=True, env=env, cwd=HARNESS, capture_output=True)
            report = os.path.join(d, "report.json")
            keys = [k for area, k, _s in refs.load_manifest(HARNESS) if area == "paths"]
            rc = emit.main(["--tool", "networkx", "--out", proto, "--fixtures", ",".join(fixtures),
                            "--entries", "^(" + "|".join(keys) + ")$", "--report", report])
            self.assertEqual(rc, 0)
            a, b = _tree(loop), _tree(proto)
            with open(report) as f:
                rep = json.load(f)
        self.assertEqual(rep["refused"], [])
        self.assertIn("networkx", rep["packages"])
        self.assertEqual(b["networkx/VERSION"], a["networkx/VERSION"])
        mine = {k: v for k, v in a.items() if k.split("/")[1] in fixtures}
        self.assertGreater(len(mine), 40)
        self.assertEqual({k: v for k, v in b.items() if k != "networkx/VERSION"}, mine)
        committed = _tree(os.path.join(HARNESS, "golden", "networkx"))
        for k, v in mine.items():
            # a checkout may have translated the committed file's line ends
            self.assertEqual(v, committed[k.split("/", 1)[1]].replace(b"\r\n", b"\n"), k)

    def test_a_refusal_writes_nothing_and_is_listed(self):
        with tempfile.TemporaryDirectory() as d:
            report = os.path.join(d, "report.json")
            rc = emit.main(["--tool", "networkx", "--out", os.path.join(d, "o"), "--fixtures", "empty",
                            "--entries", "^nxs_euler_circuit$", "--report", report])
            self.assertEqual(rc, 0)
            with open(report) as f:
                rep = json.load(f)
            self.assertEqual(rep["written"], [])
            self.assertEqual([(r["fixture"], r["entry"]) for r in rep["refused"]], [("empty", "nxs_euler_circuit")])
            self.assertIn("refused", rep["refused"][0]["reason"])

    def test_every_cell_reports_its_peak_memory(self):
        """Each cell's highest sampled resident memory and its seconds are in the report (written and refused
        cells alike) and, with --print-peak-mb and --print-slowest, in the log, with the limit it ran under."""
        with tempfile.TemporaryDirectory() as d:
            report = os.path.join(d, "report.json")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = emit.main(["--tool", "networkx", "--out", os.path.join(d, "o"), "--fixtures", "empty,karate",
                                "--entries", "^(nxs_euler_circuit|degree_all)$", "--report", report,
                                "--print-peak-mb", "0", "--print-slowest", "1"])
            self.assertEqual(rc, 0)
            with open(report) as f:
                rep = json.load(f)
        self.assertEqual(rep["mem_mb"], config.load()["limits"]["mem_mb"])
        cells = {(p["fixture"], p["entry"]): p for p in rep["peaks"]}
        self.assertEqual(cells[("empty", "nxs_euler_circuit")]["status"], "refused")
        self.assertEqual(cells[("karate", "degree_all")]["status"], "written")
        for p in rep["peaks"]:
            self.assertGreater(p["peak_mb"], 0, p)
            self.assertGreaterEqual(p["seconds"], 0, p)
        self.assertIn("networkx degree_all on karate: peak resident memory", out.getvalue())
        self.assertEqual(sum(ln.endswith((" s (written)", " s (refused)")) for ln in out.getvalue().splitlines()), 1)

    def test_the_parts_of_the_protocol_job_hold_every_entry_once(self):
        """runner.yml emits NetworkX's values in parts, each a pattern of entries: every entry of the manifest
        is in exactly one."""
        import re

        import yaml
        with open(os.path.join(config.REPO, ".github", "workflows", "runner.yml")) as f:
            parts = yaml.safe_load(f)["jobs"]["tools"]["strategy"]["matrix"]["include"]
        entries = [k for _a, k, s in refs.load_manifest(HARNESS) if "networkx" in s.get("oracles", {})]
        self.assertGreater(len(entries), 500)
        for k in entries:
            self.assertEqual(sum(bool(re.search(p["entries"], k)) for p in parts if p["tool"] == "networkx"), 1, k)

    def test_the_memory_limit_of_one_emit_can_be_set(self):
        """--mem-mb sets this run's limit in place of [limits] mem_mb; a child over it fails the run
        as oom, and the report names the failure and the limit."""
        with tempfile.TemporaryDirectory() as d:
            report = os.path.join(d, "report.json")
            with contextlib.redirect_stderr(io.StringIO()):
                rc = emit.main(["--tool", "networkx", "--out", os.path.join(d, "o"), "--fixtures", "karate",
                                "--entries", "^degree_all$", "--report", report, "--mem-mb", "1"])
            self.assertEqual(rc, 1)
            with open(report) as f:
                rep = json.load(f)
        self.assertEqual(rep["mem_mb"], 1)
        self.assertEqual(rep["failed"]["status"], "oom")
        self.assertIn("crossed the limit of 1 MB", rep["failed"]["detail"])

    def test_a_cell_over_the_memory_limit_does_not_stop_the_rest(self):
        """A cell that crosses the memory limit fails the run, but the rest of its fixture's plan
        runs in a fresh child first, so one run measures every cell."""
        from runner import run as runmod
        from runner.schema import Status
        real = emit.emit_cell

        def cell(child, key, *rest):
            if key == "degree_all":
                raise runmod.CellFail(Status.oom, "resident memory 9 MB crossed the limit of 8 MB")
            return real(child, key, *rest)

        with tempfile.TemporaryDirectory() as d:
            report = os.path.join(d, "report.json")
            with mock.patch.object(emit, "emit_cell", side_effect=cell), \
                    contextlib.redirect_stderr(io.StringIO()):
                rc = emit.main(["--tool", "networkx", "--out", os.path.join(d, "o"), "--fixtures", "karate",
                                "--entries", "^(degree_all|degree_distribution|degree_distribution_noloops)$", "--report", report])
            self.assertEqual(rc, 1)
            with open(report) as f:
                rep = json.load(f)
        self.assertEqual(rep["failed"]["status"], "oom")
        self.assertIn("degree_all on karate", rep["failed"]["detail"])
        status = {p["entry"]: p["status"] for p in rep["peaks"]}
        self.assertEqual(status["degree_all"], "oom")
        self.assertGreater(len(status), 1, status)
        self.assertTrue(all(v == "written" for k, v in status.items() if k != "degree_all"), status)

    def test_a_declared_cell_of_a_real_network_is_not_run(self):
        """As unit.emit (common.declared_skip): a pair declared undefined on a real small network
        is refused with its reason, not computed. NetworkX's automorphism group of senate_month is
        declared (no result within 240 s); were it run, this test would not end."""
        with tempfile.TemporaryDirectory() as d:
            report = os.path.join(d, "report.json")
            rc = emit.main(["--tool", "networkx", "--out", os.path.join(d, "o"),
                            "--fixtures", "real_small_senate_month",
                            "--entries", "^automorphism_order$", "--report", report])
            self.assertEqual(rc, 0)
            with open(report) as f:
                rep = json.load(f)
            self.assertEqual(rep["written"], [])
            self.assertEqual([(r["fixture"], r["entry"]) for r in rep["refused"]],
                             [("real_small_senate_month", "automorphism_order")])
            self.assertIn("declared undefined", rep["refused"][0]["reason"])

    def test_a_batch_driver_leaves_no_declared_pair(self):
        """A batch driver (jgrapht, boost, bct, gephi) runs every pair it knows; unit.drop_declared
        removes its files of pairs declared undefined on a real small network before they are
        installed, and keeps every other file (an older fixture's file of the same entry
        included)."""
        unit = _unit()
        sys.path.insert(0, HARNESS)
        import common
        fx = common.load_fixture("real_small_bea_use71")
        spec = common.load_manifest()["betweenness_weighted"]
        self.assertTrue(common.declared_skip(spec, "jgrapht", fx))
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            files = ["real_small_bea_use71/betweenness_weighted.csv", "real_small_bea_use71/betweenness.csv",
                     "karate/betweenness_weighted.csv"]
            for f in files:
                (out / f).parent.mkdir(parents=True, exist_ok=True)
                (out / f).write_text("value\n1\n")
            self.assertEqual(unit.drop_declared("jgrapht", out), 1)
            self.assertEqual(sorted(str(p.relative_to(out).as_posix()) for p in out.rglob("*.csv")),
                             sorted(files[1:]))

    def test_every_r_loop_skips_declared_pairs(self):
        """Every R unit script loops through declared_skip: the shared loop (harness/unit.R) or a
        copy of its own that calls it; a copy without the call would write values the manifest
        declares undefined."""
        unit = _unit()
        for paths in unit.r_unit_files().values():
            for p in paths:
                text = p.read_text()
                if "unit.R" in text:
                    continue
                self.assertIn("declared_skip(spec, oracle, name, fixtures_dir)", text, p.name)

    def test_r_declared_skip_is_the_python_one(self):
        """harness/oracles/r_lib/declared.R decides as harness/common.py declared_skip on every pair
        of an R tool and a fixture (undefined_on, undefined_when on the fixture's tags with its
        direction, and size_limit on its nodes and edge rows): the R scripts' loop, the R adapter host and the Python side skip the same
        pairs."""
        if shutil.which("Rscript") is None:
            self.skipTest("no Rscript")
        sys.path.insert(0, HARNESS)
        import common
        unit = _unit()
        rtools = set(unit.r_unit_files())
        manifest = common.load_manifest()

        def r_chr(xs):
            return "c(" + ", ".join(json.dumps(str(x)) for x in xs) + ")" if xs else "NULL"

        lines, want, sized = [], [], []
        lib = os.path.join(HARNESS, "oracles", "r_lib", "declared.R").replace("\\", "/")
        fixtures = os.path.join(HARNESS, "fixtures").replace("\\", "/")
        lines.append(f"source({json.dumps(lib)})")
        for name in common.fixture_names():
            fx = common.load_fixture(name)
            for spec in manifest.values():
                for oracle, o in spec.get("oracles", {}).items():
                    if oracle not in rtools or not isinstance(o, dict):
                        continue
                    if not (o.get("undefined_on") or o.get("undefined_when") or o.get("size_limit")):
                        continue
                    want.append(common.declared_skip(spec, oracle, fx))
                    sl = o.get("size_limit") or {}
                    r_sl = ("list(" + ", ".join(f"{k} = {v}" for k, v in sl.items()) + ")") if sl else "NULL"
                    lines.append(
                        "cat(declared_skip(list(oracles = list(%s = list(undefined_on = %s, undefined_when = %s, "
                        "size_limit = %s))), %s, %s, %s), '\\n')"
                        % (json.dumps(oracle), r_chr(o.get("undefined_on")), r_chr(o.get("undefined_when")),
                           r_sl, json.dumps(oracle), json.dumps(name), json.dumps(fixtures)))
                    if sl:
                        sized.append((oracle, name, want[-1]))
        self.assertGreater(sum(want), 100)
        # a size_limit is in the comparison and keeps at least one real small network out
        self.assertTrue(any(skip for _o, name, skip in sized if name.startswith("real_small_")), sized)
        with tempfile.TemporaryDirectory() as d:
            script = os.path.join(d, "t.R")
            with open(script, "w") as f:
                f.write("\n".join(lines) + "\n")
            out = subprocess.run(["Rscript", script], check=True, capture_output=True, text=True).stdout
        got = [w == "TRUE" for w in out.split()]
        self.assertEqual(got, want)

    def test_every_r_time_limit_is_lifted(self):
        """A transient setTimeLimit holds until the top-level call ends, which in an R script is
        its whole loop: each finite limit an R script sets is lifted again (setTimeLimit(elapsed
        = Inf), in an on.exit), or it would cut every later cell of the loop."""
        import re
        for path in sorted(Path(HARNESS, "oracles").glob("*.R")):
            text = path.read_text()
            limits = re.findall(r"setTimeLimit\(elapsed\s*=\s*([^,)\s]+)", text)
            finite, lifted = sum(v != "Inf" for v in limits), sum(v == "Inf" for v in limits)
            self.assertGreaterEqual(lifted, finite, path.name)

    def test_one_size_limit_rule(self):
        """The scripts (harness/common.py over_size_limit, on the real small networks) and the judge
        (runner/sized.py over_size_limit: the sized tiers, and verify's small-tier rows of the real
        small networks) read a size_limit alike."""
        sys.path.insert(0, HARNESS)
        import common
        from runner import sized
        limits = [None, {}, {"nodes": 10}, {"edges": 20}, {"nm": 150}, {"n_plus_m": 25}, {"nodes": 12, "nm": 100}]
        for sl in limits:
            for n in (0, 5, 10, 11, 13):
                for m in (0, 10, 20, 21):
                    self.assertEqual(common.over_size_limit(sl, n, m), sized.over_size_limit(sl, n, m), (sl, n, m))
        self.assertTrue(sized.over_size_limit({"nm": 300000}, 130, 2791))     # senate_month
        self.assertFalse(sized.over_size_limit({"nm": 300000}, 71, 3881))     # bea_use71

    def test_the_r_host_refuses_a_declared_pair(self):
        """runner/adapters/host.R, as the scripts' loop (harness/unit.R): on a real small network a
        pair declared undefined, by name or by a tag, is refused with its reason and not computed;
        an undeclared pair is computed. A fake unit stands for a tool, loaded as the scripts are
        (harness/unit.R sourced from a script the host sources into an environment of its own),
        whose compute would fail the test if a declared pair reached it."""
        if shutil.which("Rscript") is None:
            self.skipTest("no Rscript")
        if subprocess.run(["Rscript", "-e", "quit(status = !requireNamespace('yaml', quietly = TRUE))"],
                          capture_output=True).returncode:
            self.skipTest("no R package yaml (the host's request parser)")
        unit_r = """
root <- normalizePath(".")
source(file.path(root, "unit.R"))            # run_oracle: the shared loop, as the scripts load it
fixtures_dir <- "unset"
golden_dir <- tempfile()
manifest <- list(
  e_on = list(oracles = list(fake = list(undefined_on = list("real_small_bea_use71"), undefined_reason = "named"))),
  e_when = list(oracles = list(fake = list(undefined_when = list("loops"), undefined_reason = "tagged"))),
  e_dir = list(oracles = list(fake = list(undefined_when = list("directed"), undefined_reason = "directed"))),
  e_run = list(oracles = list(fake = list(undefined_when = list("undirected")))))
load_fixture <- function(name) {
  e <- utils::read.csv(file.path(fixtures_dir, name, "edges.csv"))
  m <- paste(readLines(file.path(fixtures_dir, name, "meta.json")), collapse = "")
  list(name = name, n = as.integer(sub('.*"n": *([0-9]+).*', "\\\\1", m)),
       directed = grepl('"directed": *true', m), weighted = grepl('"weighted": *true', m),
       from = as.integer(e$from), to = as.integer(e$to), weight = as.numeric(e$weight))
}
applies <- function(spec, fx) TRUE
write_values <- function(oracle, fixture, variant, values) {
  d <- file.path(golden_dir, oracle, fixture)
  dir.create(d, recursive = TRUE, showWarnings = FALSE)
  writeLines(c("value", format(values)), file.path(d, paste0(variant, ".csv")))
}
run_oracle("fake", "fake 1", function(variant, spec, fx) {
  if (variant != "e_run") stop("a declared pair was computed: ", variant)
  fx$n
})
"""
        with tempfile.TemporaryDirectory() as d:
            shutil.copytree(os.path.join(HARNESS, "oracles", "r_lib"), os.path.join(d, "oracles", "r_lib"))
            shutil.copy(os.path.join(HARNESS, "unit.R"), d)
            script = os.path.join(d, "oracles", "fake.R")
            with open(script, "w") as f:
                f.write(unit_r)
            edges = os.path.join(HARNESS, "fixtures", "real_small_bea_use71", "edges.csv").replace("\\", "/")
            reqs = [{"op": "hello"}, {"op": "load", "path": edges}] + [
                {"op": "call", "entry": e, "loops": 1} for e in ("e_on", "e_when", "e_dir", "e_run")]
            out = subprocess.run(["Rscript", os.path.join(config.REPO, "runner", "adapters", "host.R"), script, "fake"],
                                 input="".join(json.dumps(r) + "\n" for r in reqs), capture_output=True,
                                 text=True, check=True).stdout
        answers = [json.loads(line) for line in out.splitlines()]
        self.assertEqual(len(answers), 6, out)
        self.assertTrue(answers[0]["ok"] and answers[1]["ok"], answers[:2])
        for a, why in zip(answers[2:5], ("named", "tagged", "directed")):
            self.assertIs(a["ok"], False)
            self.assertEqual(a["unsupported"], f"declared undefined on real_small_bea_use71: {why}")
        self.assertIs(answers[5]["ok"], True, answers[5])
    def loop_of_refusals(self, undeclared, strict):
        """The shared loop over a unit that refuses: every cell the manifest declares undefined for
        networkx, and (the plant) one that it does not declare."""
        import contextlib
        import io
        import types
        u = _unit()
        seen = []

        def cell(variant, spec, fx):
            if u.declared_undefined(spec["oracles"]["networkx"], fx):
                raise u.Refused("no answer here, as declared")
            if undeclared and not seen:
                seen.append((variant, fx.name))
                raise u.Refused("KeyError: 'a_parameter_the_script_misspelt'")
            return None
        mod = types.SimpleNamespace(ORACLE="networkx", AREA="paths", cell=cell, version=lambda: "plant 0")
        keep_dir = u.common.GOLDEN
        out, err = io.StringIO(), io.StringIO()
        # the variable is set for the unit under test only; "os.environ" as a string keeps this
        # module inside the rule that runner/ reads the environment in config.py alone
        setting = mock.patch.dict("os.environ", {"NETORACLES_UNDECLARED": "fail" if strict else ""})
        try:
            with setting, tempfile.TemporaryDirectory() as d, \
                    contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                u.common.GOLDEN = __import__("pathlib").Path(d)
                rc = u.emit(mod)
        finally:
            u.common.GOLDEN = keep_dir
        return rc, out.getvalue(), err.getvalue()

    def test_an_undeclared_refusal_fails_a_hosted_run(self):
        """A script error that looks like a refusal (the manifest declares nothing there) fails the
        run where every refusal must be declared; refusals the manifest declares never do."""
        rc, out, err = self.loop_of_refusals(undeclared=True, strict=True)
        self.assertEqual(rc, 1)
        self.assertIn("refused (undeclared)", out)
        self.assertIn("1 refusal(s) the manifest does not declare", err)
        rc, out, err = self.loop_of_refusals(undeclared=False, strict=True)
        self.assertEqual((rc, err), (0, ""))
        self.assertNotIn("refused (undeclared)", out)
        rc, out, err = self.loop_of_refusals(undeclared=True, strict=False)
        self.assertEqual(rc, 0)
        self.assertIn("refused (undeclared)", out)

    def test_a_candidate_that_answers_values_is_a_reference_source(self):
        """The example candidate answers flat values only; emit writes them with the one codec, and
        its degree vector is NetworkX's committed golden."""
        cand = os.path.join(config.REPO, "examples", "candidate-networkx")
        with tempfile.TemporaryDirectory() as d:
            rc = emit.main(["--candidate", cand, "--name", "example", "--out", d, "--fixtures", "karate",
                            "--entries", "^degree_all$"])
            self.assertEqual(rc, 0)
            with open(os.path.join(d, "example", "karate", "degree_all.csv"), "rb") as f:
                got = f.read()
        with open(os.path.join(HARNESS, "golden", "networkx", "karate", "degree_all.csv"), "rb") as f:
            self.assertEqual(got, f.read().replace(b"\r\n", b"\n"))


if __name__ == "__main__":
    unittest.main()
