#!/usr/bin/env python3
"""Tool-against-tool triage of a fuzz run: every pair of oracles that answered
for the same (graph, entry) is compared, and each disagreement is classified
by the known keys of fuzz/known/.

    python3 fuzz/triage.py DIR [--manifest DIR] [--known DIR] [--out FILE] [--summary FILE]
        [--fail-on unknown,changed,cases,open] [--without TOOL,...]

DIR is an extracted fuzz pack or a staged run: graphs/<graph>/ (edges.csv,
meta.json), values/<oracle>/<graph>/<entry>.csv and, in a pack, manifest/
(else harness/manifest/ is read).

Pairs. For a graph and a manifest entry that applies to it (applies_to,
requires_weights), the sides are the entry's oracles (an oracle key
`base/variant` reads another entry's corpus files and is left out). A side
is `undefined` where the oracle declares no unique value (undefined_on,
undefined_when, only_on), `notrun` where it wrote nothing, else it has
values. Two sides with values are compared under the entry's mode with
twice the looser of their tolerances (each tolerance bounds a side's distance
from the value, so two sides may be twice as far apart), a `partial` side
only where it has a value; on an entry that declares `between_components`
(communicability), an element of two nodes in different components, exactly 0,
is judged against 0 on each side at the rounding scale of exp(A) computed from
the graph (fuzz/compare.py); on an entry that declares `conditioned` (a linear
solve: Bonacich power, resistance distances, the Kirchhoff index, current-flow
closeness; or an eigenvector of a symmetric matrix of the graph), a pair that
differs under the tolerance still agrees where every element lies within the
sum of the two sides' conditioned bounds, computed from the graph alone
(compare.conditioned_bound: the rounding a correct double-precision method may
leave on that element, from its sensitivity to a backward error of n u, or
the residual an oracle's declared power_tol leaves), and
is counted as agreeing under a conditioned bound. Outcomes: `agree`; `bound` (either side is a
one-sided bound, compare ge or le: a heuristic tool, not ordered against
another); `documented` (the graph's tags meet either side's differs_when, or
it is listed in differs_on or pending_on, the values differ as that side declares, and each of the
two is judged); `other_unjudged` (as documented, but the declared form reads that side's value alone, a reading or a
constant, and nothing on the graph judges the other value); `untested` (a difference is declared, and the reading or
the property that would test it is not at hand: the detail names it); `differs`.
The last two before `differs` are neither agreement nor documented: a
reading that is missing is a silence of the oracle that writes it, which has its own row there (Silence).

Open pairs. `untested`, `other_unjudged` and a `documented` pair whose side declares its difference in words alone
(harness/declared_unchecked.tsv) let a value pass that nothing judged. The summary counts them by entry, and
fuzz/known/open_pairs.tsv lists the sides where each may happen, from how many nodes on, and why (`open_pairs` of
pins.toml counts its lines, which may only fall). One that the list does not name is new, and fails the night.

Keys. A disagreement key is (entry, side, side), the two oracles in name
order. A known key (fuzz/known/*.toml) names an entry, the `tool` whose
value the triage found at fault (or out of step by a convention), or `*`
for every side (an input outside the measure's domain, where no side is
right), its `class`, the group of the triage page (fuzz.md) and,
optionally, `against`: the oracles it is known to disagree with (default
any) and `when`: graph tags of which the graph must carry at least one
(default any graph). Every key has `within`, the size of the disagreement it
explains, so that one that grows past the size recorded is no longer known:

    abs        |a - b| <= abs, element by element; [x, y, ...] bounds column by column rows of that
               many numbers (a seed sample's quality and number of groups), and no other bound of size
               stands beside it
    rel        plus rel * max(|a|, |b|) (below 1: at 1 it bounds nothing)
    peak       plus peak * the largest finite magnitude of the side the key does not blame
               (of the smaller side for a key of any side)
    nodes      plus nodes * n
    pairs      plus pairs * n^2 (a raw count of paths or flows, whose other side may be 0)
    cubes      plus cubes * n^3 (a sum over pairs of a resistance or a length, itself up to n)
    derived    in place of a size, a bound of fuzz/causes.py (DERIVED) on one side's error, computed
               from the graph: the two values differ by it at most, beside the pair's tolerance, and by
               the bound of the other side where that is a tool with a key of the same group (other_room). The definition
               oracle has its tolerance only
    weighted   true: abs, nodes, pairs and cubes are multiples of the largest |weight| of the graph (at least 1)
    nonfinite  the side that may have a NaN, NA or infinity where the other has none:
               "tool" (the blamed one), "other" or "any"; without a size beside it, the numbers
               of the two agree within the pair's own tolerance
    shape      true: lists of another length, or labels and groups, whose difference has no size
    labels     true (alone, on a key with a `cause`): the numbers are positions in a list, names and not
               sizes, so the difference has none, of any length; the cause has to judge both lists whole.
               An entry of names (harness/labels.toml) takes no key with a size
    fewer      true (alone, on a key with a `tool`): the tool's list or collection of sets leaves out
               some of the other side's and holds nothing that is not there

`gives`: [c, ...] (optional) is the whole wrong output the key blames the tool for: beside
`within` it explains the pair only where every value of the tool is one of these constants, so another
wrong output of the tool is not known. `other`: [c, ...] says the same of the side it is compared with.
`cause` names a rule of fuzz/causes.py (or a list, all of which must hold) that reads the graph and the two
values and says whether the disagreement can come from what the key describes. Whatever the key, both values
must lie in the measure's range (harness/value_ranges.tsv, its ends for the graph: runner/ranges.py);
`outside = true` lets the blamed tool's leave it (either side's for a key of any side).
scripts/key_teeth.py plants gross errors on every key and holds that none is known through it.

`same_as`: ORACLE/ENTRY (optional) names the output, on the same graph, that the tool's whole wrong
output must equal (at the entry's tolerance), as `expect` does in the manifest.

`reading`: ORACLE/ENTRY (optional, beside a `derived` bound) names the output, on the same graph, that the tool would
give without its error: its own documented reading of the network. Where that is not the other side's, the pair differs
by the reading and by the error, and the error is what the key explains: the tool's values lie within the bound, once,
of that output. The other side is then held by the key's `cause`, a rule that computes its right value (other_is_* in
fuzz/causes.py): without one the key would explain any error of the other side as well.

`unjudged`: RULE (optional, beside a `derived` bound) names the rule of fuzz/causes.py that says where the network leaves the
tool's value no bound at all: its condition number is so large that a correct double-precision method may return anything in
the range of the measure. There the pair is `other_unjudged`, an open pair that nothing judged, and neither agreed nor known;
the rule still holds the other side to its right value, and those values of the tool that have a bound to it.

Classes: `oracle_bug` (a tool, or the oracle script
that feeds it, gives a wrong value), `convention` (the tool follows another
convention, or the input is outside the measure's domain) and `harness`
(the comparison itself: a tolerance, an undefined value one side does not
declare, an input the two scripts build differently).

A disagreement is `known` when one of its sides is the `tool` of a known key of the entry
whose `against` admits the other side, whose `when` the graph meets and
whose `within` the two values meet, whose `gives`, `other`, `cause` and `same_as` hold, and a third side bears the blame out. Without
that last condition a key on x would explain a new bug of y, wherever the two are compared: so for the
pair (x, y) of a key that blames x, the third sides with a value there are asked, the definition oracle
alone where it answered, else every side that is not of the library of x or y (SAME_LIBRARY):

    one agrees with x and not with y      the key is contradicted, unless its `cause` works out the right value and holds y to it,
                                          or to all that the method asks where it leaves several answers right, and the one
                                          is not the definition: then it is wrong as x is, or right as y is
    one agrees with y and not with x      the blame is borne out (two answers of one leading singular subspace agree)
    the definition oracle agrees with neither   the pair of y with it is a key of its own, triaged there
    none decides                          the key explains the pair where its `cause` holds y so as well
                                          (causes.computes_other: a rule that looks at y and may let a wrong answer pass is
                                          marked `in_part` and does not count), which is all that a third side could say,
                                          else only where its `alone` names y, the sides it was triaged against with
                                          nobody else to ask

Two sides whose difference a key names none of (`tool = "*"`, its cause no rule of rows) and whose `against` lists them both count as agreeing
here: where the laws of two libraries' seed samples differ though each answer of both is a correct one, both bear out
that a third library's sample is short of them. A side that agrees with one of the pair outright and differs from the
other counts for the first alone, whatever a key says of that difference.

A key whose cause holds a side by the rows of its sample alone (fuzz/causes.py ROWS: a row is one that a stable division has, which
says little of the division returned) stands only where a third side bears it out: for `tool = "*"` a library of neither side's that
agrees outright with each of the two. Where nobody does, the pair is neither known nor unknown: it is `other_unjudged`, an open pair.

Two tools that are each off the definition by a key of their own, with a cause that computes the value, are known by the
two keys together (each_known): each value is judged against the definition, so nothing but the two reasons is left.

(y itself the definition oracle: nobody is asked.) The status is `changed` when keys apply and every one of them is
contradicted, `known` when one stands, else `unknown`: a disagreement nobody has triaged.

Silence. A tool that writes nothing on a graph disagrees with nobody, so it has rows of its own:
`stopped` (an oracle script ended in an error or at its time limit there, or this entry of it ended in an error,
scripts.json or status.json of the run; known by a line of fuzz/known/stops.tsv: script, a pattern of its last output, tags, reason; at a time limit the line may name the entries it speaks of, `time limit: ENTRY,ENTRY`,
so that another entry that slows down is seen; a line may end in `; from N ties` where the time or the memory goes with the edges) and `silent` (a tool
that answers the entry on some graph of the run wrote nothing on this one, though no script of it
stopped there and the manifest declares nothing; known by fuzz/known/silent.tsv: tool, entry, and the
tags or the size on which it has none, or `*` and `*` for a network on which any tool may write nothing: one without nodes),
and `declined`, a silence whose reason the script says itself
("declined: REASON", or "refused: REASON" with the tool's own error; known by a line of stops.tsv for
the script and that reason, one line for all its entries, or by one of silent.tsv). An unlisted one is `unknown`, like an untriaged disagreement.

Cases. A graph `case-<name>` comes from fuzz/cases/<name>/; its case.json
names the entry (and, in `also`, further entries the same graph checks),
the tool and the class it reproduces. The case passes when
that tool disagrees there with another side, known with that class (a
case of a `*` key: any two sides), or documented by that tool's own
manifest block (a key the manifest declares as well). A case
may instead carry a reason it cannot be compared between tools:
`not_runnable` passes when the tool is the only side with a value (the
others decline the input) and that value is the case's `value`; `unstable` when every side
has a value and no other two sides, nor the tool beyond its key's `within`, disagree (the
value is not unique, or the tool's answer is not reproducible, so the tools may or may not differ from run to run);
`not_unique` when the entry declares `uniqueness` and every pair of sides on the
graph is `subspace` (below); `open` (why) when the tool's pairs come out open there because its key holds a side by the rows of a
sample alone and no third library bears it out. `settled` says how the cause of the case's disagreement was removed, on our side or in
the comparison: the case passes when no two sides differ any more, two of them having values or every one being
declared undefined there, or the script of every one declining for the reason in `declined`. An unstable or not runnable case holds for the tool versions it was
measured with (`versions`: {tool: the VERSION it wrote}): a new release may have fixed the bug or learned
to run the input, and only a measurement tells, so the case fails until it is measured again. fuzz/known/pins.toml
holds how many cases, keys and silences are of these kinds that excuse without a comparison: more than
the pin fails, and the pin is lowered as they fall.

Values that are not unique. On an entry that declares `uniqueness` (HITS:
runner/hits_spectrum.py), a graph whose leading singular value is repeated (or
tied within double precision) has no single answer: every nonnegative vector of
the leading singular subspace with the convention's scale is one, and each tool
returns the one its start picks. There two sides are not compared value by
value: each side is checked against the subspace within its tolerance
(compare.subspace_valid), and the pair is `subspace` when both pass (counted,
like `agree`, as no disagreement), else `documented` or `differs`, naming the
side that is off the subspace, and triaged as any difference. Hubs and authorities of one tool, each in
the subspace, must also be one answer (the hubs a multiple of A times the authorities): where they are
not, both entries differ, unless the tool has no call that returns both (`pair: separate`); `pair: opposite_signs` documents hubs and
authorities that share no block, a tool's own defect, and no other mismatch. On an entry with
`uniqueness: leading_eigen` (runner/leading_eigen.py) the freedom is another
one: a node with component zero in the leading eigenvector of a division may go
to either side. The outcome has the same name and the same rule: a side passes
with a partition (or the modularity of one) that those nodes allow, and with no
other. On one with `uniqueness: girvan_newman` (runner/equal_divisions.py) a side
passes with the answer of any run of the division, whichever of the tied edges goes first.
On one with `uniqueness: eigenvector` (runner/eigen_space.py) a side passes with any
vector of the space of the leading eigenvalue; with `uniqueness: eigenpairs` a vector
of a repeated eigenvalue's space counts as the NA that the references write for it.

Exit status 1 when --fail-on lists a kind that occurred (default: changed
keys and failed cases; `unknown` adds new keys, `open` pairs that passed unjudged and are not listed),
and always when a rule of the triage itself broke (BROKEN).
"""
from __future__ import annotations

import argparse
import json
import math
import multiprocessing
import os
import re
import sys
import time
import tomllib
import traceback
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from itertools import product
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

from compare import (BOUNDS, LAW_ALPHA, between_of, canonical, compare, conditioned_of, difference, near_zero,  # noqa: E402
                     documented, offset_of, power_step_of, power_tol_of, parse_values, read_edges, read_values, subspace_of, subspace_valid,
                     tolerance, undefined, uniform, weighted_edges)
import causes as cmod  # noqa: E402
import conditions  # noqa: E402
from harness.common import TAGS, all_tags  # noqa: E402
from harness.run_oracles import ENTRIES_RE  # noqa: E402
from runner import declared as dmod, eigen_space, hits_spectrum, in_words, judge as judgemod, not_unique, proven, words  # noqa: E402
from runner import objects as objmod, pairs as pmod, ranges, references as refs, scaled  # noqa: E402

KNOWN = HERE / "known"
CASES = HERE / "cases"
CLASSES = ("oracle_bug", "convention", "harness")
ANY = "*"
DEFINITION = "definition"
# Bindings of one library: two of them agreeing are one witness, and neither is one for the other.
SAME_LIBRARY = ({"igraph", "pyigraph"},)
SIDES = ("tool", "other", "any")
PYTHON_SIDES = (DEFINITION, "networkx", "networkit", "rustworkx", "pyigraph", "cdlib")     # no R script writes them
LABELS = Path(__file__).resolve().parent.parent / "harness" / "labels.toml"
SIZES = ("abs", "rel", "peak", "nodes", "pairs", "cubes")


SPENT: dict = defaultdict(float)     # seconds by kind of work, on the graph being judged


def timed(what: str, f, *args, **named):
    """f(...), its seconds under `what` in SPENT; an exception it raises carries `what` as its `rule` (told_of)."""
    t0 = time.perf_counter()
    try:
        return f(*args, **named)
    except Exception as e:                          # noqa: BLE001
        if not hasattr(e, "rule"):
            e.rule = what
        raise
    finally:
        SPENT[what] += time.perf_counter() - t0


def load_manifest(mdir: Path) -> dict:
    out: dict = {}
    for p in sorted(mdir.glob("*.yaml")):
        if p.stem == "presets":
            continue
        for k, v in (read_yaml(p) or {}).items():
            if isinstance(v, dict):
                out[k] = v
    return out


def read_yaml(p: Path):
    """The file as yaml.safe_load reads it, by libyaml where the package has it (about ten times faster)."""
    import yaml
    return yaml.load(p.read_text(), Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader))


@lru_cache(maxsize=1)
def labels() -> dict[str, list[str]]:
    """harness/labels.toml: {"names", "beside", "numbers": the entries}, whatever their kind."""
    said = tomllib.loads(LABELS.read_text())
    return {k: [e for es in said[k].values() for e in (es if isinstance(es, list) else [es])] if k != "numbers"
            else list(said[k]) for k in ("names", "beside", "numbers")}


