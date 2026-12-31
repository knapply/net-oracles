"""Every job of the bench workflow installs what its steps import, for every graph group and every tool.

The steps are run, in order, with stand-ins for python, Rscript, pip, conda and the network that only write down
how they were called: what is installed and which script is started with which arguments comes from the workflow
and bench/install.sh themselves. What a script needs is read from the source: its imports and those of the
modules it imports, the import inside one branch of the generator (NetworKit, for the LFR graphs) only where a
graph of that family is asked for, and the adapters of the tools it is told to run."""
import ast
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest

import yaml

BENCH = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(BENCH)
WORKFLOW = os.path.join(ROOT, ".github", "workflows", "bench.yml")
# what a distribution brings under another name than its own
BRINGS = {"pyyaml": {"yaml"}, "graphblas-algorithms": {"graphblas_algorithms", "graphblas"}, "nx-parallel": {"nx_parallel"}}
LAZY = {"networkx": {"scipy"}}  # imported by the tool in the middle of a call (PageRank)
STUB = """#!%s
import json, os, sys
name = os.path.basename(sys.argv[0])
with open(os.environ["CALLS"], "a") as f:
    f.write(json.dumps([os.environ.get("STUB_AS") or name] + sys.argv[1:]) + "\\n")
"""
BASH = """#!/bin/sh
case "$1" in
  */micromamba.sh) cp "$STUBS/python" "$2"; mkdir -p "$RUNNER_TEMP/mamba/envs/gt/bin"; cp "$STUBS/python" "$RUNNER_TEMP/mamba/envs/gt/bin/python";;
  *) exec /bin/bash "$@";;
esac
"""


def read(*path):
    with open(os.path.join(BENCH, *path)) as f:
        return f.read()


GRAPHS = yaml.safe_load(read("graphs.yaml"))
EXCLUDED = yaml.safe_load(read("measures.yaml"))["timing_exclude"]


PACKAGE = "runner"  # the one package of the repository that the scripts import by its name
FOLDER = "harness"  # its modules are also imported as harness.NAME, from the root of the repository

# Starts itself in a process of its own, and only there are its functions' packages (scipy) imported: who imports it needs none of
# them. That the page build does not start it either is shown below by a build in which each is refused.
PROGRAM = os.path.join(ROOT, PACKAGE, "program.py")
REFUSE = """
import os, sys
class Refused:
    def find_spec(self, name, path=None, target=None):
        if name.split(".")[0] in os.environ["REFUSED"].split():
            with open(os.environ["ASKED"], "a") as f:
                f.write(name + "\\n")
            raise ModuleNotFoundError(name)
sys.meta_path.insert(0, Refused())
"""


def names_of(node):
    for x in ast.walk(node):
        if isinstance(x, ast.Import):
            yield from (a.name if a.name.split(".")[0] in (PACKAGE, FOLDER) else a.name.split(".")[0] for a in x.names)
        elif isinstance(x, ast.ImportFrom) and x.level == 1:  # inside the package
            yield from ([f"{PACKAGE}.{x.module}"] if x.module else [f"{PACKAGE}.{a.name}" for a in x.names])
        elif isinstance(x, ast.ImportFrom) and x.module and not x.level:
            if x.module == PACKAGE:
                yield from (f"{PACKAGE}.{a.name}" for a in x.names)
            else:
                yield x.module if x.module.startswith((PACKAGE + ".", FOLDER + ".")) else x.module.split(".")[0]


def local(module, home):
    if module.split(".")[0] == PACKAGE:  # a module of it, or a name that the package itself defines
        p = os.path.join(ROOT, *module.split(".")) + ".py"
        return p if os.path.isfile(p) else os.path.join(ROOT, PACKAGE, "__init__.py")
    if module.startswith(FOLDER + "."):  # one that is not there stays a name that nothing installs
        p = os.path.join(ROOT, *module.split(".")) + ".py"
        return p if os.path.isfile(p) else None
    if module == "gapbs":  # the one adapter without a tool of its name on PyPI
        home = os.path.join(BENCH, "adapters")
    return next((p for d in (home, BENCH, os.path.join(BENCH, "example_candidate"), os.path.join(ROOT, "scripts"),
                                 *(os.path.join(ROOT, "harness", x) for x in ("", "tools", "sizes"))) for p in [os.path.join(d, module + ".py")] if os.path.isfile(p)), None)


