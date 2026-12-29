"""Where every value comes from (scripts/provenance.py): a value, an input or a generated network that changed
without the run that writes it is refused, and a value names the run and the machine that made it. Each rule has
a planted fault; the update job's `record` is run on the artifacts of a small run."""
import copy
import gzip
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "harness" / "tools"))
import provenance as pv  # noqa: E402
import r_lock  # noqa: E402

COMMIT = "c" * 40
ENV = {"GITHUB_RUN_ID": "77", "GITHUB_SHA": COMMIT, "GITHUB_RUN_ATTEMPT": "1", "GITHUB_REPOSITORY": "o/r",
       "ImageOS": "ubuntu24", "ImageVersion": "20261129.29.1", "OPENBLAS_CORETYPE": "Haswell"}
CPU = "processor\t: 0\nmodel name\t: AMD EPYC 7763 64-Core Processor\n"


def digest(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


class Tree(unittest.TestCase):
    """A harness of three values and one sized pack, listed, with the run that wrote them."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)
        self.a = "harness/golden/t/karate/degree.csv"
        self.b = "harness/golden/t/karate/closeness.csv"
        self.pack = "harness/golden-sized/t/mid_x.json.gz"
        for p in (self.a, self.b, "harness/golden/t/VERSION"):
            self.put(p, p)
        self.put_pack({"degree": {"full": [1, 2]}})
        self.jobs = {"base": {**pv.machine("base", ENV, CPU)["job"], "outcome": "success"}}
        self.runs = {"77": {"commit": COMMIT, "repository": "o/r", "jobs": self.jobs}}
        pv.write_listing(self.root, {p: (s, "77/base", "-") for p, s in pv.tree_values(self.root).items()})

    def put(self, path, text):
        f = self.root / path
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text)

    def put_pack(self, entries, **more):
        f = self.root / self.pack
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(gzip.compress(json.dumps({"oracle": "t", "fixture": "mid_x", "entries": entries, "skipped": {}, **more}).encode(), mtime=0))

    def problems(self, runs=None):
        return pv.listing_problems(pv.tree_values(self.root), pv.read_listing(self.root), self.runs if runs is None else runs)


class HandChanges(Tree):
    def test_the_listed_tree_passes(self):
        self.assertEqual(self.problems(), ([], []))

    def test_plant_a_value_changed_by_hand(self):
        self.put(self.b, "0.51")                      # a measure of one source: nothing else compares it
        bad, _ = self.problems()
        self.assertEqual(len(bad), 1)
        self.assertIn(self.b, bad[0])

    def test_plant_a_sized_value_changed_by_hand(self):
        self.put_pack({"degree": {"full": [1, 3]}})
        bad, _ = self.problems()
        self.assertEqual([b.split(":")[0] for b in bad], [self.pack])

    def test_plant_a_value_deleted_or_added(self):
        (self.root / self.a).unlink()
        self.put("harness/golden/t/karate/new.csv", "1")
        self.assertEqual(sorted(b.split(":")[0] for b in self.problems()[0]), [self.a, "harness/golden/t/karate/new.csv"])

    def test_plant_a_line_written_twice(self):
        f = pv.prov(self.root) / "golden" / "t.tsv"
        f.write_text(f.read_text() + f.read_text().splitlines()[1] + "\n")
        self.assertRaises(SystemExit, pv.read_listing, self.root)


class Runs(Tree):
    def test_plant_a_value_without_a_run(self):
        rows = pv.read_listing(self.root)
        rows[self.a] = (rows[self.a][0], "-", "-")
        pv.write_listing(self.root, rows)
        bad, none = self.problems()
        self.assertEqual((bad, [n.split(":")[0] for n in none]), ([], [self.a]))

    def test_plant_a_run_that_does_not_say_its_machine(self):
        for k in pv.RUN_FIELDS:
            runs = copy.deepcopy(self.runs)
            runs["77"]["jobs"]["base"][k] = ""
            self.assertTrue(all(k in b for b in self.problems(runs)[0]) and self.problems(runs)[0], k)

    def test_plant_a_run_without_a_file_a_commit_or_the_job(self):
        for change in (lambda r: r.clear(), lambda r: r["77"].update(commit="main"), lambda r: r["77"].update(jobs={})):
            runs = copy.deepcopy(self.runs)
            change(runs)
            self.assertEqual(len(self.problems(runs)[0]), 4)

    def test_plant_a_run_no_value_names(self):
        runs = {**self.runs, "78": self.runs["77"]}
        self.assertEqual(len(self.problems(runs)[0]), 1)

    def test_a_job_outside_actions_records_nothing(self):
        self.assertRaises(SystemExit, pv.machine, "base", {}, CPU)

    def test_plant_a_job_that_cannot_say_its_processor_or_image(self):
        self.assertRaises(SystemExit, pv.machine, "base", ENV, "")
        self.assertRaises(SystemExit, pv.machine, "base", {k: v for k, v in ENV.items() if k != "ImageVersion"}, CPU)

    def test_a_kernel_the_processor_chooses_is_recorded_as_that(self):
        free = {k: v for k, v in ENV.items() if k != "OPENBLAS_CORETYPE"}       # as the hosted jobs run
        self.assertEqual(pv.machine("base", free, CPU)["job"]["blas_kernel"], pv.BY_CPU)
        host = "OpenBLAS in python: Core: Zen \nOpenBLAS in Rscript: Core: Haswell \nOpenBLAS in x: not loaded\n"
        self.assertEqual(pv.kernel(pv.BY_CPU, host), "chosen by the processor: Haswell, Zen")
        self.assertEqual(pv.kernel(pv.BY_CPU, "OpenBLAS in python: not loaded\n"), pv.BY_CPU)
        self.assertEqual(pv.kernel("Haswell", host), "Haswell")                 # a fixed one is the one that ran

    def test_values_no_script_writes_are_named(self):
        f = pv.prov(self.root) / "unmade.tsv"
        f.write_text("file\treason\ngolden/t/karate/*\tits script is gone\n")
        self.assertEqual(pv.unmade(self.root, [self.a]), ({self.a}, []))
        self.assertEqual(len(pv.unmade(self.root, [])[1]), 1)                       # nothing left: delete the line
        f.write_text("file\treason\ngolden/t/karate/*\t\n")
        self.assertEqual(len(pv.unmade(self.root, [self.a])[1]), 1)                 # no reason


class Record(Tree):
    """The update job: group `up` wrote both values of karate, one with new bytes, and reproduced the other."""

    def artifacts(self, group="up", changed=(), written=(), outcomes=None, deleted=(), run="78", outcome="success"):
        d = self.root / "artifacts" / f"oracles-{group}"
        d.mkdir(parents=True, exist_ok=True)
        (d / f"machine-{group}.json").write_text(json.dumps(pv.machine(group, {**ENV, "GITHUB_RUN_ID": run}, CPU)))
        (d / f"outputs-{group}.json").write_text(json.dumps({"group": group, "commit": COMMIT, "run_outcome": outcome,
            "written": {p: pv.sha((self.root / p).read_bytes()) for p in changed}, "deleted": list(deleted)}))
        (d / f"written-{group}.txt").write_text("".join(p + "\n" for p in written))
        (d / f"compare-{group}.json").write_text(json.dumps({"files": [{"path": p, "outcome": o} for p, o in (outcomes or {}).items()]}))
        return self.root / "artifacts"

    def setUp(self):
        super().setUp()
        (pv.prov(self.root) / "runs").mkdir()
        (pv.prov(self.root) / "runs" / "77.json").write_text(json.dumps(self.runs["77"]))
        real, pv.settle = pv.settle, lambda root: []            # the tree of this test has no oracle scripts
        self.addCleanup(setattr, pv, "settle", real)

    def test_an_update_names_its_run_and_the_check_passes(self):
        self.put(self.a, "new")
        art = self.artifacts(changed=[self.a, "harness/golden/t/VERSION"], written=[self.a, self.b, "harness/golden/t/VERSION"],
                             outcomes={self.b: "within tolerance"})
        pv.record(art, ["up"], self.root)
        rows, runs = pv.read_listing(self.root), pv.read_runs(self.root)
        self.assertEqual(rows[self.a], (digest("new"), "78/up", "-"))
        self.assertEqual(rows[self.b][1:], ("77/base", "78/up"))          # the older bytes stay, the rerun is named
        self.assertEqual(runs["78"]["jobs"]["up"]["cpu"], "AMD EPYC 7763 64-Core Processor")
        self.assertEqual(self.problems(runs), ([], []))

    def test_the_kernel_openblas_chose_reaches_the_run(self):
        self.put(self.a, "new")
        art = self.artifacts(changed=[self.a], written=[self.a])
        f = art / "oracles-up" / "machine-up.json"
        me = json.loads(f.read_text())
        me["job"]["blas_kernel"] = pv.BY_CPU
        f.write_text(json.dumps(me))
        (art / "oracles-up" / "host.txt").write_text("### host of up\nOpenBLAS in python: Core: SkylakeX \n")
        pv.record(art, ["up"], self.root)
        self.assertEqual(pv.read_runs(self.root)["78"]["jobs"]["up"]["blas_kernel"], "chosen by the processor: SkylakeX")

    def test_a_second_run_with_a_longer_limit_stands_in_the_record(self):
        self.put(self.a, "new")
        art = self.artifacts(changed=[self.a], written=[self.a])
        twice = [{"oracle": "t", "fixture": "mid_x", "entry": "k", "first": "no result within 180 s", "limit": 540, "end": "a value after 200 s"}]
        (art / "oracles-up" / "again-up.json").write_text(json.dumps(twice))
        pv.record(art, ["up"], self.root)
        job = pv.read_runs(self.root)["78"]["jobs"]["up"]
        self.assertEqual(job["again"], twice)
        rows = {p: r for p, r in pv.read_listing(self.root).items() if r[1] == "78/up"}
        self.assertEqual([pv.run_problem(r[1], pv.read_runs(self.root)) for r in rows.values()], [None])

    def test_a_failed_job_says_which_script_failed(self):
        self.put(self.a, "new")
        art = self.artifacts(changed=[self.a], written=[self.a], outcome="failure")
        (art / "oracles-up" / "report-up.json").write_text(json.dumps({"results": [
            {"script": "a.py", "fixtures": ["karate"], "entries": None, "status": "FAILED (3s)"}, {"script": "b.py", "fixtures": None, "status": "ran (1s)"}]}))
        pv.record(art, ["up"], self.root)
        self.assertEqual(pv.read_runs(self.root)["78"]["jobs"]["up"]["failed"], [{"script": "a.py", "fixtures": ["karate"]}])
        self.assertEqual(pv.summary_problems(self.root, pv.read_listing(self.root), pv.read_runs(self.root)), [])

    def test_the_first_update_gives_every_value_a_run(self):
        pv.write_listing(self.root, {p: (s, "-", "-") for p, s in pv.tree_values(self.root).items()})
        art = self.artifacts(changed=[self.pack], written=[self.a, self.b, "harness/golden/t/VERSION", self.pack],
                             outcomes={self.a: "within tolerance"})
        pv.record(art, ["up"], self.root)
        rows = pv.read_listing(self.root)
        self.assertEqual(rows[self.a][1:], ("-", "78/up"))        # other bytes within the tolerance: who wrote these is not known
        self.assertEqual(rows[self.b][1:], ("78/up", "78/up"))    # the same bytes again
        self.assertEqual(rows[self.pack][1:], ("78/up", "-"))
        self.assertEqual(self.problems(pv.read_runs(self.root)), ([], []))
        self.assertFalse((pv.prov(self.root) / "runs" / "77.json").exists())      # no value names it any more

    def test_a_deleted_value_leaves_the_listing(self):
        (self.root / self.a).unlink()
        pv.record(self.artifacts(deleted=[self.a]), ["up"], self.root)
        self.assertEqual(self.problems(pv.read_runs(self.root)), ([], []))

    def test_plant_outputs_of_another_commit_than_the_machine(self):
        art = self.artifacts(written=[self.a])
        f = art / "oracles-up" / "outputs-up.json"
        f.write_text(f.read_text().replace(COMMIT, "d" * 40))
        self.assertRaises(SystemExit, pv.record, art, ["up"], self.root)


class Outcomes(Tree):
    """Which value of a failed job counts, and what says so."""

    def job(self, name, outcome, **more):
        self.jobs[name] = {**self.jobs["base"], "outcome": outcome, **more}

    def rows(self, made, rerun):
        s = pv.read_listing(self.root)[self.a][0]
        return {self.a: (s, made, rerun)}

    def bad(self, made, rerun):
        return pv.failed_problems(self.rows(made, rerun), self.runs, lambda p: ["own.py"])

    def test_a_failed_job_beside_one_that_succeeded(self):
        self.job("red", "failure")
        self.assertEqual([self.bad("77/red", "77/base"), self.bad("77/base", "77/red"), self.bad("-", "77/base")], [[], [], []])

    def test_plant_a_value_that_only_a_failed_job_gave(self):
        self.job("red", "failure")
        self.assertIn("does not say which script failed", self.bad("77/red", "-")[0])
        self.assertIn("compute it again", self.bad("-", "77/red")[0])
        self.job("red", "failure", failed=[{"script": "other.py"}])
        self.assertEqual(self.bad("77/red", "-"), [])
        self.job("red", "failure", failed=[{"script": "other.py"}, {"script": "own.py", "fixtures": ["karate"]}])
        self.assertIn("own.py failed there", self.bad("77/red", "-")[0])
        self.job("red", "failure", failed=[{"script": "own.py", "fixtures": ["kite"]}])       # on another network
        self.assertEqual(self.bad("77/red", "-"), [])

    def test_plant_a_summary_that_is_old_or_gone(self):
        self.job("red", "failure")
        rows = {**self.rows("77/red", "77/base"), "x": ("s", "-", "77/red"), "y": ("s", "-", "-"), "z": ("s", "77/base", "77/red")}
        text = pv.summary(rows, self.runs)
        self.assertEqual([int(x.split("\t")[0]) for x in text.splitlines()[2:]], [4, 2, 0, 1, 1, 1, 1, 2, 1])
        f = pv.prov(self.root) / "summary.tsv"
        self.assertEqual(len(pv.summary_problems(self.root, rows, self.runs)), 1)
        f.write_text(text)
        self.assertEqual(pv.summary_problems(self.root, rows, self.runs), [])
        self.assertEqual(len(pv.summary_problems(self.root, {**rows, "w": ("s", "77/base", "-")}, self.runs)), 1)


class Pending(unittest.TestCase):
    E = {"name": "u", "why": "w", "added": "2026-12-25", "waits": ["inputs"], "scripts": ["a.R"]}

    def test_only_what_is_named_waits(self):
        found = {"inputs": [("a.R", "a stale"), ("b.R", "b stale")], "values": [("v", "v has no run")]}
        red, waiting, idle = pv.split(found, [self.E])
        self.assertEqual((red, waiting, idle), (["b stale", "v has no run"], {"u: inputs": 1}, []))

    def test_plant_an_update_that_arrived_and_still_excuses(self):
        self.assertTrue(pv.split({"inputs": []}, [self.E])[2])
        self.assertTrue(pv.split({"inputs": [("a.R", "x")]}, [{**self.E, "scripts": ["a.R", "gone.R"]}])[2])

    def test_plant_an_entry_without_a_reason_or_with_an_unknown_wait(self):
        self.assertEqual(pv.pending_problems([self.E]), [])
        for bad in ({"why": ""}, {"waits": ["everything"]}, {"waits": []}, {"scripts": []}):
            self.assertTrue(pv.pending_problems([{**self.E, **bad}]), bad)

    def test_the_update_drops_what_arrived(self):
        d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, d, True)
        pv.prov(d).mkdir(parents=True)
        pv.write_pending(d, [{**self.E, "waits": ["values", "inputs"], "scripts": ["a.R", "b.R"]}])
        real = pv.waits
        self.addCleanup(setattr, pv, "waits", real)
        pv.waits = lambda root: ({"inputs": [("b.R", "x")], "values": []}, [], [])
        self.assertEqual(pv.settle(d), ["u: values"])
        self.assertEqual(pv.read_pending(d), [{**self.E, "scripts": ["b.R"]}])
        pv.waits = lambda root: ({}, [], [])
        pv.settle(d)
        self.assertEqual(pv.read_pending(d), [])

    def test_the_file_keeps_its_head_and_its_entries(self):
        d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, d, True)
        pv.prov(d).mkdir(parents=True)
        (pv.prov(d) / "pending.toml").write_text("# head\n")
        pv.write_pending(d, [self.E])
        self.assertEqual(pv.read_pending(d), [self.E])
        self.assertTrue((pv.prov(d) / "pending.toml").read_text().startswith("# head\n"))
        pv.write_pending(d, [])
        self.assertEqual(pv.read_pending(d), [])


class Inputs(unittest.TestCase):
    """The input record of bct_oracle.py (a script of the native tools, no fixture of its own), planted."""

    @classmethod
    def setUpClass(cls):
        cls.ro = pv.harness_modules(ROOT)
        cls.script = cls.ro.ORACLES / "bct_oracle.py"
        cls.record = {"inputs": "0" * 64, "oracles": cls.ro.declared_oracles(cls.script), "tools": [],
                      **cls.ro.inputs_of(cls.script, None)}

    def problem(self, change=None, at=None):
        real = self.ro.source_bytes
        if at:
            self.ro.source_bytes = lambda p: real(p) + (b"\n# changed" if p == at else b"")
        try:
            return pv.record_problem(self.ro, self.script, {**self.record, **(change or {})})
        finally:
            self.ro.source_bytes = real

    def test_a_true_record_passes(self):
        self.assertIsNone(self.problem())

    def test_plant_each_input_changed(self):
        locks = self.ro.HERE / "tools" / "locks"
        for part, path in (("script", self.script), ("helpers", self.ro.HERE / "common.py"),
                           ("lock", locks / "system-linux-64.conda.lock"),
                           ("fixtures", self.ro.HERE / "fixtures" / "karate" / "edges.csv")):
            why = self.problem(at=path)
            self.assertTrue(why and why.endswith(f"computed: {part}"), (part, why))

    def test_plant_the_manifest_entries_of_the_tool_changed(self):
        self.assertIn("manifest", self.problem({"parts": {**self.record["parts"], "manifest": "0" * 64}}))

    def test_other_entries_of_the_manifest_do_not_touch_it(self):
        """Why bct, boost and jgrapht did not come back on main: they named no entries of theirs, so every
        manifest file was an input, and a merge that edited other tools' entries made their records stale."""
        for name in ("bct", "boost", "jgrapht", "nauty", "published"):
            s = self.ro.ORACLES / f"{name}_oracle.py"
            before = self.ro.inputs_of(s, None)["parts"]
            real = self.ro.source_bytes
            self.ro.source_bytes = lambda p: real(p) + (b"\n# x" if p.parent.name == "manifest" else b"")
            try:
                self.assertEqual(self.ro.inputs_of(s, None)["parts"], before, name)
            finally:
                self.ro.source_bytes = real

    def test_plant_no_record_an_old_one_and_another_oracle(self):
        self.assertIn("no record", pv.record_problem(self.ro, self.script, None))
        self.assertIn("old record", self.problem({"parts": None}))
        self.assertIn("declares", self.problem({"oracles": ["x"]}))

    def test_plant_a_tool_version_that_is_not_the_locked_one(self):
        script = self.ro.ORACLES / "core_networkx_oracle.py"
        rec = {"inputs": "", "oracles": self.ro.declared_oracles(script), **self.ro.inputs_of(script, None)}
        want = pv.locked_versions(self.ro, script)["networkx"]
        self.assertIsNone(pv.record_problem(self.ro, script, {**rec, "tools": [f"networkx=={want}"]}))
        self.assertIn("the lock has", pv.record_problem(self.ro, script, {**rec, "tools": ["networkx==0.1"]}))


class Generated(unittest.TestCase):
    def test_plant_a_changed_seed(self):
        pv.harness_modules(ROOT)
        import dataclasses
        import gen
        name, keep = "mid_gnm_und_2000", list(gen.SPECS)
        self.addCleanup(setattr, gen, "SPECS", keep)
        lock = pv.read_generated(ROOT)
        spec = next(s for s in keep if s.name == name)
        gen.SPECS = [spec]
        self.assertEqual(pv.generated_problems(pv.generated(ROOT), {name: lock[name]}), [])
        gen.SPECS = [dataclasses.replace(spec, seed=spec.seed + 1)]
        self.assertEqual(len(pv.generated_problems(pv.generated(ROOT), {name: lock[name]})), 1)
        self.assertEqual(len(pv.generated_problems({}, {name: lock[name]})), 1)
        self.assertEqual(len(pv.generated_problems({name: lock[name]}, {})), 1)

    def test_plant_a_pack_of_another_network(self):
        d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, d, True)
        (d / "harness" / "sizes").mkdir(parents=True)
        (d / "harness" / "sizes" / "generated.lock.tsv").write_text("mid_x\tmid\t" + "a" * 64 + "\n")
        p = d / "harness" / "golden-sized" / "t" / "mid_x.json.gz"
        p.parent.mkdir(parents=True)
        for graph, want in (("a" * 64, (0, 0)), ("b" * 64, (0, 1)), (None, (1, 0))):
            p.write_bytes(gzip.compress(json.dumps({"fixture": "mid_x", "graph_sha256": graph, "carried": {"k": "w"}}).encode()))
            silent, wrong, carried = pv.pack_problems(d)
            self.assertEqual((len(silent), len(wrong), carried), (*want, 1), graph)


