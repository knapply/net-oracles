#!/usr/bin/env python3
"""Corroboration: how many independent sources agree on each reference value,
counted per row and per measure from the committed harness/ (manifest, fixtures
and goldens of this commit, not a pinned pack), with the known-answer families
of answers/families/ as sources of their own.

    python3 scripts/corroboration.py count [--tables DIR]   # write data/corroboration/
    python3 scripts/corroboration.py check [--tables DIR]   # fail if stale, if a count rose, a case is contradicted,
                                                            # two reference values disagree, a plant is missed or
                                                            # a definition import is unreviewed
    (--answers DIR and --pin FILE read a planted copy instead, and --plant FIXTURE/ENTRY/ORACLE:INDEX:VALUE
    puts VALUE at INDEX of one side's vector before the comparison: the workflow's planted faults)

A value with one source is not yet an established answer. This script says
which values have a second source and which do not.

Sources. Every oracle side of a (fixture, entry) is assigned a lineage by the
rule written at the head of agreement/lineage.toml: the tool's library in
data/tools.json, the [[source]] and [[wrapper]] lines there, `definition` for
the definition oracle unless a reviewed [[shared]] import makes it the
library it calls or a [[restated]] table names the tool whose procedure it
writes out again, and `answers:FAMILY` for a known-answer case. Two sides of
one lineage are one source. A value that a tool-side script written here
computed is `definition` too: agreement/delivers.tsv declares for every tool side what
the tool itself delivers (the value, an object the script tests, steps the script
combines, or the input alone), the last two are lineage `definition`, and so are the
fixtures of a side's `exact_on`. `delivers_review` refuses a side without a line.

Restated procedures. A definition that follows one tool's procedure (its
output order, tie rule, default or numerical routine) agrees with that tool by
construction, so the pair says the restatement is faithful and nothing about
the value. The [[restated]] tables of agreement/lineage.toml list those
entries with the reason and with what would corroborate each (an order-free
or validity companion row, an exact known answer, a second external tool);
`restated_review` holds the tables to that form, and an entry of one that has
no other source carries the reason kind `restated` from there.

Readings. A [[restated]] table marked `reading = true` holds entries that are no measure at all: each
computes what one tool returns under its own reading, so that the tool's declared difference in the
measure's own entry can be held to a value (harness/declared.md). The entries of
harness/manifest/readings.yaml are such a table by one line (`entries = "*"`, the tool of each being its
`params.tool`: readings_tables writes them out). They carry the tool's lineage by the same rule, take no
side of another lineage (restated_review), and their rows have the status `reading`: counted apart,
never a source of a value and never waiting for one.

Rows. A row is one (fixture, entry) of the small corpus whose sides are built
as the reference packs build them (scripts/refpack.py rows). A side has a
value when its class is `value` or `documented` and its golden exists; `bound`
and `undefined` sides have none. A row is value-checked when at least one side
of class `value` has a value, unless every side with a value reads a golden whose
reference outputs are one constant on every fixture and from every oracle
(runner.references.constant_references, harness/constant_references.tsv): a
`*_valid` entry answering 1 everywhere, a fixed count. Such a row (`constant`)
is not value-checked: a candidate that returns the constant matches it without
computing anything, and two tools writing the same constant agree without
saying anything about the input. Two sides of different lineages agree when
runner.judge.compare matches their vectors at the pair tolerance of the
agreement lane (the sum of the two sides' tolerances), or both vectors are empty
(the same answer: an empty set of cut points, bridges or center nodes, which
the agreement lane calls vacuous); a known-answer case,
being exact, agrees with a side within that side's own tolerance. The row's
`agreeing` count is the largest number of lineages that agree with one side
(that side's lineage included); the row is corroborated when it is 2 or more.
`sources` is the number of lineages with a value.

    corroborated   agreeing >= 2
    single         one lineage has a value
    split          two or more lineages have values and none agree (documented
                   conventions, or a difference the agreement lane reports)
    reading        the entry computes a tool's own reading ([[restated]] with `reading = true`): the
                   definition oracle restates that tool there, so the row checks the tool against
                   its documentation and establishes no value
    constant       every side's reference is one constant on every fixture: no
                   value check (counted apart, never corroborated); summary.json says how many
                   the runner computes from the answered object, where a wrong object fails
                   (a constant entry has no other row: a row of it on which sources agree on a marker is constant too)
    no_value       every side with a value holds only a marker (-1, NA, nan, nothing) that our
                   scripts wrote: no value check, never corroborated

Markers. A side whose every number is -1, NA or nan, or which is an empty list, may give an answer
("no such cycle", "0/0", an error of the tool) or only our script's sign that it asked no tool (a size
limit, a test of its own). agreement/no_value.toml says which, per entry, and on which fixtures. Two
sides that both carry our own marker agree on nothing: they are never counted as agreeing, and a row
where every side does is `no_value`. `check` fails on a row of only -1 whose entry is not in that
file, and on a line there that no row bears out. summary.json counts the corroborated rows that hold
only a marker which the tools gave.

A restated definition carries its tool's name only on a row where that tool has a value. Entries whose
references are equal on every fixture and from every oracle both have (`repeats`), or that
harness/inseparable.toml proves equal on every network, are one piece of evidence: summary.json `told_apart` counts each group once.

Disagreements. Two sides of class `value` and of different lineages on one row are two reference
values for one answer. When they differ beyond the pair tolerance `check` fails and names the row:
a candidate could not match both, so one of them is not a reference (the side's tolerance is not
what its method leaves, the side follows a convention it must declare, or the tool is wrong). A
side of class `documented` is exempt by its declaration, a bound has no value to disagree with.
Plants: on one agreeing pair of `value` sides per area, a value moved by twice the pair tolerance
must come out as a disagreement and by half of it as agreement (tolerance 0: one ulp, a
disagreement).

Basis. A corroborated row says by what it is corroborated, the strongest that holds on the row
(`basis` in rows.csv; counted per entry in entries.csv and in summary.json `corroborated_by`):

    two_tools           two or more sources outside this repository agree (tools of different
                        lineages, or a tool and values printed in the literature)
    definition_tool     the definition oracle, this repository's own code, and exactly one such source
    tool_answer         one such source and a known-answer case
    definition_answer   the definition oracle and a known-answer case, no tool

`definition_tool` rows in an area that holds one tool's functions, where the definition oracle
evaluates the procedure that tool documents ([[tool_area]] in agreement/lineage.toml) and the
agreeing source is that tool, are counted apart (`definition_tool_in_tool_area`): agreement there
shows that the tool does what its documentation says, not that two independent readings of a
published definition meet.

Limits. An entry whose every side is compared as a bound (compare le or ge) holds no value of a tool's
answer, so none of its rows is value-checked. Where two independent sources state the same limit it is
`limit-established`: at least one network has a limit from two lineages, and on every such network they are
equal within LIMIT_REL of their size (a relative window alone: an absolute one would let a small limit be
anything). That says that the limit is right, not that an answer is: such an entry is never counted with the
corroborated ones, nor its measure with the established ones. Its reason (kind `limit`) names the two
sources. Two faults are planted in every such entry on every count: one side copied from the other (its
lineage is then the other's), and one side off by a unit; neither may leave the status standing.

Vectors. For comparison with the per-vector count of the review that asked
for this (one (fixture, entry, oracle) side of class `value`): a vector is
corroborated when a side of another lineage, or a known-answer case, agrees
with it.

Measures. A manifest entry is corroborated when every value-checked row is,
partial when some are, uncorroborated when none is, and no-reference when it
has no value-checked row, and constant when its rows are all constant (the
constant references of harness/constant_references.tsv: their reason is there).
An entry with corroborated rows is `trivial` when none of them takes work: each holds only a marker, or
stands on a network of fewer than three nodes, or is an answer that a rule without any method gives
(scripts/trivial_references.py: 0, one number, the number of nodes or of edges, the nodes in their own order, the components, one bag of all nodes). A program that knows
nothing of the measure matches them, so such an entry is counted apart, never with the corroborated or partial
ones, and it establishes no measure. Its rows keep their status. Where the trivial answer is the right one on
every network harness/trivial_references.tsv says so (`right`), and the entry counts like any other.
The gate (agreement/corroboration_pin.toml) pins the numbers of uncorroborated
entries, of uncorroborated value-checked rows, of no-reference entries and of
constant entries: `check` fails when any is above the pin, and also when
it is below (lower the pin in the same change, so the pin is always the
count). agreement/corroboration_lost.tsv names, by cause, the rows an update left without a second
source. A raise of the pin is audited: agreement/corroboration_raise.tsv lists
every uncorroborated row and entry the raise holds and the scope it may hold
(fixtures and entries a change admitted); `check` fails when a listed row or
entry gains a second source (it leaves the list and the pin falls) or when an
uncorroborated row of the scope is not listed.

Named reasons. An entry that has no second source by design names why in
agreement/no_second_source.toml ([[entry]] with `entry`, `kind` and `reason`;
REASON_KINDS below). A reason on an entry that is corroborated or partial
fails (it gained a source: remove the reason), and a `bound` whose sides are
not all compared as bounds fails. The one exception is `proprietary` (ROW_KINDS):
it may stand on a partial entry, to say that the rows without a second source
are documented only by a closed tool the harness cannot run; it needs a
non-empty `documented_in` (the manual section), a definition oracle and a
known-answer family on the entry, and it changes no row's status and no count. `unexplained_entries`, the uncorroborated
and no-reference entries without a reason, is pinned with the other counts:
the lock needs it at zero.

Lanes. Every entry that is not corroborated is listed in
data/corroboration/lanes.csv with its second-source lane (N11a to N11d, by
area, LANES below) and a suggested second source: the tools data/capabilities.csv
says document the measure (reported-in-docs) and that are of a lineage the
entry lacks, else a known-answer family.

Known answers. answers/families/*.toml (format: answers/README.md) bind exact
values, derived by hand, to (fixture, entry) rows of the harness. A case
contradicted by a side it should agree with fails `check` (the case, the
golden or the definition is wrong; the disagreement is to be explained).
Plants: for every case, its value moved to twice the tolerance must come out
contradicted and at half of it agreeing (tolerance 0: one ulp, contradicted),
and every named plant of the family (a plausible wrong value, such as another
convention's answer) must come out contradicted.

Outputs (data/corroboration/, and answers/lanes.md for readers): summary.json (counts per area and oracle,
the pin, the plants), entries.csv (one line per manifest entry), lanes.csv.
The full row table (rows.csv, one line per (fixture, entry)) is written by
--tables and its sha256 recorded in summary.json.

Needs PyYAML.
"""
from __future__ import annotations

import argparse
import ast
import collections
import csv
import fnmatch
import functools
import hashlib
import io
import itertools
import json
import math
import os
import re
import sys
import tomllib
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import agreement as agr  # noqa: E402
import entries  # noqa: E402
import golden_audit  # noqa: E402
import refpack  # noqa: E402
import trivial_references  # noqa: E402
from runner import cells  # noqa: E402
from runner import judge as judgemod  # noqa: E402
from runner import lineage as linmod  # noqa: E402
from runner import randomized  # noqa: E402
from runner import references as refs  # noqa: E402
from runner.lineage import OURS, computed_here, lineage_of, load_delivers  # noqa: E402,F401
from runner.schema import Outcome  # noqa: E402

HARNESS = ROOT / "harness"
DATA = ROOT / "data"
OUT = DATA / "corroboration"
LINEAGE = ROOT / "agreement" / "lineage.toml"
PIN = ROOT / "agreement" / "corroboration_pin.toml"
REASONS = ROOT / "agreement" / "no_second_source.toml"
DELIVERS = ROOT / "agreement" / "delivers.tsv"
NO_VALUE = ROOT / "agreement" / "no_value.toml"
LANES_MD = ROOT / "answers" / "lanes.md"
ANSWERS = ROOT / "answers" / "families"
DEFINITION = "definition"
READING_TOOL = "params.tool"   # the `lineage` of a [[restated]] table whose entries each name their tool
VALUED = ("value", "documented")
LIMIT = "limit-established"
TRIVIAL = "trivial"

# Second-source lanes of the lock plan, by manifest area. N11a and N11b are named
# by the plan; N11c takes the shims, graph theory, trees and the other algorithmic
# areas, N11d groups, the extra centralities and the rest.
LANES = {
    "N11a": ("temporal", "rem"),
    "N11b": ("communities", "community_nx", "models_fit", "ergm", "trees_random", "epidemics", "random_walks",
             "sbm", "latent_space"),
    "N11c": ("nx_shims", "nx_order", "nx_power", "graph_theory", "trees", "traversal", "traversal_b", "paths",
             "cycles", "flow", "matching", "planarity", "isomorphism", "automorphisms", "combinatorial",
             "orderings", "connectivity", "cut_measures", "graph_matrices", "structure_nx", "bipartite_nx"),
}
LANE_REST = "N11d"

# Python package of a tool, for the import review of the definition scripts.
IMPORTS = {"networkx": "networkx", "igraph": "igraph", "pyigraph": "igraph", "networkit": "networkit",
           "graphtool": "graph_tool", "rustworkx": "rustworkx", "sknetwork": "sknetwork", "graphblas": "graphblas",
           "cdlib": "cdlib", "infomap": "infomap", "graspologic": "graspologic", "cpnet": "cpnet", "bctpy": "bct",
           "nauty": "pynauty", "scipy": "scipy", "powerlaw": "powerlaw"}


# ------------------------------------------------------------------ inputs

class Tree(dict):
    """The files of harness/ that rows() reads, {relative path: bytes}, read on first use."""

    def __init__(self, base: Path):
        super().__init__()
        self.base = base
        self.paths = []
        for top in ("manifest", "fixtures", "golden"):
            for dp, _dn, fn in os.walk(base / top):
                for f in fn:
                    self.paths.append(os.path.relpath(os.path.join(dp, f), base).replace(os.sep, "/"))
        self.paths.sort()
        self.known = set(self.paths)

    def __iter__(self):
        return iter(self.paths)

    def __contains__(self, k):
        return k in self.known

    def __getitem__(self, k):
        if k not in self.known:
            raise KeyError(k)
        return (self.base / k).read_bytes()


