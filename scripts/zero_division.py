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
- A value can also stand without a constant in its branch: a default set before the test, or a term that a guard
  leaves out. So every division of the scripts is recorded too. An entry that writes a number on a network of
  DEGENERATE without a division it makes on another network (or with a 0 in the divisor) has a row: `source` or
  `convention` for the entry, or `skipped` with the reason why nothing is divided by 0 there.
- A second way reads no script, only the committed outputs (`given`). A number of a definition on a network of
  DEGENERATE is asked for its reason where a tool of its entry writes no value, in its file or by having none (absent: another
  tool answers there, and what keeps this one from it is no matter of directions, self-loops or parallel edges); where no tool of
  the entry has a value and the text states a quotient; and where the entry is another one but for a constant in place of its nan.
  The entry has a row `source` or `convention`, or `number` with the reason why the number is no 0/0.
- A number at 0/0 for which no written reason is known is not established. Its row is `unsettled`, says what is missing, and is
  printed by every check until the reason is found or the entry gives no value there.

The text of an entry is its definition's `call`, `note` and `undefined_reason`, the entry's `note`, and the definition text of the
entries it names ("as closeness_wf"). An entry that holds a tool's own reading (fn: reading) gives what
the tool gives and is left out. A row that no branch or entry needs is refused, so the table stays true.

A tool that gives a number where an entry has no value declares it (`expect: [{values: [0]}]`) by the tag of the
case (edgeless, one_node, null_graph), which a random graph carries too, and not by the names of networks nor by
`edge_case`, which also holds of two joined nodes, where a 0 would be wrong.

The committed networks hold no undirected one without an edge or with one alone, none of them with weights, and none of two modes
of which one has no nodes: BARELY makes them. A definition that ends in a ZeroDivisionError on one of them is a problem.

