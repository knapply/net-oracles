#!/usr/bin/env python3
"""Runnable reproductions of the findings (data/findings.json).

A finding of kind defect says a tool is wrong, so it carries a program that shows it: `reproduction`
(the program, complete: its imports and its input are in it), `reproduction_env` (the environment
that runs it: `main`, an isolated Python environment of harness/oracles/envs, `graph-tool`, `r`,
one of the Java tools, `gephi` and `jgrapht`, `boost`, a C++ program compiled against its headers, or
`octave`, a script for GNU Octave with the pinned Brain Connectivity Toolbox in $BCT) and
`reproduction_output` (what it prints with the versions of the locks: the wrong value and, beside
it, the right one). It also says in one line who meets it, `affected_if`. A convention or a limitation may
carry a program too. What makes a finding a defect is data/findings_rule.md.

A finding that the lock has outgrown stays, with the version that showed it: `fixed_in` names a version without it
and holds what the program prints there (`output`), and with that version or a later one in the lock the program has
to print that: the repair is shown by a run as the defect was, and a defect that comes back is seen.

    python3 scripts/reproductions.py check               # static: no tool needed
    python3 scripts/reproductions.py envs                # the environments that hold one, a JSON list
    python3 scripts/reproductions.py run --env main      # run them and compare what they print
    python3 scripts/reproductions.py run --env main --only F001 --python /path/to/python

`check` refuses a defect without a program, without its output, with a program that does not parse or
uses a name it never defines, or recorded for another version than the lock installs (unless `fixed_in` says what the
repaired version prints, and that is not what the defect printed); a defect without
`affected_if`, or whose texts speak of this repository's own runs, seeds, commits, files or earlier wordings
(a reader outside can use none of them; INTERNAL); and a program that fills in a missing value itself with a
number it is recorded to print, so that the wrong value could be the program's and not the tool's
(own_fallbacks: Katz centrality of the graphblas backend was published as 0 where it returns nothing); and a program
that takes its input from this repository (BORROWED): it writes the input out in full and hands it to the tool itself, so
that no step of ours can have made the error (sna was once blamed for the 0/1 matrix our script gave it). `run` compares
the printed text token by token: numbers within a relative 1e-6 (or 1e-9 absolute), anything else
exactly. The `reproductions` workflow runs both, every environment from its lock.
Standard library only.
"""
from __future__ import annotations

import argparse
import ast
import builtins
import json
import math
import os
import re
import shutil
import subprocess
import sys
import symtable
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FINDINGS = ROOT / "data" / "findings.json"
LOCKS = ROOT / "harness" / "tools" / "locks"
ENVS = ROOT / "harness" / "oracles" / "envs"
KEYS = ("reproduction", "reproduction_env", "reproduction_output")
# tool id -> (lock file, name of its package there), where the two differ from the tool id
PACKAGES = {"networkx": (LOCKS / "main.txt", "networkx"), "pyigraph": (ENVS / "pyigraph.txt", "igraph"),
            "sknetwork": (ENVS / "sknetwork.txt", "scikit-network"),
            "graphblas": (ENVS / "graphblas.txt", "graphblas-algorithms"),
            "gephi": (LOCKS / "downloads.txt", "gephi-toolkit"), "rsiena": (LOCKS / "r.txt", "RSiena"),
            "jgrapht": (LOCKS / "downloads.txt", "jgrapht-core"), "concorr": (LOCKS / "r.txt", "concorR"),
            "graphtool": (LOCKS / "graph-tool.conda.lock", "graph-tool"),
            "boost": (LOCKS / "system-linux-64.conda.lock", "libboost-headers"),
            "bct": (LOCKS / "downloads.txt", "BCT"), "nauty": (ENVS / "pynauty.txt", "pynauty")}
# environment -> the jars of downloads.txt its programs run on (name without its version)
JARS = {"gephi": ("gephi-toolkit",), "jgrapht": ("jgrapht-core", "jgrapht-io", "jheaps", "antlr4-runtime", "apfloat")}
JAVA_FLAGS = ["-Djava.awt.headless=true"]
BCT = "BCT_2019_03_03.zip"
AFFECTED = 260                  # characters of affected_if
# texts of a defect that only this repository's own history explains
INTERNAL = re.compile(r"\bseeds? 2\d{5,}|\bruns? \d{6,}|\b(?:main|commit) [0-9a-f]{7,40}\b|\b(?:harness|scripts|fuzz|runner|data|answers|agreement|bench)/\w"
                      r"|\b[Uu]ntil \d+ [A-Z][a-z]+ 20\d\d|\b[Rr]ecorded as an? |\bmanifest\b|\boracle\b|\bfuzz\b")
