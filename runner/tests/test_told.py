"""What a candidate is told of a graph (runner/run.py load_request, call_request) and what the renamed questions of the
verify lane ask again (run_relabel, runner/catalog/renaming.tsv): the replay candidate, which computes nothing and looks
every answer up by the content of the public file, agrees on every row and fails each measure once it is asked again."""
import json
import os
import tempfile
import unittest
from types import SimpleNamespace

from runner import candidate, config, references as refs, renamed, replay, run, sized, told, verify

REFS = os.path.join(config.REPO, "harness")
FIXTURES = {"karate", "kite", "gnp_dir_sparse", "weighted_dir", "two_triangles_isolate"}
# measures of functions of several kinds: one value a node, a value of the whole network, a partition
ENTRIES = ["closeness_wf", "constraint", "katz", "triad_census", "density", "distances", "conn_local_bridges", "components_weak"]


class Told(unittest.TestCase):
    def test_a_message_names_no_graph(self):
        g = {"id": "karate", "path": "/tmp/x/0a.csv", "sha256": "ab", "n": 3, "m": 2, "directed": False, "weighted": False,
             "degree_digest": "cd", "edge_digest": "ef", "format": "edges_csv", "source": "gen:complete", "params": {"n": 3}}
        self.assertEqual(run.load_request(g), {"op": "load", "path": "/tmp/x/0a.csv", "n": 3, "directed": False,
                                               "weighted": False, "format": "edges_csv"})
        self.assertEqual(run.load_request(dict(g, path=None))["source"], "gen:complete")     # no file: how it is made
        cell = SimpleNamespace(entry="e", loops=1, graph=g, settings={"mode": "values", "fixture": "karate", "fixture_meta": "12"})
        sent = run.call_request(cell)
        self.assertEqual(sorted(sent["settings"]), ["fixture", "mode"])
        self.assertRegex(sent["settings"]["fixture"], "^g[0-9a-f]{16}$")
        self.assertEqual(cell.settings["fixture"], "karate")             # the record names it
        other = SimpleNamespace(entry="e", loops=1, graph=dict(g, path="/tmp/x/0b.csv"), settings=cell.settings)
        self.assertNotEqual(run.call_request(other)["settings"]["fixture"], sent["settings"]["fixture"])

    def test_the_modes_of_a_two_mode_network_are_handed_over(self):
        # the same file is a fixture with modes and one without, and the measures of two modes differ on them
        found = verify.corpus(REFS)
        a, b = (run.load_request(found[x]) for x in ("davis_twomode", "southern_women"))
        self.assertEqual(found["davis_twomode"]["sha256"], found["southern_women"]["sha256"])
        self.assertEqual((sorted(set(a["type"])), len(a["type"])), ([0, 1], a["n"]))
        self.assertNotIn("type", b)


def plan_of(entries, fixtures=None):
    d = tempfile.mkdtemp()
    replay.write_candidate(d, REFS, entries)
    return verify.build(candidate.load(d), REFS, refs.label(REFS), {}, {}, fixtures, emit=lambda s: None)


def cells_of(b):
    """({(network, entry) asked}, {(network, entry): settings.given})"""
    sent = {(b.meta[x["id"]]["fixture"], x["entry"]): x["settings"].get("given") for x in b.spec["rows"]}
    return set(sent), sent


