#!/usr/bin/env python3
"""Reference outputs that no script writes any more, and planned rows that have none.

    python3 scripts/golden_audit.py orphans            # fail on a golden no manifest row reads, unless allowed
    python3 scripts/golden_audit.py missing            # fail on a planned row without its golden, unless listed
    python3 scripts/golden_audit.py constant           # fail on a measure whose every golden is one constant, unless listed
    python3 scripts/golden_audit.py nonnumbers         # fail on a cell format 2 does not spell, an undeclared
                                                       # non-number, or an in-band marker not listed
    python3 scripts/golden_audit.py ranges             # fail on a reference value outside its measure's range
    python3 scripts/golden_audit.py sized              # fail on a sized pair without a value or a reason, or a
                                                       # value kept without recomputation that is not listed
    python3 scripts/golden_audit.py list               # every orphan with its reason (the allow-list's lines)
    python3 scripts/golden_audit.py beside [--write]   # fail unless harness/golden_beside.tsv lists every committed file
                                                       # on a network where the manifest holds no value of its source
    python3 scripts/golden_audit.py unwritten [--groups JSON] [--reports DIR] FILE...
                                                       # after a full run: fail on a read golden no script wrote

An orphan is a file harness/golden/ORACLE/FIXTURE/KEY.ext of an (oracle, measure) the manifest does
not list (the measure is gone or renamed, or the oracle left it), or of a fixture that no longer
exists. Nothing is packed for judging from it, yet it ships in the pack. Existing orphans are
recorded, one line each with its reason, in harness/golden_orphans.tsv; the owner decides whether to
delete them. A new orphan, and a line of the list that is no longer an orphan, fail `orphans`.

`beside` is the third kind of file that is no reference, and the one `orphans` does not see: the measure and
the oracle are in the manifest, the network exists, and the oracle's block says that it holds no value there
(undefined_on, undefined_when, only_on, a size_limit, or the measure is not for that kind of network). The scripts
run every pair of the older small networks whatever is declared, so a tool that answers another question there
leaves a file. The verify lane reads it for one thing, the note of whether a candidate's pinned answer is the
same; nothing is judged against it. harness/golden_beside.tsv lists each with the key that says so, and harness/README.md
points to the list.

`missing` is the other direction. The manifest plans a row for every measure, oracle and small
fixture the measure applies to (`applies_to`, `requires_weights`), unless the oracle's block
declares that it has no answer there (`undefined_on`, `undefined_when`, `only_on`) or that the
answer waits for a finding (`pending_on`). A planned row without a reference output is a cell the
tool refused, or the script declined or failed on, that nobody declared: an error in a script looks
exactly like it. Such rows are listed, each with its reason, in harness/golden_missing.tsv
(oracle, fixture, measure, reason), which may only shrink; a new one, and a line that no longer
applies, fail `missing`. No tool is run: the check reads the manifest, the fixtures' meta.json and
the names of the committed files.

`constant` finds the measures whose reference holds no information about the input: every
reference output of the measure, on every fixture and from every oracle, is the same bytes (a
vector of ones for "the property holds", a fixed count). A row of such a measure is matched by a
candidate that returns the constant without computing anything, and still counts as value-checked.
They are listed in harness/constant_references.tsv (measure, the value, the outcome, why): `b` when
the manifest entry declares an object check (the candidate answers with its object and the runner
computes the checks, runner/objects.py), `c` when neither a fixture where the value differs nor an
object check applies, `open` when an object check applies but is not built, `input_independent`
when the measure takes no graph input: its cases are fixed (a generator's order, file texts to
parse) and carried by one fixture, so its reference is a known answer every oracle computes, not a
property, and a candidate that returns it is right. The rule for `input_independent`: the name
states no property of the answer (no `_valid`, `_check`, `_properties`, `_bound`, `_fixed_point`,
`_distribution`), every oracle of the manifest entry runs on one and the same fixture (`only_on`),
and every reference output sits on that fixture; anything else marked so fails. The c and open
lines may only shrink; a new constant measure, a line that no longer applies, and a `b` that does
not match the manifest's object declarations fail `constant`. The verify lane classes the rows of
every constant measure without an object check match_constant (not value-checked), and the
corroboration and agreement lanes count them apart; input_independent rows stay value-checked
(runner.references.classed_constant).
`constant` also finds the measures whose references never hold an answer: every reference output that no
side declares as its own difference is a marker (NA, nan), so a candidate that answers the marker
everywhere meets no reference that refuses it. harness/unanswered_references.tsv lists them (measure,
refused, network, why). `refused` is `property` where a side that differs names a check of the answer
itself (expect: property): `constant` then hands that check the marker on the named network, where there
is an answer, and fails unless the check refuses it. `theorem`: no network has an answer, and why.

`nonnumbers` holds every reference output that a manifest row reads to the one encoding of the
values that are not numbers (reference format 2, runner/cells.py; golden/FORMAT must say 2): each
cell is a finite number or one of the tokens nan, inf, -inf and NA (no value), so that no number
stands for a non-number. A cell that is neither (NaN, Inf, -nan, NA spelt otherwise) fails; a token
that the file's manifest entry does not list in `non_numbers` fails (NaN, an infinity or no value is
an answer only where the entry says so); and a cell holding one of the in-band markers of format 1
that no committed reference holds as a genuine value (-999, -1000, -1001, -1e9, -2e9: LEGACY below) fails
unless harness/inband_markers.tsv lists the (oracle, entry, marker) as not migrated yet. That list
may only shrink: a line whose marker no reference of the pair holds any more fails. -1 is a genuine
value of many measures, so it cannot be found by its value alone; a reference output whose every cell is
-1 has the shape of a marker, and fails unless the list says what the -1 is: a value of the measure, or
a marker still to be migrated. The packs of the sized tier (harness/golden-sized/) are held to `non_numbers` too: a
summary counts its non-numbers, and a value written whole is read.

`ranges` holds the reference values of a measure whose definition bounds it (a normalized entropy,
a share, a correlation, a p-value) to that range: harness/value_ranges.tsv lists the measure, the
bounds and why they hold on every input the measure is defined on. A reference that is not declared
to differ from the definition (`differs_on`, `differs_when`) and holds a number outside the range,
beyond rounding, is not a value of the measure: the script answered on an input outside its domain,
and the manifest must decline it there. Every side can agree on such a number, or stand alone with
it, so no comparison finds it. A side declared to differ may leave the range: that is its reason.
`ranges` also holds every tolerance to the values it is for: a reference whose every number is smaller than
the absolute tolerance of its side, and no rounding of 0 (ROUNDING), judges nothing on that fixture, since 0 and
twice the value would pass. It fails unless another side has exactly 0 there and the tolerance is at most ten
times the number, so that the number is the error of a calculation whose bound the tolerance is.
`sized` reads the packs of the sized tier (harness/golden-sized/). A pair without a value must say why: the
condition the script declined on, the tool's own message, the time or memory limit, or the plan
(harness/sizes/sized.py SKIP_STATES); one without a reason, and one lost to an error of the script or an
uncaught error of the tool, fail. A value the last update kept from the pack before it instead of
computing it (`carried`) must be listed in harness/sizes/carried.tsv (oracle, fixture, measure, reason),
which may only shrink: a line whose value a run computes again fails until it is deleted.

`unwritten` takes the lists of files the groups of a full run wrote (oracle_jobs.py run --written)
and fails on every committed reference output that a manifest row reads, that no script wrote and
that no recorded reason covers (kept with the candidates, declined on purpose, or no longer asked for
by the manifest: scripts/reproduce.py). Without it a script that stops writing a file leaves the old
bytes to pass for the reference. `--groups` is the JSON list of the hosted jobs (or groups) the run
was asked for: a run whose jobs run every script of the small corpus on every fixture
(scripts/oracle_jobs.py uncovered; the matrix without the sized ones does) is a full run however it
was started and is audited; one that leaves a job out wrote only part of the tree, which is said
and not audited. `--reports` is the directory of the jobs' reports (oracle_jobs.py run --report), for an
update run, which skips a script whose inputs did not change: the outputs of the (tool, area) pairs such
a script serves are not audited there, every other one is.
"""
from __future__ import annotations

