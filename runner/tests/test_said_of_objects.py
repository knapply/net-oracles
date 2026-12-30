"""What the detail of a passed object row says it was held to, the rows of an object whose cases use no network, and what
the report offers for an estimate that failed the noise of its own draws."""
import os
import unittest
import unittest.mock
from types import SimpleNamespace

from runner import config, objects, readings, references as refs, schema, verify

REFS = os.path.join(config.REPO, "harness")
SPECS = {k: s for _a, k, s in refs.load_manifest(REFS)}


def told(entry, g, lines):
    flat = refs.mode_values(lines, "values")
    checks, only, said = objects.judged_and_told(SPECS[entry]["object"], g, SPECS[entry].get("params") or {}, flat)
    return all(x == 1.0 for ln in checks for x in objects.group(ln)), only, said


class Bounds(unittest.TestCase):
    def test_a_check_by_a_bound_says_so_with_its_numbers(self):
        star = objects.Graph(6, False, [(0, i, 1.0) for i in range(1, 6)], False)
        pairs = [(0.0, 1.0), (2.0,), (3.0,), (4.0,), (5.0,)]
        for chosen in ((1.0, 2.0, 3.0, 4.0, 5.0), (1.0, 2.0, 3.0)):          # the second is one that no run leaves, within the bound
            ok, _only, said = told("ap_clique_removal_valid", star, [chosen, *pairs])
            self.assertTrue(ok)
            self.assertIn(f"held to a bound: {len(chosen)} independent nodes, where the procedure leaves 3 at least", said)
        self.assertEqual(told("ap_clique_removal_valid", star, [(1.0,), *pairs])[0::2], (False, ""))
        path = objects.Graph(4, False, [(0, 1, 1.0), (1, 2, 1.0), (2, 3, 1.0)], False)
        ok, _only, said = told("gt_match_valid", path, [2.0, 0.0, 2.0, 1.0, 1.0])
        self.assertTrue(ok)
        self.assertIn("weighs 1, and half of the first one's 2 is due", said)
        two = objects.Graph(6, False, [(0, 1, 1.0), (1, 2, 1.0), (0, 2, 1.0), (3, 4, 1.0), (4, 5, 1.0), (3, 5, 1.0), (2, 3, 1.0)], False)
        from runner import layers
        lab = [0.0, 0.0, 0.0, 1.0, 1.0, 1.0]
        ok, only, said = told("infomap_codelength_of_partition", two, [layers.map_equation_of(objects.walk_flow(two), lab), *lab])
        self.assertEqual((ok, only), (True, ""))
        self.assertIn("not that no partition is shorter", said)


class NoNetwork(unittest.TestCase):
    """The cases of gen_havel_hakimi are fixed; its reference stands on one network."""

    def settled(self, lines):
        spec = SPECS["gen_havel_hakimi"]
        spec = dict(spec, params=dict(spec["params"], cases=[[1, 1], [2, 2, 2]]))
        flat = refs.mode_values(lines, "values")
        rec = lambda v: {"status": "ok", "value": v}
        r = SimpleNamespace(id="r", outcome=verify.Outcome.match, detail="", canary=False, info={}, klass="pass")
        m = {"fixture": "g", "entry": "gen_havel_hakimi", "oracle": "definition", "object": spec["object"], "params": spec["params"], "decl": "undefined",
             "mode": "values", "special": None, "waiver": None, "pin_id": "r"}
        b = SimpleNamespace(meta={"r": m}, object_answers={}, object_graphs={"g": objects.Graph(3, False, [(0, 1, 1.0)], False)}, first_look=True)
        with unittest.mock.patch.object(verify.judgemod, "_values", lambda x, _blobs: x["value"]):
            verify.settle_rows([r], SimpleNamespace(judgements=[SimpleNamespace(id="r", subject="s", ref={"value": []}, tol={"abs": 0, "rel": 0})]),
                               {"s": rec(flat)}, {}, b)
        return r

    def test_a_right_realization_needs_no_pin_and_a_wrong_one_is_wrong(self):
        right = [(2.0, 1.0), (0.0, 1.0), (3.0, 3.0), (0.0, 1.0), (1.0, 2.0), (0.0, 2.0)]
        got = self.settled(right)
        self.assertEqual((got.outcome, got.info["class"]), (schema.Outcome.undefined, "undefined"), got.detail)
        got = self.settled([*right[:-1], (0.0, 1.0)])
        self.assertEqual(got.outcome, schema.Outcome.mismatch_value)


class Hint(unittest.TestCase):
    def explained(self, draws):
        """The readings offered for a value 0.01 off, wrong at its row's bound 1e-3 and within the entry's 0.018."""
        ref = refs.mode_values(refs.parse_golden(refs.golden_path(REFS, "definition", "karate", "rw_end")), "values")
        ours = [x + 0.01 * (-1) ** i for i, x in enumerate(ref)]
        items = [{"id": f"karate/rw_end/{o}", "canary": False, "outcome": "mismatch.value", "special": None, "ours_full": ours, "ref_full": ref,
                  "fixture": "karate", "entry": "rw_end", "oracle": o} for o in ("definition",)]
        b = SimpleNamespace(catalog=verify.corpus(REFS), manifest=[], meta={it["id"]: {"mode": "values", "estimate": draws} for it in items},
                            spec={"rows": [{"id": it["id"], "tol": {"abs": 0.018, "rel": 0.0}} for it in items]})
        return [label for x in readings.explain(items, b, REFS)[0].values() for label, _r in x]

    def test_no_source_that_the_answer_was_just_held_to_is_offered(self):
        self.assertEqual(self.explained({"draws": 20000}), [])
        self.assertNotIn("definition", self.explained(None))


class WhoseFault(unittest.TestCase):
    """Two answers of NetworkX that its own validity entries refuse, settled here without the runner's checks."""

    def edges(self, fixture):
        import csv
        with open(os.path.join(REFS, "fixtures", fixture, "edges.csv"), newline="") as f:
            return [(int(r["from"]), int(r["to"]), float(r.get("weight") or 1)) for r in csv.DictReader(f)]

    def test_the_bisection_of_real_weights_und_is_improved_by_one_exchange(self):
        lab = [int(x) for x in refs.parse_golden(refs.golden_path(REFS, "networkx", "real_weights_und", "nx_kernighan_lin"))]
        ties = {(min(a, c), max(a, c)): w for a, c, w in self.edges("real_weights_und") if a != c}
        cut = lambda x: sum(w for (a, c), w in ties.items() if x[a] != x[c])  # noqa: E731
        other = list(lab)
        other[19], other[41] = lab[41], lab[19]
        self.assertNotEqual(lab[19], lab[41])
        self.assertAlmostEqual(cut(lab) - cut(other), 0.751964, places=6)

    def test_the_order_given_outside_tournaments_is_no_path(self):
        order = [int(x) for x in refs.parse_golden(refs.golden_path(REFS, "networkx", "repeated_arc_dir", "st_hampath"))]
        arcs = {(a, c) for a, c, _w in self.edges("repeated_arc_dir")}
        self.assertTrue(any(step not in arcs for step in zip(order, order[1:])))



if __name__ == "__main__":
    unittest.main()
