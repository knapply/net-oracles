#!/usr/bin/env python3
"""Hold every definition to the one rule for a zero divisor (method.html, "Where a formula divides by zero").

    python3 scripts/zero_division.py check      # every entry that meets one says what it gives and why
    python3 scripts/zero_division.py list       # those entries, with what each gives

An entry whose formula is 0/0 on a network takes the value its source fixes, else a convention that is
written down and that independent tools share, else no value (nan). So the text of the entry must say
which it is. This finds the entries by running them: every branch of a definition script that hands out
a constant (0, 1 or nan) in place of a quotient is marked in the script's syntax tree, and the entries
are computed on small networks where divisors vanish (NETWORKS). An entry meets the case when it takes
such a branch or writes a nan, there or in its committed reference (harness/golden/definition).

- It gives nan: the text of its definition says "no value", "nan", "undefined", "not defined" or "0/0".
- It gives a number: harness/zero_division.tsv has a row for it that names the rule (`source`: the source
  the text cites fixes the value; `convention`: who shares it, at least two independent tools or a
  written statement), and the text of its definition holds the row's words.
- A convention is shared only where no independent tool gives something else: where the tools split, whatever their
  numbers, there is none (rule 2 of method.html). Read from the committed outputs: a row `convention` is refused where
  a tool of its entry writes no value at a cell that holds the convention's number, and an entry without a value where
  two independent tools or more give one number (0 or 1) and no other tool gives anything else needs a row
  `unwritten`: that number is documented by none of them, so rule 2 does not hold.
- A branch that is no zero divisor (an empty sum, a unit weight) is a row `site` with the reason.

The text of an entry is its definition's `call`, `note` and `undefined_reason`, the entry's `note`, and the definition text of the
entries it names ("as closeness_wf"). An entry that holds a tool's own reading (fn: reading) gives what
the tool gives and is left out. A row that no branch or entry needs is refused, so the table stays true.

A tool that gives a number where an entry has no value declares it (`expect: [{values: [0]}]`) by the tag of the
case (edgeless, one_node, null_graph), which a random graph carries too, and not by the names of networks nor by
`edge_case`, which also holds of two joined nodes, where a 0 would be wrong.

Boundary: a branch that no network of NETWORKS and no committed reference reaches is not seen, and a
division that Python itself refuses is an error of the script, not a value.
"""

from __future__ import annotations

import ast
import collections
import functools
import importlib.machinery
import math
import multiprocessing
import os
import re
import signal
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")      # read when numpy is loaded: met_beside fills the cores itself
sys.path[:0] = [str(ROOT), str(ROOT / "harness"), str(ROOT / "harness" / "oracles")]
import common  # noqa: E402
import unit  # noqa: E402

ORACLES = ROOT / "harness" / "oracles"
REGISTER = ROOT / "harness" / "zero_division.tsv"
NETWORKS = ("empty", "single_node", "pair", "star8", "path10", "two_triangles_isolate", "complete5_dir",
            "weighted_dir", "twomode_split", "southern_women")
SECONDS = 4             # for one entry on one network: a slow search is not needed here
NONE = re.compile(r"\bno value|\bno number|\bnan\b|\bundefined\b|\bnot defined\b|\b0 ?/ ?0\b", re.I)
OPTIONS = {"weighted", "directed", "undirected", "normalized", "shared", "consistency", "loops"}     # an entry's own
HITS: set[tuple] = set()


def constant(e) -> str | None:
    """"0", "1" or "nan" when the expression is that constant (or a list of it), else None."""
    if isinstance(e, ast.UnaryOp):
        e = e.operand
    if isinstance(e, ast.List) and e.elts and len({ast.dump(x) for x in e.elts}) == 1:
        return constant(e.elts[0])
    if isinstance(e, ast.BinOp) and isinstance(e.op, ast.Mult) and isinstance(e.left, ast.List):
        return constant(e.left)
    if isinstance(e, ast.Constant) and type(e.value) in (int, float) and e.value in (0, 1):
        return str(int(e.value))
    if isinstance(e, ast.Call) and isinstance(e.func, ast.Name) and e.func.id in ("Fraction", "float") and len(e.args) == 1:
        return "nan" if isinstance(e.args[0], ast.Constant) and e.args[0].value == "nan" else constant(e.args[0])
    if isinstance(e, ast.Attribute) and e.attr == "nan" or isinstance(e, ast.Name) and e.id in ("UNDEFINED", "UNDEF", "NAN"):
        return "nan"
    return None


