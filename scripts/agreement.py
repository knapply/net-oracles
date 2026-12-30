#!/usr/bin/env python3
"""Cross-tool agreement: every tool's reference outputs judged against the
definition oracle and the other tools on the fixtures of a released reference
pack, and the `checked` states of data/capabilities.csv generated from those
judged rows.

    python3 scripts/agreement.py judge --pack FILE [--known DIR]     # write data/agreement/ and the checked states
    python3 scripts/agreement.py check --pack FILE [--known DIR]     # fail if any of them is stale
    python3 scripts/agreement.py trace                               # fail if a checked row has no judged row

The pack is the one agreement/pin.toml names (tag, commit, sha256 of
refpack-TAG.tar.zst, the networks it holds): it is refused unless its sha256,
PACK.json's tag and harness commit and its networks are the pinned ones, and
every file is checked against FILES.sha256 (runner.references.open_pack).
scripts/pins.py fails when the tree has a network the pinned pack does not hold
and no list names; summary.json counts the networks judged and names those of
the tree that are not (fixtures_not_judged). Nothing in the pack is run: the
goldens are parsed as numbers.

Sides. A row of the pack's rows.tsv is one (fixture, entry, oracle): a side.
A side has a value when its class is not `undefined` and its golden file
exists (the oracle `base/variant` reads entry `variant` of `base`, `lines`
picks lines of it); its values are put in the entry's comparison mode
(runner.references.mode_values), as the verify lane does for a candidate. A
side declared undefined whose golden holds a finite value is
`undefined_valued`: where the definition is declared undefined too, the pair
is `value_vs_undefined` (the tool encodes an undefined value as a number: a
convention); otherwise it is not compared.

Pairs. Two sides of one (fixture, entry) are compared when both have values
and their tools belong to different libraries (data/tools.json `library`;
python-igraph against igraph would compare one library with itself). The
tolerance of a pair is the sum of the two sides' tolerances, abs and rel
apart. Why the sum: a side's tolerance is how far a correct candidate may lie
from that reference, so two references that a correct candidate matches lie
within t_a + t_b of each other (the triangle inequality through the
candidate), and no closer bound holds: two correct deterministic references
may sit on either side of the value. One tolerance alone (the looser side's,
once) would call such a pair a disagreement; twice the looser side's, the
rule until 23 December 2026, is the same bound when the two tolerances are
equal and too wide when they are not (Gephi's eigenvector, abs 0.02, was held
to 0.04 against sides exact to 2e-11). Measured on the tree when the rule
changed: of 78,020 agreeing pairs, 12 agreed only beyond the looser tolerance
taken once. Six have equal tolerances on both sides and agree under the sum
as before (cx_cfb_approx, cx_cfb_raw, cx_cfb_subset, cx_cfb_subset_nx and
cx_ecfb_raw, definition against NetworkX on real_small_senate_month, and
louvain_quality_weighted, Gephi against igraph on real_small_activsg200; the
four rows of these that one tolerance alone would leave without a second
source keep it). Three no longer agree: eigenvector on
real_small_borders_africa, Gephi against the definition, igraph and
python-igraph, 0.026 apart, which Gephi's block declares (differs_on). Three
were HITS authorities on real_small_go_slim, graph-blas against the
definition, NetworkX and scikit-network, which now agree within graph-blas'
own tolerance, derived from its stopping rule (harness/check_manifest.py).
A side that declares a `precision` in the manifest is the exact value of an entry whose rows leave room
for a candidate's draws, and counts with its precision in place of its tolerance (pair_tol); with the room on
both sides, NetworkX's visits of a restarting walk from before it was given the number of parallel edges
agreed with the exact ones on three networks where they lie up to 0.04 apart.
The fuzz triage keeps twice the looser side's for now (fuzz/triage.py). The comparison is runner.judge.compare (NaN matches NaN only,
equal infinities match); a `partial` side is compared where it publishes a
value. An entry compared as a distribution (a seed sample, harness/randomized.md) is
compared by law instead (compare_distribution: two-sample tests per statistic, Holm at the
entry's alpha). Outcomes:

    agree       equal within the pair's tolerance, on at least one number
    agree_no_value  both sides say that there is no value (NaN or NA in every cell), and so does the
                definition, or an answer worked out by hand: the measure is undefined there, and
                the tool says so
    no_value    both sides say so, and there is no definition and no answer by hand (or the definition's
                script stops at a size of its own, agreement/no_value.toml): two tools decline alike,
                which is evidence of a kind and no agreeing value
    constant    equal, on an entry whose every reference output in the pack is
                one constant (runner.references.constant_references: a `*_valid`
                entry answering 1 everywhere): no evidence, since two tools
                writing the same constant say nothing about the input
    vacuous     both vectors empty, or nothing published: no evidence
    bound       either side is a one-sided bound (compare ge or le), and some
                answer satisfies both: no value is established. A value beyond
                the bound, outside the measure's range or NaN, and two unequal
                statements of one limit, differ (runner/pairs.py limited)
    documented  differ, and either side's row is documented (differs_when,
                differs_on, pending_on), as its block declares where the block
                has an `expect` (harness/declared.md): a value that fits neither
                the other side nor the declared form is no documented
                difference, and falls to the lines `known` and `differs`. Each of
                the two values is judged: the documenting side's by its form, the
                other's by the same comparison where the form reads it (twice the
                value), by a form of its own, by a side of another library that
                gives it, or by an answer worked out by hand (runner/pairs.py)
    other_unjudged  as documented, but the declared form reads the documenting
                side's value alone (a reading, a constant, a property) and
                nothing judges the other value: the declaration holds, and the
                other side's value rests on that side alone
    not_judged  the lane says nothing of the pair, and the detail says why. "declared
                in words alone": they differ, and no rule judged the value of the
                side whose block has words alone (none is written, or it did not
                decide), so that any value would have passed. "rounding decides":
                a pair of seeded searches of which every statistic has a law that
                one unit in the last place of the resolution changes there
                (runner/rounding.py), so that another processor has another. Where
                rounding decides only some of the statistics, the others are
                compared and the detail names what was left out
    untested    differ, and the reading or the property that would test the
                declared difference is not at hand (the detail names it): no
                verdict, and no convention for the documenting tool
    known       differ, explained by a known disagreement key (--known, the
                fuzz lane's fuzz/known/*.toml when present: entry, tool or *,
                against, when) with its class and group
    differs     differ, and nothing explains it

Units. For each side of a tool (an entry of data/tools.json other than the
definition) the unit (fixture, entry, tool) is settled from its pairs: against
the definition oracle when the definition has a value there, else against the
other sides.

    agree       agrees with the definition; without one, with another side
                (two documented sides agreeing with each other share a
                convention: that is `convention`)
    convention  differs, and the tool's own row is documented, or a known key
                of class convention blames the tool
    known_bug   differs, and a known key of class oracle_bug blames the tool
                (or its script): no evidence either way
    excluded    differs, and a known key of class harness, or `*`, explains it
    unconfirmed differs only where the other side is documented or blamed
    differs     differs, unexplained
    untested    differs, and what would test its declared difference is missing
    agree_no_value, no_value  nothing but pairs of that outcome: counted beside the agreeing
                units, never among them, and no state rests on one
    vacuous, constant, bound, alone (no other side with a value), undefined,
    undefined_valued, notrun
    one_source  equal, but only to sides of the tool's own lineage: a definition
                that restates this tool's procedure, or a definition whose
                formula our script applied to what the tool gives
                (agreement/lineage.toml, agreement/delivers.tsv, by the rules of
                scripts/corroboration.py). One source, so no agreement
    outside     a differs_on or pending_on fixture that is not in the pack's
                small corpus (the sized tier): listed, never judged

A documented cell (differs_on or pending_on, not a tag) whose unit agrees is a
stale waiver, as in the verify lane: listed in the summary and failing `check`
unless agreement/stale_waivers.toml lists it for the manifest's owner. A line there that no such cell
needs fails too.

Measures. A unit belongs to the measure of its entry: the manifest's
`params.fn` (with `:measure` when params has one, without a trailing `_valid`
or `_check`) when that is a measure of data/measures.json, else `params.fn`
alone when that is one, plus the variants data/conventions.json lists for the
measure and tool; agreement/map.toml adds or removes (entry, tool) links where
the public names differ (`[[map]]` entry, tool, measure; `[[skip]]` entry,
tool, why).

States. Per (measure, tool) over its units: any `differs` and
the row is not checked; else any `convention` is checked-convention; else any
`agree` is checked-agrees, unless the manifest documents a difference the lane
does not judge on a network of the corpus (a documented unit that agrees, or
has no judged pair; an undefined_valued unit): a checked state never
contradicts the manifest there. No state rests on a network outside the corpus
(outcome `outside`), so a difference documented on one takes no state away: it
is written to outside.csv and shown beside the entry. Else the row is not checked. comparisons_agreeing
and comparisons_differing count the `agree` and the `convention` and `differs`
units. A row
that is not checked keeps a reported-in-docs row as it is; a checked row that
loses its state becomes `not-judged`, with a reason naming its networks. New
(measure, tool) rows are added for measures of measures.json and tools of
tools.json; a new non-agreeing row gets a generated reason
(scripts/reasons.py writes the version and the counts of every reason).

Outputs (data/agreement/): states.csv, per (measure, tool) with a checked or
not-judged state, the state and the number of units of each outcome;
outside.csv, the networks outside the corpus on which a tool is documented to
differ, per measure, tool and entry; unjudged.csv, the entries and sides whose value some network leaves
to that side alone (`other_unjudged`), with those networks and the number on which another source judges it: gaps in
what is established; followups.csv, the (entry, tool) pairs whose differs_when tag is wider than the
difference (the tool agrees on fixtures carrying it); summary.json, the pack,
the known keys' digest, counts, stale waivers, the canaries and the sha256 of
the full tables. The full tables (rows.csv, one judged pair per line;
units.csv, one unit per line with its measure) are not committed: `--tables
DIR` writes them, and the agreement workflow publishes them as an artifact
whose files must match the digests. Then data/capabilities.csv,
data/reasons.json and data/imported.json.

Platforms. The reference outputs are written on Linux; the platforms workflow reruns every oracle
script on macOS and Windows and records, beside the goldens (harness/platforms/differences.tsv),
each script that could not run there (`unavailable`: its tool has no build for the platform;
`fails`: it ran and failed), with its reason (harness/platforms/reasons.tsv, required for those
kinds). data/agreement/platforms.csv turns those rows into the agreement lane's terms, so a tool's
entry that has no value on a platform reads "not run on windows: reason" instead of being absent:
one row per platform, tool and manifest entry the script computes (oracle_jobs.unit_entries, the
tool's oracles from the script's run record harness/golden/.hashes/), with the measure the entry
belongs to (empty where it is linked to none), the outcome (not-run or fails), the script and the
reason. It is regenerated and checked with the rest.

Defects. The states above are what the comparisons say. The rule of
scripts/defects.py is applied to them last: an entry with a finding of kind
defect for its measure and tool (data/findings.json) is checked-defect. A
value of a reference network that a defect makes wrong is declared in the
manifest like any other difference (`differs_on`, `differs_when`), with a
reason that names the finding.

Trace. `trace` checks the committed files alone: every checked row of
capabilities.csv must have its row in states.csv with the same state and at
least one unit of the outcome its state claims (agree for checked-agrees;
convention for checked-convention); a checked-defect row must have its
finding, which carries the program that shows the defect. `judge` and `check` also hold the full tables to states.csv:
every unit that claims a comparison has its judged pair, and the counts are
the units'. `check` regenerates everything and fails on any byte of
difference, the table digests included.

Canaries. Before the outputs are written, faults are planted in real pairs
and must come out at the exact outcome they were planted for: a value moved
to twice the pair's tolerance (differs) and to half of it (agree), a zero
tolerance value moved by one ulp (differs), a dropped value (differs), a
NaN against a number (differs); and a documented pair whose documenting side is
given an `expect` its values meet (documented), then one wrong value under that
expect (differs: declared_canaries). The other outcomes have theirs, each on a
real pair that can take it: a far value under a declaration (documented), under
a known key (known), on a constant reference (differs: a constant hides no
difference) and on a one-sided row (differs: no answer satisfies both), and
the difference of a known key taken away (agree); two sides with a NaN in every cell
(agree_no_value beside a definition, no_value without one). A canary at any other
outcome fails the run.

Needs PyYAML and zstandard (packs/requirements.txt).
"""
from __future__ import annotations

