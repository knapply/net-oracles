#!/usr/bin/env python3
"""Cross-tool agreement on the mid-size and large networks: the packed reference
outputs of the sized tiers judged against each other.

    python3 scripts/sized_agreement.py judge --assets DIR [--tables DIR]   # write data/agreement/sized*.{csv,json}
    python3 scripts/sized_agreement.py check --assets DIR [--tables DIR]   # fail if they are stale, or a difference is unexplained

scripts/agreement.py judges the small corpus, where the definition oracle settles each value. The
definition oracles are exact and slow by design and do not run on the sized tier, so here no value is
settled: the lane says where two libraries that share no code give the same answer on a network of
a thousand nodes to a million edges, where they differ, and why. It gives no `checked` state.

The assets are sized-mid-TAG.tar.zst and sized-large-TAG.tar.zst of the pinned pack
(agreement/pin.toml, `[sized.mid]` and `[sized.large]`), in the directory --assets. One is refused
unless its sha256, tag and commit are the pinned ones and every file is FILES.sha256's. Nothing in it
is run.

Sides, classes, tolerances and known keys are those of scripts/agreement.py: a side is one (network,
entry, oracle) of a golden pack; a side declared undefined, or that the pack records as skipped, is
not compared; two sides of one library are not compared; the tolerance of a pair is agreement.pair_tol.

A vector of at most 1,000 values is stored in full and compared element by element. A longer one is
stored as a summary (runner/sized.py), and two summaries are compared (`summaries_agree`): the length,
the counts and positions of NaN and infinities, the sum, extremes, deciles, the 16 largest values and
256 seeded positions within the tolerance, whole-number vectors and groups by the sha256 of their text
where the tolerance is zero, and the 128 seeded block projections. The bound of a projection needs the
size of the values in its block, which a summary does not hold; the sum of the magnitudes, or the
largest one times the block's weight, stands in for it. That can only widen the bound: two vectors that
agree everywhere always pass, and one wrong value at an unsampled position passes when it moves the
sum and its projections by less than their bounds, and so do several wrong values, however large, whose errors cancel in
those sums. What an agreement here says is therefore
"no difference in anything the summary holds", weaker than the element-by-element agreement of the
small corpus; the table counts the two kinds apart (`agree_full`, `agree_summary`).

An entry that declares `conditioned` (a leading eigenvector) has a bound for each element, computed from the
network and the sides' stopping rules (fuzz/compare.py conditioned_of: the sum of the two sides' distances
from the exact vector). Where two such sides are further apart than the tolerance and each number is within
its bound, they agree (`within_bounds`), and the detail gives the largest bound.

Outcomes of a pair: agree, no_value, vacuous, bound, documented, known (as in agreement.py), explained (a
difference agreement/sized_explained.toml names, with its reason, for the entry and the tools, no larger than
its `within` and to the side its `direction` says), and
differs. A pair is `not_judged`, and counts in `at_their_word` by the reason, where a side's block states its difference in words alone and no
rule of runner/words.py judged them (`words_alone`; a rule reads a full answer), or has a declared form that cannot be asked here: the reading
it names was not computed on that network (`reading_missing_tested_on_the_small`, `reading_missing_tested_nowhere`: whether a small network has
both), or a summary shows too little (`summary_shows_too_little`), or the documented side passes the rule of its words, which reads that side alone, and
no third tool stands by the other side (`other_side_held_to_nothing`). A pair with two such sides counts under each reason. A form that can be asked is
(as_the_forms_say): on whole answers element by element, both sides at once. On two summaries only one constant where the other side has no
value is asked, by everything that a summary holds and the constant decides: the length, the counts of NaN and infinities, the 256 numbers drawn, the sum,
the extremes, the 16 largest values and, where the constant is 0 or infinite, the projections; not the deciles. Where the constant stands in only some
of those places, the pair stays open: which places they are, no summary says. The `why` of the pair says so. A value that a rule refuses is `differs`. `check` fails on any `differs`, and on an explanation that explains nothing.

Outputs: data/agreement/sized.csv, one row per tier, entry and pair of tools with the count of each outcome;
data/agreement/sized-summary.json, the assets, the counts per tier, the plants and the sha256 of the full pair table
(sized-rows.csv, written by --tables).

A candidate on these networks is judged by the same comparison: runner/verify.py sized_sources holds it to a cell only where two
lineages agree there, so what this lane counts as `alone` establishes nothing for it either.

Plants, made in real agreeing pairs before anything is written, each required at its outcome: a value
moved by twice the tolerance and by half of it, in full vectors and at a sampled position; two values
swapped at unsampled positions of a summarized vector (caught by the projections alone); a whole-number
vector changed at one unsampled position (caught by the sha256); and where a pair agrees by a computed bound,
its largest sampled value moved to twice the bound of that element past the other side's.
"""
from __future__ import annotations

