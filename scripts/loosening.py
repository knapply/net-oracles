#!/usr/bin/env python3
"""Every loosening of a rule is visible and has a reason: this compares the tree with its base (the
merge base with main; on main, the commit before) and lists whatever lets more pass than before.

    python3 scripts/loosening.py check [--base REF]    # every push (checks.yml): red without a reason
    python3 scripts/loosening.py list  [--base REF]    # every loosening, listed or not
    python3 scripts/loosening.py write [--base REF]    # bring the ledger up to date
    python3 scripts/loosening.py keys                  # each key: which way is looser, and what its absence means

The ledger is ledgers/loosened.toml. Its `items` are generated here (what: from -> to). `from` says how the
reason of a group came about, and `check` holds each kind to what it says:

- "item": `why` was written for these items. It has at least MIN_WORDS words and is not a commit's message;
- "beside": the reason stands beside the rule itself, in the manifest, the key or the row, and was written or
  changed together with the rule. No `why` here: `check` reads the text there and refuses one that is missing,
  shorter than MIN_BESIDE words or as old as the base;
- "commit": `why` is the message of the commit in `commits`, word for word, which `check` compares. `write` drafts
  these. A message speaks of a whole commit, so read whether it says anything about the item, and write the
  reason for the item where it does not.

A group of the base stays as it is, also where its `lets_pass` was wrong: a `[[corrected]]` table at the end of the ledger names the
item, what was `said`, the right `lets_pass` and why.

`check` also fails when a loosening is in no group added since the base, when an item is no loosening against the
base (say what the tree does, not what it once did), and when a line of the base's ledger is gone. A line excuses
one change once: loosening the same thing again needs a new line. Tightening needs none.

What counts (each has its planted mistakes in scripts/tests/test_loosening.py and scripts/mistakes.py):

- the manifest and the known keys, key by key (KEYS): which way lets more pass, and what it means that the key is not
  there. A key whose absence is the loosest it can say (`other_side`, `within`) loosens when it goes; one whose absence
  hands the question on (`precision` to the side's tolerance, that to the entry's) is compared with what then holds;
- the manifest: an oracle, an entry or an `expect` that is gone; a form added to an `expect`; other `params`, so
  another quantity; any change of the comparison, the object check, a waiver or a size limit;
- the known keys (fuzz/known/*.toml): a key added, a bound that grew, any other change of its scope;
- the ranges of values, wider or gone; known answers, gone, with a wider tolerance or with another answer;
- what a tool is said to deliver (agreement/delivers.tsv), nearer to a value of its own than before;
- a finding (data/findings.json) that is gone and not among the withdrawn ones, which say why;
- the cases of the fuzz and the networks of the corpus, gone or changed;
- the pins (every *pin.toml and pins.toml but the ones that name a reference pack), raised;
- a file of pins, of code, of locks or of a workflow, gone;
- the lists of exceptions (LISTS), a line added; agreement/*.toml, an exemption added or a statement
  that two tools share their code gone;
- the constants of the judges, the checks and the generators: any new value, up or down, because the
  code does not say which way is looser; defaults of parameters that are not whole numbers too;
- plants, mutations and the benches' planted subjects, gone or (plants) with another expected outcome;
- the code that decides a verdict or an answer, function by function (scripts/judging.py says which): any other digest,
  and a function that is gone. The line of the ledger is written for it (from = "item") and says in `lets_pass` what the
  change lets through: "more", "fewer" or "the same" (JUDGED). No message of a commit stands for that;
- tests, gone, renamed out of discovery, or skipped; the version of a package in a lock, any change;
- the workflows: a path, a schedule, a command gone or changed, another condition on a job or step.

No loosening, by rule, though something is gone or new (each rule planted with a case it must not excuse):
an install without hashes; a test under another name, its body and its marks the same (`renamed`); a command that
now runs on a wider condition, or in checks.yml on every push (`still_run`); a token for "no value" where a number
of ours had stood for it (`out_of_band`, `told_apart`); the exception to a demand that the base did not make (`new_demand`); an
entry while another has its values and its tools (`held_elsewhere`); a digest where the graph itself is now the
reference (`bench_stricter`); a lock with more lines or longer hashes.

A file, an entry or a module that the base does not have is a first statement and no loosening. A file of the
places that judge (WATCHED) has a reader, or stands in UNREAD with the check that holds it instead.
"""
from __future__ import annotations

import argparse
import ast
import csv
import hashlib
import json
import os
import re
import subprocess
import sys
import tomllib
from collections import defaultdict
from fnmatch import fnmatch
from pathlib import Path
from typing import NamedTuple

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import judging  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
LEDGER = "ledgers/loosened.toml"
FIRST_AT = "harness/loosened.toml"        # where it stood before 27 December 2026: a base may hold it there
MIN_WORDS = 12
MIN_BESIDE = 5          # words of a reason beside its rule, where the rule says the rest: "one-mode network (no node types)"
SENTENCES = 80          # words of a commit message taken as the draft of a reason
NAMES_SHOWN = 6         # of a set that grew; the rest is counted and held by a digest
LOADER = getattr(yaml, "CSafeLoader", yaml.SafeLoader)

# file: how many leading columns name a row. Each lists exceptions, so a new row lets something pass.
LISTS = {
    "harness/constant_references.tsv": 1, "harness/declared_unchecked.tsv": 3, "harness/golden_missing.tsv": 3,
    "harness/golden_orphans.tsv": 1, "harness/inband_markers.tsv": 3, "harness/one_sided_open.tsv": 2,
    "harness/one_source.tsv": 2, "harness/tolerance_unbounded.tsv": 2, "harness/version_stale.tsv": 1, "harness/provenance/unmade.tsv": 1,
    "harness/platforms/reasons.tsv": 3, "harness/platforms/differences.tsv": 5,
    "harness/sizes/bare_declines.tsv": 3, "harness/sizes/carried.tsv": 3,
    "agreement/corroboration_raise.tsv": 3, "agreement/corroboration_lost.tsv": 3,
    "fuzz/nightly.tsv": 1, "fuzz/known/loose.tsv": 4,
    "fuzz/known/open_pairs.tsv": 5,         # the number of nodes from which a pair may pass is part of the name
    "fuzz/known/silent.tsv": 4, "fuzz/known/stops.tsv": 4, "fuzz/known/toothless.tsv": 3,
    "fuzz/known/undeclared_in_manifest.tsv": 3, "runner/anchor_accepted.tsv": 2,
    "runner/catalog/bounds_proven.tsv": 2, "runner/catalog/last_place.tsv": 4, "runner/catalog/not_computed.tsv": 3,
    "runner/catalog/rare_failures.tsv": 7,      # with the counts: a higher rate is another line
    "runner/catalog/search_spread.tsv": 7,      # with the numbers: a worse draw is another line, and a wider bound
    "harness/platforms/stopped.tsv": 4,
    "runner/catalog/draw_spread.tsv": 11,       # with the numbers: a wider spread is another line, and more room
    "runner/catalog/outside_domain.tsv": 3, "runner/garbage.tsv": 3, "runner/unanswerable.tsv": 2, "scripts/tests/skipped.tsv": 2,
    # what the row says decides too (the kind, the class, the words), so it is part of the name
    "harness/tool_arithmetic.tsv": 4, "harness/zero_division.tsv": 3, "harness/trivial_references.tsv": 3,
    "harness/simple_answers.tsv": 4,
    "ledgers/unsaid.tsv": 3, "ledgers/printed_calls.tsv": 1, "harness/left_out.tsv": 5, "harness/scaled.tsv": 2,
    "harness/unanswered_references.tsv": 3, "harness/definitions_waiting.tsv": 3,
    "data/sweeps/no_sweep.tsv": 2, "fuzz/same_values.tsv": 3,
}
# what a tool's side is, from what our script made to what is the tool's own: the later, the more it counts as a source
DELIVERS = {"input": 0, "steps": 0, "object": 1, "value": 2}
# lists of names inside a .toml file: {file: {where: whether a name more (grows) or less (shrinks) lets more pass}}
SETS = {"harness/labels.toml": {"names": "shrinks", "beside": "shrinks", "numbers": "grows"},
        "runner/catalog/relabel.toml": {"object.edge_group_checks": "shrinks",
                                        "object.excluded_checks": "grows", "rules.excluded_params": "grows",
                                        "rules.excluded_tags": "grows", "rules.excluded_entries": "grows"}}
SIZES = {"harness/platforms/differences.tsv": (5, 6), "harness/sizes/declined_ceiling.tsv": (1,)}   # columns that bound
PACK_PINS = ("agreement/pin.toml", "examples/*/pin.toml")       # name a reference pack; they bound nothing
CODE = ("runner/*.py", "runner/adapters/*.py", "scripts/*.py", "fuzz/*.py", "bench/*.py", "harness/*.py", "harness/sizes/*.py", "harness/tools/*.py")
NO_BOUND = re.compile(r"SCHEMA|VERSION|SEED")                   # constants that name something
# lists whose elements prove an alarm: {file: {name: whether the element's content counts}}
PROOFS = {"runner/selftest.py": {"PLANTS": False, "VERIFY": True, "BENCH": True, "TOLP": True},
          "runner/replay.py": {"FAULTS": False}, "scripts/mutation_campaign.py": {"MUTATIONS": False}}
