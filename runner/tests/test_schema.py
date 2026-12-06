import copy
import json
import unittest

from runner import schema
from runner.schema import Outcome, Status


def good():
    return {
        "v": 1, "key": "a" * 64, "lane": "verify", "status": "ok", "detail": "",
        "subject": {"tool": "t", "version": "1", "adapter_rev": "x"},
        "graph": {"id": "g", "sha256": "b" * 64, "n": 3, "m": 2, "loaded_n": 3, "loaded_m": 2, "loaded_proof": "d"},
        "measure": {"entry": "degree", "fn": "degree", "settings": {}, "work": {}},
        "value": {"len": 3, "digest": "c" * 64, "summary": {"min": 1.0, "max": 2.0, "sum": 4.0, "nan": 0},
                  "blob": None},
        "ref": None,
        "timing": {"inner_s": [0.1], "outer_s": [0.11], "cpu_s": [0.1], "fetch_s": 0.001, "loops": 1,
                   "noop_s": None},
        "memory": {"base_kb": 1, "peak_kb": 2, "method": "proc_rss_sampled"},
        "host": {"machine": "m", "pool": "p", "cpus": 4, "calib": None},
        "run": {"id": "r", "commit": None, "started": "2026-12-05T00:00:00Z", "cache": "miss", "origin_run": None},
    }


class SchemaTests(unittest.TestCase):
    def test_good_record_roundtrips(self):
        rec = good()
        self.assertEqual(schema.validate_record(rec), [])
        back, errs = schema.parse_line(schema.record_line(rec))
        self.assertEqual(errs, [])
        self.assertEqual(back, rec)

    def test_status_and_outcome_enumerations(self):
        self.assertEqual([s.value for s in Status], [
            "missing_tool", "input_unavailable", "wrong_input", "garbage", "crash", "oom", "stalled",
            "timeout", "error", "unsupported", "ok"])
        for o in ("match", "documented", "undefined", "mismatch.value", "mismatch.shape", "mismatch.permuted",
                  "mismatch.swapped", "blocked:crash", "no_verdict:clock", "no_verdict:adapter_unproven",
                  "missing", "harness_hole", "cache_stale", "win"):
            self.assertTrue(schema.is_valid_outcome(o), o)
        for o in ("blocked:nonsense", "no_verdict:why", "mismatch", "ok"):
            self.assertFalse(schema.is_valid_outcome(o), o)
        with self.assertRaises(ValueError):
            schema.no_verdict("because")

    def test_classification(self):
        c = schema.classify
        self.assertEqual(c("match"), "pass")
        self.assertEqual(c("mismatch.value"), "FAIL")
        self.assertEqual(c("blocked:crash"), "FAIL")
        self.assertEqual(c("blocked:missing_tool"), "INFRA")
        self.assertEqual(c("blocked:input_unavailable"), "INFRA")
        self.assertEqual(c("cache_stale"), "INFRA")
        self.assertEqual(c("blocked:unsupported"), "FAIL")
        self.assertEqual(c("blocked:unsupported", allow_unsupported=True), "pass")
        self.assertEqual(c("missing"), "FAIL")

    def test_each_defect_is_reported(self):
        defects = [
            lambda r: r.update(v=2), lambda r: r.update(status="fine"), lambda r: r.update(lane="x"),
            lambda r: r.update(key="short"), lambda r: r.update(detail="x" * 301),
            lambda r: r.pop("host"), lambda r: r.update(extra=1),
            lambda r: r["graph"].update(n="3"), lambda r: r["timing"].update(inner_s="x"),
            lambda r: r["run"].update(cache="maybe"), lambda r: r.update(log_tail=["x"]),   # ok + log_tail
            lambda r: r.update(value=None),                                                   # ok needs value
        ]
        for i, d in enumerate(defects):
            r = good()
            d(r)
            self.assertTrue(schema.validate_record(r), f"defect {i} not reported")

    def test_log_tail_allowed_when_not_ok(self):
        r = good()
        r.update(status="crash", value=None, timing=None, log_tail=["boom"] * 40)
        self.assertEqual(schema.validate_record(r), [])
        r["log_tail"] = ["x"] * 41
        self.assertTrue(schema.validate_record(r))

    def test_bad_lines_are_reported_not_fatal(self):
        import os, tempfile
        d = tempfile.mkdtemp()
        p = os.path.join(d, "r.jsonl")
        with open(p, "w") as f:
            f.write(schema.record_line(good()) + "\n")
            f.write("not json\n")
            f.write(json.dumps({"v": 1}) + "\n")
            f.write(schema.record_line(good()) + "\n")
        recs, problems = schema.read_records(p)
        self.assertEqual(len(recs), 2)
        self.assertEqual([i for i, _ in problems], [2, 3])

    def test_nan_cannot_enter_a_record(self):
        r = good()
        r["value"]["summary"]["min"] = float("nan")
        with self.assertRaises(ValueError):
            schema.record_line(r)

    def test_values_digest_is_stable(self):
        self.assertEqual(schema.values_digest([1, 2.0]), schema.values_digest([1.0, 2]))
        self.assertNotEqual(schema.values_digest([1, 2]), schema.values_digest([2, 1]))


if __name__ == "__main__":
    unittest.main()
