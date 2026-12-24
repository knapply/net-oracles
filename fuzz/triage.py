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
any), `when`: graph tags of which the graph must carry at least one
(default any graph), and `within`: {rel, abs}, the size of the
disagreement the key explains (default any size): a key bound by `within`
explains the pair only where the two sides differ by at most abs + rel *
max(|a|, |b|) element by element, so a disagreement that grows past the
size recorded is no longer known. `gives`: [c, ...] (optional) is the whole
wrong output the key blames the tool for: it explains the pair only where every
value of the tool is one of these constants, so another wrong output of the
tool is not known. Classes: `oracle_bug` (a tool, or the oracle script
that feeds it, gives a wrong value), `convention` (the tool follows another
convention, or the input is outside the measure's domain) and `harness`
(the comparison itself: a tolerance, an undefined value one side does not
declare, an input the two scripts build differently). A disagreement is
`known` when one of its sides is the `tool` of a known key of the entry
whose `against` admits the other side, whose `when` the graph meets and
whose `within` the two values meet and whose `gives` the tool's values meet; it
is `changed` when every such key is contradicted on that graph: the key
blames a tool other than the definition oracle, and the definition oracle
answered there and agrees with the blamed tool. Anything else is
`unknown`: a disagreement nobody has triaged.

Cases. A graph `case-<name>` comes from fuzz/cases/<name>/; its case.json
names the entry (and, in `also`, further entries the same graph checks),
the tool and the class it reproduces. The case passes when
that tool disagrees there with another side, known with that class (a
case of a `*` key: any two sides), or documented by that tool's own
manifest block (a key the manifest declares as well). A case
may instead carry a reason it cannot be compared between tools:
`not_runnable` passes when the tool is the only side with a value (the
others decline the input), `unstable` when every side has a value (the
value is not unique, or the tool's answer is not reproducible from run to run,
so the tools may or may not differ),
`not_unique` when the entry declares `uniqueness` and every pair of sides on the
graph is `subspace` (below).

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
import sys
import tomllib
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

from compare import (BOUNDS, LAW_ALPHA, between_of, canonical, compare, conditioned_of, documented,  # noqa: E402
                     power_step_of, power_tol_of, read_edges, read_values, subspace_of, subspace_valid, tolerance,
                     undefined, uniform)
from runner import declared as dmod  # noqa: E402

KNOWN = HERE / "known"
CASES = HERE / "cases"
CLASSES = ("oracle_bug", "convention", "harness")
ANY = "*"
DEFINITION = "definition"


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


def load_known(kdir: Path = KNOWN) -> dict[tuple[str, str], list[dict]]:
    """{(entry, tool): [key records]} from every TOML file of kdir."""
    out: dict = defaultdict(list)
    for p in sorted(kdir.glob("*.toml")):
        for r in tomllib.loads(p.read_text()).get("key", []):
            if r.get("class") not in CLASSES:
                raise ValueError(f"{p.name}: {r.get('entry')}/{r.get('tool')}: class {r.get('class')!r}")
            if not isinstance(r.get("when", []), list):
                raise ValueError(f"{p.name}: {r.get('entry')}/{r.get('tool')}: `when` is not a list")
            w = r.get("within")
            if w is not None and not (isinstance(w, dict) and set(w) <= {"rel", "abs"} and w
                                      and all(isinstance(x, (int, float)) and x >= 0 for x in w.values())):
                raise ValueError(f"{p.name}: {r.get('entry')}/{r.get('tool')}: `within` is not {{rel, abs}}")
            for f in ("gives", "against_gives"):
                c = r.get(f)
                if c is not None and not (isinstance(c, list) and c and r.get("tool") != ANY
                                          and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in c)):
                    raise ValueError(f"{p.name}: {r.get('entry')}/{r.get('tool')}: `{f}` is a list of numbers, of one tool")
            why = scope_problem(r)
            if why:
                raise ValueError(f"{p.name}: {r.get('entry')}/{r.get('tool')}: {why}")
            r = dict(r, file=p.name)
            out[(r["entry"], r["tool"])].append(r)
    return out


