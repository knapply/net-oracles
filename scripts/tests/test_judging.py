"""scripts/judging.py: what is held follows from the rule, the digest changes with what the code does, the record is the tree's."""
import ast
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import judging as J  # noqa: E402


class Judging(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = J.tree_files(ROOT)
        cls.held = J.judged(cls.files)

    def test_the_record_is_the_tree(self):
        self.assertEqual(J.problems(self.held, (ROOT / J.RECORD).read_text()), [])

    def test_the_rule_finds_what_decides(self):
        for at in (("fuzz/triage.py", "failing()"), ("runner/verify.py", "cannot_fail()"), ("runner/objects.py", "no_more()"),
                   ("scripts/key_teeth.py", "small_plants()"), ("fuzz/causes.py", "_unit_currents()"), ("runner/adapters/host.py", "the file"),
                   ("harness/oracles/cores_definition_oracle.py", "the file"), ("harness/oracles/r_backbone.R", "the file"),
                   ("harness/oracles/system/jgrapht/Oracle.java", "the file"), ("harness/common.py", "the file"),
                   ("scripts/agreement.py", "pair_tol()"), ("scripts/oracle_jobs.py", "rerun_tolerance()")):
            with self.subTest(at):
                self.assertIn(at, self.held)
        self.assertFalse({p for p, _ in self.held} & {*J.PLANTS, "scripts/bib.py", "scripts/build.py"})
        causes = {n.name for n in ast.parse(self.files["fuzz/causes.py"]).body if isinstance(n, ast.FunctionDef)
                  and any("cause" in ast.unparse(d) for d in n.decorator_list)}
        self.assertGreater(len(causes), 30)
        self.assertEqual({c for c in causes if ("fuzz/causes.py", c + "()") not in self.held}, set())

    def test_a_function_that_only_prints_is_left_out_and_nothing_else(self):
        def mute(text):
            return J.mute(ast.parse(text).body[0])
        self.assertTrue(mute("def f(x):\n    y = 2 * x\n    print(y)\n"))
        for body in ("return x", "raise ValueError(x)", "x.append(1)", "x[0] = 1", "x.y = 1", "yield x", "global z\n    z = 1",
                     "check(x)", "assert x", "del x[0]", "return [] if x else None"):
            with self.subTest(body):
                self.assertFalse(mute(f"def f(x):\n    {body}\n"))

    def test_a_module_is_held_part_by_part(self):
        held, left = J.parts(ast.parse("A = 1e-9\nB = {'x'}\nC = {'a': 2}\nif B:\n    A = 2\n\n\nclass K(int):\n    z = None\n\n    def f(self):\n"
                                       "        return 1\n\n\ndef say():\n    print(1)\n"))
        self.assertEqual(set(held), {"B", "class K", "K.z", "K.f()", "the lines outside every function"})
        self.assertEqual(set(left), {"A", "C", "say()"})

    def test_the_digest(self):
        def of(text):
            return J.digest(ast.parse(text).body[0])
        one = of('def f(x, tol=1e-6):\n    """Says."""\n    return x <= tol\n')
        for same in ("def g(x, tol=1e-6):\n    return x <= tol\n", "def f(x: float, tol=1e-6) -> bool:\n    return (x\n            <= tol)   # so\n"):
            self.assertEqual(one, of(same))
        for other in ("def f(x, tol=1e-2):\n    return x <= tol\n", "def f(x, tol=1e-6):\n    return x < tol\n",
                      "def f(x, tol=1e-6):\n    return True\n    return x <= tol\n", "@cache\ndef f(x, tol=1e-6):\n    return x <= tol\n"):
            self.assertNotEqual(one, of(other))

    def test_a_script_without_a_tree(self):
        r = 'f <- function(x) {\n  # a word\n  paste("a # b", x)   # c\n}\n'
        self.assertEqual(J.plain(r, "R"), J.plain('f <- function(x) {\n\n  paste("a # b",  x)\n}\n', "R"))
        self.assertNotEqual(J.plain(r, "R"), J.plain(r.replace("a # b", "a # c"), "R"))
        self.assertNotEqual(J.plain("f(1)\n(2)", "R"), J.plain("f(1) (2)", "R"))
        java = 'int a = 1; /* x\n y */ String s = "// no"; // z\n'
        self.assertEqual(J.plain(java, "java"), J.plain('int a = 1; String s = "// no";\n', "java"))
        self.assertNotEqual(J.plain("s = sprintf('%.17g', x);", "m"), J.plain("s = sprintf('%.6g', x);", "m"))
        self.assertEqual(J.plain("% a\ns = 1;\n", "m"), J.plain("s  = 1;\n", "m"))

    def test_the_record_that_is_not_the_tree_fails(self):
        text = J.text_of({("a.py", "f()"): "1", ("a.py", "g()"): "2"})
        self.assertEqual(J.problems({("a.py", "f()"): "1", ("a.py", "g()"): "2"}, text), [])
        self.assertEqual(len(J.problems({("a.py", "f()"): "3", ("a.py", "h()"): "2"}, text)), 3)


if __name__ == "__main__":
    unittest.main()