SUITES = re.compile(r"^(scripts|runner|fuzz|bench|harness/sizes/catalogue)/tests/test_[^/]*\.py$")
PY_LOCK = re.compile(r"^(harness/oracles/envs/[^/]+\.txt|harness/tools/locks/(main|build|r)\.txt|(runner|packs|bench)/requirements\.txt)$")
OTHER_LOCK = re.compile(r"^harness/tools/locks/")
# where the manifest says why: the reason of a rule is the text of its own field, not any text beside it
REASON_OF = {"undefined_when": "undefined_reason", "undefined_on": "undefined_reason", "only_on": "undefined_reason",
             "differs_when": "reason", "differs_on": "reason", "expect": "reason", "size_limit": "size_reason",
             "rerun": "rerun_reason"}
# an install that takes whatever bytes it is served proves nothing: leaving it out, or asking for hashes, lets nothing more pass
UNHASHED = re.compile(r"\bpip install\b(?!.*--require-hashes)")
SCOPES = ("differs_when", "differs_on", "undefined_when", "undefined_on")


class Key(NamedTuple):
    looser: str         # greater, more names, fewer names, any change; prose: it decides nothing
    absent: str         # what it says that the key is not there: strictest, loosest, inherits (what then holds), change
    says: str


# Every key of a manifest entry ("entry"), of its oracle blocks ("oracle") and of a known key of the fuzz ("known"). A key
# that is not here is an item with any change; scripts/tests/test_loosening.py holds the table to the keys that exist
# (harness/check_manifest.py ENTRY_KEYS and ORACLE_KEYS, fuzz/triage.py) and takes each away in turn.
KEYS = {
    ("entry", "tolerance"): Key("greater", "strictest", "no room: equal values"),
    ("entry", "other_side"): Key("greater", "loosest", "a one-sided row has no limit on its open side"),
    ("entry", "non_numbers"): Key("more names", "strictest", "a reference holds numbers only"),
    ("entry", "oracles"): Key("fewer names", "loosest", "nothing to compare with"),
    ("entry", "params"): Key("any change", "change", "the function's defaults: another quantity"),
    ("entry", "applies_to"): Key("any change", "change", "any network: others are asked"),
    ("entry", "requires_weights"): Key("any change", "change", "networks without weights are asked too"),
    ("entry", "compare"): Key("any change", "change", "value by value"),
    ("entry", "object"): Key("any change", "change", "the answer itself is compared, no check of its properties"),
    ("entry", "conditioned"): Key("any change", "change", "no room for the rounding of an ill-conditioned network"),
    ("entry", "scaled"): Key("any change", "change", "the absolute part of the bound has one size, whatever the weights"),
    ("entry", "between_components"): Key("any change", "change", "no room at the scale of the matrix"),
    ("entry", "uniqueness"): Key("any change", "change", "one answer is right"),
    ("entry", "randomized"): Key("any change", "change", "no seeds, no laws"),
    ("entry", "most"): Key("any change", "change", "a mean above a side's window is wrong, whatever the optimum"),
    ("entry", "note"): Key("prose", "-", ""),
    ("oracle", "tolerance"): Key("greater", "inherits", "the entry's tolerance"),
    ("oracle", "precision"): Key("greater", "inherits", "the side's tolerance, which has room for draws"),
    ("oracle", "other_side"): Key("greater", "inherits", "the entry's; without one there, no limit on the open side"),
    ("oracle", "rerun"): Key("greater", "strictest", "a rerun gives the value again to 1e-9"),
    ("oracle", "undefined_when"): Key("more names", "strictest", "the side has a value on every network"),
    ("oracle", "undefined_on"): Key("more names", "strictest", "the side has a value on every network"),
    ("oracle", "differs_when"): Key("more names", "strictest", "the side agrees on every network"),
    ("oracle", "differs_on"): Key("more names", "strictest", "the side agrees on every network"),
    ("oracle", "pending_on"): Key("more names", "strictest", "the side agrees on every network"),
    ("oracle", "only_on"): Key("fewer names", "strictest", "the side answers on every network"),
    ("oracle", "held_on"): Key("fewer names", "loosest", "the tags of differs_when excuse every network that has them"),
    ("oracle", "expect"): Key("more names", "loosest", "beside a declared difference: nothing says what the side gives"),
    ("oracle", "witness"): Key("fewer names", "loosest", "no network shows the declared difference"),
    ("oracle", "exact_on"): Key("fewer names", "loosest", "the value counts as the tool's own"),
    ("oracle", "compare"): Key("any change", "change", "as the entry says"),
    ("oracle", "size_limit"): Key("any change", "change", "asked at every size"),
    ("oracle", "partial"): Key("any change", "change", "every value is compared"),
    ("oracle", "sampled"): Key("any change", "change", "a rerun gives the value again to 1e-9"),
    ("oracle", "seed_sample"): Key("any change", "change", "the means are judged by the window alone"),
    ("oracle", "own_law"): Key("any change", "change", "the law is the others'"),
    ("oracle", "random_graphs"): Key("any change", "change", "beside only_on: no random network is asked"),
    ("oracle", "lines"): Key("any change", "change", "the whole output is compared"),
    ("oracle", "convention"): Key("any change", "change", "the entry's own"),
    ("oracle", "pair"): Key("any change", "change", "two vectors of one call are one answer"),
    ("oracle", "power_tol"): Key("any change", "change", "a dense solver's rounding"),
    ("oracle", "power_step"): Key("any change", "change", "a dense solver's rounding"),
    ("oracle", "distance_offset"): Key("any change", "change", "distances without the rounding of an offset"),
    ("oracle", "tool_version"): Key("any change", "change", "the version of the lock"),
    **{("oracle", k): Key("prose", "-", "") for k in ("call", "reason", "note", "undefined_reason", "size_reason", "rerun_reason",
                                                      "pending_reason", "everywhere")},     # why undefined_when covers all networks
    ("known", "within"): Key("greater", "loosest", "a difference of any size is explained"),
    ("known", "alone"): Key("more names", "strictest", "a pair that no third side decides stays open"),
    ("known", "unjudged"): Key("more names", "strictest", "a pair on a network that leaves no bound is unknown"),
    ("known", "outside"): Key("any change", "change", "the tool's value lies in the measure's range"),
    ("known", "class"): Key("any change", "change", "refused by fuzz/triage.py"),
    **{("known", k): Key("any change", "loosest", w) for k, w in (
        ("when", "every network"), ("cause", "no rule is asked"), ("against", "every other side"),
        ("gives", "whatever the tool gives"), ("other", "whatever the other side gives"),
        ("same_as", "no other value of the tool is asked"), ("reading", "the difference is measured from the other side"))},
    **{("known", k): Key("prose", "-", "names the key: another one is a new key") for k in ("entry", "tool", "group")},
    ("known", "what"): Key("prose", "-", ""),
}
PROSE = tuple(k for (at, k), v in KEYS.items() if at == "oracle" and v.looser == "prose")
JUDGED = ("more", "fewer", "the same")          # what a change of judging code lets pass, compared with before
CODE_IS = ": does "                             # in the name of a fact about judging code
# places whose files say what passes: each has a reader or a line here
WATCHED = ("agreement/", "answers/", "fuzz/", "harness/", "ledgers/", "runner/")
UNREAD = {
    LEDGER: "the ledger itself: a line of the base that is gone or changed fails", judging.RECORD: "read as the base's side of `judged`",
    "*.md": "prose", "answers/TEMPLATE.toml": "a form to copy",
    "harness/golden/*": "scripts/provenance.py and golden_audit.py hold every reference to a run",
    "harness/golden-sized/*": "as harness/golden", "harness/provenance/*": "scripts/provenance.py check",
    "harness/fixture_edges.R": "writes the networks, whose digests agreement/pin.toml holds",
    "harness/fixtures-extra/*": "inputs of unit tests", "harness/declared_unshown.tsv": "scripts/excuses.py makes it anew and compares",
    "harness/inseparable_witnesses.tsv": "scripts/separation.py check: one network for each open pair of inseparable.toml, and its numbers must differ",
    "harness/platforms/summary.tsv": "scripts/platforms.py makes it anew",
    "harness/solvers.tsv": "scripts/tests/test_scaled_weights.py: each script that calls a solver has a line, and the answers follow the weights", "harness/sizes/*": "digests and sources of the large networks: "
    "scripts/refpack.py and harness/sizes/selftest.py", "harness/tools/*": "installs what the locks name",
    "fuzz/known/teeth.json": "scripts/key_teeth.py makes it anew and compares", "runner/tests/*": "data of the tests",
    "harness/statements/*": "the question in words; scripts/statements.py check holds it to the manifest, which says what passes",
    "harness/golden_beside.tsv": "scripts/golden_audit.py beside makes it anew and compares",
    "runner/asset_files.txt": "scripts/tests/test_runner_asset.py: it names every file outside runner/ that the runner opens",
    "*/__init__.py": "empty",
}
COMMAND = re.compile(r"(?:^|[\s(&|;])(?:python3?|Rscript|bash|test|grep -[a-zA-Z]*q[a-zA-Z]*|exit) ")


