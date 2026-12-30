"""The verify lane end to end: the example candidate on this repository's harness/ (fixtures,
manifest, goldens). Needs NetworkX for the runs."""
import json
import os
import tempfile
import unittest
from unittest import mock

from runner import candidate, config, judge as judgemod, plan as planmod, references as refs, run as runmod, schema, verify

EXAMPLE = os.path.join(config.REPO, "examples", "candidate-networkx")
REFS = os.path.join(config.REPO, "harness")


def have_networkx():
    try:
        import networkx  # noqa: F401
        return True
    except ImportError:
        return False


class PlanTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cand = candidate.load(EXAMPLE)
        cls.pin = refs.label(REFS)
        cls.host = {"machine": "m", "pool": "p", "cpus": 1, "calib": None}
        cls.runmeta = {"id": "r", "commit": None, "started": "t", "cache": "miss", "origin_run": None}
        cls.b = verify.build(cls.cand, REFS, cls.pin, cls.host, cls.runmeta,
                             {"davis_twomode", "southern_women", "karate"}, "^(degree_all|components_weak)$")
        cls.plan = verify.make_plan(cls.b, planmod.host_context(config.load()))

    def test_every_judgement_has_a_subject_and_a_reference(self):
        keys = {c.key for c in self.plan.cells}
        for j in self.plan.judgements:
            self.assertIn(j.subject, keys)
            self.assertTrue("cell" in j.ref or j.ref == {"value": []}, j.id)
            if "cell" in j.ref:
                self.assertIn(j.ref["cell"], self.b.refs)
        self.assertEqual(self.plan.required, len(self.b.spec["rows"]))

    def test_graphs_with_one_edge_list_get_different_cells(self):
        """davis_twomode and southern_women share an edge list and differ in meta.json (the node types)."""
        by = {}
        for c in self.plan.cells:
            by.setdefault((c.entry, c.graph["id"]), c.key)
        self.assertNotEqual(by[("degree_all", "davis_twomode")], by[("degree_all", "southern_women")])

    def test_cells_carry_the_candidate_call_spec(self):
        for c in self.plan.cells:
            self.assertEqual(c.settings["call"], self.cand.verify_entries[c.entry])
            self.assertEqual(c.tool["kind"], "candidate")

    def test_reference_records_are_valid_golden_records_with_provenance(self):
        recs = [r for r in self.b.refs.values() if r["status"] == "ok"]
        self.assertTrue(recs)
        for r in recs:
            self.assertEqual(schema.validate_record(r), [])
            self.assertEqual(r["lane"], "golden")
            self.assertRegex(r["ref"]["digest"], "^[0-9a-f]{64}$")
            self.assertIn("@" + self.pin, r["ref"]["id"])

    def test_the_full_plan_on_the_tree_is_clean(self):
        # expect/rows.toml is the plan of the pinned pack, which the gate job holds; the tree's plan
        # is held to it there (verify --tree-plan: no pinned row lost, added rows wait for the bump)
        b = verify.build(self.cand, REFS, self.pin, self.host, self.runmeta)
        self.assertEqual(b.declared_problems, [])
        self.assertEqual(b.counts["entries_not_in_manifest"], [])

    def test_the_tree_plan_check_fires_on_a_real_shrink(self):
        """A planted tree: harness/ with one oracle of an entry the example runs dropped from the
        manifest. Held to the real plan it loses exactly that oracle's rows; the other way round the
        same rows are additions, which pass."""
        import yaml
        d = tempfile.mkdtemp()
        for name in os.listdir(REFS):
            if name != "manifest":
                os.symlink(os.path.join(REFS, name), os.path.join(d, name))
        os.makedirs(os.path.join(d, "manifest"))
        for name in os.listdir(os.path.join(REFS, "manifest")):
            with open(os.path.join(REFS, "manifest", name)) as f:
                text = f.read()
            if name == "core.yaml":
                m = yaml.safe_load(text)
                del m["degree_all"]["oracles"]["igraph"]
                text = yaml.safe_dump(m, sort_keys=False)
            with open(os.path.join(d, "manifest", name), "w") as f:
                f.write(text)
        real = verify.plan_ids(verify.build(self.cand, REFS, self.pin, self.host, self.runmeta).spec["rows"])
        planted = verify.plan_ids(verify.build(self.cand, d, refs.label(d), self.host, self.runmeta).spec["rows"])
        lost = {i for ids in real.values() for i in ids} - {i for ids in planted.values() for i in ids}
        self.assertTrue(lost)
        self.assertTrue(all(i.endswith("/degree_all/igraph") for i in lost), sorted(lost)[:5])
        problems, added = verify.tree_plan_problems(real, planted)
        self.assertEqual(len(problems), len({i.split("/")[0] for i in lost}), problems)
        self.assertEqual(added, {})
        self.assertEqual(verify.tree_plan_problems(real, real), ([], {}))
        problems, added = verify.tree_plan_problems(planted, real)
        self.assertEqual(problems, [])
        self.assertEqual(sum(added.values()), len(lost))

    def test_a_tree_that_drops_an_overlay_source_loses_its_rows_and_says_why(self):
        """The example's overlay reads networkx's degree_all: a tree without it plans on, names the refused
        entries, and the rows of both are lost; every other use of such a directory still refuses it whole."""
        import yaml
        d = tempfile.mkdtemp()
        for name in os.listdir(REFS):
            if name != "manifest":
                os.symlink(os.path.join(REFS, name), os.path.join(d, name))
        os.makedirs(os.path.join(d, "manifest"))
        for name in os.listdir(os.path.join(REFS, "manifest")):
            with open(os.path.join(REFS, "manifest", name)) as f:
                text = f.read()
            if name == "core.yaml":
                m = yaml.safe_load(text)
                del m["degree_all"]["oracles"]["networkx"]
                text = yaml.safe_dump(m, sort_keys=False)
            with open(os.path.join(d, "manifest", name), "w") as f:
                f.write(text)
        with self.assertRaisesRegex(refs.ReferenceError_, "no 'degree_all' of 'networkx'"):
            verify.build(self.cand, d, refs.label(d), self.host, self.runmeta)
        refused = []
        tree = verify.build(self.cand, d, refs.label(d), self.host, self.runmeta, refused=refused)
        self.assertEqual([r.split("'")[1] for r in refused], ["degree_all_preset", "degree_all_head"])
        real = verify.plan_ids(verify.build(self.cand, REFS, self.pin, self.host, self.runmeta).spec["rows"])
        lost = {i for ids in real.values() for i in ids} - {i for ids in verify.plan_ids(tree.spec["rows"]).values() for i in ids}
        self.assertEqual({i.split("/")[1] for i in lost}, {"degree_all", "degree_all_preset", "degree_all_head"})

    def test_the_candidate_key_follows_its_files(self):
        d = tempfile.mkdtemp()
        for name in ("candidate.toml", "entries.toml", "adapter.py"):
            with open(os.path.join(EXAMPLE, name)) as src, open(os.path.join(d, name), "w") as dst:
                dst.write(src.read())
        k0 = candidate.load(d).subject_key
        with open(os.path.join(d, "adapter.py"), "a") as f:
            f.write("\n# edited\n")
        self.assertNotEqual(k0, candidate.load(d).subject_key)
        os.makedirs(os.path.join(d, "expect"))
        with open(os.path.join(d, "expect", "pins.tsv"), "w") as f:
            f.write("# pins are facts about the candidate, not part of it\n")
        k1 = candidate.load(d).subject_key
        self.assertEqual(k1, candidate.load(d).subject_key)

    def test_a_missing_golden_is_an_infra_failure_not_a_pass(self):
        rec = verify.unavailable_record("a" * 64, "igraph", "karate", "degree",
                                        {"sha256": "b" * 64, "n": 34, "m": 78}, self.pin, self.host, self.runmeta,
                                        "/x/golden/igraph/karate/degree.csv", "/x")
        self.assertEqual(schema.validate_record(rec), [])
        self.assertEqual(schema.classify("blocked:" + rec["status"]), "INFRA")