TEXTS = ("title", "affected_if", "observed", "expected", "evidence")
FILLS = ("nan", "inf", "-inf", "none", "na")
NUMBER = re.compile(r"[-+]?(?:\d+\.?\d*(?:[eE][-+]?\d+)?|\.\d+(?:[eE][-+]?\d+)?)")
REL, ABS = 1e-6, 1e-9


# what a program would need to take its input from this repository: its modules, its networks, its settings
BORROWED = re.compile(r"\bharness\b|\bfixtures?\b|\bgolden\b|_oracle\b|\bsys\.path\b|\bsource\(|NETORACLES|"
                      r"\bedges\.csv\b|\bmeta\.json\b|^\s*(?:import|from) (?:common|unit|tool_common|runner|fuzz)\b", re.M)


def lock_version(tool: str, env: str) -> str | None:
    """The version of the tool that its lock installs, or None when no lock names it."""
    default = (LOCKS / "r.txt" if env == "r" else LOCKS / "main.txt" if env == "main" else ENVS / f"{env}.txt", tool)
    path, name = PACKAGES.get(tool, default)
    if not path.exists():
        return None
    for line in path.read_text().splitlines():
        m = (re.match(rf"{re.escape(name)}[-_]([\d._]+\d)[-.]", line) if path.name == "downloads.txt"
             else re.search(rf"/{re.escape(name)}-([\d.]+)-[^/]*$", line) if path.name.endswith(".conda.lock")
             else re.match(rf"{re.escape(name)}(?:==|\s+)([\w.+-]+)", line, re.I))
        if m:
            return m.group(1).replace("_", "-")
    return None


def outgrown(f: dict) -> bool:
    """Whether the lock installs the version that `fixed_in` names, or a later one."""
    fixed, want = (f.get("fixed_in") or {}).get("version"), lock_version(f["tool"], f["reproduction_env"])
    a, b = (tuple(map(int, re.findall(r"\d+", v or ""))) for v in (fixed, want))
    return bool(a and b) and b >= a


def expected_output(f: dict) -> str:
    """What the program prints with the version of the lock: the defect, or its repair."""
    return f["fixed_in"]["output"] if outgrown(f) else f["reproduction_output"]


def undefined_names(code: str) -> list[str]:
    """Names a Python program reads and never binds (a missing import, say)."""
    bound, read = set(dir(builtins)) | {"__file__", "__name__"}, set()

    def walk(t):
        for s in t.get_symbols():
            if t.get_type() == "module" or s.is_global():
                if s.is_assigned() or s.is_imported() or s.is_namespace():
                    bound.add(s.get_name())
                elif s.is_referenced():
                    read.add(s.get_name())
        for c in t.get_children():
            walk(c)
    walk(symtable.symtable(code, "reproduction", "exec"))
    return sorted(read - bound)


# module -> the package that installs it, where the names differ
INSTALLS = {"bct": "bctpy", "sknetwork": "scikit-network"}


def not_installed(code: str, lock: Path) -> list[str]:
    """The packages that the program imports and the lock of its environment does not install."""
    names: set[str] = set()
    for n in ast.walk(ast.parse(code)):
        names |= {a.name for a in n.names} if isinstance(n, ast.Import) else {n.module or ""} if isinstance(n, ast.ImportFrom) else set()
    has = {m.lower() for m in re.findall(r"(?m)^([\w.-]+)==", lock.read_text())}
    return sorted(m for m in {x.partition(".")[0] for x in names} - set(sys.stdlib_module_names) if INSTALLS.get(m, m).lower() not in has)


def literal(n: ast.AST | None) -> str | None:
    """The number, or the word for a missing value, that an expression is."""
    if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
        x = literal(n.operand)
        return x and "-" + x
    if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "float" and n.args:
        return literal(n.args[0])
    if isinstance(n, ast.Constant):
        if n.value is None or isinstance(n.value, (int, float)) and not isinstance(n.value, bool):
            return str(n.value)
        if isinstance(n.value, str) and (n.value.lower() in FILLS or NUMBER.fullmatch(n.value)):
            return n.value
    if isinstance(n, ast.Attribute) and n.attr in ("nan", "inf"):
        return n.attr
    return None


