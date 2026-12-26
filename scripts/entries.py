#!/usr/bin/env python3
"""data/entries.csv: for every manifest entry and tool that belongs to a measure, what the tool's value is
compared with, and the step our script takes between the tool's answer and the value compared.

    python3 scripts/entries.py write     # write data/entries.csv
    python3 scripts/entries.py check     # fail when it is not what the manifest and the register give, or when
                                         # a value we compute belongs to nothing

The pages are written with the standard library alone (scripts/build.py) and cannot read the manifest;
they take both facts from this file, so that no page says "agrees" where a value was halved, shifted or
rescaled first without saying so, and none calls a tool right or wrong without saying against what.

Columns:
    measure, tool   ids of data/measures.json and data/tools.json (the links of scripts/agreement.py)
    entry           the manifest entry
    against         "definition" when the entry has a direct evaluation of the definition (it is used on
                    every fixture where it gives a value, and the other tools elsewhere), "tools" when it
                    has none and tools of different libraries are only compared with each other,
                    "nothing" when it has neither
    step            what our script does to the tool's answer before it is compared; empty when nothing
    tool_returns    what the tool itself returns there: a convention of the tool
    fitted          the entries with a rule that was fitted to this tool's own output (fitted()) and that the
                    tool's value is held to: this entry itself, or the readings its declared difference names
                    (`same_as`). Equality with one shows what the tool did, and no source confirms it
The steps are the `scale` lines of harness/tool_arithmetic.tsv, which scripts/tool_arithmetic.py holds to
the scripts. A step registered as `formula` (a value computed from several answers) or `input` is not here.

A value that belongs to no measure is on no page of a measure, so none is left unsaid: every pair of an entry and a
tool that was run has a measure, or stands in agreement/map.toml with the reason why it has none (`skip`) or the name
of the measure the list lacks (`missing`). unplaced() gives the pairs with neither, with both, and the lines of the map
about nothing. Whether a tool counts as run for a measure follows from the rows here (scripts/defects.py).
"""
from __future__ import annotations

import csv
import io
import json
import re
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "harness")]
import tool_arithmetic  # noqa: E402

OUT = "data/entries.csv"
COLUMNS = ["measure", "tool", "entry", "against", "step", "tool_returns", "fitted"]
FITTED = re.compile(r"\bfitted to (its|the tool's) output\b|\bfound from its output\b", re.I)


def base(oracle: str) -> str:
    return oracle.split("/", 1)[0]


def steps(root: Path) -> dict:
    """{(entry, oracle): [(step, what the tool returns)]} from the scale lines of the register, each once."""
    out: dict = {}
    for row in tool_arithmetic.register(root):
        if row[2] != "scale":
            continue
        for item in row[3].split(","):
            entry, _, oracle = item.partition("@")
            oracle = oracle or tool_arithmetic.oracle_of(root / "harness" / "oracles" / row[0])
            have = out.setdefault((entry, base(oracle)), [])
            if tuple(row[5:7]) not in have:
                have.append(tuple(row[5:7]))
    return out


def against(oracles, tool: str, library: dict) -> str:
    have = {base(o) for o in oracles}
    if "definition" in have:
        return "definition"
    lib = lambda t: library.get(t, t)
    return "tools" if any(lib(t) != lib(tool) for t in have - {"NA"}) else "nothing"


def fitted(spec: dict) -> bool:
    """Whether the definition of an entry says that its rule was fitted to a tool's output."""
    return bool(FITTED.search(" ".join(str(((spec.get("oracles") or {}).get("definition") or {}).get("call") or "").split())))


def held_to(manifest: dict, entry: str, tool: str) -> list[str]:
    """The entries with a fitted rule that the tool's value of `entry` is held to."""
    sides = [o or {} for k, o in manifest[entry]["oracles"].items() if base(k) == tool]
    named = [f["same_as"].partition("/")[2] or entry for o in sides for f in o.get("expect") or [] if "same_as" in f]
    return sorted({e for e in [entry, *named] if e in manifest and fitted(manifest[e])})


