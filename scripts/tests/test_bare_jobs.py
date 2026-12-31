"""The hosted jobs that install no tool, or only PyYAML or the packs' readers, run without what they lack: each
job's Python commands start in an empty virtual environment that holds just what the workflow installs before
them. On 24 December 2026 the oracles workflow's `plan` job (PyYAML alone) reached NumPy through
runner/verify.py, so no update could have started, and every test, run where NumPy is installed, passed.

A job that checks out a part of the tree (sparse-checkout) runs its commands in that part alone. On 27 December 2026 the
audits stopped on harness/derived, which the definitions import and the list of the job did not hold. The same day the
`update` job of a full run stopped on NumPy at its first command, which was in no list here: a command of a job of RUN that is
not run is now named in PASSED with the reason."""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent.parent
FLOWS = ROOT / ".github" / "workflows"
# what an install line brings, as far as this checkout can stand in for it; any other install is a job with tools
KITS = {"harness/tools/locks/main.txt PyYAML": ("yaml",), "harness/tools/locks/main.txt PyYAML numpy": ("yaml", "numpy"),
        "harness/tools/locks/main.txt PyYAML numpy scipy networkx": ("yaml", "numpy", "scipy", "networkx"), "tools/locks/main.txt PyYAML": ("yaml",),
        "packs/requirements.txt": ("yaml", "zstandard", "numpy")}
SCRIPT = re.compile(r"\bpython3? ((?:harness/|scripts/|runner/|bench/|watch/|fuzz/|sizes/|tools/)?[\w/]+\.py)\b")
MODULE = re.compile(r"\bpython3? -m ((?:runner|fuzz)[\w.]*)")
# Commands without network, artifacts or a checkout's history, run as the workflow has them: (workflow, job): steps' text
RUN = {("oracles.yml", "plan"): None,        # None: every Python command of the job but the install
       ("oracles.yml", "audits"): None,
       ("pages.yml", "build"): None,
       ("reproductions.yml", "plan"): ("reproductions.py", "sweeps.py"),     # scripts/opened.py reads the record of the job itself
       ("oracles.yml", "run"): ("oracle_jobs.py needs",),
       ("oracles.yml", "update"): ("guard-sized", "update_audits.py before"),
       ("platforms.yml", "oracles"): ("scripts/platforms.py groups",)}
# The Python commands of those jobs that are not run, by a part of their text, and why; what they load late is in LATE
PASSED = {("oracles.yml", "update"): {"oracle_outputs.py apply": "it reads the run's artifacts and changes the tree",
                                      "provenance.py record": "it reads the run's artifacts and changes the tree",
                                      "update_audits.py after": "the audits of `before`; it changes the list of stale versions",
                                      "prose_numbers.py write": "it changes README.md; it needs the standard library alone",
                                      "oracle_outputs.py stage": "it stages what apply wrote"},
          ("oracles.yml", "run"): {"": "the tools of the group are installed by then, or it reads the group's outputs"},
          ("platforms.yml", "oracles"): {"": "the tools are installed by then, or it reads the job's outputs"},
          ("reproductions.yml", "plan"): {"opened.py": "it reads the record of the job itself"}}
# A job with a sparse checkout is in RUN, or here with the reason why it cannot run: then its scripts are loaded in that part
NOT_RUN = {("checks.yml", "nightly"): "it asks GitHub for the last runs"}
# A command of minutes, by what it reaches in the tree: every definition is loaded, and none is computed; of the reference outputs
# those that hold a listed marker are read (test_golden_audit.py reads all of them)
QUICK = ("python -c 'import sys; sys.path.insert(0, \"scripts\"); import golden_audit as g, update_audits as u; "
         "f = g.golden_files; held = {k[:2] for k in g.load_inband(g.ROOT / g.INBAND)}; "
         "g.golden_files = lambda root: [x for x in f(root) if (x[1], x[3]) in held]; sys.exit(u.main([\"before\", \"--out\", \"/dev/null\"]))'")