def branches():
    """{family: the modules only its branch of graphs.generate imports}"""
    out = {}
    for x in ast.walk(ast.parse(read("graphs.py"))):
        if isinstance(x, ast.If) and isinstance(x.test, ast.Compare) and getattr(x.test.left, "id", "") == "family":
            for c in ast.walk(x.test.comparators[0]):
                if isinstance(c, ast.Constant):
                    out[c.value] = {n for s in x.body for n in names_of(s)}
    return out


def python_needs(path, families=()):
    """The modules, not of the repository and not of Python, that the file at `path` can import."""
    seen, todo, need = set(), [path], set()
    by_family = branches()
    while todo:
        p = todo.pop()
        if p in seen:
            continue
        seen.add(p)
        with open(p) as f:
            tree = ast.parse(f.read())
        if p == PROGRAM and p != path:
            tree.body = [x for x in tree.body if not isinstance(x, ast.FunctionDef)]
        found = set(names_of(tree))
        if os.path.basename(p) == "graphs.py":
            found -= set().union(*by_family.values()) - {"numpy"}
            found |= set().union(*(by_family.get(x, set()) for x in families))
        for m in found - set(sys.stdlib_module_names):
            home = None if os.path.dirname(p).endswith("adapters") and m + ".py" == os.path.basename(p) else local(m, os.path.dirname(p))
            if home:
                todo.append(home)
            else:
                need.add(m)
    return need


def r_needs(path):
    text = read(path)
    if os.path.basename(path).rsplit(".", 1)[0] in EXCLUDED:  # its one use of a package is the network object of the fits
        text += read("adapters", "common.R")
    return set(re.findall(r"library\((\w+)\)", text) + re.findall(r"(?<![\w.])([A-Za-z]\w+)::", text)) - {"utils", "stats", "methods", "parallel"}


def tool_needs(tool):
    """(python modules, R packages) of an adapter; graph-tool's run in an interpreter of their own."""
    if os.path.exists(os.path.join(BENCH, "adapters", tool + ".R")):
        return set(), r_needs(os.path.join("adapters", tool + ".R"))
    need = python_needs(os.path.join(BENCH, "adapters", tool + ".py"))
    need |= {m for d in re.findall(r'^    package = "([^"]+)"', read("adapters", tool + ".py"), re.M) for m in BRINGS[d]}
    for t, more in LAZY.items():
        need |= more if t in need else set()
    return need, set()


def script_needs(args):
    """(python modules, R packages) of `python ARGS`, in the terms of the repository's scripts."""
    if args[0] == "-c":
        return set(names_of(ast.parse(args[1]))), set()
    if args[:3] == ["scripts/parts.py", "all", "bench"]:
        d, need = os.path.join(BENCH, "tests"), set()
        for f in sorted(os.listdir(d)):
            if f.startswith("test_") and f.endswith(".py"):
                with open(os.path.join(d, f)) as h:
                    text = h.read()
                need |= python_needs(os.path.join(d, f), ["dgnm"])
                for tool in re.findall(r'\.(?:make|hold)\((?:self, )?"(\w+)"', text):
                    need |= tool_needs(tool)[0]
        return need - {"graph_tool"}, set()  # graph-tool is not on PyPI: its test is skipped where it is missing
    script = os.path.join(ROOT, args[0])

    def option(name):
        return args[args.index(name) + 1] if name in args else None
    group = GRAPHS["groups"][option("--group")] if option("--group") else {}
    graphs = group.get("graphs", []) + (option("--graphs") or "").split(",")
    tools = option("--tools").split(",") if option("--tools") else [option("--tool")] if option("--tool") else group.get("tools", [])
    base = os.path.basename(script)
    if base == "rounds.py" and not tools:
        tools = [f.rsplit(".", 1)[0] for f in sorted(os.listdir(os.path.join(BENCH, "adapters")))
                 if f.endswith((".py", ".R")) and f not in ("common.R", "_template.py") and f.rsplit(".", 1)[0] not in EXCLUDED]
    if base == "smoke.py":
        with open(script) as f:
            smoke = {t.targets[0].id: ast.literal_eval(t.value) for t in ast.parse(f.read()).body
                     if isinstance(t, ast.Assign) and getattr(t.targets[0], "id", "") in ("GRAPHS", "MODEL_GRAPHS")}
        graphs = smoke["MODEL_GRAPHS"].get(tools[0], smoke["GRAPHS"]).split(",")
    if base == "selftest.py":
        text = read("selftest.py")
        graphs = [g for g in GRAPHS["graphs"] if re.search(rf"\b{g}\b", text)] + GRAPHS["groups"]["plants"]["graphs"]
        tools = [t for t in ("networkx", "pyigraph", "networkit", "graphblas") if re.search(rf'"--tools", "[^"]*\b{t}\b', text)]
    families = {GRAPHS["graphs"][g].get("family") for g in graphs if g}
    need, r = python_needs(script, families), set()
    if "rdata" in families and base != "reference.py":
        r |= r_needs(os.path.join("data", "export_statnet.R"))
    for t in tools:
        p, q = tool_needs(t)
        need, r = need | p, r | q
    return need, r


