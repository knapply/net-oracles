"""The hosted jobs of the oracles workflow (scripts/oracle_jobs.py jobs): together they run every
script of the small corpus on every fixture exactly once, and the checks that say so fail on a
plant (a script left out, a fixture run twice, a script in no group, a job of two installs)."""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "harness"))

import oracle_jobs as oj  # noqa: E402
import run_oracles  # noqa: E402


class Partition(unittest.TestCase):
    def setUp(self):
        self.jobs = oj.jobs()
        self.groups = oj.groups()

    def test_the_repository_jobs_run_every_script_on_every_fixture_once(self):
        self.assertEqual(oj.check_jobs(self.jobs, self.groups), [])

    def test_the_matrix_is_the_jobs(self):
        self.assertEqual(json.loads(json.dumps(list(self.jobs))), list(self.jobs))
        small = [j for j in self.jobs if not j.startswith("sized-")]
        self.assertTrue(any(j.startswith("base-") for j in small) and any(j.startswith("r-") for j in small))
        # every sized group is still a job of its own
        self.assertEqual([g for g in self.groups if g.startswith("sized-")],
                         [j for j in self.jobs if j.startswith("sized-")])

    def test_a_script_left_out_is_found(self):
        jobs = {k: list(v) for k, v in self.jobs.items()}
        name = next(j for j in jobs if j.startswith("base-"))
        i = next(i for i, it in enumerate(jobs[name]) if it[1] is None)
        script, _fx, _e = jobs[name].pop(i)
        bad = oj.check_jobs(jobs, self.groups)
        self.assertTrue(any(b.startswith(f"{script.name}: on no job") for b in bad), bad)

    def test_a_fixture_run_twice_is_found(self):
        jobs = {k: list(v) for k, v in self.jobs.items()}
        a, b = [j for j in jobs if j.startswith("r-")][:2]
        script, fx, _e = jobs[a][0]
        jobs[b].append((script, fx[:1], None))
        bad = oj.check_jobs(jobs, self.groups)
        self.assertTrue(any(x.startswith(f"{script.name}: twice on {fx[0]}") for x in bad), bad)

    def test_a_one_fixture_piece_left_out_is_found(self):
        jobs = {k: list(v) for k, v in self.jobs.items()}
        for name, items in jobs.items():
            pieces = [i for i, (_s, fx, e) in enumerate(items) if fx is not None and len(fx) == 1 and e is None]
            if name.startswith("base-") and pieces:
                script, fx, _e = items.pop(pieces[0])
                break
        else:
            self.skipTest("no script runs one process per fixture")
        bad = oj.check_jobs(jobs, self.groups)
        self.assertTrue(any(x.startswith(f"{script.name}: on no job for 1 fixture(s): {fx[0]}") for x in bad), bad)

    def test_one_entry_pieces_cover_every_entry_once(self):
        jobs = {k: list(v) for k, v in self.jobs.items()}
        where = [(name, i) for name, items in jobs.items() for i, it in enumerate(items) if it[2] is not None]
        if not where:
            self.skipTest("no script runs one process per entry")
        name, i = where[0]
        script, fx, keys = jobs[name][i]
        self.assertEqual(oj.check_jobs(jobs, self.groups), [])
        left = {k: list(v) for k, v in jobs.items()}
        del left[name][i]
        bad = oj.check_jobs(left, self.groups)
        self.assertTrue(any(x.startswith(f"{script.name}: on {fx[0]}, 1 entry on no job: {keys[0]}") for x in bad), bad)
        twice = {k: list(v) for k, v in jobs.items()}
        twice[next(j for j in jobs if j != name and j.startswith("base-"))].append((script, fx, keys))
        bad = oj.check_jobs(twice, self.groups)
        self.assertTrue(any(x == f"{script.name}: entry {keys[0]} twice on {fx[0]}" for x in bad), bad)
        whole = {k: list(v) for k, v in jobs.items()}
        whole[name].append((script, fx, None))
        bad = oj.check_jobs(whole, self.groups)
        self.assertTrue(any(x.startswith(f"{script.name}: twice on {fx[0]}") for x in bad), bad)

    def test_unit_entries(self):
        keys = oj.unit_entries(ROOT / "harness" / "oracles" / "rem_definition_oracle.py")
        self.assertTrue(keys and all(k.startswith("rem_") for k in keys), keys)
        self.assertIsNone(oj.unit_entries(ROOT / "harness" / "oracles" / "r_rem.R"))

    def test_a_script_in_no_group_and_a_job_of_two_installs_are_found(self):
        jobs = {k: list(v) for k, v in self.jobs.items()}
        r = next(j for j in jobs if j.startswith("r-"))
        base = next(j for j in jobs if j.startswith("base-"))
        jobs[r].append(jobs[base][0])
        jobs[base].append((ROOT / "harness" / "oracles" / "nothing_oracle.py", None, None))
        bad = oj.check_jobs(jobs, self.groups)
        self.assertTrue(any(x.startswith(f"{r}: scripts of different installs") for x in bad), bad)
        self.assertTrue(any("nothing_oracle.py is in no group" in x for x in bad), bad)

    def test_a_full_run_is_one_that_covers_every_job(self):
        small = [j for j in self.jobs if not j.startswith("sized-")]
        self.assertEqual(oj.uncovered(small), [])
        self.assertEqual(oj.uncovered(small[1:]), [small[0]])
        # group names (a dispatch by group, the platforms sets) cover what their scripts run
        self.assertEqual(oj.uncovered([g for g in self.groups if not g.startswith("sized-")]), [])
        left = oj.uncovered([g for g in self.groups if g != "r" and not g.startswith("sized-")])
        self.assertEqual(left, [j for j in small if j.startswith("r-")])

    def test_an_r_job_serves_its_share_through_the_protocol(self):
        for name in (j for j in self.jobs if j.startswith("r-")):
            fx = oj.job_fixtures(name)
            self.assertTrue(fx, name)
            self.assertEqual({f for _s, f, _e in self.jobs[name]}, {fx})
        self.assertIsNone(oj.job_fixtures("system"))
        self.assertEqual(oj.needs("r-1of8"), "r")
        self.assertEqual(oj.needs("base-1of6"), "main")

    def test_the_protocol_waits_longer_than_any_script_allows_a_fit(self):
        """A fit that runs into its script's own limit is refused there; a shorter limit of the protocol would call it a failure."""
        import re
        step = (ROOT / ".github" / "workflows" / "oracles.yml").read_text(encoding="utf-8")
        wall = re.findall(r"^ +wall=(\d+)$", step, re.M)
        self.assertEqual(len(wall), 1)
        self.assertIn('--wall-s "$wall"', step)
        fits = {p.name: float(m) for p in sorted((ROOT / "harness" / "oracles").glob("*.R"))
                for m in re.findall(r'^FIT_LIMIT <- (?:as\.numeric\(Sys\.getenv\("NETORACLES_FIT_LIMIT", ")?(\d+)', p.read_text(encoding="utf-8"), re.M)}
        self.assertLessEqual({"r_css.R", "r_inference.R"}, set(fits))
        self.assertLess(max(fits.values()), float(wall[0]), fits)

    def test_the_protocol_serves_every_r_tool_the_units_list(self):
        import subprocess
        listed = subprocess.run([sys.executable, str(ROOT / "harness" / "unit.py"), "list"], capture_output=True,
                                text=True, check=True).stdout
        want = sorted({ln.split()[0] for ln in listed.splitlines() if any(w.endswith(".R") for w in ln.split()[1:2])})
        got = subprocess.run([sys.executable, str(ROOT / "scripts" / "oracle_jobs.py"), "protocol-tools"],
                             capture_output=True, text=True, check=True).stdout.split()
        self.assertEqual(sorted(got), want)
        self.assertEqual(len(got), len(set(got)))
        run = lambda *a: subprocess.run([sys.executable, str(ROOT / "scripts" / "oracle_jobs.py"), "protocol-tools", *a],  # noqa: E731
                                        capture_output=True, text=True, check=True).stdout.split()
        shared, alone = run("--shared"), run("--alone")
        self.assertEqual(sorted(shared + alone), want)
        self.assertFalse(set(shared) & set(alone))
        # the tool that needs most of a runner's memory never shares it
        peaks = oj.timing_table().get("protocol_peak_mb", {})
        self.assertTrue(all(peaks[t] <= oj.SHARED_PEAK_MB for t in shared))
        self.assertIn("remstats", alone)

    def test_declared_oracles(self):
        self.assertEqual(oj.declared_oracles(ROOT / "harness" / "oracles" / "r_roles.R"),
                         ["igraph", "s2", "sf", "sna", "stats"])
        self.assertEqual(oj.declared_oracles(ROOT / "harness" / "oracles" / "ergm_definition_oracle.py"),
                         ["definition"])

    def test_the_workflow_checks_the_jobs_and_serves_the_share(self):
        wf = (ROOT / ".github" / "workflows" / "oracles.yml").read_text()
        audits = wf[wf.index("\n  audits:"):wf.index("\n  run:\n    needs:")]
        self.assertIn("oracle_jobs.py jobs --check", audits)
        proto = wf[wf.index("- name: R units through the adapter protocol"):]
        self.assertIn("startsWith(matrix.group, 'r-')", proto[:400])
        self.assertIn('oracle_jobs.py fixtures "$GROUP"', proto)
        self.assertIn('--fixtures "$fx"', proto)