class Fact(NamedTuple):
    rule: str           # most, cap, least, grows, gains, shrinks, loses, only, expect, lock, change, held (see `loosenings`)
    value: object
    parent: str = ""    # what must exist on the other side for a missing fact to mean something
    why: str = ""       # the reason written beside it, a draft for the ledger


def text_of(x) -> str:
    s = x if isinstance(x, str) else json.dumps(x, sort_keys=True, ensure_ascii=False, default=str)
    s = " ".join(s.split())
    return s if len(s) <= 90 else f"{s[:70]}... ({hashlib.sha256(s.encode()).hexdigest()[:10]})"


def names(xs) -> str:
    xs = sorted(map(str, xs))
    if len(xs) <= NAMES_SHOWN:
        return ", ".join(text_of(x) for x in xs)
    digest = hashlib.sha256("\n".join(xs).encode()).hexdigest()[:10]
    return ", ".join(text_of(x) for x in xs[:NAMES_SHOWN]) + f" and {len(xs) - NAMES_SHOWN} more ({digest})"


def number(x) -> float | None:
    if isinstance(x, bool):
        return None
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def leaves(x, at=""):
    """(path, value) of every scalar of nested mappings and lists."""
    if isinstance(x, dict):
        for k, v in x.items():
            yield from leaves(v, f"{at}.{k}" if at else str(k))
    elif isinstance(x, (list, tuple)) and any(isinstance(v, (dict, list, tuple)) for v in x):
        for i, v in enumerate(x):
            yield from leaves(v, f"{at}[{i}]")
    else:
        yield at, x


def rows(text: str) -> list[list[str]]:
    out = [r for r in csv.reader((ln for ln in text.splitlines() if ln.strip() and not ln.startswith("#")), delimiter="\t",
                                 quoting=csv.QUOTE_NONE)]
    return out


# ------------------------------------------------------------------ one reader per kind of file

def room(x) -> dict[str, float | None]:
    """{abs, rel} of a block that gives room: 0 for the one it does not name, None for both where there is no block."""
    return {k: None if x is None else x.get(k, 0) for k in ("abs", "rel")}


def manifest(path: str, text: str) -> dict[str, Fact]:
    out = {}
    d = yaml.load(text, Loader=LOADER) or {}
    out["the manifest: entries"] = Fact("loses", set(d))
    for e, v in d.items():
        p = f"entry {e}"
        for at, x in leaves(v.get("tolerance") or {}):
            out[f"{e}: tolerance {at}"] = Fact("most", x, p, v.get("note", ""))
        for at, x in room(v.get("other_side")).items():
            if x is not None:
                out[f"{e}: other_side {at}"] = Fact("cap", x, p, v.get("note", ""))
        for k in v:
            if KEYS.get(("entry", k), Key("any change", "", "")).looser == "any change":
                x = {a: b for a, b in v[k].items() if a not in ("lines", "proves")} if k == "object" else v[k]   # both are prose
                out[f"{e}: {k}"] = Fact("change", x, p)
        out[f"{e}: non_numbers"] = Fact("grows", set(map(str, v.get("non_numbers") or [])), p, v.get("note", ""))
        out[p] = Fact("shrinks", set(v.get("oracles") or {}), "the manifest: entries")
        for o, b in (v.get("oracles") or {}).items():
            b = b or {}
            q = f"oracle {e}/{o}"

            def why(k, b=b):
                return str(b.get(REASON_OF.get(k, "note")) or "")
            out[q] = Fact("grows", set(), p)
            for k in (*SCOPES, "pending_on"):
                out[f"{e}/{o}: {k}"] = Fact("grows", set(map(str, b.get(k) or [])), q, why(k))
            for k in ("witness", "exact_on"):
                out[f"{e}/{o}: {k}"] = Fact("shrinks", set(map(str, b.get(k) or [])), q, why(k))
            nowhere = {"any": {"directed", "undirected"}}.get(v.get("applies_to"), {v.get("applies_to")}) <= set(
                b.get("undefined_when") or [])          # no value on any network, which only_on then can only add to
            out[f"{e}/{o}: only_on"] = Fact("only", set(b["only_on"]) if "only_on" in b else set() if nowhere else None,
                                            q, why("only_on"))
            if b.get("differs_when"):       # without these tags every network is held
                out[f"{e}/{o}: tags"] = Fact("grows", set(), q)
                out[f"{e}/{o}: held_on"] = Fact("shrinks", set(b.get("held_on") or []), f"{e}/{o}: tags")
            forms = {text_of(f) for f in b.get("expect") or []}
            tested = "every value equal" if not any(b.get(k) for k in SCOPES[:2]) else "nothing"
            out[f"{e}/{o}: expect"] = Fact("expect", (forms, tested), q, why("expect"))
            mine, entry = room(b.get("tolerance")), room(v.get("tolerance") or {})
            holds = {at: entry[at] if x is None else x for at, x in mine.items()}
            for k, then in (("tolerance", entry), ("precision", holds), ("other_side", room(v.get("other_side")))):
                for at, x in room(b.get(k)).items():
                    out[f"{e}/{o}: {k} {at}"] = Fact("inherits", (x, then[at]), q, why(k))
            for at, y in leaves(b.get("rerun") or {}):
                out[f"{e}/{o}: rerun {at}"] = Fact("most", y, q, why("rerun"))
            for k, x in b.items():
                if KEYS.get(("oracle", k), Key("any change", "", "")).looser == "any change":
                    out[f"{e}/{o}: {k}"] = Fact("change", x, q, why(k))
    return out


def known_keys(path: str, text: str) -> dict[str, Fact]:
    out, seen = {}, defaultdict(int)
    ids = set()
    for r in tomllib.loads(text).get("key", []):
        kid = f"{r['entry']}/{r['tool']}/{r['group']}"
        seen[kid] += 1
        if seen[kid] > 1:
            kid += f" ({seen[kid]})"
        ids.add(kid)
        p = f"known key {kid}"
        out[p] = Fact("grows", {"known"}, "the known keys", r.get("what", ""))
        for k, x in r.items():
            if k in ("entry", "tool", "group", "what"):
                continue
            if k == "within":
                for at, y in leaves(x):
                    out[f"{p}: within {at}"] = Fact("cap", y, p, r.get("what", ""))
            elif k in ("alone", "unjudged"):
                out[f"{p}: {k}"] = Fact("grows", set(map(str, x if isinstance(x, list) else [x])), p, r.get("what", ""))
            else:           # against, when, cause, gives, other, same_as: each narrows what the key explains
                if isinstance(x, list):     # a NaN equals no NaN, and the key would differ from itself
                    x = ["nan" if y != y else y for y in x]
                out[f"{p}: {k}"] = Fact("change" if k in ("outside", "class") else "held", x, p, r.get("what", ""))
    out["the known keys"] = Fact("shrinks", set())
    return out


def ranges(path: str, text: str) -> dict[str, Fact]:
    out = {f"{path}": Fact("shrinks", {r[0] for r in rows(text)[1:]})}
    for m, lo, hi, *_ in rows(text)[1:]:
        for name, x, rule in (("low", lo, "least"), ("high", hi, "most")):
            out[f"range of {m}: {name}"] = Fact(rule, x, f"range {m}")
        out[f"range {m}"] = Fact("grows", set(), path)
    return out


def each(texts: list[str]) -> str:
    """The reasons of several rows as one; '' where one of them has none."""
    return "\n".join(texts) if all(len(t.split()) >= MIN_BESIDE for t in texts) else ""


def exceptions(path: str, text: str) -> dict[str, Fact]:
    n, table = LISTS.get(path, 1), rows(text)
    out, by, why = {path: Fact("shrinks", set())}, defaultdict(set), defaultdict(list)
    for r in table:
        by[" / ".join(r[:n])] = r
    if path in LISTS:
        head = " / ".join((text.splitlines() and table and table[0] or [""])[:n])
        for k, r in by.items():
            if k != head or n > len(r):
                g = f"{path}: rows of {r[0]}" if n > 1 else f"{path}: rows"
                why[g].append(r[-1] if len(r) > n else "")
                f = out.get(g, Fact("grows", set(), path))
                f.value.add(k)
                out[g] = f
        for g, texts in why.items():
            out[g] = out[g]._replace(why=each(texts))
    for c in SIZES.get(path, ()):
        for k, r in by.items():
            if len(r) > c and number(r[c]) is not None:
                out[f"{path}: {k}: {table[0][c]}"] = Fact("most", r[c], f"{path} row {k}")
                out[f"{path} row {k}"] = Fact("grows", set(), path)
    return out


def pins(path: str, text: str) -> dict[str, Fact]:
    return {path: Fact("shrinks", set())} | {f"{path}: {k}": Fact("cap", v, path) for k, v in leaves(tomllib.loads(text))
                                            if number(v) is not None}


