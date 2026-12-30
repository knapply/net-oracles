"""No answer is an error of the runner: a cell that is no number, or an infinity, where a count, a node or the length of a
group is due is the candidate's wrong answer (audit of the lanes, December 2026: NaN where the number of pairs was due was
reported as `check_failed`, and a vector -inf, inf ended the whole run)."""
import json
import math
import unittest
from unittest import mock

from runner import cells, emit, objects, references as refs, verify
from runner.tests.test_guarded import settle
from runner.tests.test_objects import CASES, graph_of, lines_of_json, object_entries, _harness

NAN, INF = math.nan, math.inf
HEADS = ([], [NAN], [INF], [-INF], [-INF, INF], [-INF, NAN], [-INF, 1.0, INF], [-INF, 2.0, 1.0, NAN, 1.0, INF],
         [-INF, 1.0, 2.0, 0.0, INF])
CELLS = (NAN, INF, -INF, cells.NA, 1e300, -1.0, 0.5)
PATH = {"st_mwm_pairs_valid": [2, 0, 1, 2, 3] * 3, "st_kfactor_edges_valid": [2, 0, 1, 2, 3, 4, 0, 1, 1, 2, 2, 3, 3, 0],
        "bmatching_valid": [2, 0, 1] * 3, "st_tsp_valid": [5, 0, 1, 2, 1, 0, 5, 1, 0, 1, 2, 1, 3, 0, 1, 2],
        "ap_nx_random_valid": [2, 0, 2, 0, 2, 2, 1, 0, 2, 1, 0],
        "rst_valid": None}


class Objects(unittest.TestCase):
    def told(self, spec, g, flat, what):
        """What the runner says of the object: its checks, or that the object cannot be read or decided."""
        try:
            return objects.judged_and_told(spec["object"], g, spec.get("params") or {}, flat)[0]
        except (objects.ObjectError, objects.NotDecided) as e:
            return str(e)
        except Exception as e:
            self.fail(f"{what}: {type(e).__name__}: {e}")

    def test_no_cell_breaks_a_check(self):
        common, entries, seen = _harness(), object_entries(), {}
        with open(CASES) as f:
            cases = json.load(f)["cases"]
        for c in cases:
            fx = common.load_fixture(c["fixture"])
            if seen.setdefault(c["entry"], 0) >= 2 or fx.n > 20 or not c["lines"]:
                continue
            seen[c["entry"]] += 1
            spec, g = entries[c["entry"]], graph_of(fx)
            flat = [float(x) for x in refs.mode_values(lines_of_json(c["lines"]), spec.get("compare", "values"))]
            for bad in HEADS + tuple(flat[:i] + [x] + flat[i + 1:] for i in range(min(len(flat), 8)) for x in CELLS):
                self.told(spec, g, list(bad), (c["entry"], c["fixture"], bad[:8]))
        self.assertGreater(len(seen), 25)

    def test_nor_one_of_a_counted_list(self):
        entries = object_entries()
        square = objects.Graph(4, False, [(0, 1, 1.0), (1, 2, 1.0), (2, 3, 1.0), (3, 0, 1.0)])
        for entry, right in PATH.items():
            flat = [float(x) for x in right] if right else [-INF, 55.0] + [3.0, 0.0, 1.0, 2.0] * 55
            for i in range(len(flat)):
                for x in CELLS:
                    self.told(entries[entry], square, flat[:i] + [x] + flat[i + 1:], (entry, i, x))

    def test_a_count_that_is_no_number_is_the_candidates(self):
        for x in (NAN, INF, cells.NA):
            got = settle("three_best_matchings", [x, 0.0, 1.0] + [2.0, 0.0, 1.0, 2.0, 3.0] * 2, [1.0] * 3)
            self.assertEqual((got.outcome, got.info["class"]), ("mismatch.shape", "mismatch.shape"), x)
            self.assertIn("preceded by how many", got.detail)


class Rules(unittest.TestCase):
    def test_a_vector_with_the_head_of_a_table_and_no_table(self):
        for v in HEADS:
            if v not in HEADS[7:]:                         # tables of two and of one row, whatever stands in them
                self.assertEqual(len(emit.unflatten(v)), len(v), v)
        self.assertEqual(emit.unflatten([-INF, 1.0, 2.0, 5.0, 6.0]), [(5.0, 6.0)])

    def test_no_vector_breaks_the_rule_of_a_row(self):
        """Every row of the manifest on one network, each settled with vectors that hold no numbers."""
        keys = {k: {"fn": k} for _a, k, s in refs.load_manifest(verify.DEFAULT_REFS) if s.get("compare") != "distribution"}
        cand = mock.Mock(verify_entries=keys, overlay=None, estimates={}, randomized_entries={}, pin=None)
        cand.expect_path = lambda name: "/nonexistent/" + name
        b = verify.build(cand, verify.DEFAULT_REFS, "pin", {}, {"id": "r"}, fixtures={"kite"})
        n = 0
        for row in b.spec["rows"]:
            m = dict(b.meta[row["id"]], established=None, only_bounds=False)
            ref = m["ref"]["value"] if "value" in m["ref"] else b.flats.get(m["ref"]["cell"])
            if ref is None or m.get("object"):
                continue
            m["graph"] = verify.graph_of(b, "kite")
            for ours in ([-INF, INF], [-INF, 2.0, 1.0, NAN, 1.0, INF], [NAN] * len(ref), [INF] * len(ref)):
                n += 1
                try:
                    raw, _why = verify.row_raw(m, ours, ref, row["tol"])
                    verify.settle(m, ours, ref, row["tol"], {"relation": verify.relation(m, ours, ref, raw), "values": ours}, None)
                except Exception as e:
                    self.fail(f"{row['id']} {ours[:6]}: {type(e).__name__}: {e}")
        self.assertGreater(n, 5000)

    def test_a_rule_that_breaks_ends_its_row_and_not_the_run(self):
        with mock.patch.object(verify, "settle", side_effect=ZeroDivisionError("planted")):
            got = settle("maximal_matching", [], [1.0, 1.0])
        self.assertEqual((got.outcome, got.klass), ("check_failed", "INFRA"))
        self.assertIn("ZeroDivisionError: planted", got.detail)


if __name__ == "__main__":
    unittest.main()
