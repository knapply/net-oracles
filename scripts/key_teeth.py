#!/usr/bin/env python3
"""A check with teeth for every known key of the fuzz triage.

    python3 scripts/key_teeth.py check                 # fail on a key that explains a planted gross error, unless listed
    python3 scripts/key_teeth.py survey [--known DIR]  # every key: its graphs, its plants, the ones it explained
    python3 scripts/key_teeth.py build DIR...          # rewrite fuzz/known/teeth.json from extracted fuzz packs
                                                       # --add: only the keys that have no graph yet, also
                                                       # where another key of their entry, tool and group has
                                                       # --defects: only the graphs that show the disagreements
                                                       # --beyond: only those above the limit of a key's cause

A known key (fuzz/known/*.toml) excuses a disagreement. What it must not excuse is a new error of the tool it
blames, or of the side it does not blame, on a graph that only looks like the ones it was written for. So
for every key this check takes graphs that carry the key's tags and not its cause (the two sides agree
there; fuzz/causes.py `absent`), replaces the value of the blamed tool, and separately that of the other side, by a
grossly wrong one, and asks fuzz/triage.py. No plant may be `known` through the key:

    zero, neg, big     every value 0; every sign turned; ten times the value and ten times its peak more
    nan, empty         no number at all; no value at all
    size               as far from the value as the key's own `within` allows (nine tenths of it, up or down, but
                       in the measure's range), where that is more than a rounding: a twentieth of the largest value, or of 1
    far, out           the far end of the measure's range; a value outside it (harness/value_ranges.tsv)
    half, tenth_less, percent_less   every number 0.5, 0.9 or 0.99 of itself (small_plants)
    nan_one, inf_one, neg_inf_one, inf_turned, inf_gone, mean, scaled, millionth, percent_one, exchanged   an error easily
                       made (small_plants): one NaN; one infinity, or one infinity turned or gone; every number the
                       mean of all, n / (n - 1) times itself, or 1e-6 of itself more; one number 1% more; two exchanged
    one, alone, drop, bogus   a partition into one group or into single nodes; a list one item short, or with a made-up one

each with every side of the entry present and with the pair alone (nobody to ask). Where a key's tag is its
cause (the null graph), the graphs are ones that show the disagreement itself, and the same plants apply.

Where the defect is at work the key has to excuse its own error and no other. So for every key the check also
takes graphs that show its disagreement (`defects` of teeth.json, with the real values of both sides), and
replaces, on the blamed tool's side, its defective value by

    the plants above made from the right value (but `size`)
    ones                                     every value 1
    reversed, defect_reversed, defect_neg    the right value in reversed order; the defect's own reversed, or turned in sign
    agreeing_moved, defect_moved             the defect's own value and one error more: one element moved by a quarter
                                             of the largest value (at least 0.25), the first where the two sides agree,
                                             and the first where they differ

    nan_one ... exchanged                    those easily made errors on top of the defect

and on the other side the right value by the same errors. An easily made error below the tolerance of the pair is none.
One of the blamed tool that is smaller than the `derived` bound of the key cannot be told from the tool's rounding and is
counted apart, not listed; one of a tool on the other side that has the same defect is that tool's key's to refuse. A key
whose numbers are names (`within = {labels = true}`) gets on both sides half a name, a name there is none of and one name
twice, and on the definition's side each name in turn made another one (label_plants). The plants that a key still excuses
there, by name, stand in
fuzz/known/loose.tsv with the reason why the key cannot say more (`none` where no graph at hand shows the defect); no
other may be excused, a line that excuses less is refused, and the number of lines (`loose_keys`) may only fall.

fuzz/known/teeth.json holds the graphs and values: for each key the first three graphs of the packs, smallest
first, those without ties last, that qualify (`build`: no choice by outcome, so a key cannot be shown a
graph that suits it), those that lack the cause before those whose rule judges the values themselves; and the first
three that show the disagreement, with the largest one of more than 60 nodes (BIG). A key
that still explains a plant, or for which no graph of the packs qualifies, is listed with its reason in
fuzz/known/toothless.tsv (entry, tool, group, reason); the list may only shrink (`toothless_keys` of
fuzz/known/pins.toml), and a listed key that no longer fails is refused too.

A cause that lists every run of a method gives up where they are too many, and then holds a pair to less (GIVES_UP of
fuzz/causes.py). Small networks do not show what it accepts there. So for every key with such a cause the check takes up to three
networks above the limit (`beyond` of teeth.json, `build --beyond`) and plants on them as well; it refuses a key without one,
and what is excused there stands in loose.tsv too, by the plants' names with `beyond:` before them.

A key that names the tools it was seen against (`against`) names every tool of the entry whose right value would meet
the same error, or the pair with the one it leaves out is reported as unknown the first time both answer. The check
refuses a key that leaves one out (left_out), but for a tool of the same library, one the manifest confines to named
fixtures, and one that is declared different on every graph and held to its own reading. Each tool named that no
recorded graph has a value of is stood in for: it is given the right side's value on the graphs that show the defect,
where the pair must be known through the key, and no plant but the ones listed for the key.

Keys that share entry, tool and group share their line of teeth.json, and each needs a graph that speaks of it (its
`when`, its tool, `against`): a key without one is refused by its number, `entry/tool/group (2)`.

The check plants its own faults: the keys of FALSE_KEYS as they were before they named a cause, which excused any
wrong value of their size, must each be flagged, and so must those of LOOSE_KEYS, without their cause, on the graphs
that show their defect.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import itertools
import json
import math
import multiprocessing
import os
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "fuzz"), str(ROOT)]

import causes  # noqa: E402
import triage  # noqa: E402
from harness.common import structure_tags  # noqa: E402
from runner import declared as dmod, ranges  # noqa: E402

KNOWN = ROOT / "fuzz" / "known"
TEETH = KNOWN / "teeth.json"
LIST = KNOWN / "toothless.tsv"
COLS = ("entry", "tool", "group", "reason")
LOOSE = KNOWN / "loose.tsv"
LOOSE_COLS = ("entry", "tool", "group", "plants", "reason")
GRAPHS = 3              # graphs per key
MOST = 60               # nodes of a recorded graph
BIG = (500, 2500)       # nodes, and numbers of all sides, of the one larger graph that shows a key's defect
PAIRS = 2               # pairs of a key for every side
# keys as they stood before they named a cause (O28 and C32 of fuzz.md)
FALSE_KEYS = (("leading_eigen", "igraph", "O28"), ("tree_minimal_branching", "networkx", "C32"))
LOOSE_KEYS = (("edge_betweenness_weighted_strength", "igraph", "O17"), ("cx_cfb", "networkx", "C6"))
# what a manifest block declares of a difference
DECLARED = ("differs_when", "differs_on", "pending_on", "expect", "reason", "witness")
SMALL = ("nan_one", "inf_one", "neg_inf_one", "inf_turned", "inf_gone", "mean", "scaled", "millionth", "percent_one", "exchanged", "half", "tenth_less",
         "percent_less")        # small_plants
BENEATH = ":beneath"            # ends the name of a small plant that lies below the bound of its key
# where no network of the packs with values is above the limit of a cause: (nodes of a complete graph that is, the groups at which the
# run of the method ends); both sides are given the value of one run, worked out here
OF_RUNS = {"division_into_three": (9, 3)}
PARTS = ("graphs", "values", "keys", "defects", "beyond")        # of teeth.json
TIGHT = ("cause", "gives", "other", "same_as")


def key_id(r: dict) -> str:
    return f"{r['entry']}/{r['tool']}/{r['group']}"


# ----------------------------------------------------------------- plants

def near_to(a: list, b: list) -> bool:
    """The same value but for a rounding: 1e-6 of the largest, or of 1."""
    x, y = triage.flat(a), triage.flat(b)
    top = max((abs(q) for q in y if math.isfinite(q)), default=0.0)
    return len(a) == len(b) and len(x) == len(y) and all(
        p == q or (p != p and q != q) or abs(p - q) <= 1e-6 * max(1.0, top) for p, q in zip(x, y))


def mapped(v: list, f) -> list:
    return [tuple(f(x) for x in r) if isinstance(r, tuple) else f(r) for r in v]


def same(a: list, b: list) -> bool:
    x, y = triage.flat(a), triage.flat(b)
    return len(a) == len(b) and len(x) == len(y) and all(p == q or (p != p and q != q) for p, q in zip(x, y))


def allowed(r: dict, g: "Graph", top: float, peak: float) -> float:
    """The distance the key's `within` allows an element of magnitude `peak` (fuzz/triage.py, Keys)."""
    w, n = r["within"], g.meta["n"]
    if "derived" in w:
        room = causes.derived(w["derived"], n, *g.edges())
        return room if math.isfinite(room) else 0.0
    unit = max(1.0, top) if w.get("weighted") else 1.0
    most = w.get("abs", 0.0)            # a bound per column: the widest
    flat = max(most) if isinstance(most, list) else most
    flat += sum(w.get(k, 0.0) * n ** p for p, k in enumerate(("nodes", "pairs", "cubes"), 1))
    return unit * flat + (w.get("peak", 0.0) + w.get("rel", 0.0)) * peak