def fallbacks(code: str, env: str) -> set[str]:
    """What a program writes in place of a value the tool did not give."""
    if env in JARS or env == "boost":
        return {x for g in re.findall(r"getOrDefault\([^;]*?,\s*(-?[\d.]+)\)|[!=]= *null *\? *(?:(-?[\d.]+) *:|[^:;]*: *(-?[\d.]+))"
                                      r"|value_or\((-?[\d.]+)\)", code) for x in g if x}
    if env in ("r", "octave"):
        c = r"(-?[\d.]+|NA|NaN|Inf)"
        return {x for g in re.findall(rf"error\s*=\s*function\(\w*\)\s*\{{?\s*{c}|is\.(?:na|nan|null)\([^()]*\),\s*{c}"
                                      rf"|%\|\|%\s*{c}|is\.null\([^()]*\)\)\s*{c}", code) for x in g if x}
    found = set()
    for n in ast.walk(ast.parse(code)):
        if isinstance(n, ast.IfExp) and any(isinstance(x, (ast.In, ast.NotIn, ast.Is, ast.IsNot)) for x in ast.walk(n.test)):
            found |= {literal(n.body), literal(n.orelse)}
        elif isinstance(n, ast.BoolOp) and isinstance(n.op, ast.Or):
            found.add(literal(n.values[-1]))
        elif isinstance(n, ast.Call):
            name = getattr(n.func, "attr", getattr(n.func, "id", ""))
            if name in ("get", "pop", "next", "setdefault") and len(n.args) == 2:
                found.add(literal(n.args[1]))
            elif name == "getattr" and len(n.args) == 3:
                found.add(literal(n.args[2]))
            elif name == "nan_to_num":
                found.add("0.0")
        elif isinstance(n, ast.ExceptHandler):
            for s in ast.walk(n):
                if isinstance(s, (ast.Assign, ast.Return)):
                    found.add(literal(s.value))
                elif isinstance(s, ast.Call) and getattr(s.func, "id", getattr(s.func, "attr", "")) in ("print", "append"):
                    found |= {literal(a) for a in s.args}
    return found - {None}


def own_fallbacks(code: str, env: str, output: str) -> list[str]:
    """The fallbacks of the program that stand in its recorded output."""
    words = {w.lower() for w in re.findall(r"[-\w.]+", output)}
    numbers = {float(x) for x in NUMBER.findall(output)}
    return sorted(x for x in fallbacks(code, env)
                  if (x.lower() in words if x.lower().lstrip("-") in FILLS else float(x) in numbers))