def load_known(kdir: Path = KNOWN, bounded: bool = True) -> dict[tuple[str, str], list[dict]]:
    """{(entry, tool): [key records]} from every TOML file of kdir. `bounded` False reads the keys of a
    pack made before every key had `within` (scripts/fuzzpack.py replay)."""
    out: dict = defaultdict(list)
    for p in sorted(kdir.glob("*.toml")):
        for r in tomllib.loads(p.read_text()).get("key", []):
            if r.get("class") not in CLASSES:
                raise ValueError(f"{p.name}: {r.get('entry')}/{r.get('tool')}: class {r.get('class')!r}")
            if not isinstance(r.get("when", []), list):
                raise ValueError(f"{p.name}: {r.get('entry')}/{r.get('tool')}: `when` is not a list")
            bad = bad_within(r.get("within")) or ("has labels and no cause to judge the lists" if r["within"].get("labels") and not r.get("cause") else "")
            if not bad and r.get("entry") in {*labels()["names"], *labels()["beside"]} and any(k in r["within"] for k in (*SIZES, "derived")):
                bad = "gives a size to names (harness/labels.toml): use labels and a cause that judges both lists"
            if bad and bounded:
                raise ValueError(f"{p.name}: {r.get('entry')}/{r.get('tool')}: `within` {bad}")
            if "alone" in r and (r["tool"] == ANY or not isinstance(r["alone"], list) or not r["alone"]
                                 or not set(r["alone"]) <= set(r.get("against", r["alone"]))):
                raise ValueError(f"{p.name}: {r.get('entry')}/{r.get('tool')}: `alone` is not a list of sides "
                                 "the key is `against`")
            c = r.get("gives")
            if c is not None and not (isinstance(c, list) and c and r.get("tool") != ANY
                                      and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in c)):
                raise ValueError(f"{p.name}: {r.get('entry')}/{r.get('tool')}: `gives` is a list of numbers, of one tool")
            c = r.get("other")
            if c is not None and not (isinstance(c, list) and c and all(
                    isinstance(x, (int, float)) and not isinstance(x, bool) for x in c)):
                raise ValueError(f"{p.name}: {r.get('entry')}/{r.get('tool')}: `other` is a list of numbers")
            unknown = [x for x in cause_names(r) if x not in cmod.CAUSES]
            if unknown or "cause" in r and not cause_names(r):
                raise ValueError(f"{p.name}: {r.get('entry')}/{r.get('tool')}: `cause` names no rule of "
                                 f"fuzz/causes.py: {', '.join(unknown)}")
            if r.get("outside", True) is not True:
                raise ValueError(f"{p.name}: {r.get('entry')}/{r.get('tool')}: `outside` is true or absent")
            s = r.get("same_as")
            if s is not None and (not isinstance(s, str) or s.count("/") != 1 or r.get("tool") == ANY):
                raise ValueError(f"{p.name}: {r.get('entry')}/{r.get('tool')}: `same_as` is ORACLE/ENTRY, of one tool")
            s = r.get("reading")
            if s is not None and (not isinstance(s, str) or s.count("/") != 1 or r.get("tool") == ANY
                                  or "derived" not in (r.get("within") or {})):
                raise ValueError(f"{p.name}: {r.get('entry')}/{r.get('tool')}: `reading` is ORACLE/ENTRY, of one tool "
                                 "whose `within` is `derived`")
            if s is not None and not any(c.startswith("other_is_") for c in cause_names(r)):
                raise ValueError(f"{p.name}: {r.get('entry')}/{r.get('tool')}: `reading` without a `cause` other_is_*: "
                                 "nothing holds the other side")
            if "unjudged" in r and (r["unjudged"] not in cmod.CAUSES or r.get("tool") == ANY or "derived" not in r["within"]):
                raise ValueError(f"{p.name}: {r.get('entry')}/{r.get('tool')}: `unjudged` names one rule of fuzz/causes.py, of "
                                 "one tool whose `within` is `derived`")
            r = dict(r, file=p.name)
            out[(r["entry"], r["tool"])].append(r)
    for (entry, _tool), rs in out.items():
        for r in rs:
            r["others"] = {t: got for e, t in out if e == entry and t not in (ANY, _tool) and (got := beside(out, r, t))}
            if one_sided(r):
                r["alike"] = {t: sorted({x["within"]["derived"] for x in other if one_sided(x) and x["group"] == r["group"]})
                              for (e, t), other in out.items() if e == entry and t not in (ANY, _tool)}
    return out


def beside(known: dict, r: dict, other: str) -> list[dict]:
    """The keys of the same defect (entry, group) that hold the other side, a tool, to a reading of its own."""
    return [{k: x[k] for k in ("entry", "tool", "group", "same_as")} for x in known.get((r["entry"], other), [])
            if x["group"] == r["group"] and x.get("same_as")] if r["tool"] != ANY else []


def one_sided(r: dict) -> bool:
    """Whether the key's `within` is a derived bound on the error of one side."""
    return "derived" in (r.get("within") or {}) and r["within"]["derived"] not in cmod.APART


def other_room(r: dict, other: str, bound) -> float:
    """How far the side `other` may lie from the right value beside a side that a key with a `derived` bound blames:
    nowhere but within its tolerance, unless a key of the same defect (entry, group) holds that tool to a bound too, or
    the key is of any side. The definition oracle has its tolerance only. `bound`: a DERIVED name's value on the graph."""
    if other == DEFINITION or not one_sided(r):
        return 0.0
    names = [r["within"]["derived"]] if r["tool"] == ANY else r.get("alike", {}).get(other, [])
    return max((bound(x + cmod.WHOLE) for x in names), default=0.0)


def cause_names(r: dict) -> list[str]:
    c = r.get("cause") or []
    return c if isinstance(c, list) else [c]


def gives(r: dict, values) -> bool:
    """Whether the blamed tool's `values` are the wrong output the key names (its `gives`: every
    value one of the constants, nan matching nan); True for a key without it."""
    return r.get("gives") is None or all_of(r["gives"], values)


def flat(values) -> list:
    return [x for v in values or [] for x in (v if isinstance(v, tuple) else (v,))]


def all_of(constants, values) -> bool:
    xs = flat(values)
    return bool(xs) and all(any(x == c or (x != x and c != c) for c in constants) for x in xs)


def table(path: Path, cols: tuple[str, ...]) -> list[dict]:
    """The lines of a tab-separated list of fuzz/known (none when the file is absent)."""
    if not path.exists():
        return []
    lines = [ln for ln in path.read_text().splitlines() if ln.strip() and not ln.startswith("#")]
    if not lines or tuple(lines[0].split("\t")) != cols:
        raise ValueError(f"{path.name}: the first line is not {cols}")
    out = []
    for ln in lines[1:]:
        f = ln.split("\t")
        if len(f) != len(cols) or not f[-1].strip():
            raise ValueError(f"{path.name}: {len(cols)} columns, the last a reason: {ln[:120]!r}")
        out.append(dict(zip(cols, f)))
    return out


# What a script says of a size limit of its own (unit.within), as the lines of stops.tsv list it with `min_n`
# one more than the limit.
SIZE_LIMIT = re.compile(r"^declined: more than (\d+) nodes$")
REASON = re.compile(r"^\^?(declined|refused): ")       # a reason a script gives, not an error it ended in
STOP_COLS = ("script", "output", "when", "min_n", "reason")
SILENT_COLS = ("tool", "entry", "when", "min_n", "reason")
TIME_LIMIT = "time limit"       # the `output` of a script, or of an entry of it, that ran out of time
OVER_BUDGET = "time limit (the graph was not begun: the budget of the script was spent)"
SLOW = TIME_LIMIT + ": "        # an `output` that names the entries, parted by commas, whose time limit it speaks of
OR_TIES = re.compile(r"; or from (\d+) ties$")   # at the end of a `reason` of open_pairs.tsv: a network of fewer nodes with that many edges is open too
TIES = re.compile(r"; from (\d+) ties$")        # at the end of an `output`: the least number of edges, where time or memory goes with them
OF = re.compile(r"; of (-|[\w,]+)$")           # at the end of an `output`: the entries it speaks of, `-` for the script as a whole
SOMETIMES = "sometimes"         # in `when`: the tool answers on some of these networks, and nothing the network shows tells which
NEVER = "never"                 # the `when` of a tool that answers the entry on no generated graph


def may_stop(script: str, output: str) -> bool:
    """Whether a line may excuse this output: every one of a tool's script; of a definition, which calls no tool, a limit or
    a reason it gives itself. An exception of a definition is a fault of ours, and no line can take it."""
    return "definition" not in script or output.startswith(("^declined: ", "^refused: ", TIME_LIMIT))


def load_silences(kdir: Path = KNOWN) -> tuple[list[dict], dict[tuple[str, str], list[dict]]]:
    """(the known stops, {(tool, entry): the known silences}) of fuzz/known/stops.tsv and silent.tsv."""
    stops = table(kdir / "stops.tsv", STOP_COLS)
    silent: dict = defaultdict(list)
    for r in stops:
        if not may_stop(r["script"], r["output"]):
            raise ValueError(f"{kdir / 'stops.tsv'}: {r['script']} ends in an error ({r['output']}): a definition answers, or says why not")
        least = TIES.search(r["output"])
        r["ties"] = int(least.group(1)) if least else 0
        r["output"] = TIES.sub("", r["output"])
        of = OF.search(r["output"])
        r["of"] = set(of.group(1).split(",")) if of else set()
        r["output"] = OF.sub("", r["output"])
        r["slow"] = set(r["output"][len(SLOW):].split(",")) if r["output"].startswith(SLOW) else set()
        r["output"] = re.compile(TIME_LIMIT if r["slow"] else r["output"])
    lines = table(kdir / "silent.tsv", SILENT_COLS)
    for r in stops + lines:
        r["when"], r["min_n"] = set(filter(None, r["when"].split(","))), int(r["min_n"] or 0)
        r["sometimes"] = SOMETIMES in r["when"]
        r["when"].discard(SOMETIMES)
        if odd := r["when"] - TAGS - set(conditions.CONDITIONS) - {NEVER}:
            raise ValueError(f"{kdir}: `when` asks for {', '.join(sorted(odd))}, neither a tag nor a condition of fuzz/conditions.py")
    for r in lines:
        silent[(r["tool"], r["entry"])].append(r)
    return stops, silent


def meets(r: dict, tags: set, n: int) -> bool:
    """Whether a graph of n nodes with these tags is one the line speaks of: all its tags, at least its size."""
    return r["when"] <= tags and n >= r["min_n"]


def bad_within(w) -> str:
    """What is wrong with a key's `within`, empty when it bounds the disagreement."""
    if not isinstance(w, dict) or not w:
        return "is missing: the size of the disagreement the key explains"
    if set(w) - {*SIZES, "derived", "weighted", "nonfinite", "shape", "fewer", "labels"}:
        return "has an unknown part"
    if "labels" in w and w != {"labels": True}:
        return "has labels that is not true, or stands beside another bound"
    if "fewer" in w and w != {"fewer": True}:
        return "has fewer that is not true, or stands beside another bound"
    if "derived" in w and (w["derived"] not in cmod.DERIVED or any(k in w for k in (*SIZES, "weighted", "shape"))):
        return f"has a derived bound that is not one of {sorted(cmod.DERIVED)} or stands beside another bound of size"
    columns = w.get("abs") if isinstance(w.get("abs"), list) else None
    if columns is not None and (not columns or "weighted" in w or any(k in w for k in SIZES if k != "abs")):
        return "has an abs per column that is empty or stands beside another bound of size"
    nums = [w[k] for k in SIZES if k in w and not (k == "abs" and columns)] + (columns or [])
    if any(isinstance(x, bool) or not isinstance(x, (int, float)) or not 0 <= x < float("inf") for x in nums):
        return "has a bound that is no finite number of at least 0"
    if w.get("rel", 0) >= 1:
        return "has rel >= 1, which two values of one sign always meet: use peak or abs"
    if "nonfinite" in w and w["nonfinite"] not in SIDES:
        return f"has nonfinite not in {SIDES}"
    if any(w.get(k, True) is not True for k in ("shape", "weighted")):
        return "has shape or weighted that is not true"
    return ""


def applies(spec: dict, meta: dict) -> bool:
    kind = spec.get("applies_to", "any")
    if kind == "directed" and not meta["directed"]:
        return False
    if kind == "undirected" and meta["directed"]:
        return False
    return not (spec.get("requires_weights") and not meta["weighted"])


def tags_of(meta: dict) -> set[str]:
    return all_tags(meta["tags"], meta["n"], meta["directed"])


def shown(meta: dict) -> set[str]:
    """What a line of silent.tsv or stops.tsv may ask of the network: its tags and the conditions it meets (conditions_met)."""
    return tags_of(meta) | meta.get("met", set())


def conditions_met(silences: tuple, gpath: Path, meta: dict) -> set[str]:
    """The conditions of fuzz/conditions.py that the lines ask for and the network meets."""
    stops, silent = silences
    asked = {w for r in (*stops, *(r for ls in silent.values() for r in ls)) for w in r["when"]} & set(conditions.CONDITIONS)
    if not asked:
        return set()
    edges, directed = graph_of(gpath, meta, {})
    return conditions.met(asked, meta["n"], directed, [(a, b) for a, b, _w in edges], [w for *_ab, w in edges] if meta["weighted"] else None)


def words_of(ran: dict) -> dict[str, set[str]]:
    """{network: the reasons any script gave there}."""
    out: dict = defaultdict(set)
    for rec in ran.values():
        for d in rec.get("declined", []):
            out[d["graph"]].add(d["tail"])
    return out


def untrue(words: set[str], gpath: Path, meta: dict) -> set[str]:
    """Those of the reasons given for the network that it shows to be wrong (conditions.SAID): "no nodes" of one that has some."""
    if not words:
        return set()
    edges, directed = graph_of(gpath, meta, {})
    return conditions.untrue(words, meta["n"], directed, [(a, b) for a, b, _w in edges], [w for *_ab, w in edges] if meta["weighted"] else None)


def pair_outcome(spec, oa, ob, va, vb, graph, tags, a, b, between=None, cond=None, named=None,
                 law_alpha=LAW_ALPHA, rng=None, prove=None) -> tuple[str, str]:
    """`between`: the graph's components and rounding bound (compare.between_of) for an entry
    that declares `between_components`: an element of two nodes in different components, exactly
    0, is judged against 0 on each side within that bound (fuzz/compare.py). `cond`: for an entry
    that declares `conditioned`, a function of the two oracles' specs giving the graph's
    per-element pair bounds (compare.conditioned_of, None where the graph leaves none); a pair that differs under the
    tolerance agrees when every element lies within it or within its bound (detail
    "conditioned"). `named(name)`: the values of another oracle on the graph, for a documenting
    side whose `expect` names one (as_declared). `rng()`: the measure's (low, high) on the graph, which a
    one-sided `expect` also holds. `prove(name)`: the object checks of that side's answer on the graph (prover), for
    an `expect` that states a property."""
    mode = spec.get("compare", "values")
    ma, mb = oa.get("compare", mode), ob.get("compare", mode)
    rel, room = pair_tolerance(spec, oa, ob)
    if ma in BOUNDS or mb in BOUNDS:
        x, y = flat_values(va, "values"), flat_values(vb, "values")
        why = "values that are no numbers" if x is None or y is None else pmod.limited(
            x[0], y[0], pmod.how(spec, oa), pmod.how(spec, ob), {"abs": room, "rel": rel}, rng() if rng else None)
        if not why:
            # inside the bound a side's value can still be one that no division into groups has (runner/words.py one_sided)
            said = [f"{n} gives {w}" for n, o in ((a, oa), (b, ob)) if o.get("compare", mode) in BOUNDS
                    and (w := getattr(prove, "one_sided", lambda _n: None)(n))] if prove is not None else []
            return ("differs", "; ".join(said)) if said else ("bound", "")
        declares = [o for o in (oa, ob) if documented(o, graph, tags)]
        if declares and all(o.get("expect") for o in declares):     # words alone never let a value pass a limit
            ok, more = as_declared(spec, (a, oa, va), (b, ob, vb), graph, tags, rel, room, named, rng, prove)
            if ok is not False:
                return (pmod.DOCUMENTED, f"{more}; {why}" if more else why) if ok else (pmod.UNTESTED, more[:400])
        return "differs", why
    ok, detail = compare(va, vb, mode, rel, room, bool(oa.get("partial")),
                         bool(ob.get("partial")), (a, b), between, law_alpha=law_alpha)
    zero = scaled.zero_apart(spec, va, vb, spec.get("least") or {}) if ok else ""
    if zero:
        ok, detail = False, zero
    if ok:
        return "agree", ""
    bounds = cond(oa, ob) if cond is not None and mode == "values" else None
    if bounds is not None:
        ok, detail = compare(va, vb, mode, rel, room, bool(oa.get("partial")),
                             bool(ob.get("partial")), (a, b), None, bounds)
        if ok:
            return "agree", "conditioned"
    if documented(oa, graph, tags) or documented(ob, graph, tags):
        ok, why = as_declared(spec, (a, oa, va), (b, ob, vb), graph, tags, rel, room, named, rng, prove)
        if ok:
            return pmod.DOCUMENTED, f"{why}; {detail}" if why else detail
        if ok is None:
            return pmod.UNTESTED, why[:400]
        return "differs", (detail + "; not the declared difference: " + why)[:400]
    return "differs", detail


