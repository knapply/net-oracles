#!/usr/bin/env python3
"""Every loosening of a rule is visible and has a reason: this compares the tree with its base (the
merge base with main; on main, the commit before) and lists whatever lets more pass than before.

    python3 scripts/loosening.py check [--base REF]    # every push (checks.yml): red without a reason
    python3 scripts/loosening.py list  [--base REF]    # every loosening, listed or not
    python3 scripts/loosening.py write [--base REF]    # bring the ledger up to date, reasons drafted from the commits

The ledger is harness/loosened.toml. Its `items` are generated here (what: from -> to), its `why` is
written by a person. `check` fails when a loosening is in no group added since the base, when a group
has no reason of at least MIN_WORDS words, when an item is no loosening against the base (say what the
tree does, not what it once did), and when a line of the base's ledger is gone. A line excuses one
change once: loosening the same thing again needs a new line. Tightening needs none.

What counts (each has its planted mistakes in scripts/tests/test_loosening.py and scripts/mistakes.py):

- the manifest: a tolerance that grew; an oracle, an entry or an `expect` that is gone; a form added to
  an `expect`; a tag or network added to differs_when, differs_on, undefined_when, undefined_on; one
  taken from only_on; any change of the comparison, the object check, a waiver or a size limit;
- the known keys (fuzz/known/*.toml): a key added, a bound that grew, any other change of its scope;
- the ranges of values, wider or gone; known answers, gone or with a wider tolerance;
- the pins (every *pin.toml and pins.toml but the ones that name a reference pack), raised;
- the lists of exceptions (LISTS), a line added; agreement/*.toml, an exemption added or a statement
  that two tools share their code gone;
- the constants of the judges, the checks and the generators: any new value, up or down, because the
  code does not say which way is looser; defaults of parameters that are not whole numbers too;
- plants, mutations and the benches' planted subjects, gone or (plants) with another expected outcome;
- tests, gone, renamed out of discovery, or skipped; the version of a package in a lock, any change;
- the workflows: a path, a schedule, a command gone or changed, another condition on a job or step.

A file, an entry or a module that the base does not have is a first statement and no loosening. Neither
is what these rules cannot see: a changed line of code inside a function. That is what the plants, the
mutation campaign and the reader of the diff are for.
"""
from __future__ import annotations

import argparse
import ast
import csv
import hashlib
import json
import os
import re
import subprocess
import sys
import tomllib
from collections import defaultdict
from fnmatch import fnmatch
from pathlib import Path
from typing import NamedTuple

import yaml

ROOT = Path(__file__).resolve().parent.parent
LEDGER = "harness/loosened.toml"
MIN_WORDS = 12
SENTENCES = 80          # words of a commit message taken as the draft of a reason
NAMES_SHOWN = 6         # of a set that grew; the rest is counted and held by a digest
LOADER = getattr(yaml, "CSafeLoader", yaml.SafeLoader)

# file: how many leading columns name a row. Each lists exceptions, so a new row lets something pass.
LISTS = {
    "harness/constant_references.tsv": 1, "harness/declared_unchecked.tsv": 3, "harness/golden_missing.tsv": 3,
    "harness/golden_orphans.tsv": 1, "harness/inband_markers.tsv": 3, "harness/one_sided_open.tsv": 2,
    "harness/tolerance_unbounded.tsv": 2, "harness/version_stale.tsv": 1, "harness/provenance/unmade.tsv": 1,
    "harness/platforms/reasons.tsv": 3, "harness/platforms/differences.tsv": 5,
    "harness/sizes/bare_declines.tsv": 3, "harness/sizes/carried.tsv": 3,
    "agreement/corroboration_raise.tsv": 3, "fuzz/nightly.tsv": 1, "fuzz/known/loose.tsv": 4,
    "fuzz/known/silent.tsv": 4, "fuzz/known/stops.tsv": 4, "fuzz/known/toothless.tsv": 3,
    "fuzz/known/undeclared_in_manifest.tsv": 3, "runner/anchor_accepted.tsv": 2,
    "runner/catalog/bounds_proven.tsv": 2, "runner/catalog/not_computed.tsv": 3,
    "runner/catalog/outside_domain.tsv": 3,
}
SIZES = {"harness/platforms/differences.tsv": (5, 6), "harness/sizes/declined_ceiling.tsv": (1,)}   # columns that bound
PACK_PINS = ("agreement/pin.toml", "examples/*/pin.toml")       # name a reference pack; they bound nothing
CODE = ("runner/*.py", "scripts/*.py", "fuzz/*.py", "bench/*.py", "harness/*.py", "harness/sizes/*.py", "harness/tools/*.py")
NO_BOUND = re.compile(r"SCHEMA|VERSION|SEED")                   # constants that name something
# lists whose elements prove an alarm: {file: {name: whether the element's content counts}}
PROOFS = {"runner/selftest.py": {"PLANTS": False, "VERIFY": True, "BENCH": True, "TOLP": True},
          "runner/replay.py": {"FAULTS": False}, "scripts/mutation_campaign.py": {"MUTATIONS": False}}