def plants(v: list, mode: str, rng, size=0.0) -> list[tuple[str, list]]:
    """(name, a grossly wrong value) for a side's value `v`, those equal to it left out. `size`: the distance
    the key under test allows."""
    if mode == "partition":
        out = [("one", [0] * len(v)), ("alone", list(range(len(v))))]
    elif mode in dmod.LISTS:
        out = [("empty", []), ("drop", v[1:]), ("bogus", [*v, tuple([0.0] * 3)])]
    else:
        peak = max((abs(x) for x in triage.flat(v) if math.isfinite(x)), default=0.0)
        out = [("zero", mapped(v, lambda x: 0.0)), ("neg", mapped(v, lambda x: -x)),
               ("big", mapped(v, lambda x: 10 * x + 10 * max(1.0, peak)))]
        if size > 0.05 * max(1.0, peak):
            lo, hi = rng or (-math.inf, math.inf)
            out.append(("size", mapped(v, lambda x: max((min(x + 0.9 * size, hi), max(x - 0.9 * size, lo)),
                                                        key=lambda y: abs(y - x)))))
        width = max((len(r) for r in v if isinstance(r, tuple)), default=0)
        if mode == "distribution" and width > 1:    # one column wrong and the others right
            out += [(f"big column {c + 1}", [tuple(10 * x + 10 * max(1.0, peak) if i == c else x for i, x in enumerate(r))
                                             for r in v]) for c in range(width)]
        if mode != "distribution":
            out += [("nan", mapped(v, lambda x: math.nan)), ("empty", [])]
            lo, hi = rng or (-math.inf, math.inf)
            if math.isfinite(lo) and math.isfinite(hi):
                out.append(("far", mapped(v, lambda x: lo if x > (lo + hi) / 2 else hi)))
            if math.isfinite(hi):
                out.append(("out", mapped(v, lambda x: hi + 0.01 * max(1.0, abs(hi)))))
            elif math.isfinite(lo):
                out.append(("out", mapped(v, lambda x: lo - 0.01 * max(1.0, abs(lo)))))
    return [(n, w) for n, w in out if not same(w, v)]


def moved(v: list, i: int, by: float, rng) -> list:
    """`v` with the first number of its element i moved by `by`, down where the range ends above it."""
    r = v[i]
    x = r[0] if isinstance(r, tuple) else r
    lo, hi = rng or (-math.inf, math.inf)
    y = x + by if x + by <= hi else max(x - by, lo)
    return [*v[:i], (y, *r[1:]) if isinstance(r, tuple) else y, *v[i + 1:]]


SHRUNK = (("half", 0.5), ("tenth_less", 0.9), ("percent_less", 0.99))


def small_plants(v: list, mode: str) -> list[tuple[str, list]]:
    """(name, a value wrong by a mistake that is easily made and hard to see) for a side's value `v`: every number
    n / (n - 1) times itself, n its length (another normalization), or 1e-6 of itself larger (single precision, an
    iteration stopped early), or half, 0.9 and 0.99 of itself (a scale that a bound from above lets through); the first number other than 0 1% larger; one NaN; the first two unequal numbers
    exchanged; an infinity for the first number, or a number or the other infinity for the first infinity; every number the mean
    of all. The numbers of a row that is a tuple count one by one."""
    if mode not in ("values", "sorted", "ge", "le"):
        return []
    x = triage.flat(v)
    fine = [i for i, y in enumerate(x) if math.isfinite(y)]
    if not fine:
        return []
    n, at = len(v), next((i for i in fine if x[i]), None)
    mean = math.fsum(x[i] for i in fine) / len(fine)
    out = [("nan_one", {fine[0]: math.nan}), ("mean", {i: mean for i in fine})]
    if at is not None:
        out += [("scaled", {i: x[i] * n / max(n - 1, 1) for i in fine})] * (n > 1) + [
            ("millionth", {i: x[i] * (1 + 1e-6) for i in fine}), *((name, {i: x[i] * f for i in fine}) for name, f in SHRUNK),
            ("percent_one", {at: 1.01 * x[at]})]
    # an infinity in place of the first number, of either sign; and where the side has one, the other sign or a number: a
    # tolerance that grows with the number compared is without end there
    out += [("inf_one", {fine[0]: math.inf}), ("neg_inf_one", {fine[0]: -math.inf})]
    if (far := next((i for i, y in enumerate(x) if math.isinf(y)), None)) is not None:
        out += [("inf_turned", {far: -x[far]}), ("inf_gone", {far: 0.75})]
    other = next((i for i in fine if x[i] != x[fine[0]]), None)
    if other is not None:
        out.append(("exchanged", {fine[0]: x[other], other: x[fine[0]]}))

    def put(change):
        numbers = iter([change.get(i, y) for i, y in enumerate(x)])
        return mapped(v, lambda _y: next(numbers))
    return [(k, w) for k, change in out if not same(w := put(change), v)]


def named_by_first(v: list) -> list:
    first: dict = {}
    return [first.setdefault(x, i) for i, x in enumerate(v)]


