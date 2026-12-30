#!/usr/bin/env python3
"""Documented differences held to what they declare (harness/declared.md).

    python3 scripts/declared.py check [--tables DIR]   # fail on a declaration that is not what it says
    python3 scripts/declared.py list                   # the lines of harness/declared_unchecked.tsv, from the tree

A manifest oracle block that declares a convention difference (`differs_when` tags, `differs_on`
fixtures, with its `reason`) is a declaration. On every fixture it covers, the block's reference
output is read from harness/golden/ and compared with the established value there: the definition
oracle's when it has a value on the fixture, else every other side that has one (class `value`,
another library; scripts/agreement.py's rule for a unit). Where none exists, the forms of `expect`
that read no established value are tested on the tool's answer alone (cells_alone_holds): `property`,
that object check on the graph; `same_as` a reading of the tool in another entry. `check` fails on:

  not the declared difference   the block has an `expect` (runner/declared.py) and its output on a
                                covered fixture fits neither the established value nor a form of
                                it, or has not the property
  no expect                     the block has no `expect` and is not listed in
                                harness/declared_unchecked.tsv; a listed block that has one by now,
                                or is gone; more lines than harness/declared_pin.toml allows
                                (`unchecked`, which may only fall), or fewer (lower the pin)
  a tag that never differs      the block has `differs_when`, and on every tagged fixture with an
                                established value its output agrees: narrow the tags, drop them, or
                                name in `witness` a graph of fuzz/cases/ that carries a tag and on
                                which the fuzz lane must find the difference (fuzz/triage.py)
  a bound without its network   a `within` lists its networks (`only_on`), and on one of them the tool agrees at the
                                row's own tolerance, fits another form of the block, or has nothing to be
                                compared with: nothing there needs the bound. Where no output of the tool
                                for the entry is committed yet, the list waits (`bounds_waiting`)
  every fixture                 `differs_when` or `undefined_when` names both `directed` and
                                `undirected`, every fixture there is, without an `everywhere`
                                text saying why no narrower set exists
  a stale witness               `witness` names no case of fuzz/cases/, or one without a tag of
                                `differs_when`, or stands beside a fixture that differs

Plants. After the real pass every block with an `expect` and a compared fixture gets one wrong
value (an element, a label or a group moved away from both the established value and every declared
form); each must be refused. A block whose tags never differ is planted by handing the first
differing tagged block without such a wrong value the established value in place of its own (where
every block has one, one gives it up), and a block without `expect` by reading the first listed
block as not listed. Every block of numbers with a one-sided form (`ge`, `le`) also gets a value past the
end of the measure's range (harness/value_ranges.tsv) that the form's direction leaves open; a block whose
measure has no such end is a problem. Every block with a `values` form gets its constant where none is due
(runner/places.py): on the first covered network that has such an element, and on a made one. `check` prints "plants N, flagged N" and fails unless the two agree.
"""
from __future__ import annotations

import argparse
import collections
import csv
import functools
import itertools
import json
import math
import os
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import agreement as agr  # noqa: E402
import refpack  # noqa: E402
from runner import declared as dmod, judge as judgemod, objects as objmod, places, ranges, references as refs  # noqa: E402

HARNESS = ROOT / "harness"
LIST = HARNESS / "declared_unchecked.tsv"
PIN = HARNESS / "declared_pin.toml"
CASES = ROOT / "fuzz" / "cases"
HEADER = "entry\toracle\tscope"
BOTH = {"directed", "undirected"}
LIST_HEAD = """\
# Declared differences that no judge can test yet (scripts/declared.py check): the oracle block gives
# a reason in words and no `expect` (harness/declared.md). The list may only shrink
# (harness/declared_pin.toml): give the block an `expect` and remove its line. scope is how the block
# is declared: `tags` (differs_when), `fixtures` (differs_on) or `tags+fixtures`.
"""


class Tree(dict):
    """The files of harness/ that refpack.rows reads, {relative path: bytes}, read on first use."""

    def __init__(self, base: Path):
        super().__init__()
        self.base, self.paths = base, []
        for top in ("manifest", "fixtures", "golden"):
            for dp, _dn, fn in os.walk(base / top):
                self.paths += [os.path.relpath(os.path.join(dp, f), base).replace(os.sep, "/") for f in fn]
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