import argparse
import collections
import csv
import functools
import gzip
import hashlib
import json
import math
import sys
import tempfile
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import agreement as ag  # noqa: E402
import refpack  # noqa: E402
from fuzz import compare as bounds  # noqa: E402
from runner import declared as dmod  # noqa: E402
from runner import judge as judgemod  # noqa: E402
from runner import objects as objmod  # noqa: E402
from runner import pairs as pmod  # noqa: E402
from runner import references as refs  # noqa: E402
from runner import places, scaled, sized, words  # noqa: E402

EXPLAINED = ROOT / "agreement" / "sized_explained.toml"
OUT = ROOT / "data" / "agreement"
DIRECTIONS = ("below", "above", "either")
OUTCOMES = ("agree_full", "agree_summary", "no_value", "vacuous", "bound", "documented", "not_judged", "known", "explained", "differs")


# ------------------------------------------------------------- comparison

close, summaries_agree = sized.near, sized.summaries_agree


KEPT_APART = "one answer is kept whole and the other as a summary, both of one length, which this lane does not compare"


def lengths(a, b) -> str:
    """"length N against M" of two lookups of different lengths, "" where the lengths are equal: how an answer is kept follows from its
    length in every asset cut so far (runner/sized.py FULL_MAX), and is asked here and not taken for granted."""
    n, m = (len(x[1]) if x[0] == "full" else x[1]["n"] for x in (a, b))
    return f"length {n} against {m}" if n != m else ""


def compare(spec: dict, a, b, tol: dict, partial=(False, False)) -> tuple[str, str]:
    """(agree_full | agree_summary | no_value | vacuous | differs, detail) of two lookups (runner.sized.lookup)."""
    if a[0] == b[0] == "full":
        oc, detail = ag.compare_sides(spec, refs.flatten(a[1]), refs.flatten(b[1]), *partial, tol)
        if oc == "agree" and all(pmod.says_none(refs.flatten(x[1])) for x in (a, b)):
            return pmod.NO_VALUE, detail
        return ("agree_full" if oc == "agree" else oc), detail
    if a[0] != b[0]:
        return "differs", lengths(a, b) or KEPT_APART
    ok, detail = summaries_agree(a[1], b[1], tol, spec.get("compare", "values"))
    if ok and a[1]["kind"] != "tuple" and 0 < a[1]["nan"] == a[1]["n"]:
        return pmod.NO_VALUE, detail
    return ("agree_summary" if ok else "differs"), detail


def within_bounds(spec: dict, a, b, tol: dict, cond: list[float]) -> str:
    """"" where every number of two lookups lies within the tolerance or the computed bound of its element, else the
    first that does not. A summary's sampled values are held to their own bounds, the rest of it (sum, extremes,
    deciles, projections) to the largest."""
    if a[0] != b[0]:
        return "a full vector against a summary"
    if a[0] == "full":
        x, y, at = refs.flatten(a[1]), refs.flatten(b[1]), range(len(cond))
    else:
        x, y, at = a[1]["val"], b[1]["val"], a[1].get("idx", [])
        if a[1]["kind"] == "tuple" or a[1]["n"] != len(cond) or b[1].get("idx") != at:
            return "no vector of one number for each element"
    if not len(x) == len(y) == len(at):
        return f"length {len(x)} against {len(y)}"
    for i, p, q in zip(at, x, y):
        if not close(p, q, tol) and not (p is not None and q is not None and abs(p - q) <= cond[i] and math.isfinite(p) and math.isfinite(q)):
            return f"index {i}: {p!r} against {q!r}, bound {cond[i]:.3g}"
    oc, detail = compare(spec, a, b, dict(tol, abs=tol["abs"] + max(cond, default=0.0)))
    return detail if oc == "differs" else ""


# ------------------------------------------------------------------ judge