SUITES = re.compile(r"^(scripts|runner|fuzz|bench|harness/sizes/catalogue)/tests/test_[^/]*\.py$")
PY_LOCK = re.compile(r"^(harness/oracles/envs/[^/]+\.txt|harness/tools/locks/(main|build|r)\.txt|(runner|packs)/requirements\.txt)$")
OTHER_LOCK = re.compile(r"^harness/tools/locks/")
PROSE = ("call", "reason", "note", "undefined_reason", "size_reason", "rerun_reason", "everywhere", "witness")
SCOPES = ("differs_when", "differs_on", "undefined_when", "undefined_on")
COMMAND = re.compile(r"(?:^|[\s(&|;])(?:python3?|Rscript|bash|test|grep -[a-zA-Z]*q[a-zA-Z]*|exit) ")


class Fact(NamedTuple):
    rule: str           # most, cap, least, grows, gains, shrinks, loses, only, expect, lock, change, held (see `loosenings`)
    value: object
    parent: str = ""    # what must exist on the other side for a missing fact to mean something
    why: str = ""       # the reason written beside it, a draft for the ledger


def text_of(x) -> str:
    s = x if isinstance(x, str) else json.dumps(x, sort_keys=True, ensure_ascii=False, default=str)
    s = " ".join(s.split())
    return s if len(s) <= 90 else f"{s[:70]}... ({hashlib.sha256(s.encode()).hexdigest()[:10]})"


def names(xs) -> str:
    xs = sorted(map(str, xs))
    if len(xs) <= NAMES_SHOWN:
        return ", ".join(text_of(x) for x in xs)
    digest = hashlib.sha256("\n".join(xs).encode()).hexdigest()[:10]
    return ", ".join(text_of(x) for x in xs[:NAMES_SHOWN]) + f" and {len(xs) - NAMES_SHOWN} more ({digest})"


def number(x) -> float | None:
    if isinstance(x, bool):
        return None
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def leaves(x, at=""):
    """(path, value) of every scalar of nested mappings and lists."""
    if isinstance(x, dict):
        for k, v in x.items():
            yield from leaves(v, f"{at}.{k}" if at else str(k))
    elif isinstance(x, (list, tuple)) and any(isinstance(v, (dict, list, tuple)) for v in x):
        for i, v in enumerate(x):
            yield from leaves(v, f"{at}[{i}]")
    else:
        yield at, x


def rows(text: str) -> list[list[str]]:
    out = [r for r in csv.reader((ln for ln in text.splitlines() if ln.strip() and not ln.startswith("#")), delimiter="\t",
                                 quoting=csv.QUOTE_NONE)]
    return out


# ------------------------------------------------------------------ one reader per kind of file