import difflib
import json
import math
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ALLOW = "harness/golden_orphans.tsv"
EXT = re.compile(r"\.(csv|tsv|json)(\.gz)?$")
HEADER = "path\tkind\treason"


def read_pairs(entries: dict) -> set[tuple[str, str]]:
    """(oracle, golden name) of every file a manifest row reads: an oracle key `a/b` reads the
    files of entry b."""
    out = set()
    for key, e in entries.items():
        for o in ((e or {}).get("oracles") or {}):
            base, other = o.split("/", 1) if "/" in o else (o, key)
            out.add((base, other))
    return out


def golden_files(root: Path) -> list[tuple[str, str, str, str]]:
    """(path, oracle, fixture, golden name) of every reference output under harness/golden."""
    base = root / "harness" / "golden"      # by scandir: 118,000 pathlib objects take ten times as long
    found = [(o.name, f.name, x.name) for o in _within(base) if o.is_dir() and o.name != ".hashes"
             for f in _within(o.path) if f.is_dir() and f.name != ".hashes"
             for x in _within(f.path) if x.name != "VERSION" and x.is_file()]
    return [(f"harness/golden/{o}/{f}/{x}", o, f, EXT.sub("", x)) for o, f, x in sorted(found)]


def _within(folder) -> list:
    if not os.path.isdir(folder):
        return []
    with os.scandir(folder) as held:
        return list(held)


def orphans(root: Path, entries: dict, fixtures: set[str]) -> list[tuple[str, str, str]]:
    """[(path, kind, reason)] of the reference outputs no manifest row reads."""
    read = read_pairs(entries)
    out = []
    for path, oracle, fixture, name in golden_files(root):
        if fixture not in fixtures:
            out.append((path, "removed fixture", f"the fixture {fixture} no longer exists"))
        elif (oracle, name) in read:
            continue
        elif name not in entries:
            near = difflib.get_close_matches(name, list(entries), n=1, cutoff=0.8)
            if near:
                out.append((path, "renamed measure",
                            f"no measure {name} (likely renamed to {near[0]}), so {oracle} reads nothing here"))
            else:
                out.append((path, "removed measure", f"no measure {name} in the manifest"))
        else:
            now = ", ".join(sorted(entries[name].get("oracles") or {}))
            out.append((path, "oracle left the measure",
                        f"{name} no longer lists {oracle} as an oracle (now: {now})"))
    return sorted(out)


def load_allow(path: Path) -> dict[str, tuple[str, str]]:
    out = {}
    if path.exists():
        for line in path.read_text().splitlines():
            if line.strip() and not line.startswith("#") and line != HEADER:
                p, kind, reason = (line.split("\t") + ["", ""])[:3]
                out[p] = (kind, reason)
    return out


def check(root: Path, entries: dict, fixtures: set[str], allow: dict) -> list[str]:
    found = {p: (k, r) for p, k, r in orphans(root, entries, fixtures)}
    problems = [f"{p}: orphan ({k}: {r}); not in {ALLOW}" for p, (k, r) in sorted(found.items())
                if p not in allow]
    problems += [f"{p}: listed in {ALLOW} but it is "
                 + ("not an orphan any more" if (root / p).exists() else "gone")
                 + "; remove the line" for p in sorted(allow) if p not in found]
    return problems


def unwritten(root: Path, entries: dict, fixtures: set[str], written: set[str],
              excused=lambda path: "") -> list[str]:
    """Reference outputs that a manifest row reads and no script wrote in the run; `excused(path)`
    returns a reason for those that may stay unwritten."""
    orph = {p for p, _, _ in orphans(root, entries, fixtures)}
    return [p for p, *_ in golden_files(root)
            if p not in orph and p not in written and not excused(p)]


def left_out(reports: Path) -> set[str]:
    """The scripts a run left out as unchanged, read from its report-*.json: those that no job ran."""
    import json
    rows = [r for p in sorted(reports.rglob("report-*.json")) for r in json.loads(p.read_text()).get("results", [])]
    return {r["script"] for r in rows if r["status"].startswith("unchanged")} - \
        {r["script"] for r in rows if not r["status"].startswith("unchanged")}


PART = re.compile(r"(.+)-(\d+)of(\d+)")       # a job of a group whose cells are dealt over several: base-3of6


def run_jobs(root: Path) -> dict[int, set[str]]:
    """{run: its jobs} of harness/provenance/runs."""
    return {int(p.stem): set(json.loads(p.read_text())["jobs"]) for p in (root / "harness" / "provenance" / "runs").glob("*.json")}


def last_runs(keys: set[str], jobs: dict[int, set[str]]) -> set[int]:
    """The runs that together are the last one of a script, from the RUN/JOB its files name. A group's cells are dealt over
    N jobs, and a run can have been asked for some of them alone: then the runs before it count too, back to where together
    they have all N. A run that had all of them is the last one by itself, as is one with no record here."""
    out, seen = set(), set()
    for run in sorted({int(k.split("/")[0]) for k in keys}, reverse=True):
        part = next((m for k in keys if k.startswith(f"{run}/") and (m := PART.fullmatch(k.split("/")[1]))), None)
        out.add(run)
        if not part or run not in jobs:
            break
        seen |= {m.group(2) for j in jobs[run] if (m := PART.fullmatch(j)) and m.group(1, 3) == part.group(1, 3)}
        if len(seen) >= int(part.group(3)):
            break
    return out