def named(node) -> set[str]:
    return {x.id for x in ast.walk(node) if isinstance(x, ast.Name)}


def quotients(node) -> set[str]:
    """The names in the quotients inside `node`."""
    out = set()
    for x in ast.walk(node):
        if isinstance(x, ast.BinOp) and isinstance(x.op, ast.Div) \
                or isinstance(x, ast.Call) and getattr(x.func, "id", "") == "Fraction" and len(x.args) == 2:
            out |= named(x)
        elif isinstance(x, ast.AugAssign) and isinstance(x.op, ast.Div):
            out |= named(x.target) | named(x.value)
    return out


def decides(test, near: set[str]) -> bool:
    """The test asks about a number of the quotient, or whether a value is there at all (x is None, not x, x)."""
    if named(test) & near:
        return True
    if isinstance(test, ast.UnaryOp) and isinstance(test.op, ast.Not):
        test = test.operand
    elif isinstance(test, ast.Compare) and isinstance(test.ops[0], ast.Is) and ast.unparse(test.comparators[0]) == "None":
        test = test.left
    return bool(near) and isinstance(test, ast.Name) and test.id not in OPTIONS


class Mark(ast.NodeTransformer):
    """Wrap the constant of every branch that stands beside a quotient and is chosen by one of the
    quotient's own numbers, so that taking it is recorded."""

    def __init__(self, name: str):
        self.name, self.inside = name, []

    def wrap(self, e, test):
        site = (self.name, self.inside[-1][0] if self.inside else "", ast.unparse(test), constant(e))
        return ast.Call(ast.Name("__zero_division__", ast.Load()), [ast.Constant(site), e], [])

    def visit_FunctionDef(self, node):
        self.inside.append((node.name, quotients(node)))
        self.generic_visit(node)
        self.inside.pop()
        return node

    def visit_IfExp(self, node):
        test = node.test
        for one, other in (("body", "orelse"), ("orelse", "body")):
            if constant(getattr(node, one)) and not constant(getattr(node, other)):
                near = quotients(getattr(node, other)) or (self.inside[-1][1] if self.inside else set())
                if decides(test, near):
                    setattr(node, one, self.wrap(getattr(node, one), test))
                break
        self.generic_visit(node)
        return node

    def visit_If(self, node):
        if self.inside and decides(node.test, self.inside[-1][1]):
            for body in (node.body, node.orelse):
                for s in body if len(body) <= 2 else ():
                    if isinstance(s, (ast.Return, ast.Assign)) and s.value is not None and constant(s.value):
                        s.value = self.wrap(s.value, node.test)
                    elif isinstance(s, ast.Expr) and isinstance(s.value, ast.Call) and s.value.args \
                            and getattr(s.value.func, "attr", "") == "append" and constant(s.value.args[0]):
                        s.value.args[0] = self.wrap(s.value.args[0], node.test)
        self.generic_visit(node)
        return node


def marked(source: str, name: str):
    return ast.fix_missing_locations(Mark(name).visit(ast.parse(source)))


def took(site, value):
    HITS.add(tuple(site))
    return value


def mark_imports() -> None:
    """Every definition script loaded from here on records the branches it takes."""
    import builtins
    builtins.__zero_division__ = took
    plain = importlib.machinery.SourceFileLoader.get_code

    def get_code(self, fullname):
        path = Path(self.path)
        if path.parent == ORACLES:           # the definition scripts and the helpers they share
            return compile(marked(path.read_text(), path.stem.removesuffix("_definition_oracle")), str(path), "exec")
        return plain(self, fullname)
    importlib.machinery.SourceFileLoader.get_code = get_code