def declarations(manifest: dict) -> dict:
    """{(entry, oracle): block} for every oracle block that declares a convention difference, with how the
    entry is compared."""
    out = {}
    for e, spec in manifest.items():
        for o, b in (spec.get("oracles") or {}).items():
            if isinstance(b, dict) and (b.get("differs_when") or b.get("differs_on")):
                out[(e, o)] = {"compare": spec.get("compare", "values"), **b}
    return out


def scope_of(block: dict) -> str:
    return "+".join(x for x, k in (("tags", "differs_when"), ("fixtures", "differs_on")) if block.get(k))


def load_list(path: Path = LIST) -> dict:
    out = {}
    if path.exists():
        for line in path.read_text().splitlines():
            if line.strip() and not line.startswith("#") and line != HEADER:
                e, o, s = (line.split("\t") + ["", ""])[:3]
                out[(e, o)] = s
    return out


def list_text(decls: dict) -> str:
    rows = sorted((e, o, scope_of(b)) for (e, o), b in decls.items() if "expect" not in b)
    return LIST_HEAD + HEADER + "\n" + "".join("\t".join(r) + "\n" for r in rows)


def case_tags(cases: Path = CASES) -> dict:
    out = {}
    if cases.is_dir():
        for d in sorted(cases.iterdir()):
            if (d / "meta.json").exists():
                m = json.loads((d / "meta.json").read_text())
                out[d.name] = set(m.get("tags", [])) | {"directed" if m["directed"] else "undirected"}
    return out


def survey(harness: Path = HARNESS, mutate=None, base: dict | None = None) -> tuple[dict, dict]:
    """(declarations, cells). cells: {(entry, oracle): [cell]}, one per covered fixture: fixture,
    how (tags | fixtures), state (differs | agrees | no_comparator | no_output | bound | alone:
    no established value, and runner.declared.holds_alone judges the output on its own), and where
    it differs or is judged on its own: `fits` (True | False | None, runner.declared.holds; absent without an expect),
    detail, and the vectors (tool, others) for the plants. `mutate(entry, oracle, fixture, tool,
    others)` may return another tool vector (the plants); with `base`, the cells of a survey without plants
    of the same tree, only the cells whose vector it replaced are judged again."""
    before = {(k, c["fixture"]): c for k, cs in (base or {}).items() for c in cs}
    tree = Tree(harness)
    manifest = {k: s for _f, k, s in refpack.manifest(tree)}
    decls = declarations(manifest)
    entries = {e for e, _o in decls}
    library, _names = agr.tools_info()
    lib = lambda o: library.get(agr.base(o), agr.base(o))  # noqa: E731
    by = collections.defaultdict(dict)
    for r in refpack.rows(tree):
        if r["entry"] in entries:
            by[(r["fixture"], r["entry"])][r["oracle"]] = r
    cache: dict = {}
    cells = collections.defaultdict(list)
    for (g, e), group in sorted(by.items()):
        spec = manifest[e]
        mode = spec.get("compare", "values")
        vals: dict = {}

        def value(o):
            if o not in vals:
                vals[o] = agr.side_values(str(harness), group[o], spec, cache)
            return vals[o]

        for o, r in sorted(group.items()):
            block = decls.get((e, o))
            if block is None or r["class"] != "documented":
                continue
            how = "fixtures" if g in (block.get("differs_on") or []) else "tags"
            if how == "tags" and (g in (block.get("pending_on") or [])
                                  or not r_tags(tree, g) & dmod.difference_tags(block, g)):
                continue                                   # a pending_on cell of the block: not this declaration
            cell = {"fixture": g, "how": how}
            cells[(e, o)].append(cell)
            t = value(o)
            if t is None:
                cell["state"] = "no_output"
                continue
            if r["compare"] in agr.BOUNDS:
                cell["state"] = "bound"
                continue
            pool = [p for p, q in sorted(group.items()) if p != o and q["class"] == "value" and lib(p) != lib(o)
                    and q["compare"] not in agr.BOUNDS and value(p) is not None]
            if agr.DEFINITION in pool:
                pool = [agr.DEFINITION]
            others = {p: value(p) for p in pool}
            if mutate is not None:
                planted = mutate(e, o, g, t, others)
                if planted is t and base is not None:
                    cells[(e, o)][-1] = before[((e, o), g)]
                    continue
                t = planted
            forms = dmod.forms_on(block.get("expect"), g)
            graph = graph_of(tree, g) if dmod.reads_network(forms) else None
            named = {}
            for nm in dmod.same_as(forms):
                src, var = refs.golden_source(nm, e)
                if "/" not in nm and nm in group:
                    named[nm] = value(nm)
                else:
                    path = harness / "golden" / src / g / f"{var}.csv"
                    raw = refs.parse_golden(str(path)) if path.exists() else None
                    named[nm] = None if raw is None else refs.mode_values(raw, (manifest.get(var) or spec).get(
                        "compare", "values"))
            if not pool:
                cell["state"] = "no_comparator"
                tol = agr.pair_tol(r, r, agr.precision(spec, o), agr.precision(spec, o))
                fits, detail = dmod.holds_alone(forms, t, tol, named, graph, spec.get("params"))
                if fits is not None:
                    cell.update(state="alone", tool=t, others={}, mode=mode, named=named, tol=tol, fits=fits,
                                detail="" if fits else detail)
                continue
            part = "partial" in r["flags"].split(";")
            diff = {}
            for p in pool:
                # the tolerance of the tool's row, as the runner judges an answer against it
                # (runner/declared.py holds_for_row), not the sum of the two sides'
                tol = {"abs": r["abs"], "rel": r["rel"]}
                oc, detail = agr.compare_sides(spec, t, others[p], part, "partial" in group[p]["flags"].split(";"), tol)
                if oc not in ("agree", "vacuous"):
                    diff[p] = detail
            if len(diff) < len(pool):
                cell.update(state="agrees", tool=t, others=others, mode=mode)
                continue
            cell.update(state="differs", tool=t, others=others, mode=mode, row={"abs": r["abs"], "rel": r["rel"]})
            if "expect" not in block:
                continue
            cell["named"] = named
            rng = range_on(harness, e, g) if dmod.one_sided(forms) else None
            verdicts = [dmod.holds_for_row(forms, t, others[p], r, named, mode, graph,
                                           spec.get("params"), rng) for p in pool]
            if g in listed_networks(block):
                rest = dmod.forms_on(block["expect"], None)
                cell["needless"] = all(dmod.holds_for_row(rest, t, others[p], r, named, mode, graph,
                                                          spec.get("params"), rng)[0] for p in pool)
            cell["fits"] = (False if any(v is False for v, _d in verdicts)
                            else None if any(v is None for v, _d in verdicts) else True)
            cell["detail"] = "; ".join(f"against {p}: {d}" for p, (v, d) in zip(pool, verdicts) if v is not True)
    return decls, dict(cells)