def still_due(listing: dict, owners, idle: set[str], jobs: dict[int, set[str]]) -> tuple[set[str], set[str]]:
    """(the files a run may leave unwritten, those of them that cannot be told apart). A file stays without being
    written only where a script that writes it was left out as unchanged (`idle`) and wrote it when it last ran.
    `listing` is harness/provenance (value_trail.read_listing), `owners(path)` the scripts that write a file. The last
    run of a script is the newest run that wrote a file of the same scripts (last_runs, with `jobs` from run_jobs: several,
    where each had some of the jobs of a group): an older file of theirs was not written in
    that run, so no script writes it any more. The scripts' areas alone excused such a file, and blamed r_ergm.R, whose
    areas do not name where some of its entries stand, for 173 files it had not been asked for. Where two scripts serve
    one file (3 in 100), the files of its entry are compared, since each script has its own last run; and where only one
    of the two ran, the other may have written it: the second set."""
    def key(path: str) -> str:
        _sha, made, rerun = listing[path]
        return rerun if rerun != "-" else made
    of = {p: tuple(sorted(owners(p))) for p in listing if p.startswith("harness/golden/") and p.count("/") == 4}

    def peers(path: str) -> tuple:
        return (*of[path], *([path.rpartition("/")[2]] if len(of[path]) > 1 else []))
    keys: dict[tuple, set[str]] = {}
    for p in of:
        keys.setdefault(peers(p), set()).update({key(p)} - {"-"})
    last = {who: last_runs(k, jobs) for who, k in keys.items()}
    due = {p for p, who in of.items() if set(who) & idle and key(p) != "-" and int(key(p).split("/")[0]) in last[peers(p)]}
    return due, {p for p in due if set(of[p]) - idle}


MISSING = "harness/golden_missing.tsv"
MISSING_HEADER = "oracle\tfixture\tmeasure\treason"


def planned(spec: dict, ospec: dict, fixture: str, meta: dict) -> bool:
    """Whether the manifest asks the oracle for a value of the measure on this small fixture."""
    kind = spec.get("applies_to", "any")
    if (kind == "directed" and not meta.get("directed")) or (kind == "undirected" and meta.get("directed")):
        return False
    if spec.get("requires_weights") and not meta.get("weighted"):
        return False
    tags = set(meta.get("tags", [])) | {"directed" if meta.get("directed") else "undirected"}
    if fixture in (ospec.get("undefined_on") or []) or tags & set(ospec.get("undefined_when") or []):
        return False
    if "only_on" in ospec and fixture not in ospec["only_on"]:
        return False
    sl = ospec.get("size_limit")
    if sl and fixture.startswith("real_small_") and "m" in meta:
        # over the oracle's size_limit on a real small network: not run (harness/common.py size_skip)
        n, m, inf = meta["n"], meta["m"], float("inf")
        if (n > sl.get("nodes", inf) or m > sl.get("edges", inf) or n * m > sl.get("nm", inf)
                or n + m > sl.get("n_plus_m", inf)):
            return False
    return fixture not in (ospec.get("pending_on") or [])


BESIDE = "harness/golden_beside.tsv"
BESIDE_HEADER = "path\twhy"


def not_planned(spec: dict, ospec: dict, fixture: str, meta: dict) -> str:
    """The key of the manifest by which the oracle's block holds no value of the measure on the fixture, "" where
    it holds one (`planned`, or a value that waits for a finding: pending_on)."""
    kind = spec.get("applies_to", "any")
    if (kind == "directed" and not meta.get("directed")) or (kind == "undirected" and meta.get("directed")):
        return "applies_to"
    if spec.get("requires_weights") and not meta.get("weighted"):
        return "requires_weights"
    tags = set(meta.get("tags", [])) | {"directed" if meta.get("directed") else "undirected"}
    if fixture in (ospec.get("undefined_on") or []):
        return "undefined_on"
    if tags & set(ospec.get("undefined_when") or []):
        return "undefined_when"
    if "only_on" in ospec and fixture not in ospec["only_on"]:
        return "only_on"
    return "" if planned(spec, ospec, fixture, meta) or fixture in (ospec.get("pending_on") or []) else "size_limit"


def _named(entries: dict) -> set[tuple[str, str]]:
    """(oracle, measure) of the files that an entry names beside its own rows: the reading another side is held to
    (expect: same_as), the sample of seeds behind a mean (seed_sample) and the value a mean may pass (most)."""
    out = set()
    for key, spec in entries.items():
        for oracle, ospec in ((spec or {}).get("oracles") or {}).items():
            if not isinstance(ospec, dict):
                continue
            for form in ospec.get("expect") or []:
                name = form.get("same_as") if isinstance(form, dict) else None
                if isinstance(name, str):
                    out.add(tuple(name.split("/", 1)) if "/" in name else (name, key))
            if isinstance(ospec.get("seed_sample"), str) and "/" in ospec["seed_sample"]:
                e, o = ospec["seed_sample"].split("/", 1)
                out.add((o, e))
        if isinstance((spec or {}).get("most"), str) and "/" in spec["most"]:
            a, b = spec["most"].split("/", 1)
            out |= {(a, b), (b, a)}
    return out


def beside(root: Path, entries: dict, metas: dict[str, dict]) -> list[tuple[str, str]]:
    """[(path, why)] of the committed reference outputs on a network where every row of the manifest that could
    read the file says that its source holds no value there. Such a file is what the tool or the script gave when it
    was run all the same (harness/unit.py runs every pair of the older small networks): no reference, and no row is
    judged against it. `why` names the key that says so, with `; named by another entry` where an entry reads the
    file beside its own rows (expect: same_as, seed_sample, most), which can make it a value there."""
    readers = {}
    for key, spec in entries.items():
        for oracle, ospec in ((spec or {}).get("oracles") or {}).items():
            base, name = oracle.split("/", 1) if "/" in oracle else (oracle, key)
            readers.setdefault((base, name), []).append((spec, ospec if isinstance(ospec, dict) else {}))
    named = _named(entries)
    out = []
    for path, oracle, fixture, name in golden_files(root):
        if fixture not in metas or (oracle, name) not in readers:
            continue                    # a sized network; or an orphan, which `orphans` lists
        whys = [not_planned(spec, ospec, fixture, metas[fixture]) for spec, ospec in readers[oracle, name]]
        if all(whys):
            out.append((path, ", ".join(sorted(set(whys))) + ("; named by another entry" if (oracle, name) in named else "")))
    return sorted(out)