def numbers(path: str, text: str) -> dict[str, Fact]:
    """The settings of a judge: any change of a number, a switch, a name or a list of names (of a bench: a number or a
    switch, since `bench_stricter` reads the rest)."""
    d = tomllib.loads(text) if path.endswith(".toml") else yaml.load(text, Loader=LOADER)
    d = {k: sorted(map(text_of, v)) if k == "variants" else v for k, v in d.items()}        # a list of rules, one by one
    return {path: Fact("shrinks", set())} | {f"{path}: {k}": Fact("change", v, path) for k, v in leaves(d)
                                            if k.rsplit(".", 1)[-1] not in ("why", "reason", "note", "what")
                                            and (not path.startswith("bench/") or number(v) is not None or isinstance(v, bool))}


def sets(path: str, text: str) -> dict[str, Fact]:
    out, d = {path: Fact("shrinks", set())}, tomllib.loads(text)
    for where, rule in SETS[path].items():
        x = d
        for k in where.split("."):
            x = x.get(k, {})
        got = {i for v in x.values() for i in v} if isinstance(x, dict) and rule == "shrinks" else set(x)
        out[f"{path}: {where}"] = Fact(rule, got, path)
    return out


def asked(path: str, text: str) -> dict[str, Fact]:
    """The measures asked again on a renamed network: one less lets more pass, and so does another kind."""
    return {path: Fact("shrinks", {" / ".join(r) for r in rows(text)[1:]})}


def delivers(path: str, text: str) -> dict[str, Fact]:
    out = {path: Fact("shrinks", set())}
    for r in rows(text)[1:]:
        out[f"{path}: {r[0]}/{r[1]}"] = Fact("rank", r[2], path, r[3] if len(r) > 3 else "")
    return out


def uniqueness(path: str, text: str) -> dict[str, Fact]:
    """What a network is said to be where no single answer is right: anything but unique lets more pass."""
    out = {path: Fact("shrinks", set())}
    for r in rows(text)[1:]:
        out[f"{path} row {r[0]}"] = Fact("grows", set(), path)
        f = out.setdefault(f"{path}: {r[0]}", Fact("grows", set(), f"{path} row {r[0]}"))
        f.value.update({r[2]} - {"unique"})
    return out


def graphs(path: str, text: str) -> dict[str, Fact]:
    return {path: Fact("shrinks", set())} | {f"{path}: {k}": Fact("held", v, path) for k, v in tomllib.loads(text).items()}


EXCUSED = ("unstable", "not_runnable", "not_unique", "open")            # why a case need not pass


def networks(path: str, text: str) -> dict[str, Fact]:
    """A directory with one network, or one case, in each directory: one that is gone, or another one under its name."""
    at, _, file = path.rpartition("/")
    out = {at: Fact("shrinks", {"the network"})}
    if not file.endswith(".json"):
        return out | {f"{at}: {file}": Fact("held", hashlib.sha256(text.encode()).hexdigest()[:12], at)}
    for k, v in json.loads(text).items():
        if k not in ("settled", "source", "licence", "versions", "class", "group"):       # prose, and names
            f = Fact("shrinks", set(v)) if k == "also" else Fact("change" if k in EXCUSED else "held", v)
            out[f"{at}: {k}"] = f._replace(parent=at)
    return out


# tables of agreement/*.toml and the catalog: whether a row is an exemption (grows) or a statement (shrinks)
TABLES = {"wrapper": "shrinks", "shared": "shrinks", "tool_area": "shrinks", "source": "shrinks"}


def tables(path: str, text: str) -> dict[str, Fact]:
    out = {path: Fact("shrinks", set())}
    for name, rs in tomllib.loads(text).items():
        if not isinstance(rs, list) or not rs or not isinstance(rs[0], dict):
            continue
        rule = TABLES.get(name, "grows")
        got, why = set(), []
        for r in rs:
            why.append(" ".join(str(r[k]) for k in ("why", "reason", "what") if r.get(k)))
            plain = {k: v for k, v in r.items() if k not in ("why", "reason", "what", "corroborated_by", "settled_by", "entries")}
            es = r.get("entries", ["-"])
            for e in es if isinstance(es, list) else [es]:
                got.add(" ".join([*(f"{k}={text_of(v)}" for k, v in sorted(plain.items())), *([e] if e != "-" else [])]))
        out[f"{path}: [[{name}]]"] = Fact(rule, got, path, each(why))
    return out


def answers(path: str, text: str) -> dict[str, Fact]:
    """Known answers: answers/families/*.toml and the runner's catalog."""
    d = tomllib.loads(text)
    out, seen = {path: Fact("shrinks", set())}, defaultdict(int)
    for r in d.get("case", d.get("known", [])):
        k = f"{r['entry']} on {r['graph']}" + (f" {text_of(r['settings'])}" if r.get("settings") else "")
        seen[k] += 1
        k += f" ({seen[k]})" if seen[k] > 1 else ""
        out[f"{path}: answers"] = f = out.get(f"{path}: answers", Fact("shrinks", set(), path))
        f.value.add(k)
        if number(r.get("tol")) is not None:
            out[f"{path}: {k}: tol"] = Fact("most", r["tol"], f"{path}: {k}")
        out[f"{path}: {k}"] = Fact("shrinks", set(), path)
        out[f"{path}: {k}: the answer"] = Fact("answer", r.get("value"), f"{path}: {k}", str(r.get("derivation", "")))
        out[f"{path}: {k}: plants"] = Fact("shrinks", {i + 1 for i in range(len(r.get("plant", [])))}, f"{path}: {k}")
        out[f"{path}: {k}: differs"] = Fact("grows", {text_of(x) for x in _list(r.get("differs"))}, f"{path}: {k}")
    return out


def _list(x) -> list:
    return [] if x is None else [f"{k}: {text_of(v)}" for k, v in x.items()] if isinstance(x, dict) else x if isinstance(x, list) else [x]


def told_apart(x, y) -> bool:
    """Whether an answer is only written in the newer format: NA where a -1 had said that there is none."""
    flat = lambda v: [i for u in v for i in flat(u)] if isinstance(v, list) else [v]       # noqa: E731
    return x != y and ["NA" if i == -1 else i for i in flat(x)] == flat(y)


def _value(node):
    """The number of a constant expression, else None."""
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
        return node.value
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub) and (v := _value(node.operand)) is not None:
        return -v
    if isinstance(node, ast.BinOp) and (a := _value(node.left)) is not None and (b := _value(node.right)) is not None:
        op = {ast.Add: lambda: a + b, ast.Sub: lambda: a - b, ast.Mult: lambda: a * b, ast.Pow: lambda: a ** b,
              ast.LShift: lambda: a << b, ast.Div: lambda: a / b}.get(type(node.op))
        return op() if op and abs(b) < 1000 else None
    return None


def _numbers(node, at):
    if isinstance(node, ast.Dict):
        for k, v in zip(node.keys, node.values):
            yield from _numbers(v, f"{at}[{ast.unparse(k) if k else '**'}]")
    elif (v := _value(node)) is not None:
        yield at, v


def constants(path: str, text: str) -> dict[str, Fact]:
    out, tree = {path: Fact("shrinks", set())}, ast.parse(text)
    for scope, body in [("", tree.body)] + [(n.name + ".", n.body) for n in tree.body if isinstance(n, ast.ClassDef)]:
        for n in body:
            targets = n.targets if isinstance(n, ast.Assign) else [n.target] if isinstance(n, ast.AnnAssign) and n.value else []
            for t in targets:
                pairs = zip(t.elts, n.value.elts) if isinstance(t, ast.Tuple) and isinstance(n.value, ast.Tuple) else [(t, n.value)]
                for name, value in pairs:
                    if isinstance(name, ast.Name) and name.id.isupper() and not NO_BOUND.search(name.id):
                        for at, v in _numbers(value, name.id):
                            out[f"{path}: {scope}{at}"] = Fact("held", v, path)
    for f in ast.walk(tree):
        if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)):
            a = f.args
            for arg, dflt in [*zip([*a.posonlyargs, *a.args][::-1], a.defaults[::-1]), *zip(a.kwonlyargs, a.kw_defaults)]:
                v = _value(dflt) if dflt is not None else None
                if isinstance(v, float) and not v.is_integer():
                    out[f"{path}: {f.name}({arg.arg}=)"] = Fact("held", v, path)
    for name, content in PROOFS.get(path, {}).items():
        for n in tree.body:
            if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in n.targets):
                els = n.value.keys if isinstance(n.value, ast.Dict) else n.value.elts
                ids = set()
                for x in els:
                    i = x.elts[0] if isinstance(x, (ast.Tuple, ast.List)) else x
                    i = str(i.value) if isinstance(i, ast.Constant) else ast.unparse(i)
                    ids.add(i)
                    if content:
                        out[f"{path}: {name} {i}"] = Fact("held", ast.unparse(x), f"{path}: {name}")
                out[f"{path}: {name}"] = Fact("loses", ids, path)
    return out