import argparse
import collections
import csv
import functools
import hashlib
import io
import json
import math
import os
import re
import sys
import tempfile
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from runner import declared as dmod  # noqa: E402
from runner import words  # noqa: E402
from runner import judge as judgemod  # noqa: E402
from runner import objects as objmod  # noqa: E402
from runner import pairs as pmod  # noqa: E402
from runner import ranges  # noqa: E402
from runner import randomized  # noqa: E402
from runner import references as refs  # noqa: E402
from runner.schema import Outcome  # noqa: E402
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "harness")]
import common  # noqa: E402
import defects  # noqa: E402
import reasons as reasons_text  # noqa: E402
import pins  # noqa: E402

PIN = ROOT / "agreement" / "pin.toml"
MAP = ROOT / "agreement" / "map.toml"
STALE = ROOT / "agreement" / "stale_waivers.toml"
PLATFORM_DATA = ROOT / "harness" / "platforms"
HASHES = ROOT / "harness" / "golden" / ".hashes"
KNOWN = ROOT / "fuzz" / "known"
DATA = ROOT / "data"
OUT = DATA / "agreement"
DEFINITION = "definition"
ANY = "*"
BOUNDS = ("ge", "le")
KNOWN_CLASSES = ("oracle_bug", "convention", "harness")
COLUMNS = ["measure", "tool", "state", "api_names", "comparisons_agreeing", "comparisons_differing", "source"]
NOT_JUDGED = "not-judged"
NONE = "without a value"
# Unit outcomes with no judged comparison: a documented difference among them is not judged.
UNJUDGED = ("alone", "not_judged", "vacuous", "constant", "one_source", "bound", "notrun", "outside", "untested", "no_value", "agree_no_value")
# Unit outcomes each checked state needs one of, for `trace`.
TRACE = {"checked-agrees": ("agree",), "checked-convention": ("convention",), "checked-no-value": ("undefined",)}
# Unit outcomes counted per (measure, tool) in data/agreement/states.csv.
OUTCOMES = ("agree", "convention", "differs", "documented_unjudged", "not_judged", "unconfirmed", "known_bug", "excluded",
            "alone", "vacuous", "constant", "one_source", "bound", "undefined", "undefined_valued", "notrun", "outside", "untested",
            "agree_no_value", "no_value")


# ------------------------------------------------------------------ inputs

def load_pin(path: Path = PIN) -> dict:
    pin = tomllib.loads(path.read_text())
    for k, form in (("tag", r"\d{4}\.\d{2}\.\d+"), ("commit", r"[0-9a-f]{40}"), ("refpack_sha256", r"[0-9a-f]{64}")):
        if not re.fullmatch(form, str(pin.get(k, ""))):
            raise SystemExit(f"{path}: {k} {pin.get(k)!r} is not of the form {form}")
    return pin


def open_pinned(pack: Path, pin: dict, dest: str) -> str:
    sha = refs._sha_file(pack)
    refs.open_pack(str(pack), pin["refpack_sha256"], dest)
    bad = refs.pin_problems(dest, pin, sha) + pack_versions_problems(refs.pack_meta(dest) or {}, pin) + \
        pack_fixtures_problems(dest, pin)
    if bad:
        raise SystemExit("pack refused: " + "; ".join(bad))
    return dest


def pack_versions_problems(meta: dict, pin: dict) -> list[str]:
    """The pin's [tool_versions] must be the pack's PACK.json tool_versions (data/tools.json's
    pack_version is held to them by scripts/version_lock.py)."""
    want, got = pin.get("tool_versions"), meta.get("tool_versions")
    if want is None:
        return ["pin.toml: no [tool_versions]"]
    if want != got:
        diff = sorted(k for k in set(want) | set(got or {}) if want.get(k) != (got or {}).get(k))
        return ["pin.toml [tool_versions] differs from the pack's PACK.json tool_versions on " + ", ".join(diff)]
    return []


def pack_fixtures_problems(refs_dir: str, pin: dict) -> list[str]:
    """The pin's [fixtures] must be the pack's networks (scripts/pins.py holds them to the tree's)."""
    want = pin.get("fixtures")
    got = {p.parent.name: pins.digest(p.read_bytes()) for p in Path(refs_dir, "fixtures").glob("*/edges.csv")}
    if want is None:
        return ["pin.toml: no [fixtures]"]
    diff = sorted(k for k in set(want) | set(got) if want.get(k) != got.get(k))
    return ["pin.toml [fixtures] differs from the pack's on " + ", ".join(diff)] if diff else []


def load_known(kdir: Path) -> tuple[dict, str]:
    """{(entry, tool): [key records]} and a digest of the files read (empty when there are none)."""
    out: dict = collections.defaultdict(list)
    h = hashlib.sha256()
    files = sorted(kdir.glob("*.toml")) if kdir.is_dir() else []
    for p in files:
        b = p.read_bytes()
        h.update(p.name.encode() + b"\0" + hashlib.sha256(b).digest())
        for r in tomllib.loads(b.decode()).get("key", []):
            if r.get("class") not in KNOWN_CLASSES:
                raise SystemExit(f"{p}: {r.get('entry')}/{r.get('tool')}: class {r.get('class')!r}")
            if not any(r.get(s) for s in ("when", "against", "within")) or (
                    r.get("tool") == ANY and not (r.get("when") or r.get("within"))):
                raise SystemExit(f"{p}: {r.get('entry')}/{r.get('tool')}: a known key without a scope (when, "
                                 "against or within; scripts/known_bugs.py) excuses every disagreement")
            out[(r["entry"], r["tool"])].append(dict(r, file=p.name))
    return out, (h.hexdigest() if files else "")


def load_map(path: Path = MAP) -> tuple[dict, dict]:
    d = tomllib.loads(path.read_text()) if path.exists() else {}
    links = {(m["entry"], m["tool"]): m["measure"] for m in d.get("map", [])}
    skip = {(s["entry"], s["tool"]): s["why"] for s in d.get("skip", [])}
    return links, skip


def load_stale(path: Path = STALE) -> dict:
    d = tomllib.loads(path.read_text()) if path.exists() else {}
    return {(s["fixture"], s["entry"], s["oracle"]): s["why"] for s in d.get("cell", [])}


def read_rows(refs_dir: str) -> list[dict]:
    with open(os.path.join(refs_dir, "rows.tsv")) as f:
        rs = list(csv.DictReader(f, delimiter="\t"))
    for r in rs:
        r["rel"], r["abs"] = float(r["rel"]), float(r["abs"])
    return rs


# --------------------------------------------------------------- judging

def tools_info() -> tuple[dict, dict]:
    tools = json.loads((DATA / "tools.json").read_text())
    return {t["id"]: t["library"] for t in tools}, {t["id"]: t["name"] for t in tools}


def base(oracle: str) -> str:
    return oracle.split("/", 1)[0]


def side_values(refs_dir: str, row: dict, spec: dict, cache: dict):
    """The side's flat vector in the entry's mode, or None (no golden). A side declared undefined
    is read too: a value where the definition declares none is a convention (settle_unit)."""
    if row["golden"] == "-":
        return None
    path = os.path.join(refs_dir, row["golden"])
    if path not in cache:
        cache[path] = refs.parse_golden(path)
    raw = cache[path]
    if raw is None:
        return None
    o = (spec.get("oracles") or {}).get(row["oracle"]) or {}
    vals = refs.lines_of(raw, o["lines"]) if "lines" in o else raw
    if spec.get("compare") == "distribution":
        vals = refs.reference_block(vals, spec)
    return refs.mode_values(vals, spec.get("compare", "values"))


def state_of_side(row: dict, v) -> str:
    """values | notrun | undefined | undefined_valued (declared undefined, its golden has a finite value)."""
    if row["class"] == "undefined":
        return "undefined_valued" if v and any(math.isfinite(x) for x in v) else "undefined"
    return "notrun" if v is None else "values"


def precision(spec: dict, oracle: str) -> dict | None:
    """The oracle's own `precision: {abs, rel}` in the manifest: the precision of a value it computes
    exactly. It holds oracle against oracle (pair_tol), never a candidate, whose tolerance may be a
    sampling one. A rerun against the committed value is held to 1e-9 whether or not the side
    declares a precision (oracle_jobs.rerun_tolerance)."""
    p = ((spec.get("oracles") or {}).get(oracle) or {}).get("precision")
    return {"abs": float(p.get("abs", 0)), "rel": float(p.get("rel", 0))} if isinstance(p, dict) else None


def pair_tol(a: dict, b: dict, pa: dict | None = None, pb: dict | None = None) -> dict:
    """The sum of the two sides' tolerances (two references a correct candidate matches lie within
    t_a + t_b of each other; the module docstring says why not less and not more). A side that
    declares a precision counts with that and not with its tolerance: it is the right answer, exact to
    its precision, so an estimate beside it has its own tolerance alone, and two exact values are held to
    what they are exact to. The tolerance of its row allows for the draws of a candidate."""
    recs = drawn_lines().get((a.get("entry"), a.get("fixture")))
    a, b = pa or a, pb or b
    tol = {"abs": a["abs"] + b["abs"], "rel": a["rel"] + b["rel"]}
    if recs:                # means over drawn networks: the room of two answers' draws, once and not per side
        tol["drawn"] = recs
    return tol


def drawn_lines(_kept: dict = {}) -> dict:
    """runner/catalog/draw_spread.tsv: the measured draws behind the values of a mean over drawn networks."""
    if "lines" not in _kept:
        from runner import drawn
        _kept["lines"] = drawn.load()
    return _kept["lines"]


def compare_values(va, vb, pa: bool, pb: bool, tol: dict) -> tuple[str, str]:
    """(agree | vacuous | differs, detail) of two flat vectors; a partial side counts where it publishes."""
    if pa or pb:
        if len(va) == len(vb):
            keep = [i for i in range(len(va)) if (not pa or va[i] == va[i]) and (not pb or vb[i] == vb[i])]
            va, vb = [va[i] for i in keep], [vb[i] for i in keep]
    if not va and not vb:
        return "vacuous", ""
    recs = tol.get("drawn")
    if recs and len(va) == len(vb) == len(recs):    # as the verify lane holds a candidate (runner/drawn.py)
        from runner import drawn
        why = drawn.unlike(va, vb, recs)
        return ("differs", f"mismatch_value: {why}") if why else ("agree", "")
    tol = {k: v for k, v in tol.items() if k != "drawn"}
    oc, detail = judgemod.compare(va, vb, [], dict(judgemod.DEFAULT_TOL, **tol))
    return ("agree", "") if oc == Outcome.match else ("differs", f"{oc}: {detail}")


def unflatten(v: list) -> list[tuple]:
    """The groups of a flat vector (runner.references.flatten), each a tuple. A vector of numbers of which the first
    is -inf (the closeness vitality of a cut node) has no lengths where groups have them, and is one row per number."""
    from runner import objects
    try:
        return [objects.group(x) for x in objects.lines_of(v)]
    except objects.ObjectError:
        return [(x,) for x in v]


ROUNDING = "rounding decides"


def decided_by_rounding(manifest: dict, spec: dict, refs_dir, g: str) -> dict:
    """{statistic: why} of an entry compared as a distribution whose law rounding decides on network g (runner/rounding.py),
    by the rule that the randomized lane judges a candidate by."""
    if not (spec.get("randomized") or {}).get("statistics"):
        return {}
    key = next(k for k, s in manifest.items() if s is spec)
    return randomized.judged_statistics(key, spec, g, os.path.join(refs_dir, "fixtures", g, "edges.csv"), seed_laws())[1]


@functools.lru_cache(maxsize=None)
def seed_laws() -> dict:
    from runner import rounding
    return rounding.laws()


