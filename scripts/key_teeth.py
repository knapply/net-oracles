#!/usr/bin/env python3
"""A check with teeth for every known key of the fuzz triage.

    python3 scripts/key_teeth.py check                 # fail on a key that explains a planted gross error, unless listed
    python3 scripts/key_teeth.py survey [--known DIR]  # every key: its graphs, its plants, the ones it explained
    python3 scripts/key_teeth.py build DIR...          # rewrite fuzz/known/teeth.json from extracted fuzz packs
                                                       # --add: only the keys that have no graph yet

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
    one, alone, drop, bogus   a partition into one group or into single nodes; a list one item short, or with a made-up one

each with every side of the entry present and with the pair alone (nobody to ask). Where a key's tag is its
cause (the null graph), the graphs are ones that show the disagreement itself, and the same plants apply.

fuzz/known/teeth.json holds the graphs and values: for each key the first three graphs of the packs, smallest
first, those without ties last, that qualify (`build`: no choice by outcome, so a key cannot be shown a
graph that suits it), those that lack the cause before those whose rule judges the values themselves. A key
that still explains a plant, or for which no graph of the packs qualifies, is listed with its reason in
fuzz/known/toothless.tsv (entry, tool, group, reason); the list may only shrink (`toothless_keys` of
fuzz/known/pins.toml), and a listed key that no longer fails is refused too.

The check plants its own faults: the keys of FALSE_KEYS as they were before they named a cause, which excused any
wrong value of their size, must each be flagged.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import math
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
GRAPHS = 3              # graphs per key
MOST = 60               # nodes of a recorded graph
PAIRS = 2               # pairs of a key for every side
# keys as they stood before they named a cause (O28 and C32 of fuzz.md)
FALSE_KEYS = (("leading_eigen", "igraph", "O28"), ("tree_minimal_branching", "networkx", "C32"))
TIGHT = ("cause", "gives", "other", "same_as")


def key_id(r: dict) -> str:
    return f"{r['entry']}/{r['tool']}/{r['group']}"


# ----------------------------------------------------------------- plants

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
        return 2 * room if math.isfinite(room) else 0.0
    unit = max(1.0, top) if w.get("weighted") else 1.0
    most = w.get("abs", 0.0)            # a bound per column: the widest
    flat = max(most) if isinstance(most, list) else most
    flat += sum(w.get(k, 0.0) * n ** p for p, k in enumerate(("nodes", "pairs", "cubes"), 1))
    return unit * flat + (w.get("peak", 0.0) + w.get("rel", 0.0)) * peak


def plants(v: list, mode: str, rng, size=0.0) -> list[tuple[str, list]]:
    """(name, a grossly wrong value) for a side's value `v`, those equal to it left out. `size`: the distance
    the key under test allows."""
    if mode == "partition":
        out = [("one", [0.0] * len(v)), ("alone", [float(i) for i in range(len(v))])]
    elif mode == "sets":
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


def outcome(spec, g: Graph, sides: dict, a: str, b: str) -> tuple:
    """The triage's outcome of the pair a, b (in name order)."""
    n, directed = g.meta["n"], g.meta["directed"]
    between = triage.between_of(spec, n, [e[:2] for e in g.edges()[0]], directed) if spec.get("between_components") else None
    return triage.pair_outcome(
        spec, spec["oracles"][a] or {}, spec["oracles"][b] or {}, sides[a], sides[b], g.name, g.tags, a, b, between,
        triage.cond_of(g.path, g.meta, spec, g.cache), lambda name: sides.get(name, g.named.get(name)),
        rng=lambda: g.range(spec["entry"]))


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
    oa, ob = spec["oracles"][a] or {}, spec["oracles"][b] or {}
    fits = triage.within_fn((a, b), sides[a], sides[b], spec.get("compare", "values"), bool(oa.get("partial")),
                            bool(ob.get("partial")), None, triage.top_weight(g.path, g.meta, g.cache), g.meta["n"],
                            g.edges, triage.pair_tolerance(spec, oa, ob), triage.equals_fn(g.named.get, spec))
    return triage.resolve(known, spec["entry"], a, b, oc, sides, g.tags, fits)


