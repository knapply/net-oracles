"""A workflow that starts on a list of paths starts on every module its scripts import: a change to one it
does not list would alter the workflow's result and be judged by nobody until something else changed. The
imports are read from the source (any `import`, those inside functions included), followed to the end."""
import ast
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
WORKFLOWS = ROOT / ".github" / "workflows"
HOMES = ("", "scripts", "fuzz", "harness", "harness/oracles", "harness/sizes")   # the directories put on sys.path
# {workflow: the scripts its result comes from}
SCRIPTS = {
    "agreement.yml": ["scripts/agreement.py", "scripts/build.py"],
    "corroboration.yml": ["scripts/corroboration.py"],
    "fuzz.yml": ["fuzz/run.py", "fuzz/triage.py", "fuzz/rejudge.py", "scripts/fuzzpack.py"],
    # the codec every reference output goes through; harness/ is listed whole
    "oracles.yml": ["scripts/oracle_jobs.py", "runner/cells.py"],
}
# {(workflow, module): why a change to it does not start the workflow}: imported by scripts/oracle_jobs.py for
# commands the workflow does not call, or run in full by a workflow of its own
NIGHTLY = "shared by every oracle script: the scheduled run fuzzes them, and a push would start the whole fuzz for each"
NOT_READ = {
    ("fuzz.yml", "harness/sizes/sized.py"): "the fuzz asks oracle_jobs.py only for its groups",
    ("fuzz.yml", "scripts/refpack.py"): "the fuzz asks oracle_jobs.py only for its groups",
    ("fuzz.yml", "scripts/reproduce.py"): "the fuzz asks oracle_jobs.py only for its groups",
    ("fuzz.yml", "harness/common.py"): NIGHTLY,
    ("fuzz.yml", "harness/run_oracles.py"): NIGHTLY,
    ("fuzz.yml", "harness/unit.py"): NIGHTLY,
    ("fuzz.yml", "harness/oracles/system_run.py"): NIGHTLY,
    ("oracles.yml", "scripts/refpack.py"): "read by the mode reproduce alone, which is dispatched by hand",
}


def modules(source: str) -> set[str]:
    out = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            out |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            out |= {node.module} | {f"{node.module}.{a.name}" for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            out |= {f".{node.module or a.name}" for a in node.names}
    return out


def resolve(module: str, importer: str) -> str | None:
    if module.startswith("."):
        homes, module = [str(Path(importer).parent)], module[1:]
    else:
        homes = [str(Path(importer).parent), *HOMES]
    for home in homes:
        p = Path(home) / (module.replace(".", "/") + ".py")
        if (ROOT / p).is_file():
            return p.as_posix()
    return None


def closure(scripts: list[str]) -> set[str]:
    seen, todo = set(), list(scripts)
    while todo:
        f = todo.pop()
        if f not in seen:
            seen.add(f)
            todo += [r for m in modules((ROOT / f).read_text()) if (r := resolve(m, f))]
    return seen


def push_paths(text: str) -> list[str]:
    m = re.search(r"^  push:\n(?:    branches:.*\n)?    paths:\n((?:      (?:- |#).*\n)+)", text, re.M)
    return re.findall(r'- "([^"]+)"', m.group(1)) if m else []


def matches(path: str, pattern: str) -> bool:
    rx = re.escape(pattern).replace(r"\*\*", ".*").replace(r"\*", "[^/]*")
    return re.fullmatch(rx, path) is not None


def unlisted(files: set[str], paths: list[str]) -> list[str]:
    return sorted(f for f in files if not any(matches(f, p) for p in paths))


class Paths(unittest.TestCase):
    def test_every_module_a_workflow_reads_starts_it(self):
        for name, scripts in SCRIPTS.items():
            with self.subTest(name):
                left_out = {m for w, m in NOT_READ if w == name}
                self.assertLessEqual(left_out, closure(scripts), "an exemption nothing imports any more")
                self.assertEqual(unlisted(closure(scripts) - left_out, push_paths((WORKFLOWS / name).read_text())), [])

    def test_the_closure_follows_imports_inside_functions(self):
        got = closure(["scripts/corroboration.py"])
        self.assertLessEqual({"runner/cells.py", "runner/schema.py", "runner/layers.py", "scripts/agreement.py"}, got)

    def test_a_planted_gap_is_reported(self):
        """The plant: the hand list that named three modules of runner/ and missed what they import."""
        old = ["scripts/**", "runner/judge.py", "runner/references.py", "harness/**"]
        missing = unlisted(closure(["scripts/corroboration.py"]), old)
        self.assertIn("runner/cells.py", missing)
        self.assertIn("runner/layers.py", missing)

    def test_a_pattern_matches_as_the_workflow_reads_it(self):
        self.assertTrue(matches("runner/tests/a.py", "runner/**"))
        self.assertFalse(matches("harness/sizes/gen.py", "harness/*.py"))


if __name__ == "__main__":
    unittest.main()
