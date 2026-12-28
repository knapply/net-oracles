"""A planted fault proves an alarm only where it runs: every test file of the repository is
reached by a command of some workflow (.github/workflows/*.yml), and the checks that are scripts
(the manifest checker, the catalogue schema and views, the sized self-test, the audit of orphan
reference outputs, the unit check) are called by one. A test file that no workflow runs fails here."""
import ast
import fnmatch
import re
import subprocess
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
WORKFLOWS = ROOT / ".github" / "workflows"
DISCOVER = re.compile(r"unittest discover -s (\S+)(?: -t \S+)?(?: -p '([^']+)')?")
MODULE = re.compile(r"unittest ((?:[A-Za-z_]\w*\.)+test_\w+)")
# checks that are scripts of their own: the command a workflow must hold
SCRIPT_CHECKS = ("check_manifest.py", "sizes/catalogue/schema.py", "sizes/catalogue/views.py --check",
                 "sizes/selftest.py", "golden_audit.py orphans", "golden_audit.py missing", "golden_audit.py constant", "golden_audit.py unwritten", "golden_audit.py nonnumbers", "golden_audit.py sized",
                 "golden_audit.py ranges", "pins.py check", "sized_agreement.py check", "key_teeth.py check",
                 "-m runner selftest", "runner.known check", "corroboration.py check", "known_bugs.py check", "version_lock.py check",
                 "declared.py check", "nightly.py check", "pip_lock.py check", "reproductions.py check", "provenance.py check", "sweeps.py check", "sweeps.py run",
                 "workflow_shape.py check", "loosening.py check", "build.py --check", "opened.py check")


def commands(workflows: Path) -> str:
    return "\n".join(p.read_text() for p in sorted(workflows.glob("*.yml")))


def tracked_test_files(root: Path) -> list[str]:
    out = subprocess.run(["git", "ls-files"], cwd=root, capture_output=True, text=True, check=True).stdout
    return sorted(p for p in out.splitlines() if re.search(r"(^|/)test_[^/]*\.py$", p))


def unrun(files: list[str], text: str) -> list[str]:
    """The test files no `unittest discover` (directory and pattern) or `unittest MODULE` command of
    the workflows reaches."""
    reached = set()
    for d, pattern in DISCOVER.findall(text):
        for f in files:
            # a discover started inside harness/ names its directory from there
            if Path(f).parent.as_posix().endswith(d.strip("/")) and fnmatch.fnmatch(Path(f).name, pattern or "test*.py"):
                reached.add(f)
    if "scripts/parts.py run" in text:         # every file of scripts/tests, in as many parts as there are jobs (test_parts.py)
        reached |= {f for f in files if f.startswith("scripts/tests/")}
    for suite in re.findall(r"scripts/parts\.py all (\w+)", text):
        reached |= {f for f in files if f.startswith(f"{suite}/tests/")}
    for mod in MODULE.findall(text):
        reached.add(mod.replace(".", "/") + ".py")
    return [f for f in files if f not in reached]


def doubled(text: str) -> list[str]:
    """The tests and classes of a file that a later one of the same name replaces: Python runs the last alone."""
    tree = ast.parse(text)
    out = []
    for where, body in [("", tree.body)] + [(c.name + ".", c.body) for c in ast.walk(tree) if isinstance(c, ast.ClassDef)]:
        names = Counter(x.name for x in body if isinstance(x, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)))
        out += [where + n for n, k in names.items() if k > 1]
    return out


class Coverage(unittest.TestCase):
    def test_no_test_replaces_another_of_its_name(self):
        self.assertEqual({f: d for f in tracked_test_files(ROOT) if (d := doubled((ROOT / f).read_text()))}, {})
        plant = "class A:\n    def test_a(self):\n        pass\n\n    def test_a(self):\n        pass\n\n\nclass B:\n    def test_a(self):\n        pass\n"
        self.assertEqual(doubled(plant), ["A.test_a"])
        self.assertEqual(doubled(plant.replace("class B", "class A").replace("test_a", "test_b", 1)), ["A"])

    def test_every_test_file_is_run_by_a_workflow(self):
        self.assertEqual(unrun(tracked_test_files(ROOT), commands(WORKFLOWS)), [])

    def test_every_script_check_is_called_by_a_workflow(self):
        text = commands(WORKFLOWS)
        self.assertEqual([c for c in SCRIPT_CHECKS if c not in text], [])

    def test_a_test_file_no_workflow_runs_is_reported(self):
        """The plant: the workflows as they were when the tests of the compare rules and of the audit
        ran nowhere (only patterns for the packs, the artifact rule, agreement and corroboration)."""
        old = ("python -m unittest discover -s scripts/tests -p 'test_refpack*.py' -v\n"
               "python -m unittest discover -s scripts/tests -p 'test_artifact*.py' -v\n"
               "python -m unittest discover -s runner/tests -t . -v\n"
               "python -m unittest runner.tests.test_replay -v\n")
        files = ["runner/tests/test_judge.py", "scripts/tests/test_refpack.py", "scripts/tests/test_refpack_sized.py",
                 "scripts/tests/test_oracle_jobs_compare.py", "scripts/tests/test_golden_audit.py",
                 "harness/sizes/catalogue/tests/test_readers.py"]
        self.assertEqual(unrun(files, old), ["scripts/tests/test_oracle_jobs_compare.py",
                                             "scripts/tests/test_golden_audit.py",
                                             "harness/sizes/catalogue/tests/test_readers.py"])
        new = old + "python -m unittest discover -s sizes/catalogue/tests -t sizes -v\n" \
                    "python scripts/parts.py run 1/2\n"
        self.assertEqual(unrun(files, new), [])


if __name__ == "__main__":
    unittest.main()
