#!/usr/bin/env python3
"""The code that decides a verdict, each function with a digest of what it does (ledgers/judging.tsv).

    python3 scripts/judging.py check     # the recorded digests are those of the tree
    python3 scripts/judging.py write
    python3 scripts/judging.py list      # what is held, and what of the same modules is not, with why

scripts/loosening.py holds every digest to that of the base: a function that does something else than before needs a line of
ledgers/loosened.toml that says whether it lets more pass (`lets_pass`). A plant and the mutation campaign show that an
alarm still fires where it was planted; they do not see `return []` before a rule that no plant of theirs reaches.

What is held follows from a rule, and no list of functions is kept by hand:

- the modules: those of the judge and of the fuzz (PACKAGES), and every other program that imports one of them, because it
  uses their judgement or their readers. Left out are the modules whose lists of plants loosening.py compares one by one
  (PLANTS): they prove and do not judge;
- in a module, every function, method, table and field of a class but those that cannot decide anything: a function that
  gives nothing back, raises nothing and changes nothing outside itself (`mute`: it prints or writes), and a constant that
  is a number, which loosening.py reads with its value;
- the scripts that compute or hand over an answer (WHOLE: the oracle scripts and the adapters; and what an oracle
  script imports from harness/), where every line decides the answer: one digest for the whole file.

Not held here: the checks that import neither (they judge the repository's own files; their tests and plants hold them)
and bench/, which judges times.

That a function decides nothing wrong is not said here. A caller need not be held to its callee: each has its own line.
The digest is of the syntax tree: comments, documentation strings, annotations, line breaks and the function's own name
change nothing; a literal, an operator or an order does. A script in another language has no tree here: its text without
comments and with every run of blanks outside a string as one (`plain`)."""
from __future__ import annotations

import argparse
import ast
import hashlib
import re
import subprocess
import sys
from fnmatch import fnmatch
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RECORD = "ledgers/judging.tsv"
FIRST_AT = "harness/judging.tsv"         # where it stood before 27 December 2026: a base may hold it there
HEADER = "file\tpart\tdigest"
PACKAGES = ("runner", "fuzz")
PLACES = ("scripts", "harness", "harness/sizes")        # where the programs that import them stand
PLANTS = ("runner/selftest.py", "runner/selftest_alarms.py", "runner/replay.py", "scripts/mutation_campaign.py")
WHOLE = ("harness/oracles/*.py", "harness/oracles/*.R", "harness/oracles/r_lib/*.R", "harness/oracles/system/*/*", "harness/unit.R", "runner/adapters/*.py", "runner/adapters/*.R")
QUIET = {"print", "write", "writelines", "write_text", "write_bytes", "flush", "mkdir"}
Files = dict[str, str]


def here(path: str, patterns) -> bool:
    return any(fnmatch(path, p) and path.count("/") == p.count("/") for p in patterns)


def whole(trees) -> set[str]:
    """The Python files that decide an answer in every line: those of WHOLE and what an oracle script imports of harness/."""
    out = {p for p in trees if here(p, WHOLE)}
    for p in sorted(out):
        if p.startswith("harness/"):
            out |= {q for q in imported(p, trees[p], trees) if q.startswith("harness/")}
    return out


def candidate(path: str) -> bool:
    """Whether the file may hold judging code, by its place alone."""
    return here(path, WHOLE) or here(path, [f"{d}/*.py" for d in (*PACKAGES, *PLACES, "harness/derived")])


# ------------------------------------------------------------------ the digest

def canon(x) -> str:
    """A syntax tree as text that does not depend on the version of Python: the fields that hold something, without
    documentation strings and annotations."""
    if isinstance(x, ast.AST):
        out = []
        for k, v in ast.iter_fields(x):
            if v is None or v == [] or k in ("ctx", "type_comment", "annotation", "returns", "kind", "type_params"):
                continue
            if k == "body" and isinstance(x, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Module)) and says(v[0]):
                v = v[1:]
            out.append(f"{k}={canon(v)}")
        return f"{type(x).__name__}({', '.join(out)})"
    if isinstance(x, list):
        return "[" + ", ".join(map(canon, x)) + "]"
    return f"{type(x).__name__}:{x!r}"


def says(n) -> bool:
    return isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant) and isinstance(n.value.value, str)


