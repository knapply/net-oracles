"""The sized tier tells a size limit, a tool's rejection and a script error apart, and a
group fails when its scripts did not run (harness/sizes/run_sized.py, review_status B3, B7,
B18). Each rule is checked on a planted fault: a script that fails while loading, one whose
tool fails on one entry, one that runs out of memory, a tool that is not installed, a plan
that admits nothing, an R file the scratch tree would not link, an R loader that builds its
n x n matrices for every entry.

    python3 -m unittest discover -s scripts/tests -p 'test_run_sized_states.py'

Needs PyYAML; the R checks run where Rscript is installed.
"""
import gzip
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent.parent
HARNESS = ROOT / "harness"
sys.path.insert(0, str(HARNESS / "sizes"))
_argv, sys.argv = sys.argv, ["run_sized"]
import run_sized  # noqa: E402
import sized  # noqa: E402
sys.argv = _argv

ENTRIES = ["a", "b", "c", "d"]

# A fake oracle script run through oracle_driver.py like a real one: it asks common.applies
# before each entry (the driver prints STARTED the first time it says yes) and writes a value.
LOOP = '''
import json, os, types
import common
fx = types.SimpleNamespace(directed=False, weighted=False)
admit = json.loads(open(os.environ["SIZES_ADMIT"]).read())
for entry in admit["networkx"]:
    if common.applies({}, fx):
        if entry == "c":
            raise ValueError("planted failure of the tool on entry c")
        common.write_values("networkx", "fx_planted", entry, [1.0])
'''


# A script of units (harness/unit.py): `cell` gives a value on a, declines b on a condition two calls down,
# refuses c, and (SILENT) skips d without going through a unit's cell.
UNITS = '''
import json, os, types
import common, unit
fx = types.SimpleNamespace(name="fx_planted", directed=False, weighted=False)
admit = json.loads(open(os.environ["SIZES_ADMIT"]).read())
def table(entry, fx):
    return {"a": [1.0]}.get(entry)
def compute(entry, fx):
    if entry == "b" and not fx.directed:
        return None
    if entry == "c":
        raise unit.Refused("not defined on a planted graph")
    try:
        return table(entry, fx) if entry == "a" else table(1 // 0, fx)
    except ZeroDivisionError:
        return None
def cell(entry, spec, fx):
    return compute(entry, fx)
def emit(mod):
    for entry in admit["networkx"]:
        if not common.applies({}, fx) or entry == "SILENT":
            continue
        try:
            rows = mod.cell(entry, {}, fx)
        except unit.Refused as e:
            print(f"  refused (undeclared): {entry} on {fx.name}: {e}")
            continue
        if rows is not None:
            common.write_values("networkx", fx.name, entry, rows)
import oracle_driver
mod = types.SimpleNamespace(cell=cell)
emit(oracle_driver.explain(mod))
'''


