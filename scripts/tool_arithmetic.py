#!/usr/bin/env python3
"""Find the arithmetic the oracle scripts do on a tool's answer, and hold it to what is printed.

    python3 scripts/tool_arithmetic.py check     # every line registered, every scale printed
    python3 scripts/tool_arithmetic.py list      # the lines found, as rows of the register

A user who runs the call printed for a value must get that value. A script that halves, divides,
shifts, negates or replaces what the tool returned and prints the bare call breaks that. This reads every
oracle script of a tool (the definition's own scripts apart: they call no tool) and lists each
line that computes with an answer:

- Python: the syntax tree. An answer is what a call into an imported tool returns, and whatever is
  computed, looped or returned from it, through the script's own functions. A line counts when it
  multiplies, divides, subtracts, raises, negates, or adds a constant to such a value; positions
  (subscripts, ranges), comparisons and sort keys do not produce a value and are left out.
  It counts too when it puts another value in place of an answer: a call that asks whether it is a
  number (isnan, isfinite), one that alters it (abs, clip, round, nan_to_num, maximum, max or min
  beside a constant), or a conditional that gives another value by the answer's size. A parameter of
  the script's own functions is an answer where one is passed.
- R, Java, C++ and Octave: every line that divides, multiplies or subtracts, found by its text
  (there is no telling an answer from an input there), without comments, strings, node numbering
  (`seq_len(n) - 1`) and the attributes made from node numbers (`%%`).
  So does every line that asks whether a value is a number or alters it (is.finite, abs, pmax,
  round), but for the ones that write a cell as nan, NA, inf or -inf.

Each line is a row of harness/tool_arithmetic.tsv: file, the line's text, kind, entries, words.
    scale    the script turns the tool's answer into the value printed. `entries` lists the
             manifest entries (comma separated) of the script's oracle, and `words` the words that
             say it: they must stand in the `call` of each of those blocks. Several forms of
             words are separated by " | ": each block must say one of them.
             A scale has two more fields, in the words the pages print beside the state of the entry
             (scripts/entries.py): `step`, what the script does, and `tool_returns`, what the tool
             itself returns there.
    formula  the value is computed from several answers of the tool by a formula of the script
             (a ratio of counts, a mean over runs); `words` says which.
    input    the line prepares what the tool is given, or bounds, checks or numbers something: no
             printed value is an answer changed by it.
A line without a row, a row without its line, and a scale whose words are missing fail. So does a
row of data/conventions.json whose call is not the call of its manifest block: the pages print that
file, and what a block says must reach them. Boundary:
this finds the line, a person says its kind; a scale registered as `input` passes, and so does one
hidden in a helper another repository provides.
"""

from __future__ import annotations

import ast
import collections
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REGISTER = "harness/tool_arithmetic.tsv"
KINDS = {"scale", "formula", "input"}
HEAD = "file\tline\tkind\tentries\twords\tstep\ttool_returns"
# Modules whose calls are not a tool's answer: the standard library, NumPy and the harness's own.
OWN = set(sys.stdlib_module_names) | {
    "numpy", "unit", "common", "tool_common", "runner", "derived", "cpu_limit", "cell_limit",
    "nauty_limit", "nauty_reduce", "system_run", "aut_reduce", "along_exact", "between_exact", "partitions_exact", "map_equation", "codelength_exact", "steiner_exact", "milp_proved"}
SHARED = {"along_exact.py", "between_exact.py", "partitions_exact.py", "map_equation.py", "codelength_exact.py", "steiner_exact.py", "milp_proved.py"}       # definitions other scripts share; no tool
# A call that asks whether an answer is a number, or puts another value in its place.
ASKS = {"isfinite", "isinf", "isnan", "isposinf", "isneginf"}
REWRITES = {"nan_to_num", "abs", "fabs", "absolute", "clip", "maximum", "minimum", "fmax", "fmin", "round", "around",
            "rint", "where", "floor", "ceil", "trunc", "sign", "copysign"}
SIZES = (ast.Lt, ast.LtE, ast.Gt, ast.GtE, ast.Eq, ast.NotEq)
ARITH = (ast.Mult, ast.Div, ast.FloorDiv, ast.Sub, ast.Pow)


