import copy
import os
import shutil
import tempfile
import unittest

from runner import config, graphio, known, plan as pm, selftest


class PlanTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.cfg = config.load()
        self.host = pm.host_context(self.cfg)
        self.spec = selftest.base_spec(self.tmp)

    def cells(self, rows, spec=None):
        s = copy.deepcopy(spec or self.spec)
        s["rows"] = rows
        return pm.expand(s, self.host, candidate="e")

    def row(self, **kw):
        r = {"id": "r", "tool": "clean", "graph": "g6", "entry": "degree", "lane": "verify", "judge": "none"}
        r.update(kw)
        return r

    def test_key_changes_with_each_input(self):
        base = self.cells([self.row()]).cells[0].key
        self.assertEqual(base, self.cells([self.row()]).cells[0].key)
        self.assertNotEqual(base, self.cells([self.row(entry="degree_sq")]).cells[0].key)
        self.assertNotEqual(base, self.cells([self.row(settings={"a": 1})]).cells[0].key)
        self.assertNotEqual(base, self.cells([self.row(work={"threads": 2})]).cells[0].key)
        self.assertNotEqual(base, self.cells([self.row(lane="known")]).cells[0].key)
        s = copy.deepcopy(self.spec)
        s["tools"]["clean"]["version"] = "2"
        self.assertNotEqual(base, self.cells([self.row()], s).cells[0].key)
        s = copy.deepcopy(self.spec)
        s["graphs"]["g6"]["sha256"] = "0" * 64
        self.assertNotEqual(base, self.cells([self.row()], s).cells[0].key)
        s = copy.deepcopy(self.spec)
        s["tools"]["clean"]["options"] = {"fault": "P1"}
        self.assertNotEqual(base, self.cells([self.row()], s).cells[0].key)

    def test_key_ignores_limits_and_ids(self):
        a = self.cells([self.row()]).cells[0].key
        b = self.cells([self.row(id="other", limits={"wall_s": 1})]).cells[0].key
        self.assertEqual(a, b)

    def test_timing_lane_keys_include_the_machine(self):
        a = self.cells([self.row(lane="bench", work={"threads": 1})]).cells[0].key
        s = copy.deepcopy(self.spec)
        host = dict(self.host, pool="other")
        s["rows"] = [self.row(lane="bench", work={"threads": 1})]
        b = pm.expand(s, host, candidate="e").cells[0].key
        self.assertNotEqual(a, b)
        v1 = self.cells([self.row()]).cells[0].key
        s["rows"] = [self.row()]
        self.assertEqual(v1, pm.expand(s, host, candidate="e").cells[0].key)

    def test_graph_without_checksum_cannot_be_planned(self):
        s = copy.deepcopy(self.spec)
        del s["graphs"]["g6"]["sha256"]
        with self.assertRaises(pm.PlanError):
            self.cells([self.row()], s)

    def test_cells_are_unique_and_references_planned(self):
        plan = self.cells([self.row(id="a", ref={"tool": "clean", "entry": "degree"}),
                           self.row(id="b", ref={"tool": "clean", "entry": "degree"}, entry="degree_sq")])
        self.assertEqual(len(plan.cells), 2)       # subject a == its reference; b's subject and reference differ?
        self.assertEqual(plan.required, 2)

    def test_reference_is_a_cell_and_value_ref_is_not(self):
        plan = self.cells([self.row(ref={"tool": "clean", "entry": "degree_sq"})])
        self.assertEqual(len(plan.cells), 2)
        self.assertEqual({c.role for c in plan.cells}, {"subject", "reference"})
        plan = self.cells([self.row(judge="known", ref={"value": [2, 3, 3, 3, 2, 1]})])
        self.assertEqual(len(plan.cells), 1)
        self.assertEqual(plan.cells[0].ref["kind"], "known")

    def test_duplicate_row_ids_rejected(self):
        with self.assertRaises(pm.PlanError):
            self.cells([self.row(), self.row()])

    def test_adapter_key_follows_the_adapter_file(self):
        src = os.path.join(self.tmp, "m.py")
        with open(src, "w") as f:
            f.write("x = 1\n")
        t = {"name": "t", "file": src, "module": None}
        k1 = pm.adapter_key(t)
        with open(src, "a") as f:
            f.write("x = 2\n")
        self.assertNotEqual(k1, pm.adapter_key(t))

    def test_candidate_source_key_follows_the_tree(self):
        keys, (e0, e1, e2) = selftest.key_variants(self.tmp, self.cfg)
        self.assertEqual(len({e0, e1, e2}), 3)
        self.assertEqual(len({keys[k] for k in keys if k != "again"}), len(keys) - 1)

    def test_audit_sample_is_seeded(self):
        keys = [f"k{i}" for i in range(100)]
        a = pm.audit_sample(keys, "s", 0.02)
        self.assertEqual(len(a), 2)
        self.assertEqual(a, pm.audit_sample(list(reversed(keys)), "s", 0.02))
        self.assertNotEqual(a, pm.audit_sample(keys, "t", 0.02))
        self.assertEqual(len(pm.audit_sample(["a"], "s", 0.02)), 1)
        self.assertEqual(pm.audit_sample([], "s", 0.5), [])
        self.assertEqual(pm.audit_sample(keys, "s", 0), [])


class GraphIoTests(unittest.TestCase):
    def test_canonical_roundtrip_and_digest(self):
        d = tempfile.mkdtemp()
        p = os.path.join(d, "g")
        sha = graphio.write_canonical(p, [(2, 1), (0, 1)], weighted=False)
        self.assertEqual(sha, graphio.sha256_file(p))
        self.assertEqual(graphio.read_canonical(p), [(0, 1), (1, 2)])
        a = graphio.degree_digest([1, 2, 1])
        self.assertEqual(a, graphio.degree_digest([2, 1, 1]))
        self.assertEqual(a, known.digest_degrees([1, 2, 1]))      # one digest in the whole runner
        self.assertEqual(graphio.degree_sequence(3, [(0, 0), (0, 1)]), [3, 1, 0])
        shutil.rmtree(d)


if __name__ == "__main__":
    unittest.main()