def compare_distribution(spec: dict, va, vb, away=()) -> tuple[str, str]:
    """(agree | differs, detail) of two seed samples (compare: distribution, harness/randomized.md):
    the law of each statistic, two tests each (runner.layers.two_sample), Holm at the entry's alpha.
    Equal values are no requirement: two correct tools draw different seeds. The statistics of `away`, whose law rounding
    decides, are not compared; where none is left the pair is `not_judged`."""
    from runner import layers
    a, b = unflatten(va), unflatten(vb)
    if not a and not b:
        return "vacuous", ""
    names = (spec.get("randomized") or {}).get("statistics") or ["value"]
    alpha = float((spec.get("randomized") or {}).get("alpha", 0.001))
    out = "; ".join(f"{ROUNDING} the law of {n}" for n in names if n in away)
    if out and all(n in away for n in names):
        return pmod.NOT_JUDGED, out
    tests = []
    for j, name in enumerate(names):
        if name in away:
            continue
        # rounded as the randomized lane rounds: two tools' float sums of one partition agree
        xa = [round(t[j], layers.STAT_DIGITS) for t in a if len(t) > j]
        xb = [round(t[j], layers.STAT_DIGITS) for t in b if len(t) > j]
        tests += [(name, t, x, p) for t, x, p in layers.two_sample(xa, xb)]
    rej = layers.holm([p for *_r, p in tests], alpha)
    bad = [f"{n} {t} {x:.3g} (p {p:.2g})" for (n, t, x, p), r in zip(tests, rej) if r]
    return ("differs", "distribution: " + "; ".join([*bad, *filter(None, [out])])) if bad else ("agree", out)


def compare_sides(spec: dict, va, vb, pa: bool, pb: bool, tol: dict) -> tuple[str, str]:
    """compare_values, or compare_distribution for an entry compared as a distribution."""
    if spec.get("compare") == "distribution":
        return compare_distribution(spec, va, vb)
    return compare_values(va, vb, pa, pb, tol)


def known_for(known: dict, entry: str, a: str, b: str, tags: set, values=None, mode: str = "values",
              graph: tuple = (0, 1.0), tol: dict | None = None) -> list[dict]:
    """Known keys explaining a disagreement of sides a and b, by the fuzz triage's rule of `when`, `against`
    `within` (fuzz/triage.py within_fn, which also reads `cause`, `other` and the measure's range) and `gives`:
    the values (va, vb, pa, pb) lie within the key's bounds, and every value of the tool is one of the
    constants of `gives`, where the key has it.
    `graph`: its number of nodes and the largest |weight|, for the bounds given per pair or per weight, and
    a function giving its weighted edges and whether it is directed, without which no key with a cause fits.
    `tol`: the pair's {abs, rel}. A key with `same_as` explains nothing here: the manifest's own `expect`
    names the fixtures. Nor does one that holds a side by the rows of its sample alone (fuzz/causes.py ROWS)."""
    fits = None
    if values is not None:
        va, vb, pa, pb = values
        n, top, *edges = graph
        # a flat vector of groups starts with -inf (runner.references.flatten); one side alone doing so is a value
        rows = unflatten if va[:1] == vb[:1] == [-math.inf] else (lambda v: [(x,) for x in v])
        fits = fuzz_triage().within_fn((a, b), rows(va), rows(vb), mode, pa, pb, None, top, n,
                                       edges[0] if edges else None, ((tol or {}).get("rel", 0.0), (tol or {}).get("abs", 0.0)))
    recs = []
    for i, (side, other) in enumerate(((a, b), (b, a), (ANY, None))):
        for r in known.get((entry, side), []):
            if r in recs or ("when" in r and not set(r["when"]) & tags):
                continue
            if fits is None or "within" not in r or not fits(r):
                continue
            if fuzz_triage().cmod.held_by_rows(fuzz_triage().cause_names(r)):
                continue            # it stands only where a third side bears it out, and none is asked here
            if r.get("gives") is not None:
                own = values[i] if values is not None and i < 2 else None
                if not own or not all(any(x == c or (x != x and c != c) for c in r["gives"]) for x in own):
                    continue
            if r.get("against") is None or ({a, b} <= set(r["against"]) if side == ANY else other in r["against"]):
                recs.append(r)
    return recs


def fuzz_triage():
    """fuzz/triage.py, whose `within` the keys are written for."""
    sys.path.insert(0, str(ROOT / "fuzz"))
    try:
        import triage
    finally:
        sys.path.pop(0)
    return triage


def graph_size(refs_dir: str, fixture: str, meta: dict) -> tuple:
    """(nodes, the largest |weight| or 1, a function giving (the weighted edges, directed)) of a fixture."""
    top = 1.0
    if meta.get("weighted"):
        with open(os.path.join(refs_dir, "fixtures", fixture, "edges.csv"), newline="") as f:
            top = max([1.0, *(abs(float(r["weight"])) for r in csv.DictReader(f))])

    @functools.cache
    def edges():
        with open(os.path.join(refs_dir, "fixtures", fixture, "edges.csv")) as f:
            return fuzz_triage().weighted_edges(f.read()) if meta.get("weighted") else [
                (u, v, 1.0) for u, v in fuzz_triage().read_edges(f.read())], bool(meta["directed"])
    return int(meta["n"]), top, edges


UNDECLARED = "; not the declared difference: "
WORDS, WINDOW = pmod.WORDS, words.WINDOW


def prover(refs_dir: str, g: str, spec: dict, size: tuple, sd: dict, entry: str = ""):
    """prove(side): a function of an object check's name giving (holds, detail) of the check on that side's answer
    (runner/declared.py has_property), each asked once; `prove.graph` gives the network, for a constant whose place is a
    rule of it (runner/places.py); `prove.own(side, values)` what a side's words say of its answer (runner/words.py:
    what is wrong with it, "" nothing, None not decided or no rule); `prove.within(side, values, forms)` what is known of
    an answer that passes by a distance alone (words.within)."""
    @functools.cache
    def graph():
        edges, directed = size[2]()
        return objmod.Graph(size[0], directed, edges, weighted=True)

    @functools.cache
    def ask(name: str, check: str):
        return dmod.has_property(check, graph(), spec.get("params"), sd[name]["values"])

    def prove(name: str):
        return functools.partial(ask, name)
    prove.graph = graph

    @functools.cache
    def own(side: str, values: tuple) -> str | None:
        rows = unflatten(list(values)) if values[:1] == (-math.inf,) else list(values)
        return words.told(entry, side, graph(), rows, (spec.get("oracles") or {}).get(side), g)
    prove.within = lambda side, values, forms: words.within(entry, side, graph() if (entry, side) in words.WITHIN else None, list(values), forms)
    prove.own = lambda side, values: own(side, tuple(values)) if (entry, side) in words.OWN else None
    prove.one_sided = lambda side, values: words.one_sided(entry, side, graph(), list(values)) if (entry, side) in words.WITHIN else None
    return prove


def as_declared(spec: dict, g: str, side_a, side_b, tol: dict, sd: dict, refs_dir: str, rng=None, prove=None
                ) -> tuple[bool | None, str]:
    """Whether a differing pair with a documented side differs as that side's block declares
    (`expect`, runner/declared.py; harness/declared.md). A documented side whose block has no
    `expect` (the blocks of harness/declared_unchecked.tsv) is held to what its words say where a rule tells
    (runner/words.py), as in the fuzz: the pair is documented only when the rule finds nothing wrong. Where there is
    no rule, or it does not decide, and for a pending_on cell, a partial side or a distribution, the side is taken at its
    word, and `why` begins with WORDS, by which the summary counts it (`in_words`). Else the pair is documented only when the values fit: a declared form
    of the other side's value, the output of the oracle `same_as` names on the fixture, or a property of
    the side's own answer. (ok, why not); ok is None where such an output has no golden file, or the
    property is not decided, and no other form holds: the pair is `untested`, and `why` names it."""
    mode = spec.get("compare", "values")
    docs, said = {}, {}
    apart = mode == "distribution" or side_a[1]["partial"] or side_b[1]["partial"]
    for name, S, v in (side_a, side_b):
        if S["row"]["class"] == "documented":
            block = (spec.get("oracles") or {}).get(name) or {}
            if "expect" not in block or g in block.get("pending_on", []) or apart:
                asked = prove is not None and "expect" not in block and g not in block.get("pending_on", []) and not S["partial"]
                said[name] = prove.own(name, v) if asked else None
            else:
                docs[name] = dmod.forms_on(block["expect"], g)
    wrong = [f"{n} gives {why}" for n, why in said.items() if why]
    if wrong:
        return False, "; ".join(wrong)
    if None in said.values():
        return True, f"{WORDS}: {', '.join(n for n, why in said.items() if why is None)}"
    if not docs:
        return True, ""

    def named(expect):
        out = {}
        for nm in dmod.same_as(expect):
            if "/" not in nm:
                out[nm] = sd[nm]["values"] if nm in sd else None
            else:
                src, var = refs.golden_source(nm, "")
                path = os.path.join(refs_dir, "golden", src, g, f"{var}.csv")
                raw = refs.parse_golden(path) if os.path.exists(path) else None
                out[nm] = None if raw is None else refs.mode_values(raw, mode)
        return out

    (a, _A, va), (b, _B, vb) = side_a, side_b
    ok, why = dmod.holds_pair(docs.get(a), va, docs.get(b), vb, tol,
                              named(docs[a]) if a in docs else None, named(docs[b]) if b in docs else None,
                              "values" if mode in BOUNDS else mode, rng() if rng is not None and any(
                                  dmod.one_sided(x) for x in docs.values()) else None,
                              *(prove(n) if prove is not None and n in docs else None for n in (a, b)),
                              graph=getattr(prove, "graph", None))
    if ok and prove is not None and mode in ("values", "sorted"):
        # what passed by a wide `within` alone: by a rule of the side's answer where there is one, else said to be a window
        left = []
        for name, v in ((a, va), (b, vb)):
            verdict, say = prove.within(name, v, docs[name]) if name in docs else ("", "")
            if verdict:
                return False, f"{name} gives {say}"
            if verdict is None:
                left.append(f"{name} ({say})")
        if left:
            return True, f"{WINDOW}: " + ", ".join(left)
    return ok, why


@functools.cache
def hand_answers() -> dict:
    """{(the network's sha256, entry): [case]} of the answers worked out by hand (answers/families)."""
    import corroboration as co
    out = collections.defaultdict(list)
    for f in co.load_families():
        for c in f["cases"]:
            out[c["graph_sha256"], c["entry"]].append(c)
    return out


def by_hand(refs_dir: str, g: str, entry: str, spec: dict, sd: dict):
    """by_hand(side) for runner/pairs.py judge_others: for each answer worked out by hand that the side's value
    equals, the elements it does not speak of."""
    import corroboration as co
    path = Path(refs_dir, "fixtures", g, "edges.csv")
    cases = hand_answers().get((refs.file_digest(path), entry), []) if path.exists() else []

    def equal(side: str) -> list[set]:
        S, out = sd[side], []
        for c in cases:
            at, vals = co.positions_of(c), S["values"]
            if at is not None:
                if spec.get("compare", "values") in dmod.GROUPS or max(at, default=0) >= len(vals):
                    continue
                vals = [vals[i] for i in at]
            if co.exact_compare(co.case_vector(c, spec, (spec.get("oracles") or {}).get(side) or {}), vals, S["row"]):
                out.append(set() if at is None else set(range(len(S["values"]))) - set(at))
        return out
    return equal


@functools.lru_cache(maxsize=1)
def script_limits() -> frozenset:
    """The entries whose definition writes "no value" where its script stops, not where there is none (kind `limit` of
    agreement/no_value.toml)."""
    import corroboration as co
    return frozenset(e for e, kind in co.load_markers()[0].items() if kind == "limit")