def listed_networks(block: dict) -> list[str]:
    """The networks that a form of the block lists as the only ones it holds on."""
    return sorted({g for f in block.get("expect") or [] for g in dmod.networks(f)})


def bound_problems(decls: dict, cells: dict) -> list[str]:
    """The listed networks (`only_on`) on which nothing needs the bound."""
    out = []
    for k, b in sorted(decls.items()):
        on = listed_networks(b)
        at = {c["fixture"]: c for c in cells.get(k, [])}
        if not on or waits(at):
            continue
        for g in on:
            c = at.get(g, {"state": "no_output"})
            why = ("the tool agrees there without it" if c["state"] == "agrees" else
                   "another form of the block fits there without it" if c.get("needless") else
                   None if c["state"] == "differs" else f"nothing to compare there ({c['state']})")
            if why:
                out.append(f"{k[0]}/{k[1]}: expect within on {g}: {why}: drop the network from the list")
    return out


def waits(at: dict) -> bool:
    """Whether no output of the tool for the entry is committed, on any network of its declaration."""
    return all(c["state"] == "no_output" for c in at.values())


def graph_of(tree, g: str) -> objmod.Graph:
    m = json.loads(tree[f"fixtures/{g}/meta.json"])
    return objmod.Graph.from_csv(str(tree.base / "fixtures" / g / "edges.csv"), m["n"], m["directed"], m["weighted"])


def range_on(harness: Path, entry: str, g: str):
    n = json.loads((harness / "fixtures" / g / "meta.json").read_text())["n"]
    return ranges.of(entry, n, ranges.file_weights(harness / "fixtures" / g / "edges.csv"))


def on_numbers(block: dict) -> bool:
    """Whether the block has a one-sided form that is read number by number: on groups (declared.GROUPS)
    `ge` and `le` say which side's groups contain the other's, and no range bounds them."""
    return dmod.one_sided(block.get("expect")) and block.get("compare", "values") not in dmod.GROUPS