def looped() -> frozenset:
    """The undirected networks of harness/fixtures with a self-loop: the ones a [[loops_once]] table is about."""
    metas = {p.parent.name: json.loads(p.read_text()) for p in (HARNESS / "fixtures").glob("*/meta.json")}
    return frozenset(g for g, m in metas.items() if not m["directed"] and "loops" in m.get("tags", []))


def with_arcs() -> frozenset:
    """The directed networks of harness/fixtures that have an arc: the ones an [[arcs_read]] table is about."""
    metas = {p.parent.name: json.loads(p.read_text()) for p in (HARNESS / "fixtures").glob("*/meta.json")}
    return frozenset(g for g, m in metas.items() if m["directed"] and "edgeless" not in m.get("tags", []))


def load_lineage(path: Path = LINEAGE) -> dict:
    return {**linmod.load(path), "looped": looped(), "arcs": with_arcs()}


def takes_work(spec: dict, values, markers_only: bool, graph) -> bool:
    """Whether a corroborated value says something of the tool that gives it. `graph()`: (n, the components of
    trivial_references.parts, how many edges its file lists) of the network."""
    if markers_only:
        return False
    if trivial_references.own_input(spec) or spec.get("object"):     # its own cases; or the runner tests the object
        return True
    n, comps, m = graph()
    return trivial_references.fits(list(values), spec.get("compare") == "partition", n, comps, m=m) == set()