def defect_plants(t: list, o: list, mode: str, rng) -> list[tuple[str, str, list]]:
    """(side, name, value): wrong values on a graph that shows the key's defect, `t` the tool's defective value
    and `o` the other side's. The tool gives another wrong value in place of its defect (those of `plants` made
    from the right value, the right value in reversed order, the defect's own reversed or turned in sign), or
    its defect and one more error: one element moved by a quarter of the largest value (at least 0.25), at the
    first place where the two sides agree and at the first where they differ. The other side gives the same
    errors in place of the right value. Left out: a plant that is the defect itself or the right value."""
    out = []
    if mode == "partition":             # the names of the groups are no part of the answer
        t, o = named_by_first(t), named_by_first(o)
    for side, own, base in (("tool", t, o), ("other", o, o)):
        got = [(k, w) for k, w in plants(base, mode, rng) if k != "size"]
        if mode not in dmod.LISTS + ("distribution",):       # the order of a sample says nothing
            got.append(("reversed", base[::-1] if mode != "partition" else named_by_first(base[::-1])))
        if mode == "values":
            got.append(("ones", mapped(base, lambda x: 1.0)))
        if side == "tool" and mode == "values":
            got += [("defect_reversed", own[::-1]), ("defect_neg", mapped(own, lambda x: -x))]
        got += small_plants(own, mode)
        if mode == "values" and len(t) == len(o):
            step = 0.25 * max(1.0, max((abs(x) for x in triage.flat(o) if math.isfinite(x)), default=0.0))
            near = [i for i, (a, b) in enumerate(zip(t, o)) if same([a], [b]) or all(
                math.isfinite(x) and math.isfinite(y) and abs(x - y) <= 1e-9 * max(1.0, abs(y))
                for x, y in zip(triage.flat([a]), triage.flat([b])))]
            far = [i for i in range(len(t)) if i not in near]
            for name, at in (("agreeing_moved", near), ("defect_moved", far)):
                at = [i for i in at if triage.flat([own[i]]) and math.isfinite(triage.flat([own[i]])[0])]
                if at:
                    got.append((name, moved(own, at[0], step, rng)))
        fine = lambda k: same if k in SMALL else near_to       # noqa: E731    (an error below the tolerance: bites_defect)
        out += [(side, k, w) for k, w in got if not fine(k)(w, o) and not fine(k)(w, t)]
    return out


def label_plants(t: list, o: list, exact: bool, most=40) -> list[tuple[str, str, list]]:
    """(side, name, value): one wrong name in either side of a pair whose numbers are names (a key with `labels`), on
    a graph that shows the key's defect: half a name and one past every other, at the first and the last place, and
    the first name again in the last place. The tool may give several answers, so another name in its list can be
    right; the definition (`exact`) has one, and each of its first `most` names in turn is made the next one (a
    mark, 0 or 1, the other one)."""
    out = []
    marks = set(triage.flat(t) + triage.flat(o)) <= {0.0, 1.0}

    def put(v, at, x):
        return [*v[:at], (x, *v[at][1:]) if isinstance(v[at], tuple) else x, *v[at + 1:]]
    first = lambda r: r[0] if isinstance(r, tuple) else r  # noqa: E731
    past = max(triage.flat(t) + triage.flat(o), default=0.0) + 1e6
    for side, v in (("tool", t), ("other", o)):
        for i in sorted({0, len(v) - 1} & set(range(len(v)))):
            out += [(side, f"half a name at {i}", put(v, i, first(v[i]) + 0.5)), (side, f"no name at {i}", put(v, i, past))]
        if len(v) > 1 and not marks and not isinstance(v[0], tuple):
            out.append((side, "a name twice", put(v, len(v) - 1, v[0])))
    for i in range(min(len(o), most) if exact else 0):
        for j in range(len(o[i]) if isinstance(o[i], tuple) else 1):
            x = o[i][j] if isinstance(o[i], tuple) else o[i]
            y = 1 - x if marks else x + 1
            out.append(("other", f"another name at {i}, {j}", [*o[:i], (*o[i][:j], y, *o[i][j + 1:]) if isinstance(o[i], tuple) else y,
                                                               *o[i + 1:]]))
    return [(s, k, w) for s, k, w in out if not same(w, t) and not same(w, o)]


class Graph:
    """A graph directory (edges.csv, meta.json) and what the triage reads of it, computed once."""

    def __init__(self, path: Path, name: str):
        self.path, self.name, self.cache = path, name, {}
        self.named: dict = {}               # "oracle/entry" of a `same_as` form -> its values
        self.meta = json.loads((path / "meta.json").read_text())
        self.tags = triage.tags_of(self.meta)

    def edges(self):
        return triage.graph_of(self.path, self.meta, self.cache)

    def range(self, entry):
        return ranges.of(entry, self.meta["n"], [w for *_e, w in self.edges()[0]])


def between_of(spec, g: Graph):
    """The components and the bound for the elements between them, where the entry has one."""
    if not spec.get("between_components"):
        return None
    return triage.between_of(spec, g.meta["n"], [e[:2] for e in g.edges()[0]], g.meta["directed"])


def leaves_of(spec, g: Graph, a: str, b: str):
    """The conditioned bound of each element for the pair, where the entry has one: what the triage takes off the gap of a
    `derived` size (fuzz/triage.py within_fn)."""
    cond = triage.cond_of(g.path, g.meta, spec, g.cache) if spec.get("compare", "values") == "values" else None
    return cond(spec["oracles"][a] or {}, spec["oracles"][b] or {}) if cond else None


def sized(spec, g: Graph, sides: dict) -> dict:
    """The entry with the bounds of this graph, as triage.judge_graph settles them."""
    return triage.scaled.settled(spec, sides, lambda: [w for *_uv, w in triage.graph_of(g.path, g.meta, g.cache)[0]])


def outcome(spec, g: Graph, sides: dict, a: str, b: str) -> tuple:
    """The triage's outcome of the pair a, b (in name order)."""
    between, spec = between_of(spec, g), sized(spec, g, sides)
    mode = spec.get("compare", "values")
    return triage.pair_outcome(
        spec, spec["oracles"][a] or {}, spec["oracles"][b] or {}, sides[a], sides[b], g.name, g.tags, a, b, between,
        triage.cond_of(g.path, g.meta, spec, g.cache), lambda name: sides.get(name, g.named.get(name)),
        rng=lambda: g.range(spec["entry"]), prove=triage.prover(g.path, g.meta, spec.get("params"), g.cache, sides, mode, spec["entry"]))


def judge(known, spec, g: Graph, sides: dict, x: str, o: str) -> tuple[str, list[dict]]:
    """(the pair's outcome or, where it differs, its status; the keys that explain it), as the triage gives it."""
    a, b = sorted((x, o))
    oc = {(a, b): outcome(spec, g, sides, a, b)}
    if oc[a, b][0] != "differs":
        return oc[a, b][0], []
    have = sorted(sides)
    for i, p in enumerate(have):
        for q in have[i + 1:]:
            if (p, q) != (a, b) and {p, q} & {a, b}:
                oc[p, q] = outcome(spec, g, sides, p, q)

    here = sized(spec, g, sides)

    def fits(p, q):
        op, oq = spec["oracles"][p] or {}, spec["oracles"][q] or {}
        return triage.within_fn((p, q), sides[p], sides[q], spec.get("compare", "values"), bool(op.get("partial")),
                                bool(oq.get("partial")), between_of(spec, g), triage.top_weight(g.path, g.meta, g.cache), g.meta["n"],
                                g.edges, triage.pair_tolerance(here, here["oracles"][p] or {}, here["oracles"][q] or {}), triage.equals_fn(g.named.get, here),
                                leaves=leaves_of(spec, g, p, q))
    status, recs = triage.resolve(known, spec["entry"], a, b, oc, sides, g.tags, fits(a, b), fits)
    # a pair left open by a rule of rows fails no night either: an error that comes to it through the key is one that the key lets pass
    return "known" if status == "in part" else status, recs