BESIDE_HEAD = """# Committed files under harness/golden that are no reference (scripts/golden_audit.py beside --write).
# On each network listed, the manifest says that the source holds no value of the measure: the measure is not for
# that kind of network (applies_to, requires_weights), the tool or the definition has no answer there or answers
# another question (undefined_on, undefined_when, with the reason in the entry's block), the side is asked on other
# networks only (only_on), or the tool is not run at that size (size_limit). The file is what came out when the
# script was run there all the same. No row is judged against it: a candidate's answer on such a network is kept by
# its pin, and the run only notes whether it is the same as the file's. A visitor must not take it for an answer.
# `named by another entry`: an entry reads the file beside its own rows, which can make it a value there.
# The list is checked against the files: a new one, or a line whose file is gone or read again, fails."""


def beside_text(found: list[tuple[str, str]]) -> str:
    return BESIDE_HEAD + "\n" + BESIDE_HEADER + "\n" + "".join(f"{p}\t{w}\n" for p, w in found)


def missing(root: Path, entries: dict, metas: dict[str, dict]) -> list[tuple[str, str, str]]:
    """[(oracle, fixture, measure)] of the planned rows that have no reference output."""
    have = {(oracle, fixture, name) for _, oracle, fixture, name in golden_files(root)}
    out = []
    for key, spec in entries.items():
        for oracle, ospec in ((spec or {}).get("oracles") or {}).items():
            if "/" in oracle or not isinstance(ospec, dict):
                continue    # `a/b` reads the files of entry b, which is checked as its own row
            for fixture, meta in metas.items():
                if planned(spec, ospec, fixture, meta) and (oracle, fixture, key) not in have:
                    out.append((oracle, fixture, key))
    return sorted(out)


def load_missing(path: Path) -> dict[tuple[str, str, str], str]:
    out = {}
    if path.exists():
        for line in path.read_text().splitlines():
            if line.strip() and not line.startswith("#") and line != MISSING_HEADER:
                o, f, k, reason = (line.split("\t") + ["", "", ""])[:4]
                out[(o, f, k)] = reason
    return out


def check_missing(root: Path, entries: dict, metas: dict[str, dict], allow: dict) -> list[str]:
    found = set(missing(root, entries, metas))
    problems = [f"{k}: {o} has no reference output on {f}, and its manifest block declares nothing there "
                f"(undefined_on, undefined_when, only_on, pending_on); not in {MISSING}"
                for o, f, k in sorted(found) if (o, f, k) not in allow]
    problems += [f"{MISSING}: {o} / {f} / {k} is not a planned row without a reference output any more; "
                 "remove the line" for o, f, k in sorted(allow) if (o, f, k) not in found]
    problems += [f"{MISSING}: {o} / {f} / {k} has no reason" for (o, f, k), r in sorted(allow.items())
                 if not r.strip()]
    return problems


def small_metas(root: Path) -> dict[str, dict]:
    """meta.json of every fixture of the small corpus (harness/fixtures)."""
    import json
    out = {}
    for p in sorted((root / "harness" / "fixtures").glob("*/meta.json")):
        meta = json.loads(p.read_text())
        edges = p.parent / "edges.csv"
        if edges.exists():
            with open(edges) as fh:
                meta["m"] = sum(1 for _ in fh) - 1          # edge rows, below the header
        out[p.parent.name] = meta
    return out


CONSTANT = "harness/constant_references.tsv"
CONSTANT_HEADER = "measure\tvalue\toutcome\twhy"      # value: the rows of the one body, joined by ;


def constant(root: Path) -> dict[str, tuple[str, int]]:
    """{measure: (the one body, files)} of the measures whose reference outputs are all the same
    bytes after the header line, over at least CONSTANT_MIN files (runner.references, the rule the
    verify lane classes match_constant by)."""
    sys.path[:0] = [str(ROOT), str(root)]
    from runner import references
    return references.constant_references(str(root / "harness"))


OUTCOMES = ("b", "c", "open", "input_independent")   # constant_references.tsv: an object check, no
# remedy, (b) not built yet, a known answer of a measure that takes no graph input
# a name that states a property of the answer (a predicate, a bound, a test): never input_independent
PREDICATE = re.compile(r"_(valid|check|checks|properties|property|bound|fixed_point|distribution)(_|$)")


def input_independent_problems(root: Path, k: str, entry) -> list[str]:
    """`input_independent` is allowed only on a measure that takes no graph input: not a predicate
    by its name, every oracle of its manifest entry runs on one and the same fixture (`only_on`, the
    fixture that carries the fixed cases), and every reference output sits on that fixture."""
    out = []
    if PREDICATE.search(k):
        out.append(f"{CONSTANT}: {k} is marked input_independent but its name states a property of the "
                   "answer; a predicate that is 1 everywhere is no known answer (mark it b, c or open)")
    oracles = (entry or {}).get("oracles") if isinstance(entry, dict) else None
    if not oracles:
        return out + [f"{CONSTANT}: {k} is marked input_independent but has no manifest entry"]
    only = {tuple((o or {}).get("only_on") or ()) for o in oracles.values()}
    if len(only) != 1 or len(next(iter(only))) != 1:
        return out + [f"{CONSTANT}: {k} is marked input_independent but its oracles do not all run on one "
                      "and the same fixture (only_on): it takes a graph input"]
    (fixture,), = only
    elsewhere = sorted({p.parent.name for p in (root / "harness" / "golden").glob(f"*/*/{k}.csv")} - {fixture})
    if elsewhere:
        out.append(f"{CONSTANT}: {k} is marked input_independent but has reference outputs on "
                   f"{', '.join(elsewhere)} besides {fixture}")
    return out


def load_constant(path: Path) -> dict[str, tuple[str, str]]:
    """{measure: (outcome, why)} of the list."""
    out = {}
    if path.exists():
        for line in path.read_text().splitlines():
            if line.strip() and not line.startswith("#") and line != CONSTANT_HEADER:
                k, _value, outcome, why = (line.split("\t") + ["", "", ""])[:4]
                out[k] = (outcome, why)
    return out