def judge_cell(spec: dict, entry: str, g: str, sd: dict, mine: list[dict], refs_dir: str, rng, prove, hand=None) -> None:
    """The pairs `mine` of one cell read together (runner/pairs.py): a pair that differs as one side declares is
    `other_unjudged` where nothing judges the other side's value; two sides that both say that there is no value agree
    on none, established where the definition or an answer worked out by hand says so too."""
    mode = spec.get("compare", "values")
    at = {(p["a"], p["b"]): p for p in mine}
    for p in mine:
        if p["outcome"] in ("agree", "bound") and pmod.says_none(p["va"]) and pmod.says_none(p["vb"]):
            known = (DEFINITION in (p["a"], p["b"]) or DEFINITION in sd and pmod.says_none(sd[DEFINITION]["values"])) \
                and entry not in script_limits() or hand is not None and any(set() in hand(s) for s in (p["a"], p["b"]))
            p["outcome"] = pmod.AGREE_NO_VALUE if known else pmod.NO_VALUE

    def reads(tool: str, other: str):
        T, O = sd[tool], sd[other]
        if T["row"]["class"] != "documented":
            return None
        p = at.get((tool, other)) or at[other, tool]
        tol = {"abs": p["abs"], "rel": p["rel"]}
        bare = dict(O, row=dict(O["row"], **{"class": "value"}))
        ok, _why = as_declared(spec, g, (tool, T, T["values"]), (other, bare, O["values"]), tol, sd, refs_dir, rng, prove)
        expect = ((spec.get("oracles") or {}).get(tool) or {}).get("expect")
        if not ok or expect is None:
            return bool(ok), pmod.EVERY
        return True, pmod.unread(dmod.forms_on(expect, g), T["values"], O["values"], tol, mode, rng())
    for k, s in pmod.judge_others({k: p["outcome"] for k, p in at.items()}, reads,
                                  lambda a, b: sd[a]["lib"] == sd[b]["lib"], hand).items():
        at[k]["unjudged"] = s
        at[k]["outcome"], at[k]["detail"] = pmod.OTHER_UNJUDGED, f"nothing here judges the value of {s}; {at[k]['detail']}"[:500]


def range_of(entry: str, size: tuple):
    """The (low, high) of the entry's measure on a fixture of this size (graph_size), None without a range."""
    return ranges.of(entry, size[0], [w for *_e, w in size[2]()[0]]) if entry in ranges.live() else None


def judge_pairs(refs_dir: str, rows: list[dict], known: dict, library: dict, plant=None, expects=None):
    """[pair rows], {(fixture, entry): {oracle: side}}. `plant(pair, va, vb)` may return changed vectors;
    `expects` ({(entry, oracle): expect}) gives oracle blocks an `expect` for the run (the canaries)."""
    manifest = {k: s for _f, k, s in refs.load_manifest(refs_dir)}
    for (e, o), x in (expects or {}).items():
        manifest[e] = dict(manifest[e], oracles=dict(manifest[e]["oracles"], **{o: dict(manifest[e]["oracles"][o] or {}, expect=x)}))
    fixtures, size = {}, {}
    for g in sorted({r["fixture"] for r in rows}):
        with open(os.path.join(refs_dir, "fixtures", g, "meta.json")) as f:
            m = json.load(f)
        fixtures[g] = set(m.get("tags", [])) | {"directed" if m["directed"] else "undirected"}
        size[g] = graph_size(refs_dir, g, m)
    by = collections.defaultdict(dict)
    for r in rows:
        by[(r["fixture"], r["entry"])][r["oracle"]] = r
    cache: dict = {}
    pairs, sides = [], {}
    constant = set(refs.classed_constant(refs_dir))      # the golden names whose every reference output is one constant
    at = None
    for (g, e), group in sorted(by.items()):
        if g != at:                 # the parsed files of one fixture at a time, and no vector kept past its pairs
            cache.clear()
            at = g
        spec = manifest[e]
        sd = {}
        for o, r in sorted(group.items()):
            ospec = (spec.get("oracles") or {}).get(o) or {}
            v = side_values(refs_dir, r, spec, cache)
            waiver = "cell" if (g in ospec.get("differs_on", []) or g in ospec.get("pending_on", [])) else (
                "tag" if r["class"] == "documented" else "")
            sd[o] = {"row": r, "values": v, "tool": base(o), "lib": library.get(base(o), base(o)),
                     "partial": "partial" in r["flags"].split(";"), "waiver": waiver,
                     "state": state_of_side(r, v)}
        sides[(g, e)] = sd
        dfn = sd.get(DEFINITION)
        if dfn is not None and dfn["state"] in ("undefined", "undefined_valued"):
            for o in sorted(sd):
                if sd[o]["state"] == "undefined_valued" and sd[o]["lib"] != dfn["lib"]:
                    a, b = sorted((o, DEFINITION))
                    pairs.append({"fixture": g, "entry": e, "a": a, "b": b, "abs": 0.0, "rel": 0.0, "known": "",
                                  "detail": f"{o} gives a value where both rows are declared undefined",
                                  "outcome": "value_vs_undefined"})
        have = [o for o in sorted(sd) if sd[o]["state"] == "values"]
        rng = functools.partial(range_of, e, size[g])
        prove = prover(refs_dir, g, spec, size[g], sd, e)
        first = len(pairs)
        for i, a in enumerate(have):
            for b in have[i + 1:]:
                A, B = sd[a], sd[b]
                if A["lib"] == B["lib"]:
                    continue
                tol = pair_tol(A["row"], B["row"], precision(spec, a), precision(spec, b))
                p = {"fixture": g, "entry": e, "a": a, "b": b, "abs": tol["abs"], "rel": tol["rel"],
                     "known": "", "detail": ""}
                va, vb = A["values"], B["values"]
                if plant is not None:
                    va, vb = plant(p, va, vb)
                laws = randomized.seed_pair(refs_dir, manifest, spec, a, b, g, fixtures[g])
                if not laws and (A["row"]["compare"] in BOUNDS or B["row"]["compare"] in BOUNDS):
                    why = pmod.limited(va, vb, *(pmod.how(spec, (spec.get("oracles") or {}).get(x) or {}) for x in (a, b)), tol, rng())
                    declares = [x for x, X in ((a, A), (b, B)) if X["row"]["class"] == "documented"]
                    ok, more = False, ""
                    if why and declares and all((spec["oracles"][x] or {}).get("expect") for x in declares):
                        ok, more = as_declared(spec, g, (a, A, va), (b, B, vb), tol, sd, refs_dir, rng, prove)
                    # inside the bound a side's value can still be one that no division into groups has (runner/words.py one_sided)
                    refused = "" if why else "; ".join(f"{x} gives {s}" for x, X, v in ((a, A, va), (b, B, vb))
                                                       if X["row"]["compare"] in BOUNDS and (s := prove.one_sided(x, v)))
                    p["detail"] = refused or (more[:500] if ok is None else why)     # words alone never let a value pass a limit
                    p["outcome"] = "differs" if refused or ok is False and why else "bound" if not why else pmod.DOCUMENTED if ok else pmod.UNTESTED
                    if p["outcome"] == "differs":
                        p["limit"] = True
                        recs = known_for(known, e, a, b, fixtures[g], (va, vb, A["partial"], B["partial"]), "values", size[g], tol)
                        if recs:
                            p["outcome"] = "known"
                            p["known"] = ";".join(sorted({f"{r['tool']}:{r['class']}:{r['group']}" for r in recs}))
                else:
                    if laws:        # two means over seeds: judged by the laws of the seeds, not by a window
                        lspec, va, vb, p["own"] = laws
                        p["abs"] = p["rel"] = 0.0
                        if plant is not None:
                            va, vb = plant(p, va, vb)
                        oc, detail = compare_distribution(lspec, va, vb, decided_by_rounding(manifest, lspec, refs_dir, g))
                    elif spec.get("compare") == "distribution":
                        oc, detail = compare_distribution(spec, va, vb, decided_by_rounding(manifest, spec, refs_dir, g))
                    else:
                        oc, detail = compare_sides(spec, va, vb, A["partial"], B["partial"], tol)
                    p["detail"] = detail
                    if (oc == "agree" and all(Path(X["row"]["golden"]).stem in constant for X in (A, B))
                            and not refs.marker_row(va)):
                        oc = "constant"
                    if oc == "differs":
                        recs = known_for(known, e, a, b, fixtures[g], (va, vb, A["partial"], B["partial"]),
                                         spec.get("compare", "values"), size[g], tol)
                        ok, why = True, ""
                        if not laws and (A["row"]["class"] == "documented" or B["row"]["class"] == "documented"):
                            ok, why = as_declared(spec, g, (a, A, va), (b, B, vb), tol, sd, refs_dir, rng, prove)
                        if ok is False:
                            # the difference is not the one the documenting side declares (its
                            # expect): no waiver, a known key may still explain it
                            p["detail"] = (detail + UNDECLARED + why)[:500]
                        if ok is None:
                            oc, p["detail"] = pmod.UNTESTED, why[:500]
                        elif p.get("own") or ok and (A["row"]["class"] == "documented" or B["row"]["class"] == "documented"):
                            oc = "documented"
                            if why.startswith((WORDS, WINDOW)):
                                p["detail"] = f"{why}; {detail}"[:500]
                        elif recs:
                            oc = "known"
                            p["known"] = ";".join(sorted({f"{r['tool']}:{r['class']}:{r['group']}" for r in recs}))
                    p["outcome"] = oc
                p["va"], p["vb"] = va, vb
                pairs.append(p)
        judge_cell(spec, e, g, sd, [p for p in pairs[first:] if not p.get("own")], refs_dir, rng, prove,
                   by_hand(refs_dir, g, e, spec, sd))
        for p in pairs[first:]:
            if p["outcome"] in pmod.AS_DECLARED and WORDS in p["detail"]:
                p["outcome"] = pmod.NOT_JUDGED
        for o in set(have) - {x for p in pairs[first:] for x in (p["a"], p["b"])}:
            # published without a side to compare it with: the words of its block are all that can refuse it
            r = sd[o]["row"]
            forms = ((spec.get("oracles") or {}).get(o) or {}).get("expect")
            if r["class"] == "documented" and not sd[o]["partial"]:
                if forms is None:
                    said = prove.own(o, sd[o]["values"])
                    sd[o]["refused"], sd[o]["at_its_word"] = said or "", said is None
                elif (e, o) in words.WITHIN:
                    verdict, said = prove.within(o, sd[o]["values"], dmod.forms_on(forms, g))
                    sd[o]["refused"] = said if verdict else ""
            elif r["compare"] in BOUNDS and not sd[o]["partial"]:
                sd[o]["refused"] = prove.one_sided(o, sd[o]["values"]) or ""
        for p in pairs[first:]:
            del p["va"], p["vb"]
        if plant is None:
            for x in sd.values():
                x["values"] = None
    return pairs, sides


def blamed(p: dict, tool_side: str) -> set[str]:
    """Classes of the known keys of a pair that blame `tool_side` ('*' keys blame both)."""
    out = set()
    for k in filter(None, p["known"].split(";")):
        t, c, _g = k.split(":")
        if t == tool_side or t == ANY:
            out.add(c if t != ANY else "harness")
    return out


OWN_WORDS = "its own words: "          # `against` of a unit that no pair refuses


def at_word(detail: str) -> list[str]:
    """The sides that a pair's detail names as declared in words alone."""
    return detail.split(WORDS + ": ", 1)[1].split(";")[0].split(", ") if WORDS + ": " in detail else []