class Asset:
    """The parts of a sized asset the lane reads."""

    def __init__(self, d: Path):
        self.dir = d
        self.manifest = {k: s for _f, k, s in refs.load_manifest(str(d))}
        metas = {p.parent.name: json.loads(p.read_text()) for p in sorted((d / sized.FIXTURES).glob("*/meta.json"))}
        self.tags = {g: set(m.get("tags", [])) | {"directed" if m["directed"] else "undirected"} for g, m in metas.items()}
        self.nodes = {g: int(m["n"]) for g, m in metas.items()}
        files = {f"fixtures/{g}/meta.json": json.dumps(m).encode() for g, m in metas.items()}
        files |= {f"manifest/{p.name}": p.read_bytes() for p in (d / "manifest").glob("*.yaml")}
        self.rows = {(r["fixture"], r["entry"], r["oracle"]): r for r in refpack.rows(files)}
        self.packs = collections.defaultdict(dict)
        for p in sorted((d / sized.GOLDEN).glob("*/*.json.gz")):
            g = p.name.removesuffix(".json.gz")
            if g in metas:
                self.packs[g][p.parent.name] = json.loads(gzip.decompress(p.read_bytes()))
        self._bounds: dict = {}
        self._weights: dict = {}
        self._graphs: dict = {}

    def weights(self, g: str) -> list[float]:
        """The weights of a network."""
        if g not in self._weights:
            with (self.dir / sized.FIXTURES / g / "edges.csv").open(newline="") as f:
                self._weights[g] = [float(r["weight"]) for r in csv.DictReader(f) if "weight" in r]
        return self._weights[g]

    def graph(self, g: str):
        """The network, for the rules of runner/words.py."""
        if g not in self._graphs:
            with (self.dir / sized.FIXTURES / g / "edges.csv").open(newline="") as f:
                edges = [(int(r["from"]), int(r["to"]), float(r.get("weight") or 1.0)) for r in csv.DictReader(f)]
            self._graphs = {g: objmod.Graph(self.nodes[g], "directed" in self.tags[g], edges, True)}         # one at a time
        return self._graphs[g]

    def bounds_of(self, g: str, e: str, a: str, b: str) -> list[float] | None:
        """The computed bound of each element of a pair (fuzz/compare.py conditioned_of); None without one."""
        spec, key = self.manifest[e], (g, e, a, b)
        if not spec.get("conditioned") or g not in self.nodes:
            return None
        if key not in self._bounds:
            got = bounds.conditioned_of(spec, self.nodes[g], (self.dir / sized.FIXTURES / g / "edges.csv").read_text(),
                                        "directed" in self.tags[g], [(spec["oracles"].get(o) or {}) for o in (a, b)])
            self._bounds[key] = got if got and all(isinstance(x, float) for x in got) else None
        return self._bounds[key]


def judge(asset: Asset, known: dict, library: dict, explained: list[dict]) -> tuple[list[dict], dict]:
    """(pair rows, counts of the sides)."""
    pairs, sides = [], collections.Counter()
    for g, packs in sorted(asset.packs.items()):
        for e in sorted({e for p in packs.values() for e in (*p["entries"], *p.get("skipped", {}))}):
            spec = asset.manifest.get(e)
            if spec is None:
                sides["not_in_manifest"] += sum(sized.lookup(p, e) is not None for p in packs.values())
                continue
            have = {}
            for o in sorted(packs):
                rec = sized.lookup(packs[o], e)
                if rec is None:
                    continue
                row = asset.rows.get((g, e, o))
                state = "not_in_plan" if row is None else "skipped" if rec[0] == "skipped" else row["class"]
                sides[state] += 1
                if state not in ("not_in_plan", "skipped", "undefined"):
                    have[o] = (row, rec)
            names = sorted(have)
            compared = set()
            for i, a in enumerate(names):
                for b in names[i + 1:]:
                    if library.get(a, a) == library.get(b, b):
                        continue
                    compared |= {a, b}
                    pairs.append(judge_pair(asset, g, e, spec, a, b, have, known, explained, library))
            sides["compared"] += len(compared)
            sides["alone"] += len(set(names) - compared)
    return pairs, dict(sorted(sides.items()))