def check_constant(root: Path, allow: dict[str, tuple[str, str]], objects: set[str] | None = None,
                   entries: dict | None = None) -> list[str]:
    """The list holds every constant measure and nothing else; each line names its outcome and why;
    `b` is exactly the constant measures whose manifest entry declares an object check (`objects`);
    `input_independent` only a measure that takes no graph input (input_independent_problems, on
    the manifest `entries`)."""
    found = constant(root)
    problems = [f"{k}: every one of its {n} reference outputs is `{v[:40]}`: the row cannot tell a candidate "
                f"that computes the measure from one that returns the constant; not in {CONSTANT}"
                for k, (v, n) in found.items() if k not in allow]
    problems += [f"{CONSTANT}: {k} no longer has one constant reference; remove the line"
                 for k in sorted(allow) if k not in found]
    for k, (outcome, why) in sorted(allow.items()):
        if outcome not in OUTCOMES:
            problems.append(f"{CONSTANT}: {k}: outcome {outcome!r} is not one of {', '.join(OUTCOMES)}")
        if len(why.split()) < 8 or why.startswith("not reviewed"):
            problems.append(f"{CONSTANT}: {k} has no reason")
        if objects is not None and (outcome == "b") != (k in objects):
            problems.append(f"{CONSTANT}: {k} is marked {outcome} but its manifest entry "
                            + ("declares no object check" if outcome == "b" else "declares an object check: mark it b"))
        if outcome == "input_independent":
            problems += input_independent_problems(root, k, (entries or {}).get(k))
    return problems


UNANSWERED = "harness/unanswered_references.tsv"
UNANSWERED_HEADER = "measure\trefused\tnetwork\twhy"


def unanswered(root: Path, entries: dict, metas: dict[str, dict]) -> dict[str, int]:
    """{measure: files} of the measures whose references a candidate is held to are markers alone: the
    outputs of every side on the networks where it declares no difference and no missing value."""
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    from runner import references
    out = {}
    for k, spec in entries.items():
        n = 0
        for o, ospec in ((spec or {}).get("oracles") or {}).items():
            for f, meta in metas.items():
                p = root / "harness" / "golden" / o / f / f"{k}.csv"
                if not planned(spec, ospec or {}, f, meta) or declared_differs(ospec or {}, f, meta) or not p.is_file():
                    continue
                body = p.read_text().split("\n", 1)[-1].strip()
                if any(c not in (None, "\n") for c in references._constant_cells(body)):
                    n = -1
                    break
                n += 1
            if n < 0:
                break
        if n > 0:
            out[k] = n
    return out


def marker_refused(root: Path, spec: dict, fixture: str, meta: dict) -> str:
    """Why an answer of one marker is refused on the network by the check the measure's differing side
    names, or "" where it is not."""
    from runner import cells, declared, objects
    checks = {declared.property_of((o or {}).get("expect")) for o in spec["oracles"].values()} - {None}
    marker = cells.NA if "NA" in (spec.get("non_numbers") or []) else float("nan")
    g = objects.Graph.from_csv(str(root / "harness" / "fixtures" / fixture / "edges.csv"), meta["n"],
                               bool(meta.get("directed")), bool(meta.get("weighted")))
    for check in sorted(checks):
        ok, why = declared.has_property(check, g, spec.get("params"), [marker])
        if ok is False:
            return why
    return ""


def unanswered_problems(entries: dict, metas: dict[str, dict], text: str, found: dict[str, int], root: Path = ROOT) -> list[str]:
    listed, bad = {}, []
    for line in text.splitlines():
        if line.strip() and not line.startswith("#") and line != UNANSWERED_HEADER:
            k, refused, network, why = (line.split("\t") + ["", "", ""])[:4]
            listed[k] = (refused, network, why)
    bad += [f"{k}: none of its {n} references holds an answer, so a candidate that answers NA or nan everywhere "
            f"meets none that refuses it; not in {UNANSWERED}" for k, n in sorted(found.items()) if k not in listed]
    for k, (refused, network, why) in sorted(listed.items()):
        if k not in found:
            bad.append(f"{UNANSWERED}: a reference of {k} holds an answer now; remove the line")
        elif len(why.split()) < 8:
            bad.append(f"{UNANSWERED}: {k} has no reason")
        elif refused == "property":
            if network not in metas:
                bad.append(f"{UNANSWERED}: {k}: {network!r} is no network of the small corpus")
            elif not marker_refused(root, entries[k], network, metas[network]):
                bad.append(f"{UNANSWERED}: {k}: no check refuses an answer without a value on {network}")
        elif refused != "theorem" or network != "-":
            bad.append(f"{UNANSWERED}: {k}: `refused` is property with a network, or theorem with `-`")
    return bad


# ------------------------------------------------------------------ non-numbers

INBAND = "harness/inband_markers.tsv"
INBAND_HEADER = "oracle\tentry\tmarker\tmeaning\twhy it is not migrated"
LEGACY = (-999.0, -1000.0, -1001.0, -1e9, -2e9)  # runner/cells.LEGACY_MARKERS: never a genuine value here


def load_inband(path: Path) -> dict[tuple[str, str, float], tuple[str, str]]:
    out = {}
    if path.exists():
        for line in path.read_text().splitlines():
            if not line.strip() or line.startswith("#") or line == INBAND_HEADER:
                continue
            parts = line.split("\t")
            if len(parts) != 5 or not all(x.strip() for x in parts):
                out[("?", line, 0.0)] = ("", "a line needs five non-empty tab-separated fields")
                continue
            out[(parts[0], parts[1], float(parts[2]))] = (parts[3], parts[4])
    return out


def nonnumber_problems(root: Path, entries: dict, inband: dict) -> list[str]:
    """Problems of the non-number cells of every reference output a manifest row reads."""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from runner import cells
    problems = []
    gdir = root / "harness" / "golden"
    try:
        fmt = cells.format_of(str(gdir))
    except cells.CellError as e:
        return [str(e)]
    if fmt != cells.FORMAT:
        return [f"harness/golden/{cells.FORMAT_FILE}: reference format {fmt}, not {cells.FORMAT}"]
    read = read_pairs(entries)
    seen: set[tuple[str, str, float]] = set()
    for path, oracle, _fixture, name in golden_files(root):
        if (oracle, name) not in read or not path.endswith(".csv"):
            continue
        try:
            rows = cells.parse_text((root / path).read_text(), cells.FORMAT)
        except cells.CellError as e:
            problems.append(f"{path}: {e}")
            continue
        declared = set((entries.get(name) or {}).get("non_numbers") or ())
        extra = cells.tokens_in(rows) - declared
        if extra:
            problems.append(f"{path}: holds {', '.join(sorted(extra))}, which {name} does not declare "
                            f"(non_numbers: {sorted(declared) or 'none'})")
        flat = {x for v in rows for x in (v if isinstance(v, tuple) else (v,))}
        for m in (*LEGACY, -1.0):
            if m in flat:
                seen.add((oracle, name, m))
                if m != -1.0 and (oracle, name, m) not in inband:
                    problems.append(f"{path}: holds {m:g}, an in-band marker of reference format 1; write "
                                    f"the non-number as nan, inf, -inf or NA (runner/cells.py), or list "
                                    f"({oracle}, {name}, {m:g}) in {INBAND}")
        if flat == {-1.0} and (oracle, name, -1.0) not in inband:
            problems.append(f"{path}: every cell is -1, the shape of a marker for \"no answer\"; write NA, nan or "
                            f"no file (undefined_when, undefined_on), or list ({oracle}, {name}, -1) in {INBAND} "
                            "with what the -1 is")
    for key, (meaning, why) in sorted(inband.items()):
        if key[0] == "?":
            problems.append(f"{INBAND}: {key[1]!r}: {why}")
        elif key not in seen:
            problems.append(f"{INBAND}: ({key[0]}, {key[1]}, {key[2]:g}) is listed but no reference of the "
                            f"pair holds the marker any more; remove the line")
    return problems


