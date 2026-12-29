#!/usr/bin/env python3
"""A work named as "Author year" was opened by somebody, and the list says what was opened.

    python3 scripts/citations.py check
    python3 scripts/citations.py list        # every file and work without a line

A name and a year are easily written from memory, and nothing in a number contradicts a wrong one. Every work that a
source file names has a line in data/citations.tsv:

    file       the file that names it
    citation   the work as `named` of scripts/bib.py reads it, "Freeman 1977"
    opened     paper      its text, or the part that says what the file says
               abstract   its abstract
               record     its record alone (publisher, library, index): the file may name the work, and says nothing of what stands in it
               second     another source, named in `where`, that says what stands in the work
               none       nothing: the file itself says that the work was not read
    where      the place, so that a reader can open it
    holds      what of the file's words stands there; "named alone" where the file says nothing of its content

data/citations_unread.tsv lists the works named before this list was kept, whose reading nobody recorded: a line leaves it when
the work was opened or the name goes, and its number, pinned in its head, may only fall. A new name in either no line covers,
a line that nothing needs and a line without its facts fail. Plants: scripts/tests/test_citations.py."""
from __future__ import annotations

import csv
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bib  # noqa: E402

LIST, OLD = ROOT / "data" / "citations.tsv", ROOT / "data" / "citations_unread.tsv"
COLS, OPENED = ("file", "citation", "opened", "where", "holds"), ("paper", "abstract", "record", "second", "none")
TOPS = ("agreement", "answers", "bench", "data", "fuzz", "harness", "runner", "scripts")
KINDS = {".py", ".R", ".toml", ".yaml", ".tsv", ".cpp", ".java", ".json"}
# outputs, made from other files or by a run; tests, whose names are often invented; and this register
MADE = ("harness/golden", "harness/provenance", "harness/fixtures", "data/agreement", "data/corroboration", "data/fixtures.json",
        "data/findings_withdrawn.json", "data/findings_history.json", "data/citations", "scripts/citations.py")
# scripts/agreement.py and scripts/conventions.py write reasons of the manifest there: a work the manifest names stands in its line
COPY = ("data/reasons.json", "data/conventions.json")
MONTHS = {"January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"}


def works(text: str) -> set[str]:
    """Every work the text names, "Author year"; a name that a line of a comment breaks is one name."""
    text = re.sub(r"\n\s*(?:#|//)?\s*", " ", text)
    out = set()
    for who, year in bib.named(text):
        who = re.sub(r"^(?:Undirected|Directed), |['’]s$", "", who)
        if who not in MONTHS:
            out.add(f"{who} {year}")
    return out


def sources(root: Path = ROOT) -> list[Path]:
    return [p for top in TOPS for p in sorted((root / top).rglob("*"))
            if p.suffix in KINDS and p.is_file() and "tests" not in p.parts and not str(p.relative_to(root)).startswith(MADE)]


def named(root: Path = ROOT) -> set[tuple[str, str]]:
    found = {(str(p.relative_to(root)), w) for p in sources(root) for w in works(p.read_text(encoding="utf-8", errors="replace"))}
    manifest = {w for f, w in found if f.startswith("harness/manifest/")}
    return {(f, w) for f, w in found if f not in COPY or w not in manifest}


def table(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader((x for x in f if not x.startswith("#")), delimiter="\t", quoting=csv.QUOTE_NONE))


def unread(path: Path = OLD) -> tuple[int, set[tuple[str, str]]]:
    """(the pinned number, the pairs) of the list of works named before: a line is a work and the files that name it."""
    pin = re.search(r"^# at most (\d+)$", path.read_text(encoding="utf-8"), re.M)
    return int(pin[1]) if pin else -1, {(f, r["citation"]) for r in table(path) for f in r["files"].split(" ")}


def problems(found: set, rows: list[dict], pin: int, old: set) -> list[str]:
    out, seen = [], set()
    for n, r in enumerate(rows, 1):
        key = (r.get("file"), r.get("citation"))
        name = f"{LIST.name}: {key[1]} in {key[0]}"
        if any(not (r.get(c) or "").strip() for c in COLS) or r["opened"] not in OPENED:
            out.append(f"{name}: line {n} takes {', '.join(COLS)}, opened one of {', '.join(OPENED)}")
        elif r["opened"] == "record" and r["holds"] != "named alone":
            out.append(f"{name}: a record says nothing of what stands in the work, and the line says that `{r['holds']}` holds")
        if key in seen:
            out.append(f"{name}: two lines")
        if key not in found:
            out.append(f"{name}: the file no longer names it: drop the line")
        if key in old:
            out.append(f"{name}: stands in {OLD.name} too: drop it there and lower the number")
        seen.add(key)
    out += [f"{f} names {w}: open the work or its record, and say in data/{LIST.name} what was opened; without that the name goes"
            for f, w in sorted(found - seen - old)]
    out += [f"{OLD.name}: {w} in {f}: the file no longer names it: drop it and lower the number" for f, w in sorted(old - found)]
    if len(old) != pin:
        out.append(f"{OLD.name}: {len(old)} names, its head says at most {pin}: " + ("lower it" if len(old) < pin else "it may only fall"))
    return out


def main(argv=None) -> int:
    cmd = (argv or sys.argv[1:] or ["check"])[0]
    found, rows, (pin, old) = named(), table(LIST), unread()
    if cmd == "list":
        for f, w in sorted(found - {(r["file"], r["citation"]) for r in rows}):
            print(f, w, sep="\t")
        return 0
    bad = problems(found, rows, pin, old)
    for x in bad:
        print("PROBLEM", x)
    print(f"{len(found)} names of a work in a file: {len(rows)} with what was opened, {len(old)} from before that list, {len(bad)} problems")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
