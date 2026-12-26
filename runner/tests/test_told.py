"""What a candidate is told of a graph (runner/run.py load_request, call_request) and what the renamed questions of the
verify lane ask again (run_relabel, runner/catalog/renaming.tsv): the replay candidate, which computes nothing and looks
every answer up by the content of the public file, agrees on every row and fails each measure once it is asked again."""
import json
import os
import sys
import tempfile
import unittest
from types import SimpleNamespace

from runner import candidate, config, references as refs, renamed, replay, run, sized, verify

REFS = os.path.join(config.REPO, "harness")
sys.path.insert(0, os.path.join(config.REPO, "scripts"))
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

    def test_a_kind_holds_on_every_network_and_is_seen_on_one(self):
        import renaming
        self.assertEqual(renaming.kind_of([{"node"}, {"node", "graph"}]), "node")
        self.assertEqual(renaming.kind_of([{"node"}, set()]), None)                     # a tie settled by number
        self.assertEqual(renaming.kind_of([{"node", "graph"}, {"graph"}]), "graph")
        self.assertEqual(renaming.kind_of([set(renamed.KINDS)] * 2), None)              # no value anywhere says nothing
        self.assertEqual(renaming.kind_of([]), None)

    def test_a_vector_that_follows_and_one_that_does_not(self):
        import renaming
        tol = {"abs": 0.0, "rel": 0.0}
        self.assertEqual(renaming.follows([1.5, 2.5, 3.5, 4.5], [2.5, 4.5, 1.5, 3.5], "values", tol, self.WAY), {"node"})
        self.assertEqual(renaming.follows([1.5, 2.5, 3.5, 4.5], [1.5, 2.5, 3.5, 4.5], "values", tol, self.WAY), {"graph"})
        self.assertEqual(renaming.follows([4.5], [5.5], "values", tol, self.WAY), set())


if __name__ == "__main__":
    unittest.main()