def module_names(path: Path) -> tuple[dict, ast.Module]:
    """({the name a script binds: the dotted name it imports}, its syntax tree), at module level or inside
    functions."""
    tree, bound = ast.parse(path.read_text()), {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                bound[a.asname or a.name.split(".")[0]] = a.name if a.asname else a.name.split(".")[0]
                bound.setdefault("import " + a.name, a.name)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            for a in node.names:
                bound[a.asname or a.name] = f"{node.module}.{a.name}"
    return bound, tree


def with_helpers(script: Path) -> list[Path]:
    """The script and the modules of the harness that it imports, directly or through another one. The definition
    script of another area is not among them: it is reviewed under its own."""
    found, todo = [], [script]
    while todo:
        path = todo.pop()
        if path in found:
            continue
        found.append(path)
        for name in {n.split(".")[0] for n in module_names(path)[0].values()}:
            todo += [p for d in (script.parent, script.parent.parent) for p in (d / f"{name}.py",)
                     if p.exists() and not name.endswith("_definition_oracle")]
    return found


def module_imports(path: Path) -> set[str]:
    """Top-level package names a script and its helper modules import anywhere."""
    return {n.split(".")[0] for p in with_helpers(path) for n in module_names(p)[0].values()}


# What of numpy.linalg and SciPy computes no answer by itself: an exception, the parts of a problem, a norm.
NO_ROUTINE = {"numpy.linalg.LinAlgError", "numpy.linalg.norm", "scipy.optimize.Bounds",
              "scipy.optimize.LinearConstraint", "scipy.sparse.lil_matrix"}


def routines(path: Path) -> set[str]:
    """The functions of numpy.linalg and SciPy that a script or one of its helper modules names, written in full:
    the numerical routines it may share with a tool. The element-wise arithmetic of numpy is not among them."""
    out = set()
    for p in with_helpers(path):
        bound, tree = module_names(p)
        inner = {id(n.value) for n in ast.walk(tree) if isinstance(n, ast.Attribute)}
        for node in ast.walk(tree):
            if not isinstance(node, (ast.Name, ast.Attribute)) or id(node) in inner:
                continue
            tail, x = [], node
            while isinstance(x, ast.Attribute):
                tail.append(x.attr)
                x = x.value
            if isinstance(x, ast.Name) and x.id in bound:
                full = ".".join([bound[x.id], *reversed(tail)])
                if full.startswith(("numpy.linalg.", "scipy.")) and full.count(".") >= 2:
                    out.add(full)
    return out - NO_ROUTINE


MIN_REVIEW_WORDS = 12


def import_review(lin: dict, areas: dict, oracle_dir: Path = HARNESS / "oracles") -> list[str]:
    """Problems: a definition script that, itself or through a helper module, imports the package of a tool that is
    an oracle of its area, or calls a routine of numpy.linalg or SciPy, with no [[shared]] or [[reviewed]] line for
    that area and package or routine; and a [[reviewed]] line that names what the script no longer uses."""
    problems = []
    for area, tools in sorted(areas.items()):
        script = oracle_dir / f"{area}_definition_oracle.py"
        if not script.exists() or DEFINITION not in tools:
            continue
        have, used = module_imports(script), routines(script)
        lines = [r for r in lin["shared"] + lin["reviewed"] if r["area"] == area]
        named = {x for r in lines for x in r.get("imports", [])}
        name = script.relative_to(ROOT) if script.is_relative_to(ROOT) else script
        for t in sorted(tools - {DEFINITION}):
            pkg = IMPORTS.get(t)
            if pkg in have and not any(x == pkg or x.startswith(pkg + ".") for x in named):
                problems.append(f"{name} imports {pkg}, the package of the {t} oracle of "
                                f"area {area}: review it in agreement/lineage.toml ([[shared]] if the definition "
                                f"calls it for a value, [[reviewed]] if not)")
        if used - named:
            problems.append(f"{name} calls {', '.join(sorted(used - named))}: say in agreement/lineage.toml "
                            f"([[reviewed]], area {area}) how the answer is checked without the routine, or that no "
                            f"tool of the entries stands on it")
        for r in lines:
            stale = {x for x in r.get("imports", []) if x.startswith(("numpy.", "scipy."))} - used
            if stale:
                problems.append(f"agreement/lineage.toml: [[reviewed]] {area} names {', '.join(sorted(stale))}, which "
                                f"{name} does not call")
            if r in lin["reviewed"] and len(str(r.get("why", "")).split()) < MIN_REVIEW_WORDS:
                problems.append(f"agreement/lineage.toml: [[reviewed]] {area}: say why in at least {MIN_REVIEW_WORDS} words")
    return problems


DELIVERS_KINDS = ("value", "object", "steps", "input")
MIN_GIVES_WORDS = 4


def delivers_review(lin: dict, manifest: dict, every_entry: bool = True) -> list[str]:
    """Problems of the declared field of each tool side (agreement/delivers.tsv): every side of the
    manifest that can hold a value has a line, and every line a side; `steps`, `input` and `object`
    say what the tool gives; the value of a general library ([[source]] with `general = true`: it has
    no measure of its own) names the function that returns it, and the side's `call` names it too.
    every_entry False (a harness other than the repository's own): lines naming sides the manifest
    does not hold are passed over."""
    problems = []
    where = "agreement/delivers.tsv"
    declared = lin.get("delivers", {})
    seen = set()
    for e, spec in sorted(manifest.items()):
        for o, ospec in (spec.get("oracles") or {}).items():
            if agr.base(o) == DEFINITION:
                continue
            seen.add((o, e))
            if (o, e) not in declared:
                if not (ospec or {}).get("everywhere"):
                    problems.append(f"{e} ({o}): {where} does not say what the tool delivers there: value, object, "
                                    f"steps or input")
                continue
            kind, gives = declared[(o, e)]
            if kind not in DELIVERS_KINDS:
                problems.append(f"{where}: {e} of {o}: {kind!r} is not one of {', '.join(DELIVERS_KINDS)}")
            elif kind != "value" and len(gives.split()) < MIN_GIVES_WORDS:
                problems.append(f"{where}: {e} of {o}: say what the tool gives")
            elif kind == "value" and agr.base(o) in lin.get("general", ()):
                call = " ".join(str((ospec or {}).get("call") or "").split())
                if gives == "-" or gives not in call:
                    problems.append(f"{where}: {e} of {o}, a general library: name the function that returns the "
                                    f"value, as the side's call does ({gives!r} is not in it)")
    if every_entry:
        for o, e in sorted(set(declared) - seen):
            problems.append(f"{where}: {e} has no side {o}: remove the line")
    return problems


def steps_reasons(ent: dict, manifest: dict, lin: dict) -> dict:
    """{entry: reason} of the entries without a second source whose tool sides all give less than the
    value: what each gives, from agreement/delivers.tsv."""
    out = {}
    for e, d in ent.items():
        tools = [o for o, s in (manifest.get(e, {}).get("oracles") or {}).items()
                 if agr.base(o) != DEFINITION and not (s or {}).get("everywhere")]
        given = [lin.get("delivers", {}).get((o, e), ("value", "-")) for o in tools]
        if d["status"] in ("uncorroborated", "no-reference") and tools and all(k in OURS for k, _g in given):
            out[e] = "; ".join(f"{o} gives {g}" for o, (_k, g) in zip(tools, given))
    return out


MIN_RESTATED_WORDS = 12


def readings_tables(lin: dict, manifest: dict, area: dict) -> dict:
    """`lin` with every [[restated]] table of lineage READING_TOOL written out: one table per tool,
    with the entries of its area that name the tool in `params.tool` and that tool's lineage."""
    out = []
    for r in lin.get("restated", []):
        if r.get("lineage") != READING_TOOL:
            out.append(r)
            continue
        by = collections.defaultdict(list)
        for e, s in manifest.items():
            if area[e] == r.get("area") and linmod.covers(r.get("entries", ()), e):
                by[str((s.get("params") or {}).get("tool"))].append(e)
        out += [dict(r, lineage=lineage_of({**lin, "restated": []}, t, es[0], r["area"]), entries=es, alone=True)
                for t, es in sorted(by.items())]
    return {**lin, "restated": out}


def restated_of(lin: dict) -> dict:
    """{entry: its [[restated]] table} of agreement/lineage.toml."""
    return {e: r for r in lin.get("restated", []) for e in r.get("entries", [])}


# What of one tool a restated definition holds to (`what` of a [[restated]] table), in the words of the page.
ONE_TOOL = {
    "order": "the answer follows {tool}'s own order or tie rule, which the reference restates",
    "format": "the answer is written in {tool}'s own format, which the reference restates",
    "convention": "the reading or the scale is {tool}'s own, which the reference restates",
}


def unsettled_review(lin: dict, manifest: dict, area: dict) -> list[str]:
    """Problems of the [[unsettled]] tables: a reading of ours, on the directed networks, nobody has confirmed."""
    problems = []
    for i, r in enumerate(lin.get("unsettled", [])):
        where = f"agreement/lineage.toml: [[unsettled]] {i + 1}"
        if set(r) != {"area", "entries", "on", "why", "settled_by"} or r["on"] != "directed":
            problems.append(f"{where}: takes area, entries, on = \"directed\", why and settled_by")
            continue
        problems += [f"{where}: {e} is not a manifest entry of area {r['area']}" for e in r["entries"]
                     if e not in manifest or area.get(e) != r["area"]]
        problems += [f"{where}: {k} must say it in at least {MIN_RESTATED_WORDS} words" for k in ("why", "settled_by")
                     if len(r[k].split()) < MIN_RESTATED_WORDS]
    return problems


def restated_review(lin: dict, manifest: dict, area: dict, every_area: bool = True) -> list[str]:
    """Problems of the [[restated]] tables: each names an area, the lineage of the tool whose
    procedure the definition restates (a tool that is an oracle of every listed entry), why, and
    what would corroborate the entries (`corroborated_by`); an entry is listed once, is an entry
    of that area with a definition oracle, and is not also [[shared]]. A table marked `reading = true`
    holds no measure: its entries take no side of another lineage, and where each names its own tool
    (`alone`, set by readings_tables) no side but the definition's; an entry that evaluates a reading
    (params.fn), or whose text says that its rule was fitted to a tool's output (entries.fitted), outside such a table fails. every_area False (a
    harness other than the repository's own, as the tests build): a table of an area the
    manifest does not hold is passed over."""
    problems = []
    seen = {}
    known = set(area.values())
    marked = {e for r in lin.get("restated", []) if r.get("reading") for e in r.get("entries", ())}
    for e, s in sorted(manifest.items()):
        if (s.get("params") or {}).get("fn") == "reading" and e not in marked:
            problems.append(f"agreement/lineage.toml: {e} computes a tool's reading and is in no [[restated]] table "
                            f"with reading = true: it would count as a source")
        elif e not in marked and entries.fitted(s):
            problems.append(f"agreement/lineage.toml: the rule of {e} is fitted to a tool's output and {e} is in no "
                            f"[[restated]] table with reading = true: the tool would confirm itself")
    for i, r in enumerate(lin.get("restated", [])):
        where = f"agreement/lineage.toml: [[restated]] {i + 1} ({r.get('area', 'no area')})"
        if not every_area and r.get("area") not in known:
            continue
        keys = {"area", "lineage", "what", "entries", "why", "corroborated_by"}
        if set(r) - {"reading", "alone"} != keys or r.get("reading", True) is not True:
            problems.append(f"{where}: takes exactly {sorted(keys)}, and `reading = true` for a tool's reading")
            continue
        if not isinstance(r["entries"], list) or not r["entries"]:
            problems.append(f"{where}: entries must be a list of manifest entries (no '*': each is reviewed)")
            continue
        if r["what"] not in ONE_TOOL:
            problems.append(f"{where}: what is {r['what']!r}, one of {', '.join(ONE_TOOL)}: what of the tool is restated")
        for k in ("why", "corroborated_by"):
            if len(str(r[k]).split()) < MIN_RESTATED_WORDS:
                problems.append(f"{where}: {k} must say it in at least {MIN_RESTATED_WORDS} words")
        for e in r["entries"]:
            if e in seen:
                problems.append(f"{where}: {e} is also listed in [[restated]] {seen[e]}")
            seen[e] = i + 1
            spec = manifest.get(e)
            if spec is None or area.get(e) != r["area"]:
                problems.append(f"{where}: {e} is not a manifest entry of area {r['area']}")
                continue
            oracles = spec.get("oracles") or {}
            if DEFINITION not in {agr.base(o) for o in oracles}:
                problems.append(f"{where}: {e} has no definition oracle, so nothing restates a tool there")
            tools = {lineage_of({**lin, "restated": []}, o, e, r["area"]) for o in oracles if agr.base(o) != DEFINITION}
            extra = sorted(o for o in oracles if agr.base(o) != DEFINITION)
            if r.get("alone"):
                if extra:
                    problems.append(f"{where}: {e} is a reading of {r['lineage']}; it takes no other oracle "
                                    f"({', '.join(extra)}): the tool is held to it by the entry it reads")
            elif r.get("reading") and tools - {r["lineage"]}:
                problems.append(f"{where}: {e} is a reading of {r['lineage']} and has a side of another lineage "
                                f"({', '.join(sorted(tools - {r['lineage']}))}): a reading is no value to corroborate")
            elif r["lineage"] not in tools:
                problems.append(f"{where}: {e} has no oracle of lineage {r['lineage']}, the tool it is said to restate")
            if any(s["area"] == r["area"] and s["oracle"] == DEFINITION and linmod.covers(s["entries"], e)
                   for s in lin["shared"]):
                problems.append(f"{where}: {e} is [[shared]] already (the definition calls the tool there)")
    return problems


def loops_review(lin: dict, manifest: dict, by_tools: dict) -> list[str]:
    """Problems of the [[loops_once]] tables, which say whose reading it is to take an undirected self-loop once. `by_tools`:
    {(entry, network): the lineages, the definition left out, that give its value there}, over the undirected networks with a
    loop. An entry whose parameters say `loops: once` and that one tool alone confirms on such a network is in a table: one
    that names the tool (`lineage`), so that the definition is no second source there, one that names entries (`shown_by`)
    where at least two tools give the same reading, or one that names a tool (`given_to`) to which our script hands the pairs
    of ends, a loop listed once: it confirms the arithmetic and not the reading. A [[restated]] entry has its tool's lineage
    on every network and needs none. A table's own claim is held to the values, both ways."""
    problems, listed = [], {}
    alone = {e for (e, _g), tools in by_tools.items() if len(tools) == 1
             and (manifest[e].get("params") or {}).get("loops") == "once" and e not in restated_of(lin)}
    for i, r in enumerate(lin.get("loops_once", [])):
        where = f"agreement/lineage.toml: [[loops_once]] {i + 1}"
        if set(r) not in ({"lineage", "entries", "why", "corroborated_by"}, {"shown_by", "entries", "why"}, {"given_to", "entries", "why"}):
            problems.append(f"{where}: takes entries and why, and lineage and corroborated_by, or shown_by, or given_to")
            continue
        problems += [f"{where}: {k} must say it in at least {MIN_RESTATED_WORDS} words" for k in ("why", "corroborated_by")
                     if k in r and len(r[k].split()) < MIN_RESTATED_WORDS]
        for e in r["entries"]:
            if e in listed:
                problems.append(f"{where}: {e} is listed twice")
            listed[e] = r
            if e not in alone:
                problems.append(f"{where}: {e} is no entry with `loops: once` that one tool alone confirms on an undirected network with a loop")
            elif (tool := r.get("lineage", r.get("given_to"))) and (
                    tools := {t for (x, _g), ts in by_tools.items() if x == e and ("lineage" in r or len(ts) == 1) for t in ts}) != {tool}:
                problems.append(f"{where}: {e} is confirmed there by {', '.join(sorted(tools))}, not by {tool} alone")
        for e in r.get("shown_by", ()):
            if (manifest.get(e, {}).get("params") or {}).get("loops") != "once" or max(
                    (len(ts) for (x, _g), ts in by_tools.items() if x == e), default=0) < 2:
                problems.append(f"{where}: {e} does not show it: no two tools give its value on an undirected network with a loop")
    return problems + [f"agreement/lineage.toml: {e} takes an undirected self-loop once and one tool alone confirms it on the "
                       f"networks with one: name it in a [[loops_once]] table" for e in sorted(alone - set(listed))]


def arcs_review(lin: dict, manifest: dict, by_tools: dict) -> list[str]:
    """Problems of the [[arcs_read]] tables, which say whose reading it is of the directions of the arcs where the measure
    was published for undirected networks. `by_tools` as in loops_review, over the directed networks with an arc. Three forms:
    `lineage` names the tool whose reading the definition takes there, so that the two are one source on those networks and
    on no other; `shown_by` names entries where another tool gives the same reading; `given_to` names a tool that is handed the
    network our script made of the arcs: it confirms the arithmetic and not the reading, which the entry's words state. A
    table's own claim is held to the values."""
    problems, listed = [], set()
    whole = restated_of(lin)
    on = collections.defaultdict(set)
    for (e, _g), tools in by_tools.items():
        on[e] |= tools
    for i, r in enumerate(lin.get("arcs_read", [])):
        where = f"agreement/lineage.toml: [[arcs_read]] {i + 1}"
        if set(r) not in ({"lineage", "entries", "why", "corroborated_by"}, {"shown_by", "entries", "why"}, {"given_to", "entries", "why"}):
            problems.append(f"{where}: takes entries and why, and lineage and corroborated_by, or shown_by, or given_to")
            continue
        problems += [f"{where}: {k} must say it in at least {MIN_RESTATED_WORDS} words" for k in ("why", "corroborated_by")
                     if k in r and len(r[k].split()) < MIN_RESTATED_WORDS]
        for e in r["entries"]:
            if e in listed or e in whole:
                problems.append(f"{where}: {e} is listed twice, or is [[restated]] on every network")
            listed.add(e)
            if e not in manifest or manifest[e].get("applies_to") == "undirected":
                problems.append(f"{where}: {e} is no entry that is asked on directed networks")
            elif not on[e]:
                problems.append(f"{where}: no tool gives the value of {e} on a directed network: there is no reading to name")
            elif (tool := r.get("lineage", r.get("given_to"))) and on[e] != {tool}:
                problems.append(f"{where}: {e} is confirmed there by {', '.join(sorted(on[e]))}, not by {tool} alone")
            elif "shown_by" in r and not set().union(*(on[x] for x in r["shown_by"])) - on[e]:
                problems.append(f"{where}: {', '.join(r['shown_by'])} shows nothing for {e}: no other tool gives its value on a directed network")
    return problems


# ------------------------------------------------------------------ markers

MARKER_KINDS = ("number", "answer", "undefined", "refused", "limit")
RESULTS = ("number", "answer", "refused")
MIN_MARKER_WORDS = 6


def load_markers(path: Path = NO_VALUE) -> tuple[dict, dict, list[str]]:
    """{entry: kind} of agreement/no_value.toml, {entry: fixtures its scripts mark without asking the
    tool} where the kind is a result elsewhere, and the problems of the file's shape."""
    out, ours, problems = {}, {}, []
    for i, r in enumerate(tomllib.loads(path.read_text()).get("marker", []) if path.exists() else [], 1):
        where = f"{path.name}: [[marker]] {i}"
        if not {"kind", "entries", "why"} <= set(r) <= {"kind", "entries", "why", "ours_on"} or not isinstance(r.get("entries"), list) or not r["entries"]:
            problems.append(f"{where}: takes kind, entries (a list), why and, for a result, ours_on")
            continue
        if r["kind"] not in MARKER_KINDS:
            problems.append(f"{where}: kind {r['kind']!r} is not one of {', '.join(MARKER_KINDS)}")
        if r.get("ours_on") and r["kind"] not in RESULTS:
            problems.append(f"{where}: ours_on is for a kind that is a result ({', '.join(RESULTS)})")
        if len(str(r["why"]).split()) < MIN_MARKER_WORDS:
            problems.append(f"{where}: why must say it in at least {MIN_MARKER_WORDS} words")
        for e in r["entries"]:
            if e in out:
                problems.append(f"{where}: {e} is listed twice")
            out[e] = r["kind"]
            ours[e] = set(r.get("ours_on") or [])
    return out, ours, problems


def marker_of(raw: list) -> str | None:
    """"-1", "NA", "nan" or "empty" when a side's golden holds that alone (`mixed` for several of the
    first three together); None for a side with any other number."""
    flat = [x for v in raw for x in (v if isinstance(v, tuple) else (v,))]
    if not flat:
        return "empty"
    kinds = {"NA" if cells.is_na(x) else "nan" if x != x else "-1" if x == -1 else None for x in flat}
    if None in kinds:
        return None
    return kinds.pop() if len(kinds) == 1 else "mixed"


def told_apart(ent: dict, groups: list) -> dict:
    """Corroborated entries, and how many remain when a group of `repeats` counts once."""
    good = {e for e, d in ent.items() if d["status"] == "corroborated"}
    again = sum(max(0, len(good & set(g)) - 1) for g in groups)
    return {"corroborated_entries": len(good), "counted_once": len(good) - again}


def constant_lines() -> dict:
    """{entry: (outcome, why)} of harness/constant_references.tsv, and of the entries of harness/trivial_references.tsv
    whose reference is a trivial answer on every network (outcome c: no check of a candidate)."""
    def rows(path):
        with open(path) as fh:
            return [ln.rstrip("\n").split("\t") for ln in fh if not ln.startswith("#")]
    out = {x[0]: (x[2], x[3] if len(x) > 3 else "") for x in rows(refs.CONSTANT_LIST) if len(x) > 2}
    unchecked = refs.trivial_references()
    out.update({x[0]: ("c", x[3]) for x in rows(refs.TRIVIAL_LIST) if x[0] in unchecked})
    return out


def constant_outcomes() -> dict:
    return {e: o for e, (o, _w) in constant_lines().items()}


def object_checked(names) -> int:
    """How many of the constant entries the runner computes from the answered object (outcome b)."""
    return sum(constant_outcomes().get(e) == "b" for e in names)


def one_answer(lin: dict, manifest: dict, listed: Path = HARNESS / "inseparable.toml") -> list[list[str]]:
    """The groups that are one question however their files differ: [[same]] of agreement/lineage.toml, and the pairs
    harness/inseparable.toml proves equal on every network ([[equal]]), whose files may part in the last digit."""
    groups = [s["entries"] for s in lin.get("same", [])]
    for block in tomllib.loads(listed.read_text()).get("equal", []):
        names, others = block["entries"], block.get("with") or []
        groups += [[a, b] for a in names for b in others if a != b] if others else [names]
    return [g for g in groups if set(g) <= set(manifest)]


def repeats(harness: Path, entries, skip=(), same=()) -> list[list[str]]:
    """Groups of entries that no fixture tells apart: their references are equal on every fixture both
    have, from every oracle both have, and one oracle gives them the same files on at least
    refs.CONSTANT_MIN fixtures. Such a group is one piece of evidence, whatever its entries ask.
    `same`: groups that are one question by a declaration (one_answer)."""
    entries = set(entries) - set(skip)
    have = collections.defaultdict(lambda: collections.defaultdict(dict))
    for p in sorted((harness / "golden").glob("*/*/*.csv")):
        if p.stem in entries:
            body = p.read_bytes().replace(b"\r\n", b"\n").split(b"\n", 1)[-1].strip()
            have[p.stem][p.parts[-3]][p.parts[-2]] = hashlib.sha256(body).digest()
    alike = collections.defaultdict(list)
    for e, by in sorted(have.items()):
        for o, files in by.items():
            if len(files) >= refs.CONSTANT_MIN:
                alike[(o, tuple(sorted(files.items())))].append(e)
    group = {}

    def head(e):
        while group.setdefault(e, e) != e:
            e = group[e]
        return e

    for names in alike.values():
        for i, a in enumerate(names):
            for b in names[i + 1:]:
                A, B = have[a], have[b]
                if all(A[o][f] == B[o][f] for o in set(A) & set(B) for f in set(A[o]) & set(B[o])):
                    first, second = sorted((head(a), head(b)))
                    group[second] = first
    for g in same:
        for b in g[1:]:
            first, second = sorted((head(g[0]), head(b)))
            group[second] = first
    out = collections.defaultdict(list)
    for e in sorted(group):
        out[head(e)].append(e)
    return [g for _h, g in sorted(out.items()) if len(g) > 1]


# ------------------------------------------------------------ known answers

def _num(x) -> float:
    if isinstance(x, bool):
        raise ValueError("a boolean is not a value")
    if isinstance(x, (int, float)):
        return float(x)
    s = str(x).strip()
    if s in ("inf", "+inf", "-inf", "nan"):
        return float(s)
    if s == "NA":  # no value (reference format 2, runner/cells.py)
        return cells.NA
    try:
        return float(Fraction(s))
    except ValueError:
        return closed_form(s)


def case_lines(value) -> list:
    """A case's value as golden lines: a number per line, or a list for a line of several numbers."""
    if not isinstance(value, list):
        value = [value]
    return [tuple(_num(y) for y in v) if isinstance(v, list) else _num(v) for v in value]


_FUNCS = {"log2": math.log2, "ln": math.log, "exp": math.exp, "sqrt": math.sqrt, "sin": math.sin}


def closed_form(expr: str) -> float:
    """The float of a closed form written with numbers, + - * / **, parentheses and log2, ln, exp,
    sqrt, sin (radians): integers and fractions are kept exact until a function is applied."""
    def ev(n):
        if isinstance(n, ast.Expression):
            return ev(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)) and not isinstance(n.value, bool):
            return Fraction(n.value) if isinstance(n.value, int) else n.value
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.USub, ast.UAdd)):
            v = ev(n.operand)
            return -v if isinstance(n.op, ast.USub) else v
        if isinstance(n, ast.BinOp) and isinstance(n.op, (ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Pow)):
            a, b = ev(n.left), ev(n.right)
            if isinstance(n.op, ast.Pow):
                if isinstance(a, Fraction) and isinstance(b, Fraction) and b.denominator == 1:
                    return a ** int(b)
                return float(a) ** float(b)
            return {ast.Add: lambda: a + b, ast.Sub: lambda: a - b, ast.Mult: lambda: a * b,
                    ast.Div: lambda: a / b}[type(n.op)]()
        if (isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in _FUNCS
                and len(n.args) == 1 and not n.keywords):
            return _FUNCS[n.func.id](float(ev(n.args[0])))
        raise ValueError(f"not allowed in a closed form: {ast.dump(n)[:60]}")
    return float(ev(ast.parse(expr, mode="eval")))


CASE_KEYS = ("graph", "graph_sha256", "entry", "value", "derivation")
# A value is a number, a fraction "p/q", "inf", "-inf", "nan", "NA" (no value), or a closed form evaluated
# by closed_form().
FAMILY_KEYS = ("id", "title", "area", "measure", "covers", "method", "source", "verified_by")


