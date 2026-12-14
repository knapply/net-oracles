"""The replay candidate's faults: the protocol faults of runner/adapters/fault_proxy.py added for it,
the raw faults of runner/adapters/replay.py, and the planted values of runner/replay.py."""
import json
import unittest

from runner import references as refs, replay
from runner.adapters import fault_proxy, replay as replay_adapter


def _t(fault, req, resp):
    out = fault_proxy.transform(fault, req, (json.dumps(resp) + "\n").encode())
    return json.loads(out)


class ProxyFaults(unittest.TestCase):
    def test_extra_appends_also_to_an_empty_vector(self):
        self.assertEqual(_t({"fault": "EXTRA"}, {"op": "fetch"}, {"ok": True, "len": 0, "values": []})["values"], [0.0])
        self.assertEqual(_t({"fault": "EXTRA", "value": 2}, {"op": "fetch"},
                            {"ok": True, "len": 1, "values": [1.0]})["len"], 2)

    def test_perm_swaps(self):
        r = _t({"fault": "PERM", "i": 0, "j": 2}, {"op": "fetch"}, {"ok": True, "len": 3, "values": [1, 2, 3]})
        self.assertEqual(r["values"], [3.0, 2.0, 1.0])

    def test_refuse_turns_a_call_into_unsupported(self):
        r = _t({"fault": "REFUSE"}, {"op": "call"}, {"ok": True, "inner_s": [0.1], "token": "t1"})
        self.assertEqual(r, {"ok": False, "unsupported": "planted refusal"})

    def test_edge_digest_differs(self):
        r = _t({"fault": "P5E"}, {"op": "load"}, {"ok": True, "loaded_n": 3, "loaded_m": 2,
                                                   "degree_digest": "ab", "edge_digest": "0123"})
        self.assertEqual((r["edge_digest"], r["degree_digest"], r["loaded_n"]), ("1123", "ab", 3))


class RawFaults(unittest.TestCase):
    def test_equivalent_relabelling_is_the_same_partition(self):
        lines = [3.0, 3.0, 7.0, float("nan"), 1.0, 7.0]
        new = replay_adapter.raw_fault({"kind": "RELABEL_EQ"}, lines, "partition")
        self.assertNotEqual(new[:3], lines[:3])
        a, b = refs.mode_values(lines, "partition"), refs.mode_values(new, "partition")
        self.assertEqual(len(a), len(b))
        self.assertTrue(all(x == y or (x != x and y != y) for x, y in zip(a, b)))

    def test_merge_is_another_partition(self):
        lines = [3.0, 3.0, 7.0, 1.0]
        new = replay_adapter.raw_fault({"kind": "RELABEL_BAD", "a": 3.0, "b": 7.0}, lines, "partition")
        self.assertNotEqual(refs.mode_values(new, "partition"), refs.mode_values(lines, "partition"))

    def test_permuted_sets_are_the_same_sets(self):
        lines = [(1.0, 2.0), (3.0,), (0.0, 4.0, 5.0)]
        new = replay_adapter.raw_fault({"kind": "PERM_RAW", "i": 0, "j": 2}, lines, "sets")
        self.assertEqual(refs.mode_values(new, "sets"), refs.mode_values(lines, "sets"))


class Planted(unittest.TestCase):
    def test_just_outside_and_just_inside(self):
        for tol in ({"abs": 0, "rel": 1e-9}, {"abs": 1e-6, "rel": 0}, {"abs": 1e-6, "rel": 1e-6}, {"abs": 0, "rel": 0}):
            for b in (0.0, 1.0, -3.5, 1e6):
                out = replay.moved(b, tol, 1.25, None)
                if out is not None:
                    self.assertFalse(replay._within(out, b, tol), (b, tol))
                inside = replay.moved(b, tol, 0.5, None)
                if tol["abs"] or (tol["rel"] and b != 0):
                    self.assertTrue(inside is not None and replay._within(inside, b, tol) and inside != b, (b, tol))

    def test_value_positions_skip_group_lengths(self):
        flat = refs.flatten([(1.0, 2.0), (), (3.0,)])
        self.assertEqual([flat[i] for i in replay.value_positions(flat)], [1.0, 2.0, 3.0])