def rows(root: Path, manifest: dict, links: dict, library: dict) -> list[dict]:
    done = steps(root)
    out = []
    for (entry, tool), measure in links.items():
        if tool in ("definition", "NA"):
            continue
        s = done.get((entry, tool), [])
        # steps of one entry that undo the same thing (a sign, a length) say it once
        returns = list(dict.fromkeys(r for _, r in s))
        out.append({"measure": measure, "tool": tool, "entry": entry,
                    "against": against(manifest[entry]["oracles"], tool, library),
                    "step": "; ".join(x for x, _ in s), "tool_returns": "; ".join(returns), "fitted": "; ".join(held_to(manifest, entry, tool))})
    return sorted(out, key=lambda r: (r["measure"], r["tool"], r["entry"]))


def pairs(manifest: dict) -> list[tuple[str, str]]:
    """(entry, tool) of every value of a tool or of another source that is run, in the manifest's order."""
    return list(dict.fromkeys((e, base(o)) for e, spec in manifest.items() for o in spec.get("oracles") or {}
                              if base(o) not in ("definition", "NA")))


def unplaced(manifest: dict, links: dict, measures: set, placed: dict) -> list[str]:
    """What is wrong between the pairs, their links and `placed`, the content of agreement/map.toml."""
    have, seen, bad = set(pairs(manifest)), {}, []
    for kind, key in (("map", "measure"), ("skip", "why"), ("missing", "wanted")):
        for x in placed.get(kind, []):
            k = (x["entry"], x["tool"])
            if k not in have:
                bad.append(f"agreement/map.toml: {kind}: {k[0]}/{k[1]} is not run (the manifest has no such side)")
            if k in seen:
                bad.append(f"agreement/map.toml: {k[0]}/{k[1]} stands twice ({seen[k]}, {kind})")
            seen[k] = kind
            if not x.get(key, "").strip():
                bad.append(f"agreement/map.toml: {kind}: {k[0]}/{k[1]} has no {key}")
            elif kind == "map" and x[key] not in measures:
                bad.append(f"agreement/map.toml: map: {k[0]}/{k[1]}: {x[key]} is no measure of data/measures.json")
            if kind == "missing" and k in links:
                bad.append(f"agreement/map.toml: missing: {k[0]}/{k[1]} has a measure, {links[k]}")
    return bad + [f"{e}/{t}: its value is computed and belongs to no measure, and no reason is given (agreement/map.toml: "
                  "map, skip or missing)" for e, t in pairs(manifest) if (e, t) not in links and (e, t) not in seen]


def text(rs: list[dict]) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=COLUMNS, lineterminator="\n")
    w.writeheader()
    w.writerows(rs)
    return buf.getvalue()


def current(root: Path = ROOT) -> tuple[str, list[str]]:
    """The file as it must read, and what is wrong with the links."""
    import agreement
    from common import load_manifest
    manifest = load_manifest()
    measures = {m["id"] for m in json.loads((root / "data" / "measures.json").read_text())}
    links = agreement.measure_links(manifest, measures, *agreement.load_map())
    placed = tomllib.loads((root / "agreement" / "map.toml").read_text())
    return text(rows(root, manifest, links, agreement.tools_info()[0])), unplaced(manifest, links, measures, placed)


def main(argv: list[str]) -> int:
    if argv not in (["write"], ["check"]):
        print(__doc__)
        return 2
    (want, bad), path = current(), ROOT / OUT
    if bad:
        print("\n".join(bad))
        return 1
    if argv == ["write"]:
        path.write_text(want)
        print(f"wrote {OUT}: {want.count(chr(10)) - 1} rows")
        return 0
    if not path.exists() or path.read_text() != want:
        print(f"{OUT} is not what the manifest and harness/tool_arithmetic.tsv give (run: python3 scripts/entries.py write)")
        return 1
    print(f"{OUT}: {want.count(chr(10)) - 1} rows, current; every value of a tool has a measure or a reason")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