SHORT = {"python scripts/update_audits.py before --out \"$RUNNER_TEMP/audits-before.json\"": QUICK,
         "python scripts/scaled_entries.py check": "python -c 'import sys; sys.path[:0] = [\"scripts\", \".\", \"harness\", \"harness/oracles\"]; import "
         "scaled_entries, unit, pathlib; [unit.load_unit(p) for p in sorted(pathlib.Path(\"harness/oracles\").glob(\"*_definition_oracle.py\"))]'",
         "python scripts/golden_audit.py nonnumbers": "python -c 'import sys; sys.path.insert(0, \"scripts\"); import golden_audit as g; "
         "f = g.golden_files; held = {k[:2] for k in g.load_inband(g.ROOT / g.INBAND)}; "
         "g.golden_files = lambda root: [x for x in f(root) if (x[1], x[3]) in held]; sys.exit(g.main([\"nonnumbers\"]))'"}
# What the PyYAML jobs do with a run's artifacts, on the tree as it is: they load late what they use
LATE = {"oracles.yml run: provenance.py machine": "import provenance as p; p.machine(\"r-1of8\", dict(GITHUB_RUN_ID=\"1\", GITHUB_SHA=40 * \"a\"))",
        "oracles.yml update: provenance.py record": "import provenance as p; p.waits(p.ROOT)",
        "oracles.yml update: update_audits.py after": "import update_audits as u, version_lock; u.refreshed(u.ROOT, version_lock)",
        "oracles.yml update: oracle_outputs.py": "import oracle_outputs",
        "oracles.yml unwritten: golden_audit.py unwritten": "import golden_audit as g; g.main([\"unwritten\", \"--groups\", \"[]\", \"/dev/null\"])"}


def sparse(flow: str, job: str) -> list[str] | None:
    """The paths a job checks out, None for the whole tree."""
    for step in yaml.safe_load((FLOWS / flow).read_text())["jobs"][job].get("steps", []):
        if step.get("uses", "").startswith("actions/checkout@") and "sparse-checkout" in (step.get("with") or {}):
            return step["with"]["sparse-checkout"].split()
    return None


def held(path: str, listed: list[str]) -> bool:
    """Whether a sparse checkout (cone mode, the default of actions/checkout) holds the file: all below a listed directory,
    and the files that stand directly in a directory above a listed path, the root included."""
    above = os.path.dirname(path)
    return any(path == p or path.startswith(p + "/") or not above or p.startswith(above + "/") for p in listed)


def job_commands(flow: str, job: str) -> list[tuple[tuple[str, ...] | None, str, str]]:
    """[(packages at hand, working directory, command line)] of a job's Python commands, in order; the packages
    are None from the first install on that brings tools."""
    kit, out = (), []
    for step in yaml.safe_load((FLOWS / flow).read_text())["jobs"][job].get("steps", []):
        if step.get("uses", "").startswith("./"):       # a local action: it installs tools (the bench)
            kit = None
        for line in (step.get("run") or "").replace("\\\n", " ").splitlines():
            m = re.search(r"pip_lock\.py install (.+?)\s*(?:&&.*|#.*|>.*)?$", line)
            if m and kit is not None:
                add = KITS.get(m.group(1).strip())
                kit = None if add is None else tuple(dict.fromkeys(kit + add))
            elif not line.lstrip().startswith("#") and re.search(r"\bpython3? ", line):
                out.append((kit, step.get("working-directory", "."), line.strip()))
            elif re.search(r"bench/install\.sh|oracle_envs\.sh|micromamba", line):
                kit = None
    return out