def beneath(r: dict, spec: dict, g: Graph, x: str, o: str, was: list, w: list) -> bool:
    """Whether a wrong value `w` of the blamed tool `x` (of either
    side, for a key of any tool) lies no farther from the one it had, `was`, than the bound that its key
    computes for the tool's rounding, and for that of the other side `o` where it is a tool with the same defect, beside what the
    conditioned bound of the entry leaves the pair there: an error that the instrument cannot tell from the rounding. It is counted apart (`beneath`)."""
    if "derived" not in r["within"]:
        return False
    bound = lambda name: causes.derived(name, g.meta["n"], *g.edges())     # noqa: E731
    room = bound(r["within"]["derived"]) + (0.0 if r["tool"] == triage.ANY else triage.other_room(r, o, bound))
    first, then = triage.flat(was), triage.flat(w)
    more = leaves_of(spec, g, *sorted((x, o))) or []
    more = more if len(more) == len(first) else [0.0] * len(first)
    return math.isfinite(room) and len(first) == len(then) and all(p == q or abs(p - q) <= room + e for p, q, e in zip(first, then, more))


def bites(r: dict, spec: dict, g: Graph, sides: dict, x: str, o: str) -> tuple[int, list[str]]:
    """(how many plants on this graph made the pair differ, the ones the key alone explained)."""
    known = {(r["entry"], r["tool"]): [r]}
    n, bad = 0, []
    top = triage.top_weight(g.path, g.meta, g.cache)
    for side, who in ((x, "tool"), (o, "other")):
        peak = max((abs(y) for y in triage.flat(sides[side]) if math.isfinite(y)), default=0.0)
        mode = spec.get("compare", "values")
        for name, w in plants(sides[side], mode, g.range(r["entry"]), allowed(r, g, top, peak)) + small_plants(sides[side], mode):
            if name in SMALL and outcome(spec, g, {side: w, o if side == x else x: sides[side]}, *sorted((x, o)))[0] == "agree":
                continue        # below the tolerance of the pair: no error
            if same(*(named_by_first(v) for v in (w, sides[side])) if mode == "partition" else (w, sides[side])):
                continue        # what the side gives already: on a graph that shows the defect, the defect's own value
            for left, how in ((sides, "all"), ({x: sides[x], o: sides[o]}, "pair")):
                if how == "pair" and len(sides) == 2:
                    continue
                status, recs = judge(known, spec, g, {**left, side: w}, x, o)
                n += status in ("known", "unknown", "changed")
                if status == "known" and recs:
                    hid = name in SMALL and who == "tool" and beneath(r, spec, g, side, o, sides[side], w)
                    bad.append(f"{who}:{name}:{how}" + BENEATH * hid)
    return n, bad


def undeclared(spec: dict, x: str, o: str) -> dict:
    """The entry without what its manifest declares about the two sides: the key alone must explain the pair."""
    bare = lambda b: {k: v for k, v in (b or {}).items() if k not in DECLARED}  # noqa: E731
    return dict(spec, oracles={k: bare(b) if k in (x, o) else b for k, b in spec["oracles"].items()})


def shows(r: dict, spec: dict, g: Graph, sides: dict, x: str, o: str) -> bool:
    """Whether the graph shows the disagreement the key explains, declared in the manifest as well or not."""
    status, recs = judge({(r["entry"], r["tool"]): [r]}, undeclared(spec, x, o), g, sides, x, o)
    return status == "known" and bool(recs)


def bites_defect(r: dict, spec: dict, g: Graph, sides: dict, x: str, o: str) -> tuple[int, list[str]]:
    """As bites, on a graph that shows the key's disagreement (defect_plants), the key alone without the manifest."""
    known, spec = {(r["entry"], r["tool"]): [r]}, undeclared(spec, x, o)
    n, bad = 0, []
    wrong = defect_plants(sides[x], sides[o], spec.get("compare", "values"), g.range(r["entry"]))
    if r["within"].get("labels"):
        wrong += label_plants(sides[x], sides[o], o == triage.DEFINITION)
    for who, name, w in wrong:
        if name in SMALL and outcome(spec, g, {x: w, o: sides[x]} if who == "tool" else {x: w, o: sides[o]}, *sorted((x, o)))[0] == "agree":
            continue            # below the tolerance of the pair, or within what its conditioned bound leaves open: no error
        if name in SMALL and who == "other" and r["tool"] != triage.ANY and r.get("alike", {}).get(o):
            continue            # a tool with the same defect: its own key says what it may be off, against the definition
        for left, how in ((sides, "all"), ({x: sides[x], o: sides[o]}, "pair")):
            if how == "pair" and len(sides) == 2:
                continue
            status, recs = judge(known, spec, g, {**left, x if who == "tool" else o: w}, x, o)
            n += status in ("known", "unknown", "changed")
            if status == "known" and recs:
                hid = name in SMALL and who == "tool" and beneath(r, spec, g, x, o, sides[x], w)
                bad.append(f"{who}:{name}:{how}" + BENEATH * hid)
    return n, bad


def pairs_of(r: dict, sides: dict) -> list[tuple[str, str]]:
    """The pairs (blamed side, other side) a key can explain among the sides with values."""
    if r["tool"] == triage.ANY:
        s = sorted(o for o in sides if o in r.get("against", [o]))
        return [(a, b) for i, a in enumerate(s) for b in s[i + 1:]][:PAIRS]
    return [(r["tool"], o) for o in sorted(sides) if o != r["tool"] and o in r.get("against", [o])] if r["tool"] in sides else []


# ----------------------------------------------------------------- the recorded graphs

def digest(x) -> str:
    return hashlib.sha256(json.dumps(x).encode()).hexdigest()[:12]


def encode(v):
    if isinstance(v, (list, tuple)):
        return [encode(x) for x in v]
    return v if not isinstance(v, float) or math.isfinite(v) else repr(v)


def decode(v: list) -> list:
    num = lambda x: float(x) if isinstance(x, str) else x  # noqa: E731
    return [tuple(num(x) for x in r) if isinstance(r, list) else num(r) for r in v]


def lacks_cause(r: dict, g: Graph, v: list) -> bool | None:
    """Whether the graph lacks the key's cause, or bounds its error; None where the key names none, or a rule that
    judges the values."""
    edges, directed = g.edges()
    if "derived" in r["within"]:
        return math.isfinite(causes.derived(r["within"]["derived"], g.meta["n"], edges, directed))
    said = [causes.absent(c, g.meta["n"], edges, directed, v) for c in triage.cause_names(r)]
    return True if True in said else None if None in said or not said else False


def other_entries(spec: dict, vdir: Path, graph: str, r: dict) -> dict:
    """The outputs of other entries that the key's `same_as`, or that form of the entry's oracles, names."""
    entry = r["entry"]
    named = triage.named_fn(vdir, graph, entry, {})
    got = {nm: named(nm) for b in spec["oracles"].values() for nm in dmod.same_as((b or {}).get("expect")) if "/" in nm}
    got |= {nm: named(nm) for nm in (r.get("same_as"), r.get("reading")) if nm}
    return {nm: v for nm, v in got.items() if v is not None}