def judge_pair(asset, g, e, spec, a, b, have, known, explained, library=None) -> dict:
    (ra, va), (rb, vb) = have[a], have[b]
    if spec.get("scaled"):          # each side's bound by the size of its own values
        ra, rb = (dict(r, abs=r["abs"] * scaled.size(spec, v[1], lambda: asset.weights(g))) for r, v in ((ra, va), (rb, vb)))
    tol = ag.pair_tol(ra, rb, ag.precision(spec, a), ag.precision(spec, b))
    out = {"fixture": g, "entry": e, "a": a, "b": b, "abs": tol["abs"], "rel": tol["rel"], "outcome": "bound", "why": "", "detail": ""}
    if ra["compare"] in ag.BOUNDS or rb["compare"] in ag.BOUNDS:
        if va[0] == vb[0] == "full":
            limits = [pmod.how(spec, (spec.get("oracles") or {}).get(x) or {}) for x in (a, b)]
            why = pmod.limited(refs.flatten(va[1]), refs.flatten(vb[1]), *limits, tol)
            return out | {"outcome": "differs", "detail": why} if why else out
        return out | {"detail": "a summary does not order every value"}
    partial = tuple("partial" in r["flags"].split(";") for r in (ra, rb))
    oc, detail = compare(spec, va, vb, tol, partial)
    if oc == "agree_full" and spec.get("scaled"):
        zero = scaled.zero_apart(spec, refs.flatten(va[1]), refs.flatten(vb[1]), scaled.least(spec, asset.weights(g)))
        oc, detail = ("differs", zero) if zero else (oc, detail)
    out.update(outcome=oc, detail=detail)
    if oc != "differs":
        return out
    if "documented" in (ra["class"], rb["class"]):
        ok, wrong = as_the_forms_say(asset, g, e, spec, {a: have[a], b: have[b]}, tol)
        if ok:
            return out | {"outcome": "documented", "why": f"as declared: {wrong}"}
        if ok is None:
            wrong, open_ = in_their_words(asset, g, e, spec, {a: have[a], b: have[b]})
            # the rule reads the documented side alone: the other one stands by a third tool, or by nothing
            open_ += [f"{UNHELD}: {o}" for o in (a, b) if not wrong and not open_ and have[o][0]["class"] != "documented"
                      and o != "definition" and not stands(asset, g, e, spec, o, (a, b), have, library or {})]
        if not wrong:
            return out | {"outcome": pmod.NOT_JUDGED if open_ else "documented", "why": "; ".join(open_)}
        detail = out["detail"] = f"{detail}{ag.UNDECLARED}{wrong}"
    cond = None if any(partial) else asset.bounds_of(g, e, a, b)
    if cond and not within_bounds(spec, va, vb, tol, cond):
        return out | {"outcome": "agree_" + va[0], "why": "bound", "detail": f"{detail}; within the computed bounds, the largest {max(cond):.3g}"}
    if va[0] == vb[0] == "full":
        recs = ag.known_for(known, e, a, b, asset.tags[g], (refs.flatten(va[1]), refs.flatten(vb[1]), *partial),
                            spec.get("compare", "values"), (asset.nodes.get(g, 0), 1.0))
    else:
        recs = [r for r in summary_keys(known, e, a, b, asset.tags[g])
                if summary_within(r, spec, va, vb, a, asset.nodes.get(g, 0), partial)]
    if recs:
        return out | {"outcome": "known", "why": ";".join(sorted({f"{r['tool']}:{r['class']}:{r['group']}" for r in recs}))}
    for x in explained:
        if x["entry"] == e and {a, b} & set(x["tools"]) and g in x["fixtures"]:
            first = a if a in x["tools"] else b
            t, o = (va, vb) if first == a else (vb, va)
            why = explains(x, spec, t, o, tol, partial)
            if why:
                return out | {"detail": f"{detail}; more than {EXPLAINED.name} explains: {why}"}
            x["used"] = x.get("used", 0) + 1
            return out | {"outcome": "explained", "why": x["class"]}
    return out


def stands(asset, g, e, spec, o, pair, have, library) -> bool:
    """Whether side `o` of the cell agrees with a side of another library that declares no difference, outside the pair."""
    for x, (row, v) in have.items():
        if x in pair or row["class"] == "documented" or library.get(x, x) == library.get(o, o) \
                or row["compare"] in ag.BOUNDS or have[o][0]["compare"] in ag.BOUNDS:
            continue
        got = judge_pair(asset, g, e, spec, *sorted((o, x)), have, {}, [], library)
        if got["outcome"] in ("agree_full", "agree_summary", pmod.NO_VALUE):
            return True
    return False


NOT_ASKED = "declared form not asked here"
NO_READING = f"{NOT_ASKED}, its reading was not computed on this network"
SMALL_TOO, NOWHERE = "the small networks ask it", "it is asked nowhere"
SAMPLED = f"{NOT_ASKED}, a summary shows too little"
IN_SUMMARY = "by the length, the counts of NaN and infinities, the numbers drawn, the sum, the extremes and the largest values of the two summaries"
UNHELD = "held to nothing here, no other tool without a declared difference agrees with it"


@functools.cache
def on_the_small(entry: str, side: str, reading: str) -> bool:
    """Whether some network of the small corpus has the side's answer and the output that a `same_as` of its block names."""
    src, _, name = reading.rpartition("/")
    has = lambda o, e: {p.parent.name for p in (ROOT / "harness" / "golden" / o).glob(f"*/{e}.csv")}  # noqa: E731
    return bool(has(side, entry) & has(src or name, name if src else entry))


def left_open(asset, g: str, e: str, side: str, block: dict) -> str:
    """Why a documented side of a pair stays at its word."""
    if "expect" not in block:
        return pmod.WORDS
    lacks = [nm for nm in dmod.same_as(dmod.forms_on(block["expect"], g))
             if sized.lookup(asset.packs[g].get(nm.rpartition("/")[0] or nm), nm.rpartition("/")[2] if "/" in nm else e) is None]
    if not lacks:
        return SAMPLED
    return f"{NO_READING}, {SMALL_TOO if any(on_the_small(e, side, nm) for nm in lacks) else NOWHERE}"