def problems_of(f: dict) -> list[str]:
    code, env, output = (f.get(k) for k in KEYS)
    out = []
    affected = f.get("affected_if")
    if f["kind"] == "defect":
        if not affected:
            out.append("a defect says who meets it (affected_if)")
        elif not affected.startswith("you ") or "\n" in affected or len(affected) > AFFECTED or affected.endswith("."):
            out.append(f"affected_if is one line of at most {AFFECTED} characters that completes 'You are affected if'")
        for k in TEXTS:
            m = INTERNAL.search(f.get(k) or "")
            if m:
                out.append(f"{k} speaks of this repository's own work: {m.group(0)!r}")
    elif affected is not None:
        out.append("affected_if belongs to a defect")
    why = f.get("no_program")
    if code and why is not None:
        out.append("no_program beside a program")
    if not code and f["kind"] != "defect" and (not why or "\n" in why or not 20 <= len(why) <= AFFECTED):
        out.append(f"a finding without a program says why in one line of at most {AFFECTED} characters (no_program)")
    if not code:
        if f["kind"] == "defect":
            out.append("a defect needs a runnable reproduction")
        return out + [f"{k} without a reproduction" for k in KEYS[1:] if f.get(k) is not None]
    if f["kind"] == "defect" and f["status"] != "reproduced":
        out.append(f"a defect with a reproduction has status reproduced, not {f['status']}")
    if env is None or output is None:
        return out + ["a reproduction needs reproduction_env and reproduction_output"]
    if not any(c.isalnum() for c in output):
        out.append("reproduction_output is empty: the program must print what it shows")
    if env not in ("main", "r", "graph-tool", "boost", "octave", *JARS) and not (ENVS / f"{env}.txt").exists():
        return out + [f"unknown reproduction_env {env!r}"]
    if env in JARS:
        if "public class Repro" not in code or "static void main" not in code:
            out.append("a Java reproduction is a class Repro with a main method")
    elif env == "boost":
        if "#include <boost/" not in code or not re.search(r"\bint main\(", code) or "cout" not in code:
            out.append("a C++ reproduction includes a header of Boost, has a main function and prints")
    elif env == "octave":
        if "getenv('BCT')" not in code or "printf(" not in code:
            out.append("an Octave reproduction adds the toolbox in $BCT to its path and prints")
    elif env == "r":
        if not re.search(r"\blibrary\(|::", code) or not re.search(r"\b(?:print|cat)\(", code):
            out.append("an R reproduction loads its package and prints")
    else:
        try:
            ast.parse(code)
        except SyntaxError as e:
            return out + [f"the program does not parse: {e}"]
        lock = PACKAGES.get(f["tool"], (None,))[0]
        here = LOCKS / "main.txt" if env == "main" else ENVS / f"{env}.txt"
        if lock and env != "graph-tool" and lock != here:
            out.append(f"the environment {env} does not install {f['tool']}: {lock.name} does")
        absent = not_installed(code, here) if env != "graph-tool" else []
        if absent:
            out.append(f"the environment {env} does not install {', '.join(absent)}, which the program imports")
        missing = undefined_names(code)
        if missing:
            out.append(f"the program never defines {', '.join(missing)}")
        if not any(isinstance(n, ast.Call) and getattr(n.func, "id", "") == "print" for n in ast.walk(ast.parse(code))):
            out.append("the program prints nothing")
    borrowed = BORROWED.search(code)
    if borrowed:
        out.append(f"the program takes something from this repository ({borrowed.group(0).strip()}): write its input out in full")
    own = own_fallbacks(code, env, output)
    if own:
        out.append(f"the program itself writes {', '.join(own)} where the tool gives no value, and prints it")
    want = lock_version(f["tool"], env)
    if want is None:
        out.append(f"no lock names the tool {f['tool']}")
    elif outgrown(f):
        fixed = f["fixed_in"].get("output")
        if not fixed:
            out.append(f"the lock installs {want}, which no longer shows it: fixed_in needs the output of the program there")
        elif same(fixed, output):
            out.append("fixed_in.output is what the defect printed: the program does not show the repair")
    elif not re.search(rf"(?<![\d.]){re.escape(want)}(?![\d.]*\d)", f["version"]):
        out.append(f"recorded for version {f['version']!r}, the lock installs {want}: run it again and record that version")
    return out


def check(findings: list[dict]) -> list[str]:
    return [f"{f['id']}: {p}" for f in findings for p in problems_of(f)]


def same(got: str, want: str) -> bool:
    a, b = ([ln.rstrip() for ln in t.strip().splitlines()] for t in (got, want))
    if len(a) != len(b):
        return False
    for x, y in zip(a, b):
        if [" ".join(p.split()) for p in NUMBER.split(x)] != [" ".join(p.split()) for p in NUMBER.split(y)]:
            return False
        for u, v in zip(NUMBER.findall(x), NUMBER.findall(y)):
            if not math.isclose(float(u), float(v), rel_tol=REL, abs_tol=ABS):
                return False
    return True


def jar_file(name: str) -> str:
    """The file of downloads.txt that holds the jar: `NAME-VERSION.jar` or `NAME-VERSION-all.jar`."""
    lines = (LOCKS / "downloads.txt").read_text().splitlines()
    return next(ln.split()[0] for ln in lines if re.match(rf"{re.escape(name)}-[\d.]+(-all)?\.jar\s", ln))


def octave_home() -> Path | None:
    """The prefix of the octave on the PATH: the directory above its bin."""
    found = shutil.which("octave")
    return Path(found).absolute().parent.parent if found else None


def fetched(name: str) -> str:
    """The path of a file of downloads.txt, fetched and checked against its sha256."""
    return subprocess.run([sys.executable, str(ROOT / "harness" / "tools" / "pinned_fetch.py"), name],
                          capture_output=True, text=True, check=True).stdout.split()[-1]