def tests(path: str, text: str) -> dict[str, Fact]:
    """The tests of one suite, by class and name, so a test may move to another file of its suite."""
    suite, have, skipped = path.rsplit("/", 1)[0], set(), set()
    for c in ast.parse(text).body:
        if isinstance(c, ast.ClassDef):
            for f in c.body:
                if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)) and f.name.startswith("test"):
                    name = f"{c.name}.{f.name}"
                    have.add(name)
                    marks = [ast.unparse(x) for x in [*c.decorator_list, *f.decorator_list] if "skip" in ast.unparse(x).lower()]
                    marks += [ast.unparse(x) for x in ast.walk(f) if isinstance(x, ast.Call) and "skip" in ast.unparse(x.func).lower()]
                    if marks:
                        skipped.add(name)
    return {f"tests of {suite}": Fact("loses", have), f"tests of {suite} that may be skipped": Fact("gains", skipped)}


def lock(path: str, text: str) -> dict[str, Fact]:
    out = {path: Fact("shrinks", set())}
    if PY_LOCK.match(path):
        found = re.findall(r"^([A-Za-z0-9_.\-]+)==(\S+)", text, re.M) or re.findall(r"^([A-Za-z][\w.]*) (\S+.*)$", text, re.M)
        for pkg, v in found:
            out[f"{path}: {pkg}"] = Fact("lock", v, path)
    else:
        lines = [ln for ln in text.splitlines() if ln.strip() and not ln.startswith("#")]
        out[f"{path}: contents"] = Fact("bytes", tuple(lines), path)
    return out


HOLDS_ANYWAY = re.compile(r"^(?:always\(\)|!cancelled\(\))(?:\s*&&\s*)?")


def condition(x) -> str:
    """An `if:` without the part that only says it also runs after a failure."""
    s = " ".join(str(x).split())
    s = re.sub(r"^\$\{\{\s*(.*?)\s*\}\}$", r"\1", s)
    return HOLDS_ANYWAY.sub("", s) or "always"


def commands(run: str) -> list[str]:
    """The commands of a `run:` that call a program or decide the outcome, continued lines joined, comments off."""
    joined = re.sub(r"\\\n\s*", "", run)
    return [" ".join(re.sub(r"\s+#\s.*$", "", ln).split()) for ln in joined.splitlines()
            if not ln.strip().startswith("#") and COMMAND.search(ln.strip() + " ")]


def workflow(path: str, text: str) -> dict[str, Fact]:
    d = yaml.load(text, Loader=LOADER)
    on = d.get("on", d.get(True)) or {}
    on = on if isinstance(on, dict) else {k: None for k in ([on] if isinstance(on, str) else on)}
    name = path.rsplit("/", 1)[1]
    out = {path: Fact("shrinks", set()), f"{name}: starts on": Fact("shrinks", set(on), path)}
    push = on.get("push") or {}
    for k, rule in (("paths", "only"), ("branches", "only"), ("paths-ignore", "grows"), ("branches-ignore", "grows")):
        if "push" in on:
            v = push.get(k)
            out[f"{name}: push {k}"] = Fact(rule, set(v) if v is not None else None if rule == "only" else set(), path)
    out[f"{name}: schedule"] = Fact("shrinks", {c["cron"] for c in on.get("schedule") or []}, path)
    run, soft = set(), set()
    for j, job in (d.get("jobs") or {}).items():
        out[f"{name}: job {j}"] = Fact("shrinks", set(), path)
        out[f"{name}: job {j} if"] = Fact("change", condition(job.get("if", "always")), f"{name}: job {j}")
        if job.get("continue-on-error"):
            soft.add(j)
        for s in job.get("steps") or []:
            label = s.get("name") or s.get("uses", "").split("@")[0] or commands(s.get("run", ""))[:1]
            cond = condition(s.get("if", "always"))
            for c in commands(s.get("run", "")):
                if UNHASHED.search(c):
                    continue
                run.add(c if cond == "always" else f"{c} [if {cond}]")
            if s.get("continue-on-error"):
                soft.add(f"{j} / {text_of(label)}")
    out[f"{name}: commands"] = Fact("loses", run, path)
    out[f"{name}: may fail"] = Fact("grows", soft, path)
    return out


def reader(path: str):
    if fnmatch(path, "harness/manifest/*.yaml"):
        return manifest
    if path in ("fuzz/known/conventions.toml", "fuzz/known/harness.toml", "fuzz/known/oracle_bugs.toml"):
        return known_keys
    if path == "harness/value_ranges.tsv":
        return ranges
    if path == "agreement/delivers.tsv":
        return delivers
    if path in ("data/findings.json", "data/findings_withdrawn.json"):      # one set: a withdrawal moves the id, with its reason
        return lambda p, t: {"the findings": Fact("shrinks", {f["id"] for f in json.loads(t)})}
    if path == "runner/catalog/renaming.tsv":
        return asked
    if path == "harness/hits_uniqueness.tsv":
        return uniqueness
    if path == "runner/catalog/graphs.toml":
        return graphs
    if path in SETS:
        return sets
    if path.startswith("fuzz/cases/"):
        return networks
    if path.startswith("harness/fixtures/"):
        return networks
    if path in LISTS or path in SIZES:
        return exceptions
    if path == LEDGER or any(fnmatch(path, p) for p in PACK_PINS):
        return None
    if re.search(r"(^|_|/)pins?\.toml$", path):
        return pins
    if path in ("runner/config.toml", "runner/catalog/sampling.toml", "harness/sizes/limits.yaml",
                "bench/measures.yaml"):
        return numbers
    if path.startswith("answers/families/") and path.endswith(".toml") or path == "runner/catalog/known.toml":
        return answers
    if fnmatch(path, "agreement/*.toml") or path in ("runner/catalog/documented.toml", "harness/provenance/pending.toml", "harness/inseparable.toml"):
        return tables
    if SUITES.match(path):
        return tests
    if any(fnmatch(path, p) and path.count("/") == p.count("/") for p in CODE):
        return constants
    if PY_LOCK.match(path) or OTHER_LOCK.match(path):
        return lock
    if re.fullmatch(r"\.github/workflows/[^/]+\.yml", path):
        return workflow
    if judging.candidate(path):         # `judged` reads what it says; here only that it is there
        return lambda p, t: {p: Fact("shrinks", set())}
    if fnmatch(path, "bench/plants/plant_*.py"):
        return lambda p, t: {"bench/plants": Fact("shrinks", {p})}
    return None


def judged(held: dict[tuple[str, str], str]) -> dict[str, Fact]:
    """The digests of scripts/judging.py as facts. The kinds of a digest: `does` (see `loosenings`)."""
    return {f"{p}: {k}{CODE_IS.rstrip()}": Fact("does", d) for (p, k), d in held.items()}


def first_record(root: Path, base: str) -> str:
    """The record of the base; where the base is older than the rule, the first one that a commit since then holds, and
    nothing where there is none yet."""
    places, at = (judging.RECORD, judging.FIRST_AT), base
    held = git("ls-tree", "--name-only", base, "--", *places, root=root).decode().split()
    if not held:            # the first in either place: a move is no new start
        added = git("log", "--topo-order", "--diff-filter=A", "--no-renames", "--format=%H", f"{base}..HEAD", "--", *places, root=root).decode().split()
        if not added:
            return ""
        at = added[-1]
        held = git("ls-tree", "--name-only", at, "--", *places, root=root).decode().split()
    return git("show", f"{at}:{held[0]}", root=root).decode()


# ------------------------------------------------------------------ the comparison

def facts(files: dict[str, str]) -> dict[str, Fact]:
    out: dict[str, Fact] = {}
    for path, text in files.items():
        r = reader(path)
        for k, f in (r(path, text) if r else {}).items():
            if k in out and isinstance(f.value, set) and isinstance(out[k].value, set):
                f = f._replace(value=out[k].value | f.value)
            out[k] = f
    return out