def load_families(adir: Path = ANSWERS) -> list[dict]:
    """The families of answers/families/*.toml, each checked for its fields and every value parsed."""
    fams = []
    for p in sorted(adir.glob("*.toml")) if adir.exists() else []:
        d = tomllib.loads(p.read_text())
        f = d.get("family") or {}
        for k in FAMILY_KEYS:
            if k not in f:
                sys.exit(f"{p}: [family] has no {k}")
        if f["id"] != p.stem:
            sys.exit(f"{p}: family id {f['id']!r} is not the file name")
        cases = d.get("case") or []
        if not cases:
            sys.exit(f"{p}: no [[case]]")
        for c in cases:
            for k in CASE_KEYS:
                if k not in c:
                    sys.exit(f"{p}: a case has no {k}")
            if not c.get("plant"):
                sys.exit(f"{p}: {c['entry']} on {c['graph']} has no [[case.plant]] (a plausible wrong value it must catch)")
            for pl in c.get("plant", []):
                if "value" not in pl or "why" not in pl:
                    sys.exit(f"{p}: a plant of {c['entry']} needs value and why")
                if "at" in pl and not isinstance(c["value"], list):
                    sys.exit(f"{p}: a plant of {c['entry']} has `at` but the case's value is a scalar")
            for v in (c["value"] if isinstance(c["value"], list) else [c["value"]]):
                try:
                    _num(v) if not isinstance(v, list) else [_num(y) for y in v]
                except (ValueError, ZeroDivisionError, SyntaxError) as err:
                    sys.exit(f"{p}: {c['entry']} on {c['graph']}: value {v!r}: {err}")
        f["path"] = str(p.relative_to(ROOT)) if p.is_relative_to(ROOT) else str(p)
        f["cases"] = cases
        fams.append(f)
    return fams


def positions_of(c: dict) -> list[int] | None:
    """The positions of the side's flat vector a case gives (`first` N: 0..N-1; `positions`), or None
    for the whole vector."""
    if "first" in c:
        return list(range(int(c["first"])))
    if "positions" in c:
        return [int(i) for i in c["positions"]]
    return None


def case_vector(c: dict, spec: dict, oracle_spec: dict, value=None) -> list:
    vals = case_lines(c["value"] if value is None else value)
    if positions_of(c) is not None:
        return [float(x) for x in vals]
    if "lines" in oracle_spec:
        vals = refs.lines_of(vals, oracle_spec["lines"])
    return refs.mode_values(vals, spec.get("compare", "values"))


def side_part(c: dict, s: dict) -> list | None:
    """The part of a side a case speaks for: the side's vector in the entry's mode, or with
    `first`/`positions` those positions of its golden file's numbers in file order (before the
    mode's encoding); None when the side is too short."""
    pos = positions_of(c)
    if pos is None:
        return s["values"]
    raw = []
    for x in s["raw"]:
        raw.extend(x if isinstance(x, tuple) else (x,))
    if pos and max(pos) >= len(raw):
        return None
    return [raw[i] for i in pos]


def side_size(c: dict, s: dict) -> int:
    if positions_of(c) is None:
        return len(s["values"])
    return sum(len(x) if isinstance(x, tuple) else 1 for x in s["raw"])


def exact_compare(vc, vs, side_row: dict) -> bool:
    """An exact case against a side: within the side's own tolerance (not doubled)."""
    tol = {"abs": side_row["abs"], "rel": side_row["rel"]}
    oc, _ = judgemod.compare(vs, vc, [], dict(judgemod.DEFAULT_TOL, **tol))
    return oc == Outcome.match


def moved(vec: list, tol: dict, factor: float) -> list | None:
    """`vec` with its first finite value moved `factor` times its tolerance (abs + rel |x|) up,
    or one ulp for a tolerance of 0; None when no value is finite. A relative tolerance alone gives
    no room at 0: there the first value with room is moved, and where every value is 0 there is
    nothing within the tolerance to move by (None for a factor below 1, one ulp above)."""
    finite = [k for k, x in enumerate(vec) if math.isfinite(x)]
    if not finite:
        return None
    room = [k for k in finite if tol["abs"] + tol["rel"] * abs(vec[k]) > 0]
    if tol["rel"] > 0 and not room and factor < 1:
        return None
    i = (room or finite)[0]
    x = vec[i]
    t = tol["abs"] + tol["rel"] * abs(x)
    out = list(vec)
    out[i] = math.nextafter(x, math.inf) if t == 0 else x + factor * t
    return out


# ---------------------------------------------------------------- counting

BASES = ("two_tools", "definition_tool", "tool_answer", "definition_answer")


def basis_of(agrees: dict) -> tuple[str, str]:
    """(basis, the one outside source of a definition_tool row or "") of a corroborated row: the
    strongest basis among its sides' agreeing sets (BASES, in that order)."""
    best = (len(BASES), "")
    for lins in agrees.values():
        if len(lins) < 2:
            continue
        outside = sorted(x for x in lins if x != DEFINITION and not x.startswith("answers:"))
        answer = any(x.startswith("answers:") for x in lins)
        if len(outside) >= 2:
            k = ("two_tools", "")
        elif outside and DEFINITION in lins:
            k = ("definition_tool", outside[0])
        elif outside and answer:
            k = ("tool_answer", "")
        elif DEFINITION in lins and answer:
            k = ("definition_answer", "")
        else:          # two known-answer families alone: they agree with no side
            continue
        best = min(best, (BASES.index(k[0]), k[1]))
    return (BASES[best[0]], best[1]) if best[0] < len(BASES) else ("", "")


LIMIT_REL = 1e-9


def limit_state(rows: list[dict]) -> dict:
    """{networks, both, equal} of the limits of one entry, given per network as {lineage: [the values of its sides]}:
    how many networks have a limit, how many from two lineages, and on how many of those all of them are equal."""
    both = [r for r in rows if len(r) > 1]
    same = lambda a, b: len(a) == len(b) and all(x == y or abs(x - y) <= LIMIT_REL * max(abs(x), abs(y)) < math.inf for x, y in zip(a, b))  # noqa: E731
    equal = [r for r in both if all(same(a, b) for a, b in itertools.combinations([v for vs in r.values() for v in vs], 2))]
    return {"networks": len(rows), "both": len(both), "equal": len(equal)}


def established_limit(rows: list[dict]) -> bool:
    n = limit_state(rows)
    return n["both"] > 0 and n["equal"] == n["both"]


def limit_plants(e: str, rows: list[dict]) -> list[dict]:
    """The two faults of an established limit: a side that is the other one's copy, a side off by a unit."""
    at = next(i for i, r in enumerate(rows) if len(r) > 1)
    copied = [{sorted(r)[0]: [v for vs in r.values() for v in vs]} for r in rows]
    last = sorted(rows[at])[-1]
    off = [dict(r, **{last: [[v[0] + 1, *v[1:]] for v in r[last]]}) if i == at else r for i, r in enumerate(rows)]
    return [{"entry": e, "plant": name, "ok": not established_limit(wrong)} for name, wrong in (("copied", copied), ("off by a unit", off))]


def parse_plant(text: str) -> tuple:
    """--plant FIXTURE/ENTRY/ORACLE:INDEX:VALUE -> ((fixture, entry, oracle), index, value)."""
    where, index, value = text.rsplit(":", 2)
    g, e, o = where.split("/", 2)
    return (g, e, o), int(index), float(value)


def area_of(manifest_rows) -> dict:
    return {key: Path(f).stem for f, key, _s in manifest_rows}


def tags_of(harness: Path, fixture: str, cache: dict) -> set:
    """The tags of a fixture with its direction, as the manifest's differs_when and undefined_when name them."""
    if fixture not in cache:
        m = json.loads((harness / "fixtures" / fixture / "meta.json").read_text())
        cache[fixture] = set(m.get("tags", [])) | {"directed" if m["directed"] else "undirected"}
    return cache[fixture]