def manifest(path: str, text: str) -> dict[str, Fact]:
    out = {}
    d = yaml.load(text, Loader=LOADER) or {}
    out["the manifest: entries"] = Fact("loses", set(d))
    for e, v in d.items():
        p = f"entry {e}"
        for k in ("tolerance", "other_side"):
            for at, x in leaves(v.get(k) or {}):
                out[f"{e}: {k} {at}"] = Fact("most", x, p, v.get("note", ""))
        for k in ("compare", "object", "conditioned", "uniqueness", "between_components", "randomized", "applies_to",
                  "requires_weights"):
            if k in v:
                x = {a: b for a, b in v[k].items() if a not in ("lines", "proves")} if k == "object" else v[k]   # both are prose
                out[f"{e}: {k}"] = Fact("change", x, p)
        out[f"{e}: non_numbers"] = Fact("grows", set(map(str, v.get("non_numbers") or [])), p, v.get("note", ""))
        out[p] = Fact("shrinks", set(v.get("oracles") or {}), "the manifest: entries")
        for o, b in (v.get("oracles") or {}).items():
            b = b or {}
            q, why = f"oracle {e}/{o}", " ".join(str(b[k]) for k in PROSE[1:] if b.get(k))
            out[q] = Fact("grows", set(), p)
            for k in SCOPES:
                out[f"{e}/{o}: {k}"] = Fact("grows", set(map(str, b.get(k) or [])), q, why)
            out[f"{e}/{o}: only_on"] = Fact("only", set(b["only_on"]) if "only_on" in b else None, q, why)
            forms = {text_of(f) for f in b.get("expect") or []}
            tested = "every value equal" if not any(b.get(k) for k in SCOPES[:2]) else "nothing"
            out[f"{e}/{o}: expect"] = Fact("expect", (forms, tested), q, why)
            for k, x in b.items():
                if k in PROSE or k in SCOPES or k in ("only_on", "expect"):
                    continue
                if isinstance(x, dict) and k in ("tolerance", "precision", "other_side", "rerun"):
                    for at, y in leaves(x):
                        out[f"{e}/{o}: {k} {at}"] = Fact("most", y, q, why)
                else:
                    out[f"{e}/{o}: {k}"] = Fact("change", x, q, why)
    return out


def known_keys(path: str, text: str) -> dict[str, Fact]:
    out, seen = {}, defaultdict(int)
    ids = set()
    for r in tomllib.loads(text).get("key", []):
        kid = f"{r['entry']}/{r['tool']}/{r['group']}"
        seen[kid] += 1
        if seen[kid] > 1:
            kid += f" ({seen[kid]})"
        ids.add(kid)
        p = f"known key {kid}"
        out[p] = Fact("grows", {"known"}, "the known keys", r.get("what", ""))
        for k, x in r.items():
            if k in ("entry", "tool", "group", "what"):
                continue
            if k == "within":
                for at, y in leaves(x):
                    out[f"{p}: within {at}"] = Fact("cap", y, p, r.get("what", ""))
            elif k == "alone":
                out[f"{p}: {k}"] = Fact("grows", set(map(str, x)), p, r.get("what", ""))
            else:           # against, when, cause, gives, other, same_as: each narrows what the key explains
                out[f"{p}: {k}"] = Fact("change" if k in ("outside", "class") else "held", x, p, r.get("what", ""))
    out["the known keys"] = Fact("shrinks", set())
    return out


def ranges(path: str, text: str) -> dict[str, Fact]:
    out = {f"{path}": Fact("shrinks", {r[0] for r in rows(text)[1:]})}
    for m, lo, hi, *_ in rows(text)[1:]:
        for name, x, rule in (("low", lo, "least"), ("high", hi, "most")):
            out[f"range of {m}: {name}"] = Fact(rule, x, f"range {m}")
        out[f"range {m}"] = Fact("grows", set(), path)
    return out


def exceptions(path: str, text: str) -> dict[str, Fact]:
    n, table = LISTS.get(path, 1), rows(text)
    out, by, why = {path: Fact("shrinks", set())}, defaultdict(set), {}
    for r in table:
        by[" / ".join(r[:n])] = r
    if path in LISTS:
        head = " / ".join((text.splitlines() and table and table[0] or [""])[:n])
        for k, r in by.items():
            if k != head or n > len(r):
                g = f"{path}: rows of {r[0]}" if n > 1 else f"{path}: rows"
                why.setdefault(g, r[-1] if len(r) > n else "")
                f = out.get(g, Fact("grows", set(), path, why[g]))
                f.value.add(k)
                out[g] = f
    for c in SIZES.get(path, ()):
        for k, r in by.items():
            if len(r) > c and number(r[c]) is not None:
                out[f"{path}: {k}: {table[0][c]}"] = Fact("most", r[c], f"{path} row {k}")
                out[f"{path} row {k}"] = Fact("grows", set(), path)
    return out


def pins(path: str, text: str) -> dict[str, Fact]:
    return {path: Fact("shrinks", set())} | {f"{path}: {k}": Fact("most", v, path) for k, v in leaves(tomllib.loads(text))
                                            if number(v) is not None}


def numbers(path: str, text: str) -> dict[str, Fact]:
    d = tomllib.loads(text) if path.endswith(".toml") else yaml.load(text, Loader=LOADER)
    return {path: Fact("shrinks", set())} | {f"{path}: {k}": Fact("change", v, path) for k, v in leaves(d)
                                            if number(v) is not None or isinstance(v, bool)}


