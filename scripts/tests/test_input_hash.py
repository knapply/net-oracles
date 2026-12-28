"""harness/run_oracles.py input_hash: what decides that a script is unchanged (an incremental update
skips it and keeps its committed outputs). A helper module the script imports and the lock that
installs its tools are inputs; they were not, so a change to either left every record "unchanged"."""
import sys
import unittest
from unittest import mock
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "harness"))
import run_oracles as ro  # noqa: E402

# (script, a helper it imports): the three the review changed without the hash moving
HELPERS = [("io_formats_definition_oracle.py", "io_formats_cases.py"),
           ("automorphisms_definition_oracle.py", "aut_reduce.py"),
           ("io_formats_networkx_oracle.py", "io_formats_common.py"),
           ("infomap_oracle.py", "map_equation.py"),
           ("signed_definition_oracle.py", "cell_limit.py")]


class InputHash(unittest.TestCase):
    def setUp(self):
        self.keep = (ro.source_bytes, ro.tool_versions)
        ro.tool_versions = lambda script, cmd: "fixed\n"      # no interpreter is asked

    def tearDown(self):
        ro.source_bytes, ro.tool_versions = self.keep

    def digest(self, script, touched=None):
        real = self.keep[0]
        ro.source_bytes = lambda p: real(p) + (b"\n# a change\n" if p == touched else b"")
        return ro.input_hash(ro.ORACLES / script, ["python"])

    def test_helpers_are_found(self):
        for script, helper in HELPERS:
            self.assertIn(ro.ORACLES / helper, ro.local_modules(ro.ORACLES / script), script)
        self.assertNotIn(ro.ORACLES / "aut_reduce.py", ro.local_modules(ro.ORACLES / "paths_networkx_oracle.py"))

    def test_a_changed_helper_changes_the_hash_of_the_scripts_that_import_it(self):
        """The plant: a line appended to a helper module."""
        for script, helper in HELPERS:
            self.assertNotEqual(self.digest(script), self.digest(script, ro.ORACLES / helper), script)
        other = "paths_networkx_oracle.py"
        self.assertEqual(self.digest(other), self.digest(other, ro.ORACLES / "aut_reduce.py"))

    def test_modules_of_the_repositorys_packages_are_found(self):
        """spectral_definition_oracle.py imports runner/hits_spectrum.py (`from runner import
        hits_spectrum`) and every script runner/cells.py through common.py: a change to either
        left the records unchanged (numeric-floors, 22 December 2026)."""
        runner = ROOT / "runner"
        found = ro.local_modules(ro.ORACLES / "spectral_definition_oracle.py")
        for p in (runner / "hits_spectrum.py", runner / "__init__.py", runner / "cells.py"):
            self.assertIn(p, found)
        self.assertNotIn(runner / "hits_spectrum.py", ro.local_modules(ro.ORACLES / "paths_networkx_oracle.py"))

    def test_a_changed_package_module_changes_the_hash_of_the_scripts_that_import_it(self):
        """The plant: a line appended to runner/hits_spectrum.py."""
        module = ROOT / "runner" / "hits_spectrum.py"
        script = "spectral_definition_oracle.py"
        self.assertNotEqual(self.digest(script), self.digest(script, module))
        self.assertEqual(self.digest("paths_networkx_oracle.py"), self.digest("paths_networkx_oracle.py", module))

    def test_relative_and_dotted_imports_of_a_package(self):
        text = "from . import cells\nfrom .layers import two_sample\nimport runner.hits_spectrum\n"
        got = ro.package_modules(ROOT / "runner" / "x.py", text)
        for name in ("cells.py", "layers.py", "hits_spectrum.py", "__init__.py"):
            self.assertIn(ROOT / "runner" / name, got)

    def test_the_files_an_r_script_sources_are_inputs(self):
        """The plant: a line appended to a helper of oracles/r_lib/, which 21 R scripts sourced (some through harness/unit.R now) and
        no hash held until 23 December 2026."""
        lib = ro.ORACLES / "r_lib"
        users = [s for s in sorted(ro.ORACLES.glob("*.R")) if "r_lib" in s.read_text()]
        self.assertGreater(len(users), 15)
        for s in users:
            named = [p for p in sorted(lib.glob("*.R")) if f'"{p.name}"' in s.read_text()]
            self.assertTrue(named, s.name)
            for p in named:
                self.assertIn(p, ro.r_sources(s), s.name)
        s = users[0]
        helper = next(p for p in ro.r_sources(s) if p.parent == lib)
        self.assertNotEqual(self.digest(s.name), self.digest(s.name, helper))

    def test_the_helpers_unit_r_sources_are_inputs(self):
        """unit.R sources declared.R and pair.R in a loop of its own; a script that sources only unit.R held neither
        until 26 December 2026. The plant: a line appended to pair.R."""
        lib = ro.ORACLES / "r_lib"
        for s in ("r_css.R", "r_resilience.R"):
            for f in ("declared.R", "pair.R"):
                self.assertIn(lib / f, ro.r_sources(ro.ORACLES / s))
            self.assertNotEqual(self.digest(s), self.digest(s, lib / "pair.R"))
        for f in [ro.HERE / "unit.R", *sorted(lib.glob("*.R"))]:
            text = f.read_text()
            calls = [ln for ln in text.splitlines() if "source(" in ln.split("#")[0]]
            self.assertEqual([ln for ln in calls if not (ro.R_SOURCE_RE.match(ln) or ro.R_LIB_RE.match(ln))], [], f.name)

    def test_every_file_an_r_script_sources_is_found(self):
        """A source() call written another way would be an input no hash holds."""
        for s in sorted(ro.ORACLES.glob("*.R")) + sorted((ro.ORACLES / "r_lib").glob("*.R")):
            calls = [ln for ln in s.read_text().splitlines() if "source(" in ln.split("#")[0]]
            self.assertEqual([ln for ln in calls if not ro.R_SOURCE_RE.match(ln)], [], s.name)
            for p in ro.r_sources(s):
                self.assertTrue(p.is_file(), f"{s.name}: {p}")

    def test_the_conda_lock_reader_is_an_input_of_the_native_tools(self):
        reader = ro.HERE / "tools" / "conda_lock.py"
        self.assertNotEqual(self.digest("jgrapht_oracle.py"), self.digest("jgrapht_oracle.py", reader))

    def test_the_blas_kernel_is_an_input_and_reaches_the_scripts(self):
        keep = ro.KERNEL
        before = self.digest("paths_networkx_oracle.py")
        try:
            ro.KERNEL = {"OPENBLAS_CORETYPE": "SkylakeX"}
            self.assertNotEqual(before, self.digest("paths_networkx_oracle.py"))
        finally:
            ro.KERNEL = keep
        self.assertLessEqual(ro.CPU_KERNEL.items(), ro.SCRIPT_ENV.items())
        import tomllib
        cfg = tomllib.loads((ROOT / "runner" / "config.toml").read_text())
        self.assertEqual(cfg["children"].get("env_x86_64", {}), ro.KERNEL)      # the adapter protocol's children
        # the workflow fixes the kernel of KERNEL and no other (none now), and records the one in use
        wf = (ROOT / ".github" / "workflows" / "oracles.yml").read_text()
        import re
        self.assertEqual(dict(re.findall(r"^\s*(OPENBLAS_CORETYPE): *(\S+)", wf, re.M)), ro.KERNEL)
        self.assertIn("OPENBLAS_VERBOSE=2", wf)

    def test_every_script_has_a_lock(self):
        scripts = sorted(ro.ORACLES.glob("*_oracle.py")) + sorted(ro.ORACLES.glob("*.R"))
        self.assertEqual([s.name for s in scripts if ro.lock_of(s) is None], [])
        self.assertEqual(ro.lock_of(ro.ORACLES / "paths_networkx_oracle.py").name, "main.txt")
        self.assertEqual(ro.lock_of(ro.ORACLES / "infomap_oracle.py").name, "infomap.txt")
        self.assertEqual(ro.lock_of(ro.ORACLES / "graphtool_oracle.py").name, "graph-tool.conda.lock")
        self.assertEqual(ro.lock_of(ro.ORACLES / "r_tnet.R").name, "r.txt")

    def test_a_changed_lock_changes_the_hash_of_the_scripts_it_installs_for(self):
        """The plant: a line appended to a lock (an indirect dependency moved)."""
        locks = ROOT / "harness" / "tools" / "locks"
        self.assertNotEqual(self.digest("paths_networkx_oracle.py"),
                            self.digest("paths_networkx_oracle.py", locks / "main.txt"))
        self.assertNotEqual(self.digest("r_tnet.R"), self.digest("r_tnet.R", locks / "r.txt"))
        env = ROOT / "harness" / "oracles" / "envs" / "infomap.txt"
        self.assertNotEqual(self.digest("infomap_oracle.py"), self.digest("infomap_oracle.py", env))
        self.assertEqual(self.digest("infomap_oracle.py"), self.digest("infomap_oracle.py", locks / "main.txt"))
        # the native tools' explicit lock of the platform that writes the reference outputs
        system = locks / "system-linux-64.conda.lock"
        self.assertNotEqual(self.digest("bct_oracle.py"), self.digest("bct_oracle.py", system))
        self.assertNotEqual(self.digest("gephi_oracle.py"), self.digest("gephi_oracle.py", system))
        self.assertEqual(self.digest("infomap_oracle.py"), self.digest("infomap_oracle.py", system))

    def test_a_reading_follows_the_entry_it_reads(self):
        """readings_definition_oracle.py evaluates entries of other manifests under their parameters.
        The plant: a parameter of an entry that is read, then of one that is not."""
        roles, real = ROOT / "harness" / "manifest" / "roles.yaml", Path.read_text
        got = []
        for a, b in (("", ""), ("fn: edge_betweenness, weighted: false, normalized: true", "fn: planted"),
                     ("\nedge_betweenness_weighted:", "\nzz_plant: {params: {fn: x}, oracles: {}}\nedge_betweenness_weighted:")):
            self.assertIn(a, real(roles))
            with mock.patch.object(Path, "read_text", lambda path, *x, a=a, b=b, **k: (
                    real(path, *x, **k).replace(a, b, 1) if path == roles else real(path, *x, **k))):
                got.append(self.digest("readings_definition_oracle.py"))
        self.assertNotEqual(got[0], got[1])
        self.assertEqual(got[0], got[2])

    def test_entries_in_areas_limit_the_manifests_hashed(self):
        """'# oracle-entries: NAME in AREA ...': a script that computes only some areas of an oracle's
        entries reruns only when an entry of those areas changes (the two graph-tool scripts). The
        plant: an entry listing graphtool appended to one manifest."""
        man = ROOT / "harness" / "manifest"
        real = Path.read_text
        plant = "\nzz_plant:\n  params: {fn: plant}\n  oracles:\n    graphtool: {call: plant}\n"

        def planted(touched):
            def read_text(path, *a, **k):
                return real(path, *a, **k) + (plant if path == touched else "")
            with mock.patch.object(Path, "read_text", read_text):
                return {s: self.digest(s) for s in ("graphtool_core_oracle.py", "graphtool_oracle.py")}

        base, core, sbm = planted(None), planted(man / "core.yaml"), planted(man / "sbm.yaml")
        self.assertNotEqual(base["graphtool_core_oracle.py"], core["graphtool_core_oracle.py"])
        self.assertEqual(base["graphtool_core_oracle.py"], sbm["graphtool_core_oracle.py"])
        self.assertNotEqual(base["graphtool_oracle.py"], sbm["graphtool_oracle.py"])
        self.assertEqual(base["graphtool_oracle.py"], core["graphtool_oracle.py"])
        self.assertEqual(ro.ENTRIES_RE.match("# oracle-entries: graphtool in sbm epidemics").group(1), "graphtool")