class ByName(unittest.TestCase):
    """Nothing that an entry says by the name of a network decides an answer unless the call says it (runner/told.py)."""

    @classmethod
    def setUpClass(cls):
        cls.manifest = refs.load_manifest(REFS)
        cls.names = set(verify.corpus(REFS))
        cls.found = told.naming(cls.manifest, cls.names)
        compared = {k for _a, k, sp in cls.manifest if sp.get("compare") != "distribution"}
        cls.plan = plan_of(sorted(set(cls.found) & compared))

    def test_every_parameter_that_names_a_network_is_told_or_not_needed(self):
        kinds = {kind for ps in self.found.values() for kind in ps.values()}
        self.assertEqual(kinds, {"table", "list", "word"})
        self.assertEqual({k for k, ps in self.found.items() if "table" in ps.values()},
                         {"ergm_fit_exact5_dir_" + x for x in ("gwesp", "missing", "stars", "ttriple")})
        asked, sent = cells_of(self.plan)
        self.assertEqual(told.problems(self.manifest, self.names, asked, sent), [])
        # the call itself carries it, and the probes that ask on other networks leave such an entry out
        row = next(x for x in self.plan.spec["rows"] if x["id"].startswith("real_weights_dir/ergm_fit_exact5_dir_stars/"))
        cell = SimpleNamespace(entry=row["entry"], loops=1, graph={"path": "/tmp/x/0a.csv"}, settings=row["settings"])
        self.assertEqual(run.call_request(cell)["settings"]["given"], {"nodes": [17, 26, 28, 35, 44]})
        self.assertFalse(verify.asks_again(verify.load_relabel(), SimpleNamespace(canary=False), self.plan.meta[row["id"]]))

    def test_planted_a_name_that_the_candidate_is_not_told_is_found(self):
        def entry(**params):
            return [("area", "e", {"params": params})]
        names, said = {"karate", "kite", "pair"}, lambda m, asked, sent=(): told.problems(m, names, set(asked), dict(sent))
        # a parameter of another kind that names a network
        self.assertIn("neither a table by network", said(entry(start={"karate": 3, "other": 1}), [])[0])
        self.assertIn("neither a table by network", said(entry(where="kite"), [])[0])
        self.assertIn("neither a table by network", said(entry(skip="kite"), [])[0])
        self.assertIn("neither a table by network", said(entry(nodes={"karate": ["kite"]}), [])[0])
        # a table: the call must give this network's value, and the entry is asked nowhere else
        table = entry(nodes={"karate": [1, 2], "kite": [3]})
        self.assertEqual(said(table, [("karate", "e")], {("karate", "e"): {"nodes": [1, 2]}}), [])
        self.assertIn("does not give params.nodes", said(table, [("karate", "e")], {("karate", "e"): None})[0])
        self.assertIn("does not give params.nodes", said(table, [("karate", "e")], {("karate", "e"): {"nodes": [3]}})[0])
        self.assertIn("asked on pair, of which params.nodes says nothing", said(table, [("pair", "e")])[0])
        # a list: a cell that it leaves out is not asked
        self.assertEqual(said(entry(skip=["karate"]), [("kite", "e")]), [])
        self.assertIn("asked on karate, which params.skip leaves out", said(entry(skip=["karate"]), [("karate", "e")])[0])
        self.assertEqual(said(entry(fixtures=["karate"]), [("karate", "e")]), [])
        self.assertIn("asked on kite, which params.fixtures leaves out", said(entry(fixtures=["karate"]), [("kite", "e")])[0])
        # in the manifest itself: with every cell asked, as before the rule, the lists and the tables leave things unsaid
        every = {(g, k) for g in self.names for k in self.found}
        self.assertGreater(len(told.problems(self.manifest, self.names, every, {})), 100)

    def test_a_cell_that_no_source_has_a_value_on_is_not_asked(self):
        b = self.plan
        self.assertIn("gnp_dir_sparse/ergm_fit_exact5_dir_stars", b.not_asked)
        self.assertEqual(b.unplanned[verify.NOT_ASKED], sum(
            len(sp["oracles"]) for _a, k, sp in b.manifest for c in b.not_asked if c.split("/")[1] == k))
        self.assertFalse(set(b.not_asked) & {f"{g}/{k}" for g, k in cells_of(b)[0]})
        by_cell = {}
        for x in b.spec["rows"]:
            by_cell.setdefault(x["id"].rsplit("/", 1)[0], []).append(b.meta[x["id"]])
        self.assertFalse([c for c, ms in by_cell.items() if all(verify.silent(m) for m in ms)])
        # a source that says "the measure has no value here" is asked: an answer of none is held to it
        row = {"decl": "undefined", "why": verify.ONLY_ON, "has_golden": False, "ref": {"value": []}, "overlay": False}
        self.assertTrue(verify.silent(row))
        for change in ({"why": "undefined"}, {"has_golden": True}, {"decl": None}, {"decl": "differs"}, {"ref": {"cell": "k"}},
                       {"overlay": True}):
            self.assertFalse(verify.silent(dict(row, **change)), change)

    def test_leaving_them_out_changes_no_row_that_is_left(self):
        rule = verify.silent
        try:
            verify.silent = lambda meta: False
            before = plan_of(sorted(self.plan.cand.verify_entries))
        finally:
            verify.silent = rule
        old, new = ({x["id"]: (x, b.meta[x["id"]]) for x in b.spec["rows"]} for b in (before, self.plan))
        self.assertLess(set(new), set(old))
        self.assertTrue(all(json.dumps(new[i], sort_keys=True, default=str) == json.dumps(old[i], sort_keys=True, default=str) for i in new))
        gone = set(old) - set(new)
        self.assertTrue(all(rule(old[i][1]) for i in gone))
        self.assertEqual({i.rsplit("/", 1)[0] for i in gone}, set(self.plan.not_asked))
        # what such a row was before: no row of any count, whatever the answer (the group of a row with no source)
        for i in sorted(gone)[:50]:
            for cls in ("undefined", verify.UNPINNED):
                self.assertEqual(verify.row_group(cls, old[i][1])[0], verify.NO_SOURCE)