# tables of agreement/*.toml and the catalog: whether a row is an exemption (grows) or a statement (shrinks)
TABLES = {"wrapper": "shrinks", "shared": "shrinks", "tool_area": "shrinks", "source": "shrinks"}


def tables(path: str, text: str) -> dict[str, Fact]:
    out = {path: Fact("shrinks", set())}
    for name, rs in tomllib.loads(text).items():
        if not isinstance(rs, list) or not rs or not isinstance(rs[0], dict):
            continue
        rule = TABLES.get(name, "grows")
        got, why = set(), []
        for r in rs:
            plain = {k: v for k, v in r.items() if k not in ("why", "reason", "what", "corroborated_by", "settled_by", "entries")}
            es = r.get("entries", ["-"])
            for e in es if isinstance(es, list) else [es]:
                got.add(" ".join([*(f"{k}={text_of(v)}" for k, v in sorted(plain.items())), *([e] if e != "-" else [])]))
        out[f"{path}: [[{name}]]"] = Fact(rule, got, path, " ".join(why))
    return out


def answers(path: str, text: str) -> dict[str, Fact]:
    """Known answers: answers/families/*.toml and the runner's catalog."""
    d = tomllib.loads(text)
    out, seen = {path: Fact("shrinks", set())}, defaultdict(int)
    for r in d.get("case", d.get("known", [])):
        k = f"{r['entry']} on {r['graph']}" + (f" {text_of(r['settings'])}" if r.get("settings") else "")
        seen[k] += 1
        k += f" ({seen[k]})" if seen[k] > 1 else ""
        out[f"{path}: answers"] = f = out.get(f"{path}: answers", Fact("shrinks", set(), path))
        f.value.add(k)
        if number(r.get("tol")) is not None:
            out[f"{path}: {k}: tol"] = Fact("most", r["tol"], f"{path}: {k}")
        out[f"{path}: {k}"] = Fact("shrinks", set(), path)
        out[f"{path}: {k}: plants"] = Fact("shrinks", {i + 1 for i in range(len(r.get("plant", [])))}, f"{path}: {k}")
        out[f"{path}: {k}: differs"] = Fact("grows", {text_of(x) for x in _list(r.get("differs"))}, f"{path}: {k}")
    return out


def _list(x) -> list:
    return [] if x is None else [f"{k}: {text_of(v)}" for k, v in x.items()] if isinstance(x, dict) else x if isinstance(x, list) else [x]


def _value(node):
    """The number of a constant expression, else None."""
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
        return node.value
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub) and (v := _value(node.operand)) is not None:
        return -v
    if isinstance(node, ast.BinOp) and (a := _value(node.left)) is not None and (b := _value(node.right)) is not None:
        op = {ast.Add: lambda: a + b, ast.Sub: lambda: a - b, ast.Mult: lambda: a * b, ast.Pow: lambda: a ** b,
              ast.LShift: lambda: a << b, ast.Div: lambda: a / b}.get(type(node.op))
        return op() if op and abs(b) < 1000 else None
    return None


def _numbers(node, at):
    if isinstance(node, ast.Dict):
        for k, v in zip(node.keys, node.values):
            yield from _numbers(v, f"{at}[{ast.unparse(k) if k else '**'}]")
    elif (v := _value(node)) is not None:
        yield at, v


def constants(path: str, text: str) -> dict[str, Fact]:
    out, tree = {path: Fact("shrinks", set())}, ast.parse(text)
    for scope, body in [("", tree.body)] + [(n.name + ".", n.body) for n in tree.body if isinstance(n, ast.ClassDef)]:
        for n in body:
            targets = n.targets if isinstance(n, ast.Assign) else [n.target] if isinstance(n, ast.AnnAssign) and n.value else []
            for t in targets:
                pairs = zip(t.elts, n.value.elts) if isinstance(t, ast.Tuple) and isinstance(n.value, ast.Tuple) else [(t, n.value)]
                for name, value in pairs:
                    if isinstance(name, ast.Name) and name.id.isupper() and not NO_BOUND.search(name.id):
                        for at, v in _numbers(value, name.id):
                            out[f"{path}: {scope}{at}"] = Fact("held", v, path)
    for f in ast.walk(tree):
        if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)):
            a = f.args
            for arg, dflt in [*zip([*a.posonlyargs, *a.args][::-1], a.defaults[::-1]), *zip(a.kwonlyargs, a.kw_defaults)]:
                v = _value(dflt) if dflt is not None else None
                if isinstance(v, float) and not v.is_integer():
                    out[f"{path}: {f.name}({arg.arg}=)"] = Fact("held", v, path)
    for name, content in PROOFS.get(path, {}).items():
        for n in tree.body:
            if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in n.targets):
                els = n.value.keys if isinstance(n.value, ast.Dict) else n.value.elts
                ids = set()
                for x in els:
                    i = x.elts[0] if isinstance(x, (ast.Tuple, ast.List)) else x
                    i = str(i.value) if isinstance(i, ast.Constant) else ast.unparse(i)
                    ids.add(i)
                    if content:
                        out[f"{path}: {name} {i}"] = Fact("held", ast.unparse(x), f"{path}: {name}")
                out[f"{path}: {name}"] = Fact("loses", ids, path)
    return out