if __name__ == "__main__":
    unittest.main()


class ManifestPart(unittest.TestCase):
    """What of a manifest entry is an input of a script. The plants: a changed sentence, tolerance, parameter,
    `undefined_on` and `differs_on`."""

    def moved(self, script, change):
        """Whether the manifest part of the script's record changes when every entry goes through `change`."""
        import copy
        real, script = ro._parsed, ro.ORACLES / script
        before = ro.inputs_of(script, None)["parts"]

        def changed(text):
            entries = copy.deepcopy(real(text))
            for spec in entries.values():
                change(spec)
            return entries
        with mock.patch.object(ro, "_parsed", changed):
            after = ro.inputs_of(script, None)["parts"]
        self.assertEqual({k for k in ro.PARTS if before[k] != after[k]} - {"manifest"}, set())
        return before["manifest"] != after["manifest"]

    def test_a_sentence_or_a_tolerance_makes_no_value_stale(self):
        def words(spec):
            spec["note"], spec["tolerance"] = "another", {"rel": 0.1, "abs": 0.1}
            for b in spec["oracles"].values():
                b.update(reason="another", undefined_reason="another", call="another", tolerance={"rel": 0.1, "abs": 0.1})
        for s in ("css_definition_oracle.py", "paths_networkx_oracle.py", "r_css.R", "r_rem.R", "graphtool_centrality_oracle.py"):
            self.assertFalse(self.moved(s, words), s)
        self.assertTrue(self.moved("bct_oracle.py", words))     # its entries are not followed: whole

    def test_what_a_script_computes_with_does(self):
        def params(spec):
            spec["params"]["another"] = 1
        def undefined(spec):
            for b in spec["oracles"].values():
                b["undefined_on"] = ["another"]
        def unheard(spec):
            spec["another_key"] = 1
        for change in (params, undefined, unheard):
            for s in ("css_definition_oracle.py", "r_css.R", "graphtool_centrality_oracle.py"):
                if s.startswith("graphtool") and change is unheard:
                    continue        # it takes params, applies_to, requires_weights and its tool's block only
                self.assertTrue(self.moved(s, change), (s, change.__name__))

    def test_a_key_a_script_asks_for_stays(self):
        def differs(spec):
            for b in spec["oracles"].values():
                b["differs_on"] = ["another"]
        self.assertTrue(self.moved("groups_networkx_oracle.py", differs))
        self.assertFalse(self.moved("css_definition_oracle.py", differs))

    def test_the_check_an_object_entry_names_is_an_input(self):
        """The plant: another check of `nxo_biconnected`'s answers. Both scripts name their entries in a header line and
        write what that check finds (objects.of_fixture); their records stayed as they were."""
        def another(spec):
            if (spec.get("object") or {}).get("check") == "biconnected_components":
                spec["object"]["check"] = "articulation_points"
        for s in ("relations_pyigraph_oracle.py", "nx_shims_definition_oracle.py"):
            self.assertTrue(self.moved(s, another), s)
        self.assertFalse(self.moved("graphtool_centrality_oracle.py", another))

    def test_every_script_that_names_its_entries_takes_the_keys_it_names(self):
        """A key of the entry that a script or a helper names is an input under the header rule as well."""
        for s in sorted(ro.ORACLES.glob("*_oracle.py")):
            if not ro.ENTRIES_RE.search("\n".join(s.read_text().splitlines()[:30])) or '"object"' not in s.read_text():
                continue
            self.assertIn("object", ro._asked_keys([s])({"object": {}, "params": {}}), s.name)
