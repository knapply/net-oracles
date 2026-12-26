#!/usr/bin/env python3
"""A tool that was run shows in the matrix as run, and its defect as a defect: two rules, applied to data/.

    python3 scripts/defects.py write     # after a change of data/findings.json, entries.csv, reasons.json or tools.json
    python3 scripts/defects.py check     # nothing written; fails when a cell does not follow

The rule: an entry (measure, tool) is `checked-defect` exactly when data/findings.json has a finding of kind
`defect` for that measure and tool. Every such finding carries a program that shows the wrong value on the
version in the lock (scripts/reproductions.py), so the state does not depend on whether one of the reference
networks happens to meet the defect. No entry is exempt, and no list says which defects count.

What the comparisons alone say is kept: the state and the reason the entry would have without
the finding stand in the field `beside` of its reason (no `beside`: the comparisons agree). The agreement lane
(scripts/agreement.py) works out that state from the judged comparisons and then applies this rule; `write`
applies it to the committed files, without the reference pack. A finding that is withdrawn or no longer a
defect gives the entry its other state back.

Before it: whether a tool was run for a measure follows from data/entries.csv, the manifest's entries and the measure
each belongs to, and from no word written by hand. With an entry the state is never `reported-in-docs` and never
absent: until the agreement lane has judged the values it is `not-judged`, and the reason says that. Without one the
tool was not run for the measure: the state is `reported-in-docs` where its documentation has the measure (the row
names a function or a source), and there is no row where it does not. An entry whose defect was found outside the
manifest is covered by the rule of the findings.

A defect finding whose measure and tool have no entry changes nothing here; its section on the findings page
says that the table has no entry for it.

Standard library only.
"""
from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import io
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import reasons as words  # noqa: E402

DATA = Path(__file__).resolve().parent.parent / "data"
DEFECT = "checked-defect"
DOCS = "reported-in-docs"
AGREES = "checked-agrees"
WAITS = {"why": "Its values are computed here, and the comparison that judges them has not been made since the entry was "
                "added to the measure.",
         "short": "Not judged yet: the tool is run for this measure, and its values are still to be judged."}


def defects_of(findings: list[dict]) -> dict[tuple[str, str], list[dict]]:
    """{(measure, tool): its defect findings}."""
    out = collections.defaultdict(list)
    for f in findings:
        if f["kind"] == "defect" and f["measure"]:
            out[(f["measure"], f["tool"])].append(f)
    return dict(out)


def without_defects(caps: list[dict], reasons: list[dict]) -> tuple[list[dict], list[dict]]:
    """The rows and the reasons as they stand apart from the defects."""
    rs = {(r["measure"], r["tool"]): r for r in reasons}
    rows, out = [], []
    for c in caps:
        k = (c["measure"], c["tool"])
        r = rs.get(k)
        if c["state"] == DEFECT:
            beside = (r or {}).get("beside")
            c = dict(c, state=beside["state"] if beside else AGREES)
            r = dict({"measure": k[0], "tool": k[1]}, **beside) if beside else None
        rows.append(c)
        if r:
            out.append(r)
    return rows, out


def runs(data: Path = DATA) -> set[tuple[str, str]]:
    """The (measure, tool) that have an entry of the manifest."""
    with (data / "entries.csv").open(newline="") as f:
        return {(r["measure"], r["tool"]) for r in csv.DictReader(f)}


def with_runs(rows: list[dict], reasons: list[dict], ran: set, tools: dict[str, dict]) -> tuple[list[dict], list[dict]]:
    """The rows and the reasons (apart from the defects) with run or not run as the entries have it."""
    out, rs = {(c["measure"], c["tool"]): c for c in rows}, {(r["measure"], r["tool"]): r for r in reasons}
    nothing = {"comparisons_agreeing": "0", "comparisons_differing": "0"}
    for k in sorted(set(out) | {k for k in ran if k[1] in tools}):
        c = out.get(k)
        head = {"measure": k[0], "tool": k[1]}
        if k in ran and (c is None or c["state"] == DOCS):
            out[k] = dict(c or dict(head, api_names="", source=""), state=words.STATE["none"], **nothing)
            rs[k] = dict(head, state=words.STATE["none"], reason_incomplete=False, **WAITS)
        elif k not in ran and c["state"] != DOCS:
            rs.pop(k, None)
            if not (c["api_names"] or c["source"]):
                del out[k]
                continue
            out[k] = dict(c, state=DOCS, **nothing)
            listing = (tools[k[1]].get("api_listing") or {}).get("source") or "its documentation"
            rs[k] = dict(head, state=DOCS, reason_incomplete=False, why_not_run=words.NOT_WIRED, documentation=listing)
    return [out[k] for k in sorted(out)], [rs[k] for k in sorted(rs)]