def range_problems(decls: dict) -> list[str]:
    """The one-sided blocks whose measure has no range, or none on the side their form admits."""
    out = []
    for (e, o), b in sorted(decls.items()):
        for k in dmod.ONE_SIDED if on_numbers(b) else ():
            if any(k in f for f in b["expect"]):
                rng = ranges.live().get(e)
                end = None if rng is None else rng[1 if k == "ge" else 0]
                if end is None or isinstance(end, float) and math.isinf(end):
                    out.append(f"{e}/{o}: expect {k}: true on a measure with no {'high' if k == 'ge' else 'low'} end in "
                               "harness/value_ranges.tsv: every value of that direction would pass")
    return out


_TAGS: dict = {}


def r_tags(tree, g: str) -> set:
    if g not in _TAGS:
        m = json.loads(tree[f"fixtures/{g}/meta.json"])
        _TAGS[g] = set(m.get("tags", [])) | {"directed" if m["directed"] else "undirected"}
    return _TAGS[g]


def undefined_everywhere(harness: Path = HARNESS) -> dict:
    """{(entry, oracle): block} whose undefined_when names both directions."""
    import yaml
    out = {}
    for p in sorted((harness / "manifest").glob("*.yaml")):
        for e, spec in (yaml.safe_load(p.read_text()) or {}).items():
            for o, b in ((spec.get("oracles") or {}) if isinstance(spec, dict) else {}).items():
                if isinstance(b, dict) and BOTH <= set(b.get("undefined_when") or []):
                    out[(e, o)] = b
    return out


PLANT_TOL = {"abs": 0.0, "rel": 1e-9}


def entry_directions(harness: Path = HARNESS) -> dict:
    """{entry: {its applies_to}} of the entries that apply to directed or to undirected graphs alone."""
    import yaml
    return {e: {s["applies_to"]} for p in sorted((harness / "manifest").glob("*.yaml"))
            for e, s in (yaml.safe_load(p.read_text()) or {}).items()
            if isinstance(s, dict) and s.get("applies_to") in BOTH}


def cell_problems(k: tuple, b: dict, c: dict) -> list[str]:
    """What the check says of one cell of a declaration: a value that is not the declared difference, or one
    that no form at hand explains while a reading (`same_as`) has no output here to compare it with. The
    plants ask this function, so a plant is refused exactly where the check would fail."""
    q = f"{k[0]}/{k[1]} on {c['fixture']}: "
    if c["state"] in ("differs", "alone") and c.get("fits") is False:
        return [f"{q}not the declared difference ({dmod.text(b['expect'])}): {c['detail']}"]
    if c["state"] == "differs" and "fits" in c and c["fits"] is None:
        return [q + c["detail"]]
    return []


def problems(decls: dict, cells: dict, listed: dict, pin: int | None, cases: dict, undefined: dict,
             directions: dict | None = None) -> list[str]:
    """`directions`: {entry: {"undirected"}} or directed, for the entries of one kind of graph (entry_directions)."""
    out = []
    unchecked = {k for k, b in decls.items() if "expect" not in b}
    for k in sorted(unchecked - set(listed)):
        out.append(f"{k[0]}/{k[1]}: a declared difference with no expect: say what the tool returns "
                   "(harness/declared.md)")
    for k in sorted(set(listed) - unchecked):
        out.append(f"{LIST.name}: {k[0]}/{k[1]} is listed, but " +
                   ("has an expect by now" if k in decls else "declares no difference") + ": remove the line")
    for k in sorted(set(listed) & unchecked):
        if listed[k] != scope_of(decls[k]):
            out.append(f"{LIST.name}: {k[0]}/{k[1]}: scope {listed[k]!r}, the block's is {scope_of(decls[k])!r}")
    if pin is None:
        out.append(f"{PIN.name}: no `unchecked`")
    elif len(listed) > pin:
        out.append(f"{LIST.name}: {len(listed)} lines, the pin allows {pin}: the list may only shrink")
    elif len(listed) < pin:
        out.append(f"{PIN.name}: unchecked = {pin}, the list has {len(listed)} lines: lower the pin")
    for k, b in sorted(decls.items()):
        q = f"{k[0]}/{k[1]}"
        cs = cells.get(k, [])
        for c in cs:
            out += cell_problems(k, b, c)
        tagged = [c for c in cs if c["how"] == "tags"]
        seen = [c for c in tagged if c["state"] in ("differs", "agrees")]
        witness = b.get("witness") or []
        tags = set(b.get("differs_when") or [])
        if b.get("differs_when") and seen and not any(c["state"] == "differs" for c in seen) and not witness:
            out.append(f"{q}: differs_when {sorted(tags)} agrees with the established value on every tagged "
                       f"fixture ({len(seen)}): narrow it, drop it, or name a witness of fuzz/cases/")
        for w in witness:
            if not b.get("differs_when"):
                out.append(f"{q}: witness without differs_when")
            elif w not in cases:
                out.append(f"{q}: witness {w!r} is no case of fuzz/cases/")
            elif not cases[w] & tags:
                out.append(f"{q}: witness {w!r} carries none of the tags {sorted(tags)}")
        if witness and any(c["state"] == "differs" for c in seen):
            out.append(f"{q}: a witness beside a tagged fixture that differs "
                       f"({next(c['fixture'] for c in seen if c['state'] == 'differs')}): drop the witness")
        if BOTH <= tags and not b.get("everywhere"):
            out.append(f"{q}: differs_when names both directed and undirected, every fixture: list the "
                       "fixtures, or say in `everywhere` why no narrower set exists")
        # an entry of undirected graphs alone has no directed fixture to name
        if b.get("everywhere") and not (directions or {}).get(k[0], BOTH) <= tags | set(b.get("undefined_when") or []):
            out.append(f"{q}: everywhere without every direction of the entry in differs_when or undefined_when")
    for k, b in sorted(undefined.items()):
        if not b.get("everywhere"):
            out.append(f"{k[0]}/{k[1]}: undefined_when names both directed and undirected, every fixture: "
                       "say in `everywhere` why the oracle has no value on any graph")
    return out + range_problems(decls) + bound_problems(decls, cells)


