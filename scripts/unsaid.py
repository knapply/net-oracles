#!/usr/bin/env python3
"""A sentence that says a source does NOT say something needs a recorded reading of that source.

    python3 scripts/unsaid.py check
    python3 scripts/unsaid.py list        # every such sentence, with the line that covers it

"The paper does not treat loops", "which the documentation does not state", "no published form exists": such a
sentence can be known only by whoever read the whole source, and nothing in a tool's output contradicts it when it is
wrong. This catalogue may say what is its own ("a loop is one pair, a convention of this catalogue") without any
source; for the silence of another it needs a line of harness/unsaid.tsv:

    where     what holds the sentence (`check` prints it); `*`: every place that says it
    says      a piece of the sentence
    source    what was read: the function or page, and the version whose text it is
    read      the day it was read, YYYY-MM-DD
    how       where the text was read

A sentence that itself says the source was not read ("was not read", "in the documentation read", "known here") claims
nothing and needs no line. The check reads the manifest, the definitions, the conventions, the reasons, the findings,
the lineage and the method; it fails on a sentence without a line, on a line that no sentence needs and on a line
without its four facts. For a paper no line may be written from memory: the sentence goes. Plants:
scripts/tests/test_unsaid.py."""
import argparse
import json
import re
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LEDGER = "harness/unsaid.tsv"
HEADER = ("where", "says", "source", "read", "how")
SAY = r"(?:say|state|treat|discuss|cover|mention|name|specify|give|document|define|describe|fix|exclude|restrict|promise|speak|tell|decide|settle)"
SILENT = re.compile(
    rf"\b(?:does|do|did|which|that) not {SAY}\b|\b{SAY}s? (?:no(?! more)|nothing|neither|none)\b|\bnot (?:documented|stated|covered|treated|discussed|mentioned|specified)\b"
    r"|\b(?:is|are|stays?) silent\b|\bundocumented\b|\bunstated\b|\bhas no (?:weights|loops|direction)\b"
    r"|\bno (?:published|written|documented) \w+(?: \w+){0,3} (?:exists?|is known)\b"
    r"|\bno (?:papers?|sources?|authors?|docs?|documentation|help page|tool) (?:\w+ ){0,2}" + SAY + r"(?:e?s)?\b"
    r"|\bno (?:rules?|measures?|values?) (?:of|in) the literature\b", re.I)
SOURCE = re.compile(
    r"\b(?:papers?|authors?|article|chapter|book|literature|textbooks?|publications?|published|(?<!a )sources?|document(?:ation|s|ed)?|undocumented|"
    r"docstrings?|help(?: page| text)?|manual)\b|\b[A-Z][\w'’-]+(?: and [A-Z][\w'’-]+| et al\.?)?(?:'s)?,? \(?(?:18|19|20)\d\d[a-z]?\b")
UNREAD = re.compile(r"\b(?:not|n't|never|nobody|could not be) read\b|\b(?:source|sources|documentation|text|page) (?:read|checked)\b|\bknown here\b|\bused for this survey\b|"
                    r"\b(?:answer|value|with it) says nothing\b|\b(?:is|are) not recorded\b|\bby name only\b|\bin the definition here\b|\bas this catalogue writes it\b", re.I)

# the definitions were first written from a survey of documentation whose own words are "the sources": what they lack is what the
# survey did not find, no claim about a text
SURVEY = re.compile(r"\b(?:the|checked) sources\b|\bsources? (?:is|are) not stated\b|\bamong those checked\b|\b(?:the comparison|the documented|the tool|tool|documented tool) "
                    r"(?:names no|entry|entries)\b|\bnot specified further\b|\bthe source's description\b", re.I)


def sentences(text: str) -> list[str]:
    text = re.sub(r"\s+", " ", re.sub(r"\bet al\.", "et al", str(text or "")))
    return [s.strip() for s in re.split(r"(?<=[a-z0-9)\]\"'`][.;])\s+(?=[a-zA-Z(\"]|- )", text) if s.strip()]