def sized_nonnumbers(root: Path, entries: dict) -> tuple[list[str], int]:
    """(problems, values read) of the non-numbers in the packs of the sized tier, held to the entry's `non_numbers` as
    the small references are. A pack writes one word for NaN and for no value; a record that says which of them are NA (`na`,
    harness/sizes/sized.py) is held to each token by itself, and in one written before, either of the two covers the word."""
    import gzip
    import json
    sys.path.insert(0, str(ROOT / "harness" / "sizes"))
    import sized
    problems, read = [], 0
    for p in sorted((root / "harness" / "golden-sized").glob("*/*.json.gz")):
        pack = json.loads(gzip.decompress(p.read_bytes()))
        for name, rec in sorted(pack["entries"].items()):
            vals = [x for v in map(sized._dec, rec.get("full") or []) for x in (v if isinstance(v, tuple) else (v,))]
            s = rec.get("summary")
            if s is None:
                s = {"n": len(vals), "nan": sum(x != x for x in vals), "pinf": vals.count(math.inf), "ninf": vals.count(-math.inf)}
            else:
                vals = [x for x in (s.get("min"), s.get("max")) if x is not None]
            read += 1
            declared = set((entries.get(name) or {}).get("non_numbers") or ())
            told = rec.get("na") is not None or "na" in (rec.get("summary") or {})
            na = len(rec.get("na") or ()) if "full" in rec else s.get("na", 0)
            counts = dict(s, nan=s.get("nan", 0) - na, na=na) if told else s
            for count, words in ((("nan", {"nan"}), ("na", {"NA"})) if told else (("nan", {"nan", "NA"}),)) + (
                    ("pinf", {"inf"}), ("ninf", {"-inf"})):
                if counts.get(count) and not words & declared:
                    problems.append(f"{pack['oracle']} {pack['fixture']} {name}: {counts[count]} of {s['n']} sized values are "
                                    f"{' or '.join(sorted(words))}, which the entry does not declare (non_numbers: "
                                    f"{sorted(declared) or 'none'})")
            held = sorted(set(LEGACY) & set(vals))
            if held:
                problems.append(f"{pack['oracle']} {pack['fixture']} {name}: the sized values hold {held[0]:g}, an in-band "
                                "marker of reference format 1")
    return problems, read


RANGES = "harness/value_ranges.tsv"
RANGES_PIN = 238          # its lines: a measure whose range is gone is held to none, and nothing else would say so
PROVEN = "runner/catalog/bounds_proven.tsv"
PROVEN_PIN = 20           # its rows: a bound whose theorem is gone is "not judged" in place of "bounded"


def load_ranges(path: Path) -> dict[str, tuple]:
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from runner import ranges
    return ranges.load(path)


def declared_differs(ospec: dict, fixture: str, meta: dict) -> bool:
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from runner import declared
    tags = set(meta.get("tags", [])) | {"directed" if meta.get("directed") else "undirected"}
    return fixture in (ospec.get("differs_on") or []) or bool(tags & declared.difference_tags(ospec, fixture))


def graph_size(root: Path, fixture: str, meta: dict) -> dict | None:
    """The size a range's ends may name (runner/ranges.py), None where the fixture's edges are not at hand."""
    from runner import ranges as ranges_mod
    for sub in ("fixtures", "fixtures-extra"):
        p = root / "harness" / sub / fixture / "edges.csv"
        if p.exists():
            return ranges_mod.size_of(int(meta["n"]), ranges_mod.file_weights(p))
    return None


def pinned_lines(ranges: dict, proven: dict | None = None) -> list[str]:
    """What is gone from the list of ranges, and from that of the bounds a theorem proves (None: as the tree has it)."""
    if proven is None:
        from runner import verify
        proven = verify.load_bounds_proven()
    return [f"{path}: {n} lines, {name} = {pin}: " + (gone if n < pin else "raise the pin to it") for path, n, name, pin, gone in (
        (RANGES, len(ranges), "RANGES_PIN", RANGES_PIN, "a range that is gone holds nobody"),
        (PROVEN, len(proven), "PROVEN_PIN", PROVEN_PIN, "a bound that is gone is not judged any more")) if n != pin]


def range_problems(root: Path, entries: dict, metas: dict[str, dict], ranges: dict) -> list[str]:
    """Reference numbers outside the range of their measure, on the planned rows of the small corpus."""
    import math
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from runner import cells
    from runner import ranges as ranges_mod
    problems, sizes = [], {}
    for k, (lo, hi, why) in sorted(ranges.items()):
        spec = entries.get(k)
        if not spec:
            problems.append(f"{RANGES}: no measure {k} in the manifest; remove the line")
            continue
        for oracle, ospec in (spec.get("oracles") or {}).items():
            o, name = oracle.split("/", 1) if "/" in oracle else (oracle, k)
            for fixture, meta in metas.items():
                path = root / "harness" / "golden" / o / fixture / f"{name}.csv"
                if (not planned(spec, ospec or {}, fixture, meta) or not path.exists()
                        or declared_differs(ospec or {}, fixture, meta)):
                    continue
                rows = cells.parse_text(path.read_text(), cells.FORMAT)
                nums = [x for v in rows for x in (v if isinstance(v, tuple) else (v,))
                        if isinstance(x, (int, float)) and not math.isnan(x)]
                if fixture not in sizes:
                    sizes[fixture] = graph_size(root, fixture, meta)
                bad = ranges_mod.outside((lo, hi), nums, sizes[fixture])
                if bad:
                    problems.append(f"harness/golden/{o}/{fixture}/{name}.csv: {len(bad)} of {len(nums)} values "
                                    f"outside [{lo:g}, {hi:g}] (e.g. {bad[0]!r}), the range of {k} ({why}): "
                                    f"decline the input in the manifest, or correct the script")
    return problems