class Bare(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.envs = {}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def env(self, kit: tuple[str, ...]) -> dict[str, str]:
        """The environment of a virtual environment that holds these packages of this interpreter and no other."""
        if kit not in self.envs:
            d = Path(self.tmp.name) / ("env-" + "-".join(kit))
            subprocess.run([sys.executable, "-m", "venv", "--without-pip", str(d)], check=True)
            site = next(d.glob("lib/python*/site-packages"))
            for name in kit:
                mod = Path(__import__(name).__file__).parent
                for p in (mod, mod.parent / "_yaml", mod.parent / f"{name}.libs"):
                    if p.is_dir() and (p == mod or name in p.name):
                        (site / p.name).symlink_to(p)
            self.envs[kit] = {**{k: v for k, v in os.environ.items() if not k.startswith("PYTHON")},
                              "PATH": f"{d / 'bin'}{os.pathsep}{os.environ['PATH']}", "PYTHONDONTWRITEBYTECODE": "1",
                              "GITHUB_OUTPUT": str(d / "output"), "MODE": "verify", "WANT": "", "EVENT": "schedule",
                              "SET": "base-a", "GROUP": "r-1of8", "ALLOW": ""}
        return self.envs[kit]

    def tree(self, listed: list[str] | None) -> Path:
        """The part of the tree that a job checks out: hard links, or copies where the disk has none."""
        if listed is None:
            return ROOT
        d = Path(self.tmp.name) / f"tree-{abs(hash(tuple(listed)))}"
        if not d.exists():
            files = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split("\0")
            d.mkdir()
            for f in files:
                if f and held(f, listed) and (ROOT / f).is_file():
                    (d / f).parent.mkdir(parents=True, exist_ok=True)
                    try:
                        os.link(ROOT / f, d / f)
                    except OSError:
                        shutil.copy(ROOT / f, d / f)
        return d

    def run_line(self, kit, cwd, line, root=ROOT):
        return subprocess.run(["bash", "-eo", "pipefail", "-c", line], cwd=root / cwd, env=self.env(kit),
                              capture_output=True, text=True)

    def lacking(self, kit, cwd, line) -> str:
        """The missing module a command stops on, or ''."""
        r = self.run_line(kit, cwd, line)
        m = re.search(r"^(?:ModuleNotFoundError|ImportError): .*$", r.stderr, re.M)
        return m.group(0) if m else ""

    def test_the_environment_is_bare(self):
        self.assertIn("numpy", self.lacking(("yaml",), ".", "python3 -c 'import yaml, numpy'"))
        self.assertIn("yaml", self.lacking((), ".", "python -c 'import yaml'"))

    def test_plant_a_script_that_reaches_numpy(self):
        """The import as it stood: runner/verify.py through a module that needs NumPy to load."""
        d = Path(self.tmp.name) / "plant"
        d.mkdir()
        (d / "spectrum.py").write_text("import numpy as np\n")
        (d / "check.py").write_text("def check():\n    import spectrum\ncheck()\n")
        self.assertIn("numpy", self.lacking(("yaml",), ".", f"python {d / 'check.py'}"))

    def test_the_commands_of_the_planning_jobs_run(self):
        short = set(SHORT)
        for (flow, job), only in RUN.items():
            seen, root = 0, self.tree(sparse(flow, job))
            for kit, cwd, line in job_commands(flow, job):
                if kit is None or (only and not any(o in line for o in only)):
                    continue
                c = re.sub(r"^else (.*); fi$", r"\1", line)
                seen += 1
                short.discard(c)
                with self.subTest(job=f"{flow} {job}", command=c):
                    r = self.run_line(kit, cwd, SHORT.get(c, c), root)
                    self.assertNotRegex(r.stderr, r"ModuleNotFoundError|ImportError")
                    if "golden_audit.py missing" not in c:      # red by itself while rows wait for an update
                        self.assertEqual(r.returncode, 0, r.stderr[-1500:] + r.stdout[-500:])
            self.assertTrue(seen, f"{flow} {job}: no command found")
        self.assertEqual(short, set(), "no job runs these commands any more")

    def test_no_command_of_these_jobs_is_passed_over_unsaid(self):
        for (flow, job), only in RUN.items():
            said = PASSED.get((flow, job), {})
            lines = [line for _kit, _cwd, line in job_commands(flow, job) if only and not any(o in line for o in only)]
            for line in lines:
                self.assertTrue(any(k in line for k in said), f"{flow} {job}: neither run here nor in PASSED: {line}")
            self.assertEqual([k for k in said if not any(k in line for line in lines)], [], f"{flow} {job}")

    def test_plant_the_update_job_without_numpy(self):
        """The job as it stood on 27 December 2026: the manifest audit loads runner/verify.py, and that harness/eigen_terms.py."""
        self.assertIn("numpy", self.lacking(("yaml",), ".", QUICK))

    def test_what_the_other_planning_code_loads_late(self):
        for job, code in LATE.items():
            with self.subTest(job=job):
                kit = () if "machine" in job else ("yaml",)
                r = self.run_line(kit, ".", f"python3 -c 'import sys; sys.path.insert(0, \"scripts\"); {code}'")
                self.assertNotIn("Traceback", r.stderr, r.stderr[-800:])

    def test_a_job_with_a_part_of_the_tree_is_run_in_it(self):
        jobs = {(f.name, j) for f in FLOWS.glob("*.yml") for j in yaml.safe_load(f.read_text())["jobs"] if sparse(f.name, j)}
        self.assertGreater(len(jobs), 2)
        self.assertEqual(jobs, {k for k in RUN if sparse(*k)} | set(NOT_RUN))
        self.assertTrue(all(RUN[k] is None for k in jobs if k in RUN))
        self.assertTrue(all(kit is not None for k in jobs for kit, _cwd, _line in job_commands(*k)))      # no command is passed over

    def test_plant_the_audits_without_harness_derived(self):
        """The list as it stood on 27 December 2026."""
        listed = sparse("oracles.yml", "audits")
        kit = KITS["harness/tools/locks/main.txt PyYAML numpy scipy networkx"]
        line = SHORT["python scripts/scaled_entries.py check"]
        r = self.run_line(kit, ".", line, self.tree([p for p in listed if p != "harness/derived"]))
        self.assertRegex(r.stderr, r"No module named 'derived|cannot import name|derived")
        self.assertNotEqual(r.returncode, 0)

    def test_what_a_sparse_checkout_holds(self):
        for path, there in (("README.md", True), ("a/x.py", True), ("a/b/y/z.py", True), ("a/c/y.py", False), ("ab/x.py", False)):
            self.assertEqual(held(path, ["a/b", "a/t.tsv"]), there, path)

    def test_every_script_of_a_job_without_tools_loads(self):
        """The imports at the head of every script and module such a job calls."""
        todo = {}
        for f in sorted(FLOWS.glob("*.yml")):
            for job in yaml.safe_load(f.read_text())["jobs"]:
                root = self.tree(sparse(f.name, job))
                for kit, cwd, line in job_commands(f.name, job):
                    if kit is None:
                        continue
                    for s in SCRIPT.findall(line):
                        todo.setdefault((kit, "script", (root / cwd / s).resolve(), root), f"{f.name} {job}")
                    for m in MODULE.findall(line):
                        todo.setdefault((kit, "module", m, root), f"{f.name} {job}")
        self.assertGreater(len(todo), 15)
        for (kit, what, name, root), job in todo.items():
            with self.subTest(job=job, name=str(name)):
                if what == "script":
                    code = f"import runpy, sys; sys.path.insert(0, {str(name.parent)!r}); runpy.run_path({str(name)!r}, run_name='loaded')"
                else:
                    code = f"import importlib; importlib.import_module({name!r})"
                r = subprocess.run(["python3", "-c", code], cwd=root, env=self.env(kit), capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, r.stderr[-800:])


if __name__ == "__main__":
    unittest.main()