def build(harness: Path = HARNESS, adir: Path = ANSWERS, plant: tuple | None = None, no_value: Path = NO_VALUE):
    lin = load_lineage()
    tree = Tree(harness)
    mrows = refpack.manifest(tree)
    manifest = {k: s for _f, k, s in mrows}
    area = area_of(mrows)
    rows = refpack.rows(tree)
    fams = load_families(adir)
    problems = []
    constant = set(refs.classed_constant(str(harness)))
    by_rule = {e for e, (_rule, outcome, _why) in trivial_references.listed().items() if outcome == "right"}
    nets: dict = {}

    def net(g, partition):
        if (g, partition) not in nets:
            m = json.loads((harness / "fixtures" / g / "meta.json").read_text())
            with open(harness / "fixtures" / g / "edges.csv", newline="") as f:
                edges = [(int(a), int(b)) for a, b, *_w in itertools.islice(csv.reader(f), 1, None)]
            nets[g, partition] = m["n"], trivial_references.parts(m["n"], edges, m["directed"]) if partition else None, len(edges)
        return nets[g, partition]

    markers, ours_on, marker_problems = load_markers(no_value)
    problems += marker_problems
    marked, unnamed = set(), collections.defaultdict(list)
    object_rows = 0
    marker_rows = collections.Counter()
    restated = restated_of(lin)

    lin = readings_tables(lin, manifest, area)
    reads = {e for r in lin["restated"] if r.get("reading") for e in r["entries"]}
    areas_tools = collections.defaultdict(set)
    for e, s in manifest.items():
        for o in s.get("oracles") or {}:
            areas_tools[area[e]].add(agr.base(o))
    problems += import_review(lin, areas_tools, harness / "oracles")
    if harness == HARNESS:
        problems += delivers_review(lin, manifest)
    problems += restated_review(lin, manifest, area, every_area=harness == HARNESS)
    unsettled = {e for r in lin.get("unsettled", []) for e in r["entries"]}
    one_tools_arcs = {e for r in lin.get("arcs_read", []) if "lineage" in r for e in r["entries"]}
    if harness == HARNESS:
        problems += unsettled_review(lin, manifest, area)
        problems += [f"agreement/lineage.toml: [[same]] names {e}, no entry of the manifest"
                     for s in lin.get("same", []) for e in s["entries"] if e not in manifest]

    by = collections.defaultdict(dict)
    for r in rows:
        r["rel"], r["abs"] = float(r["rel"]), float(r["abs"])
        by[(r["fixture"], r["entry"])][r["oracle"]] = r

    # known-answer cases by row
    cases = collections.defaultdict(list)
    plants = []
    for f in fams:
        for c in f["cases"]:
            g = c["graph"]
            ep = harness / "fixtures" / g / "edges.csv"
            if not ep.exists():
                problems.append(f"{f['path']}: graph {g} is not a fixture of harness/fixtures")
                continue
            have = hashlib.sha256(ep.read_bytes()).hexdigest()
            if have != c["graph_sha256"]:
                problems.append(f"{f['path']}: harness/fixtures/{g}/edges.csv has sha256 {have}, the case "
                                f"{c['entry']} was derived for {c['graph_sha256']}")
            if c["entry"] not in manifest:
                problems.append(f"{f['path']}: entry {c['entry']} is not in the manifest")
                continue
            if (g, c["entry"]) not in by:
                problems.append(f"{f['path']}: {c['entry']} has no row on {g}")
                continue
            cases[(g, c["entry"])].append((f, c))

    cache: dict = {}
    tags: dict = {}
    checks = []
    table = []
    disagreements = []
    pair_plants = []
    planted_areas = set()
    plant_hit = False
    vec_count = collections.Counter()
    vec_lone = collections.Counter()
    limits = collections.defaultdict(list)
    confirmed: dict = {}
    at = None
    for (g, e), group in sorted(by.items()):
        if g != at:                 # the parsed files of one fixture at a time (4 GB for all of them)
            cache.clear()
            at = g
        spec = manifest[e]
        sides, limit = {}, collections.defaultdict(list)
        for o, r in sorted(group.items()):
            v = agr.side_values(str(harness), r, spec, cache)
            if r["class"] == "bound" and v and all(map(math.isfinite, v)):
                limit[lineage_of(lin, o, e, area[e], g, (spec.get("oracles") or {}).get(o))].append(list(v))
            if r["class"] in VALUED and v is not None and r["compare"] not in agr.BOUNDS:
                if plant is not None and plant[0] == (g, e, o):
                    v = list(v)
                    v[plant[1]] = plant[2]
                    plant_hit = True
                sides[o] = {"row": r, "values": v, "raw": cache[os.path.join(str(harness), r["golden"])],
                            "lin": lineage_of(lin, o, e, area[e], g, (spec.get("oracles") or {}).get(o)),
                            "own": agr.base(o) != DEFINITION and not computed_here(lin, o, e, g, spec),
                            "partial": "partial" in r["flags"].split(";")}
        if limit:
            limits[e].append(dict(limit))
        found = {o: marker_of(refs.lines_of(s["raw"], spec["oracles"][o]["lines"])
                              if "lines" in (spec["oracles"][o] or {}) else s["raw"]) for o, s in sides.items()}
        if found and all(found.values()):
            marked.add(e)
            if e not in markers and {"-1", "mixed"} & set(found.values()):
                unnamed[e].append(g)
        # the sides that carry our own marker, not a result (agreement/no_value.toml)
        ours = {o for o, m in found.items()
                if m and (markers.get(e, "undefined" if m == "NA" else "answer") not in RESULTS
                          or g in ours_on.get(e, ()))}
        # a definition that restates a tool stands for it only on a row where that tool has a value:
        # elsewhere it is our own script alone (the sources of a row are the sides with a value on it)
        given = {s["lin"] for o, s in sides.items() if s["own"]}
        whose = restated[e]["lineage"] if e in restated else linmod.reading_there(lin, e, g)
        if whose is not None:
            for s in sides.values():
                if not s["own"] and s["lin"] == whose and s["lin"] not in given:
                    s["lin"] = DEFINITION
        if g in lin["looped"] | lin["arcs"] and DEFINITION in sides and harness == HARNESS:
            d = sides[DEFINITION]
            confirmed[e, g] = {s["lin"] for o, s in sides.items() if s["own"] and agr.compare_sides(
                spec, d["values"], s["values"], d["partial"], s["partial"],
                agr.pair_tol(d["row"], s["row"], agr.precision(spec, DEFINITION), agr.precision(spec, o)))[0] == "agree"}
        agrees = {o: {s["lin"]} for o, s in sides.items()}
        names = sorted(sides)
        for i, a in enumerate(names):
            for b in names[i + 1:]:
                A, B = sides[a], sides[b]
                if A["lin"] == B["lin"]:
                    continue
                tol = agr.pair_tol(A["row"], B["row"], agr.precision(spec, a), agr.precision(spec, b))
                laws = randomized.seed_pair(str(harness), manifest, spec, a, b, g, tags_of(harness, g, tags))
                if laws:            # two means over seeds: judged by the laws of the seeds, not by a window
                    oc, detail = agr.compare_distribution(*laws[:3])
                else:
                    oc, detail = agr.compare_sides(spec, A["values"], B["values"], A["partial"], B["partial"], tol)
                # two empty vectors (the agreement lane's `vacuous`) are the same answer: sides of
                # class value that both write no entry (no cut point, no bridge, an empty center)
                if oc in ("agree", "vacuous") and not (a in ours and b in ours):
                    agrees[a].add(B["lin"])
                    agrees[b].add(A["lin"])
                both_values = A["row"]["class"] == "value" and B["row"]["class"] == "value"
                if oc == "differs" and both_values and not (laws and laws[3]):    # a law of its own is declared
                    disagreements.append({"fixture": g, "entry": e, "a": a, "b": b, "abs": tol["abs"],
                                          "rel": tol["rel"], "detail": detail})
                # plants: one agreeing pair of value sides per area, compared by values
                if (oc == "agree" and both_values and area[e] not in planted_areas and plant is None and not laws
                        and spec.get("compare", "values") == "values" and not (A["partial"] or B["partial"])):
                    zero = tol["abs"] + tol["rel"] == 0
                    for name, factor, want in ((("ulp", 0, "differs"),) if zero
                                               else (("x2", 2.0, "differs"), ("x0.5", 0.5, "agree"))):
                        # a value the tolerance gives room at (rel alone gives none at 0)
                        k = next((i for i, x in enumerate(B["values"]) if math.isfinite(x)
                                  and (zero or tol["abs"] + tol["rel"] * abs(x) > 0)), None)
                        if k is None:
                            continue
                        pv = B["values"][:k] + moved(B["values"][k:], tol, factor)
                        got, _ = agr.compare_sides(spec, A["values"], pv, False, False, tol)
                        pair_plants.append({"fixture": g, "entry": e, "a": a, "b": b, "plant": name,
                                            "expect": want, "outcome": got, "ok": got == want})
                        planted_areas.add(area[e])
        case_ids = []
        open_reading = e in unsettled and json.loads((harness / "fixtures" / g / "meta.json").read_text())["directed"] or (
            g in lin["arcs"] and e in one_tools_arcs)        # a case worked out from the one reading says nothing of the reading
        for f, c in cases.get((g, e), []):
            cid = f"answers:{f['id']}"
            hit = None
            for o, s in sorted(sides.items()):
                ospec = (spec.get("oracles") or {}).get(o) or {}
                vc = case_vector(c, spec, ospec)
                part = side_part(c, s)
                if part is not None and exact_compare(vc, part, s["row"]):
                    whole = positions_of(c) is None or len(part) == side_size(c, s)
                    if whole and not open_reading and not c.get("convention"):
                        agrees[o].add(cid)
                    hit = hit or o
                    checks.append({"family": f["id"], "fixture": g, "entry": e, "against": o,
                                   "outcome": "agree" if whole else "agree_in_part",
                                   "positions": len(vc), "of": side_size(c, s)})
                elif s["row"]["class"] == "value" and o not in c.get("differs", []):
                    checks.append({"family": f["id"], "fixture": g, "entry": e, "against": o,
                                   "outcome": "contradicted", "positions": len(vc), "of": side_size(c, s)})
                    problems.append(f"{f['path']}: case {e} on {g} contradicts the {o} reference "
                                    f"(the case, the golden or the definition is wrong: explain it, or name the "
                                    f"side under the case's `differs` with the convention)")
            if hit and any(cid in a for a in agrees.values()):
                case_ids.append(cid)
            if not sides:
                problems.append(f"{f['path']}: case {e} on {g} has no side with a value to check")
            if hit is None:
                continue
            # plants, around the first side the case agrees with
            s = sides[hit]
            ospec = (spec.get("oracles") or {}).get(hit) or {}
            vc = case_vector(c, spec, ospec)
            part = side_part(c, s)
            tol = {"abs": s["row"]["abs"], "rel": s["row"]["rel"]}
            zero = tol["abs"] + tol["rel"] == 0
            for name, factor, want in ((("ulp", 0, False),) if zero else (("x2", 2.0, False), ("x0.5", 0.5, True))):
                pv = moved(vc, tol, factor)
                if pv is None:
                    continue
                got = exact_compare(pv, part, s["row"])
                plants.append({"family": f["id"], "fixture": g, "entry": e, "against": hit, "plant": name,
                               "expect": "agree" if want else "contradicted",
                               "outcome": "agree" if got else "contradicted", "ok": got == want})
            for k, pl in enumerate(c.get("plant", [])):
                if "at" in pl:
                    wrong = list(c["value"])
                    wrong[int(pl["at"])] = pl["value"]
                else:
                    wrong = pl["value"]
                pv = case_vector(c, spec, ospec, value=wrong)
                got = len(pv) == len(part) and exact_compare(pv, part, s["row"])
                plants.append({"family": f["id"], "fixture": g, "entry": e, "against": hit,
                               "plant": f"named{k + 1}", "expect": "contradicted",
                               "outcome": "agree" if got else "contradicted", "ok": not got, "why": pl["why"]})
        valued = [o for o, s in sides.items() if s["row"]["class"] == "value"]
        lins = sorted({s["lin"] for s in sides.values()} | set(case_ids))
        agreeing = max((len(a) for a in agrees.values()), default=0)
        if not valued:
            status = "unchecked"
        elif e in reads:
            status = "reading"
        elif ours == set(sides):
            status = "no_value"
        elif (all(Path(s["row"]["golden"]).stem in constant for s in sides.values())
              and (agreeing >= 2 or not all(found.values()))):
            status = "constant"
        elif agreeing >= 2:
            status = "corroborated"
        elif len(lins) <= 1:
            status = "single"
        else:
            status = "split"
        for o in (valued if status not in ("constant", "no_value", "reading") else []):
            tool = agr.base(o)
            vec_count[tool] += 1
            if len(agrees[o]) < 2:
                vec_lone[tool] += 1
        best = max(agrees.values(), key=len, default=set())
        if status == "corroborated" and all(
                lin["delivers"].get((o, e), ("value",))[0] == "object" for o, s in sides.items() if s["lin"] != DEFINITION):
            object_rows += 1
        if status == "corroborated" and found and all(found.values()):
            marker_rows[markers.get(e, "nan_or_empty")] += 1
        work = status == "corroborated" and (e in by_rule or takes_work(
            spec, sides[max(agrees, key=lambda o: len(agrees[o]))]["values"], bool(found) and all(found.values()),
            functools.partial(net, g, spec.get("compare") == "partition")))
        basis, outside = basis_of(agrees) if status == "corroborated" else ("", "")
        table.append({"fixture": g, "entry": e, "area": area[e], "status": status, "sources": len(lins),
                      "agreeing": agreeing, "lineages": ";".join(lins), "agreeing_lineages": ";".join(sorted(best)),
                      "basis": basis or "-",
                      "marker": "+".join(sorted(set(found.values()))) if found and all(found.values()) else "-",
                      "work": int(work), "tool_area": int(basis == "definition_tool" and lin["tool_area"].get(area[e]) == outside)})
    if harness == HARNESS and plant is None:
        problems += loops_review(lin, manifest, {(e, g): t for (e, g), t in confirmed.items() if g in lin["looped"]})
        problems += arcs_review(lin, manifest, {(e, g): t for (e, g), t in confirmed.items() if g in lin["arcs"]})
    for e, gs in sorted(unnamed.items()):
        problems.append(f"{e} writes only -1 on {len(gs)} fixtures ({', '.join(gs[:4])}): say in "
                        f"agreement/no_value.toml whether that is a result or a marker of our scripts")
    for e in sorted(set(markers) - marked if harness == HARNESS else ()):
        problems.append(f"{no_value.name}: no row of {e} holds only a marker: remove it")
    if plant is not None and not plant_hit:
        problems.append(f"--plant {'/'.join(plant[0])}: no side with a value there")
    for d in disagreements:
        problems.append(f"row {d['fixture']}/{d['entry']}: the reference values of {d['a']} and {d['b']} disagree "
                        f"beyond their pair tolerance (abs {d['abs']:g}, rel {d['rel']:g}): {d['detail']}. A candidate "
                        f"cannot match both: derive the side's tolerance from what its method leaves, declare its "
                        f"convention (differs_on or differs_when with the value named), or report the tool's defect")
    for p in pair_plants:
        if not p["ok"]:
            problems.append(f"pair plant {p['plant']} at {p['fixture']}/{p['entry']} ({p['a']}, {p['b']}): "
                            f"{p['outcome']}, planted for {p['expect']}")
    if plant is None and not pair_plants:
        problems.append("no pair plant ran: the disagreement check proves nothing")

    # per entry
    ent = {}
    for e in manifest:
        ent[e] = {"entry": e, "area": area[e], "rows": 0, "corroborated_rows": 0, "single_rows": 0, "split_rows": 0,
                  "constant_rows": 0, "no_value_rows": 0, "lineages": set(), "agreeing": set(), "answers": set(),
                  **{f"{b}_rows": 0 for b in BASES}, "tool_area_rows": 0, "working_rows": 0}
    for t in table:
        d = ent[t["entry"]]
        if t["status"] == "constant":
            d["constant_rows"] += 1
        if t["status"] == "no_value":
            d["no_value_rows"] += 1
        if t["status"] == "reading":
            d["lineages"] |= set(t["lineages"].split(";")) - {""}
        if t["status"] in ("unchecked", "constant", "no_value", "reading"):
            continue
        d["rows"] += 1
        d[{"corroborated": "corroborated_rows", "single": "single_rows", "split": "split_rows"}[t["status"]]] += 1
        d["lineages"] |= set(t["lineages"].split(";")) - {""}
        if t["status"] == "corroborated":
            d["agreeing"] |= set(t["agreeing_lineages"].split(";"))
            d[f"{t['basis']}_rows"] += 1
            d["tool_area_rows"] += t["tool_area"]
            d["working_rows"] += t["work"]
    for f in fams:
        for c in f["cases"]:
            if c["entry"] in ent:
                ent[c["entry"]]["answers"].add(f["id"])
    limit_plants_: list[dict] = []
    for d in ent.values():
        d["status"] = ("reading" if d["entry"] in reads
                       else ("constant" if d["constant_rows"] else "no-reference") if d["rows"] == 0
                       else TRIVIAL if d["corroborated_rows"] and not d["working_rows"]
                       else "corroborated" if d["corroborated_rows"] == d["rows"]
                       else "partial" if d["corroborated_rows"] else "uncorroborated")
        d["limits"] = limit_state(limits[d["entry"]]) if d["status"] == "no-reference" else None
        if d["limits"] and established_limit(limits[d["entry"]]):
            d["status"] = LIMIT
            limit_plants_ += limit_plants(d["entry"], limits[d["entry"]])
    for p in limit_plants_:
        if not p["ok"]:
            problems.append(f"limit plant '{p['plant']}' at {p['entry']}: the limit still counts as established")
    if harness == HARNESS and not limit_plants_:
        problems.append("no limit plant ran: the status limit-established proves nothing")

    lanes = lane_rows(ent, manifest, lin, area)
    return {"table": table, "entries": ent, "lanes": lanes, "families": fams, "plants": plants, "manifest": manifest,
            "problems": problems, "checks": checks, "vec_count": vec_count, "vec_lone": vec_lone,
            "disagreements": disagreements, "pair_plants": pair_plants, "limit_plants": limit_plants_, "tool_area": dict(lin["tool_area"]),
            "restated": {e: r for e, r in restated_of(lin).items() if e in manifest},
            "steps": steps_reasons(ent, manifest, lin),
            "delivers": dict(sorted(collections.Counter(k for k, _g in lin["delivers"].values()).items())),
            "object_rows": object_rows, "marker_rows": dict(sorted(marker_rows.items())),
            "lin": lin, "links": entry_links(manifest)["links"],
            "repeats": repeats(harness, manifest, constant, one_answer(lin, manifest))}


def lane_of(a: str) -> str:
    for lane, areas in LANES.items():
        if a in areas:
            return lane
    return LANE_REST


def entry_links(manifest: dict) -> dict:
    """The measures and {(entry, tool): measure}, as the agreement lane links them."""
    measures = {m["id"] for m in json.loads((DATA / "measures.json").read_text())}
    return {"measures": measures, "links": agr.measure_links(manifest, measures, *agr.load_map())}


def lane_rows(ent: dict, manifest: dict, lin: dict, area: dict) -> list[dict]:
    links = entry_links(manifest)["links"]
    entry_measure = {}
    for (e, _t), m in sorted(links.items()):
        entry_measure.setdefault(e, m)
    docs = collections.defaultdict(set)
    with open(DATA / "capabilities.csv", newline="") as f:
        for r in csv.DictReader(f):
            if r["state"] == "reported-in-docs":
                docs[r["measure"]].add(r["tool"])
    runs = collections.defaultdict(set)
    for (e, t), m in links.items():
        if t != DEFINITION:
            runs[m].add(t)
    out = []
    for e, d in sorted(ent.items(), key=lambda kv: (lane_of(kv[1]["area"]), kv[1]["area"], kv[0])):
        if d["status"] in ("corroborated", "constant", "reading", LIMIT):
            continue
        have = d["lineages"] | {lineage_of(lin, o, e, d["area"]) for o in manifest[e].get("oracles") or {}}
        m = entry_measure.get(e, "")

        def new(ts):
            return sorted({t for t in ts if lin["library"].get(t, t) not in have})
        ran, documented = new(runs.get(m, ())), new(docs.get(m, ()))
        documented = [t for t in documented if t not in ran]
        parts = []
        if ran:
            parts.append("run: " + " ".join(ran) + " (already an oracle of this measure on other entries)")
        if documented:
            parts.append("documented: " + " ".join(documented))
        if not parts:
            parts.append("known-answer family (" + FAMILY_HINT.get(d["area"], FAMILY_HINT["*"]) + ")")
        suggest = "; ".join(parts)
        out.append({"lane": lane_of(d["area"]), "area": d["area"], "entry": e, "measure": m, "status": d["status"],
                    "rows": d["rows"], "corroborated_rows": d["corroborated_rows"],
                    "lineages": ";".join(sorted(d["lineages"])) or "-", "suggested_second_source": suggest})
    return out