def strings(x, at=""):
    if isinstance(x, str):
        yield at, x
    elif isinstance(x, dict):
        for k, v in x.items():
            yield from strings(v, f"{at}.{k}" if at else str(k))
    elif isinstance(x, list):
        for i, v in enumerate(x):
            name = next((str(v[k]) for k in ("id", "variant", "measure", "case") if isinstance(v, dict) and k in v), str(i))
            if isinstance(v, dict) and "variant" in v and "tool" in v:
                name = f"{v['variant']}/{v['tool']}"
            yield from strings(v, f"{at}.{name}" if at else name)


def texts(root: Path = ROOT):
    """(where, text) of everything a person wrote about a source."""
    import yaml
    for f in sorted((root / "harness/manifest").glob("*.yaml")):
        for at, t in strings(yaml.load(f.read_text(), Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader))):
            yield f"manifest {at}", t
    for name in ("conventions", "reasons", "findings", "concepts", "measures"):
        for at, t in strings(json.loads((root / f"data/{name}.json").read_text())):
            yield f"{name} {at}", t
    for f in sorted((root / "data/definitions").glob("[!_]*.json")):
        for at, t in strings(json.loads(f.read_text())):
            yield f"definitions {at.removeprefix('concepts.')}", t
    for name in ("lineage", "no_second_source", "no_value"):
        for at, t in strings(tomllib.loads((root / f"agreement/{name}.toml").read_text())):
            yield f"{name} {at}", t
    for name in ("zero_division", "value_ranges"):
        for ln in (root / f"harness/{name}.tsv").read_text().splitlines():
            if ln and not ln.startswith("#"):
                yield f"{name} {' '.join(ln.split(chr(9))[:2])}", ln.split("\t")[-1]
    yield "method", (root / "data/method.md").read_text()


def silent(where_text) -> list[tuple[str, str]]:
    """(where, sentence) of every sentence that says a source does not say something."""
    return [(w, s) for w, t in where_text for s in sentences(t) if SILENT.search(s) and SOURCE.search(s) and not UNREAD.search(s)
            and not (w.startswith("definitions ") and SURVEY.search(s))]


def read_ledger(text: str) -> tuple[list[dict], list[str]]:
    lines = [ln.split("\t") for ln in text.splitlines() if ln and not ln.startswith("#")]
    if not lines or tuple(lines[0]) != HEADER:
        return [], [f"{LEDGER}: the header is {' '.join(HEADER)}"]
    rows, bad = [], []
    for r in lines[1:]:
        if len(r) != len(HEADER) or not all(x.strip() for x in r) or not re.fullmatch(r"20\d\d-\d\d-\d\d", r[3]):
            bad.append(f"{LEDGER}: a line says where, a piece of the sentence, the source with its version, the day (YYYY-MM-DD) and how: {' | '.join(r)[:140]}")
        elif not re.search(r"\d", r[2]):
            bad.append(f"{LEDGER}: {r[1][:60]}: no version of what was read: {r[2]}")
        else:
            rows.append(dict(zip(HEADER, r)))
    return rows, bad


def covers(row: dict, where: str, sentence: str) -> bool:
    return (row["where"] == "*" or row["where"] == where) and row["says"] in sentence


def problems(found: list[tuple[str, str]], rows: list[dict]) -> list[str]:
    out = [f"{w}: a source is said not to say something, and no line of {LEDGER} records who read it (or say only what is ours): {s[:300]}"
           for w, s in found if not any(covers(r, w, s) for r in rows)]
    return out + [f"{LEDGER}: no sentence needs the line of {r['where']}: {r['says'][:80]}" for r in rows
                  if not any(covers(r, w, s) for w, s in found)]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", choices=("check", "list"))
    a = ap.parse_args(argv)
    f = ROOT / LEDGER
    rows, bad = read_ledger(f.read_text() if f.exists() else "")
    found = silent(texts())
    if a.cmd == "list":
        for w, s in found:
            r = next((r for r in rows if covers(r, w, s)), None)
            print(f"{'read ' + r['read'] if r else 'UNREAD':<16}{w}\t{s}")
        return 0
    bad += problems(found, rows)
    for b in bad:
        print(f"PROBLEM {b}")
    print(f"{len(found)} sentences say that a source does not say something, {len(rows)} recorded readings, {len(bad)} problems")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