def settle_unit(s: str, sd: dict, mine: list[dict]) -> tuple[str, str]:
    """(outcome, against) of side s of one (fixture, entry) from its pairs `mine`."""
    S = sd[s]
    if S["state"] == "undefined_valued":
        if any(p["outcome"] == "value_vs_undefined" for p in mine):
            return "convention", DEFINITION
        return "undefined_valued", ""
    if S["state"] != "values":
        return S["state"], ""
    mine = [p for p in mine if p["outcome"] != "value_vs_undefined"]
    if not mine:
        return ("differs", OWN_WORDS + S["refused"]) if S.get("refused") else ("alone", "")
    other = lambda p: p["b"] if p["a"] == s else p["a"]
    dfn = [p for p in mine if other(p) == DEFINITION]
    pool = dfn if dfn else mine
    agree = [p for p in pool if p["outcome"] == "agree"]
    if agree:
        if not dfn and S["waiver"] and all(sd[other(p)]["row"]["class"] == "documented" for p in agree):
            return "convention", ",".join(other(p) for p in agree)
        return "agree", ",".join(other(p) for p in agree)
    nothing = (pmod.AGREE_NO_VALUE, pmod.NO_VALUE, "constant", "vacuous")
    vals = [p for p in pool if p["outcome"] not in (*nothing, "bound")]
    if not vals:
        for oc in nothing:
            if any(p["outcome"] == oc for p in pool):
                return oc, ""
        return "bound", ""
    # what the lane says nothing of is no convention: the side's own declaration was judged only where the words are another's
    judged = [p for p in vals if p["outcome"] != pmod.NOT_JUDGED
              or S["row"]["class"] == "documented" and WORDS in p["detail"] and s not in at_word(p["detail"])]
    if not judged:
        return pmod.NOT_JUDGED, ",".join(other(p) for p in vals)
    vals = judged
    against = ",".join(other(p) for p in vals)
    classes = set()
    for p in vals:
        classes |= blamed(p, s)
    # a documented side whose difference from the side it is settled against is not the one its
    # block declares (as_declared), or which breaks a proven bound (`limit`), is not a convention: it is judged as any
    # other difference
    refused = S["row"]["class"] == "documented" and any(
        p["outcome"] in ("differs", "known") and (UNDECLARED in p["detail"] or p.get("limit")) for p in vals)
    if S["row"]["class"] == "documented" and not refused and any(p["outcome"] == pmod.UNTESTED for p in vals):
        return pmod.UNTESTED, against
    if (S["row"]["class"] == "documented" and not refused) or "convention" in classes \
            or all(s in p.get("own", ()) for p in vals):
        return "convention", against
    if "oracle_bug" in classes:
        return "known_bug", against
    if "harness" in classes:
        return "excluded", against
    if all(p["outcome"] in (*pmod.AS_DECLARED, pmod.UNTESTED, "known") for p in vals):
        return "unconfirmed", against
    return "differs", against


def units_of(pairs: list[dict], sides: dict, library: dict) -> list[dict]:
    mine = collections.defaultdict(list)
    for p in pairs:
        mine[(p["fixture"], p["entry"], p["a"])].append(p)
        mine[(p["fixture"], p["entry"], p["b"])].append(p)
    out = []
    for (g, e), sd in sorted(sides.items()):
        for s in sorted(sd):
            t = sd[s]["tool"]
            if t == DEFINITION or t not in library:
                continue
            oc, against = settle_unit(s, sd, mine.get((g, e, s), []))
            out.append({"fixture": g, "entry": e, "oracle": s, "tool": t, "outcome": oc, "against": against,
                        "waiver": sd[s]["waiver"], "at_its_word": sd[s].get("at_its_word", False)})
    return out


def one_source(units: list[dict], pairs: list[dict], manifest: dict, area: dict, lin: dict | None = None) -> None:
    """Turns an `agree` unit into `one_source` where every side it agrees with has the tool's own lineage."""
    import corroboration as co
    lin = lin or co.load_lineage()
    partner = collections.defaultdict(list)
    for p in pairs:
        if p["outcome"] == "agree":
            partner[(p["fixture"], p["entry"], p["a"])].append(p["b"])
            partner[(p["fixture"], p["entry"], p["b"])].append(p["a"])

    def lineage(e, o, g):
        return co.lineage_of(lin, o, e, area[e], g, (manifest[e].get("oracles") or {}).get(o))
    for u in units:
        if u["outcome"] == "agree" and u["entry"] in manifest:
            g, e, o = u["fixture"], u["entry"], u["oracle"]
            mine, others = lineage(e, o, g), partner[(g, e, o)]
            if others and all(lineage(e, x, g) == mine for x in others):
                u["outcome"] = "one_source"
                u["steps"] = co.computed_here(lin, o, e, g, manifest[e])


def outside_units(manifest: dict, corpus: set, library: dict) -> list[dict]:
    """A documented difference (differs_on, pending_on) on a fixture outside the pack's small
    corpus (the sized tier): the lane cannot judge it, so it is listed as a unit of outcome
    `outside` with a cell waiver."""
    out = []
    for e, spec in sorted(manifest.items()):
        for o, os_ in sorted((spec.get("oracles") or {}).items()):
            os_ = os_ or {}
            t = base(o)
            if t == DEFINITION or t not in library:
                continue
            for g in sorted(set(os_.get("differs_on", [])) | set(os_.get("pending_on", []))):
                if g not in corpus:
                    out.append({"fixture": g, "entry": e, "oracle": o, "tool": t, "outcome": "outside",
                                "against": "", "waiver": "cell"})
    return out


# ---------------------------------------------------------------- canaries

def run_canaries(refs_dir: str, rows: list[dict], known: dict, library: dict, pairs: list[dict]) -> list[dict]:
    """Plant faults in real agreeing pairs; each must come out at its planted outcome."""
    agreeing = [p for p in pairs if p["outcome"] == "agree"]
    pick: dict[str, tuple] = {}
    for p in agreeing:
        tol = {"abs": p["abs"], "rel": p["rel"]}
        if "far" not in pick and (p["abs"] > 0 or p["rel"] > 0):
            pick["far"] = (p, 2.0, "differs")
            pick["near"] = (p, 0.5, "agree")
        if "ulp" not in pick and p["abs"] == 0 and p["rel"] == 0:
            pick["ulp"] = (p, None, "differs")
        if len(pick) == 3:
            break
    pick["drop"] = (pick["ulp"][0], None, "differs")
    pick["nan"] = (pick["ulp"][0], None, "differs")
    # two sides without a number agree on no value: established beside a definition that has none, and not without one
    defined = {(r["fixture"], r["entry"]) for r in rows if r["oracle"] == DEFINITION}
    for p in agreeing:
        kind = "both_none" if DEFINITION in (p["a"], p["b"]) else None if (p["fixture"], p["entry"]) in defined else "both_none_alone"
        if kind and kind not in pick and p["entry"] not in script_limits():
            pick[kind] = (p, None, pmod.AGREE_NO_VALUE if kind == "both_none" else pmod.NO_VALUE)
        if {"both_none", "both_none_alone"} <= set(pick):
            break
    # the outcomes that are neither agree nor differs, each on a real pair that can take it
    declared = {(r["fixture"], r["entry"], r["oracle"]) for r in rows if r["class"] == "documented"}
    manifest = {k: s for _f, k, s in refs.load_manifest(refs_dir)}
    row = {(r["fixture"], r["entry"], r["oracle"]): r for r in rows}
    keyed = {e for e, _t in known}
    cache: dict = {}

    def movable(p) -> bool:
        """The side a plant moves holds a finite value to move."""
        r = row[(p["fixture"], p["entry"], p["b"])]
        vals = side_values(refs_dir, r, manifest[p["entry"]], cache) or []
        return any(isinstance(v, (int, float)) and math.isfinite(v) for v in vals)

    def free(p) -> bool:
        """A declared side without an `expect` and without a rule for its words: either holds the far value."""
        return not any("expect" in (manifest[p["entry"]]["oracles"][x] or {}) or (p["entry"], x) in words.OWN
                       for x in (p["a"], p["b"]) if (p["fixture"], p["entry"], x) in declared)

    def ruled(p) -> bool:
        """The side a plant moves declares its difference in words that have a rule (runner/words.py)."""
        return (*k, p["b"]) in declared and (p["entry"], p["b"]) in words.OWN \
            and "expect" not in (manifest[p["entry"]]["oracles"][p["b"]] or {}) and p["entry"] not in keyed
    for p in pairs:
        k = (p["fixture"], p["entry"])
        if p["outcome"] == "bound":
            pick.setdefault("bound_far", (p, None, "differs"))          # no answer satisfies both
        elif p["outcome"] == "constant":
            if "constant_far" not in pick and not declared & {(*k, p["a"]), (*k, p["b"])} and movable(p):
                pick.setdefault("constant_far", (p, None, "differs"))   # a constant reference hides no difference
        elif p["outcome"] == "known":
            pick.setdefault("known_same", (p, None, "agree"))           # a known key excuses a difference, it is no label
        elif p["outcome"] == "agree" and declared & {(*k, p["a"]), (*k, p["b"])}:
            if "documented_far" not in pick and free(p) and movable(p):
                pick["documented_far"] = (p, None, "documented")
        if p["outcome"] == "agree" and "ruled_far" not in pick and ruled(p) and movable(p):
            pick["ruled_far"] = (p, None, "differs")                    # words that have a rule excuse no value it refuses
        if {"bound_far", "constant_far", "known_same", "documented_far", "ruled_far"} <= set(pick):
            break
    for p in agreeing:                                                  # a difference under a known key is known
        sides = (p["a"], p["b"])
        if any((p["fixture"], p["entry"], x) in declared for x in sides):
            continue
        if any("when" not in r and "within" not in r and (r.get("against") is None or y in r["against"])
               for x, y in (sides, sides[::-1]) for r in known.get((p["entry"], x), [])) and movable(p):
            pick["known_far"] = (p, None, "known")
            break
    out = []
    for name, (p0, k, expect) in sorted(pick.items()):
        key = (p0["fixture"], p0["entry"], p0["a"], p0["b"])
        state = {"done": None}

        def plant(p, va, vb, name=name, k=k):
            if (p["fixture"], p["entry"], p["a"], p["b"]) != key:
                return va, vb
            if name == "known_same":        # the two sides made equal, whatever they hold
                state["done"] = True
                return va, list(va)
            if name.startswith("both_none"):
                state["done"] = True
                return [math.nan] * len(va), [math.nan] * len(vb)
            vb = list(vb)
            idx = next((i for i, x in enumerate(vb) if math.isfinite(x)), None)
            if idx is None:
                return va, vb
            tol = {"abs": p["abs"], "rel": p["rel"]}
            if name in ("far", "near"):
                x = judgemod.planted(va[idx], tol, k)
                if x is None:
                    return va, vb
                vb[idx] = x
            elif name == "ulp":
                vb[idx] = math.nextafter(vb[idx], math.inf)
            elif name == "drop":
                vb = vb[:-1]
            elif name.endswith("_far"):
                vb[idx] = vb[idx] + 4 * max(1.0, abs(vb[idx])) * (1 + p["rel"]) + 4 * p["abs"]
            elif name == "nan":
                vb[idx] = math.nan
            state["done"] = True
            return va, vb

        sub = [r for r in rows if (r["fixture"], r["entry"]) == key[:2]]
        got, _ = judge_pairs(refs_dir, sub, known, library, plant=plant)
        oc = next((p["outcome"] for p in got if (p["a"], p["b"]) == key[2:]), "missing")
        if not state["done"]:
            oc = "not_planted"
        out.append({"canary": name, "row": "/".join(key[:2]) + "/" + key[2] + "~" + key[3], "expect": expect,
                    "outcome": oc, "ok": planted_as(oc, expect)})
    return out + declared_canaries(refs_dir, rows, known, library, pairs)


def planted_as(outcome: str, expect: str) -> bool:
    """Whether a canary came out as planted. A documented pair may be alone in its cell, with nothing to judge the
    other side: the declared difference holds all the same."""
    return outcome == expect or expect == pmod.DOCUMENTED and outcome == pmod.OTHER_UNJUDGED