# Where no published tool documents the measure: the shape of known-answer family to write.
FAMILY_HINT = {
    "temporal": "contact sequences on a directed path or cycle with hand-timed contacts; see answers/families/temporal_contacts.toml",
    "rem": "event sequences of three or four events whose statistics are counted by hand",
    "ergm": "change statistics and summary counts on complete, cycle and star graphs; see answers/families/ergm_directed_terms.toml",
    "models_fit": "graphs whose maximum likelihood estimate has a closed form (edges-only, dyad-independent models)",
    "communities": "fixed partitions of small graphs with quality scores worked by hand; see answers/families/map_equation_partitions.toml",
    "community_nx": "fixed partitions of small graphs with quality scores worked by hand; see answers/families/map_equation_partitions.toml",
    "epidemics": "deterministic limits (rate 1, single seed) on paths and stars, worked step by step",
    "random_walks": "walk matrices of cycles and complete graphs (circulant: closed-form eigenvalues)",
    "trees_random": "counts and probabilities on trees of four to six nodes enumerated by hand",
    "*": "small graphs from harness/fixtures worked by hand, covering direction, weights, loops and parallel edges where the measure takes them",
}


# ------------------------------------------------------------------ outputs

def csv_text(cols, items) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=cols, lineterminator="\n", extrasaction="ignore")
    w.writeheader()
    for it in items:
        w.writerow(it)
    return buf.getvalue()


def load_pin(path: Path = PIN) -> dict:
    return tomllib.loads(path.read_text()) if path.exists() else {}


def load_raise(path: Path) -> dict | None:
    """The one audited raise of the pin, beside it (corroboration_raise.tsv), or None. Tab-separated
    lines: `scope fixture <prefix>` and `scope entry <entry>` name what the raise may hold (the
    fixtures and entries a change admitted); `row <fixture> <entry>` lists each uncorroborated row
    it holds and `entry - <entry>` each uncorroborated entry. `#` starts a comment."""
    if not path.exists():
        return None
    out = {"fixture": set(), "scope_entry": set(), "rows": set(), "entries": set()}
    for n, line in enumerate(path.read_text().splitlines(), 1):
        if not line.strip() or line.startswith("#"):
            continue
        kind, a, b = line.split("\t")
        if kind == "scope" and a == "fixture":
            out["fixture"].add(b)
        elif kind == "scope" and a == "entry":
            out["scope_entry"].add(b)
        elif kind == "row":
            out["rows"].add((a, b))
        elif kind == "entry" and a == "-":
            out["entries"].add(b)
        else:
            raise ValueError(f"{path}:{n}: not a raise line: {line!r}")
    return out


LOST_KINDS = ("lost", "never", "ours")


def lost_problems(path: Path, table: list[dict]) -> list[str]:
    """corroboration_lost.tsv names, by cause, the rows that an update left without a second source. Each line is a row that
    has none, once, of one kind and with its cause, and the numbers in the head are the numbers of lines."""
    if not path.exists():
        return []
    unc = {(t["entry"], t["fixture"]) for t in table if t["status"] in ("single", "split")}
    head, out, seen = {}, [], collections.Counter()
    count = collections.Counter()
    for line in path.read_text().splitlines():
        m = re.fullmatch(r"# (\w+): (\d+)", line)
        if m:
            head[m[1]] = int(m[2])
        elif line and not line.startswith("#"):
            kind, e, fx, why = (line.split("\t") + [""] * 4)[:4]
            count[kind] += 1
            seen[e, fx] += 1
            if kind not in LOST_KINDS or not why.strip():
                out.append(f"{path.name}: {fx}/{e}: a line is one of {', '.join(LOST_KINDS)}, an entry, a network and the cause")
            if (e, fx) not in unc:
                out.append(f"{path.name}: {fx}/{e} has a second source, or is not counted: remove the line")
    out += [f"{path.name}: {fx}/{e} is listed {n} times" for (e, fx), n in seen.items() if n > 1]
    if head != {k: count[k] for k in LOST_KINDS}:
        out.append(f"{path.name}: the head says {head}, the lines are {dict(count)}")
    return out


def raise_problems(raised: dict, table: list[dict], ent: dict, where: str) -> list[str]:
    """The raise holds exactly the uncorroborated rows and entries in its scope: one that gained a
    second source leaves the list (and the pin falls with it), and a new one in the scope is a rise
    to explain, not to list after the fact; anything outside the scope is held by the pin alone."""
    def in_scope(fx, entry):
        return entry in raised["scope_entry"] or any(fx.startswith(p) for p in raised["fixture"])
    unc = {(t["fixture"], t["entry"]) for t in table if t["status"] in ("single", "split")}
    unc_e = {e for e, d in ent.items() if d["status"] == "uncorroborated"}
    out = []
    for fx, e in sorted(raised["rows"] - unc):
        out.append(f"{where}: row {fx}/{e} is no longer uncorroborated: remove it and lower the pin")
    for fx, e in sorted(r for r in raised["rows"] if not in_scope(*r)):
        out.append(f"{where}: row {fx}/{e} is outside the raise's scope")
    for e in sorted(raised["entries"] - unc_e):
        out.append(f"{where}: entry {e} is no longer uncorroborated: remove it and lower the pin")
    for e in sorted(e for e in raised["entries"] if e not in raised["scope_entry"]):
        out.append(f"{where}: entry {e} is outside the raise's scope")
    for e in sorted((unc_e & raised["scope_entry"]) - raised["entries"]):
        out.append(f"{where}: uncorroborated entry {e} is in the raise's scope but not listed")
    for fx, e in sorted(r for r in unc - raised["rows"] if in_scope(*r)):
        out.append(f"{where}: uncorroborated row {fx}/{e} is in the raise's scope but not listed")
    return out


# Named reasons (agreement/no_second_source.toml): an entry that is uncorroborated or no-reference
# by design says why, in one of these kinds. The lock needs `unexplained_entries` at zero.
REASON_KINDS = {
    "contract": "the value is a check of an answer's own output (each property a correct output has, "
                "one by construction); no other tool's output is what is checked, so no tool can give it",
    "refusal": "the row asks a tool to refuse inputs outside a stated domain (the reason of each is given beside "
               "it); tools differ in what they do there, so there is no common value to corroborate",
    "bound": "every side is compared as a bound (compare le or ge): its value limits an answer's and is "
             "not an answer of its own, so there is no value to corroborate",
    "limit": "every side is compared as a bound, and two independent sources give the same limit on every network "
             "where both have one (status limit-established): the limit is right, an answer under it is not shown to "
             "be; the reason names the two sources",
    "covered": "the reference is the best result of one tool's own search, a limit and no answer; the quantity it "
               "limits is established by the entry named in `values_in`, which must be corroborated or partial",
    "chosen_level": "the reference is a number chosen here (the level of a statistical test), not a quantity of the "
                    "network; `checked_in` names the entries that compare quantities",
    "no_one_value": "no single value answers the entry: every right answer has the same properties, and only these can "
                    "be checked; `checked_in` names the entries that check them",
    "undefined": "no input of the corpus has a value: every side declares the measure undefined on every "
                 "fixture (the terms cannot run on static binary graphs), so there is nothing to corroborate",
    "heuristic": "the value is a heuristic's arbitrary choice: the only tool differs by a declared tie rule on "
                 "every fixture and the definition has no value of its own; an answer's output is checked "
                 "by its property entries instead",
    "one_of_many": "the network has several right answers (matchings, embeddings, an order of a set) and the only tool "
                   "returns the one its own search meets first; no rule of the measure singles one out, so there is no "
                   "value to corroborate; the reason names the entry that checks what every right answer has",
    "seeded": "the value is fixed by one tool's own pseudo-random draws or by a randomized procedure particular "
              "to that tool (a rewiring run stopped short of convergence); another implementation draws other "
              "values, so no second source can agree except by chance; the reason names the tools tried",
    "tool_domain": "the value is known exactly only on inputs that every tool computing the quantity refuses, "
                   "and it is a numerical integral with no closed form a hand derivation could check; the "
                   "reason names the tools and their refusals",
    "tool_order": "the row lists one tool's answer in the order that tool's own search reached it (the path "
                  "of its branch-and-bound, not a documented ordering), which another implementation "
                  "reproduces only by copying that search; the value it reports is checked with a second "
                  "source by the entry named in `values_in`, which must be corroborated or partial",
    "steps": "every tool side gives less than the value (agreement/delivers.tsv: `steps` or `input`), and the "
             "script written here computes it from that, so the definition stands alone; the reason says what each "
             "tool gives. Taken from that file, never named in agreement/no_second_source.toml",
    "in_house": "the only other side is a second script written here (agreement/delivers.tsv, or the "
                "side's `exact_on`): no published tool returns the value, so the definition stands alone; the reason "
                "names the nearest tool and what it returns instead",
    "restated": "the definition restates one tool's procedure (its order, tie rule, default or numerical routine) "
                "and that tool is the only other source, so the two are one source; named in agreement/lineage.toml "
                "([[restated]]: `why`, and `corroborated_by`, what would give the entry a second source), never in "
                "agreement/no_second_source.toml",
    "proprietary": "the only other tool that documents the measure is closed and cannot be run in the harness "
                   "(no headless run, no licence to redistribute), so its rows have no runnable second source; "
                   "`documented_in` cites the section of its manual that defines the measure, and the entry must "
                   "carry a definition oracle and a known-answer family; the rows still count as uncorroborated",
}
# Kinds that may stand on a partial entry: they explain its rows without a second source, and never
# change a row's status or a count.
ROW_KINDS = {"proprietary"}
# Kinds that only an entry without any value-checked row can carry.
NO_ROW_KINDS = {"undefined", "heuristic", "one_of_many", "limit", "covered", "chosen_level", "no_one_value"}
BOUND_KINDS = {"bound", "limit", "covered", "chosen_level"}     # every side is compared as a bound
NAMES_VALUES = {"tool_order", "covered"}                        # values_in: the entry that establishes the quantity
NAMES_CHECKS = {"chosen_level", "no_one_value"}                 # checked_in is required; other kinds may carry it
MIN_REASON_WORDS = 12


def load_reasons(path: Path = REASONS) -> tuple[dict, list[str]]:
    """{entry: {"kind", "reason"}} and the problems of the file's shape."""
    if not path.exists():
        return {}, []
    problems = []
    out = {}
    for i, r in enumerate(tomllib.loads(path.read_text()).get("entry", [])):
        name = r.get("entry")
        where = f"{path.name}: [[entry]] {i + 1} ({name or 'no entry'})"
        keys = {"entry", "kind", "reason", "values_in", "checked_in", "documented_in"}
        if set(r) - keys:
            problems.append(f"{where}: unknown keys {sorted(set(r) - keys)}")
        if ("values_in" in r) != (r.get("kind") in NAMES_VALUES):
            problems.append(f"{where}: values_in goes with the kinds {sorted(NAMES_VALUES)}, and only with them")
        if r.get("kind") in NAMES_CHECKS and not r.get("checked_in"):
            problems.append(f"{where}: kind {r.get('kind')} names in checked_in what is checked instead")
        if ("documented_in" in r) != (r.get("kind") == "proprietary"):
            problems.append(f"{where}: documented_in goes with kind proprietary, and only with it")
        elif r.get("kind") == "proprietary" and not str(r.get("documented_in", "")).strip():
            problems.append(f"{where}: documented_in is empty: cite the manual section that defines the measure")
        if not name:
            problems.append(f"{where}: no entry")
            continue
        if name in out:
            problems.append(f"{where}: the entry is named twice")
        if r.get("kind") not in REASON_KINDS:
            problems.append(f"{where}: kind {r.get('kind')!r} is not one of {sorted(REASON_KINDS)}")
        if r.get("kind") == "steps":
            problems.append(f"{where}: kind steps comes from agreement/delivers.tsv, never from here")
        if r.get("kind") == "restated":
            problems.append(f"{where}: a restated entry is named in agreement/lineage.toml ([[restated]]), not here")
        if len(str(r.get("reason", "")).split()) < MIN_REASON_WORDS:
            problems.append(f"{where}: the reason must say why in at least {MIN_REASON_WORDS} words")
        out[name] = {"kind": r.get("kind"), "reason": " ".join(str(r.get("reason", "")).split())}
        if "values_in" in r:
            out[name]["values_in"] = r["values_in"]
        if "checked_in" in r:
            out[name]["checked_in"] = list(r["checked_in"])
        if "documented_in" in r:
            out[name]["documented_in"] = str(r["documented_in"])
    return out, problems


def reason_problems(ent: dict, manifest: dict, reasons: dict) -> list[str]:
    """A reason must name an entry of the manifest that has no second source now, and a `bound`
    must be one: a reason left on an entry that gained a source, or that hides a value, fails."""
    problems = []
    for e, r in sorted(reasons.items()):
        if e not in ent:
            problems.append(f"no_second_source.toml: {e} is not a manifest entry")
            continue
        allowed = ((LIMIT,) if r["kind"] == "limit" else ("constant",) if r["kind"] == "no_one_value" and ent[e]["status"] == "constant"
                   else ("uncorroborated", "no-reference") + (("partial",) if r["kind"] in ROW_KINDS else ()))
        if ent[e]["status"] not in allowed:
            problems.append(f"no_second_source.toml: {e} is {ent[e]['status']}: remove its reason"
                            + (f" (kind {r['kind']}; a limit that two sources share has kind limit)" if LIMIT in (*allowed, ent[e]["status"]) else ""))
        for c in r.get("checked_in", ()):
            if (ent.get(c) or {}).get("status") not in ("corroborated", "partial", "constant", TRIVIAL):   # checked, not established
                problems.append(f"no_second_source.toml: {e}: checked_in {c} is no entry that checks anything")
        if r["kind"] == "proprietary":
            if "definition" not in ((manifest.get(e) or {}).get("oracles") or {}):
                problems.append(f"no_second_source.toml: {e} is named proprietary but has no definition oracle")
            if not ent[e].get("answers"):
                problems.append(f"no_second_source.toml: {e} is named proprietary but no known-answer family "
                                f"covers it")
        if r["kind"] in NO_ROW_KINDS and ent[e]["rows"]:
            problems.append(f"no_second_source.toml: {e} is named {r['kind']} but has {ent[e]['rows']} "
                            f"value-checked rows")
        if r["kind"] in NAMES_VALUES:
            v = r.get("values_in")
            if v not in ent:
                problems.append(f"no_second_source.toml: {e}: values_in {v!r} is not a manifest entry")
            elif ent[v]["status"] not in ("corroborated", "partial"):
                problems.append(f"no_second_source.toml: {e}: values_in {v} is {ent[v]['status']}, so the "
                                f"value has no second source either")
        if r["kind"] in BOUND_KINDS:
            spec = manifest[e]
            modes = {(o or {}).get("compare", spec.get("compare", "values")) for o in (spec.get("oracles") or {}).values()}
            if not modes <= {"le", "ge"}:
                problems.append(f"no_second_source.toml: {e} is named a {'bound' if r['kind'] == 'bound' else r['kind']} but a side is compared by "
                                f"{sorted(modes - {'le', 'ge'})}")
    return problems