def flat_values(values, mode: str):
    """The values of a side as one list of numbers in the entry's mode, with the row lengths
    (a row of several values is a tuple), or None where they are no numbers."""
    try:
        rows = canonical(uniform(values, mode), mode)
    except (TypeError, ValueError):
        return None
    out, shape = [], []
    for v in rows:
        vs = v if isinstance(v, tuple) else (v,)
        if not all(isinstance(x, float) or isinstance(x, int) for x in vs):
            return None
        out.extend(float(x) for x in vs)
        shape.append(len(vs) if isinstance(v, tuple) else -1)
    return out, shape


def told_of(e: Exception) -> str:
    """The last line of the traceback, and where in this repository the exception was raised."""
    here = [f for f in traceback.extract_tb(e.__traceback__) if Path(f.filename).is_relative_to(ROOT)]
    return f"{type(e).__name__}: {e}"[:200] + (f" ({Path(here[-1].filename).name}:{here[-1].lineno})" if here else "")


def lost_to(broken: list, entry: str, side: str, e: Exception) -> str:
    """Enters an exception raised while sides of an entry were judged (by a cause, a bound, a reading: its `rule`) in `broken`:
    the pair stays unknown whatever other key would explain it, every other judgement stands, and the night fails."""
    rule = getattr(e, "rule", "the judging of the pair")
    broken.append((entry, side, rule, told_of(e)))
    return f"{TORN}{rule}: {told_of(e)}"[:400]


def torn(outcomes: dict, x: str, y: str) -> bool:
    """Whether the comparison of the two sides itself broke, so that nothing is known of the pair."""
    return "".join(outcomes.get(tuple(sorted((x, y))), ("",))[1:2]).startswith(TORN)


def unbroken(broken: list, asked: tuple[str, str], rule, *args) -> str | None:
    """What a rule of runner/again.py or runner/words.py says of `asked` (entry, side). One that breaks finds nothing
    right and goes to `broken`: the other graphs of the night are judged, and the night fails whatever a key or
    --fail-on allows (`failing`), for the fault is the triage's own."""
    try:
        return rule(*args)
    except Exception as e:                          # noqa: BLE001
        broken.append((*asked, "a rule of runner/again.py or runner/words.py", told_of(e)))
        return f"{BROKE}{type(e).__name__}: {e}"[:200]


def prover(gpath: Path, meta: dict, params, cache: dict, st: dict, mode: str, entry: str = "", raw: dict | None = None):
    """prove(name): a function of an object check's name giving (holds, detail) of the check on that side's answer
    (runner/declared.py has_property), each asked once. A check that breaks says nothing of the answer: it does not
    hold, so that the pair is reported. `cache["broken"]`: the rules that broke on the graph (unbroken). `raw`: the sides as they
    were written, where `st` has a vector left out that the network itself leaves open (pairs_written): a side that reads another
    network is held to its words with all its numbers."""
    done: dict = {}
    broken = cache.setdefault("broken", [])

    def network():
        if "objects graph" not in cache:
            cache["objects graph"] = objmod.Graph.from_csv(str(gpath / "edges.csv"), meta["n"], meta["directed"], meta["weighted"])
            cache["objects graph"].types = meta.get("type")
        return cache["objects graph"]

    def prove(name: str):
        def ask(check: str):
            if (name, check) not in done:
                try:
                    done[name, check] = timed(f"property {check}", dmod.has_property, check, network(), params,
                                              refs.mode_values(st[name], mode))
                except (dmod.CheckFailed, TypeError, ValueError) as e:
                    done[name, check] = False, str(e)[:200]
            return done[name, check]
        return ask

    def again(entry: str, v, rel: float = 0.0, abs_: float = 0.0) -> str | None:
        """What is wrong with a value beside the formula worked out a second time (runner/again.py); empty: nothing;
        None: it is not worked out here. `rel` and `abs_`: the room the side's own tolerance adds."""
        rule = proven.AGAIN.get(entry)
        if rule is None or not isinstance(v, list):
            return None
        got = refs.mode_values(v, mode) if getattr(rule, "of_rows", False) else flat(v)
        if got is None:
            return None
        got = [math.nan if x is None or isinstance(x, str) else x for x in got]
        wrong = unbroken(broken, (entry, "a second time"), rule, network(), got, rel, abs_)
        return f"{SECOND}{wrong}" if wrong else wrong
    prove.again = again

    def own(side: str) -> str | None:
        """What is wrong with the answer of a side that declares its difference in words, beside what the words say
        (runner/words.py); empty: nothing; None: not decided, or no rule."""
        if side not in owned:
            owned[side] = unbroken(broken, (entry, side), words.verdict, entry, side, network(), (raw or st)[side]) if isinstance(st[side], list) else None
        return owned[side]
    owned: dict = {}
    prove.own = own

    def within(side: str, values: list, forms: list) -> str | None:
        """What is wrong with an answer that passes by a distance alone (runner/words.py within)."""
        if (entry, side) not in words.WITHIN:
            return None
        return unbroken(broken, (entry, side, "within"), lambda *x: words.within(*x)[0], entry, side, network(), values, forms)
    prove.within = within

    def one_sided(side: str) -> str | None:
        """What is wrong with a search's result that its side holds from one side only (runner/words.py one_sided)."""
        if (entry, side) not in words.WITHIN or not isinstance(st[side], list):
            return None
        flat = flat_values(st[side], "values")
        return None if flat is None else unbroken(broken, (entry, side, "one_sided"), words.one_sided, entry, side, network(), flat[0])
    prove.one_sided = one_sided
    prove.graph = network
    return prove


# How a documented pair's detail begins where no form was held to the values, so that any value would have passed.
WORDS = pmod.WORDS
UNREAD = "its form is not compared (an answer in part, or no numbers)"


def as_declared(spec, side_a, side_b, graph, tags, rel, abs_, named=None, rng=None, prove=None) -> tuple[bool | None, str]:
    """Whether a pair that differs, with a side whose block documents a difference on the graph,
    differs as that block declares (its `expect`, runner/declared.py; harness/declared.md). A
    documenting side without an `expect` is held to what its words say where a rule tells (`prove.own(name)`,
    runner/words.py; one with an `expect` that does not hold, or cannot be laid beside it, is asked the same), else taken at its word (the blocks without one
    are listed in harness/declared_unchecked.tsv), and `why` says so: WORDS, or UNREAD where the form cannot be laid
    beside the answer. Where every documenting side has one, the pair
    is documented only when the values fit: the other side's value in a declared form, or the
    output of the oracle `same_as` names (`named(name)`: its values on the graph). (ok, why not); ok is None
    where a named output is not at hand, or a property is not decided, and no other form holds: the pair
    is `untested`, and `why` names what is missing."""
    mode = spec.get("compare", "values")
    base_mode = "values" if mode in BOUNDS else mode
    docs = {n: dict(o, expect=dmod.forms_on(o["expect"], graph)) if "expect" in o else o
            for n, o, _v in (side_a, side_b) if documented(o, graph, tags)}
    said = {n: prove.own(n) if hasattr(prove, "own") and graph not in o.get("pending_on", []) else None
            for n, o in docs.items() if "expect" not in o or graph in o.get("pending_on", [])}
    if None in said.values():
        return True, WORDS
    wrong = "; ".join(f"{n} gives {why}" for n, why in said.items() if why)
    if wrong and len(said) == len(docs):
        at_fault = [(n, why) for n, why in said.items() if why]
        return False, f"{at_fault[0][0]} {ALONE}gives {at_fault[0][1]}" if len(at_fault) == 1 else wrong
    if said and not wrong:
        return True, ""
    docs = {n: o for n, o in docs.items() if n not in said}
    flats = {n: flat_values(v, base_mode) for n, _o, v in (side_a, side_b)}
    if any(f is None for f in flats.values()) or side_a[1].get("partial") or side_b[1].get("partial"):
        return True, UNREAD
    (na, oa, _va), (nb, ob, _vb) = side_a, side_b
    (fa, sa), (fb, sb) = flats[na], flats[nb]
    if any(dmod.stands_in(o["expect"], flats[n][0]) for n, o in docs.items()):
        return True, ""                # before the lengths are compared: it stands in for a list
    ends = {na: [], nb: []}
    if sa != sb:                       # rows of another shape: no element form can hold, `same_as` can
        ends = {na: lambda s: [float(len(s))], nb: lambda s: [float(len(s)), 0.0]}
        fa, fb = fa + ends[na](sa), fb + ends[nb](sb)

    def look(name, o):
        out = {}
        for nm in dmod.same_as(o["expect"]):
            v = named(nm) if named is not None else None
            f = flat_values(v, base_mode) if isinstance(v, list) else None
            out[nm] = f if f is None else f[0] + (ends[name](f[1]) if ends[name] else [])
        return out

    ok, why = dmod.holds_pair(docs[na]["expect"] if na in docs else None, fa,
                              docs[nb]["expect"] if nb in docs else None, fb,
                              {"abs": abs_, "rel": rel},
                              look(na, docs[na]) if na in docs else None, look(nb, docs[nb]) if nb in docs else None,
                              base_mode, rng() if rng is not None and any(
                                  dmod.one_sided(o.get("expect")) for o in docs.values()) else None,
                              *(prove(n) if prove is not None and n in docs else None for n in (na, nb)),
                              graph=getattr(prove, "graph", None))
    if ok is not True and hasattr(named, "bounds") and mode == "values":
        # equal to the named output within the rounding that the graph's conditioning leaves both
        for n, o, v in (side_a, side_b):
            for nm in [f["same_as"] for f in docs[n]["expect"] if "*" not in f.get("same_as", "*")] if n in docs else ():
                bounds, w = named.bounds(nm, o), named(nm)
                if bounds is not None and isinstance(w, list) and compare(v, w, mode, rel, abs_, False, False,
                                                                          (n, nm), None, bounds)[0]:
                    return True, ""
    if ok and hasattr(prove, "within") and mode == "values":
        # what a wide `within` alone lets pass is refused where a rule of the side's answer refuses it
        wrong = [f"{n} gives {w}" for n, o in docs.items() if (w := prove.within(n, flats[n][0], o["expect"]))]
        if wrong:
            return False, "; ".join(wrong)
    if ok is not True and hasattr(prove, "own"):
        # a side whose answer no second run need give (it hangs on rounding) has a rule that says which answers there are
        said = [prove.own(n) for n in docs]
        if None not in said and any(said):
            return False, "; ".join(f"{n} gives {w}" for n, w in zip(docs, said) if w)
        if None not in said:
            return True, ""
    return ok, why


UNDOCUMENTED = ("differs_when", "differs_on", "pending_on")


SECOND = "worked out a second time from the formula: "
TORN = "not judged, for a rule of the triage broke: "
BROKE = "an answer whose rule broke, so that nothing says it is right: "


ALONE = "is at fault alone: "
ASTRAY = "does not give the definition's value and declares nothing of it: "


def beside_others(detail: str, outcomes: dict) -> list[tuple[str, str]]:
    """The other pairs that differ of a tool whose value was found wrong by itself (by the formula worked out a second time,
    by what its words say, as no answer where several are right, or beside the definition), the one with the definition first: the fault of a
    value is the same whichever other tool it is met by, so its key is."""
    side = next((x.split(" ")[-1] for mark in (SECOND, ALONE, ASTRAY) for x, said, _ in [detail.partition(f" {mark}")] if said), None)
    if side is None or side == DEFINITION:
        return []
    return sorted((k for k, v in outcomes.items() if side in k and v[0] == "differs"), key=lambda k: (DEFINITION not in k, k))


def judge_cell(spec, st: dict, outcomes: dict, graph, tags, named=None, rng=None, prove=None, entry="") -> dict:
    """The outcomes of all pairs of one entry on one graph, read together (runner/pairs.py): a pair that differs as
    one side declares is `other_unjudged` where nothing judges the other side's value, and two sides that both say
    there is no value are `no_value`, or `agree_no_value` where the definition says so. A side that nothing else
    judges is held to the formula worked out a second time, where the runner has it (runner/again.py): the definition,
    and a tool's value, which fails for it only where the tool declares no difference on the graph. A tool that differs from
    the definition without a declaration of its own there is wrong beside every other side too. Where the reading that a side
    declares is not at hand and the side has the definition's value, the pair is what the other side and the definition are."""
    mode = spec.get("compare", "values")
    none = {n: pmod.says_none(flat(v)) for n, v in st.items() if isinstance(v, list)}
    out = {}
    for (a, b), (oc, detail) in outcomes.items():
        if oc in ("agree", "bound") and none[a] and none[b]:
            oc = pmod.AGREE_NO_VALUE if none.get(DEFINITION) else pmod.NO_VALUE
        out[a, b] = oc, detail

    def reads(tool: str, other: str):
        ot, oo = spec["oracles"][tool] or {}, spec["oracles"][other] or {}
        if not documented(ot, graph, tags):
            return None
        rel, abs_ = pair_tolerance(spec, ot, oo)
        bare = {k: v for k, v in oo.items() if k not in UNDOCUMENTED}
        ok, _why = as_declared(spec, (tool, ot, st[tool]), (other, bare, st[other]), graph, tags, rel, abs_, named, rng, prove)
        fa, fb = flat_values(st[tool], mode), flat_values(st[other], mode)
        if not ok or "expect" not in ot or fa is None or fb is None or fa[1] != fb[1]:
            return bool(ok), pmod.EVERY
        return True, pmod.unread(dmod.forms_on(ot["expect"], graph), fa[0], fb[0], {"rel": rel, "abs": abs_}, mode,
                                 rng() if rng is not None else None)
    ocs, worked = {k: v[0] for k, v in out.items()}, {}

    def again(s: str) -> str | None:
        """As prover's `again`, and `own` where that does not reach. A side that declares a difference of its own here is
        not wrong for differing from the formula, but it is where it is not what its words say."""
        if s not in worked:
            o = spec["oracles"][s] or {}
            room = (0.0, 0.0) if s == DEFINITION else pair_tolerance(spec, {}, {k: v for k, v in o.items() if k not in UNDOCUMENTED})
            wrong = prove.again(entry, st[s], *room)
            worked[s] = None if wrong and s != DEFINITION and documented(o, graph, tags) else wrong
            if worked[s] is None and hasattr(prove, "own"):
                said = prove.own(s)
                worked[s] = f"{ALONE}{said}" if said else said
        return worked[s]
    open_ = pmod.judge_others(ocs, reads, one_library)
    if open_ and hasattr(prove, "again"):
        open_ = pmod.judge_others(ocs, reads, one_library, lambda s: [frozenset()] if again(s) == "" else [])
    for (a, b), s in open_.items():
        beside = tuple(sorted((DEFINITION, s)))
        if s != DEFINITION and ocs.get(beside) == "differs":
            out[a, b] = "differs", f"{s} {ASTRAY}{out[beside][1]}; {out[a, b][1]}"[:400]
        elif hasattr(prove, "again") and again(s):
            out[a, b] = "differs", f"{s} {again(s)}; {out[a, b][1]}"[:400]
        else:
            out[a, b] = pmod.OTHER_UNJUDGED, f"{UNJUDGED}{s}; {out[a, b][1]}"[:400]
    settled = {k: v for k, v in out.items() if DEFINITION in k and v[0] not in (pmod.UNTESTED, pmod.OTHER_UNJUDGED)}
    for (a, b), (oc, detail) in out.items():
        if oc != pmod.UNTESTED or DEFINITION in (a, b):
            continue
        for s, t in ((a, b), (b, a)):
            x, y = (settled.get(tuple(sorted((DEFINITION, z)))) for z in (s, t))
            if x and y and x[0] in ("agree", pmod.AGREE_NO_VALUE):
                said = f"{t} {ASTRAY}{y[1]}; " if y[0] == "differs" else f"{s} has the definition's value, and beside that: {y[1]}; "
                out[a, b] = y[0], f"{said}{detail}"[:400]
                break
    return out