def short(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:12]


def digest(f) -> str:
    """Of a function without its name, so that one that is only renamed keeps it."""
    return short(canon([f.args, f.body[1:] if says(f.body[0]) else f.body, f.decorator_list]))


MARKS = {"R": ("#",), "java": ("//", "/*"), "cpp": ("//", "/*")}         # where a comment begins


def plain(text: str, kind: str) -> str:
    """The text of a program without its comments and with every run of blanks outside a string as one."""
    if kind == "m":         # in Octave ' opens a text and transposes, and % stands in formats: only whole lines are comments
        return "\n".join(" ".join(ln.split()) for ln in text.splitlines() if ln.strip() and ln.strip()[0] not in "%#")
    out, i, n = [], 0, len(text)
    while i < n:
        c = text[i]
        if c in "\"'`":
            j = i + 1
            while j < n and text[j] != c:
                j += 2 if text[j] == "\\" else 1
            out.append(text[i:j + 1])
            i = j + 1
        elif text.startswith(MARKS[kind], i):
            end = "*/" if text.startswith("/*", i) else "\n"
            i = text.find(end, i + 2 * (end == "*/"))
            i = n if i < 0 else i + 2 * (end == "*/")
        elif c.isspace():
            j = i
            while j < n and text[j].isspace():
                j += 1
            run = "\n" if "\n" in text[i:j] else " "              # a line's end ends an expression
            if out and out[-1] in (" ", "\n"):                   # a comment stood between
                run = max(run, out.pop(), key="\n".count)
            out.append(run)
            i = j
        else:
            out.append(c)
            i += 1
    return "".join(out).strip()


# ------------------------------------------------------------------ which modules, which parts

def imported(path: str, tree: ast.Module, files) -> set[str]:
    """The files that a module imports, by where Python would look for them here."""
    out, at = set(), path.rsplit("/", 1)[0]
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            got = [a.name for a in n.names]
        elif isinstance(n, ast.ImportFrom):
            stem = n.module or ""
            got = ([stem] if stem else []) + [f"{stem}.{a.name}".strip(".") for a in n.names]
        else:
            continue
        for name in got:
            p = name.replace(".", "/") + ".py"
            out |= {next((q for q in (f"{at}/{p}", p, *(f"{d}/{p}" for d in ("scripts", "fuzz", "harness", "harness/sizes"))) if q in files), "")}
    return out - {""}


def modules(trees: dict[str, ast.Module]) -> dict[str, str]:
    """{module: why it is held, part by part}."""
    core = {p: "package" for p in trees if here(p, [f"{d}/*.py" for d in PACKAGES])}
    uses = {p: min(imported(p, t, trees) & core.keys(), default="") for p, t in trees.items() if p not in core}
    skip = whole(trees) | set(PLANTS)
    return {p: w for p, w in (core | {p: f"imports {q}" for p, q in uses.items() if q}).items() if p not in skip}


def mute(f) -> bool:
    """Whether a function can decide nothing: no value, no exception, nothing changed but its own names, and no call but
    of what prints and writes."""
    for n in ast.walk(f):
        if isinstance(n, ast.Return) and n.value is not None and not (isinstance(n.value, ast.Constant) and n.value.value is None) \
                or isinstance(n, (ast.Yield, ast.YieldFrom, ast.Raise, ast.Assert, ast.Global, ast.Nonlocal, ast.Delete, ast.Lambda)) \
                or isinstance(n, (ast.Attribute, ast.Subscript)) and isinstance(n.ctx, ast.Store):
            return False
        if isinstance(n, ast.Expr) and isinstance(n.value, ast.Call):
            g = n.value.func
            if (g.attr if isinstance(g, ast.Attribute) else getattr(g, "id", "")) not in QUIET:
                return False
    return True


def number(x) -> bool:
    """Whether loosening.py reads the constant with its value: numbers and dictionaries of them."""
    if isinstance(x, ast.Dict):
        return all(map(number, x.values))
    try:
        return isinstance(eval(compile(ast.Expression(x), "", "eval"), {"__builtins__": {}}), (int, float)) if not any(
            isinstance(n, (ast.Name, ast.Call)) for n in ast.walk(x)) else False
    except Exception:
        return False