def nan_in(value) -> bool:
    if isinstance(value, (list, tuple)):
        return any(nan_in(x) for x in value)
    return isinstance(value, float) and math.isnan(value) and not unit_na(value)


def unit_na(value) -> bool:
    from runner import cells
    return cells.is_na(value)


class Slow(Exception):
    pass


UNITS: dict = {}


def script_of(area: str) -> Path:
    """The definition script of a manifest file: the one of its name, or the one whose AREA is that name."""
    named_so = ORACLES / f"{area}_definition_oracle.py"
    if named_so.is_file():
        return named_so
    return next(p for p in sorted(ORACLES.glob("*_definition_oracle.py")) if f'AREA = "{area}"' in p.read_text())


def met(manifest: dict, areas: dict, networks=NETWORKS, seconds: float = SECONDS) -> tuple[dict, set]:
    """({entry: the branches it took, and ("nan",) when it wrote one}, the entries stopped by the clock, which
    counts the seconds this process computes: a busy machine stops no more of them)."""
    def late(*_):
        raise Slow
    signal.signal(signal.SIGPROF, late)
    nets = [common.load_fixture(n) for n in networks]
    out, slow = collections.defaultdict(set), set()
    for e, spec in manifest.items():
        ospec = spec["oracles"]["definition"]
        area = areas[e]
        if area not in UNITS:
            UNITS[area] = unit.load_unit(script_of(area))
        for fx in nets:
            if not common.applies(spec, fx) or unit.declared_undefined(ospec, fx):
                continue
            HITS.clear()
            signal.setitimer(signal.ITIMER_PROF, seconds)
            try:
                value = UNITS[area].cell(e, spec, fx)
            except Slow:
                slow.add(e)
                break
            except (unit.Refused, unit.Declined, FileNotFoundError):    # no answer; a file of its own networks
                continue
            finally:
                signal.setitimer(signal.ITIMER_PROF, 0)
            if value is None:
                continue
            out[e] |= HITS
            if nan_in(value):
                out[e].add(("nan",))
    return out, slow


def met_beside(manifest: dict, areas: dict, workers: int) -> tuple[dict, set]:
    """met() with the scripts shared out among processes, one script to one process, the longest lists first."""
    lists = collections.defaultdict(dict)
    for e, spec in manifest.items():
        lists[areas[e]][e] = spec
    todo = sorted(lists.values(), key=len, reverse=True)
    taken, slow = {}, set()
    with multiprocessing.get_context("fork").Pool(workers) as pool:
        for a, b in pool.imap_unordered(functools.partial(met, areas=areas), todo, chunksize=1):
            taken.update(a)
            slow |= b
    return taken, slow


def definitions(manifest: dict) -> dict:
    """The entries whose definition states a measure: not those that hold a tool's own reading."""
    lineage = tomllib.loads((ROOT / "agreement" / "lineage.toml").read_text())
    readings = {e for b in lineage.get("restated", []) if b.get("reading") for e in b["entries"]}
    return {e: s for e, s in manifest.items() if "definition" in (s.get("oracles") or {}) and e not in readings
            and (s.get("params") or {}).get("fn") != "reading"}


def text(entry: str, manifest: dict, seen=()) -> str:
    """What the entry says of its definition, with the words of the entries it names."""
    spec = manifest[entry]
    d = spec["oracles"]["definition"]
    t = " ".join(str(x) for x in (d.get("call", ""), d.get("note", ""), d.get("undefined_reason", ""),
                                  spec.get("note", "")))
    for w in re.findall(r"\b[a-z][a-z0-9]*_[a-z0-9_]+\b", t) + re.findall(r"\bas ([a-z][a-z0-9]+)\b", t):
        if w != entry and w not in seen and "definition" in (manifest.get(w, {}).get("oracles") or {}):
            t += " " + text(w, manifest, (*seen, entry, w))
    return " ".join(t.split())


def written_nan(golden: Path = common.GOLDEN / "definition") -> set[str]:
    """The entries with a nan in a committed output of their definition."""
    return {p.stem for p in golden.glob("*/*.csv") if re.search(r"(^|\s)nan(\s|$)", p.read_text())}