def as_the_forms_say(asset, g, e, spec, sides: dict, tol: dict) -> tuple[bool | None, str]:
    """Whether a pair differs as the `expect` of its documented sides says (runner/declared.py holds_pair). None, not asked: a side
    of the difference has words alone, the pack lacks the output that a `same_as` names, or a summary shows too little. Two
    summaries are asked where one side alone declares, and one constant where the other has no value: by everything they hold that
    such a constant decides (runner/sized.py filled_apart)."""
    blocks = {n: (spec.get("oracles") or {}).get(n) or {} for n in sides}
    expect = {n: dmod.forms_on(b["expect"], g) if row["class"] == "documented" and "expect" in b else None
              for (n, b), (row, _v) in zip(blocks.items(), sides.values())}
    if any(row["class"] == "documented" and (expect[n] is None or "partial" in row["flags"].split(";") or g in blocks[n].get("pending_on", []))
           for n, (row, _v) in sides.items()):
        return None, ""
    (a, (_ra, va)), (b, (_rb, vb)) = sides.items()
    mode, clean = spec.get("compare", "values"), lambda v: [math.nan if x in (None, "NA") else float(x) for x in v]
    if va[0] == vb[0] == "full":
        x, y = clean(refs.flatten(va[1])), clean(refs.flatten(vb[1]))
    elif va[0] == vb[0] and mode == "values" and "tuple" not in (va[1]["kind"], vb[1]["kind"]):
        side = a if expect[b] is None else b
        put = [dmod.constants(f["values"]) for f in expect[side] or [] if set(f) == {"values"}]
        if (expect[a] is None) == (expect[b] is None) or len(put) != len(expect[side]) \
                or {repr(at) for _c, at in put} != {repr(places.NO_VALUE)} or len({float(c) for cs, _at in put for c in cs}) != 1:
            return None, ""             # another form, or more than one constant
        plain, own = (vb, va) if side == a else (va, vb)
        c = float(put[0][0][0])
        why = sized.filled_apart(plain[1], own[1], tol, c)
        if not why and own[1]["nan"]:
            return None, ""             # some places filled and some not: which ones, no summary says
        return not why, why or f"{c!r} where the other side has no value, {IN_SUMMARY}" + (
            ", and the projections" if c == 0 or math.isinf(c) else "")
    elif va[0] != vb[0] and all("values" in f for x in expect.values() for f in x or []):
        return (False, f"{lengths(va, vb)}, which no constant explains") if lengths(va, vb) else (None, "")
    else:
        return None, ""

    def named(forms):
        out = {}
        for nm in dmod.same_as(forms):
            src, _, other = nm.rpartition("/")
            v = sized.lookup(asset.packs[g].get(src or nm, {"entries": {}}), other if src else e)
            out[nm] = clean(refs.flatten(v[1])) if v is not None and v[0] == "full" == va[0] else None
        return out
    ok, why = dmod.holds_pair(expect[a], x, expect[b], y, tol, named(expect[a]), named(expect[b]), "values" if mode in ag.BOUNDS else mode,
                              graph=lambda: asset.graph(g))
    return ok, why


def in_their_words(asset, g, e, spec, sides: dict) -> tuple[str, list[str]]:
    """(what is wrong with a documented side by the rule of its words, what was not judged of the sides) of a pair that
    differs. Judged are the sides whose block has no `expect`, by runner/words.py on the full answer; a summary shows
    too little of one. A declared form (`expect`) is asked by as_the_forms_say; where it cannot be, and where no rule decides,
    the side stays at its word."""
    open_ = []
    for name, (row, v) in sides.items():
        if row["class"] != "documented":
            continue
        block, why = (spec.get("oracles") or {}).get(name) or {}, None
        if (e, name) in words.OWN and "expect" not in block and v[0] == "full" and "partial" not in row["flags"].split(";") \
                and g not in block.get("pending_on", []):
            rows = v[1] if words.OWN[e, name] in words.OF_ROWS else refs.flatten(v[1])
            why = words.told(e, name, asset.graph(g), rows, block, g)
        if why:
            return f"{name} gives {why}", []
        if why is None:
            open_.append(f"{left_open(asset, g, e, name, block)}: {name}")
    return "", open_


def numbers(v) -> list[float]:
    """The numbers of a lookup at fixed places: a full vector, or a summary's sample, sum, extremes and quantiles."""
    if v[0] == "full":
        return refs.flatten(v[1])
    s = v[1]
    return refs.flatten([*s["val"], *(s[k] for k in ("sum", "min", "max") if s.get(k) is not None), *s.get("q", []), *s.get("top", [])])


def explains(x: dict, spec: dict, t, o, tol: dict, partial=(False, False)) -> str:
    """Why an explanation does not cover the difference between its tool's lookup and the other's, empty when it
    does: the two within `within`, and the tool's numbers on the side `direction` says."""
    room = {"abs": float(x["within"].get("abs", 0)), "rel": float(x["within"].get("rel", 0))}
    oc, detail = compare(spec, t, o, room, partial)
    if oc == "differs":
        return f"{detail} is past within {x['within']}"
    sign = {"below": 1, "above": -1}.get(x["direction"])
    for p, q in zip(numbers(t), numbers(o)) if sign else ():
        if sign * (p - q) > tol["abs"] + tol["rel"] * max(abs(p), abs(q)):
            return f"{p!r} is not {x['direction']} {q!r}"
    return ""