def tests(path: str, text: str) -> dict[str, Fact]:
    """The tests of one suite, by class and name, so a test may move to another file of its suite."""
    suite, have, skipped = path.rsplit("/", 1)[0], set(), set()
    for c in ast.parse(text).body:
        if isinstance(c, ast.ClassDef):
            for f in c.body:
                if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)) and f.name.startswith("test"):
                    name = f"{c.name}.{f.name}"
                    have.add(name)
                    marks = [ast.unparse(x) for x in [*c.decorator_list, *f.decorator_list] if "skip" in ast.unparse(x).lower()]
                    marks += [ast.unparse(x) for x in ast.walk(f) if isinstance(x, ast.Call) and "skip" in ast.unparse(x.func).lower()]
                    if marks:
                        skipped.add(name)
    return {f"tests of {suite}": Fact("loses", have), f"tests of {suite} that may be skipped": Fact("gains", skipped)}


def lock(path: str, text: str) -> dict[str, Fact]:
    out = {path: Fact("shrinks", set())}
    if PY_LOCK.match(path):
        found = re.findall(r"^([A-Za-z0-9_.\-]+)==(\S+)", text, re.M) or re.findall(r"^([A-Za-z][\w.]*) (\S+.*)$", text, re.M)
        for pkg, v in found:
            out[f"{path}: {pkg}"] = Fact("lock", v, path)
    else:
        lines = [ln for ln in text.splitlines() if ln.strip() and not ln.startswith("#")]
        out[f"{path}: contents"] = Fact("change", f"{len(lines)} lines, sha256 {hashlib.sha256(chr(10).join(lines).encode()).hexdigest()[:12]}", path)
    return out


HOLDS_ANYWAY = re.compile(r"^(?:always\(\)|!cancelled\(\))(?:\s*&&\s*)?")


def condition(x) -> str:
    """An `if:` without the part that only says it also runs after a failure."""
    s = " ".join(str(x).split())
    s = re.sub(r"^\$\{\{\s*(.*?)\s*\}\}$", r"\1", s)
    return HOLDS_ANYWAY.sub("", s) or "always"


def commands(run: str) -> list[str]:
    """The commands of a `run:` that call a program or decide the outcome, continued lines joined, comments off."""
    joined = re.sub(r"\\\n\s*", "", run)
    return [" ".join(re.sub(r"\s+#\s.*$", "", ln).split()) for ln in joined.splitlines()
            if not ln.strip().startswith("#") and COMMAND.search(ln.strip() + " ")]


def workflow(path: str, text: str) -> dict[str, Fact]:
    d = yaml.load(text, Loader=LOADER)
    on = d.get("on", d.get(True)) or {}
    on = on if isinstance(on, dict) else {k: None for k in ([on] if isinstance(on, str) else on)}
    name = path.rsplit("/", 1)[1]
    out = {path: Fact("shrinks", set()), f"{name}: starts on": Fact("shrinks", set(on), path)}
    push = on.get("push") or {}
    for k, rule in (("paths", "only"), ("branches", "only"), ("paths-ignore", "grows"), ("branches-ignore", "grows")):
        if "push" in on:
            v = push.get(k)
            out[f"{name}: push {k}"] = Fact(rule, set(v) if v is not None else None if rule == "only" else set(), path)
    out[f"{name}: schedule"] = Fact("shrinks", {c["cron"] for c in on.get("schedule") or []}, path)
    run, soft = set(), set()
    for j, job in (d.get("jobs") or {}).items():
        out[f"{name}: job {j}"] = Fact("shrinks", set(), path)
        out[f"{name}: job {j} if"] = Fact("change", condition(job.get("if", "always")), f"{name}: job {j}")
        if job.get("continue-on-error"):
            soft.add(j)
        for s in job.get("steps") or []:
            label = s.get("name") or s.get("uses", "").split("@")[0] or commands(s.get("run", ""))[:1]
            cond = condition(s.get("if", "always"))
            for c in commands(s.get("run", "")):
                run.add(c if cond == "always" else f"{c} [if {cond}]")
            if s.get("continue-on-error"):
                soft.add(f"{j} / {text_of(label)}")
    out[f"{name}: commands"] = Fact("loses", run, path)
    out[f"{name}: may fail"] = Fact("grows", soft, path)
    return out