def declared_canaries(refs_dir: str, rows: list[dict], known: dict, library: dict, pairs: list[dict]) -> list[dict]:
    """A documented difference is held to its `expect` (as_declared): on a real documented pair
    of a value side and a documented side, the documented side's block is given an expect that
    its own values meet (`values`: the constants it holds, at every element), and the pair must stay `documented`
    (canary `declared`); then one of its values is moved to a number that is neither the other
    side's nor one of those constants, and the pair must be `differs` (canary `undeclared`): a
    wrong value under a documented tag is no documented difference. An expect that names a reading without a
    golden file leaves the pair `untested` (canary `no_reading`), never documented."""
    manifest = {k: s for _f, k, s in refs.load_manifest(refs_dir)}
    keyed = {e for e, _t in known}
    by = collections.defaultdict(dict)
    for r in rows:
        by[(r["fixture"], r["entry"])][r["oracle"]] = r
    cache: dict = {}
    for p in pairs:
        spec = manifest[p["entry"]]
        if p["outcome"] not in pmod.AS_DECLARED or p["entry"] in keyed or spec.get("compare", "values") != "values":
            continue
        ra, rb = by[(p["fixture"], p["entry"])][p["a"]], by[(p["fixture"], p["entry"])][p["b"]]
        if {ra["class"], rb["class"]} != {"documented", "value"} or "partial" in ra["flags"] + rb["flags"]:
            continue
        doc, other = (p["a"], p["b"]) if ra["class"] == "documented" else (p["b"], p["a"])
        block = spec["oracles"][doc] or {}
        if p["fixture"] in block.get("pending_on", []) or "expect" in block:
            continue
        rd, ro = (ra, rb) if doc == p["a"] else (rb, ra)
        t, x = side_values(refs_dir, rd, spec, cache), side_values(refs_dir, ro, spec, cache)
        consts = sorted({v for v in t if math.isfinite(v)})
        if len(t) != len(x) or not consts or len(consts) > 8 or not all(math.isfinite(v) for v in t + x):
            continue
        wrong = max(abs(v) for v in t + x) * 3.0 + 7.5
        key = (p["fixture"], p["entry"], p["a"], p["b"])
        sub = [r for r in rows if (r["fixture"], r["entry"]) == key[:2]]
        out = []
        for name, expect in (("declared", "documented"), ("undeclared", "differs"), ("no_reading", pmod.UNTESTED)):
            def plant(q, va, vb, name=name):
                if name != "undeclared" or (q["fixture"], q["entry"], q["a"], q["b"]) != key:
                    return va, vb
                va, vb = list(va), list(vb)
                (va if doc == q["a"] else vb)[0] = wrong
                return va, vb
            got, _ = judge_pairs(refs_dir, sub, known, library, plant=plant,
                                 expects={(p["entry"], doc): [{"same_as": f"{DEFINITION}/no such reading"} if name == "no_reading"
                                                              else {"values": {"is": consts, "at": list(range(len(t)))}}]})
            oc = next((q["outcome"] for q in got if (q["a"], q["b"]) == key[2:]), "missing")
            out.append({"canary": name, "row": "/".join(key[:2]) + "/" + key[2] + "~" + key[3], "expect": expect,
                        "outcome": oc, "ok": planted_as(oc, expect)})
        return out
    return [{"canary": "declared", "row": "-", "expect": "documented", "outcome": "not_planted", "ok": False}]


# ---------------------------------------------------------------- measures

def measure_links(manifest: dict, measures: set, link_map: dict, skip: dict) -> dict:
    """{(entry, tool): measure} for every entry with that tool among its oracles."""
    conv = collections.defaultdict(set)
    for c in json.loads((DATA / "conventions.json").read_text()):
        conv[(c["variant"], c["tool"])].add(c["measure"])
    out = {}
    for e, spec in manifest.items():
        p = spec.get("params") or {}
        fn = str(p.get("fn", ""))
        cid = re.sub(r"_(valid|check)$", "", fn + (":" + str(p["measure"]) if "measure" in p else ""))
        m = cid if cid in measures else (cid.split(":")[0] if cid.split(":")[0] in measures else None)
        for o in spec.get("oracles") or {}:
            t = base(o)
            if (e, t) in skip:
                continue
            mm = link_map.get((e, t)) or m
            cs = conv.get((e, t), set())
            if mm is None and len(cs) == 1:
                mm = next(iter(cs))
            if mm:
                out[(e, t)] = mm
    return out


# ------------------------------------------------------------ capabilities

def documented_unjudged(u: dict) -> bool:
    """A unit of the corpus that is documented to differ and has no judged difference here: the lane cannot
    judge the documented difference (an agreement under a differs_when tag only shows that the tag is wider
    than the difference on this fixture); likewise a value the tool gives where its row is declared
    undefined and the definition has a value. Not a unit outside the corpus: no state rests on one."""
    return u["outcome"] != "outside" and (bool(u["waiver"]) and u["outcome"] in UNJUDGED + ("agree",)
                                          or u["outcome"] == "undefined_valued")


def outside_rows(units: list[dict]) -> list[dict]:
    """data/agreement/outside.csv: what a state leaves out, per measure, tool and entry."""
    by = collections.defaultdict(set)
    for u in units:
        if u["outcome"] == "outside" and u.get("measure"):
            by[(u["measure"], u["tool"], u["entry"])].add(u["fixture"])
    return [{"measure": m, "tool": t, "entry": e, "networks": ";".join(sorted(gs))} for (m, t, e), gs in sorted(by.items())]


def state_of(cnt: collections.Counter) -> str | None:
    """The checked state the units support, or None. A documented difference on a network of the corpus that
    the lane could not judge (`documented_unjudged`) forbids checked-agrees: the manifest says the tool
    differs there."""
    if cnt["differs"]:
        return None
    if cnt["convention"]:
        return "checked-convention"
    if cnt["agree"] >= AGREE_MIN and not cnt["documented_unjudged"]:
        return "checked-agrees"
    return None


# checked-agrees says the tool agrees wherever it was compared: one agreeing unit (one fixture of one
# entry) is one coincidence short of that, so the state needs this many
AGREE_MIN = 2


def capabilities(units: list[dict], links: dict, tag: str, manifest: dict) -> tuple[dict, list[str], list[str]]:
    """New data/capabilities.csv, reasons.json and imported.json texts, problems and change notes."""
    caps_old, rs_old = defects.without_defects(list(csv.DictReader((DATA / "capabilities.csv").open(newline=""))),
                                               json.loads((DATA / "reasons.json").read_text()))
    reasons_old = {(r["measure"], r["tool"]): r for r in rs_old}
    tools = {t["id"]: t for t in json.loads((DATA / "tools.json").read_text())}
    per = collections.defaultdict(collections.Counter)
    where = collections.defaultdict(lambda: collections.defaultdict(list))
    for u in units:
        m = links.get((u["entry"], u["tool"]))
        if m is None:
            continue
        u["measure"] = m
        per[(m, u["tool"])][u["outcome"]] += 1
        where[(m, u["tool"])][u["outcome"]].append(f"{u['fixture']}/{u['entry']}")
        if u["outcome"] == "one_source":
            where[(m, u["tool"])]["steps" if u.get("steps") else "restated"].append(f"{u['fixture']}/{u['entry']}")
        if documented_unjudged(u):
            per[(m, u["tool"])]["documented_unjudged"] += 1
            where[(m, u["tool"])]["documented_unjudged"].append(f"{u['fixture']}/{u['entry']}")
    problems, notes = [], []
    out = {(r["measure"], r["tool"]): dict(r) for r in caps_old}
    reasons = dict(reasons_old)
    for k in sorted(set(out) | set(per)):
        r = out.get(k)
        old = r["state"] if r else ""
        cnt = per.get(k, collections.Counter())
        new = state_of(cnt)
        if r is None:
            if new is None:
                continue
            r = out[k] = {"measure": k[0], "tool": k[1], "api_names": "", "source": "", "state": ""}
            notes.append(f"{k[0]}/{k[1]}: new row, {new}")
        if new is None:
            if old.startswith("checked-") or old == NOT_JUDGED:
                r.update({"state": NOT_JUDGED, "comparisons_agreeing": str(cnt["agree"]),
                          "comparisons_differing": str(cnt["convention"] + cnt["differs"])})
                reasons[k] = not_judged_reason(k, cnt, where[k])
                if old != NOT_JUDGED:
                    notes.append(f"{k[0]}/{k[1]}: {old} -> {NOT_JUDGED} ({reasons[k]['short']})")
            continue
        r.update({"state": new, "comparisons_agreeing": str(cnt["agree"]),
                  "comparisons_differing": str(cnt["convention"] + cnt["differs"])})
        if old == "reported-in-docs":
            r["source"] = ""
        if old != new:
            notes.append(f"{k[0]}/{k[1]}: {old or 'absent'} -> {new} "
                         f"({cnt['agree']} agree, {cnt['convention']} convention)")
        prev = reasons_old.get(k)
        if new == "checked-agrees":
            reasons.pop(k, None)
        elif prev and prev["state"] == new and prev.get("why_from") != "manifest":
            if new == "checked-convention":              # the networks named are those of the counts
                inputs = dict(prev["inputs"])
                inputs["differs"] = dict(inputs["differs"], named=sorted(
                    {w.split("/", 1)[0] for o in ("convention", "differs") for w in where[k][o]}))
                prev = dict(prev, inputs=inputs, variants=refreshed(
                    prev["variants"], convention_reason(k, cnt, where[k], manifest)["variants"]))
            reasons[k] = prev
        elif new == "checked-convention":
            reasons[k] = convention_reason(k, cnt, where[k], manifest)
        else:
            problems.append(f"{k[0]}/{k[1]}: new {new} row; write its reason and finding by hand")
    rows, rs = defects.with_defects([out[k] for k in sorted(out)], [reasons[k] for k in sorted(reasons) if k in out],
                                    json.loads((DATA / "findings.json").read_text()),
                                    tools)
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=COLUMNS, lineterminator="\r\n")
    w.writeheader()
    for r in rows:
        w.writerow({c: r[c] for c in COLUMNS})
    states = [dict({"measure": r["measure"], "tool": r["tool"], "state": r["state"]},
                   **{o: per.get((r["measure"], r["tool"]), collections.Counter())[o] for o in OUTCOMES})
              for r in rows if r["state"].startswith("checked-") or r["state"] == NOT_JUDGED]
    return ({DATA / "capabilities.csv": buf.getvalue(),
             DATA / "reasons.json": json.dumps(rs, indent=1, ensure_ascii=False) + "\n",
             DATA / "imported.json": defects.import_record(rows),
             OUT / "states.csv": csv_text(["measure", "tool", "state", *OUTCOMES], states),
             OUT / "outside.csv": csv_text(["measure", "tool", "entry", "networks"], outside_rows(units))}, problems, notes)


def not_judged_reason(k, cnt, where) -> dict:
    """The record of a row the lane does not judge: every cause, the first one in `short`. The version and the
    numbers of comparisons are added by scripts/reasons.py."""
    bits, short = [], ""

    def on(outcome):
        return reasons_text.networks({w.split("/", 1)[0] for w in where[outcome]})
    if cnt["differs"]:
        bits.append(f"It differs from the other tools on {on('differs')}, and no documented convention or known bug "
                    "explains the difference.")
        short = short or "Not judged: it differs from the other tools, and the difference is not explained yet."
    if cnt["documented_unjudged"]:
        bits.append(f"It is documented to differ on {on('documented_unjudged')}, and no other source can confirm its "
                    "value there.")
        short = short or "Not judged: it is documented to differ, and no other source can confirm its value."
    if cnt["alone"]:
        bits.append("No other tool, and no independent evaluation of the definition, has a value on "
                    f"{on('alone')}.")
    if cnt["unconfirmed"]:
        bits.append(f"On {on('unconfirmed')} it differs only from tools that are documented to differ or known to be "
                    "wrong there.")
    if cnt["not_judged"]:
        bits.append(f"On {on('not_judged')} it differs from another tool, and nothing judges either: the difference is stated in "
                    "words that no rule tests, or rounding decides the law of a seeded search there.")
    if cnt["known_bug"]:
        bits.append(f"On {on('known_bug')} a known bug explains the difference.")
    if cnt["excluded"]:
        bits.append(f"On {on('excluded')} a known fault in how the comparison is set up explains the difference.")
    if cnt["one_source"]:
        for what, why in (("restated", "the definition it is held to there restates this tool's own procedure"),
                          ("steps", "the value there is computed by a script written here from what the tool gives, "
                                    "with the definition's own formula")):
            if where.get(what):
                bits.append(f"Its value equals the reference on {on(what)}, but {why}: the two are one source, and "
                            "their equality is no agreement.")
        short = short or ("Not judged: one source. It is equal only to a restatement of itself or to our own formula "
                          "on its output.")
    if cnt["untested"]:
        bits.append(f"On {on('untested')} it is documented to differ, and the reading that would test the difference has no "
                    "value there yet.")
        short = short or "Not judged: it is documented to differ, and what would test the difference is missing."
    if cnt[pmod.AGREE_NO_VALUE] or cnt[pmod.NO_VALUE]:
        where[NONE] = where[pmod.AGREE_NO_VALUE] + where[pmod.NO_VALUE]
        bits.append(f"On {on(NONE)} neither it nor the side it is compared with has a value, so none of its values is tested there.")
        short = short or "Not judged: it agrees only where neither side has a value."
    if cnt["constant"]:
        bits.append(f"It agrees on {on('constant')}, but the reference value is the same number on every network, so "
                    "agreeing with it says nothing.")
        short = short or "Not judged: it agrees only where the reference value is the same number on every network."
    if cnt["alone"] or cnt["unconfirmed"] or cnt["known_bug"] or cnt["excluded"]:
        short = short or "Not judged: there is no independent value to compare it with."
    if not bits and cnt["agree"]:
        bits.append(f"It agrees on {on('agree')}, which is the only comparison made; the state needs at least "
                    f"{AGREE_MIN}.")
        short = "Not judged: there is only one comparison, and it agrees."
    if not bits:
        bits.append("No comparison of its value for this measure has been set up.")
        short = "Not judged: no comparison has been set up."
    return {"measure": k[0], "tool": k[1], "state": NOT_JUDGED, "why": " ".join(bits), "short": short,
            "reason_incomplete": False}