def subspace_pair(spec, oa, ob, va, vb, graph, tags, a, b, sp, other=None, own=None,
                  prove=None, named=None) -> tuple[str, str]:
    """The outcome of two sides on a graph whose value is not unique (the entry's `uniqueness`,
    compare.subspace_of): `subspace` when both are valid answers (vectors of the leading singular
    subspace, divisions the nodes of zero component allow: two different ones are no disagreement), else `documented` (a side's own convention
    difference) or `differs`, naming the side whose value is no answer. `other(name)`: the oracle's other
    HITS vector on the graph (other_vector), with which its value must be one answer. `own(block)`: the
    freedom on the graph as the oracle reads it (own_free), `sp` without it. A side whose answer is valid excuses
    nothing: only the documentation of the sides at fault counts, held to `prove.own` (as_declared) where it is words; none where the
    side was read by its `convention`. Where the network has no tie left as a side's `convention` reads it (loops alone, which it ignores), there
    is no space to hold its answer to: it is held to the reading that its block names (`same_as`, by `named(name)`), which says what it
    gives without ties, and the pair is `documented` when the other side is a valid answer."""
    bad, known, words, told, read = [], True, True, True, []
    for name, o, v in ((a, oa, va), (b, ob, vb)):
        mine = own(o) if own is not None else sp
        ok, why = subspace_valid(spec, o, mine, v, other(name) if other is not None else None)
        if not ok and mine is not sp and getattr(mine, "cls", "") == "no_edges" and named is not None:
            for nm in dmod.same_as(dmod.forms_on(o.get("expect") or [], graph)):
                w = named(nm)
                if isinstance(w, list) and compare(v, w, "values", *tolerance(spec, o), False, False, (name, nm))[0]:
                    read.append(f"{name} equals {nm}, on a network without a tie as it reads it")
                    ok = True
                    break
        if not ok:
            bad.append(f"{name} {why}")
            apart = not_unique.known_apart(o, why)
            known = known and apart
            said = prove.own(name) if hasattr(prove, "own") and "expect" not in o else None
            words = words and (apart or documented(o, graph, tags) and not said and "convention" not in o)
            told = told and said == ""
    if not bad:
        return ("documented", "; ".join(read)) if read else ("subspace", "")
    detail = (f"{a if bad[0].startswith(a) else b} {ALONE}" if len(bad) == 1 else "") + ("not unique (" + sp.summary()[:120] + "); " + "; ".join(bad))[:300]
    if known:
        return "documented", detail
    if words:
        return "documented", detail if told else f"{WORDS}; {detail}"
    return "differs", detail


def other_vector(manifest: dict, entry: str, graph: str, tags, vdir: Path, files: Values | None = None):
    """A function giving (entry, oracle block, values) of an oracle's other HITS vector on the graph (the
    authorities of an entry of hubs, runner/not_unique.py partner), None where it has none."""
    key = not_unique.partner(manifest, entry)
    if key is None:
        return None
    spec = manifest[key]
    st = side_states(spec, graph, tags, vdir, key, files)

    def other(name: str):
        v = st.get(name)
        return (spec, spec["oracles"][name] or {}, v) if isinstance(v, list) else None
    return other


class Values:
    """The value files of one graph. Each oracle's folder is listed once: of the million files that a run could hold, half
    are not there, and asking for each took longer than judging them. The files of the entry at hand are read once, and
    one with the same text as another gives the same list."""

    def __init__(self, vdir: Path, graph: str):
        self.vdir, self.graph = vdir, graph
        self.names: dict[str, set[str]] = {}
        self.next()

    def next(self) -> None:
        """Forget the values of the last entry (all those of a graph would take gigabytes)."""
        self.read: dict[tuple[str, str], list | None] = {}
        self.texts: dict[str, list] = {}

    def of(self, oracle: str, entry: str):
        """The values, or None without a file (compare.read_values)."""
        k = (oracle, entry)
        if k not in self.read:
            folder = self.vdir / oracle / self.graph
            if oracle not in self.names:
                self.names[oracle] = set(os.listdir(folder)) if folder.is_dir() else set()
            v = None
            if f"{entry}.csv" in self.names[oracle]:
                t0 = time.perf_counter()
                text = (folder / f"{entry}.csv").read_text()
                v = self.texts.get(text)
                if v is None:
                    v = self.texts[text] = parse_values(text)
                SPENT["reading the values"] += time.perf_counter() - t0
            self.read[k] = v
        return self.read[k]


def side_states(spec, graph, tags, vdir: Path, entry: str, files: Values | None = None):
    """{oracle: values | "undefined" | "notrun"} for the oracles of an entry."""
    out = {}
    for o, ospec in (spec.get("oracles") or {}).items():
        if "/" in o:
            continue
        ospec = ospec or {}
        if undefined(ospec, graph, tags):
            out[o] = "undefined"
            continue
        v = files.of(o, entry) if files else read_values(vdir / o / graph / f"{entry}.csv")
        out[o] = "notrun" if v is None else v
    return out


# the graphs a reading may take and still be bounded as the entry it reads: parallel edges once, with the weight of this copy
READ_STEPS = {"one_edge": 0, "last_edge": -1}


def edges_once(text: str, directed: bool, copy: int) -> str:
    """The edges.csv text with parallel edges once and the weight of this copy (steps one_edge and last_edge of the readings'
    script)."""
    head, *rows = text.strip().splitlines()
    kept: dict = {}
    for r in rows:
        u, v = r.split(",")[:2]
        kept.setdefault((u, v) if directed or int(u) <= int(v) else (v, u), []).append(r)
    return "\n".join([head] + [rs[0].rsplit(",", 1)[0] + "," + rs[copy].rsplit(",", 1)[1] if rs[0].count(",") > 1 else rs[0]
                               for rs in kept.values()]) + "\n"


def bounds_fn(gpath: Path, meta: dict, manifest: dict, cache: dict):
    """bounds(name, side): the conditioned bounds on the graph (cond_of) of the entry that a `same_as` ORACLE/ENTRY
    names, for a tool of block `side` against a dense solve; None where the entry is not `conditioned` or the graph
    leaves none. A reading is bounded as the entry it reads, with its own parameters. One that follows no rule of the
    tool but takes the parallel edges once is the entry on another graph, and is bounded on that graph by the entry's
    own `conditioned`: the tool's stopping rule leaves there what it leaves anywhere."""
    def bounds(name: str, side=None):
        spec = manifest.get(name.split("/", 1)[1]) if "/" in name else None
        if spec is None:
            return None
        p = spec.get("params") or {}
        if p.get("fn") != "reading":
            return cond_of(gpath, meta, spec, cache)(side, {}) if spec.get("conditioned") else None
        of, steps = manifest.get(p.get("of")) or {}, p.get("graph") or []
        if spec.get("conditioned"):
            return cond_of(gpath, meta, dict(spec, params=of.get("params")), cache)(side, {})
        if not of.get("conditioned") or p.get("rule") or (steps and (len(steps) > 1 or steps[0] not in READ_STEPS)):
            return None
        k = ("reading", name, power_tol_of(side), power_step_of(side))
        if k not in cache:
            text = (gpath / "edges.csv").read_text()
            cache[k] = conditioned_of(dict(of, params={**of.get("params", {}), **(p.get("with") or {})}), meta["n"],
                                      edges_once(text, meta["directed"], READ_STEPS[steps[0]]) if steps else text,
                                      meta["directed"], (side, {}))
        return cache[k]
    return bounds


def named_fn(vdir: Path, graph: str, entry: str, st: dict, bounds=None, files: Values | None = None):
    """named(name) for as_declared: the values on `graph` of the oracle a `same_as` names, an
    oracle of the entry (its side) or `oracle/entry` (that oracle's file for another entry)."""
    def named(name: str):
        if "/" not in name:
            v = st.get(name)
            return v if isinstance(v, list) else None
        src, var = name.split("/", 1)
        return files.of(src, var) if files else read_values(vdir / src / graph / f"{var}.csv")
    named.bounds = bounds or (lambda _name, _side=None: None)
    return named


def law_pairs(graphs, gdir: Path, vdir: Path, manifest: dict) -> int:
    """The number of seed-sample comparisons (compare: distribution) the run makes: pairs of sides
    with values, over every graph and entry."""
    total = 0
    for g in graphs:
        meta = json.loads((gdir / g / "meta.json").read_text())
        tags, files = tags_of(meta), Values(vdir, g)
        for entry, spec in manifest.items():
            if spec.get("compare") != "distribution" or not spec.get("oracles") or not applies(spec, meta):
                continue
            k = sum(1 for s in side_states(spec, g, tags, vdir, entry, files).values() if isinstance(s, list))
            total += k * (k - 1) // 2
    return total


def saved_laws(graphs, cases: Path | None = None) -> set[tuple[str, str]]:
    """(graph, entry) of the saved cases among the graphs that hold a disagreement: not of a settled one, whose
    sides are to agree at the level of the run."""
    out = set()
    for g in graphs:
        p = (cases or CASES) / g.removeprefix("case-") / "case.json"
        if g.startswith("case-") and p.exists():
            case = json.loads(p.read_text())
            if not case.get("settled"):
                out |= {(g, e) for e in (case["entry"], *case.get("also", []))}
    return out


@lru_cache(maxsize=None)
def entries_of(script: str) -> tuple[str, tuple[str, ...]]:
    """The oracle and the areas of a script's `# oracle-entries:` line, ("", ()) where it has none."""
    path = ROOT / "harness" / "oracles" / script
    line = ENTRIES_RE.search("\n".join(path.read_text().splitlines()[:10])) if path.exists() else None
    return (line[1], tuple((line[2] or "").split())) if line else ("", ())


def scripts_of(oracle: str, area: str | None, ran: dict, here: set) -> list[str]:
    """The oracle scripts of the run that write this oracle's values of an entry of the area; none when the
    fuzz does not run the oracle there: the one named after the area, the tool's general one (unless its line
    names other areas), those whose `# oracle-entries: ORACLE in AREA ...` line names the area, and the R script
    that is the tool's alone
    (`# oracle-entries: ORACLE`: r_ergm.R writes ergm's values of the entries of every area). `here`: the oracles
    that wrote a VERSION in the run, the R packages the area's R script calls among them."""
    named = (f"{area}_{oracle}_oracle.py", f"{oracle}_oracle.py")
    out = [s for s in named if s in ran and (s != named[1] or area in (entries_of(s)[1] or (area,)))]
    out += [s for s in sorted(ran) if s.endswith(".R") and entries_of(s) == (oracle, ())]
    out += [s for s in sorted(ran) if s not in named and entries_of(s)[0] == oracle and area in entries_of(s)[1]]
    if out:
        return out
    if f"r_{area}.R" in ran and oracle in here and oracle not in PYTHON_SIDES:
        out.append(f"r_{area}.R")
    return out


def stop_rows(ran: dict, metas: dict, stops: list[dict]) -> list[dict]:
    """One row per script and graph on which the script ended in an error or at its time limit (entry "-"),
    and one per entry of it that ended in an error while the others ran. Where lines list time limits by their entries,
    a script that was stopped as a whole did not reach its end for the entries that ran out of time before it: it is
    known when there are such and every one is known; and a graph it did not begin, when all its stops of the run at a
    time limit are (they spent the budget)."""
    out = []
    for s, rec in sorted(ran.items()):
        ends = [(e["graph"], e.get("entry", "-"), e["tail"]) for e in rec.get("errors", [])]
        ends += [(g, "-", TIME_LIMIT) for g in rec.get("timeouts", [])]
        ends += [(g, "-", OVER_BUDGET) for g in rec.get("over_budget", [])]
        for g, entry, tail in ends:
            if g not in metas:
                continue
            tags, n, ties = shown(metas[g]), metas[g]["n"], metas[g].get("ties", 0)
            out.append({"graph": g, "script": s, "entry": entry, "output": tail[-200:],
                        "status": "known" if listed(stops, s, tail, tags, n, entry, ties) else "unknown"})
        late = [r for r in out if r["script"] == s and r["output"] == TIME_LIMIT]
        for r in out:
            if r["script"] == s and r["entry"] == "-" and r["status"] == "unknown":
                before = [x for x in late if x["entry"] != "-" and x["graph"] == r["graph"]] if r["output"] == TIME_LIMIT \
                    else late if r["output"] == OVER_BUDGET[-200:] else []
                if before and all(x["status"] == "known" for x in before):
                    r["status"] = "known"
    return out


def listed(stops: list[dict], script: str, tail: str, tags: set, n: int, entry: str = "-", ties: int = 0) -> bool:
    """Whether a line of stops.tsv lists this output of the script on such a graph. A line speaks of a reason
    the script gave itself only where its pattern names one (REASON), so none lists it by accident, and one that names
    entries (SLOW, OF) of those only, on a graph of as many edges as it asks for (TIES)."""
    return any(r["script"] in (script, ANY) and meets(r, tags, n) and r["output"].search(tail)
               and (not r.get("slow") or entry in r["slow"]) and (not r.get("of") or entry in r["of"]) and ties >= r.get("ties", 0)
               and (r["output"].pattern == TIME_LIMIT) == (tail in (TIME_LIMIT, OVER_BUDGET))
               and bool(REASON.match(r["output"].pattern)) == bool(REASON.match(tail)) for r in stops)


def reasons_of(ran: dict) -> dict[tuple[str, str, str], list[tuple[str, str]]]:
    """{(graph, entry, oracle): [(script, "declined: ..." or "refused: ...")]}: why the scripts of the run say they
    wrote nothing. `declined`: the script does not ask the tool, or its definition has no value there (harness/unit.py
    Declined, harness/unit.R decline); `refused`: the tool's own refusal (Refused) or, in R, its error."""
    out: dict = defaultdict(list)
    for s, rec in sorted(ran.items()):
        for d in rec.get("declined", []):
            out[(d["graph"], d["entry"], d["oracle"])].append((s, d["tail"]))
    return out


def silence_rows(quiet: list[tuple], wrote: set, metas: dict, silences: tuple, stopped: dict, ran: dict,
                 areas: dict, too_large: set, here: set, without=frozenset()) -> list[dict]:
    """One row per (graph, entry, tool) with no value and no declaration: `stopped` when a script of the
    tool stopped on the graph (the stop's own status), `too large` when the run left the value out of the pack,
    `not in the pack` (known) for a tool of `without`, named as not there and not there,
    `declined` when the script says why (known by a line of stops.tsv for that reason, but not where the network shows it wrong; a line of silent.tsv takes a refusal of the
    tool as well, and none of the script's own reasons),
    else `silent` (known by a line of silent.tsv)."""
    out = []
    stops, silent = silences
    reasons = reasons_of(ran)
    for g, e, o in quiet:
        mine = [s for s in scripts_of(o, areas.get(e), ran, here) if g not in ran[s].get("not_given", ())
                and e not in ran[s].get("not_asked", ())]
        if not mine:
            continue            # no script of the tool runs in the fuzz (run.py LEFT_OUT), or not for this entry
                                # (ENTRIES_LEFT_OUT) or on this graph (CASE_AREA, MAX_NODES): the run asked
                                # nothing, so nothing is missing
        tags, n, why = shown(metas[g]), metas[g]["n"], ""
        at = [stopped[(s, g, x)] for s in mine for x in ("-", e) if (s, g, x) in stopped]
        if o in without:
            how, status = "not in the pack", "known"
        elif at:
            how, status = "stopped", "known" if "unknown" not in at else "unknown"
        elif f"{o}/{g}/{e}.csv" in too_large:
            how, status = "too large", "known"
        else:
            how = "silent" if (o, e) in wrote else "never"
            lines = [r for r in silent.get((o, e), []) if (NEVER in r["when"]) == (how == "never")] + silent.get((ANY, ANY), [])
            known = any(meets(r, tags | {NEVER}, n) for r in lines)
            said = [(s, x) for s, x in reasons.get((g, e, o), []) if s in mine]
            if said:
                how, why = "declined", said[0][1]
                known = all(listed(stops, s, x, tags, n, e, metas[g].get("ties", 0)) or known and x.startswith("refused: ") for s, x in said)
                if wrong := [x for _s, x in said if x in metas[g].get("untrue", ())]:
                    known, why = False, f"{wrong[0]} (not so of this network)"
            status = "known" if known else "unknown"
        out.append({"graph": g, "entry": e, "tool": o, "how": how, "status": status, "why": why})
    return out


class Judged:
    """What the judging of one graph adds to a run (judge_graph)."""

    def __init__(self):
        self.counts, self.sides, self.subspace = defaultdict(int), defaultdict(int), defaultdict(int)
        self.rows, self.quiet, self.wrote, self.states, self.spent, self.broken = [], [], set(), {}, {}, []