class LookedUp(unittest.TestCase):
    def test_every_measure_of_a_lookup_candidate_fails_when_it_is_asked_again(self):
        d, out = tempfile.mkdtemp(), tempfile.mkdtemp()
        have = {k for _a, k, _s in refs.load_manifest(REFS)}
        self.assertLessEqual(set(ENTRIES), have)
        replay.write_candidate(d, REFS, ENTRIES)
        picks = replay.choose(verify.build(candidate.load(d), REFS, refs.label(REFS), {}, {}, FIXTURES, emit=lambda s: None))[0]
        with open(os.path.join(d, "picks.json"), "w") as f:
            json.dump(picks, f)
        _v, items, summary = verify.run_verify(config.load(), candidate.load(d), REFS, out, fixtures=FIXTURES,
                                               emit=lambda s: None, relabel_seed="held")
        self.assertEqual({it["entry"] for it in items if not it["canary"] and it["klass"] != "FAIL"}, set(ENTRIES))
        rl = summary["relabel"]
        self.assertEqual((rl["entries"], rl["not_asked"]), (len(ENTRIES), []))
        self.assertEqual({x.split("/")[1] for x in rl["failed"]}, set(ENTRIES))
        self.assertEqual(len(rl["failed"]), rl["rows"])
        self.assertFalse(summary["passed"])