ROUNDING = 1e-14        # a number up to it is taken for a 0 that a sum of doubles left


def finite_numbers(path: Path) -> list[float]:
    from runner import cells
    return [abs(x) for v in cells.parse_text(path.read_text(), cells.FORMAT) for x in (v if isinstance(v, tuple) else (v,))
            if isinstance(x, (int, float)) and math.isfinite(x)]


def beneath_problems(root: Path, entries: dict, metas: dict[str, dict], estimates=frozenset()) -> list[str]:
    """Reference outputs of the small corpus that lie beneath the absolute tolerance they are judged with. `estimates`:
    the entries with room for a candidate's draws (runner/catalog/sampling.toml), whose tolerance is not one of digits."""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    problems = []
    for k, spec in sorted(entries.items()):
        if not isinstance(spec, dict) or spec.get("compare", "values") not in ("values", "sorted") or k in estimates:
            continue
        for oracle, ospec in (spec.get("oracles") or {}).items():
            own, room = ((x.get("tolerance") or {}).get("abs", 0) for x in (ospec or {}, spec))
            if float(own) >= 1e-6 and float(own) > float(room):     # judged as coarse, which counts for no value (runner/verify.py)
                continue
            room = float(own if (ospec or {}).get("tolerance") else room)
            if "/" in oracle or room <= ROUNDING:
                continue
            for fixture, meta in metas.items():
                path = root / "harness" / "golden" / oracle / fixture / f"{k}.csv"
                if not path.exists() or not planned(spec, ospec or {}, fixture, meta):
                    continue
                top = max(finite_numbers(path), default=0)
                if spec.get("scaled"):      # the bound follows the values, so 0 passes for none of them
                    continue
                others = [root / "harness" / "golden" / o / fixture / f"{k}.csv" for o in spec["oracles"] if o != oracle]
                bound = room <= 10 * top and any(p.exists() and max(finite_numbers(p), default=1) == 0 for p in others)
                if ROUNDING < top <= room and not bound:
                    problems.append(f"harness/golden/{oracle}/{fixture}/{k}.csv: no number above {top:.2g}, and the absolute "
                                    f"tolerance is {room:g}: 0 would pass; give the entry a relative tolerance or the bound "
                                    f"of the calculation")
    return problems


def _live():
    sys.path.insert(0, str(ROOT / "scripts"))
    import oracle_jobs
    fx = {d.name for sub in ("fixtures", "fixtures-extra") for d in (ROOT / "harness" / sub).glob("*")
          if (d / "meta.json").exists()}
    return oracle_jobs, oracle_jobs.entries(), fx


CARRIED = "harness/sizes/carried.tsv"
BARE = "harness/sizes/bare_declines.tsv"
BARE_PIN = 0            # lines of BARE: lowered as packs are computed again, never raised


def sized_problems(root: Path, carried: dict[tuple[str, str, str], str],
                   entries: dict | None = None, bare: dict | None = None) -> tuple[list[str], dict[str, int]]:
    """(problems, counts) of the sized packs: pairs without a reason, values kept and not listed, stale lines.
    `bare`: the listed pairs whose pack gives no reason, written before the manifest declared the pair undefined
    for the tool on the network by name (undefined_on of `entries`); a declaration alone excuses no pair, since a
    script that stopped for another reason would leave the same silence."""
    import gzip
    import json
    sys.path.insert(0, str(ROOT / "harness" / "sizes"))
    import sized
    bad, seen, bare = [], set(), bare or {}
    met = set()
    count = {"values": 0, "size": 0, "tool": 0, "plan": 0, "script": 0}
    for p in sorted((root / "harness" / "golden-sized").glob("*/*.json.gz")):
        pack = json.loads(gzip.decompress(p.read_bytes()))
        where = f"{pack['oracle']} {pack['fixture']}"
        count["values"] += len(pack["entries"])
        for key, why in sorted(pack["skipped"].items()):
            state = sized.skip_state(why)
            block = ((entries or {}).get(key) or {}).get("oracles", {}).get(pack["oracle"]) or {}
            at = (pack["oracle"], pack["fixture"], key)
            if why == sized.BARE and at in bare and pack["fixture"] in (block.get("undefined_on") or []):
                met.add(at)
                state = "plan"
            count[state] += 1
            if state == "plan":
                continue
            if state == "script" or why.startswith("tool error"):
                bad.append(f"{where} {key}: no value: {why}")
            elif why in ("declined", sized.BARE) or not why.partition(":")[2].strip() and state == "tool":
                bad.append(f"{where} {key}: no value and no reason ({why})")
        for key, why in sorted((pack.get("carried") or {}).items()):
            at = (pack["oracle"], pack["fixture"], key)
            seen.add(at)
            if at not in carried:
                bad.append(f"{where} {key}: {why}; not listed in {CARRIED}")
    bad += [f"{' '.join(at)}: listed in {CARRIED} and computed by the last update: delete the line"
            for at in sorted(set(carried) - seen)]
    bad += [f"{' '.join(at)}: listed in {BARE}, and the pack gives a reason or a value by now, or the manifest no "
            "longer names the network: delete the line and lower BARE_PIN" for at in sorted(set(bare) - met)]
    return bad, count


def load_carried(path: Path) -> dict[tuple[str, str, str], str]:
    rows = [x.split("\t") for x in path.read_text().splitlines() if x.strip() and not x.startswith("#")][1:]
    for r in rows:
        if len(r) != 4 or not r[3].strip():
            raise SystemExit(f"{path}: a line is oracle, fixture, measure, reason: {r}")
    return {(r[0], r[1], r[2]): r[3] for r in rows}