DESCRIBED = """import csv

NAME = "described"


def version():
    return "1"


def prepare(graph):
    with open(graph["path"], newline="") as f:
        edges = [(int(r["from"]), int(r["to"]), float(r.get("weight") or 1)) for r in csv.DictReader(f)]
    return {"n": graph["n"], "edges": edges[DROP:]}


def describe(h):
    return h


def measure(entry, settings, h):
    deg = [0] * h["n"]
    for u, v, _w in h["edges"]:
        deg[u] += 1
        deg[v] += 1
    return deg
"""


class DescribeTests(unittest.TestCase):
    """A tool module that says what it holds (`describe`) and leaves both digests to the host."""

    def judge(self, drop):
        d = tempfile.mkdtemp()
        with open(os.path.join(d, "adapter.py"), "w") as f:
            f.write(DESCRIBED.replace("DROP", str(drop)))
        with open(os.path.join(d, "candidate.toml"), "w") as f:
            f.write('name = "described"\nprotocol = 1\ncmd = ["{python}", "-P", "-m", "runner.adapters.host", '
                    '"--tool", "described", "--file", "{dir}/adapter.py", "--offline"]\n')
        with open(os.path.join(d, "entries.toml"), "w") as f:
            f.write('[verify]\ndegree_all = {fn = "degree"}\n')
        verdict, _items, _s = verify.run_verify(config.load(), candidate.load(d), REFS, tempfile.mkdtemp(),
                                                fixtures={"les_miserables", "gnp_dir_sparse", "weighted_und"},
                                                canaries=False, emit=lambda s: None)
        return {str(r.outcome) for r in verdict.rows if r.id.endswith("/definition")}

    def test_describe_proves_the_load_through_verify(self):
        self.assertEqual(self.judge(0), {"match"})

    def test_an_edge_the_module_lost_is_wrong_input(self):
        self.assertEqual(self.judge(1), {"blocked:wrong_input"})