def summary_keys(known: dict, e: str, a: str, b: str, tags: set) -> list[dict]:
    """The known keys of a pair by their `when` and `against` alone (scripts/agreement.py known_for reads
    the sizes from full vectors). A key with `gives`, `other`, a `cause` or `same_as` is left out: a
    summary does not show every value, and the sized lane reads no edges."""
    return [r for side, other in ((a, b), (b, a), (ag.ANY, None)) for r in known.get((e, side), [])
            if not any(r.get(k) for k in ("gives", "other", "cause", "same_as")) and ("when" not in r or set(r["when"]) & tags)
            and (r.get("against") is None or other in r["against"])]


def summary_within(r: dict, spec: dict, va, vb, a: str, n: int, partial) -> bool:
    """Whether two lookups, at least one a summary, differ by no more than the key's `within`
    (fuzz/triage.py): `peak` reads the summaries' extremes, weights count as 1 (`weighted` can only
    narrow), and a NaN or an infinity on one side alone is never within."""
    w = r.get("within") or {}
    if isinstance(w.get("abs"), list):          # bounds by column, which a summary does not keep apart
        return False
    if va[0] != vb[0]:
        return bool(w.get("shape"))
    if va[1]["n"] != vb[1]["n"] or va[1]["kind"] == "tuple" or vb[1]["kind"] == "tuple":
        return bool(w.get("shape"))
    tops = [max((abs(x) for x in (v[1]["min"], v[1]["max"]) if x is not None), default=0.0) for v in (va, vb)]
    peak = min(tops) if r["tool"] == ag.ANY else tops[1] if r["tool"] == a else tops[0]
    room = sum(float(w.get(k, 0)) * n ** p for p, k in enumerate(("abs", "nodes", "pairs", "cubes"))) + \
        float(w.get("peak", 0)) * peak
    return compare(spec, va, vb, {"rel": float(w.get("rel", 0)), "abs": room}, partial)[0] != "differs"


def load_explained(path: Path = EXPLAINED) -> list[dict]:
    rs = tomllib.loads(path.read_text()).get("explained", []) if path.exists() else []
    for r in rs:
        if not all(r.get(k) for k in ("entry", "tools", "fixtures", "class", "why")) or \
                r["class"] not in ("convention", "tool_defect", "limitation", "not_unique", "precision"):
            raise SystemExit(f"{path}: {r.get('entry')}: needs entry, tools, fixtures, why and class convention, tool_defect, limitation, not_unique or precision")
        if r["class"] in ("tool_defect", "limitation") and not r.get("finding"):
            raise SystemExit(f"{path}: {r['entry']}: a {r['class']} names its finding")
        w = r.get("within")
        if not isinstance(w, dict) or not w or set(w) - {"abs", "rel"} or \
                not all(isinstance(v, (int, float)) and 0 < v < math.inf for v in w.values()) or w.get("rel", 0) >= 1:
            raise SystemExit(f"{path}: {r['entry']}: needs within = {{abs, rel}}, the size of the difference it explains")
        if r["entry"] in {*ag.fuzz_triage().labels()["names"], *ag.fuzz_triage().labels()["beside"]}:
            raise SystemExit(f"{path}: {r['entry']}: its values are names (harness/labels.toml), and a difference of names has no size")
        if r.get("direction") not in DIRECTIONS:
            raise SystemExit(f"{path}: {r['entry']}: needs direction, one of {', '.join(DIRECTIONS)}: where the first of "
                             "`tools` lies against the other side")
    return rs


# ----------------------------------------------------------------- plants