def moved(t: list, x: list | None, forms: set, mode: str):
    """Vectors of the entry's comparison mode that are near t and may be wrong: one element, label or
    group changed."""
    if mode in dmod.GROUPS:
        lines = objmod.lines_of(t) if mode in refs.LISTS else list(t)
        if mode in refs.LISTS:
            groups = [objmod.group(ln) for ln in lines]
            every = tuple(sorted({v for g in groups for v in g} | {v for g in dmod.groups_of(x or [], mode) for v in g}))
            tries = [groups + [every + (max(every, default=0.0) + 1.0,)], groups[1:], [every]]
        else:
            tries = [[0.0] * len(lines), [float(i) for i in range(len(lines))]]
            tries += [lines[:i] + [v] + lines[i + 1:] for i in range(len(lines)) for v in (-1.0, *sorted(set(lines)))]
        for g in tries:
            yield refs.mode_values(g, mode)
        return
    if x is None or "property" in forms:       # judged on its own: another value of the answer, or none
        for i in range(len(t)):
            for v in [*sorted(set(t[max(0, i - 3):i + 4]) - {t[i]}), t[i] + 1.0, 7.5]:
                yield t[:i] + [v] + t[i + 1:]
    if x is None or len(t) != len(x):
        return
    for i in reversed(range(len(x))) if mode == "sorted" else range(len(x)):
        if math.isfinite(x[i]):
            step = 3.0 * abs(x[i]) + 7.5
            v = x[i] - step if "ge" in forms else x[i] + step
        else:
            v = 7.5 + i                        # the established value is no number here: any number is wrong
        yield t[:i] + [v] + t[i + 1:]


def wrong(t: list, x: list | None, expect: list, mode: str = "values", graph=None, params=None, named=None,
          tol=PLANT_TOL):
    """`t` with one element (label, group) moved away from x and from every form of `expect` but
    same_as (where x is None: from every form that reads no x, `named` the outputs same_as names, at
    `tol`), or None (nothing can be moved: an empty vector, or forms that admit any number)."""
    forms = [f for f in expect if next(iter(f)) != "same_as"]
    kinds = {next(iter(f)) for f in forms}
    if "ge" in kinds and "le" in kinds:
        return None
    for out in itertools.islice(moved(list(t), x, kinds, mode), 2000):
        if x is None:
            if dmod.holds_alone(expect, out, tol, named, graph, params)[0] is False:
                return out
        elif not judgemod._same(out, x, PLANT_TOL) and not (
                forms and dmod.holds(forms, out, x, PLANT_TOL, None, mode, graph, params)[0]):
            return out
    return None