def gives(r: dict, values, field: str = "gives") -> bool:
    """Whether the blamed tool's `values` are the wrong output the key names (its `gives`: every
    value one of the constants, nan matching nan); True for a key without it. `against_gives` asks
    the same of the other side: [nan] is a key that holds only where that side has no value, so it
    cannot excuse a wrong number."""
    if r.get(field) is None:
        return True
    flat = [x for v in values or [] for x in (v if isinstance(v, tuple) else (v,))]
    return bool(flat) and all(any(x == c or (x != x and c != c) for c in r[field]) for x in flat)


def scope_problem(r: dict) -> str:
    """Why a key says too little about what it excuses, or '' (scripts/known_bugs.py holds the
    same rule): none of `when`, `against`, `within`, or a key for every side with `against` alone."""
    if not any(r.get(s) for s in ("when", "against", "within")):
        return "no when, against or within: it would excuse every disagreement of the tool on the measure"
    if r.get("tool") == ANY and not (r.get("when") or r.get("within")):
        return "a key for every side needs when or within (against names sides other than the tool)"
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


def triage(root: Path, manifest: dict, known: dict) -> dict:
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
    for g in graphs:
        meta = json.loads((gdir / g / "meta.json").read_text())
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
                states[(g, entry)] = {o: ("values" if isinstance(v, list) else v) for o, v in st.items()}
            for s in st.values():
                sides["values" if isinstance(s, list) else s] += 1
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
                    size = within_fn(st[a], st[b], spec.get("compare", "values"),
                                     bool(oa.get("partial")), bool(ob.get("partial")), between)
                    status, recs = resolve(known, entry, a, b, outcomes, st, tags, size)
                    row["status"] = status
                    row["class"] = ",".join(sorted({r["class"] for r in recs})) or "-"
                    row["group"] = ",".join(sorted({r["group"] for r in recs})) or "-"
                    row["blamed"] = sorted({r["tool"] for r in recs})
                    k = keys.setdefault((entry, a, b), {
                        "entry": entry, "a": a, "b": b, "count": 0, "graphs": [], "detail": detail,
                        "status": {}, "class": row["class"], "group": row["group"], "tags": None})
                    k["count"] += 1
                    k["status"][status] = k["status"].get(status, 0) + 1
                    if len(k["graphs"]) < 5:
                        k["graphs"].append(g)
                    k["tags"] = sorted(tags) if k["tags"] is None else sorted(set(k["tags"]) & tags)
                rows.append(row)
                per_graph[g].append(row)
    for k in keys.values():
        st = k["status"]
        k["key_status"] = "changed" if st.get("changed") else ("unknown" if st.get("unknown") else "known")
    return {"graphs": len(graphs), "pairs": dict(sorted(counts.items())), "sides": dict(sorted(sides.items())),
            "keys": sorted(keys.values(), key=lambda k: (k["entry"], k["a"], k["b"])),
            "rows": rows, "cases": check_cases(graphs, per_graph, known, states, subspace)
            + check_witnesses(graphs, per_graph, manifest, states)}


def cond_of(gpath: Path, meta: dict, spec: dict, cache: dict):
    """None for an entry without `conditioned`, else a function giving compare.conditioned_of of the
    graph, computed once per graph, kind, parameters and the sides' power_tol and power_step (only when a pair
    differs under the tolerance)."""
    if not spec.get("conditioned"):
        return None

    def cond(oa=None, ob=None):
        tols = (power_tol_of(oa), power_tol_of(ob), power_step_of(oa), power_step_of(ob))
        k = ("conditioned", spec["conditioned"], json.dumps(spec.get("params") or {}, sort_keys=True), tols)
        if k not in cache:
            cache[k] = conditioned_of(spec, meta["n"], (gpath / "edges.csv").read_text(), meta["directed"],
                                      (oa, ob))
        return cache[k]
    return cond