def judge_graph(g: str, gdir: Path, vdir: Path, manifest: dict, known: dict, law_alpha: float, named_laws: set,
                asked: set) -> Judged:
    """Every pair of sides of every entry on the graph, judged from its own files and nothing of another graph's: the
    graphs of a run may be judged in any order and in several processes."""
    out = Judged()
    began = time.perf_counter()
    SPENT.clear()
    meta = json.loads((gdir / g / "meta.json").read_text())
    tags = tags_of(meta)
    broken: list = []
    blocks: dict = {"broken": broken}
    files = Values(vdir, g)
    for entry, spec in manifest.items():
        files.next()
        memo: dict = {}
        try:
            if not spec.get("oracles") or not applies(spec, meta):
                continue
            st = side_states(spec, g, tags, vdir, entry, files)
        except Exception as e:                      # noqa: BLE001
            # no answer of the entry is known here, so no pair can be named: `broken` names the entry, and the night fails
            lost_to(broken, entry, "every pair", e)
            continue
        between, sub, named, rng, prove, cond = None, None, None, None, None, None
        try:
            spec = scaled.settled(spec, st, lambda: [w for _u, _v, w in graph_of(gdir / g, meta, blocks)[0]])  # noqa: B023
            if spec.get("between_components"):
                kind = spec["between_components"]
                if kind not in blocks:
                    blocks[kind] = between_of(spec, meta["n"], read_edges((gdir / g / "edges.csv").read_text()),
                                              meta["directed"])
                between = blocks[kind]
            raw = st
            if spec.get("uniqueness"):
                sub = free_of(gdir / g, meta, spec, blocks, st, g, tags)
                if sub is not None and spec["uniqueness"] == "eigenpairs":
                    st, sub = pairs_written(spec, st, sub, g, tags, named_fn(vdir, g, entry, st, files=files)), None
            other = other_vector(manifest, entry, g, tags, vdir, files) if sub is not None else None
            named = named_fn(vdir, g, entry, st, bounds_fn(gdir / g, meta, manifest, blocks), files)
            rng = range_fn(gdir / g, meta, entry, blocks)
            prove = prover(gdir / g, meta, spec.get("params"), blocks, st, spec.get("compare", "values"), entry, raw)
            cond = cond_of(gdir / g, meta, spec, blocks)
            unjudged = ""
        except Exception as e:                      # noqa: BLE001
            unjudged = lost_to(broken, entry, "every pair", e)
        if (g, entry) in asked:
            out.states[(g, entry)] = dict(st)
        for o, s in st.items():
            out.sides["values" if isinstance(s, list) else s] += 1
            if isinstance(s, list):
                out.wrote.add((o, entry))
            elif s == "notrun":
                out.quiet.append((g, entry, o))
        have = sorted(o for o, s in st.items() if isinstance(s, list))
        outcomes = {(a, b): ("differs", unjudged) for i, a in enumerate(have) for b in have[i + 1:]}
        for a, b in outcomes if not unjudged else ():
            oa = (spec["oracles"][a] or {})
            ob = (spec["oracles"][b] or {})
            try:
                if sub is not None:
                    outcomes[(a, b)] = subspace_pair(spec, oa, ob, st[a], st[b], g, tags, a, b, sub,
                                                     other, own_free(gdir / g, meta, spec, blocks, sub), prove, named)
                else:
                    outcomes[(a, b)] = pair_outcome(spec, oa, ob, st[a], st[b], g, tags, a, b, between,
                                                    cond, named,
                                                    LAW_ALPHA if (g, entry) in named_laws else law_alpha, rng, prove)
            except Exception as e:                  # noqa: BLE001
                outcomes[(a, b)] = "differs", lost_to(broken, entry, f"{a} / {b}", e)
        if sub is None and not unjudged:
            whole = {k: v for k, v in outcomes.items() if torn(outcomes, *k)}
            try:
                outcomes = {**judge_cell(spec, st, outcomes, g, tags, named, rng, prove, entry), **whole}
            except Exception as e:                  # noqa: BLE001
                outcomes = dict.fromkeys(outcomes, ("differs", lost_to(broken, entry, "every pair", e)))
        for (a, b), (oc, detail) in outcomes.items():
            gone = torn(outcomes, a, b)
            if oc == "differs" and not gone:
                try:
                    too_ill = not_judgeable(known, entry, (a, b), st, meta["n"], lambda: graph_of(gdir / g, meta, blocks),  # noqa: B023
                                            pair_tolerance(spec, spec["oracles"][a] or {}, spec["oracles"][b] or {}))
                except Exception as e:              # noqa: BLE001
                    too_ill, gone, detail = None, True, f"{lost_to(broken, entry, f'{a} / {b}', e)}; {detail}"[:400]
                if too_ill:
                    oc, detail = pmod.OTHER_UNJUDGED, f"{UNJUDGED}{too_ill['tool']}; {NO_BOUND}; {detail}"[:400]
            out.counts[oc] += 1
            if oc == "subspace":
                out.subspace[(g, entry)] += 1
            if detail == "conditioned":
                out.counts["agree under a conditioned bound"] += 1
            if oc in (*pmod.SAME, "bound", "subspace"):
                continue
            row = {"graph": g, "entry": entry, "a": a, "b": b, "outcome": oc, "detail": detail,
                   "status": "-", "class": "-", "group": "-"}
            if oc in (*pmod.AS_DECLARED, pmod.UNTESTED):
                try:
                    row["documented_by"] = [o for o in (a, b)
                                            if documented(spec["oracles"][o] or {}, g, tags)]
                    row["open"] = open_of(spec, row, g)
                except Exception as e:              # noqa: BLE001
                    # nobody knows whether it was let pass without a judgement: it is no pair that passed
                    oc, gone, detail = "differs", True, f"{lost_to(broken, entry, f'{a} / {b}', e)}; {detail}"[:400]
                    out.counts[row["outcome"]] -= 1
                    out.counts[oc] += 1
                    row["outcome"] = oc
            if oc == "differs":
                def size(x, y):
                    ox, oy = spec["oracles"][x] or {}, spec["oracles"][y] or {}
                    return within_fn((x, y), st[x], st[y], spec.get("compare", "values"),  # noqa: B023
                                     bool(ox.get("partial")), bool(oy.get("partial")), between,  # noqa: B023
                                     top_weight(gdir / g, meta, blocks), meta["n"],  # noqa: B023
                                     lambda: graph_of(gdir / g, meta, blocks), pair_tolerance(spec, ox, oy),  # noqa: B023
                                     equals_fn(named_fn(vdir, g, entry, st, files=files), spec), memo, blocks,  # noqa: B023
                                     cond(ox, oy) if cond and spec.get("compare", "values") == "values" else None)  # noqa: B023
                status, recs = "unknown", []
                if not gone:
                    try:
                        status, recs = resolve(known, entry, a, b, outcomes, st, tags, size(a, b), size)
                        for k in (k for k in beside_others(detail, outcomes) if status == "unknown" and not torn(outcomes, *k)):
                            status, recs = resolve(known, entry, *k, outcomes, st, tags, size(*k), size)
                            if status == "in part":     # said of the other pair alone
                                status = "unknown"
                            if status != "unknown":
                                break
                        if status == "in part":
                            # no difference that is explained and none that is not: the rows say too little of the divisions
                            left = [by_rows_alone(r, a, b, outcomes, [o for o, s in st.items() if isinstance(s, list)]) for r in recs]
                            row["open"] = [("unjudged", min(left, key=len))]
                            out.counts[oc] -= 1
                            oc = row["outcome"] = pmod.OTHER_UNJUDGED
                            out.counts[oc] += 1
                            status, recs, detail = "-", [], f"{UNJUDGED}{' and '.join(min(left, key=len))}; {ROWS_ALONE}; {detail}"[:400]
                        if status == "unknown":
                            lost = unread(known, entry, (a, b), named_fn(vdir, g, entry, st, files=files))
                            if lost:
                                detail = f"{detail}; no value here of {', '.join(lost)}, which a known key compares with"
                    except Exception as e:          # noqa: BLE001
                        (status, recs), detail = ("unknown", []), f"{lost_to(broken, entry, f'{a} / {b}', e)}; {detail}"[:400]
                row["detail"] = detail
                row["status"] = status
                row["class"] = ",".join(sorted({r["class"] for r in recs})) or "-"
                row["group"] = ",".join(sorted({r["group"] for r in recs})) or "-"
                row["blamed"] = sorted({r["tool"] for r in recs})
            out.rows.append(row)
    out.broken = sorted({(g, *x) for x in broken})
    out.spent = {**SPENT, f"graph {g}": time.perf_counter() - began}
    return out


def judge_graphs(graphs: list[str], gdir: Path, jobs: int, *args):
    """judge_graph of each graph, in the order given, by `jobs` processes (one where the platform cannot fork). The
    largest graphs are begun first, so that none of them is waited for alone at the end."""
    global _shared
    if jobs <= 1 or len(graphs) < 2 or "fork" not in multiprocessing.get_all_start_methods():
        for g in graphs:
            yield judge_graph(g, gdir, *args)
        return
    _shared = (gdir, *args)             # what a fork finds in its memory need not be sent to it
    try:
        with ProcessPoolExecutor(min(jobs, len(graphs)), mp_context=multiprocessing.get_context("fork")) as pool:
            begun = {g: pool.submit(_judge_shared, g)
                     for g in sorted(graphs, key=lambda g: (-(gdir / g / "edges.csv").stat().st_size, g))}
            try:
                for g in graphs:
                    yield begun.pop(g).result()
            except BaseException:
                pool.shutdown(wait=False, cancel_futures=True)      # an error is told now, not after the other graphs
                raise
    finally:
        _shared = None


_shared: tuple | None = None


def _judge_shared(g: str) -> Judged:
    return judge_graph(g, *_shared)


def triage(root: Path, manifest: dict, known: dict, silences=None, ran: dict | None = None,
           too_large=(), areas: dict | None = None, jobs: int = 1, spent: dict | None = None,
           may_open: list | None = None, without=()) -> dict:
    """`ran` ({script: its errors and timeouts}, scripts.json of the pack), `too_large` and `areas` ({entry: its
    manifest file}) are what the silence of a tool is judged by; without `ran` it is not judged. `jobs`: the number of processes, which changes no result.
    `spent`: a dict that receives the seconds taken by each graph, cause and bound. `may_open`: the pairs that may pass
    unjudged (load_open). `without`: the tools that the pack is said not to hold; a pair that one of them would judge is
    counted apart (judges_away). `missing` in the result: the tools it does not hold and that are not named there;
    `not_missing`: those named that it holds."""
    gdir, vdir = root / "graphs", root / "values"
    said, gone = frozenset(without), not_in(manifest, vdir)
    without = said & gone
    graphs = sorted(p.name for p in gdir.iterdir() if (p / "meta.json").exists())
    # The laws of a run are one family: each pair is tested at LAW_ALPHA over the number of
    # seed-sample pairs (Bonferroni; Holm within a pair), so the run raises a false alarm on a
    # law with probability at most LAW_ALPHA, however many graphs it draws (fuzz.md, Seed samples).
    # A saved case names its graph and entry before the run, so that pair is a hypothesis of its own
    # and is tested at LAW_ALPHA, whatever else the run draws.
    law_alpha = LAW_ALPHA / max(1, law_pairs(graphs, gdir, vdir, manifest))
    named_laws = saved_laws(graphs)
    counts: dict[str, int] = defaultdict(int)
    sides: dict[str, int] = defaultdict(int)
    keys: dict[tuple[str, str, str], dict] = {}
    rows: list[dict] = []
    per_graph: dict[str, list[dict]] = defaultdict(list)
    states: dict[tuple[str, str], dict] = {}
    asked = asked_of(graphs, manifest)      # every value of every case graph took over 5 GB (run 51696132126)
    subspace: dict[tuple[str, str], int] = defaultdict(int)
    metas: dict[str, dict] = {}
    quiet, wrote, broken = [], defaultdict(set), []
    words, here, stopped = words_of(ran or {}), set(tool_versions(vdir)), {}
    for g in graphs:
        metas[g] = json.loads((gdir / g / "meta.json").read_text())
        with (gdir / g / "edges.csv").open() as f:
            metas[g]["ties"] = sum(1 for x in f if x.strip()) - 1
        if silences and ran is not None:
            metas[g]["met"] = conditions_met(silences, gdir / g, metas[g])
            metas[g]["untrue"] = untrue(words.get(g, set()), gdir / g, metas[g])
    if silences and ran is not None:
        stopped = {(r["script"], r["graph"], r["entry"]): (r["output"], r["status"]) for r in stop_rows(ran, metas, silences[0])}
    for g, j in zip(graphs, judge_graphs(graphs, gdir, jobs, vdir, manifest, known, law_alpha, named_laws, asked)):
        tags = tags_of(metas[g])
        for total, part in ((counts, j.counts), (sides, j.sides), (subspace, j.subspace), *([(spent, j.spent)] if spent is not None else [])):
            for k, v in part.items():
                total[k] = total.get(k, 0) + v
        quiet += j.quiet
        for cell in j.wrote:
            wrote[cell].add(g)
        broken += j.broken
        states.update(j.states)
        rows += j.rows
        per_graph[g] += j.rows
        for row in j.rows:
            if without and row.get("open"):
                row["away"] = judges_away(manifest[row["entry"]], row, g, tags, without)
            if stopped and row.get("open"):
                row["ended"] = readings_ended(manifest[row["entry"]], row, vdir, ran, stopped, areas or {}, here, frozenset(too_large))
            if row["outcome"] == "differs":
                entry, a, b, status, detail = (row[k] for k in ("entry", "a", "b", "status", "detail"))
                k = keys.setdefault((entry, a, b), {"entry": entry, "a": a, "b": b, "count": 0, "status": {},
                                                    "_seen": {}})
                k["count"] += 1
                k["status"][status] = k["status"].get(status, 0) + 1
                seen = k["_seen"].setdefault(status, {"graphs": [], "detail": detail, "class": row["class"],
                                                      "group": row["group"], "tags": sorted(tags - {"small"})})
                if len(seen["graphs"]) < 5:
                    seen["graphs"].append(g)
                seen["tags"] = sorted(set(seen["tags"]) & tags)
    for k in keys.values():
        st = k["status"]
        k["key_status"] = "changed" if st.get("changed") else ("unknown" if st.get("unknown") else "known")
        # the graphs, tags and detail of a line are those of the rows that give the key its status, not of rows
        # a known key explains
        k.update(k.pop("_seen")[k["key_status"]])
    quiet_ones = silence(quiet, wrote, metas, silences or ([], {}), ran, areas or {}, set(too_large), here, without)
    said_so: dict = {}
    for r in quiet_ones["silent_rows"]:
        if r["how"] == "declined" and r["status"] == "known":
            said_so.setdefault((r["graph"], r["entry"]), {})[r["tool"]] = r["why"]
    return {"graphs": len(graphs), "without": sorted(without), "missing": sorted(gone - said), "not_missing": sorted(said - gone), "pairs": dict(sorted(counts.items())), "sides": dict(sorted(sides.items())),
            "keys": sorted(keys.values(), key=lambda k: (k["entry"], k["a"], k["b"])),
            "broken": [dict(zip(("graph", "entry", "side", "cause", "error"), x)) for x in broken],
            "rows": rows, "open": open_pairs(rows, may_open or [], {g: m["n"] for g, m in metas.items()},
                                               {g: m.get("ties", 0) for g, m in metas.items()}), "cases": check_cases(graphs, per_graph, known, states, subspace, tool_versions(vdir),
                                                lambda e, g, want: tolerance(scaled.settled(manifest[e], {"definition": want}, lambda: [
                                                    w for *_uv, w in graph_of(gdir / g, metas[g], {})[0]]), {}), said_so)
            + check_witnesses(graphs, per_graph, manifest, states),
            **quiet_ones}


def silence(quiet, wrote, metas, silences, ran, areas, too_large, here, without=frozenset()) -> dict:
    """The rows of `stop_rows` and `silence_rows`, and `silences`: their counts per (entry, tool, how) and per
    script and last line of its output, unknown ones with up to five graphs."""
    if ran is None:
        return {"silent_rows": [], "stops": [], "silences": [], "wide": []}
    stops, silent = silences
    srows = stop_rows(ran, metas, stops)
    stopped = {(r["script"], r["graph"], r["entry"]): r["status"] for r in srows}
    qrows = silence_rows(quiet, wrote, metas, silences, stopped, ran, areas, too_large, here, without)
    keys: dict[tuple, dict] = {}
    for r in qrows:
        k = keys.setdefault((r["entry"], r["tool"], r["how"], r["status"]),
                            {"entry": r["entry"], "tool": r["tool"], "how": r["how"], "status": r["status"],
                             "count": 0, "graphs": []})
        k["count"] += 1
        if len(k["graphs"]) < 5:
            k["graphs"].append(r["graph"])
        if r["why"] and r["why"] not in k.setdefault("why", []) and len(k["why"]) < 5:
            k["why"].append(r["why"])
    return {"silent_rows": qrows, "stops": srows, "silences": [keys[k] for k in sorted(keys)],
            "wide": wide_lines(stops, silent, wrote, metas, ran, areas, here)}


def speaks_of(r: dict, tool: str, entry: str, ran: dict) -> bool:
    """Whether a line of stops.tsv can mean this tool of the script: not where its words were given in the run for the entry and another
    tool of the script alone (sna's refusal of a matrix of one row, beside igraph's answer)."""
    said = {d.get("oracle") for d in ran.get(r["script"], {}).get("declined", []) if d.get("entry") == entry and r["output"].search(d["tail"])}
    return not said or tool in said