class Trail(unittest.TestCase):
    def test_a_value_leads_to_its_script(self):
        t = pv.Trail(ROOT)
        scripts, f = t.of("networkx", "betweenness", "core")
        self.assertEqual((scripts, f), (["harness/oracles/core_networkx_oracle.py"], "harness/golden/networkx/karate/betweenness.csv"))
        self.assertTrue((ROOT / f).is_file())
        self.assertEqual(t.of("networkx", "no_such_measure", "core"), ([], None))


    def test_where_says_the_version_and_how_the_runs_ended(self):
        text = "\n".join(pv.where(ROOT, "networkx/karate/betweenness"))
        self.assertIn("version networkx 3.7", text)
        self.assertEqual(text.count("its run step: "), 2)
        self.assertIn("version networkx 3.7", "\n".join(pv.where(ROOT, "networkx/mid_dense_und_1000")))
        rows, runs = pv.read_listing(ROOT), pv.read_runs(ROOT)
        red = next((p for p, r in sorted(rows.items()) if p.startswith("harness/golden/") and p.endswith(".csv")
                    and "failure" in (pv.outcome_of(r[1], runs), pv.outcome_of(r[2], runs))), None)
        if red:                 # none is left once every value is written anew
            self.assertIn("the value counts because", "\n".join(pv.where(ROOT, red.removeprefix("harness/golden/").removesuffix(".csv"))))


