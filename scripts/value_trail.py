"""The listing of harness/provenance and the script behind a value: what scripts/provenance.py checks and what
scripts/build.py links on a measure's page (apart from the check, so that the pages need no generator or reader
of a network)."""
from __future__ import annotations

import re
import sys
from pathlib import Path

TIERS = ("golden", "golden-sized")
HEADER = "file\tsha256\tmade\trerun"
Row = tuple     # (sha256, made, rerun)


def prov(root: Path) -> Path:
    return root / "harness" / "provenance"


def read_listing(root: Path) -> dict[str, Row]:
    out: dict[str, Row] = {}
    for tier in TIERS:
        for f in sorted((prov(root) / tier).glob("*.tsv")):
            for n, line in enumerate(f.read_text().splitlines(), 1):
                if line.startswith("#") or line == HEADER:
                    continue
                c = line.split("\t")
                if len(c) != 4 or not re.fullmatch(r"[0-9a-f]{64}", c[1]):
                    raise SystemExit(f"{f.relative_to(root)}:{n}: not `{HEADER}`")
                path = f"harness/{tier}/{f.stem}/{c[0]}"
                if path in out:
                    raise SystemExit(f"{f.relative_to(root)}:{n}: {c[0]} listed twice")
                out[path] = (c[1], c[2], c[3])
    return out


def harness_modules(root: Path):
    for d in (root / "harness", root / "harness" / "tools", root / "harness" / "sizes", root / "scripts"):
        if str(d) not in sys.path:
            sys.path.insert(0, str(d))
    import run_oracles
    return run_oracles


def script_areas(root: Path) -> dict[str, tuple[list[str], set[str] | None]]:
    """{script: (tools it writes, manifest areas it serves; None: any)}, read from the scripts' text."""
    import ast
    ro = harness_modules(root)
    names = {p.stem for p in (root / "harness" / "manifest").glob("*.yaml")}
    out = {}
    for s in sorted(ro.ORACLES.glob("*_oracle.py")) + sorted(ro.ORACLES.glob("*.R")):
        text = s.read_text()
        areas = None
        m = re.search(r"^AREA\s*=\s*(.+?)\s*(?:#.*)?$", text, re.M)
        try:
            v = ast.literal_eval(m.group(1)) if m else None
            areas = {v} if isinstance(v, str) else set(v or ()) or None
        except (ValueError, SyntaxError):
            pass
        head = ro.ENTRIES_RE.search("\n".join(text.splitlines()[:30]))
        if areas is None and head and head.group(2):
            areas = set(head.group(2).split())
        if areas is None and s.suffix == ".R":
            areas = set(re.findall(r"([a-z_0-9]+)\.yaml", text)) & names or None
        if areas is None and (a := ro.area_of(s, sorted(names))):
            areas = {a}
        out[s.name] = (ro.declared_oracles(s) or [], areas)
    return out


def across_areas(root: Path, entries: dict[str, dict]) -> dict[str, set[str]]:
    """{script: the entries it names by their measure}, of the scripts that serve every area (`AREA = None`) and list
    the measures they answer for (`MEASURES`): communities_networkx_oracle.py writes louvain_modularity, an entry of the
    area subgroups, and neither its name nor its area says so."""
    import ast
    out = {}
    for s in sorted(harness_modules(root).ORACLES.glob("*_oracle.py")):
        text = s.read_text()
        if re.search(r"^AREA\s*=\s*None\b", text, re.M) and re.search(r"^MEASURES\s*=", text, re.M):
            names = next(ast.literal_eval(x.value) for x in ast.parse(text).body
                         if isinstance(x, ast.Assign) and getattr(x.targets[0], "id", "") == "MEASURES")
            out[s.name] = {k for k, e in entries.items() if (e.get("params") or {}).get("fn") in names}
    return out


def scripts_of(tool: str, entry: str, scripts: dict, areas: dict[str, str], across: dict[str, set[str]] | None = None) -> list[str]:
    """The scripts that write the tool's values of a measure: one, for 97 files in 100; where two scripts
    of a tool serve one area, both, and with `across` (across_areas) one that names the measure from outside its area too."""
    mine = [s for s, (tools, _a) in scripts.items() if tool in tools]
    return [s for s in mine if scripts[s][1] is None or areas.get(entry) in scripts[s][1]
            or entry in (across or {}).get(s, ())] or mine


class Trail:
    """What a page links for a measure of a tool: the scripts that write its values and one value file
    (karate's where there is one). scripts/build.py; needs no package."""

    def __init__(self, root: Path):
        self.scripts = script_areas(root)
        self.files: dict[tuple[str, str], str] = {}
        for p in read_listing(root):
            c = p.split("/")
            if c[1] == "golden" and len(c) == 5 and p.endswith(".csv"):
                k = (c[2], c[4][:-4])
                if k not in self.files or c[3] == "karate":
                    self.files[k] = p

    def of(self, tool: str, entry: str, area: str) -> tuple[list[str], str | None]:
        f = self.files.get((tool, entry))
        return ([f"harness/oracles/{s}" for s in scripts_of(tool, entry, self.scripts, {entry: area})] if f else []), f