def defect_reason(k: tuple[str, str], fs: list[dict], row: dict, beside: dict | None, tool: dict) -> dict:
    what = "; ".join(f"{f['title']} ({f['id']}" + (f", fixed in {f['fixed_in']['version']}" if f.get("fixed_in") else "")
                     + ")" for f in fs)
    agree, differ = int(row["comparisons_agreeing"] or 0), int(row["comparisons_differing"] or 0)
    base = beside["state"] if beside else AGREES
    if base == DOCS:
        rest = "Apart from the program of the finding the measure was not compared with the reference value."
    elif not agree + differ:
        rest = "No other comparison settles whether its value is right."
    else:
        rest = words.counted(agree, differ, "")
        if base == AGREES:
            rest += " The networks compared do not meet the defect."
    out = {"measure": k[0], "tool": k[1], "state": DEFECT,
           "reason": f"{tool['name']} gives a wrong result on some inputs. {what}. Each finding has a program that shows "
                     f"it, with what it prints and the versions it was run on. {words.label(tool)} was run for the "
                     f"comparisons. {rest}",
           "short": f"Wrong on some inputs: {what}.", "reason_incomplete": False, "tool_version": words.version_of(tool),
           "observed": " ".join(f"{f['id']}: {f['observed']}" for f in fs),
           "expected": " ".join(f"{f['id']}: {f['expected']}" for f in fs),
           "findings": sorted({f["id"] for f in fs} | set((beside or {}).get("findings", []))),
           "comparisons": {"agreeing": agree, "differing": differ}}
    if beside:
        out["beside"] = {x: v for x, v in beside.items() if x not in ("measure", "tool")}
    return out


def with_defects(caps: list[dict], reasons: list[dict], findings: list[dict], tools: dict[str, dict],
                 ran: set | None = None) -> tuple[list, list]:
    """Both rules applied to rows and reasons (which may already carry them), and the text of every reason
    (scripts/reasons.py). `ran`: runs(), of the committed entries when it is not given."""
    rows, rs = with_runs(*without_defects(caps, reasons), runs() if ran is None else ran, tools)
    by = {(r["measure"], r["tool"]): r for r in words.restate(rows, rs, tools)}
    bad = defects_of(findings)
    for c in rows:
        k = (c["measure"], c["tool"])
        if k in bad:
            c["state"] = DEFECT
            by[k] = defect_reason(k, bad[k], c, by.get(k), tools[k[1]])
    return rows, [by[k] for k in sorted(by)]


def with_states(states: list[dict], caps: list[dict]) -> list[dict]:
    """data/agreement/states.csv with the states of the rows. An entry that has no row there was not judged:
    its counts are 0 until the agreement lane runs."""
    old = {(s["measure"], s["tool"]): s for s in states}
    outcomes = [c for c in states[0] if c not in ("measure", "tool", "state")]
    return [dict({"measure": c["measure"], "tool": c["tool"], "state": c["state"]},
                 **{o: old.get((c["measure"], c["tool"]), {}).get(o, "0") for o in outcomes})
            for c in caps if c["state"].startswith("checked-") or c["state"] == "not-judged"]


def checked_hash(rows: list[dict]) -> tuple[int, str]:
    lines = sorted((r["measure"], r["tool"], r["state"], str(r["comparisons_agreeing"]), str(r["comparisons_differing"]))
                   for r in rows if r["state"].startswith("checked-"))
    return len(lines), hashlib.sha256("".join(",".join(x) + "\n" for x in lines).encode()).hexdigest()


def import_record(rows: list[dict]) -> str:
    n, h = checked_hash(rows)
    return json.dumps({"schema": 1, "file": "capabilities.csv", "checked_rows": n, "content_hash": h}, indent=1) + "\n"


def csv_text(rows: list[dict], end: str) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(rows[0]), lineterminator=end)
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


def files(data: Path = DATA) -> dict[Path, str]:
    """The files the rule touches, as they must read."""
    def read(p):
        with (data / p).open(newline="") as f:
            return list(csv.DictReader(f))
    tools = {t["id"]: t for t in json.loads((data / "tools.json").read_text())}
    caps, reasons = with_defects(read("capabilities.csv"), json.loads((data / "reasons.json").read_text()),
                                 json.loads((data / "findings.json").read_text()), tools, runs(data))
    return {data / "capabilities.csv": csv_text(caps, "\r\n"),
            data / "reasons.json": json.dumps(reasons, indent=1, ensure_ascii=False) + "\n",
            data / "imported.json": import_record(caps),
            data / "agreement" / "states.csv": csv_text(with_states(read("agreement/states.csv"), caps), "\n")}


def stale(data: Path = DATA) -> list[str]:
    return [str(p.relative_to(data)) for p, t in files(data).items() if p.read_bytes() != t.encode()]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", choices=("write", "check"))
    a = ap.parse_args(argv)
    if a.cmd == "write":
        for p, t in files().items():
            p.write_bytes(t.encode())
        return 0
    bad = stale()
    print(f"data/{', data/'.join(bad)}: the states or the texts do not follow from the data (run: python3 "
          "scripts/defects.py write)" if bad else "every tool that was run shows as run, and every defect as one")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