class RLock(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.d, True)
        for n in ("r.txt", "r-system.txt", "r-packages.txt"):
            shutil.copy(r_lock.LOCKS / n, self.d / n)

    def plant(self, name, old, new):
        f = self.d / name
        self.assertIn(old, f.read_text())
        f.write_text(f.read_text().replace(old, new, 1))
        return r_lock.problems(self.d)[0]

    def test_the_committed_lock_is_consistent(self):
        self.assertEqual(r_lock.problems()[0], [])

    def test_plant_a_changed_snapshot_date(self):
        self.assertEqual(len(self.plant("r.txt", "snapshot 2026-11-30", "snapshot 2026-12-15")), 1)

    def test_plant_an_open_version(self):
        self.assertEqual(len(self.plant("r.txt", "migraph 1.7.2", "migraph -")), 1)

    def test_plant_another_version_a_missing_package_and_a_bad_hash(self):
        self.assertEqual(len(self.plant("r.txt", "migraph 1.7.2", "migraph 2.0.0")), 1)
        self.setUp()
        self.assertEqual(len(self.plant("r-packages.txt", "\nmigraph ", "\n# migraph ")), 1)
        self.setUp()
        self.assertTrue(self.plant("r-packages.txt", "\nmigraph 1.7.2 ", "\nmigraph 1.7.2 abc # "))

    def test_plant_another_image(self):
        self.assertEqual(len(self.plant("r-system.txt", "image ubuntu-24.04", "image ubuntu-26.04")), 1)

    def test_a_package_without_a_hash_is_open(self):
        f = self.d / "r-packages.txt"
        f.write_text("snapshot 2026-11-30\nimage ubuntu-24.04\nsf 1.0 - snapshot\nrlang 1.0 " + "a" * 64 + " snapshot\n")
        self.assertEqual(len(r_lock.problems(self.d)[1]), 1)

    @unittest.skipUnless(shutil.which("Rscript"), "needs R; the r-lock action runs it before it installs")
    def test_the_installer_refuses_other_bytes(self):
        r = subprocess.run(["Rscript", "tools/r_packages_test.R"], cwd=ROOT / "harness", capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr[-2000:])


if __name__ == "__main__":
    unittest.main()