def reader(path: str):
    if fnmatch(path, "harness/manifest/*.yaml"):
        return manifest
    if path in ("fuzz/known/conventions.toml", "fuzz/known/harness.toml", "fuzz/known/oracle_bugs.toml"):
        return known_keys
    if path == "harness/value_ranges.tsv":
        return ranges
    if path in LISTS or path in SIZES:
        return exceptions
    if path == LEDGER or any(fnmatch(path, p) for p in PACK_PINS):
        return None
    if re.search(r"(^|_|/)pins?\.toml$", path):
        return pins
    if path in ("runner/config.toml", "runner/catalog/sampling.toml", "bench/measures.yaml"):
        return numbers
    if path.startswith("answers/families/") and path.endswith(".toml") or path == "runner/catalog/known.toml":
        return answers
    if fnmatch(path, "agreement/*.toml") or path in ("runner/catalog/documented.toml", "harness/provenance/pending.toml"):
        return tables
    if SUITES.match(path):
        return tests
    if any(fnmatch(path, p) and path.count("/") == p.count("/") for p in CODE):
        return constants
    if PY_LOCK.match(path) or OTHER_LOCK.match(path):
        return lock
    if re.fullmatch(r"\.github/workflows/[^/]+\.yml", path):
        return workflow
    if fnmatch(path, "bench/plants/plant_*.py"):
        return lambda p, t: {"bench/plants": Fact("shrinks", {p})}
    return None


# ------------------------------------------------------------------ the comparison

def facts(files: dict[str, str]) -> dict[str, Fact]:
    out: dict[str, Fact] = {}
    for path, text in files.items():
        r = reader(path)
        for k, f in (r(path, text) if r else {}).items():
            if k in out and isinstance(f.value, set) and isinstance(out[k].value, set):
                f = f._replace(value=out[k].value | f.value)
            out[k] = f
    return out


def loosenings(old: dict[str, Fact], new: dict[str, Fact]) -> dict[str, tuple[str, str]]:
    """{item: (the fact it is about, the reason written beside it or '')} for every fact that lets more pass in `new`."""
    out, locks = {}, defaultdict(list)
    for k in sorted(set(old) | set(new)):
        a, b = old.get(k), new.get(k)
        f = b or a
        if (a is None or b is None) and f.parent and f.parent not in (old if a is None else new):
            continue            # the thing it is about is new, or gone, which its parent says
        if (a is None or b is None) and not f.parent and f.rule not in ("grows", "gains") and a is None:
            continue
        x, y = a.value if a else None, b.value if b else None
        why = b.why if b and b.why and not (a and a.why == b.why) else ""
        item = None
        if f.rule == "grows":
            if gained := (y or set()) - (x or set()):
                item = f"{k}: + {names(gained)}"
        elif f.rule == "shrinks":
            if lost := (x or set()) - (y or set()):
                item = f"{k}: - {names(lost)}"
        elif f.rule == "gains":         # each one is its own item, as below
            out |= {f"{k}: + {text_of(i)}": (f"{k}: {i}", why) for i in (y or set()) - (x or set())}
        elif f.rule == "loses":         # each one is its own item
            out |= {f"{k}: - {text_of(i)}": (f"{k}: {i}", why) for i in (x or set()) - (y or set())}
        elif f.rule == "only":          # None: everywhere
            lost = {i for i in x or () if not any(fnmatch(i, j) for j in y or ())}
            if b is not None and y is not None and (x is None or lost):
                item = f"{k}: " + (f"everywhere -> {names(y)}" if x is None else f"- {names(lost)}")
        elif f.rule == "expect":
            (fx, _), (fy, ty) = x or (set(), ""), y or (set(), "")
            if a is not None and b is not None and fx != fy:
                if fx and not fy and ty == "nothing":
                    item = f"{k}: {names(fx)} -> nothing"
                elif fx and fy - fx:
                    item = f"{k}: {names(fx)} -> {names(fy)}"
        elif f.rule in ("most", "cap", "least"):    # most: nothing is allowed where it says nothing; cap: anything is
            u, v = number(x), number(y)
            sign = -1 if f.rule == "least" else 1
            if a is None or b is None:
                looser = (a is None) == (f.rule == "most")
            else:
                looser = x != y and (u is None or v is None or sign * (v - u) > 0)
            if looser:
                item = f"{k}: {text_of('none' if a is None else x)} -> {text_of('none' if b is None else y)}"
        elif f.rule == "lock":
            if a and b and x != y:
                path, pkg = k.rsplit(": ", 1)
                locks[(pkg, x, y)].append(path)
        elif x != y and not (f.rule == "held" and a is None):       # held: saying it at all is stricter
            item = f"{k}: {text_of('none' if a is None else x)} -> {text_of('none' if b is None else y)}"
        if item:
            out[item] = k, why
    for (pkg, x, y), paths in sorted(locks.items()):
        out[f"lock {pkg}: {x} -> {y} in {', '.join(sorted(paths))}"] = f"lock {pkg}", ""
    return out