ONE_SOURCE = HARNESS / "one_source.tsv"
ONE_SOURCE_HEAD = """\
# The cells whose value rests on one source (scripts/corroboration.py count writes this from its rows; never by hand).
# `single`: one lineage gives a value there. `split`: several do and no two agree. One source establishes no answer, so
# the runner does not judge a candidate by such a value (runner/verify.py ONE_SOURCE): it is neither agreed nor wrong.
# `*` beside an entry: none of its cells is corroborated, so its sized references establish nothing either. The other
# cells of the large networks are not in this file: runner/verify.py sized_sources works each out from the asset it judges on.
entry\tstatus\tsources\tnetworks
"""


def one_source_text(table: list[dict]) -> str:
    """harness/one_source.tsv: the uncorroborated rows, by entry, status and sources."""
    by: dict = {}
    for t in table:
        if t["status"] in ("single", "split"):
            by.setdefault((t["entry"], t["status"], t["lineages"]), set()).add(t["fixture"])
    held = {t["entry"] for t in table if t["status"] not in ("single", "split", "unchecked", "no_value")}
    for e, s, li in sorted(by):
        if e not in held:
            by[e, s, li].add("*")
    return ONE_SOURCE_HEAD + "".join(f"{e}\t{s}\t{li}\t{' '.join(sorted(gs))}\n" for (e, s, li), gs in sorted(by.items()))


def outputs(res: dict, pin_path: Path = PIN, reasons_path: Path = REASONS) -> tuple[dict, dict, dict, list[str]]:
    ent = res["entries"]
    table = res["table"]
    problems = list(res["problems"])
    reasons, rp = load_reasons(reasons_path)
    problems += rp + reason_problems(ent, res.get("manifest", {}), reasons)
    restated = res.get("restated", {})
    for e, r in sorted(restated.items()):
        if e in reasons:
            problems.append(f"no_second_source.toml: {e} is [[restated]] in agreement/lineage.toml, which says what "
                            f"would corroborate it: remove its reason here")
        elif e in ent and ent[e]["status"] in ("uncorroborated", "no-reference"):
            reasons[e] = {"kind": "restated", "reason": " ".join(
                f"{r['why']} What would corroborate it: {r['corroborated_by']}".split())}
    for e, why in sorted(res.get("steps", {}).items()):
        reasons.setdefault(e, {"kind": "steps", "reason": why})
    unexplained = sorted(e for e, d in ent.items()
                         if d["status"] in ("uncorroborated", "no-reference", LIMIT) and e not in reasons)
    if unexplained:             # waiting for the next run of a script is no reason, but the pages say it
        due = {e for _o, _g, e in golden_audit.missing(
            ROOT, {e: res["manifest"][e] for e in unexplained if e in res.get("manifest", {})},
            golden_audit.small_metas(ROOT))}
        for e in due:
            ent[e] = dict(ent[e], waits=True)
    est = collections.Counter(d["status"] for d in ent.values())
    rst = collections.Counter(t["status"] for t in table)
    readings = sorted(e for e, d in ent.items() if d["status"] == "reading")
    restated = {e: r for e, r in restated.items() if e not in set(readings)}
    by_area = collections.defaultdict(collections.Counter)
    for d in ent.values():
        by_area[d["area"]][d["status"]] += 1
    lane_count = collections.Counter(r["lane"] for r in res["lanes"])
    counts = {"uncorroborated_entries": est["uncorroborated"], "no_reference_entries": est["no-reference"],
              "uncorroborated_rows": rst["single"] + rst["split"], "unexplained_entries": len(unexplained),
              "constant_entries": est["constant"]}
    if res.get("limit_plants") or "limit_entries" in load_pin(pin_path):
        counts["limit_entries"] = est[LIMIT]
    if est[TRIVIAL] or "trivial_entries" in load_pin(pin_path):
        counts["trivial_entries"] = est[TRIVIAL]
    pin = load_pin(pin_path)
    raise_path = pin_path.with_name("corroboration_raise.tsv")
    raised = load_raise(raise_path)
    if raised is not None:
        problems += raise_problems(raised, table, ent, raise_path.name)
    problems += lost_problems(pin_path.with_name("corroboration_lost.tsv"), table)
    for k, v in counts.items():
        if k not in pin:
            problems.append(f"agreement/corroboration_pin.toml has no {k} (the count is {v})")
        elif v > pin[k]:
            why = ("the pin is the count: raise it with its reason in this change" if k in ("limit_entries", "trivial_entries") else
                   "an entry without a second source names no reason (agreement/no_second_source.toml; "
                   "summary.json no_second_source.unexplained says which)" if k == "unexplained_entries" else
                   "a value lost its second source (data/corroboration/entries.csv says which)")
            problems.append(f"{k} rose to {v}, above the pin {pin[k]}: {why}")
        elif v < pin[k]:
            problems.append(f"{k} fell to {v}, below the pin {pin[k]}: lower agreement/corroboration_pin.toml "
                            f"to {v} in this change"
                            + (" (a limit lost its second source, or gained a value: say which)" if k == "limit_entries" else ""))
    for p in res["plants"]:
        if not p["ok"]:
            problems.append(f"plant {p['plant']} of {p['family']} at {p['fixture']}/{p['entry']}: {p['outcome']}, "
                            f"planted for {p['expect']}")
    if not res["plants"] and res["families"]:
        problems.append("no plant ran: the known-answer families prove nothing")
    rows_cols = ["fixture", "entry", "area", "status", "sources", "agreeing", "lineages", "agreeing_lineages",
                 "basis", "tool_area", "work", "marker"]
    tables = {"rows.csv": csv_text(rows_cols, table)}
    ecols = ["entry", "area", "lane", "status", "rows", "corroborated_rows", "working_rows", *(f"{b}_rows" for b in BASES),
             "tool_area_rows", "single_rows", "split_rows",
             "constant_rows", "no_value_rows", "lineages", "agreeing_lineages", "answers", "no_second_source",
             "limit_networks", "limit_two_sources"]
    by_basis = collections.Counter(t["basis"] for t in table if t["status"] == "corroborated")
    in_tool_area = collections.Counter(t["area"] for t in table if t.get("tool_area"))
    value_checked = sum(rst[k] for k in ("corroborated", "single", "split"))
    corroborated_by = {
        "value_checked_rows": value_checked,
        "corroborated_rows": rst["corroborated"],
        **{b: by_basis[b] for b in BASES},
        "definition_tool_in_tool_area": sum(in_tool_area.values()),
        "tool_areas": {a: {"lineage": res.get("tool_area", {}).get(a), "rows": in_tool_area[a]}
                       for a in sorted(res.get("tool_area", {}))},
        "meaning": {
            "two_tools": "two or more sources outside this repository agree (tools of different lineages, "
                         "or a tool and values printed in the literature)",
            "definition_tool": "the definition oracle (this repository's own code) and exactly one such source agree",
            "tool_answer": "one such source and a known-answer case agree",
            "definition_answer": "the definition oracle and a known-answer case agree; no tool",
            "definition_tool_in_tool_area": "definition_tool rows in an area that holds one tool's functions, "
                                            "the definition following that tool's documented procedure "
                                            "([[tool_area]] in agreement/lineage.toml) and the agreeing "
                                            "source being that tool",
        },
    }
    erows = [dict(d, lane=lane_of(d["area"]), lineages=";".join(sorted(d["lineages"])) or "-",
                  no_second_source=reasons[_e]["kind"] if _e in reasons else "-",
                  agreeing_lineages=";".join(sorted(d["agreeing"])) or "-",
                  answers=";".join(sorted(d["answers"])) or "-",
                  limit_networks=(d.get("limits") or {}).get("networks", 0),
                  limit_two_sources=(d.get("limits") or {}).get("equal", 0)) for _e, d in sorted(ent.items())]
    lcols = ["lane", "area", "entry", "measure", "status", "rows", "corroborated_rows", "lineages",
             "suggested_second_source"]
    summary = {
        "schema": 1,
        "rule": "agreement/lineage.toml; corroborated = two or more lineages agree",
        "counts": counts,
        "pin": {k: pin.get(k) for k in counts},
        "raise": None if raised is None else {"rows": len(raised["rows"]), "entries": len(raised["entries"]),
                                              "scope": sorted(raised["fixture"] | raised["scope_entry"])},
        "entries": dict(sorted(est.items())),
        "constant_entries_checked_on_the_object": object_checked(e for e, d in ent.items() if d["status"] == "constant"),
        "rows": dict(sorted(rst.items())),
        "corroborated_by": corroborated_by,
        "delivers": {"sides": res.get("delivers", {}), "corroborated_rows_of_objects_alone": res.get("object_rows", 0)},
        "corroborated_rows_of_markers": res.get("marker_rows", {}),
        "told_apart": told_apart(ent, res.get("repeats", [])),
        "repeats": res.get("repeats", []),
        "disagreements": res.get("disagreements", []),
        "pair_plants": res.get("pair_plants", []),
        "limits": {"entries": {e: d["limits"] for e, d in sorted(ent.items()) if d["status"] == LIMIT},
                   "plants": res.get("limit_plants", [])},
        "vectors": {"value": sum(res["vec_count"].values()), "uncorroborated": sum(res["vec_lone"].values()),
                    "uncorroborated_by_oracle": dict(sorted(res["vec_lone"].items(), key=lambda kv: (-kv[1], kv[0])))},
        "areas": {a: dict(sorted(c.items())) for a, c in sorted(by_area.items())},
        "lanes": dict(sorted(lane_count.items())),
        "no_second_source": {"kinds": REASON_KINDS, "named": {e: reasons[e] for e in sorted(reasons)},
                             "unexplained": unexplained},
        "restated": {"entries": len(restated),
                     "by_status": dict(sorted(collections.Counter(
                         ent[e]["status"] for e in restated if e in ent).items())),
                     "rows_one_source": sum(1 for t in table if t["entry"] in restated
                                            and t["status"] in ("single", "split"))},
        "readings": {"entries": len(readings), "rows": rst["reading"],
                     "by_lineage": dict(sorted(collections.Counter(
                         res["restated"][e]["lineage"] for e in readings).items()))},
        "families": [{"id": f["id"], "measure": f["measure"], "cases": len(f["cases"]), "path": f["path"],
                      "graphs": sorted({c["graph"] for c in f["cases"]}), "verified_by": f["verified_by"],
                      "signed_by": f.get("signed_by", [])} for f in res["families"]],
        "checks": res["checks"],
        "plants": res["plants"],
        "tables": {n: {"sha256": hashlib.sha256(t.encode()).hexdigest(), "lines": t.count("\n") - 1}
                   for n, t in tables.items()},
    }
    files = {ONE_SOURCE: one_source_text(table), OUT / "summary.json": json.dumps(summary, indent=1) + "\n",
             LANES_MD: lanes_md(res["lanes"], summary, reasons),
             OUT / "entries.csv": csv_text(ecols, erows),
             OUT / "measures.json": json.dumps(measure_states(
                 ent, reasons, res["lin"], res["links"], constant_outcomes()),
                 indent=1) + "\n",
             OUT / "open.json": json.dumps(open_entries({r["entry"]: r for r in erows}, reasons, res["lin"], res["links"], constant_lines()),
                                           indent=1) + "\n",
             OUT / "lanes.csv": csv_text(lcols, res["lanes"])}
    return files, tables, summary, problems


# Why an entry without a second source has none, in the words of its measure's page. `restated` takes them
# from ONE_TOOL.
PLAIN = {
    "steps": "no tool returns this value: the tools give parts of it, and a script written here computes the rest",
    "in_house": "no tool returns this value: both sides are scripts written here",
    "seeded": "the value is one random run of a single tool, which no other run repeats",
    "tool_domain": "nobody else computes this value: every tool refuses the networks where it is known exactly",
    "tool_order": "the answer follows one tool's own search order",
    "refusal": "the entry holds no value: it tests which inputs a tool refuses",
    "bound": "only a limit is compared, not a value",
    "limit": "only a limit is compared, and two independent sources give the same one",
    "covered": "the reference is the best result of one tool's search, a limit; the quantity itself is established by another entry",
    "chosen_level": "the reference is a level chosen here, not a quantity of the network",
    "no_one_value": "no single value answers this: every right answer has the same properties, and only these are checked",
    "heuristic": "the answer is one tool's own choice among many, and only its properties can be checked",
    "one_of_many": "several answers are right and the tool returns one of them, so only the properties of an answer can be "
                   "checked",
    "undefined": "no network compared has a value",
}
REAL_CONSTANT = ("b", "input_independent")      # the runner tests the object; a known answer the oracles compute
UNNAMED = "no second source is named"
WAITS = "a value of it is still to be written by the next run of the tools"
NOTHING = "the reference is the same on every network, so a match says nothing about the tool"
NO_WORK = ("sources agree only where the answer takes no work (no value, 0 or one number at every node, the components, one "
           "group of all nodes, or a network of one or two nodes), so a match says nothing about the tool")
