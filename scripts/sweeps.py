#!/usr/bin/env python3
"""The sweeps behind the counts of the findings (data/sweeps).

Where a finding (data/findings.json) says how often something happens over many graphs, calls or seeds, a program of this
repository counts it again: `data/sweeps/F030.py` (or .R, .java), one for a finding, seeded or over every graph of a size,
and beside it `F030.txt`, what it prints with the versions of the locks. Its first line names the environment, as
`reproduction_env` does in a finding (scripts/reproductions.py); it may be another tool's than the finding's where the same
library is behind both, and the text then says so.

    python3 scripts/sweeps.py check                     # static: no tool needed
    python3 scripts/sweeps.py run --env main            # run them and compare what they print
    python3 scripts/sweeps.py run --env main --only F030 --python /path/to/python
    python3 scripts/sweeps.py run --env main --only F030 --record     # write what it prints

`check` reads the texts of every finding. A sentence that counts over many graphs or calls ("on 13 of 2,000 random graphs",
"in 97 of 400 calls") has to be covered: every whole number of it stands in what the finding's sweep prints, or in what the
program of the finding prints. A sentence that only looks like a count is a line of data/sweeps/no_sweep.tsv: the finding, words
of the sentence, and why no sweep belongs to it. A line whose words are gone, or that no sentence needs, fails, as does a
sweep without its output, without a finding, or that takes something from this repository's harness. A count that no
program here gives is not kept: the text then says what was seen in words.
What it cannot see: a count written in words ("half of the calls"), and a number that stands in the output for something else.
The `reproductions` workflow runs `run` for every environment. Plants: scripts/tests/test_sweeps.py. Standard library only."""
from __future__ import annotations

import argparse
import ast
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import reproductions as rep  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SWEEPS = Path("data") / "sweeps"
NONE = SWEEPS / "no_sweep.tsv"
FINDINGS = Path("data") / "findings.json"
KINDS = {".py": "# env: ", ".R": "# env: ", ".java": "// env: "}
TEXTS = ("title", "affected_if", "observed", "expected", "evidence", "no_program")
LEAST = 40                      # fewer sweeps than this is a directory that lost its files, not a result

MANY = (r"(?:graphs|digraphs|multigraphs|pseudographs|networks|fixtures|trees|stars|lists|streams|searches|calls|runs|seeds|moves|merges|mergers"
        r"|draws|orders|trials|tries|samples|cases|partitions)\b")
SIZES = r"(?:nodes|vertices|arcs|edges|ties|pairs|paths|sectors|loops|self-loops|steps|threads|frames|rounds|isolates|entries|triples|processors)\b"
N = r"(?<![\w.^-])\d{1,3}(?:,\d{3})+(?![\w.,]*\d)|(?<![\w.,^-])\d+(?![.,]?\d|\w|-node|\^)"
COUNTED = re.compile(
    rf"(?:{N})\s+(?:(?!{SIZES}|{MANY}|of\b|to\b|and\b|or\b|is\b|has\b|gives\b|in\b|on\b|says?\b|where\b|by\b)[\w'/-]+\s+){{0,4}}{MANY}"      # 400 random directed graphs
    rf"|(?:{N})\s+(?:of|in)\s+(?:the\s+|all\s+|about\s+|other\s+)*(?:{N})(?!\s+(?:\w+\s+){{0,2}}{SIZES})"               # 13 of 2,000
    rf"|\d\s*(?:%|percent)\s+of\s+(?:the\s+)?(?:\w+\s+){{0,3}}{MANY}"                                                    # 45% of the calls
    rf"|\babout 1\b[^.;:]*\bin (?:{N})")                                                                                 # about 1 graph in 1,000
GOES_ON = re.compile(rf"(?:{N})\s+of\s+(?:them|these|those)\b|\b(?:[Oo]n|[Oo]f|other|all)\s+(?:{N})(?!\s+(?:\w+\s+){{0,2}}{SIZES})")
# a number that says how large the graphs are, how a tool was called, or which finding or version is meant: no count
SIZE = re.compile(rf"(?:{N})\s+(?:(?:random|more|other|directed)\s+)?{SIZES}|\b(?:{N})\s+(?:to|and|or)\s+(?:{N})\s+{SIZES}|\bF\d{{3}}\b"
                  rf"|\b(?:[A-Za-z]\w*)\s*=\s*[\d.]+|\b(?:weights?|lengths?|capacities|seeds?|resolution|costs?)\s+(?:{N})(?:\s*(?:,|to|and)\s*(?:{N}))*"
                  rf"|\([A-Za-z][^()]*\b(?:19|20)\d\d[a-z]?\)|\b(?:igraph|NetworkX|python-igraph|sna|version)\s+\d[\d.]*")