@unittest.skipUnless(have_networkx(), "networkx not installed")
class RunTests(unittest.TestCase):
    def test_karate_degree_matches_and_canaries_are_flagged(self):
        cfg = config.load()
        out = tempfile.mkdtemp()
        verdict, items, summary = verify.run_verify(cfg, candidate.load(EXAMPLE), REFS, out, fixtures={"karate"},
                                                    entries="^degree", emit=lambda s: None)
        self.assertTrue(verdict.passed, verdict.summary_lines())
        self.assertEqual(verdict.required, verdict.judged)
        self.assertEqual(summary["canaries"], summary["canaries_expected"])
        # "^degree" takes in the example's overlay rows on karate: the overlay canary is asked for too
        self.assertEqual(summary["canaries"] + len(summary["canaries_not_planted"]), len(verify.CANARIES) + 1)
        canaries = {r["id"].split("/")[0]: r["outcome"] for r in items if r["canary"]}
        self.assertLessEqual({"canary-P1": "mismatch.value", "canary-P3": "mismatch.shape",
                              "canary-P5": "blocked:wrong_input", "canary-OVL": "mismatch.shape"}.items(),
                             canaries.items())
        self.assertTrue(os.path.isfile(os.path.join(out, "records.jsonl")))

    def test_vectors_held_on_disk_judge_as_vectors_held_in_memory(self):
        """HOLD_VALUES 0 holds every vector (candidate and reference, canaries included) on disk: the
        rows, their classes and the summary are those of the run that holds them all in memory."""
        def run(hold):
            old, old_hold = runmod.HOLD_VALUES, runmod.Executor._hold
            held = set()

            def counting(ex, values, digest):
                old_hold(ex, values, digest)
                held.update(ex.held)
            runmod.HOLD_VALUES, runmod.Executor._hold = hold, counting
            try:
                out = tempfile.mkdtemp()
                # the same renamed inputs both times, and the same networks made in the run, whose seed no option sets
                with mock.patch.object(verify.secrets, "token_hex", lambda n, real=verify.secrets.token_hex: "held" if n == 16 else real(n)):
                    _v, items, summary = verify.run_verify(config.load(), candidate.load(EXAMPLE), REFS, out,
                                                           fixtures={"karate", "les_miserables", "multi_loops_dir"},
                                                           entries="^(degree|closeness|betweenness)", emit=lambda s: None, relabel_seed="held")
                self.assertFalse(os.path.exists(os.path.join(out, "held")))   # scratch, removed at the end
                summary.pop("seconds")
                return items, text(summary, out), sorted(held)
            finally:
                runmod.HOLD_VALUES, runmod.Executor._hold = old, old_hold

        def text(x, out="OUT"):         # a nan is equal to no nan but itself, and each run has its own directory
            return json.dumps(x, indent=1, sort_keys=True, default=str).replace(out, "OUT").splitlines()
        mem_items, mem_summary, mem_held = run(runmod.HOLD_VALUES)
        disk_items, disk_summary, disk_held = run(0)
        self.assertEqual(mem_held, [])
        self.assertGreater(len(disk_held), 10)
        self.assertGreater(sum(r["canary"] for r in mem_items), 0)
        self.assertEqual(text([float("nan")]), text([float("nan")]))
        self.assertEqual(text(disk_items), text(mem_items))
        self.assertEqual(disk_summary, mem_summary)

    def test_held_vectors_are_removed_when_the_run_fails(self):
        """A run that stops with an error still removes the vectors it held on disk."""
        old, old_judge = runmod.HOLD_VALUES, verify.judge_all

        def boom(*a, **k):
            raise RuntimeError("judge failed")
        runmod.HOLD_VALUES, verify.judge_all = 0, boom
        try:
            out = tempfile.mkdtemp()
            with self.assertRaises(RuntimeError):
                verify.run_verify(config.load(), candidate.load(EXAMPLE), REFS, out, fixtures={"karate"},
                                  entries="^degree$", canaries=False, emit=lambda s: None)
            self.assertFalse(os.path.exists(os.path.join(out, "held")))
        finally:
            runmod.HOLD_VALUES, verify.judge_all = old, old_judge

    def test_the_mutation_leaves_no_survivor_once_the_open_side_is_bounded(self):
        """gt_match_half_bound (ge) survived the mutation v -> 1.5 v + 7 while its open side had no
        bound; its other_side (twice the approximation is at most twice the maximum: B13) now
        catches it, like the value rows."""
        cfg = config.load()
        out = tempfile.mkdtemp()
        verdict, items, summary = verify.run_verify(cfg, candidate.load(EXAMPLE), REFS, out,
                                                    fixtures={"karate", "multi_loops_dir"},
                                                    entries="^(degree_all|degree_in|gt_match_half_bound)$",
                                                    canaries=False, emit=lambda s: None, mutate=True)
        self.assertEqual(summary["survivors"], {}, summary["survivors"])
        self.assertTrue(any(it["entry"] == "gt_match_half_bound" for it in items if "entry" in it)
                        or any("gt_match_half_bound" in it["id"] for it in items))

    def test_a_wrong_build_is_a_missing_tool(self):
        cfg = config.load()
        out = tempfile.mkdtemp()
        verdict, items, summary = verify.run_verify(cfg, candidate.load(EXAMPLE), REFS, out, fixtures={"karate"},
                                                    entries="^degree_all$", canaries=False, emit=lambda s: None,
                                                    build_id="another-build")
        self.assertEqual({r["outcome"] for r in items}, {"blocked:missing_tool"})
        self.assertFalse(verdict.passed)


