"""An oracle script writes reference outputs as soon as it runs, so an argument it does not know (`--help` among them) must
stop it before that. The guard is one function per language (harness/unit.py refused_arguments, harness/oracles/r_lib/
declared.R); here every script is shown to come by it first."""
import ast
import contextlib
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent.parent
HARNESS = ROOT / "harness"
ORACLES = HARNESS / "oracles"
sys.path.insert(0, str(HARNESS))
import unit  # noqa: E402

MAIN = "sys.exit(unit.main(__name__))"
WRITERS = {"write_values", "write_version", "write_golden", "replace_outputs", "emit", "emit_batch"}
R_GUARD = re.compile(r'source\(file\.path\(root, ("unit\.R"|"oracles", "r_lib", "declared\.R")\)\)')
R_WRITES = re.compile(r"\brun_oracle\(|\bwrite_values\(|\bwriteLines\(|\bwrite\.|\bfile\.create\(|\bfile\(")


def python_problems(text):
    """Why a script could write before the guard: its last statement is not the one call of unit.main, or a statement at the
    top level calls something that writes."""
    body = ast.parse(text).body
    last = body[-1]
    out = []
    if not (isinstance(last, ast.If) and ast.unparse(last.test) == "__name__ == '__main__'" and [ast.unparse(x) for x in last.body] == [MAIN]):
        out.append("does not end in " + MAIN)
    for x in body[:-1]:
        if not isinstance(x, (ast.FunctionDef, ast.ClassDef, ast.Import, ast.ImportFrom)):
            called = {getattr(c.func, "attr", getattr(c.func, "id", "")) for c in ast.walk(x) if isinstance(c, ast.Call)}
            out += [f"line {x.lineno} calls {c}" for c in sorted(called & WRITERS)]
    return out


def r_problems(text):
    """Why an R script could write before the guard: it never sources it, or a line at the top level writes before it does."""
    lines = [re.sub(r"#.*", "", ln) for ln in text.splitlines()]
    at = next((i for i, ln in enumerate(lines) if R_GUARD.search(ln)), None)
    if at is None:
        return ["does not source unit.R or oracles/r_lib/declared.R"]
    return [f"line {i + 1} writes before the guard" for i, ln in enumerate(lines[:at]) if R_WRITES.search(ln) and not ln.startswith(" ")]


class Scripts(unittest.TestCase):
    def test_every_python_script(self):
        scripts = sorted(ORACLES.glob("*_oracle.py"))
        self.assertGreater(len(scripts), 170)
        self.assertEqual({p.name: x for p in scripts if (x := python_problems(p.read_text()))}, {})

    def test_every_r_script(self):
        scripts = sorted(ORACLES.glob("*.R"))
        self.assertGreater(len(scripts), 25)
        self.assertEqual({p.name: x for p in scripts if (x := r_problems(p.read_text()))}, {})

    def test_no_other_file_of_the_folder_runs(self):
        for p in ORACLES.glob("*.py"):
            if not p.name.endswith("_oracle.py"):
                self.assertNotIn("golden", " ".join(ast.unparse(x) for x in ast.parse(p.read_text()).body
                                                    if isinstance(x, ast.If) and "__main__" in ast.unparse(x.test)), p.name)

    def test_the_two_rules_find_a_script_without_the_guard(self):
        self.assertTrue(python_problems("import unit\nif __name__ == '__main__':\n    unit.emit(1)\n"))
        self.assertTrue(python_problems(f"import common\ncommon.write_values(1)\nif __name__ == '__main__':\n    {MAIN}\n"))
        self.assertEqual(python_problems(f"def f():\n    write_values(1)\n\nif __name__ == '__main__':\n    {MAIN}\n"), [])
        guard = 'source(file.path(root, "unit.R"))\n'
        self.assertTrue(r_problems("run_oracle('x')\n"))
        self.assertTrue(r_problems("run_oracle('x')\n" + guard))
        self.assertTrue(r_problems("# " + guard))
        self.assertEqual(r_problems(guard + "run_oracle('x')\n"), [])


class Guard(unittest.TestCase):
    def run_main(self, *args):
        mod = type(sys)("planted_oracle")
        mod.__doc__, wrote, said = "What it is.", [], io.StringIO()
        with mock.patch.dict(sys.modules, {"planted_oracle": mod}), mock.patch.object(sys, "argv", ["x.py", *args]), \
                mock.patch.object(unit, "emit", lambda m: wrote.append(m) or 0), \
                contextlib.redirect_stdout(said), contextlib.redirect_stderr(said):
            return unit.main("planted_oracle"), len(wrote), said.getvalue()

    def test_an_argument_stops_it(self):
        self.assertEqual(self.run_main()[:2], (0, 1))
        for args in (["--dry-run"], ["karate"], ["--help", "x"], [""]):
            status, wrote, said = self.run_main(*args)
            self.assertEqual((status, wrote), (2, 0), args)
            self.assertIn("unknown argument", said)
        status, wrote, said = self.run_main("--help")
        self.assertEqual((status, wrote), (0, 0))
        self.assertIn("What it is.", said)

    def test_a_real_script_writes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = dict(os.environ, NETORACLES_GOLDEN_DIR=tmp, PYTHONDONTWRITEBYTECODE="1")
            for args, status in ((["--help"], 0), (["--fixture", "karate"], 2)):
                r = subprocess.run([sys.executable, "oracles/core_definition_oracle.py", *args], cwd=HARNESS, env=env, capture_output=True, text=True)
                self.assertEqual(r.returncode, status, r.stderr)
                self.assertEqual(os.listdir(tmp), [])

    @unittest.skipUnless(shutil.which("Rscript"), "Rscript is not installed")
    def test_the_guard_in_r(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.mkdir(os.path.join(tmp, "oracles"))
            text = f'source("{(ORACLES / "r_lib" / "declared.R").as_posix()}")\ncat("wrote\\n")\n'
            for path, args, want in (("oracles/r_planted.R", [], (0, "wrote\n")), ("oracles/r_planted.R", ["--dry-run"], (2, "")),
                                     ("oracles/r_planted.R", ["karate"], (2, "")), ("host.R", ["karate"], (0, "wrote\n"))):
                with open(os.path.join(tmp, path), "w") as f:
                    f.write(text)
                r = subprocess.run(["Rscript", path, *args], cwd=tmp, capture_output=True, text=True)
                self.assertEqual((r.returncode, r.stdout), want, (path, args, r.stderr))


if __name__ == "__main__":
    unittest.main()