def wide_lines(stops: list[dict], silent: dict, wrote: dict, metas: dict, ran: dict, areas: dict, here: set) -> list[dict]:
    """The lines that say more than is so: the tool gives a value for the entry on a network of the run that meets the condition under
    which it is said to give none. Such a line would excuse a value that is lost there. `wrote`: {(tool, entry): the networks it
    answers on}. A line speaks of the network without nodes only where it names it (null_graph). A line of
    stops.tsv is asked where it names its entries and is no limit of time; one marked `sometimes` says itself that the tool
    answers on some of them."""
    asked = [("silent.tsv", o, e, r) for (o, e), rows in silent.items() for r in rows]
    asked += [("stops.tsv", o, e, r) for r in stops for e in sorted(r["of"]) for o in {o for o, x in wrote if x == e}
              if r["script"] in scripts_of(o, areas.get(e), ran, here) and speaks_of(r, o, e, ran)]
    out = []
    for name, o, e, r in asked:
        on = sorted(g for g in wrote.get((o, e), ()) if (metas[g]["n"] or "null_graph" in r["when"]) and meets(r, shown(metas[g]) | {NEVER}, metas[g]["n"])
                    and metas[g].get("ties", 0) >= r.get("ties", 0)) if not r["sometimes"] else []
        if on:
            out.append({"list": name, "tool": o, "entry": e, "when": sorted(r["when"]), "min_n": r["min_n"], "count": len(on), "graphs": on[:5]})
    return sorted(out, key=lambda x: (x["list"], x["tool"], x["entry"], x["when"]))


def free_of(gpath: Path, meta: dict, spec: dict, cache: dict, st: dict, graph: str, tags):
    """compare.subspace_of of the graph, computed once per graph and reading of it, for an entry that
    declares `uniqueness`. The divisions of `leading_eigen` cost an eigensolve each and those of
    `girvan_newman` a run: they are asked for only where two sides differ as the entry compares them."""
    prm = spec.get("params") or {}
    if spec["uniqueness"] in ("leading_eigen", "eigenvector", "eigenpairs", "girvan_newman"):
        have = sorted(o for o, s in st.items() if isinstance(s, list))
        if all(pair_outcome(spec, spec["oracles"][a] or {}, spec["oracles"][b] or {}, st[a], st[b], graph, tags,
                            a, b)[0] == "agree" for i, a in enumerate(have) for b in have[i + 1:]):
            return None
        kind = ("uniqueness", spec["uniqueness"], json.dumps(prm, sort_keys=True))
    else:
        kind = ("uniqueness", spec["uniqueness"], prm.get("loops", "twice"))
    if kind not in cache:
        rows = weighted_edges((gpath / "edges.csv").read_text())
        cache[kind] = timed(f"uniqueness {spec['uniqueness']}", subspace_of, spec, meta["n"], [(a, b) for a, b, _w in rows], meta["directed"],
                                  weights=[w for _a, _b, w in rows])
    return cache[kind]


def pairs_written(spec, st: dict, slots, graph: str = "", tags=(), named=None) -> dict:
    """The sides' values with NA, as the definition writes it, for each vector that lies in the space of an eigenvalue
    proved to be repeated (runner/eigen_space.py `written`); the pairs are then compared as any others. A side keeps its
    own values where they are the output that its declared difference names (`same_as`, by `named`): it reads another
    network, on which the eigenvalue may be there once (0 of the complete network of 10 nodes with loops at two, 7 times
    0 with the edges that make parallel ones of it)."""
    def as_it_reads(o: str, v: list) -> bool:
        block = spec["oracles"][o] or {}
        if named is None or "expect" not in block or not documented(block, graph, tags):
            return False
        wants = [named(n) for n in dmod.same_as(dmod.forms_on(block["expect"], graph))]
        rel, abs_ = tolerance(spec, block)
        return any(isinstance(w, list) and compare(v, w, spec.get("compare", "values"), rel, abs_, False, False, (o, o))[0]
                   for w in wants)
    out = {}
    for o, v in st.items():
        out[o] = v
        if isinstance(v, list) and not as_it_reads(o, v):
            got, proved, _why = eigen_space.written(slots, v, *tolerance(spec, spec["oracles"][o] or {}))
            if proved:
                out[o] = got
    return out


def own_free(gpath: Path, meta: dict, spec: dict, cache: dict, sub):
    """own(block): `sub`, the entry's freedom on the graph (free_of), or for an oracle whose `convention` keeps
    one of the parallel edges (`parallel: once`), or reads loops in another way than the entry, the leading subspace of
    the graph read so: its vector is an answer there, and none of the graph as the entry has it. Computed once per graph
    and rule."""
    def own(block):
        conv = (block or {}).get("convention") or {}
        params = dict(spec.get("params") or {}, **conv)
        loops = params.get("loops", "twice")
        many = conv.get("parallel", "each") == "each"
        if spec["uniqueness"] != "hits" or many and loops == (spec.get("params") or {}).get("loops", "twice"):
            return sub
        kind = ("uniqueness", "hits", loops, "parallel each" if many else "parallel once")
        if kind not in cache:
            rows = weighted_edges((gpath / "edges.csv").read_text())
            cache[kind] = hits_spectrum.spectrum_of(meta["n"], meta["directed"], [(a, b) for a, b, _w in rows], params,
                                                    [w for _a, _b, w in rows])
        return cache[kind]
    return own


def cond_of(gpath: Path, meta: dict, spec: dict, cache: dict):
    """None for an entry without `conditioned`, else a function giving compare.conditioned_of of the
    graph, computed once per graph, kind, parameters and the sides' power_tol, power_step and distance_offset (only when a pair
    differs under the tolerance)."""
    if not spec.get("conditioned"):
        return None

    def cond(oa=None, ob=None):
        tols = tuple(f(o) for f in (power_tol_of, power_step_of, offset_of) for o in (oa, ob))
        k = ("conditioned", spec["conditioned"], json.dumps(spec.get("params") or {}, sort_keys=True), tols)
        if k not in cache:
            cache[k] = timed(f"conditioned {spec['conditioned']}", conditioned_of, spec, meta["n"],
                             (gpath / "edges.csv").read_text(), meta["directed"], (oa, ob))
        return cache[k]
    return cond


def graph_of(gpath: Path, meta: dict, cache: dict) -> tuple[list, bool]:
    """(edges with their weights, 1 without; whether directed) of a graph, for a key's cause."""
    if "graph" not in cache:
        text = (gpath / "edges.csv").read_text()
        cache["graph"] = (weighted_edges(text) if meta["weighted"] else [(u, v, 1.0) for u, v in read_edges(text)])
    return cache["graph"], meta["directed"]


def range_fn(gpath: Path, meta: dict, entry: str, cache: dict):
    """A function giving the (low, high) of the entry's measure on the graph (runner/ranges.py)."""
    return lambda: ranges.of(entry, meta["n"], [w for *_e, w in graph_of(gpath, meta, cache)[0]])


def pair_tolerance(spec, oa, ob) -> tuple[float, float]:
    """(rel, abs) of a pair: twice the looser of the two sides' tolerances. A side that declares a
    `precision` is exact to it and counts with that alone (agreement.pair_tol): the tolerance of its
    row allows for the draws of a candidate."""
    (ra, aa), (rb, ab) = tolerance(spec, oa), tolerance(spec, ob)
    pa, pb = oa.get("precision"), ob.get("precision")
    if pa or pb:
        ra, aa = (float(pa["rel"]), float(pa["abs"])) if pa else (ra, aa)
        rb, ab = (float(pb["rel"]), float(pb["abs"])) if pb else (rb, ab)
        return ra + rb, aa + ab
    return 2 * max(ra, rb), 2 * max(aa, ab)


def top_weight(gpath: Path, meta: dict, cache: dict) -> float:
    """The largest |weight| of the graph, at least 1."""
    if "top" not in cache:
        ws = weighted_edges((gpath / "edges.csv").read_text()) if meta["weighted"] else []
        cache["top"] = max([1.0, *(abs(w) for *_e, w in ws)])
    return cache["top"]


def equals_fn(named, spec: dict):
    """equals(key, values): whether the tool's `values` are the output the key's `same_as` names, at the
    entry's own tolerance (`named(name)`: the values of another oracle on the graph)."""
    tol = {k: float(v) for k, v in (spec.get("tolerance") or {}).items()}

    def equals(r: dict, values) -> bool:
        want = named(r["same_as"])
        return isinstance(values, list) and want is not None and compare(
            values, want, spec.get("compare", "values"), tol.get("rel", 0.0), tol.get("abs", 0.0))[0]
    equals.named = named
    return equals


def unread(known: dict, entry: str, pair, named) -> list[str]:
    """The outputs that known keys of the pair name in `same_as` or `reading` and that have no value on the graph (the script that
    writes them was stopped, say): such a key explains nothing there, whatever the tools gave."""
    return sorted({r[k] for side in (*pair, ANY) for r in known.get((entry, side), []) for k in ("same_as", "reading")
                   if r.get(k) and named(r[k]) is None})


def left_out(tool, other, mode: str) -> bool:
    """Whether the tool's rows (sets in mode `sets`) are all rows of the other side, as often at most."""
    base = "values" if mode in BOUNDS else mode
    mine, theirs = (Counter(v if isinstance(v, tuple) else (v,) for v in canonical(uniform(x, base), base))
                    for x in (tool, other))
    return mode != "partition" and mine < theirs


def within_fn(names, va, vb, mode, pa=False, pb=False, between=None, top=1.0, n=0, graph=None, tol=(0.0, 0.0),
              equals=None, memo=None, bounds=None, leaves=None):
    """fits(key): whether the values of the sides `names` are ones the key explains: they differ by no more
    than its `within`, both lie in the measure's range (a blamed one outside it only under `outside`), the
    side it does not blame gives its `other`, and its `cause` holds on the graph. `graph`: a function giving
    (the edges with their weights, whether directed), without which no key with a cause fits; `tol`: the
    pair's (rel, abs) tolerance; `equals`: equals_fn, without which no key with a `same_as` fits. `memo`: a dict
    kept for the entry on this graph, in which a cause already judged on the same two lists is looked up, and `bounds` one
    kept for the graph, for the `derived` sizes. `leaves`: the conditioned bound of each element for the pair, where the
    entry has one: a `derived` size is what the blamed tool's defect adds to it. `fits.held(key)`, after fits(key): the causes
    that hold, without a rule other_is_* that a documented reading of the other side stood in for: that side has no right answer."""
    memo, bounds = {} if memo is None else memo, {} if bounds is None else bounds
    sizes: dict[tuple[float, bool], dict] = {}
    read: dict[int, list] = {}      # by key: its causes other_is_* that did not hold, the other side having its own documented reading

    def bound(name: str) -> float:
        if graph and ("derived", name) not in bounds:
            bounds["derived", name] = timed(f"bound {name}", cmod.derived, name, n, *graph())
        return bounds["derived", name] if graph else 0.0

    def judged(rows) -> list:
        """The numbers of a side but for those between two components that lie within their own bound of 0 (`between`): there a
        rounding below 0 stands for the 0, on either side."""
        if between is None or mode != "values" or len(rows) != len(between[0]):
            return flat(rows)
        part, room = between
        return [x for i, row in enumerate(rows) for j, x in enumerate(row if isinstance(row, tuple) else (row,))
                if not (j < len(part) and part[i] != part[j] and near_zero(x, room))]

    def reasons(r: dict) -> bool:
        i = 0 if r["tool"] == ANY else names.index(r["tool"])
        t, o = (va, vb) if i == 0 else (vb, va)
        rng, size = ranges.live().get(r["entry"]), None
        if rng is not None and graph is not None:
            size = ranges.size_of(n, [w for *_e, w in graph()[0]])
        held = (() if r["tool"] == ANY else (o,)) if r.get("outside") else (t, o)
        if any(ranges.outside(rng, judged(v), size) for v in held):
            return False
        if r.get("other") is not None and not all_of(r["other"], o):
            return False
        if r.get("same_as") is not None and (equals is None or not timed(f"reading {r['same_as']}", equals, r, t)):
            return False
        if not cause_names(r):
            return True
        if graph is None:
            return False
        edges, directed = graph()
        room = 0.0 if r["tool"] == ANY else other_room(r, names[1 - i], bound)

        def held_by(c):
            k = (c, id(t), id(o), tol, room)
            if k not in memo:
                memo[k] = timed(f"cause {c}", cmod.holds, c, n, edges, directed, t, o, *tol, room), t, o   # no id is reused
            return memo[k][0]

        def reading_of_its_own():       # the other side is a tool with the same defect, and gives what its own key says
            return equals is not None and any(equals(x, o) for x in r.get("others", {}).get(names[1 - i], ()))
        for c in cause_names(r):
            if not held_by(c):
                if not (c.startswith("other_is_") and reading_of_its_own()):
                    return False
                read.setdefault(id(r), []).append(c)
        return True

    def near_reading(r: dict) -> bool:
        want = equals.named(r["reading"]) if equals is not None else None
        if not isinstance(want, list) or graph is None:
            return False
        d = difference((va, vb)[names.index(r["tool"])], want, mode, pa, pb, between, 0.0, leaves)
        room = bound(r["within"]["derived"])
        if d["shape"] or any(d["nonfinite"]) and not (room == float("inf") and r["within"].get("nonfinite") == "tool"
                                                     and not d["nonfinite"][1]):
            return False
        return d["excess"] <= room

    def fits(r: dict) -> bool:
        w = r["within"]
        if r.get("reading"):
            return timed(f"reading {r['reading']}", near_reading, r)
        if w.get("fewer"):
            return r["tool"] != ANY and left_out(*((va, vb) if names.index(r["tool"]) == 0 else (vb, va)), mode)
        # a key of missing numbers alone names no size: beside them the numbers agree as any two values must
        bare = "derived" not in w and not any(k in w for k in SIZES)
        rel = tol[0] if bare or "derived" in w else float(w.get("rel", 0))
        if w.get("labels"):
            return not any(difference(va, vb, mode, pa, pb)["nonfinite"])
        kind = rel, "derived" in w
        if kind not in sizes:
            sizes[kind] = difference(va, vb, mode, pa, pb, between, rel, leaves if "derived" in w else None)
        d = sizes[kind]
        if d["shape"]:
            return bool(w.get("shape"))
        blamed = None if r["tool"] == ANY else names.index(r["tool"])
        room = bound(w["derived"]) if "derived" in w else None
        if room is not None:
            if any(d["nonfinite"]) and room < float("inf"):
                return False        # rounding leaves every ratio a number there
        for i, odd in enumerate(d["nonfinite"]):
            side = "any" if blamed is None else "tool" if i == blamed else "other"
            if odd and w.get("nonfinite") not in ("any", side):
                return False
        if room is not None:
            if blamed is None:      # each side but the definition may lie that far
                return d["excess"] <= (room if w["derived"] in cmod.APART else sum(other_room(r, x, bound) for x in names)) + tol[1]
            return d["excess"] <= room + other_room(r, names[1 - blamed], bound) + tol[1]
        if isinstance(w.get("abs"), list):
            return len(d["columns"]) == len(w["abs"]) and all(x <= y for x, y in zip(d["columns"], w["abs"]))
        peak = min(d["peak"]) if blamed is None else d["peak"][1 - blamed]
        unit = top if w.get("weighted") else 1.0
        flat = sum(float(w.get(k, 0)) * n ** p for p, k in enumerate(("abs", "nodes", "pairs", "cubes")))
        return d["excess"] <= (tol[1] if bare else flat * unit + float(w.get("peak", 0)) * peak)

    def both(r: dict) -> bool:
        read.pop(id(r), None)
        return fits(r) and reasons(r)
    both.held = lambda r: [c for c in cause_names(r) if c not in read.get(id(r), ())]
    return both


def one_library(a: str, b: str) -> bool:
    return any({a, b} <= lib for lib in SAME_LIBRARY)


def by_rows_alone(r: dict, a: str, b: str, outcomes: dict, witnesses: list[str]) -> list[str]:
    """The sides of the pair that a key with a rule of rows (causes.ROWS) leaves unjudged: of a key of one tool the other side; of a
    key of any side each whose value no library agrees with outright that is not of either side's. NetworkX's one iteration bears out
    no sample of stable divisions, and its own needs nobody where the rule makes it seed by seed."""
    if r["tool"] != ANY:
        return [b if r["tool"] == a else a]
    asked = [w for w in witnesses if w not in (a, b, cmod.ONE_ITERATION) and not one_library(w, a) and not one_library(w, b)]
    made = {cmod.ONE_ITERATION} if "one_iteration_among_stable" in cause_names(r) else set()
    return [s for s in (a, b) if s not in made
            and not any(outcomes.get(tuple(sorted((w, s))), ("",))[0] in (*pmod.SAME, "subspace") for w in asked)]