def graphs_of(packs: list[Path]) -> list[tuple[Graph, Path]]:
    """The packs' graphs, each named by its content, with the pack's values; smallest first."""
    graphs = []
    for p in packs:
        for d in sorted((p / "graphs").iterdir()):
            if (d / "meta.json").exists():
                g = Graph(d, d.name)
                # two runs name their graphs alike: the recorded name says which one it is
                # a tag of the vocabulary that is newer than the pack
                g.meta["tags"] = sorted(set(g.meta["tags"]) | structure_tags(
                    g.meta["n"], [e[:2] for e in g.edges()[0]], g.meta["directed"], None, None) - {"onemode", "edgeless"})
                g.tags = triage.tags_of(g.meta)
                g.source, g.name = g.name, digest([g.meta["n"], g.meta["directed"], (d / "edges.csv").read_text()])
                graphs.append((g, p / "values"))
    graphs.sort(key=lambda gv: (gv[0].meta["n"], len(gv[0].edges()[0]), gv[0].name))
    return graphs


def record(out: dict, part: str, r: dict, spec: dict, g: Graph, vdir: Path, sides: dict, pairs: list) -> None:
    out["graphs"].setdefault(g.name, {
        "meta": {k: g.meta[k] for k in ("n", "directed", "weighted", "tags")},
        "edges": (g.path / "edges.csv").read_text().splitlines()})
    entries = out["values"].setdefault(g.name, {})      # another key of the entry can name another reading
    entries[r["entry"]] = dict(sorted((entries.get(r["entry"], {}) | {
        k: encode(v) for k, v in {**sides, **other_entries(spec, vdir, g.source, r)}.items()}).items()))
    out[part].setdefault(key_id(r), []).extend([g.name, x, o] for x, o in pairs)


def build_defects(packs: list[Path], known: dict, manifest: dict) -> dict:
    """The part `defects` of teeth.json with its graphs and values: for each key the first graphs that show its
    disagreement, smallest first, and the largest one of more than MOST nodes within BIG, with every pair that does."""
    out: dict = {"graphs": {}, "values": {}, "defects": {}}
    graphs = graphs_of(packs)
    for r in (r for rs in known.values() for r in rs):
        spec, seen, big = manifest[r["entry"]], set(), None
        for g, vdir in graphs:
            if g.name in seen or len(seen) >= GRAPHS and g.meta["n"] <= MOST or g.meta["n"] > BIG[0] \
                    or not triage.applies(spec, g.meta) or r.get("when") and not set(r["when"]) & g.tags:
                continue
            st = triage.side_states(spec, g.source, g.tags, vdir, r["entry"])
            sides = {o: v for o, v in st.items() if isinstance(v, list)}
            if g.meta["n"] > MOST and sum(len(triage.flat(v)) for v in sides.values()) > BIG[1]:
                continue
            g.named = other_entries(spec, vdir, g.source, r)
            pairs = [(x, o) for x, o in pairs_of(r, sides) if shows(r, spec, g, sides, x, o)]
            if not pairs:
                continue
            seen.add(g.name)
            if len(seen) <= GRAPHS:
                record(out, "defects", r, spec, g, vdir, sides, pairs)
            else:
                big = (g, vdir, sides, pairs)
        if big:
            record(out, "defects", r, spec, *big)
    return out


def gives_up(r: dict, g: Graph) -> bool:
    """Whether a cause of the key cannot list the runs of its method on this graph."""
    edges, directed = g.edges()
    return any(causes.GIVES_UP[c](causes.Case(g.meta["n"], edges, directed, [], []))
               for c in triage.cause_names(r) if c in causes.GIVES_UP)


def limited(known: dict) -> dict:
    """The keys with a cause that gives up somewhere."""
    return {k: rs for k, v in known.items() if (rs := [r for r in v if set(triage.cause_names(r)) & set(causes.GIVES_UP)])}


def build_beyond(packs: list[Path], known: dict, manifest: dict) -> dict:
    """The part `beyond` of teeth.json: for each key of limited() the first graphs on which its cause gives up and a pair of it
    has values, whether they agree there or not."""
    out: dict = {"graphs": {}, "values": {}, "beyond": {}}
    graphs = graphs_of(packs)
    for r in (r for rs in limited(known).values() for r in rs):
        if key_id(r) in out["beyond"]:
            continue                    # the graphs of another key of its group
        spec, seen = manifest[r["entry"]], set()
        for g, vdir in graphs:
            if len(seen) >= GRAPHS or g.meta["n"] > MOST:
                break
            if g.name in seen or not triage.applies(spec, g.meta) or r.get("when") and not set(r["when"]) & g.tags or not gives_up(r, g):
                continue
            st = triage.side_states(spec, g.source, g.tags, vdir, r["entry"])
            sides = {o: v for o, v in st.items() if isinstance(v, list)}
            if pairs := pairs_of(r, sides):
                seen.add(g.name)
                g.named = other_entries(spec, vdir, g.source, r)
                record(out, "beyond", r, spec, g, vdir, sides, pairs[:1])
        if not seen and r.get("cause") in OF_RUNS:
            n, parts = OF_RUNS[r["cause"]]
            pairs, tags = list(itertools.combinations(range(n), 2)), ["complete", "onemode", "symmetric_nodes"]
            rows = ["from,to", *(f"{u},{v}" for u, v in pairs)]
            name = digest([n, False, "\n".join(rows) + "\n"])
            out["graphs"][name] = {"meta": {"n": n, "directed": False, "weighted": False, "tags": tags}, "edges": rows}
            run = [(float(x),) for x in causes.a_run(n, tuple(pairs), parts)[-1]]
            o = r["against"][0]
            out["values"].setdefault(name, {})[r["entry"]] = {k: encode(run) for k in sorted((r["tool"], o))}
            out["beyond"][key_id(r)] = [[name, r["tool"], o]]
    return out


def build(packs: list[Path], known: dict, manifest: dict) -> dict:
    """teeth.json: for each key the first graphs, smallest first, that carry its tags, on which a pair of it
    agrees and that lack its cause (then those whose rule judges the values, then networks without a tie, whose
    range holds nearly everything by itself); without one, the first that show its
    disagreement."""
    graphs = graphs_of(packs)
    vdirs = {id(g): v for g, v in graphs}
    out: dict = {"graphs": {}, "values": {}, "keys": {}}
    for rs in known.values():
        for r in rs:
            spec = manifest[r["entry"]]
            clear, judged, bare, shown = [], [], [], []
            for g, vdir in graphs:
                if len(clear) >= GRAPHS:
                    break
                if g.name in (x[0].name for x in (*clear, *judged, *bare, *shown)):
                    continue                    # the same graph of another pack
                if not triage.applies(spec, g.meta) or g.meta["n"] > MOST or r.get("when") and not set(r["when"]) & g.tags:
                    continue
                st = triage.side_states(spec, g.source, g.tags, vdir, r["entry"])
                sides = {o: v for o, v in st.items() if isinstance(v, list)}
                g.named = other_entries(spec, vdir, g.source, r)
                for x, o in pairs_of(r, sides):
                    status, recs = judge({(r["entry"], r["tool"]): [r]}, spec, g, sides, x, o)
                    if status == "agree" and sides[o]:
                        lacks = lacks_cause(r, g, sides[o])
                        into = bare if not any(u != w for u, w, _x in g.edges()[0]) else clear if lacks else judged
                        if lacks is not False and len(into) < GRAPHS and bites(r, spec, g, sides, x, o)[0]:
                            into.append((g, sides, x, o))
                            break
                    if status == "known" and recs and len(shown) < GRAPHS:
                        shown.append((g, sides, x, o))
                        break
            for g, sides, x, o in (clear + judged + bare)[:GRAPHS] or shown:
                record(out, "keys", r, spec, g, vdirs[id(g)], sides, [(x, o)])
    return {k: dict(sorted(v.items())) for k, v in out.items()}