if __name__ == "__main__":
    unittest.main()


class Ceiling(unittest.TestCase):
    def _run(self, n_rows, pin):
        import os
        import tempfile
        d = tempfile.mkdtemp()
        with open(os.path.join(d, "unanswerable.json"), "w") as f:
            json.dump([{"id": f"g/e{i}/t", "kind": "no_golden", "reason": "r"} for i in range(n_rows)], f)
        with open(os.path.join(d, "pin.toml"), "w") as f:
            f.write(f"unanswerable_rows = {pin}\n")
        out = []
        return replay.ceiling(d, os.path.join(d, "pin.toml"), emit=out.append), out

    def test_a_rise_fails(self):
        rc, out = self._run(3, 2)
        self.assertEqual(rc, 1)
        self.assertTrue(any(x.startswith("FAIL ceiling: unanswerable rows rose to 3") for x in out), out)

    def test_a_fall_asks_for_the_pin_to_follow(self):
        rc, out = self._run(1, 2)
        self.assertEqual(rc, 1)
        self.assertTrue(any("fell to 1" in x for x in out), out)

    def test_the_pinned_count_passes(self):
        self.assertEqual(self._run(2, 2)[0], 0)


class Choose(unittest.TestCase):
    """prepare's pick per cell (replay.choose) on a cell of three rows."""

    def _b(self, golden, decls):
        from types import SimpleNamespace
        rows, meta, flats, recs = [], {}, {}, {}
        for tool, decl in decls.items():
            rid = f"g/e/{tool}"
            rows.append({"id": rid, "tol": {"abs": 0.0, "rel": 0.0}})
            has = tool in golden
            rk = f"ref-{tool}"
            if has:
                flats[rk] = golden[tool]
                recs[rk] = {"subject": {"tool": tool}, "measure": {"entry": "e", "settings": {"lines": None}}}
            meta[rid] = {"fixture": "g", "entry": "e", "oracle": tool, "decl": decl, "has_golden": has,
                         "ref": {"cell": rk}, "special": None, "mode": "sets"}
        return SimpleNamespace(spec={"rows": rows, "graphs": {"g": {"n": 5}}}, meta=meta, flats=flats, refs=recs)

    def test_an_empty_answer_does_not_hide_a_missing_golden(self):
        # igraph's empty set of cliques equals the empty vector a missing golden reads as: the
        # oracle with no golden is still blocked by verify (input_unavailable), so it is listed
        _picks, _info, bad, _ = replay.choose(self._b({"igraph": []}, {"igraph": None, "networkx": None}))
        self.assertEqual([(x["id"], x["kind"]) for x in bad], [("g/e/networkx", "no_golden")])

    def test_a_cell_without_goldens_answers_the_refusal(self):
        # the declared rows pass on the refusal; the undeclared one has no reference and is listed
        picks, _info, bad, _ = replay.choose(self._b({}, {"definition": "undefined", "stats": None}))
        self.assertEqual(picks["g/e"], {"nan": True})
        self.assertEqual([(x["id"], x["kind"]) for x in bad], [("g/e/stats", "no_reference")])

    def test_a_value_inside_the_tolerance_is_drift_on_a_long_pin(self):
        # a declared row whose vector is pinned by its digest (verify.pin_is_long) fails on any change
        meta = {"mode": "values", "special": None}
        row = {"tol": {"abs": 1e-9, "rel": 0.0}}
        short, long_ = [0.5] * 10, [0.5] * 5000
        self.assertEqual(replay.fault_options("IN", meta, row, short, short, None, True)[1], "pass")
        self.assertEqual(replay.fault_options("IN", meta, row, long_, long_, None, True)[1], "fail")
        self.assertEqual(replay.fault_options("IN", meta, row, long_, long_, None, False)[1], "pass")