class Measured(unittest.TestCase):
    # the ties 0 - 1, 2 - 1, 2 - 3; node i becomes PERM[i], and the new file has the old rows 2, 0, 1
    PERM = [2, 0, 3, 1]
    WAY = renamed.Renaming(PERM, [2, 0, 1], [(0, 1), (2, 1), (2, 3)], False)

    def of(self, kind, vals, mode="values"):
        got = renamed.of(kind, refs.mode_values(vals, mode), mode, self.WAY)
        return got if got is None else sized.unflatten(got, "values")

    def test_an_answer_after_the_renaming(self):
        self.assertEqual(self.of("node", [10.0, 11.0, 12.0, 13.0]), [11.0, 13.0, 10.0, 12.0])
        self.assertEqual(self.of("node", [(1.0, 10.0), (1.0, 11.0), (1.0, 12.0), (1.0, 13.0)])[0], (1.0, 11.0))
        self.assertEqual(self.of("node", [0.0, 0.0, 1.0, 1.0], "partition"), [0.0, 1.0, 0.0, 1.0])
        self.assertEqual(self.of("nodes", [0.0, 3.0]), [1.0, 2.0])
        self.assertEqual(self.of("line", [5.0, 6.0, 7.0]), [7.0, 5.0, 6.0])
        # the simple ties by their ends: 01, 12, 23 are the new 02, 03, 13
        self.assertEqual(self.of("tie", [5.0, 6.0, 7.0]), [5.0, 6.0, 7.0])
        self.assertEqual(self.of("ends", [(0.0, 1.0, 5.0), (1.0, 2.0, 6.0), (2.0, 3.0, 7.0)]),
                         [(0.0, 2.0, 5.0), (0.0, 3.0, 6.0), (1.0, 3.0, 7.0)])
        arcs, both = self.WAY._replace(directed=True), refs.mode_values([(0.0, 1.0), (2.0, 3.0)], "values")
        self.assertEqual([sized.unflatten(renamed.of(k, both, "values", arcs), "values") for k in ("ends", "couples")],
                         [[(2.0, 0.0), (3.0, 1.0)], [(0.0, 2.0), (1.0, 3.0)]])
        self.assertEqual(self.of("groups", [(0.0, 1.0), (2.0, 3.0)], "sets"), [(0.0, 2.0), (1.0, 3.0)])

    def test_a_cycle_keeps_its_order_after_the_renaming(self):
        """0 - 1 - 2 - 3 - 0 becomes 2 - 0 - 3 - 1 - 2: not the cycle through the same nodes in the order of their numbers."""
        ring = [(0, 1), (1, 2), (2, 3), (3, 0)]
        for directed, due, other in ((True, (0.0, 3.0, 1.0, 2.0), (0.0, 2.0, 1.0, 3.0)), (False, (0.0, 2.0, 1.0, 3.0), (0.0, 1.0, 2.0, 3.0))):
            way = renamed.Renaming(self.PERM, [0, 1, 2, 3], ring, directed)
            got = renamed.of("groups", refs.mode_values([(0.0, 1.0, 2.0, 3.0)], "cycles", directed), "cycles", way)
            self.assertEqual(got, refs.mode_values([due], "cycles", directed))
            self.assertEqual(got, refs.received(refs.flatten([due[2:] + due[:2]]), "cycles", directed))
            self.assertNotEqual(got, refs.mode_values([other], "cycles", directed))
        m = [[float(4 * i + j) for j in range(4)] for i in range(4)]
        new = self.of("matrix", [tuple(r) for r in m])
        flat = self.of("pair", [x for r in m for x in r])
        for i in range(4):
            for j in range(4):
                self.assertEqual((new[self.PERM[i]][self.PERM[j]], flat[4 * self.PERM[i] + self.PERM[j]]), (m[i][j], m[i][j]))
        self.assertEqual(self.of("graph", [4.0]), [4.0])

    def test_an_answer_of_another_shape_is_not_renamed(self):
        for kind, vals in (("node", [1.0, 2.0]), ("matrix", [1.0] * 4), ("pair", [1.0] * 4), ("line", [1.0, 2.0]), ("tie", [1.0] * 4),
                           ("nodes", [0.5]), ("nodes", [9.0]), ("ends", [1.0, 2.0]), ("groups", [(0.0, 9.0), (1.0, 2.0)])):
            self.assertIsNone(self.of(kind, vals), kind)

    def test_every_kind_of_the_list_is_known(self):
        kinds = verify.load_relabel()["kinds"]
        self.assertLessEqual(set(kinds.values()), set(renamed.KINDS))
        self.assertLessEqual(set(kinds), {k for _a, k, _s in refs.load_manifest(REFS)})


class TextsAlone(unittest.TestCase):
    """What an entry is asked of is in its text: the texts send nobody to a program, and they go into the reference pack."""

    def test_no_text_names_a_file_and_the_pack_holds_the_texts(self):
        import glob
        import re
        import sys
        import tomllib
        named = re.compile(r"derived/|harness/|runner/|scripts/|[A-Za-z_]\.(py|R|yaml|toml|tsv)\b")
        texts = {}
        for path in sorted(glob.glob(os.path.join(REFS, "statements", "*.toml"))):
            texts.update(tomllib.load(open(path, "rb")))
        self.assertGreater(len(texts), 1500)
        bad = [f"{k}.{f}" for k, e in texts.items() for f, x in e.items() if isinstance(x, str) and named.search(x)]
        self.assertEqual(bad, [], "a text names a file, and the rule it stands for is not written out")
        self.assertTrue(named.search("as derived/nx_shims.py makes it") and named.search("see flow_check.py"))      # the planted fault
        if os.path.exists(os.path.join(config.REPO, "scripts", "refpack.py")):       # the checkout; the runner archive has not got it
            sys.path.insert(0, os.path.join(config.REPO, "scripts"))
            import refpack
            self.assertIn("statements", refpack.pack_dirs("2026.12.6"))
            self.assertNotIn("statements", refpack.pack_dirs("2026.12.5"))          # the published packs keep their bytes
        with open(os.path.join(config.REPO, "runner", "JUDGE_YOUR_LIBRARY.md")) as f:
            guide = f.read()
        self.assertIn("`statements/`", guide)
        self.assertIn("harness/derived/", guide)


if __name__ == "__main__":
    unittest.main()