def plants(asset: Asset, pairs: list[dict]) -> list[dict]:
    """The plants of the module text, on the first real pairs that can carry them."""
    out = []

    def add(name, p, a, b, expect):
        oc, detail = compare(asset.manifest[p["entry"]], a, b, {"abs": p["abs"], "rel": p["rel"]})
        out.append({"plant": name, "row": f"{p['fixture']}/{p['entry']}/{p['a']}~{p['b']}", "expect": expect,
                    "outcome": oc, "ok": oc == expect, "detail": detail})

    def moved(x, p, k):
        return x + k * (p["abs"] + p["rel"] * abs(x)) / (1 - p["rel"] if k > 1 else 1)
    want = {"full", "summary", "sha"}
    for p in pairs:
        if not want:
            break
        if not p["outcome"].startswith("agree") or p["why"] == "bound":
            continue
        a, b = (sized.lookup(asset.packs[p["fixture"]][o], p["entry"]) for o in (p["a"], p["b"]))
        loose = 0 < p["rel"] + p["abs"] and p["rel"] < 0.1
        if "full" in want and p["outcome"] == "agree_full" and loose and a[1] and all(
                isinstance(v, float) and math.isfinite(v) and v for v in a[1]):
            want.discard("full")
            for name, k, expect in (("full far", 2.0, "differs"), ("full near", 0.5, "agree_full")):
                add(name, p, a, ("full", [moved(a[1][0], p, k), *a[1][1:]]), expect)
        elif "summary" in want and p["outcome"] == "agree_summary" and loose and p["rel"] < 1e-6 and a[1]["kind"] == "float" and "proj" in a[1]:
            # a vector with the summary's kind of values, so that unsampled positions can be changed
            n = 4000
            vals = [1.0 + (i * 7919 % n) / n for i in range(n)]
            base = sized.summarize(vals)
            free = sorted(set(range(n)) - set(base["idx"]))
            want.discard("summary")
            v = list(vals)
            v[base["idx"][5]] = moved(v[base["idx"][5]], p, 2.0)
            add("sampled position far", p, ("summary", base), ("summary", sized.summarize(v)), "differs")
            v = list(vals)
            v[base["idx"][5]] = moved(v[base["idx"][5]], p, 0.5)
            add("sampled position near", p, ("summary", base), ("summary", sized.summarize(v)), "agree_summary")
            v = list(vals)
            i, j = free[10], free[-10]
            v[i], v[j] = v[j], v[i]
            add("unsampled values swapped", p, ("summary", base), ("summary", sized.summarize(v)), "differs")
        elif "sha" in want and p["outcome"] == "agree_summary" and p["rel"] == p["abs"] == 0 and a[1]["kind"] == "int":
            want.discard("sha")
            changed = dict(b[1], sha=hashlib.sha256(b"one unsampled value changed").hexdigest())
            add("whole-number vector changed", p, a, ("summary", changed), "differs")
    for p in [p for p in pairs if p["why"] == "bound" and p["outcome"] == "agree_summary"][:1]:
        g, e = p["fixture"], p["entry"]
        a, b = (sized.lookup(asset.packs[g][o], e) for o in (p["a"], p["b"]))
        cond, tol, idx = asset.bounds_of(g, e, p["a"], p["b"]), {"abs": p["abs"], "rel": p["rel"]}, a[1]["idx"]
        k = max(range(len(idx)), key=lambda i: abs(a[1]["val"][i]))
        room = tol["abs"] + tol["rel"] * abs(a[1]["val"][k])
        far = dict(b[1], val=[*b[1]["val"][:k], a[1]["val"][k] + 2 * max(cond[idx[k]], room), *b[1]["val"][k + 1:]])
        why = within_bounds(asset.manifest[e], a, ("summary", far), tol, cond)
        out.append({"plant": "past the computed bound", "row": f"{g}/{e}/{p['a']}~{p['b']}", "expect": "differs",
                    "outcome": "differs" if why else "agree_summary", "ok": bool(why), "detail": why})
    return out + [{"plant": w, "row": "", "expect": "", "outcome": "no pair to plant in", "ok": False, "detail": ""} for w in sorted(want)]


# ----------------------------------------------------------------- driver

def open_asset(path: Path, tier: str, pin: dict, dest: Path) -> Path:
    """The asset unpacked under `dest`, held to the pin and to its own FILES.sha256."""
    if not pin:
        raise SystemExit(f"agreement/pin.toml: no [sized.{tier}]")
    have = hashlib.sha256(path.read_bytes()).hexdigest()
    if have != pin["sha256"]:
        raise SystemExit(f"{path.name} refused: sha256 {have}, agreement/pin.toml [sized.{tier}] {pin['sha256']}")
    files = refpack.read_tar_zst(path)
    listed = dict(reversed(ln.split("  ", 1)) for ln in files["FILES.sha256"].decode().splitlines())
    bad = sorted(k for k in (set(files) - {"FILES.sha256"}) | set(listed) if k not in files or listed.get(k) != refpack.sha(files[k]))
    if bad:
        raise SystemExit(f"{path.name} refused: {len(bad)} files are not FILES.sha256's (the first: {bad[0]})")
    meta = json.loads(files["SIZED.json"])
    if (meta["tier"], meta["version"], meta["harness_commit"]) != (tier, pin["tag"], pin["commit"]):
        raise SystemExit(f"{path.name} refused: tier, tag or commit is not the pinned one")
    for rel, data in files.items():
        if rel.startswith(("manifest/", sized.GOLDEN + "/")) or rel.endswith(("/meta.json", "/edges.csv")):
            if ".." in rel.split("/") or rel.startswith("/"):
                raise SystemExit(f"{path.name} refused: path {rel}")
            p = dest / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)
    return dest


