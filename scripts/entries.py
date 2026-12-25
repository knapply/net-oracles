#!/usr/bin/env python3
"""data/entries.csv: for every manifest entry and tool that belongs to a measure, what the tool's value is
compared with, and the step our script takes between the tool's answer and the value compared.

    python3 scripts/entries.py write     # write data/entries.csv
    python3 scripts/entries.py check     # fail when it is not what the manifest and the register give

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
The steps are the `scale` lines of harness/tool_arithmetic.tsv, which scripts/tool_arithmetic.py holds to
the scripts. A step registered as `formula` (a value computed from several answers) or `input` is not here.
"""
from __future__ import annotations

import csv
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "harness")]
import tool_arithmetic  # noqa: E402

OUT = "data/entries.csv"
COLUMNS = ["measure", "tool", "entry", "against", "step", "tool_returns"]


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
                    "step": "; ".join(x for x, _ in s), "tool_returns": "; ".join(returns)})
    return sorted(out, key=lambda r: (r["measure"], r["tool"], r["entry"]))


def text(rs: list[dict]) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=COLUMNS, lineterminator="\n")
    w.writeheader()
    w.writerows(rs)
    return buf.getvalue()


def current(root: Path = ROOT) -> str:
    import agreement
    from common import load_manifest
    manifest = load_manifest()
    measures = {m["id"] for m in json.loads((root / "data" / "measures.json").read_text())}
    return text(rows(root, manifest, agreement.measure_links(manifest, measures, *agreement.load_map()),
                     agreement.tools_info()[0]))


def main(argv: list[str]) -> int:
    if argv not in (["write"], ["check"]):
        print(__doc__)
        return 2
    want, path = current(), ROOT / OUT
    if argv == ["write"]:
        path.write_text(want)
        print(f"wrote {OUT}: {want.count(chr(10)) - 1} rows")
        return 0
    if not path.exists() or path.read_text() != want:
        print(f"{OUT} is not what the manifest and harness/tool_arithmetic.tsv give (run: python3 scripts/entries.py write)")
        return 1
    print(f"{OUT}: {want.count(chr(10)) - 1} rows, current")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