def loosenings(old: dict[str, Fact], new: dict[str, Fact]) -> dict[str, tuple[str, str]]:
    """{item: (the fact it is about, the reason written beside it or '')} for every fact that lets more pass in `new`."""
    out, locks = {}, defaultdict(list)
    for k in sorted(set(old) | set(new)):
        a, b = old.get(k), new.get(k)
        f = b or a
        if b is None and f.parent == "the manifest: entries":
            continue            # the entry's own line says that it is gone
        if (a is None or b is None) and f.parent and f.parent not in (old if a is None else new):
            continue            # the thing it is about is new, or gone, which its parent says
        if (a is None or b is None) and not f.parent and f.rule not in ("grows", "gains") and a is None:
            continue
        x, y = a.value if a else None, b.value if b else None
        why = b.why if b and b.why and not (a and a.why == b.why) else ""
        item = None
        if f.rule == "grows":
            if gained := (y or set()) - (x or set()):
                item = f"{k}: + {names(gained)}"
        elif f.rule == "shrinks" and b is None and not f.parent and not x and "/" in k and k not in LISTS:     # the file, with all it held
            item = f"{k}: - the file"
        elif f.rule == "shrinks":
            if lost := (x or set()) - (y or set()):
                item = f"{k}: - {names(lost)}"
        elif f.rule == "gains":         # each one is its own item, as below
            out |= {f"{k}: + {text_of(i)}": (f"{k}: {i}", why) for i in sorted((y or set()) - (x or set()))}
        elif f.rule == "loses":         # each one is its own item
            out |= {f"{k}: - {text_of(i)}": (f"{k}: {i}", why) for i in sorted((x or set()) - (y or set()))}
        elif f.rule == "only":          # None: everywhere
            lost = {i for i in x or () if not any(fnmatch(i, j) for j in y or ())}
            if b is not None and y is not None and (x is None or lost):
                item = f"{k}: " + (f"everywhere -> {names(y)}" if x is None else f"- {names(lost)}")
        elif f.rule == "expect":
            (fx, _), (fy, ty) = x or (set(), ""), y or (set(), "")
            if a is not None and b is not None and fx != fy:
                if fx and not fy and ty == "nothing":
                    item = f"{k}: {names(fx)} -> nothing"
                elif fx and fy - fx:
                    item = f"{k}: {names(fx)} -> {names(fy)}"
        elif f.rule == "inherits":      # (its own, what holds without it; None: no limit)
            if a is None or b is None or x[0] is None and y[0] is None:
                continue
            u, v = (float("inf") if (z := i[1] if i[0] is None else i[0]) is None else number(z) for i in (x, y))
            if u is None or v is None or v > u:
                said = [text_of(i[0]) if i[0] is not None else "none" + (f" ({text_of(i[1])} holds)" if i[1] is not None else "")
                        for i in (x, y)]
                item = f"{k}: {said[0].partition(' (')[0]} -> {said[1]}"
        elif f.rule == "rank":
            if a and b and x != y and (x not in DELIVERS or y not in DELIVERS or DELIVERS[y] > DELIVERS[x]):
                item = f"{k}: {x} -> {y}"
        elif f.rule == "answer":
            if a and b and x != y and not told_apart(x, y):
                item = f"{k}: {text_of(x)} -> {text_of(y)}"
        elif f.rule == "does":          # what is new is called by something that does something else than before
            if a and x != y:
                item = f"{k} {x} -> {y or 'gone'}"
        elif f.rule in ("most", "cap", "least"):    # most: nothing is allowed where it says nothing; cap: anything is
            u, v = number(x), number(y)
            sign = -1 if f.rule == "least" else 1
            if a is None or b is None:
                looser = (a is None) == (f.rule == "most")
            else:
                looser = x != y and (u is None or v is None or sign * (v - u) > 0)
            if looser:
                item = f"{k}: {text_of('none' if a is None else x)} -> {text_of('none' if b is None else y)}"
        elif f.rule == "bytes":         # a line more, or a longer hash of the same file, holds more
            kept = {ln: len(ln.partition("#")[2]) for ln in y or ()} | {ln.partition("#")[0]: len(ln.partition("#")[2]) for ln in y or ()}
            if a and b and any(ln not in y and kept.get(ln.partition("#")[0], 0) <= len(ln.partition("#")[2]) for ln in x):
                item = f"{k}: " + " -> ".join(
                    f"{len(v)} lines, sha256 {hashlib.sha256(chr(10).join(v).encode()).hexdigest()[:12]}" for v in (x, y))
        elif f.rule == "lock":
            if a and b and x not in (y, "-"):       # "-": no version was named
                path, pkg = k.rsplit(": ", 1)
                locks[(pkg, x, y)].append(path)
        elif x != y and not (f.rule == "held" and a is None):       # held: saying it at all is stricter
            item = f"{k}: {text_of('none' if a is None else x)} -> {text_of('none' if b is None else y)}"
        if item:
            out[item] = k, why
        if item and f.rule in ("shrinks", "loses"):     # what is gone has no text left; that of its neighbours is not about it
            out[item] = k, ""
    for (pkg, x, y), paths in sorted(locks.items()):
        out[f"lock {pkg}: {x} -> {y} in {', '.join(sorted(paths))}"] = f"lock {pkg}", ""
    return out


def git(*args: str, root: Path = ROOT, data: bytes | None = None) -> bytes:
    return subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, input=data).stdout


def base_of(root: Path, given: str | None) -> str:
    """The commit to compare with: the one named, else the merge base with main; on main, the first parent."""
    given = given or os.environ.get("LOOSENING_BASE", "")
    if given and set(given) != {"0"}:
        return git("rev-parse", "--verify", f"{given}^{{commit}}", root=root).decode().strip()
    head = git("rev-parse", "HEAD", root=root).decode().strip()
    base = git("merge-base", "HEAD", "origin/main", root=root).decode().strip()
    return base if base != head else git("rev-parse", "HEAD^1", root=root).decode().strip()


def read_base(root: Path, base: str, paths: list[str]) -> dict[str, str]:
    have = set(git("ls-tree", "-r", "--name-only", base, "--", *sorted({p.split("/")[0] for p in paths}), root=root)
               .decode().splitlines()) if paths else set()
    want = [p for p in paths if p in have]
    raw, out, at = git("cat-file", "--batch", root=root, data="".join(f"{base}:{p}\n" for p in want).encode()), {}, 0
    for p in want:
        end = raw.index(b"\n", at)
        size = int(raw[at:end].split()[2])
        out[p] = raw[end + 1:end + 1 + size].decode()
        at = end + 1 + size + 1
    return out


def changed(root: Path, base: str) -> list[str]:
    """The files of the working tree that differ from the base and have a reader (untracked files included)."""
    got = git("diff", "--name-only", "--no-renames", base, root=root).decode().splitlines()
    got += git("ls-files", "--others", "--exclude-standard", root=root).decode().splitlines()
    return sorted({p for p in got if reader(p)})


# ------------------------------------------------------------------ what looks like a loosening and is none

def renamed(before: dict[str, str], now: dict[str, str]) -> set[str]:
    """The items of tests that are gone by name and there under a new one of their suite, their body unchanged."""
    def bodies(files):
        out = defaultdict(dict)
        for path, text in files.items():
            if SUITES.match(path):
                for c in ast.parse(text).body:
                    for f in c.body if isinstance(c, ast.ClassDef) else ():
                        if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)) and f.name.startswith("test"):
                            out[path.rsplit("/", 1)[0]][f"{c.name}.{f.name}"] = \
                                "\n".join(map(ast.dump, [*c.decorator_list, *f.decorator_list, *f.body]))
        return out
    old, new, out = bodies(before), bodies(now), set()
    for suite, have in old.items():
        fresh = {b for n, b in new[suite].items() if n not in have}
        out |= {f"tests of {suite}: - {text_of(n)}" for n, b in have.items() if n not in new[suite] and b in fresh}
    return out


def parts(c: str) -> tuple[str, set[str] | None]:
    """A command and the alternatives of its condition (None: always)."""
    c = re.sub(r"\bpython3 ", "python ", c)
    m = re.fullmatch(r"(.*) \[if (.*)\]", c)
    return (m[1], set(m[2].split(" || ")) if "(" not in m[2] else {m[2]}) if m else (c, None)


def still_run(items, old: dict[str, Fact], new: dict[str, Fact], everywhere: set[str]) -> set[str]:
    """The items of commands that are gone from a workflow and nothing is lost: the same command runs there on a
    wider condition, or on every push in checks.yml (`everywhere`)."""
    out = set()
    for i, (f, _w) in items.items():
        k, _, c = f.partition(": commands: ")
        if c:
            cmd, cond = parts(c)
            wider = [w for x in (new.get(f"{k}: commands") or Fact("", set())).value for y, w in [parts(x)] if y == cmd]
            if cmd in {parts(x)[0] for x in everywhere if parts(x)[1] is None} or any(w is None or (cond is not None and cond <= w) for w in wider):
                out.add(i)
    return out


def blobs(root: Path, want: list[str]) -> dict[str, str]:
    """{hash: content} of blobs of the repository."""
    raw, out, at = git("cat-file", "--batch", root=root, data="".join(h + "\n" for h in want).encode()) if want else b"", {}, 0
    for h in want:
        end = raw.index(b"\n", at)
        size = int(raw[at:end].split()[2])
        out[h] = raw[end + 1:end + 1 + size].decode()
        at = end + 1 + size + 1
    return out


IN_BAND = {"", "-1", "-1 -1", "-1,-1"}      # what reference format 1 wrote where an answer has no number


def out_of_band(root: Path, base: str, items) -> set[str]:
    """The items of `non_numbers` whose every cell that holds one of the tokens now held a marker of the older format in
    the base (-1, an empty line, or no line at all), and at least one did. A number that is wrong for a missing answer passed
    before; the token does not. A cell that held a number, and an entry without such a cell, stay in the list."""
    want = {f.split(": ")[0]: i for i, (f, _w) in items.items() if f.endswith(": non_numbers")}
    tokens = {e: set(i.split(": + ")[1].split(", ")) for e, i in want.items()}
    pairs = defaultdict(list)
    if want:
        for line in git("ls-tree", "-r", base, "--", "harness/golden", root=root).decode().splitlines():
            head, path = line.split("\t")
            if (e := path.rsplit("/", 1)[1].removesuffix(".csv")) in want and (root / path).is_file():
                pairs[e].append((head.split()[2], path))
    text, out = blobs(root, sorted({h for v in pairs.values() for h, _p in v})), set()
    for e, files in pairs.items():
        seen = []
        for h, path in files:
            old, new = text[h].splitlines()[1:], (root / path).read_text().splitlines()[1:]
            at = [k for k, x in enumerate(new) if tokens[e] & set(re.split(r"[ ,]", x))]
            if at:
                seen.append(all(x in IN_BAND for x in ([old[k] for k in at] if len(old) == len(new) else old)))
        if seen and all(seen):
            out.add(want[e])
    return out