def past_the_range(t: list, x: list, expect: list, rng):
    """`t` with its first element past the end of the range that the block's one-sided form leaves open, None
    where the two are not of one length or the end is open on this graph."""
    k = next(k for f in expect for k in f if k in dmod.ONE_SIDED)
    end = None if rng is None else rng[1 if k == "ge" else 0]
    if end is None or math.isinf(end) or len(t) != len(x) or not x or not math.isfinite(x[0]):
        return None
    return [end + (1 if k == "ge" else -1) * (3.0 * abs(end) + 7.5), *t[1:]]


def range_plants(decls: dict, cells: dict, harness: Path) -> tuple[int, list[str]]:
    """(planted, the ones not refused): past_the_range for every one-sided block, through the survey on the
    first fixture it can be planted on, else through its `expect` alone (a block no fixture compares)."""
    done: dict = {}

    def mutate(e, o, g, t, others):
        b = decls[(e, o)]
        if not others or (e, o) in done or not on_numbers(b):
            return t
        w = past_the_range(t, next(iter(others.values())), b["expect"], range_on(harness, e, g))
        if w is not None:
            done[(e, o)] = g
        return t if w is None else w

    _d, planted = survey(harness, mutate, cells)
    missed, n = [], 0
    for (e, o), b in sorted(decls.items()):
        if not on_numbers(b):
            continue
        n += 1
        if (e, o) in done:
            c = next(c for c in planted[(e, o)] if c["fixture"] == done[(e, o)])
            ok = c["state"] == "differs" and c.get("fits") is False
        else:
            rng = ranges.of(e, 6, [1.0] * 8)
            x = [next(v for v in (1.0, 0.0, 0.5) if rng and rng[0] <= v <= rng[1])] if rng else [1.0]
            w = past_the_range(x, x, b["expect"], rng)
            ok = w is not None and dmod.holds(dmod.forms_on(b["expect"], None), w, x, {"abs": 0.0, "rel": 1e-9}, rng=rng)[0] is False
        if not ok:
            missed.append(f"{e}/{o} on {done.get((e, o), 'no fixture')}: a value outside the measure's range was not refused")
    return n, missed


def not_due(b: dict, c: dict, graph) -> list | None:
    """The established vector of a cell with a constant of the block's `values` forms at an element where none is due
    (runner/places.py) and the established value is another; None where the cell has no such element."""
    x = next(iter(c["others"].values()), None)
    if x is None or len(x) != len(c["tool"]):
        return None
    forms = dmod.placed([f for f in b["expect"] if "values" in f], x, PLANT_TOL, graph)[0]
    for i in places.numbers(x):
        for v in (dmod._number(v) for f in forms for v in f["values"]["is"]):
            out = [*x[:i], v, *x[i + 1:]]
            if not judgemod._same(out, x, PLANT_TOL) and not dmod._fits(v, x[i], forms, PLANT_TOL, None, i):
                return out
    return None


def place_plants(decls: dict, cells: dict, harness: Path) -> tuple[int, int, list[str]]:
    """(planted on a network, planted on a made one, the ones not refused): a constant where the block's form says none
    is due, through the survey on the first fixture that can carry it, and for every block on a complete network of four
    nodes whose values are all 2.5."""
    target, missed = {}, []
    graph = functools.cache(functools.partial(graph_of, Tree(harness)))
    made = objmod.Graph(4, False, [(a, b, 1.0) for a in range(4) for b in range(a)], True)
    kinds = {k: b for k, b in sorted(decls.items()) if any("values" in f for f in b.get("expect") or [])}
    for k, b in kinds.items():
        for f in b["expect"]:
            if "values" in f:
                cs, place = dmod.constants(f["values"])
                x = [2.5] * {"one": 1, "node": 4, "cell": 24}.get(places.RULES[place][0] if places.reads_network(place) else "", 40)
                i = max(place) + 1 if isinstance(place, list) else 0
                t = [*x[:i], dmod._number(cs[0]), *x[i + 1:]]
                if dmod.holds([f], t, x, PLANT_TOL, graph=made)[0] is not False:
                    missed.append(f"{k[0]}/{k[1]}: {cs[0]} on a network where none is due was not refused")
        for c in cells.get(k, []):
            if c.get("others") and c["mode"] == "values" and "same_as" not in {n for f in b["expect"] for n in f}:
                w = not_due(b, c, lambda g=c["fixture"]: graph(g))
                if w is not None:
                    target[k] = c["fixture"], w
                    break
    _d, planted = survey(harness, lambda e, o, g, t, others: target[(e, o)][1] if target.get((e, o), ("",))[0] == g else t, cells)
    for k, (g, _w) in target.items():
        if not cell_problems(k, decls[k], next(c for c in planted[k] if c["fixture"] == g)):
            missed.append(f"{k[0]}/{k[1]} on {g}: a constant where none is due was not refused")
    return len(target), len(kinds), missed