def build(assets: dict[str, Asset], pin: dict, kdir: Path) -> tuple[dict, list[str], str, dict]:
    """({path: text}, problems, the full pair table, summary) of {tier: asset}."""
    known, kdigest = ag.load_known(kdir)
    library, _names = ag.tools_info()
    explained = load_explained()
    table, rows, tiers, problems, made = [], [], {}, [], []
    for tier, asset in assets.items():
        pairs, sides = judge(asset, known, library, explained)
        made = made or plants(asset, pairs)
        by = collections.defaultdict(collections.Counter)
        for p in pairs:
            by[(p["entry"], p["a"], p["b"])][p["outcome"]] += 1
        rows += [{"tier": tier, "entry": e, "a": a, "b": b, **{o: c[o] for o in OUTCOMES}} for (e, a, b), c in sorted(by.items())]
        count = collections.Counter(p["outcome"] for p in pairs)
        tiers[tier] = {"networks": len(asset.packs), "entries": len({p["entry"] for p in pairs}), "sides": sides,
                       "pairs": {o: count[o] for o in OUTCOMES if count[o]},
                       "at_their_word": {k: sum(p["outcome"] == pmod.NOT_JUDGED and x in p["why"] for p in pairs)
                                         for k, x in (("words_alone", pmod.WORDS), ("reading_missing_tested_on_the_small", f"{NO_READING}, {SMALL_TOO}"),
                                                      ("reading_missing_tested_nowhere", f"{NO_READING}, {NOWHERE}"),
                                                      ("summary_shows_too_little", SAMPLED),
                                                      ("other_side_held_to_nothing", UNHELD))}
                       | {"pairs": sum(p["outcome"] == pmod.NOT_JUDGED for p in pairs)}}
        table += [dict(p, tier=tier, abs=repr(p["abs"]), rel=repr(p["rel"])) for p in pairs]
        problems += [f"unexplained: {p['fixture']}/{p['entry']}/{p['a']}~{p['b']}: {p['detail']}" for p in pairs if p["outcome"] == "differs"]
    problems += [f"plant {x['plant']} at {x['row']}: {x['outcome']}, planted for {x['expect']}" for x in made if not x["ok"]]
    problems += [f"{EXPLAINED.name}: {x['entry']} on {', '.join(x['fixtures'])} explains no difference: drop it" for x in explained if not x.get("used")]
    text = ag.csv_text(["tier", "fixture", "entry", "a", "b", "outcome", "abs", "rel", "why", "detail"], table)
    summary = {"schema": 1, "assets": {t: pin[t] for t in assets}, "tiers": tiers, "known_keys_sha256": kdigest,
               "plants": [{k: v for k, v in x.items() if k != "detail"} for x in made],
               "table": {"sha256": hashlib.sha256(text.encode()).hexdigest(), "lines": len(table)}}
    return ({OUT / "sized.csv": ag.csv_text(["tier", "entry", "a", "b", *OUTCOMES], rows),
             OUT / "sized-summary.json": json.dumps(summary, indent=1) + "\n"}, problems, text, summary)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("cmd", choices=("judge", "check"))
    ap.add_argument("--assets", type=Path, required=True, help="directory of sized-TIER-TAG.tar.zst of agreement/pin.toml [sized.TIER]")
    ap.add_argument("--known", type=Path, default=ag.KNOWN)
    ap.add_argument("--tables", type=Path, help="write the full pair table (sized-rows.csv) into this directory")
    a = ap.parse_args(argv)
    pin = tomllib.loads(ag.PIN.read_text()).get("sized") or {}
    with tempfile.TemporaryDirectory() as tmp:
        assets = {}
        for tier in sized.TIERS:
            p = pin.get(tier) or {}
            assets[tier] = Asset(open_asset(a.assets / f"sized-{tier}-{p.get('tag')}.tar.zst", tier, p, Path(tmp) / tier))
        files, problems, table, summary = build(assets, pin, a.known)
    if a.tables:
        a.tables.mkdir(parents=True, exist_ok=True)
        (a.tables / "sized-rows.csv").write_bytes(table.encode())
    for tier, t in summary["tiers"].items():
        print(f"{tier}: networks {t['networks']}, entries {t['entries']}, pairs {t['pairs']}, at their word {t['at_their_word']}, sides {t['sides']}")
    print("plants " + ", ".join(f"{x['plant']}: {x['outcome']}" for x in summary["plants"]))
    if problems:
        print("\n".join(problems[:60]), file=sys.stderr)
        print(f"{len(problems)} problem(s)" + ("; nothing written" if a.cmd == "judge" else ""), file=sys.stderr)
        return 1
    if a.cmd == "check":
        stale = [str(p.relative_to(ROOT)) for p, t in files.items() if not p.exists() or p.read_bytes() != t.encode()]
        if stale:
            print("stale: " + ", ".join(stale) + " (run: python3 scripts/sized_agreement.py judge --assets DIR)", file=sys.stderr)
            return 1
        print("sized agreement current; every difference is explained")
        return 0
    for p, t in files.items():
        p.write_bytes(t.encode())
    print("wrote " + ", ".join(str(p.relative_to(ROOT)) for p in files))
    return 0


if __name__ == "__main__":
    sys.exit(main())
