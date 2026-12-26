"""The replay candidate's faults: the protocol faults of runner/adapters/fault_proxy.py added for it,
the raw faults of runner/adapters/replay.py, and the planted values of runner/replay.py."""
import json
import os
import tempfile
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


class Unanswerable(unittest.TestCase):
    """The rows without an answer are held by name (runner/unanswerable.tsv), not by their number."""
    ROWS = {"g/e0/t": "no_golden", "g/e1/t": "value"}
    WHY = "a reason of more than five words"

    def _run(self, rows, listed, why=WHY):
        import os
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "unanswerable.json"), "w") as f:
                json.dump([{"id": i, "kind": k, "reason": f"because {i}"} for i, k in rows.items()], f)
            with open(os.path.join(d, "list.tsv"), "w") as f:
                f.write("# note\nrow\tkind\treason\n" + "".join(f"{i}\t{k}\t{why}\n" for i, k in listed))
            out = []
            return replay.unanswerable(d, os.path.join(d, "list.tsv"), emit=out.append), "\n".join(out)

    def test_each_row_is_printed_and_its_line_holds_it(self):
        rc, out = self._run(self.ROWS, self.ROWS.items())
        self.assertEqual(rc, 0, out)
        for i in self.ROWS:
            self.assertIn(i, out)

    def test_another_row_in_the_place_of_a_listed_one_fails(self):
        """The count stays the same: a number would not see it."""
        rc, out = self._run({"g/e0/t": "no_golden", "g/new/t": "value"}, self.ROWS.items())
        self.assertEqual(rc, 1)
        self.assertIn("FAIL unanswerable: g/new/t (value): because g/new/t", out)
        self.assertIn("FAIL unanswerable: g/e1/t: has an answer by now", out)

    def test_what_a_line_may_not_be(self):
        for rows, listed, why in (({**self.ROWS, "g/e1/t": "shape"}, self.ROWS.items(), self.WHY),       # it fails in another way
                                  (self.ROWS, [*self.ROWS.items(), ("g/e1/t", "value")], self.WHY), (self.ROWS, self.ROWS.items(), "open")):
            with self.subTest(rows=rows, why=why):
                self.assertEqual(self._run(rows, listed, why)[0], 1)

    def test_an_object_entry_is_counted_and_not_listed(self):
        rc, out = self._run({"g/o/t": "object"}, [])
        self.assertEqual(rc, 0)
        self.assertIn("not listed: object 1", out)

    def test_the_committed_list_reads(self):
        self.assertTrue(all(len(w.split()) >= 5 for _r, _k, w in replay.load_list(replay.LIST)))


class Shards(unittest.TestCase):
    HARNESS = os.path.join(replay.REPO, "harness")

    def test_every_network_is_in_one_shard_and_nothing_else_is(self):
        """The folder of the networks holds other files (LICENCES.txt): a list of its names asked for a network
        of that name."""
        names = refs.fixture_names(self.HARNESS)
        got = [x for k in range(4) for x in replay.shard_fixtures(self.HARNESS, f"{k}/4")]
        self.assertEqual((sorted(got), len(set(got))), (names, len(got)))
        self.assertTrue({"karate", "pair"} <= set(names))
        self.assertGreater(len(set(os.listdir(os.path.join(self.HARNESS, "fixtures"))) - set(names)), 0)
        with tempfile.TemporaryDirectory() as d:
            for x in ("a", "b", "empty"):
                os.makedirs(os.path.join(d, "fixtures", x))
            for x in ("a/meta.json", "b/meta.json", "NOTES.txt"):
                open(os.path.join(d, "fixtures", x), "w").close()
            self.assertEqual(refs.fixture_names(d), ["a", "b"])
            for bad in ("2/2", "1", "a/b", "-1/2", "2/3"):
                with self.assertRaises(ValueError):
                    replay.shard_fixtures(d, bad)


class Coverage(unittest.TestCase):
    def cover(self, rows):
        with tempfile.TemporaryDirectory() as d:
            info = {f"{g}/e/{o}": ["scalar", "exact"] for g in ("a", "b") for o in ("x", "y")}
            for name, obj in (("rowinfo.json", info), ("unanswerable.json", [{"id": "b/e/y", "reason": "none"}])):
                with open(os.path.join(d, name), "w") as f:
                    json.dump(obj, f)
            if rows is not None:
                with open(os.path.join(d, "rows.jsonl"), "w") as f:
                    f.writelines(json.dumps({"id": i, "klass": k, "canary": False, "class": "match", "outcome": "o",
                                             "detail": ""}) + "\n" for i, k in rows.items())
            out = []
            return replay.coverage(d, [d], emit=out.append), "\n".join(out)

    def test_every_planned_row_is_judged(self):
        good = {"a/e/x": "pass", "a/e/y": "pass", "b/e/x": "pass", "b/e/y": "fail"}
        self.assertEqual(self.cover(good)[0], 0)
        for change, said in ((lambda r: r.update({"b/e/x": "fail"}), "FAIL b/e/x"),
                             (lambda r: r.pop("a/e/y"), "judged 3"),
                             (lambda r: (r.pop("b/e/x"), r.pop("b/e/y")), "not run: b")):
            rows = dict(good)
            change(rows)
            code, text = self.cover(rows)
            self.assertEqual((code, said in text, "coverage fails" in text), (1, True, True), text)
        code, text = self.cover(None)
        self.assertEqual((code, "verify did not finish" in text), (1, True))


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

    def test_the_reason_of_each_line_is_worked_out_again(self):
        """The two calculations that a line names say of its network and entry what the line says: more than one vector."""
        import glob
        import os

        import yaml

        from runner import eigen_space, hits_spectrum
        man = {}
        for p in glob.glob(os.path.join(replay.REPO, "harness", "manifest", "*.yaml")):
            with open(p) as f:
                man.update(yaml.load(f, Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader)) or {})
        fixture = lambda g: os.path.join(replay.REPO, "harness", "fixtures", g)
        repeated = {"singular value": lambda g, params: hits_spectrum.fixture_spectrum(fixture(g), params).multiplicity > 1,
                    "eigenvalue": lambda g, params: eigen_space.not_unique(params, fixture(g)) is not None}
        rows = replay.load_list(replay.LIST)
        self.assertGreater(len(rows), 40)
        for row, _kind, why in rows:
            g, e, _tool = row.split("/")
            what = next((k for k in repeated if f"the leading {k} is repeated" in why), None)
            with self.subTest(row):
                self.assertIsNotNone(what, "a reason that nothing here works out: add its calculation")
                self.assertTrue(repeated[what](g, man[e]["params"]))
        for what, g, e in (("singular value", "karate", "nxp_hits"), ("eigenvalue", "karate", "nxp_eigenvector")):     # planted: one vector
            self.assertFalse(repeated[what](g, man[e]["params"]), what)