def merged(teeth: dict, more: dict, beside=()) -> dict:
    """The graphs and values of both, `more` first, without what no key refers to. `beside`: the ids of which only some
    keys were sought: what is recorded for the others stays."""
    out = {p: dict(teeth.get(p, {})) for p in PARTS}
    for g, rec in more["graphs"].items():
        out["graphs"][g] = rec
        had = dict(out["values"].get(g, {}))
        for e, sides in more["values"][g].items():
            had[e] = had.get(e, {}) | sides              # the sides another key of the entry refers to stay
        out["values"][g] = had
    for p in PARTS[2:]:
        out[p] |= {k: [x for x in out[p].get(k, []) if x not in v] + v if k in beside else v for k, v in more.get(p, {}).items()}
    used = {(g, k.split("/")[0]) for p in PARTS[2:] for k, v in out[p].items() for g, *_ in v}
    out["values"] = {g: w for g, v in out["values"].items() if (w := {e: x for e, x in v.items() if (g, e) in used})}
    out["graphs"] = {g: r for g, r in out["graphs"].items() if g in out["values"]}
    return {k: dict(sorted(v.items())) for k, v in out.items()}


def text_of(teeth: dict) -> str:
    """One line per graph, value and key, so that a change reads as a change."""
    rows = []
    for part in PARTS:
        items = [f"  {json.dumps(k)}: {json.dumps(v, separators=(',', ':'), sort_keys=True)}" for k, v in teeth.get(part, {}).items()]
        rows.append(f"{json.dumps(part)}: {{\n" + ",\n".join(items) + "\n}")
    return "{" + ",\n".join(rows) + "}\n"


# ----------------------------------------------------------------- the check

def numbered(rs: list[dict]) -> list[tuple[str, dict]]:
    """The keys of one entry and tool, each with a name of its own: the second of one group is `entry/tool/group (2)`."""
    seen: dict = collections.Counter()
    out = []
    for r in rs:
        k = key_id(r)
        seen[k] += 1
        out.append((k if seen[k] == 1 else f"{k} ({seen[k]})", r))
    return out


def meets(r: dict, g: Graph, x: str, o: str) -> bool:
    """Whether the key can speak of the pair on this graph: its tags, its tool and the tools it is against. On another
    graph no plant could be excused through it, which shows nothing of it."""
    return not (r.get("when") and not set(r["when"]) & g.tags) and (
        {x, o} <= set(r.get("against", (x, o))) if r["tool"] == triage.ANY else
        r["tool"] == x and o in r.get("against", (o,)))


def survey_of(rs: list[dict], manifest: dict, teeth: dict, graphs: dict, part: str) -> list[dict]:
    """The rows of survey for the keys of one entry and tool."""
    out = []
    for name_of, r in numbered(rs):
        spec = manifest.get(r["entry"], {})
        row = {"key": key_id(r), "graphs": 0, "plants": 0, "explained": [], "beneath": [], "stale": [], "bare": [name_of]}
        out.append(row)
        for name, x, o in teeth.get(part, {}).get(key_id(r), []):
            st = {k: decode(v) for k, v in teeth["values"][name][r["entry"]].items()}
            g = graphs[name]
            g.named = {k: v for k, v in st.items() if "/" in k and v}       # none: the reading has no value there
            sides = {k: v for k, v in st.items() if k in spec.get("oracles", {})
                     and not triage.undefined(spec["oracles"][k] or {}, name, g.tags)}
            if x not in sides or o not in sides:
                continue            # declared undefined since
            if not meets(r, g, x, o):
                if part == "defects":
                    row["stale"].append(f"{name}:{x}/{o}")
                continue
            if part == "defects" and not shows(r, spec, g, sides, x, o):
                row["stale"].append(f"{name}:{x}/{o}")
                continue
            if part == "beyond" and not gives_up(r, g):
                row["stale"].append(f"{name}:{x}/{o}")
                continue
            n, bad = (bites_defect if part == "defects" or part == "beyond" and shows(r, spec, g, sides, x, o) else bites)(r, spec, g, sides, x, o)
            row["graphs"] += n > 0
            row["plants"] += n
            row["explained"] += [f"{name}:{b}" for b in bad if not b.endswith(BENEATH)]
            row["beneath"] += [f"{name}:{b}" for b in bad if b.endswith(BENEATH)]
            row["bare"] = [] if row["plants"] else row["bare"]
    return out


_ASKED: tuple = ()              # what the processes of survey work on, set before they start


def _survey_part(i: int) -> list[dict]:
    known, *rest = _ASKED
    return survey_of(known[i], *rest)


def survey(known: dict, manifest: dict, teeth: dict, part: str = "keys", jobs: int = 0) -> list[dict]:
    """One row per entry, tool and group: the graphs of its keys, how many plants made a pair differ, and the ones a key
    explained. `part`: the graphs without its cause (keys), or those that show its disagreement (defects; `stale` where
    one no longer does). `bare`: the keys (numbered) that none of the graphs says anything about. In `jobs` processes (as
    many as cores)."""
    global _ASKED
    with tempfile.TemporaryDirectory() as tmp:
        graphs = {}
        for name, rec in teeth["graphs"].items():
            d = Path(tmp) / name
            d.mkdir()
            (d / "meta.json").write_text(json.dumps(rec["meta"]))
            (d / "edges.csv").write_text("\n".join(rec["edges"]) + "\n")
            graphs[name] = Graph(d, name)
        _ASKED = (list(known.values()), manifest, teeth, graphs, part)
        jobs = min(jobs or len(os.sched_getaffinity(0)), len(known))
        if jobs > 1 and len(known) > 8:
            with multiprocessing.get_context("fork").Pool(jobs) as pool:
                got = pool.map(_survey_part, range(len(known)), chunksize=1)
        else:
            got = [_survey_part(i) for i in range(len(known))]
        out = [r for rows in got for r in rows]
    merged: dict = {}               # keys that share entry, tool and group explain their graphs between them
    for r in out:
        if r["key"] in merged:
            m = merged[r["key"]]
            merged[r["key"]] = {"key": r["key"], **{k: m[k] + r[k] for k in ("graphs", "plants", "explained", "beneath", "bare")},
                                "stale": [x for x in m["stale"] if x in r["stale"]]}
        else:
            merged[r["key"]] = r
    return list(merged.values())


def bare_problems(rows: list[dict], part: str) -> list[str]:
    """The keys that share entry, tool and group with one that has graphs and have none themselves."""
    return [f"{k}: no recorded graph " + ("is without its cause" if part == "keys" else "is above the limit of its cause" if part == "beyond" else "shows its disagreement") +
            f"{', only those of another key of its group' * (part != 'beyond')}: key_teeth.py build --add{'' if part == 'keys' else ' --' + part}"
            for r in rows if r["plants"] or part == "beyond" for k in r["bare"]]