def main(argv: list[str]) -> int:
    cmd = argv[0] if argv else ""
    oj, entries, fixtures = _live()
    if not entries:
        print("no manifest entries (PyYAML missing?)", file=sys.stderr)
        return 2
    if cmd == "list":
        print("# Committed reference outputs that no manifest row reads (scripts/golden_audit.py).")
        print("# Not reviewed by the owner: delete the file and its line, or fix the manifest.")
        print(HEADER)
        for p, k, r in orphans(ROOT, entries, fixtures):
            print(f"{p}\t{k}\t{r}")
        return 0
    if cmd == "orphans":
        bad = check(ROOT, entries, fixtures, load_allow(ROOT / ALLOW))
        for b in bad:
            print(b)
        print(f"{len(load_allow(ROOT / ALLOW))} allowed orphans, {len(bad)} problems")
        return 1 if bad else 0
    if cmd == "beside":
        text = beside_text(beside(ROOT, entries, small_metas(ROOT)))
        if argv[1:2] == ["--write"]:
            (ROOT / BESIDE).write_text(text)
            return 0
        have = (ROOT / BESIDE).read_text() if (ROOT / BESIDE).exists() else ""
        want, got = set(text.splitlines()), set(have.splitlines())
        for line in sorted(want - got):
            print(f"not in {BESIDE}: {line}")
        for line in sorted(got - want):
            print(f"in {BESIDE} and no longer so: {line}")
        print(f"{len(text.splitlines()) - BESIDE_HEAD.count(chr(10)) - 2} committed files where the manifest holds no value, "
              f"{len(want ^ got)} problems")
        return 1 if want != got else 0
    if cmd == "missing":
        allow = load_missing(ROOT / MISSING)
        bad = check_missing(ROOT, entries, small_metas(ROOT), allow)
        for b in bad:
            print(b)
        print(f"{len(allow)} listed planned rows without a reference output, {len(bad)} problems")
        return 1 if bad else 0
    if cmd == "constant":
        if argv[1:2] == ["--list"]:
            print(CONSTANT_HEADER)
            for k, (v, n) in constant(ROOT).items():
                print(f"{k}\t{v[:40]}\t?\tnot reviewed: the same on all {n} reference outputs")
            return 0
        allow = load_constant(ROOT / CONSTANT)
        objects = {k for k, e in entries.items() if isinstance(e, dict) and e.get("object")}
        bad = check_constant(ROOT, allow, objects, entries)
        metas = small_metas(ROOT)
        bad += unanswered_problems(entries, metas, (ROOT / UNANSWERED).read_text(), unanswered(ROOT, entries, metas))
        for b in bad:
            print(b)
        by = {o: sum(1 for x, _w in allow.values() if x == o) for o in OUTCOMES}
        print(f"{len(allow)} listed measures with a constant reference ({by['b']} checked by the runner on "
              f"the candidate's object, {by['c'] + by['open']} classed match_constant: {by['c']} c, "
              f"{by['open']} open; {by['input_independent']} input_independent, value-checked), "
              f"{len(bad)} problems")
        return 1 if bad else 0
    if cmd == "nonnumbers":
        inband = load_inband(ROOT / INBAND)
        big, read = sized_nonnumbers(ROOT, entries)
        bad = nonnumber_problems(ROOT, entries, inband) + big
        for b in bad:
            print(b)
        print(f"{len(inband)} listed in-band markers not migrated, {read} sized values read, {len(bad)} problems")
        return 1 if bad else 0
    if cmd == "ranges":
        ranges = load_ranges(ROOT / RANGES)
        metas = small_metas(ROOT)
        bad = pinned_lines(ranges) + range_problems(ROOT, entries, metas, ranges)
        from runner import estimates, verify
        bad += beneath_problems(ROOT, entries, metas, {*estimates.load(), *(e for e, _o in (*estimates.load_rounded(), *verify.load_promised()))})
        for b in bad:
            print(b)
        print(f"{len(ranges)} measures with a stated range, {len(bad)} problems")
        return 1 if bad else 0
    if cmd == "sized":
        carried = load_carried(ROOT / CARRIED)
        bare = load_carried(ROOT / BARE)
        bad, n = sized_problems(ROOT, carried, entries, bare)
        if len(bare) != BARE_PIN:
            bad.append(f"{BARE}: {len(bare)} lines, BARE_PIN = {BARE_PIN}: " +
                       ("the list may only shrink" if len(bare) > BARE_PIN else "lower the pin to it"))
        for b in bad[:60]:
            print(b)
        print(f"{n['values']} sized values; without one: {n['tool']} declined or refused with a reason, {n['size']} past "
              f"the time or memory limit, {n['plan']} not planned; {len(carried)} listed values kept without "
              f"recomputation, {len(bare)} declines the manifest alone explains, {len(bad)} problems")
        return 1 if bad else 0
    if cmd == "unwritten":
        sys.path.insert(0, str(ROOT / "scripts"))
        import json
        import reproduce
        files = argv[1:]
        if files[:1] == ["--groups"]:
            asked = json.loads(files[1] or "[]") or list(oj.jobs())
            # the names are hosted jobs (or groups): a full run is one whose jobs run every script of the
            # small corpus on every fixture (oracle_jobs.uncovered), however the run was cut
            out = oj.uncovered(asked)
            if out:
                print(f"not a full run (left out: {', '.join(out)}): reference outputs no script wrote "
                      "are not audited")
                return 0
            files = files[2:]
        areas = oj.entry_areas()
        due: set[str] = set()
        if files[:1] == ["--reports"]:
            import value_trail
            scripts, across, known = value_trail.script_areas(ROOT), value_trail.across_areas(ROOT, oj.entries()), {}

            def owners(path: str) -> list[str]:
                oracle, _fixture, key = oj.parse_path(path)
                who = (oracle, key)
                if who not in known:
                    known[who] = value_trail.scripts_of(*who, scripts, areas, across)
                return known[who]
            due, unsure = still_due(value_trail.read_listing(ROOT), owners, left_out(Path(files[1])), run_jobs(ROOT))
            if unsure:
                print(f"{len(unsure)} files have two scripts, of which one ran and one was left out: not told apart")
            files = files[2:]
        written = {x.strip() for f in files for x in Path(f).read_text().splitlines() if x.strip()}

        def excused(path: str) -> str:
            where = oj.parse_path(path)
            if not where:
                return "not a reference output"
            oracle, fixture, key = where
            if (oracle, areas.get(key)) in reproduce.KEPT_WITH_CANDIDATES:
                return "kept with the candidates"
            if path in due:
                return "its script did not run, as its inputs are unchanged, and wrote it when it last ran"
            rel = path.removeprefix("harness/")
            if any(rel.startswith(p) for p in reproduce.DECLINED):
                return "declined on purpose"
            return "the manifest does not ask for it" if reproduce.manifest_drop(
                "small", oracle, fixture, key) else ""
        bad = unwritten(ROOT, entries, fixtures, written, excused)
        for p in bad:
            print(f"{p}: read by a manifest row, written by no script of the run")
        print(f"{len(written)} files written, {len(bad)} reference outputs not written")
        return 1 if bad else 0
    print(__doc__.strip(), file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
