#!/usr/bin/env python3
"""Runnable reproductions of the findings (data/findings.json).

A finding of kind defect says a tool is wrong, so it carries a program that shows it: `reproduction`
(the program, complete: its imports and its input are in it), `reproduction_env` (the environment
that runs it: `main`, an isolated Python environment of harness/oracles/envs, `graph-tool`, `r`,
one of the Java tools, `gephi` and `jgrapht`, or `boost`, a C++ program compiled against its headers) and
`reproduction_output` (what it prints with the versions of the locks: the wrong value and, beside
it, the right one). A convention or a limitation may carry one too.

    python3 scripts/reproductions.py check               # static: no tool needed
    python3 scripts/reproductions.py envs                # the environments that hold one, a JSON list
    python3 scripts/reproductions.py run --env main      # run them and compare what they print
    python3 scripts/reproductions.py run --env main --only F001 --python /path/to/python

`check` refuses a defect without a program, without its output, with a program that does not parse or
uses a name it never defines, or recorded for another version than the lock installs. `run` compares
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
import subprocess
import sys
import symtable
import tempfile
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
            "boost": (LOCKS / "system-linux-64.conda.lock", "libboost-headers")}
# environment -> the jars of downloads.txt its programs run on (name without its version)
JARS = {"gephi": ("gephi-toolkit",), "jgrapht": ("jgrapht-core", "jgrapht-io", "jheaps", "antlr4-runtime", "apfloat")}
JAVA_FLAGS = ["-Djava.awt.headless=true"]
NUMBER = re.compile(r"[-+]?(?:\d+\.?\d*(?:[eE][-+]?\d+)?|\.\d+(?:[eE][-+]?\d+)?)")
REL, ABS = 1e-6, 1e-9


def lock_version(tool: str, env: str) -> str | None:
    """The version of the tool that its lock installs, or None when no lock names it."""
    default = (LOCKS / "r.txt" if env == "r" else LOCKS / "main.txt" if env == "main" else ENVS / f"{env}.txt", tool)
    path, name = PACKAGES.get(tool, default)
    if not path.exists():
        return None
    for line in path.read_text().splitlines():
        m = (re.match(rf"{re.escape(name)}-([\d.]+\d)[-.]", line) if path.name == "downloads.txt"
             else re.search(rf"/{re.escape(name)}-([\d.]+)-[^/]*$", line) if path.name.endswith(".conda.lock")
             else re.match(rf"{re.escape(name)}(?:==|\s+)([\w.+-]+)", line, re.I))
        if m:
            return m.group(1)
    return None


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


def problems_of(f: dict) -> list[str]:
    code, env, output = (f.get(k) for k in KEYS)
    out = []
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
    if env not in ("main", "r", "graph-tool", "boost", *JARS) and not (ENVS / f"{env}.txt").exists():
        return out + [f"unknown reproduction_env {env!r}"]
    if env in JARS:
        if "public class Repro" not in code or "static void main" not in code:
            out.append("a Java reproduction is a class Repro with a main method")
    elif env == "boost":
        if "#include <boost/" not in code or not re.search(r"\bint main\(", code) or "cout" not in code:
            out.append("a C++ reproduction includes a header of Boost, has a main function and prints")
    elif env == "r":
        if not re.search(r"\blibrary\(|::", code) or not re.search(r"\b(?:print|cat)\(", code):
            out.append("an R reproduction loads its package and prints")
    else:
        try:
            ast.parse(code)
        except SyntaxError as e:
            return out + [f"the program does not parse: {e}"]
        missing = undefined_names(code)
        if missing:
            out.append(f"the program never defines {', '.join(missing)}")
        if not any(isinstance(n, ast.Call) and getattr(n.func, "id", "") == "print" for n in ast.walk(ast.parse(code))):
            out.append("the program prints nothing")
    want = lock_version(f["tool"], env)
    if want is None:
        out.append(f"no lock names the tool {f['tool']}")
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


def command(env: str, path: Path, python: str | None) -> list[str]:
    if env == "r":
        return ["Rscript", str(path)]
    if env in JARS:
        jars = [subprocess.run([sys.executable, str(ROOT / "harness" / "tools" / "pinned_fetch.py"), jar_file(j)],
                               capture_output=True, text=True, check=True).stdout.split()[-1] for j in JARS[env]]
        return ["java", *JAVA_FLAGS, "-cp", os.pathsep.join(jars), str(path)]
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


def run_one(f: dict, python: str | None = None, timeout: float = 600) -> tuple[bool, str, str]:
    """(it prints what is recorded, stdout, stderr) of one finding's program."""
    env = f["reproduction_env"]
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / ("Repro.java" if env in JARS else {"r": "repro.R", "boost": "repro.cpp"}.get(env, "repro.py"))
        path.write_text(f["reproduction"] + "\n")
        # one BLAS thread and one hash seed: the program must print the same everywhere
        e = dict(os.environ, PYTHONHASHSEED="0", OPENBLAS_NUM_THREADS="1")
        try:
            p = subprocess.run(command(env, path, python), cwd=d, env=e, capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            return False, "", f"no answer within {timeout:g} s"
        return p.returncode == 0 and same(p.stdout, f["reproduction_output"]), p.stdout, p.stderr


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
    failed = []
    for f in todo:
        ok, out, err = run_one(f, a.python)
        print(f"== {f['id']} {f['tool']} {f['version']}: {'reproduced' if ok else 'NOT AS RECORDED'}")
        print(out.rstrip())
        if not ok:
            failed.append(f["id"])
            print(f"-- recorded:\n{f['reproduction_output']}\n-- stderr:\n{err[-3000:]}")
    print(f"{len(todo)} reproductions in {a.env}, {len(failed)} not as recorded {' '.join(failed)}")
    return 1 if failed or not todo else 0


if __name__ == "__main__":
    sys.exit(main())