def left_out(r: dict, spec: dict, rows=()) -> list[str]:
    """The tools of the entry that the key could meet and does not name in `against`, nor another key of its group among `rows`, those of
    the entry and the tool, that speaks on the same networks (`when`): the two hold their other sides to different values."""
    def apart(b: dict) -> bool:
        everywhere = {*b.get("differs_when", ()), *b.get("undefined_when", ())}
        return bool(b.get("only_on")) or bool(b.get("expect")) and (
            {"directed", "undirected"} <= everywhere or bool(spec.get("requires_weights")) and "weighted" in everywhere) \
            or bool(r.get("when")) and set(r["when"]) <= set(b.get("undefined_when", ()))     # no value where the key speaks
    if "against" not in r or r["tool"] == triage.ANY:
        return []
    named = {o for x in (r, *rows) if x.get("group") == r.get("group") and x.get("when") == r.get("when") for o in x.get("against", ())}
    return [o for o, b in spec["oracles"].items() if o not in named and o != r["tool"]
            and not triage.one_library(o, r["tool"]) and not apart(b or {})]


def stood_in(known: dict, teeth: dict) -> tuple[dict, dict]:
    """The recorded graphs of the defects with the right side's value (the definition oracle's where it is the other side)
    given to each tool a key is against that none of them has a value of: (teeth for survey, {key: those tools})."""
    values, defects, tools = {}, {}, {}
    for r in (r for rs in known.values() for r in rs if r["tool"] != triage.ANY and "against" in r):
        k = key_id(r)
        recs = teeth["defects"].get(k, [])
        for o in r["against"]:
            seen = [x for x in recs if x[2] == triage.DEFINITION] or recs
            if not seen or any(x[2] == o for x in recs):
                continue
            tools.setdefault(k, []).append(o)
            for name, tool, right in seen:
                fresh = "+".join((name, *k.split("/"), o))
                got = teeth["values"][name][r["entry"]]
                values[fresh] = {r["entry"]: {a: v for a, v in got.items() if "/" in a or a in (tool, right)} | {o: got[right]}}
                defects.setdefault(k, []).append([fresh, tool, o])
    graphs = {n: teeth["graphs"][n.split("+")[0]] for n in values}
    return {"graphs": graphs, "values": values, "defects": defects}, tools


def said(row: dict) -> str:
    """Why a key has no teeth, empty when it has."""
    if row["explained"]:
        return f"explains {len(row['explained'])} of {row['plants']} planted gross errors, e.g. {row['explained'][0]}"
    if not row["plants"]:
        return "no graph with its tags on which a plant could be judged (key_teeth.py build)"
    return ""


def problems(rows: list[dict], listed: list[dict], pin: int | None) -> list[str]:
    fails = {r["key"]: said(r) for r in rows if said(r)}
    names = [key_id(x) for x in listed]
    out = [f"{k}: {why}; tie it to its cause (cause, gives, other, same_as: fuzz/causes.py), or list it in {LIST.name}"
           for k, why in sorted(fails.items()) if k not in names]
    out += [f"{LIST.name}: {k} explains no plant by now, or is gone: remove the line" for k in names if k not in fails]
    out += [f"{LIST.name}: {k} is listed twice" for k, n in collections.Counter(names).items() if n > 1]
    if pin != len(listed):
        out.append(f"pins.toml: toothless_keys = {pin}, the list has {len(listed)} lines: " +
                   ("the list may only shrink" if pin is not None and len(listed) > pin else "lower the pin to it"))
    return out


def loose(row: dict) -> str:
    """The plants a key excuses where its defect is at work, by name; `none` without a graph that shows it."""
    return ",".join(sorted({":".join(b.split(":")[1:3]) for b in row["explained"]})) if row["plants"] else "none"


def beyond(row: dict) -> str:
    """The plants a key excuses above the limit of its cause, by name."""
    return ",".join(sorted({"beyond:" + ":".join(b.split(":")[1:3]) for b in row["explained"]}))


def loose_problems(rows: list[dict], listed: list[dict], pin: int | None, over: dict | None = None) -> list[str]:
    """`over`: what each key excuses above the limit of its cause (beyond)."""
    have = {r["key"]: ",".join(filter(None, (loose(r), (over or {}).get(r["key"])))) for r in rows}
    have = {k: v for k, v in have.items() if v}
    said = {key_id(x): x["plants"] for x in listed}
    out = [f"{r['key']}: no longer explains the disagreement of its recorded graph {g}: the key is too narrow, or "
           "the graph out of date (key_teeth.py build --defects)" for r in rows for g in r["stale"]]
    for k, plants in sorted(have.items()):
        if k not in said:
            out.append(f"{k}: excuses other errors where its defect is at work: {plants}; let its cause compute what the "
                       f"tool gives (fuzz/causes.py), or list it in {LOOSE.name} with the reason")
        elif said[k] != plants:
            out.append(f"{LOOSE.name}: {k} excuses {plants}, the list says {said[k]}: tighten the key, or shorten the list")
    out += [f"{LOOSE.name}: {k} excuses nothing by now, or is gone: remove the line" for k in said if k not in have]
    out += [f"{LOOSE.name}: {k} is listed twice" for k, n in collections.Counter(map(key_id, listed)).items() if n > 1]
    out += [f"{LOOSE.name}: {key_id(x)} has no reason" for x in listed if not x["reason"].strip()]
    if pin != len(listed):
        out.append(f"pins.toml: loose_keys = {pin}, the list has {len(listed)} lines: " +
                   ("the list may only shrink" if pin is not None and len(listed) > pin else "lower the pin to it"))
    return out


def loosened(known: dict, ids=FALSE_KEYS) -> dict:
    """The keys `ids` without what ties them to their cause."""
    out: dict = collections.defaultdict(list)
    for (e, t), rs in known.items():
        for r in rs:
            if (e, t, r["group"]) in ids:
                out[(e, t)].append({k: v for k, v in r.items() if k not in TIGHT})
    return out


def manifest_of() -> dict:
    return {e: dict(s, entry=e) for e, s in triage.load_manifest(ROOT / "harness" / "manifest").items()}


def readings_lacking(manifest: dict, teeth: dict) -> dict[tuple[str, str], set[str]]:
    """{(graph, entry): the readings that would judge a tool's declared difference there and have no value recorded}: a
    wrong value beside that tool would come out untested."""
    out: dict = collections.defaultdict(set)
    for g, entries in teeth["values"].items():
        tags = triage.tags_of(teeth["graphs"][g]["meta"])
        for e, sides in entries.items():
            for o, b in manifest.get(e, {}).get("oracles", {}).items():
                if o in sides and triage.documented(b or {}, g, tags):
                    out[g, e] |= {x for x in dmod.same_as((b or {}).get("expect")) if x.startswith("definition/") and x not in sides}
    return {k: v for k, v in out.items() if v}