def bites(r: dict, spec: dict, g: Graph, sides: dict, x: str, o: str) -> tuple[int, list[str]]:
    """(how many plants on this graph made the pair differ, the ones the key alone explained)."""
    known = {(r["entry"], r["tool"]): [r]}
    n, bad = 0, []
    top = triage.top_weight(g.path, g.meta, g.cache)
    for side, who in ((x, "tool"), (o, "other")):
        peak = max((abs(y) for y in triage.flat(sides[side]) if math.isfinite(y)), default=0.0)
        for name, w in plants(sides[side], spec.get("compare", "values"), g.range(r["entry"]),
                              allowed(r, g, top, peak)):
            for left, how in ((sides, "all"), ({x: sides[x], o: sides[o]}, "pair")):
                if how == "pair" and len(sides) == 2:
                    continue
                status, recs = judge(known, spec, g, {**left, side: w}, x, o)
                n += status in ("known", "unknown", "changed")
                if status == "known" and recs:
                    bad.append(f"{who}:{name}:{how}")
    return n, bad


def pairs_of(r: dict, sides: dict) -> list[tuple[str, str]]:
    """The pairs (blamed side, other side) a key can explain among the sides with values."""
    if r["tool"] == triage.ANY:
        s = sorted(sides)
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
    got |= {nm: named(nm) for nm in [r.get("same_as")] if nm}
    return {nm: v for nm, v in got.items() if v is not None}


def build(packs: list[Path], known: dict, manifest: dict) -> dict:
    """teeth.json: for each key the first graphs, smallest first, that carry its tags, on which a pair of it
    agrees and that lack its cause (then those whose rule judges the values, then networks without a tie, whose
    range holds nearly everything by itself); without one, the first that show its
    disagreement."""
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
                out["graphs"].setdefault(g.name, {
                    "meta": {k: g.meta[k] for k in ("n", "directed", "weighted", "tags")},
                    "edges": (g.path / "edges.csv").read_text().splitlines()})
                out["values"].setdefault(g.name, {})[r["entry"]] = {
                    k: encode(v) for k, v in sorted({**sides, **other_entries(spec, vdirs[id(g)], g.source, r)}.items())}
                out["keys"].setdefault(key_id(r), []).append([g.name, x, o])
    return {k: dict(sorted(v.items())) for k, v in out.items()}


def text_of(teeth: dict) -> str:
    """One line per graph, value and key, so that a change reads as a change."""
    rows = []
    for part in ("graphs", "values", "keys"):
        items = [f"  {json.dumps(k)}: {json.dumps(v, separators=(',', ':'), sort_keys=True)}" for k, v in teeth[part].items()]
        rows.append(f"{json.dumps(part)}: {{\n" + ",\n".join(items) + "\n}")
    return "{" + ",\n".join(rows) + "}\n"


# ----------------------------------------------------------------- the check

