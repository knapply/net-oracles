"""Which sources are one source: the lineage of an oracle side, by agreement/lineage.toml, agreement/delivers.tsv and
data/tools.json. Two sides of one lineage (igraph for R and for Python; a definition that writes out one tool's
procedure, and that tool) never confirm each other. Read by scripts/corroboration.py for the small networks and by
runner/verify.py for each cell of a large one."""
from __future__ import annotations

import json
import os
import sys
import tomllib

from . import config

DEFINITION = "definition"
OURS = ("steps", "input")
LINEAGE = os.path.join(config.REPO, "agreement", "lineage.toml")
DELIVERS = os.path.join(config.REPO, "agreement", "delivers.tsv")
TOOLS = os.path.join(config.REPO, "data", "tools.json")


def load(path=LINEAGE, delivers=DELIVERS, tools=TOOLS) -> dict:
    """The rules. A file that is not there ends the run: without them every library would count as a source of its own."""
    with open(path, "rb") as f:
        d = tomllib.load(f)
    with open(tools, encoding="utf-8") as f:
        library = {t["id"]: t["library"] for t in json.load(f)}
    for s in d.get("source", []):
        if s["id"] in library:
            sys.exit(f"{path}: [[source]] {s['id']} is a tool of data/tools.json; its library there is its lineage")
        library[s["id"]] = s["lineage"]
    return {"library": library, "wrapper": d.get("wrapper", []), "shared": d.get("shared", []),
            "reviewed": d.get("reviewed", []), "tool_area": {t["area"]: t["lineage"] for t in d.get("tool_area", [])},
            "delivers": load_delivers(delivers),
            "general": {s["id"] for s in d.get("source", []) if s.get("general")},
            "loops_once": d.get("loops_once", []), "looped": looped(), "restated": d.get("restated", []), "same": d.get("same", []), "unsettled": d.get("unsettled", [])}


def looped(fixtures=os.path.join(config.REPO, "harness", "fixtures")) -> frozenset:
    """The undirected networks of harness/fixtures with a self-loop: the ones a [[loops_once]] table is about."""
    out = set()
    for g in os.listdir(fixtures):
        meta = os.path.join(fixtures, g, "meta.json")
        if os.path.exists(meta):
            with open(meta, encoding="utf-8") as f:
                m = json.load(f)
            if not m["directed"] and "loops" in m.get("tags", []):
                out.add(g)
    return frozenset(out)


def load_delivers(path=DELIVERS) -> dict:
    """{(oracle, entry): (delivers, gives)} of agreement/delivers.tsv."""
    out = {}
    with open(path, encoding="utf-8") as f:
        lines = f.read().splitlines()
    for n, line in enumerate(lines, 1):
        if not line.strip() or line.startswith("#") or line == "entry\toracle\tdelivers\tgives":
            continue
        cols = line.split("\t")
        if len(cols) != 4:
            sys.exit(f"{path}:{n}: takes entry, oracle, delivers and gives, separated by tabs")
        if (cols[1], cols[0]) in out:
            sys.exit(f"{path}:{n}: {cols[0]} of {cols[1]} has two lines")
        out[(cols[1], cols[0])] = (cols[2], cols[3])
    return out


def covers(entries, e: str) -> bool:
    return entries == "*" or e in entries


def computed_here(lin: dict, oracle: str, entry: str, fixture: str | None, spec: dict) -> bool:
    """True when a tool's side holds what our script computed: steps or input (agreement/delivers.tsv),
    or a fixture of the side's `exact_on`."""
    ospec = (spec.get("oracles") or {}).get(oracle) or {}
    return ((fixture is not None and fixture in (ospec.get("exact_on") or []))
            or lin.get("delivers", {}).get((oracle, entry), ("value",))[0] in OURS)


def loop_reading(lin: dict, entry: str, fixture: str | None) -> str | None:
    """The tool whose reading of a self-loop the definition of `entry` takes on this network ([[loops_once]] with `lineage`)."""
    if fixture in lin.get("looped", ()):
        for s in lin.get("loops_once", []):
            if "lineage" in s and covers(s["entries"], entry):
                return s["lineage"]
    return None


def lineage_of(lin: dict, oracle: str, entry: str, area: str, fixture: str | None = None,
               ospec: dict | None = None) -> str:
    """The lineage of one oracle side; with its fixture and manifest spec, `definition` on the
    fixtures of the side's `exact_on`, where a script written here computed the value, and the tool
    of a [[loops_once]] table on an undirected network with a self-loop."""
    tool = oracle.split("/", 1)[0]
    if tool == DEFINITION:
        for s in lin["shared"]:
            if s["area"] == area and s["oracle"] == DEFINITION and covers(s["entries"], entry):
                return s["lineage"]
        for s in lin.get("restated", []):
            if s["area"] == area and entry in s["entries"]:
                return s["lineage"]
        return loop_reading(lin, entry, fixture) or DEFINITION
    # what our script computes in a tool's side has the lineage of the entry's definition, also where
    # that restates a tool: the two are never two sources
    if computed_here(lin, oracle, entry, fixture, {"oracles": {oracle: ospec}}):
        return lineage_of(lin, DEFINITION, entry, area, fixture)
    for w in lin["wrapper"]:
        if w["tool"] == tool and covers(w["entries"], entry):
            return w["lineage"]
    if tool not in lin["library"]:
        sys.exit(f"oracle {oracle!r} of {entry} is neither a tool of data/tools.json nor a [[source]] of "
                 f"agreement/lineage.toml: say which lineage it is")
    return lin["library"][tool]