def python_lines(text: str) -> list[int]:
    """The line numbers where a Python script computes with a tool's answer."""
    tree = ast.parse(text)
    tools = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            tools |= {(a.asname or a.name).split(".")[0] for a in n.names if a.name.split(".")[0] not in OWN}
        elif isinstance(n, ast.ImportFrom) and n.module and not n.level and n.module.split(".")[0] not in OWN:
            tools |= {a.asname or a.name for a in n.names}
    skip = set()        # nodes that give a position, a truth value or an order, not a value
    for n in ast.walk(tree):
        if isinstance(n, ast.Compare):
            skip.add(n)
        elif isinstance(n, ast.Subscript):
            skip.add(n.slice)
        elif isinstance(n, ast.Call):
            if isinstance(n.func, ast.Name) and n.func.id == "range":
                skip |= set(n.args)
            skip |= {k.value for k in n.keywords if k.arg == "key"}
    skipped = {id(x) for s in skip for x in ast.walk(s)}
    funcs = {f.name: f for f in ast.walk(tree) if isinstance(f, ast.FunctionDef)}
    answers: set[str] = set()       # the script's functions that return an answer
    given: dict = collections.defaultdict(set)      # the parameters of its functions that are given one
    out: set[int] = set()

    def tainted(node, names) -> bool:
        for x in ast.walk(node):
            if isinstance(x, ast.Name) and x.id in names:
                return True
            if isinstance(x, ast.Call):
                f = x.func
                while isinstance(f, (ast.Attribute, ast.Subscript, ast.Call)):
                    f = f.func if isinstance(f, ast.Call) else f.value
                if isinstance(f, ast.Name) and (f.id in tools or f.id in answers):
                    return True
        return False

    def rewrites(call) -> bool:
        """Whether a call asks about a value or replaces it; max and min do beside a constant."""
        name = call.func.attr if isinstance(call.func, ast.Attribute) else getattr(call.func, "id", "")
        return name in ASKS | REWRITES or name in ("max", "min") and len(call.args) > 1 and any(
            isinstance(a.operand if isinstance(a, ast.UnaryOp) else a, ast.Constant) for a in call.args)

    def stored(target) -> set:
        if isinstance(target, ast.Subscript):
            return {y.id for y in ast.walk(target.value) if isinstance(y, ast.Name)}
        return {y.id for y in ast.walk(target) if isinstance(y, ast.Name) and isinstance(y.ctx, ast.Store)}

    for _ in range(4):
        for name, f in [*funcs.items(), ("", tree)]:
            names: set[str] = set(given[name])
            nodes = list(ast.walk(f))
            for _ in range(4):
                for n in nodes:
                    if isinstance(n, (ast.Assign, ast.AugAssign, ast.AnnAssign)) and n.value is not None \
                            and tainted(n.value, names):
                        for t in n.targets if isinstance(n, ast.Assign) else [n.target]:
                            names |= stored(t)
                    elif isinstance(n, (ast.For, ast.comprehension)) and tainted(n.iter, names):
                        names |= stored(n.target)
                    elif isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) \
                            and n.func.attr in ("append", "extend") and isinstance(n.func.value, ast.Name) \
                            and any(tainted(a, names) for a in n.args):
                        names.add(n.func.value.id)
            if name and any(isinstance(n, ast.Return) and n.value is not None and tainted(n.value, names)
                            for n in nodes):
                answers.add(name)
            for n in nodes:
                if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in funcs:
                    own = funcs[n.func.id].args
                    given[n.func.id] |= {q.arg for q, a in zip([*own.posonlyargs, *own.args], n.args) if tainted(a, names)}
                    given[n.func.id] |= {k.arg for k in n.keywords if k.arg and tainted(k.value, names)}
                if isinstance(n, ast.Call) and rewrites(n) and any(
                        tainted(a, names) for a in (*n.args, *([n.func.value] if isinstance(n.func, ast.Attribute) else ()))):
                    asks = (n.func.attr if isinstance(n.func, ast.Attribute) else n.func.id) in ASKS
                    if asks or id(n) not in skipped:
                        out.add(n.lineno)
                if isinstance(n, ast.IfExp) and tainted(n.body, names) != tainted(n.orelse, names) and any(
                        isinstance(c, ast.Compare) and tainted(c, names) and any(isinstance(o, SIZES) for o in c.ops)
                        for c in ast.walk(n.test)):
                    out.add(n.lineno)               # by its size, another value stands in for the answer
                if id(n) in skipped:
                    continue
                if isinstance(n, ast.BinOp):
                    sides = (n.left, n.right)
                    text_or_list = any(isinstance(s, (ast.List, ast.ListComp, ast.Tuple, ast.Set, ast.JoinedStr)) or
                                       isinstance(s, ast.Constant) and isinstance(s.value, str) for s in sides)
                    adds = isinstance(n.op, ast.Add) and any(isinstance(s, ast.Constant) for s in sides)
                    if not text_or_list and (isinstance(n.op, ARITH) or adds) and any(tainted(s, names) for s in sides):
                        out.add(n.lineno)
                elif isinstance(n, ast.AugAssign) and isinstance(n.op, ARITH) and tainted(n.target, names):
                    out.add(n.lineno)
                elif isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub) and tainted(n.operand, names):
                    out.add(n.lineno)
    return sorted(out)


