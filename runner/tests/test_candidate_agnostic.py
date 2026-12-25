"""The runner knows no particular candidate. Two checks over runner/ (the tests and the replay
candidate's own files, runner/replay.py and runner/adapters/replay.py, apart; the tool modules
under runner/adapters are tools, not the runner):

- static: no code compares a candidate's name or build with anything, and no string in the runner
  names a candidate directory or a known candidate (the example's and the replay's names, builds
  and directory), so nothing can branch on which candidate is plugged in;
- reads: loading a candidate and planning its verify lane (the anchor, pins, reasons, budget and
  overlay included) opens files only inside the candidate directory, the reference directory, the
  runner's own code and configuration, and the Python installation. The candidate is a copy in a
  temporary directory, so a path that leads back to examples/ is seen. In a workflow the record of the
  files opened (scripts/trace_opens, the folder of the variable OPENED) is written meanwhile: its own
  PID.txt files are permitted there and nothing else is.
"""
import ast
import glob
import os
import re
import shutil
import site
import sys
import sysconfig
import tempfile
import tomllib
import unittest
import unittest.mock

from runner import candidate, config, references as refs, verify

RUNNER = os.path.join(config.REPO, "runner")
CANDIDATE_FILES = {"replay.py"}                     # the replay candidate's own tooling


def runner_sources():
    out = []
    for p in sorted(glob.glob(os.path.join(RUNNER, "*.py"))):
        if os.path.basename(p) not in CANDIDATE_FILES:
            out.append(p)
    return out


def known_candidate_strings():
    names = {"replay", "replay-1", "candidate-networkx", "examples"}
    for toml in glob.glob(os.path.join(config.REPO, "examples", "*", "candidate.toml")):
        with open(toml, "rb") as f:
            meta = tomllib.load(f)
        names |= {str(meta.get("name")), str(meta.get("build")), os.path.basename(os.path.dirname(toml))}
    return {n for n in names if n and n != "None"}


def _mentions_candidate_identity(node):
    """An expression reading a candidate's name or build (`cand.name`, `self.build`, `x["name"]` on a
    candidate) inside a comparison."""
    for sub in ast.walk(node):
        if isinstance(sub, ast.Attribute) and sub.attr in ("name", "build"):
            base = sub.value
            text = ast.unparse(base)
            if "cand" in text.lower():
                return ast.unparse(sub)
    return None


class StaticTests(unittest.TestCase):
    def test_no_branch_on_a_candidates_name_or_build(self):
        bad = []
        for p in runner_sources():
            with open(p) as f:
                tree = ast.parse(f.read(), p)
            for node in ast.walk(tree):
                if isinstance(node, ast.Compare) and all(isinstance(o, (ast.Is, ast.IsNot)) for o in node.ops) \
                        and any(isinstance(c, ast.Constant) and c.value is None for c in node.comparators):
                    continue                    # whether a build is given, not which one
                if isinstance(node, (ast.Compare, ast.Match)):
                    who = _mentions_candidate_identity(node)
                    if who:
                        bad.append(f"{os.path.relpath(p, config.REPO)}:{node.lineno}: compares {who}")
        self.assertEqual(bad, [])

    def test_no_string_names_a_candidate(self):
        names = known_candidate_strings()
        bad = []
        for p in runner_sources():
            with open(p) as f:
                tree = ast.parse(f.read(), p)
            for node in ast.walk(tree):
                if isinstance(node, ast.Constant) and isinstance(node.value, str):
                    s = node.value
                    for n in names:
                        if s == n or f"/{n}" in s or f"{n}/" in s:
                            bad.append(f"{os.path.relpath(p, config.REPO)}:{node.lineno}: {s!r} names {n!r}")
        self.assertEqual(bad, [])


def opened_by(fn):
    """(what fn returns, the real path of every file opened meanwhile)."""
    opened, active = [], [True]

    def hook(event, args):
        if active[0] and event == "open" and args and isinstance(args[0], (str, bytes, os.PathLike)):
            p = os.fsdecode(args[0])
            if os.path.isabs(p) or os.path.exists(p):
                opened.append(os.path.realpath(p))

    sys.addaudithook(hook)
    try:
        return fn(), list(opened)
    finally:
        active[0] = False
        opened.clear()


def outside(seen, allowed):
    """The files opened that are in none of the `allowed` folders, less the trace's own record."""
    record = os.path.realpath(os.environ["OPENED"]) if os.environ.get("OPENED") else None
    return sorted({p for p in seen if not any(p == a or p.startswith(a + os.sep) for a in allowed)
                   and not (os.path.dirname(p) == record and re.fullmatch(r"[0-9]+\.txt", os.path.basename(p)))})


class ReadTests(unittest.TestCase):
    def test_the_record_of_the_trace_is_permitted_and_nothing_beside_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.mkdir(os.path.join(tmp, "opened"))
            files = [os.path.join(tmp, *x) for x in (("opened", "12.txt"), ("opened", "notes.txt"), ("opened2", "12.txt"),
                                                     ("12.txt",))]
            os.mkdir(os.path.join(tmp, "opened2"))

            def read():
                for f in files:
                    open(f, "w").close()

            _none, seen = opened_by(read)
            files = [os.path.realpath(f) for f in files]
            self.assertTrue(set(files) <= set(seen))
            with unittest.mock.patch.dict(os.environ, {"OPENED": os.path.join(tmp, "opened")}):
                self.assertEqual(outside(files, []), sorted(files[1:]))
            with unittest.mock.patch.dict(os.environ):
                os.environ.pop("OPENED", None)
                self.assertEqual(outside(files, []), sorted(files))

    def test_planning_reads_only_the_candidate_the_references_and_the_runner(self):
        src = os.path.join(config.REPO, "examples", "candidate-networkx")
        refs_dir = os.path.join(config.REPO, "harness")
        with tempfile.TemporaryDirectory() as tmp:
            cand_dir = os.path.join(tmp, "cand")
            base_dir = os.path.join(tmp, "base")
            shutil.copytree(src, cand_dir)
            shutil.copytree(src, base_dir)
            allowed = [os.path.realpath(x) for x in (cand_dir, base_dir, refs_dir, RUNNER, sys.prefix,
                                                      sys.base_prefix, sysconfig.get_paths()["purelib"],
                                                      sysconfig.get_paths()["platlib"], site.getusersitepackages(), "/proc", "/sys", "/dev")]

            def plan():
                cand = candidate.load(cand_dir)
                self.assertEqual(candidate.apply_anchor(cand, base_dir), [])
                b = verify.build(cand, refs_dir, refs.label(refs_dir), {}, {}, {"karate", "pair"},
                                 emit=lambda s: None)
                verify.load_pins(cand.expect_path("pins.tsv"))
                verify.load_reasons(cand.expect_path("reasons.toml"))
                candidate.load_budget(cand)
                return b

            b, seen = opened_by(plan)
            self.assertGreater(len(b.spec["rows"]), 0)
            # the hook sees the reads at all: the candidate's and the references' files are among them
            self.assertTrue(any(p.startswith(os.path.realpath(cand_dir) + os.sep) for p in seen))
            self.assertTrue(any(p.startswith(os.path.realpath(refs_dir) + os.sep) for p in seen))
            self.assertEqual(outside(seen, allowed), [], "files read outside the candidate, the references and the runner")
            inside_examples = sorted({p for p in seen if p.startswith(os.path.realpath(src) + os.sep)})
            self.assertEqual(inside_examples, [])


if __name__ == "__main__":
    unittest.main()