STATES = ("established", "limit_established", "covered_elsewhere", "one_source", "no_reference", "no_one_value", "no_work", "nothing_checked")
NO_VALUE_STATES = {"limit": "limit_established", "covered": "covered_elsewhere", "tool_order": "covered_elsewhere",
                   "chosen_level": "no_one_value", "no_one_value": "no_one_value"}


def open_state(e: str, d: dict, reasons: dict) -> str:
    """What is missing at an entry whose value is not established (STATES), from its status and its reason."""
    r = reasons.get(e, {})
    if d["status"] == "uncorroborated":
        return "one_source"
    if d["status"] == TRIVIAL or d["status"] == "constant" and e in refs.trivial_references():
        return "no_work"
    if r.get("kind") in NO_VALUE_STATES:
        return NO_VALUE_STATES[r["kind"]]
    if d["status"] == "constant":
        return "nothing_checked"
    return "no_one_value" if r.get("checked_in") else "no_reference"


def told(e: str, ent: dict, reasons: dict) -> str:
    """The reason of an entry with the entries it names, and what these have."""
    r = reasons.get(e, {})
    v = ent.get(r.get("values_in"))
    return " ".join([r.get("reason", "")] + (
        [f"Established by: {r['values_in']} (two sources agree on {v['corroborated_rows']} of its {v['rows']} networks)."] if v else [])
        + ([f"Two sources agree on all {ent[e]['limit_two_sources']} networks where both state the limit, of {ent[e]['limit_networks']} "
            "with one."] if r.get("kind") == "limit" else [])
        + (["Checked instead by: " + ", ".join(r["checked_in"]) + "."] if r.get("checked_in") else [])).strip()


def plain_reason(e: str, d: dict, reasons: dict, restated: dict, names: dict) -> str:
    """In plain words, why the value of an entry that is not corroborated is not established."""
    if open_state(e, d, reasons) == "no_work":
        return NO_WORK
    if d["status"] == "constant" and e not in reasons:
        return NOTHING
    kind = reasons.get(e, {}).get("kind", "")
    if kind == "restated":
        r = restated[e]
        return ONE_TOOL[r["what"]].format(tool=names.get(r["lineage"], r["lineage"]))
    return PLAIN.get(kind, WAITS if d.get("waits") else UNNAMED)


def open_entries(ent: dict, reasons: dict, lin: dict, links: dict, constants: dict) -> list[dict]:
    """data/corroboration/open.json: every entry whose value is not established, with what is missing and
    its measure where it has one; for the page not-established.md."""
    _library, names = agr.tools_info()
    of, restated, out = collections.defaultdict(set), restated_of(lin), []
    for (e, _t), m in links.items():
        of[e].add(m)
    for e, d in sorted(ent.items()):
        if d["status"] in ("corroborated", "partial", "reading") or constants.get(e, ("",))[0] in REAL_CONSTANT:
            continue
        state = open_state(e, d, reasons)
        detail = (constants[e][1] if state == "nothing_checked" or state == "no_work" and d["status"] == "constant" else
                  " ".join(x for x in (f"Sources agree on {d['corroborated_rows']} of its {d['rows']} networks, and none of these takes work.",
                                       told(e, ent, reasons)) if x) if state == "no_work" else told(e, ent, reasons))
        out.append({"entry": e, "measures": sorted(of[e]), "state": state,
                    "why": plain_reason(e, d, reasons, restated, names), "detail": detail})
    return out


def measure_states(ent: dict, reasons: dict, lin: dict, links: dict, outcomes: dict) -> list[dict]:
    """data/corroboration/measures.json: per measure with an entry, whether its value is established and
    what is not (`open`: the entries by reason), for the first lines of its page (scripts/build.py)."""
    _library, names = agr.tools_info()
    of = collections.defaultdict(set)
    for (e, _t), m in links.items():
        of[m].add(e)
    restated, out = restated_of(lin), []
    for m in sorted(of):
        why, partial, good, seen = collections.defaultdict(list), [], 0, set()
        for e in sorted(of[m]):
            d = ent[e]
            if d["status"] == "reading":        # a tool's own reading: it establishes no value and needs none
                continue
            if d["status"] in ("corroborated", "partial"):
                good += 1
                if d["status"] == "partial":
                    partial.append({"entry": e, "one_source": d["rows"] - d["corroborated_rows"], "of": d["rows"]})
            elif d["status"] == "constant":
                if outcomes.get(e) in REAL_CONSTANT:
                    good += 1
                else:
                    why[plain_reason(e, d, reasons, restated, names)].append(e)
                    seen.add(open_state(e, d, reasons))
            else:
                why[plain_reason(e, d, reasons, restated, names)].append(e)
                seen.add(open_state(e, d, reasons))
        if not (good or seen):
            continue
        state = "established" if good else next(s for s in STATES if s in seen)
        out.append({"measure": m, "state": state, "established_entries": good, "waits": not good and set(why) == {WAITS},
                    "open": [{"why": w, "entries": es} for w, es in sorted(why.items())], "partial": partial,
                    "unsettled": [{k: r[k] for k in ("on", "why", "settled_by")} for r in lin.get("unsettled", [])
                                  if set(r["entries"]) & of[m]]})
    return out


def lanes_md(lanes: list[dict], summary: dict, reasons: dict | None = None) -> str:
    """answers/lanes.md: the entries without a second source, by lane, for the workers who add one."""
    c = summary["counts"]
    out = ["# Second sources by lane", "",
           "Generated by `python3 scripts/corroboration.py count` from data/corroboration/lanes.csv; do not edit.",
           "",
           f"{c['uncorroborated_entries']} manifest entries have no row on which two independent sources agree "
           f"(uncorroborated), {c['no_reference_entries']} have no value-checked row at all (no-reference), "
           f"{summary['entries'].get(LIMIT, 0)} hold only a limit that two independent sources share (limit-established: "
           f"no value of an answer, and not counted as one), and "
           f"{summary['entries'].get('partial', 0)} are corroborated on some rows only (partial; listed in lanes.csv). "
           f"{summary['entries'].get(TRIVIAL, 0)} have sources that agree only where the answer takes no work (trivial; "
           "not-established.md counts with them the entries of that kind whose reference is constant). "
           f"{c['uncorroborated_rows']} value-checked (fixture, entry) rows have no second source; "
           f"{c['constant_entries']} entries have a constant reference (every output the same on every fixture: "
           "harness/constant_references.tsv) and no value-checked row, and are not listed here. Independence: "
           "agreement/lineage.toml. A suggestion `run:` names a tool already run as an oracle of the same measure on "
           "other entries; `documented:` a tool whose documentation offers the measure (data/capabilities.csv); a "
           "known-answer family follows answers/README.md. A tool of another lineage is preferred where one exists; a "
           "family is needed where none does, and is welcome beside a tool.", ""]
    b = summary.get("corroborated_by")
    if b:
        out += ["## What corroborates the rows that are", "",
                f"Of {b['value_checked_rows']} value-checked rows, {b['corroborated_rows']} are corroborated. By the "
                "strongest basis on each row:", "",
                "| basis | rows |", "|---|---|",
                f"| two or more sources outside this repository agree | {b['two_tools']} |",
                f"| the definition oracle and exactly one such source | {b['definition_tool']} |",
                f"| of those: in an area that holds one tool's functions, the source being that tool | "
                f"{b['definition_tool_in_tool_area']} |",
                f"| one such source and a known-answer case | {b['tool_answer']} |",
                f"| the definition oracle and a known-answer case, no tool | {b['definition_answer']} |", "",
                "The definition oracle is this repository's own code, so a row of the second kind rests on one "
                "outside source; in the areas of the third line (" +
                ", ".join(f"{a} {d['rows']}" for a, d in b["tool_areas"].items()) +
                ") the definition follows the procedure the tool documents, and the agreement shows that the tool "
                "does what its documentation says. Per entry: data/corroboration/entries.csv.", ""]
    by = collections.defaultdict(list)
    for r in lanes:
        by[r["lane"]].append(r)
    out += ["| lane | uncorroborated | no-reference | trivial | partial |", "|---|---|---|---|---|"]
    for lane in sorted(by):
        n = collections.Counter(r["status"] for r in by[lane])
        out.append(f"| {lane} | {n['uncorroborated']} | {n['no-reference']} | {n[TRIVIAL]} | {n['partial']} |")
    out.append("")
    for lane in sorted(by):
        areas = sorted({r["area"] for r in by[lane]})
        out += [f"## {lane}", "", "Areas: " + ", ".join(areas) + ".", "",
                "| entry | area | status | rows | sources now | suggested second source |", "|---|---|---|---|---|---|"]
        for r in by[lane]:
            named = (reasons or {}).get(r["entry"])
            if r["status"] == "partial" or (named and named["kind"] not in ("restated", "steps")):
                continue
            sug = r["suggested_second_source"].replace("|", "/")
            if named and named["kind"] == "restated":   # restated: the pair is one source; lineage.toml says what would add one
                sug = named["reason"].split("What would corroborate it: ", 1)[-1].replace("|", "/")
            out.append(f"| `{r['entry']}` | {r['area']} | {r['status']} | {r['rows']} | {r['lineages']} | {sug} |")
        out.append("")
    if reasons:
        out += ["## No second source by design", "",
                f"{len(reasons)} entries name why they have no second source (agreement/no_second_source.toml: none "
                f"can exist; kind `restated`, from agreement/lineage.toml: the definition restates the one tool, and "
                f"the entry stays listed in its lane above with what would corroborate it); "
                f"{c['unexplained_entries']} uncorroborated or no-reference entries name none yet. Kinds:", ""]
        out += [f"- `{k}`: {v}." for k, v in sorted(REASON_KINDS.items())]
        out += ["", "| entry | kind | reason |", "|---|---|---|"]
        for e, r in sorted(reasons.items()):
            out.append(f"| `{e}` | {r['kind']} | {r['reason'].replace('|', '/')} |")
        out.append("")
    return "\n".join(out)


def report(summary: dict) -> str:
    c, v = summary["counts"], summary["vectors"]
    lines = [f"entries: {summary['entries']}",
             f"rows (fixture, entry): {summary['rows']}",
             f"value vectors: {v['value']}, with no agreeing independent source: {v['uncorroborated']} "
             f"({', '.join(f'{k} {n}' for k, n in list(v['uncorroborated_by_oracle'].items())[:6])})",
             f"uncorroborated entries {c['uncorroborated_entries']}, no-reference entries "
             f"{c['no_reference_entries']}, uncorroborated rows {c['uncorroborated_rows']}, "
             f"without a named reason {c['unexplained_entries']}, constant entries {c['constant_entries']} "
             f"(of them {summary['constant_entries_checked_on_the_object']} a real check: the runner tests the answered "
             f"object, and a planted wrong one fails)",
             f"limits that two independent sources share, no value of an answer: {len(summary['limits']['entries'])} entries; "
             f"limit plants: {sum(p['ok'] for p in summary['limits']['plants'])} of {len(summary['limits']['plants'])} caught",
             f"lanes: {summary['lanes']}",
             f"plants: {sum(p['ok'] for p in summary['plants'])} of {len(summary['plants'])} at their outcome"]
    b = summary.get("corroborated_by")
    if b:
        lines.append(f"corroborated rows {b['corroborated_rows']} of {b['value_checked_rows']} value-checked: "
                     f"two or more outside sources {b['two_tools']}, definition and one outside source "
                     f"{b['definition_tool']} (of them {b['definition_tool_in_tool_area']} in one tool's own areas), "
                     f"one outside source and a known answer {b['tool_answer']}, definition and a known answer "
                     f"{b['definition_answer']}")
        ta, mk = summary.get("told_apart"), summary.get("corroborated_rows_of_markers")
        if ta:
            lines.append(f"corroborated entries {ta['corroborated_entries']}, those no fixture tells apart counted once "
                         f"{ta['counted_once']}; corroborated rows that hold only a marker the tools gave "
                         f"{sum(mk.values())} ({', '.join(f'{k} {v}' for k, v in mk.items())}), that test a tool's "
                         f"object {summary['delivers']['corroborated_rows_of_objects_alone']}")
        pp = summary.get("pair_plants", [])
        lines.append(f"reference values that disagree: {len(summary.get('disagreements', []))}; pair plants: "
                     f"{sum(p['ok'] for p in pp)} of {len(pp)} at their outcome")
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("cmd", choices=("count", "check"))
    ap.add_argument("--tables", type=Path, help="write the full row table here; check also writes what it counted "
                                                 "(summary.json, entries.csv, ...) and its problems (problems.txt)")
    ap.add_argument("--answers", type=Path, default=ANSWERS, help="the families' directory (a planted copy, in CI)")
    ap.add_argument("--pin", type=Path, default=PIN, help="the pin (a planted copy, in CI)")
    ap.add_argument("--reasons", type=Path, default=REASONS, help="the named reasons (a planted copy, in CI)")
    ap.add_argument("--no-value", type=Path, default=NO_VALUE, help="the markers (a planted copy, in CI)")
    ap.add_argument("--plant", type=parse_plant, help="FIXTURE/ENTRY/ORACLE:INDEX:VALUE: one value of one side's "
                                                      "vector replaced before the comparison (a planted fault, in CI)")
    a = ap.parse_args(argv)
    res = build(adir=a.answers, plant=a.plant, no_value=a.no_value)
    files, tables, summary, problems = outputs(res, a.pin, a.reasons)
    print(report(summary))
    if a.tables:
        a.tables.mkdir(parents=True, exist_ok=True)
        for n, t in tables.items():
            (a.tables / n).write_text(t)
    if a.cmd == "count":
        OUT.mkdir(parents=True, exist_ok=True)
        for p, t in files.items():
            p.write_text(t)
        for p in problems:
            print("problem:", p, file=sys.stderr)
        return 1 if problems else 0
    for p, t in files.items():
        if not p.exists() or p.read_text() != t:
            problems.append(f"{p.relative_to(ROOT)} is stale: run scripts/corroboration.py count")
    if a.tables:        # the true counts and problems, which the planted faults of corroboration.yml start from
        for p, t in files.items():
            (a.tables / p.name).write_text(t)
        (a.tables / "problems.txt").write_text("".join(f"problem: {p}\n" for p in problems))
    for p in problems:
        print("problem:", p, file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