def blame(r: dict, other: str, outcomes: dict, witnesses: list[str], alike=lambda x, y: False, held=None) -> str:
    """Whether a third side bears out that the key's tool is at fault on this pair and not `other`:
    `borne out`, `contradicted` or `open` (the module docstring). `alike(x, y)`: whether a key that names no
    side, but these two, explains their difference. `held`: the causes that hold there (within_fn), all where not said.
    A key of any side with a rule of rows is not for this function (by_rows_alone)."""
    t, held = r["tool"], cause_names(r) if held is None else held
    if t == ANY or other == DEFINITION:
        return "borne out"
    if DEFINITION in witnesses and t != DEFINITION:
        asked = [DEFINITION]
    else:
        asked = [w for w in witnesses if w not in (t, other) and not one_library(w, t) and not one_library(w, other)]

    def found(x, y):
        return outcomes.get(tuple(sorted((x, y))), ("",))[0]

    asked = [w for w in asked if not torn(outcomes, w, t) and not torn(outcomes, w, other)]      # no witness
    right = (*pmod.SAME, "subspace")

    def vote(w):
        """(agrees with the tool, agrees with the other). Two answers of one leading singular subspace are both right."""
        for x, y, turn in ((t, other, 1), (other, t, -1)):
            if found(w, y) in right and found(w, x) == "differs":
                # the same value as one side and not the other's, whatever a key says of that difference
                return (False, True)[::turn]
        return tuple(found(w, x) in right or found(w, x) == "differs" and alike(*sorted((w, x))) for x in (t, other))
    votes = {vote(w) for w in asked}
    if (True, False) in votes:
        # a tool with the fault of t is no witness against a right answer, which a cause of the key found in `other`
        return "borne out" if asked != [DEFINITION] and cmod.computes_other(held) else "contradicted"
    if (False, True) in votes or (asked == [DEFINITION] and t != DEFINITION and (True, True) not in votes):
        return "borne out"
    return "borne out" if other in r.get("alone", ()) or cmod.computes_other(held) else "open"


def resolve(known, entry, a, b, outcomes, st, tags=frozenset(), fits=None, fits_of=None) -> tuple[str, list[dict]]:
    """(status, the known keys that explain the pair) for a disagreement. `fits(key)` says
    whether the pair's values lie within the key's `within`; `fits_of(x, y)` is that function for another pair.
    `in part`, where the keys that fit hold a side by the rows of its sample alone and no third side bears it out."""
    def alike(x, y):
        return fits_of is not None and any(
            {x, y} <= set(r.get("against", ())) and not cmod.held_by_rows(cause_names(r)) and not ("when" in r and not set(r["when"]) & set(tags)) and fits_of(x, y)(r)
            for r in known.get((entry, ANY), []))
    recs = []
    for side, other in ((a, b), (b, a), (ANY, None)):
        for r in known.get((entry, side), []):
            against = r.get("against")
            if r in recs or "when" in r and not set(r["when"]) & set(tags):
                continue
            if fits is None or not fits(r):
                continue
            if not gives(r, st.get(side)):
                continue
            if against is None or ({a, b} <= set(against) if side == ANY else other in against):
                recs.append(r)
    witnesses = [o for o, s in st.items() if isinstance(s, list)]

    def stands(r):
        if r["tool"] == ANY and cmod.held_by_rows(cause_names(r)):
            return "open" if by_rows_alone(r, a, b, outcomes, witnesses) else "borne out"
        return blame(r, b if r["tool"] == a else a, outcomes, witnesses, alike, fits.held(r) if hasattr(fits, "held") else None)
    said = [(r, stands(r)) for r in recs]
    standing = [r for r, how in said if how == "borne out"]
    if standing:
        return "known", standing
    if said and all(how == "contradicted" for _r, how in said):
        return "changed", recs
    both = each_known(known, entry, a, b, outcomes, st, tags, fits_of)
    if both:
        return "known", both
    rows = [r for r, how in said if how == "open" and cmod.held_by_rows(cause_names(r))]
    return ("in part", rows) if rows else ("unknown", [])


def not_judgeable(known: dict, entry: str, pair, st: dict, n: int, graph, tol) -> dict | None:
    """The known key whose rule `unjudged` says that the network leaves the value of the tool it blames no bound: any
    answer of a correct method, right or far off, would look like this one, so the pair neither agrees nor is explained."""
    for tool, other in (pair, pair[::-1]):
        for r in known.get((entry, tool), []):
            if r.get("unjudged") and other in r.get("against", [other]) and timed(
                    f"cause {r['unjudged']}", cmod.holds, r["unjudged"], n, *graph(), st[tool], st[other], *tol):
                return r
    return None


def each_known(known, entry, a, b, outcomes, st, tags, fits_of) -> list[dict]:
    """The keys of two tools that are each off the definition for a reason of their own (one lost digits, the other gives a
    loop current): the two then differ by both reasons, which no key of one of them covers. Each side is judged against the
    definition, by keys that blame the tool and compute the value (`cause`); [] where one side is not explained so."""
    if DEFINITION in (a, b) or fits_of is None or not isinstance(st.get(DEFINITION), list):
        return []
    out: list[dict] = []
    for x in (a, b):
        pair = tuple(sorted((DEFINITION, x)))
        if outcomes.get(pair, ("",))[0] != "differs" or torn(outcomes, *pair):
            return []
        status, recs = resolve(known, entry, *pair, outcomes, st, tags, fits_of(*pair), fits_of)
        recs = [r for r in recs if r["tool"] == x and cause_names(r)]
        if status != "known" or not recs:
            return []
        out += recs
    return out


def tool_versions(vdir: Path) -> dict[str, str]:
    """{oracle: the version line it wrote with the values}"""
    return {p.parent.name: p.read_text().strip() for p in sorted(vdir.glob("*/VERSION"))}


def excuses(known: dict, silences: tuple[list, dict], cases: Path) -> dict[str, int]:
    """How many keys, cases and silences excuse without a comparison (fuzz/known/pins.toml)."""
    specs = [load_case(p) for p in sorted(cases.glob("*/case.json"))]
    return {"unstable_cases": sum(1 for c in specs if c.get("unstable")),
            "not_runnable_cases": sum(1 for c in specs if c.get("not_runnable")),
            "open_cases": sum(1 for c in specs if c.get("open")),
            "alone_keys": sum(1 for ks in known.values() for k in ks if k.get("alone")),
            "open_silences": sum(1 for ls in silences[1].values() for r in ls if r["reason"].startswith("open:")),
            "sometimes_silences": sum(r["sometimes"] for ls in (silences[0], *silences[1].values()) for r in ls)}


def check_pins(found: dict[str, int], pins: dict[str, int]) -> list[str]:
    """What has risen over its pin, or fallen below it without the pin being lowered."""
    out = []
    for k in sorted(set(found) | set(pins)):
        n, pin = found.get(k), pins.get(k)
        if n is None or pin is None:
            out.append(f"{k}: counted {n}, pinned {pin}")
        elif n != pin:
            out.append(f"{k}: {n}, pinned {pin}: " + ("the pin may only fall" if n > pin else "lower the pin to it"))
    return out


def pin_problems(kdir: Path = KNOWN, cases: Path | None = None) -> list[str]:
    pins = tomllib.loads((kdir / "pins.toml").read_text())
    found = excuses(load_known(kdir), load_silences(kdir), cases or CASES)
    if "toothless_keys" in pins:        # keys listed as explaining a gross error (scripts/key_teeth.py)
        found["toothless_keys"] = len(table(kdir / "toothless.tsv", ("entry", "tool", "group", "reason")))
    if "loose_keys" in pins:            # keys listed as excusing another error where their defect is at work
        found["loose_keys"] = len(table(kdir / "loose.tsv", ("entry", "tool", "group", "plants", "reason")))
    if "open_pairs" in pins:            # pairs whose values may pass without a judgement of both
        found["open_pairs"] = len(load_open(kdir))
    return check_pins(found, pins)


def versions_moved(case: dict, versions: dict) -> str:
    """The tools of the case's `versions` that wrote with another version than the one it was measured with."""
    return ", ".join(f"{t} {versions.get(t, 'absent')!r}, measured with {v!r}"
                     for t, v in sorted(case.get("versions", {}).items()) if versions.get(t) != v)


def excused(case: dict, entry: str, sides: dict, rows: list[dict], versions: dict, tol) -> str | None:
    """The result of an unstable or not runnable case that did not reproduce, None when neither reason holds.
    `sides`: {oracle: its values, or why it has none}; `rows`: every disagreement of the entry on the graph; `tol(values)`: the bound beside the case's values."""
    others = {o: s for o, s in sides.items() if o != case["tool"]}
    if case.get("not_runnable") and isinstance(sides.get(case["tool"]), list) \
            and others and not any(isinstance(s, list) for s in others.values()):
        kind, why = "not runnable", case["not_runnable"]
        want = [tuple(map(float, x)) if isinstance(x, list) else float(x) for x in case["value"][entry]]
        ok, detail = compare(sides[case["tool"]], want, "values", *tol(want), False, False, (case["tool"], "the case"))
        if not ok:
            return f"not reproduced: {case['tool']} no longer gives the case's value: {detail}"
    elif case.get("unstable") and sides and all(isinstance(s, list) for s in sides.values()):
        kind, why = "unstable", case["unstable"]
        bad = [r for r in rows if r["status"] in ("unknown", "changed")]
        if bad:
            return "not reproduced: a disagreement the case's key does not explain: " + "; ".join(
                f"{r['a']}/{r['b']} {r['detail']}" for r in bad)[:300]
    else:
        return None
    moved = versions_moved(case, versions)
    if moved:
        return f"not reproduced: {kind} was measured with another version ({moved}): measure it again"
    return f"{kind}: {why}"


def load_case(path: Path) -> dict:
    """A case.json; ValueError when it excuses itself from the comparison without saying what it was measured with."""
    case = json.loads(path.read_text())
    entries = [case["entry"], *case.get("also", [])]
    if case.get("not_runnable") or case.get("unstable"):
        if not case.get("versions"):
            raise ValueError(f"{path.parent.name}: unstable or not runnable without `versions`")
    if case.get("settled") and any(case.get(k) for k in ("not_runnable", "unstable", "not_unique", "open")):
        raise ValueError(f"{path.parent.name}: a settled case has no other excuse")
    if case.get("not_runnable") and set(case.get("value", {})) != set(entries):
        raise ValueError(f"{path.parent.name}: not runnable without the `value` the tool gives on {entries}")
    return case


def settled(case: dict, rows: list[dict], sides: dict, said: dict | None = None) -> str:
    """The result of a case whose disagreement was removed at its cause (`settled` says how): the graph stays to
    hold that no two sides differ on it, two of them having values or every one of them being declared undefined, or the script of every one saying
    that it has no value for the reason that the case names (`declined`)."""
    if rows:
        return "not reproduced: settled, and the sides differ again: " + "; ".join(
            f"{r['a']}/{r['b']} {r['outcome']} {r.get('detail', '')}" for r in rows)[:300]
    if sum(isinstance(s, list) for s in sides.values()) >= 2:
        return "settled: " + case["settled"]
    if sides and all(s == "undefined" for s in sides.values()):
        return "settled (no value on any side): " + case["settled"]
    if case.get("declined") and sides and all(s == "notrun" and (said or {}).get(o, "").startswith("declined: " + case["declined"]) for o, s in sides.items()):
        return "settled (no value on any side): " + case["settled"]
    return "not reproduced: settled, and fewer than two sides ran"


def theirs(r: dict, tool: str) -> bool:
    """Whether a row is a difference that the other side's block declares and the tool's does not: it says nothing of the
    tool, nor of a case about it."""
    return r["outcome"] in pmod.AS_DECLARED and tool != ANY and bool(r.get("documented_by")) and tool not in r["documented_by"]


def check_cases(graphs, per_graph, known, states=None, subspace=None, versions=None, bound=None, said=None) -> list[dict]:
    """`said`: {(graph, entry): {side: why its script says it gave nothing}}, of known reasons only. `bound(entry, graph, values)`: the entry's (rel, abs) beside these values of the case (0 without it)."""
    out = []
    for g in graphs:
        if not g.startswith("case-"):
            continue
        cpath = CASES / g[len("case-"):] / "case.json"
        if not cpath.exists():
            continue
        base = load_case(cpath)
        for entry in [base["entry"]] + list(base.get("also", [])):
            case = dict(base, entry=entry)
            anyside = case["tool"] == ANY
            rows = [r for r in per_graph.get(g, []) if r["entry"] == case["entry"]
                    and (anyside or case["tool"] in (r["a"], r["b"]))]
            hit = [r for r in rows if r["outcome"] == "differs" and r["status"] == "known"
                   and case["tool"] in r.get("blamed", []) and case["class"] in r["class"].split(",")]
            # A key that the tool's manifest block also declares (scripts/known_bugs.py asks for
            # both) shows as documented: the tool still differs, and its own block says why.
            if not anyside:
                hit += [r for r in rows if r["outcome"] in pmod.AS_DECLARED
                        and case["tool"] in r.get("documented_by", [])]
            sides = (states or {}).get((g, case["entry"]), {})
            reason = settled(case, [r for r in per_graph.get(g, []) if r["entry"] == entry], sides, (said or {}).get((g, entry), {})) \
                if case.get("settled") else None if hit else excused(case, entry, sides, [r for r in per_graph.get(g, []) if r["entry"] == entry],
                                              versions or {}, lambda want, e=entry, g=g: bound(e, g, want) if bound else (0.0, 0.0))
            if reason is not None:
                res = reason
            elif hit:
                res = "reproduced"
            elif case.get("not_unique") and (subspace or {}).get((g, case["entry"]), 0) > 0 \
                    and all(theirs(r, case["tool"]) for r in rows):
                res = "not unique: " + case["not_unique"]
            elif case.get("open") and any(r["outcome"] == pmod.OTHER_UNJUDGED and ROWS_ALONE in r["detail"] for r in rows) \
                    and not any(r["status"] in ("unknown", "changed") for r in rows):
                res = "open: " + case["open"]
            elif rows:
                res = "not reproduced: " + "; ".join(sorted({f"{r['a']}/{r['b']} {r['outcome']} {r['status']}"
                                                             for r in rows}))
            else:
                res = "not reproduced: no disagreement of the tool (it agrees, or a side did not run)"
            if res.startswith("not reproduced") and sides:
                res += " [sides: " + ", ".join(f"{o} {'values' if isinstance(s, list) else s}"
                                                 for o, s in sorted(sides.items())) + "]"
            out.append({"case": g, "entry": case["entry"], "tool": case["tool"], "class": case["class"],
                        "group": case.get("group", "-"), "result": res,
                        "against": sorted({f"{r['a']}/{r['b']}" if anyside else r["b"] if r["a"] == case["tool"]
                                           else r["a"] for r in hit})})
    return out


def witnesses(manifest: dict) -> dict[str, list[tuple[str, str]]]:
    """{case name: [(entry, oracle)]}: the `witness` of each oracle block, a graph of fuzz/cases/
    on which the block's `differs_when` must show (scripts/declared.py: its tags differ on no
    fixture of the corpus)."""
    out: dict = defaultdict(list)
    for entry, spec in manifest.items():
        for o, block in (spec.get("oracles") or {}).items():
            for w in (block or {}).get("witness") or []:
                out[w].append((entry, o))
    return out


def asked_of(graphs, manifest: dict) -> set[tuple[str, str]]:
    """The (graph, entry) pairs whose values check_cases and check_witnesses read after the last graph."""
    wit, out = witnesses(manifest), set()
    for g in graphs:
        if not g.startswith("case-"):
            continue
        out |= {(g, entry) for entry, _o in wit.get(g[len("case-"):], [])}
        cpath = CASES / g[len("case-"):] / "case.json"
        if cpath.exists():
            case = load_case(cpath)
            out |= {(g, entry) for entry in [case["entry"], *case.get("also", [])]}
    return out


def check_witnesses(graphs, per_graph, manifest: dict, states=None) -> list[dict]:
    """One case line per witness of the manifest whose graph is in the run: reproduced when the
    oracle differs there from another side, documented by its own block (and as its `expect`
    declares, where it has one: pair_outcome)."""
    out = []
    wit = witnesses(manifest)
    for g in graphs:
        for entry, o in wit.get(g[len("case-"):], []) if g.startswith("case-") else []:
            rows = [r for r in per_graph.get(g, []) if r["entry"] == entry and o in (r["a"], r["b"])]
            hit = [r for r in rows if r["outcome"] in pmod.AS_DECLARED and o in r.get("documented_by", [])]
            sides = (states or {}).get((g, entry), {})
            if hit:
                res = "reproduced"
            else:
                res = ("not reproduced: the witness of a declared difference shows none: " + ("; ".join(sorted({
                    f"{r['a']}/{r['b']} {r['outcome']} {r['status']}" for r in rows})) or "the tool agrees, or did not run"))
                if sides:
                    res += " [sides: " + ", ".join(f"{k} {'values' if isinstance(s, list) else s}"
                                                   for k, s in sorted(sides.items())) + "]"
            out.append({"case": g, "entry": entry, "tool": o, "class": "witness", "group": "-", "result": res,
                        "against": sorted({r["b"] if r["a"] == o else r["a"] for r in hit})})
    return out