def new_demand(items, triage: str) -> set[str]:
    """The items of a known key's `alone` and `outside`, each the exception to a demand (a third side to ask; the range of
    the values), where the base's triage did not make that demand of any key."""
    return {i for i, (f, _w) in items.items() for k in ("alone", "outside")
            if f.startswith("known key ") and f.endswith(": " + k) and not re.search(rf"[`\"]{k}[`\" ]", triage)}


def bench_stricter(before: str, now: str) -> set[str]:
    """The facts of bench/measures.yaml that changed and hold more: a digest key compared between the tools (`check`) where
    every tool is now held to the graph (`reference`), a fit whose agreement is compared, a tool's own limit that gave way
    to a smaller one."""
    if not before or not now:
        return set()
    old, new = (yaml.load(t, Loader=LOADER) for t in (before, now))
    out, name = set(), "bench/measures.yaml: "
    for m, v in new["measures"].items():
        work = v.get("work") if isinstance(v.get("work"), dict) else {}
        was = old["measures"].get(m, {}).get("work")
        was = was if isinstance(was, dict) else {}
        if work.get("reference"):
            out |= {f"{name}measures.{m}.work.check.{at}" for at, _x in leaves(was.get("check") or {})}
        if work.get("agreement") is True and "agreement" not in was and was.keys() <= work.keys():
            out.add(f"{name}measures.{m}.work.agreement")
    for k, v in old["limits"].items():
        now_ = new["limits"].get(k)
        if isinstance(v, dict) and isinstance(now_, dict) and "default" in now_:
            out |= {f"{name}limits.{k}.{t}" for t, x in v.items() if t not in now_ and now_["default"] < x}
    return out


def held_elsewhere(root: Path, base: str, gone: set[str], lives: dict[str, set[str]], before: dict[str, set[str]]) -> dict[str, str]:
    """{retired entry: an entry that lives, had the same value of the definition on every network where the retired
    one had one, and has a side of each of its tools}. Equal values, not a statement, say that the measure is held."""
    if not gone:
        return {}
    files = defaultdict(dict)
    for line in git("ls-tree", "-r", base, "--", "harness/golden/definition", root=root).decode().splitlines():
        head, path = line.split("\t")
        *_, net, name = path.split("/")
        files[name.removesuffix(".csv")][net] = head.split()[2]
    want = sorted({h for v in files.values() for h in v.values()}) if any(files.get(g) for g in gone) else []
    text = {h: t.partition("\n")[2] for h, t in blobs(root, want).items()}     # without the header, which names the column
    out = {}
    for g in gone:
        mine = files.get(g)
        for e in sorted(lives) if mine else ():
            if before[g] <= lives[e] and mine.keys() <= files.get(e, {}).keys() \
                    and all(text[h] == text[files[e][n]] for n, h in mine.items()):
                out[g] = e
                break
    return out


def moved(old: dict[str, Fact], new: dict[str, Fact]) -> set[str]:
    """The facts about functions that are gone from their place and do the same under a new name or in another file."""
    fresh = defaultdict(int)
    for k, f in new.items():
        if k not in old:
            fresh[f.value, k.endswith("()" + CODE_IS.rstrip())] += 1
    out = set()
    for k, f in old.items():
        if k not in new and fresh[at := (f.value, k.endswith("()" + CODE_IS.rstrip()))]:
            fresh[at] -= 1
            out.add(k)
    return out


def of_code(root: Path, base: str) -> dict[str, tuple[str, str]]:
    """The items about the code that judges: the record of the base against the code of the tree."""
    old = judged(judging.read(first_record(root, base)))
    new = judged(judging.judged(judging.tree_files(root))) if old else {}
    same = moved(old, new)
    return {i: v for i, v in loosenings(old, new).items() if v[0] not in same}


def found(root: Path, base: str) -> dict[str, tuple[str, str]]:
    paths = changed(root, base)
    now = {p: (root / p).read_text() for p in paths if (root / p).is_file()}
    before = read_base(root, base, paths)
    old, new = facts(before), facts(now)
    items = loosenings(old, new)
    checks = root / ".github/workflows/checks.yml"
    always = workflow(str(checks), checks.read_text())["checks.yml: commands"].value if checks.is_file() else set()
    out = renamed(before, now) | still_run(items, old, new, always) | out_of_band(root, base, items) \
        | new_demand(items, read_base(root, base, ["fuzz/triage.py"]).get("fuzz/triage.py", ""))
    bench = bench_stricter(*(d.get("bench/measures.yaml", "") for d in (before, now)))
    out |= {i for i, (f, _w) in items.items() if f in bench}
    entries = [d.get("the manifest: entries", Fact("", set())).value for d in (old, new)]
    gone = entries[0] - entries[1]
    sides = [{e: d[f"entry {e}"].value for e in es} for d, es in zip((old, new), entries)]
    for e in held_elsewhere(root, base, gone, sides[1], sides[0]):
        out.add(f"the manifest: entries: - {e}")
    kept = {}
    for i, v in items.items():
        if i in out:
            continue
        if ": + " in i and v[0].startswith("tests of ") and v[0].split(": ", 1)[1] not in (old.get(v[0].split(" that may")[0]) or Fact("", set())).value:
            continue            # a test the base does not have is a first statement
        if i.startswith("answers/") and ": answers: - " in i:       # an answer about an entry that is gone goes with it
            lost = old[v[0]].value - new[v[0]].value
            left = {x for x in lost if x.split(" on ")[0] not in gone}
            if not left:
                continue
            i = f"{v[0]}: - {names(left)}"
        kept[i] = v
    return kept | of_code(root, base)


# ------------------------------------------------------------------ the ledger

def groups(text: str) -> list[dict]:
    return tomllib.loads(text).get("loosened", [])


def corrections(text: str) -> list[dict]:
    return tomllib.loads(text).get("corrected", [])


def miscorrected(now: list[dict], before: list[dict], held: list[dict]) -> list[str]:
    """What is wrong with the corrections `now`: one of the base (`before`) is gone, or one does not name an item of the groups `held`
    whose `lets_pass` is the one it says was wrong."""
    out = [f"{LEDGER}: a correction of the base is gone or changed (history stays): {g.get('item')}" for g in before if g not in now]
    for g in now:
        was = {x.get("lets_pass") for x in held if g.get("item") in x.get("items", [])}
        if set(g) != {"item", "said", "lets_pass", "why"} or g["said"] not in was:
            out.append(f"{LEDGER}: a correction names an item, the `lets_pass` its group has (`said`), the right one and why: {g.get('item')}")
        elif g["lets_pass"] not in JUDGED or g["lets_pass"] == g["said"] or len(g["why"].split()) < MIN_WORDS:
            out.append(f"{LEDGER}: a correction says another of {', '.join(map(quote, JUDGED))}, with a reason of {MIN_WORDS} words: {g['item']}")
    return out


FROM = ("item", "beside", "commit")


def unfounded(g: dict, items, said: dict[str, str]) -> list[str]:
    """What is wrong with where a group says its reason comes from. said: {commit: its message} since the base."""
    why, kind = " ".join(str(g.get("why", "")).split()), g.get("from")
    about = f"for {text_of(g.get('items', []))}"
    code = [i for i in g.get("items", []) if CODE_IS in i]
    if code and (kind != "item" or g.get("lets_pass") not in JUDGED):
        return [f"code that judges does something else, and no group written for it (from = \"item\") says what that lets pass "
                f"(lets_pass = {', '.join(map(quote, JUDGED))}): {i}" for i in code]
    if not code and "lets_pass" in g:
        return [f"`lets_pass` speaks of code that judges, and there is none {about}"]
    if kind == "beside":
        return ["a group whose reasons stand beside the rules has no `why` of its own"] * bool(why) \
            + [f"no reason written or changed beside the rule: {i}" for i in g["items"]
               if i in items and len(items[i][1].split()) < MIN_BESIDE]
    if kind == "commit":
        c = [m for k, m in said.items() for x in g.get("commits", []) if len(x) >= 7 and k.startswith(x)]
        return [] if c == [why] else [f"not the message of the commit it names: {text_of(why)!r} {about}"]
    if kind not in FROM:
        return [f"`from` is one of {', '.join(FROM)} {about}"]
    if len(why.split()) < MIN_WORDS:
        return [f"a reason has fewer than {MIN_WORDS} words: {text_of(why)!r} {about}"]
    subjects = {re.split(r"(?<=[.;:])\s", m)[0].rstrip(".") for m in said.values()}
    if any(len(x.split()) >= MIN_BESIDE and x in why for x in subjects):
        return [f"said to be written for the items, and is a commit's message: {text_of(why)!r} {about}"]
    return []