class ConstantPlant(unittest.TestCase):
    """The plant of B27: a candidate that answers every entry with the reference's constant (the
    replay candidate, whose answer is the committed golden, on entries whose every golden is the same
    bytes) gets no value-checked credit. Its rows of a constant entry pass as match_constant, which
    is not value-checked and is counted against the waiver budget; on an entry that declares an
    object check the constant is no object, and the runner's checks of it fail."""

    def test_a_known_answer_of_a_measure_without_graph_input_stays_value_checked(self):
        """harness/constant_references.tsv marks a generator or a parser of fixed texts
        input_independent: its constant is a known answer, so the lanes do not class it apart;
        a predicate that is 1 everywhere stays classed."""
        harness = REFS
        names = ["cat_binomial_tree", "io_edgelist_int", "mis_check", "could_be_iso_d_rev"]
        self.assertEqual(set(refs.constant_references(harness, names)), set(names))
        self.assertEqual(set(refs.classed_constant(harness, names)), {"mis_check", "could_be_iso_d_rev"})
        self.assertEqual(set(refs.classed_constant(harness, names, path=os.devnull)), set(names))

    def test_a_candidate_that_returns_the_constant_gets_no_value_checked_credit(self):
        import json
        from runner import replay
        d = tempfile.mkdtemp()
        keys = ["could_be_iso_d_rev", "mis_check", "degree_all"]
        fixtures = {"karate", "kite", "cycle7_dir"}
        replay.write_candidate(d, REFS, keys)
        b = verify.build(candidate.load(d), REFS, refs.label(REFS), {}, {}, fixtures, emit=lambda s: None)
        self.assertIn("could_be_iso_d_rev", b.constant)
        self.assertIn("mis_check", b.constant)
        self.assertNotIn("degree_all", b.constant)
        picks, _info, _bad, answers = replay.choose(b)
        self.assertEqual(answers["karate/mis_check"], [-float("inf"), 1.0, 3.0, 1.0, 1.0, 1.0])
        with open(os.path.join(d, "picks.json"), "w") as f:
            json.dump(picks, f)
        out = tempfile.mkdtemp()
        verdict, items, summary = verify.run_verify(config.load(), candidate.load(d), REFS, out, fixtures=fixtures,
                                                    canaries=False, emit=lambda s: None)
        by = {}
        for it in items:
            by.setdefault(it["entry"], []).append(it)
        self.assertTrue(by["could_be_iso_d_rev"])
        for it in by["could_be_iso_d_rev"]:
            self.assertEqual((it["klass"], it["class"]), ("pass", verify.MATCH_CONSTANT), it["id"])
        self.assertTrue(by["mis_check"])
        for it in by["mis_check"]:
            self.assertEqual(it["klass"], "FAIL", it["id"])
        self.assertEqual(summary["classes"].get("match"),
                         len([it for it in by["degree_all"] if it["class"] == "match"]))
        self.assertGreater(summary["classes"]["match"], 0)
        self.assertIn(verify.MATCH_CONSTANT, verify.NOT_VALUE_CHECKED)
        counts = verify.waiver_counts(verdict, b, {})
        self.assertEqual(counts[verify.MATCH_CONSTANT], len(by["could_be_iso_d_rev"]))


class JudgeInfinityTests(unittest.TestCase):
    def test_finite_against_infinity_is_a_mismatch_even_with_a_relative_tolerance(self):
        out, _ = judgemod.compare([0.4], [float("-inf")], [], {"abs": 1e-14, "rel": 1e-12})
        self.assertEqual(out, "mismatch.value")
        out, _ = judgemod.compare([float("inf")], [float("inf")], [], {"abs": 0.0, "rel": 0.0})
        self.assertEqual(out, "match")


if __name__ == "__main__":
    unittest.main()
