"""scripts/golden_audit.py: a reference output that no script writes any more is flagged.

    python3 -m unittest discover -s scripts/tests -p 'test_golden_audit.py'
"""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import golden_audit as ga  # noqa: E402
from runner import ranges  # noqa: E402

ENTRIES = {
    "degree_all": {"oracles": {"networkx": {}, "igraph": {}}},
    "core_k2": {"oracles": {"networkx": {}, "definition/degree_all": {}}},
}
FIXTURES = {"karate", "path5"}


class Audit(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def put(self, oracle, fixture, name):
        p = self.root / "harness" / "golden" / oracle / fixture / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("x\n")
        return p.relative_to(self.root).as_posix()

    def test_read_files_are_not_orphans(self):
        for o, k in (("networkx", "degree_all.csv"), ("igraph", "degree_all.csv"), ("networkx", "core_k2.csv"),
                     ("definition", "degree_all.csv")):
            self.put(o, "karate", k)
        self.put("networkx", "karate", "VERSION")
        self.assertEqual(ga.orphans(self.root, ENTRIES, FIXTURES), [])

    def test_a_golden_nobody_reads_is_flagged_with_its_reason(self):
        a = self.put("pyigraph", "karate", "degree_all.csv")          # oracle left the measure
        b = self.put("networkx", "karate", "degre_all.csv")           # renamed
        c = self.put("networkx", "karate", "gone_measure.csv")        # removed measure
        d = self.put("networkx", "old_fixture", "degree_all.csv")     # removed fixture
        kinds = {p: k for p, k, _ in ga.orphans(self.root, ENTRIES, FIXTURES)}
        self.assertEqual(kinds, {a: "oracle left the measure", b: "renamed measure",
                                 c: "removed measure", d: "removed fixture"})

    def test_check_fails_on_a_new_orphan_and_passes_when_allowed(self):
        p = self.put("pyigraph", "karate", "degree_all.csv")
        self.assertEqual(len(ga.check(self.root, ENTRIES, FIXTURES, {})), 1)
        self.assertEqual(ga.check(self.root, ENTRIES, FIXTURES, {p: ("k", "r")}), [])

    def test_check_fails_on_a_stale_allow_line(self):
        self.put("networkx", "karate", "degree_all.csv")
        bad = ga.check(self.root, ENTRIES, FIXTURES, {"harness/golden/networkx/karate/degree_all.csv": ("k", "r"),
                                                      "harness/golden/networkx/karate/deleted.csv": ("k", "r")})
        self.assertEqual(len(bad), 2)

    def test_unwritten_flags_a_read_file_no_script_wrote(self):
        kept = self.put("networkx", "karate", "degree_all.csv")
        stale = self.put("networkx", "path5", "degree_all.csv")
        orphan = self.put("pyigraph", "karate", "degree_all.csv")
        # the reproduction of B2: the script now declines `karate`, the old (wrong) file stays
        self.assertEqual(ga.unwritten(self.root, ENTRIES, FIXTURES, {stale}), [kept])
        self.assertEqual(ga.unwritten(self.root, ENTRIES, FIXTURES, {stale}, lambda p: "reason"), [])
        self.assertNotIn(orphan, ga.unwritten(self.root, ENTRIES, FIXTURES, set()))   # orphans are the other check

    def test_an_update_run_is_audited_less_what_the_scripts_it_left_out_last_wrote(self):
        """The plants, one for each way to be wrong: a file of a script that ran and wrote nothing; a file that its script,
        now left out, did not write either when it last ran; and none for a file the left-out script did write then,
        whatever area its entry stands in."""
        import json
        d = self.root / "artifacts" / "oracles-x"
        d.mkdir(parents=True)
        (d / "report-x.json").write_text(json.dumps({"results": [
            {"script": "a.py", "status": "unchanged"}, {"script": "b.py", "status": "ran (1s)"},
            {"script": "c.py", "status": "unchanged"}, {"script": "c.py", "status": "ran (2s)"}]}))
        self.assertEqual(ga.left_out(d.parent), {"a.py"})
        at = "harness/golden/{}/karate/{}.csv".format
        owner = {at("ergm", "density"): ["a.py"], at("ergm", "gone"): ["a.py"], at("ergm", "norun"): ["a.py"],
                 at("igraph", "density"): ["b.py"], at("gt", "density"): ["a.py", "b.py"], at("gt", "girth"): ["a.py", "b.py"],
                 "harness/golden/gt/path5/girth.csv": ["a.py", "b.py"]}
        listing = {at("ergm", "density"): ("x", "7/r", "9/r"), at("ergm", "gone"): ("x", "8/r", "-"),
                   at("ergm", "norun"): ("x", "-", "-"), at("igraph", "density"): ("x", "7/r", "9/r"),
                   at("gt", "density"): ("x", "9/g", "-"), at("gt", "girth"): ("x", "7/g", "-"),
                   "harness/golden/gt/path5/girth.csv": ("x", "8/g", "-"), "harness/golden/ergm/VERSION": ("x", "9/r", "-")}
        due, unsure = ga.still_due(listing, owner.__getitem__, {"a.py"}, {})
        shared = {at("gt", "density"), "harness/golden/gt/path5/girth.csv"}
        self.assertEqual(due, {at("ergm", "density")} | shared)
        self.assertEqual(unsure, shared)

    def test_a_run_of_some_jobs_is_the_last_one_with_those_before_it(self):
        """A group's cells are dealt over its jobs: runs 8 (jobs 1 and 2 of 3) and 9 (job 3) are one run of the script,
        and the planted file of run 7, which had every job, is one that no script writes any more."""
        at = "harness/golden/igraph/{}/density.csv".format
        listing = {at("a"): ("x", "5/base-1of3", "8/base-1of3"), at("b"): ("x", "8/base-2of3", "-"), at("c"): ("x", "7/base-3of3", "9/base-3of3"),
                   at("old"): ("x", "7/base-1of3", "-")}
        every = {f"base-{k}of3" for k in (1, 2, 3)}
        some = {7: every, 8: {"base-1of3", "base-2of3", "r-3of3"}, 9: {"base-3of3"}}
        old = lambda jobs, l=listing: {p.split("/")[3] for p in set(l) - ga.still_due(l, lambda p: ["a.py"], {"a.py"}, jobs)[0]}
        self.assertEqual(old(some), {"old"})
        self.assertEqual(old({**some, 9: every}), {"a", "b", "old"})        # the last run had every job
        self.assertEqual(old({}), {"a", "b", "old"})                        # nothing is known of the runs
        self.assertEqual(old({**some, 8: {"base-1of3"}}), set())            # job 2 was last asked in run 7
        whole = {p: (x, *(k.replace("base-", "env-x").split("of")[0] for k in v)) for p, (x, *v) in listing.items()}
        self.assertEqual(old(some, whole), {"a", "b", "old"})               # a group of one job

    def test_every_value_was_written_when_its_script_last_ran(self):
        """With every script left out, no committed value is older than its script's last run, but for the areas whose
        scripts stay with the candidates, and those that a pending update names; and r_ergm.R is known for its values outside its own areas."""
        import oracle_jobs
        import reproduce
        import value_trail
        scripts, areas = value_trail.script_areas(ga.ROOT), oracle_jobs.entry_areas()
        if not areas:
            self.skipTest("no PyYAML")
        listing = value_trail.read_listing(ga.ROOT)
        across = value_trail.across_areas(ga.ROOT, oracle_jobs.entries())

        def owners(path):
            c = path.split("/")
            return value_trail.scripts_of(c[2], c[4].split(".")[0], scripts, areas, across)
        due, _ = ga.still_due(listing, owners, set(scripts), ga.run_jobs(ga.ROOT))
        old = [p for p in listing if p.startswith("harness/golden/") and p.count("/") == 4 and p not in due
               and (p.split("/")[2], areas.get(p.split("/")[4].split(".")[0])) not in reproduce.KEPT_WITH_CANDIDATES]
        import provenance
        waited = {x for e in provenance.read_pending(ga.ROOT) if "values" in e["waits"] for x in e.get("scripts", ())}
        old = [p for p in old if not waited & set(owners(p))]           # the next update writes them anew and says so
        self.assertEqual(old[:5], [])
        self.assertEqual(owners("harness/golden/ergm/karate/density.csv"), ["r_ergm.R"])
        # written from outside its area: with the area alone the run of that script made 294 files of the other one old
        self.assertIn("communities_networkx_oracle.py", owners("harness/golden/networkx/karate/louvain_modularity.csv"))
        self.assertEqual(owners("harness/golden/networkx/karate/clique_number.csv"), ["subgroups_networkx_oracle.py"])

    METAS = {"karate": {"directed": False, "weighted": False, "tags": []},
             "path5": {"directed": True, "weighted": True, "tags": ["loops"]}}

    def test_a_planned_row_without_a_reference_output_is_reported(self):
        """The plant: a script declines (or fails on) one input and nobody declares it: the row is
        planned, no file exists, and every check was green."""
        entries = {"degree_all": {"oracles": {"networkx": {}, "igraph": {"undefined_on": ["path5"]}}},
                   "strength": {"requires_weights": True, "applies_to": "directed",
                                "oracles": {"networkx": {"undefined_when": ["loops"]}, "igraph": {},
                                            "sna": {"pending_on": ["path5"]}, "tnet": {"only_on": ["karate"]},
                                            "definition/degree_all": {}}}}
        for o, f, n in (("networkx", "karate", "degree_all.csv"), ("networkx", "path5", "degree_all.csv"),
                        ("igraph", "karate", "degree_all.csv"), ("igraph", "path5", "strength.csv")):
            self.put(o, f, n)
        self.assertEqual(ga.missing(self.root, entries, self.METAS), [])
        (self.root / "harness/golden/networkx/path5/degree_all.csv").unlink()
        gone = ("networkx", "path5", "degree_all")
        self.assertEqual(ga.missing(self.root, entries, self.METAS), [gone])
        bad = ga.check_missing(self.root, entries, self.METAS, {})
        self.assertEqual(len(bad), 1)
        self.assertIn("degree_all: networkx has no reference output on path5", bad[0])
        self.assertEqual(ga.check_missing(self.root, entries, self.METAS, {gone: "a reason"}), [])
        self.assertIn("has no reason", ga.check_missing(self.root, entries, self.METAS, {gone: " "})[0])
        stale = ga.check_missing(self.root, entries, self.METAS, {gone: "r", ("igraph", "karate", "degree_all"): "r"})
        self.assertEqual(len(stale), 1)
        self.assertIn("remove the line", stale[0])

    def test_a_value_outside_the_range_of_its_measure_is_refused(self):
        """The plant: a normalized diversity of 3.8 from a negative weight, committed and read by nobody
        until a reader noticed."""
        entries = {"diversity": {"oracles": {"definition": {}, "igraph": {"differs_on": ["path5"]}}}}
        ranges = {"diversity": (0.0, 1.0, "a normalized entropy")}
        for o in ("definition", "igraph"):
            for f in self.METAS:
                self.put(o, f, "diversity.csv")
        bad = self.root / "harness/golden/definition/karate/diversity.csv"
        bad.write_text("value\n0.5\nnan\n1\n")
        self.assertEqual(ga.range_problems(self.root, entries, self.METAS, ranges), [])
        bad.write_text("value\n0.5\n3.8\n-2\n")
        out = ga.range_problems(self.root, entries, self.METAS, ranges)
        self.assertEqual(len(out), 1)
        self.assertIn("definition/karate/diversity.csv: 2 of 3 values outside [0, 1]", out[0])
        entries["diversity"]["oracles"]["definition"] = {"undefined_on": ["karate"]}
        self.assertEqual(ga.range_problems(self.root, entries, self.METAS, ranges), [])
        self.assertIn("no measure gone", ga.range_problems(self.root, entries, self.METAS, {"gone": (0, 1, "r")})[0])

    def test_a_reference_beneath_its_absolute_tolerance_is_reported(self):
        """1e-12 judged to 1e-8 lets 0 pass; the error of a calculation whose right value another side has as 0 does not
        count, nor a rounding of 0, nor a vector with one number above the tolerance."""
        entries = {"least": {"applies_to": "any", "tolerance": {"rel": 1e-8, "abs": 1e-8}, "oracles": {"definition": {}, "boost": {}}}}
        d, b = (self.root / "harness" / "golden" / o / "karate" / "least.csv" for o in ("definition", "boost"))
        for p in (d, b):
            p.parent.mkdir(parents=True, exist_ok=True)
        for mine, theirs, found in (("9.8e-13", "9.7e-13", 2), ("9.8e-13", "0", 1), ("2e-9", "0", 0), ("1e-16", "2e-9", 1), ("1e-9\n0.5", "1e-9\n0.5", 0)):
            d.write_text(f"value\n{mine}\n")
            b.write_text(f"value\n{theirs}\n")
            out = ga.beneath_problems(self.root, entries, self.METAS)
            self.assertEqual(len(out), found, (mine, theirs, out))
        self.assertEqual(ga.beneath_problems(self.root, entries, self.METAS, {"least"}), [])
        entries["least"]["tolerance"]["abs"] = 1e-300
        d.write_text("value\n9.8e-13\n")
        self.assertEqual(ga.beneath_problems(self.root, entries, self.METAS), [])

    def test_a_real_small_network_over_an_oracle_size_limit_is_not_planned(self):
        """size_limit keeps an oracle off a real small network over it (harness/common.py
        size_skip); a network under it, and an older fixture of any size, stay planned."""
        spec = {"applies_to": "any"}
        o = {"size_limit": {"nm": 1000}}
        big = {"n": 50, "m": 30, "directed": True, "tags": []}
        small = {"n": 10, "m": 30, "directed": True, "tags": []}
        self.assertFalse(ga.planned(spec, o, "real_small_x", big))
        self.assertTrue(ga.planned(spec, o, "real_small_x", small))
        self.assertTrue(ga.planned(spec, o, "karate", big))
        metas = ga.small_metas(ROOT)
        self.assertEqual(metas["real_small_senate_month"]["m"], 2791)

    def test_the_repository_has_no_unlisted_missing_row(self):
        oj, entries, _ = ga._live()
        if not entries:
            self.skipTest("no PyYAML")
        metas = ga.small_metas(ga.ROOT)
        self.assertGreaterEqual(len(metas), 28)
        self.assertEqual(ga.check_missing(ga.ROOT, entries, metas, ga.load_missing(ga.ROOT / ga.MISSING)), [])
        wf = (ga.ROOT / ".github" / "workflows" / "oracles.yml").read_text()
        self.assertIn("golden_audit.py missing", wf)

    def test_a_measure_whose_reference_is_one_constant_is_reported(self):
        """The plant: a `*_valid` measure whose reference is 1 on every fixture and from every oracle."""
        for o, f in (("networkx", "karate"), ("networkx", "path5"), ("igraph", "karate")):
            (self.root / self.put(o, f, "match_valid.csv")).write_text("value\n1\n1\n")
            (self.root / self.put(o, f, "degree_all.csv")).write_text(f"value\n{len(o + f)}\n")
        (self.root / self.put("networkx", "karate", "rare.csv")).write_text("value\n1\n")   # too few files to judge
        self.assertEqual(ga.constant(self.root), {"match_valid": ("1;1", 3)})
        bad = ga.check_constant(self.root, {})
        self.assertEqual(len(bad), 1)
        self.assertIn("match_valid: every one of its 3 reference outputs is `1;1`", bad[0])
        why = "a property the candidate evaluates of its own output, 1 by construction"
        self.assertEqual(ga.check_constant(self.root, {"match_valid": ("c", why)}), [])
        self.assertIn("remove the line",
                      ga.check_constant(self.root, {"match_valid": ("c", why), "degree_all": ("c", why)})[0])
        self.assertIn("has no reason", ga.check_constant(self.root, {"match_valid": ("c", "r")})[0])
        self.assertIn("outcome 'x'", ga.check_constant(self.root, {"match_valid": ("x", why)})[0])
        # `b` is exactly a manifest entry with an object check
        self.assertEqual(ga.check_constant(self.root, {"match_valid": ("b", why)}, {"match_valid"}), [])
        self.assertIn("declares no object check", ga.check_constant(self.root, {"match_valid": ("b", why)}, set())[0])
        self.assertIn("mark it b", ga.check_constant(self.root, {"match_valid": ("c", why)}, {"match_valid"})[0])

    def test_input_independent_only_where_the_measure_takes_no_graph_input(self):
        """The plant: a `*_valid` measure marked input_independent fails; so do one whose oracles
        read the fixtures and one with reference outputs on another fixture. A generator's known
        answer carried by one fixture passes."""
        for o in ("definition", "networkx", "igraph"):
            (self.root / self.put(o, "pair", "gen_answer.csv")).write_text("value\n0 1\n1 2\n")
            (self.root / self.put(o, "pair", "gen_valid.csv")).write_text("value\n1\n")
        one = {"oracles": {o: {"only_on": ["pair"]} for o in ("definition", "networkx", "igraph")}}
        why = "a generator's output for one fixed order: the input is the order, not the fixture"
        ok = {"gen_answer": ("input_independent", why), "gen_valid": ("c", why)}
        self.assertEqual(ga.check_constant(self.root, ok, set(), {"gen_answer": one, "gen_valid": one}), [])
        bad = ga.check_constant(self.root, {**ok, "gen_valid": ("input_independent", why)}, set(),
                                {"gen_answer": one, "gen_valid": one})
        self.assertEqual(len(bad), 1)
        self.assertIn("gen_valid is marked input_independent but its name states a property", bad[0])
        reads = {"oracles": {"definition": {}, "networkx": {"only_on": ["pair"]}}}
        self.assertIn("takes a graph input", ga.check_constant(self.root, ok, set(), {"gen_answer": reads,
                                                                                      "gen_valid": one})[0])
        self.assertIn("no manifest entry", ga.check_constant(self.root, ok, set(), {"gen_valid": one})[0])
        (self.root / self.put("networkx", "karate", "gen_answer.csv")).write_text("value\n0 1\n1 2\n")
        self.assertIn("besides pair", ga.check_constant(self.root, ok, set(), {"gen_answer": one, "gen_valid": one})[0])

    def test_a_constant_is_found_by_number_and_through_markers(self):
        """The plants: `1` beside `1.0`, and a -1 on some fixtures or in one cell, hid a constant."""
        def write(name, *bodies):
            for i, b in enumerate(bodies):
                d = self.root / "harness" / "golden" / ("a" if i % 2 else "b") / f"g{i}"
                d.mkdir(parents=True, exist_ok=True)
                (d / f"{name}.csv").write_text("value\n" + b)
        write("numbers", "1\n1\n", "1.0\n1\n", "1\n1\n")
        write("marked", "1\n", "-1\n", "1\n", "NA\n", "1\n")
        write("cell", "1\n-1\n", "1\n2\n", "1\n2\n")
        write("few", "1\n", "-1\n", "-1\n", "1\n")          # two numbers are too few to say
        write("varies", "1\n", "-1\n", "1\n", "2\n")
        write("lengths", "1\n", "1\n1\n", "1\n")
        found = ga.constant(self.root)
        self.assertEqual({k: found.get(k) for k in ("numbers", "marked", "cell", "few", "varies", "lengths")},
                         {"numbers": ("1.0;1", 3), "marked": ("1", 3), "cell": ("1;2", 3),
                          "few": None, "varies": None, "lengths": None})

    def test_an_answer_without_a_value_everywhere_is_refused(self):
        """The plants: a candidate that answers NA on every network, against the references that hold an
        answer on few networks or on none; and the list that says what refuses it, with a line gone, a check
        named on a network without an answer, and an entry whose references hold one."""
        _jobs, entries, _fx = ga._live()
        metas = ga.small_metas(ga.ROOT)
        text = (ga.ROOT / ga.UNANSWERED).read_text()
        found = ga.unanswered(ga.ROOT, entries, metas)
        self.assertEqual(ga.unanswered_problems(entries, metas, text, found), [])
        self.assertEqual(set(found), {"nxs_cd_index_delta0", "st_asteroidal", "st_tsp"})
        for k, networks in {"st_asteroidal": ("karate", "davis_twomode"), "st_tsp": ("complete6", "karate"),
                            "st_embedding": ("florentine", "star8"), "pl_embedding": ("florentine", "star8")}.items():
            for f in networks:
                self.assertTrue(ga.marker_refused(ga.ROOT, entries[k], f, metas[f]), (k, f))
        for k in ("st_embedding", "pl_embedding"):          # and the one network whose rotation is forced
            self.assertEqual((ga.ROOT / "harness/golden/definition/pair" / f"{k}.csv").read_text().split()[-4:],
                             ["1", "1", "1", "0"])
        self.assertEqual(ga.marker_refused(ga.ROOT, entries["st_asteroidal"], "path10", metas["path10"]), "")
        gone = "".join(ln for ln in text.splitlines(True) if not ln.startswith("st_tsp\t"))
        for planted, says in ((gone, "st_tsp: none of its"), (text.replace("\tkarate\t", "\tpath10\t"), "no check refuses"),
                              (text + "degree\ttheorem\t-\tthe degree has no value on any network of the corpus\n",
                               "a reference of degree holds an answer")):
            bad = ga.unanswered_problems(entries, metas, planted, found)
            self.assertEqual((len(bad), says in bad[0]), (1, True), bad)

    def test_the_repository_lists_every_constant_reference(self):
        _oj, entries, _ = ga._live()
        objects = {k for k, e in entries.items() if isinstance(e, dict) and e.get("object")}
        allow = ga.load_constant(ga.ROOT / ga.CONSTANT)
        self.assertEqual(ga.check_constant(ga.ROOT, allow, objects, entries), [])

    def test_a_dispatch_listing_every_group_is_audited(self):
        """The plant: a verify dispatched with the list of every small-corpus group (how a branch is
        verified) was not audited at all, because the job ran only for an empty list. With every
        group named and nothing written, the audit must run and fail; with a group left out it says
        so and judges nothing."""
        import json
        import subprocess
        import sys
        import tempfile
        oj, entries, _ = ga._live()
        if not entries:
            self.skipTest("no PyYAML")
        small = [g for g in oj.jobs() if not g.startswith("sized-")]
        groups = [g for g in oj.groups() if not g.startswith("sized-")]
        with tempfile.NamedTemporaryFile("w", suffix=".txt") as f:
            run = lambda groups: subprocess.run(  # noqa: E731
                [sys.executable, str(ga.ROOT / "scripts" / "golden_audit.py"), "unwritten", "--groups",
                 json.dumps(groups), f.name], capture_output=True, text=True)
            full = run(small)
            self.assertEqual(full.returncode, 1, full.stdout[-300:])
            self.assertIn("0 files written", full.stdout)
            part = run(small[1:])
            self.assertEqual(part.returncode, 0)
            self.assertIn(f"not a full run (left out: {small[0]})", part.stdout)
            # the groups name every script on every fixture too (a dispatch by group names)
            by_group = run(groups)
            self.assertEqual(by_group.returncode, 1, by_group.stdout[-300:])
            self.assertIn("0 files written", by_group.stdout)
        wf = (ga.ROOT / ".github" / "workflows" / "oracles.yml").read_text()
        self.assertIn("golden_audit.py unwritten --groups", wf)
        self.assertNotIn("github.event.inputs.groups == ''", wf)

    def test_a_file_where_the_manifest_holds_no_value_is_listed_with_the_key_that_says_so(self):
        """The files `orphans` does not see: the measure, the oracle and the network are there, and the oracle's block
        holds no value on the network. A second reader of the file (an entry `a/b`) that plans it takes it off."""
        entries = {"cut": {"applies_to": "undirected", "oracles": {
                       "networkx": {}, "graphtool": {"undefined_when": ["disconnected"]},
                       "igraph": {"undefined_on": ["karate"]}, "definition": {"only_on": ["karate"]},
                       "sna": {"pending_on": ["parts"]}}},
                   "cut_read": {"oracles": {"igraph/cut": {}}},
                   "weights": {"requires_weights": True, "oracles": {"networkx": {}}},
                   "named": {"oracles": {"networkx": {"undefined_on": ["parts"]}}},
                   "names": {"oracles": {"igraph": {"expect": [{"same_as": "networkx/named"}]}}}}
        metas = {"karate": {"directed": False, "tags": []}, "parts": {"directed": False, "tags": ["disconnected"]},
                 "arcs": {"directed": True, "tags": []}}
        want = {}
        for oracle, fixture, name, why in (
                ("networkx", "parts", "cut", None), ("graphtool", "parts", "cut", "undefined_when"),
                ("graphtool", "karate", "cut", None), ("igraph", "karate", "cut", None),      # read by cut_read
                ("definition", "parts", "cut", "only_on"), ("sna", "parts", "cut", None),       # waits for a finding
                ("networkx", "arcs", "cut", "applies_to"), ("networkx", "karate", "weights", "requires_weights"),
                ("networkx", "parts", "named", "undefined_on; named by another entry"),
                ("networkx", "sized_net", "cut", None), ("pyigraph", "karate", "cut", None)):  # a sized network; an orphan
            path = self.put(oracle, fixture, name + ".csv")
            if why:
                want[path] = why
        self.assertEqual(dict(ga.beside(self.root, entries, metas)), want)
        text = ga.beside_text(ga.beside(self.root, entries, metas))
        self.assertEqual(len([x for x in text.splitlines() if x.startswith("harness/golden/")]), len(want))

    def test_the_repository_lists_every_file_that_is_no_reference(self):
        """Planted, the five the rule had to find without being told: graph-tool's node cuts of networks in several parts."""
        oj, entries, _ = ga._live()
        if not entries:
            self.skipTest("no PyYAML")
        found = ga.beside(ga.ROOT, entries, ga.small_metas(ga.ROOT))
        self.assertEqual((ga.ROOT / ga.BESIDE).read_text(), ga.beside_text(found))
        listed = dict(found)
        for net in ("empty", "two_triangles_isolate", "twomode_split", "multi_loops_und", "gnp_und_sparse"):
            self.assertEqual(listed.get(f"harness/golden/graphtool/{net}/conn_node_cut_networkx.csv"), "undefined_when", net)
        self.assertIn("golden_beside.tsv", (ga.ROOT / "harness" / "README.md").read_text())

    def test_the_repository_has_no_unlisted_orphan(self):
        oj, entries, fixtures = ga._live()
        if not entries:
            self.skipTest("no PyYAML")
        self.assertEqual(ga.check(ga.ROOT, entries, fixtures, ga.load_allow(ga.ROOT / ga.ALLOW)), [])


NN_ENTRIES = {
    "assort": {"oracles": {"networkx": {}, "definition": {}}, "non_numbers": ["nan"]},
    "walks": {"oracles": {"networkx": {}}, "non_numbers": ["NA"]},
    "plain": {"oracles": {"networkx": {}}},
}


class ListedRanges(unittest.TestCase):
    def test_no_number_stands_for_an_answer_that_is_none(self):
        rows = ga.load_ranges(ROOT / ga.RANGES)
        size = {"n": 7, "m": 6, "s": 6, "neg": 0, "net": 6}
        for measure, markers, kept in (("cyc_girth", (-2.0, -1.0, 0.0), (1.0, float("inf"))),
                                       ("nxo_harmonic_function", (-1.0, -2.0), (0.0, 2.0)), ("nxo_local_global_weighted", (-1.0,), (1.0,)),
                                       ("gt_plfit_alpha_continuous", (-1.0,), (2.5,)), ("nx_edge_betweenness_partition", (-1.0,), (3.0,)),
                                       ("st_intersection", (-1.0,), (2.0,)), ("tree_min_arborescence", (-1.0,), (4.0,)), ("tree_max_arborescence", (-1.0,), (4.0,))):
            for x in markers:
                self.assertEqual(ranges.outside(rows[measure], [x], size), [x], measure)
            self.assertEqual(ranges.outside(rows[measure], [*kept, float("nan")], size), [], measure)

    def test_the_committed_list_has_its_lines(self):
        self.assertEqual(ga.pinned_lines(ga.load_ranges(ROOT / ga.RANGES)), [])

    def test_planted_a_list_emptied_shortened_or_grown(self):
        ranges = ga.load_ranges(ROOT / ga.RANGES)
        for cut in ({}, dict(list(ranges.items())[:-1])):
            self.assertIn("holds nobody", ga.pinned_lines(cut)[0])
        self.assertIn("raise the pin", ga.pinned_lines({**ranges, "new": (0, 1, "why")})[0])

    def test_a_proven_bound_that_is_gone_is_said(self):
        from runner import verify
        ranges, proven = ga.load_ranges(ROOT / ga.RANGES), verify.load_bounds_proven()
        self.assertEqual(ga.pinned_lines(ranges, proven), [])
        cut = dict(list(proven.items())[1:])
        self.assertIn("not judged any more", ga.pinned_lines(ranges, cut)[0])
        self.assertIn("raise the pin", ga.pinned_lines(ranges, {**proven, ("new", "x"): "why"})[0])


class NonNumbers(unittest.TestCase):
    """golden_audit.py nonnumbers: non-numbers are written out of band (reference format 2) and only
    where the entry declares them; an in-band marker of format 1 fails unless listed as not migrated."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        g = self.root / "harness" / "golden"
        g.mkdir(parents=True)
        (g / "FORMAT").write_text("2\n")

    def tearDown(self):
        self.tmp.cleanup()

    def put(self, oracle, name, body):
        p = self.root / "harness" / "golden" / oracle / "karate" / f"{name}.csv"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("value\n" + body)
        return p.relative_to(self.root).as_posix()

    def problems(self, inband=None):
        return ga.nonnumber_problems(self.root, NN_ENTRIES, inband or {})

    def test_clean_tree_passes(self):
        self.put("networkx", "assort", "-1\nnan\n0.5\n")      # a genuine -1 is a number, not a marker
        self.put("networkx", "walks", "NA\n")
        self.put("networkx", "plain", "-1\n3\n")
        self.assertEqual(self.problems(), [])

    def test_a_script_writing_an_old_marker_fails(self):
        """The plant: a script that still writes NaN as -999 (or infinity as -1000, -1001, -1e9)."""
        for m in ("-999", "-1000", "-1001", "-1000000000", "-2000000000"):
            p = self.put("networkx", "plain", f"1\n{m}\n")
            bad = self.problems()
            self.assertEqual(len(bad), 1, m)
            self.assertIn(p, bad[0])
            self.assertIn("in-band marker", bad[0])

    def test_a_reference_of_nothing_but_minus_ones_must_say_what_it_is(self):
        """The plant: a script that writes -1 for "no answer", in one cell or one per node."""
        for body in ("-1\n", "-1\n-1\n-1\n", "-1 -1\n"):
            p = self.put("networkx", "plain", body)
            bad = self.problems()
            self.assertEqual(len(bad), 1, body)
            self.assertIn(p, bad[0])
        self.assertEqual(self.problems({("networkx", "plain", -1.0): ("a correlation", "not a marker")}), [])

    def test_a_listed_marker_passes_and_a_stale_line_fails(self):
        self.put("networkx", "plain", "-999\n")
        listed = {("networkx", "plain", -999.0): ("NaN", "not migrated")}
        self.assertEqual(self.problems(listed), [])
        self.put("networkx", "plain", "nan\n")
        bad = self.problems(listed)
        self.assertTrue(any("remove the line" in b for b in bad), bad)

    def test_an_undeclared_non_number_fails(self):
        """NaN is an answer only where the entry says so: nan in an entry declaring none, NA where only
        nan is declared."""
        self.put("networkx", "plain", "nan\n")
        self.put("definition", "assort", "NA\n")
        bad = self.problems()
        self.assertEqual(len(bad), 2, bad)
        self.assertTrue(any("plain" in b and "nan" in b for b in bad))
        self.assertTrue(any("assort" in b and "NA" in b for b in bad))

    def test_a_spelling_format_2_does_not_take_fails(self):
        for tok in ("NaN", "Inf", "-nan"):
            self.put("networkx", "assort", f"{tok}\n")
            bad = self.problems()
            self.assertEqual(len(bad), 1, tok)
            self.assertIn(tok, bad[0])

    def test_the_format_must_be_2(self):
        (self.root / "harness" / "golden" / "FORMAT").unlink()
        self.assertEqual(len(self.problems()), 1)

    def test_the_committed_tree_passes(self):
        entries, fixtures = ga._live()[1:]
        self.assertEqual(ga.nonnumber_problems(ga.ROOT, entries, ga.load_inband(ga.ROOT / ga.INBAND)), [])



class SizedTest(unittest.TestCase):
    def pack(self, root: Path, skipped: dict, carried: dict | None = None) -> None:
        import gzip
        import json
        d = root / "harness" / "golden-sized" / "t"
        d.mkdir(parents=True, exist_ok=True)
        (d / "mid_x.json.gz").write_bytes(gzip.compress(json.dumps(
            {"oracle": "t", "fixture": "mid_x", "entries": {"v": {}}, "skipped": skipped,
             **({"carried": carried} if carried else {})}).encode()))

    def test_planted_pairs_without_a_reason(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            self.pack(root, {"a": "declined: t_oracle.py cell: if messy", "b": "no result within 180 s",
                             "c": "rejected by the tool: no", "p": "not planned: undefined_on lists the input"})
            bad, n = ga.sized_problems(root, {})
            self.assertEqual((bad, n["tool"], n["size"], n["plan"]), ([], 2, 1, 1))
            for why in ("declined: the oracle script wrote no value for this input", "declined", "declined: ",
                        "unexplained: the oracle script wrote no value for this input and gave no reason",
                        "script error: boom", "tool error: boom", "something new"):
                self.pack(root, {"a": why})
                self.assertEqual(len(ga.sized_problems(root, {})[0]), 1, why)

    def test_a_bare_decline_needs_its_line_and_the_manifest(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            self.pack(root, {"a": "declined: the oracle script wrote no value for this input"})
            line, named = {("t", "mid_x", "a"): "why"}, {"undefined_on": ["mid_x"]}
            self.assertEqual(len(ga.sized_problems(root, {}, {"a": {"oracles": {"t": named}}})[0]), 1)     # the manifest's word alone
            for block, k in ((named, 0), ({"undefined_on": ["mid_y"]}, 1), ({"undefined_when": ["directed"]}, 1), ({}, 1)):
                bad, n = ga.sized_problems(root, {}, {"a": {"oracles": {"t": block}}}, line)
                self.assertEqual((len(bad), n["plan"]), (2 * k, 1 - k), block)      # unexplained, and a stale line
            self.pack(root, {"a": "unexplained: the oracle script wrote no value for this input and gave no reason"})
            self.assertEqual(len(ga.sized_problems(root, {}, {"a": {"oracles": {"t": named}}}, line)[0]), 2)
            self.pack(root, {"a": "not planned: undefined_on lists the input"})
            self.assertIn("lower BARE_PIN", ga.sized_problems(root, {}, {"a": {"oracles": {"t": named}}}, line)[0][0])

    def test_a_planted_non_number_fails_until_the_entry_declares_it(self):
        import gzip
        import json
        summary = {"n": 9, "nan": 0, "pinf": 0, "ninf": 0, "min": 1.0, "max": 2.0}
        plants = [({"summary": summary}, set()), ({"full": [1.0, [2.0, 3.0]]}, set()),
                  ({"summary": dict(summary, ninf=9)}, {"-inf"}), ({"summary": dict(summary, pinf=1)}, {"inf"}),
                  ({"summary": dict(summary, nan=1)}, {"nan"}), ({"summary": dict(summary, nan=1)}, {"NA"}),
                  ({"full": [1.0, None]}, {"nan"}), ({"full": [1.0, [2.0, float("-inf")]]}, {"-inf"}),
                  ({"full": [float("inf")]}, {"inf"})]
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            f = root / "harness" / "golden-sized" / "t" / "mid_x.json.gz"
            f.parent.mkdir(parents=True)

            def problems(rec, declared):
                f.write_bytes(gzip.compress(json.dumps(
                    {"oracle": "t", "fixture": "mid_x", "entries": {"v": rec}, "skipped": {}}).encode()))
                return ga.sized_nonnumbers(root, {"v": {"non_numbers": sorted(declared)}})
            for rec, words in plants:
                self.assertEqual(problems(rec, words), ([], 1), rec)
                self.assertEqual(len(problems(rec, ())[0]), len(words), rec)
                others = {"nan", "inf", "-inf", "NA"} - words - ({"nan", "NA"} if words & {"nan", "NA"} else set())
                self.assertEqual(len(problems(rec, others)[0]), len(words), rec)      # another word is no excuse
            for rec in ({"full": [1.0, -999.0]}, {"summary": dict(summary, min=-1e9)}):
                self.assertIn("in-band", problems(rec, ())[0][0])

    def test_a_kept_value_must_be_listed_and_a_stale_line_goes(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            self.pack(root, {}, {"v": "kept from the committed pack, not recomputed: slow"})
            self.assertEqual(len(ga.sized_problems(root, {})[0]), 1)
            listed = {("t", "mid_x", "v"): "slow"}
            self.assertEqual(ga.sized_problems(root, listed)[0], [])
            self.pack(root, {})
            self.assertIn("delete the line", ga.sized_problems(root, listed)[0][0])


class ExitStatus(unittest.TestCase):
    """The command's status is its own finding: 0 without a problem, 1 with one (a branch that falls
    through to the usage text ends with 2, which reads as a wrong call)."""

    def status(self, cmd: str, **found) -> int:
        import contextlib
        import io
        from unittest import mock
        with mock.patch.multiple(ga, _live=lambda: (None, {"e": {}}, {}), small_metas=lambda root: {}, **found), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return ga.main([cmd])

    def test_ranges(self):
        for bad in ([], ["a planted value outside its range"]):
            self.assertEqual(self.status("ranges", load_ranges=lambda p: dict.fromkeys(range(ga.RANGES_PIN)), range_problems=lambda *a: bad, beneath_problems=lambda *a: []), len(bad))
            self.assertEqual(self.status("ranges", load_ranges=lambda p: dict.fromkeys(range(ga.RANGES_PIN)), range_problems=lambda *a: [], beneath_problems=lambda *a: bad), len(bad))

    def test_sized(self):
        n = {"values": 0, "size": 0, "tool": 0, "plan": 0, "script": 0}
        for bad in ([], ["a planted pair without a reason"]):
            self.assertEqual(self.status("sized", load_carried=lambda p: {}, sized_problems=lambda *a: (bad, n), BARE_PIN=0), len(bad))
        for pin in (1, 2):      # a list shorter than its pin is a problem too
            self.assertEqual(self.status("sized", load_carried=lambda p: {}, sized_problems=lambda *a: ([], n), BARE_PIN=pin), 1)


if __name__ == "__main__":
    unittest.main()
