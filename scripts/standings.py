#!/usr/bin/env python3
"""Which measures have an established value, from the last count and the links of today.

The count of the second sources (scripts/corroboration.py) reads every reference output and runs only where
they are all complete. Which measure an entry belongs to (agreement/map.toml, data/measures.json) can change
without it. This script carries the counted state of every entry (data/corroboration/entries.csv) over to the
measures as they are linked now, by the functions of the count itself, so that a page says that a value rests on
one source on the day its measure enters the list. No state of an entry is worked out here.

    python3 scripts/standings.py write     # data/corroboration/measures.json and open.json
    python3 scripts/standings.py check     # fail when they are not what the count and the links give
    python3 scripts/standings.py list      # the measures without an established value, by what is missing
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import corroboration as cor  # noqa: E402

FILES = ("measures.json", "open.json")


def counted(out: Path) -> dict:
    """{entry: its line of entries.csv, numbers as numbers}."""
    with open(out / "entries.csv", newline="", encoding="utf-8") as f:
        return {r["entry"]: dict(r, rows=int(r["rows"]), corroborated_rows=int(r["corroborated_rows"]))
                for r in csv.DictReader(f)}


def named_reasons(ent: dict, manifest: dict, lin: dict) -> dict:
    """{entry: why it has no second source}, in the order of the count: a named reason, a restated tool, steps."""
    reasons, _problems = cor.load_reasons(cor.REASONS)
    for e, r in cor.restated_of(lin).items():
        if e not in reasons and ent.get(e, {}).get("status") in ("uncorroborated", "no-reference"):
            reasons[e] = {"kind": "restated",
                          "reason": " ".join(f"{r['why']} What would corroborate it: {r['corroborated_by']}".split())}
    for e, why in cor.steps_reasons(ent, manifest, lin).items():
        reasons.setdefault(e, {"kind": "steps", "reason": why})
    return reasons


def texts(out: Path = cor.OUT, links: dict | None = None) -> dict:
    """{file: its text}. An entry that the last count does not know has no state yet and is left out."""
    mrows = cor.refpack.manifest(cor.Tree(cor.HARNESS))
    manifest = {k: s for _f, k, s in mrows}
    lin = cor.readings_tables(cor.load_lineage(), manifest, cor.area_of(mrows))
    ent = counted(out)
    links = cor.entry_links(manifest)["links"] if links is None else links
    links = {k: m for k, m in links.items() if k[0] in ent}
    reasons = named_reasons(ent, manifest, lin)
    before = json.loads((out / "open.json").read_text(encoding="utf-8"))
    unnamed = {o["entry"] for o in before if o["why"] == cor.UNNAMED}
    for e, d in ent.items():        # had a reason when it was counted and has none now: a second source came since,
        d["waits"] = e not in reasons and e not in unnamed              # which the next count has yet to see
    constants = cor.constant_lines()
    for o in before:
        if o["state"] == "nothing_checked":                  # constant when it was counted, off the list since
            constants.setdefault(o["entry"], ("", o["detail"]))
    dump = lambda x: json.dumps(x, indent=1) + "\n"  # noqa: E731
    return {"measures.json": dump(cor.measure_states(ent, reasons, lin, links, cor.constant_outcomes())),
            "open.json": dump(cor.open_entries(ent, reasons, lin, links, constants))}


def problems(want: dict, out: Path = cor.OUT) -> list[str]:
    """What the committed files say otherwise, measure by measure and entry by entry."""
    bad = []
    for name, key in (("measures.json", "measure"), ("open.json", "entry")):
        text = (out / name).read_text(encoding="utf-8")
        if text == want[name]:
            continue
        a, b = ({x[key]: x for x in json.loads(t)} for t in (text, want[name]))
        diff = sorted(k for k in a.keys() | b.keys() if a.get(k) != b.get(k))
        bad += [f"data/corroboration/{name}: {k}: " + ("is not there" if k not in a else "is there and has no entry" if k not in b
                else "says otherwise") for k in diff] or [f"data/corroboration/{name}: other order or layout"]
    return bad


def main(argv: list[str]) -> int:
    if argv not in (["write"], ["check"], ["list"]):
        print(__doc__)
        return 2
    want = texts()
    if argv == ["list"]:
        for state in ("one_source", "no_reference", "nothing_checked"):
            names = [x["measure"] for x in json.loads(want["measures.json"]) if x["state"] == state]
            print(f"{state}: {len(names)}\n  " + ", ".join(names))
        return 0
    if argv == ["write"]:
        for name in FILES:
            (cor.OUT / name).write_text(want[name], encoding="utf-8")
        print("wrote " + ", ".join(FILES))
        return 0
    bad = problems(want)
    if bad:
        print("\n".join(bad) + "\n(run: python3 scripts/standings.py write)")
        return 1
    print(f"data/corroboration: {len(json.loads(want['measures.json']))} measures, each with the state the count and the links give")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