Boundary: a branch that no network of NETWORKS and no committed reference reaches is not seen, and a
division that Python itself refuses is an error of the script. A division that a script makes for some
nodes of a network and leaves out for others is seen on DEGENERATE alone. A quotient that a library makes (an inverse, a solver) is no
division of a script. The second way is silent where every tool
writes the definition's number and no entry has nan in its place: only the first sees those.
"""

from __future__ import annotations

import ast
import collections
import functools
import importlib.machinery
import json
import math
import multiprocessing
import os
import re
import signal
import sys
import tempfile
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")      # read when numpy is loaded: met_beside fills the cores itself
sys.path[:0] = [str(ROOT), str(ROOT / "harness"), str(ROOT / "harness" / "oracles")]
import common  # noqa: E402
import unit  # noqa: E402

ORACLES = ROOT / "harness" / "oracles"
REGISTER = ROOT / "harness" / "zero_division.tsv"
# the small ones first: the clock stops an entry on the larger
NETWORKS = ("empty", "single_node", "pair", "no_ties_und", "one_tie_und", "one_arc_weighted", "second_mode_empty", "first_mode_empty", "star8", "path10",
            "two_triangles_isolate", "complete5_dir", "weighted_dir", "twomode_split", "southern_women", "weighted_und")
DEGENERATE = NETWORKS[:3]       # no edge, one node, one arc: the divisors of most formulas are 0 on one of them
# the corpus has no undirected network without an edge or with one alone, and none of them with weights: made here
BARELY = {"no_ties_und": (5, False, []), "one_tie_und": (2, False, [(0, 1)]), "one_arc_weighted": (2, True, [(0, 1)]),
          "second_mode_empty": (1, False, []), "first_mode_empty": (2, False, [])}
MODES = {"second_mode_empty": [0], "first_mode_empty": [1, 1]}
TMP = tempfile.TemporaryDirectory(prefix="zero-division-")
MEANS = ("mean", "average", "fmean", "divide", "true_divide")       # np.mean(x), x.mean(): divisions without a sign
SECONDS = 4             # for one entry on one network: a slow search is not needed here
NONE = re.compile(r"\bno value|\bno number|\bnan\b|\bundefined\b|\bnot defined\b|\b0 ?/ ?0\b", re.I)
OPTIONS = {"weighted", "directed", "undirected", "normalized", "shared", "consistency", "loops"}     # an entry's own
QUOTIENT = re.compile(r" / |\bmean\b|\bshares?\b|\baverage|\bdivided\b|\bfractions? of\b|\bratio|\bover the\b", re.I)
HITS: set[tuple] = set()
MADE: set[tuple] = set()        # the divisions made, and in WHOLE those without a 0 in the divisor
WHOLE: set[tuple] = set()
BARE: set[tuple] = set()        # the divisions of a sum whose loop had a turn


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
            if constant(getattr(node, one)) not in (None, "nan") and constant(getattr(node, other)) == "nan":
                setattr(node, one, self.wrap(getattr(node, one), test))         # an option picks the number or no value
                break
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


def divides(node) -> str | None:
    """The field of `node` that holds a divisor, "" for a mean, None where nothing is divided or by a constant."""
    if isinstance(node, (ast.BinOp, ast.AugAssign)) and isinstance(node.op, ast.Div):
        field = "right" if isinstance(node, ast.BinOp) else "value"
        return None if isinstance(getattr(node, field), ast.Constant) else field
    if isinstance(node, ast.Call):
        if getattr(node.func, "id", "") == "Fraction" and len(node.args) == 2:
            return None if isinstance(node.args[1], ast.Constant) else "args"
        if getattr(node.func, "attr", "") in MEANS:
            return ""
    return None


SUMS = ("sum", "fsum")


def terms(tree) -> dict:
    """{id of a division: the loop that adds it up} where the division is made in the terms of a sum alone: in `x += ...`
    of a loop, or in sum(... for ...), with no test around that loop. Where the loop has no turn the sum has no terms and is 0
    whatever a term is, so nothing is chosen. A test inside the loop, or in the `if` of the terms, still counts."""
    out: dict = {}

    def walk(node, loop, guarded, adds):
        if isinstance(node, (ast.FunctionDef, ast.Lambda)):
            loop, guarded, adds = None, False, False
        elif isinstance(node, ast.For):
            for x in node.body:
                walk(x, None if guarded else node, guarded, False)
            for x in (node.iter, *node.orelse):
                walk(x, loop, guarded, adds)
            return
        elif isinstance(node, (ast.If, ast.IfExp, ast.While, ast.Try)):
            for x in ast.iter_child_nodes(node):
                walk(x, loop, True, adds)
            return
        elif isinstance(node, ast.AugAssign) and isinstance(node.op, (ast.Add, ast.Sub)):
            adds = loop is not None
        elif isinstance(node, ast.Call) and getattr(node.func, "attr", getattr(node.func, "id", "")) in SUMS and node.args \
                and isinstance(node.args[0], (ast.GeneratorExp, ast.ListComp)):
            comp = node.args[0]
            walk(comp.elt, comp.generators[0] if not guarded else None, guarded, not guarded)
            for x in (*comp.generators, *node.args[1:]):
                walk(x, loop, guarded, adds)
            return
        if loop is not None and adds and divides(node) is not None:
            out[id(node)] = loop
        for x in ast.iter_child_nodes(node):
            walk(x, loop, guarded, adds)
    walk(tree, None, False, False)
    return out


class Divisions(ast.NodeTransformer):
    """Wrap every divisor, so that a division is recorded when it is made, and what the loops of `sums` (terms) run over, so
    that a turn of the loop is."""

    def __init__(self, name: str, words: dict, sums: dict):
        self.name, self.words, self.sums, self.inside = name, words, sums, []

    def visit_FunctionDef(self, node):
        self.inside.append(node.name)
        self.generic_visit(node)
        self.inside.pop()
        return node

    def visit(self, node):
        told = [self.words[k] for k, loop in self.sums.items() if loop is node]
        if told:
            sites = [(self.name, self.inside[-1] if self.inside else "", w) for w in told]
            self.generic_visit(node)
            node.iter = ast.Call(ast.Name("__turns__", ast.Load()), [ast.Constant(tuple(sites)), node.iter], [])
            return node
        if id(node) not in self.words:
            return super().visit(node)
        field = divides(node)
        self.generic_visit(node)
        site = ast.Constant((self.name, self.inside[-1] if self.inside else "", self.words[id(node)]))

        def wrap(e, mean=False):
            return ast.Call(ast.Name("__division__", ast.Load()), [site, e, ast.Constant(mean)], [])
        if field == "":
            return wrap(node, True)
        if field == "args":
            node.args[1] = wrap(node.args[1])
        else:
            setattr(node, field, wrap(getattr(node, field)))
        return node


def marked(source: str, name: str):
    tree = ast.parse(source)
    words = {id(x): ast.unparse(x) for x in ast.walk(tree) if divides(x) is not None}       # before Mark writes in it
    sums = terms(tree)
    return ast.fix_missing_locations(Divisions(name, words, sums).visit(Mark(name).visit(tree)))


def turns(sites, values):
    """`values`, the divisions `sites` recorded when the first of them is asked for."""
    first = True
    for x in values:
        if first:
            BARE.update(sites)
            first = False
        yield x


def sums_of(path: Path) -> set[tuple]:
    """(script, function, division) of the divisions that are made in the terms of a sum alone (terms)."""
    tree, out = ast.parse(path.read_text()), set()
    held, name = terms(tree), path.stem.removesuffix("_definition_oracle")

    def walk(node, inside):
        if isinstance(node, ast.FunctionDef):
            inside = node.name
        if id(node) in held:
            out.add((name, inside, ast.unparse(node)))
        for x in ast.iter_child_nodes(node):
            walk(x, inside)
    walk(tree, "")
    return out


def took(site, value):
    HITS.add(tuple(site))
    return value


def made(site, value, mean: bool):
    """Record a division: `value` is its divisor, or the result of a mean, whose divisor is not at hand."""
    import numpy as np
    if not site[1]:
        return value            # a constant of the script, made once when it is loaded
    MADE.add(tuple(site))
    if mean or not (np.asarray(value) == 0).any():
        WHOLE.add(tuple(site))
    return value


def mark_imports() -> None:
    """Every definition script loaded from here on records the branches it takes."""
    import builtins
    builtins.__zero_division__, builtins.__division__, builtins.__turns__ = took, made, turns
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


def number_in(value) -> bool:
    """Whether a number is among the values: not a nan, NA or text."""
    if isinstance(value, (list, tuple)):
        return any(number_in(x) for x in value)
    if hasattr(value, "tolist"):
        return number_in(value.tolist())
    return isinstance(value, (int, float)) and value == value


def unit_na(value) -> bool:
    from runner import cells
    return cells.is_na(value)


class Slow(Exception):
    pass


UNITS: dict = {}
MEMOS: list = []        # the caches of the scripts: what one entry computed for the next one would hide its divisions


def fresh() -> None:
    """Empty every cache of the definition scripts, so that an entry makes its own divisions and takes its own branches."""
    for m in MEMOS:
        getattr(m, "cache_clear", getattr(m, "clear", None))()


def find_memos() -> None:
    """The caches of the scripts loaded so far: functions with cache_clear, and dictionaries that are empty once the script is loaded."""
    MEMOS[:] = [v for m in list(sys.modules.values()) if Path(getattr(m, "__file__", None) or "/").parent == ORACLES
                for v in vars(m).values() if hasattr(v, "cache_clear") or isinstance(v, dict) and (not v or any(v is x for x in MEMOS))]


SUMMED: set[tuple] = set()      # sums_of every script


def script_of(area: str) -> Path:
    """The definition script of a manifest file: the one of its name, or the one whose AREA is that name."""
    named_so = ORACLES / f"{area}_definition_oracle.py"
    if named_so.is_file():
        return named_so
    return next(p for p in sorted(ORACLES.glob("*_definition_oracle.py")) if f'AREA = "{area}"' in p.read_text())


def barely(name: str) -> common.Fixture:
    n, directed, edges = BARELY[name]
    w, types = [2.0] * len(edges), MODES.get(name)
    if types:           # the scripts read the modes from the network's directory: its name is a path, which FIXTURES / name is then
        d = Path(TMP.name) / name
        d.mkdir(exist_ok=True)
        (d / "meta.json").write_text(json.dumps({"n": n, "directed": directed, "type": types}))
        (d / "edges.csv").write_text("from,to\n")
        name = str(d)
    return common.Fixture(name, n, directed, True, sorted(common.structure_tags(n, edges, directed, w, types)),
                          [a for a, _b in edges], [b for _a, b in edges], w)


def met(manifest: dict, areas: dict, networks=NETWORKS, seconds: float = SECONDS) -> tuple[dict, dict]:
    """({entry: the branches it took, ("nan",) when it wrote one, and ("skipped", script, function, division) for a
    division it makes on some network and not on one of DEGENERATE where it writes a number}, {entry stopped by the clock:
    the network it stopped on, which was not seen, nor those after it}). The clock counts the seconds this process
    computes: a busy machine stops no more of them."""
    rang = []

    def late(*_):
        rang.append(True)
        raise Slow
    signal.signal(signal.SIGPROF, late)
    nets = [barely(n) if n in BARELY else common.load_fixture(n) for n in networks]
    out, slow = collections.defaultdict(set), {}
    for e, spec in manifest.items():
        ospec = spec["oracles"]["definition"]
        area = areas[e]
        if area not in UNITS:
            fresh()
            UNITS[area] = unit.load_unit(script_of(area))
            find_memos()
        if not SUMMED:
            SUMMED.update(*map(sums_of, ORACLES.glob("*.py")))
        divided, bare = set(), set()
        for fx in nets:
            if not common.applies(spec, fx) or unit.declared_undefined(ospec, fx):
                continue
            for seen in (HITS, MADE, WHOLE, BARE):
                seen.clear()
            fresh()
            rang.clear()
            signal.setitimer(signal.ITIMER_PROF, seconds)
            try:
                value = UNITS[area].cell(e, spec, fx)
            except Slow:
                slow[e] = Path(fx.name).name
                break
            except (unit.Refused, unit.Declined, FileNotFoundError):    # no answer; a file of its own networks
                continue
            except Exception as x:      # an error is no number; on the committed networks it is a fault of the script
                if rang:                # NumPy's comparison of rows says TypeError when the clock stops it
                    slow[e] = Path(fx.name).name
                    break
                if Path(fx.name).name not in BARELY:
                    raise
                if isinstance(x, ZeroDivisionError):
                    out[e].add(("stops", Path(fx.name).name))
                continue
            finally:
                signal.setitimer(signal.ITIMER_PROF, 0)
            if value is None:
                continue
            out[e] |= HITS
            divided |= MADE
            if Path(fx.name).name in (*DEGENERATE, *BARELY) and number_in(value):
                bare.add(frozenset(WHOLE | {x for x in SUMMED if x not in BARE}))
            if nan_in(value):
                out[e].add(("nan",))
        out[e] |= {("skipped", *site) for site in divided if any(site not in whole for whole in bare)}
    return out, slow


def met_beside(manifest: dict, areas: dict, workers: int) -> tuple[dict, dict]:
    """met() with the scripts shared out among processes, one script to one process, the longest lists first."""
    lists = collections.defaultdict(dict)
    for e, spec in manifest.items():
        lists[areas[e]][e] = spec
    todo = sorted(lists.values(), key=len, reverse=True)
    taken, slow = {}, {}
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


def sides(manifest: dict, lineage, golden: Path = common.GOLDEN, networks=("*",)):
    """(entry, network, the definition's cell, {what a tool writes there: the lineages that do}) of every cell of the
    committed definition outputs with no value, 0 or 1 (the cells votes() reads) that at least one tool fills; of `networks` alone, every cell. `lineage(tool, entry)`: tools of one lineage are one voice."""
    every = networks != ("*",)
    @functools.lru_cache(1 << 16)
    def number(c):
        return None if c.lower() in ("nan", "na") else float(c) if re.fullmatch(r"-?(inf|[\d.]+(e[-+]?\d+)?)", c) else c

    def read(p):
        return [number(c) for c in p.read_text().split("\n", 1)[-1].split()]
    for e, spec in manifest.items():
        tools = [o for o in spec["oracles"] if o not in ("definition", "published") and "/" not in o]
        for p in sorted(p for n in networks for p in (golden / "definition").glob(f"{n}/{e}.csv")):
            ours = read(p)
            if not every and not {None, 0.0, 1.0} & set(ours):
                continue
            files = {o: golden / o / p.parent.name / p.name for o in tools}
            theirs = [(lineage(o, e), xs) for o, f in files.items() if f.is_file() for xs in [read(f)] if len(xs) == len(ours)]
            network = p.parent.name
            for i, x in enumerate(ours):
                if theirs and (every or x in (None, 0.0, 1.0)):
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


RULES = ("site", "skipped", "number", "source", "convention", "unwritten", "unsettled")


def problems(manifest: dict, taken: dict, nan: set, listed: list[dict], slow=(), found=()) -> list[str]:
    """What is wrong: an entry that says nothing of its nan or its number, and a row nothing needs. `slow` are the
    entries the clock stopped and their scripts; `found` those whose number the committed outputs put in question (given)."""
    out = []
    sites = {(r["what"], r["words"]): r for r in listed if r["rule"] == "site"}
    ruled = {r["what"]: r for r in listed if r["rule"] in ("source", "convention", "unsettled")}
    skipped = {(r["what"], r["words"]) for r in listed if r["rule"] == "skipped"}
    used = set(found)
    for r in listed:
        if r["rule"] not in RULES:
            out.append(f"{REGISTER.name}: {r['what']}: rule {r['rule']!r} is none of {', '.join(RULES)}")
        if len(r["why"].split()) < 4:
            out.append(f"{REGISTER.name}: {r['what']}: why must say who gives the value, or what the branch is")
    for e in manifest:
        hits = taken.get(e, set())
        said = text(e, manifest)
        if (("nan",) in hits or e in nan) and not NONE.search(said):
            out.append(f"{e}: its definition writes nan, and its text does not say where it has no value")
        out += [f"{e}: its definition ends in a division by 0 on {h[1]}" for h in sorted(hits) if h[0] == "stops"]
        for h in sorted(x for x in hits if x[0] == "skipped"):
            keys = {(f"{h[1]}.{h[2]}", h[3]), (e, h[3])} & skipped
            used |= keys
            if e in ruled:
                used.add(e)
                if ruled[e]["words"] not in said:
                    out.append(f"{e}: its text does not hold {ruled[e]['words']!r}, the words of its row")
            elif not keys:
                out.append(f"{e}: gives a number on a network of {', '.join((*DEGENERATE, *BARELY))} without the division {h[3]!r} "
                           f"({h[1]}.{h[2]}) it makes elsewhere, and {REGISTER.name} does not say why")
        for h in sorted(x for x in hits if len(x) > 1 and x[-1] != "nan" and x[0] not in ("skipped", "stops")):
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
    for k in [*sites, *ruled, *skipped]:
        # a branch of an entry the clock stopped may be unseen: neither it nor a row of its script is called stale
        if k not in used and k not in slow and not (isinstance(k, tuple) and k[0].split(".")[0] in slow):
            out.append(f"{REGISTER.name}: {k if isinstance(k, str) else ' '.join(k)}: no definition takes it: remove the row")
    return list(dict.fromkeys(out))




def written(entries, golden: Path = common.GOLDEN / "definition") -> dict:
    """{entry: {network: its cells}} of the committed outputs of the definitions: a number, nan for no value, or text."""
    out = collections.defaultdict(dict)
    for p in golden.glob("*/*.csv"):
        if p.stem in entries and p.stat().st_size < 200_000:        # the largest networks are not needed to know a twin
            out[p.stem][p.parent.name] = [
                math.nan if c in ("nan", "NA") else float(c) if re.fullmatch(r"-?(inf|[\d.]+(e[-+]?\d+)?)", c) else c
                for c in p.read_text().split("\n", 1)[-1].split()]
    return out


def twins(cells: dict) -> dict:
    """{entry: (the other entry, network, number)} where an entry is another one but for one constant that stands
    wherever the other has no value: the constant is chosen, since the other finds none. Two entries are the same when no
    other cell differs, and numbers other than 0 and 1 agree on three networks or more."""
    def gone(x):
        return isinstance(x, float) and math.isnan(x)

    def alike(a, b):
        return a == b or isinstance(a, float) and isinstance(b, float) and abs(a - b) <= 1e-9 * max(abs(a), abs(b)) < math.inf

    def constant_gap(a, b):
        gaps, agree = [], 0
        for g in a.keys() & b.keys():
            if len(a[g]) != len(b[g]):
                return None
            agree += any(isinstance(x, float) and x not in (0.0, 1.0) and not gone(x) for x in a[g])
            for x, y in zip(a[g], b[g]):
                if gone(x):
                    if isinstance(y, float) and not gone(y):
                        gaps.append((y, g))
                elif not alike(x, y):
                    return None
        return min(gaps) if agree >= 3 and len({y for y, _g in gaps}) == 1 else None
    holed = [e for e, v in cells.items() if any(gone(x) for c in v.values() for x in c)]
    out = {}
    for one in sorted(holed):
        for other in sorted(cells):
            if other != one and other not in out and (gap := constant_gap(cells[one], cells[other])):
                out[other] = (one, gap[1], gap[0])
    return out


SCOPE = {"directed", "undirected", "loops", "multi_edges"}      # what a tool's kind of graph leaves out, whatever the divisors are


def absent(manifest: dict, cells: dict, golden: Path = common.GOLDEN) -> dict:
    """{entry: (tool, network)} where a tool is declared to have no value beside a number of the definition that another tool gives
    too: most tools refuse a 0/0 in this way, and write no nan."""
    out = {}
    for e, by_network in cells.items():
        if (manifest[e].get("params") or {}).get("fn") == "reading":
            continue
        tools = {o: b or {} for o, b in manifest[e]["oracles"].items() if o not in ("definition", "published") and "/" not in o}
        for g in DEGENERATE:
            if not any(isinstance(x, float) and not math.isnan(x) for x in by_network.get(g, ())):
                continue
            meta = json.loads((ROOT / "harness" / "fixtures" / g / "meta.json").read_text())
            tags = {*meta["tags"], "directed" if meta["directed"] else "undirected"}
            gone = [o for o in tools if not (golden / o / g / f"{e}.csv").is_file()]
            for o in gone if len(gone) < len(tools) else ():
                by = tags & set(tools[o].get("undefined_when") or [])
                if not by & SCOPE and (by or g in (tools[o].get("undefined_on") or [])):
                    out.setdefault(e, (o, g))
    return out


def given(manifest: dict, cells: dict, tools_cells, golden: Path = common.GOLDEN) -> dict:
    """{entry: why its number on a network of DEGENERATE is asked for a reason}, from the committed outputs alone."""
    out = {e: f"the number is {x:g} where {one} has no value ({n}) and the two entries are the same elsewhere"
           for e, (one, n, x) in twins(cells).items()}
    for e, network, ours, said in tools_cells:
        if network in DEGENERATE and isinstance(ours, float) and said.get(None):
            out.setdefault(e, f"{', '.join(sorted(said[None]))} gives no value beside its {ours:g} ({network})")
    for e, (o, g) in absent(manifest, cells, golden).items():
        out.setdefault(e, f"{o} is declared to have no value beside it ({g})")
    for e, by_network in cells.items():
        tools = [o for o in manifest[e]["oracles"] if o not in ("definition", "published") and "/" not in o]
        for g in DEGENERATE:
            if tools and QUOTIENT.search(str(manifest[e]["oracles"]["definition"].get("call", ""))) \
                    and any(isinstance(x, float) and not math.isnan(x) for x in by_network.get(g, ())) \
                    and not any((golden / o / g / f"{e}.csv").is_file() for o in tools):
                out.setdefault(e, f"no tool of the entry has a value there ({g})")
    return out


def unreasoned(found: dict, listed: list[dict], manifest: dict) -> list[str]:
    """What the committed outputs say against the register."""
    ruled = {r["what"]: r for r in listed if r["rule"] in ("source", "convention", "number", "unsettled")}
    out = [f"{e}: gives a number on a network where divisors vanish, {why}, and {REGISTER.name} does not say why"
           for e, why in sorted(found.items()) if e not in ruled]
    for e, r in ruled.items():
        if r["rule"] == "number" and e not in found:
            out.append(f"{REGISTER.name}: {e}: its number is not in question: remove the row")
        elif e in found and r["words"] not in text(e, manifest):
            out.append(f"{e}: its text does not hold {r['words']!r}, the words of its row")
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
        ruled = {r["what"]: r for r in listed if r["rule"] in ("source", "convention", "unsettled")}
        for e in entries:
            if e in ruled:
                print(e, "gives a number", ruled[e]["rule"], ruled[e]["why"], sep="\t")
            elif ("nan",) in taken.get(e, ()) or e in nan:
                print(e, "no value", "", "", sep="\t")
        return 0
    lineage = lineages(areas)
    asked = given(entries, written(entries), sides(entries, lineage, networks=DEGENERATE))
    bad = problems(entries, taken, nan, listed, set(slow) | {areas[e] for e in slow}, asked) + untagged(manifest)
    conventions = {r["what"] for r in listed if r["rule"] == "convention"}
    bad += voted(*votes(sides(entries, lineage), conventions), listed, entries)
    bad += unreasoned(asked, listed, entries)
    bad = list(dict.fromkeys(bad))
    for p in bad:
        print(f"::error title=zero division::{p}")
    for r in listed:
        if r["rule"] == "unsettled":
            print(f"no written reason is known: {r['what']}: {r['why']}")
    for e, network in sorted(slow.items()):
        later = NETWORKS[NETWORKS.index(network):]
        print(f"stopped after {SECONDS} s, not judged on {', '.join(later)}: {e}")
    print(f"{len(entries)} definitions, {len(slow)} stopped after {SECONDS} s, {len(listed)} rows, {len(bad)} problems")
    return 1 if bad else 0


if __name__ == "__main__":
    if sys.argv[1:] not in (["check"], ["list"]):
        raise SystemExit("usage: zero_division.py check | list")
    raise SystemExit(main(sys.argv[1]))