def refreshed(old: list[dict], lane: list[dict]) -> list[dict]:
    """The variants of a record whose `why` a person wrote. The entries that differ, the networks where
    they do and the manifest's reason are the lane's, as in a record it writes itself: kept as they were
    when the person wrote, they told of a difference the manifest had long taken back. What the lane
    does not derive stays with its entry: relation, mapping, and what is said about inputs without a
    value."""
    kept = {v["variant"]: v for v in old}
    out = [dict({f: x for f, x in kept.get(v["variant"], {}).items()
                 if f not in ("outcome", "reason", "tolerance", "differs_inputs")}, **v) for v in lane]
    differ = {v["variant"] for v in lane}
    return out + [v for v in old if v["outcome"] != "differs" and v["variant"] not in differ]


def current_manifest(pack: dict) -> dict:
    """The pack's entries with the reasons of the tree: the lane judges the values of the pack, and says
    why they differ in the words of today, so a reason that was wrong is not copied out of the pack."""
    tree, out = common.load_manifest(), {}
    for e, spec in pack.items():
        now = (tree.get(e) or {}).get("oracles") or {}
        out[e] = dict(spec, oracles={o: dict(
            {f: x for f, x in (b or {}).items() if o not in now or f not in ("reason", "undefined_reason")},
            **{f: x for f, x in (now.get(o) or {}).items() if f in ("reason", "undefined_reason")})
            for o, b in (spec.get("oracles") or {}).items()})
    return out


def convention_reason(k, cnt, where, manifest) -> dict:
    """The record of a row that becomes checked-convention: per entry, the manifest's reason and the fixtures
    where the lane judged the difference. A person then writes `why` in plain words, names the convention and
    drops `why_from`; until then the lane refreshes the record."""
    per = collections.defaultdict(list)
    for w in where["convention"]:
        g, e = w.split("/", 1)
        per[e].append(g)
    variants, whys = [], []
    for e, gs in sorted(per.items()):
        spec = manifest.get(e) or {}
        o = next(((spec.get("oracles") or {}).get(x) or {} for x in (spec.get("oracles") or {}) if base(x) == k[1]), {})
        why = " ".join(str(o.get("reason") or o.get("undefined_reason") or "").split())
        tol = o.get("tolerance") or spec.get("tolerance") or {}
        variants.append({"variant": e, "outcome": "differs", "reason": why or "not stated in the manifest",
                         "tolerance": {"abs": float(tol.get("abs", 0)), "rel": float(tol.get("rel", 0))},
                         "differs_inputs": {"tags": [], "named": sorted(gs)}})
        if why and why not in whys:
            whys.append(why)
    named = sorted({g for gs in per.values() for g in gs})
    return {"measure": k[0], "tool": k[1], "state": "checked-convention",
            "why": " ".join(reasons_text.sentence(w) for w in whys) or "The cause of the difference is not stated.",
            "why_from": "manifest", "reason_incomplete": True,
            "missing": "the convention is not named, and the reason is still in the words of the comparison set-up.",
            "variants": variants,
            "inputs": {"differs": {"tags": [], "named": named}, "no_value": {"tags": [], "named": []}}}


# ------------------------------------------------------------------ trace

PLATFORM_COLUMNS = ["platform", "tool", "entry", "measure", "outcome", "script", "reason"]
PLATFORM_OUTCOMES = {"unavailable": "not-run", "fails": "fails"}


def read_stopped(path: Path) -> dict:
    """{(platform, script): (entry, network)} of harness/platforms/stopped.tsv: the cell under way when a script was
    stopped. What it had written before is a value of that platform."""
    if not path.is_file():
        return {}
    lines = [ln.split("\t") for ln in path.read_text().splitlines() if ln and not ln.startswith("#")]
    return {(p, s): (e, n) for p, s, e, n in lines[1:]}


def written_before(oracle: str, entry: str, at_entry: str, at_network: str, keys) -> bool:
    """Whether a script writes a value of the entry before the cell (at_entry, at_network): it goes network by network
    (common.fixture_names) and there in the order of the manifest, and the committed files say on which it has one."""
    sys.path.insert(0, str(ROOT / "harness"))
    import common
    names, order = common.fixture_names(), list(keys)
    before = names[:names.index(at_network)]
    if entry in order and at_entry in order and order.index(entry) < order.index(at_entry):
        before.append(at_network)
    return any((common.GOLDEN / oracle / n / f"{entry}.csv").is_file() for n in before)


def platform_rows(measures: set, link_map: dict, skip: dict, data: Path = PLATFORM_DATA,
                  hashes: Path = HASHES) -> tuple[list[dict], list[str]]:
    """(rows of data/agreement/platforms.csv, problems): every (platform, tool, entry) that a script
    recorded unavailable or failing on a platform leaves without a value there, with the reason."""
    sys.path.insert(0, str(ROOT / "scripts"))
    import oracle_jobs as oj
    import platforms as pf
    manifest = oj.entries()
    links = measure_links(manifest, measures, link_map, skip)
    reasons = pf.read_reasons(data)
    stopped = read_stopped(data / "stopped.tsv")
    rows, problems = [], []
    for x in pf.read_data(data):
        if x["kind"] not in PLATFORM_OUTCOMES or not x["tool"].startswith("script:"):
            continue
        script = x["tool"].removeprefix("script:")
        why = reasons.get((x["platform"], x["tool"], x["measure"]), "")
        if not why:
            problems.append(f"harness/platforms: {x['platform']} {script} is {x['kind']} with no reason in reasons.tsv")
        try:
            oracles = sorted(json.loads((hashes / f"{script}.json").read_text()).get("oracles", []))
        except (OSError, ValueError):
            problems.append(f"harness/platforms: {x['platform']} {script}: no run record harness/golden/.hashes/{script}.json "
                            "(which oracles does it write?)")
            continue
        path = oj.ORACLES / script
        keys = oj.unit_entries(path) if path.is_file() else None
        if keys is None:
            keys = tuple(e for e, s in manifest.items() if set(map(base, s.get("oracles") or {})) & set(oracles))
        at = stopped.pop((x["platform"], script), None) if x["kind"] == "fails" else None
        for e in keys:
            for o in oracles:
                if not any(base(k) == o for k in manifest.get(e, {}).get("oracles") or {}):
                    continue
                if at and written_before(o, e, *at, keys):
                    continue                    # it has values on this platform, of the networks before
                rows.append({"platform": x["platform"], "tool": o, "entry": e, "measure": links.get((e, o), ""),
                             "outcome": PLATFORM_OUTCOMES[x["kind"]], "script": script, "reason": why})
    problems += [f"harness/platforms/stopped.tsv: {p} {s} is recorded as stopped, and differences.tsv has no such failure"
                 for p, s in sorted(stopped)]
    seen, out = set(), []
    for r in sorted(rows, key=lambda r: (r["platform"], r["tool"], r["entry"], r["script"])):
        k = (r["platform"], r["tool"], r["entry"])
        if k not in seen:               # two scripts of one tool on one entry (the Boost units): the first
            seen.add(k)
            out.append(r)
    return out, problems


def trace(data: Path = DATA) -> list[str]:
    """Checked rows of capabilities.csv whose (measure, tool) row of data/agreement/states.csv does not
    have the same state and at least one judged unit of the outcome the state claims; and rows whose state is
    not checked-defect although a finding says so, or the other way round."""
    def read(path):
        with path.open(newline="") as f:
            return list(csv.DictReader(f))
    states = {(r["measure"], r["tool"]): r for r in read(data / "agreement" / "states.csv")}
    bad = []
    found = defects.defects_of(json.loads((data / "findings.json").read_text()))
    for r in read(data / "capabilities.csv"):
        need = TRACE.get(r["state"])
        if (r["state"] == defects.DEFECT) != ((r["measure"], r["tool"]) in found):
            bad.append(f"{r['measure']}/{r['tool']}: {r['state']}, but data/findings.json has "
                       + ("no defect" if r["state"] == defects.DEFECT else "a defect") + " for it")
        if need is None:
            continue
        st = states.get((r["measure"], r["tool"]))
        if st is None or st["state"] != r["state"]:
            bad.append(f"{r['measure']}/{r['tool']}: {r['state']} but no judged row in data/agreement/states.csv"
                       + (f" (it reads {st['state']})" if st else ""))
        elif not any(int(st[o]) > 0 for o in need):
            have = ", ".join(f"{o} {st[o]}" for o in OUTCOMES if int(st.get(o) or 0)) or "none"
            bad.append(f"{r['measure']}/{r['tool']}: {r['state']} but no judged unit ({', '.join(need)}); units: {have}")
    return bad


def in_words_alone(pairs: list[dict], units: list[dict]) -> dict:
    """The pairs at a side's word, which no rule judged, and the sides that stand alone in their cell and that no rule judged: how
    many, and for each side that was taken at its word on how many networks (summary.json `in_words`)."""
    open_ = [p for p in pairs if p["outcome"] == pmod.NOT_JUDGED and WORDS in p["detail"]]
    by = collections.defaultdict(set)
    for p in open_:
        for side in at_word(p["detail"]):
            by[f"{p['entry']}/{side}"].add(p["fixture"])
    alone = [u for u in units if u.get("at_its_word")]
    for u in alone:
        by[f"{u['entry']}/{u['oracle']}"].add(u["fixture"])
    return {"pairs": len(open_), "alone": len(alone), "networks": {k: len(gs) for k, gs in sorted(by.items())}}


def by_rounding(pairs: list[dict]) -> dict:
    """The pairs of seeded searches that nothing judges because rounding decides the law of every statistic there, and those of
    which only some statistics were compared for that reason: how many, and on which networks (summary.json `by_rounding`)."""
    told = [p for p in pairs if ROUNDING in p["detail"]]
    none = [p for p in told if p["outcome"] == pmod.NOT_JUDGED and WORDS not in p["detail"]]      # else the words are why
    by = collections.defaultdict(set)
    for p in told:
        by[p["entry"]].add(p["fixture"])
    return {"pairs": len(none), "in_part": len(told) - len(none), "networks": {k: sorted(gs) for k, gs in sorted(by.items())}}


def in_windows(pairs: list[dict]) -> dict:
    """The documented pairs of which no more is known than that a side lies within the distance its block states, where that is more
    than words.WIDE of the value: how many, and for each side on how many networks and the widest share (summary.json `in_windows`)."""
    open_ = [p for p in pairs if p["outcome"] in pmod.AS_DECLARED and p["detail"].startswith(f"{WINDOW}: ")]
    by: dict = collections.defaultdict(dict)
    for p in open_:
        for side, share in re.findall(r"(\w+) \(" + WINDOW + r"(?: of ([\d.]+)%| around 0)", p["detail"].split(";")[0]):
            by[f"{p['entry']}/{side}"][p["fixture"]] = float(share) if share else None
    return {"pairs": len(open_), "sides": {k: {"networks": len(x), "widest_percent": max((s for s in x.values() if s is not None), default=None),
                                              "around_zero": sum(s is None for s in x.values())} for k, x in sorted(by.items())}}


