"""The renamed-input probe on object entries (runner/verify.py run_relabel, runner/catalog/relabel.toml): what the runner's
checks find of a tool's right answer does not change with the numbering of the nodes, so the reference of the
fixture judges the answer on the renamed graph."""
import importlib.util
import os
import random
import unittest
from types import SimpleNamespace

from runner import cells, judge, objects, references as refs, verify
from runner.tests.test_objects import HARNESS, _harness, object_entries

HAVE, IGRAPH = (importlib.util.find_spec(x) is not None for x in ("networkx", "igraph"))
IGRAPH_ENTRIES = ("gt_fas_valid", "gt_fas_eades_valid", "gt_fas_eades_bound", "gt_fvs_valid", "leiden_connected",
                  "leiden_connected_cpm", "spinglass_energy_of_partition", "classical_mds_points")


@unittest.skipUnless(HAVE, "networkx not installed")
class RenamedObjects(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from runner.tests import object_cases
        cls.tool = dict.fromkeys(object_cases.NX_ENTRIES + object_cases.NX_ANSWERS, object_cases.nx_object)
        if IGRAPH:
            cls.tool.update(dict.fromkeys(IGRAPH_ENTRIES, object_cases.ig_object))
        cls.common = _harness()
        cls.entries = object_entries()
        cls.rules = verify.load_relabel()

    def reference(self, entry, fixture):
        for tool in self.entries[entry]["oracles"]:
            path = os.path.join(HARNESS, "golden", tool, fixture, entry + ".csv")
            if os.path.exists(path):
                return refs.mode_values(refs.parse_golden(path), "values")
        return None

    def test_the_reference_of_a_fixture_judges_the_answer_on_the_renamed_graph(self):
        rng, asked, wrong = random.Random(11), 0, []
        for fixture in ("complete5_dir", "cycle7_dir", "florentine", "karate", "kite", "multi_loops_dir", "multi_loops_und",
                        "path10", "star8", "two_triangles_isolate", "weighted_dir"):
            fx = self.common.load_fixture(fixture)
            perm = list(range(fx.n))
            rng.shuffle(perm)
            new = SimpleNamespace(name=fixture + "~renamed", n=fx.n, directed=fx.directed, weighted=fx.weighted, tags=fx.tags,
                                  src=[perm[a] for a in fx.src], tgt=[perm[a] for a in fx.tgt], weights=fx.weights)
            simple = {(min(a, c), max(a, c)) for a, c in zip(fx.src, fx.tgt) if a != c}
            for entry, answer in self.tool.items():
                spec = self.entries[entry]
                if spec["applies_to"] == ("undirected" if fx.directed else "directed"):
                    continue
                check = spec["object"]["check"]
                ref = self.reference(entry, fixture)
                own = os.path.join(HARNESS, "golden", "pyigraph", fixture, entry + ".csv")
                if check in self.rules["excluded_checks"] or ref is None or (entry in IGRAPH_ENTRIES and not os.path.exists(own)):
                    continue
                lines = answer(entry, new)
                if lines is None:
                    continue
                lines = [tuple(cells.NA if x is None else x for x in ln) if isinstance(ln, tuple) else ln for ln in lines]
                if check in self.rules["edge_group_checks"]:
                    ref = verify.renamed_edge_groups(ref, simple, perm)
                found = refs.mode_values(objects.of_fixture(spec, new, lines), "values")
                asked += 1
                if not judge._same(found, ref, {"abs": 1e-9, "rel": 1e-9}):
                    wrong.append((entry, fixture, found[:8], ref[:8]))
        self.assertEqual(wrong, [])
        self.assertGreater(asked, 150)

    def test_the_groups_of_the_edges_follow_the_renaming(self):
        # 0 - 1 - 2 and the triangle 2, 3, 4: groups 0, 1 and three times 2; node i becomes 4 - i
        edges = {(0, 1), (1, 2), (2, 3), (2, 4), (3, 4)}
        self.assertEqual(verify.renamed_edge_groups([0.0, 1.0, 2.0, 2.0, 2.0], edges, [4, 3, 2, 1, 0]),
                         [0.0, 0.0, 0.0, 1.0, 2.0])

    def test_every_object_check_is_asked_again_or_left_out_by_name(self):
        checks = {spec["object"]["check"] for spec in self.entries.values()}
        self.assertLessEqual(self.rules["excluded_checks"] | self.rules["edge_group_checks"], checks)

        def kind(entry, cls=verify.OBJECT_CHECKED, **more):
            m = dict({"object": self.entries[entry]["object"], "params": {}, "special": None, "decl": None}, **more)
            return verify.relabel_kind(self.rules, SimpleNamespace(info={"class": cls}, canary=False), m,
                                       {"n": 5, "tags": []}, [1.0], [1.0], {"abs": 0, "rel": 0})
        for entry, spec in self.entries.items():
            due = None if spec["object"]["check"] in self.rules["excluded_checks"] else "object"
            self.assertEqual(kind(entry), due, entry)
        self.assertEqual(kind("mis_check", verify.VALID_ONLY), "object")
        for cls in ("mismatch.value", "undecided", "declined"):
            self.assertIsNone(kind("mis_check", cls), cls)
        self.assertIsNone(kind("mis_check", sized="mid"))
        self.assertIsNone(kind("mis_check", decl="differs"))


if __name__ == "__main__":
    unittest.main()