def git(*args: str, root: Path = ROOT, data: bytes | None = None) -> bytes:
    return subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, input=data).stdout


def base_of(root: Path, given: str | None) -> str:
    """The commit to compare with: the one named, else the merge base with main; on main, the first parent."""
    given = given or os.environ.get("LOOSENING_BASE", "")
    if given and set(given) != {"0"}:
        return git("rev-parse", "--verify", f"{given}^{{commit}}", root=root).decode().strip()
    head = git("rev-parse", "HEAD", root=root).decode().strip()
    base = git("merge-base", "HEAD", "origin/main", root=root).decode().strip()
    return base if base != head else git("rev-parse", "HEAD^1", root=root).decode().strip()


def read_base(root: Path, base: str, paths: list[str]) -> dict[str, str]:
    have = set(git("ls-tree", "-r", "--name-only", base, "--", *sorted({p.split("/")[0] for p in paths}), root=root)
               .decode().splitlines()) if paths else set()
    want = [p for p in paths if p in have]
    raw, out, at = git("cat-file", "--batch", root=root, data="".join(f"{base}:{p}\n" for p in want).encode()), {}, 0
    for p in want:
        end = raw.index(b"\n", at)
        size = int(raw[at:end].split()[2])
        out[p] = raw[end + 1:end + 1 + size].decode()
        at = end + 1 + size + 1
    return out


def changed(root: Path, base: str) -> list[str]:
    """The files of the working tree that differ from the base and have a reader (untracked files included)."""
    got = git("diff", "--name-only", "--no-renames", base, root=root).decode().splitlines()
    got += git("ls-files", "--others", "--exclude-standard", root=root).decode().splitlines()
    return sorted({p for p in got if reader(p)})


def found(root: Path, base: str) -> dict[str, tuple[str, str]]:
    paths = changed(root, base)
    now = {p: (root / p).read_text() for p in paths if (root / p).is_file()}
    before = read_base(root, base, paths)
    return loosenings(facts(before), facts(now))


# ------------------------------------------------------------------ the ledger

def groups(text: str) -> list[dict]:
    return tomllib.loads(text).get("loosened", [])


def problems(items, now: list[dict], before: list[dict]) -> list[str]:
    out, kept = [], [json.dumps(g, sort_keys=True) for g in now]
    for g in before:
        s = json.dumps(g, sort_keys=True)
        if s in kept:
            kept.remove(s)
        else:
            out.append(f"{LEDGER}: a group of the base is gone or changed (history stays): {text_of(g.get('why', ''))}")
    added, listed = [json.loads(s) for s in kept], set()
    for g in added:
        if len(str(g.get("why", "")).split()) < MIN_WORDS:
            out.append(f"{LEDGER}: a reason has fewer than {MIN_WORDS} words: {text_of(g.get('why', ''))!r} for {text_of(g.get('items', []))}")
        for i in g.get("items", []):
            if i in listed:
                out.append(f"{LEDGER}: listed twice: {i}")
            listed.add(i)
            if i not in items:
                out.append(f"{LEDGER}: no loosening against the base: {i}")
    return out + [f"loosened without a reason in {LEDGER}: {i}" for i in items if i not in listed]