def survey(known: dict, manifest: dict, teeth: dict) -> list[dict]:
    """One row per key: its graphs, how many plants made a pair differ, and the ones it explained."""
    out = []
    with tempfile.TemporaryDirectory() as tmp:
        graphs = {}
        for name, rec in teeth["graphs"].items():
            d = Path(tmp) / name
            d.mkdir()
            (d / "meta.json").write_text(json.dumps(rec["meta"]))
            (d / "edges.csv").write_text("\n".join(rec["edges"]) + "\n")
            graphs[name] = Graph(d, name)
        for rs in known.values():
            for r in rs:
                spec = manifest.get(r["entry"], {})
                row = {"key": key_id(r), "graphs": 0, "plants": 0, "explained": []}
                out.append(row)
                for name, x, o in teeth["keys"].get(key_id(r), []):
                    st = {k: decode(v) for k, v in teeth["values"][name][r["entry"]].items()}
                    g = graphs[name]
                    g.named = {k: v for k, v in st.items() if "/" in k}
                    sides = {k: v for k, v in st.items() if k in spec.get("oracles", {})
                             and not triage.undefined(spec["oracles"][k] or {}, name, g.tags)}
                    if x not in sides or o not in sides:
                        continue            # declared undefined since
                    n, bad = bites(r, spec, g, sides, x, o)
                    row["graphs"] += n > 0
                    row["plants"] += n
                    row["explained"] += [f"{name}:{b}" for b in bad]
    return out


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


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check")
    s = sub.add_parser("survey")
    s.add_argument("--known", type=Path, default=KNOWN)
    b = sub.add_parser("build")
    b.add_argument("packs", nargs="+", type=Path)
    b.add_argument("--add", action="store_true", help="keep the recorded graphs and seek some only for the keys that "
                   "have none by the check")
    a = ap.parse_args(argv)
    manifest = manifest_of()
    known = triage.load_known(a.known if a.cmd == "survey" else KNOWN)
    if a.cmd == "build":
        teeth = {"graphs": {}, "values": {}, "keys": {}}
        if a.add:
            teeth = json.loads(TEETH.read_text())
            bare = {r["key"] for r in survey(known, manifest, teeth) if not r["plants"]}
            found = build(a.packs, {k: [r for r in rs if key_id(r) in bare] for k, rs in known.items()}, manifest)
            ids = {key_id(r) for rs in known.values() for r in rs}
            teeth["keys"] = {k: v for k, v in teeth["keys"].items() if k in ids and k not in found["keys"]} | found["keys"]
            for g, rec in found["graphs"].items():
                teeth["graphs"][g] = rec
                had = teeth["values"].setdefault(g, {})
                for e, sides in found["values"][g].items():
                    had[e] = sides | had.get(e, {})         # the sides another key of the entry refers to stay
            # what no key refers to any more
            used = {(g, k.split("/")[0]) for k, v in teeth["keys"].items() for g, *_ in v}
            teeth["values"] = {g: w for g, v in teeth["values"].items() if (w := {e: x for e, x in v.items() if (g, e) in used})}
            teeth["graphs"] = {g: r for g, r in teeth["graphs"].items() if g in teeth["values"]}
            teeth = {k: dict(sorted(v.items())) for k, v in teeth.items()}
        else:
            teeth = build(a.packs, known, manifest)
        TEETH.write_text(text_of(teeth))
        return 0
    teeth = json.loads(TEETH.read_text())
    rows = survey(known, manifest, teeth)
    if a.cmd == "survey":
        for r in sorted(rows, key=lambda r: (not said(r), r["key"])):
            print(f"{r['key']}\t{r['graphs']}\t{r['plants']}\t{said(r) or 'ok'}")
        print(f"{len(rows)} keys, {sum(bool(said(r)) for r in rows)} without teeth")
        return 0
    bad = problems(rows, triage.table(LIST, COLS), tomllib.loads((KNOWN / "pins.toml").read_text()).get("toothless_keys"))
    named = {c for rs in known.values() for r in rs for c in triage.cause_names(r)}
    bad += [f"fuzz/causes.py: no key names the cause {c}" for c in sorted(set(causes.CAUSES) - named)]
    flagged = [r["key"] for r in survey(loosened(known), manifest, teeth) if r["explained"]]
    for k in sorted({"/".join(k) for k in FALSE_KEYS} - set(flagged)):
        bad.append(f"plant: {k} without its cause was not flagged")
    for p in bad:
        print(p)
    print(f"{len(rows)} known keys, {sum(r['plants'] for r in rows)} planted errors, "
          f"{len(triage.table(LIST, COLS))} listed without teeth; plants {len(FALSE_KEYS)}, flagged {len(flagged)}, "
          f"{len(bad)} problems")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