class Planted(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        import common
        # run_sized.main points common.FIXTURES at the sized fixtures: put back, or every test
        # that runs after this file in the same process reads the wrong directory
        self.saved = (run_sized.WORK, run_sized.deadline, common.FIXTURES)
        run_sized.WORK = self.tmp / "work"
        run_sized.deadline = float("inf")

    def tearDown(self):
        import common
        run_sized.WORK, run_sized.deadline, common.FIXTURES = self.saved
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_script(self, body: str, header: str = ""):
        script = self.tmp / "planted_oracle.py"
        script.write_text(header + body)
        task = run_sized.Task(script, "fx_planted", "mid", {"networkx": list(ENTRIES)}, 30, {}, 10, 10)
        run_sized.run_chunk(task, task.wanted)
        return task

    def states(self, task):
        return {v: sized.skip_state(why) for v, why in task.skipped["networkx"].items()}

    def test_a_pair_slow_on_some_hosted_cpus_gets_a_longer_limit_and_no_other_does(self):
        """Update 51675221234: sna's triad census on mid_plc_dir_4000 ran out of its limit on one CPU
        and not on another, so the update kept the committed value or computed it by the machine."""
        def seconds(fixture, todo):
            return run_sized.allowance(run_sized.Task(Path("r_core.R"), fixture, "mid", todo, 120, {}, 10, 10), todo)
        self.assertIn(("sna", "mid_plc_dir_4000", "triad_census"), run_sized.oracle_jobs.SLOW_ON_HOSTED)
        self.assertEqual(seconds("mid_plc_dir_4000", {"sna": ["triad_census"]}), 120 * run_sized.SLOW_FACTOR)
        self.assertEqual(seconds("mid_plc_dir_4000", {"igraph": ["triad_census"], "sna": ["degree_all"]}), 240)
        self.assertEqual(seconds("mid_gnm_dir_3000", {"sna": ["triad_census"]}), 120)

    def test_a_slow_pair_runs_by_itself_from_the_start_with_forty_minutes(self):
        """Hosted runs 52201822294 and 52218315063: twelve pairs shared 1980 s, the slow one used them up, and 660 s alone were
        too few for it. The plant: the slow pair needs 2400 s, and the others end only when it is not among them."""
        calls = []

        def prepare(task, todo, tag):
            calls.append({o: list(vs) for o, vs in todo.items()})
            return ["planted"], {}, self.tmp

        def run(cmd, *a, timeout=None, **k):
            todo = calls[-1]
            if "triad_census" in todo.get("sna", []) and (timeout < 2400 or sum(map(len, todo.values())) > 1):
                raise subprocess.TimeoutExpired(cmd, timeout)
            for o, vs in todo.items():
                (task.dir / "golden" / o / task.fixture).mkdir(parents=True, exist_ok=True)
                for v in vs:
                    (task.dir / "golden" / o / task.fixture / f"{v}.csv").write_text("value\n1\n")
            return subprocess.CompletedProcess(cmd, 0, "", "")
        wanted = {"igraph": ["degree_all", "triad_census"], "sna": ["degree_all", "triad_census", "dyad_census"]}
        task = run_sized.Task(Path("r_core.R"), "mid_plc_dir_4000", "mid", wanted, 120, {}, 4000, 15014)
        with mock.patch.object(run_sized, "prepare", prepare), mock.patch.object(run_sized.subprocess, "run", run):
            run_sized.run_chunk(task, wanted)
        self.assertEqual(calls, [{"igraph": ["degree_all", "triad_census"], "sna": ["degree_all", "dyad_census"]}, {"sna": ["triad_census"]}])
        self.assertTrue(all(run_sized.have_golden(task, o, v) for o, vs in wanted.items() for v in vs))
        self.assertEqual(task.skipped, {"igraph": {}, "sna": {}})

    def timed(self, slow_at, committed=True, name="fx_planted", oracle="networkx", entry="a"):
        """One pair whose script ends only with a limit of `slow_at` seconds or more; the limits it was given."""
        limits = []
        shutil.rmtree(run_sized.WORK, ignore_errors=True)

        def run(cmd, *a, timeout=None, env=None, **k):
            limits.append(timeout)
            if timeout < slow_at:
                raise subprocess.TimeoutExpired(cmd, timeout)
            d = Path(env["NETORACLES_GOLDEN_DIR"]) / oracle / name
            d.mkdir(parents=True, exist_ok=True)
            (d / f"{entry}.csv").write_text("value\n1\n")
            return subprocess.CompletedProcess(cmd, 0, "", "")
        script = self.tmp / "planted_oracle.py"
        script.write_text("pass\n")
        task = run_sized.Task(script, name, "mid", {oracle: [entry]}, 120, {}, 10, 10)
        task.committed = {(oracle, entry)} if committed else set()
        with mock.patch.object(run_sized.subprocess, "run", run), mock.patch.object(run_sized, "again", []), \
                mock.patch.dict(run_sized.learned, clear=True), mock.patch.dict(run_sized.MANIFEST, {entry: {"params": {"fn": "distances"}}}):
            run_sized.run_chunk(task, task.wanted)
            return task, limits, list(run_sized.again), dict(run_sized.learned)

    def test_a_committed_value_that_runs_out_of_time_is_run_once_more(self):
        """The plants: a slow machine (the first limit is too short, the second is not), a pair that ends in neither, one
        without a committed value, and one that had the longer limit from the start. In a hosted run ego_betweenness_order2
        gave nothing in 180 s on a network where its value was committed, and the update lost the value."""
        task, limits, again, learned = self.timed(400)
        self.assertEqual(limits, [180, 540])
        self.assertTrue(run_sized.have_golden(task, "networkx", "a"))
        self.assertEqual((task.skipped["networkx"], learned), ({}, {}))
        self.assertEqual([(r["entry"], r["fixture"], r["first"], r["limit"]) for r in again], [("a", "fx_planted", "no result within 180 s", 540)])
        self.assertIn("a value after", again[0]["end"])
        task, limits, again, learned = self.timed(10 ** 6)
        self.assertEqual(limits, [180, 540], "once more, not again and again")
        why = task.skipped["networkx"]["a"]
        self.assertEqual(why, "no result within 180 s; run once more: no result within 540 s")
        self.assertEqual((sized.skip_state(why), again[0]["end"], list(learned)), ("size", why, [("networkx", "a")]))
        # the update keeps no committed value for it, and says that it is lost
        packs = [{"oracle": "networkx", "fixture": "fx_planted", "entries": e, "skipped": s} for e, s in (({"a": 1}, {}), ({}, {"a": why}))]
        self.assertEqual(run_sized.oracle_jobs.carry_over(*packs, {}), [])
        task, limits, again, _ = self.timed(400, committed=False)
        self.assertEqual((limits, again, task.skipped["networkx"]["a"]), ([180], [], "no result within 180 s"))
        task, limits, again, _ = self.timed(10 ** 6, True, "mid_plc_dir_4000", "sna", "triad_census")
        self.assertEqual((limits, again), ([60 + 120 * run_sized.SLOW_FACTOR], []))

    def test_a_timeout_elsewhere_does_not_leave_out_a_committed_value(self):
        text = (HARNESS / "sizes" / "run_sized.py").read_text()
        work = text[text.index("    def work(task"):]
        self.assertLess(work.index("if (o, v) in task.committed:"), work.index("learned.get("))

    def test_a_script_that_fails_while_loading_is_a_script_error_and_fails(self):
        task = self.run_script("raise RuntimeError('planted load failure')\n")
        self.assertEqual(self.states(task), {v: "script" for v in ENTRIES})
        self.assertIn("planted load failure", task.skipped["networkx"]["a"])
        self.assertEqual(task.n_runs, 1, "a load failure is recorded once, not split per entry")
        self.assertEqual(len(task.script_errors), 1)
        self.assertEqual(run_sized.verdict([task], []), 1)

    def test_a_declined_entry_records_the_condition_and_a_silent_one_fails(self):
        """Second review B8: 867 pairs were "declined" with no reason. The planted script stands in the
        directory `oracles`, whose returns oracle_driver.declined_at follows."""
        body = UNITS.replace('"SILENT"', '"d"')
        (self.tmp / "oracles").mkdir()
        script = self.tmp / "oracles" / "planted_oracle.py"
        script.write_text(body)
        task = run_sized.Task(script, "fx_planted", "mid", {"networkx": list(ENTRIES)}, 30, {}, 10, 10)
        run_sized.run_chunk(task, task.wanted)
        self.assertTrue(run_sized.have_golden(task, "networkx", "a"))
        said = task.skipped["networkx"]
        self.assertEqual(said["b"], 'declined: planted_oracle.py compute: if entry == "b" and not fx.directed')
        self.assertEqual(said["c"], "rejected by the tool: not defined on a planted graph")
        self.assertEqual(said["d"], sized.UNEXPLAINED)
        self.assertEqual(self.states(task), {"b": "tool", "c": "tool", "d": "script"})
        # neither the condition a script fell on nor no word at all is a declared reason
        saved = sized.GOLDEN_SIZED
        sized.GOLDEN_SIZED = self.tmp / "packs"
        try:
            run_sized.pack_task(task, {v: "values" for v in ENTRIES}, {})
            self.assertEqual(run_sized.silent("networkx", "fx_planted", ENTRIES), ["b", "d"])
        finally:
            sized.GOLDEN_SIZED = saved

    def test_a_none_from_an_except_clause_or_a_lookup_names_it(self):
        import oracle_driver
        d = self.tmp / "oracles"
        d.mkdir()
        src = ("def look(k):\n    return {}.get(k)\n"
               "def cell(k):\n    try:\n        if k:\n            return look(k)\n        1 // 0\n"
               "    except ZeroDivisionError:\n        return None\n")
        (d / "p_oracle.py").write_text(src)
        ns: dict = {}
        exec(compile(src, str(d / "p_oracle.py"), "exec"), ns)
        self.assertEqual(oracle_driver.declined_at(ns["cell"], 0), "p_oracle.py cell: after ZeroDivisionError")
        self.assertEqual(oracle_driver.declined_at(ns["cell"], 1), "p_oracle.py look: return {}.get(k)")

    def test_a_script_serves_the_area_it_names(self):
        """layout_random_networkx_oracle.py matched no area by its file name, so it was run for every
        NetworkX pair and recorded 99 values of other scripts as declined."""
        areas = ["layout", "core"]
        f = HARNESS / "oracles" / "layout_random_networkx_oracle.py"
        self.assertEqual(run_sized.script_areas(f, areas), {"layout"})
        self.assertEqual(run_sized.script_areas(HARNESS / "oracles" / "core_networkx_oracle.py", areas), {"core"})
        self.assertIsNone(run_sized.script_areas(HARNESS / "oracles" / "networkit_oracle.py", areas))
        for text, want in (('AREA = ("layout", "core")\n', {"layout", "core"}),
                           ("# oracle-entries: networkx in core layout\n", {"core", "layout"}),
                           ("# oracle-entries: networkx\n", None)):
            planted = self.tmp / "planted_oracle.py"
            planted.write_text(text)
            self.assertEqual(run_sized.script_areas(planted, areas), want, text)

    def test_a_tool_with_several_scripts_plans_each_entry_for_the_script_that_has_it(self):
        """Run 51556570230: the three graph-tool scripts name several areas each, which was read as none,
        so each was asked for the entries of all three and 4578 pairs came back without a reason."""
        import common
        by_area = common.load_manifest_by_area()
        named = [run_sized.script_areas(s, list(by_area)) for s, _o in run_sized.scripts_for({"graphtool"}, [])]
        self.assertGreater(len(named), 2)
        self.assertNotIn(None, named)
        self.assertEqual(sum(map(len, named)), len(frozenset().union(*named)), "two scripts share an area")

    def test_every_sized_entry_is_planned_for_a_script(self):
        """An entry in an area no script of its tool names would leave the plan without a word."""
        import common
        by_area = common.load_manifest_by_area()
        served: dict = {}
        for s, oracles in run_sized.scripts_for(None, []):
            own = run_sized.script_areas(s, list(by_area))
            for o in oracles:
                served.setdefault(o, set()).update(by_area if own is None else own)
        lost = sorted((o, a) for a, entries in by_area.items() for spec in entries.values()
                      for o in spec["oracles"] if o in served and sized.cost_class(spec["params"]) and a not in served[o])
        self.assertEqual(sorted(set(lost)), [])

    def test_two_scripts_of_one_tool_keep_their_values_and_reasons(self):
        saved, sized.GOLDEN_SIZED = sized.GOLDEN_SIZED, self.tmp / "packs"
        try:
            tasks = []
            for name, value, declined in (("one", "a", "b"), ("two", "c", "d")):
                task = run_sized.Task(self.tmp / f"{name}_oracle.py", "fx_planted", "mid",
                                      {"networkx": list(ENTRIES)}, 30, {}, 10, 10)
                g = task.dir / "golden" / "networkx" / "fx_planted"
                g.mkdir(parents=True)
                (g / f"{value}.csv").write_text("value\n1.0\n")
                task.skipped["networkx"] = {v: f"declined: {name}_oracle.py cell: {run_sized.NO_CASE} on this input"
                                            for v in ENTRIES if v != value}
                task.skipped["networkx"][declined] = f"declined: {name}_oracle.py cell: if fx.directed"
                run_sized.pack_task(task, dict.fromkeys(ENTRIES, "values"), {})
                tasks.append(task)
            pack = sized.read_pack("networkx", "fx_planted", self.tmp / "packs")
        finally:
            sized.GOLDEN_SIZED = saved
        self.assertEqual(sorted(pack["entries"]), ["a", "c"])
        self.assertEqual(pack["skipped"], {"b": "declined: one_oracle.py cell: if fx.directed",
                                           "d": "declined: two_oracle.py cell: if fx.directed"})
        self.assertEqual(run_sized.unreported(tasks), 0)

    def test_a_script_run_that_reports_nothing_fails_with_one_sentence(self):
        said = []
        saved, run_sized.log = run_sized.log, said.append
        try:
            tasks = []
            for i in range(3):
                task = run_sized.Task(self.tmp / "p_oracle.py", f"fx{i}", "mid", {"networkx": ENTRIES}, 30, {}, 10, 10)
                task.told = 4 if i else 0
                task.script_errors = [] if i else [f"networkx {v}: {sized.UNEXPLAINED}" for v in ENTRIES]
                tasks.append(task)
            self.assertEqual(run_sized.unreported(tasks), 1)
            self.assertEqual(said, ["FAILED: 3 script runs were planned and 2 reported a value or a reason; "
                                    "nothing came from fx0/p_oracle"])
            self.assertEqual(run_sized.unreported(tasks[1:]), 0)
            self.assertEqual(run_sized.verdict(tasks, []), 1)
            self.assertEqual(len(said), 3, "one line for the script and the count, not one a pair")
        finally:
            run_sized.log = saved

    def test_hits_is_not_planned_on_an_undirected_bipartite_network(self):
        """Its leading singular value is repeated: igraph's vector on real_mid_house_session moved by 254 cells
        between two hosted runs."""
        two = {"directed": False, "m": 9, "tags": ["bipartite"]}
        hits = {"uniqueness": "hits"}
        self.assertIn("no one answer", sized.no_one_answer(hits, two))
        for spec, meta in (({}, two), (hits, dict(two, directed=True)), (hits, dict(two, tags=[])),
                           (hits, dict(two, m=0))):
            self.assertIsNone(sized.no_one_answer(spec, meta))

    def test_a_missing_file_the_script_reads_at_load_is_a_script_error(self):
        task = self.run_script("open('fixture_edges_planted.R').read()\n")
        self.assertEqual(set(self.states(task).values()), {"script"})
        self.assertEqual(run_sized.verdict([task], []), 1)

    def test_an_uncaught_tool_failure_on_one_entry_is_recorded_and_fails(self):
        """Review B7: a failure that escapes the script after an entry started fails the run (as
        it fails a group on the small corpus); the other entries keep their values."""
        task = self.run_script(LOOP)
        self.assertEqual(self.states(task), {"c": "tool"})
        self.assertIn("planted failure of the tool on entry c", task.skipped["networkx"]["c"])
        for v in ("a", "b", "d"):
            self.assertTrue(run_sized.have_golden(task, "networkx", v), v)
        self.assertEqual(task.script_errors, [])
        self.assertEqual(len(task.tool_failures), 1)
        self.assertEqual(run_sized.verdict([task], []), 1)

    def test_a_rejection_the_script_reports_is_recorded_as_the_tools_and_fails_as_undeclared(self):
        """The plant: a tool that refuses an input the plan admitted. The plan leaves out every pair
        the manifest declares undefined for the tool, so the refusal is undeclared: it is recorded
        as the tool's, with its message, and the group fails until the manifest declares the input
        (it passed before, and 16 such refusals sat in the committed packs with no declaration)."""
        caught = LOOP.replace('raise ValueError("planted failure of the tool on entry c")',
                              'print("  c on fx_planted: planted refusal of the tool"); continue')
        task = self.run_script(caught)
        self.assertEqual(self.states(task), {"c": "tool"})
        self.assertTrue(task.skipped["networkx"]["c"].startswith("rejected by the tool: planted refusal"))
        self.assertEqual(task.tool_failures, [])
        self.assertEqual(task.rejections, ["networkx c: planted refusal of the tool"])
        self.assertEqual(run_sized.verdict([task], []), 1)

    def test_a_rejection_for_memory_is_a_size_limit_and_does_not_fail(self):
        caught = LOOP.replace('raise ValueError("planted failure of the tool on entry c")',
                              'print("  c on fx_planted: cannot allocate vector of size 12.0 Gb"); continue')
        task = self.run_script(caught)
        self.assertEqual(self.states(task), {"c": "size"})
        self.assertEqual(task.rejections, [])
        self.assertEqual(run_sized.verdict([task], []), 0)

    def test_a_timeout_on_negative_weights_stops_no_larger_fixture(self):
        """Run 49399974428: NetworKit's all-pairs search, which need not end on negative lengths,
        timed out on four real networks with negative weights, and the run then skipped the
        entry on larger fixtures where it had committed values (25 values lost). A timeout
        there is no size limit; elsewhere it still is."""
        saved, saved_run = dict(run_sized.learned), run_sized.subprocess.run

        def times_out(cmd, *a, **k):
            raise subprocess.TimeoutExpired(cmd, k.get("timeout", 0))
        run_sized.subprocess.run = times_out
        run_sized.MANIFEST["a"] = {"params": {"fn": "distances"}}
        try:
            for tags, learns in (({"weighted", "negative_weights"}, False), ({"weighted"}, True)):
                run_sized.learned.clear()
                script = self.tmp / "planted_oracle.py"
                script.write_text("pass\n")
                task = run_sized.Task(script, "fx_planted", "mid", {"networkx": ["a"]}, 30, {}, 10, 10)
                task.tags = tags
                run_sized.run_chunk(task, task.wanted)
                self.assertTrue(task.skipped["networkx"]["a"].startswith("no result within"))
                self.assertEqual(("networkx", "a") in run_sized.learned, learns, tags)
        finally:
            run_sized.subprocess.run = saved_run
            run_sized.MANIFEST.pop("a", None)
            run_sized.learned.clear()
            run_sized.learned.update(saved)

    def test_running_out_of_memory_is_a_size_limit(self):
        task = self.run_script("raise MemoryError()\n")
        self.assertEqual(self.states(task), {v: "size" for v in ENTRIES})
        self.assertEqual(task.n_runs, 1)
        self.assertEqual(run_sized.verdict([task], []), 0)

    def test_memory_and_signal_kill_are_size_limits_and_r_errors_keep_more_than_the_last_line(self):
        state, why = run_sized.failure(1, "Error: cannot allocate vector of size 11.9 Gb\nExecution halted\n")
        self.assertEqual(state, "size")
        self.assertIn("11.9 Gb", why)
        self.assertEqual(run_sized.failure(-9, "")[0], "size")
        state, why = run_sized.failure(1, f"{run_sized.STARTED}\nError in f(x) : planted\n"
                                          "Calls: f\nExecution halted\n")
        self.assertEqual(state, "tool")
        self.assertIn("planted", why)
        self.assertNotIn("Execution halted", why)

    def test_a_tool_that_is_not_installed_fails_the_group(self):
        task = self.run_script("raise SystemExit(0)\n", header="#!/usr/bin/env python3\n# oracle-env: planted-missing-env\n")
        self.assertTrue(task.unavailable)
        self.assertEqual(run_sized.verdict([task], [f"{task.id}: {task.unavailable}"]), 1)

    def test_a_plan_that_admits_nothing_fails(self):
        ensure = run_sized.gen.ensure
        run_sized.gen.ensure = lambda *a, **k: []
        try:
            self.assertEqual(run_sized.main(["--tier", "mid", "--oracle", "networkx", "--dry-run"]), 1)
        finally:
            run_sized.gen.ensure = ensure


class Plan(unittest.TestCase):
    def test_every_enabled_sized_oracle_has_an_entry_with_a_cost_class(self):
        """A sized oracle none of whose entries has a cost class admits nothing (graph-tool
        until 14 December 2026): its group would check nothing."""
        import common
        manifest = common.load_manifest()
        for oracle in sized.limits()["oracles"]:
            classed = [k for k, s in manifest.items()
                       if any(o.split("/")[0] == oracle for o in s["oracles"]) and sized.cost_class(s["params"])]
            self.assertTrue(classed, f"{oracle}: no manifest entry has a cost class in limits.yaml")

    def test_every_committed_skip_has_a_known_state(self):
        bad = []
        for p in sorted((HARNESS / "golden-sized").glob("*/*.json.gz")):
            pack = json.loads(gzip.decompress(p.read_bytes()))
            bad += [f"{p.parent.name}/{p.name} {k}: {why}" for k, why in pack["skipped"].items()
                    if sized.skip_state(why) == "script"]
        self.assertEqual(bad, [])
        self.assertEqual(sized.skip_state("a reason of a new shape"), "script")

    def declined(self, manifest) -> dict[str, int]:
        """The pairs per oracle the committed packs record as declined and the manifest still plans:
        neither declared undefined for the tool on the fixture nor over the tool's size limit."""
        import gen
        size = {s.name: s for s in gen.SPECS}
        out: dict[str, int] = {}
        for p in sorted((HARNESS / "golden-sized").glob("*/*.json.gz")):
            pack = json.loads(gzip.decompress(p.read_bytes()))
            o, f, tags, n = pack["oracle"], pack["fixture"], None, None
            for k, why in pack["skipped"].items():
                if not run_sized.silence(why):
                    continue
                block = (manifest.get(k) or {"oracles": {}})["oracles"].get(o)
                if block is None or f in (block.get("undefined_on") or []):
                    continue
                if tags is None:
                    tags, n = sized_fixture_tags(f), sized_fixture_nodes(f, size)
                if tags & set(block.get("undefined_when") or []):
                    continue
                if n > (block.get("size_limit") or {}).get("nodes", float("inf")):
                    continue
                out[o] = out.get(o, 0) + 1
        return out

    def test_pairs_a_script_declined_without_a_reason_do_not_grow(self):
        """A pair the script ran and wrote nothing for carries no reason. Each was given a value, a
        declaration or a size limit (867 before); what the committed packs still hold may not rise
        (harness/sizes/declined_ceiling.tsv)."""
        import common
        manifest = common.load_manifest()
        rows = [ln.split("\t") for ln in (HARNESS / "sizes" / "declined_ceiling.tsv").read_text().splitlines()
                if ln and not ln.startswith("#")][1:]
        ceiling = {o: int(n) for o, n in rows}

        def over(found):
            return {o: (n, ceiling.get(o, 0)) for o, n in found.items() if n > ceiling.get(o, 0)}
        got = self.declined(manifest)
        self.assertEqual(over(got), {}, "declined pairs above the ceiling (oracle: found, allowed)")
        self.assertEqual({o: n for o, n in ceiling.items() if n > got.get(o, 0)}, {},
                         "the ceiling is above what the packs hold: lower it")
        # the plants: an oracle with no line, and one more pair than the packs hold
        self.assertEqual(over({"a_new_tool": 1}), {"a_new_tool": (1, 0)})
        o = "igraph"
        self.assertEqual(over({o: ceiling.get(o, 0) + 1}), {o: (ceiling.get(o, 0) + 1, ceiling.get(o, 0))})

    def silent_task(self, body: str):
        """A planted script run through the whole path: chunks, pack, and the check for silence."""
        case = Planted("run_script")
        case.setUp()
        saved = sized.GOLDEN_SIZED
        sized.GOLDEN_SIZED = case.tmp / "packs"
        try:
            task = case.run_script(body)
            task.failed = False
            run_sized.pack_task(task, {v: "values" for v in ENTRIES}, {})
            return task, run_sized.silent("networkx", "fx_planted", ENTRIES)
        finally:
            sized.GOLDEN_SIZED = saved
            case.tearDown()

    def test_a_newly_silent_pair_fails_the_group(self):
        """The plant: a script that skips one entry without a word. It ends without a reason, and the
        run fails and names it; a script that says why ends as the tool's rejection instead."""
        quiet = LOOP.replace('raise ValueError("planted failure of the tool on entry c")', "continue")
        task, found = self.silent_task(quiet)
        self.assertEqual(found, ["c"])
        self.assertEqual(task.skipped["networkx"], {"c": sized.UNEXPLAINED})
        self.assertEqual(run_sized.verdict([task], []), 0, "nothing else fails this run")
        self.assertEqual(run_sized.verdict([task], [], (), ["networkx fx_planted: c"]), 1)
        _, found = self.silent_task(LOOP.replace("if entry ==", "if entry == 'none' and"))
        self.assertEqual(found, [])

    def test_a_pair_left_out_after_a_timeout_elsewhere_keeps_its_reason(self):
        """Run 51539633606: sna's weighted load timed out on one network, so it was not started on two
        larger ones; it was the only pair of its script there, and the packs held neither a value
        nor a reason. The plant: a task whose only tool has nothing left to run."""
        case = Planted("run_script")
        case.setUp()
        saved = sized.GOLDEN_SIZED
        sized.GOLDEN_SIZED = case.tmp / "packs"
        try:
            task = run_sized.Task(case.tmp / "planted_oracle.py", "fx_planted", "mid", {"networkx": ["a"]}, 30, {}, 10, 10)
            why = "no result within the time limit on a smaller fixture (not run here)"
            task.wanted = {}
            self.assertEqual(run_sized.silent("networkx", "fx_planted", task.planned["networkx"]), ["a"],
                             "a pair with no record at all is silent too")
            task.skipped["networkx"]["a"] = why
            run_sized.pack_task(task, {"a": "values"}, {})
            self.assertEqual(sized.read_pack("networkx", "fx_planted", sized.GOLDEN_SIZED)["skipped"], {"a": why})
            self.assertEqual(run_sized.silent("networkx", "fx_planted", task.planned["networkx"]), [])
        finally:
            sized.GOLDEN_SIZED = saved
            case.tearDown()

    def test_a_refusal_printed_by_a_python_unit_is_read_as_the_tools(self):
        """harness/unit.py prints `refused (undeclared): V on F: why`; the pattern read only
        `V on F: why`, and every refusal of a Python unit was recorded as silence."""
        said = LOOP.replace('raise ValueError("planted failure of the tool on entry c")',
                            'print("  refused (undeclared): c on fx_planted: planted refusal"); continue')
        task, found = self.silent_task(said)
        self.assertEqual(found, [])
        self.assertTrue(task.skipped["networkx"]["c"].startswith("rejected by the tool: planted refusal"))

    def test_silence_of_one_script_never_replaces_anothers_reason(self):
        why = "rejected by the tool: planted"
        self.assertEqual(run_sized.merge_skips({"c": why}, {"c": sized.UNEXPLAINED}), {"c": why})
        self.assertEqual(run_sized.merge_skips({"c": sized.UNEXPLAINED}, {"c": why}), {"c": why})
        self.assertEqual(run_sized.merge_skips({}, {"c": sized.UNEXPLAINED}), {"c": sized.UNEXPLAINED})

    def test_a_script_is_planned_only_for_the_area_and_tool_it_serves(self):
        """layout_random_networkx_oracle.py (AREA layout) was run for every NetworkX pair, and
        communities_pyigraph_oracle.py (ORACLE pyigraph) for none of python-igraph's."""
        import common
        areas = list(common.load_manifest_by_area())
        oracles = HARNESS / "oracles"
        self.assertEqual(run_sized.script_areas(oracles / "layout_random_networkx_oracle.py", areas), {"layout"})
        self.assertIsNone(run_sized.script_areas(oracles / "networkit_oracle.py", areas))
        self.assertEqual(sized.oracle_name(oracles / "communities_pyigraph_oracle.py"), "pyigraph")
        self.assertEqual(sized.oracle_name(oracles / "subgroups_networkx_oracle.py"), "networkx")
        task_free = run_sized.verdict([], [], ["networkx fx_planted: a"])
        self.assertEqual(task_free, 1, "an admitted pair no script serves fails")

    def undeclared_rejections(self, manifest, packs=None) -> list[str]:
        """Committed skips where the tool rejected or failed on the input (`rejected by the tool`,
        `tool error`) and the manifest declares nothing for that tool on that fixture."""
        bad = []
        if packs is None:
            packs = (json.loads(gzip.decompress(p.read_bytes()))
                     for p in sorted((HARNESS / "golden-sized").glob("*/*.json.gz")))
        for pack in packs:
            tags = None
            for k, why in pack["skipped"].items():
                if not why.startswith(("rejected by the tool", "tool error")):
                    continue
                block = (manifest.get(k) or {"oracles": {}})["oracles"].get(pack["oracle"]) or {}
                if pack["fixture"] in (block.get("undefined_on") or []):
                    continue
                if tags is None:
                    tags = sized_fixture_tags(pack["fixture"])
                if not tags & set(block.get("undefined_when") or []):
                    bad.append(f"{pack['oracle']} {pack['fixture']} {k}: {why}")
        return bad

    def test_every_committed_rejection_is_on_an_input_the_manifest_declares(self):
        """Review B7: a pack's `rejected by the tool` is read by the judge as planned and not run.
        Each must be an input the manifest declares undefined for that tool, with the reason (the
        tool's message); the record itself leaves the pack at its next regeneration, since the
        plan no longer runs the pair."""
        import common
        manifest = common.load_manifest()
        self.assertEqual(self.undeclared_rejections(manifest), [])
        # the plant: the refusal igraph gave on copenhagen's negative weights (in the packs until the
        # plan left the pair out) is accepted while the manifest declares it, and found without that
        import copy
        pack = {"oracle": "igraph", "fixture": "real_mid_copenhagen",
                "skipped": {"mean_distance_weighted": "rejected by the tool: Weight vector must be positive"}}
        self.assertEqual(self.undeclared_rejections(manifest, [pack]), [])
        planted = copy.deepcopy(manifest)
        del planted["mean_distance_weighted"]["oracles"]["igraph"]["undefined_when"]
        found = self.undeclared_rejections(planted, [pack])
        self.assertEqual(len(found), 1)
        self.assertIn(" mean_distance_weighted: ", found[0])


def sized_fixture_tags(name: str) -> set[str]:
    """The structure tags of a sized fixture without building a real network: a catalogue entry
    lists them (harness/sizes/catalogue/entries/NAME.yaml), a generated fixture is built from its
    spec (sizes/gen.py) and tagged as write_fixture tags it."""
    import yaml
    entry = HARNESS / "sizes" / "catalogue" / "entries" / f"{name}.yaml"
    if entry.exists():
        e = yaml.safe_load(entry.read_text())
        g = e["graph"]
        return set(g["tags"]) | {"directed" if g["directed"] else "undirected"}
    import common
    import gen
    spec = next(s for s in gen.SPECS if s.name == name)
    n, edges, weights, types = gen.build(spec)
    return (common.structure_tags(n, edges, spec.directed, weights, types)
            | {"directed" if spec.directed else "undirected"})


def sized_fixture_nodes(name: str, specs: dict) -> int:
    import yaml
    entry = HARNESS / "sizes" / "catalogue" / "entries" / f"{name}.yaml"
    if entry.exists():
        return int(yaml.safe_load(entry.read_text())["graph"]["nodes"])
    import gen
    return gen.build(specs[name])[0]


def r_function(text: str, name: str) -> str:
    start = text.find(f"\n{name} <- function")
    if start < 0:
        return ""
    end = text.find("\n}\n", start)
    return text[start:end + 2]


def eager_matrices(body: str) -> list[str]:
    """The n x n matrices a function body builds outside a delayedAssign(...)."""
    bad = []
    for m in re.finditer(r"matrix\(0,", body):
        q = body.rfind("delayedAssign(", 0, m.start())
        inside = q >= 0 and body.count("(", q, m.start()) > body.count(")", q, m.start())
        if not inside:
            bad.append(body[body.rfind("\n", 0, m.start()) + 1:body.find("\n", m.start())].strip())
    return bad


class RScratchTree(unittest.TestCase):
    def test_the_tree_links_every_file_the_r_scripts_source(self):
        links = run_sized.r_tree_links()
        for name in ("fixture_edges.R", "unit.R", "oracles"):
            self.assertIn(name, links)
        for name in run_sized.R_TREE_OWN:
            self.assertNotIn(name, links)

    def test_a_new_sourced_file_is_found_without_a_hand_list(self):
        planted = 'source(file.path(root, "planted_helper.R"))\nx <- file.path(normalizePath("."), "planted_dir", "a.R")'
        self.assertEqual(run_sized.R_ROOT_REF.findall(planted), ["planted_helper.R", "planted_dir"])

    def test_sized_igraph_loaders_build_no_dense_matrix_up_front(self):
        """B18: a loader of a script serving sized igraph entries builds its n x n matrices
        only when an entry reads them, so igraph entries run on large graphs."""
        import common
        areas = common.load_manifest_by_area()
        served = []
        for script in sorted((HARNESS / "oracles").glob("*.R")):
            text = script.read_text()
            area = next(iter(run_sized.script_areas(script, list(areas)) or [None]))
            if 'run_oracle("igraph"' not in text or area not in areas:
                continue
            if not any("igraph" in s["oracles"] and sized.cost_class(s["params"]) for s in areas[area].values()):
                continue
            served.append(script.name)
            self.assertEqual(eager_matrices(r_function(text, "load_fixture")), [], script.name)
        self.assertIn("r_descriptive.R", served)
        self.assertEqual(eager_matrices("\nload_fixture <- function(name) {\n  m <- matrix(0, n, n)\n}\n"),
                         ["m <- matrix(0, n, n)"])

    def test_no_r_script_overwrites_the_wrappers_globals(self):
        """Every sized R run goes through sizes/r_timed.R, which evaluates the script in the
        global environment: a script may not assign one of the wrapper's top-level names."""
        wrapper = (HARNESS / "sizes" / "r_timed.R").read_text()
        names = set(re.findall(r"^([A-Za-z_.][A-Za-z0-9_.]*)\s*<-", wrapper, re.M))
        self.assertIn("said_started", names)
        for f in [*HARNESS.glob("*.R"), *(HARNESS / "oracles").glob("*.R"), *(HARNESS / "oracles").glob("r_lib/*.R")]:
            mine = set(re.findall(r"^([A-Za-z_.][A-Za-z0-9_.]*)\s*<-", f.read_text(), re.M))
            self.assertEqual(mine & names, set(), f.name)

    @unittest.skipUnless(shutil.which("Rscript"), "Rscript not installed")
    def test_r_wrapper_marks_the_first_entry_only_after_load(self):
        with tempfile.TemporaryDirectory() as d:
            broken = Path(d) / "broken.R"
            broken.write_text('source(file.path(normalizePath("."), "planted_missing.R"))\n'
                              'applies <- function(spec, fx) TRUE\n')
            ok = Path(d) / "ok.R"
            ok.write_text('applies <- function(spec, fx) TRUE\nif (applies(1, 1)) cat("x\\n")\n')
            wrapper = str(HARNESS / "sizes" / "r_timed.R")
            p = subprocess.run(["Rscript", wrapper, str(broken)], cwd=d, capture_output=True, text=True)
            self.assertNotEqual(p.returncode, 0)
            self.assertNotIn(run_sized.STARTED, p.stderr)
            self.assertEqual(run_sized.failure(p.returncode, p.stderr)[0], "script")
            p = subprocess.run(["Rscript", wrapper, str(ok)], cwd=d, capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertIn(run_sized.STARTED, p.stderr)


if __name__ == "__main__":
    unittest.main()