def rows(path: Path = REGISTER) -> list[dict]:
    lines = [x for x in path.read_text().splitlines() if x and not x.startswith("#")]
    return [dict(zip(lines[0].split("\t"), x.split("\t"))) for x in lines[1:]]


def sides(manifest: dict, lineage, golden: Path = common.GOLDEN):
    """(entry, network, the definition's cell, {what a tool writes there: the lineages that do}) of every cell of the
    committed definition outputs with no value, 0 or 1 (the cells votes() reads) that at least one tool fills. `lineage(tool, entry)`: tools of one lineage are one voice."""
    @functools.lru_cache(1 << 16)
    def number(c):
        return None if c.lower() in ("nan", "na") else float(c) if re.fullmatch(r"-?(inf|[\d.]+(e[-+]?\d+)?)", c) else c

    def read(p):
        return [number(c) for c in p.read_text().split("\n", 1)[-1].split()]
    for e, spec in manifest.items():
        tools = [o for o in spec["oracles"] if o not in ("definition", "published") and "/" not in o]
        for p in sorted((golden / "definition").glob(f"*/{e}.csv")):
            ours = read(p)
            if not {None, 0.0, 1.0} & set(ours):
                continue
            files = {o: golden / o / p.parent.name / p.name for o in tools}
            theirs = [(lineage(o, e), xs) for o, f in files.items() if f.is_file() for xs in [read(f)] if len(xs) == len(ours)]
            network = p.parent.name
            for i, x in enumerate(ours):
                if theirs and x in (None, 0.0, 1.0):
                    said = collections.defaultdict(set)
                    for who, xs in theirs:
                        said[xs[i]].add(who)
                    yield e, network, x, said


def votes(cells, ruled: set) -> tuple[dict, dict]:
    """({entry without a value: (network, number, lineages)} where the tools share a number that nobody contests,
    {entry of `ruled`: (network, number, lineages)} where a tool gives no value beside the convention's number)."""
    shared, split = {}, {}
    for e, network, ours, said in cells:
        if ours is None and len(said) == 1:
            (x, who), = said.items()
            if x in (0.0, 1.0) and len(who) > 1:
                shared.setdefault(e, (network, x, sorted(who)))
        elif e in ruled and ours in (0.0, 1.0) and said.get(None):
            split.setdefault(e, (network, ours, sorted(said[None])))
    return shared, split


def voted(shared: dict, split: dict, listed: list[dict], manifest: dict) -> list[str]:
    """What the votes of the tools say against the register."""
    known = {r["what"]: r for r in listed if r["rule"] == "unwritten"}
    out = [f"{e}: takes {x:g} as a shared convention, and {', '.join(who)} gives no value there ({n}): the tools split, so "
           "no convention holds" for e, (n, x, who) in sorted(split.items())]
    out += [f"{e}: has no value where {', '.join(who)} all give {x:g} ({n}) and no tool anything else: a written convention "
            f"is its value (rule 2), an unwritten one needs a row of {REGISTER.name}"
            for e, (n, x, who) in sorted(shared.items()) if e not in known]
    for e, r in known.items():
        if e not in shared:
            out.append(f"{REGISTER.name}: {e}: no number is shared and uncontested there: remove the row")
        elif r["words"] not in text(e, manifest):
            out.append(f"{e}: its text does not hold {r['words']!r}, the words of its row")
    return out