def holds(cond, matrix):
    """The `if` of a step for one matrix entry, in the forms this workflow uses."""
    cond = re.sub(r"^\$\{\{|\}\}$", "", str(cond)).strip()
    m = re.fullmatch(r"matrix\.(\w+) (==|!=) '(\w+)'", cond)
    if m:
        return (matrix[m[1]] == m[3]) == (m[2] == "==")
    m = re.fullmatch(r"contains\(fromJSON\('(\[.*\])'\), matrix\.(\w+)\)", cond)
    if m:
        return matrix[m[2]] in json.loads(m[1])
    if cond in ("always()", "!cancelled()") or cond.startswith("github.ref == 'refs/heads/main'"):
        return True
    raise AssertionError("this test does not know the condition: " + cond)


def calls_of(job, matrix):
    """What the steps of a job start, in order: [program, arguments...]; ["setup-r"] for the action."""
    out = []
    with tempfile.TemporaryDirectory() as d:
        stubs, work = os.path.join(d, "stubs"), os.path.join(d, "work")
        os.makedirs(stubs)
        os.makedirs(work)
        for x in os.listdir(ROOT):
            if x != ".git":
                os.symlink(os.path.join(ROOT, x), os.path.join(work, x))
        for name in ("python", "python3", "pip", "Rscript", "sudo", "git", "gh", "curl", "wget"):
            with open(os.path.join(stubs, name), "w") as f:
                f.write(STUB % sys.executable)
        with open(os.path.join(stubs, "bash"), "w") as f:
            f.write(BASH)
        for x in os.listdir(stubs):
            os.chmod(os.path.join(stubs, x), 0o755)
        calls, env_file = os.path.join(d, "calls"), os.path.join(d, "env")
        env = {"PATH": stubs + ":/usr/bin:/bin", "CALLS": calls, "STUBS": stubs, "HOME": d, "RUNNER_TEMP": d, "GITHUB_ENV": env_file,
               "GITHUB_STEP_SUMMARY": os.path.join(d, "summary"), "BENCH_CACHE": os.path.join(d, "cache")}
        for step in job["steps"]:
            if "if" in step and not holds(step["if"], matrix):
                continue
            if step.get("uses", "").startswith("r-lib/actions/setup-r@"):
                out.append(["setup-r"])
            if "run" not in step:
                continue
            text = re.sub(r"\$\{\{ *matrix\.(\w+) *\}\}", lambda m: matrix[m[1]], step["run"])
            text = re.sub(r"\$\{\{.*?\}\}", "7", text)
            open(calls, "w").close()
            if os.path.exists(env_file):
                with open(env_file) as f:
                    env |= dict(ln.rstrip("\n").split("=", 1) for ln in f if "=" in ln)
            # no -e: a stand-in makes no files for the commands after it
            subprocess.run(["/bin/bash", "-c", text], cwd=work, env=env, capture_output=True, timeout=120)
            with open(calls) as f:
                out += [json.loads(ln) for ln in f]
    return out


def missing(job, matrix):
    """What the steps of a job import and no earlier step installed."""
    have, r_have, conda, setup_r, bad, started = set(), set(), False, False, [], 0
    for name, *args in calls_of(job, matrix):
        if name == "setup-r":
            setup_r = True
        elif name in ("python", "python3") and args[:3] == ["-m", "pip", "install"]:
            for d in args[3:]:
                if not d.startswith("-"):
                    d = re.split(r"[=<>\[]", d)[0].lower()
                    have |= BRINGS.get(d, {d})
        elif name in ("python", "python3") and args[:2] == ["harness/tools/pip_lock.py", "install"] and args[3:]:
            # the packages named of a lock, which has to pin them
            with open(os.path.join(ROOT, args[2])) as f:
                pinned = {ln.split("==")[0].lower() for ln in f if "==" in ln}
            for d in (x.lower() for x in args[3:]):
                have |= BRINGS.get(d, {d}) if d in pinned else set()
        elif name == "Rscript" and "install.packages(" in args[-1]:
            r_have |= set(re.findall(r'"(\w+)"', args[-1])) if setup_r else set()
        elif name == "micromamba":
            conda = "harness/tools/locks/graph-tool.conda.lock" in args
        elif name in ("python", "python3") and args:
            started += 1
            need, r_need = script_needs(args)
            lack = need - have - ({"graph_tool"} if conda else set())
            bad += [f"{' '.join(args[:4])}: {m}" for m in sorted(lack)] + [f"{' '.join(args[:4])}: R package {m}" for m in sorted(r_need - r_have)]
    return bad, started


