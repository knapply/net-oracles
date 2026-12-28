#!/usr/bin/env python3
"""Sentences that state a fact about our own files are held to those files.

    python3 scripts/file_facts.py check      (scripts/tests/test_tool_columns.py runs it)

A reason that says "the golden files of A and B are identical" is true on the day it is written and is
copied for ever after: the files change, the sentence does not. So every sentence of the manifest, of
data/conventions.json, data/reasons.json and data/findings.json that speaks of reference outputs, or of two
manifest entries, with a word such as identical, the same, equals, agrees or differs needs a line in
data/file_facts.toml:

    [[fact]]
    where = "finding F139"            # what holds the sentence (`check` prints it)
    says = "agree with the definition"  # a piece of the sentence
    a = "networkx"                    # an output: a side of every entry, or side/entry
    b = "definition"
    entries = ["avg_deg_conn_out_out", "avg_deg_conn_in_in"]
    relation = "same"                 # same: equal within the entry's tolerance wherever both have a
                                      # value; differs: unequal on `fixtures` networks
    apart = ["multi_loops_dir"]       # optional: networks the sentence excepts; unequal there

or `elsewhere = "..."`: what the sentence speaks of (another run, the values of a law) and why the
committed files cannot test it. A sentence without a line, a line without its sentence, and a relation
the files do not show each fail.
"""
from __future__ import annotations

import json
import re
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT, ROOT / "scripts", ROOT / "harness"):
    sys.path.insert(0, str(p))
import common  # noqa: E402
from edge_agreements import equal, fixture, value  # noqa: E402

FACTS = ROOT / "data" / "file_facts.toml"
RELATION = re.compile(r"\b(?:identical|the same (?:values?|numbers?|bytes|output)|equals?|differs?|agrees?)\b", re.I)
FILES = re.compile(r"\bgoldens?\b|\b(?:committed|reference|output) (?:files?|outputs?)\b", re.I)
NAME = re.compile(r"[a-z][a-z0-9]*(?:_[a-z0-9]+)+")


def norm(s) -> str:
    return " ".join(str(s or "").split())


def texts(manifest: dict, conventions: list, reasons: list, findings: list):
    """(where, text) of everything a person writes about a value."""
    for e, spec in manifest.items():
        yield f"manifest {e}", norm(spec.get("note"))
        for o, b in spec["oracles"].items():
            for k in ("call", "reason", "undefined_reason", "note", "everywhere"):
                yield f"manifest {e}/{o}", norm((b or {}).get(k))
    for r in conventions:
        yield f"convention {r['variant']}/{r['tool']}", norm(r["note"])
    for row in reasons:
        r = row.get("beside") or row
        for k in ("why", "relation"):
            yield f"reason {row['measure']}/{row['tool']}", norm(r.get(k))
        for v in r.get("variants", []):
            for k in ("reason", "relation", "no_value_reason"):
                yield f"reason {row['measure']}/{row['tool']}", norm(v.get(k))
    for f in findings:
        for k in ("observed", "expected", "evidence"):
            yield f"finding {f['id']}", norm(f.get(k))


def statements(found, manifest: dict) -> list[tuple[str, str]]:
    """The sentences that relate reference outputs or manifest entries to each other."""
    out = []
    for where, text in found:
        for s in re.split(r"(?<=[.;]) ", text):
            names = {x for x in NAME.findall(s) if x in manifest}
            if RELATION.search(s) and (FILES.search(s) or len(names) > 1) and (where, s) not in out:
                out.append((where, s))
    return out


def side(name: str, entry: str) -> tuple[str, str]:
    o, _, e = name.partition("/")
    return o, e or entry


def tested(fact: dict, manifest: dict, golden: Path, names: list[str]) -> str | None:
    """What the files show against the fact, or None."""
    both, unequal, apart = [], [], fact.get("apart", [])
    for entry in fact["entries"]:
        (oa, ea), (ob, eb) = side(fact["a"], entry), side(fact["b"], entry)
        for g in names:
            fx = fixture(g)
            if not all(value(golden, e, o, (manifest[e]["oracles"].get(o) or {}), fx)
                       for o, e in ((oa, ea), (ob, eb))):
                continue
            both.append(g)
            if not equal(golden, (oa, ea), (ob, eb), g, manifest):
                unequal.append(f"{g}/{entry}")
    if not both:
        return "no network where both sides have a value"
    hit = {u.split("/")[0] for u in unequal}
    if set(apart) - hit:
        return f"equal on {', '.join(sorted(set(apart) - hit))}, which the fact sets apart"
    unequal = [u for u in unequal if u.split("/")[0] not in apart]
    if fact["relation"] == "same":
        return f"unequal on {', '.join(unequal[:6])} ({len(unequal)} of {len(both)})" if unequal else None
    if len(unequal) != fact["fixtures"]:
        return f"unequal on {len(unequal)} of {len(both)}, not on {fact['fixtures']}"
    return None


def problems(manifest: dict, said: list[tuple[str, str]], facts: list[dict], golden: Path, names: list[str]) -> list[str]:
    out, used = [], set()
    for where, s in said:
        hit = [i for i, f in enumerate(facts) if f["where"] == where and f["says"] in s]
        used.update(hit)
        if not hit:
            out.append(f"{where}: states a fact about our files that data/file_facts.toml does not test: {s[:200]}")
    for i, f in enumerate(facts):
        if i not in used:
            out.append(f"data/file_facts.toml: no such sentence any more: {f['where']}: {f['says']}")
        elif "elsewhere" not in f:
            bad = tested(f, manifest, golden, names)
            out += [f"{f['where']}: \"{f['says']}\": the files show otherwise: {bad}"] if bad else []
    return out


def check() -> list[str]:
    manifest = common.load_manifest()
    data = [json.loads((ROOT / "data" / f"{n}.json").read_text()) for n in ("conventions", "reasons", "findings")]
    return problems(manifest, statements(texts(manifest, *data), manifest),
                    tomllib.loads(FACTS.read_text()).get("fact", []), common.GOLDEN, common.fixture_names())


def main(argv: list[str]) -> int:
    if argv != ["check"]:
        print(__doc__)
        return 2
    bad = check()
    print("\n".join(bad + [f"{len(bad)} problem(s) in the sentences about our own files"]))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
