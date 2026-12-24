#!/usr/bin/env python3
"""Tool-against-tool triage of a fuzz run: every pair of oracles that answered
for the same (graph, entry) is compared, and each disagreement is classified
by the known keys of fuzz/known/.

    python3 fuzz/triage.py DIR [--manifest DIR] [--known DIR] [--out FILE] [--summary FILE]
        [--fail-on unknown,changed,cases]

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
it is listed in differs_on or pending_on); `differs`.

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
    weighted   true: abs, nodes, pairs and cubes are multiples of the largest |weight| of the graph (at least 1)
    nonfinite  the side that may have a NaN, NA or infinity where the other has none:
               "tool" (the blamed one), "other" or "any"
    shape      true: lists of another length, or labels and groups, whose difference has no size

`gives`: [c, ...] (optional) is the whole wrong output the key blames the tool for: beside
`within` it explains the pair only where every value of the tool is one of these constants, so another
wrong output of the tool is not known.

`cause`: NAME (optional) is a property of the graph computed exactly from its edges (CAUSES), without
which the tool cannot differ for the key's reason; a graph without it is not the key's, whatever the size of
the disagreement. A tag of the graph (`when`) says less: the reciprocals of whole numbers may tie, or not.
`same_as`: ORACLE/ENTRY (optional) names the output, on the same graph, that the tool's whole wrong
output must equal (at the entry's tolerance), as `expect` does in the manifest.

Classes: `oracle_bug` (a tool, or the oracle script
that feeds it, gives a wrong value), `convention` (the tool follows another
convention, or the input is outside the measure's domain) and `harness`
(the comparison itself: a tolerance, an undefined value one side does not
declare, an input the two scripts build differently).

A disagreement is `known` when one of its sides is the `tool` of a known key of the entry
whose `against` admits the other side, whose `when` the graph meets and
whose `within` the two values meet, whose `gives`, `cause` and `same_as` hold, and a third side bears the blame out. Without
that last condition a key on x would explain a new bug of y, wherever the two are compared: so for the
pair (x, y) of a key that blames x, the third sides with a value there are asked, the definition oracle
alone where it answered, else every side that is not of the library of x or y (SAME_LIBRARY):

    one agrees with x and not with y      the key is contradicted
    one agrees with y and not with x      the blame is borne out
    the definition oracle agrees with neither   the pair of y with it is a key of its own, triaged there
    none decides                          the key explains the pair only where its `alone` names y,
                                          the sides it was triaged against with nobody else to ask

(y itself the definition oracle: nobody is asked.) The status is `changed` when keys apply and every one of them is
contradicted, `known` when one stands, else `unknown`: a disagreement nobody has triaged.

Silence. A tool that writes nothing on a graph disagrees with nobody, so it has rows of its own:
`stopped` (an oracle script ended in an error or at its time limit there, or this entry of it ended in an error,
scripts.json or status.json of the run; known by a line of fuzz/known/stops.tsv: script, a pattern of its last output, tags, reason) and `silent` (a tool
that answers the entry on some graph of the run wrote nothing on this one, though no script of it
stopped there and the manifest declares nothing; known by fuzz/known/silent.tsv: tool, entry, and the
tags or the size on which it has none). An unlisted one is `unknown`, like an untriaged disagreement.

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
graph is `subspace` (below). An unstable or not runnable case holds for the tool versions it was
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
side that is off the subspace, and triaged as any difference.

Exit status 1 when --fail-on lists a kind that occurred (default: changed
keys and failed cases; `unknown` adds new keys).
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
import tomllib
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

from compare import (BOUNDS, LAW_ALPHA, between_of, canonical, compare, conditioned_of, difference,  # noqa: E402
                     documented, offset_of, power_step_of, power_tol_of, read_edges, read_values, subspace_of, subspace_valid,
                     tolerance, undefined, uniform, weighted_edges)
from runner import declared as dmod  # noqa: E402

KNOWN = HERE / "known"
CASES = HERE / "cases"
CLASSES = ("oracle_bug", "convention", "harness")
ANY = "*"
DEFINITION = "definition"
# Bindings of one library: two of them agreeing are one witness, and neither is one for the other.
SAME_LIBRARY = ({"igraph", "pyigraph"},)
SIDES = ("tool", "other", "any")
PYTHON_SIDES = (DEFINITION, "networkx", "networkit", "rustworkx", "pyigraph", "cdlib")     # no R script writes them
SIZES = ("abs", "rel", "peak", "nodes", "pairs", "cubes")


def lost_ties(n: int, directed: bool, edges: list[tuple[int, int, float]]) -> bool:
    """Whether shortest paths under the lengths 1 / w tie otherwise in double precision than exactly: from
    some source the arcs (u, v) with d(u) + 1 / w = d(v), d the sums a Dijkstra search forms from the source
    on, are not the arcs that satisfy it in rational arithmetic. A tool that compares lengths with == then drops
    a path (1/3 + 1/6 against 1/2) or adds one; without it, it counts the exact paths. Edges of weight 0 are
    no ties and loops lie on no path; a negative weight has no such length (False)."""
    import heapq
    from fractions import Fraction
    if any(w < 0 for *_e, w in edges):
        return False
    edges = [(u, v, w) for u, v, w in edges if u != v and w > 0]
    exact = {w: 1 / Fraction(w) for *_e, w in edges}
    # multiples of one power of two whose sums fit 53 bits add without rounding: nothing is lost
    grid = max((x.denominator for x in exact.values()), default=1)
    if all(x.denominator & (x.denominator - 1) == 0 for x in exact.values()) \
            and n * max(exact.values(), default=0) * grid < 2 ** 53:
        return False
    # lengths as whole numbers of a common unit, where that unit is not absurdly small
    unit = math.lcm(*(x.denominator for x in exact.values()))
    if unit.bit_length() < 2000:
        exact = {w: int(x * unit) for w, x in exact.items()}
    adj: list[list] = [[] for _ in range(n)]
    for u, v, w in edges:
        adj[u].append((v, (1 / w, exact[w])))
        if not directed:
            adj[v].append((u, (1 / w, exact[w])))

    def distances(s: int, k: int) -> dict:
        d = {s: 0 if k else 0.0}
        heap = [(d[s], s)]
        while heap:
            x, u = heapq.heappop(heap)
            if x > d[u]:
                continue
            for v, length in adj[u]:
                y = x + length[k]
                if v not in d or y < d[v]:
                    d[v] = y
                    heapq.heappush(heap, (y, v))
        return d

    def lost(s: int) -> bool:
        d = distances(s, 0)
        # both sets of tight arcs lie among the arcs within rounding of a tie; one such arc a node is no tie
        near = [(u, v, length) for u in d for v, length in adj[u] if d[u] + length[0] <= d[v] * (1 + 1e-9)]
        if len({v for _u, v, _l in near}) == len(near):
            return False
        x = distances(s, 1)
        return any((d[u] + length[0] == d[v]) != (x[u] + length[1] == x[v]) for u, v, length in near)
    return any(lost(s) for s in range(n))


def subset_value_missing(n: int, directed: bool, edges: list[tuple[int, int, float]]) -> bool:
    """Whether an arc leaves an even node for a node whose value, (7 v) % 5, no even node has (the node set
    and the values of the assort_*_subset entries): the arc NetworkX drops (F133). From 9 nodes on the even
    nodes have all five values."""
    held = {(7 * v) % 5 for v in range(0, n, 2)}
    arcs = [(u, v) for u, v, _w in edges] + ([] if directed else [(v, u) for u, v, _w in edges])
    return any(u % 2 == 0 and (7 * v) % 5 not in held for u, v in arcs)


def communicability_rounding(n: int, directed: bool, edges: list[tuple[int, int, float]]) -> float:
    """How far communicability betweenness computed from two matrix exponentials in double precision may lie
    from its exact value on any node, infinite where nothing holds it.

    The measure averages 1 - H_pq / G_pq over the pairs, G = e^A and H the same without the node's edges. The
    exponential of a symmetric A has condition number ||A||_2 in the 2-norm (Higham 2008, Functions of
    Matrices, chapter 10), so a backward stable method leaves eta = n u max(1, ||A||_2) ||e^A||_2 on every element
    of either (||H|| <= ||G||), and the term of a pair moves by at most 2 eta / (G_pq - eta). Where eta reaches
    G_pq, which falls like 1 / d! with the distance d, the tool divides one rounding error by another: its
    value can be anything. G is summed here as a series of non-negative terms, each element accurate."""
    import numpy as np
    a = np.zeros((n, n))
    for u, v, _w in edges:
        if u != v:
            a[u, v] = a[v, u] = 1.0
    if n < 3 or not a.any():
        return 0.0
    norm = float(np.linalg.norm(a, 2))
    if norm > 700:
        return float("inf")         # e^A overflows
    eta = n * 2.0 ** -53 * max(1.0, norm) * math.exp(norm)      # ||e^A||_2 = e^||A||_2: A has no negative element
    joined = a > 0
    while True:
        wider = joined | (joined.astype(float) @ joined > 0)
        if (wider == joined).all():
            break
        joined = wider
    np.fill_diagonal(joined, False)
    g, term, k = np.eye(n), np.eye(n), 0
    while (joined & (g == 0)).any() or (term > 2.0 ** -53 * g).any():
        k += 1
        term = term @ a / k
        g += term
        # the terms left add at most norm^(k + 1) / (k + 1)! (1 + norm / (k + 2) + ...) to any element
        if k > 2 * norm and (joined & (g == 0)).any() and \
                math.exp((k + 1) * math.log(norm) - math.lgamma(k + 2)) * 2 <= eta:
            return float("inf")
    pairs = g[joined]
    if pairs.min() <= eta:
        return float("inf")
    return float((2 * eta / (pairs - eta)).sum()) / ((n - 1) * (n - 2))


# `within = {derived = NAME}`: the largest error of one side, computed from the graph alone
DERIVED = {"communicability_rounding": communicability_rounding}
CAUSES = {"lost_ties": lost_ties, "subset_value_missing": subset_value_missing}


def load_manifest(mdir: Path) -> dict:
    import yaml
    out: dict = {}
    for p in sorted(mdir.glob("*.yaml")):
        if p.stem == "presets":
            continue
        for k, v in (yaml.safe_load(p.read_text()) or {}).items():
            if isinstance(v, dict):
                out[k] = v
    return out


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
            bad = bad_within(r.get("within"))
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
            if r.get("cause", "lost_ties") not in CAUSES:
                raise ValueError(f"{p.name}: {r.get('entry')}/{r.get('tool')}: `cause` is one of {sorted(CAUSES)}")
            s = r.get("same_as")
            if s is not None and (not isinstance(s, str) or s.count("/") != 1 or r.get("tool") == ANY):
                raise ValueError(f"{p.name}: {r.get('entry')}/{r.get('tool')}: `same_as` is ORACLE/ENTRY, of one tool")
            r = dict(r, file=p.name)
            out[(r["entry"], r["tool"])].append(r)
    return out


def gives(r: dict, values) -> bool:
    """Whether the blamed tool's `values` are the wrong output the key names (its `gives`: every
    value one of the constants, nan matching nan); True for a key without it."""
    if r.get("gives") is None:
        return True
    flat = [x for v in values or [] for x in (v if isinstance(v, tuple) else (v,))]
    return bool(flat) and all(any(x == c or (x != x and c != c) for c in r["gives"]) for x in flat)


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


STOP_COLS = ("script", "output", "when", "min_n", "reason")
SILENT_COLS = ("tool", "entry", "when", "min_n", "reason")
TIME_LIMIT = "time limit"       # the `output` of a script that ran out of time
NEVER = "never"                 # the `when` of a tool that answers the entry on no generated graph


def load_silences(kdir: Path = KNOWN) -> tuple[list[dict], dict[tuple[str, str], list[dict]]]:
    """(the known stops, {(tool, entry): the known silences}) of fuzz/known/stops.tsv and silent.tsv."""
    stops = table(kdir / "stops.tsv", STOP_COLS)
    silent: dict = defaultdict(list)
    for r in stops:
        r["output"] = re.compile(r["output"])
    lines = table(kdir / "silent.tsv", SILENT_COLS)
    for r in stops + lines:
        r["when"], r["min_n"] = set(filter(None, r["when"].split(","))), int(r["min_n"] or 0)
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
    if set(w) - {*SIZES, "derived", "weighted", "nonfinite", "shape"}:
        return "has an unknown part"
    if "derived" in w and (w["derived"] not in DERIVED or any(k in w for k in (*SIZES, "weighted", "shape"))):
        return f"has a derived bound that is not one of {sorted(DERIVED)} or stands beside another bound of size"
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
    return set(meta["tags"]) | {"directed" if meta["directed"] else "undirected"}


def pair_outcome(spec, oa, ob, va, vb, graph, tags, a, b, between=None, cond=None, named=None,
                 law_alpha=LAW_ALPHA) -> tuple[str, str]:
    """`between`: the graph's components and rounding bound (compare.between_of) for an entry
    that declares `between_components`: an element of two nodes in different components, exactly
    0, is judged against 0 on each side within that bound (fuzz/compare.py). `cond`: for an entry
    that declares `conditioned`, a function of the two oracles' specs giving the graph's
    per-element pair bounds (compare.conditioned_of, None where the graph leaves none); a pair that differs under the
    tolerance agrees when every element lies within it or within its bound (detail
    "conditioned"). `named(name)`: the values of another oracle on the graph, for a documenting
    side whose `expect` names one (as_declared)."""
    mode = spec.get("compare", "values")
    ma, mb = oa.get("compare", mode), ob.get("compare", mode)
    if ma in BOUNDS or mb in BOUNDS:
        return "bound", ""
    ra, aa = tolerance(spec, oa)
    rb, ab = tolerance(spec, ob)
    ok, detail = compare(va, vb, mode, 2 * max(ra, rb), 2 * max(aa, ab), bool(oa.get("partial")),
                         bool(ob.get("partial")), (a, b), between, law_alpha=law_alpha)
    if ok:
        return "agree", ""
    bounds = cond(oa, ob) if cond is not None and mode == "values" else None
    if bounds is not None:
        ok, detail = compare(va, vb, mode, 2 * max(ra, rb), 2 * max(aa, ab), bool(oa.get("partial")),
                             bool(ob.get("partial")), (a, b), None, bounds)
        if ok:
            return "agree", "conditioned"
    if documented(oa, graph, tags) or documented(ob, graph, tags):
        ok, why = as_declared(spec, (a, oa, va), (b, ob, vb), graph, tags, 2 * max(ra, rb), 2 * max(aa, ab), named)
        if ok:
            return "documented", detail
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


def as_declared(spec, side_a, side_b, graph, tags, rel, abs_, named=None) -> tuple[bool, str]:
    """Whether a pair that differs, with a side whose block documents a difference on the graph,
    differs as that block declares (its `expect`, runner/declared.py; harness/declared.md). A
    documenting side without an `expect` is taken at its word, as before (the blocks without one
    are listed in harness/declared_unchecked.tsv). Where every documenting side has one, the pair
    is documented only when the values fit: the other side's value in a declared form, or the
    output of the oracle `same_as` names (`named(name)`: its values on the graph, None when it
    did not run there, which leaves the pair documented, undecided). (ok, why not)."""
    mode = spec.get("compare", "values")
    base_mode = "values" if mode in BOUNDS else mode
    docs = {n: o for n, o, _v in (side_a, side_b) if documented(o, graph, tags)}
    if any("expect" not in o or graph in o.get("pending_on", []) for o in docs.values()):
        return True, ""
    flats = {n: flat_values(v, base_mode) for n, _o, v in (side_a, side_b)}
    if any(f is None for f in flats.values()) or side_a[1].get("partial") or side_b[1].get("partial"):
        return True, ""
    (na, oa, _va), (nb, ob, _vb) = side_a, side_b
    (fa, sa), (fb, sb) = flats[na], flats[nb]
    if any(dmod.stands_in(o["expect"], flats[n][0]) for n, o in docs.items()):
        return True, ""                # before the lengths are compared: it stands in for a list
    def look(o):
        out = {}
        for nm in dmod.same_as(o["expect"]):
            v = named(nm) if named is not None else None
            f = flat_values(v, base_mode) if isinstance(v, list) else None
            out[nm] = f[0] if f is not None else None
        return out

    if sa != sb:                       # rows of another shape: no element form can hold, but a
        tol = {"abs": abs_, "rel": rel}   # `same_as` compares the side's whole output with the named one
        for n, o in docs.items():
            if any(v is not None and dmod.judgemod._same(flats[n][0], v, tol) for v in look(o).values()):
                return True, ""
        fa, fb = fa + [float(len(sa))], fb + [float(len(sb)), 0.0]
    ok, why = dmod.holds_pair(docs[na]["expect"] if na in docs else None, fa,
                              docs[nb]["expect"] if nb in docs else None, fb,
                              {"abs": abs_, "rel": rel},
                              look(docs[na]) if na in docs else None, look(docs[nb]) if nb in docs else None,
                              base_mode)
    return ok is not False, why


def subspace_pair(spec, oa, ob, va, vb, graph, tags, a, b, sp) -> tuple[str, str]:
    """The outcome of two sides on a graph whose value is not unique (the entry's `uniqueness`,
    compare.subspace_of): `subspace` when both are valid vectors of the leading singular subspace
    (two different answers there are no disagreement), else `documented` (a side's own convention
    difference) or `differs`, naming the side that is off the subspace."""
    bad = []
    for name, o, v in ((a, oa, va), (b, ob, vb)):
        ok, why = subspace_valid(spec, o, sp, v)
        if not ok:
            bad.append(f"{name} {why}")
    if not bad:
        return "subspace", ""
    detail = ("not unique (" + sp.summary()[:120] + "); " + "; ".join(bad))[:300]
    if documented(oa, graph, tags) or documented(ob, graph, tags):
        return "documented", detail
    return "differs", detail


def side_states(spec, graph, tags, vdir: Path, entry: str):
    """{oracle: values | "undefined" | "notrun"} for the oracles of an entry."""
    out = {}
    for o, ospec in (spec.get("oracles") or {}).items():
        if "/" in o:
            continue
        ospec = ospec or {}
        if undefined(ospec, graph, tags):
            out[o] = "undefined"
            continue
        v = read_values(vdir / o / graph / f"{entry}.csv")
        out[o] = "notrun" if v is None else v
    return out


def named_fn(vdir: Path, graph: str, entry: str, st: dict):
    """named(name) for as_declared: the values on `graph` of the oracle a `same_as` names, an
    oracle of the entry (its side) or `oracle/entry` (that oracle's file for another entry)."""
    def named(name: str):
        if "/" not in name:
            v = st.get(name)
            return v if isinstance(v, list) else None
        src, var = name.split("/", 1)
        return read_values(vdir / src / graph / f"{var}.csv")
    return named


def law_pairs(graphs, gdir: Path, vdir: Path, manifest: dict) -> int:
    """The number of seed-sample comparisons (compare: distribution) the run makes: pairs of sides
    with values, over every graph and entry."""
    total = 0
    for g in graphs:
        meta = json.loads((gdir / g / "meta.json").read_text())
        tags = tags_of(meta)
        for entry, spec in manifest.items():
            if spec.get("compare") != "distribution" or not spec.get("oracles") or not applies(spec, meta):
                continue
            k = sum(1 for s in side_states(spec, g, tags, vdir, entry).values() if isinstance(s, list))
            total += k * (k - 1) // 2
    return total


def scripts_of(oracle: str, area: str | None, ran: dict, here: set) -> list[str]:
    """The oracle scripts of the run that write this oracle's values of an entry of the area; none when the
    fuzz does not run the oracle there. `here`: the oracles that wrote a VERSION in the run, the R
    packages the area's R script calls among them."""
    own = f"{oracle}_oracle.py"
    if own in ran:
        return [own]
    out = [s for s in (f"{area}_{oracle}_oracle.py",) if s in ran]
    if f"r_{area}.R" in ran and oracle in here and oracle not in PYTHON_SIDES:
        out.append(f"r_{area}.R")
    return out


def stop_rows(ran: dict, metas: dict, stops: list[dict]) -> list[dict]:
    """One row per script and graph on which the script ended in an error or at its time limit (entry "-"),
    and one per entry of it that ended in an error while the others ran."""
    out = []
    for s, rec in sorted(ran.items()):
        ends = [(e["graph"], e.get("entry", "-"), e["tail"]) for e in rec.get("errors", [])]
        ends += [(g, "-", TIME_LIMIT) for g in rec.get("timeouts", [])]
        for g, entry, tail in ends:
            if g not in metas:
                continue
            tags, n = tags_of(metas[g]), metas[g]["n"]
            hit = [r for r in stops if r["script"] in (s, ANY) and meets(r, tags, n)
                   and (r["output"].pattern == TIME_LIMIT) == (tail == TIME_LIMIT) and r["output"].search(tail)]
            out.append({"graph": g, "script": s, "entry": entry, "output": tail[-200:],
                        "status": "known" if hit else "unknown"})
    return out


def silence_rows(quiet: list[tuple], wrote: set, metas: dict, silent: dict, stopped: dict, ran: dict,
                 areas: dict, too_large: set, here: set) -> list[dict]:
    """One row per (graph, entry, tool) with no value and no declaration: `stopped` when a script of the
    tool stopped on the graph (the stop's own status), `too large` when the run left the value out of the pack,
    else `silent` (known by a line of silent.tsv)."""
    out = []
    for g, e, o in quiet:
        mine = scripts_of(o, areas.get(e), ran, here)
        if not mine:
            continue            # no script of the tool runs in the fuzz (run.py SKIP_AREAS)
        at = [stopped[(s, g, x)] for s in mine for x in ("-", e) if (s, g, x) in stopped]
        if at:
            how, status = "stopped", "known" if "unknown" not in at else "unknown"
        elif f"{o}/{g}/{e}.csv" in too_large:
            how, status = "too large", "known"
        else:
            how = "silent" if (o, e) in wrote else "never"
            lines = [r for r in silent.get((o, e), []) if NEVER in r["when"] or how == "silent"]
            status = "known" if any(meets(r, tags_of(metas[g]) | {NEVER}, metas[g]["n"]) for r in lines) else "unknown"
        out.append({"graph": g, "entry": e, "tool": o, "how": how, "status": status})
    return out


def triage(root: Path, manifest: dict, known: dict, silences=None, ran: dict | None = None,
           too_large=(), areas: dict | None = None) -> dict:
    """`ran` ({script: its errors and timeouts}, scripts.json of the pack), `too_large` and `areas` ({entry: its
    manifest file}) are what the silence of a tool is judged by; without `ran` it is not judged."""
    gdir, vdir = root / "graphs", root / "values"
    graphs = sorted(p.name for p in gdir.iterdir() if (p / "meta.json").exists())
    # The laws of a run are one family: each pair is tested at LAW_ALPHA over the number of
    # seed-sample pairs (Bonferroni; Holm within a pair), so the run raises a false alarm on a
    # law with probability at most LAW_ALPHA, however many graphs it draws (fuzz.md, Seed samples).
    law_alpha = LAW_ALPHA / max(1, law_pairs(graphs, gdir, vdir, manifest))
    counts: dict[str, int] = defaultdict(int)
    sides: dict[str, int] = defaultdict(int)
    keys: dict[tuple[str, str, str], dict] = {}
    rows: list[dict] = []
    per_graph: dict[str, list[dict]] = defaultdict(list)
    states: dict[tuple[str, str], dict] = {}
    subspace: dict[tuple[str, str], int] = defaultdict(int)
    metas: dict[str, dict] = {}
    quiet, wrote = [], set()
    for g in graphs:
        meta = metas[g] = json.loads((gdir / g / "meta.json").read_text())
        tags = tags_of(meta)
        blocks: dict = {}
        for entry, spec in manifest.items():
            if not spec.get("oracles") or not applies(spec, meta):
                continue
            st = side_states(spec, g, tags, vdir, entry)
            between = None
            if spec.get("between_components"):
                kind = spec["between_components"]
                if kind not in blocks:
                    blocks[kind] = between_of(spec, meta["n"], read_edges((gdir / g / "edges.csv").read_text()),
                                              meta["directed"])
                between = blocks[kind]
            sub = None
            if spec.get("uniqueness"):
                kind = ("uniqueness", (spec.get("params") or {}).get("loops", "twice"))
                if kind not in blocks:
                    blocks[kind] = subspace_of(spec, meta["n"], read_edges((gdir / g / "edges.csv").read_text()),
                                               meta["directed"])
                sub = blocks[kind]
            if g.startswith("case-"):
                states[(g, entry)] = dict(st)
            for o, s in st.items():
                sides["values" if isinstance(s, list) else s] += 1
                if isinstance(s, list):
                    wrote.add((o, entry))
                elif s == "notrun":
                    quiet.append((g, entry, o))
            have = sorted(o for o, s in st.items() if isinstance(s, list))
            outcomes = {}
            for i, a in enumerate(have):
                for b in have[i + 1:]:
                    oa = (spec["oracles"][a] or {})
                    ob = (spec["oracles"][b] or {})
                    if sub is not None:
                        outcomes[(a, b)] = subspace_pair(spec, oa, ob, st[a], st[b], g, tags, a, b, sub)
                    else:
                        outcomes[(a, b)] = pair_outcome(spec, oa, ob, st[a], st[b], g, tags, a, b, between,
                                                        cond_of(gdir / g, meta, spec, blocks),
                                                        named_fn(vdir, g, entry, st), law_alpha)
            for (a, b), (oc, detail) in outcomes.items():
                counts[oc] += 1
                if oc == "subspace":
                    subspace[(g, entry)] += 1
                if detail == "conditioned":
                    counts["agree under a conditioned bound"] += 1
                if oc in ("agree", "bound", "subspace"):
                    continue
                row = {"graph": g, "entry": entry, "a": a, "b": b, "outcome": oc, "detail": detail,
                       "status": "-", "class": "-", "group": "-"}
                if oc == "documented":
                    row["documented_by"] = [o for o in (a, b)
                                            if documented(spec["oracles"][o] or {}, g, tags)]
                if oc == "differs":
                    oa, ob = spec["oracles"][a] or {}, spec["oracles"][b] or {}
                    size = within_fn((a, b), st[a], st[b], spec.get("compare", "values"),
                                     bool(oa.get("partial")), bool(ob.get("partial")), between,
                                     top_weight(gdir / g, meta, blocks), meta["n"], derived_fn(gdir / g, meta, blocks))
                    cause = cause_fn(gdir / g, meta, blocks)
                    named = named_fn(vdir, g, entry, st)
                    status, recs = resolve(known, entry, a, b, outcomes, st, tags, lambda r: (
                        size(r) and cause(r) and equals_named(r, st.get(r["tool"]), named, spec)))
                    row["status"] = status
                    row["class"] = ",".join(sorted({r["class"] for r in recs})) or "-"
                    row["group"] = ",".join(sorted({r["group"] for r in recs})) or "-"
                    row["blamed"] = sorted({r["tool"] for r in recs})
                    k = keys.setdefault((entry, a, b), {"entry": entry, "a": a, "b": b, "count": 0, "status": {},
                                                        "_seen": {}})
                    k["count"] += 1
                    k["status"][status] = k["status"].get(status, 0) + 1
                    seen = k["_seen"].setdefault(status, {"graphs": [], "detail": detail, "class": row["class"],
                                                          "group": row["group"], "tags": sorted(tags)})
                    if len(seen["graphs"]) < 5:
                        seen["graphs"].append(g)
                    seen["tags"] = sorted(set(seen["tags"]) & tags)
                rows.append(row)
                per_graph[g].append(row)
    for k in keys.values():
        st = k["status"]
        k["key_status"] = "changed" if st.get("changed") else ("unknown" if st.get("unknown") else "known")
        # the graphs, tags and detail of a line are those of the rows that give the key its status, not of rows
        # a known key explains
        k.update(k.pop("_seen")[k["key_status"]])
    return {"graphs": len(graphs), "pairs": dict(sorted(counts.items())), "sides": dict(sorted(sides.items())),
            "keys": sorted(keys.values(), key=lambda k: (k["entry"], k["a"], k["b"])),
            "rows": rows, "cases": check_cases(graphs, per_graph, known, states, subspace, tool_versions(vdir),
                                                {e: tolerance(s, {}) for e, s in manifest.items()})
            + check_witnesses(graphs, per_graph, manifest, states),
            **silence(quiet, wrote, metas, silences or ([], {}), ran, areas or {}, set(too_large),
                      set(tool_versions(vdir)))}


def silence(quiet, wrote, metas, silences, ran, areas, too_large, here) -> dict:
    """The rows of `stop_rows` and `silence_rows`, and `silences`: their counts per (entry, tool, how) and per
    script and last line of its output, unknown ones with up to five graphs."""
    if ran is None:
        return {"silent_rows": [], "stops": [], "silences": []}
    stops, silent = silences
    srows = stop_rows(ran, metas, stops)
    stopped = {(r["script"], r["graph"], r["entry"]): r["status"] for r in srows}
    qrows = silence_rows(quiet, wrote, metas, silent, stopped, ran, areas, too_large, here)
    keys: dict[tuple, dict] = {}
    for r in qrows:
        k = keys.setdefault((r["entry"], r["tool"], r["how"], r["status"]),
                            {"entry": r["entry"], "tool": r["tool"], "how": r["how"], "status": r["status"],
                             "count": 0, "graphs": []})
        k["count"] += 1
        if len(k["graphs"]) < 5:
            k["graphs"].append(r["graph"])
    return {"silent_rows": qrows, "stops": srows, "silences": [keys[k] for k in sorted(keys)]}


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
            cache[k] = conditioned_of(spec, meta["n"], (gpath / "edges.csv").read_text(), meta["directed"],
                                      (oa, ob))
        return cache[k]
    return cond


def top_weight(gpath: Path, meta: dict, cache: dict) -> float:
    """The largest |weight| of the graph, at least 1."""
    if "top" not in cache:
        ws = weighted_edges((gpath / "edges.csv").read_text()) if meta["weighted"] else []
        cache["top"] = max([1.0, *(abs(w) for *_e, w in ws)])
    return cache["top"]


def cause_fn(gpath: Path, meta: dict, cache: dict):
    """has(key): whether the graph has the key's `cause` (True for a key without one), computed once a graph."""
    def has(r: dict) -> bool:
        c = r.get("cause")
        if c is None:
            return True
        if ("cause", c) not in cache:
            edges = weighted_edges((gpath / "edges.csv").read_text())
            cache[("cause", c)] = CAUSES[c](meta["n"], bool(meta["directed"]), edges)
        return cache[("cause", c)]
    return has


def derived_fn(gpath: Path, meta: dict, cache: dict):
    """bound(name): the bound DERIVED[name] gives on the graph, computed once a graph."""
    def bound(name: str) -> float:
        if ("derived", name) not in cache:
            edges = weighted_edges((gpath / "edges.csv").read_text())
            cache[("derived", name)] = DERIVED[name](meta["n"], bool(meta["directed"]), edges)
        return cache[("derived", name)]
    return bound


def equals_named(r: dict, values, named, spec: dict) -> bool:
    """Whether the tool's `values` are the output the key's `same_as` names (True for a key without it)."""
    if r.get("same_as") is None:
        return True
    want = named(r["same_as"])
    tol = {k: float(v) for k, v in (spec.get("tolerance") or {}).items()}
    return isinstance(values, list) and want is not None and compare(
        values, want, spec.get("compare", "values"), tol.get("rel", 0.0), tol.get("abs", 0.0))[0]


def within_fn(names, va, vb, mode, pa=False, pb=False, between=None, top=1.0, n=0, derived=None):
    """fits(key): whether the two values of the sides `names` differ by no more than the key's `within`.
    `derived`: a function of a name of DERIVED giving that bound on the graph; without it a key with such a
    bound explains nothing."""
    sizes: dict[float, dict] = {}

    def fits(r: dict) -> bool:
        w = r["within"]
        rel = float(w.get("rel", 0))
        if rel not in sizes:
            sizes[rel] = difference(va, vb, mode, pa, pb, between, rel)
        d = sizes[rel]
        if d["shape"]:
            return bool(w.get("shape"))
        blamed = None if r["tool"] == ANY else names.index(r["tool"])
        room = None
        if "derived" in w:
            room = derived(w["derived"]) if derived else 0.0
            if any(d["nonfinite"]) and room < float("inf"):
                return False        # rounding leaves every ratio a number there
        for i, odd in enumerate(d["nonfinite"]):
            side = "any" if blamed is None else "tool" if i == blamed else "other"
            if odd and w.get("nonfinite") not in ("any", side):
                return False
        if room is not None:
            return d["excess"] <= 2 * room      # each side within it
        if isinstance(w.get("abs"), list):
            return len(d["columns"]) == len(w["abs"]) and all(x <= y for x, y in zip(d["columns"], w["abs"]))
        peak = min(d["peak"]) if blamed is None else d["peak"][1 - blamed]
        unit = top if w.get("weighted") else 1.0
        flat = sum(float(w.get(k, 0)) * n ** p for p, k in enumerate(("abs", "nodes", "pairs", "cubes")))
        return d["excess"] <= flat * unit + float(w.get("peak", 0)) * peak
    return fits


def one_library(a: str, b: str) -> bool:
    return any({a, b} <= lib for lib in SAME_LIBRARY)


def blame(r: dict, other: str, outcomes: dict, witnesses: list[str]) -> str:
    """Whether a third side bears out that the key's tool is at fault on this pair and not `other`:
    `borne out`, `contradicted` or `open` (the module docstring)."""
    t = r["tool"]
    if t == ANY or other == DEFINITION:
        return "borne out"
    if DEFINITION in witnesses and t != DEFINITION:
        asked = [DEFINITION]
    else:
        asked = [w for w in witnesses if w not in (t, other) and not one_library(w, t) and not one_library(w, other)]

    def agrees(x, y):
        return outcomes.get(tuple(sorted((x, y))), ("",))[0] == "agree"
    votes = {(agrees(w, t), agrees(w, other)) for w in asked}
    if (True, False) in votes:
        return "contradicted"
    if (False, True) in votes or (asked == [DEFINITION] and t != DEFINITION and (True, True) not in votes):
        return "borne out"
    return "borne out" if other in r.get("alone", ()) else "open"


def resolve(known, entry, a, b, outcomes, st, tags=frozenset(), fits=None) -> tuple[str, list[dict]]:
    """(status, the known keys that explain the pair) for a disagreement. `fits(key)` says
    whether the pair's values lie within the key's `within`."""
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
            if against is None or other in against:
                recs.append(r)
    witnesses = [o for o, s in st.items() if isinstance(s, list)]
    said = [(r, blame(r, b if r["tool"] == a else a, outcomes, witnesses)) for r in recs]
    standing = [r for r, how in said if how == "borne out"]
    if standing:
        return "known", standing
    if said and all(how == "contradicted" for _r, how in said):
        return "changed", recs
    return "unknown", []


def tool_versions(vdir: Path) -> dict[str, str]:
    """{oracle: the version line it wrote with the values}"""
    return {p.parent.name: p.read_text().strip() for p in sorted(vdir.glob("*/VERSION"))}


def excuses(known: dict, silent: dict, cases: Path) -> dict[str, int]:
    """How many keys, cases and silences excuse without a comparison (fuzz/known/pins.toml)."""
    specs = [load_case(p) for p in sorted(cases.glob("*/case.json"))]
    return {"unstable_cases": sum(1 for c in specs if c.get("unstable")),
            "not_runnable_cases": sum(1 for c in specs if c.get("not_runnable")),
            "alone_keys": sum(1 for ks in known.values() for k in ks if k.get("alone")),
            "open_silences": sum(1 for ls in silent.values() for r in ls if r["reason"].startswith("open:"))}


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
    return check_pins(excuses(load_known(kdir), load_silences(kdir)[1], cases or CASES), pins)


def versions_moved(case: dict, versions: dict) -> str:
    """The tools of the case's `versions` that wrote with another version than the one it was measured with."""
    return ", ".join(f"{t} {versions.get(t, 'absent')!r}, measured with {v!r}"
                     for t, v in sorted(case.get("versions", {}).items()) if versions.get(t) != v)


def excused(case: dict, entry: str, sides: dict, rows: list[dict], versions: dict, tol: tuple[float, float]) -> str | None:
    """The result of an unstable or not runnable case that did not reproduce, None when neither reason holds.
    `sides`: {oracle: its values, or why it has none}; `rows`: every disagreement of the entry on the graph."""
    others = {o: s for o, s in sides.items() if o != case["tool"]}
    if case.get("not_runnable") and isinstance(sides.get(case["tool"]), list) \
            and others and not any(isinstance(s, list) for s in others.values()):
        kind, why = "not runnable", case["not_runnable"]
        want = [tuple(map(float, x)) if isinstance(x, list) else float(x) for x in case["value"][entry]]
        ok, detail = compare(sides[case["tool"]], want, "values", *tol, False, False, (case["tool"], "the case"))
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
    if case.get("not_runnable") and set(case.get("value", {})) != set(entries):
        raise ValueError(f"{path.parent.name}: not runnable without the `value` the tool gives on {entries}")
    return case


def check_cases(graphs, per_graph, known, states=None, subspace=None, versions=None, tols=None) -> list[dict]:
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
                hit += [r for r in rows if r["outcome"] == "documented"
                        and case["tool"] in r.get("documented_by", [])]
            sides = (states or {}).get((g, case["entry"]), {})
            reason = None if hit else excused(case, entry, sides, [r for r in per_graph.get(g, []) if r["entry"] == entry],
                                              versions or {}, (tols or {}).get(entry, (0.0, 0.0)))
            if hit:
                res = "reproduced"
            elif reason is not None:
                res = reason
            elif case.get("not_unique") and (subspace or {}).get((g, case["entry"]), 0) > 0 and not rows:
                res = "not unique: " + case["not_unique"]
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


def check_witnesses(graphs, per_graph, manifest: dict, states=None) -> list[dict]:
    """One case line per witness of the manifest whose graph is in the run: reproduced when the
    oracle differs there from another side, documented by its own block (and as its `expect`
    declares, where it has one: pair_outcome)."""
    out = []
    wit = witnesses(manifest)
    for g in graphs:
        for entry, o in wit.get(g[len("case-"):], []) if g.startswith("case-") else []:
            rows = [r for r in per_graph.get(g, []) if r["entry"] == entry and o in (r["a"], r["b"])]
            hit = [r for r in rows if r["outcome"] == "documented" and o in r.get("documented_by", [])]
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
    return case["result"] == "reproduced" or case["result"].startswith(("not runnable:", "unstable:", "not unique:"))


def areas_of(mdir: Path) -> dict[str, str]:
    """{entry: the manifest file it is in, without its suffix}"""
    import yaml
    return {k: p.stem for p in sorted(mdir.glob("*.yaml")) if p.stem != "presets"
            for k, v in (yaml.safe_load(p.read_text()) or {}).items() if isinstance(v, dict)}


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
            lines.append(f"SILENT {s['entry']} | {s['tool']} x{s['count']} ({s['how']}; e.g. {s['graphs'][0]})")
    for c in cases:
        if c["result"] != "reproduced":
            lines.append(f"CASE {c['case']}: {c['result']}")
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("dir")
    ap.add_argument("--manifest", default=None)
    ap.add_argument("--known", default=str(KNOWN))
    ap.add_argument("--out", default=None, help="triage.json")
    ap.add_argument("--summary", default=None, help="append the summary to this file (markdown)")
    ap.add_argument("--fail-on", default="changed,cases")
    a = ap.parse_args(argv)
    root = Path(a.dir)
    mdir = Path(a.manifest) if a.manifest else (root / "manifest" if (root / "manifest").exists()
                                                 else ROOT / "harness" / "manifest")
    ran, large = run_info(root)
    kdir = Path(a.known)
    res = triage(root, load_manifest(mdir), load_known(kdir), load_silences(kdir), ran, large, areas_of(mdir))
    text = summary(res)
    print(text)
    if a.out:
        Path(a.out).write_text(json.dumps(res, indent=1, sort_keys=True) + "\n")
    if a.summary:
        with open(a.summary, "a") as f:
            f.write("```\n" + text + "\n```\n")
    fail = set(a.fail_on.split(",")) if a.fail_on else set()
    bad = (("unknown" in fail and any(k["key_status"] == "unknown" for k in res["keys"]))
           or ("changed" in fail and any(k["key_status"] == "changed" for k in res["keys"]))
           or ("unknown" in fail and any(s["status"] == "unknown" for s in res["silences"] + res["stops"]))
           or ("cases" in fail and not all(passed(c) for c in res["cases"])))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