def within_fn(va, vb, mode, pa=False, pb=False, between=None):
    """fits(key): whether the two values differ by no more than the key's `within`."""
    def fits(r: dict) -> bool:
        w = r.get("within")
        if w is None:
            return True
        return compare(va, vb, mode, float(w.get("rel", 0)), float(w.get("abs", 0)), pa, pb,
                       between=between)[0]
    return fits


def resolve(known, entry, a, b, outcomes, st, tags=frozenset(), fits=None) -> tuple[str, list[dict]]:
    """(status, the known keys that explain the pair) for a disagreement. `fits(key)` says
    whether the pair's values lie within the key's `within` (a key with `within` explains
    nothing when it is not given)."""
    recs = []
    for side, other in ((a, b), (b, a), (ANY, None)):
        for r in known.get((entry, side), []):
            against = r.get("against")
            if r in recs or "when" in r and not set(r["when"]) & set(tags):
                continue
            if "within" in r and not (fits is not None and fits(r)):
                continue
            if not gives(r, st.get(side)) or not gives(r, st.get(other), "against_gives"):
                continue
            if against is None or other in against:
                recs.append(r)
    if not recs:
        return "unknown", []
    standing = []
    for r in recs:
        t = r["tool"]
        if t != DEFINITION and t != ANY and isinstance(st.get(DEFINITION), list) and DEFINITION not in (a, b):
            pair = tuple(sorted((t, DEFINITION)))
            if outcomes.get(pair, ("",))[0] == "agree":
                continue                      # the definition sides with the blamed tool
        standing.append(r)
    if not standing:
        return "changed", recs
    return "known", standing


def check_cases(graphs, per_graph, known, states=None, subspace=None) -> list[dict]:
    out = []
    for g in graphs:
        if not g.startswith("case-"):
            continue
        cpath = CASES / g[len("case-"):] / "case.json"
        if not cpath.exists():
            continue
        base = json.loads(cpath.read_text())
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
            others = {o: s for o, s in sides.items() if o != case["tool"]}
            if hit:
                res = "reproduced"
            elif case.get("not_runnable") and sides.get(case["tool"]) == "values" \
                    and others and all(s != "values" for s in others.values()):
                res = "not runnable: " + case["not_runnable"]
            elif case.get("unstable") and sides and all(s == "values" for s in sides.values()):
                res = "unstable: " + case["unstable"]
            elif case.get("not_unique") and (subspace or {}).get((g, case["entry"]), 0) > 0 and not rows:
                res = "not unique: " + case["not_unique"]
            elif rows:
                res = "not reproduced: " + "; ".join(sorted({f"{r['a']}/{r['b']} {r['outcome']} {r['status']}"
                                                             for r in rows}))
            else:
                res = "not reproduced: no disagreement of the tool (it agrees, or a side did not run)"
            if res.startswith("not reproduced") and sides:
                res += " [sides: " + ", ".join(f"{o} {s}" for o, s in sorted(sides.items())) + "]"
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
                    res += " [sides: " + ", ".join(f"{k} {s}" for k, s in sorted(sides.items())) + "]"
            out.append({"case": g, "entry": entry, "tool": o, "class": "witness", "group": "-", "result": res,
                        "against": sorted({r["b"] if r["a"] == o else r["a"] for r in hit})})
    return out


def passed(case: dict) -> bool:
    return case["result"] == "reproduced" or case["result"].startswith(("not runnable:", "unstable:", "not unique:"))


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
            lines.append(f"{k['key_status'].upper()} {k['entry']} | {k['a']} | {k['b']} x{k['count']} "
                         f"[{','.join(k['tags'] or [])}] {k['detail'][:140]} (e.g. {k['graphs'][0]})")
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
    res = triage(root, load_manifest(mdir), load_known(Path(a.known)))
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
           or ("cases" in fail and not all(passed(c) for c in res["cases"])))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