WHOLE = re.compile(N)


def sentences(text: str) -> list[str]:
    return re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"'`(])", text)


def number(s: str) -> int:
    return int(s.replace(",", ""))


def counts(sentence: str, after: bool = False) -> list[int]:
    """The whole numbers that a sentence with a count over many graphs or calls has to show for; [] for another sentence.
    `after`: the sentence before it counts, so that "on 600 of them" and "on the other 40" count too."""
    if not COUNTED.search(sentence) and not (after and GOES_ON.search(sentence)):
        return []
    bare = sentence
    for m in SIZE.finditer(sentence):
        if not COUNTED.fullmatch(m.group(0)):
            bare = bare[:m.start()] + "~" * (m.end() - m.start()) + bare[m.end():]
    kept = [number(m.group(0)) for m in WHOLE.finditer(bare)]
    return kept + [number(x) for m in COUNTED.finditer(sentence) for x in WHOLE.findall(m.group(0))[:2] if number(x) not in kept]


def programs(root: Path) -> dict[str, Path]:
    return {p.stem: p for p in sorted((root / SWEEPS).glob("F*")) if p.suffix in KINDS}


def env_of(path: Path) -> str:
    first = path.read_text().splitlines()[:1]
    mark = KINDS[path.suffix]
    return first[0][len(mark):].strip() if first and first[0].startswith(mark) else ""


def exceptions(root: Path) -> list[tuple[str, str, str]]:
    rows = [ln.split("\t") for ln in (root / NONE).read_text().splitlines()[1:] if ln.strip()]
    if any(len(r) != 3 or not all(x.strip() for x in r) for r in rows):
        raise SystemExit(f"{NONE}: every line is a finding, words of its text and why, between tabs")
    return [tuple(r) for r in rows]


def program_problems(path: Path) -> list[str]:
    env, code, name = env_of(path), path.read_text(), f"{SWEEPS / path.name}"
    if not env:
        return [f"{name}: the first line names the environment ({KINDS[path.suffix]}main)"]
    out = []
    want = ".R" if env == "r" else ".java" if env in rep.JARS else ".py"
    if env not in ("main", "r", "graph-tool", *rep.JARS) and not (rep.ENVS / f"{env}.txt").exists():
        return [f"{name}: unknown environment {env!r}"]
    if path.suffix != want:
        out.append(f"{name}: a sweep of the environment {env} is a {want} file")
    elif want == ".py":
        try:
            ast.parse(code)
        except SyntaxError as e:
            return [f"{name}: does not parse: {e}"]
        if env != "graph-tool":
            here = rep.LOCKS / "main.txt" if env == "main" else rep.ENVS / f"{env}.txt"
            out += [f"{name}: the environment {env} does not install {m}" for m in rep.not_installed(code, here)]
        out += [f"{name}: never defines {m}" for m in rep.undefined_names(code)]
    if m := rep.BORROWED.search(code):
        out.append(f"{name}: takes something from this repository ({m.group(0).strip()}): it makes its graphs itself")
    kept = path.with_suffix(".txt")
    if not kept.exists() or not any(c.isdigit() for c in kept.read_text()):
        out.append(f"{name}: no output is recorded in {kept.name} (run --only {path.stem} --record)")
    return out