def between(c: dict, expect: list):
    """The established vector of a cell with one element 1.5 of the row's tolerances away, which no
    form of `expect` covers: refused at the row's tolerance and let through at the sum of two
    equal ones. None where the cell has no such element (a zero tolerance, a form as wide)."""
    x, row = next(iter(c["others"].values())), c["row"]
    if len(c["others"]) != 1 or len(x) != len(c["tool"]):
        return None
    twice = {"abs": 2 * row["abs"], "rel": 2 * row["rel"]}
    for i, b in enumerate(x):
        if not math.isfinite(b):
            continue
        for sign in (1.0, -1.0):
            out = list(x)
            out[i] = b + sign * 1.5 * (row["abs"] + row["rel"] * abs(b))
            if dmod.holds_for_row(expect, out, x, row, c["named"], c["mode"])[0] is False \
                    and dmod.holds_for_row(expect, out, x, twice, c["named"], c["mode"])[0] is True:
                return out
    return None


def plants(decls: dict, cells: dict, harness: Path = HARNESS) -> tuple[int, int, list[str]]:
    """(planted, flagged, the plants that were not refused): a wrong value in every block it can be
    planted in, tags that never differ in one block, and one unlisted declaration with no expect.
    The tags plant takes a block without a wrong value, because one block carries one plant."""
    target, near, tagless, spare = {}, {}, None, None
    tree = Tree(harness)
    params = {e: s.get("params") for _f, e, s in refpack.manifest(tree)}
    for k, b in sorted(decls.items()):
        if "expect" not in b:
            continue
        # a cell whose readings are all at hand first: there the comparison refuses the value, not its absence
        at_hand = sorted(cells.get(k, []), key=lambda c: any(v is None for v in (c.get("named") or {}).values()))
        for c in at_hand:
            if c["state"] in ("differs", "alone") and c.get("fits") is True:
                forms = dmod.forms_on(b["expect"], c["fixture"])
                graph = graph_of(tree, c["fixture"]) if dmod.reads_network(forms) else None
                w = wrong(c["tool"], next(iter(c["others"].values()), None), forms, c["mode"], graph,
                          params.get(k[0]), c.get("named"), c.get("tol", PLANT_TOL))
                if w is not None:
                    target[k] = (c["fixture"], w)
                    break
        for c in at_hand:
            if c["state"] == "differs" and c.get("fits") is True and c["mode"] == "values":
                w = between(c, dmod.forms_on(b["expect"], c["fixture"]))
                if w is not None:
                    near[k] = (c["fixture"], w)
                    break
    for k, b in sorted(decls.items()):
        cs = cells.get(k, [])
        if b.get("differs_when") and not b.get("witness") and any(
                c["state"] == "differs" and c["how"] == "tags" for c in cs):
            if k not in target:
                tagless = k
                break
            spare = spare or k
    if tagless is None and spare is not None:      # every such block has a wrong value planted: one gives it up
        tagless = spare
        del target[spare]

    def mutate(e, o, g, t, others):
        if (e, o) in target and target[(e, o)][0] == g:
            return target[(e, o)][1]
        if (e, o) == tagless and others:
            return next(iter(others.values()))
        return t

    _d, planted = survey(harness, mutate, cells)
    missed, n = [], 0
    for k, (g, _w) in sorted(target.items()):
        n += 1
        if not cell_problems(k, decls[k], next(c for c in planted[k] if c["fixture"] == g)):
            missed.append(f"{k[0]}/{k[1]} on {g}: a wrong value under its expect was not refused")
    _d, planted_near = survey(harness, lambda e, o, g, t, others: near[(e, o)][1]
                              if near.get((e, o), ("",))[0] == g else t, cells)
    for k, (g, _w) in sorted(near.items()):
        n += 1
        if not cell_problems(k, decls[k], next(c for c in planted_near[k] if c["fixture"] == g)):
            missed.append(f"{k[0]}/{k[1]} on {g}: a value between one and two of its row's tolerances was not refused")
    if target and not near:
        n += 1
        missed.append("no declaration can carry a value between one and two of its row's tolerances")
    listed = {k: scope_of(b) for k, b in decls.items() if "expect" not in b}
    cases = case_tags()
    if tagless is not None:
        n += 1
        if not any(f"{tagless[0]}/{tagless[1]}: differs_when" in p and "every tagged" in p
                   for p in problems(decls, planted, listed, len(listed), cases, {})):
            missed.append(f"{tagless[0]}/{tagless[1]}: tags that never differ were not refused")
    if listed:
        k = sorted(listed)[0]
        n += 1
        less = {q: s for q, s in listed.items() if q != k}
        if not any(p.startswith(f"{k[0]}/{k[1]}: a declared difference with no expect")
                   for p in problems(decls, cells, less, len(less), cases, {})):
            missed.append(f"{k[0]}/{k[1]}: a declaration with no expect and no line was not refused")
    for k, b in sorted(decls.items()):      # the tool made to agree on a network its bound lists
        for g in listed_networks(b):
            if any(c["fixture"] == g and c["state"] == "differs" for c in cells.get(k, [])):
                n += 1
                same = {k: [dict(c, state="agrees") if c["fixture"] == g else c for c in cells[k]]}
                if not any(f"on {g}: the tool agrees" in p for p in bound_problems({k: b}, same)):
                    missed.append(f"{k[0]}/{k[1]}: a bound on {g}, where the tool agrees, was not refused")
    k, out = range_plants(decls, cells, harness)
    n, missed = n + k, missed + out
    k, made, out = place_plants(decls, cells, harness)
    n, missed = n + k + made, missed + out
    return n, n - len(missed), missed