def message(commit: str, root: Path = ROOT) -> str:
    """The subject of a commit and the first sentences of its body."""
    subject, _, body = git("log", "-1", "--format=%s%n%b", commit, root=root).decode().partition("\n")
    subject = re.sub(r"^Merge [^:]*: ", "", subject)
    text = subject.rstrip(".") + "."
    for sentence in re.split(r"(?<=[.;:])\s+", " ".join(body.split())):
        if len(text.split()) + len(sentence.split()) > SENTENCES:
            break
        text += " " + sentence
    return " ".join(text.split())


def origins(root: Path, base: str) -> dict[str, str]:
    """{fact: the last commit since the base that loosened it}. Of a merge only what it changed itself."""
    out = {}
    for line in git("rev-list", "--reverse", "--parents", f"{base}..HEAD", root=root).decode().splitlines():
        commit, *parents = line.split()
        each = []
        for p in parents:
            paths = [f for f in git("diff", "--name-only", "--no-renames", p, commit, root=root).decode().splitlines() if reader(f)]
            each.append({f for f, _ in loosenings(facts(read_base(root, p, paths)), facts(read_base(root, commit, paths))).values()})
        for f in set.intersection(*each) if each else ():
            if len(parents) == 1 or f not in out:
                out[f] = commit
    return out


def quote(s: str) -> str:
    return json.dumps(s, ensure_ascii=False)


def group_text(g: dict) -> str:
    commits = f"commits = [{', '.join(map(quote, g['commits']))}]\n" if g.get("commits") else ""
    return "\n[[loosened]]\nwhy = " + quote(g["why"]) + "\n" + commits + "items = [\n" \
        + "".join(f"  {quote(i)},\n" for i in g["items"]) + "]\n"


def rewrite(items, now: list[dict], before: list[dict], origin: dict[str, str], root: Path = ROOT) -> list[dict]:
    """The groups since the base, brought up to date: an item that is no loosening any more goes, one whose fact
    the group already explains takes its place, and the rest is grouped by the commit that made it, whose
    message is the draft of the reason ('' where there is none)."""
    old = [dict(g, items=list(g.get("items", []))) for g in now if g not in before]
    todo = {i: f for i, (f, _w) in items.items() if not any(i in g["items"] for g in old)}
    for g in old:
        gone = [i for i in g["items"] if i not in items]
        for i, f in list(todo.items()):
            if any(j.startswith(f + ": ") for j in gone):
                g["items"].append(i)
                del todo[i]
        g["items"] = sorted(i for i in g["items"] if i in items)
    by = defaultdict(list)
    for i, f in todo.items():
        by[origin.get(f, "")].append(i)
    drafts = [{"why": message(c, root) if c else "", "commits": [c[:9]] if c else [], "items": sorted(v)} for c, v in by.items()]
    return [g for g in old if g["items"]] + sorted(drafts, key=lambda g: g["items"][0])


HEAD = """# Every loosening of a rule, and why (scripts/loosening.py; a push that loosens anything without a line here is
# red). `items` are generated: what, from -> to. `why` is written by a person; a group whose reason was first
# given by a commit names it. An entry's or a tool's own reason stands in the manifest beside it as well. Lines
# stay for good: they are the history of what is held less strictly than before. After a merge or a further
# change, `python3 scripts/loosening.py write` brings the groups since the base up to date.
"""


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", choices=("check", "list", "write"))
    ap.add_argument("--base")
    a = ap.parse_args(argv)
    base = base_of(ROOT, a.base)
    items = found(ROOT, base)
    if a.cmd == "list":
        print("\n".join(items))
        return 0
    path = ROOT / LEDGER
    now = groups(path.read_text()) if path.exists() else []
    before = groups(read_base(ROOT, base, [LEDGER]).get(LEDGER, ""))
    if a.cmd == "write":
        new = rewrite(items, now, before, origins(ROOT, base))
        path.write_text(HEAD + "".join(map(group_text, before + new)))
        print(f"{LEDGER}: {len(items)} items in {len(new)} groups since {base[:12]}; "
              f"{sum(len(g['why'].split()) < MIN_WORDS for g in new)} without a reason. Read each draft: it is the commit's word, not yet yours")
        return 0
    bad = problems(items, now, before)
    for p in bad:
        print("PROBLEM " + p)
    print(f"{len(items)} loosenings against {base[:12]}, {len(bad)} problems")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