def check(root: Path = ROOT) -> list[str]:
    findings = json.loads((root / FINDINGS).read_text())
    there, ids = programs(root), {f["id"] for f in findings}
    out = [p for path in there.values() for p in program_problems(path)]
    out += [f"{SWEEPS / p.name}: no finding {i}" for i, p in there.items() if i not in ids]
    out += [f"{SWEEPS / p.name}: an output without its program" for p in sorted((root / SWEEPS).glob("F*.txt")) if p.stem not in there]
    reached = {f.get("reproduction_env") for f in findings}
    out += [f"{SWEEPS / p.name}: no job runs the environment {env_of(p)}: no finding has a program there" for p in there.values() if env_of(p) not in reached]
    if len(there) < LEAST:
        out.append(f"{SWEEPS}: {len(there)} sweeps, fewer than the {LEAST} there have to be")
    lines = exceptions(root)
    used = set()
    for f in findings:
        kept = root / SWEEPS / f"{f['id']}.txt"
        shown = (kept.read_text() if kept.exists() else "") + "\n" + (f.get("reproduction_output") or "")
        printed = {number(x) for x in WHOLE.findall(shown)}
        texts = [(k, f.get(k) or "") for k in TEXTS] + [("fixed_in", (f.get("fixed_in") or {}).get("evidence") or "")]
        for k, text in texts:
            after = False
            for s in sentences(text):
                has = counts(s, after)
                after = bool(has)
                absent = sorted({n for n in has if n not in printed})
                if not absent:
                    continue
                line = next((ln for ln in lines if ln[0] == f["id"] and ln[1] in s), None)
                if line:
                    used.add(line)
                else:
                    out.append(f"{f['id']} {k}: no sweep prints {', '.join(map(str, absent))}: {s}")
    out += [f"{NONE}: no sentence of {i} needs the line {w!r}" for i, w, _ in lines if (i, w, _) not in used]
    return out


def run_one(path: Path, python: str | None, timeout: float) -> tuple[bool, str, str]:
    """(it ended well, stdout, stderr)."""
    env = env_of(path)
    with tempfile.TemporaryDirectory() as d:
        copy = Path(d) / ("Sweep.java" if path.suffix == ".java" else "sweep" + path.suffix)
        copy.write_text(path.read_text())
        # the order of a set of strings differs from process to process, as for a user: a count that follows it is no count
        e = dict({"PYTHONHASHSEED": "random"}, **os.environ) | {"OPENBLAS_NUM_THREADS": "1"}
        try:
            p = subprocess.run(rep.command(env, copy, python), cwd=d, env=e, capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            return False, "", f"no answer within {timeout:g} s"
        except (OSError, subprocess.CalledProcessError) as x:
            return False, "", str(x)
        return p.returncode == 0 and bool(p.stdout.strip()), p.stdout, p.stderr


def run(root: Path, env: str, only: list[str] | None, python: str | None, record: bool, timeout: float) -> int:
    todo = [p for i, p in programs(root).items() if env_of(p) == env and (not only or i in only)]
    if only and len(todo) != len(set(only)):
        print(f"not every one of {' '.join(only)} is a sweep of the environment {env}")
        return 1
    failed = []
    for p in todo:
        ended, out, err = run_one(p, python, timeout)
        kept = p.with_suffix(".txt")
        if ended and record:
            kept.write_text(out)
        want = kept.read_text() if kept.exists() else "(nothing is recorded)"
        ok = ended and rep.same(out, want)
        print(f"== {p.stem}: {'as recorded' if ok else 'NOT AS RECORDED' if ended else 'DID NOT END WELL'}\n{out.rstrip()}")
        if not ok:
            failed.append(p.stem)
            print(f"-- recorded:\n{want.rstrip()}\n-- stderr:\n{err[-3000:]}")
    print(f"{len(todo)} sweeps in {env}, {len(failed)} not as recorded {' '.join(failed)}")
    return 1 if failed else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check")
    r = sub.add_parser("run")
    r.add_argument("--env", required=True)
    r.add_argument("--only", nargs="*", help="finding ids")
    r.add_argument("--python", help="the interpreter of a Python environment (default: $NETORACLES_ORACLE_ENVS/ENV)")
    r.add_argument("--record", action="store_true", help="write what each prints beside it")
    r.add_argument("--timeout", type=float, default=600)
    a = ap.parse_args(argv)
    if a.cmd == "check":
        bad = check()
        print("\n".join(bad))
        print(f"{len(programs(ROOT))} sweeps, {len(exceptions(ROOT))} sentences that need none; {len(bad)} problem(s)")
        return 1 if bad else 0
    return run(ROOT, a.env, a.only, a.python, a.record, a.timeout)


if __name__ == "__main__":
    sys.exit(main())
