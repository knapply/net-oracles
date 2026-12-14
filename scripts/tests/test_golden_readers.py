"""The readers of a reference file are one reader (finding B23). The harness reads reference files in
three places: common.read_values (the oracle scripts), sizes/sized.read_csv (the sized tier) and the
judge's runner/references.parse_golden. They were three copies that differed at the edges: the two
harness copies stopped with StopIteration on an empty file where the judge read no values, so one
file could be read differently by the side that wrote it and the side that judged against it. The
harness now has one reader (common.parse_golden_text, which both harness entry points call), and this
test holds it equal to the judge's on every committed reference file and on every edge case."""
import importlib.util
import math
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
HARNESS = ROOT / "harness"
sys.path.insert(0, str(ROOT))
from runner import references  # noqa: E402


sys.path.insert(0, str(HARNESS))
import common  # noqa: E402


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


sized = load("harness_sizes_sized_readers", HARNESS / "sizes" / "sized.py")


def old_read_values(path):
    """The harness's reader before the fix (common.read_values and sized.read_csv were this): the plant."""
    if not os.path.exists(path):
        return None
    out = []
    with open(path) as fh:
        next(fh)
        for line in fh:
            parts = ["nan" if x == "NA" else x for x in line.split()]
            if not parts:
                out.append(())
            elif len(parts) == 1:
                out.append(float(parts[0]))
            else:
                out.append(tuple(float(x) for x in parts))
    return out


def same(a, b) -> bool:
    """Equal values, NaN equal to NaN, a number never equal to a one-element tuple, -0.0 apart from 0.0."""
    if a is None or b is None:
        return a is b
    if isinstance(a, tuple) or isinstance(b, tuple):
        return isinstance(a, tuple) and isinstance(b, tuple) and len(a) == len(b) and all(map(same, a, b))
    if isinstance(a, list):
        return isinstance(b, list) and len(a) == len(b) and all(map(same, a, b))
    if math.isnan(a) or math.isnan(b):
        return math.isnan(a) and math.isnan(b)
    return a == b and math.copysign(1, a) == math.copysign(1, b)


def read_all(path):
    """What each reader makes of one file, or the exception it raised."""
    out = {}
    for name, f in (("common.read_golden", common.read_golden), ("sized.read_csv", lambda p: sized.read_csv(Path(p))),
                    ("references.parse_golden", references.parse_golden)):
        try:
            out[name] = f(path)
        except Exception as e:  # noqa: BLE001
            out[name] = e
    return out


def disagree(results) -> bool:
    vals = list(results.values())
    if any(isinstance(v, Exception) for v in vals):
        return True
    return not all(same(vals[0], v) for v in vals[1:])


EDGES = {
    "empty file": b"",
    "header only": b"value\n",
    "header without newline": b"value",
    "no trailing newline": b"value\n1\n2",
    "trailing blank line": b"value\n1\n\n",
    "two trailing blank lines": b"value\n1\n\n\n",
    "empty group between": b"value\n1 2\n\n3\n",
    "CRLF": b"value\r\n1\r\n2 3\r\n",
    "lone CR": b"value\r1\r2\r",
    "NA and nan and inf": b"value\nNA\nnan\ninf\n-inf\n1 NA\n",
    "negative zero": b"value\n-0.0\n0\n",
    "tabs and spaces": b"value\n\t1\t 2  \n  3\n",
    "only blank body": b"value\n\n",
    "17 significant digits": b"value\n0.10000000000000001\n1e-320\n",
}


class Readers(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.d, True)

    def write(self, data: bytes) -> str:
        p = self.d / "x.csv"
        p.write_bytes(data)
        return str(p)

    def test_the_harness_entry_points_are_one_reader(self):
        p = self.write(b"value\n1\n")
        self.assertEqual(common.read_values.__code__.co_names.count("read_golden"), 1)
        self.assertIn("read_golden", sized.read_csv.__code__.co_names)
        self.assertIsNone(common.read_golden(self.d / "absent.csv"))
        self.assertIsNone(sized.read_csv(self.d / "absent.csv"))
        self.assertIsNone(references.parse_golden(str(self.d / "absent.csv")))
        # a path under a file (golden/<tool>/VERSION/x.csv): no such reference, for every reader
        for f in (common.read_golden, lambda q: sized.read_csv(Path(q)), references.parse_golden):
            self.assertIsNone(f(os.path.join(p, "x.csv")))
        self.assertTrue(same(sized.read_csv(Path(p)), [1.0]))

    def test_every_edge_case_reads_alike(self):
        bad = {}
        for name, data in EDGES.items():
            r = read_all(self.write(data))
            if disagree(r):
                bad[name] = r
        self.assertEqual(bad, {})

    def test_every_committed_reference_file_reads_alike(self):
        bad, n = [], 0
        for base in (HARNESS / "golden",):
            for dirpath, _dirs, files in os.walk(base):
                for f in files:
                    if not f.endswith(".csv"):
                        continue
                    p = os.path.join(dirpath, f)
                    n += 1
                    a = common.read_golden(p)
                    b = references.parse_golden(p)
                    if not same(a, b):
                        bad.append(os.path.relpath(p, ROOT))
        self.assertGreater(n, 1000, "the committed reference files were not found")
        self.assertEqual(bad[:20], [], f"{len(bad)} of {n} reference files read differently")

    # ---- plant
    def test_plant_the_old_reader_differs_and_is_caught(self):
        """The old harness reader against the judge's: the empty file (StopIteration) is caught."""
        p = self.write(EDGES["empty file"])
        r = {"old": None, "judge": references.parse_golden(p)}
        try:
            r["old"] = old_read_values(p)
        except Exception as e:  # noqa: BLE001
            r["old"] = e
        self.assertTrue(disagree(r))
        self.assertIsInstance(r["old"], StopIteration)


if __name__ == "__main__":
    unittest.main()
