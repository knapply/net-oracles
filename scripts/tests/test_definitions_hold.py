"""scripts/definitions_hold.py: a definition whose answers are not the tree's fails, and the waiting list only shrinks."""
import importlib.util
import tempfile
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("definitions_hold", ROOT / "scripts" / "definitions_hold.py")
dh = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dh)
SCRIPT = "cores_definition_oracle.py"


def changed(old, new):
    """The cores script with one piece of its text changed, as a module."""
    p = ROOT / "harness" / "oracles" / SCRIPT
    text = p.read_text()
    assert old in text
    mod = types.ModuleType("unit_changed_cores")
    mod.__file__ = str(p)
    exec(compile(text.replace(old, new), str(p), "exec"), mod.__dict__)
    return mod


def wrong(mod, networks=("kite", "multi_loops_und")):
    return {e for e, n, new, err in dh.cells(mod, networks) if (new is not None or err) and dh.outcome(e, n, new, err)}


class Hold(unittest.TestCase):
    def test_the_script_as_it_is(self):
        self.assertEqual(dh.check([SCRIPT])[0], [])

    def test_a_definition_that_takes_more_for_at_least(self):
        self.assertIn("core_k2", wrong(changed("c[v] >= k", "c[v] > k")))
        self.assertTrue(wrong(changed("d[v] < k", "d[v] <= k")))
        self.assertEqual(wrong(changed("c[v] >= k", "k <= c[v]")), set())

    def test_a_definition_that_breaks(self):
        self.assertTrue(wrong(changed("def core_numbers(fx):", "def core_numbers(fx):\n    raise ValueError('x')")))

    def test_the_outcomes_of_a_cell(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "definition/kite").mkdir(parents=True)
            (Path(d) / "definition/kite/k_core.csv").write_text("value\n1\n")
            say = lambda *a: dh.outcome("k_core", "kite", *a, golden=Path(d))
            self.assertEqual(say(b"value\n1\n"), "")
            self.assertIn("another value", say(b"value\n2\n"))
            self.assertIn("raises", say(None, "ValueError: x"))
            self.assertIn("does not hold", dh.outcome("other", "kite", b"value\n1\n", golden=Path(d)))

    def test_the_waiting_list_only_shrinks(self):
        cell = (SCRIPT, "k_core", "kite")
        self.assertEqual(len(dh.judge({cell: "another value"}, set(), {SCRIPT})), 1)
        self.assertEqual(dh.judge({cell: "another value"}, {cell}, {SCRIPT}), [])
        self.assertIn("drop the line", dh.judge({cell: ""}, {cell}, {SCRIPT})[0])
        self.assertIn("drop the line", dh.judge({}, {cell}, {SCRIPT})[0])

    def test_a_line_of_the_waiting_list_has_a_date_and_a_reason(self):
        with tempfile.TemporaryDirectory() as d:
            f, head = Path(d) / "w.tsv", "\t".join(dh.HEADER) + "\n"
            f.write_text(head + f"{SCRIPT}\tk_core\tkite\t2026-12-25\tthe rule for loops changed\n")
            self.assertEqual(dh.read_waiting(f), ({(SCRIPT, "k_core", "kite")}, []))
            for r in (f"{SCRIPT}\tk_core\tkite\tsoon\tx", f"{SCRIPT}\tk_core\tkite\t2026-12-25\t"):
                f.write_text(head + r + "\n")
                self.assertEqual(len(dh.read_waiting(f)[1]), 1)

    def test_every_script_is_asked_and_every_slow_cell_exists(self):
        self.assertGreaterEqual(len(dh.scripts()), 71)
        area = dh.common.load_manifest()
        for e, n in dh.SLOW:
            self.assertIn("definition", area[e]["oracles"], e)
            self.assertTrue((dh.common.GOLDEN / "definition" / n / f"{e}.csv").exists(), (e, n))


if __name__ == "__main__":
    unittest.main()