def passed(case: dict) -> bool:
    return case["result"] == "reproduced" or case["result"].startswith(("not runnable:", "unstable:", "not unique:", "open:", "settled"))


def areas_of(mdir: Path) -> dict[str, str]:
    """{entry: the manifest file it is in, without its suffix}"""
    return {k: p.stem for p in sorted(mdir.glob("*.yaml")) if p.stem != "presets"
            for k, v in (read_yaml(p) or {}).items() if isinstance(v, dict)}


def run_info(root: Path) -> tuple[dict | None, list[str]]:
    """(scripts.json, the values left out for their size) of an extracted pack; None without one."""
    if not (root / "scripts.json").exists():
        return None, []
    pack = root / "PACK.json"
    return (json.loads((root / "scripts.json").read_text()),
            json.loads(pack.read_text()).get("too_large", []) if pack.exists() else [])


def summary(res: dict) -> str:
    keys = res["keys"]
    by = defaultdict(int)
    for k in keys:
        by[k["key_status"]] += 1
    cases = res["cases"]
    ok = sum(1 for c in cases if c["result"] == "reproduced")
    just = sum(1 for c in cases if passed(c) and c["result"] != "reproduced")
    lines = [f"graphs {res['graphs']}; pairs " + ", ".join(f"{k} {v}" for k, v in res["pairs"].items()),
             "sides " + ", ".join(f"{k} {v}" for k, v in res["sides"].items()),
             f"disagreement keys: {len(keys)}: {by['known']} known, {by['unknown']} unknown, "
             f"{by['changed']} known but contradicted",
             f"known-key cases: {ok} of {len(cases)} reproduced, {just} not comparable between tools "
             f"for the reason the case gives"]
    for k in keys:
        if k["key_status"] != "known":
            lines.append(f"{k['key_status'].upper()} {k['entry']} | {k['a']} | {k['b']} x{k['status'][k['key_status']]} "
                         f"[{','.join(k['tags'] or [])}] {k['detail'][:140]} (e.g. {k['graphs'][0]})")
    by = defaultdict(int)
    for s in res["silences"]:
        by[(s["how"], s["status"])] += s["count"]
    lines.insert(3, "without a value and undeclared: " + (", ".join(f"{h} {n} ({st})" for (h, st), n in
                                                                    sorted(by.items())) or "none")
                 + f"; script stops {len(res['stops'])}")
    for r in res["stops"]:
        if r["status"] != "known":
            at = "" if r["entry"] == "-" else f" at {r['entry']}"
            lines.append(f"STOPPED {r['script']} on {r['graph']}{at}: {r['output'][-160:]}")
    for s in res["silences"]:
        if s["status"] != "known" and s["how"] != "stopped":
            lines.append(f"SILENT {s['entry']} | {s['tool']} x{s['count']} ({s['how']}; e.g. {s['graphs'][0]})"
                         + "".join(f" [{w}]" for w in s.get("why", [])[:2]))
    lines += [f"WIDE {w['list']}: {w['tool']} | {w['entry']} when {','.join(w['when']) or 'any'} from {w['min_n']} nodes: the tool answers on "
              f"{w['count']} such networks (e.g. {w['graphs'][0]}): narrow the line" for w in res.get("wide", [])]
    for c in cases:
        if c["result"] != "reproduced":
            lines.append(f"CASE {c['case']}: {c['result']}")
    lines += open_lines(res)
    lines += [f"BROKEN {b['entry']} | {b['side']} on {b['graph']}: {b['error']} [{b['cause']}]" for b in res.get("broken", [])]
    return "\n".join(lines)


OPEN_COLS = ("entry", "side", "against", "kind", "min_n", "reason")
OPEN_KINDS = ("words", "untested", "unjudged")
UNJUDGED = "nothing here judges the value of "
ROWS_ALONE = "each row of its sample is one that a stable division has, and no third library has the same law"
NO_BOUND = "the condition number of the network leaves it no bound"


def open_of(spec: dict, row: dict, graph: str) -> list[tuple[str, list[str]]]:
    """[(kind, sides)] of a pair that was let pass without a judgement of both values, [] of one that was not. `words`:
    those sides declare their difference in words alone; `untested`: what would test the difference those sides declare
    is not at hand; `unjudged`: nothing judges the value of that side."""
    by, oc, detail, out = row.get("documented_by", []), row["outcome"], row["detail"], []
    blocks = {o: spec["oracles"][o] or {} for o in by}
    if oc in pmod.AS_DECLARED and (WORDS in detail or UNREAD in detail):
        out.append(("words", [o for o, b in blocks.items() if "expect" not in b or graph in b.get("pending_on", [])] or by))
    if oc == pmod.UNTESTED:
        waits = [o for o, b in blocks.items() if any(n and n in detail for n in (*dmod.same_as(b.get("expect")),
                                                                                 dmod.property_of(b.get("expect"))))]
        out.append(("untested", waits or by))
    if oc == pmod.OTHER_UNJUDGED:
        out.append(("unjudged", [detail.removeprefix(UNJUDGED).split(";")[0]]))
    return out


def judges_away(spec: dict, row: dict, graph: str, tags, away) -> list[str]:
    """The tools not in the pack (`away`) that would have judged what this row leaves open: beside a value that nothing judges,
    each other tool that has a value there and declares no difference of its own; beside a difference that waits for a tool's
    value, that tool. A pair whose declaration is in words alone waits for nobody."""
    out: set = set()
    for kind, sides in row.get("open", ()):
        for s in sides:
            if kind == "unjudged":
                out |= {o for o, b in spec["oracles"].items() if o in away and not one_library(o, s)
                        and not undefined(b or {}, graph, tags) and not documented(b or {}, graph, tags)}
            elif kind == "untested":
                names = {n.split("*")[-1].strip().partition("/")[0] for n in dmod.same_as((spec["oracles"].get(s) or {}).get("expect"))}
                out |= names & set(away)
    return sorted(out)


def readings_ended(spec: dict, row: dict, vdir: Path, ran: dict, stopped: dict, areas: dict, here: set, too_large=frozenset()) -> list[str]:
    """The outputs of the definition that this row waits for, where all of them were lost to a time limit: each reading that the sides
    left open declare and that has no value on the network is of a script that ended there at its limit, by a line of stops.tsv
    (`stopped`, as in silence_rows). [] where one of them is not: the script ran to its end, or said why it writes none, or failed
    otherwise, or a tool's output is missing. So no pair is let pass where the definition ran, nor on a network where no script was
    expected to meet its limit."""
    g, lost = row["graph"], set()
    for kind, sides in row.get("open", ()):
        if kind not in ("untested", "unjudged"):
            return []
        for s in sides:
            waits = {n.split("*")[-1].strip() for n in dmod.same_as((spec["oracles"].get(s) or {}).get("expect"))}
            waits = {n for n in waits if not (vdir / n.partition("/")[0] / g / f"{n.partition('/')[2]}.csv").exists()}
            for n in waits:
                o, _, e = n.partition("/")
                by = scripts_of(o, areas.get(e), ran, here) if o == DEFINITION else []
                if len(by) != 1 or f"{o}/{g}/{e}.csv" in too_large or any((d["graph"], d["entry"], d["oracle"]) == (g, e, o)
                                                                       for d in ran[by[0]].get("declined", [])):
                    return []
                at = [stopped[k] for k in ((by[0], g, "-"), (by[0], g, e)) if k in stopped]
                if not at or any(out not in (TIME_LIMIT, OVER_BUDGET[-200:]) or status != "known" for out, status in at):
                    return []
            if not waits:
                return []
            lost |= waits
    return sorted(lost)


# Tools of the manifest that no pack holds: all their scripts are in LEFT_OUT of fuzz/run.py, with the reasons.
IN_NO_PACK = frozenset({"cpnet", "eon", "published", "rsiena"})


def not_in(manifest: dict, vdir: Path) -> frozenset:
    """The tools of the manifest that wrote neither a value nor their version in the pack, but for those that no pack holds."""
    there = {p.name for p in vdir.iterdir() if (p / "VERSION").exists() or any(p.glob("*/*.csv"))} if vdir.exists() else set()
    return frozenset(o for s in manifest.values() for o in s.get("oracles", {}) if "/" not in o) - there - IN_NO_PACK


def load_open(kdir: Path = KNOWN) -> list[dict]:
    """The lines of fuzz/known/open_pairs.tsv, where a value may pass unjudged: side `side` of `entry` (`*`: of any)
    beside `against` (`*`: any side), on graphs of at least `min_n` nodes, or `least-most`. Where the time goes with the edges
    the reason ends in `; or from N ties`: a graph of that many is open too, whatever its nodes, and no other small one is."""
    rows, seen = table(kdir / "open_pairs.tsv", OPEN_COLS), set()
    for r in rows:
        k = tuple(r[c] for c in OPEN_COLS[:4])
        if k in seen or r["kind"] not in OPEN_KINDS or not re.fullmatch(r"\d+(-\d+)?", r["min_n"]):
            raise ValueError(f"open_pairs.tsv: {k}: one line for each, a kind of {OPEN_KINDS} and a number of nodes, or least-most")
        seen.add(k)
        least = OR_TIES.search(r["reason"])
        r["ties"] = int(least.group(1)) if least else None
    return rows


def open_pairs(rows: list[dict], listed: list[dict], sizes: dict[str, int], ties: dict[str, int] | None = None) -> list[dict]:
    """The pairs that passed without a judgement of both values, one record per entry, side at fault, other side and
    kind: how often, some graphs, how often the tool that would judge it is not in the pack (`away`, and `judges`: those tools),
    how often the readings that would test it were lost to a time limit (`ended`, and `readings`: those), and how often else
    fuzz/known/open_pairs.tsv does not name it (`new`). `sizes`: the nodes of each graph, `ties` its edges."""
    room = {tuple(r[c] for c in OPEN_COLS[:4]): (int((x := r["min_n"].partition("-"))[0]), int(x[2] or sys.maxsize)) for r in listed}
    many = {tuple(r[c] for c in OPEN_COLS[:4]): r["ties"] for r in listed if r.get("ties") is not None}
    by: dict = {}
    for r in rows:
        for kind, side in ((k, x) for k, sides in r.get("open", ()) for x in sides):
            other, n = r["b"] if side == r["a"] else r["a"], sizes[r["graph"]]
            x = by.setdefault((r["entry"], side, other, kind), {"entry": r["entry"], "side": side, "against": other, "kind": kind,
                                                                "count": 0, "graphs": [], "new": 0, "new_graphs": [], "away": 0, "judges": [], "ended": 0, "readings": [], "detail": r["detail"][:200]})
            x["count"] += 1
            if len(x["graphs"]) < 5:
                x["graphs"].append(r["graph"])
            m = (ties or {}).get(r["graph"], 0)
            if not any(k in room and (room[k][0] <= n <= room[k][1] or m >= many.get(k, sys.maxsize)) for k in product((r["entry"], "*"), (side, "*"), (other, "*"), (kind,))):
                if r.get("away"):
                    x["away"] += 1
                    x["judges"] = sorted({*x["judges"], *r["away"]})
                    continue
                if r.get("ended"):
                    x["ended"] += 1
                    x["readings"] = sorted({*x["readings"], *r["ended"]})
                    continue
                x["new"] += 1
                if len(x["new_graphs"]) < 5:
                    x["new_graphs"].append(r["graph"])
    return [by[k] for k in sorted(by)]


def open_lines(res: dict) -> list[str]:
    """The pairs that passed without a judgement of both values, by entry with their counts, and each one that is new."""
    by: dict = defaultdict(Counter)
    for x in res["open"]:
        by[x["entry"]][x["kind"]] += x["count"]
    total = sum(by.values(), Counter())
    said = lambda c: ", ".join(f"{k} {c[k]}" for k in OPEN_KINDS if c[k])  # noqa: E731
    lines = [f"passed without a judgement of both values, in {len(by)} entries: {said(total) or 'none'}"]
    lines += [f"  {e}: {said(c)}" for e, c in sorted(by.items())]
    lines += [f"NEWOPEN {x['entry']} | {x['side']} | {x['against']} x{x['new']} ({x['kind']}; e.g. {x['new_graphs'][0]}): "
              f"{x['detail'][:140]}: not in fuzz/known/open_pairs.tsv" for x in res["open"] if x["new"]]
    if late := [x for x in res["open"] if x.get("ended")]:
        lines += [f"judge lost to a time limit (the definition's script ended at its limit on that network): {len(late)} pairs of sides, {sum(x['ended'] for x in late)} times"]
        lines += [f"  {x['entry']} | {x['side']} | {x['against']} x{x['ended']}: {', '.join(x['readings'])}" for x in late]
    if res.get("without"):
        away = [x for x in res["open"] if x["away"]]
        lines += [f"judge not at hand (the pack is without {', '.join(res['without'])}): {len(away)} pairs of sides, {sum(x['away'] for x in away)} times"]
        lines += [f"  {x['entry']} | {x['side']} | {x['against']} x{x['away']}: {', '.join(x['judges'])}" for x in away]
    lines += [f"MISSING {o}: the pack has no value of it, and --without does not name it" for o in res.get("missing", [])]
    lines += [f"MISSING {o}: --without names it, and the pack has its values" for o in res.get("not_missing", [])]
    return lines


def failing(res: dict, on: set) -> bool:
    """Whether the triage holds something of the kinds `on` (unknown, changed, cases, open), a rule of its own broke, or the pack lacks a tool
    that nobody said it would lack."""
    return (bool(res.get("broken")) or "open" in on and bool(res.get("missing") or res.get("not_missing")) or ("unknown" in on and any(k["key_status"] == "unknown" for k in res["keys"]))
            or ("changed" in on and any(k["key_status"] == "changed" for k in res["keys"]))
            or ("unknown" in on and any(s["status"] == "unknown" for s in res["silences"] + res["stops"]))
            or "unknown" in on and bool(res.get("wide"))
            or ("open" in on and any(x["new"] for x in res["open"]))
            or ("cases" in on and not all(passed(c) for c in res["cases"])))


def default_jobs() -> int:
    """A process per processor, eight at most: each may hold the matrices of a large graph."""
    return min(8, os.cpu_count() or 1)


def slowest(spent: dict, most: int = 12) -> str:
    """The graphs, and the causes, bounds and reading, that took the most seconds, for the log: not part of the result,
    which is the same each time."""
    return "\n".join(f"seconds: {what}: " + ", ".join(
        f"{k.removeprefix('graph ')} {v:.1f}" for k, v in sorted(some.items(), key=lambda x: -x[1])[:most])
        for what, some in (("graphs", {k: v for k, v in spent.items() if k.startswith("graph ")}),
                           ("work", {k: v for k, v in spent.items() if not k.startswith("graph ")})))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("dir")
    ap.add_argument("--manifest", default=None)
    ap.add_argument("--known", default=str(KNOWN))
    ap.add_argument("--out", default=None, help="triage.json")
    ap.add_argument("--summary", default=None, help="append the summary to this file (markdown)")
    ap.add_argument("--fail-on", default="changed,cases")
    ap.add_argument("--without", default="", help="the tools that this pack does not hold, by commas: a pair that one of them would "
                    "judge is counted apart. A tool that is missing and not named fails the run (--fail-on open)")
    ap.add_argument("--jobs", type=int, default=default_jobs(), help="processes that judge the graphs")
    a = ap.parse_args(argv)
    root = Path(a.dir)
    mdir = Path(a.manifest) if a.manifest else (root / "manifest" if (root / "manifest").exists()
                                                 else ROOT / "harness" / "manifest")
    ran, large = run_info(root)
    kdir = Path(a.known)
    manifest, said = load_manifest(mdir), frozenset(filter(None, a.without.split(",")))
    res = triage(root, manifest, load_known(kdir), load_silences(kdir), ran, large, areas_of(mdir),
                 a.jobs, spent := {}, load_open(kdir), said)
    print(slowest(spent), file=sys.stderr)
    text = summary(res)
    print(text)
    if a.out:
        Path(a.out).write_text(json.dumps(res, indent=1, sort_keys=True) + "\n")
    if a.summary:
        with open(a.summary, "a") as f:
            f.write("```\n" + text + "\n```\n")
    fail = set(a.fail_on.split(",")) if a.fail_on else set()
    return 1 if failing(res, fail) else 0


if __name__ == "__main__":
    sys.exit(main())