def entries(job):
    m = (job.get("strategy") or {}).get("matrix") or {}
    if "tool" in m:
        return [{"tool": t} for t in m["tool"]]
    if "group" in m:
        return [{"group": g, "replicate": "r1"} for g in GRAPHS["groups"] if g != "plants"]
    return [{}]


@unittest.skipUnless(sys.platform == "linux", "runs the workflow's shell")
class Installs(unittest.TestCase):
    def setUp(self):
        with open(WORKFLOW) as f:
            self.jobs = yaml.safe_load(f)["jobs"]

    def test_the_pages_are_built_without_the_packages_of_a_program_of_its_own(self):
        with open(PROGRAM) as f:
            away = set(names_of(ast.parse(f.read()))) - set(sys.stdlib_module_names) - {"numpy", PACKAGE + ".config"}
        self.assertEqual(away, {"scipy"})
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "sitecustomize.py"), "w") as f:
                f.write(REFUSE)
            asked = os.path.join(d, "asked")
            env = os.environ | {"PYTHONPATH": d, "REFUSED": " ".join(sorted(away)), "ASKED": asked}
            r = subprocess.run([sys.executable, "-B", "-c", "import scipy"], env=env, capture_output=True, text=True)
            self.assertTrue(r.returncode and os.path.exists(asked))     # it is refused, and written down
            os.remove(asked)
            r = subprocess.run([sys.executable, "-B", "scripts/build.py", "--check"], cwd=ROOT, env=env, capture_output=True, text=True)
            self.assertEqual((r.returncode, os.path.exists(asked)), (0, False), r.stdout[-500:] + r.stderr[-500:])

    def test_every_job_installs_what_its_steps_import(self):
        for name, job in self.jobs.items():
            for matrix in entries(job):
                with self.subTest(job=name, **matrix):
                    bad, started = missing(job, matrix)
                    self.assertEqual(bad, [])
                    self.assertGreater(started, 0 if matrix.get("group") != "statnet" or name != "references" else -1)

    def test_the_default_groups_are_those_checked(self):
        with open(WORKFLOW) as f:
            for groups in re.findall(r"'(\[\"d8\".*?\])'", f.read()):
                self.assertLessEqual(set(json.loads(groups)), {m["group"] for m in entries(self.jobs["group"])})

    def lacks(self, name, matrix, old, new):
        job = json.loads(json.dumps(self.jobs[name]))
        text = json.dumps(job)
        self.assertIn(old, text)
        return missing(json.loads(text.replace(old, new)), matrix)[0]

    def test_each_kind_of_gap_is_found(self):
        r1 = {"replicate": "r1"}
        # the runs of 24 December 2026: the references of g12, then the unit tests
        self.assertEqual(self.lacks("references", {"group": "g12"}, " networkit", " networkx"), ["bench/reference.py --group g12 --cache: networkit"])
        self.assertEqual(self.lacks("references", {"group": "d8"}, " networkit", " networkx"), [])
        self.assertIn("scripts/parts.py all bench: graphblas", self.lacks("selftest", {}, " graphblas nx_parallel", ""))
        self.assertTrue(self.lacks("group", {"group": "g14"} | r1, " igraph sna", " igraph"))
        self.assertTrue(self.lacks("group", {"group": "statnet"} | r1, "network ergm latentnet tergm rsiena", "networkx"))
        self.assertTrue(self.lacks("smoke", {"tool": "igraph"}, '\\"igraph\\",', ""))
        self.assertTrue(self.lacks("publish", {}, "requirements.txt numpy pyyaml zstandard", "requirements.txt numpy zstandard"))
        self.assertTrue(self.lacks("publish", {}, "requirements.txt numpy pyyaml zstandard", "requirements.txt numpy pyyaml"))
        self.assertTrue(self.lacks("publish", {}, "requirements.txt numpy pyyaml zstandard", "requirements.txt numpy pyyamls zstandard"))
        # a module of harness/ is found by its file, and one that is not there is no module of the repository
        self.assertTrue(local("harness.eigen_terms", BENCH).endswith("eigen_terms.py"))
        self.assertIsNone(local("harness.no_such_module", BENCH))


if __name__ == "__main__":
    unittest.main()
