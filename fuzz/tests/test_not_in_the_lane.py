"""fuzz.md, "What random graphs never reach": made from the skips of fuzz/run.py, so that none comes in unseen."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path[:0] = [str(ROOT / "fuzz"), str(ROOT / "scripts"), str(ROOT / "harness")]
import common  # noqa: E402
import compare  # noqa: E402
import not_reached  # noqa: E402
import oracle_jobs  # noqa: E402
import run  # noqa: E402
import triage  # noqa: E402
import unit  # noqa: E402

SCRIPTS = {s.name: s for scripts in oracle_jobs.groups().values() for s in scripts}


class Listed(unittest.TestCase):
    page = not_reached.in_page((ROOT / "fuzz.md").read_text(encoding="utf-8"))

    def test_the_page_says_what_the_code_leaves_out(self):
        self.assertEqual(self.page, not_reached.text(), "python3 fuzz/not_reached.py --write")

    def test_a_new_skip_is_seen(self):
        for table, more in (("LEFT_OUT", {"r_core.R": "planted"}),
                            ("ENTRIES_LEFT_OUT", {"rem_definition_oracle.py": {"rem_iner*": "planted"}}),
                            ("MAX_NODES", {"r_core.R": (5, "planted")})):
            with mock.patch.dict(getattr(run, table), more):
                got = not_reached.text()
            self.assertIn("planted", got, table)
            self.assertNotEqual(got, self.page, table)

    def test_a_skipped_script_takes_its_entries_off_the_graphs(self):
        with mock.patch.dict(run.LEFT_OUT, {"r_rem.R": "planted"}):
            self.assertEqual(not_reached.entries_not_reached()["rem_inertia"], {"remstats": "planted"})
        self.assertNotIn("rem_inertia", not_reached.entries_not_reached())

    def test_an_entry_kept_to_named_networks_is_seen(self):
        spec = {"applies_to": "any", "oracles": {"definition": {}, "networkx": {"only_on": ["karate"]}}}
        scripts = {"a_definition_oracle.py": (["definition"], {"a"}), "a_networkx_oracle.py": (["networkx"], {"a"})}
        lost = lambda **more: not_reached.entries_not_reached(  # noqa: E731
            {"e": dict(spec, oracles={"definition": {}, "networkx": {"only_on": ["karate"], **more}})}, scripts, {"e": "a"})
        self.assertIn("only_on", lost()["e"]["networkx"])
        self.assertEqual(lost(random_graphs=["small"]), {})

    def test_every_skip_names_something(self):
        self.assertEqual(set(run.LEFT_OUT) - set(SCRIPTS), set())
        self.assertEqual(set(run.ENTRIES_LEFT_OUT) - {s for s in SCRIPTS if s not in run.LEFT_OUT}, set())
        entries = run.manifest_entries()
        scripts, areas = not_reached.tree()
        for s, pats in run.ENTRIES_LEFT_OUT.items():
            mine = [e for e in entries if any(s in not_reached.value_trail.scripts_of(o, e, scripts, areas)
                                              for o in entries[e].get("oracles") or {} if "/" not in o)]
            for p in pats:
                with mock.patch.dict(run.ENTRIES_LEFT_OUT, {s: {p: "x"}}):
                    self.assertTrue(run.entries_left_out(s, mine), f"{s}: {p} matches no entry of the script")

    def test_the_published_probe_has_no_entry(self):
        """The reason of temporal_pathpy_oracle.py: no entry lists the tool."""
        self.assertFalse([e for e, v in run.manifest_entries().items() if "pathpy" in (v.get("oracles") or {})])


class Asked(unittest.TestCase):
    def test_an_r_script_reads_what_keeps_it_to_its_entries(self):
        for s in run.ENTRIES_LEFT_OUT:
            if s.endswith(".R"):
                text = SCRIPTS[s].read_text(encoding="utf-8")
                self.assertTrue("unit.R" in text or "ERGM_ENTRY_FILTER" in text, s)

    def test_the_entries_left_out_are_not_asked_for(self):
        env, cells = run.only_entries(SCRIPTS["rem_definition_oracle.py"], "g")
        keep = env["NETORACLES_MANIFEST_ONLY"].split(",")
        self.assertIn("rem_inertia", keep)
        self.assertNotIn("rem_fit_basic", keep)
        self.assertEqual(cells, set())
        _env, cells = run.only_entries(SCRIPTS["r_rem.R"], "g")
        self.assertIn("remstats rem_fit_basic g", cells)
        self.assertNotIn("remstats rem_inertia g", cells)
        import re
        env, _cells = run.only_entries(SCRIPTS["r_ergm.R"], "g")
        keep = [e for e in run.manifest_entries() if re.search(env["ERGM_ENTRY_FILTER"], e)]
        self.assertIn("ergm_terms_stats_directed", keep)
        self.assertNotIn("ergm_fit_mple", keep)
        self.assertNotIn("ergm_fit_mple_directed", keep)

    def test_a_script_of_one_tool_answers_for_it_in_every_area(self):
        ran = {"r_core.R": {}, "r_ergm.R": {}}
        self.assertEqual(triage.scripts_of("ergm", "core", ran, {"ergm", "igraph"}), ["r_ergm.R"])
        self.assertEqual(triage.scripts_of("igraph", "core", ran, {"ergm", "igraph"}), ["r_core.R"])

    def test_a_value_nobody_asked_for_is_not_missing(self):
        quiet, metas = [("g", "e", "networkx")], {"g": {"n": 3, "directed": False, "tags": []}}
        rows = lambda **rec: triage.silence_rows(quiet, set(), metas, ([], {}), {}, {"a_networkx_oracle.py": rec},  # noqa: E731
                                                 {"e": "a"}, set(), {"networkx"})
        self.assertEqual([r["status"] for r in rows()], ["unknown"])
        self.assertEqual(rows(not_asked=["e"]), [])
        self.assertEqual(rows(not_given=["g"]), [])

    def test_a_graph_above_the_size_is_not_given(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(run, "groups", lambda: {"x": [SCRIPTS["published_oracle.py"]]}), \
                mock.patch.dict(run.MAX_NODES, {"published_oracle.py": (3, "planted")}), \
                mock.patch.object(run, "run_script", lambda *a, **k: ("ok", "", [], [])):
            for n in (3, 4):
                run.write_fixture(Path(d) / "graphs", f"g{n}", run.FuzzGraph(n, [(0, 1)], False, None, None), "t")
            run.run_group("x", Path(d) / "graphs", Path(d) / "out", 5, 5, 1)
            rec = json.loads((Path(d) / "out" / "status.json").read_text())["scripts"]["published_oracle.py"]
        self.assertEqual(rec["not_given"], ["g4"])


class RandomGraphs(unittest.TestCase):
    """`random_graphs` beside `only_on`: the harness, which runs the side, and the triage, which reads it, agree."""

    def test_both_readers(self):
        block = {"only_on": ["karate"], "random_graphs": ["small", "twomode"]}
        for name, n, tags, want in (("s000", 20, ["twomode"], False), ("s000", 21, ["twomode"], True), ("s000", 5, [], True),
                                    ("karate", 34, [], False), ("star8", 8, ["twomode"], True)):
            fx = common.Fixture(name, n, False, False, tags, [], [], None)
            self.assertEqual(unit.declared_undefined(block, fx), want, (name, n, tags))
            if name.startswith("s000"):
                meta = {"n": n, "tags": tags, "directed": False}
                self.assertEqual(compare.undefined(block, name, triage.tags_of(meta)), want, (name, n, tags))
        self.r_reader(block)
        fx = common.Fixture("s000", 5, False, False, ["twomode"], [], [], None)
        self.assertTrue(unit.declared_undefined({"only_on": ["karate"]}, fx))

    def r_reader(self, block):
        """harness/oracles/r_lib/declared.R elsewhere() says what harness/common.py elsewhere() says."""
        if shutil.which("Rscript") is None:
            return
        lists = ", ".join(f"{k} = list({', '.join(json.dumps(x) for x in v)})" for k, v in block.items())
        cases = [(name, n, tags) for name in ("s000", "karate", "star8") for n in (5, 20, 21) for tags in ([], ["twomode"])]
        with tempfile.TemporaryDirectory() as tmp:
            code = [f'source("oracles/r_lib/declared.R"); o <- list({lists})']
            want = []
            for i, (name, n, tags) in enumerate(cases):
                d = Path(tmp) / str(i) / name
                d.mkdir(parents=True)
                (d / "meta.json").write_text(json.dumps({"n": n, "directed": False, "tags": tags}, indent=2))
                code.append(f'cat(elsewhere(o, "{name}", {n}, "{d.parent}"), "\n")')
                want.append(str(common.elsewhere(block, common.Fixture(name, n, False, False, tags, [], [], None))).upper())
            out = subprocess.run(["Rscript", "--vanilla", "-e", "\n".join(code)], cwd=ROOT / "harness", check=True,
                                 capture_output=True, text=True).stdout.split()
        self.assertEqual(out, want)
        self.assertEqual(set(want), {"TRUE", "FALSE"})


if __name__ == "__main__":
    unittest.main()