UNJUDGED_COLUMNS = ["entry", "side", "judged_on", "unjudged_on", "networks"]


def unjudged_rows(pairs: list[dict]) -> list[dict]:
    """data/agreement/unjudged.csv: per entry and side, the networks on which nothing judges its value though another
    side is documented to differ from it, and on how many others a pair does judge it."""
    open_, seen = collections.defaultdict(set), collections.defaultdict(set)
    for p in pairs:
        s = p.get("unjudged")
        for x in (p["a"], p["b"]):
            if x == s:
                open_[p["entry"], x].add(p["fixture"])
            elif p["outcome"] in ("agree", pmod.DOCUMENTED, pmod.OTHER_UNJUDGED):       # at a side's word nothing is judged
                seen[p["entry"], x].add(p["fixture"])
    return [{"entry": e, "side": x, "judged_on": len(seen[e, x] - gs), "unjudged_on": len(gs), "networks": ";".join(sorted(gs))}
            for (e, x), gs in sorted(open_.items())]


def trace_full(states_text: str, units: list[dict], pairs: list[dict]) -> list[str]:
    """The full tables against states.csv: every unit that claims a comparison has its judged pair, and
    the counts of states.csv are those of the units."""
    have = set()
    for p in pairs:
        have |= {(p["fixture"], p["entry"], p["a"]), (p["fixture"], p["entry"], p["b"])}
    bad = []
    cnt = collections.defaultdict(collections.Counter)
    for u in units:
        if u.get("measure"):
            if u["outcome"] in ("agree", "convention", "differs") and not u.get("against", "").startswith(OWN_WORDS) and \
                    (u["fixture"], u["entry"], u["oracle"]) not in have:
                bad.append(f"{u['fixture']}/{u['entry']}/{u['oracle']}: {u['outcome']} without its judged pair")
            cnt[(u["measure"], u["tool"])][u["outcome"]] += 1
    for r in csv.DictReader(io.StringIO(states_text)):
        k = (r["measure"], r["tool"])
        for o in ("agree", "convention", "differs"):
            if int(r[o]) != cnt[k][o]:
                bad.append(f"{k[0]}/{k[1]}: states.csv counts {o} {r[o]}, the units {cnt[k][o]}")
    return bad


# ------------------------------------------------------------------ driver

def csv_text(cols, items) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=cols, lineterminator="\n", extrasaction="ignore")
    w.writeheader()
    for it in items:
        w.writerow(it)
    return buf.getvalue()


def followups(units: list[dict], caps_text: str) -> list[dict]:
    """(entry, tool) pairs documented to differ by a differs_when tag that agree on fixtures carrying the
    tag: the tag is wider than the difference, and the agreement is no evidence (the manifest's owner
    narrows the tag)."""
    state = {(r["measure"], r["tool"]): r["state"] for r in csv.DictReader(io.StringIO(caps_text))}
    by = collections.defaultdict(list)
    for u in units:
        if u["waiver"] == "tag" and u["outcome"] in ("agree", "one_source", pmod.AGREE_NO_VALUE, pmod.NO_VALUE):
            by[(u["entry"], u["tool"], u.get("measure", ""))].append(u["fixture"])
    return [{"entry": e, "tool": t, "measure": m, "row_state": state.get((m, t), ""), "fixtures": ";".join(sorted(gs))}
            for (e, t, m), gs in sorted(by.items())]


def build(pack: Path, kdir: Path, scratch: str) -> tuple[dict, list[str], list[str], dict, dict]:
    pin = load_pin()
    refs_dir = open_pinned(pack, pin, os.path.join(scratch, "refs"))
    rows = read_rows(refs_dir)
    known, kdigest = load_known(kdir)
    library, _names = tools_info()
    pairs, sides = judge_pairs(refs_dir, rows, known, library)
    canaries = run_canaries(refs_dir, rows, known, library, pairs)
    pairs.sort(key=lambda p: (p["fixture"], p["entry"], p["a"], p["b"]))
    units = units_of(pairs, sides, library)
    loaded = refs.load_manifest(refs_dir)
    manifest = {k: s for _f, k, s in loaded}
    one_source(units, pairs, manifest, {k: f for f, k, _s in loaded})
    units += outside_units(manifest, {r["fixture"] for r in rows}, library)
    return assemble(pin, pairs, units, manifest, canaries, kdigest)


def stale_waivers(units: list[dict], listed: dict) -> tuple[list[dict], list[str]]:
    """The units that agree in a cell the manifest lists as differing, and the problems: one that is not listed with its
    reason in agreement/stale_waivers.toml, and a line there that no such unit needs."""
    stale = [u for u in units if u["waiver"] == "cell" and u["outcome"] in ("agree", "one_source", pmod.AGREE_NO_VALUE, pmod.NO_VALUE)]
    at = {(u["fixture"], u["entry"], u["oracle"]) for u in stale}
    return stale, [f"stale waiver: {u['fixture']}/{u['entry']}/{u['oracle']} is listed in differs_on or "
                   f"pending_on but agrees with {u['against']} (list it in agreement/stale_waivers.toml "
                   f"for the manifest's owner, or drop the listing)" for u in stale if (u["fixture"], u["entry"], u["oracle"]) not in listed
                   ] + [f"{STALE.name}: {'/'.join(k)} is no cell that agrees against its listing: drop the line" for k in sorted(set(listed) - at)]


def assemble(pin: dict, pairs: list[dict], units: list[dict], manifest: dict, canaries: list[dict],
             kdigest: str) -> tuple[dict, list[str], list[str], dict, dict]:
    """The committed files, problems, notes, summary and full tables of judged pairs and units."""
    measures = {m["id"] for m in json.loads((DATA / "measures.json").read_text())}
    link_map, skip = load_map()
    links = measure_links(manifest, measures, link_map, skip)
    files, problems, notes = capabilities(units, links, pin["tag"], current_manifest(manifest))
    prow, pprob = platform_rows(measures, link_map, skip)
    problems += pprob
    files[OUT / "platforms.csv"] = csv_text(PLATFORM_COLUMNS, prow)
    stale, bad = stale_waivers(units, load_stale())
    problems += bad
    for c in canaries:
        if not c["ok"]:
            problems.append(f"canary {c['canary']} at {c['row']}: {c['outcome']}, planted for {c['expect']}")
    pcount = collections.Counter(p["outcome"] for p in pairs)
    ucount = collections.Counter(u["outcome"] for u in units)
    summary = {"schema": 1, "pack": {"tag": pin["tag"], "commit": pin["commit"], "refpack_sha256": pin["refpack_sha256"]},
               "fixtures": len(pin["fixtures"]),
               "fixtures_not_judged": sorted(set(pins.tree_fixtures(ROOT)) - set(pin["fixtures"])),
               "known_keys_sha256": kdigest, "pairs": dict(sorted(pcount.items())), "units": dict(sorted(ucount.items())),
               "in_words": in_words_alone(pairs, units), "by_rounding": by_rounding(pairs), "in_windows": in_windows(pairs), "required": len(pairs), "judged": sum(1 for p in pairs if p.get("outcome")),
               "stale_waivers": [f"{u['fixture']}/{u['entry']}/{u['oracle']}" for u in stale],
               "canaries": canaries}
    pcols = ["fixture", "entry", "a", "b", "outcome", "abs", "rel", "known", "detail"]
    ucols = ["fixture", "entry", "oracle", "tool", "measure", "outcome", "against", "waiver"]
    for u in units:
        u.setdefault("measure", "")
    tables = {"rows.csv": csv_text(pcols, [dict(p, abs=repr(p["abs"]), rel=repr(p["rel"])) for p in pairs]),
              "units.csv": csv_text(ucols, units)}
    summary["tables"] = {n: {"sha256": hashlib.sha256(t.encode()).hexdigest(), "lines": t.count("\n") - 1}
                         for n, t in tables.items()}
    problems += trace_full(files[OUT / "states.csv"], units, pairs)
    follow = followups(units, files[DATA / "capabilities.csv"])
    files.update({OUT / "followups.csv": csv_text(["entry", "tool", "measure", "row_state", "fixtures"], follow),
                  OUT / "unjudged.csv": csv_text(UNJUDGED_COLUMNS, unjudged_rows(pairs)),
                  OUT / "summary.json": json.dumps(summary, indent=1) + "\n"})
    return files, problems, notes, summary, tables


def unexplained_lines(tables: dict, most: int = 40) -> list[str]:
    """Every pair and unit that differs with nothing to explain it, one line each, whatever the options: the
    counts alone do not say which."""
    pairs = [r for r in csv.DictReader(io.StringIO(tables["rows.csv"])) if r["outcome"] == "differs"]
    units = [r for r in csv.DictReader(io.StringIO(tables["units.csv"])) if r["outcome"] == "differs"]
    out = [f"differs: pair {r['fixture']}/{r['entry']} {r['a']} against {r['b']}: {r['detail']}" for r in pairs]
    out += [f"differs: unit {r['fixture']}/{r['entry']}/{r['oracle']} against {r['against']}" for r in units]
    return out[:most] + ([f"... and {len(out) - most} more (rows.csv, units.csv)"] if len(out) > most else [])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("cmd", choices=("judge", "check", "trace"))
    ap.add_argument("--pack", type=Path, help="refpack-TAG.tar.zst of agreement/pin.toml")
    ap.add_argument("--known", type=Path, default=KNOWN, help="directory of known disagreement keys (*.toml)")
    ap.add_argument("--data", type=Path, default=DATA, help="trace: the data directory to check (default data/)")
    ap.add_argument("--tables", type=Path, help="judge, check: write the full pair and unit tables (rows.csv, "
                    "units.csv; their sha256 is in summary.json) into this directory")
    ap.add_argument("-v", "--verbose", action="store_true", help="list every state change")
    a = ap.parse_args(argv)
    if a.cmd == "trace":
        bad = trace(a.data)
        print("\n".join(bad[:50]), file=sys.stderr) if bad else None
        print(f"trace: {len(bad)} checked row(s) without a judged row" if bad else "trace: every checked row has its judged row")
        return 1 if bad else 0
    if not a.pack:
        ap.error("--pack is required")
    with tempfile.TemporaryDirectory() as tmp:
        files, problems, notes, summary, tables = build(a.pack, a.known, tmp)
    if a.tables:
        a.tables.mkdir(parents=True, exist_ok=True)
        for n, t in tables.items():
            (a.tables / n).write_bytes(t.encode())
    print(f"pairs {summary['pairs']}")
    print(f"units {summary['units']}")
    print(f"inside a window {summary['in_windows']['pairs']} pairs of {len(summary['in_windows']['sides'])} sides")
    print(f"in words alone {summary['in_words']['pairs']} pairs, {summary['in_words']['alone']} sides without another, {len(summary['in_words']['networks'])} sides")
    print("canaries " + ", ".join(f"{c['canary']} {c['outcome']}" for c in summary["canaries"]))
    for ln in unexplained_lines(tables):
        print(ln)
    if a.verbose or notes:
        print("\n".join(notes) if a.verbose else f"{len(notes)} capability change(s) (-v lists them)")
    if problems:
        print("\n".join(problems[:60]), file=sys.stderr)
        print(f"{len(problems)} problem(s); nothing written", file=sys.stderr)
        return 1
    if a.cmd == "check":
        stale = [str(p.relative_to(ROOT)) for p, t in files.items() if not p.exists() or p.read_bytes() != t.encode()]
        if stale:
            print("stale: " + ", ".join(stale) + " (run: python3 scripts/agreement.py judge --pack FILE)", file=sys.stderr)
            return 1
        bad = trace()
        if bad:
            print("\n".join(bad[:50]), file=sys.stderr)
            return 1
        print("agreement current; every checked row has its judged row")
        return 0
    OUT.mkdir(parents=True, exist_ok=True)
    for p, t in files.items():
        p.write_bytes(t.encode())
    bad = trace()
    if bad:
        print("\n".join(bad[:50]), file=sys.stderr)
        return 1
    print("wrote data/agreement/, capabilities.csv, reasons.json, imported.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