def problems(items, now: list[dict], before: list[dict], said: dict[str, str] | None = None) -> list[str]:
    out, kept = [], [json.dumps(g, sort_keys=True) for g in now]
    for g in before:
        s = json.dumps(g, sort_keys=True)
        if s in kept:
            kept.remove(s)
        else:
            out.append(f"{LEDGER}: a group of the base is gone or changed (history stays): {text_of(g.get('why', ''))}")
    added, listed = [json.loads(s) for s in kept], set()
    for g in added:
        out += [f"{LEDGER}: {p}" for p in unfounded(g, items, said or {})]
        for i in g.get("items", []):
            if i in listed:
                out.append(f"{LEDGER}: listed twice: {i}")
            listed.add(i)
            if i not in items:
                out.append(f"{LEDGER}: no loosening against the base: {i}")
    return out + [f"loosened without a reason in {LEDGER}: {i}" for i in items if i not in listed]


def messages(root: Path, base: str) -> dict[str, str]:
    """{commit since the base: its message}."""
    out = {}
    for x in git("log", "-z", "--format=%H%n%B", f"{base}..HEAD", root=root).decode().split("\0"):
        if x.strip():
            commit, _, text = x.partition("\n")
            out[commit] = message(text)
    return out


def message(text: str) -> str:
    """The subject of a commit's message and the first sentences of its body."""
    subject, _, body = text.partition("\n")
    subject = re.sub(r"^Merge [^:]*: ", "", subject)
    text = subject.rstrip(".") + "."
    for sentence in re.split(r"(?<=[.;:])\s+", " ".join(body.split())):
        if len(text.split()) + len(sentence.split()) > SENTENCES:
            break
        text += " " + sentence
    return " ".join(text.split())


def origins(root: Path, base: str, wanted: set[str] | None = None) -> dict[str, str]:
    """{fact: the last commit since the base that loosened it}. Of a merge only what it changed itself. `wanted`: the
    facts to look for, so that only the files that hold one of them are read."""
    out, held = {}, None
    if wanted is not None:
        paths = changed(root, base)
        texts = [read_base(root, base, paths), {p: (root / p).read_text() for p in paths if (root / p).is_file()}]
        heads = {w[:i] for w in wanted for i in [*(m.start() for m in re.finditer(": ", w)), len(w)]}
        held = {p for t in texts for p, x in t.items() for k, f in facts({p: x}).items()
                if k in heads or f.rule == "lock" and f"lock {k.rpartition(': ')[2]}" in heads}
    for line in git("rev-list", "--reverse", "--parents", f"{base}..HEAD", root=root).decode().splitlines():
        commit, *parents = line.split()
        each = []
        for p in parents:
            paths = [f for f in git("diff", "--name-only", "--no-renames", p, commit, root=root).decode().splitlines()
                     if (reader(f) if held is None else f in held)]
            each.append({f for f, _ in loosenings(facts(read_base(root, p, paths)), facts(read_base(root, commit, paths))).values()})
        for f in set.intersection(*each) if each else ():
            if len(parents) == 1 or f not in out:
                out[f] = commit
    return out


def quote(s: str) -> str:
    return json.dumps(s, ensure_ascii=False)


def group_text(g: dict) -> str:
    why = f"why = {quote(g['why'])}\n" if g.get("why") else ""
    commits = f"commits = [{', '.join(map(quote, g['commits']))}]\n" if g.get("commits") else ""
    kind = f"from = {quote(g['from'])}\n" if g.get("from") else ""
    passes = f"lets_pass = {quote(g['lets_pass'])}\n" if "lets_pass" in g else ""
    return "\n[[loosened]]\n" + kind + passes + why + commits + "items = [\n" \
        + "".join(f"  {quote(i)},\n" for i in g["items"]) + "]\n"


def correction_text(g: dict) -> str:
    return "\n[[corrected]]\n" + "".join(f"{k} = {quote(v)}\n" for k, v in g.items())


def rewrite(items, now: list[dict], before: list[dict], origin: dict[str, str], said: dict[str, str]) -> list[dict]:
    """The groups since the base, brought up to date: an item that is no loosening any more goes, one whose fact a written
    reason already explains takes its place, one with its reason beside the rule goes to those, and the rest is
    grouped by the commit that made it, whose message is the draft ('' where there is none). A change of code that judges
    gets a group whose `lets_pass` and `why` are empty, for the one who made it: also where the function has a reason for
    an earlier change, which is quoted there and does not speak of this one."""
    old = [dict(g, items=list(g.get("items", []))) for g in now if g not in before and g.get("from") == "item"]
    code = defaultdict(list)
    for i, (f, _w) in items.items():
        if CODE_IS in i and not any(i in g["items"] for g in old):
            said_ = next((g.get("why", "") for g in old if any(j.startswith(f + " ") for j in g["items"])), "")
            code["" if not said_ or said_.startswith("(") else f"(before: {said_})"].append(i)
    todo = {i: f for i, (f, _w) in items.items() if CODE_IS not in i and not any(i in g["items"] for g in old)}
    for g in old:
        gone = [i for i in g["items"] if i not in items]
        for i, f in list(todo.items()):
            if CODE_IS not in i and any(j.startswith(f + ": ") for j in gone):
                g["items"].append(i)
                del todo[i]
        g["items"] = sorted(i for i in g["items"] if i in items)
    beside = sorted(i for i in todo if len(items[i][1].split()) >= MIN_BESIDE)
    by = defaultdict(list)
    for i, f in todo.items():
        if i not in beside:
            by[origin.get(f, "")].append(i)
    drafts = [{"from": "commit", "why": said.get(c, ""), "commits": [c[:9]] if c else [], "items": sorted(v)} for c, v in by.items()]
    asks = [{"from": "item", "lets_pass": "", "why": w, "items": sorted(v)} for w, v in sorted(code.items())]
    return [g for g in old if g["items"]] + asks + sorted(drafts, key=lambda g: g["items"][0]) \
        + ([{"from": "beside", "items": beside}] if beside else [])


HEAD = """# Every loosening of a rule, and why (scripts/loosening.py; a push that loosens anything without a line here is
# red). `items` are generated: what, from -> to. `from` says how the reason came about, and the check holds it:
# "item", written for these items; "beside", standing in the manifest, the key or the row beside the rule, written
# with it, so that it is not repeated here; "commit", the message of the commit named, word for word, which speaks
# of the whole commit. `lets_pass` says of code that judges ("does") whether it now lets more pass, fewer or the same.
# Lines stay for good: they are the history of what is held less strictly than before. What a line of an earlier base said
# wrongly of `lets_pass` stands in a [[corrected]] table at the end.
# After a merge or a further change, `python3 scripts/loosening.py write` brings the groups since the base up to date.
"""


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", choices=("check", "list", "write", "keys"))
    ap.add_argument("--base")
    a = ap.parse_args(argv)
    if a.cmd == "keys":
        print("of\tkey\tlets more pass\tabsent\twhat its absence says")
        print("\n".join("\t".join((*k, *v)) for k, v in KEYS.items()))
        return 0
    base = base_of(ROOT, a.base)
    items = found(ROOT, base)
    if a.cmd == "list":
        print("\n".join(items))
        return 0
    path = ROOT / LEDGER
    now = groups(path.read_text()) if path.exists() else []
    was = read_base(ROOT, base, [LEDGER, FIRST_AT])
    before = groups(was.get(LEDGER) or was.get(FIRST_AT, ""))
    right = corrections(path.read_text()) if path.exists() else []
    said = messages(ROOT, base)
    held = judging.judged(judging.tree_files(ROOT))
    if a.cmd == "write":
        (ROOT / judging.RECORD).write_text(judging.text_of(held))
        new = rewrite(items, now, before, {}, said)
        if any(g["from"] == "commit" for g in new):         # reads every commit since the base: minutes
            new = rewrite(items, now, before, origins(ROOT, base, {items[i][0] for g in new
                                                                             if g["from"] == "commit" for i in g["items"]}), said)
        path.write_text(HEAD + "".join(map(group_text, before + new)) + "".join(map(correction_text, right)))
        if n := sum(len(g["items"]) for g in new if g.get("lets_pass") == ""):
            print(f"{LEDGER}: {n} changes of code that judges wait for `lets_pass` and `why`")
        drafts = [g for g in new if g["from"] == "commit"]
        print(f"{LEDGER}: {len(items)} items in {len(new)} groups since {base[:12]}; {sum(len(g['items']) for g in drafts)} items "
              f"rest on the message of a commit: read whether it speaks of them, and write their reason where it does not")
        return 0
    bad = problems(items, now, before, said) + miscorrected(right, corrections(was.get(LEDGER) or ""), now) + judging.problems(held, (ROOT / judging.RECORD).read_text())
    for p in bad:
        print("PROBLEM " + p)
    print(f"{len(items)} loosenings against {base[:12]}, {len(bad)} problems")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
