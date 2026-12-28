"""harness/left_out.tsv on the pages: what a script of ours took out of the network before it asked a tool.

A row stands in the section of its measure, or, for an entry that belongs to no measure (`measure` is -), on the page
of its tool. scripts/build.py prints them and refuses to build where a row is on no page (`unprinted`); fuzz/left_out.py
holds the rows to the tools' answers and `measure` to the links of scripts/agreement.py. Standard library alone."""
from __future__ import annotations

from pathlib import Path

COLUMNS = ["entry", "tool", "measure", "what", "found", "words"]
NO_MEASURE = "-"


def rows(root: Path) -> list[dict]:
    lines = [x.split("\t") for x in (root / "harness" / "left_out.tsv").read_text(encoding="utf-8").splitlines()
             if not x.startswith("#")]
    if lines[0] != COLUMNS or any(len(x) != len(COLUMNS) for x in lines):
        raise ValueError("harness/left_out.tsv: a line has not the columns " + ", ".join(COLUMNS))
    return [dict(zip(COLUMNS, x)) for x in lines[1:]]


def items(rs: list[dict], who, code, esc) -> str:
    """The rows as a list, entries of one tool with the same words together. `who`: the tool's name, "" on its page."""
    same: dict = {}
    for r in rs:
        same.setdefault((r["tool"], r["words"]), []).append(r["entry"])
    return "".join("- %s%s: %s\n" % (who(t), ", ".join(code(e) for e in es), esc(w)) for (t, w), es in same.items())


def on_measure(rs: list[dict], measure: str, name, code, esc) -> str:
    here = [r for r in rs if r["measure"] == measure]
    return "\n**Left out of the network before the tool was asked**\n\n" + items(here, lambda t: esc(name(t)) + ", ", code, esc) if here else ""


def on_tool(rs: list[dict], tool: str, code, esc) -> str:
    here = [r for r in rs if r["tool"] == tool and r["measure"] == NO_MEASURE]
    return ("\n## Left out of the network {#left-out}\n\nThese comparisons belong to no measure of the list. Our script took "
            "something out of the network before it asked the tool.\n\n" + items(here, lambda t: "", code, esc)) if here else ""


def unprinted(rs: list[dict], files: dict, code, esc) -> list[str]:
    """The rows whose entry and words stand together on no line of a generated page."""
    lines = [x for text in files.values() for x in text.splitlines() if x.startswith("- ")]
    return ["harness/left_out.tsv: %s/%s: no page prints what was left out" % (r["entry"], r["tool"]) for r in rs
            if not any(code(r["entry"]) in x and x.endswith(": " + esc(r["words"])) for x in lines)]