def problems(manifest: dict, taken: dict, nan: set, listed: list[dict], slow=()) -> list[str]:
    """What is wrong: an entry that says nothing of its nan or its number, and a row nothing needs. `slow` are the
    entries the clock stopped and their scripts."""
    out = []
    sites = {(r["what"], r["words"]): r for r in listed if r["rule"] == "site"}
    ruled = {r["what"]: r for r in listed if r["rule"] in ("source", "convention")}
    used = set()
    for r in listed:
        if r["rule"] not in ("site", "source", "convention", "unwritten"):
            out.append(f"{REGISTER.name}: {r['what']}: rule {r['rule']!r} is not site, source, convention or unwritten")
        if len(r["why"].split()) < 4:
            out.append(f"{REGISTER.name}: {r['what']}: why must say who gives the value, or what the branch is")
    for e in manifest:
        hits = taken.get(e, set())
        said = text(e, manifest)
        if (("nan",) in hits or e in nan) and not NONE.search(said):
            out.append(f"{e}: its definition writes nan, and its text does not say where it has no value")
        for h in sorted(x for x in hits if len(x) > 1 and x[-1] != "nan"):
            branch = (f"{h[0]}.{h[1]}", f"{h[2]} -> {h[3]}")
            if branch in sites:
                used.add(branch)
            elif e in ruled:
                used.add(e)
                if ruled[e]["words"] not in said:
                    out.append(f"{e}: its text does not hold {ruled[e]['words']!r}, the words of its row")
            else:
                out.append(f"{e}: gives {h[3]} where {h[2]!r} decides ({branch[0]}), and {REGISTER.name} does "
                           "not say whether its source or a shared convention fixes that value")
    for k in [*sites, *ruled]:
        # a branch of an entry the clock stopped may be unseen: neither it nor a row of its script is called stale
        if k not in used and k not in slow and not (isinstance(k, tuple) and k[0].split(".")[0] in slow):
            out.append(f"{REGISTER.name}: {k if isinstance(k, str) else ' '.join(k)}: no definition takes it: remove the row")
    return out


def untagged(manifest: dict) -> list[str]:
    """The declarations of a number against no value that a random graph does not meet, or that excuse more."""
    out = []
    for e, spec in manifest.items():
        if "nan" not in (spec.get("non_numbers") or []) or (spec.get("params") or {}).get("fn") == "reading":
            continue
        for tool, o in spec["oracles"].items():
            if not any({str(v) for v in x.get("values", [])} & {"0", "1", "inf"} for x in o.get("expect") or []):
                continue
            when = o.get("differs_when") or []
            if "edge_case" in when or not when:
                out.append(f"{e}/{tool}: declares a number where the entry has no value by "
                           f"{'edge_case' if when else 'the names of networks'}: name the tag of the case")
    return out


def lineages(areas: dict):
    """(tool, entry) -> the source its value counts as (agreement/lineage.toml)."""
    sys.path.insert(0, str(ROOT / "scripts"))
    import corroboration
    lin = corroboration.load_lineage()
    return functools.lru_cache(None)(lambda o, e: corroboration.lineage_of(lin, o, e, areas[e]))


def main(command: str) -> int:
    mark_imports()
    by = common.load_manifest_by_area()
    areas = {e: a for a, entries in by.items() for e in entries}
    manifest = {e: spec for entries in by.values() for e, spec in entries.items()}
    entries = definitions(manifest)
    taken, slow = met_beside(entries, areas, os.cpu_count() or 1)
    nan = written_nan()
    listed = rows()
    if command == "list":
        ruled = {r["what"]: r for r in listed if r["rule"] in ("source", "convention")}
        for e in entries:
            if e in ruled:
                print(e, "gives a number", ruled[e]["rule"], ruled[e]["why"], sep="\t")
            elif ("nan",) in taken.get(e, ()) or e in nan:
                print(e, "no value", "", "", sep="\t")
        return 0
    bad = problems(entries, taken, nan, listed, slow | {areas[e] for e in slow}) + untagged(manifest)
    conventions = {r["what"] for r in listed if r["rule"] == "convention"}
    bad += voted(*votes(sides(entries, lineages(areas)), conventions), listed, entries)
    for p in bad:
        print(f"::error title=zero division::{p}")
    print(f"{len(entries)} definitions, {len(slow)} stopped after {SECONDS} s, {len(listed)} rows, {len(bad)} problems")
    return 1 if bad else 0


if __name__ == "__main__":
    if sys.argv[1:] not in (["check"], ["list"]):
        raise SystemExit("usage: zero_division.py check | list")
    raise SystemExit(main(sys.argv[1]))