def with_readings(manifest: dict, teeth: dict) -> dict:
    """The teeth with those values, worked out by the script of the readings; [] where it has none."""
    lacking = readings_lacking(manifest, teeth)
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for g in {g for g, _e in lacking}:
            (root / "in" / g).mkdir(parents=True)
            (root / "in" / g / "edges.csv").write_text("\n".join(teeth["graphs"][g]["edges"]) + "\n")
            (root / "in" / g / "meta.json").write_text(json.dumps(dict(teeth["graphs"][g]["meta"], name=g)))
        names = sorted({x.split("/")[1] for v in lacking.values() for x in v})
        env = dict(os.environ, NETORACLES_FIXTURES_DIR=str(root / "in"), NETORACLES_GOLDEN_DIR=str(root / "out"),
                   NETORACLES_MANIFEST_ONLY=",".join(names))
        if lacking:
            subprocess.run([sys.executable, str(ROOT / "harness/oracles/readings_definition_oracle.py")], env=env, check=True)
        for (g, e), v in lacking.items():
            for x in v:
                got = triage.read_values(root / "out" / "definition" / g / f"{x.split('/')[1]}.csv")
                teeth["values"][g][e][x] = encode(got if got is not None else [])
    return teeth


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check")
    sub.add_parser("readings")
    s = sub.add_parser("survey")
    s.add_argument("--known", type=Path, default=KNOWN)
    b = sub.add_parser("build")
    b.add_argument("packs", nargs="+", type=Path)
    b.add_argument("--add", action="store_true", help="keep the recorded graphs and seek some only for the keys that "
                   "have none by the check")
    b.add_argument("--defects", action="store_true", help="keep the graphs without the causes and rebuild those that show "
                   "the disagreements; with --add only for the keys that have none")
    b.add_argument("--beyond", action="store_true", help="keep the other parts and rebuild the graphs above the limit of a cause")
    a = ap.parse_args(argv)
    manifest = manifest_of()
    known = triage.load_known(a.known if a.cmd == "survey" else KNOWN)
    if a.cmd == "build":
        teeth = json.loads(TEETH.read_text()) if a.add or a.defects or a.beyond else {}
        ids = {key_id(r) for rs in known.values() for r in rs}
        for part in PARTS[2:]:
            teeth[part] = {k: v for k, v in teeth.get(part, {}).items() if k in ids}
        if a.beyond:
            teeth["beyond"] = {}
            TEETH.write_text(text_of(merged(teeth, build_beyond(a.packs, known, manifest))))
            return 0
        part, make = ("defects", build_defects) if a.defects else ("keys", build)
        want, beside = {n for rs in known.values() for n, _r in numbered(rs)}, set()
        if a.add:
            rows = survey(known, manifest, teeth, part)
            want = {n for r in rows for n in r["bare"]}
            beside = {r["key"] for r in rows if r["plants"]}
        elif a.defects:
            teeth["defects"] = {}
        teeth = merged(teeth, make(a.packs, {k: [r for n, r in numbered(rs) if n in want] for k, rs in known.items()}, manifest), beside)
        TEETH.write_text(text_of(teeth))
        return 0
    teeth = json.loads(TEETH.read_text())
    if a.cmd == "readings":
        TEETH.write_text(text_of(with_readings(manifest, teeth)))
        return 0
    rows = survey(known, manifest, teeth)
    if a.cmd == "survey":
        for r in sorted(rows, key=lambda r: (not said(r), r["key"])):
            print(f"{r['key']}\t{r['graphs']}\t{r['plants']}\t{said(r) or 'ok'}")
        print(f"{len(rows)} keys, {sum(bool(said(r)) for r in rows)} without teeth")
        rows = survey(known, manifest, teeth, "defects")
        for r in sorted(rows, key=lambda r: (not loose(r), r["key"])):
            print(f"{r['key']}\t{r['graphs']}\t{r['plants']}\t{loose(r) or 'ok'}")
        print(f"where the defect is at work: {len(rows)} keys, {sum(loose(r) not in ('', 'none') for r in rows)} excuse other "
              f"errors, {sum(loose(r) == 'none' for r in rows)} without a graph")
        return 0
    pins = tomllib.loads((KNOWN / "pins.toml").read_text())
    bad = problems(rows, triage.table(LIST, COLS), pins.get("toothless_keys"))
    at_work = survey(known, manifest, teeth, "defects")
    bad += bare_problems(rows, "keys") + bare_problems(at_work, "defects")
    over = survey(limited(known), manifest, teeth, "beyond")
    bad += loose_problems(at_work, triage.table(LOOSE, LOOSE_COLS), pins.get("loose_keys"), {r["key"]: beyond(r) for r in over})
    bad += [f"{key_id(r)}: leaves out {o}, a tool of the entry: name it in `against`, its values judged by the cause"
            for rs in known.values() for r in rs for o in left_out(r, manifest.get(r["entry"], {"oracles": {}}), rs)]
    bad += bare_problems(over, "beyond")
    bad += [f"{r['key']}: its cause no longer gives up on the recorded graph {g}: build --beyond" for r in over for g in r["stale"]]
    alike, tools = stood_in(known, teeth)
    own = {r["key"]: set(loose(r).split(",")) for r in at_work}      # said above, or listed
    for r in survey(known, manifest, alike, "defects"):
        more = set(filter(None, loose(r).split(","))) - own.get(r["key"], set()) - {"none"}
        if r["stale"] or more:
            bad.append(f"{r['key']}: with the right value given to {', '.join(tools[r['key']])}: " + "; ".join(
                [f"not known on {g}" for g in r["stale"]] + [f"excuses {m}" for m in sorted(more)]))
    bad += [f"{g}: {e} without {', '.join(sorted(v))}, by which a tool's difference there is judged: python3 "
            f"scripts/key_teeth.py readings" for (g, e), v in sorted(readings_lacking(manifest, teeth).items())]
    named = {c for rs in known.values() for r in rs for c in (*triage.cause_names(r), r.get("unjudged"))}
    bad += [f"fuzz/causes.py: no key names the cause {c}" for c in sorted(set(causes.CAUSES) - named)]
    flagged = [r["key"] for r in survey(loosened(known), manifest, teeth) if r["explained"]]
    for k in sorted({"/".join(k) for k in FALSE_KEYS} - set(flagged)):
        bad.append(f"plant: {k} without its cause was not flagged")
    more = [r["key"] for r in survey(loosened(known, LOOSE_KEYS), manifest, teeth, "defects") if r["explained"]]
    for k in sorted({"/".join(k) for k in LOOSE_KEYS} - set(more)):
        bad.append(f"plant: {k} without its cause was not flagged where its defect is at work")
    low = [f"{x}:{r['key']}" for r in rows + at_work for x in r["beneath"]]
    for p in bad:
        print(p)
    print(f"{len(rows)} known keys, {sum(r['plants'] for r in rows)} planted errors, "
          f"{len(triage.table(LIST, COLS))} listed without teeth; {sum(r['plants'] for r in at_work)} more where the defects are "
          f"at work, {len(triage.table(LOOSE, LOOSE_COLS))} keys listed loose; {sum(r['plants'] for r in over)} above the limit of a cause; {sum(map(len, tools.values()))} tools stood in for; plants {len(FALSE_KEYS) + len(LOOSE_KEYS)}, "
          f"flagged {len(flagged) + len(more)}; {len(low)} small errors of a tool lie below the bound of its key ({len({x.split(':')[0] for x in low})} graphs), "
          f"{len(bad)} problems")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