def parts(tree: ast.Module) -> tuple[dict[str, str], dict[str, str]]:
    """({part: digest}, {part that is left out: why}) of one module."""
    held, left, loose = {}, {}, []

    def one(n, scope):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            name = scope + n.name
            while name + "()" in held:              # two of one name (a property and its setter, one per branch)
                name += "'"
            if mute(n):
                left[name + "()"] = "gives nothing back, raises nothing, changes nothing"
            else:
                held[name + "()"] = digest(n)
        elif isinstance(n, ast.ClassDef):
            held[f"class {scope}{n.name}"] = short(canon([n.bases, n.keywords, n.decorator_list]))
            for x in n.body:
                one(x, f"{scope}{n.name}.")
        elif isinstance(n, (ast.Assign, ast.AnnAssign)) and n.value is not None:
            ts = n.targets if isinstance(n, ast.Assign) else [n.target]
            name = scope + ", ".join(ast.unparse(t) for t in ts)
            if number(n.value) and name.rsplit(".", 1)[-1].isupper():
                left[name] = "a number, compared by its value"
            else:
                while name in held:
                    name += "'"
                held[name] = short(canon(n.value))
        elif not isinstance(n, (ast.Import, ast.ImportFrom, ast.Pass)) and not says(n):
            loose.append(n)
    for n in tree.body:
        one(n, "")
    if loose:
        held["the lines outside every function"] = short(canon(loose))
    return held, left


def judged(files: Files) -> dict[tuple[str, str], str]:
    """{(file, part): digest} of everything held in `files` ({path: text}, every file for which `candidate` is true)."""
    trees = {p: ast.parse(t) for p, t in files.items() if p.endswith(".py")}
    out = {(p, "the file"): short(canon(trees[p])) for p in whole(trees)}
    out |= {(p, "the file"): short(plain(t, p.rsplit(".", 1)[1])) for p, t in files.items() if not p.endswith(".py")}
    for p in modules(trees):
        out |= {(p, k): d for k, d in parts(trees[p])[0].items()}
    return out


# ------------------------------------------------------------------ the record

def tree_files(root: Path) -> Files:
    got = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard"], cwd=root, check=True,
                         capture_output=True, text=True).stdout.splitlines()
    return {p: (root / p).read_text() for p in sorted(set(got)) if candidate(p) and (root / p).is_file()}


def text_of(held) -> str:
    return "\n".join([HEADER, *("\t".join((*k, d)) for k, d in sorted(held.items()))]) + "\n"


def read(text: str) -> dict[tuple[str, str], str]:
    return {(a, b): d for a, b, d in (ln.split("\t") for ln in text.splitlines()[1:] if ln)}


def problems(held, text: str) -> list[str]:
    was = read(text)
    return [f"{RECORD}: {p}: {k}: " + ("is not in the record" if (p, k) not in was else "is recorded and not in the tree"
                                       if (p, k) not in held else f"does {held[p, k]}, the record says {was[p, k]}")
            for p, k in sorted(set(held) | set(was)) if held.get((p, k)) != was.get((p, k))]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", choices=("check", "write", "list"))
    a = ap.parse_args(argv)
    files = tree_files(ROOT)
    held = judged(files)
    if a.cmd == "write":
        (ROOT / RECORD).write_text(text_of(held))
        print(f"{RECORD}: {len(held)} parts of {len({p for p, _ in held})} files")
        return 0
    if a.cmd == "list":
        trees = {p: ast.parse(t) for p, t in files.items() if p.endswith(".py")}
        for p, why in sorted(modules(trees).items()):
            inside, left = parts(trees[p])
            print(f"{p}\t{why}\t{len(inside)} held" + "".join(f"\n\tleft out\t{k}\t{w}" for k, w in left.items() if k.endswith("()")))
        print(f"{sum(k == 'the file' for _, k in held)} files held whole")
        return 0
    bad = problems(held, (ROOT / RECORD).read_text() if (ROOT / RECORD).exists() else HEADER)
    for b in bad:
        print("PROBLEM " + b)
    print(f"{len(held)} parts of {len({p for p, _ in held})} files decide a verdict or an answer, {len(bad)} problems"
          + (" (python3 scripts/judging.py write, then scripts/loosening.py write)" if bad else ""))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