def command(env: str, path: Path, python: str | None) -> list[str]:
    if env == "r":
        return ["Rscript", str(path)]
    if env in JARS:
        jars = [fetched(jar_file(j)) for j in JARS[env]]
        return ["java", *JAVA_FLAGS, "-cp", os.pathsep.join(jars), str(path)]
    if env == "octave":
        with zipfile.ZipFile(fetched(BCT)) as z:
            z.extractall(path.parent / "bct")
        return ["octave", "--no-gui", "--quiet", str(path)]
    if env == "boost":              # g++ and the headers of harness/tools/oracle_env.sh, or those of the machine
        home = Path(os.environ.get("ORACLE_ENV", Path.home() / ".cache" / "oracle-env"))
        own = [f"-isystem{home}/include"] if (home / "include" / "boost" / "graph").exists() else []
        subprocess.run([os.environ.get("CXX", "g++"), "-std=c++17", "-O1", *own, str(path), "-o", str(path.with_suffix(""))],
                       check=True)
        return [str(path.with_suffix(""))]
    if python is None and env != "main":
        home = Path(os.environ.get("NETORACLES_ORACLE_ENVS", Path.home() / "oracle-envs"))
        python = str(home / env / "bin" / "python")
    return [python or sys.executable, str(path)]


def run_one(f: dict, python: str | None = None, timeout: float = 600) -> tuple[bool | None, str, str]:
    """(it prints what is recorded, stdout, stderr) of one finding's program; None in place of the first where it could not run."""
    env = f["reproduction_env"]
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / ("Repro.java" if env in JARS else {"r": "repro.R", "boost": "repro.cpp", "octave": "repro.m"}.get(env, "repro.py"))
        path.write_text(f["reproduction"] + "\n")
        # one BLAS thread and one hash seed: the program must print the same everywhere
        e = dict(os.environ, PYTHONHASHSEED="0", OPENBLAS_NUM_THREADS="1", BCT=str(Path(d) / "bct"))
        if env == "octave" and octave_home():     # conda's Octave needs its prefix told, or it finds none of its own functions
            e["OCTAVE_HOME"] = str(octave_home())
        try:
            p = subprocess.run(command(env, path, python), cwd=d, env=e, capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            return False, "", f"no answer within {timeout:g} s"
        except (OSError, subprocess.CalledProcessError) as x:       # no interpreter, or a program that does not compile
            return None, "", str(x)
        if p.returncode and not p.stdout.strip():                   # it ended before it printed anything
            return None, "", p.stderr or f"exit status {p.returncode}"
        return p.returncode == 0 and same(p.stdout, expected_output(f)), p.stdout, p.stderr


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check")
    sub.add_parser("envs")
    r = sub.add_parser("run")
    r.add_argument("--env", required=True)
    r.add_argument("--only", nargs="*", help="finding ids")
    r.add_argument("--python", help="the interpreter of a Python environment (default: $NETORACLES_ORACLE_ENVS/ENV)")
    a = ap.parse_args(argv)
    findings = json.loads(FINDINGS.read_text())
    if a.cmd == "envs":
        print(json.dumps(sorted({f["reproduction_env"] for f in findings if f.get("reproduction_env")})))
        return 0
    if a.cmd == "check":
        bad = check(findings)
        defects = [f for f in findings if f["kind"] == "defect"]
        print("\n".join(bad))
        print(f"{len(defects)} defects, {sum(bool(f.get('reproduction_output')) for f in defects)} with a runnable "
              f"reproduction; {len(bad)} problem(s)")
        return 1 if bad else 0
    todo = [f for f in findings if f.get("reproduction_env") == a.env and (not a.only or f["id"] in a.only)]
    failed, idle = [], []
    for f in todo:
        ok, out, err = run_one(f, a.python)
        word = f"no longer shown, fixed in {f['fixed_in']['version']}" if outgrown(f) else "reproduced"
        print(f"== {f['id']} {f['tool']} {f['version']}: {word if ok else 'COULD NOT RUN' if ok is None else 'NOT AS RECORDED'}")
        print(out.rstrip())
        if not ok:
            (idle if ok is None else failed).append(f["id"])
            print(f"-- recorded:\n{expected_output(f)}\n-- stderr:\n{err[-3000:]}")
    print(f"{len(todo)} reproductions in {a.env}, {len(failed)} not as recorded {' '.join(failed)}, "
          f"{len(idle)} could not run {' '.join(idle)}")
    return 1 if failed or idle or not todo else 0


if __name__ == "__main__":
    sys.exit(main())