class Pieces(unittest.TestCase):
    def test_a_share_holds_only_its_fixtures_and_the_record_names_the_declared_oracles(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            share = oj._share_dir(d, ("karate", "kite"))
            self.assertEqual(sorted(p.name for p in share.iterdir()), ["karate", "kite"])
            self.assertTrue((share / "karate" / "meta.json").exists())
            script = d / "probe_oracle.py"
            script.write_text("import os\nprint(sorted(os.listdir(os.environ['NETORACLES_FIXTURES_DIR'])))\n")
            keep = run_oracles.HASHES, run_oracles.input_hash, run_oracles.inputs_of
            run_oracles.HASHES = d / "hashes"
            run_oracles.input_hash = lambda s, c: "digest"
            run_oracles.inputs_of = lambda s, c: {"parts": {"script": "p"}, "tools": ["t==1"]}
            try:
                name, status, out = run_oracles.run(script, True, env={"NETORACLES_FIXTURES_DIR": str(share)},
                                                    record_oracles=["b", "a"])
                rec = json.loads((d / "hashes" / "probe_oracle.py.json").read_text())
            finally:
                run_oracles.HASHES, run_oracles.input_hash, run_oracles.inputs_of = keep
            self.assertTrue(status.startswith("ran"), out)
            self.assertEqual(out, "['karate', 'kite']")
            self.assertEqual(rec, {"inputs": "digest", "oracles": ["a", "b"], "parts": {"script": "p"}, "tools": ["t==1"]})
            self.assertNotIn("NETORACLES_FIXTURES_DIR", os.environ)

    def test_times_from_reports(self):
        with tempfile.TemporaryDirectory() as d:
            rep = Path(d) / "report-x.json"
            rep.write_text(json.dumps({"results": [
                {"script": "a_oracle.py", "fixtures": None, "status": "ran (12s)", "output": ""},
                {"script": "b_oracle.py", "fixtures": ["karate"], "status": "ran (5s)", "output": ""},
                {"script": "b_oracle.py", "fixtures": ["kite"], "status": "FAILED (7s)", "output": ""},
                {"script": "d_oracle.py", "fixtures": ["kite"], "entries": ["e1"], "status": "ran (9s)", "output": ""},
                {"script": "d_oracle.py", "fixtures": ["kite"], "entries": ["e2"], "status": "ran (4s)", "output": ""},
                {"script": "c_oracle.py", "fixtures": None, "status": "unchanged", "output": ""},
                {"script": "r_x.R", "fixtures": ["karate", "kite"], "status": "ran (40s)",
                 "output": "timing sna betweenness on karate: 2.5 s (done)\ntiming sna x on kite: 1.0 s (done)\n"
                           "timing sna y on karate: 3.0 s (done)"}]}))
            t = oj.times_from_reports([rep])
        self.assertEqual(t["scripts"], {"a_oracle.py": 12, "b_oracle.py": 12, "d_oracle.py": 13, "r_x.R": 40})
        self.assertEqual(t["fixtures"], {"b_oracle.py": {"karate": 5, "kite": 7}, "d_oracle.py": {"kite": 13},
                                         "r": {"karate": 6, "kite": 1}})
        self.assertEqual(t["entries"], {"d_oracle.py": {"kite": {"e1": 9, "e2": 4}}})

    def test_packing_is_deterministic_and_longest_first(self):
        bins = oj._pack([("a",), ("b",), ("c",), ("d",)], [5, 4, 3, 3], 2)
        self.assertEqual(bins, [[("a",), ("d",)], [("b",), ("c",)]])


if __name__ == "__main__":
    unittest.main()