TEXT_ARITH = re.compile(r"[\w)\]}] ?/ ?[\w(]|[\w)\]}] \* [\w(]|[)\]}] - [\w(]|\b1 - \w|\b[\w.]+\[\w*\] - \w|[\w)\]] [*/-]$|<- -[a-z]")
# Asking whether a value is a number, and putting another in its place: in R, Java, C++ and Octave.
TEXT_REWRITES = re.compile(r"\bis\.(?:finite|infinite|nan|na)\(|\bp(?:max|min)\(|\b(?:abs|fabs|round|floor|ceiling|trunc|rint|zapsmall|signif)\(|"
                           r"\b(?:max|min)\((?:-?\d|[^()]*, -?\d[\d.]*\))|\bis(?:nan|inf|finite|NaN|Infinite|Finite)\(|numeric_limits")
# How a script writes a cell: an infinity as inf, a missing value as nan or NA (reference format 2).
WRITER = re.compile(r'<- "(?:-?inf|nan|NA)"$|return .*\? "(?:nan|NA|-?inf)"|^(?:else)?if is(?:nan|inf)\(x\).*s = \'-?(?:nan|inf)\';$|'
                    r'std::is(?:nan|inf)\(x\)\) return .*"')
NUMBERING = re.compile(r"seq_len\((?:[^()]|\([^()]*\))*\) - 1L?|\b(?:as\.integer|sort)\((?:[^()]|\([^()]*\))*\) - 1L?|"
                       r"\w+\(matrix\([^()]*\)\) - 1|\([^()]* != 0\) \* 1\b|/ S\b|/ \(\w+ \+ S\)")


def text_lines(text: str, comment: str) -> list[int]:
    """The line numbers where a script in another language divides, multiplies or subtracts."""
    out = []
    for i, line in enumerate(text.splitlines(), 1):
        s = line.strip()
        if s.startswith((comment, "*", "/*", "#include")):
            continue
        if WRITER.search(s):
            continue
        s = re.sub(r'"(?:[^"\\]|\\.)*"|\'[^\']*\'', "S", s)
        s = re.split(re.escape(comment) + r"(?!%)" if comment != "%" else r"%", s)[0]
        s = NUMBERING.sub("N", s)
        if "%%" in s or "%/%" in s:
            continue
        if TEXT_ARITH.search(s) or TEXT_REWRITES.search(s):
            out.append(i)
    return out


COMMENT = {".R": "#", ".java": "//", ".cpp": "//", ".m": "%"}


def scripts(root: Path) -> list[Path]:
    d = root / "harness" / "oracles"
    return sorted(p for p in [*d.glob("*.py"), *d.glob("*.R"), *d.glob("r_lib/*.R"), *d.glob("system/*/*")]
                  if p.suffix in {".py", *COMMENT} and "definition" not in p.name and p.name not in SHARED)


