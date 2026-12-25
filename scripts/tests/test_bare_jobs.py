"""The hosted jobs that install no tool, or only PyYAML or the packs' readers, run without what they lack: each
job's Python commands start in an empty virtual environment that holds just what the workflow installs before
them. On 24 December 2026 the oracles workflow's `plan` job (PyYAML alone) reached NumPy through
runner/verify.py, so no update could have started, and every test, run where NumPy is installed, passed."""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent.parent
FLOWS = ROOT / ".github" / "workflows"
# what an install line brings, as far as this checkout can stand in for it; any other install is a job with tools
KITS = {"harness/tools/locks/main.txt PyYAML": ("yaml",), "tools/locks/main.txt PyYAML": ("yaml",),
        "packs/requirements.txt": ("yaml", "zstandard", "numpy")}
SCRIPT = re.compile(r"\bpython3? ((?:harness/|scripts/|runner/|bench/|watch/|fuzz/|sizes/|tools/)?[\w/]+\.py)\b")
MODULE = re.compile(r"\bpython3? -m ((?:runner|fuzz)[\w.]*)")
# Commands without network, artifacts or a checkout's history, run as the workflow has them: (workflow, job): steps' text
RUN = {("oracles.yml", "plan"): None,        # None: every Python command of the job but the install
       ("oracles.yml", "audits"): None,
       ("pages.yml", "build"): None,
       ("reproductions.yml", "plan"): ("reproductions.py",),     # scripts/opened.py reads the record of the job itself
       ("oracles.yml", "run"): ("oracle_jobs.py needs",),
       ("oracles.yml", "update"): ("guard-sized",),
       ("platforms.yml", "oracles"): ("scripts/platforms.py groups",)}
# What the PyYAML jobs do with a run's artifacts, on the tree as it is: they load late what they use
LATE = {"oracles.yml run: provenance.py machine": "import provenance as p; p.machine(\"r-1of8\", dict(GITHUB_RUN_ID=\"1\", GITHUB_SHA=40 * \"a\"))",
        "oracles.yml update: provenance.py record": "import provenance as p; p.waits(p.ROOT)",
        "oracles.yml unwritten: golden_audit.py unwritten": "import golden_audit as g; g.main([\"unwritten\", \"--groups\", \"[]\", \"/dev/null\"])"}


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

    def run_line(self, kit, cwd, line):
        return subprocess.run(["bash", "-eo", "pipefail", "-c", line], cwd=ROOT / cwd, env=self.env(kit),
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
        for (flow, job), only in RUN.items():
            seen = 0
            for kit, cwd, line in job_commands(flow, job):
                if kit is None or (only and not any(o in line for o in only)):
                    continue
                c = re.sub(r"^else (.*); fi$", r"\1", line)
                seen += 1
                with self.subTest(job=f"{flow} {job}", command=c):
                    r = self.run_line(kit, cwd, c)
                    self.assertNotRegex(r.stderr, r"ModuleNotFoundError|ImportError")
                    if "golden_audit.py missing" not in c:      # red by itself while rows wait for an update
                        self.assertEqual(r.returncode, 0, r.stderr[-1500:] + r.stdout[-500:])
            self.assertTrue(seen, f"{flow} {job}: no command found")

    def test_what_the_other_planning_code_loads_late(self):
        for job, code in LATE.items():
            with self.subTest(job=job):
                kit = () if "machine" in job else ("yaml",)
                r = self.run_line(kit, ".", f"python3 -c 'import sys; sys.path.insert(0, \"scripts\"); {code}'")
                self.assertNotIn("Traceback", r.stderr, r.stderr[-800:])

    def test_every_script_of_a_job_without_tools_loads(self):
        """The imports at the head of every script and module such a job calls."""
        todo = {}
        for f in sorted(FLOWS.glob("*.yml")):
            for job in yaml.safe_load(f.read_text())["jobs"]:
                for kit, cwd, line in job_commands(f.name, job):
                    if kit is None:
                        continue
                    for s in SCRIPT.findall(line):
                        todo.setdefault((kit, "script", (ROOT / cwd / s).resolve()), f"{f.name} {job}")
                    for m in MODULE.findall(line):
                        todo.setdefault((kit, "module", m), f"{f.name} {job}")
        self.assertGreater(len(todo), 15)
        for (kit, what, name), job in todo.items():
            with self.subTest(job=job, name=str(name)):
                if what == "script":
                    code = f"import runpy, sys; sys.path.insert(0, {str(name.parent)!r}); runpy.run_path({str(name)!r}, run_name='loaded')"
                else:
                    code = f"import importlib; importlib.import_module({name!r})"
                r = subprocess.run(["python3", "-c", code], cwd=ROOT, env=self.env(kit), capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, r.stderr[-800:])


if __name__ == "__main__":
    unittest.main()