def counts(decls: dict, cells: dict) -> dict:
    c = collections.Counter()
    c["declarations"] = len(decls)
    c["with_expect"] = sum("expect" in b for b in decls.values())
    c["both_directions"] = sum(BOTH <= set(b.get("differs_when") or []) for b in decls.values())
    c["bounds_on_listed_networks"] = sum(bool(listed_networks(b)) for b in decls.values())
    c["bounds_waiting"] = sum(bool(listed_networks(b)) and waits({x["fixture"]: x for x in cells.get(k, [])})
                              for k, b in decls.items())
    c["witnessed"] = sum(bool(b.get("witness")) for b in decls.values())
    for k, cs in cells.items():
        for x in cs:
            c["cells"] += 1
            if x["state"] == "alone":
                c["cells_alone_holds" if x["fits"] else "cells_alone_refused"] += 1
            elif x["state"] == "differs":
                c["cells_differs_as_declared" if x.get("fits") is True else
                  "cells_differs_unchecked" if "fits" not in x else "cells_differs_refused"] += 1
            else:
                c["cells_" + x["state"]] += 1
        tagged = [x for x in cs if x["how"] == "tags" and x["state"] in ("differs", "agrees")]
        if decls[k].get("differs_when") and tagged and not any(x["state"] == "differs" for x in tagged):
            c["tags_never_differ"] += 1
    return dict(sorted(c.items()))


def write_tables(tdir: Path, decls: dict, cells: dict) -> None:
    tdir.mkdir(parents=True, exist_ok=True)
    with open(tdir / "declared_cells.csv", "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["entry", "oracle", "fixture", "how", "state", "expect", "fits", "detail"])
        for (e, o), cs in sorted(cells.items()):
            for c in cs:
                w.writerow([e, o, c["fixture"], c["how"], c["state"], dmod.text(decls[(e, o)].get("expect")),
                            {True: "yes", False: "no", None: "undecided"}[c["fits"]] if "fits" in c else "",
                            c.get("detail", "")])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("--tables", type=Path)
    c.add_argument("--no-plants", action="store_true", help="skip the plants (a quick look, not the check)")
    sub.add_parser("list")
    a = ap.parse_args(argv)
    decls, cells = survey()
    if a.cmd == "list":
        sys.stdout.write(list_text(decls))
        return 0
    pin = tomllib.loads(PIN.read_text()).get("unchecked") if PIN.exists() else None
    bad = problems(decls, cells, load_list(), pin, case_tags(), undefined_everywhere(), entry_directions())
    if a.tables:
        write_tables(a.tables, decls, cells)
    for k, v in counts(decls, cells).items():
        print(f"{k}\t{v}")
    for p in bad:
        print("PROBLEM " + p)
    ok = not bad
    if not a.no_plants:
        n, flagged, missed = plants(decls, cells)
        for m in missed:
            print("MISSED " + m)
        print(f"plants {n}, flagged {flagged}")
        ok = ok and n == flagged and n > 0
    print("declared differences: " + ("ok" if ok else f"{len(bad)} problems"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