def oracle_of(path: Path) -> str:
    """The oracle whose blocks a script's lines are printed under."""
    if path.parent.parent.name == "system":
        return {"io_formats_jgrapht": "jgrapht"}.get(path.parent.name, path.parent.name)
    m = re.search(r'^ORACLE\s*=\s*"([^"]+)"', path.read_text(), re.M) or \
        re.search(r'^\s*run_oracle\("([^"]+)"', path.read_text(), re.M)
    return m.group(1) if m else ""


def norm(s: str) -> str:
    return " ".join(str(s).split())


def found(root: Path) -> collections.Counter:
    """{(file, line text): how often}."""
    out: collections.Counter = collections.Counter()
    for p in scripts(root):
        text = p.read_text()
        lines = text.splitlines()
        nums = python_lines(text) if p.suffix == ".py" else text_lines(text, COMMENT[p.suffix])
        name = p.relative_to(root / "harness" / "oracles").as_posix()
        out.update((name, norm(lines[i - 1])) for i in nums)
    return out


def register(root: Path) -> list[tuple]:
    rows = []
    for line in (root / REGISTER).read_text().splitlines():
        if line and not line.startswith("#") and line != HEAD:
            rows.append(tuple(line.split("\t")))
    return rows


def problems(root: Path, manifest: dict, pages: list[dict]) -> list[str]:
    """What is wrong with the register: missing and stale rows, unknown kinds, unprinted scales."""
    out = []
    have = found(root)
    seen = set()
    for c in pages:
        block = (manifest.get(c["variant"]) or {}).get("oracles", {}).get(c["tool"])
        if block is not None and norm(c["call"]) != norm(block["call"]):
            out.append(f"data/conventions.json: the page's call of {c['variant']}/{c['tool']} is not the manifest's")
    for row in register(root):
        if len(row) != (7 if row[2:3] == ("scale",) else 5):
            out.append(f"{REGISTER}: {len(row)} fields, not {7 if row[2:3] == ('scale',) else 5}: {row}")
            continue
        file, line, kind, entries, words = row[:5]
        q = f"{file}: {line!r}"
        if (file, line) in seen:
            out.append(f"{q}: registered twice")
        seen.add((file, line))
        if (file, line) not in have:
            out.append(f"{q}: registered, but the script has no such line")
        if kind not in KINDS:
            out.append(f"{q}: unknown kind {kind!r}")
        if not all(x.strip() for x in row[5:]):
            out.append(f"{q}: a scale without its step or without what the tool returns")
        if not words.strip():
            out.append(f"{q}: no words")
        if kind != "scale":
            if entries != "-":
                out.append(f"{q}: only a scale names entries")
            continue
        for item in entries.split(","):
            entry, _, oracle = item.partition("@")
            oracle = oracle or oracle_of(root / "harness" / "oracles" / file)
            block = (manifest.get(entry) or {}).get("oracles", {}).get(oracle)
            if block is None:
                out.append(f"{q}: entry {entry!r} has no oracle {oracle!r}")
                continue
            forms = [norm(w) for w in words.split(" | ")]
            if not any(w in norm(block["call"]) for w in forms):
                out.append(f"{q}: the call of {entry}/{oracle} does not say {words!r}")
    for file, line in sorted(set(have) - seen):
        out.append(f"{file}: {line!r}: computes with a tool's answer and is not in {REGISTER}")
    return out


def main(argv: list[str]) -> int:
    if argv == ["list"]:
        for file, line in found(ROOT):
            print(f"{file}\t{line}")
        return 0
    if argv != ["check"]:
        print(__doc__)
        return 2
    sys.path.insert(0, str(ROOT / "harness"))
    from common import load_manifest
    bad = problems(ROOT, load_manifest(), json.loads((ROOT / "data" / "conventions.json").read_text()))
    print("\n".join(bad))
    n = collections.Counter(r[2] for r in register(ROOT) if len(r) >= 5)
    print(f"tool arithmetic: {sum(n.values())} lines ({', '.join(f'{v} {k}' for k, v in sorted(n.items()))}), "
          f"{len(bad)} problems")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
